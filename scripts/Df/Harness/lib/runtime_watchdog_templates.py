# 2026-12-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-24 "Raise hook watchdog budget with worktree self-repair allowlist and fast watchdog tests": https://github.com/dmitry-ai/harness/issues/879
from __future__ import annotations
WATCHDOG_ROUTING = (
	# 2026-12-28
	# "Wire Antigravity PostToolUse Git-delta hook producer":
	# https://github.com/dmitry-ai/harness/issues/1162
	"_WATCHDOG_DEFAULTS = {'check_markdown_slop.py': 25.0, 'check_post_tool_delta.py': 8.0, 'check_pre_invocation.py': 25.0, 'check_rules_and_server_gate.py': 25.0, 'check_stop_gate.py': 25.0}\n"
	'def _watchdog_seconds(script_name: str) -> float | None:\n'
	"\traw = os.environ.get('HARNESS_HOOK_WATCHDOG_SECONDS', '').strip()\n"
	'\tif raw:\n'
	'\t\ttry:\n'
	'\t\t\tval = float(raw)\n'
	'\t\t\treturn val if 0.0 < val else None\n'
	'\t\texcept ValueError:\n'
	'\t\t\tpass\n'
	'\treturn _WATCHDOG_DEFAULTS.get(script_name, 25.0)\n'
	"_WATCHDOG_READONLY_TOOLS = frozenset({'find_by_name', 'grep_search', 'list_dir', 'read_file', 'view_file'})\n"
	"_WATCHDOG_RECOVERY_SUBCMDS = frozenset({'answer-check', 'answer-prepare', 'install-global', 'journal-sync', 'recover-checkpoint', 'recover-turn-violation', 'runtime-promote', 'runtime-status', 'turn-begin'})\n"
	"_WATCHDOG_SELF_REPAIR_GIT = frozenset({'add', 'apply', 'commit', 'diff', 'rev-parse', 'status'})\n"
	"_WATCHDOG_SELF_REPAIR_HARNESS = frozenset({'arch-prepare', 'arch-record-review', 'xref-check', 'xref-sync'})\n"
	"_WATCHDOG_SHELL_META = (';', '|', '&', '>', '<', '`', '\\n', '\\r', '\\x00', '$(', '${', '@(', '\\\\\"', \"\\\\'\")\n"
	"_WATCHDOG_PY_FLAGS = frozenset({'-B', '-E', '-I', '-S', '-s', '-u'})\n"
	"_WATCHDOG_PY_EXES = frozenset({'py', 'py.exe', 'python', 'python.exe', 'python3', 'python3.exe'})\n"
	"_WATCHDOG_DENY_REASON = 'REJECTED (HOOK-WATCHDOG-TIMEOUT): PreToolUse exceeded watchdog budget; mutating call denied fail-closed.'\n"
	'def _has_unquoted_parens(cmd: str) -> bool:\n'
	'\tquote, r = ("", False)\n'
	'\tfor ch in cmd:\n'
	'\t\tif quote:\n'
	'\t\t\tif ch == quote:\n'
	'\t\t\t\tquote = ""\n'
	'\t\telif ch in ("\'", \'"\'):\n'
	'\t\t\tquote = ch\n'
	"\t\telif ch in ('(', ')'):\n"
	'\t\t\tr = True\n'
	'\t\t\tbreak\n'
	'\treturn r or bool(quote)\n'
	'def _wt_path_parts(raw_path: str) -> list[str] | None:\n'
	'\tr = None\n'
	"\tif isinstance(raw_path, str) and raw_path.strip() and '\\x00' not in raw_path:\n"
	"\t\tnorm = raw_path.strip().replace('\\\\', '/')\n"
	"\t\tif not norm.endswith('/'):\n"
	"\t\t\tparts = [p for p in norm.split('/') if p]\n"
	"\t\t\tif '..' not in parts and '.' not in parts:\n"
	'\t\t\t\tr = parts\n'
	'\treturn r\n'
	'def _is_self_repair_worktree_dir(raw_path: str) -> bool:\n'
	'\tparts = _wt_path_parts(raw_path)\n'
	"\treturn None is not parts and 4 <= len(parts) and ('\\ua616', 'data', 'worktrees') == tuple(parts[-4:-1]) and bool(parts[-1]) and (not any((c.isspace() for c in parts[-1]))) and 'turns' != parts[-1].lower()\n"
	'def _is_self_repair_worktree_path(raw_path: str) -> bool:\n'
	'\tparts = _wt_path_parts(raw_path)\n'
	'\tr = False\n'
	"\tif None is not parts and 'turns' not in [p.lower() for p in parts]:\n"
	'\t\tfor i in range(len(parts) - 4):\n'
	"\t\t\tif ('\\ua616', 'data', 'worktrees') == tuple(parts[i:i + 3]) and bool(parts[i + 3]) and (not any((c.isspace() for c in parts[i + 3]))):\n"
	'\t\t\t\tr = True\n'
	'\t\t\t\tbreak\n'
	'\treturn r\n'
	'def _split_safe_cmd(cmd: str) -> list[str]:\n'
	'\ttoks: list[str] = []\n'
	'\tif isinstance(cmd, str) and cmd.strip() and (not any((m in cmd for m in _WATCHDOG_SHELL_META))) and (not _has_unquoted_parens(cmd)):\n'
	'\t\timport shlex\n'
	'\t\ttry:\n'
	'\t\t\ttoks = [t[1:-1] if 2 <= len(t) and t[0] == t[-1] and t[0] in ("\'", \'"\') else t for t in shlex.split(cmd, posix=False)]\n'
	'\t\texcept ValueError:\n'
	'\t\t\ttoks = []\n'
	'\treturn toks\n'
	'def _skip_py_flags(toks: list[str]) -> int:\n'
	'\ti = 1\n'
	"\twhile i < len(toks) and toks[i].startswith('-'):\n"
	"\t\tif '-X' == toks[i] and i + 1 < len(toks):\n"
	'\t\t\ti += 2\n'
	'\t\telif toks[i] in _WATCHDOG_PY_FLAGS:\n'
	'\t\t\ti += 1\n'
	"\t\telif '-m' == toks[i]:\n"
	'\t\t\tbreak\n'
	'\t\telse:\n'
	'\t\t\treturn len(toks)\n'
	'\treturn i\n'
	'def _is_recovery_write_path(raw_path: str) -> bool:\n'
	'\tparts = _wt_path_parts(raw_path)\n'
	'\tr = False\n'
	'\tif None is not parts:\n'
	"\t\tif 4 <= len(parts) and ('\\ua616', 'data', 'scratch') == tuple(parts[-4:-1]) and 3 < len(parts[-1]) and parts[-1].lower().endswith('.md'):\n"
	'\t\t\tr = True\n'
	"\t\telif 3 <= len(parts) and ('\\ua616', 'data', 'continuation.md') == tuple(parts[-3:]):\n"
	'\t\t\tr = True\n'
	'\treturn r\n'
	'def _is_recovery_command(cmd: str) -> bool:\n'
	'\ttoks = _split_safe_cmd(cmd)\n'
	'\tr = False\n'
	"\tif 3 <= len(toks) and toks[0].replace('\\\\', '/').rsplit('/', 1)[-1].lower() in _WATCHDOG_PY_EXES:\n"
	'\t\ti = _skip_py_flags(toks)\n'
	"\t\tif i + 1 < len(toks) and 'harness.py' == toks[i].replace('\\\\', '/').rsplit('/', 1)[-1].lower() and toks[i + 1] in _WATCHDOG_RECOVERY_SUBCMDS:\n"
	'\t\t\tr = True\n'
	'\treturn r\n'
	'def _is_scratch_file(raw_path: str) -> bool:\n'
	'\tparts = _wt_path_parts(raw_path)\n'
	"\treturn None is not parts and 4 <= len(parts) and ('\\ua616', 'data', 'scratch') == tuple(parts[-4:-1]) and bool(parts[-1])\n"
	'def _is_safe_git_wt_cmd(toks: list[str]) -> bool:\n'
	"\tbad_eq = ('--no-verify=', '--output=', '--directory=', '--git-dir=', '--work-tree=', '--exec-path=', '-c')\n"
	"\tbad_ex = frozenset({'--no-verify', '--unsafe-paths', '--directory', '--output', '--git-dir', '--work-tree', '--exec-path', '-c'})\n"
	"\tr = 4 <= len(toks) and '-C' == toks[1] and _is_self_repair_worktree_dir(toks[2]) and toks[3] in _WATCHDOG_SELF_REPAIR_GIT\n"
	'\tif r:\n'
	'\t\tfor a in toks[4:]:\n'
	"\t\t\tif a in bad_ex or a.startswith(bad_eq) or ('commit' == toks[3] and a.startswith('-') and (not a.startswith('--')) and 'n' in a[1:]):\n"
	'\t\t\t\tr = False\n'
	'\t\t\t\tbreak\n'
	'\treturn r\n'
	'def _all_pytest_targets_in_wt(args: list[str]) -> bool:\n'
	"\tbad_pfx = ('-o', '-c', '-p', '--override-ini', '--rootdir', '--confcutdir', '--basetemp', '--junitxml', '--cache-dir', '--log-file')\n"
	"\tval_flags = frozenset({'-k', '-m', '--maxfail', '-W', '--tb'})\n"
	'\tpos, j, ok = ([], 0, True)\n'
	'\twhile j < len(args):\n'
	'\t\ta = args[j]\n'
	'\t\tif a.startswith(bad_pfx):\n'
	'\t\t\tok = False\n'
	'\t\t\tbreak\n'
	'\t\telif a in val_flags and j + 1 < len(args):\n'
	'\t\t\tj += 2\n'
	"\t\telif a.startswith('-'):\n"
	'\t\t\tj += 1\n'
	'\t\telse:\n'
	'\t\t\tpos.append(a)\n'
	'\t\t\tj += 1\n'
	'\treturn ok and bool(pos) and all((_is_self_repair_worktree_path(a) or _is_self_repair_worktree_dir(a) for a in pos))\n'
	'def _is_safe_harness_wt_cmd(sub: str, args: list[str]) -> bool:\n'
	'\tr = False\n'
	"\tif sub in ('xref-check', 'xref-sync'):\n"
	"\t\tpos = [a for a in args if not a.startswith('-')]\n"
	"\t\tr = 1 == len(pos) and _is_self_repair_worktree_dir(pos[0]) and (not any((a.startswith('--file') for a in args)))\n"
	"\telif 'arch-prepare' == sub:\n"
	'\t\trepo_v, file_ok = ("", True)\n'
	'\t\tfor k, a in enumerate(args):\n'
	"\t\t\tif '--repo' == a and k + 1 < len(args):\n"
	'\t\t\t\trepo_v = args[k + 1]\n'
	"\t\t\telif a.startswith('--repo='):\n"
	"\t\t\t\trepo_v = a.split('=', 1)[1]\n"
	"\t\t\telif '--file' == a and k + 1 < len(args) and (not _is_self_repair_worktree_path(args[k + 1])):\n"
	'\t\t\t\tfile_ok = False\n'
	"\t\t\telif a.startswith('--file=') and (not _is_self_repair_worktree_path(a.split('=', 1)[1])):\n"
	'\t\t\t\tfile_ok = False\n'
	'\t\tr = file_ok and _is_self_repair_worktree_dir(repo_v)\n'
	"\telif 'arch-record-review' == sub:\n"
	'\t\trep_v = ""\n'
	'\t\tfor k, a in enumerate(args):\n'
	"\t\t\tif '--report' == a and k + 1 < len(args):\n"
	'\t\t\t\trep_v = args[k + 1]\n'
	"\t\t\telif a.startswith('--report='):\n"
	"\t\t\t\trep_v = a.split('=', 1)[1]\n"
	'\t\tr = _is_scratch_file(rep_v)\n'
	'\treturn r\n'
	'def _is_self_repair_worktree_command(cmd: str) -> bool:\n'
	'\ttoks = _split_safe_cmd(cmd)\n'
	'\tr = False\n'
	'\tif 2 <= len(toks):\n'
	"\t\texe = toks[0].replace('\\\\', '/').rsplit('/', 1)[-1].lower()\n"
	"\t\tif exe in ('git', 'git.exe') and _is_safe_git_wt_cmd(toks):\n"
	'\t\t\tr = True\n'
	"\t\telif exe in ('pytest', 'pytest.exe') and _all_pytest_targets_in_wt(toks[1:]):\n"
	'\t\t\tr = True\n'
	'\t\telif exe in _WATCHDOG_PY_EXES:\n'
	'\t\t\ti = _skip_py_flags(toks)\n'
	"\t\t\tif i + 1 < len(toks) and '-m' == toks[i] and 'pytest' == toks[i + 1] and _all_pytest_targets_in_wt(toks[i + 2:]):\n"
	'\t\t\t\tr = True\n'
	"\t\t\telif i + 2 < len(toks) and 'harness.py' == toks[i].replace('\\\\', '/').rsplit('/', 1)[-1].lower() and toks[i + 1] in _WATCHDOG_SELF_REPAIR_HARNESS and _is_safe_harness_wt_cmd(toks[i + 1], toks[i + 2:]):\n"
	'\t\t\t\tr = True\n'
	'\treturn r\n'
	'def _watchdog_timeout_response(script_name: str, raw_stdin: str) -> tuple[str, int, str]:\n'
	# 2026-12-28
	# "Wire Antigravity PostToolUse Git-delta hook producer":
	# https://github.com/dmitry-ai/harness/issues/1162
	"\tif script_name in ('check_post_tool_delta.py', 'check_pre_invocation.py'):\n"
	"\t\treturn ('{}', 0, 'timeout_fallback')\n"
	"\tif 'check_stop_gate.py' == script_name:\n"
	"\t\treturn ('', 1, 'timeout_fallback')\n"
	'\ttry:\n'
	'\t\tdata = json.loads(raw_stdin) if raw_stdin.strip() else None\n'
	'\texcept ValueError:\n'
	'\t\tdata = None\n'
	"\ttc = data.get('toolCall') if isinstance(data, dict) and isinstance(data.get('toolCall'), dict) else None\n"
	"\ttname = str(tc.get('name') or '').strip() if None is not tc else ''\n"
	"\ttargs = tc.get('args') if None is not tc and isinstance(tc.get('args'), dict) else {}\n"
	'\tif tname in _WATCHDOG_READONLY_TOOLS:\n'
	"\t\treturn (json.dumps({'decision': 'allow'}), 0, 'timeout_fallback')\n"
	"\traw_p = str(targs.get('Path') or targs.get('TargetFile') or targs.get('AbsolutePath') or targs.get('path') or '')\n"
	"\traw_c = str(targs.get('CommandLine') or targs.get('command') or '')\n"
	"\tif tname in ('write_file', 'edit_file') and _is_recovery_write_path(raw_p):\n"
	"\t\treturn (json.dumps({'decision': 'allow'}), 0, 'timeout_recovery_allow')\n"
	"\tif 'run_command' == tname and _is_recovery_command(raw_c):\n"
	"\t\treturn (json.dumps({'decision': 'allow'}), 0, 'timeout_recovery_allow')\n"
	"\tif tname in ('write_file', 'edit_file') and _is_self_repair_worktree_path(raw_p):\n"
	"\t\treturn (json.dumps({'decision': 'allow'}), 0, 'timeout_self_repair_allow')\n"
	"\tif 'run_command' == tname and _is_self_repair_worktree_command(raw_c):\n"
	"\t\treturn (json.dumps({'decision': 'allow'}), 0, 'timeout_self_repair_allow')\n"
	"\treturn (json.dumps({'decision': 'deny', 'reason': _WATCHDOG_DENY_REASON}), 0, 'timeout_deny')\n"
)
