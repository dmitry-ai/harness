# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any
# 2026-12-27
# "Introduce RFC 8259 LF-only JsonlLineCodec across core trace readers":
# https://github.com/dmitry-ai/harness/issues/1102
from Df.Harness.Codec.JsonlLineCodec import JsonlLineCodec
from Df.Harness.Hook.ActiveSegmentCache import ActiveSegmentCache
from Df.Harness.Hook.LazyTranscriptRowProxy import LazyTranscriptRowProxy
from Df.Harness.Hook.TraceStepJournal import TraceStepJournal
from Df.Harness.Hook.TranscriptSpanReader import TranscriptSpanReader
from Df.Harness.lib.storage import dfh_replace_bytes
import hashlib
import json
import re
import threading
# 2026-11-26 "Move turn lifecycle subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/383
# 2026-12-01 "Use LazyTranscriptRowProxy with byte-range content loading for trace-index": https://github.com/dmitry-ai/harness/issues/490
MEM_CACHE: dict[tuple[str, int, int], list[Mapping[str, Any]]] = {}
MEM_LOCK = threading.RLock()
_INDEX_VERSION = 2
_META_KEYS = ('step_index', 'tool_calls', 'type')
# 2026-12-21 "Implement turn sidecar cleanup with trace dedup and daemon quota client": https://github.com/dmitry-ai/harness/issues/809
_OPT_STR_KEYS = ('created_at', 'model', 'timestamp')
_OPT_TOKEN_KEYS = ('cache_read_tokens', 'input_tokens', 'output_tokens', 'thinking_tokens')
_PREFIX_BYTES = 4096
_SAFE_CID_RE = re.compile(r'[^A-Za-z0-9_.-]+')
_TAIL_BYTES = 256
_UUID_RE = re.compile(r'^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$', re.I)
# @used-by :func:`dfh_resolve_index_path()`
def _conversation_id_for(t_path: Path) -> str:
	r = ''
	for part in reversed(t_path.parts[:-1]):
		if _UUID_RE.fullmatch(part):
			r = part
			break
	if not r and 3 <= len(t_path.parents) and 'logs' == t_path.parent.name and '.system_generated' == t_path.parents[1].name:
		r = _SAFE_CID_RE.sub('-', t_path.parents[2].name).strip('-.')[:48]
	if not r:
		r = hashlib.sha256(str(t_path).casefold().encode('utf-8')).hexdigest()[:16]
	return r
# 2026-12-07 "Add ExecutionReceiptRepository and migrate Issue-First gate off command regexes": https://github.com/dmitry-ai/harness/issues/565
# 2026-12-21 "Implement turn sidecar cleanup with trace dedup and daemon quota client": https://github.com/dmitry-ai/harness/issues/809
# @used-by :func:`_hydrate_index_rows()`
# @used-by :func:`_parse_jsonl_prefix()`
# @used-by :func:`_to_index_entry()`
def _extract_meta(src: Mapping[str, Any]) -> dict[str, Any]:
	meta = {k: src[k] for k in _META_KEYS if k in src}
	for sk in _OPT_STR_KEYS:
		val = src.get(sk)
		if isinstance(val, str) and val.strip():
			meta[sk] = val
	for nk in _OPT_TOKEN_KEYS:
		val = src.get(nk)
		if int is type(val):
			meta[nk] = val
	return meta
# @used-by :func:`dfh_resolve_index_path()`
def _find_turns_dir(cwd: Path | None) -> Path | None:
	r: Path | None = None
	if None is not cwd:
		cur = Path(cwd).resolve()
		for anc in (cur, *cur.parents):
			v2_data = anc / '\ua616' / 'data'
			v1_data = anc / '_' / '\ua616' / 'data'
			if v2_data.is_dir():
				r = v2_data / 'turns'
				break
			if v1_data.is_dir():
				r = v1_data / 'turns'
				break
	return r
# 2026-12-01 "Use LazyTranscriptRowProxy with byte-range content loading for trace-index": https://github.com/dmitry-ai/harness/issues/490
# 2026-12-21 "Implement turn sidecar cleanup with trace dedup and daemon quota client": https://github.com/dmitry-ai/harness/issues/809
# @used-by :func:`_validate_disk_index()`
def _hydrate_index_rows(raw_rows: list, offset: int, t_path: Path) -> list[LazyTranscriptRowProxy] | None:
	c_reader, tc_reader = (_make_field_reader(t_path, 'content'), _make_field_reader(t_path, 'tool_calls'))
	rows: list[LazyTranscriptRowProxy] = []
	ok = True
	for item in raw_rows:
		lo, ll = (item.get('line_offset'), item.get('line_len')) if isinstance(item, dict) else (None, None)
		if not _is_valid_span(lo, ll, offset):
			ok = False
			break
		meta = _extract_meta(item)
		has_c, has_cc = (bool(item.get('has_content')), bool(item.get('has_compacted_calls')))
		# 2026-12-22 "Eliminate quadratic PreToolUse trace indexing via append-only journal and shared span reader": https://github.com/dmitry-ai/harness/issues/835
		rows.append(LazyTranscriptRowProxy(meta, line_offset=lo, line_len=ll, has_content=has_c, hydrated=not has_c, content_loader=c_reader if has_c else None, has_compacted_calls=has_cc, calls_loader=tc_reader if has_cc else None, compaction_checked=bool(item.get('compaction_checked'))))
	return rows if ok else None
# 2026-12-01 "Use LazyTranscriptRowProxy with byte-range content loading for trace-index": https://github.com/dmitry-ai/harness/issues/490
# @used-by :func:`_parse_saved_bounds()`
def _is_valid_saved_header(saved: dict | None, source: str) -> bool:
	return isinstance(saved, dict) and _INDEX_VERSION == saved.get('version') and True is saved.get('has_ts_meta') and source == saved.get('source') and isinstance(saved.get('rows'), list)
# 2026-12-01 "Use LazyTranscriptRowProxy with byte-range content loading for trace-index": https://github.com/dmitry-ai/harness/issues/490
# @used-by :func:`_hydrate_index_rows()`
def _is_valid_span(lo: Any, ll: Any, offset: int) -> bool:
	return bool not in (type(lo), type(ll)) and isinstance(lo, int) and isinstance(ll, int) and 0 <= lo and 0 < ll and lo + ll <= offset
# 2026-12-01 "Use LazyTranscriptRowProxy with byte-range content loading for trace-index": https://github.com/dmitry-ai/harness/issues/490
# 2026-12-21 "Implement turn sidecar cleanup with trace dedup and daemon quota client": https://github.com/dmitry-ai/harness/issues/809
# 2026-12-22 "Eliminate quadratic PreToolUse trace indexing via append-only journal and shared span reader": https://github.com/dmitry-ai/harness/issues/835
# @used-by :func:`_hydrate_index_rows()`
def _make_field_reader(t_path: Path, field: str) -> Callable[[int, int], Any]:
	return TranscriptSpanReader.make_loader(t_path, field)
# 2026-12-27
# "Introduce RFC 8259 LF-only JsonlLineCodec across core trace readers":
# https://github.com/dmitry-ai/harness/issues/1102
# @used-by :func:`_read_full_file()`
# @used-by :func:`_read_incremental_tail()`
# @used-by :func:`dfh_parse_jsonl_bytes()`
def _parse_jsonl_prefix(raw: bytes, *, base_offset: int=0) -> tuple[list[LazyTranscriptRowProxy], int, bool]:
	entries, consumed, truncated = JsonlLineCodec.parse_bytes_prefix(raw, base_offset=base_offset)
	rows = [LazyTranscriptRowProxy(_extract_meta(obj), line_offset=lo, line_len=ll, has_content='content' in obj, content=obj['content'] if 'content' in obj else None, hydrated=True) for lo, ll, obj in entries]
	return (rows, consumed, truncated)
# 2026-12-01 "Use LazyTranscriptRowProxy with byte-range content loading for trace-index": https://github.com/dmitry-ai/harness/issues/490
# @used-by :func:`_validate_disk_index()`
def _parse_saved_bounds(saved: dict | None, source: str, total_bytes: int) -> tuple[int, int, int] | None:
	r: tuple[int, int, int] | None = None
	if _is_valid_saved_header(saved, source):
		try:
			offset, plen, tlen = (int(saved.get('offset', -1)), int(saved.get('prefix_len', -1)), int(saved.get('tail_len', -1)))
		except (TypeError, ValueError):
			offset, plen, tlen = (-1, -1, -1)
		if 0 <= offset <= total_bytes and 0 <= plen <= offset and 0 <= tlen <= offset:
			r = (offset, plen, tlen)
	return r
# 2026-12-01 "Use LazyTranscriptRowProxy with byte-range content loading for trace-index": https://github.com/dmitry-ai/harness/issues/490
# @used-by :func:`_read_with_handle()`
def _read_full_file(fh, source: str, total_bytes: int, idx_path: Path | None) -> tuple[list[LazyTranscriptRowProxy], int, bool]:
	fh.seek(0)
	raw = fh.read()
	# 2026-12-27
	# "Introduce RFC 8259 LF-only JsonlLineCodec across core trace readers":
	# https://github.com/dmitry-ai/harness/issues/1102
	rows, consumed, truncated = _parse_jsonl_prefix(raw, base_offset=0)
	_save_disk_index(idx_path, fh, source, consumed, rows)
	return (rows, len(raw), truncated)
# 2026-12-01 "Use LazyTranscriptRowProxy with byte-range content loading for trace-index": https://github.com/dmitry-ai/harness/issues/490
# 2026-12-22 "Eliminate quadratic PreToolUse trace indexing via append-only journal and shared span reader": https://github.com/dmitry-ai/harness/issues/835
# @used-by :func:`_read_with_handle()`
def _read_incremental_tail(fh, saved_rows: list[LazyTranscriptRowProxy], offset: int, source: str, total_bytes: int, idx_path: Path | None, *, prior_delta_rows: int=0) -> tuple[list[LazyTranscriptRowProxy], int, bool]:
	fh.seek(offset)
	tail_raw = fh.read()
	# 2026-12-27
	# "Introduce RFC 8259 LF-only JsonlLineCodec across core trace readers":
	# https://github.com/dmitry-ai/harness/issues/1102
	added, consumed, truncated = _parse_jsonl_prefix(tail_raw, base_offset=offset)
	r = [*saved_rows, *added]
	TraceStepJournal.append_delta(idx_path, fh, source, offset, offset + consumed, r, added, prior_delta_rows, to_entry=_to_index_entry, read_slice_sha256=_read_slice_sha256, replace_bytes=dfh_replace_bytes)
	return (r, len(tail_raw), truncated)
# @used-by :func:`_read_incremental_tail()`
# @used-by :func:`_save_disk_index()`
# @used-by :func:`_validate_disk_index()`
def _read_slice_sha256(fh, start: int, length: int) -> str:
	fh.seek(start)
	return hashlib.sha256(fh.read(length)).hexdigest() if 0 < length else ''
# 2026-12-01 "Protect trace-index writes with non-blocking try-lock balking": https://github.com/dmitry-ai/harness/issues/489
# 2026-12-01 "Use LazyTranscriptRowProxy with byte-range content loading for trace-index": https://github.com/dmitry-ai/harness/issues/490
# 2026-12-21 "Implement turn sidecar cleanup with trace dedup and daemon quota client": https://github.com/dmitry-ai/harness/issues/809
# 2026-12-22 "Eliminate quadratic PreToolUse trace indexing via append-only journal and shared span reader": https://github.com/dmitry-ai/harness/issues/835
# @used-by :func:`_read_full_file()`
def _save_disk_index(idx_path: Path | None, fh, source: str, total_bytes: int, rows: Sequence[Mapping[str, Any]]) -> None:
	TraceStepJournal.save_full(idx_path, fh, source, total_bytes, rows, to_entry=_to_index_entry, read_slice_sha256=_read_slice_sha256, replace_bytes=dfh_replace_bytes)
# 2026-12-01 "Use LazyTranscriptRowProxy with byte-range content loading for trace-index": https://github.com/dmitry-ai/harness/issues/490
# 2026-12-21 "Implement turn sidecar cleanup with trace dedup and daemon quota client": https://github.com/dmitry-ai/harness/issues/809
# 2026-12-22 "Eliminate quadratic PreToolUse trace indexing via append-only journal and shared span reader": https://github.com/dmitry-ai/harness/issues/835
# @used-by :func:`_read_incremental_tail()`
# @used-by :func:`_save_disk_index()`
def _to_index_entry(row: Mapping[str, Any], *, git_cache: dict[str, Any] | None=None, prev_files: dict[str, str] | None=None, repo_hint: Path | None=None) -> dict[str, Any]:
	entry = row.index_entry() if isinstance(row, LazyTranscriptRowProxy) else _extract_meta(row)
	tcs = entry.get('tool_calls')
	if isinstance(tcs, list) and (not entry.get('has_compacted_calls')) and (not entry.get('compaction_checked')) and any((isinstance(tc, Mapping) and tc.get('name') in ('edit_file', 'write_file') for tc in tcs)):
		from Df.Harness.Hook.TracePayloadCompactor import TracePayloadCompactor
		entry['tool_calls'], chg = TracePayloadCompactor.compact_tool_calls(tcs, {} if None is git_cache else git_cache, {} if None is prev_files else prev_files, repo_hint)
		entry['compaction_checked'] = True
		if chg:
			entry['has_compacted_calls'] = True
	return entry
# 2026-12-01 "Use LazyTranscriptRowProxy with byte-range content loading for trace-index": https://github.com/dmitry-ai/harness/issues/490
# @used-by :func:`_read_with_handle()`
def _validate_disk_index(fh, saved: dict | None, source: str, total_bytes: int, t_path: Path) -> tuple[list[LazyTranscriptRowProxy], int] | None:
	r: tuple[list[LazyTranscriptRowProxy], int] | None = None
	bounds = _parse_saved_bounds(saved, source, total_bytes)
	if None is not bounds:
		offset, plen, tlen = bounds
		if saved.get('prefix_sha256') == _read_slice_sha256(fh, 0, plen) and saved.get('tail_sha256') == _read_slice_sha256(fh, offset - tlen, tlen):
			proxies = _hydrate_index_rows(saved['rows'], offset, t_path)
			if None is not proxies:
				r = (proxies, offset)
	return r
# @used-by :mod:`agent_tools.trace_event_cache`
# @used-by tests/21–40/36.py::T36::t18
# @used-by tests/81–100/99.py::T99::t4
# @used-by tests/81–100/99.py::T99::t5
def dfh_clear_in_process_trace_cache() -> None:
	with MEM_LOCK:
		MEM_CACHE.clear()
	# 2026-12-22 "Eliminate quadratic PreToolUse trace indexing via append-only journal and shared span reader": https://github.com/dmitry-ai/harness/issues/835
	ActiveSegmentCache.clear()
# 2026-12-22 "Eliminate quadratic PreToolUse trace indexing via append-only journal and shared span reader": https://github.com/dmitry-ai/harness/issues/835
# @used-by :func:`dfh_load_disk_index()`
# @used-by :func:`dfh_read_from_disk()`
def _load_base_disk_index(idx_path: Path | None) -> dict | None:
	r: dict | None = None
	if None is not idx_path and idx_path.is_file():
		try:
			raw = json.loads(idx_path.read_text(encoding='utf-8'))
			if isinstance(raw, dict):
				r = raw
		except (OSError, ValueError):
			r = None
	return r
# 2026-12-22 "Eliminate quadratic PreToolUse trace indexing via append-only journal and shared span reader": https://github.com/dmitry-ai/harness/issues/835
# @used-by :meth:`Df.Harness.Issue.IssueFirstCheckpointStore.IssueFirstCheckpointStore.__index_hashes()`
# @used-by :meth:`Df.Harness.Journal.ArtifactBackfillReconciler.ArtifactBackfillReconciler.__load_ag_rows()`
# @used-by :meth:`Df.Harness.Tdd.TddCheckpointProjection.TddCheckpointProjection.__index_hashes()`
# @used-by :mod:`agent_tools.trace_event_cache`
# @used-by tests/81–100/99.py::T99::t4
def dfh_load_disk_index(idx_path: Path | None) -> dict | None:
	return TraceStepJournal.load_combined(idx_path, _load_base_disk_index(idx_path))[0]
# 2026-12-01 "Use LazyTranscriptRowProxy with byte-range content loading for trace-index": https://github.com/dmitry-ai/harness/issues/490
# @used-by :mod:`agent_tools.trace_event_cache`
# @used-by tests/41–60/51.py::T51::t11
def dfh_parse_jsonl_bytes(raw: bytes, *, base_offset: int=0) -> list[LazyTranscriptRowProxy] | None:
	# 2026-12-27
	# "Introduce RFC 8259 LF-only JsonlLineCodec across core trace readers":
	# https://github.com/dmitry-ai/harness/issues/1102
	try:
		rows, _, truncated = _parse_jsonl_prefix(raw, base_offset=base_offset)
		r: list[LazyTranscriptRowProxy] | None = None if truncated else rows
	except ValueError:
		r = None
	return r
# 2026-12-22 "Eliminate quadratic PreToolUse trace indexing via append-only journal and shared span reader": https://github.com/dmitry-ai/harness/issues/835
# @used-by :func:`dfh_read_from_disk()`
def _read_with_handle(fh, saved: dict | None, delta_rows: int, source: str, total_bytes: int, idx_path: Path | None, t_path: Path) -> tuple[list[LazyTranscriptRowProxy], bool, int, bool]:
	matched = _validate_disk_index(fh, saved, source, total_bytes, t_path)
	# 2026-12-27
	# "Introduce RFC 8259 LF-only JsonlLineCodec across core trace readers":
	# https://github.com/dmitry-ai/harness/issues/1102
	if None is matched:
		rows, parsed_bytes, truncated = _read_full_file(fh, source, total_bytes, idx_path)
		hit = False
	else:
		hit = True
		saved_rows, offset = matched
		rows, parsed_bytes, truncated = (list(saved_rows), 0, False) if offset == total_bytes else _read_incremental_tail(fh, saved_rows, offset, source, total_bytes, idx_path, prior_delta_rows=delta_rows)
	return (rows, hit, parsed_bytes, truncated)
# 2026-12-01 "Use LazyTranscriptRowProxy with byte-range content loading for trace-index": https://github.com/dmitry-ai/harness/issues/490
# 2026-12-22 "Eliminate quadratic PreToolUse trace indexing via append-only journal and shared span reader": https://github.com/dmitry-ai/harness/issues/835
# @used-by :meth:`Df.Harness.Hook.TraceEventCache.TraceEventCache.run()`
# @used-by :mod:`agent_tools.trace_event_cache`
# @used-by tests/81–100/99.py::T99::t5
def dfh_read_from_disk(t_path: Path, source: str, total_bytes: int, idx_path: Path | None) -> tuple[list[LazyTranscriptRowProxy], bool, int, bool]:
	saved, delta_rows = TraceStepJournal.load_combined(idx_path, _load_base_disk_index(idx_path))
	# 2026-12-27
	# "Introduce RFC 8259 LF-only JsonlLineCodec across core trace readers":
	# https://github.com/dmitry-ai/harness/issues/1102
	try:
		shared = TranscriptSpanReader.get_session_handle(t_path)
		if None is not shared:
			rows, hit, parsed_bytes, truncated = _read_with_handle(shared, saved, delta_rows, source, total_bytes, idx_path, t_path)
		else:
			with open(t_path, 'rb') as fh:
				rows, hit, parsed_bytes, truncated = _read_with_handle(fh, saved, delta_rows, source, total_bytes, idx_path, t_path)
	except (OSError, ValueError):
		rows, hit, parsed_bytes, truncated = ([], False, 0, True)
	return (rows, hit, parsed_bytes, truncated)
# @used-by :meth:`Df.Harness.Hook.TraceEventCache.TraceEventCache.run()`
# @used-by :meth:`Df.Harness.Issue.IssueFirstCheckpointStore.IssueFirstCheckpointStore.__resolve_cp_path()`
# @used-by :meth:`Df.Harness.Tdd.TddCheckpointProjection.TddCheckpointProjection.__resolve_cp_path()`
# @used-by :mod:`agent_tools.trace_event_cache`
def dfh_resolve_effective_transcript(transcript_path: Path) -> Path:
	t_path = Path(transcript_path)
	if 'transcript.jsonl' == t_path.name:
		full_sib = t_path.parent / 'transcript_full.jsonl'
		if full_sib.is_file():
			t_path = full_sib
	return t_path
# @used-by :meth:`Df.Harness.Hook.TraceEventCache.TraceEventCache.run()`
# @used-by :meth:`Df.Harness.Issue.IssueFirstCheckpointStore.IssueFirstCheckpointStore.__index_hashes()`
# @used-by :meth:`Df.Harness.Issue.IssueFirstCheckpointStore.IssueFirstCheckpointStore.__resolve_cp_path()`
# @used-by :meth:`Df.Harness.Tdd.TddCheckpointProjection.TddCheckpointProjection.__index_hashes()`
# @used-by :meth:`Df.Harness.Tdd.TddCheckpointProjection.TddCheckpointProjection.__resolve_cp_path()`
# @used-by :mod:`agent_tools.trace_event_cache`
def dfh_resolve_index_path(t_path: Path, cwd: Path | None) -> Path | None:
	turns_dir = _find_turns_dir(cwd)
	return None if None is turns_dir else turns_dir / f'{_conversation_id_for(t_path)}-trace-index.json'
# 2026-12-01 "Use LazyTranscriptRowProxy with byte-range content loading for trace-index": https://github.com/dmitry-ai/harness/issues/490
# @used-by :meth:`Df.Harness.Hook.TraceEventCache.TraceEventCache.run()`
# @used-by :mod:`agent_tools.trace_event_cache`
def dfh_store_mem_cache(mem_key: tuple[str, int, int], rows: Sequence[Mapping[str, Any]]) -> None:
	with MEM_LOCK:
		if 64 < len(MEM_CACHE):
			MEM_CACHE.clear()
		MEM_CACHE[mem_key] = list(rows)