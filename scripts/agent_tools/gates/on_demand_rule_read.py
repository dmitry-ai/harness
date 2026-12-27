# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
NAME = 'ON-DEMAND-RULE-READ-GATE'
PRIORITY = 12
TOOLS = frozenset({'apply_patch', 'bash', 'edit', 'edit_file', 'exec_command', 'multi_replace_file_content', 'patch', 'replace_file_content', 'run_command', 'shell', 'write', 'write_file', 'write_to_file'})
_NON_CODE_EXTS = ('.csv', '.log', '.md', '.rst', '.txt')
_PATCH_KEYS = ('diff', 'input', 'patch', 'patchText')
_PATH_KEYS = ('AbsolutePath', 'FilePath', 'Path', 'TargetFile', 'filePath', 'file_path', 'path')
_SESSION_KEYS = ('conversationId', 'conversation_id', 'sessionId', 'session_id', 'transcriptPath')
_SHELL_TOOLS = frozenset({'bash', 'exec_command', 'run_command', 'shell'})
# 2026-12-27 "Implement OnDemandRuleReadGate and worktree-begin code rule pre-credit": https://github.com/dmitry-ai/harness/issues/1015
# @used-by :func:`check()`
# @used-by tests/41–60/55.py::T55::t10
def _should_delegate(name: str, args: dict, payload: dict | None) -> bool:
	if (not isinstance(payload, dict)) or (not any((payload.get(k) for k in _SESSION_KEYS))):
		r = False
	elif name in _SHELL_TOOLS:
		low = str((args or {}).get('CommandLine') or (args or {}).get('command') or (args or {}).get('cmd') or '').lower()
		r = ('magento-deploy' in low) or ('magento-sync' in low)
	elif name in ('apply_patch', 'patch'):
		r = any((str((args or {}).get(k) or '').strip() for k in _PATCH_KEYS))
	else:
		raw = next((str((args or {}).get(k) or '').strip() for k in _PATH_KEYS if str((args or {}).get(k) or '').strip()), '')
		low_p = raw.replace('\\', '/').lower()
		r = bool(low_p) and (not low_p.endswith(_NON_CODE_EXTS))
	return r
# 2026-12-27 "Implement OnDemandRuleReadGate and worktree-begin code rule pre-credit": https://github.com/dmitry-ai/harness/issues/1015
# @used-by :meth:`Df.Harness.Gate.PreToolRegistry.PreToolRegistry.__load_builtin_entry()`
# @used-by tests/41–60/55.py::T55::t2
def check(name: str, args: dict, payload: dict | None=None) -> str | None:
	if not _should_delegate(name, args or {}, payload):
		r: str | None = None
	else:
		from Df.Harness.Gate.OnDemandRuleReadGate import OnDemandRuleReadGate
		r = OnDemandRuleReadGate.check_pre_tool(name, args or {}, payload)
	return r