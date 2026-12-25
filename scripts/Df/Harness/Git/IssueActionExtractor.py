# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping, Sequence
import json
import re
from Df.Harness.lib.issue import dfh_is_df_issue_command_text
from Df.Harness.lib.trace_common import dfh_parse_tool_args
_BG_STATUS_TOOLS = frozenset({'command_status', 'manage_task', 'wait_for_task'})
_BRACE_RE = re.compile(r'(?m)^[ \t]*\{')
_RAN_TESTS_RE = re.compile(r'(?m)^Ran \d+ tests? in \d')
_SHELL_TOOLS = frozenset({'bash', 'exec', 'shell'})
_SHOWING_RE = re.compile(r'(?m)^Showing lines \d+-\d+ of \d+\b')
_TEMP_CONSUMED_RE = re.compile(r'(?i)"consumed_files"\s*:\s*\[\s*"[^"]*(?:[/\\]temp[/\\]|[/\\]tmp[/\\])')
_TEMP_EVIDENCE_RE = re.compile(r'(?i)"evidence"\s*:\s*"[^"]*(?:[/\\]temp[/\\]|[/\\]tmp[/\\])')
_TRUNC_TASK_LOG_RE = re.compile(r'(?m)^Log output:\s*\r?\n<truncated \d+ lines>')
# 2026-11-26 "Move repository and grounding subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/382
class IssueActionExtractor:
	# @used-by :meth:`Df.Harness.Git.ShellInspector.ShellInspector.extract_issue_actions()`
	# @used-by :meth:`Df.Harness.Issue.BgTaskRecorder.BgTaskRecorder.__record_seg_issues()`
	# @used-by :meth:`Df.Harness.Issue.IssueFirstPreToolEvaluator.IssueFirstPreToolEvaluator.build_issue_action_events()`
	# @used-by :meth:`Df.Harness.Platform.OpenCode.TurnScanner.TurnScanner.__handle_bg_shell_synthetic()`
	# @used-by :meth:`IssueActionExtractor.extract_for_calls()`
	# @used-by :meth:`test_df_harness_s11_wave2c_git.DfHarnessS11Wave2CGitTests.test_shell_audit_single_class_modules_and_facade()`
	# @used-by :meth:`test_df_harness_s11_wave2c_git.DfHarnessS11Wave2CGitTests.test_worktree_helper_branches_audit_and_tags()`
	# @used-by :meth:`test_turn_scanner_and_stop_gate_prose.TurnScannerAndStopGateProseTests.test_turn_scanner_filters_non_shell_and_unittest_issue_actions()`
	def __init__(self, outputs: list[str] | tuple[str, ...]) -> None:
		self.__outputs = outputs or ()
	# @used-by :meth:`IssueActionExtractor.extract()`
	@staticmethod
	def __decode_text(text: str, decoder: json.JSONDecoder) -> list[dict]:
		from Df.Harness.lib.issue import dfh_extract_actions_from_decoded_obj
		out: list[dict] = []
		pos = 0
		while True:
			m_brace = _BRACE_RE.search(text[pos:])
			if None is m_brace:
				break
			raw_start = text.find('{', pos + m_brace.start())
			try:
				obj, end_idx = decoder.raw_decode(text, raw_start)
			except ValueError:
				pos = raw_start + 1
				continue
			nl_idx = text.find('\n', end_idx)
			tail = text[end_idx:] if -1 == nl_idx else text[end_idx:nl_idx]
			pos = end_idx
			if (not tail.strip()) and isinstance(obj, dict):
				out.extend(dfh_extract_actions_from_decoded_obj(obj))
		return out
	# @used-by :meth:`IssueActionExtractor.extract_for_calls()`
	@staticmethod
	def __is_call_eligible(call: Mapping, bg_index: Mapping | None) -> bool:
		cname = str(call.get('name') or '').strip()
		args = dfh_parse_tool_args(call.get('args', call.get('arguments', call.get('input', {}))))
		if cname in _SHELL_TOOLS or cname.endswith(('exec_command', 'run_command')):
			cmd = str(args.get('CommandLine') or args.get('cmd') or args.get('command') or '').strip()
			r = bool(cmd) and dfh_is_df_issue_command_text(cmd)
		elif cname in _BG_STATUS_TOOLS or cname.endswith(('command_status', 'manage_task')):
			act_arg = str(args.get('Action') or '').strip().lower()
			tid = str(args.get('TaskId') or args.get('task_id') or '').strip()
			if 'manage_task' == cname and act_arg not in ('', 'status'):
				r = False
			elif isinstance(bg_index, Mapping) and tid in bg_index:
				bg_cmd = str((bg_index[tid] or {}).get('cmd') or '').strip()
				r = bool(bg_cmd) and dfh_is_df_issue_command_text(bg_cmd)
			else:
				r = True
		else:
			r = False
		return r
	# @used-by :meth:`IssueActionExtractor.extract()`
	@staticmethod
	def __is_eligible_text(text: object) -> bool:
		return isinstance(text, str) and '"action"' in text and '"repo"' in text and (not _RAN_TESTS_RE.search(text)) and (not _SHOWING_RE.search(text)) and (not _TEMP_CONSUMED_RE.search(text)) and (not _TEMP_EVIDENCE_RE.search(text)) and (not _TRUNC_TASK_LOG_RE.search(text))
	# @used-by :meth:`Df.Harness.Git.ShellInspector.ShellInspector.extract_issue_actions()`
	# @used-by :meth:`Df.Harness.Issue.BgTaskRecorder.BgTaskRecorder.__record_seg_issues()`
	# @used-by :meth:`Df.Harness.Issue.IssueFirstPreToolEvaluator.IssueFirstPreToolEvaluator.build_issue_action_events()`
	# @used-by :meth:`Df.Harness.Platform.OpenCode.TurnScanner.TurnScanner.__handle_bg_shell_synthetic()`
	# @used-by :meth:`IssueActionExtractor.extract_for_calls()`
	# @used-by :meth:`test_df_harness_s11_wave2c_git.DfHarnessS11Wave2CGitTests.test_shell_audit_single_class_modules_and_facade()`
	# @used-by :meth:`test_df_harness_s11_wave2c_git.DfHarnessS11Wave2CGitTests.test_worktree_helper_branches_audit_and_tags()`
	# @used-by :meth:`test_turn_scanner_and_stop_gate_prose.TurnScannerAndStopGateProseTests.test_turn_scanner_filters_non_shell_and_unittest_issue_actions()`
	def extract(self) -> list[dict]:
		decoder = json.JSONDecoder()
		r: list[dict] = []
		for text in self.__outputs:
			if self.__is_eligible_text(text):
				r.extend(self.__decode_text(text, decoder))
		return r
	# 2026-12-16 "Filter non-shell tool outputs from TurnScanner issue action extraction": https://github.com/dmitry-ai/harness/issues/769
	# @used-by :func:`Df.Harness.lib.completion_child_trace._process_tool_calls_row()`
	# @used-by :meth:`Df.Harness.Platform.Antigravity.TurnScanner.TurnScanner.__record_subagent_tool_calls()`
	# @used-by :meth:`Df.Harness.Platform.Antigravity.TurnScanner.TurnScanner.__record_tool_calls()`
	# @used-by :meth:`Df.Harness.Platform.Codex.TurnScanner.TurnScanner.__finalize_turn()`
	# @used-by :meth:`Df.Harness.Platform.Codex.TurnScanner.TurnScanner.__visit_subagent_rows()`
	# @used-by :meth:`Df.Harness.Platform.OpenCode.TurnScanner.TurnScanner.__record_tool_part()`
	# @used-by :meth:`Df.Harness.Platform.OpenCode.TurnScanner.TurnScanner.__visit_one_subagent_part()`
	# @used-by :meth:`test_turn_scanner_and_stop_gate_prose.TurnScannerAndStopGateProseTests.test_turn_scanner_filters_non_shell_and_unittest_issue_actions()`
	@classmethod
	def extract_for_calls(cls, calls: Sequence[Mapping], outputs: Sequence[str], *, bg_index: Mapping | None=None) -> list[dict]:
		out: list[dict] = []
		outs = tuple(outputs or ())
		for c_idx, call in enumerate(calls or ()):
			if isinstance(call, Mapping) and cls.__is_call_eligible(call, bg_index):
				matched = (outs[c_idx],) if c_idx < len(outs) else outs
				out.extend(cls(matched).extract())
		return out
