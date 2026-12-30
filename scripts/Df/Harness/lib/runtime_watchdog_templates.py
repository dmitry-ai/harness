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
	# 2026-12-30
	# "Allow safe diagnostic timeout_analytical_allow recovery in hook watchdog for active analytical
	# turns":
	# https://github.com/dmitry-ai/harness/issues/1363
	"_WATCHDOG_ANA_RO_EXES = frozenset({'cat', 'cut', 'df', 'dirname', 'du', 'echo', 'file', 'free', 'get-childitem', 'get-content', 'get-item', 'grep', 'head', 'id', 'jq', 'ls', 'md5sum', 'ps', 'pwd', 'readlink', 'realpath', 'rg', 'select-string', 'sha256sum', 'stat', 'tail', 'test-path', 'tr', 'uname', 'uptime', 'wc', 'which', 'whoami', 'zcat', 'zgrep'})\n"
	"_WATCHDOG_ANA_GIT_RO = frozenset({'branch', 'cat-file', 'describe', 'diff', 'log', 'ls-files', 'ls-tree', 'rev-list', 'rev-parse', 'show', 'status', 'tag'})\n"
	"_WATCHDOG_ANA_HARNESS_RO = frozenset({'code-outline', 'control-plane-status', 'doctor', 'emergency-status', 'evidence-excerpt', 'evidence-query', 'freestyle-status', 'git-read', 'instances', 'land-status', 'lite-status', 'paths', 'rules-audit', 'runtime-status', 'status', 'worktree-status', 'xref-check'})\n"
	"_WATCHDOG_CDP_HINTS = ('127.0.0.1', 'localhost', '[::1]', '/json/', '/devtools/', 'devtoolsactiveport', 'chrome-remote-interface', 'chrome-devtools-mcp', 'local state', 'cookies', 'login data', 'web data', '.lnk', 'createshortcut', 'setarguments(')\n"
	"_WATCHDOG_INTRINSIC_ROLES = frozenset({'arch-strategist', 'freestyle-oracle', 'strategist'})\n"
	"_WATCHDOG_NON_PRIMARY_ROLES = frozenset({'arch', 'arch-auditor', 'child', 'upwork-aa'})\n"
	"_WATCHDOG_PROTECTED_TOKENS = ('ꘖ/data/turns', 'ꘖ\\\\data\\\\turns', '\\\\ua616/data/turns', '\\\\ua616\\\\data\\\\turns', 'ꙮ', '\\\\ua66e', 'record_step.py', 'freestyle-enable', 'freestyle-disable', 'emergency-enable', 'emergency-disable')\n"
	'def _wd_is_link(p: Path) -> bool:\n'
	'\ttry:\n'
	"\t\treturn p.is_symlink() or (hasattr(p, 'is_junction') and p.is_junction())\n"
	'\texcept OSError:\n'
	'\t\treturn True\n'
	'def _wd_read_json(p: Path) -> dict | None:\n'
	'\ttry:\n'
	"\t\tdoc = json.loads(p.read_text(encoding='utf-8')) if p.is_file() and (not _wd_is_link(p)) else None\n"
	'\t\treturn doc if isinstance(doc, dict) else None\n'
	'\texcept (OSError, ValueError):\n'
	'\t\treturn None\n'
	'def _wd_decode_path(raw: str) -> Path | None:\n'
	'\tfrom urllib.parse import unquote\n'
	'\ts = unquote(raw.strip()[7:]) if raw.strip().lower().startswith("file://") else raw.strip()\n'
	'\ts = s[1:] if 3 <= len(s) and "/" == s[0] and ":" == s[2] else s\n'
	'\ttry:\n'
	'\t\treturn Path(s).resolve() if s else None\n'
	'\texcept OSError:\n'
	'\t\treturn None\n'
	'def _wd_ws_roots(data: dict) -> list[Path]:\n'
	"\treturn list(dict.fromkeys((p for r in [str(data.get('cwd') or ''), *(x for x in (data.get('workspacePaths') or data.get('workspace_paths') or ()) if isinstance(x, str))] if r.strip() and None is not (p := _wd_decode_path(r)))))\n"
	'def _wd_turns_under(root: Path, walk: bool) -> Path | None:\n'
	"\treturn next((c.resolve() for a in ((root, *root.parents[:6]) if walk else (root,)) for rel in ('ꘖ/data/turns', '_/ꘖ/data/turns') if (c := a / rel).is_dir() and (not _wd_is_link(c))), None)\n"
	'def _wd_turns_owners(td: Path) -> list[Path]:\n'
	"\treturn [td.parents[2], *([td.parents[3]] if 4 <= len(td.parents) and '_' == td.parents[2].name else [])] if 3 <= len(td.parents) else []\n"
	'def _wd_ptr_active(eff: Path, safe: str, ptr: dict) -> bool:\n'
	"\tif any(('active' == (_wd_read_json(eff / f'{safe}-{s}.json') or {}).get('status') for s in ('freestyle', 'emergency'))):\n"
	'\t\treturn True\n'
	"\ttk, dig = (str(ptr.get('turn_key') or '').strip(), ptr.get('aspect_policy_digest'))\n"
	"\tst_p = eff / f'{tk}.json' if tk and (not any((c in tk for c in ('/', '\\\\', '..', '\\x00')))) and isinstance(dig, dict) else None\n"
	'\ttry:\n'
	'\t\tst = st_p.stat() if None is not st_p and st_p.is_file() and (not _wd_is_link(st_p)) else None\n'
	'\texcept OSError:\n'
	'\t\tst = None\n'
	"\treturn None is not st and [st.st_mtime_ns, st.st_size] == ptr.get('state_sig') and [st.st_mtime_ns, st.st_size] == dig.get('policy_state_sig') and bool({str(p).strip().lower() for p in (dig.get('presets') or ()) if str(p).strip()} & {'analytical', 'emergency', 'freestyle'})\n"
	'def _is_analytical_turn_active(data: dict | None) -> tuple[bool, list[Path]]:\n'
	"\tif (not isinstance(data, dict)) or str(data.get('role') or '').strip().lower() in _WATCHDOG_NON_PRIMARY_ROLES or str(data.get('agent') or '').strip().lower() in _WATCHDOG_NON_PRIMARY_ROLES:\n"
	'\t\treturn (False, [])\n'
	"\tpts = Path(str(data.get('transcriptPath') or data.get('transcript_path') or '').strip()).parts\n"
	"\tcid = str(data.get('conversationId') or data.get('conversation_id') or data.get('sessionId') or data.get('session_id') or data.get('trajectory_id') or '').strip() or next((pts[i + 1] for i, seg in enumerate(pts) if 'brain' == seg.lower() and i + 1 < len(pts) and 36 == len(pts[i + 1]) and 4 == pts[i + 1].count('-')), '')\n"
	"\tsafe, roots = (''.join((c if c.isalnum() or c in '_.-' else '_' for c in cid.strip().lower())), [])\n"
	'\tfor root in (_wd_ws_roots(data) if safe else ()):\n'
	'\t\tcur, visited = (_wd_turns_under(root, True), set())\n'
	'\t\tfor _ in range(4):\n'
	'\t\t\tif None is cur or cur.as_posix().lower() in visited or None is (ptr := _wd_read_json(cur / f"{safe}-active-context.json")):\n'
	'\t\t\t\tbreak\n'
	'\t\t\tvisited.add(cur.as_posix().lower())\n'
	'\t\t\troots.extend(_wd_turns_owners(cur))\n'
	"\t\t\trole, ag = (str(ptr.get('role') or '').strip().lower(), str(ptr.get('agent') or '').strip().lower())\n"
	'\t\t\tif role in _WATCHDOG_NON_PRIMARY_ROLES or ag in _WATCHDOG_NON_PRIMARY_ROLES:\n'
	'\t\t\t\treturn (False, [])\n'
	"\t\t\tnxt = _wd_turns_under(h_p, False) if None is not (h_p := _wd_decode_path(str(ptr.get('handoff_target_root') or ''))) else None\n"
	'\t\t\tif None is not nxt and nxt != cur:\n'
	'\t\t\t\tcur = nxt\n'
	'\t\t\t\tcontinue\n'
	"\t\t\teff = _wd_decode_path(str(ptr.get('turns_dir') or '')) or cur\n"
	'\t\t\tif eff.is_dir() and (not _wd_is_link(eff)) and (role in _WATCHDOG_INTRINSIC_ROLES or ag in _WATCHDOG_INTRINSIC_ROLES or _wd_ptr_active(eff, safe, ptr)):\n'
	'\t\t\t\treturn (True, [*roots, *_wd_turns_owners(eff)])\n'
	'\t\t\tbreak\n'
	'\treturn (False, [])\n'
	'def _is_analytical_write_safe(targs: dict, raw_p: str, data: dict, extra_roots: list[Path]) -> bool:\n'
	'\tp = Path(raw_p) if raw_p and None is not _wt_path_parts(raw_p) else None\n'
	'\tp = p if None is not p and p.is_absolute() else (cwd_p / p if None is not p and None is not (cwd_p := _wd_decode_path(str(data.get("cwd") or ""))) else None)\n'
	'\tif None is p or _wd_is_link(p) or any((h in f"{raw_p} {json.dumps(targs, ensure_ascii=False, default=str)}".lower() for h in _WATCHDOG_CDP_HINTS)):\n'
	'\t\treturn False\n'
	'\ttry:\n'
	'\t\tres, ws = (p.resolve(), list(dict.fromkeys(_wd_ws_roots(data) + extra_roots)))\n'
	"\t\tt_roots = [Path(os.environ[k]).resolve() for k in ('TEMP', 'TMP', 'TMPDIR') if os.environ.get(k)] + ([] if 'nt' == os.name else [Path('/tmp').resolve()])\n"
	"\t\treturn any((res != (sc := (wr / rel).resolve()) and res.is_relative_to(sc) and (not any((_wd_is_link(a) for a in p.parents[:len(res.relative_to(sc).parts)] if a.exists()))) for wr in ws for rel in ('ꘖ/data/scratch', '_/ꘖ/data/scratch'))) or (bool(ws) and 'ꘖ' not in res.parts and any((res.is_relative_to(tr) for tr in t_roots)) and (not any((res.is_relative_to(wr) for wr in ws))))\n"
	'\texcept OSError:\n'
	'\t\treturn False\n'
	'def _is_safe_ana_git(args: list[str]) -> bool:\n'
	"\tbad, i = (('--config-env', '--exec-path', '--output', '--upload-pack', '-c'), 0)\n"
	'\twhile i < len(args) and args[i].startswith("-"):\n'
	"\t\tif any((args[i] == b or args[i].startswith(b + '=') or ('-c' == b and args[i].startswith('-c')) for b in bad)):\n"
	'\t\t\treturn False\n'
	"\t\ti += 2 if args[i] in ('-C', '--git-dir', '--work-tree') else 1\n"
	"\tsub, rest = (args[i].lower() if i < len(args) else '', args[i + 1:])\n"
	"\treturn sub in _WATCHDOG_ANA_GIT_RO and (not any(('--output' == a or a.startswith('--output=') for a in rest))) and (all((a in ('-a', '-l', '-r', '-v', '-vv', '--all', '--list', '--remotes', '--show-current', '--verbose') for a in rest)) if 'branch' == sub else (all((a in ('-l', '-n', '--list') or a.startswith('--sort=') for a in rest)) if 'tag' == sub else True))\n"
	'def _is_analytical_safe_cmd(cmd: str) -> bool:\n'
	'\tlow = str(cmd or "").lower()\n'
	'\ttoks = [] if (not low.strip()) or any((h in low for h in _WATCHDOG_CDP_HINTS)) or any((t in low for t in _WATCHDOG_PROTECTED_TOKENS)) else _split_safe_cmd(cmd)\n'
	"\texe = toks[0].replace('\\\\', '/').rsplit('/', 1)[-1].lower() if toks else ''\n"
	"\tstem = exe[:-4] if exe.endswith('.exe') else exe\n"
	'\tif stem in _WATCHDOG_ANA_RO_EXES:\n'
	"\t\treturn not ('rg' == stem and any((a.startswith('--pre') for a in toks[1:])))\n"
	"\tif stem in ('find', 'git'):\n"
	"\t\treturn _is_safe_ana_git(toks[1:]) if 'git' == stem else (not any((a.lower() in ('-delete', '-exec', '-execdir', '-fls', '-fprint', '-fprint0', '-fprintf', '-ok', '-okdir') for a in toks[1:])))\n"
	'\ti = _skip_py_flags(toks) if exe in _WATCHDOG_PY_EXES else len(toks)\n'
	'\tif i + 1 < len(toks) and toks[i + 1] in _WATCHDOG_ANA_HARNESS_RO:\n'
	'\t\tsp, fb, st = (Path(toks[i]), globals().get("FALLBACK_PRIMARY"), globals().get("RUNTIME_STORE"))\n'
	'\t\tres = _wd_decode_path(toks[i]) if sp.is_absolute() and (not _wd_is_link(sp)) and (not any((_wd_is_link(a) for a in sp.parents[:4] if a.exists()))) else None\n'
	"\t\treturn None is not res and 'harness.py' == res.name.lower() and ((bool(fb) and res == _wd_decode_path(f'{fb}/scripts/harness.py')) or (bool(st) and None is not (rel_d := _wd_decode_path(f'{st}/releases')) and res.is_relative_to(rel_d) and 'scripts' == res.parent.name.lower()))\n"
	'\treturn False\n'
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
	# 2026-12-30
	# "Allow safe diagnostic timeout_analytical_allow recovery in hook watchdog for active analytical
	# turns":
	# https://github.com/dmitry-ai/harness/issues/1363
	'\ttry:\n'
	'\t\tana_ok, ana_roots = _is_analytical_turn_active(data)\n'
	'\t\tif ana_ok and ((tname in (\'write_file\', \'edit_file\') and _is_analytical_write_safe(targs, raw_p, data, ana_roots)) or (\'run_command\' == tname and _is_analytical_safe_cmd(raw_c))):\n'
	"\t\t\treturn (json.dumps({'decision': 'allow'}), 0, 'timeout_analytical_allow')\n"
	'\texcept Exception:\n'
	'\t\tpass\n'
	"\treturn (json.dumps({'decision': 'deny', 'reason': _WATCHDOG_DENY_REASON}), 0, 'timeout_deny')\n"
)
