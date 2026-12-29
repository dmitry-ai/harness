# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping
from pathlib import Path
from typing import Any
from Df.Harness.Journal.Publisher import Publisher
from Df.Harness.Meta.Builders import Builders
from Df.Harness.Meta.HeaderRenderer import HeaderRenderer
from Df.Harness.lib.admission_ops import dfh_admission_binding, dfh_capture_admission
from Df.Harness.lib.completion_checks import dfh_intermediate_or_language_issues
from Df.Harness.lib.completion_core import dfh_conversation_journal_steps, dfh_format_conversation_journal_title, dfh_hash, dfh_journal_dir, dfh_journal_lock, dfh_json, dfh_now, dfh_read_meta, dfh_recorded, dfh_sync_antigravity_conversation_title, dfh_turn_lock, dfh_turns_folder
from Df.Harness.lib.journal_core import dfh_digest, dfh_journal_pair_dirs, dfh_same_journal_identity, dfh_state_dir, dfh_step_file
from Df.Harness.lib.journal_integrity_ops import dfh_acknowledged_sequence_gaps
from Df.Harness.lib.journal_records import dfh_completed_request_group_index, dfh_get_existing_step_ids
from Df.Harness.lib.journal_reservations import dfh_is_released_conflict, dfh_iter_turn_reservations, dfh_read_turn_reservations, dfh_write_turn_reservations
from Df.Harness.lib.journal_sync_ops import dfh_rebuild_pending_index
from Df.Harness.lib.path_resolve import dfh_load_registry
from Df.Harness.lib.path_schema import dfh_canonicalize_root_dir
from Df.Harness.lib.storage import dfh_data_dir_for, dfh_locked, dfh_replace_bytes
import contextlib
import copy
import re
# 2026-12-27 "Implement transactional ConflictStepRestorer and journal-restore-conflict CLI": https://github.com/dmitry-ai/harness/issues/1026
class ConflictStepRestorer:
	_HEADER_ORDER = ('Time', 'Project', 'Journal', 'Agent', 'Clarifications', 'Issues', 'Lite Override', 'Aspect Policy', 'Artifacts', 'Trace')
	_ISSUE_URL_RE = re.compile(r'^https://github\.com/[^/\s]+/[^/\s]+/issues/\d+$')
	_KEY_RE = re.compile(r'^[0-9a-f]{40}$')
	# 2026-12-27 "Implement transactional ConflictStepRestorer and journal-restore-conflict CLI": https://github.com/dmitry-ai/harness/issues/1026
	# @used-by :func:`Df.Harness.lib.cli_registry_handlers.dfh_exec_journal_restore_conflict()`
	# @used-by tests/61–80/64.py::T64::t1
	# @used-by tests/61–80/64.py::T64::t10
	# @used-by tests/61–80/64.py::T64::t11
	# @used-by tests/61–80/64.py::T64::t12
	# @used-by tests/61–80/64.py::T64::t2
	# @used-by tests/61–80/64.py::T64::t3
	# @used-by tests/61–80/64.py::T64::t4
	# @used-by tests/61–80/64.py::T64::t5
	# @used-by tests/61–80/64.py::T64::t7
	# @used-by tests/61–80/64.py::T64::t8
	# @used-by tests/61–80/64.py::T64::t9
	def __init__(self, project_root: str | Path, turn_key: str, response_text: str, options: Mapping[str, Any] | None=None) -> None:
		opts = dict(options or {})
		self.__root = dfh_canonicalize_root_dir(project_root, dfh_load_registry())
		self.__turn_key = str(turn_key or '').strip()
		self.__response_text = str(response_text if None is not response_text else '')
		self.__journal_directory = opts.get('journal_directory')
		self.__issues_created = self.__normalize_issue_urls(opts.get('issues_created'))
		self.__issues_closed = self.__normalize_issue_urls(opts.get('issues_closed'))
		self.__dry_run = bool(opts.get('dry_run', False))
		self.__sync_title = bool(opts.get('sync_title', False))
	# 2026-12-27 "Implement transactional ConflictStepRestorer and journal-restore-conflict CLI": https://github.com/dmitry-ai/harness/issues/1026
	# @used-by :meth:`ConflictStepRestorer.__execute_locked_plan()`
	def __apply_writes(self, plan: dict[str, Any], created: list[Path]) -> tuple[dict[str, Any], list[Path]]:
		jdir = plan['jdir']
		t_spec = {'extra': {'conflict_step_restoration': True, 'turn_key': self.__turn_key}, 'full_text': plan['full_text'], 'req_ids': plan['req_ids'], 'req_texts': plan['req_texts'], 'steps': plan['steps'], 'token': f'native-{self.__turn_key}', 'turn_key': self.__turn_key}
		t_adm = self.__publish_group(jdir, t_spec, created, is_sibling=False)
		self.__write_target_state(plan, t_adm)
		old_adms: list[Path] = []
		for sib in plan['siblings']:
			old_p = self.__admission_path(sib['group'].get('admission'))
			if None is not old_p:
				old_adms.append(old_p)
			prev_sha = sib['group']['admission'].get('sha256') if isinstance(sib['group'].get('admission'), dict) else None
			s_spec = {'extra': {'conflict_step_restoration_sync': True, 'restored_turn_key': self.__turn_key, **({'previous_admission_sha256': prev_sha} if prev_sha else {})}, 'full_text': sib['new_full'], 'req_ids': sib['group'].get('request_ids'), 'req_texts': list(sib['group']['requests']), 'steps': sib['steps'], 'token': str(sib['group']['turn']), 'turn_key': sib['turn_key']}
			s_adm = self.__publish_group(jdir, s_spec, created, is_sibling=True)
			self.__write_sibling_state(plan, sib, s_adm)
		dfh_rebuild_pending_index(self.__root, folder_fn=dfh_turns_folder, read_fn=dfh_read_meta)
		return (t_adm, old_adms)
	# 2026-12-27 "Implement transactional ConflictStepRestorer and journal-restore-conflict CLI": https://github.com/dmitry-ai/harness/issues/1026
	# @used-by :meth:`ConflictStepRestorer.__build_plan()`
	def __build_header(self, jdir: Path, state_f: Path, ctx: dict[str, Any]) -> tuple[dict[str, Any], str]:
		hdr = Builders.build_journal(self.__root, ctx['native'], ctx['turn'], journal_dir=jdir, steps=ctx['steps'], turn_key=self.__turn_key, turn_state_path=state_f, group_file=ctx['group_file'], conversation_steps=ctx['conv_steps'], request_at=None if ctx['has_src'] else ctx['state'].get('created_at'))
		merged = self.__merge_issues(hdr)
		label = str((merged.get('Journal') or {}).get('Conversation') or dfh_format_conversation_journal_title(ctx['conv_steps']))
		return (merged, label)
	# 2026-12-27 "Implement transactional ConflictStepRestorer and journal-restore-conflict CLI": https://github.com/dmitry-ai/harness/issues/1026
	# @used-by :meth:`ConflictStepRestorer.__commit_locked()`
	# @used-by :meth:`ConflictStepRestorer.run()`
	def __build_plan(self) -> dict[str, Any]:
		turns_dir = dfh_turns_folder(self.__root)
		state_f, state, reqs, cid = self.__validate_turn_state(turns_dir)
		res_ctx = self.__validate_reservation(state, reqs)
		jdir, steps, req_ids, group_f = (res_ctx['jdir'], res_ctx['steps'], res_ctx['req_ids'], res_ctx['group_file'])
		req_dir, res_dir, j_state = (res_ctx['req_dir'], res_ctx['res_dir'], res_ctx['j_state'])
		body = self.__validate_response_body(reqs)
		src_raw = str((state.get('delivery') or {}).get('source_file') or '').strip()
		has_src = bool(src_raw) and Path(src_raw).is_file()
		native = {'conversation_id': cid, 'native_backend': state.get('native_backend'), 'platform': str(state.get('platform') or 'antigravity').strip().lower(), 'primary': True, 'source_file': src_raw if has_src else ''}
		turn = {'final_step': (state.get('delivery') or {}).get('final_step'), 'requests': reqs, 'start_step': state.get('native_start_step'), 'turn_id': state.get('native_turn_id')}
		conv_steps = sorted(set(dfh_conversation_journal_steps(self.__root, jdir, cid)) | set(steps))
		hdr, conv_label = self.__build_header(jdir, state_f, {'conv_steps': conv_steps, 'group_file': group_f, 'has_src': has_src, 'native': native, 'state': state, 'steps': steps, 'turn': turn})
		siblings = self.__collect_siblings(turns_dir, jdir, {'cid_low': cid.lower(), 'conv_label': conv_label, 'j_state': j_state, 'res_dir': res_dir})
		return {'body': body, 'body_sha256': dfh_hash(body.encode('utf-8')), 'conversation': conv_label, 'conversation_id': cid, 'full_text': HeaderRenderer(hdr).render() + body, 'group_file': group_f, 'header': hdr, 'j_state': j_state, 'jdir': jdir, 'native': native, 'req_dir': req_dir, 'req_ids': req_ids, 'req_texts': [str(r['text']) for r in reqs], 'res_dir': res_dir, 'reservation_entry': res_ctx['reservation_entry'], 'siblings': siblings, 'state': state, 'state_file': state_f, 'steps': steps, 'turns_dir': turns_dir}
	# 2026-12-27 "Implement transactional ConflictStepRestorer and journal-restore-conflict CLI": https://github.com/dmitry-ai/harness/issues/1026
	# @used-by :meth:`ConflictStepRestorer.__build_plan()`
	def __collect_siblings(self, turns_dir: Path, jdir: Path, target: Mapping[str, Any]) -> list[dict[str, Any]]:
		out: list[dict[str, Any]] = []
		if turns_dir.is_dir():
			for sf in sorted(turns_dir.glob('*.json')):
				if sf.stem == self.__turn_key or (not self._KEY_RE.fullmatch(sf.stem)):
					continue
				item = self.__load_sibling_plan(sf, jdir, target)
				if None is not item:
					out.append(item)
		return out
	# 2026-12-27 "Implement transactional ConflictStepRestorer and journal-restore-conflict CLI": https://github.com/dmitry-ai/harness/issues/1026
	# @used-by :meth:`ConflictStepRestorer.__execute_locked_plan()`
	def __collect_snapshots(self, plan: dict[str, Any]) -> dict[str, Any]:
		jdir, req_dir, res_dir, j_state = (plan['jdir'], plan['req_dir'], plan['res_dir'], plan['j_state'])
		turn_ps = [plan['state_file'], *(sib['state_file'] for sib in plan['siblings'])]
		tgt_j: list[Path] = []
		for st in plan['steps']:
			tgt_j.extend((dfh_step_file(req_dir, st, directory=jdir), dfh_step_file(res_dir, st, directory=jdir), j_state / f'{st}.json'))
		tgt_j.append(plan['group_file'])
		sib_j: list[Path] = []
		for sib in plan['siblings']:
			sib_j.append(sib['group_file'])
			for st in sib['steps']:
				sib_j.extend((dfh_step_file(res_dir, st, directory=jdir), j_state / f'{st}.json'))
		snap = lambda ps: {p: p.read_bytes() if p.exists() else None for p in dict.fromkeys(ps)}
		return {'sib_journal': snap(sib_j), 'target_journal': list(dict.fromkeys(tgt_j)), 'turns': snap(turn_ps)}
	# 2026-12-27 "Implement transactional ConflictStepRestorer and journal-restore-conflict CLI": https://github.com/dmitry-ai/harness/issues/1026
	# @used-by :meth:`ConflictStepRestorer.run()`
	def __commit_locked(self) -> tuple[dict[str, Any], dict[str, Any]]:
		turns_dir = dfh_turns_folder(self.__root)
		with dfh_locked(dfh_journal_lock(self.__root)):
			_, _, _, cid = self.__validate_turn_state(turns_dir)
			r: tuple[dict[str, Any], dict[str, Any]] | None = None
			for _ in range(3):
				lock_keys = self.__discover_lock_keys(turns_dir, cid.lower())
				with contextlib.ExitStack() as stack:
					for tk in lock_keys:
						stack.enter_context(dfh_locked(dfh_turn_lock(self.__root, tk)))
					plan = self.__build_plan()
					if {self.__turn_key, *(sib['turn_key'] for sib in plan['siblings'])}.issubset(lock_keys):
						r = self.__execute_locked_plan(plan)
						break
			if None is r:
				raise RuntimeError('Concurrent sibling turn changes prevented lock convergence')
		return r
	# 2026-12-27 "Implement transactional ConflictStepRestorer and journal-restore-conflict CLI": https://github.com/dmitry-ai/harness/issues/1026
	# @used-by :meth:`ConflictStepRestorer.__commit_locked()`
	def __discover_lock_keys(self, turns_dir: Path, cid_low: str) -> list[str]:
		keys = {self.__turn_key}
		if turns_dir.is_dir():
			for sf in sorted(turns_dir.glob('*.json')):
				if sf.stem != self.__turn_key and self._KEY_RE.fullmatch(sf.stem) and (not sf.is_symlink()):
					st = self.__read_json_safe(sf)
					if isinstance(st, dict) and str(st.get('conversation_id') or '').strip().lower() == cid_low:
						keys.add(sf.stem)
		return sorted(keys)
	# 2026-12-27 "Implement transactional ConflictStepRestorer and journal-restore-conflict CLI": https://github.com/dmitry-ai/harness/issues/1026
	# @used-by :meth:`ConflictStepRestorer.__commit_locked()`
	def __execute_locked_plan(self, plan: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
		snaps, created = (self.__collect_snapshots(plan), [])
		try:
			t_adm, old_adms = self.__apply_writes(plan, created)
		except Exception:
			self.__rollback_locked(plan, snaps, created)
			raise
		created_resolved = {p.resolve() for p in created}
		for old_p in old_adms:
			if old_p.is_file() and old_p.resolve() not in created_resolved:
				old_p.unlink(missing_ok=True)
		return (plan, t_adm)
	# 2026-12-27 "Implement transactional ConflictStepRestorer and journal-restore-conflict CLI": https://github.com/dmitry-ai/harness/issues/1026
	# @used-by :meth:`ConflictStepRestorer.__collect_siblings()`
	def __load_sibling_plan(self, sf: Path, jdir: Path, target: Mapping[str, Any]) -> dict[str, Any] | None:
		if sf.is_symlink():
			raise ValueError(f'Sibling turn state file must not be a symlink: {sf}')
		sib_st = self.__read_json_safe(sf)
		same_conv = isinstance(sib_st, dict) and 'delivered' == sib_st.get('status') and str(sib_st.get('conversation_id') or '').strip().lower() == target['cid_low']
		same_j = same_conv and ((not sib_st.get('journal')) or dfh_same_journal_identity(sib_st.get('journal'), jdir))
		return self.__build_sibling_entry(sf, sib_st, jdir, target) if same_j else None
	# 2026-12-27 "Implement transactional ConflictStepRestorer and journal-restore-conflict CLI": https://github.com/dmitry-ai/harness/issues/1026
	# @used-by :meth:`ConflictStepRestorer.__build_header()`
	def __merge_issues(self, hdr: dict[str, Any]) -> dict[str, Any]:
		if not self.__issues_created and (not self.__issues_closed):
			r = hdr
		else:
			issues = {k: list(v) for k, v in (hdr.get('Issues') or {}).items() if isinstance(v, list)}
			if self.__issues_created:
				issues['Created'] = sorted(set(issues.get('Created') or ()) | set(self.__issues_created))
			if self.__issues_closed:
				issues['Closed'] = sorted(set(issues.get('Closed') or ()) | set(self.__issues_closed))
			ordered = {k: v for k in ('Created', 'Edited', 'Commented', 'Closed', *issues) if k in issues and (v := issues[k])}
			merged = {**hdr, 'Issues': ordered}
			r = {k: merged[k] for k in (*self._HEADER_ORDER, *merged) if k in merged}
		return r
	# 2026-12-27 "Implement transactional ConflictStepRestorer and journal-restore-conflict CLI": https://github.com/dmitry-ai/harness/issues/1026
	# @used-by :meth:`ConflictStepRestorer.__apply_writes()`
	def __publish_group(self, jdir: Path, spec: Mapping[str, Any], created: list[Path], *, is_sibling: bool) -> dict[str, Any]:
		reqs, req_ids, full_text, token = (list(spec['req_texts']), spec['req_ids'], str(spec['full_text']), str(spec['token']))
		ident = dfh_admission_binding(jdir, reqs, full_text, token, req_ids)
		adm_roots = [jdir] if jdir.is_relative_to(self.__root) else [self.__root, jdir]
		pre_adm = {p.resolve() for base in adm_roots if (d := dfh_data_dir_for(base) / 'publication-admissions').is_dir() for p in d.glob('*.json')}
		cap = dfh_capture_admission(adm_roots, reqs, full_text, ident, extra_fields=dict(spec['extra']))
		new_p = Path(cap.reference['file']).resolve()
		if new_p not in pre_adm:
			created.append(new_p)
		if is_sibling:
			Publisher(jdir, reqs, full_text, token, req_ids, admission=cap, allow_backfill=True, reserved_turn_key=spec['turn_key']).run()
		else:
			Publisher(jdir, reqs, full_text, token, req_ids, admission=cap, reserved_turn_key=spec['turn_key'], adopt_conflict=True).require_steps(list(spec['steps'])).run()
		return dict(cap.reference)
	# 2026-12-27 "Implement transactional ConflictStepRestorer and journal-restore-conflict CLI": https://github.com/dmitry-ai/harness/issues/1026
	# @used-by :meth:`ConflictStepRestorer.__execute_locked_plan()`
	def __rollback_locked(self, plan: Mapping[str, Any], snaps: Mapping[str, Any], created: list[Path]) -> None:
		self.__restore_file_map(snaps['turns'])
		for path in created:
			path.unlink(missing_ok=True)
		with dfh_locked(plan['j_state'] / 'writer.lock'):
			self.__restore_file_map(snaps['sib_journal'])
			if plan['group_file'].is_file():
				for path in snaps['target_journal']:
					path.unlink(missing_ok=True)
				live_res = dfh_read_turn_reservations(plan['jdir'], include_released=True)
				if self.__turn_key not in live_res:
					live_res[self.__turn_key] = copy.deepcopy(plan['reservation_entry'])
					dfh_write_turn_reservations(plan['jdir'], live_res)
		dfh_rebuild_pending_index(self.__root, folder_fn=dfh_turns_folder, read_fn=dfh_read_meta)
	# 2026-12-27 "Implement transactional ConflictStepRestorer and journal-restore-conflict CLI": https://github.com/dmitry-ai/harness/issues/1026
	# @used-by :meth:`ConflictStepRestorer.__build_plan()`
	def __validate_reservation(self, state: dict[str, Any], reqs: list[dict[str, Any]]) -> dict[str, Any]:
		jdir = dfh_journal_dir(self.__root, self.__journal_directory or state.get('journal')).resolve()
		if state.get('journal') and None is not self.__journal_directory and (not dfh_same_journal_identity(state.get('journal'), jdir)):
			raise ValueError('Explicit --journal differs from turn state journal binding')
		all_res = dfh_iter_turn_reservations(jdir, include_released=True)
		entry = all_res.get(self.__turn_key)
		if not dfh_is_released_conflict(entry):
			raise ValueError(f'Turn {self.__turn_key} has no released_conflict reservation in turn-reservations.json')
		req_ids = [str(req['id']) for req in reqs]
		steps = [s for s in (entry.get('steps') or ()) if int is type(s) and 1 <= s]
		if len(steps) != len(reqs) or len(set(steps)) != len(steps) or (entry.get('request_ids') and list(entry['request_ids']) != req_ids):
			raise ValueError('Released conflict reservation steps or request_ids do not match turn requests')
		other_active = {s for k, e in all_res.items() if k != self.__turn_key and (not dfh_is_released_conflict(e)) for s in (e.get('steps') or ()) if int is type(s) and 1 <= s}
		blocked = dfh_get_existing_step_ids(jdir) | dfh_acknowledged_sequence_gaps(jdir) | other_active
		j_state, (req_dir, res_dir) = (dfh_state_dir(jdir), dfh_journal_pair_dirs(jdir))
		group_f = j_state / 'answer-groups' / f'native-{self.__turn_key}.json'
		if (set(steps) & blocked) or (set(req_ids) & set(dfh_completed_request_group_index(jdir))) or group_f.exists():
			raise ValueError(f'Reserved conflict steps {steps} are occupied or acknowledged as gaps')
		return {'group_file': group_f, 'j_state': j_state, 'jdir': jdir, 'req_dir': req_dir, 'req_ids': req_ids, 'res_dir': res_dir, 'reservation_entry': copy.deepcopy(entry), 'steps': steps}
	# 2026-12-27 "Implement transactional ConflictStepRestorer and journal-restore-conflict CLI": https://github.com/dmitry-ai/harness/issues/1026
	# @used-by :meth:`ConflictStepRestorer.__build_plan()`
	def __validate_response_body(self, reqs: list[dict[str, Any]]) -> str:
		body = HeaderRenderer.strip_leading(self.__response_text)
		if not body.strip():
			raise ValueError('Curated restoration response body must not be empty')
		errs = dfh_intermediate_or_language_issues(reqs, body)
		if errs:
			raise ValueError('; '.join(errs))
		return body
	# 2026-12-27 "Implement transactional ConflictStepRestorer and journal-restore-conflict CLI": https://github.com/dmitry-ai/harness/issues/1026
	# @used-by :meth:`ConflictStepRestorer.__build_plan()`
	# @used-by :meth:`ConflictStepRestorer.__commit_locked()`
	def __validate_turn_state(self, turns_dir: Path) -> tuple[Path, dict[str, Any], list[dict[str, Any]], str]:
		if not self._KEY_RE.fullmatch(self.__turn_key):
			raise ValueError(f'Invalid --turn-key (expected 40-hex): {self.__turn_key}')
		state_f = turns_dir / f'{self.__turn_key}.json'
		if state_f.is_symlink():
			raise ValueError(f'Turn state file must not be a symlink: {state_f}')
		if (not state_f.is_file()) or (not state_f.resolve().is_relative_to(turns_dir.resolve())):
			raise ValueError(f'Turn state file not found inside turns directory: {state_f}')
		state = dfh_read_meta(state_f)
		if 'conflict' != state.get('status') or None is not dfh_recorded(state):
			raise ValueError(f"Turn {self.__turn_key} is not an unrecorded conflict turn (status={state.get('status')})")
		raw_reqs = state.get('requests') or ()
		reqs = [x for x in raw_reqs if isinstance(x, dict) and str(x.get('id') or '').strip() and str(x.get('text') or '').strip()]
		cid = str(state.get('conversation_id') or '').strip()
		if (not cid) or (not reqs) or len(reqs) != len(raw_reqs):
			raise ValueError('Conflict turn state is missing conversation_id or exact requests')
		return (state_f, state, reqs, cid)
	# 2026-12-27 "Implement transactional ConflictStepRestorer and journal-restore-conflict CLI": https://github.com/dmitry-ai/harness/issues/1026
	# @used-by :func:`Df.Harness.lib.cli_registry_handlers.dfh_exec_journal_restore_conflict()`
	# @used-by tests/61–80/64.py::T64::t1
	# @used-by tests/61–80/64.py::T64::t10
	# @used-by tests/61–80/64.py::T64::t11
	# @used-by tests/61–80/64.py::T64::t12
	# @used-by tests/61–80/64.py::T64::t2
	# @used-by tests/61–80/64.py::T64::t3
	# @used-by tests/61–80/64.py::T64::t4
	# @used-by tests/61–80/64.py::T64::t5
	# @used-by tests/61–80/64.py::T64::t7
	# @used-by tests/61–80/64.py::T64::t8
	# @used-by tests/61–80/64.py::T64::t9
	def run(self) -> dict[str, Any]:
		if self.__dry_run:
			plan, adm, title_res = (self.__build_plan(), None, None)
		else:
			plan, adm = self.__commit_locked()
			title_res = dfh_sync_antigravity_conversation_title(self.__root, plan['native'], plan['jdir']) if self.__sync_title else None
		sib_steps = sorted({st for sib in plan['siblings'] for st in sib['steps']})
		return {'admission': adm, 'conversation': plan['conversation'], 'conversation_id': plan['conversation_id'], 'dry_run': self.__dry_run, 'journal': str(plan['jdir']), 'project_root': str(self.__root), 'sibling_steps': sib_steps, 'sibling_turn_keys': [sib['turn_key'] for sib in plan['siblings']], 'steps': list(plan['steps']), 'title_sync': title_res, 'turn_key': self.__turn_key, 'valid': True}
	# 2026-12-27 "Implement transactional ConflictStepRestorer and journal-restore-conflict CLI": https://github.com/dmitry-ai/harness/issues/1026
	# @used-by :meth:`ConflictStepRestorer.__apply_writes()`
	@staticmethod
	def __admission_path(adm: Any) -> Path | None:
		return Path(adm['file']) if isinstance(adm, dict) and isinstance(adm.get('file'), str) and adm['file'].strip() else None
	# 2026-12-27 "Implement transactional ConflictStepRestorer and journal-restore-conflict CLI": https://github.com/dmitry-ai/harness/issues/1026
	# @used-by :meth:`ConflictStepRestorer.__load_sibling_plan()`
	@classmethod
	def __build_sibling_entry(cls, sf: Path, sib_st: dict[str, Any], jdir: Path, target: Mapping[str, Any]) -> dict[str, Any] | None:
		rec = dfh_recorded(sib_st) or {}
		gf_raw = rec.get('group_file')
		src_gf = Path(gf_raw) if isinstance(gf_raw, str) and Path(gf_raw).is_file() else (target['j_state'] / 'answer-groups' / f'native-{sf.stem}.json')
		group = cls.__read_json_safe(src_gf) if src_gf.is_file() else None
		steps = [s for s in ((group or {}).get('steps') or ()) if int is type(s) and 1 <= s]
		r: dict[str, Any] | None = None
		if isinstance(group, dict) and 'complete' == group.get('status') and steps and isinstance(group.get('turn'), str) and group['turn'].strip():
			res_p = dfh_step_file(target['res_dir'], steps[0], directory=jdir)
			sib_hdr, sib_body = HeaderRenderer.extract_leading(res_p.read_bytes().decode('utf-8')) if res_p.is_file() else (None, '')
			if isinstance(sib_hdr, dict) and isinstance(sib_hdr.get('Journal'), dict) and sib_hdr['Journal'].get('Conversation') != target['conv_label']:
				new_hdr = {**sib_hdr, 'Journal': {**sib_hdr['Journal'], 'Conversation': target['conv_label']}}
				canon_gf = target['j_state'] / 'answer-groups' / f"{group['turn']}.json"
				r = {'group': group, 'group_file': canon_gf, 'new_full': HeaderRenderer(new_hdr).render() + sib_body, 'state': sib_st, 'state_file': sf, 'steps': steps, 'turn_key': sf.stem}
		return r
	# 2026-12-27 "Implement transactional ConflictStepRestorer and journal-restore-conflict CLI": https://github.com/dmitry-ai/harness/issues/1026
	# @used-by :meth:`ConflictStepRestorer.__init__()`
	@classmethod
	def __normalize_issue_urls(cls, raw: Any) -> tuple[str, ...]:
		out: list[str] = []
		for item in (raw or ()):
			url = str(item or '').strip()
			if url:
				if not cls._ISSUE_URL_RE.fullmatch(url):
					raise ValueError(f'Invalid GitHub issue URL: {url}')
				out.append(url)
		return tuple(sorted(set(out)))
	# 2026-12-27 "Implement transactional ConflictStepRestorer and journal-restore-conflict CLI": https://github.com/dmitry-ai/harness/issues/1026
	# @used-by :meth:`ConflictStepRestorer.__build_sibling_entry()`
	# @used-by :meth:`ConflictStepRestorer.__discover_lock_keys()`
	# @used-by :meth:`ConflictStepRestorer.__load_sibling_plan()`
	@staticmethod
	def __read_json_safe(path: Path) -> dict[str, Any] | None:
		try:
			r: dict[str, Any] | None = dfh_read_meta(path)
		except (OSError, ValueError):
			r = None
		return r
	# 2026-12-27 "Implement transactional ConflictStepRestorer and journal-restore-conflict CLI": https://github.com/dmitry-ai/harness/issues/1026
	# @used-by :meth:`ConflictStepRestorer.__rollback_locked()`
	@staticmethod
	def __restore_file_map(items: Mapping[Path, bytes | None]) -> None:
		for path, raw in items.items():
			path.unlink(missing_ok=True) if None is raw else dfh_replace_bytes(path, raw)
	# 2026-12-27 "Implement transactional ConflictStepRestorer and journal-restore-conflict CLI": https://github.com/dmitry-ai/harness/issues/1026
	# @used-by :meth:`ConflictStepRestorer.__apply_writes()`
	@staticmethod
	def __write_sibling_state(plan: Mapping[str, Any], sib: Mapping[str, Any], new_adm: dict[str, Any]) -> None:
		state = copy.deepcopy(sib['state'])
		canon_res = dfh_step_file(plan['res_dir'], sib['steps'][0], directory=plan['jdir'])
		new_sha, grp_sha = (dfh_digest(str(sib['new_full']).encode('utf-8')), dfh_hash(sib['group_file'].read_bytes()))
		for slot in ('prepared', 'delivery', 'journal_record'):
			rec = state.get(slot)
			if isinstance(rec, dict) and 'journal_steps' in rec:
				rec.pop('answer_prepare_receipt', None)
				rec.update({'admission': dict(new_adm), 'group_file': str(sib['group_file']), 'group_sha256': grp_sha, 'response_file': str(canon_res), 'response_sha256': new_sha})
		state['updated_at'] = dfh_now()
		dfh_replace_bytes(sib['state_file'], dfh_json(state))
	# 2026-12-27 "Implement transactional ConflictStepRestorer and journal-restore-conflict CLI": https://github.com/dmitry-ai/harness/issues/1026
	# @used-by :meth:`ConflictStepRestorer.__apply_writes()`
	@staticmethod
	def __write_target_state(plan: Mapping[str, Any], new_adm: dict[str, Any]) -> None:
		state, now_iso = (copy.deepcopy(plan['state']), dfh_now())
		prior = copy.deepcopy(state['delivery']) if isinstance(state.get('delivery'), dict) else None
		canon_res = dfh_step_file(plan['res_dir'], plan['steps'][0], directory=plan['jdir'])
		rec = {'admission': dict(new_adm), 'body_sha256': plan['body_sha256'], 'group_file': str(plan['group_file']), 'group_sha256': dfh_hash(plan['group_file'].read_bytes()), 'journal_steps': list(plan['steps']), 'recorded_at': now_iso, 'response_file': str(canon_res), 'response_sha256': dfh_digest(plan['full_text'].encode('utf-8')), 'reused_complete_journal_group': False}
		for stale_k in ('admission_failure', 'prior_verified_delivery', 'reserved_journal_steps'):
			state.pop(stale_k, None)
		if None is not prior:
			state['prior_conflict_delivery'] = prior
		deliv = {**rec, 'completion_provenance': 'conflict_step_restoration', 'final_step': (prior or {}).get('final_step'), 'preparation_verified': True, 'restored_at': now_iso, 'restored_from_conflict': True, 'source_file': (prior or {}).get('source_file'), 'verified': True, 'verified_at': now_iso}
		rc = {'checked_at': now_iso, 'detail': 'Restored from released_conflict via journal-restore-conflict', 'restored_from_conflict': True, 'verified': True}
		state.update({'delivery': deliv, 'journal_record': dict(rec), 'prepared': dict(rec), 'readiness_check': rc, 'recovered_after_delivery': True, 'status': 'delivered', 'updated_at': now_iso})
		dfh_replace_bytes(plan['state_file'], dfh_json(state))