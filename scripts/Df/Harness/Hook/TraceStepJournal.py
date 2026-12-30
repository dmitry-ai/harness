# 2026-12-22 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-22 "Eliminate quadratic PreToolUse trace indexing via append-only journal and shared span reader": https://github.com/dmitry-ai/harness/issues/835
from __future__ import annotations
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any
# 2026-12-27
# "Introduce RFC 8259 LF-only JsonlLineCodec across core trace readers":
# https://github.com/dmitry-ai/harness/issues/1102
from Df.Harness.Codec.JsonlLineCodec import JsonlLineCodec
# 2026-12-31
# "Truncate NUL tails and fsync durable JSONL appenders": https://github.com/dmitry-ai/harness/issues/1436
from Df.Harness.Receipt.AtomicJsonlAppender import AtomicJsonlAppender
from Df.Harness.lib.storage import dfh_locked
import json
class TraceStepJournal:
	COMPACT_THRESHOLD = 250
	INDEX_VERSION = 2
	_PREFIX_BYTES = 4096
	_TAIL_BYTES = 256
	# @used-by :meth:`TraceStepJournal.__inspect_locked_tip()`
	# @used-by :meth:`TraceStepJournal.load_combined()`
	@classmethod
	def __apply_journal_lines(cls, jpath: Path, base: dict[str, Any]) -> tuple[dict[str, Any], int, bool, int]:
		rows, offset = (list(base['rows']), int(base['offset']))
		tlen, tsha, delta_count, corrupt, valid_bytes = (base.get('tail_len', 0), base.get('tail_sha256', ''), 0, False, 0)
		try:
			# 2026-12-27
			# "Introduce RFC 8259 LF-only JsonlLineCodec across core trace readers":
			# https://github.com/dmitry-ai/harness/issues/1102
			raw_lines = JsonlLineCodec.split_bytes_keepends(jpath.read_bytes())
		except OSError:
			raw_lines = []
		for raw_ln in raw_lines:
			if not raw_ln.strip():
				valid_bytes += len(raw_ln)
				continue
			parsed = cls.__parse_delta_line(raw_ln.decode('utf-8', errors='replace'), offset)
			if None is parsed:
				corrupt = True
				break
			offset, tlen, tsha, added = parsed
			rows.extend(added)
			delta_count += len(added)
			valid_bytes += len(raw_ln)
		return ({**base, 'offset': offset, 'rows': rows, 'tail_len': tlen, 'tail_sha256': tsha}, delta_count, corrupt, valid_bytes)
	# @used-by :meth:`TraceStepJournal.append_delta()`
	@classmethod
	def __inspect_locked_tip(cls, idx_path: Path) -> tuple[int, int, bool, int] | None:
		r: tuple[int, int, bool, int] | None = None
		base = cls.__read_base_dict(idx_path)
		if None is not base:
			jpath = cls.journal_path(idx_path)
			if jpath.is_file():
				comb, delta_count, corrupt, valid_bytes = cls.__apply_journal_lines(jpath, base)
				r = (int(comb['offset']), delta_count, corrupt, valid_bytes)
			else:
				r = (int(base['offset']), 0, False, 0)
		return r
	# @used-by :meth:`TraceStepJournal.__apply_journal_lines()`
	@staticmethod
	def __parse_delta_line(line: str, cur_offset: int) -> tuple[int, int, str, list[Any]] | None:
		r: tuple[int, int, str, list[Any]] | None = None
		try:
			obj = json.loads(line)
		except ValueError:
			obj = None
		if isinstance(obj, dict):
			prev_off, off, tlen, tsha, added = (obj.get('prev_offset'), obj.get('offset'), obj.get('tail_len'), obj.get('tail_sha256'), obj.get('rows'))
			if int is type(prev_off) and prev_off == cur_offset and int is type(off) and cur_offset < off and int is type(tlen) and isinstance(tsha, str) and isinstance(added, list) and 0 <= tlen <= off:
				r = (off, tlen, tsha, added)
		return r
	# @used-by :meth:`TraceStepJournal.__inspect_locked_tip()`
	@staticmethod
	def __read_base_dict(idx_path: Path) -> dict[str, Any] | None:
		r: dict[str, Any] | None = None
		if idx_path.is_file():
			try:
				raw = json.loads(idx_path.read_text(encoding='utf-8'))
				if isinstance(raw, dict) and isinstance(raw.get('rows'), list) and int is type(raw.get('offset')):
					r = raw
			except (OSError, ValueError):
				r = None
		return r
	# @used-by :meth:`TraceStepJournal.append_delta()`
	@classmethod
	def __write_delta_locked(cls, idx_path: Path, fh: Any, expected_offset: int, total_bytes: int, added_rows: Sequence[Mapping[str, Any]], *, corrupt: bool, valid_bytes: int, to_entry: Callable[..., dict[str, Any]], read_slice_sha256: Callable[[Any, int, int], str]) -> None:
		git_cache, prev_files = ({}, {})
		repo_hint = idx_path.parents[3] if 3 < len(idx_path.parents) else idx_path.parent
		entries = [to_entry(row, git_cache=git_cache, prev_files=prev_files, repo_hint=repo_hint) for row in added_rows]
		tlen = min(total_bytes, cls._TAIL_BYTES)
		rec = {'offset': total_bytes, 'prev_offset': expected_offset, 'rows': entries, 'tail_len': tlen, 'tail_sha256': read_slice_sha256(fh, total_bytes - tlen, tlen)}
		line = (json.dumps(rec, ensure_ascii=False, separators=(',', ':'), sort_keys=True) + '\n').encode('utf-8')
		jpath = cls.journal_path(idx_path)
		if corrupt and jpath.is_file():
			with open(jpath, 'r+b') as jfh:
				jfh.truncate(valid_bytes)
				jfh.seek(valid_bytes)
				jfh.write(line)
				# 2026-12-31
				# "Truncate NUL tails and fsync durable JSONL appenders":
				# https://github.com/dmitry-ai/harness/issues/1436
				jfh.flush()
				AtomicJsonlAppender.fsync_if_durable(jfh.fileno(), jpath)
		else:
			with open(jpath, 'ab') as jfh:
				jfh.write(line)
				# 2026-12-31
				# "Truncate NUL tails and fsync durable JSONL appenders":
				# https://github.com/dmitry-ai/harness/issues/1436
				jfh.flush()
				AtomicJsonlAppender.fsync_if_durable(jfh.fileno(), jpath)
	# @used-by :meth:`TraceStepJournal.append_delta()`
	# @used-by :meth:`TraceStepJournal.save_full()`
	@classmethod
	def __write_full_locked(cls, idx_path: Path, fh: Any, source: str, total_bytes: int, rows: Sequence[Mapping[str, Any]], *, to_entry: Callable[..., dict[str, Any]], read_slice_sha256: Callable[[Any, int, int], str], replace_bytes: Callable[[Path, bytes], None]) -> None:
		git_cache, prev_files = ({}, {})
		repo_hint = idx_path.parents[3] if 3 < len(idx_path.parents) else idx_path.parent
		compact = [to_entry(row, git_cache=git_cache, prev_files=prev_files, repo_hint=repo_hint) for row in rows]
		plen, tlen = (min(total_bytes, cls._PREFIX_BYTES), min(total_bytes, cls._TAIL_BYTES))
		payload = {'has_ts_meta': True, 'offset': total_bytes, 'prefix_len': plen, 'prefix_sha256': read_slice_sha256(fh, 0, plen), 'rows': compact, 'source': source, 'tail_len': tlen, 'tail_sha256': read_slice_sha256(fh, total_bytes - tlen, tlen), 'version': cls.INDEX_VERSION}
		replace_bytes(idx_path, (json.dumps(payload, ensure_ascii=False, indent='\t', sort_keys=True) + '\n').encode('utf-8'))
		cls.journal_path(idx_path).unlink(missing_ok=True)
	# @used-by :func:`Df.Harness.lib.hook_trace_cache._read_incremental_tail()`
	# @used-by tests/181–200/197.py::T197::t3
	@classmethod
	def append_delta(cls, idx_path: Path | None, fh: Any, source: str, expected_offset: int, total_bytes: int, all_rows: Sequence[Mapping[str, Any]], added_rows: Sequence[Mapping[str, Any]], prior_delta_rows: int, *, to_entry: Callable[..., dict[str, Any]], read_slice_sha256: Callable[[Any, int, int], str], replace_bytes: Callable[[Path, bytes], None]) -> None:
		if None is not idx_path and expected_offset < total_bytes:
			try:
				with dfh_locked(idx_path.with_suffix('.lock'), timeout=0):
					tip = cls.__inspect_locked_tip(idx_path)
					if None is tip or cls.COMPACT_THRESHOLD <= tip[1] + len(added_rows) or cls.COMPACT_THRESHOLD <= prior_delta_rows + len(added_rows):
						cls.__write_full_locked(idx_path, fh, source, total_bytes, all_rows, to_entry=to_entry, read_slice_sha256=read_slice_sha256, replace_bytes=replace_bytes)
					elif tip[0] == expected_offset:
						cls.__write_delta_locked(idx_path, fh, expected_offset, total_bytes, added_rows, corrupt=tip[2], valid_bytes=tip[3], to_entry=to_entry, read_slice_sha256=read_slice_sha256)
			except (OSError, TimeoutError):
				pass
	# @used-by :meth:`TraceStepJournal.__inspect_locked_tip()`
	# @used-by :meth:`TraceStepJournal.__write_delta_locked()`
	# @used-by :meth:`TraceStepJournal.__write_full_locked()`
	# @used-by :meth:`TraceStepJournal.load_combined()`
	# @used-by tests/181–200/197.py::T197::t3
	# @used-by tests/81–100/99.py::T99::t6
	@staticmethod
	def journal_path(idx_path: Path) -> Path:
		return idx_path.with_name(f'{idx_path.stem}.journal.jsonl')
	# @used-by :func:`Df.Harness.lib.hook_trace_cache.dfh_load_disk_index()`
	# @used-by :func:`Df.Harness.lib.hook_trace_cache.dfh_read_from_disk()`
	# @used-by tests/181–200/197.py::T197::t3
	# @used-by tests/81–100/99.py::T99::t6
	@classmethod
	def load_combined(cls, idx_path: Path | None, base: dict[str, Any] | None) -> tuple[dict[str, Any] | None, int]:
		r: tuple[dict[str, Any] | None, int] = (base, 0)
		if None is not idx_path and isinstance(base, dict) and isinstance(base.get('rows'), list) and int is type(base.get('offset')):
			jpath = cls.journal_path(idx_path)
			if jpath.is_file():
				comb, delta_count, _, _ = cls.__apply_journal_lines(jpath, base)
				r = (comb, delta_count)
		return r
	# @used-by :func:`Df.Harness.lib.hook_trace_cache._save_disk_index()`
	@classmethod
	def save_full(cls, idx_path: Path | None, fh: Any, source: str, total_bytes: int, rows: Sequence[Mapping[str, Any]], *, to_entry: Callable[..., dict[str, Any]], read_slice_sha256: Callable[[Any, int, int], str], replace_bytes: Callable[[Path, bytes], None]) -> None:
		if None is not idx_path:
			try:
				with dfh_locked(idx_path.with_suffix('.lock'), timeout=0):
					cls.__write_full_locked(idx_path, fh, source, total_bytes, rows, to_entry=to_entry, read_slice_sha256=read_slice_sha256, replace_bytes=replace_bytes)
			except (OSError, TimeoutError):
				pass