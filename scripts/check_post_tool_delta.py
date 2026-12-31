# 2026-12-28 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
import json
import sys
# 2026-12-31
# "Widen Antigravity shell hook matchers with legacy parity":
# https://github.com/dmitry-ai/harness/issues/1493
_SHELL_TOOLS = frozenset({'bash', 'exec', 'exec_command', 'run_command', 'shell'})
# 2026-12-28
# "Wire Antigravity PostToolUse Git-delta hook producer":
# https://github.com/dmitry-ai/harness/issues/1162
# @used-by :func:`evaluate_post_tool_payload()`
def _ensure_scripts_on_path() -> None:
	scripts_dir = str(Path(__file__).resolve().parent)
	if scripts_dir not in sys.path:
		sys.path.insert(0, scripts_dir)
# 2026-12-28
# "Wire Antigravity PostToolUse Git-delta hook producer":
# https://github.com/dmitry-ai/harness/issues/1162
# @used-by :func:`evaluate_post_tool_payload()`
# @used-by tests/101–120/111.py::T111::t4
def _should_dispatch(payload: object) -> bool:
	r = False
	if isinstance(payload, dict) and isinstance(tc := payload.get('toolCall'), dict) and str(tc.get('name') or '').strip() in _SHELL_TOOLS:
		tcid = str(tc.get('id') or '').strip()
		r = bool(tcid) or int is type(payload.get('stepIdx'))
	return r
# 2026-12-28
# "Wire Antigravity PostToolUse Git-delta hook producer":
# https://github.com/dmitry-ai/harness/issues/1162
# @used-by :func:`main()`
# @used-by tests/101–120/111.py::T111::t4
def evaluate_post_tool_payload(payload: object) -> dict:
	if _should_dispatch(payload):
		_ensure_scripts_on_path()
		from Df.Harness.Hook.PostToolDeltaHook import PostToolDeltaHook
		PostToolDeltaHook.evaluate(payload)
	return {}
# 2026-12-28
# "Wire Antigravity PostToolUse Git-delta hook producer":
# https://github.com/dmitry-ai/harness/issues/1162
# @used-by :mod:`check_post_tool_delta`
# @used-by tests/101–120/111.py::T111::t3
def main() -> None:
	try:
		raw = sys.stdin.read()
		if raw.strip():
			evaluate_post_tool_payload(json.loads(raw))
	except Exception:
		pass
	sys.stdout.write('{}')
if '__main__' == __name__:
	main()