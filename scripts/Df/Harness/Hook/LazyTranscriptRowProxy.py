# 2026-12-01 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-01 "Use LazyTranscriptRowProxy with byte-range content loading for trace-index": https://github.com/dmitry-ai/harness/issues/490
from __future__ import annotations
from collections.abc import Callable, Iterator, Mapping
from typing import Any, override
class LazyTranscriptRowProxy(Mapping[str, Any]):
	# 2026-12-21 "Implement turn sidecar cleanup with trace dedup and daemon quota client": https://github.com/dmitry-ai/harness/issues/809
	# 2026-12-22 "Eliminate quadratic PreToolUse trace indexing via append-only journal and shared span reader": https://github.com/dmitry-ai/harness/issues/835
	# @used-by :func:`Df.Harness.lib.hook_trace_cache._hydrate_index_rows()`
	# @used-by :func:`Df.Harness.lib.hook_trace_cache._parse_line_proxy()`
	def __init__(self, meta: dict[str, Any], *, line_offset: int, line_len: int, has_content: bool, content: Any=None, hydrated: bool=False, content_loader: Callable[[int, int], Any] | None=None, has_compacted_calls: bool=False, calls_loader: Callable[[int, int], Any] | None=None, compaction_checked: bool=False) -> None:
		self.__meta = meta
		self.__line_offset = line_offset
		self.__line_len = line_len
		self.__has_content = has_content
		self.__content = content
		self.__hydrated = hydrated or (not has_content)
		self.__content_loader = content_loader
		self.__has_compacted_calls = has_compacted_calls
		self.__calls_hydrated = not has_compacted_calls
		self.__calls_loader = calls_loader
		self.__calls: Any = None
		self.__compaction_checked = compaction_checked or has_compacted_calls
	# @used-by python
	# @see :meth:`collections.abc.Mapping.__contains__()`
	@override
	def __contains__(self, key: object) -> bool:
		return key in self.__meta or ('content' == key and self.__has_content)
	# 2026-12-21 "Implement turn sidecar cleanup with trace dedup and daemon quota client": https://github.com/dmitry-ai/harness/issues/809
	# @used-by python
	# @see :meth:`collections.abc.Mapping.__getitem__()`
	@override
	def __getitem__(self, key: str) -> Any:
		if 'content' == key:
			r = self.__load_content()
		elif 'tool_calls' == key and self.__has_compacted_calls:
			r = self.__load_calls()
		else:
			r = self.__meta[key]
		return r
	# @used-by python
	# @see :meth:`collections.abc.Mapping.__iter__()`
	@override
	def __iter__(self) -> Iterator[str]:
		yield from self.__meta
		if self.__has_content:
			yield 'content'
	# @used-by python
	# @see :meth:`collections.abc.Mapping.__len__()`
	@override
	def __len__(self) -> int:
		return len(self.__meta) + (1 if self.__has_content else 0)
	# 2026-12-21 "Implement turn sidecar cleanup with trace dedup and daemon quota client": https://github.com/dmitry-ai/harness/issues/809
	# @used-by :meth:`LazyTranscriptRowProxy.__getitem__()`
	def __load_calls(self) -> Any:
		if not self.__calls_hydrated:
			loaded = self.__calls_loader(self.__line_offset, self.__line_len) if None is not self.__calls_loader else None
			self.__calls = self.__meta['tool_calls'] if None is loaded else loaded
			self.__calls_hydrated = True
		return self.__calls
	# 2026-12-21 "Implement turn sidecar cleanup with trace dedup and daemon quota client": https://github.com/dmitry-ai/harness/issues/809
	# @used-by :meth:`LazyTranscriptRowProxy.__getitem__()`
	def __load_content(self) -> Any:
		if not self.__has_content:
			raise KeyError('content')
		if not self.__hydrated:
			self.__content = self.__content_loader(self.__line_offset, self.__line_len) if None is not self.__content_loader else None
			self.__hydrated = True
		return self.__content
	# 2026-12-21 "Implement turn sidecar cleanup with trace dedup and daemon quota client": https://github.com/dmitry-ai/harness/issues/809
	# 2026-12-22 "Eliminate quadratic PreToolUse trace indexing via append-only journal and shared span reader": https://github.com/dmitry-ai/harness/issues/835
	# @used-by :func:`Df.Harness.lib.hook_trace_cache._to_index_entry()`
	def index_entry(self) -> dict[str, Any]:
		r = {**self.__meta, 'line_len': self.__line_len, 'line_offset': self.__line_offset}
		if self.__has_content:
			r['has_content'] = True
		if self.__has_compacted_calls:
			r['has_compacted_calls'] = True
		if self.__compaction_checked:
			r['compaction_checked'] = True
		return r
	# @used-by :meth:`test_hook_trace_cache_and_watchdog.HookTraceCacheAndWatchdogTests.test_lazy_proxy_clients_accept_mapping_and_skip_read_file_hydration()`
	# @used-by :meth:`test_hook_trace_cache_and_watchdog.HookTraceCacheAndWatchdogTests.test_lazy_proxy_v2_index_memoization_and_null_content()`
	# @used-by :meth:`test_turn_budget_pretool_gate.TurnBudgetPreToolGateTests.test_pre_tool_gate_multi_job_launcher_with_lazy_proxy_binds_open_turn_not_stale_handoff()`
	# @used-by :meth:`test_turn_budget_pretool_gate.TurnBudgetPreToolGateTests.test_turn_budget_counter_o1_persistence_and_trace_event_cache_checkpoints()`
	@property
	def is_hydrated(self) -> bool:
		return self.__hydrated
	# 2026-12-22 "Eliminate quadratic PreToolUse trace indexing via append-only journal and shared span reader": https://github.com/dmitry-ai/harness/issues/835
	# @used-by :meth:`Df.Harness.Command.CommandParser.CommandParser.__collect_inline_code_spans()`
	# @used-by :meth:`Df.Harness.Command.CommandParser.CommandParser.__parse_segment()`
	# @used-by :meth:`Df.Harness.Command.CommandParser.CommandParser.unwrap_watchdog()`
	# @used-by :meth:`Df.Harness.Command.LocalBindingResolver.LocalBindingResolver.expand_text()`
	# @used-by :meth:`Df.Harness.Command.LocalBindingResolver.LocalBindingResolver.resolve_tokens()`
	# @used-by :meth:`Df.Harness.Command.ShellLexer.ShellLexer.split_segments()`
	# @used-by :meth:`Df.Harness.Command.WrapperUnwrapper.WrapperUnwrapper.__peel_py_launcher()`
	# @used-by :meth:`Df.Harness.Gate.FailfastGate.FailfastGate.__anchor_token_span()`
	# @used-by :meth:`Df.Harness.Hook.ActiveSegmentCache.ActiveSegmentCache.__row_sig()`
	# @used-by :meth:`Df.Harness.Issue.IssueFirstCheckpointStore.IssueFirstCheckpointStore.__segment_byte_offset()`
	# @used-by :meth:`Df.Harness.Research.EvidenceQuerier.EvidenceQuerier.__center_window()`
	# @used-by :meth:`Df.Harness.Tdd.CommandInspector.CommandInspector.mask_quoted()`
	# @used-by :meth:`Df.Harness.Tdd.TddCheckpointProjection.TddCheckpointProjection.__segment_byte_offset()`
	# @used-by :meth:`Df.Harness.TestRunner.PytestWorkstealRunner.PytestWorkstealRunner.__extract_failure_output()`
	# @used-by :meth:`Df.Harness.Text.Article.LinkStyleAuditor.LinkStyleAuditor.__check_bare_urls()`
	# @used-by :meth:`Df.Harness.Text.Article.StructureAuditor.StructureAuditor.__check_line_references()`
	# @used-by :meth:`test_command_ir.TestCommandIr.test_shell_lexer_value_objects_and_wrappers()`
	@property
	def span(self) -> tuple[int, int]:
		return (self.__line_offset, self.__line_len)
