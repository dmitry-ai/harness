# 2026-12-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-24 "Memoize WorktreeScope extraction and scope caches in PreToolUse TDD path": https://github.com/dmitry-ai/harness/issues/877
from __future__ import annotations
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any
# 2026-12-28
# "Migrate Codex and checkpoint JSONL readers to JsonlLineCodec":
# https://github.com/dmitry-ai/harness/issues/1142
from Df.Harness.Codec.JsonlLineCodec import JsonlLineCodec
from Df.Harness.Hook.LazyTranscriptRowProxy import LazyTranscriptRowProxy
from Df.Harness.Hook.TranscriptSpanReader import TranscriptSpanReader
from Df.Harness.Tdd.CodeClassifier import CodeClassifier
from Df.Harness.Tdd.Evaluator import Evaluator
from Df.Harness.Tdd.EventsExtractor import EventsExtractor
from Df.Harness.Tdd.OutcomeParser import OutcomeParser
from Df.Harness.lib.hook_trace_cache import MEM_CACHE, dfh_load_disk_index, dfh_resolve_effective_transcript, dfh_resolve_index_path
from Df.Harness.lib.storage import dfh_replace_bytes
import hashlib
import json
import os
import re
class TddCheckpointProjection:
	__PREFIX_BYTES = 4096
	__SAFE_KEY_RE = re.compile(r'[^A-Za-z0-9_.-]+')
	__SCHEMA_VERSION = 1
	__SUFFIX = '-tdd-checkpoint.json'
	__TAIL_BYTES = 256
	__TERMINAL_STATES = frozenset({'LANDED', 'RETIRED'})
	# @used-by :meth:`TddCheckpointProjection.__extract_delta()`
	@staticmethod
	def __clear_finished_bg(row: Mapping[str, Any], unresolved_bg: dict[str, int]) -> None:
		# 2026-12-31
		# "Prevent orphaned or canceled background tasks from pinning PreToolUse checkpoints":
		# https://github.com/dmitry-ai/harness/issues/1469
		if unresolved_bg and row.get('type') in ('SYSTEM_MESSAGE', 'EPHEMERAL_MESSAGE', 'GENERIC') and None is not (tid := OutcomeParser.extract_ended_bg_task_id(str(row.get('content') or ''))):
			unresolved_bg.pop(tid, None)
	# @used-by :meth:`TddCheckpointProjection.__run_fast_tail()`
	# @used-by :meth:`TddCheckpointProjection.__run_segment()`
	@classmethod
	def __commit_and_save(cls, cp_path: Path | None, eff_t: Path, rows_slice: Sequence[Mapping[str, Any]], start_idx: int, cur: int, abs_cur: int, new_off: int | None, first_s: list[Any] | None, anchor: list[Any] | None, start_ts: str | None, merged: list[dict], base_st: dict | None, cwd: Path | None, step_ts: dict[int, str], cp: dict[str, Any] | None, has_cmd: bool, rec_sig: list[Any], new_cnt: int, *, verified_hashes: tuple[str, str, int | None] | None=None) -> dict:
		eff_cur, max_step = cls.__safe_step_cut(rows_slice, start_idx, cur)
		comm_evs, tail_evs = (merged, []) if eff_cur >= len(rows_slice) else ([ev for ev in merged if int(ev.get('step', 0)) <= max_step], [ev for ev in merged if int(ev.get('step', 0)) > max_step])
		comm_res, comm_st = cls.__evaluate_events(comm_evs, base_st, cwd)
		full_commit = eff_cur >= len(rows_slice)
		if (None is cp) or eff_cur > start_idx or (full_commit and rec_sig != cp.get('receipts_sig')):
			# 2027-01-01
			# "Preserve incremental checkpoints on monotonic receipts in TddCheckpointProjection":
			# https://github.com/dmitry-ai/harness/issues/1611
			eff_sig, eff_rec, last_ts, last_st = cls.__commit_meta(full_commit, max_step, step_ts, cp, rec_sig, new_cnt)
			cls.__save_checkpoint(cp_path, eff_t, cwd, first_s, anchor, start_ts, abs_cur - (cur - eff_cur), new_off, comm_st, bool(has_cmd or (cp and cp.get('has_cmd'))), eff_sig, eff_rec, last_ts, last_st, verified_hashes=verified_hashes)
		return cls.__evaluate_events(tail_evs, comm_st, cwd)[0] if tail_evs else comm_res
	# @used-by :meth:`TddCheckpointProjection.__commit_and_save()`
	@staticmethod
	def __commit_meta(full_commit: bool, max_step: int, step_ts: Mapping[int, str], cp: Mapping[str, Any] | None, rec_sig: list[Any], new_cnt: tuple[int, str | None]) -> tuple[list[Any], tuple[int, str | None], str | None, int]:
		prev = cp or {}
		comm_ts = [ts for st, ts in step_ts.items() if full_commit or st <= max_step]
		# 2027-01-01
		# "Preserve incremental checkpoints on monotonic receipts in TddCheckpointProjection":
		# https://github.com/dmitry-ai/harness/issues/1611
		prev_rec = (int(prev.get('receipts_count') or 0), prev.get('receipts_prefix_sha256'))
		return (rec_sig if full_commit else list(prev.get('receipts_sig') or (None, None)), new_cnt if full_commit else prev_rec, max(comm_ts) if comm_ts else prev.get('last_committed_ts'), max_step if 0 <= max_step else int(prev.get('last_committed_step') or 0))
	# 2027-01-01
	# "Preserve incremental checkpoints on monotonic receipts in TddCheckpointProjection":
	# https://github.com/dmitry-ai/harness/issues/1611
	# @used-by :meth:`TddCheckpointProjection.__receipts_require_replay()`
	@staticmethod
	def __delta_rec_needs_replay(rec: Mapping[str, Any], cut: float, delta_w: set[str], step_ts: Mapping[int, str]) -> bool:
		from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
		rts = ExecutionReceiptRepository.parse_iso_ts(rec.get('started_ts') or rec.get('ts'))
		wc_bad = 'write_classification' == rec.get('kind') and (((not step_ts) and int is not type(rec.get('step'))) or os.path.normcase(str(rec.get('path') or '')).replace('\\', '/') not in delta_w)
		return None is rts or rts < cut or wc_bad
	# @used-by :meth:`TddCheckpointProjection.__save_checkpoint()`
	@staticmethod
	def __encode_orders(orders: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
		return {sk: {k: ([[fp, list(o)] for fp, o in (v or ())] if 'unverified_prod_writes' == k else (list(v) if isinstance(v, (list, tuple)) else v)) for k, v in st_ord.items()} for sk, st_ord in orders.items()}
	# @used-by :meth:`TddCheckpointProjection.__commit_and_save()`
	@classmethod
	def __evaluate_events(cls, events: list[dict], base_state: dict | None, cwd: Path | None) -> tuple[dict, dict]:
		return ({'scopes': base_state['scopes'], 'verified': not base_state['violations'], 'violations': list(base_state['violations']), **({'failfast_warnings': list(base_state['failfast_warnings'])} if base_state.get('failfast_warnings') else {})}, base_state) if (not events) and None is not base_state else Evaluator(events, require_final_full_green=False, project_root=cwd, initial_state=base_state).evaluate_with_state()
	# @used-by :meth:`TddCheckpointProjection.__run_fast_tail()`
	# @used-by :meth:`TddCheckpointProjection.__run_segment()`
	@classmethod
	def __extract_delta(cls, segment: Sequence[Mapping[str, Any]], start_pos: int, cwd: Path | None) -> tuple[list[dict], dict[int, str], set[int], list[tuple[int, str, str]], bool, int]:
		events, bg_idx, unresolved = ([], {}, {})
		step_ts, sub_steps, denied, has_cmd, first_inc = ({}, set(), [], False, None)
		for pos in range(start_pos, len(segment)):
			row = segment[pos]
			if not isinstance(row, Mapping):
				continue
			cls.__clear_finished_bg(row, unresolved)
			prev_bg = set(bg_idx)
			has_cmd = EventsExtractor.extract_row_into(segment, pos, row, cwd, events, bg_idx, step_ts, sub_steps, denied) or has_cmd
			# 2026-12-31
			# "Prevent orphaned or canceled background tasks from pinning PreToolUse checkpoints":
			# https://github.com/dmitry-ai/harness/issues/1469
			unresolved.update({tid: pos for tid in bg_idx if tid not in prev_bg and cls.__is_tdd_relevant_bg(events[bg_idx[tid]])})
			if None is first_inc and cls.__is_incomplete_planner_row(segment, pos, row):
				first_inc = pos
		cand = min((len(segment), *(unresolved.values()), *(() if None is first_inc else (first_inc,))))
		return (events, step_ts, sub_steps, denied, has_cmd, max(start_pos, cand))
	# @used-by :meth:`TddCheckpointProjection.__save_checkpoint()`
	@classmethod
	def __file_hashes(cls, eff_t: Path, offset: int | None, cwd: Path | None) -> tuple[str | None, str | None, int | None]:
		res = (cls.__index_hashes(eff_t, offset, cwd) or cls.__with_handle(eff_t, lambda fh: cls.__hash_from_handle(fh, offset))) if int is type(offset) and 0 <= offset and eff_t.is_file() else None
		return res if None is not res else (None, None, None)
	# @used-by :meth:`TddCheckpointProjection.__file_hashes()`
	# @used-by :meth:`TddCheckpointProjection.__read_byte_tail()`
	@classmethod
	def __hash_from_handle(cls, fh: Any, offset: int) -> tuple[str | None, str | None, int | None]:
		r: tuple[str | None, str | None, int | None] = (None, None, None)
		st = os.fstat(fh.fileno())
		if offset <= st.st_size:
			fh.seek(0)
			p_sha = hashlib.sha256(fh.read(min(cls.__PREFIX_BYTES, offset))).hexdigest()
			t_start = max(0, offset - cls.__TAIL_BYTES)
			fh.seek(t_start)
			r = (p_sha, hashlib.sha256(fh.read(offset - t_start)).hexdigest(), int(st.st_mtime_ns))
		return r
	# @used-by :meth:`TddCheckpointProjection.__load_raw_checkpoint()`
	@staticmethod
	def __hydrate_orders(raw_orders: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
		return {sk: {k: ([(str(p[0]), tuple(p[1])) for p in (v or ()) if isinstance(p, (list, tuple)) and 2 == len(p)] if 'unverified_prod_writes' == k else (tuple(v) if isinstance(v, list) else v)) for k, v in st_ord.items()} for sk, st_ord in raw_orders.items() if isinstance(st_ord, Mapping)}
	# @used-by :meth:`TddCheckpointProjection.__file_hashes()`
	@classmethod
	def __index_hashes(cls, eff_t: Path, offset: int, cwd: Path | None) -> tuple[str, str, int] | None:
		r: tuple[str, str, int] | None = None
		try:
			res_p, st = (eff_t.resolve(), eff_t.resolve().stat())
			if st.st_size == offset and (str(res_p), st.st_size, st.st_mtime_ns) in MEM_CACHE:
				sv = dfh_load_disk_index(dfh_resolve_index_path(res_p, cwd)) or {}
				if (str(res_p), offset, min(cls.__PREFIX_BYTES, offset), min(cls.__TAIL_BYTES, offset)) == (sv.get('source'), sv.get('offset'), sv.get('prefix_len'), sv.get('tail_len')) and isinstance(sv.get('prefix_sha256'), str) and isinstance(sv.get('tail_sha256'), str):
					r = (sv['prefix_sha256'], sv['tail_sha256'], int(st.st_mtime_ns))
		except OSError:
			pass
		return r
	# @used-by :meth:`TddCheckpointProjection.__extract_delta()`
	@staticmethod
	def __is_incomplete_planner_row(segment: Sequence[Mapping[str, Any]], pos: int, row: Mapping[str, Any]) -> bool:
		r = False
		calls = [c for c in (row.get('tool_calls') or ()) if isinstance(c, dict)] if 'PLANNER_RESPONSE' == row.get('type') else []
		if calls:
			gen_count, hit_barrier = (0, False)
			for nxt in segment[pos + 1:]:
				if isinstance(nxt, Mapping) and nxt.get('type') in ('PLANNER_RESPONSE', 'USER_INPUT', 'CHECKPOINT'):
					hit_barrier = True
					break
				if isinstance(nxt, Mapping) and 'GENERIC' == nxt.get('type') and ('content' in nxt if isinstance(nxt, LazyTranscriptRowProxy) else bool(nxt.get('content'))):
					gen_count += 1
			r = (not hit_barrier) and gen_count < len(calls)
		return r
	# 2026-12-31
	# "Prevent orphaned or canceled background tasks from pinning PreToolUse checkpoints":
	# https://github.com/dmitry-ai/harness/issues/1469
	# @used-by :meth:`TddCheckpointProjection.__extract_delta()`
	@staticmethod
	def __is_tdd_relevant_bg(ev: Mapping[str, Any]) -> bool:
		t_info = ev.get('test_info') or {}
		return bool(ev.get('is_git_commit') or ev.get('git_rebase_action') or ((t_info.get('is_test_cmd') or t_info.get('has_worktree_land')) and (not t_info.get('rigged_failure'))))
	# @used-by :meth:`TddCheckpointProjection.__run_segment()`
	# @used-by :meth:`TddCheckpointProjection.evaluate_pre_tool_with_stats()`
	@classmethod
	def __load_raw_checkpoint(cls, cp_path: Path | None, eff_t: Path, *, segment: Sequence[Mapping[str, Any]] | None=None, start_ts: str | None=None) -> dict[str, Any] | None:
		r: dict[str, Any] | None = None
		if None is not cp_path and (not cp_path.is_symlink()) and cp_path.is_file():
			try:
				data = json.loads(cp_path.read_text(encoding='utf-8'))
			except (OSError, ValueError):
				data = None
			if isinstance(data, dict) and (cls.__SCHEMA_VERSION, os.path.normcase(str(eff_t))) == (data.get('schema_version'), data.get('transcript_path')) and isinstance(data.get('scopes'), dict) and isinstance(data.get('orders'), dict) and isinstance(data.get('violations'), list) and (None is segment or cls.__valid_checkpoint_header(data, segment, start_ts)):
				r = {**data, 'orders': cls.__hydrate_orders(data['orders'])}
		return r
	# @used-by :meth:`TddCheckpointProjection.__merge_delta_receipts()`
	@staticmethod
	# 2026-12-28
	# "Aggregate cross-repository execution receipts in ReceiptEventAdapter":
	# https://github.com/dmitry-ai/harness/issues/1107
	def __load_receipts(transcript_path: Path, cwd: Path | Sequence[Path] | None, payload: Mapping[str, Any] | None, turns_dir: Path | None, turn_key: str | None, start_ts: str | None) -> tuple[list[dict[str, Any]], str]:
		cid = str((payload or {}).get('conversationId') or (payload or {}).get('conversation_id') or '').strip() or next((p for p in reversed(transcript_path.parts[:-1]) if 36 == len(p) and 4 == p.count('-')), '')
		eff_tk = turn_key or (str((payload or {}).get('turn_key') or (payload or {}).get('turnKey') or '').strip() or None)
		from Df.Harness.Receipt.ReceiptEventAdapter import ReceiptEventAdapter
		return (ReceiptEventAdapter.load_tdd_receipts(target_path=cwd, turns_dir=turns_dir, conversation_id=cid or None, turn_key=eff_tk, start_ts=start_ts) if cid or eff_tk else [], cid)
	# @used-by :meth:`TddCheckpointProjection.__run_fast_tail()`
	# @used-by :meth:`TddCheckpointProjection.__run_segment()`
	@classmethod
	def __merge_delta_receipts(cls, transcript_path: Path, cwd: Path | None, payload: Mapping[str, Any] | None, turns_dir: Path | None, turn_key: str | None, start_ts: str | None, events: list[dict], step_ts: dict[int, str], has_cmd: bool, sub_steps: set[int], denied: list[tuple[int, str, str]], prev_cp: dict[str, Any] | None, rec_sig: list[Any]) -> tuple[list[dict], tuple[int, str | None], bool]:
		prev_cnt = int(prev_cp.get('receipts_count') or 0) if None is not prev_cp else 0
		# 2027-01-01
		# "Preserve incremental checkpoints on monotonic receipts in TddCheckpointProjection":
		# https://github.com/dmitry-ai/harness/issues/1611
		need_replay, merged, new_rec = (False, events, (prev_cnt, prev_cp.get('receipts_prefix_sha256') if None is not prev_cp else cls.__receipts_prefix_sha(())))
		skip = None is not prev_cp and prev_cp.get('receipts_sig') == rec_sig
		if (not skip) and (has_cmd or (None is not prev_cp and prev_cp.get('has_cmd')) or any(('file_write' == e.get('kind') for e in events))):
			# 2026-12-28
			# "Aggregate cross-repository execution receipts in ReceiptEventAdapter":
			# https://github.com/dmitry-ai/harness/issues/1107
			from Df.Harness.Receipt.CrossRepoReceiptLocator import CrossRepoReceiptLocator
			sc_evs = [{'scope': sk} for sk in (prev_cp.get('scopes') or ())] if None is not prev_cp else []
			all_recs, cid = cls.__load_receipts(transcript_path, CrossRepoReceiptLocator.collect_target_paths(cwd, [*sc_evs, *events], payload=payload), payload, turns_dir, turn_key, start_ts)
			# 2027-01-01
			# "Preserve incremental checkpoints on monotonic receipts in TddCheckpointProjection":
			# https://github.com/dmitry-ai/harness/issues/1611
			new_rec = (len(all_recs), cls.__receipts_prefix_sha(all_recs))
			if None is not prev_cp and (CrossRepoReceiptLocator.signature_requires_replay(prev_cp.get('receipts_sig'), rec_sig) or cls.__receipts_require_replay(all_recs, prev_cp, events, step_ts)):
				need_replay = True
			elif all_recs[prev_cnt:]:
				from Df.Harness.Receipt.ReceiptEventAdapter import ReceiptEventAdapter
				def_st = max((int(prev_cp.get('last_committed_step') or 0) if None is not prev_cp else 0, max(step_ts, default=0)))
				merged = ReceiptEventAdapter.merge_tdd_events(events, all_recs[prev_cnt:], step_timestamps=step_ts, has_run_command=has_cmd or bool(prev_cp and prev_cp.get('has_cmd')), default_step=def_st, self_actor_id=cid or None, subagent_steps=sub_steps, denied_writes=denied)
		return (merged, new_rec, need_replay)
	# @used-by :meth:`TddCheckpointProjection.evaluate_pre_tool_with_stats()`
	# @used-by tests/101–120/102.py::T102::t4
	@classmethod
	def __read_byte_tail(cls, eff_t: Path, cp: Mapping[str, Any]) -> tuple[list[dict[str, Any]], list[int]] | None:
		off, p_sha, t_sha = (cp.get('safe_byte_offset'), cp.get('prefix_sha256'), cp.get('tail_sha256'))
		r: tuple[list[dict[str, Any]], list[int]] | None = None
		if int is type(off) and 0 <= off and isinstance(p_sha, str) and isinstance(t_sha, str) and eff_t.is_file():
			try:
				res_p, st = (eff_t.resolve(), eff_t.resolve().stat())
				if st.st_size == off and int(st.st_mtime_ns) == cp.get('transcript_mtime_ns') and (str(res_p), st.st_size, st.st_mtime_ns) in MEM_CACHE:
					r = ([], [])
				else:
					# 2026-12-28
					# "Migrate Codex and checkpoint JSONL readers to JsonlLineCodec":
					# https://github.com/dmitry-ai/harness/issues/1142
					r = cls.__with_handle(eff_t, lambda fh: JsonlLineCodec.parse_step_tail_lines(fh.read(), off) if cls.__hash_from_handle(fh, off)[:2] == (p_sha, t_sha) else None)
			except OSError:
				pass
		return r
	# 2027-01-01
	# "Preserve incremental checkpoints on monotonic receipts in TddCheckpointProjection":
	# https://github.com/dmitry-ai/harness/issues/1611
	# @used-by :meth:`TddCheckpointProjection.__merge_delta_receipts()`
	# @used-by :meth:`TddCheckpointProjection.__receipts_require_replay()`
	@staticmethod
	def __receipts_prefix_sha(recs: Sequence[Mapping[str, Any]]) -> str:
		return hashlib.sha256(json.dumps(list(recs), ensure_ascii=False, separators=(',', ':'), sort_keys=True).encode('utf-8')).hexdigest()
	# @used-by :meth:`TddCheckpointProjection.__merge_delta_receipts()`
	@staticmethod
	def __receipts_require_replay(all_recs: Sequence[Mapping[str, Any]], prev_cp: Mapping[str, Any], delta_evs: Sequence[Mapping[str, Any]], step_ts: Mapping[int, str]) -> bool:
		# 2027-01-01
		# "Preserve incremental checkpoints on monotonic receipts in TddCheckpointProjection":
		# https://github.com/dmitry-ai/harness/issues/1611
		prev_cnt, last_ts = (int(prev_cp.get('receipts_count') or 0), prev_cp.get('last_committed_ts'))
		delta = all_recs[prev_cnt:] if len(all_recs) >= prev_cnt else None
		prefix_bad = None is delta or (0 < prev_cnt and prev_cp.get('receipts_prefix_sha256') != TddCheckpointProjection.__receipts_prefix_sha(all_recs[:prev_cnt]))
		if prefix_bad or (not delta):
			r = prefix_bad
		elif None is last_ts or ((not step_ts) and bool(delta_evs)):
			r = True
		else:
			from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
			cut = ExecutionReceiptRepository.parse_iso_ts(last_ts)
			delta_w = {os.path.normcase(str(ev.get('path') or '')).replace('\\', '/') for ev in delta_evs if 'file_write' == ev.get('kind')}
			r = None is cut or any((TddCheckpointProjection.__delta_rec_needs_replay(rec, cut, delta_w, step_ts) for rec in delta))
		return r
	# @used-by :meth:`TddCheckpointProjection.__run_fast_tail()`
	# @used-by :meth:`TddCheckpointProjection.__run_segment()`
	@staticmethod
	def __receipts_sig(turns_dir: Path | None, cwd: Path | Sequence[Path] | None) -> list[Any]:
		# 2026-12-28
		# "Aggregate cross-repository execution receipts in ReceiptEventAdapter":
		# https://github.com/dmitry-ai/harness/issues/1107
		from Df.Harness.Receipt.CrossRepoReceiptLocator import CrossRepoReceiptLocator
		return CrossRepoReceiptLocator.receipts_signature(turns_dir, cwd)
	# @used-by :meth:`TddCheckpointProjection.evaluate_pre_tool_with_stats()`
	@classmethod
	def __resolve_cp_path(cls, t_path: Path, cwd: Path | None, payload: Mapping[str, Any] | None, turns_dir: Path | None, turn_key: str | None) -> tuple[Path, Path | None]:
		eff_t = dfh_resolve_effective_transcript(t_path)
		idx_p = dfh_resolve_index_path(eff_t, cwd)
		eff_tdir = Path(turns_dir) if None is not turns_dir else (idx_p.parent if None is not idx_p else None)
		raw_tk = str(turn_key or (payload or {}).get('turn_key') or (payload or {}).get('turnKey') or (idx_p.name[:-len('-trace-index.json')] if None is not idx_p and idx_p.name.endswith('-trace-index.json') else '')).strip()
		safe = cls.__SAFE_KEY_RE.sub('_', raw_tk).strip('_')
		return (eff_t, eff_tdir / f'{safe}{cls.__SUFFIX}' if None is not eff_tdir and eff_tdir.is_dir() and safe else None)
	# @used-by :meth:`TddCheckpointProjection.__run_fast_tail()`
	# @used-by :meth:`TddCheckpointProjection.__run_segment()`
	# @used-by :meth:`TddCheckpointProjection.__valid_checkpoint_header()`
	@staticmethod
	def __row_sig(row: Any) -> list[Any]:
		return [row.get('step_index'), row.get('type'), row.get('created_at') or row.get('timestamp'), len(row.get('tool_calls') or ())] if isinstance(row, Mapping) else []
	# @used-by :meth:`TddCheckpointProjection.evaluate_pre_tool_with_stats()`
	@classmethod
	def __run_fast_tail(cls, transcript_path: Path, eff_t: Path, cp_path: Path | None, cp: dict[str, Any], delta_rows: list[dict[str, Any]], end_offs: list[int], cwd: Path | None, payload: Mapping[str, Any] | None, turns_dir: Path | None, turn_key: str | None) -> tuple[dict, int] | None:
		base_st = {'failfast_warnings': list(cp.get('failfast_warnings') or ()), 'orders': cp['orders'], 'scopes': cp['scopes'], 'violations': list(cp['violations'])}
		with CodeClassifier.scoped_scope_cache():
			delta_evs, step_ts, sub_steps, denied, has_cmd, rel_cur = cls.__extract_delta(delta_rows, 0, cwd)
			# 2026-12-28
			# "Aggregate cross-repository execution receipts in ReceiptEventAdapter":
			# https://github.com/dmitry-ai/harness/issues/1107
			from Df.Harness.Receipt.CrossRepoReceiptLocator import CrossRepoReceiptLocator
			rec_sig = cls.__receipts_sig(turns_dir, CrossRepoReceiptLocator.collect_target_paths(cwd, [{'scope': sk} for sk in (cp.get('scopes') or ())] + delta_evs, payload=payload))
			merged, new_cnt, replay = cls.__merge_delta_receipts(transcript_path, cwd, payload, turns_dir, turn_key, cp.get('start_ts'), delta_evs, step_ts, has_cmd, sub_steps, denied, cp, rec_sig)
		if replay:
			r: tuple[dict, int] | None = None
		else:
			new_off = end_offs[rel_cur - 1] if 0 < rel_cur else int(cp['safe_byte_offset'])
			anchor = cls.__row_sig(delta_rows[rel_cur - 1]) if 0 < rel_cur else cp.get('anchor_sig')
			first_s = cp.get('first_sig') if None is not cp.get('first_sig') else (cls.__row_sig(delta_rows[0]) if delta_rows else None)
			reused = (cp['prefix_sha256'], cp['tail_sha256'], cp.get('transcript_mtime_ns')) if 0 == rel_cur else None
			res = cls.__commit_and_save(cp_path, eff_t, delta_rows, 0, rel_cur, int(cp['safe_row_cursor']) + rel_cur, new_off, first_s, anchor, cp.get('start_ts'), merged, base_st, cwd, step_ts, cp, has_cmd, rec_sig, new_cnt, verified_hashes=reused)
			r = (res, len(delta_rows))
		return r
	# @used-by :meth:`TddCheckpointProjection.evaluate_pre_tool_with_stats()`
	@classmethod
	def __run_segment(cls, transcript_path: Path, eff_t: Path, cp_path: Path | None, segment: Sequence[Mapping[str, Any]], start_ts: str | None, cwd: Path | None, payload: Mapping[str, Any] | None, turns_dir: Path | None, turn_key: str | None, *, allow_cp: bool=True) -> tuple[dict, int]:
		cp = cls.__load_raw_checkpoint(cp_path, eff_t, segment=segment, start_ts=start_ts) if allow_cp else None
		start_pos = int(cp['safe_row_cursor']) if None is not cp else 0
		base_st = {'failfast_warnings': list(cp.get('failfast_warnings') or ()), 'orders': cp['orders'], 'scopes': cp['scopes'], 'violations': list(cp['violations'])} if None is not cp else None
		delta_evs, step_ts, sub_steps, denied, has_cmd, new_cur = cls.__extract_delta(segment, start_pos, cwd)
		# 2026-12-28
		# "Aggregate cross-repository execution receipts in ReceiptEventAdapter":
		# https://github.com/dmitry-ai/harness/issues/1107
		from Df.Harness.Receipt.CrossRepoReceiptLocator import CrossRepoReceiptLocator
		rec_sig = cls.__receipts_sig(turns_dir, CrossRepoReceiptLocator.collect_target_paths(cwd, ([{'scope': sk} for sk in (cp.get('scopes') or ())] if None is not cp else []) + delta_evs, payload=payload))
		merged, new_cnt, replay = cls.__merge_delta_receipts(transcript_path, cwd, payload, turns_dir, turn_key, start_ts, delta_evs, step_ts, has_cmd, sub_steps, denied, cp, rec_sig)
		if replay and allow_cp:
			r = cls.__run_segment(transcript_path, eff_t, cp_path, segment, start_ts, cwd, payload, turns_dir, turn_key, allow_cp=False)
		else:
			first_s = cls.__row_sig(segment[0]) if segment else None
			anchor = cls.__row_sig(segment[new_cur - 1]) if 0 < new_cur else None
			res = cls.__commit_and_save(cp_path, eff_t, segment, start_pos, new_cur, new_cur, cls.__segment_byte_offset(segment, new_cur), first_s, anchor, start_ts, merged, base_st, cwd, step_ts, cp, has_cmd, rec_sig, new_cnt)
			r = (res, len(segment) - start_pos)
		return r
	# @used-by :meth:`TddCheckpointProjection.__commit_and_save()`
	@staticmethod
	def __safe_step_cut(rows_slice: Sequence[Mapping[str, Any]], start_idx: int, cur: int) -> tuple[int, int]:
		step_of = lambda i: rows_slice[i].get('step_index') if isinstance(rows_slice[i], Mapping) and isinstance(rows_slice[i].get('step_index'), int) else i
		tail_steps = {step_of(i) for i in range(cur, len(rows_slice))} if cur < len(rows_slice) else set()
		eff_cur = cur
		while eff_cur > start_idx and step_of(eff_cur - 1) in tail_steps:
			eff_cur -= 1
		return (eff_cur, max((step_of(i) for i in range(start_idx, eff_cur)), default=-1))
	# @used-by :meth:`TddCheckpointProjection.__commit_and_save()`
	@classmethod
	def __save_checkpoint(cls, cp_path: Path | None, eff_t: Path, cwd: Path | None, first_sig: list[Any] | None, anchor_sig: list[Any] | None, start_ts: str | None, safe_cur: int, safe_off: int | None, comm_st: Mapping[str, Any], has_cmd: bool, rec_sig: list[Any], rec_cnt: tuple[int, str | None], last_ts: str | None, last_step: int, *, verified_hashes: tuple[str, str, int | None] | None=None) -> None:
		if None is not cp_path and (not cp_path.is_symlink()):
			p_sha, t_sha, mtime_ns = verified_hashes if None is not verified_hashes else cls.__file_hashes(eff_t, safe_off, cwd)
			# 2027-01-01
			# "Preserve incremental checkpoints on monotonic receipts in TddCheckpointProjection":
			# https://github.com/dmitry-ai/harness/issues/1611
			cnt, pref_sha = rec_cnt
			doc = {'anchor_sig': anchor_sig, 'failfast_warnings': list(comm_st.get('failfast_warnings') or ()), 'first_sig': first_sig, 'has_cmd': has_cmd, 'last_committed_step': last_step, 'last_committed_ts': last_ts, 'orders': cls.__encode_orders(comm_st.get('orders') or {}), 'prefix_sha256': p_sha, 'receipts_count': cnt, 'receipts_prefix_sha256': pref_sha, 'receipts_sig': rec_sig, 'safe_byte_offset': safe_off if None is not p_sha else None, 'safe_row_cursor': safe_cur, 'schema_version': cls.__SCHEMA_VERSION, 'scopes': comm_st.get('scopes') or {}, 'start_ts': start_ts, 'tail_sha256': t_sha, 'transcript_mtime_ns': mtime_ns, 'transcript_path': os.path.normcase(str(eff_t)), 'violations': list(comm_st.get('violations') or ())}
			try:
				dfh_replace_bytes(cp_path, (json.dumps(doc, ensure_ascii=False, separators=(',', ':'), sort_keys=True) + '\n').encode('utf-8'))
			except OSError:
				pass
	# @used-by :meth:`TddCheckpointProjection.__run_segment()`
	@staticmethod
	def __segment_byte_offset(segment: Sequence[Mapping[str, Any]], safe_cur: int) -> int | None:
		row = segment[safe_cur - 1] if 0 < safe_cur else (segment[0] if segment else None)
		return (row.span[0] + row.span[1] if 0 < safe_cur else row.span[0]) if isinstance(row, LazyTranscriptRowProxy) else None
	# @used-by :meth:`TddCheckpointProjection.__load_raw_checkpoint()`
	@classmethod
	def __valid_checkpoint_header(cls, data: Mapping[str, Any], segment: Sequence[Mapping[str, Any]], start_ts: str | None) -> bool:
		cur = data.get('safe_row_cursor')
		cur_ok = int is type(cur) and 0 <= cur <= len(segment)
		return start_ts == data.get('start_ts') and (cls.__row_sig(segment[0]) if segment else None) == data.get('first_sig') and cur_ok and (0 == cur or data.get('anchor_sig') == cls.__row_sig(segment[cur - 1]))
	# @used-by :meth:`TddCheckpointProjection.__file_hashes()`
	# @used-by :meth:`TddCheckpointProjection.__read_byte_tail()`
	@staticmethod
	def __with_handle(eff_t: Path, fn: Any) -> Any:
		r: Any = None
		try:
			res_p = eff_t.resolve()
			shared = TranscriptSpanReader.get_session_handle(res_p)
			if None is not shared:
				r = fn(shared)
			else:
				with res_p.open('rb') as fh:
					r = fn(fh)
		except OSError:
			pass
		return r
	# @used-by :meth:`Df.Harness.Tdd.Enforcement.Enforcement.__load_pre_tool_tdd_state()`
	# @used-by tests/101–120/102.py
	# @used-by tests/101–120/119.py
	# @used-by tests/101–120/119.py::T119::t10
	# @used-by tests/101–120/119.py::T119::t5
	@classmethod
	def evaluate_pre_tool(cls, transcript_path: Path, *, cwd: Path | None=None, payload: Mapping[str, Any] | None=None, turns_dir: Path | None=None, turn_key: str | None=None) -> dict:
		return cls.evaluate_pre_tool_with_stats(transcript_path, cwd=cwd, payload=payload, turns_dir=turns_dir, turn_key=turn_key)[0]
	# @used-by :meth:`TddCheckpointProjection.evaluate_pre_tool()`
	# @used-by tests/101–120/102.py::T102::_assert_tdd_bg_pins
	# @used-by tests/101–120/102.py::T102::t12
	# @used-by tests/101–120/102.py::T102::t13
	# @used-by tests/101–120/102.py::T102::t22
	# @used-by tests/101–120/102.py::T102::t23
	# @used-by tests/101–120/102.py::T102::t24
	@classmethod
	def evaluate_pre_tool_with_stats(cls, transcript_path: Path, *, cwd: Path | None=None, payload: Mapping[str, Any] | None=None, turns_dir: Path | None=None, turn_key: str | None=None) -> tuple[dict, dict[str, int]]:
		with TranscriptSpanReader.session():
			eff_t, cp_p = cls.__resolve_cp_path(transcript_path, cwd, payload, turns_dir, turn_key)
			raw_cp = cls.__load_raw_checkpoint(cp_p, eff_t)
			tail = cls.__read_byte_tail(eff_t, raw_cp) if None is not raw_cp else None
			fast = cls.__run_fast_tail(transcript_path, eff_t, cp_p, raw_cp, tail[0], tail[1], cwd, payload, turns_dir, turn_key) if None is not tail and None is not raw_cp else None
			if None is not fast:
				res, parsed_delta = fast
			else:
				with CodeClassifier.scoped_scope_cache():
					segment, start_ts = EventsExtractor.load_segment(transcript_path, cwd=cwd)
					res, parsed_delta = cls.__run_segment(transcript_path, eff_t, cp_p, segment, start_ts, cwd, payload, turns_dir, turn_key)
		active_scopes = sum((1 for st in (res.get('scopes') or {}).values() if st.get('state') not in cls.__TERMINAL_STATES))
		return (res, {'evaluated_active_scopes': active_scopes, 'parsed_delta_rows': parsed_delta})
