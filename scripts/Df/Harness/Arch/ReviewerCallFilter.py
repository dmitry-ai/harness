# 2026-12-22 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-22 "Implement ReviewerIsolationPreToolGate and Tier-0 anti-strawman enforcement": https://github.com/dmitry-ai/harness/issues/816
from __future__ import annotations
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any
import ast
import re
class ReviewerCallFilter:
	__AG_HOOK_DENY_RE = re.compile(r'(?i)\A\s*(?:Encountered\s+error\s+in\s+tool\s+execution:\s*)?tool\s+call\s+denied\s+by\s+pre-tool\s+hook:\s*REJECTED\s*\(')
	__EXEC_EXIT_RE = re.compile(r'(?im)^\s*(?:Command\s+exited\s+with\s+code\b|Exit\s+code\s*:)')
	__OC_HOOK_DENY_RE = re.compile(r'(?i)\A\s*(?:(?:Encountered\s+error\s+in\s+tool\s+execution:\s*)?tool\s+call\s+denied\s+by\s+pre-tool\s+hook:\s*)?REJECTED\s*\(')
	__TEMPFILE_FUNCS = frozenset({'NamedTemporaryFile', 'SpooledTemporaryFile', 'TemporaryDirectory', 'TemporaryFile', 'mkdtemp', 'mkstemp'})
	__WRITE_ATTRS = frozenset({'write_bytes', 'write_text'}) | __TEMPFILE_FUNCS
	# @used-by :meth:`ReviewerCallFilter.__is_py_write_node()`
	@staticmethod
	def __is_open_write_call(node: ast.Call) -> bool:
		is_open = (isinstance(node.func, ast.Name) and 'open' == node.func.id) or (isinstance(node.func, ast.Attribute) and 'open' == node.func.attr)
		r = False
		if is_open:
			mode_node = node.args[1] if 2 <= len(node.args) else next((kw.value for kw in node.keywords if 'mode' == kw.arg), None)
			if isinstance(mode_node, ast.Constant) and isinstance(mode_node.value, str):
				r = any((ch in mode_node.value for ch in ('a', 'w', 'x', '+')))
		return r
	# @used-by :meth:`ReviewerCallFilter.has_py_write_or_tempfile()`
	@staticmethod
	def __is_py_write_node(node: ast.AST) -> bool:
		r = False
		if isinstance(node, ast.Call):
			if isinstance(node.func, ast.Attribute) and node.func.attr in ReviewerCallFilter.__WRITE_ATTRS:
				r = True
			elif isinstance(node.func, ast.Name) and (node.func.id.startswith('gen_review') or node.func.id in ReviewerCallFilter.__TEMPFILE_FUNCS):
				r = True
			else:
				r = ReviewerCallFilter.__is_open_write_call(node)
		return r
	# @used-by :meth:`ReviewerCallFilter.is_unsafe_reviewer_command()`
	@staticmethod
	def has_py_write_or_tempfile(code: str) -> bool:
		try:
			tree = ast.parse(code)
		except SyntaxError:
			low = code.lower()
			r = any((k in low for k in ('.write_bytes(', '.write_text(', 'gen_review', 'tempfile.')))
		else:
			r = any((ReviewerCallFilter.__is_py_write_node(n) for n in ast.walk(tree)))
		return r
	# @used-by :func:`Df.Harness.lib.trace_review._ag_calls_from_row()`
	@staticmethod
	def is_ag_call_denied(call: Mapping[str, Any], nxt_texts: Sequence[str], *, call_idx: int=0, call_count: int=1) -> bool:
		if True is call.get('denied_by_hook') or 'denied' == str(call.get('status') or '').strip().lower() or ReviewerCallFilter.is_ag_hook_denied_envelope(call.get('error')):
			r = True
		elif 0 <= call_idx < len(nxt_texts) and (1 == call_count or len(nxt_texts) >= call_count):
			r = ReviewerCallFilter.is_ag_hook_denied_envelope(nxt_texts[call_idx])
		else:
			r = False
		return r
	# @used-by :meth:`ReviewerCallFilter.is_ag_call_denied()`
	@staticmethod
	def is_ag_hook_denied_envelope(text: Any) -> bool:
		return isinstance(text, str) and bool(ReviewerCallFilter.__AG_HOOK_DENY_RE.match(text)) and (not ReviewerCallFilter.__EXEC_EXIT_RE.search(text))
	# @used-by :meth:`Df.Harness.Platform.OpenCode.ReviewProver.ReviewProver.__normalize_tool_part()`
	@staticmethod
	def is_opencode_denied_part(name: str, state: Mapping[str, Any]) -> bool:
		if 'error' != state.get('status'):
			r = False
		elif 'read' == name:
			r = True
		else:
			meta = state.get('metadata')
			raw_err = state.get('error')
			err = raw_err.get('message') if isinstance(raw_err, Mapping) else raw_err
			has_exit = isinstance(meta, Mapping) and None is not meta.get('exit')
			r = (not has_exit) and isinstance(err, str) and bool(ReviewerCallFilter.__OC_HOOK_DENY_RE.match(err)) and (not ReviewerCallFilter.__EXEC_EXIT_RE.search(err))
		return r
	# @used-by :meth:`Df.Harness.Arch.StrategistTracePolicy.StrategistTracePolicy.is_unsafe_shell_command()`
	# @used-by :meth:`Df.Harness.Gate.FreestyleReadOnlyGuard.FreestyleReadOnlyGuard.__shell_targets_blocked()`
	# @used-by :meth:`Df.Harness.Gate.ReviewerIsolationPreToolGate.ReviewerIsolationPreToolGate.check()`
	# @used-by tests/21–40/28.py::T28::t7
	# @used-by tests/61–80/62.py::T62::t11
	# @used-by tests/61–80/62.py::T62::t4
	@staticmethod
	def is_unsafe_reviewer_command(cmd_text: str) -> bool:
		from Df.Harness.Command.CommandParser import CommandParser
		# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
		from Df.Harness.Command.ShellWriteTargetInspector import ShellWriteTargetInspector
		r = bool(ShellWriteTargetInspector.concrete_write_targets(cmd_text)) or ShellWriteTargetInspector.has_unresolved_dynamic_write(cmd_text)
		if not r:
			for inv in CommandParser.parse_all(cmd_text):
				tgt = Path((inv.python_target if inv.is_python and 'script' == inv.python_target_kind else inv.raw_executable).replace('\\', '/')).name.lower()
				if 'sc' == inv.executable or tgt.startswith('gen_review') or (inv.is_python and 'inline_code' == inv.python_target_kind and ReviewerCallFilter.has_py_write_or_tempfile(inv.python_target)):
					r = True
					break
		return r
