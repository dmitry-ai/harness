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
from Df.Harness.Hook.ActiveSegmentCache import ActiveSegmentCache
from Df.Harness.Hook.LazyTranscriptRowProxy import LazyTranscriptRowProxy
from Df.Harness.Hook.TranscriptSpanReader import TranscriptSpanReader
from Df.Harness.Issue.IssueFirstBgScanner import IssueFirstBgScanner
# 2026-12-31
# "Prevent orphaned or canceled background tasks from pinning PreToolUse checkpoints":
# https://github.com/dmitry-ai/harness/issues/1469
from Df.Harness.Issue.RepoInitExtractor import RepoInitExtractor
from Df.Harness.Tdd.EventsExtractor import EventsExtractor
from Df.Harness.Tdd.OutcomeParser import OutcomeParser
from Df.Harness.lib.hook_trace_cache import MEM_CACHE, dfh_load_disk_index, dfh_resolve_effective_transcript, dfh_resolve_index_path
# 2026-12-31
# "Prevent orphaned or canceled background tasks from pinning PreToolUse checkpoints":
# https://github.com/dmitry-ai/harness/issues/1469
from Df.Harness.lib.issue import dfh_is_df_issue_command_text
from Df.Harness.lib.storage import dfh_replace_bytes
import hashlib
import json
import os
import re
class IssueFirstCheckpointStore:
	__PREFIX_BYTES = 4096
	__SAFE_KEY_RE = re.compile(r'[^A-Za-z0-9_.-]+')
	__SCHEMA_VERSION = 1
	__SUFFIX = '-issue-first-checkpoint.json'
	__TAIL_BYTES = 256
	# @used-by :meth:`IssueFirstCheckpointStore.__save_checkpoint()`
	@staticmethod
	def __authorized_repos(events: Sequence[Mapping[str, Any]]) -> list[str]:
		opened: dict[str, set[int]] = {}
		for ev in events:
			if 'issue_action' == ev.get('kind') and (repo := str(ev.get('repo') or '').strip().lower()) and int is type(num := ev.get('number')) and (act := str(ev.get('action') or '').strip().lower()) in ('close', 'create', 'fetch'):
				if 'close' == act:
					opened.setdefault(repo, set()).discard(num)
				elif 'closed' != str(ev.get('state') or '').strip().lower():
					opened.setdefault(repo, set()).add(num)
		return sorted((r for r, nums in opened.items() if nums))
	# @used-by :meth:`IssueFirstCheckpointStore.__scan_cursor_row()`
	@staticmethod
	def __collect_row_outputs(segment: Sequence[Mapping[str, Any]], pos: int, *, read_text: bool) -> tuple[list[str], int, bool]:
		outs, gen_cnt, hit_barrier = ([], 0, False)
		for nxt in segment[pos + 1:]:
			if isinstance(nxt, Mapping) and nxt.get('type') in ('PLANNER_RESPONSE', 'USER_INPUT', 'CHECKPOINT'):
				hit_barrier = True
				break
			if isinstance(nxt, Mapping) and 'GENERIC' == nxt.get('type') and ('content' in nxt if isinstance(nxt, LazyTranscriptRowProxy) else bool(nxt.get('content'))):
				gen_cnt += 1
				if read_text and nxt.get('content'):
					outs.append(str(nxt.get('content')))
		return (outs, gen_cnt, hit_barrier)
	# @used-by :meth:`IssueFirstCheckpointStore.__run_fast_tail()`
	# @used-by :meth:`IssueFirstCheckpointStore.__run_segment()`
	@classmethod
	def __commit_and_save(cls, cp_path: Path | None, eff_t: Path, cwd: Path | None, rows_slice: Sequence[Mapping[str, Any]], start_idx: int, cur: int, abs_cur: int, new_off: int | None, start_ts: str | None, base_evs: list[dict], delta_merged: list[dict], requests: list[dict], cp: dict[str, Any] | None, step_ts: dict[int, str], has_cmd: bool, rec_sig: list[Any], new_cnt: int, *, prior_first: list[Any] | None=None, prior_anchor: list[Any] | None=None, verified_hashes: tuple[str, str, int | None] | None=None) -> None:
		full_commit = cur >= len(rows_slice)
		if (None is cp) or cur > start_idx or (full_commit and rec_sig != cp.get('receipts_sig')):
			max_step, eff_sig, eff_cnt, last_ts, last_st = cls.__commit_meta(full_commit, rows_slice, start_idx, cur, step_ts, cp, rec_sig, new_cnt)
			comm_delta = delta_merged if full_commit else [ev for ev in delta_merged if int(ev.get('step', 0)) <= max_step]
			first_s = prior_first or (cls.__row_sig(rows_slice[0]) if rows_slice else None)
			anchor = cls.__row_sig(rows_slice[cur - 1]) if cur > start_idx else prior_anchor
			cls.__save_checkpoint(cp_path, eff_t, cwd, first_s, anchor, start_ts, abs_cur, new_off, base_evs + comm_delta, requests, bool(has_cmd or (cp and cp.get('has_cmd'))), eff_sig, eff_cnt, last_ts, last_st, verified_hashes=verified_hashes)
	# @used-by :meth:`IssueFirstCheckpointStore.__commit_and_save()`
	@staticmethod
	def __commit_meta(full_commit: bool, rows_slice: Sequence[Mapping[str, Any]], start_idx: int, cur: int, step_ts: Mapping[int, str], cp: Mapping[str, Any] | None, rec_sig: list[Any], new_cnt: int) -> tuple[int, list[Any], int, str | None, int]:
		prev = cp or {}
		max_step = max((rows_slice[i].get('step_index') if isinstance(rows_slice[i].get('step_index'), int) else i for i in range(start_idx, cur)), default=-1)
		sig, cnt, comm_ts = (rec_sig, new_cnt, list(step_ts.values())) if full_commit else (list(prev.get('receipts_sig') or (None, None)), int(prev.get('receipts_count') or 0), [ts for st, ts in step_ts.items() if st <= max_step])
		return (max_step, sig, cnt, max(comm_ts) if comm_ts else prev.get('last_committed_ts'), max(max_step, int(prev.get('last_committed_step') or 0)))
	# @used-by :meth:`IssueFirstCheckpointStore.__merge_receipts()`
	@staticmethod
	def __dedup_against_base(base_evs: Sequence[Mapping[str, Any]], delta_merged: list[dict]) -> list[dict]:
		key_of = lambda e: (str(e.get('action') or '').strip().lower(), str(e.get('repo') or '').strip().lower(), e.get('number'), str(e.get('state') or '').strip().lower())
		seen = {key_of(e) for e in base_evs if 'issue_action' == e.get('kind')}
		return [e for e in delta_merged if (not e.get('from_receipt')) or 'issue_action' != e.get('kind') or key_of(e) not in seen]
	# @used-by :meth:`IssueFirstCheckpointStore.__merge_receipts()`
	@staticmethod
	def __extract_cid(transcript_path: Path, payload: Mapping[str, Any] | None) -> str | None:
		raw = str((payload or {}).get('conversationId') or (payload or {}).get('conversation_id') or '').strip()
		return raw or next((p for p in reversed(transcript_path.parts[:-1]) if 36 == len(p) and 4 == p.count('-') and all((c in '0123456789abcdefABCDEF-' for c in p))), None)
	# @used-by :meth:`IssueFirstCheckpointStore.__save_checkpoint()`
	@classmethod
	def __file_hashes(cls, eff_t: Path, offset: int | None, cwd: Path | None) -> tuple[str | None, str | None, int | None]:
		res = (cls.__index_hashes(eff_t, offset, cwd) or cls.__with_handle(eff_t, lambda fh: cls.__hash_from_handle(fh, offset))) if int is type(offset) and 0 <= offset and eff_t.is_file() else None
		return res if None is not res else (None, None, None)
	# @used-by :meth:`IssueFirstCheckpointStore.__file_hashes()`
	# @used-by :meth:`IssueFirstCheckpointStore.__read_byte_tail()`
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
	# @used-by :meth:`IssueFirstCheckpointStore.__file_hashes()`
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
	# 2026-12-31
	# "Prevent orphaned or canceled background tasks from pinning PreToolUse checkpoints":
	# https://github.com/dmitry-ai/harness/issues/1469
	# @used-by :meth:`IssueFirstCheckpointStore.__track_relevant_bg()`
	@staticmethod
	def __is_issue_relevant_bg_cmd(cmd: str, cwd: Path | None=None) -> bool:
		return bool(cmd) and (dfh_is_df_issue_command_text(cmd) or bool(RepoInitExtractor(0, cmd, ('https://github.com/_probe/_probe',), cwd=cwd, require_success=False).extract()))
	# @used-by :meth:`IssueFirstCheckpointStore.__run_segment()`
	# @used-by :meth:`IssueFirstCheckpointStore.extract_incremental_with_stats()`
	@classmethod
	def __load_raw_checkpoint(cls, cp_path: Path | None, eff_t: Path, *, segment: Sequence[Mapping[str, Any]] | None=None, start_ts: str | None=None) -> dict[str, Any] | None:
		r: dict[str, Any] | None = None
		if None is not cp_path and (not cp_path.is_symlink()) and cp_path.is_file():
			try:
				data = json.loads(cp_path.read_text(encoding='utf-8'))
			except (OSError, ValueError):
				data = None
			if isinstance(data, dict) and (cls.__SCHEMA_VERSION, os.path.normcase(str(eff_t))) == (data.get('schema_version'), data.get('transcript_path')) and isinstance(data.get('events'), list) and (None is segment or cls.__valid_header(data, segment, start_ts)):
				r = data
		return r
	# @used-by :meth:`IssueFirstCheckpointStore.__run_fast_tail()`
	# @used-by :meth:`IssueFirstCheckpointStore.__run_segment()`
	@classmethod
	def __merge_receipts(cls, transcript_path: Path, cwd: Path | None, payload: Mapping[str, Any] | None, turns_dir: Path | None, turn_key: str | None, start_ts: str | None, base_evs: Sequence[Mapping[str, Any]], delta_evs: list[dict], step_ts: dict[int, str], has_cmd: bool, prev_cp: dict[str, Any] | None, rec_sig: list[Any]) -> tuple[list[dict], int, bool]:
		prev_cnt = int(prev_cp.get('receipts_count') or 0) if None is not prev_cp else 0
		need_replay, merged, new_cnt = (False, delta_evs, prev_cnt)
		skip = None is not prev_cp and prev_cp.get('receipts_sig') == rec_sig
		cid, eff_tk = (cls.__extract_cid(transcript_path, payload), turn_key or (str((payload or {}).get('turn_key') or (payload or {}).get('turnKey') or '').strip() or None))
		if (not skip) and (has_cmd or bool(prev_cp and prev_cp.get('has_cmd'))) and (cid or eff_tk):
			# 2026-12-28
			# "Aggregate cross-repository execution receipts in ReceiptEventAdapter":
			# https://github.com/dmitry-ai/harness/issues/1107
			from Df.Harness.Receipt.CrossRepoReceiptLocator import CrossRepoReceiptLocator
			from Df.Harness.Receipt.ReceiptEventAdapter import ReceiptEventAdapter
			receipts = ReceiptEventAdapter.load_issue_receipts(target_path=CrossRepoReceiptLocator.collect_target_paths(cwd, (*base_evs, *delta_evs), payload=payload), turns_dir=turns_dir, conversation_id=cid, turn_key=eff_tk, start_ts=start_ts)
			new_cnt = len(receipts)
			if None is not prev_cp and (CrossRepoReceiptLocator.signature_requires_replay(prev_cp.get('receipts_sig'), rec_sig) or cls.__receipts_require_replay(receipts, prev_cnt, prev_cp.get('last_committed_ts'), step_ts)):
				need_replay = True
			elif receipts[prev_cnt:]:
				def_st = max((int(prev_cp.get('last_committed_step') or 0) if None is not prev_cp else 0, max(step_ts, default=0), max((int(e.get('step', 0)) for e in delta_evs), default=0)))
				merged = cls.__dedup_against_base(base_evs, ReceiptEventAdapter.merge_issue_first_events(delta_evs, receipts[prev_cnt:], step_timestamps=step_ts, has_run_command=True, default_step=def_st))
		return (merged, new_cnt, need_replay)
	# @used-by :meth:`IssueFirstCheckpointStore.extract_incremental_with_stats()`
	# @used-by tests/101–120/102.py::T102::t4
	@classmethod
	def __read_byte_tail(cls, eff_t: Path, cp: Mapping[str, Any]) -> tuple[list[dict[str, Any]], list[int]] | None:
		off, p_sha, t_sha = (cp.get('safe_byte_offset'), cp.get('prefix_sha256'), cp.get('tail_sha256'))
		r: tuple[list[dict[str, Any]], list[int]] | None = None
		if int is type(off) and 0 <= off and isinstance(p_sha, str) and isinstance(t_sha, str) and isinstance(cp.get('requests'), list) and eff_t.is_file():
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
	# @used-by :meth:`IssueFirstCheckpointStore.__merge_receipts()`
	@staticmethod
	def __receipts_require_replay(receipts: Sequence[Mapping[str, Any]], prev_cnt: int, last_ts: str | None, step_ts: Mapping[int, str]) -> bool:
		delta = receipts[prev_cnt:] if len(receipts) >= prev_cnt else None
		if None is delta or (not delta):
			r = None is delta
		elif (not step_ts) or None is last_ts:
			r = True
		else:
			from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
			cut = ExecutionReceiptRepository.parse_iso_ts(last_ts)
			r = None is cut or any((None is not (rts := ExecutionReceiptRepository.parse_iso_ts(rec.get('ts'))) and rts < cut for rec in delta))
		return r
	# @used-by :meth:`IssueFirstCheckpointStore.__run_fast_tail()`
	# @used-by :meth:`IssueFirstCheckpointStore.__run_segment()`
	@staticmethod
	def __receipts_sig(turns_dir: Path | None, cwd: Path | Sequence[Path] | None) -> list[Any]:
		# 2026-12-28
		# "Aggregate cross-repository execution receipts in ReceiptEventAdapter":
		# https://github.com/dmitry-ai/harness/issues/1107
		from Df.Harness.Receipt.CrossRepoReceiptLocator import CrossRepoReceiptLocator
		return CrossRepoReceiptLocator.receipts_signature(turns_dir, cwd)
	# @used-by :meth:`IssueFirstCheckpointStore.extract_incremental_with_stats()`
	@classmethod
	def __resolve_cp_path(cls, t_path: Path, cwd: Path | None, payload: Mapping[str, Any] | None, turns_dir: Path | None, turn_key: str | None) -> tuple[Path, Path | None]:
		eff_t = dfh_resolve_effective_transcript(t_path)
		idx_p = dfh_resolve_index_path(eff_t, cwd)
		eff_tdir = Path(turns_dir) if None is not turns_dir else (idx_p.parent if None is not idx_p else None)
		raw_tk = str(turn_key or (payload or {}).get('turn_key') or (payload or {}).get('turnKey') or (idx_p.name[:-len('-trace-index.json')] if None is not idx_p and idx_p.name.endswith('-trace-index.json') else '')).strip()
		safe = cls.__SAFE_KEY_RE.sub('_', raw_tk).strip('_')
		return (eff_t, eff_tdir / f'{safe}{cls.__SUFFIX}' if None is not eff_tdir and eff_tdir.is_dir() and safe else None)
	# @used-by :meth:`IssueFirstCheckpointStore.__commit_and_save()`
	# @used-by :meth:`IssueFirstCheckpointStore.__valid_header()`
	@staticmethod
	def __row_sig(row: Any) -> list[Any]:
		return [row.get('step_index'), row.get('type'), row.get('created_at') or row.get('timestamp'), len(row.get('tool_calls') or ())] if isinstance(row, Mapping) else []
	# @used-by :meth:`IssueFirstCheckpointStore.extract_incremental_with_stats()`
	@classmethod
	def __run_fast_tail(cls, transcript_path: Path, eff_t: Path, cp_path: Path | None, cp: dict[str, Any], delta_rows: list[dict[str, Any]], end_offs: list[int], cwd: Path | None, payload: Mapping[str, Any] | None, turns_dir: Path | None, turn_key: str | None) -> tuple[list[dict], list[dict], int] | None:
		from Df.Harness.Issue.IssueFirstPreToolEvaluator import IssueFirstPreToolEvaluator
		base_evs = list(cp['events'])
		prior_inits = [ev for ev in base_evs if 'repo_init' == ev.get('kind')]
		delta_evs = IssueFirstBgScanner(delta_rows, cwd, IssueFirstPreToolEvaluator.build_code_write_event, IssueFirstPreToolEvaluator.build_issue_action_events, pending_repo_inits=prior_inits).extract()
		# 2026-12-31
		# "Prevent orphaned or canceled background tasks from pinning PreToolUse checkpoints":
		# https://github.com/dmitry-ai/harness/issues/1469
		step_ts, has_cmd, rel_cur = cls.__safe_cursor_for_slice(delta_rows, 0, cwd)
		# 2026-12-28
		# "Aggregate cross-repository execution receipts in ReceiptEventAdapter":
		# https://github.com/dmitry-ai/harness/issues/1107
		from Df.Harness.Receipt.CrossRepoReceiptLocator import CrossRepoReceiptLocator
		rec_sig = cls.__receipts_sig(turns_dir, CrossRepoReceiptLocator.collect_target_paths(cwd, (*base_evs, *delta_evs), payload=payload))
		delta_merged, new_cnt, replay = cls.__merge_receipts(transcript_path, cwd, payload, turns_dir, turn_key, cp.get('start_ts'), base_evs, delta_evs, step_ts, has_cmd, cp, rec_sig)
		if replay:
			r: tuple[list[dict], list[dict], int] | None = None
		else:
			new_off = end_offs[rel_cur - 1] if 0 < rel_cur else int(cp['safe_byte_offset'])
			reqs = list(cp['requests'])
			reused = (cp['prefix_sha256'], cp['tail_sha256'], cp.get('transcript_mtime_ns')) if 0 == rel_cur else None
			cls.__commit_and_save(cp_path, eff_t, cwd, delta_rows, 0, rel_cur, int(cp['checked_row_cursor']) + rel_cur, new_off, cp.get('start_ts'), base_evs, delta_merged, reqs, cp, step_ts, has_cmd, rec_sig, new_cnt, prior_first=cp.get('first_sig'), prior_anchor=cp.get('anchor_sig'), verified_hashes=reused)
			r = (base_evs + delta_merged, reqs, len(delta_rows))
		return r
	# @used-by :meth:`IssueFirstCheckpointStore.extract_incremental_with_stats()`
	@classmethod
	def __run_segment(cls, transcript_path: Path, eff_t: Path, cp_path: Path | None, segment: Sequence[Mapping[str, Any]], requests: list[dict], start_ts: str | None, cwd: Path | None, payload: Mapping[str, Any] | None, turns_dir: Path | None, turn_key: str | None, pending_repo_inits: Sequence[Mapping[str, Any]], *, allow_cp: bool=True) -> tuple[list[dict], int]:
		from Df.Harness.Issue.IssueFirstPreToolEvaluator import IssueFirstPreToolEvaluator
		use_cp = allow_cp and (not pending_repo_inits)
		cp = cls.__load_raw_checkpoint(cp_path, eff_t, segment=segment, start_ts=start_ts) if use_cp else None
		start_pos, base_evs = (int(cp['checked_row_cursor']), list(cp['events'])) if None is not cp else (0, [])
		prior_inits = [ev for ev in base_evs if 'repo_init' == ev.get('kind')] if None is not cp else list(pending_repo_inits)
		delta_evs = IssueFirstBgScanner(segment[start_pos:], cwd, IssueFirstPreToolEvaluator.build_code_write_event, IssueFirstPreToolEvaluator.build_issue_action_events, pending_repo_inits=prior_inits).extract()
		# 2026-12-31
		# "Prevent orphaned or canceled background tasks from pinning PreToolUse checkpoints":
		# https://github.com/dmitry-ai/harness/issues/1469
		step_ts, has_cmd, new_cur = cls.__safe_cursor_for_slice(segment, start_pos, cwd)
		# 2026-12-28
		# "Aggregate cross-repository execution receipts in ReceiptEventAdapter":
		# https://github.com/dmitry-ai/harness/issues/1107
		from Df.Harness.Receipt.CrossRepoReceiptLocator import CrossRepoReceiptLocator
		rec_sig = cls.__receipts_sig(turns_dir, CrossRepoReceiptLocator.collect_target_paths(cwd, (*base_evs, *delta_evs), payload=payload))
		delta_merged, new_cnt, replay = cls.__merge_receipts(transcript_path, cwd, payload, turns_dir, turn_key, start_ts, base_evs, delta_evs, step_ts, has_cmd, cp, rec_sig)
		if replay and use_cp:
			r = cls.__run_segment(transcript_path, eff_t, cp_path, segment, requests, start_ts, cwd, payload, turns_dir, turn_key, pending_repo_inits, allow_cp=False)
		else:
			if not pending_repo_inits:
				cls.__commit_and_save(cp_path, eff_t, cwd, segment, start_pos, new_cur, new_cur, cls.__segment_byte_offset(segment, new_cur), start_ts, base_evs, delta_merged, requests, cp, step_ts, has_cmd, rec_sig, new_cnt)
			r = (base_evs + delta_merged, len(segment) - start_pos)
		return r
	# 2026-12-31
	# "Prevent orphaned or canceled background tasks from pinning PreToolUse checkpoints":
	# https://github.com/dmitry-ai/harness/issues/1469
	# @used-by :meth:`IssueFirstCheckpointStore.__run_fast_tail()`
	# @used-by :meth:`IssueFirstCheckpointStore.__run_segment()`
	@classmethod
	def __safe_cursor_for_slice(cls, segment: Sequence[Mapping[str, Any]], start_pos: int, cwd: Path | None=None) -> tuple[dict[int, str], bool, int]:
		st: dict[str, Any] = {'cwd': cwd, 'first_inc': None, 'has_cmd': False, 'step_ts': {}, 'unresolved': {}}
		for pos in range(start_pos, len(segment)):
			row = segment[pos]
			if isinstance(row, Mapping):
				cls.__scan_cursor_row(segment, pos, row, st)
		cand = min((len(segment), *(st['unresolved'].values()), *(() if None is st['first_inc'] else (st['first_inc'],))))
		return (st['step_ts'], st['has_cmd'], max(start_pos, cand))
	# @used-by :meth:`IssueFirstCheckpointStore.__commit_and_save()`
	@classmethod
	def __save_checkpoint(cls, cp_path: Path | None, eff_t: Path, cwd: Path | None, first_sig: list[Any] | None, anchor_sig: list[Any] | None, start_ts: str | None, cur: int, safe_off: int | None, events: list[dict], requests: list[dict], has_cmd: bool, rec_sig: list[Any], rec_cnt: int, last_ts: str | None, last_step: int, *, verified_hashes: tuple[str, str, int | None] | None=None) -> None:
		if None is not cp_path and (not cp_path.is_symlink()):
			p_sha, t_sha, mtime_ns = verified_hashes if None is not verified_hashes else cls.__file_hashes(eff_t, safe_off, cwd)
			doc = {'anchor_sig': anchor_sig, 'authorized_repos': cls.__authorized_repos(events), 'checked_row_cursor': cur, 'events': events, 'first_sig': first_sig, 'has_cmd': has_cmd, 'last_committed_step': last_step, 'last_committed_ts': last_ts, 'prefix_sha256': p_sha, 'receipts_count': rec_cnt, 'receipts_sig': rec_sig, 'requests': requests, 'safe_byte_offset': safe_off if None is not p_sha else None, 'schema_version': cls.__SCHEMA_VERSION, 'start_ts': start_ts, 'tail_sha256': t_sha, 'transcript_mtime_ns': mtime_ns, 'transcript_path': os.path.normcase(str(eff_t))}
			try:
				dfh_replace_bytes(cp_path, (json.dumps(doc, ensure_ascii=False, separators=(',', ':'), sort_keys=True) + '\n').encode('utf-8'))
			except OSError:
				pass
	# 2026-12-31
	# "Prevent orphaned or canceled background tasks from pinning PreToolUse checkpoints":
	# https://github.com/dmitry-ai/harness/issues/1469
	# @used-by :meth:`IssueFirstCheckpointStore.__safe_cursor_for_slice()`
	@classmethod
	def __scan_cursor_row(cls, segment: Sequence[Mapping[str, Any]], pos: int, row: Mapping[str, Any], st: dict[str, Any]) -> None:
		step_idx = row.get('step_index') if isinstance(row.get('step_index'), int) else pos
		ts_val = str(row.get('created_at') or row.get('timestamp') or '').strip()
		if ts_val:
			st['step_ts'][step_idx] = ts_val
		if st['unresolved'] and row.get('type') in ('SYSTEM_MESSAGE', 'EPHEMERAL_MESSAGE', 'GENERIC') and None is not (tid := OutcomeParser.extract_ended_bg_task_id(str(row.get('content') or ''))):
			st['unresolved'].pop(tid, None)
		calls = [c for c in (row.get('tool_calls') or ()) if isinstance(c, dict)]
		if calls:
			row_has_cmd = any((c.get('name') in ('run_command', 'invoke_subagent') for c in calls))
			st['has_cmd'] = st['has_cmd'] or row_has_cmd
			outs, gen_cnt, hit_b = cls.__collect_row_outputs(segment, pos, read_text=row_has_cmd)
			if outs:
				cls.__track_relevant_bg(calls, outs, pos, st)
			if None is st['first_inc'] and 'PLANNER_RESPONSE' == row.get('type') and (not hit_b) and gen_cnt < len(calls):
				st['first_inc'] = pos
	# @used-by :meth:`IssueFirstCheckpointStore.__run_segment()`
	@staticmethod
	def __segment_byte_offset(segment: Sequence[Mapping[str, Any]], safe_cur: int) -> int | None:
		row = segment[safe_cur - 1] if 0 < safe_cur else (segment[0] if segment else None)
		return (row.span[0] + row.span[1] if 0 < safe_cur else row.span[0]) if isinstance(row, LazyTranscriptRowProxy) else None
	# 2026-12-31
	# "Prevent orphaned or canceled background tasks from pinning PreToolUse checkpoints":
	# https://github.com/dmitry-ai/harness/issues/1469
	# @used-by :meth:`IssueFirstCheckpointStore.__scan_cursor_row()`
	@classmethod
	def __track_relevant_bg(cls, calls: Sequence[Mapping[str, Any]], outs: Sequence[str], pos: int, st: dict[str, Any]) -> None:
		for c_pos, call in enumerate(calls):
			if 'run_command' == call.get('name'):
				tids = OutcomeParser.extract_bg_task_ids('\n'.join(outs[c_pos:c_pos + 1] or outs))
				if tids and cls.__is_issue_relevant_bg_cmd(str(EventsExtractor.normalize_args_dict(call.get('args', {})).get('CommandLine') or '').strip(), st['cwd']):
					st['unresolved'].update(dict.fromkeys(tids, pos))
	# @used-by :meth:`IssueFirstCheckpointStore.__load_raw_checkpoint()`
	@classmethod
	def __valid_header(cls, data: Mapping[str, Any], segment: Sequence[Mapping[str, Any]], start_ts: str | None) -> bool:
		cur = data.get('checked_row_cursor')
		cur_ok = int is type(cur) and 0 <= cur <= len(segment)
		return start_ts == data.get('start_ts') and (cls.__row_sig(segment[0]) if segment else None) == data.get('first_sig') and cur_ok and (0 == cur or data.get('anchor_sig') == cls.__row_sig(segment[cur - 1]))
	# @used-by :meth:`IssueFirstCheckpointStore.__file_hashes()`
	# @used-by :meth:`IssueFirstCheckpointStore.__read_byte_tail()`
	@staticmethod
	def __with_handle(eff_t: Path, fn: Any) -> Any:
		r: Any = None
		try:
			res_p, shared = (eff_t.resolve(), TranscriptSpanReader.get_session_handle(eff_t.resolve()))
			if None is not shared:
				r = fn(shared)
			else:
				with res_p.open('rb') as fh:
					r = fn(fh)
		except OSError:
			pass
		return r
	# @used-by :meth:`Df.Harness.Issue.IssueFirstPreToolEvaluator.IssueFirstPreToolEvaluator.extract_antigravity_events()`
	# @used-by tests/101–120/102.py
	# @used-by tests/101–120/119.py
	# @used-by tests/101–120/119.py::T119::t11
	# @used-by tests/101–120/119.py::T119::t6
	@classmethod
	def extract_incremental(cls, transcript_path: Path, *, cwd: Path | None=None, payload: Mapping[str, Any] | None=None, turn_key: str | None=None, turns_dir: Path | None=None, pending_repo_inits: Sequence[Mapping[str, Any]]=()) -> tuple[list[dict], list[dict]]:
		return cls.extract_incremental_with_stats(transcript_path, cwd=cwd, payload=payload, turn_key=turn_key, turns_dir=turns_dir, pending_repo_inits=pending_repo_inits)[:2]
	# @used-by :meth:`IssueFirstCheckpointStore.extract_incremental()`
	# @used-by tests/101–120/102.py::T102::_assert_issue_bg_pins
	# @used-by tests/101–120/102.py::T102::t15
	# @used-by tests/101–120/102.py::T102::t17
	@classmethod
	def extract_incremental_with_stats(cls, transcript_path: Path, *, cwd: Path | None=None, payload: Mapping[str, Any] | None=None, turn_key: str | None=None, turns_dir: Path | None=None, pending_repo_inits: Sequence[Mapping[str, Any]]=()) -> tuple[list[dict], list[dict], dict[str, int]]:
		r: tuple[list[dict], list[dict], dict[str, int]] = ([], [], {'parsed_delta_rows': 0})
		with TranscriptSpanReader.session():
			eff_t, cp_p = cls.__resolve_cp_path(transcript_path, cwd, payload, turns_dir, turn_key)
			raw_cp = cls.__load_raw_checkpoint(cp_p, eff_t) if not pending_repo_inits else None
			tail = cls.__read_byte_tail(eff_t, raw_cp) if None is not raw_cp else None
			fast = cls.__run_fast_tail(transcript_path, eff_t, cp_p, raw_cp, tail[0], tail[1], cwd, payload, turns_dir, turn_key) if None is not tail and None is not raw_cp else None
			if None is not fast:
				r = (fast[0], fast[1], {'parsed_delta_rows': fast[2]})
			else:
				from agent_tools.trace_event_cache import load_transcript_rows_cached
				if (rows := load_transcript_rows_cached(transcript_path, cwd=cwd)):
					segment, requests, start_ts = ActiveSegmentCache.select_antigravity_segment(transcript_path, rows)
					events, parsed_delta = cls.__run_segment(transcript_path, eff_t, cp_p, segment, requests, start_ts, cwd, payload, turns_dir, turn_key, pending_repo_inits)
					r = (events, requests, {'parsed_delta_rows': parsed_delta})
		return r
