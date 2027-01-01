# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-30
# "Extract runtime watchdog and launcher templates into native modules":
# https://github.com/dmitry-ai/harness/issues/1384
from __future__ import annotations
from pathlib import Path
import json
import os
# 2026-12-31
# "Add unrestricted freestyle and emergency fast-path to hook runner templates":
# https://github.com/dmitry-ai/harness/issues/1479
import time
# __HARNESS_TEMPLATE_BODY__
_WATCHDOG_ANA_GIT_RO = frozenset({'branch', 'cat-file', 'describe', 'diff', 'log', 'ls-files', 'ls-tree', 'rev-list', 'rev-parse', 'show', 'status', 'tag'})
# 2026-12-30
# "Admit read-only journal commands in analytical watchdog template":
# https://github.com/dmitry-ai/harness/issues/1411
_WATCHDOG_ANA_HARNESS_RO = frozenset({'code-outline', 'control-plane-status', 'doctor', 'emergency-status', 'evidence-excerpt', 'evidence-query', 'freestyle-status', 'git-read', 'instances', 'journal-read', 'journal-resolve', 'land-status', 'lite-status', 'paths', 'rules-audit', 'runtime-status', 'status', 'worktree-status', 'xref-check'})
_WATCHDOG_ANA_RO_EXES = frozenset({'cat', 'cut', 'df', 'dirname', 'du', 'echo', 'file', 'free', 'get-childitem', 'get-content', 'get-item', 'grep', 'head', 'id', 'jq', 'ls', 'md5sum', 'ps', 'pwd', 'readlink', 'realpath', 'rg', 'select-string', 'sha256sum', 'stat', 'tail', 'test-path', 'tr', 'uname', 'uptime', 'wc', 'which', 'whoami', 'zcat', 'zgrep'})
_WATCHDOG_CDP_HINTS = ('127.0.0.1', 'localhost', '[::1]', '/json', '/devtools/', 'devtoolsactiveport', 'chrome-remote-interface', 'chrome-devtools-mcp', 'mcp_config', 'local state', 'cookies', 'login data', 'web data', 'profile', '.lnk', 'createshortcut', 'setarguments(')
# 2026-12-31
# "Add unrestricted freestyle and emergency fast-path to hook runner templates":
# https://github.com/dmitry-ai/harness/issues/1479
_WATCHDOG_IMMUNE_TOOLS = frozenset({'invoke_subagent', 'send_input', 'send_message', 'spawn_agent', 'subagent'})
_WATCHDOG_INTRINSIC_ROLES = frozenset({'arch-strategist', 'freestyle-oracle', 'strategist'})
_WATCHDOG_JOURNAL_HINTS = ('ꙮ', 'ꘖ', '\\ua66e', '\\ua616', 'record_step.py')
_WATCHDOG_NON_PRIMARY_ROLES = frozenset({'arch', 'arch-auditor', 'child', 'upwork-aa'})
# 2026-12-30
# "Admit read-only journal commands in analytical watchdog template":
# https://github.com/dmitry-ai/harness/issues/1411
_WATCHDOG_PROTECTED_TOKENS = ('ꘖ/data/turns', 'ꘖ\\data\\turns', '\\ua616/data/turns', '\\ua616\\data\\turns', 'record_step.py', 'freestyle-enable', 'freestyle-disable', 'emergency-enable', 'emergency-disable')
_WATCHDOG_PY_EXES = frozenset({'py', 'py.exe', 'python', 'python.exe', 'python3', 'python3.exe'})
_WATCHDOG_PY_FLAGS = frozenset({'-B', '-E', '-I', '-S', '-s', '-u'})
# 2026-12-30 "Fix watchdog rejection of compound safe shell command chains":
# https://github.com/dmitry-ai/harness/issues/1410
_WATCHDOG_SHELL_META = ('|', '>', '<', '`', '\n', '\r', '\x00', '$(', '${', '@(', '\\"', "\\'", '‘', '’', '‚', '‛', '“', '”', '„')
# 2026-12-31
# "Add unrestricted freestyle and emergency fast-path to hook runner templates":
# https://github.com/dmitry-ai/harness/issues/1479
_WATCHDOG_UNRESTRICTED_BLOCKED_ROLES = frozenset({'arch', 'arch-auditor', 'arch-strategist', 'child', 'freestyle-oracle', 'strategist', 'upwork-aa'})
_WATCHDOG_UNRESTRICTED_DENY_HINTS = ('arch-abort-dispatch', 'arch-dispatch', 'arch-prepare', 'arch-record-review', 'arch-reviews/packages/', 'arch_dispatch', 'arch_prepare', 'exec_enable', 'freestyle-enable', 'freestyleoverridecli', 'freestyleoverridestore', 'record_step.py')
# 2026-12-30 "Fix watchdog rejection of compound safe shell command chains":
# https://github.com/dmitry-ai/harness/issues/1410
# @used-by :func:`_split_compound_segments()`
def _compound_sep_step(cmd: str, i: int) -> int:
	ch = cmd[i]
	return 2 if '&' == ch and '&&' == cmd[i:i + 2] else (1 if ';' == ch else 0)
# 2026-12-30
# "Extract runtime watchdog and launcher templates into native modules":
# https://github.com/dmitry-ai/harness/issues/1384
# @used-by :func:`_split_compound_safe_cmds()`
def _has_unquoted_parens(cmd: str) -> bool:
	quote, r = ('', False)
	for ch in cmd:
		if quote:
			if ch == quote:
				quote = ''
		elif ch in ("'", '"'):
			quote = ch
		elif ch in ('(', ')'):
			r = True
			break
	return r or bool(quote)
# 2026-12-30
# "Extract runtime watchdog and launcher templates into native modules":
# https://github.com/dmitry-ai/harness/issues/1384
# @used-by :func:`_is_analytical_safe_toks()`
def _is_analytical_harness_cmd(toks: list[str], idx: int) -> bool:
	r = False
	if idx + 1 < len(toks) and toks[idx + 1] in _WATCHDOG_ANA_HARNESS_RO:
		sp, fb, st = (Path(toks[idx]), globals().get('FALLBACK_PRIMARY'), globals().get('RUNTIME_STORE'))
		res = _wd_decode_path(toks[idx]) if sp.is_absolute() and (not _wd_is_link(sp)) and (not any((_wd_is_link(a) for a in sp.parents[:4] if a.exists()))) else None
		r = None is not res and 'harness.py' == res.name.lower() and ((bool(fb) and res == _wd_decode_path(f'{fb}/scripts/harness.py')) or (bool(st) and None is not (rel_d := _wd_decode_path(f'{st}/releases')) and res.is_relative_to(rel_d) and 'scripts' == res.parent.name.lower()))
	return r
# 2026-12-30
# "Extract runtime watchdog and launcher templates into native modules":
# https://github.com/dmitry-ai/harness/issues/1384
# @used-by :func:`Df.Harness.lib.templates.watchdog_routing._is_mutating_emergency_tool()`
# @used-by :func:`Df.Harness.lib.templates.watchdog_routing._watchdog_analytical_allow()`
# @used-by tests/161–180/179.py::T179::t11
# @used-by tests/161–180/179.py::T179::t12
# @used-by tests/161–180/179.py::T179::t4
def _is_analytical_safe_cmd(cmd: str) -> bool:
	# 2026-12-30 "Fix watchdog rejection of compound safe shell command chains":
	# https://github.com/dmitry-ai/harness/issues/1410
	low = str(cmd or '').lower()
	segs = [] if (not low.strip()) or any((h in low for h in _WATCHDOG_CDP_HINTS)) or any((t in low for t in _WATCHDOG_PROTECTED_TOKENS)) else _split_compound_safe_cmds(cmd)
	return bool(segs) and all((_is_analytical_safe_toks(toks) for toks in segs))
# 2026-12-30 "Fix watchdog rejection of compound safe shell command chains":
# https://github.com/dmitry-ai/harness/issues/1410
# @used-by :func:`_is_analytical_safe_cmd()`
def _is_analytical_safe_toks(toks: list[str]) -> bool:
	exe = toks[0].replace('\\', '/').rsplit('/', 1)[-1].lower() if toks else ''
	stem = exe[:-4] if exe.endswith('.exe') else exe
	if stem in _WATCHDOG_ANA_RO_EXES:
		r = not ('rg' == stem and any((a.startswith('--pre') for a in toks[1:])))
	elif stem in ('find', 'git'):
		r = _is_safe_ana_git(toks[1:]) if 'git' == stem else (not any((a.lower() in ('-delete', '-exec', '-execdir', '-fls', '-fprint', '-fprint0', '-fprintf', '-ok', '-okdir') for a in toks[1:])))
	else:
		r = _is_analytical_harness_cmd(toks, _skip_py_flags(toks)) if exe in _WATCHDOG_PY_EXES else False
	return r
# 2026-12-30
# "Extract runtime watchdog and launcher templates into native modules":
# https://github.com/dmitry-ai/harness/issues/1384
# @used-by :func:`Df.Harness.lib.templates.watchdog_routing._watchdog_analytical_allow()`
# @used-by tests/161–180/179.py::T179::t4
def _is_analytical_turn_active(data: dict | None) -> tuple[bool, list[Path]]:
	r: tuple[bool, list[Path]] = (False, [])
	if isinstance(data, dict) and str(data.get('role') or '').strip().lower() not in _WATCHDOG_NON_PRIMARY_ROLES and str(data.get('agent') or '').strip().lower() not in _WATCHDOG_NON_PRIMARY_ROLES:
		safe, roots = (_wd_cid_safe(data), [])
		for root in (_wd_ws_roots(data) if safe else ()):
			found, extra = _wd_walk_analytical(root, safe)
			roots.extend(extra)
			if None is not found:
				r = (found, roots if found else [])
				break
	return r
# 2026-12-30
# "Extract runtime watchdog and launcher templates into native modules":
# https://github.com/dmitry-ai/harness/issues/1384
# @used-by :func:`Df.Harness.lib.templates.watchdog_routing._watchdog_analytical_allow()`
# @used-by tests/161–180/179.py::T179::t4
def _is_analytical_write_safe(targs: dict, raw_p: str, data: dict, extra_roots: list[Path]) -> bool:
	p = _wd_resolve_write_path(raw_p, data)
	r = False
	if None is not p and (not _wd_is_link(p)) and (not any((h in f'{raw_p} {json.dumps(targs, ensure_ascii=False, default=str)}'.lower() for h in _WATCHDOG_CDP_HINTS))):
		try:
			res, ws = (p.resolve(), list(dict.fromkeys(_wd_ws_roots(data) + extra_roots)))
			t_roots = [Path(os.environ[k]).resolve() for k in ('TEMP', 'TMP', 'TMPDIR') if os.environ.get(k)] + ([] if 'nt' == os.name else [Path('/tmp').resolve()])
			r = any((res != (sc := (wr / rel).resolve()) and res.is_relative_to(sc) and (not any((_wd_is_link(a) for a in p.parents[:len(res.relative_to(sc).parts)] if a.exists()))) for wr in ws for rel in ('ꘖ/data/scratch', '_/ꘖ/data/scratch'))) or (bool(ws) and 'ꘖ' not in res.parts and any((res.is_relative_to(tr) for tr in t_roots)) and (not any((res.is_relative_to(wr) for wr in ws))))
		except OSError:
			r = False
	return r
# 2026-12-30
# "Extract runtime watchdog and launcher templates into native modules":
# https://github.com/dmitry-ai/harness/issues/1384
# @used-by :func:`_is_analytical_safe_toks()`
def _is_safe_ana_git(args: list[str]) -> bool:
	bad, i, ok = (('--config-env', '--exec-path', '--output', '--upload-pack', '-c'), 0, True)
	while i < len(args) and args[i].startswith('-'):
		if any((args[i] == b or args[i].startswith(b + '=') or ('-c' == b and args[i].startswith('-c')) for b in bad)):
			ok = False
			break
		i += 2 if args[i] in ('-C', '--git-dir', '--work-tree') else 1
	sub, rest = (args[i].lower() if ok and i < len(args) else '', args[i + 1:])
	return ok and sub in _WATCHDOG_ANA_GIT_RO and (not any(('--output' == a or a.startswith('--output=') for a in rest))) and (all((a in ('-a', '-l', '-r', '-v', '-vv', '--all', '--list', '--remotes', '--show-current', '--verbose') for a in rest)) if 'branch' == sub else (all((a in ('-l', '-n', '--list') or a.startswith('--sort=') for a in rest)) if 'tag' == sub else True))
# 2026-12-31
# "Add unrestricted freestyle and emergency fast-path to hook runner templates":
# https://github.com/dmitry-ai/harness/issues/1479
# @used-by :func:`Df.Harness.lib.templates.hook_runner_template._try_unrestricted_fast_path()`
# @used-by :func:`Df.Harness.lib.templates.watchdog_routing._watchdog_unrestricted_mode()`
def _is_unrestricted_tool_safe(tname: str, targs: dict, raw_pc: tuple[str, str], mode: str='') -> bool:
	raw_low = f'{raw_pc[0]} {raw_pc[1]} {json.dumps(targs, ensure_ascii=False, default=str)}'.lower()
	norm_low = raw_low.replace('\\', '/')
	return bool(tname) and tname not in _WATCHDOG_IMMUNE_TOOLS and (not tname.startswith(('browser_', 'mcp_'))) and (not ('$' in raw_low and 'enable' in raw_low)) and (not ('freestyle' in norm_low and any((k in norm_low for k in ('enable', 'override'))))) and (not any((h in raw_low or h in norm_low for h in (*_WATCHDOG_CDP_HINTS, *_WATCHDOG_UNRESTRICTED_DENY_HINTS, *(_WATCHDOG_JOURNAL_HINTS if 'freestyle' == mode else ())))))
# 2026-12-31
# "Add unrestricted freestyle and emergency fast-path to hook runner templates":
# https://github.com/dmitry-ai/harness/issues/1479
# @used-by :func:`Df.Harness.lib.templates.hook_runner_template._try_unrestricted_fast_path()`
# @used-by :func:`Df.Harness.lib.templates.watchdog_routing._watchdog_unrestricted_mode()`
def _is_unrestricted_turn_active(data: dict | None) -> tuple[str | None, Path | None, str]:
	r: tuple[str | None, Path | None, str] = (None, None, '')
	if isinstance(data, dict):
		cwd_l, roles = (str(data.get('cwd') or '').lower(), {str(data.get(k) or '').strip().lower() for k in ('agent', 'agent_name', 'role')})
		safe = '' if (roles & _WATCHDOG_UNRESTRICTED_BLOCKED_ROLES) or any((h in cwd_l or h in cwd_l.replace('\\', '/') for h in _WATCHDOG_CDP_HINTS)) else _wd_cid_safe(data)
		for root in (_wd_ws_roots(data) if safe else ()):
			if None is not (hit := _wd_walk_unrestricted(root, safe))[0] and ('freestyle' != hit[0] or (not any((h in cwd_l or h in cwd_l.replace('\\', '/') for h in _WATCHDOG_JOURNAL_HINTS)))):
				r = hit
				break
	return r
# 2026-12-30
# "Extract runtime watchdog and launcher templates into native modules":
# https://github.com/dmitry-ai/harness/issues/1384
# @used-by :func:`Df.Harness.lib.templates.watchdog_routing._is_emergency_recovery_toks()`
# @used-by :func:`Df.Harness.lib.templates.watchdog_routing._is_recovery_toks()`
# @used-by :func:`Df.Harness.lib.templates.watchdog_routing._is_self_repair_worktree_toks()`
# @used-by :func:`_is_analytical_safe_toks()`
def _skip_py_flags(toks: list[str]) -> int:
	i, r = (1, -1)
	while i < len(toks) and toks[i].startswith('-'):
		if '-X' == toks[i] and i + 1 < len(toks):
			i += 2
		elif toks[i] in _WATCHDOG_PY_FLAGS:
			i += 1
		elif '-m' == toks[i]:
			break
		else:
			r = len(toks)
			break
	return i if -1 == r else r
# 2026-12-30 "Fix watchdog rejection of compound safe shell command chains":
# https://github.com/dmitry-ai/harness/issues/1410
# @used-by :func:`Df.Harness.lib.templates.watchdog_routing._is_emergency_recovery_command()`
# @used-by :func:`Df.Harness.lib.templates.watchdog_routing._is_recovery_command()`
# @used-by :func:`Df.Harness.lib.templates.watchdog_routing._is_self_repair_worktree_command()`
# @used-by :func:`_is_analytical_safe_cmd()`
# @used-by :func:`_split_safe_cmd()`
# @used-by tests/161–180/179.py::T179::t12
def _split_compound_safe_cmds(cmd: str) -> list[list[str]]:
	r: list[list[str]] = []
	if isinstance(cmd, str) and cmd.strip() and (not any((m in cmd for m in _WATCHDOG_SHELL_META))) and (not _has_unquoted_parens(cmd)):
		toks_list = [_tokenize_plain_cmd(s) for s in _split_compound_segments(cmd)]
		r = toks_list if toks_list and all(toks_list) else []
	return r
# 2026-12-30 "Fix watchdog rejection of compound safe shell command chains":
# https://github.com/dmitry-ai/harness/issues/1410
# @used-by :func:`_split_compound_safe_cmds()`
def _split_compound_segments(cmd: str) -> list[str]:
	segs, cur, quote, i = ([], [], '', 0)
	while i < len(cmd):
		ch = cmd[i]
		if quote or ch in ("'", '"'):
			quote = '' if ch == quote else (ch if not quote else quote)
			cur.append(ch)
			i += 1
		elif ch in (';', '&'):
			step, seg = (_compound_sep_step(cmd, i), ''.join(cur).strip())
			if not (step and seg):
				segs, cur = ([], [])
				break
			segs.append(seg)
			cur, i = ([], i + step)
		else:
			cur.append(ch)
			i += 1
	tail = ''.join(cur).strip()
	return [*segs, tail] if tail and (not quote) else []
# 2026-12-30
# "Extract runtime watchdog and launcher templates into native modules":
# https://github.com/dmitry-ai/harness/issues/1384
# @used-by unused
def _split_safe_cmd(cmd: str) -> list[str]:
	# 2026-12-30 "Fix watchdog rejection of compound safe shell command chains":
	# https://github.com/dmitry-ai/harness/issues/1410
	segs = _split_compound_safe_cmds(cmd)
	return segs[0] if 1 == len(segs) else []
# 2026-12-30
# "Extract runtime watchdog and launcher templates into native modules":
# https://github.com/dmitry-ai/harness/issues/1384
# @used-by :func:`_split_compound_safe_cmds()`
def _tokenize_plain_cmd(cmd: str) -> list[str]:
	toks, cur, quote, has = ([], [], '', False)
	for ch in cmd:
		if quote:
			if ch == quote:
				quote = ''
			else:
				cur.append(ch)
		elif ch in ("'", '"'):
			quote, has = (ch, True)
		elif ch.isspace():
			if cur or has:
				toks.append(''.join(cur))
				cur, has = ([], False)
		else:
			cur.append(ch)
	if cur or has:
		toks.append(''.join(cur))
	return toks
# 2026-12-30
# "Extract runtime watchdog and launcher templates into native modules":
# https://github.com/dmitry-ai/harness/issues/1384
# @used-by :func:`Df.Harness.lib.templates.watchdog_routing._is_primary_emergency_caller()`
# @used-by :func:`_is_analytical_turn_active()`
# @used-by :func:`_is_unrestricted_turn_active()`
def _wd_cid_safe(data: dict) -> str:
	pts = Path(str(data.get('transcriptPath') or data.get('transcript_path') or '').strip()).parts
	cid = str(data.get('conversationId') or data.get('conversation_id') or data.get('sessionId') or data.get('session_id') or data.get('trajectory_id') or '').strip() or next((pts[i + 1] for i, seg in enumerate(pts) if 'brain' == seg.lower() and i + 1 < len(pts) and 36 == len(pts[i + 1]) and 4 == pts[i + 1].count('-')), '')
	return ''.join((c if c.isalnum() or c in '_.-' else '_' for c in cid.strip().lower()))
# 2026-12-30
# "Extract runtime watchdog and launcher templates into native modules":
# https://github.com/dmitry-ai/harness/issues/1384
# @used-by :func:`Df.Harness.lib.templates.watchdog_routing._is_emergency_recovery_toks()`
# @used-by :func:`_is_analytical_harness_cmd()`
# @used-by :func:`_wd_resolve_unrestricted_at()`
# @used-by :func:`_wd_resolve_write_path()`
# @used-by :func:`_wd_walk_analytical()`
# @used-by :func:`_wd_walk_unrestricted()`
# @used-by :func:`_wd_ws_roots()`
def _wd_decode_path(raw: str) -> Path | None:
	from urllib.parse import unquote
	stripped = raw.strip()
	s = unquote(stripped[7:]) if stripped.lower().startswith('file://') else stripped
	s = s[1:] if 3 <= len(s) and '/' == s[0] and ':' == s[2] else s
	try:
		r = Path(s).resolve() if s else None
	except OSError:
		r = None
	return r
# 2026-12-30
# "Extract runtime watchdog and launcher templates into native modules":
# https://github.com/dmitry-ai/harness/issues/1384
# @used-by :func:`Df.Harness.lib.templates.watchdog_routing._is_emergency_recovery_toks()`
# @used-by :func:`_is_analytical_harness_cmd()`
# @used-by :func:`_is_analytical_write_safe()`
# @used-by :func:`_wd_ptr_active()`
# @used-by :func:`_wd_read_json()`
# @used-by :func:`_wd_resolve_unrestricted_at()`
# @used-by :func:`_wd_turns_under()`
# @used-by :func:`_wd_walk_analytical()`
def _wd_is_link(p: Path) -> bool:
	try:
		r = p.is_symlink() or (hasattr(p, 'is_junction') and p.is_junction())
	except OSError:
		r = True
	return r
# 2026-12-31
# "Add unrestricted freestyle and emergency fast-path to hook runner templates":
# https://github.com/dmitry-ai/harness/issues/1479
# @used-by :func:`_wd_record_emergency_fast_path()`
def _wd_lock_fd(fd: int, lock: bool, tries: int=1) -> bool:
	r = False
	for _ in range(max(1, tries)):
		try:
			if 'nt' == os.name:
				import msvcrt
				os.lseek(fd, 0, os.SEEK_SET)
				msvcrt.locking(fd, msvcrt.LK_NBLCK if lock else msvcrt.LK_UNLCK, 1)
			else:
				import fcntl
				fcntl.flock(fd, (fcntl.LOCK_EX | fcntl.LOCK_NB) if lock else fcntl.LOCK_UN)
			r = True
			break
		except OSError:
			if lock:
				time.sleep(0.02)
	return r
# 2026-12-30
# "Extract runtime watchdog and launcher templates into native modules":
# https://github.com/dmitry-ai/harness/issues/1384
# @used-by :func:`_wd_walk_analytical()`
def _wd_ptr_active(eff: Path, safe: str, ptr: dict) -> bool:
	if any(('active' == (_wd_read_json(eff / f'{safe}-{s}.json') or {}).get('status') for s in ('freestyle', 'emergency'))):
		r = True
	else:
		tk, dig = (str(ptr.get('turn_key') or '').strip(), ptr.get('aspect_policy_digest'))
		st_p = eff / f'{tk}.json' if tk and (not any((c in tk for c in ('/', '\\', '..', '\x00')))) and isinstance(dig, dict) else None
		try:
			st = st_p.stat() if None is not st_p and st_p.is_file() and (not _wd_is_link(st_p)) else None
		except OSError:
			st = None
		r = None is not st and [st.st_mtime_ns, st.st_size] == ptr.get('state_sig') and [st.st_mtime_ns, st.st_size] == dig.get('policy_state_sig') and bool({str(p).strip().lower() for p in (dig.get('presets') or ()) if str(p).strip()} & {'analytical', 'emergency', 'freestyle'})
	return r
# 2026-12-30
# "Extract runtime watchdog and launcher templates into native modules":
# https://github.com/dmitry-ai/harness/issues/1384
# @used-by :func:`Df.Harness.lib.templates.watchdog_routing._is_primary_emergency_caller()`
# @used-by :func:`_wd_ptr_active()`
# @used-by :func:`_wd_record_emergency_fast_path()`
# @used-by :func:`_wd_resolve_unrestricted_at()`
# @used-by :func:`_wd_walk_analytical()`
# @used-by :func:`_wd_walk_unrestricted()`
# @used-by :func:`_wd_write_emergency_locked()`
def _wd_read_json(p: Path) -> dict | None:
	try:
		doc = json.loads(p.read_text(encoding='utf-8')) if p.is_file() and (not _wd_is_link(p)) else None
		r = doc if isinstance(doc, dict) else None
	except (OSError, ValueError):
		r = None
	return r
# 2026-12-31
# "Add unrestricted freestyle and emergency fast-path to hook runner templates":
# https://github.com/dmitry-ai/harness/issues/1479
# @used-by :func:`Df.Harness.lib.templates.hook_runner_template._try_unrestricted_fast_path()`
# @used-by :func:`Df.Harness.lib.templates.watchdog_routing._watchdog_unrestricted_mode()`
def _wd_record_emergency_fast_path(eff: Path, safe: str) -> None:
	# 2027-01-01
	# "Record PRETOOL-MUTATION-BYPASS on mutating Emergency calls in watchdog templates":
	# https://github.com/dmitry-ai/harness/issues/1643
	if isinstance(doc := _wd_read_json(eff / f'{safe}-emergency.json'), dict) and 'active' == doc.get('status') and 'PRETOOL-MUTATION-BYPASS' not in [str(g).strip() for g in (doc.get('bypassed_gates') or ())]:
		try:
			with os.fdopen(os.open(str(eff / f'{safe}-emergency.lock'), os.O_RDWR | os.O_CREAT | getattr(os, 'O_BINARY', 0), 0o600), 'r+b') as lfh:
				if _wd_lock_fd(lfh.fileno(), True, 50):
					try:
						_wd_write_emergency_locked(eff, safe)
					finally:
						_wd_lock_fd(lfh.fileno(), False)
		except OSError:
			pass
# 2026-12-31
# "Add unrestricted freestyle and emergency fast-path to hook runner templates":
# https://github.com/dmitry-ai/harness/issues/1479
# @used-by :func:`_wd_walk_unrestricted()`
def _wd_resolve_unrestricted_at(cur: Path, ptr: dict | None, safe: str) -> tuple[str | None, Path | None, str]:
	eff = (_wd_decode_path(str(ptr.get('turns_dir') or '')) if isinstance(ptr, dict) else None) or cur
	return (m, eff, safe) if eff.is_dir() and (not _wd_is_link(eff)) and None is not (m := next((k for k in ('emergency', 'freestyle') if 'active' == (_wd_read_json(eff / f'{safe}-{k}.json') or {}).get('status')), None)) else (None, None, '')
# 2026-12-30
# "Extract runtime watchdog and launcher templates into native modules":
# https://github.com/dmitry-ai/harness/issues/1384
# @used-by :func:`_is_analytical_write_safe()`
def _wd_resolve_write_path(raw_p: str, data: dict) -> Path | None:
	p = Path(raw_p) if raw_p and None is not _wt_path_parts(raw_p) else None
	if None is not p and (not p.is_absolute()):
		cwd_p = _wd_decode_path(str(data.get('cwd') or ''))
		p = cwd_p / p if None is not cwd_p else None
	return p
# 2026-12-30
# "Extract runtime watchdog and launcher templates into native modules":
# https://github.com/dmitry-ai/harness/issues/1384
# @used-by :func:`_wd_walk_analytical()`
def _wd_turns_owners(td: Path) -> list[Path]:
	return [td.parents[2], *([td.parents[3]] if 4 <= len(td.parents) and '_' == td.parents[2].name else [])] if 3 <= len(td.parents) else []
# 2026-12-30
# "Extract runtime watchdog and launcher templates into native modules":
# https://github.com/dmitry-ai/harness/issues/1384
# @used-by :func:`Df.Harness.lib.templates.watchdog_routing._is_primary_emergency_caller()`
# @used-by :func:`_wd_walk_analytical()`
# @used-by :func:`_wd_walk_unrestricted()`
def _wd_turns_under(root: Path, walk: bool) -> Path | None:
	return next((c.resolve() for a in ((root, *root.parents[:6]) if walk else (root,)) for rel in ('ꘖ/data/turns', '_/ꘖ/data/turns') if (c := a / rel).is_dir() and (not _wd_is_link(c))), None)
# 2026-12-30
# "Extract runtime watchdog and launcher templates into native modules":
# https://github.com/dmitry-ai/harness/issues/1384
# @used-by :func:`_is_analytical_turn_active()`
def _wd_walk_analytical(root: Path, safe: str) -> tuple[bool | None, list[Path]]:
	cur, visited, roots, r = (_wd_turns_under(root, True), set(), [], None)
	for _ in range(4):
		if None is cur or cur.as_posix().lower() in visited or None is (ptr := _wd_read_json(cur / f'{safe}-active-context.json')):
			break
		visited.add(cur.as_posix().lower())
		roots.extend(_wd_turns_owners(cur))
		roles = {str(ptr.get(k) or '').strip().lower() for k in ('agent', 'role')}
		if roles & _WATCHDOG_NON_PRIMARY_ROLES:
			r, roots = (False, [])
			break
		if None is not (h_p := _wd_decode_path(str(ptr.get('handoff_target_root') or ''))) and None is not (nxt := _wd_turns_under(h_p, False)) and nxt != cur:
			cur = nxt
			continue
		eff = _wd_decode_path(str(ptr.get('turns_dir') or '')) or cur
		if eff.is_dir() and (not _wd_is_link(eff)) and (bool(roles & _WATCHDOG_INTRINSIC_ROLES) or _wd_ptr_active(eff, safe, ptr)):
			roots, r = ([*roots, *_wd_turns_owners(eff)], True)
		break
	return (r, roots)
# 2026-12-31
# "Add unrestricted freestyle and emergency fast-path to hook runner templates":
# https://github.com/dmitry-ai/harness/issues/1479
# @used-by :func:`_is_unrestricted_turn_active()`
def _wd_walk_unrestricted(root: Path, safe: str) -> tuple[str | None, Path | None, str]:
	cur, visited, r = (_wd_turns_under(root, True), set(), (None, None, ''))
	for _ in range(4):
		if None is cur or cur.as_posix().lower() in visited:
			break
		visited.add(cur.as_posix().lower())
		if isinstance(ptr := _wd_read_json(cur / f'{safe}-active-context.json'), dict) and (ptr.get('parent_cid') or ({str(ptr.get(k) or '').strip().lower() for k in ('agent', 'agent_name', 'role')} & _WATCHDOG_UNRESTRICTED_BLOCKED_ROLES)):
			break
		if isinstance(ptr, dict) and None is not (h_p := _wd_decode_path(str(ptr.get('handoff_target_root') or ''))) and None is not (nxt := _wd_turns_under(h_p, False)) and nxt != cur:
			cur = nxt
		else:
			r = _wd_resolve_unrestricted_at(cur, ptr, safe)
			break
	return r
# 2026-12-31
# "Add unrestricted freestyle and emergency fast-path to hook runner templates":
# https://github.com/dmitry-ai/harness/issues/1479
# @used-by :func:`_wd_record_emergency_fast_path()`
# @used-by tests/161–180/179.py::T179::t17
def _wd_write_emergency_locked(eff: Path, safe: str) -> None:
	doc = _wd_read_json(p := eff / f'{safe}-emergency.json')
	# 2027-01-01
	# "Record PRETOOL-MUTATION-BYPASS on mutating Emergency calls in watchdog templates":
	# https://github.com/dmitry-ai/harness/issues/1643
	if isinstance(doc, dict) and 'active' == doc.get('status') and 1 == doc.get('schema_version', 1) and safe == str(doc.get('conversation_id') or safe).strip().lower() and 'PRETOOL-MUTATION-BYPASS' not in (gates := [str(g).strip() for g in (doc.get('bypassed_gates') or ()) if str(g).strip()]):
		doc.update({'bypassed_gates': [*gates, 'PRETOOL-MUTATION-BYPASS'], 'updated_at': time.strftime('%Y-%m-%dT%H:%M:%S+00:00', time.gmtime())})
		tmp = eff / f'.{safe}-emergency.{os.getpid()}.{os.urandom(4).hex()}.tmp'
		try:
			with os.fdopen(os.open(str(tmp), os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, 'O_BINARY', 0), 0o600), 'wb') as fh:
				fh.write((json.dumps(doc, ensure_ascii=False, indent='\t', sort_keys=True) + '\n').encode('utf-8'))
				fh.flush()
				os.fsync(fh.fileno())
			os.replace(tmp, p)
		finally:
			tmp.unlink(missing_ok=True)
# 2026-12-30
# "Extract runtime watchdog and launcher templates into native modules":
# https://github.com/dmitry-ai/harness/issues/1384
# @used-by :func:`Df.Harness.lib.templates.watchdog_routing._is_primary_emergency_caller()`
# @used-by :func:`_is_analytical_turn_active()`
# @used-by :func:`_is_analytical_write_safe()`
# @used-by :func:`_is_unrestricted_turn_active()`
def _wd_ws_roots(data: dict) -> list[Path]:
	return list(dict.fromkeys((p for r in [str(data.get('cwd') or ''), *(x for x in (data.get('workspacePaths') or data.get('workspace_paths') or ()) if isinstance(x, str))] if r.strip() and None is not (p := _wd_decode_path(r)))))
# 2026-12-30
# "Extract runtime watchdog and launcher templates into native modules":
# https://github.com/dmitry-ai/harness/issues/1384
# @used-by :func:`Df.Harness.lib.templates.watchdog_routing._is_recovery_write_path()`
# @used-by :func:`Df.Harness.lib.templates.watchdog_routing._is_scratch_file()`
# @used-by :func:`Df.Harness.lib.templates.watchdog_routing._is_self_repair_worktree_dir()`
# @used-by :func:`Df.Harness.lib.templates.watchdog_routing._is_self_repair_worktree_path()`
# @used-by :func:`_wd_resolve_write_path()`
def _wt_path_parts(raw_path: str) -> list[str] | None:
	r = None
	if isinstance(raw_path, str) and raw_path.strip() and '\x00' not in raw_path:
		norm = raw_path.strip().replace('\\', '/')
		if not norm.endswith('/'):
			parts = [p for p in norm.split('/') if p]
			if '..' not in parts and '.' not in parts:
				r = parts
	return r