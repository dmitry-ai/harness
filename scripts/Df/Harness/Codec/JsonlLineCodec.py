# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
# 2026-12-28
# "Migrate transcript and rollout JSONL readers to JsonlLineCodec":
# https://github.com/dmitry-ai/harness/issues/1141
from collections.abc import Iterator
from pathlib import Path
from typing import Any
import json
# 2026-12-27
# "Introduce RFC 8259 LF-only JsonlLineCodec across core trace readers":
# https://github.com/dmitry-ai/harness/issues/1102
class JsonlLineCodec:
	# 2026-12-27
	# "Introduce RFC 8259 LF-only JsonlLineCodec across core trace readers":
	# https://github.com/dmitry-ai/harness/issues/1102
	# @used-by :meth:`JsonlLineCodec.__decode_raw_line()`
	# @used-by :meth:`JsonlLineCodec.parse_bytes_prefix()`
	# @used-by :meth:`JsonlLineCodec.parse_step_tail_lines()`
	@staticmethod
	def __bom_len(line_bytes: bytes, *, at_start: bool) -> int:
		return 3 if at_start and line_bytes.startswith(b'\xef\xbb\xbf') else 0
	# 2026-12-28
	# "Migrate transcript and rollout JSONL readers to JsonlLineCodec":
	# https://github.com/dmitry-ai/harness/issues/1141
	# @used-by :meth:`JsonlLineCodec.iter_lines()`
	# @used-by :meth:`JsonlLineCodec.read_first_line()`
	@classmethod
	def __decode_raw_line(cls, raw: bytes, *, at_start: bool) -> str:
		body = raw[:-1] if raw.endswith(b'\n') else raw
		body = body[:-1] if body.endswith(b'\r') else body
		return body[cls.__bom_len(body, at_start=at_start):].decode('utf-8', errors='replace')
	# 2026-12-28
	# "Migrate Codex and checkpoint JSONL readers to JsonlLineCodec":
	# https://github.com/dmitry-ai/harness/issues/1142
	# @used-by :meth:`JsonlLineCodec.parse_step_tail_lines()`
	@staticmethod
	def __is_step_tail_row(obj: Any) -> bool:
		return isinstance(obj, dict) and 'USER_INPUT' != obj.get('type') and int is type(obj.get('step_index'))
	# 2026-12-27
	# "Introduce RFC 8259 LF-only JsonlLineCodec across core trace readers":
	# https://github.com/dmitry-ai/harness/issues/1102
	# @used-by :meth:`JsonlLineCodec.read_jsonl_dicts()`
	@classmethod
	def __parse_dict_lines(cls, text: str, *, strict: bool) -> list[dict[str, Any]]:
		rows: list[dict[str, Any]] = []
		for line in cls.split_lines(text):
			# 2026-12-31
			# "Truncate NUL tails and fsync durable JSONL appenders":
			# https://github.com/dmitry-ai/harness/issues/1436
			cleaned = line if strict else line.strip('\x00')
			if cleaned.strip(' \t\r'):
				obj = json.loads(cleaned)
				if isinstance(obj, dict):
					rows.append(obj)
				elif strict:
					raise ValueError('JSONL record must be a JSON object')
		return rows
	# 2026-12-31
	# "Truncate NUL tails and fsync durable JSONL appenders":
	# https://github.com/dmitry-ai/harness/issues/1436
	# @used-by :meth:`JsonlLineCodec.parse_bytes_prefix()`
	@staticmethod
	def __strip_nul_span(lb: bytes, bom: int) -> tuple[int, int, str]:
		span = lb[bom:]
		lead = len(span) - len(span.lstrip(b'\x00'))
		body = span[lead:]
		emit_len = len(body.rstrip(b' \t\r\n\x00')) if b'\x00' in body else len(body)
		return (bom + lead, emit_len, body.decode('utf-8', errors='replace').strip(' \t\r\n\x00'))
	# 2026-12-28
	# "Migrate telemetry and archive JSONL readers to JsonlLineCodec":
	# https://github.com/dmitry-ai/harness/issues/1143
	# @used-by :meth:`Df.Harness.Arch.ConvergenceLedger.ConvergenceLedger.__jsonl_compacted()`
	# @used-by :meth:`Df.Harness.Arch.ConvergenceLedger.ConvergenceLedger.detect_proof_compaction()`
	# @used-by :meth:`Df.Harness.Journal.ConflictReconcileCompatibility.ConflictReconcileCompatibility.__read_segment_window()`
	# @used-by tests/101–120/102.py::T102::t5
	# @used-by tests/181–200/197.py::T197::t4
	@classmethod
	def iter_file_dicts(cls, path: Path | str) -> Iterator[dict[str, Any]]:
		for line in cls.iter_lines(path):
			# 2026-12-31
			# "Truncate NUL tails and fsync durable JSONL appenders":
			# https://github.com/dmitry-ai/harness/issues/1436
			cleaned = line.strip('\x00')
			if cleaned.strip(' \t\r'):
				try:
					obj = json.loads(cleaned)
				except ValueError:
					obj = None
				if isinstance(obj, dict):
					yield obj
	# 2026-12-28
	# "Migrate Codex and checkpoint JSONL readers to JsonlLineCodec":
	# https://github.com/dmitry-ai/harness/issues/1142
	# @used-by :func:`Df.Harness.lib.codex_trace._parse_codex_rollout_rows()`
	# @used-by :meth:`Df.Harness.Platform.Codex.TokenSummarizer.TokenSummarizer.__scan_file()`
	# @used-by tests/101–120/102.py::T102::t1
	@classmethod
	def iter_indexed_lines(cls, source: bytes | bytearray | Path | str) -> Iterator[tuple[int, str]]:
		if isinstance(source, (bytes, bytearray)):
			yield from enumerate(cls.split_lines(bytes(source).decode('utf-8-sig')))
		else:
			yield from enumerate(cls.iter_lines(source))
	# 2026-12-28
	# "Migrate transcript and rollout JSONL readers to JsonlLineCodec":
	# https://github.com/dmitry-ai/harness/issues/1141
	# @used-by :meth:`Df.Harness.Meta.MetricsSummarizer.MetricsSummarizer.__detect_trace_formats()`
	# @used-by :meth:`Df.Harness.Meta.MetricsSummarizer.MetricsSummarizer.__scan_ag_file()`
	# @used-by :meth:`Df.Harness.Meta.TranscriptReader.TranscriptReader.__iter_indexed_jsonl_dicts()`
	# @used-by :meth:`JsonlLineCodec.iter_file_dicts()`
	# @used-by :meth:`JsonlLineCodec.iter_indexed_lines()`
	# @used-by :meth:`JsonlLineCodec.read_indexed_dicts()`
	# @used-by tests/81–100/99.py::T99::t11
	@classmethod
	def iter_lines(cls, path: Path | str) -> Iterator[str]:
		fp = Path(path)
		if fp.is_file():
			try:
				with fp.open('rb') as fh:
					for idx, raw in enumerate(fh):
						yield cls.__decode_raw_line(raw, at_start=0 == idx)
			except OSError:
				pass
	# 2026-12-27
	# "Introduce RFC 8259 LF-only JsonlLineCodec across core trace readers":
	# https://github.com/dmitry-ai/harness/issues/1102
	# @used-by :func:`Df.Harness.lib.hook_trace_cache._parse_jsonl_prefix()`
	# @used-by tests/181–200/197.py::T197::t4
	# @used-by tests/81–100/99.py::T99::t2
	@classmethod
	def parse_bytes_prefix(cls, raw: bytes, *, base_offset: int=0) -> tuple[list[tuple[int, int, dict[str, Any]]], int, bool]:
		entries: list[tuple[int, int, dict[str, Any]]] = []
		pos, consumed, truncated = (0, 0, False)
		for lb in cls.split_bytes_keepends(raw):
			bom = cls.__bom_len(lb, at_start=0 == base_offset + pos)
			# 2026-12-31
			# "Truncate NUL tails and fsync durable JSONL appenders":
			# https://github.com/dmitry-ai/harness/issues/1436
			off, emit_len, trimmed = cls.__strip_nul_span(lb, bom)
			if trimmed:
				try:
					obj = json.loads(trimmed)
				except ValueError:
					if lb.endswith(b'\n'):
						raise
					truncated = True
					break
				if isinstance(obj, dict):
					entries.append((base_offset + pos + off, emit_len, obj))
			pos += len(lb)
			consumed = pos
		return (entries, consumed, truncated)
	# 2026-12-27
	# "Introduce RFC 8259 LF-only JsonlLineCodec across core trace readers":
	# https://github.com/dmitry-ai/harness/issues/1102
	# @used-by :func:`Df.Harness.lib.shadow_clone.dfh_build_stop_transcript()`
	# @used-by :func:`Df.Harness.lib.trace_common.dfh_read_jsonl_objects()`
	# @used-by tests/81–100/99.py::T99::t13
	@classmethod
	def parse_jsonl_objects(cls, source: bytes | bytearray | Path | str, *, partial_error: str | None=None) -> list[Any]:
		raw = bytes(source) if isinstance(source, (bytes, bytearray)) else Path(source).read_bytes()
		lines = cls.split_lines(raw.decode('utf-8-sig'))
		try:
			r = [json.loads(line) for line in lines if line.strip(' \t\r')]
		except ValueError as exc:
			if None is not partial_error:
				raise ValueError(partial_error) from exc
			raise
		return r
	# 2026-12-28
	# "Migrate Codex and checkpoint JSONL readers to JsonlLineCodec":
	# https://github.com/dmitry-ai/harness/issues/1142
	# @used-by :meth:`Df.Harness.Issue.IssueFirstCheckpointStore.IssueFirstCheckpointStore.__read_byte_tail()`
	# @used-by :meth:`Df.Harness.Tdd.TddCheckpointProjection.TddCheckpointProjection.__read_byte_tail()`
	# @used-by tests/101–120/102.py::T102::t1
	@classmethod
	def parse_step_tail_lines(cls, raw: bytes, base_offset: int) -> tuple[list[dict[str, Any]], list[int]] | None:
		rows, offs, pos, ok = ([], [], base_offset, True)
		try:
			for lb in cls.split_bytes_keepends(raw):
				bom = cls.__bom_len(lb, at_start=0 == pos)
				pos += len(lb)
				if lb[bom:].strip(b' \t\r\n'):
					obj = json.loads(lb[bom:].decode('utf-8'))
					if not cls.__is_step_tail_row(obj):
						ok = False
						break
					rows.append(obj)
					offs.append(pos)
		except ValueError:
			ok = False
		return (rows, offs) if ok else None
	# 2026-12-28
	# "Migrate hook and ledger JSONL readers to JsonlLineCodec":
	# https://github.com/dmitry-ai/harness/issues/1139
	# @used-by :func:`Df.Harness.lib.hook_crash_ops.dfh_load_turn_rows()`
	# @used-by :func:`Df.Harness.lib.hook_subagent_ops._read_turn_segment()`
	# @used-by :func:`Df.Harness.lib.trace.dfh_read_ag_rows()`
	# @used-by :func:`Df.Harness.lib.trace_common.dfh_read_crashed_jsonl_objects()`
	# @used-by :meth:`Df.Harness.Gate.ScheduleGate.ScheduleGate.__read_transcript_rows()`
	# @used-by :meth:`Df.Harness.Git.LandAttemptLedger.LandAttemptLedger.__load_lines()`
	# @used-by :meth:`Df.Harness.Grounding.CommandHygieneAuditSpecification.CommandHygieneAuditSpecification.__load_jsonl_incidents()`
	# @used-by :meth:`Df.Harness.Issue.IssueFirstInheritor.IssueFirstInheritor.__read_transcript_rows()`
	# @used-by :meth:`Df.Harness.Perf.HookTimingLogRepository.HookTimingLogRepository.__read_file()`
	# @used-by tests/181–200/197.py::T197::t4
	# @used-by tests/81–100/99.py::T99::t7
	@classmethod
	def read_file_dicts(cls, path: Path | str, *, skip_invalid: bool=True) -> list[dict[str, Any]]:
		if not skip_invalid:
			r = cls.read_jsonl_dicts(path)
		else:
			r = []
			for line in cls.read_lines(path):
				# 2026-12-31
				# "Truncate NUL tails and fsync durable JSONL appenders":
				# https://github.com/dmitry-ai/harness/issues/1436
				cleaned = line.strip('\x00')
				if cleaned.strip(' \t\r'):
					try:
						obj = json.loads(cleaned)
					except ValueError:
						obj = None
					if isinstance(obj, dict):
						r.append(obj)
		return r
	# 2026-12-28
	# "Migrate transcript and rollout JSONL readers to JsonlLineCodec":
	# https://github.com/dmitry-ai/harness/issues/1141
	# @used-by :meth:`Df.Harness.Arch.PivotDivergenceSpecification.PivotDivergenceSpecification.__read_codex_meta_line()`
	# @used-by :meth:`Df.Harness.Issue.TurnScopeResolver.TurnScopeResolver.__read_codex_parent_from_rollout()`
	# @used-by :meth:`Df.Harness.Platform.Codex.TurnScanner.TurnScanner.__read_rollout_parent()`
	# @used-by tests/81–100/99.py::T99::t11
	@classmethod
	def read_first_line(cls, path: Path | str) -> str:
		fp, r = (Path(path), '')
		if fp.is_file():
			try:
				with fp.open('rb') as fh:
					raw = fh.readline()
				r = cls.__decode_raw_line(raw, at_start=True) if raw else ''
			except OSError:
				r = ''
		return r
	# 2026-12-28
	# "Migrate telemetry and archive JSONL readers to JsonlLineCodec":
	# https://github.com/dmitry-ai/harness/issues/1143
	# @used-by :meth:`Df.Harness.Journal.ArtifactBackfillReconciler.ArtifactBackfillReconciler.__read_indexed_jsonl()`
	# @used-by tests/101–120/102.py::T102::t5
	# @used-by tests/181–200/197.py::T197::t4
	@classmethod
	def read_indexed_dicts(cls, path: Path | str) -> list[tuple[int, dict[str, Any]]]:
		r: list[tuple[int, dict[str, Any]]] = []
		for idx, line in enumerate(cls.iter_lines(path)):
			# 2026-12-31
			# "Truncate NUL tails and fsync durable JSONL appenders":
			# https://github.com/dmitry-ai/harness/issues/1436
			cleaned = line.strip('\x00')
			if cleaned.strip(' \t\r'):
				try:
					obj = json.loads(cleaned)
				except ValueError:
					obj = None
				if isinstance(obj, dict):
					r.append((idx, obj))
		return r
	# 2026-12-27
	# "Introduce RFC 8259 LF-only JsonlLineCodec across core trace readers":
	# https://github.com/dmitry-ai/harness/issues/1102
	# @used-by :func:`Df.Harness.lib.hook_runtime_ops.dfh_read_jsonl_dicts()`
	# @used-by :meth:`JsonlLineCodec.read_file_dicts()`
	# @used-by tests/181–200/197.py::T197::t4
	# @used-by tests/81–100/99.py::T99::t3
	@classmethod
	def read_jsonl_dicts(cls, path: Path | str, *, strict: bool=False) -> list[dict[str, Any]]:
		fp, r = (Path(path), [])
		if fp.is_file():
			try:
				raw = fp.read_bytes()
				r = cls.__parse_dict_lines(raw.decode('utf-8-sig') if strict else raw.decode('utf-8-sig', errors='replace'), strict=strict)
			except OSError:
				r = []
			except ValueError:
				if strict:
					raise
				r = []
		return r
	# 2026-12-28
	# "Migrate hook and ledger JSONL readers to JsonlLineCodec":
	# https://github.com/dmitry-ai/harness/issues/1139
	# @used-by :meth:`Df.Harness.Perf.TelemetryBackfillCli.TelemetryBackfillCli.__read_lines()`
	# @used-by :meth:`Df.Harness.Perf.TelemetryDigestWriter.TelemetryDigestWriter.__load_turn_rows()`
	# @used-by :meth:`Df.Harness.Perf.TelemetryDigestWriter.TelemetryDigestWriter.__read_jsonl_file()`
	# @used-by :meth:`JsonlLineCodec.read_file_dicts()`
	# @used-by tests/81–100/99.py::T99::t7
	@classmethod
	def read_lines(cls, path: Path | str) -> list[str]:
		fp, r = (Path(path), [])
		if fp.is_file():
			try:
				r = cls.split_lines(fp.read_bytes().decode('utf-8-sig', errors='replace'))
			except OSError:
				r = []
		return r
	# 2026-12-27
	# "Introduce RFC 8259 LF-only JsonlLineCodec across core trace readers":
	# https://github.com/dmitry-ai/harness/issues/1102
	# @used-by :meth:`Df.Harness.Arch.RoundProofSliceSpecification.RoundProofSliceSpecification.slice_ag_raw_bytes()`
	# @used-by :meth:`Df.Harness.Arch.RoundProofSliceSpecification.RoundProofSliceSpecification.slice_codex_raw_bytes()`
	# @used-by :meth:`Df.Harness.Completion.AnswerCheckReceipt.AnswerCheckReceipt.__tail_is_benign()`
	# @used-by :meth:`Df.Harness.Hook.TraceStepJournal.TraceStepJournal.__apply_journal_lines()`
	# @used-by :meth:`JsonlLineCodec.parse_bytes_prefix()`
	# @used-by :meth:`JsonlLineCodec.parse_step_tail_lines()`
	# @used-by tests/81–100/99.py::T99::t1
	@staticmethod
	def split_bytes_keepends(raw: bytes) -> list[bytes]:
		r: list[bytes] = []
		if raw:
			parts = raw.split(b'\n')
			last = len(parts) - 1
			r = [p + b'\n' for p in parts[:last]]
			if parts[last]:
				r.append(parts[last])
		return r
	# 2026-12-27
	# "Introduce RFC 8259 LF-only JsonlLineCodec across core trace readers":
	# https://github.com/dmitry-ai/harness/issues/1102
	# @used-by :meth:`Df.Harness.Perf.TimesheetCommon.TimesheetCommon.load_jsonl_rows()`
	# @used-by :meth:`Df.Harness.Receipt.AtomicJsonlAppender.AtomicJsonlAppender.__read_single()`
	# @used-by :meth:`JsonlLineCodec.__parse_dict_lines()`
	# @used-by :meth:`JsonlLineCodec.iter_indexed_lines()`
	# @used-by :meth:`JsonlLineCodec.parse_jsonl_objects()`
	# @used-by :meth:`JsonlLineCodec.read_lines()`
	# @used-by tests/81–100/99.py::T99::t1
	@staticmethod
	def split_lines(text: str) -> list[str]:
		r: list[str] = []
		if text:
			src = text[1:] if text.startswith('\ufeff') else text
			parts = src.split('\n')
			if src.endswith('\n'):
				parts = parts[:-1]
			r = [p[:-1] if p.endswith('\r') else p for p in parts]
		return r