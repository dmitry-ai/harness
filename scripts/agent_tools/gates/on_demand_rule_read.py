# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
NAME = 'ON-DEMAND-RULE-READ-GATE'
PRIORITY = 12
# 2026-12-31
# "Convert OnDemandRuleReadGate to atomic advisory auto-credit":
# https://github.com/dmitry-ai/harness/issues/1520
TOOLS = frozenset({'apply_patch', 'bash', 'edit', 'edit_file', 'exec', 'exec_command', 'multi_replace_file_content', 'patch', 'replace_file_content', 'run_command', 'shell', 'write', 'write_file', 'write_to_file'})
_NON_CODE_EXTS = ('.csv', '.log', '.md', '.rst', '.txt')
_PATCH_KEYS = ('diff', 'input', 'patch', 'patchText')
_PATH_KEYS = ('AbsolutePath', 'FilePath', 'Path', 'TargetFile', 'filePath', 'file_path', 'path')
_SESSION_KEYS = ('conversationId', 'conversation_id', 'sessionId', 'session_id', 'transcriptPath')
_SHELL_TOOLS = frozenset({'bash', 'exec', 'exec_command', 'run_command', 'shell'})
# 2026-12-27
# "Isolate per-actor rule-read windows in OnDemandRuleReadGate via RuleReadWindowStore":
# https://github.com/dmitry-ai/harness/issues/1112
_SHELL_TRIGGERS = ('>', 'add-content', 'copy-item', 'cp', 'harness.py', 'move-item', 'mv', 'out-file', 'sed', 'set-content', 'tee', 'upwork_project.py', 'write_bytes', 'write_text', 'writeall')
# 2026-12-27 "Implement OnDemandRuleReadGate and worktree-begin code rule pre-credit": https://github.com/dmitry-ai/harness/issues/1015
# @used-by :func:`check()`
# @used-by tests/201–220/217.py::T217::t1
# @used-by tests/41–60/55.py::T55::t10
# @used-by tests/81–100/98.py::T98::t4
# @used-by tests/81–100/98.py::T98::t7
def _should_delegate(name: str, args: dict, payload: dict | None) -> bool:
	if (not isinstance(payload, dict)) or (not any((payload.get(k) for k in _SESSION_KEYS))):
		r = False
	elif name in _SHELL_TOOLS:
		low = str((args or {}).get('CommandLine') or (args or {}).get('command') or (args or {}).get('cmd') or '').lower().replace('"', '').replace("'", '').replace('`', '')
		# 2026-12-27
		# "Isolate per-actor rule-read windows in OnDemandRuleReadGate via RuleReadWindowStore":
		# https://github.com/dmitry-ai/harness/issues/1112
		r = any((tok in low for tok in _SHELL_TRIGGERS)) or ('open' in low and '(' in low)
	elif name in ('apply_patch', 'patch'):
		r = any((str((args or {}).get(k) or '').strip() for k in _PATCH_KEYS))
	else:
		raw = next((str((args or {}).get(k) or '').strip() for k in _PATH_KEYS if str((args or {}).get(k) or '').strip()), '')
		low_p = raw.replace('\\', '/').lower()
		# 2026-12-27
		# "Isolate per-actor rule-read windows in OnDemandRuleReadGate via RuleReadWindowStore":
		# https://github.com/dmitry-ai/harness/issues/1112
		r = bool(low_p) and ('cmakelists.txt' == low_p.rsplit('/', 1)[-1] or (not low_p.endswith(_NON_CODE_EXTS)))
	return r
# 2026-12-27 "Implement OnDemandRuleReadGate and worktree-begin code rule pre-credit": https://github.com/dmitry-ai/harness/issues/1015
# @used-by :meth:`Df.Harness.Gate.PreToolRegistry.PreToolRegistry.__load_builtin_entry()`
# @used-by tests/201–220/217.py::T217::t1
# @used-by tests/41–60/55.py::T55::t2
def check(name: str, args: dict, payload: dict | None=None) -> dict | str | None:
	# 2026-12-31
	# "Convert OnDemandRuleReadGate to atomic advisory auto-credit":
	# https://github.com/dmitry-ai/harness/issues/1520
	if not _should_delegate(name, args or {}, payload):
		r: dict | str | None = None
	else:
		from Df.Harness.Gate.OnDemandRuleReadGate import OnDemandRuleReadGate
		r = OnDemandRuleReadGate.check_pre_tool(name, args or {}, payload)
	return r