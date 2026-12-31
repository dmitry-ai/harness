# 2026-12-22 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-22 "Eliminate quadratic PreToolUse trace indexing via append-only journal and shared span reader": https://github.com/dmitry-ai/harness/issues/835
from __future__ import annotations
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path
from typing import Any
import json
import os
class TranscriptSpanReader:
	__SESSION_HANDLES: ContextVar[dict[str, Any] | None] = ContextVar('dfh_transcript_span_handles', default=None)
	# @used-by :meth:`TranscriptSpanReader.read_field()`
	@staticmethod
	def __read_from_handle(fh: Any, field: str, line_offset: int, line_len: int) -> Any:
		r: Any = None
		try:
			fh.seek(line_offset)
			raw = fh.read(line_len)
			if len(raw) == line_len:
				obj = json.loads(raw.decode('utf-8', errors='replace'))
				if isinstance(obj, dict) and field in obj:
					r = obj[field]
		except (OSError, ValueError):
			r = None
		return r
	# @used-by :func:`Df.Harness.lib.hook_trace_cache.dfh_read_from_disk()`
	# @used-by :meth:`Df.Harness.Gate.RuleReadWindowStore.RuleReadWindowStore.__with_handle()`
	# @used-by :meth:`Df.Harness.Issue.IssueFirstCheckpointStore.IssueFirstCheckpointStore.__with_handle()`
	# @used-by :meth:`Df.Harness.Tdd.TddCheckpointProjection.TddCheckpointProjection.__with_handle()`
	# @used-by :meth:`TranscriptSpanReader.read_field()`
	# @used-by tests/201–220/202.py::T202::t10
	# @used-by tests/21–40/36.py::T36::t17
	# @used-by tests/21–40/36.py::T36::t18
	@classmethod
	def get_session_handle(cls, t_path: Path) -> Any:
		pool = cls.__SESSION_HANDLES.get()
		r: Any = None
		if None is not pool:
			key = os.path.normcase(str(t_path))
			fh = pool.get(key)
			if None is fh:
				# 2026-12-31
				# "Guard TranscriptSpanReader handle registration against BaseException leaks":
				# https://github.com/dmitry-ai/harness/issues/1468
				registered, fh = (False, open(t_path, 'rb'))
				try:
					pool[key] = fh
					registered = True
				finally:
					if not registered:
						fh.close()
			r = fh
		return r
	# @used-by :func:`Df.Harness.lib.hook_trace_cache._make_field_reader()`
	@classmethod
	def make_loader(cls, t_path: Path, field: str) -> Callable[[int, int], Any]:
		# @used-by :meth:`TranscriptSpanReader.make_loader()`
		def _read(line_offset: int, line_len: int) -> Any:
			return cls.read_field(t_path, field, line_offset, line_len)
		return _read
	# @used-by :meth:`TranscriptSpanReader.make_loader()`
	@classmethod
	def read_field(cls, t_path: Path, field: str, line_offset: int, line_len: int) -> Any:
		r: Any = None
		if 0 <= line_offset and 0 < line_len:
			try:
				fh = cls.get_session_handle(t_path)
				if None is not fh:
					r = cls.__read_from_handle(fh, field, line_offset, line_len)
				else:
					with open(t_path, 'rb') as local_fh:
						r = cls.__read_from_handle(local_fh, field, line_offset, line_len)
			except OSError:
				r = None
		return r
	# @used-by :meth:`Df.Harness.Gate.PreToolRegistry.PreToolRegistry.run()`
	# @used-by :meth:`Df.Harness.Hook.RulesServerGate.RulesServerGate.__run_strict()`
	# @used-by :meth:`Df.Harness.Issue.IssueFirstCheckpointStore.IssueFirstCheckpointStore.extract_incremental_with_stats()`
	# @used-by :meth:`Df.Harness.Issue.IssueFirstPreToolEvaluator.IssueFirstPreToolEvaluator.extract_antigravity_events()`
	# @used-by :meth:`Df.Harness.Tdd.EventsExtractor.EventsExtractor.extract()`
	# @used-by :meth:`Df.Harness.Tdd.TddCheckpointProjection.TddCheckpointProjection.evaluate_pre_tool_with_stats()`
	# @used-by tests/201–220/202.py::T202::t10
	# @used-by tests/81–100/98.py::T98::t3
	@classmethod
	@contextmanager
	def session(cls) -> Iterator[None]:
		if None is not cls.__SESSION_HANDLES.get():
			yield
		else:
			pool: dict[str, Any] = {}
			tok = cls.__SESSION_HANDLES.set(pool)
			try:
				yield
			finally:
				cls.__SESSION_HANDLES.reset(tok)
				for fh in pool.values():
					try:
						fh.close()
					except OSError:
						pass
				pool.clear()