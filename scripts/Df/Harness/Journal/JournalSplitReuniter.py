# 2027-01-01 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any
from Df.Harness.Meta.HeaderRenderer import HeaderRenderer
from Df.Harness.lib.admission_ops import dfh_admission_binding, dfh_capture_admission, dfh_require_current_admission
from Df.Harness.lib.completion_checks import dfh_intermediate_or_language_issues
from Df.Harness.lib.completion_core import dfh_conversation_journal_steps, dfh_format_conversation_journal_title, dfh_hash, dfh_journal_dir, dfh_journal_lock, dfh_json, dfh_now, dfh_read_meta, dfh_recorded, dfh_sync_antigravity_conversation_title, dfh_turn_lock, dfh_turns_folder
from Df.Harness.lib.journal_core import TURN_RESERVATIONS_FILE, dfh_digest, dfh_journal_pair_dirs, dfh_same_journal_identity, dfh_state_dir, dfh_step_file
from Df.Harness.lib.journal_integrity_ops import dfh_acknowledged_sequence_gaps
from Df.Harness.lib.journal_records import dfh_completed_request_group_index, dfh_get_existing_step_ids
from Df.Harness.lib.journal_reservations import dfh_is_released_conflict, dfh_iter_turn_reservations, dfh_prune_turn_reservations_locked
from Df.Harness.lib.journal_sync_ops import dfh_rebuild_pending_index
from Df.Harness.lib.path_resolve import dfh_load_registry
from Df.Harness.lib.path_schema import dfh_canonicalize_root_dir
from Df.Harness.lib.storage import dfh_data_dir_for, dfh_locked, dfh_replace_bytes
from agent_tools.metadata import build_journal_metadata
import contextlib
import copy
import json
import re
import uuid
# 2027-01-01
# "Implement transactional journal-reunite-turn command for split turns":
# https://github.com/dmitry-ai/harness/issues/1613
class JournalSplitReuniter:
	_HEADER_ORDER = ('Time', 'Project', 'Journal', 'Agent', 'Clarifications', 'Issues', 'Lite Override', 'Aspect Policy', 'Artifacts', 'Trace')
	_HDR_TIME_RE = re.compile(r'^(\d{4}-\d{2}-\d{2})\s+(\d{2}:\d{2}:\d{2})\s+UTC([+-])(\d{1,2})(?::(\d{2}))?$')
	_ISSUE_URL_RE = re.compile(r'^https://github\.com/[^/\s]+/[^/\s]+/issues/\d+$')
	_KEY_RE = re.compile(r'^[0-9a-f]{40}$')
	# 2027-01-01
	# "Implement transactional journal-reunite-turn command for split turns":
	# https://github.com/dmitry-ai/harness/issues/1613
	# @used-by :meth:`Df.Harness.Journal.JournalCli.JournalCli.exec_reunite()`
	# @used-by tests/241–260/243.py::T243::_seed_all
	# @used-by tests/241–260/243.py::T243::t1
	# @used-by tests/241–260/243.py::T243::t2
	# @used-by tests/241–260/243.py::T243::t3
	# @used-by tests/241–260/243.py::T243::t4
	# @used-by tests/241–260/243.py::T243::t6
	# @used-by tests/241–260/243.py::T243::t7
	# @used-by tests/241–260/243.py::T243::t8
	def __init__(self, project_root: str | Path, target_key: str, absorb_keys: Sequence[str], options: Mapping[str, Any] | None=None) -> None:
		opts = dict(options or {})
		self.__root = dfh_canonicalize_root_dir(project_root, dfh_load_registry())
		self.__target_key, self.__absorb_keys = (str(target_key or '').strip(), tuple((str(k or '').strip() for k in (absorb_keys or ()))))
		self.__journal_directory, self.__response_text, self.__source_body_step = (opts.get('journal_directory'), opts.get('response_text'), opts.get('source_body_step'))
		self.__issues_created, self.__issues_closed = (self.__normalize_issue_urls(opts.get('issues_created')), self.__normalize_issue_urls(opts.get('issues_closed')))
		self.__dry_run, self.__sync_title = (bool(opts.get('dry_run', False)), bool(opts.get('sync_title', False)))
	# 2027-01-01
	# "Implement transactional journal-reunite-turn command for split turns":
	# https://github.com/dmitry-ai/harness/issues/1613
	# @used-by :meth:`JournalSplitReuniter.__execute_locked_plan()`
	def __apply_writes(self, plan: Mapping[str, Any], created: list[Path]) -> tuple[dict[str, Any], list[Path]]:
		adm = self.__capture_admission(plan, created)
		self.__write_journal_group(plan, adm)
		self.__write_target_state(plan, adm)
		old_adms: list[Path] = []
		for frag in plan['absorbed']:
			frag['state_file'].unlink(missing_ok=True)
			adm_f = frag['group'].get('admission')
			if isinstance(adm_f, dict) and isinstance(adm_f.get('file'), str) and adm_f['file'].strip():
				old_adms.append(Path(adm_f['file']))
		dfh_rebuild_pending_index(self.__root, folder_fn=dfh_turns_folder, read_fn=dfh_read_meta)
		return (adm, old_adms)
	# 2027-01-01
	# "Implement transactional journal-reunite-turn command for split turns":
	# https://github.com/dmitry-ai/harness/issues/1613
	# @used-by :meth:`JournalSplitReuniter.__commit_locked()`
	# @used-by :meth:`JournalSplitReuniter.run()`
	def __build_plan(self) -> dict[str, Any]:
		turns_dir = dfh_turns_folder(self.__root)
		tgt = self.__validate_target(turns_dir)
		absorbed = self.__validate_absorbed(turns_dir, tgt)
		self.__validate_contiguity(turns_dir, tgt, absorbed)
		steps, reqs = ([*tgt['steps'], *(st for f in absorbed for st in f['steps'])], [*tgt['reqs'], *(r for f in absorbed for r in f['reqs'])])
		if len(set(steps)) != len(steps) or len({str(r['id']) for r in reqs}) != len(reqs):
			raise ValueError('Step or request_id collision detected across target and absorbed turns')
		body, res_at, extra_issues = self.__resolve_body_and_meta(tgt, absorbed, reqs)
		hdr, conv_label, native = self.__build_unified_header(tgt, absorbed, {'extra_issues': extra_issues, 'reqs': reqs, 'res_at': res_at, 'steps': steps})
		return {'absorbed': absorbed, 'body': body, 'body_sha256': dfh_hash(body.encode('utf-8')), 'conversation': conv_label, 'conversation_id': tgt['cid'], 'full_text': HeaderRenderer(hdr).render() + body, 'group_file': tgt['group_file'], 'header': hdr, 'j_state': tgt['j_state'], 'jdir': tgt['jdir'], 'native': native, 'req_dir': tgt['req_dir'], 'req_ids': [str(r['id']) for r in reqs], 'req_texts': [str(r['text']) for r in reqs], 'reqs': reqs, 'res_dir': tgt['res_dir'], 'state': tgt['state'], 'state_file': tgt['state_file'], 'steps': steps}
	# 2027-01-01
	# "Implement transactional journal-reunite-turn command for split turns":
	# https://github.com/dmitry-ai/harness/issues/1613
	# @used-by :meth:`JournalSplitReuniter.__build_plan()`
	def __build_unified_header(self, tgt: Mapping[str, Any], absorbed: Sequence[Mapping[str, Any]], meta: Mapping[str, Any]) -> tuple[dict[str, Any], str, dict[str, Any]]:
		jdir, last_deliv = (tgt['jdir'], absorbed[-1]['state'].get('delivery') or {})
		src_raw = str(tgt['native'].get('source_file') or last_deliv.get('source_file') or '').strip()
		has_src = bool(src_raw) and Path(src_raw).is_file()
		native = {**tgt['native'], 'source_file': src_raw if has_src else ''}
		turn = {'final_step': last_deliv.get('final_step'), 'requests': meta['reqs'], 'start_step': tgt['state'].get('native_start_step'), 'turn_id': tgt['state'].get('native_turn_id')}
		conv_steps = sorted(set(dfh_conversation_journal_steps(self.__root, jdir, tgt['cid'])) | set(meta['steps']))
		hdr = build_journal_metadata(self.__root, native, turn, journal_dir=jdir, steps=meta['steps'], turn_key=self.__target_key, turn_state_path=tgt['state_file'], group_file=tgt['group_file'], conversation_steps=conv_steps, request_at=None if has_src else tgt['state'].get('created_at'), response_at=meta['res_at'])
		merged = self.__merge_issues(hdr, meta['extra_issues'])
		return (merged, str((merged.get('Journal') or {}).get('Conversation') or dfh_format_conversation_journal_title(conv_steps)), native)
	# 2027-01-01
	# "Implement transactional journal-reunite-turn command for split turns":
	# https://github.com/dmitry-ai/harness/issues/1613
	# @used-by :meth:`JournalSplitReuniter.__apply_writes()`
	def __capture_admission(self, plan: Mapping[str, Any], created: list[Path]) -> dict[str, Any]:
		jdir, reqs, full_text = (plan['jdir'], list(plan['req_texts']), str(plan['full_text']))
		ident = dfh_admission_binding(jdir, reqs, full_text, f'native-{self.__target_key}', list(plan['req_ids']))
		adm_roots = [jdir] if jdir.is_relative_to(self.__root) else [self.__root, jdir]
		pre_adm = {p.resolve() for base in adm_roots if (d := dfh_data_dir_for(base) / 'publication-admissions').is_dir() for p in d.glob('*.json')}
		cap = dfh_capture_admission(adm_roots, reqs, full_text, ident, extra_fields={'absorbed_turn_keys': [f['turn_key'] for f in plan['absorbed']], 'conflict_step_restoration': True, 'split_turn_reunification': True, 'turn_key': self.__target_key})
		if (new_p := Path(cap.reference['file']).resolve()) not in pre_adm:
			created.append(new_p)
		return dict(dfh_require_current_admission(cap, ident))
	# 2027-01-01
	# "Implement transactional journal-reunite-turn command for split turns":
	# https://github.com/dmitry-ai/harness/issues/1613
	# @used-by :meth:`JournalSplitReuniter.run()`
	def __commit_locked(self) -> tuple[dict[str, Any], dict[str, Any]]:
		self.__validate_key_list()
		turns_dir = dfh_turns_folder(self.__root)
		with contextlib.ExitStack() as stack:
			stack.enter_context(dfh_locked(dfh_journal_lock(self.__root)))
			for tk in sorted({self.__target_key, *self.__absorb_keys}):
				stack.enter_context(dfh_locked(dfh_turn_lock(self.__root, tk)))
			_, st = self.__validate_turn_file(turns_dir, self.__target_key)
			jdir = dfh_journal_dir(self.__root, self.__journal_directory or st.get('journal')).resolve()
			stack.enter_context(dfh_locked(dfh_state_dir(jdir) / 'writer.lock'))
			r = self.__execute_locked_plan(self.__build_plan())
		return r
	# 2027-01-01
	# "Implement transactional journal-reunite-turn command for split turns":
	# https://github.com/dmitry-ai/harness/issues/1613
	# @used-by :meth:`JournalSplitReuniter.__commit_locked()`
	def __execute_locked_plan(self, plan: Mapping[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
		snaps, created = (self.__collect_snapshots(plan), [])
		try:
			adm, old_adms = self.__apply_writes(plan, created)
		except BaseException:
			self.__rollback_locked(snaps, created)
			raise
		keep = {Path(adm['file']).resolve(), *(p.resolve() for p in created)}
		for old_p in old_adms:
			if old_p.is_file() and old_p.resolve() not in keep:
				old_p.unlink(missing_ok=True)
		return (plan, adm)
	# 2027-01-01
	# "Implement transactional journal-reunite-turn command for split turns":
	# https://github.com/dmitry-ai/harness/issues/1613
	# @used-by :meth:`JournalSplitReuniter.__build_unified_header()`
	def __merge_issues(self, hdr: Mapping[str, Any], extra: Mapping[str, list[str]]) -> dict[str, Any]:
		issues = self.__merge_issue_maps((hdr.get('Issues') or {}, extra, {'Closed': list(self.__issues_closed), 'Created': list(self.__issues_created)}))
		ordered = {k: sorted(issues[k]) for k in ('Created', 'Edited', 'Commented', 'Closed', *sorted(issues)) if k in issues and issues[k]}
		merged = {**hdr, 'Issues': ordered} if ordered else dict(hdr)
		return {k: merged[k] for k in (*self._HEADER_ORDER, *merged) if k in merged} if ordered else merged
	# 2027-01-01
	# "Implement transactional journal-reunite-turn command for split turns":
	# https://github.com/dmitry-ai/harness/issues/1613
	# @used-by :meth:`JournalSplitReuniter.__build_plan()`
	def __resolve_body_and_meta(self, tgt: Mapping[str, Any], absorbed: Sequence[Mapping[str, Any]], reqs: list[dict[str, Any]]) -> tuple[str, str, dict[str, list[str]]]:
		if None is not self.__response_text and None is not self.__source_body_step:
			raise ValueError('response_text and source_body_step are mutually exclusive')
		abs_steps = [st for f in absorbed for st in f['steps']]
		src_step = abs_steps[-1] if None is self.__source_body_step else int(self.__source_body_step)
		if None is self.__response_text and src_step not in abs_steps:
			raise ValueError(f'source_body_step {src_step} is not in absorbed steps {abs_steps}')
		raw_body = self.__response_text if None is not self.__response_text else dfh_step_file(tgt['res_dir'], src_step, directory=tgt['jdir']).read_bytes().decode('utf-8')
		body = HeaderRenderer.strip_leading(str(raw_body))
		if not body.strip():
			raise ValueError('Reunited response body must not be empty')
		if (errs := dfh_intermediate_or_language_issues(reqs, body)):
			raise ValueError('; '.join(errs))
		res_at, extra_issues = self.__extract_absorbed_meta(tgt['jdir'], tgt['res_dir'], absorbed)
		return (body, res_at, extra_issues)
	# 2027-01-01
	# "Implement transactional journal-reunite-turn command for split turns":
	# https://github.com/dmitry-ai/harness/issues/1613
	# @used-by :meth:`JournalSplitReuniter.__execute_locked_plan()`
	def __rollback_locked(self, snaps: Mapping[str, Mapping[Path, bytes | None]], created: Sequence[Path]) -> None:
		self.__restore_file_map(snaps['turns'])
		for path in created:
			path.unlink(missing_ok=True)
		self.__restore_file_map(snaps['journal'])
		dfh_rebuild_pending_index(self.__root, folder_fn=dfh_turns_folder, read_fn=dfh_read_meta)
	# 2027-01-01
	# "Implement transactional journal-reunite-turn command for split turns":
	# https://github.com/dmitry-ai/harness/issues/1613
	# @used-by :meth:`JournalSplitReuniter.__build_plan()`
	def __validate_absorbed(self, turns_dir: Path, tgt: Mapping[str, Any]) -> list[dict[str, Any]]:
		jdir, j_state, cid_low, frags = (tgt['jdir'], tgt['j_state'], tgt['cid'].lower(), [])
		for key in self.__absorb_keys:
			sf, st = self.__validate_turn_file(turns_dir, key)
			if 'delivered' != st.get('status') or str(st.get('conversation_id') or '').strip().lower() != cid_low or 'antigravity' != str(st.get('platform') or '').strip().lower():
				raise ValueError(f'Absorbed turn {key} must be a delivered antigravity turn of conversation {tgt["cid"]}')
			if (st.get('journal') and (not dfh_same_journal_identity(st.get('journal'), jdir))) or int is not type(start_s := st.get('native_start_step')):
				raise ValueError(f'Absorbed turn {key} has mismatched journal or missing integer native_start_step')
			gf = j_state / 'answer-groups' / f'native-{key}.json'
			group, steps = self.__validate_absorbed_group(gf, st, jdir, j_state)
			frags.append({'group': group, 'group_file': gf, 'reqs': self.__extract_reqs(st, key), 'start_step': start_s, 'state': st, 'state_file': sf, 'steps': steps, 'turn_key': key})
		frags.sort(key=lambda item: (item['start_step'], item['steps'][0]))
		return frags
	# 2027-01-01
	# "Implement transactional journal-reunite-turn command for split turns":
	# https://github.com/dmitry-ai/harness/issues/1613
	# @used-by :meth:`JournalSplitReuniter.__build_plan()`
	def __validate_contiguity(self, turns_dir: Path, tgt: Mapping[str, Any], absorbed: Sequence[Mapping[str, Any]]) -> None:
		if int is not type(t_start := tgt['state'].get('native_start_step')):
			raise ValueError(f'Target turn {self.__target_key} is missing integer native_start_step')
		starts = [f['start_step'] for f in absorbed]
		if starts[0] <= t_start or any((starts[i] <= starts[i - 1] for i in range(1, len(starts)))):
			raise ValueError('Absorbed turns must follow target native_start_step in strictly ascending order')
		seen, cid_low, max_start = ({self.__target_key, *self.__absorb_keys}, tgt['cid'].lower(), starts[-1])
		for sf in sorted(turns_dir.glob('*.json')):
			if sf.stem in seen or (not self._KEY_RE.fullmatch(sf.stem)) or sf.is_symlink():
				continue
			other = self.__read_json_safe(sf)
			if isinstance(other, dict) and str(other.get('conversation_id') or '').strip().lower() == cid_low and int is type(os_s := other.get('native_start_step')) and t_start < os_s < max_start:
				raise ValueError(f'Intervening unabsorbed turn {sf.stem} (start_step={os_s}) blocks contiguous reunification')
	# 2027-01-01
	# "Implement transactional journal-reunite-turn command for split turns":
	# https://github.com/dmitry-ai/harness/issues/1613
	# @used-by :meth:`JournalSplitReuniter.__commit_locked()`
	# @used-by :meth:`JournalSplitReuniter.__validate_target()`
	def __validate_key_list(self) -> None:
		if (not self._KEY_RE.fullmatch(self.__target_key)) or (not self.__absorb_keys) or len(set(self.__absorb_keys)) != len(self.__absorb_keys) or self.__target_key in self.__absorb_keys or any((not self._KEY_RE.fullmatch(k) for k in self.__absorb_keys)):
			raise ValueError('Valid 40-hex --target-key and non-empty unique distinct --absorb-key list required')
	# 2027-01-01
	# "Implement transactional journal-reunite-turn command for split turns":
	# https://github.com/dmitry-ai/harness/issues/1613
	# @used-by :meth:`JournalSplitReuniter.__build_plan()`
	def __validate_target(self, turns_dir: Path) -> dict[str, Any]:
		self.__validate_key_list()
		sf, st = self.__validate_turn_file(turns_dir, self.__target_key)
		plat, cid = (str(st.get('platform') or '').strip().lower(), str(st.get('conversation_id') or '').strip())
		if 'conflict' != st.get('status') or None is not dfh_recorded(st) or (not cid):
			raise ValueError(f'Target turn {self.__target_key} must be an unrecorded conflict turn with conversation_id')
		if 'antigravity' != plat:
			raise ValueError(f'JournalSplitReuniter only supports antigravity turns (got {plat!r})')
		reqs = self.__extract_reqs(st, self.__target_key)
		jdir = dfh_journal_dir(self.__root, self.__journal_directory or st.get('journal')).resolve()
		if st.get('journal') and None is not self.__journal_directory and (not dfh_same_journal_identity(st.get('journal'), jdir)):
			raise ValueError('Explicit --journal differs from target turn journal binding')
		steps, j_state, group_f = self.__validate_target_reservation(jdir, reqs)
		req_dir, res_dir = dfh_journal_pair_dirs(jdir)
		src_raw = str((st.get('delivery') or {}).get('source_file') or '').strip()
		native = {'conversation_id': cid, 'native_backend': st.get('native_backend'), 'platform': plat, 'primary': True, 'source_file': src_raw if bool(src_raw) and Path(src_raw).is_file() else ''}
		return {'cid': cid, 'group_file': group_f, 'j_state': j_state, 'jdir': jdir, 'native': native, 'req_dir': req_dir, 'reqs': reqs, 'res_dir': res_dir, 'state': st, 'state_file': sf, 'steps': steps}
	# 2027-01-01
	# "Implement transactional journal-reunite-turn command for split turns":
	# https://github.com/dmitry-ai/harness/issues/1613
	# @used-by :meth:`JournalSplitReuniter.__validate_target()`
	def __validate_target_reservation(self, jdir: Path, reqs: list[dict[str, Any]]) -> tuple[list[int], Path, Path]:
		all_res = dfh_iter_turn_reservations(jdir, include_released=True)
		if not dfh_is_released_conflict(entry := all_res.get(self.__target_key)):
			raise ValueError(f'Target turn {self.__target_key} has no released_conflict reservation')
		req_ids, steps = ([str(r['id']) for r in reqs], [s for s in (entry.get('steps') or ()) if int is type(s) and 1 <= s])
		if len(steps) != len(reqs) or len(set(steps)) != len(steps) or (entry.get('request_ids') and list(entry['request_ids']) != req_ids):
			raise ValueError('Released conflict reservation steps or request_ids do not match target requests')
		j_state = dfh_state_dir(jdir)
		if any(((j_state / f'{st_num}.json').exists() for st_num in steps)):
			raise ValueError(f'Target steps {steps} have a lingering pending reservation receipt')
		other_active = {s for k, e in all_res.items() if k != self.__target_key and (not dfh_is_released_conflict(e)) for s in (e.get('steps') or ()) if int is type(s) and 1 <= s}
		blocked = dfh_get_existing_step_ids(jdir) | dfh_acknowledged_sequence_gaps(jdir) | other_active
		group_f = j_state / 'answer-groups' / f'native-{self.__target_key}.json'
		if (set(steps) & blocked) or (set(req_ids) & set(dfh_completed_request_group_index(jdir))) or group_f.exists():
			raise ValueError(f'Target conflict steps {steps} or request_ids are already occupied or committed')
		return (steps, j_state, group_f)
	# 2027-01-01
	# "Implement transactional journal-reunite-turn command for split turns":
	# https://github.com/dmitry-ai/harness/issues/1613
	# @used-by :meth:`JournalSplitReuniter.__apply_writes()`
	def __write_journal_group(self, plan: Mapping[str, Any], adm: Mapping[str, Any]) -> None:
		jdir, req_dir, res_dir, full_bytes = (plan['jdir'], plan['req_dir'], plan['res_dir'], str(plan['full_text']).encode('utf-8'))
		group = {'admission': dict(adm), 'journal': str(jdir), 'request_ids': list(plan['req_ids']), 'requests': list(plan['req_texts']), 'response_sha256': dfh_digest(full_bytes), 'status': 'complete', 'steps': list(plan['steps']), 'tokens': [uuid.uuid4().hex for _ in plan['steps']], 'turn': f"native-{plan['state']['key']}", 'version': 1}
		dfh_replace_bytes(plan['group_file'], json.dumps(group, ensure_ascii=False, indent=2).encode('utf-8'))
		for st, req_txt in zip(plan['steps'], plan['req_texts']):
			dfh_replace_bytes(dfh_step_file(req_dir, st, directory=jdir), req_txt.encode('utf-8'))
			dfh_replace_bytes(dfh_step_file(res_dir, st, directory=jdir), full_bytes)
		for frag in plan['absorbed']:
			frag['group_file'].unlink(missing_ok=True)
		dfh_prune_turn_reservations_locked(jdir, self.__target_key, set(plan['req_ids']), set(plan['steps']))
	# 2027-01-01
	# "Implement transactional journal-reunite-turn command for split turns":
	# https://github.com/dmitry-ai/harness/issues/1613
	# @used-by :meth:`JournalSplitReuniter.__apply_writes()`
	def __write_target_state(self, plan: Mapping[str, Any], adm: Mapping[str, Any]) -> None:
		state, now_iso = (copy.deepcopy(plan['state']), dfh_now())
		prior = copy.deepcopy(state['delivery']) if isinstance(state.get('delivery'), dict) else None
		last_d = plan['absorbed'][-1]['state'].get('delivery') or {}
		rec = {'admission': dict(adm), 'body_sha256': plan['body_sha256'], 'group_file': str(plan['group_file']), 'group_sha256': dfh_hash(plan['group_file'].read_bytes()), 'journal_steps': list(plan['steps']), 'recorded_at': now_iso, 'response_file': str(dfh_step_file(plan['res_dir'], plan['steps'][0], directory=plan['jdir'])), 'response_sha256': dfh_digest(str(plan['full_text']).encode('utf-8')), 'reused_complete_journal_group': False}
		for stale_k in ('admission_failure', 'prior_verified_delivery', 'reserved_journal_steps'):
			state.pop(stale_k, None)
		if None is not prior:
			state['prior_conflict_delivery'] = prior
		src_file, final_step = (last_d.get('source_file') or (prior or {}).get('source_file'), last_d.get('final_step') if None is not last_d.get('final_step') else (prior or {}).get('final_step'))
		deliv = {**rec, 'completion_provenance': 'conflict_step_restoration', 'completion_step': final_step, 'delivered_completed_at': last_d.get('delivered_completed_at'), 'final_step': final_step, 'native_response_sha256': last_d.get('native_response_sha256') or plan['body_sha256'], 'preparation_verified': True, 'restored_at': now_iso, 'restored_from_conflict': True, 'source_file': src_file, 'verified': True, 'verified_at': now_iso}
		rc = {'checked_at': now_iso, 'detail': 'Reunited split turn via journal-reunite-turn', 'restored_from_conflict': True, 'verified': True}
		state.update({'delivery': deliv, 'journal_record': dict(rec), 'prepared': dict(rec), 'readiness_check': rc, 'recovered_after_delivery': True, 'requests': copy.deepcopy(plan['reqs']), 'reunited_from_turn_keys': [f['turn_key'] for f in plan['absorbed']], 'status': 'delivered', 'updated_at': now_iso})
		dfh_replace_bytes(plan['state_file'], dfh_json(state))
	# 2027-01-01
	# "Implement transactional journal-reunite-turn command for split turns":
	# https://github.com/dmitry-ai/harness/issues/1613
	# @used-by :meth:`Df.Harness.Journal.JournalCli.JournalCli.exec_reunite()`
	# @used-by tests/241–260/243.py::T243::_seed_all
	# @used-by tests/241–260/243.py::T243::t1
	# @used-by tests/241–260/243.py::T243::t2
	# @used-by tests/241–260/243.py::T243::t3
	# @used-by tests/241–260/243.py::T243::t4
	# @used-by tests/241–260/243.py::T243::t6
	# @used-by tests/241–260/243.py::T243::t7
	# @used-by tests/241–260/243.py::T243::t8
	def run(self) -> dict[str, Any]:
		if self.__dry_run:
			plan, adm, title_res = (self.__build_plan(), None, None)
		else:
			plan, adm = self.__commit_locked()
			title_res = dfh_sync_antigravity_conversation_title(self.__root, plan['native'], plan['jdir']) if self.__sync_title else None
		return {'absorbed_turn_keys': [f['turn_key'] for f in plan['absorbed']], 'admission': adm, 'conversation': plan['conversation'], 'conversation_id': plan['conversation_id'], 'dry_run': self.__dry_run, 'journal': str(plan['jdir']), 'project_root': str(self.__root), 'steps': list(plan['steps']), 'title_sync': title_res, 'turn_key': self.__target_key, 'valid': True}
	# 2027-01-01
	# "Implement transactional journal-reunite-turn command for split turns":
	# https://github.com/dmitry-ai/harness/issues/1613
	# @used-by :meth:`JournalSplitReuniter.__execute_locked_plan()`
	@staticmethod
	def __collect_snapshots(plan: Mapping[str, Any]) -> dict[str, dict[Path, bytes | None]]:
		jdir, req_dir, res_dir, j_state = (plan['jdir'], plan['req_dir'], plan['res_dir'], plan['j_state'])
		turn_ps = [plan['state_file'], *(f['state_file'] for f in plan['absorbed'])]
		j_ps = [j_state / TURN_RESERVATIONS_FILE, plan['group_file'], *(f['group_file'] for f in plan['absorbed']), *(p for st in plan['steps'] for p in (dfh_step_file(req_dir, st, directory=jdir), dfh_step_file(res_dir, st, directory=jdir)))]
		snap = lambda ps: {p: p.read_bytes() if p.exists() else None for p in dict.fromkeys(ps)}
		return {'journal': snap(j_ps), 'turns': snap(turn_ps)}
	# 2027-01-01
	# "Implement transactional journal-reunite-turn command for split turns":
	# https://github.com/dmitry-ai/harness/issues/1613
	# @used-by :meth:`JournalSplitReuniter.__resolve_body_and_meta()`
	@classmethod
	def __extract_absorbed_meta(cls, jdir: Path, res_dir: Path, absorbed: Sequence[Mapping[str, Any]]) -> tuple[str, dict[str, list[str]]]:
		hdrs = [hdr if isinstance(hdr := (HeaderRenderer.extract_leading(res_p.read_bytes().decode('utf-8'))[0] if (res_p := dfh_step_file(res_dir, frag['steps'][-1], directory=jdir)).is_file() else None), dict) else None for frag in absorbed]
		issues = cls.__merge_issue_maps([h.get('Issues') or {} for h in hdrs if isinstance(h, dict)])
		last_hdr, last_d = (hdrs[-1], absorbed[-1]['state'].get('delivery') or {})
		last_time = cls.__normalize_response_time((last_hdr.get('Time') or {}).get('Response')) if isinstance(last_hdr, dict) else None
		eff_res = last_time or cls.__normalize_response_time(last_d.get('delivered_completed_at')) or cls.__normalize_response_time(last_d.get('recorded_at'))
		if not eff_res:
			raise ValueError('Unable to resolve historical response_at timestamp from final absorbed fragment')
		return (eff_res, {k: sorted(v) for k, v in issues.items() if v})
	# 2027-01-01
	# "Implement transactional journal-reunite-turn command for split turns":
	# https://github.com/dmitry-ai/harness/issues/1613
	# @used-by :meth:`JournalSplitReuniter.__validate_absorbed()`
	# @used-by :meth:`JournalSplitReuniter.__validate_target()`
	@staticmethod
	def __extract_reqs(state: Mapping[str, Any], key: str) -> list[dict[str, Any]]:
		raw = state.get('requests') or ()
		reqs = [x for x in raw if isinstance(x, dict) and str(x.get('id') or '').strip() and str(x.get('text') or '').strip()]
		if (not reqs) or len(reqs) != len(raw):
			raise ValueError(f'Turn {key} is missing exact requests')
		return reqs
	# 2027-01-01
	# "Implement transactional journal-reunite-turn command for split turns":
	# https://github.com/dmitry-ai/harness/issues/1613
	# @used-by :meth:`JournalSplitReuniter.__extract_absorbed_meta()`
	# @used-by :meth:`JournalSplitReuniter.__merge_issues()`
	@staticmethod
	def __merge_issue_maps(sources: Sequence[Mapping[str, Any]]) -> dict[str, set[str]]:
		out: dict[str, set[str]] = {}
		for src in sources:
			for k, vals in src.items():
				if isinstance(vals, list):
					out.setdefault(str(k), set()).update((str(v) for v in vals if isinstance(v, str) and v.strip()))
		return out
	# 2027-01-01
	# "Implement transactional journal-reunite-turn command for split turns":
	# https://github.com/dmitry-ai/harness/issues/1613
	# @used-by :meth:`JournalSplitReuniter.__init__()`
	@classmethod
	def __normalize_issue_urls(cls, raw: Any) -> tuple[str, ...]:
		urls = [u for item in (raw or ()) if (u := str(item or '').strip())]
		if any((not cls._ISSUE_URL_RE.fullmatch(u) for u in urls)):
			raise ValueError('Invalid GitHub issue URL in --issues-created/--issues-closed')
		return tuple(sorted(set(urls)))
	# 2027-01-01
	# "Implement transactional journal-reunite-turn command for split turns":
	# https://github.com/dmitry-ai/harness/issues/1613
	# @used-by :meth:`JournalSplitReuniter.__extract_absorbed_meta()`
	@classmethod
	def __normalize_response_time(cls, raw: Any) -> str | None:
		txt = str(raw or '').strip() if isinstance(raw, str) else ''
		if not txt:
			r: str | None = None
		elif None is not (m := cls._HDR_TIME_RE.fullmatch(txt)):
			r = f'{m.group(1)}T{m.group(2)}{m.group(3)}{int(m.group(4)):02d}:{m.group(5) or "00"}'
		else:
			r = txt
		return r
	# 2027-01-01
	# "Implement transactional journal-reunite-turn command for split turns":
	# https://github.com/dmitry-ai/harness/issues/1613
	# @used-by :meth:`JournalSplitReuniter.__validate_contiguity()`
	@staticmethod
	def __read_json_safe(path: Path) -> dict[str, Any] | None:
		try:
			r: dict[str, Any] | None = dfh_read_meta(path)
		except (OSError, ValueError):
			r = None
		return r
	# 2027-01-01
	# "Implement transactional journal-reunite-turn command for split turns":
	# https://github.com/dmitry-ai/harness/issues/1613
	# @used-by :meth:`JournalSplitReuniter.__rollback_locked()`
	@staticmethod
	def __restore_file_map(items: Mapping[Path, bytes | None]) -> None:
		for path, raw in items.items():
			path.unlink(missing_ok=True) if None is raw else dfh_replace_bytes(path, raw)
	# 2027-01-01
	# "Implement transactional journal-reunite-turn command for split turns":
	# https://github.com/dmitry-ai/harness/issues/1613
	# @used-by :meth:`JournalSplitReuniter.__validate_absorbed()`
	@staticmethod
	def __validate_absorbed_group(gf: Path, state: Mapping[str, Any], jdir: Path, j_state: Path) -> tuple[dict[str, Any], list[int]]:
		if gf.is_symlink() or (not gf.is_file()):
			raise ValueError(f'Absorbed answer group file not found: {gf}')
		group = dfh_read_meta(gf)
		raw_steps, reqs = (group.get('steps') or (), state.get('requests') or ())
		steps, rids = ([s for s in raw_steps if int is type(s) and 1 <= s], [str(r['id']) for r in reqs if isinstance(r, dict) and r.get('id')])
		if 'complete' != group.get('status') or (not dfh_same_journal_identity(group.get('journal'), jdir)) or len(steps) != len(raw_steps) or len(steps) != len(reqs) or group.get('request_ids') != rids:
			raise ValueError(f'Absorbed answer group {gf} is incomplete or mismatched')
		if any(((j_state / f'{st_num}.json').exists() for st_num in steps)):
			raise ValueError(f'Absorbed steps {steps} have a lingering pending reservation receipt')
		return (group, steps)
	# 2027-01-01
	# "Implement transactional journal-reunite-turn command for split turns":
	# https://github.com/dmitry-ai/harness/issues/1613
	# @used-by :meth:`JournalSplitReuniter.__commit_locked()`
	# @used-by :meth:`JournalSplitReuniter.__validate_absorbed()`
	# @used-by :meth:`JournalSplitReuniter.__validate_target()`
	@staticmethod
	def __validate_turn_file(turns_dir: Path, key: str) -> tuple[Path, dict[str, Any]]:
		sf = turns_dir / f'{key}.json'
		if sf.is_symlink() or (not sf.is_file()) or (not sf.resolve().is_relative_to(turns_dir.resolve())):
			raise ValueError(f'Turn state file invalid or missing inside turns directory: {sf}')
		return (sf, dfh_read_meta(sf))