# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping
from pathlib import Path
from typing import Any
from Df.Harness.Meta.HeaderRenderer import HeaderRenderer
from Df.Harness.lib.artifact_envelope_ops import dfh_response_bodies_match
from Df.Harness.lib.journal_core import dfh_iter_side_step_files, dfh_journal_pair_dirs, dfh_norm_journal_text, dfh_state_dir, dfh_step_file
from Df.Harness.lib.journal_records import dfh_iter_answer_group_records
from Df.Harness.lib.journal_reservations import dfh_is_released_conflict
# 2026-12-27 "Preserve released conflict steps in titles and delivered partial groups in JournalReconciler": https://github.com/dmitry-ai/harness/issues/1014
class ConflictReconcileCompatibility:
	# 2026-12-27 "Preserve released conflict steps in titles and delivered partial groups in JournalReconciler": https://github.com/dmitry-ai/harness/issues/1014
	# @used-by :meth:`ConflictReconcileCompatibility.__filter_released_steps()`
	@classmethod
	def __collect_blocked_and_committed(cls, jdir: Path, iter_groups_fn: Any) -> tuple[set[int], set[str]]:
		from Df.Harness.lib.journal_integrity_ops import dfh_acknowledged_sequence_gaps
		blocked: set[int] = set(dfh_acknowledged_sequence_gaps(jdir)) | cls.__existing_step_ids_resilient(jdir)
		committed_rids: set[str] = set()
		for _, group in iter_groups_fn(jdir, ignore_errors=True):
			blocked.update(cls.__positive_steps(group.get('steps')))
			if 'complete' == group.get('status'):
				committed_rids.update((rid for rid in (group.get('request_ids') or ()) if isinstance(rid, str) and rid))
		return (blocked, committed_rids)
	# 2026-12-27 "Preserve released conflict steps in titles and delivered partial groups in JournalReconciler": https://github.com/dmitry-ai/harness/issues/1014
	# @used-by :meth:`ConflictReconcileCompatibility.__collect_blocked_and_committed()`
	@staticmethod
	def __existing_step_ids_resilient(jdir: Path) -> set[int]:
		req_dir, res_dir = dfh_journal_pair_dirs(jdir)
		ids = {st for side in (req_dir, res_dir) for st, _ in dfh_iter_side_step_files(side)}
		s_dir = dfh_state_dir(jdir)
		if s_dir.is_dir():
			ids.update((int(p.stem) for p in s_dir.glob('*.json') if p.stem.isascii() and p.stem.isdigit() and 1 <= int(p.stem)))
		return ids
	# 2026-12-27 "Preserve released conflict steps in titles and delivered partial groups in JournalReconciler": https://github.com/dmitry-ai/harness/issues/1014
	# @used-by :meth:`ConflictReconcileCompatibility.collect_reservation_steps()`
	@classmethod
	def __filter_released_steps(cls, jdir: Path, rel_cands: list[dict[str, Any]], filter_ctx: Mapping[str, Any]) -> set[int]:
		out: set[int] = set()
		if rel_cands:
			blocked, committed_rids = cls.__collect_blocked_and_committed(jdir, filter_ctx['iter_groups_fn'])
			blocked |= filter_ctx['other_active'] | filter_ctx['active_own']
			for entry in rel_cands:
				e_steps = cls.__positive_steps(entry.get('steps'))
				e_rids = set(entry.get('request_ids') or ())
				if e_steps and (not (e_steps & blocked)) and (not (e_rids & committed_rids)):
					out.update(e_steps)
		return out
	# 2026-12-27 "Preserve released conflict steps in titles and delivered partial groups in JournalReconciler": https://github.com/dmitry-ai/harness/issues/1014
	# @used-by :meth:`ConflictReconcileCompatibility.__is_eligible_released()`
	@classmethod
	def __has_committed_turn_steps(cls, st_obj: Mapping[str, Any]) -> bool:
		return any((isinstance((rec := st_obj.get(slot)), Mapping) and bool(cls.__positive_steps(rec.get('journal_steps'))) for slot in ('prepared', 'journal_record', 'delivery')))
	# 2027-01-01
	# "Preserve active-wait turn boundaries on retryable preparation failures":
	# https://github.com/dmitry-ai/harness/issues/1605
	# @used-by :meth:`ConflictReconcileCompatibility.should_defer_unprepared_segment()`
	@classmethod
	def __has_segment_active_wait(cls, native: Mapping[str, Any], turn: Mapping[str, Any], has_later: bool) -> bool:
		from Df.Harness.Hook.SubagentChecker import SubagentChecker
		from Df.Harness.lib.hook_subagent_ops import dfh_extract_segment_subagent_state
		rows = cls.__read_segment_window(native.get('source_file'), (turn.get('start_step'), turn.get('final_step')))
		if not rows:
			r = False
		elif SubagentChecker.extract_active_bg_tasks(rows):
			r = True
		else:
			sub_state = dfh_extract_segment_subagent_state(rows)
			conv_db = Path(b) / 'conversation_summaries.db' if (b := str(native.get('native_backend') or '').strip()) else None
			eff_db = conv_db if None is not conv_db and conv_db.is_file() else None
			r = SubagentChecker.has_pending_in_segment(sub_state) if has_later else SubagentChecker(sub_state, str(native.get('conversation_id') or ''), eff_db).run()
		return r
	# 2026-12-27 "Preserve released conflict steps in titles and delivered partial groups in JournalReconciler": https://github.com/dmitry-ai/harness/issues/1014
	# @used-by :meth:`ConflictReconcileCompatibility.__partition_reservations()`
	@classmethod
	def __is_eligible_released(cls, r_key: str, turn_by_key: Mapping[str, Mapping[str, Any]]) -> bool:
		st = turn_by_key.get(r_key)
		return (not turn_by_key) if None is st else ('conflict' == st.get('status') and (not cls.__has_committed_turn_steps(st)))
	# 2026-12-27 "Preserve released conflict steps in titles and delivered partial groups in JournalReconciler": https://github.com/dmitry-ai/harness/issues/1014
	# @used-by :meth:`ConflictReconcileCompatibility.collect_reservation_steps()`
	@staticmethod
	def __iter_all_reservations(iter_res_fn: Any, jdir: Path) -> dict[str, dict[str, Any]]:
		try:
			raw = iter_res_fn(jdir, include_released=True)
		except TypeError:
			raw = iter_res_fn(jdir)
		return raw if isinstance(raw, dict) else {}
	# 2026-12-27 "Preserve released conflict steps in titles and delivered partial groups in JournalReconciler": https://github.com/dmitry-ai/harness/issues/1014
	# @used-by :meth:`ConflictReconcileCompatibility.__match_delivered_group()`
	@staticmethod
	def __load_committed_turn_state(turns_dir: Path, suffix_key: str, cid_low: str, read_fn: Any) -> dict[str, Any] | None:
		r: dict[str, Any] | None = None
		st_path = turns_dir / f'{suffix_key}.json'
		if st_path.is_file():
			try:
				st = read_fn(st_path)
			except (OSError, ValueError):
				st = None
			if isinstance(st, dict) and st.get('status') in ('delivered', 'prepared') and str(st.get('conversation_id') or '').strip().lower() == cid_low:
				r = st
		return r
	# 2026-12-27 "Implement transactional ConflictStepRestorer and journal-restore-conflict CLI": https://github.com/dmitry-ai/harness/issues/1026
	# @used-by :meth:`ConflictReconcileCompatibility.verify_restored_conflict_turn()`
	@staticmethod
	def __load_restored_group(root: Path, rec: Mapping[str, Any], turn: Mapping[str, Any], env: Mapping[str, Any]) -> tuple[dict[str, Any], str]:
		from Df.Harness.lib.completion_record import dfh_same_turn_artifact_path
		token = f"native-{env['tk']}"
		group_f = dfh_state_dir(env['jdir']) / 'answer-groups' / f'{token}.json'
		if (not group_f.is_file()) or (not dfh_same_turn_artifact_path(root, rec.get('group_file'), str(group_f), kind='group')):
			raise ValueError('Restored conflict answer-group receipt is missing or moved; preserve history')
		if not rec.get('group_sha256') or rec['group_sha256'] != env['hash_fn'](group_f.read_bytes()):
			raise ValueError('Restored conflict answer-group bytes changed; preserve history')
		group = env['read_fn'](group_f)
		turn_reqs = [req for req in (turn.get('requests') or ()) if isinstance(req, Mapping)]
		t_rids = [str(req.get('id') or '') for req in turn_reqs]
		t_norm = [dfh_norm_journal_text(str(req.get('text') or '')) for req in turn_reqs]
		g_norm = [dfh_norm_journal_text(str(x)) for x in (group.get('requests') or ())]
		if (not isinstance(group, dict)) or group.get('request_ids') != t_rids or g_norm != t_norm:
			raise ValueError('Restored conflict turn requests differ from native turn')
		return (group, token)
	# 2026-12-27 "Preserve released conflict steps in titles and delivered partial groups in JournalReconciler": https://github.com/dmitry-ai/harness/issues/1014
	# @used-by :meth:`ConflictReconcileCompatibility.resolve_delivered_suffix_turn()`
	@classmethod
	def __match_delivered_group(cls, group: Mapping[str, Any], turn: Mapping[str, Any], turn_rids: list[str], env: Mapping[str, Any]) -> tuple[int, dict[str, Any] | None, str | None] | None:
		g_rids, g_steps, g_turn = (group.get('request_ids'), group.get('steps'), str(group.get('turn') or ''))
		r: tuple[int, dict[str, Any] | None, str | None] | None = None
		if 'complete' == group.get('status') and isinstance(g_rids, list) and 1 <= len(g_rids) < len(turn_rids) and turn_rids[-len(g_rids):] == g_rids and g_steps and g_turn.startswith('native-'):
			suffix_reqs = list((turn.get('requests') or [])[-len(g_rids):])
			s_step = suffix_reqs[0].get('native_step') if isinstance(suffix_reqs[0], Mapping) else None
			suffix_key = g_turn[len('native-'):]
			st = cls.__load_committed_turn_state(env['turns_dir'], suffix_key, env['cid_low'], env['read_fn']) if isinstance(s_step, int) and 0 < s_step else None
			tid = str(st.get('native_turn_id') or '').strip() if None is not st else ''
			if None is not st and tid and st.get('native_start_step') == s_step:
				cand = {**turn, 'requests': suffix_reqs, 'start_step': s_step, 'turn_id': tid}
				if env['key_fn'](env['native'], cand) == suffix_key:
					ok = cls.__response_matches_group(env['jdir'], group, str(turn.get('response') or ''), env['hash_fn'])
					r = (len(g_rids), cand, None) if ok else (len(g_rids), None, 'Merged native turn overlaps already-delivered partial answer group with conflicting response; preserve the conflict')
		return r
	# 2026-12-27 "Preserve released conflict steps in titles and delivered partial groups in JournalReconciler": https://github.com/dmitry-ai/harness/issues/1014
	# @used-by :meth:`ConflictReconcileCompatibility.collect_reservation_steps()`
	@classmethod
	def __partition_reservations(cls, all_res: Mapping[str, dict[str, Any]], cid_low: str, cid_turns: list[tuple[str, dict[str, Any]]], eligible_keys: set[str]) -> tuple[set[int], set[int], list[dict[str, Any]]]:
		turn_by_key = {k: st for k, st in cid_turns}
		active_own, other_active, rel_cands = (set(), set(), [])
		for r_key, entry in all_res.items():
			e_cid, is_rel = (str(entry.get('conversation_id') or '').strip().lower(), dfh_is_released_conflict(entry))
			if e_cid != cid_low:
				if not is_rel:
					other_active.update(cls.__positive_steps(entry.get('steps')))
			elif not is_rel:
				if r_key in eligible_keys or (not cid_turns):
					active_own.update(cls.__positive_steps(entry.get('steps')))
			elif cls.__is_eligible_released(r_key, turn_by_key):
				rel_cands.append(entry)
		return (active_own, other_active, rel_cands)
	# 2026-12-27 "Preserve released conflict steps in titles and delivered partial groups in JournalReconciler": https://github.com/dmitry-ai/harness/issues/1014
	# @used-by :meth:`ConflictReconcileCompatibility.__collect_blocked_and_committed()`
	# @used-by :meth:`ConflictReconcileCompatibility.__filter_released_steps()`
	# @used-by :meth:`ConflictReconcileCompatibility.__has_committed_turn_steps()`
	# @used-by :meth:`ConflictReconcileCompatibility.__partition_reservations()`
	@staticmethod
	def __positive_steps(raw: Any) -> set[int]:
		return {s for s in (raw or ()) if int is type(s) and 1 <= s}
	# 2027-01-01
	# "Preserve active-wait turn boundaries on retryable preparation failures":
	# https://github.com/dmitry-ai/harness/issues/1605
	# @used-by :meth:`ConflictReconcileCompatibility.__has_segment_active_wait()`
	@staticmethod
	def __read_segment_window(src_raw: Any, bounds: tuple[Any, Any]) -> list[dict[str, Any]]:
		start_s, final_s = bounds
		src = Path(s) if (s := str(src_raw or '').strip()) else None
		rows: list[dict[str, Any]] = []
		if None is not src and '.jsonl' == src.suffix.lower() and int is type(start_s) and int is type(final_s) and src.is_file():
			from Df.Harness.Codec.JsonlLineCodec import JsonlLineCodec
			try:
				for obj in JsonlLineCodec.iter_file_dicts(src):
					step_i = obj.get('step_index')
					if int is type(step_i) and step_i > final_s:
						break
					if int is type(step_i) and step_i > start_s:
						rows.append(obj)
			except OSError:
				rows = []
		return rows
	# 2026-12-27 "Preserve released conflict steps in titles and delivered partial groups in JournalReconciler": https://github.com/dmitry-ai/harness/issues/1014
	# @used-by :meth:`ConflictReconcileCompatibility.__match_delivered_group()`
	@staticmethod
	def __response_matches_group(jdir: Path, group: Mapping[str, Any], response: str, hash_fn: Any) -> bool:
		r = False
		steps = group.get('steps') or ()
		if steps and int is type(steps[0]) and 1 <= steps[0]:
			_, res_dir = dfh_journal_pair_dirs(jdir)
			res_p = dfh_step_file(res_dir, steps[0], directory=jdir)
			if res_p.is_file():
				try:
					disk_r = res_p.read_bytes().decode('utf-8')
					r = hash_fn(disk_r.encode('utf-8')) == group.get('response_sha256') and dfh_response_bodies_match(disk_r, response, header_extractor=HeaderRenderer.extract_leading, norm_fn=dfh_norm_journal_text)
				except (OSError, UnicodeDecodeError):
					r = False
		return r
	# 2026-12-27 "Implement transactional ConflictStepRestorer and journal-restore-conflict CLI": https://github.com/dmitry-ai/harness/issues/1026
	# @used-by :meth:`ConflictReconcileCompatibility.verify_restored_conflict_turn()`
	@staticmethod
	def __verify_restored_files(root: Path, rec: Mapping[str, Any], group: Mapping[str, Any], env: Mapping[str, Any]) -> tuple[list[int], dict[str, Any]]:
		from Df.Harness.lib.admission_ops import dfh_admission_binding, dfh_verify_admission
		from Df.Harness.lib.completion_record import dfh_same_turn_artifact_path
		from Df.Harness.lib.journal_records import dfh_verify_answer
		g_steps, jdir = (list(group.get('steps') or ()), env['jdir'])
		if (not g_steps) or g_steps != list(rec.get('journal_steps') or ()):
			raise ValueError('Restored conflict journal steps changed; preserve history')
		res_p = dfh_step_file(dfh_journal_pair_dirs(jdir)[1], g_steps[0], directory=jdir)
		if (not res_p.is_file()) or (not dfh_same_turn_artifact_path(root, rec.get('response_file'), str(res_p), kind='response')):
			raise ValueError('Restored conflict response step file is missing or moved; preserve history')
		disk_resp = res_p.read_bytes().decode('utf-8')
		if env['hash_fn'](disk_resp.encode('utf-8')) != rec.get('response_sha256'):
			raise ValueError('Restored conflict response bytes changed; preserve history')
		reqs, rids, token = (list(group['requests']), group.get('request_ids'), env['token'])
		steps = dfh_verify_answer(jdir, reqs, disk_resp, token, rids)
		proof = group.get('admission')
		if steps != g_steps or rec.get('admission') != proof:
			raise ValueError('Restored conflict steps or admission differ from answer group; preserve history')
		return (steps, dfh_verify_admission(proof, dfh_admission_binding(jdir, reqs, disk_resp, token, rids)))
	# 2026-12-27 "Preserve released conflict steps in titles and delivered partial groups in JournalReconciler": https://github.com/dmitry-ai/harness/issues/1014
	# @used-by :func:`Df.Harness.lib.journal_integrity_ops.dfh_collect_conversation_journal_steps()`
	@classmethod
	def collect_reservation_steps(cls, jdir: Path, cid_low: str, ctx: Mapping[str, Any]) -> set[int]:
		all_res = cls.__iter_all_reservations(ctx['iter_res_fn'], jdir)
		active_own, other_active, rel_cands = cls.__partition_reservations(all_res, cid_low, ctx['cid_turns'], ctx['eligible_keys'])
		filter_ctx = {'active_own': active_own, 'iter_groups_fn': ctx['iter_groups_fn'], 'other_active': other_active}
		return active_own | cls.__filter_released_steps(jdir, rel_cands, filter_ctx)
	# 2026-12-27 "Implement transactional ConflictStepRestorer and journal-restore-conflict CLI": https://github.com/dmitry-ai/harness/issues/1026
	# @used-by :meth:`Df.Harness.Completion.JournalReconciler.JournalReconciler.__precheck_reconcile_state()`
	# @used-by tests/241–260/243.py::T243::t2
	# @used-by tests/241–260/243.py::T243::t6
	@staticmethod
	def is_restored_conflict_turn(value: Mapping[str, Any]) -> bool:
		deliv = value.get('delivery') if isinstance(value.get('delivery'), Mapping) else {}
		return 'delivered' == value.get('status') and True is deliv.get('restored_from_conflict') and 'conflict_step_restoration' == deliv.get('completion_provenance')
	# 2026-12-27 "Preserve released conflict steps in titles and delivered partial groups in JournalReconciler": https://github.com/dmitry-ai/harness/issues/1014
	# @used-by :meth:`Df.Harness.Completion.JournalReconciler.JournalReconciler.__reconcile_eligible()`
	@classmethod
	def resolve_delivered_suffix_turn(cls, root: Path, native: Mapping[str, Any], turn: dict[str, Any], ctx: Mapping[str, Any]) -> tuple[dict[str, Any], str | None]:
		from Df.Harness.lib.completion_core import dfh_hash, dfh_journal_dir, dfh_read_meta, dfh_turn_key, dfh_turns_folder
		reqs, resp = (turn.get('requests') or [], turn.get('response'))
		r: tuple[dict[str, Any], str | None] = (turn, None)
		if 2 <= len(reqs) and isinstance(resp, str) and resp.strip():
			turn_rids = [str(req.get('id') or '') for req in reqs if isinstance(req, Mapping)]
			if len(turn_rids) == len(reqs) and all(turn_rids):
				ops = ctx.get('ops') or {}
				jdir = (ops.get('directory') or dfh_journal_dir)(root, ctx.get('journal_directory'))
				env = {'cid_low': str(native.get('conversation_id') or '').strip().lower(), 'hash_fn': ops.get('hash') or dfh_hash, 'jdir': jdir, 'key_fn': ops.get('key') or dfh_turn_key, 'native': native, 'read_fn': ops.get('read') or dfh_read_meta, 'turns_dir': (ops.get('folder') or dfh_turns_folder)(root)}
				best: tuple[int, dict[str, Any] | None, str | None] | None = None
				for _, group in dfh_iter_answer_group_records(jdir, ignore_errors=True):
					hit = cls.__match_delivered_group(group, turn, turn_rids, env)
					if None is not hit and (None is best or hit[0] > best[0]):
						best = hit
				if None is not best:
					r = (best[1] if None is not best[1] else turn, best[2])
		return r
	# 2027-01-01
	# "Preserve active-wait turn boundaries on retryable preparation failures":
	# https://github.com/dmitry-ai/harness/issues/1605
	# @used-by :meth:`Df.Harness.Completion.JournalReconciler.JournalReconciler.__defer_unprepared_segment()`
	@classmethod
	def should_defer_unprepared_segment(cls, native: Mapping[str, Any], value: Mapping[str, Any], turn: Mapping[str, Any], has_intra_steps_fn: Any) -> bool:
		from Df.Harness.Hook.SegmentDeferralSpecification import SegmentDeferralSpecification
		from Df.Harness.Journal.LivenessProbe import LivenessProbe
		liveness = LivenessProbe.classify_antigravity_liveness(value, str(native.get('conversation_id') or ''))
		if liveness in (LivenessProbe.STATE_IDLE_HAS_COMPLETED, LivenessProbe.STATE_MISSING_OR_KILLED):
			r = False
		else:
			has_later = None is not SegmentDeferralSpecification.next_turn_start_step(native, turn)
			active_wait = cls.__has_segment_active_wait(native, turn, has_later)
			r = SegmentDeferralSpecification.should_defer_reconcile_turn(native, value, turn, active_wait=active_wait) or (SegmentDeferralSpecification.is_latest_antigravity_turn(native, turn) and bool(has_intra_steps_fn()))
		return r
	# 2026-12-27 "Implement transactional ConflictStepRestorer and journal-restore-conflict CLI": https://github.com/dmitry-ai/harness/issues/1026
	# @used-by :meth:`Df.Harness.Completion.JournalReconciler.JournalReconciler.__verify_restored_conflict()`
	@classmethod
	def verify_restored_conflict_turn(cls, root: Path, value: Mapping[str, Any], turn: Mapping[str, Any], ctx: Mapping[str, Any]) -> dict[str, Any]:
		from Df.Harness.lib.completion_core import dfh_hash, dfh_journal_dir, dfh_read_meta, dfh_recorded
		ops = ctx.get('ops') or {}
		rec, tk = (dfh_recorded(value), str(value.get('key') or '').strip())
		if (not isinstance(rec, Mapping)) or (not tk):
			raise ValueError('Restored conflict turn is missing recorded journal receipt')
		jdir = (ops.get('directory') or dfh_journal_dir)(root, value.get('journal') or ctx.get('journal_directory'))
		env = {'hash_fn': ops.get('hash') or dfh_hash, 'jdir': jdir, 'read_fn': ops.get('read') or dfh_read_meta, 'tk': tk}
		group, token = cls.__load_restored_group(root, rec, turn, env)
		steps, verification = cls.__verify_restored_files(root, rec, group, {**env, 'token': token})
		deliv = value.get('delivery') if isinstance(value.get('delivery'), Mapping) else {}
		timing = {k: deliv[k] for k in ('delivered_completed_at', 'delivered_duration_s') if None is not deliv.get(k)}
		return {'admission_verification': verification, 'completion_provenance': 'conflict_step_restoration', 'delivery_verified': True, 'exec5_check': value.get('exec5_check'), 'journal_steps': steps, 'preparation_verified': bool(deliv.get('preparation_verified', True)), 'recovered_after_delivery': bool(value.get('recovered_after_delivery', True)), 'status': 'delivered', 'turn_key': tk, **timing}
