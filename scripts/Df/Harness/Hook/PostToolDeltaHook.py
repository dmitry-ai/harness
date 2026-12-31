# 2026-12-28 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping
from typing import Any
# 2026-12-31
# "Widen Antigravity shell hook matchers with legacy parity":
# https://github.com/dmitry-ai/harness/issues/1493
from Df.Harness.Command.ShellCallNormalizer import ShellCallNormalizer
import json
# 2026-12-31
# "Clean stray Windows nul files in PostToolDeltaHook": https://github.com/dmitry-ai/harness/issues/1556
import post_tool_nul_cleanup
# 2026-12-28
# "Wire Antigravity PostToolUse Git-delta hook producer":
# https://github.com/dmitry-ai/harness/issues/1162
class PostToolDeltaHook:
	SHELL_TOOLS = ShellCallNormalizer.SHELL_TOOLS
	# 2026-12-28
	# "Wire Antigravity PostToolUse Git-delta hook producer":
	# https://github.com/dmitry-ai/harness/issues/1162
	# @used-by :meth:`PostToolDeltaHook.__extract_call()`
	@staticmethod
	def __coerce_args(raw: Any) -> dict[str, Any]:
		r: dict[str, Any] = {}
		if isinstance(raw, Mapping):
			r = dict(raw)
		elif isinstance(raw, str) and raw.strip():
			try:
				parsed = json.loads(raw)
			except ValueError:
				parsed = None
			if isinstance(parsed, Mapping):
				r = dict(parsed)
		return r
	# 2026-12-28
	# "Wire Antigravity PostToolUse Git-delta hook producer":
	# https://github.com/dmitry-ai/harness/issues/1162
	# @used-by :meth:`PostToolDeltaHook.evaluate()`
	@staticmethod
	def __extract_call(payload: Mapping[str, Any]) -> tuple[str, dict[str, Any]] | None:
		tc = payload.get('toolCall')
		r: tuple[str, dict[str, Any]] | None = None
		if isinstance(tc, Mapping):
			name = str(tc.get('name') or '').strip()
			if name in PostToolDeltaHook.SHELL_TOOLS:
				r = (name, PostToolDeltaHook.__coerce_args(tc.get('args')))
		return r
	# 2026-12-28
	# "Wire Antigravity PostToolUse Git-delta hook producer":
	# https://github.com/dmitry-ai/harness/issues/1162
	# @used-by :func:`check_post_tool_delta.evaluate_post_tool_payload()`
	# @used-by tests/101–120/111.py
	# @used-by tests/101–120/111.py::T111::t1
	# @used-by tests/101–120/111.py::T111::t2
	# @used-by tests/141–160/154.py::T154::t6
	# @used-by tests/221–240/229.py
	# @used-by tests/221–240/229.py::T229::t1
	# @used-by tests/221–240/229.py::T229::t2
	# @used-by tests/221–240/229.py::T229::t4
	@staticmethod
	def evaluate(payload: Any) -> dict[str, Any]:
		if isinstance(payload, Mapping) and None is not (call := PostToolDeltaHook.__extract_call(payload)):
			# 2026-12-31
			# "Clean stray Windows nul files in PostToolDeltaHook":
			# https://github.com/dmitry-ai/harness/issues/1556
			try:
				post_tool_nul_cleanup.clean_args_stray_nul(call[1], payload)
			except Exception:
				pass
			try:
				# 2026-12-30
				# "Add FreestyleReadOnlyGuard and O(1) freestyle tool-hook bypass":
				# https://github.com/dmitry-ai/harness/issues/1304
				from Df.Harness.Gate.FreestyleReadOnlyGuard import FreestyleReadOnlyGuard
				if not FreestyleReadOnlyGuard.is_fast_path_payload(payload):
					from Df.Harness.Issue.IssueFirstPreToolReceipt import IssueFirstPreToolReceipt
					IssueFirstPreToolReceipt.record_post_tool_call(call[0], call[1], payload)
			except Exception:
				pass
		return {}
