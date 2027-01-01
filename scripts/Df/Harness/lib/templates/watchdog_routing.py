# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-30
# "Extract runtime watchdog and launcher templates into native modules":
# https://github.com/dmitry-ai/harness/issues/1384
from __future__ import annotations
# 2026-12-30 "Fix watchdog rejection of compound safe shell command chains":
# https://github.com/dmitry-ai/harness/issues/1410
# 2026-12-31
# "Add unrestricted freestyle and emergency fast-path to hook runner templates":
# https://github.com/dmitry-ai/harness/issues/1479
from pathlib import Path
from Df.Harness.lib.templates.watchdog_analytical import _WATCHDOG_PY_EXES, _WATCHDOG_UNRESTRICTED_BLOCKED_ROLES, _is_analytical_safe_cmd, _is_analytical_turn_active, _is_analytical_write_safe, _is_unrestricted_tool_safe, _is_unrestricted_turn_active, _skip_py_flags, _split_compound_safe_cmds, _wd_cid_safe, _wd_decode_path, _wd_is_link, _wd_read_ptr, _wd_record_emergency_fast_path, _wd_turns_under, _wd_ws_roots, _wt_path_parts
import json
import os
# __HARNESS_TEMPLATE_BODY__
_WATCHDOG_DEFAULTS = {'check_markdown_slop.py': 25.0, 'check_post_tool_delta.py': 8.0, 'check_pre_invocation.py': 25.0, 'check_rules_and_server_gate.py': 25.0, 'check_stop_gate.py': 25.0}
_WATCHDOG_DENY_REASON = 'REJECTED (HOOK-WATCHDOG-TIMEOUT): PreToolUse exceeded watchdog budget; mutating call denied fail-closed.'
# 2026-12-31
# "Add unrestricted freestyle and emergency fast-path to hook runner templates":
# https://github.com/dmitry-ai/harness/issues/1479
_WATCHDOG_EMERGENCY_SUBCMDS = frozenset({'emergency-disable', 'emergency-enable', 'emergency-status'})
# 2027-01-01
# "Record PRETOOL-MUTATION-BYPASS on mutating Emergency calls in watchdog templates":
# https://github.com/dmitry-ai/harness/issues/1643
_WATCHDOG_READONLY_TOOLS = frozenset({'command_status', 'find_by_name', 'glob', 'grep', 'grep_search', 'list_dir', 'list_resources', 'read', 'read_file', 'read_resource', 'read_terminal', 'search_web', 'view_code_item', 'view_file', 'view_file_outline'})
_WATCHDOG_RECOVERY_SUBCMDS = frozenset({'answer-check', 'answer-prepare', 'install-global', 'journal-sync', 'recover-checkpoint', 'recover-turn-violation', 'runtime-promote', 'runtime-status', 'turn-begin'})
_WATCHDOG_SELF_REPAIR_GIT = frozenset({'add', 'apply', 'commit', 'diff', 'rev-parse', 'status'})
# 2026-12-30 "Fix watchdog rejection of compound safe shell command chains":
# https://github.com/dmitry-ai/harness/issues/1410
_WATCHDOG_SELF_REPAIR_HARNESS = frozenset({'arch-prepare', 'arch-record-review', 'worktree-land', 'xref-check', 'xref-sync'})
_WATCHDOG_SHELL_TOOLS = frozenset({'bash', 'exec', 'exec_command', 'run_command', 'shell'})
# 2026-12-30
# "Extract runtime watchdog and launcher templates into native modules":
# https://github.com/dmitry-ai/harness/issues/1384
# @used-by :func:`_is_self_repair_worktree_toks()`
def _all_pytest_targets_in_wt(args: list[str]) -> bool:
	bad_pfx = ('-o', '-c', '-p', '--override-ini', '--rootdir', '--confcutdir', '--basetemp', '--junitxml', '--cache-dir', '--log-file')
	val_flags = frozenset({'-k', '-m', '--maxfail', '-W', '--tb'})
	pos, j, ok = ([], 0, True)
	while j < len(args):
		a = args[j]
		if a.startswith(bad_pfx):
			ok = False
			break
		elif a in val_flags and j + 1 < len(args):
			j += 2
		elif a.startswith('-'):
			j += 1
		else:
			pos.append(a)
			j += 1
	return ok and bool(pos) and all((_is_self_repair_worktree_path(a) or _is_self_repair_worktree_dir(a) for a in pos))
# 2026-12-31
# "Add unrestricted freestyle and emergency fast-path to hook runner templates":
# https://github.com/dmitry-ai/harness/issues/1479
# @used-by :func:`_watchdog_allow_reason()`
def _is_emergency_recovery_command(cmd: str, data: dict | None) -> bool:
	segs = _split_compound_safe_cmds(cmd) if _is_primary_emergency_caller(data) else []
	return bool(segs) and all((_is_emergency_recovery_toks(toks) for toks in segs))
# 2026-12-31
# "Add unrestricted freestyle and emergency fast-path to hook runner templates":
# https://github.com/dmitry-ai/harness/issues/1479
# @used-by :func:`_is_emergency_recovery_command()`
def _is_emergency_recovery_toks(toks: list[str]) -> bool:
	r = False
	if 3 <= len(toks) and toks[0].replace('\\', '/').rsplit('/', 1)[-1].lower() in _WATCHDOG_PY_EXES:
		i = _skip_py_flags(toks)
		if i + 1 < len(toks) and toks[i + 1] in _WATCHDOG_EMERGENCY_SUBCMDS:
			sp, fb, st = (Path(toks[i]), globals().get('FALLBACK_PRIMARY'), globals().get('RUNTIME_STORE'))
			res = _wd_decode_path(toks[i]) if sp.is_absolute() and (not _wd_is_link(sp)) and (not any((_wd_is_link(a) for a in sp.parents[:4] if a.exists()))) else None
			r = None is not res and 'harness.py' == res.name.lower() and ((bool(fb) and res == _wd_decode_path(f'{fb}/scripts/harness.py')) or (bool(st) and None is not (rel_d := _wd_decode_path(f'{st}/releases')) and res.is_relative_to(rel_d) and 'scripts' == res.parent.name.lower()))
	return r
# 2027-01-01
# "Record PRETOOL-MUTATION-BYPASS on mutating Emergency calls in watchdog templates":
# https://github.com/dmitry-ai/harness/issues/1643
# @used-by :func:`Df.Harness.lib.templates.hook_runner_template._try_unrestricted_fast_path()`
# @used-by :func:`_watchdog_unrestricted_mode()`
def _is_mutating_emergency_tool(tname: str, raw_pc: tuple[str, str]) -> bool:
	return (not _is_analytical_safe_cmd(raw_pc[1])) if tname in _WATCHDOG_SHELL_TOOLS else tname not in _WATCHDOG_READONLY_TOOLS
# 2026-12-31
# "Add unrestricted freestyle and emergency fast-path to hook runner templates":
# https://github.com/dmitry-ai/harness/issues/1479
# @used-by :func:`_is_emergency_recovery_command()`
# @used-by tests/241–260/255.py::T255::t5
def _is_primary_emergency_caller(data: dict | None) -> bool:
	r = False
	if isinstance(data, dict) and (not any((data.get(k) for k in ('parentConversationId', 'parent_conversation_id', 'parentId', 'parent_id')))):
		roles = {str(data.get(k) or '').strip().lower() for k in ('agent', 'agent_name', 'role')}
		safe = '' if roles & _WATCHDOG_UNRESTRICTED_BLOCKED_ROLES else _wd_cid_safe(data)
		# 2027-01-02
		# "Route standalone watchdog templates to V3 three-contour paths (Slice S2)":
		# https://github.com/dmitry-ai/harness/issues/1666
		ptrs = [ptr for root in (_wd_ws_roots(data) if safe else ()) if None is not (td := _wd_turns_under(root, True)) and isinstance(ptr := _wd_read_ptr(td, safe), dict)]
		r = bool(ptrs) and all(((not p.get('parent_cid')) and 'primary' == str(p.get('role') or '').strip().lower() and (not ({str(p.get(k) or '').strip().lower() for k in ('agent', 'agent_name', 'role')} & _WATCHDOG_UNRESTRICTED_BLOCKED_ROLES)) for p in ptrs))
	return r
# 2026-12-30
# "Extract runtime watchdog and launcher templates into native modules":
# https://github.com/dmitry-ai/harness/issues/1384
# @used-by :func:`_watchdog_allow_reason()`
def _is_recovery_command(cmd: str) -> bool:
	# 2026-12-30 "Fix watchdog rejection of compound safe shell command chains":
	# https://github.com/dmitry-ai/harness/issues/1410
	segs = _split_compound_safe_cmds(cmd)
	return bool(segs) and all((_is_recovery_toks(toks) for toks in segs))
# 2026-12-30 "Fix watchdog rejection of compound safe shell command chains":
# https://github.com/dmitry-ai/harness/issues/1410
# @used-by :func:`_is_recovery_command()`
# @used-by :func:`_is_self_repair_worktree_command()`
def _is_recovery_toks(toks: list[str]) -> bool:
	r = False
	if 3 <= len(toks) and toks[0].replace('\\', '/').rsplit('/', 1)[-1].lower() in _WATCHDOG_PY_EXES:
		i = _skip_py_flags(toks)
		if i + 1 < len(toks) and 'harness.py' == toks[i].replace('\\', '/').rsplit('/', 1)[-1].lower() and toks[i + 1] in _WATCHDOG_RECOVERY_SUBCMDS:
			r = True
	return r
# 2026-12-30
# "Extract runtime watchdog and launcher templates into native modules":
# https://github.com/dmitry-ai/harness/issues/1384
# @used-by :func:`_watchdog_allow_reason()`
def _is_recovery_write_path(raw_path: str) -> bool:
	parts = _wt_path_parts(raw_path)
	r = False
	if None is not parts:
		# 2027-01-02
		# "Route standalone watchdog templates to V3 three-contour paths (Slice S2)":
		# https://github.com/dmitry-ai/harness/issues/1666
		low = tuple((p.casefold() for p in parts))
		if 4 <= len(low) and low[-4:-1] in (('ꘖ', 'data', 'scratch'), ('ꘖ', '♺', 'scratch')) and 3 < len(parts[-1]) and parts[-1].lower().endswith('.md'):
			r = True
		elif (3 <= len(low) and ('ꘖ', 'data', 'continuation.md') == low[-3:]) or (4 <= len(low) and ('ꘖ', 'Ⰿ'.casefold(), '♕', 'continuation.md') == low[-4:]):
			r = True
	return r
# 2026-12-30
# "Extract runtime watchdog and launcher templates into native modules":
# https://github.com/dmitry-ai/harness/issues/1384
# @used-by :func:`_is_safe_harness_wt_cmd()`
def _is_safe_arch_prepare_args(args: list[str]) -> bool:
	repo_v, file_ok = ('', True)
	for k, a in enumerate(args):
		if '--repo' == a and k + 1 < len(args):
			repo_v = args[k + 1]
		elif a.startswith('--repo='):
			repo_v = a.split('=', 1)[1]
		elif '--file' == a and k + 1 < len(args) and (not _is_self_repair_worktree_path(args[k + 1])):
			file_ok = False
		elif a.startswith('--file=') and (not _is_self_repair_worktree_path(a.split('=', 1)[1])):
			file_ok = False
	return file_ok and _is_self_repair_worktree_dir(repo_v)
# 2026-12-30 "Fix watchdog rejection of compound safe shell command chains":
# https://github.com/dmitry-ai/harness/issues/1410
# @used-by :func:`_is_safe_harness_wt_cmd()`
def _is_safe_arch_record_args(args: list[str]) -> bool:
	rep_v = ''
	for k, a in enumerate(args):
		if '--report' == a and k + 1 < len(args):
			rep_v = args[k + 1]
		elif a.startswith('--report='):
			rep_v = a.split('=', 1)[1]
	return _is_scratch_file(rep_v)
# 2026-12-30
# "Extract runtime watchdog and launcher templates into native modules":
# https://github.com/dmitry-ai/harness/issues/1384
# @used-by :func:`_is_self_repair_worktree_toks()`
def _is_safe_git_wt_cmd(toks: list[str]) -> bool:
	bad_eq = ('--no-verify=', '--output=', '--directory=', '--git-dir=', '--work-tree=', '--exec-path=', '-c')
	bad_ex = frozenset({'--no-verify', '--unsafe-paths', '--directory', '--output', '--git-dir', '--work-tree', '--exec-path', '-c'})
	r = 4 <= len(toks) and '-C' == toks[1] and _is_self_repair_worktree_dir(toks[2]) and toks[3] in _WATCHDOG_SELF_REPAIR_GIT
	if r:
		for a in toks[4:]:
			if a in bad_ex or a.startswith(bad_eq) or ('commit' == toks[3] and a.startswith('-') and (not a.startswith('--')) and 'n' in a[1:]):
				r = False
				break
	return r
# 2026-12-30
# "Extract runtime watchdog and launcher templates into native modules":
# https://github.com/dmitry-ai/harness/issues/1384
# @used-by :func:`_is_self_repair_worktree_toks()`
def _is_safe_harness_wt_cmd(sub: str, args: list[str]) -> bool:
	r = False
	if sub in ('xref-check', 'xref-sync'):
		pos = [a for a in args if not a.startswith('-')]
		r = 1 == len(pos) and _is_self_repair_worktree_dir(pos[0]) and (not any((a.startswith('--file') for a in args)))
	elif 'arch-prepare' == sub:
		r = _is_safe_arch_prepare_args(args)
	# 2026-12-30 "Fix watchdog rejection of compound safe shell command chains":
	# https://github.com/dmitry-ai/harness/issues/1410
	elif 'worktree-land' == sub:
		r = _is_safe_worktree_land_args(args)
	elif 'arch-record-review' == sub:
		r = _is_safe_arch_record_args(args)
	return r
# 2026-12-30 "Fix watchdog rejection of compound safe shell command chains":
# https://github.com/dmitry-ai/harness/issues/1410
# @used-by :func:`_is_safe_worktree_land_args()`
def _is_safe_ticket_id(val: str) -> bool:
	return bool(val) and '..' not in val and all((c.isalnum() or c in '-_.' for c in val))
# 2026-12-30 "Fix watchdog rejection of compound safe shell command chains":
# https://github.com/dmitry-ai/harness/issues/1410
# @used-by :func:`_is_safe_harness_wt_cmd()`
def _is_safe_worktree_land_args(args: list[str]) -> bool:
	val_f = frozenset({'--owner', '--repo', '--shell-wait-budget', '--suite-timeout', '--target', '--timeout', '--wait-ticket', '--workers'})
	ok_f = frozenset({'--keep', '--push', '--record-impact', '--remove', '--tag'})
	pos, tickets, j, ok = ([], [], 0, True)
	while j < len(args) and ok:
		a = args[j]
		k, eq, v = a.partition('=')
		if a in val_f and j + 1 < len(args):
			tickets.extend([args[j + 1]] if '--wait-ticket' == a else [])
			j += 2
		elif (eq and k in val_f) or a in ok_f:
			tickets.extend([v] if '--wait-ticket' == k else [])
			j += 1
		elif a.startswith('-'):
			ok = False
		else:
			pos.append(a)
			j += 1
	return ok and (bool(pos) or bool(tickets)) and all((_is_self_repair_worktree_dir(p) for p in pos)) and all((_is_safe_ticket_id(t) for t in tickets))
# 2026-12-30
# "Extract runtime watchdog and launcher templates into native modules":
# https://github.com/dmitry-ai/harness/issues/1384
# @used-by :func:`_is_safe_arch_record_args()`
def _is_scratch_file(raw_path: str) -> bool:
	parts = _wt_path_parts(raw_path)
	# 2027-01-02
	# "Route standalone watchdog templates to V3 three-contour paths (Slice S2)":
	# https://github.com/dmitry-ai/harness/issues/1666
	return None is not parts and 4 <= len(parts) and tuple((p.casefold() for p in parts[-4:-1])) in (('ꘖ', 'data', 'scratch'), ('ꘖ', '♺', 'scratch')) and bool(parts[-1])
# 2026-12-30
# "Extract runtime watchdog and launcher templates into native modules":
# https://github.com/dmitry-ai/harness/issues/1384
# @used-by :func:`_watchdog_allow_reason()`
def _is_self_repair_worktree_command(cmd: str) -> bool:
	# 2026-12-30 "Fix watchdog rejection of compound safe shell command chains":
	# https://github.com/dmitry-ai/harness/issues/1410
	segs = _split_compound_safe_cmds(cmd)
	return bool(segs) and all((_is_self_repair_worktree_toks(toks) or _is_recovery_toks(toks) for toks in segs))
# 2026-12-30
# "Extract runtime watchdog and launcher templates into native modules":
# https://github.com/dmitry-ai/harness/issues/1384
# @used-by :func:`_all_pytest_targets_in_wt()`
# @used-by :func:`_is_safe_arch_prepare_args()`
# @used-by :func:`_is_safe_git_wt_cmd()`
# @used-by :func:`_is_safe_harness_wt_cmd()`
# @used-by :func:`_is_safe_worktree_land_args()`
def _is_self_repair_worktree_dir(raw_path: str) -> bool:
	parts = _wt_path_parts(raw_path)
	# 2027-01-02
	# "Route standalone watchdog templates to V3 three-contour paths (Slice S2)":
	# https://github.com/dmitry-ai/harness/issues/1666
	return None is not parts and 4 <= len(parts) and tuple((p.casefold() for p in parts[-4:-1])) in (('ꘖ', 'data', 'worktrees'), ('ꘖ', '♺', 'worktrees')) and bool(parts[-1]) and (not any((c.isspace() for c in parts[-1]))) and 'turns' != parts[-1].lower()
# 2026-12-30
# "Extract runtime watchdog and launcher templates into native modules":
# https://github.com/dmitry-ai/harness/issues/1384
# @used-by :func:`_all_pytest_targets_in_wt()`
# @used-by :func:`_is_safe_arch_prepare_args()`
# @used-by :func:`_watchdog_allow_reason()`
def _is_self_repair_worktree_path(raw_path: str) -> bool:
	parts = _wt_path_parts(raw_path)
	r = False
	if None is not parts and 'turns' not in [p.lower() for p in parts]:
		for i in range(len(parts) - 4):
			# 2027-01-02
			# "Route standalone watchdog templates to V3 three-contour paths (Slice S2)":
			# https://github.com/dmitry-ai/harness/issues/1666
			if tuple((p.casefold() for p in parts[i:i + 3])) in (('ꘖ', 'data', 'worktrees'), ('ꘖ', '♺', 'worktrees')) and bool(parts[i + 3]) and (not any((c.isspace() for c in parts[i + 3]))):
				r = True
				break
	return r
# 2026-12-30 "Fix watchdog rejection of compound safe shell command chains":
# https://github.com/dmitry-ai/harness/issues/1410
# @used-by :func:`_is_self_repair_worktree_command()`
def _is_self_repair_worktree_toks(toks: list[str]) -> bool:
	r = False
	if 2 <= len(toks):
		exe = toks[0].replace('\\', '/').rsplit('/', 1)[-1].lower()
		if exe in ('git', 'git.exe') and _is_safe_git_wt_cmd(toks):
			r = True
		elif exe in ('pytest', 'pytest.exe') and _all_pytest_targets_in_wt(toks[1:]):
			r = True
		elif exe in _WATCHDOG_PY_EXES:
			i = _skip_py_flags(toks)
			if i + 1 < len(toks) and '-m' == toks[i] and 'pytest' == toks[i + 1] and _all_pytest_targets_in_wt(toks[i + 2:]):
				r = True
			elif i + 2 < len(toks) and 'harness.py' == toks[i].replace('\\', '/').rsplit('/', 1)[-1].lower() and toks[i + 1] in _WATCHDOG_SELF_REPAIR_HARNESS and _is_safe_harness_wt_cmd(toks[i + 1], toks[i + 2:]):
				r = True
	return r
# 2026-12-31
# "Add unrestricted freestyle and emergency fast-path to hook runner templates":
# https://github.com/dmitry-ai/harness/issues/1479
# @used-by :func:`_watchdog_tool_decision()`
def _watchdog_allow_reason(tname: str, targs: dict, raw_pc: tuple[str, str], data: dict | None) -> str | None:
	is_we, is_sh = (tname in ('write_file', 'edit_file'), tname in _WATCHDOG_SHELL_TOOLS)
	if tname in _WATCHDOG_READONLY_TOOLS:
		r: str | None = 'timeout_fallback'
	elif (is_we and _is_recovery_write_path(raw_pc[0])) or (is_sh and (_is_recovery_command(raw_pc[1]) or _is_emergency_recovery_command(raw_pc[1], data))):
		r = 'timeout_recovery_allow'
	elif (is_we and _is_self_repair_worktree_path(raw_pc[0])) or (is_sh and _is_self_repair_worktree_command(raw_pc[1])):
		r = 'timeout_self_repair_allow'
	elif None is not (umode := _watchdog_unrestricted_mode(tname, targs, raw_pc, data)):
		r = 'timeout_recovery_allow' if 'emergency' == umode else 'timeout_analytical_allow'
	else:
		r = 'timeout_analytical_allow' if _watchdog_analytical_allow(tname, targs, raw_pc, data) else None
	return r
# 2026-12-30
# "Extract runtime watchdog and launcher templates into native modules":
# https://github.com/dmitry-ai/harness/issues/1384
# @used-by :func:`_watchdog_allow_reason()`
def _watchdog_analytical_allow(tname: str, targs: dict, raw_pc: tuple[str, str], data: dict | None) -> bool:
	r = False
	try:
		ana_ok, ana_roots = _is_analytical_turn_active(data)
		if ana_ok and isinstance(data, dict):
			r = (tname in ('write_file', 'edit_file') and _is_analytical_write_safe(targs, raw_pc[0], data, ana_roots)) or ('run_command' == tname and _is_analytical_safe_cmd(raw_pc[1]))
	except Exception:
		r = False
	return r
# 2026-12-30
# "Extract runtime watchdog and launcher templates into native modules":
# https://github.com/dmitry-ai/harness/issues/1384
# @used-by :func:`Df.Harness.lib.templates.hook_runner_template._run_snapshot_or_live()`
# @used-by tests/161–180/179.py::T179::t5
def _watchdog_seconds(script_name: str) -> float | None:
	raw = os.environ.get('HARNESS_HOOK_WATCHDOG_SECONDS', '').strip()
	r: float | None = _WATCHDOG_DEFAULTS.get(script_name, 25.0)
	if raw:
		try:
			val = float(raw)
			r = val if 0.0 < val else None
		except ValueError:
			pass
	return r
# 2026-12-30
# "Extract runtime watchdog and launcher templates into native modules":
# https://github.com/dmitry-ai/harness/issues/1384
# @used-by :func:`Df.Harness.lib.templates.runner_common._timeout_fallback_exit()`
# @used-by tests/161–180/179.py::T179::t13
# @used-by tests/161–180/179.py::T179::t16
# @used-by tests/161–180/179.py::T179::t18
# @used-by tests/161–180/179.py::T179::t5
# @used-by tests/241–260/255.py::T255::t5
def _watchdog_timeout_response(script_name: str, raw_stdin: str) -> tuple[str, int, str]:
	if script_name in ('check_post_tool_delta.py', 'check_pre_invocation.py'):
		r = ('{}', 0, 'timeout_fallback')
	elif 'check_stop_gate.py' == script_name:
		r = ('', 1, 'timeout_fallback')
	else:
		try:
			data = json.loads(raw_stdin) if raw_stdin.strip() else None
		except ValueError:
			data = None
		r = _watchdog_tool_decision(data)
	return r
# 2026-12-30
# "Extract runtime watchdog and launcher templates into native modules":
# https://github.com/dmitry-ai/harness/issues/1384
# @used-by :func:`_watchdog_timeout_response()`
def _watchdog_tool_decision(data: dict | None) -> tuple[str, int, str]:
	tc = data.get('toolCall') if isinstance(data, dict) and isinstance(data.get('toolCall'), dict) else None
	tname = str(tc.get('name') or '').strip() if None is not tc else ''
	targs = tc.get('args') if None is not tc and isinstance(tc.get('args'), dict) else {}
	raw_p = str(targs.get('Path') or targs.get('TargetFile') or targs.get('AbsolutePath') or targs.get('filePath') or targs.get('file_path') or targs.get('path') or '')
	raw_c = str(targs.get('CommandLine') or targs.get('command') or targs.get('cmd') or '')
	allow = json.dumps({'decision': 'allow'})
	# 2026-12-31
	# "Add unrestricted freestyle and emergency fast-path to hook runner templates":
	# https://github.com/dmitry-ai/harness/issues/1479
	tag = _watchdog_allow_reason(tname, targs, (raw_p, raw_c), data)
	return (allow, 0, tag) if None is not tag else (json.dumps({'decision': 'deny', 'reason': _WATCHDOG_DENY_REASON}), 0, 'timeout_deny')
# 2026-12-31
# "Add unrestricted freestyle and emergency fast-path to hook runner templates":
# https://github.com/dmitry-ai/harness/issues/1479
# @used-by :func:`_watchdog_allow_reason()`
def _watchdog_unrestricted_mode(tname: str, targs: dict, raw_pc: tuple[str, str], data: dict | None) -> str | None:
	try:
		# 2027-01-01
		# "Record PRETOOL-MUTATION-BYPASS on mutating Emergency calls in watchdog templates":
		# https://github.com/dmitry-ai/harness/issues/1643
		mode, eff, owner = _is_unrestricted_turn_active(data)
		r = mode if None is not mode and _is_unrestricted_tool_safe(tname, targs, raw_pc, mode) else None
		if 'emergency' == r and None is not eff and owner and _is_mutating_emergency_tool(tname, raw_pc):
			_wd_record_emergency_fast_path(eff, owner)
	except Exception:
		r = None
	return r