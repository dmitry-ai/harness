# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# "Replace wall-clock canary thresholds with deterministic CanaryStructuralBudget":
# https://github.com/dmitry-ai/harness/issues/838
from __future__ import annotations
class CanaryProbeScripts:
	AUDIT_HELPERS = (
		'import faulthandler, os, threading\n'
		'def _norm_audit_path(raw):\n'
		"\tif isinstance(raw, bytes):\n\t\traw = raw.decode('utf-8', 'replace')\n"
		'\tif isinstance(raw, (str, os.PathLike)):\n'
		'\t\ttry:\n\t\t\treturn os.path.normcase(os.path.abspath(os.fspath(raw)))\n'
		'\t\texcept OSError:\n\t\t\treturn ""\n'
		'\treturn ""\n'
		'def _is_idx_file(np):\n'
		"\tbn = os.path.basename(np)\n\treturn 'trace-index' in bn and not bn.endswith('.lock')\n"
		'def _install_canary_audit(tx_path):\n'
		'\ttx_norm = _norm_audit_path(tx_path)\n'
		"\tst = {'active': False, 'appended': set(), 'overwritten': set(), 'replace_bytes': 0, 'replaced': set(), 'subprocesses': 0, 'tx_opens': 0}\n"
		'\tdef _hook(event, args):\n'
		"\t\tif not st['active']:\n\t\t\treturn\n"
		"\t\tif 'subprocess.Popen' == event:\n\t\t\tst['subprocesses'] += 1\n"
		"\t\telif 'open' == event and 3 <= len(args):\n"
		'\t\t\tnp = _norm_audit_path(args[0])\n'
		"\t\t\tif np == tx_norm:\n\t\t\t\tst['tx_opens'] += 1\n"
		'\t\t\telif _is_idx_file(np):\n'
		"\t\t\t\tm = str(args[1] or '')\n\t\t\t\tfl = args[2] if isinstance(args[2], int) else 0\n"
		"\t\t\t\tif 'w' in m or 'x' in m or (fl & getattr(os, 'O_TRUNC', 0)):\n\t\t\t\t\tst['overwritten'].add(np)\n"
		"\t\t\t\telif 'a' in m or '+' in m or (fl & (getattr(os, 'O_WRONLY', 1) | getattr(os, 'O_RDWR', 2))):\n\t\t\t\t\tst['appended'].add(np)\n"
		"\t\telif event in ('os.replace', 'os.rename') and 2 <= len(args):\n"
		'\t\t\tsrc, dst = (_norm_audit_path(args[0]), _norm_audit_path(args[1]))\n'
		'\t\t\tif _is_idx_file(dst) or _is_idx_file(src):\n'
		'\t\t\t\ttry:\n\t\t\t\t\tst[\'replace_bytes\'] += os.path.getsize(src)\n'
		'\t\t\t\texcept OSError:\n\t\t\t\t\tpass\n'
		"\t\t\t\tst['replaced'].update((src, dst))\n"
		'\tsys.addaudithook(_hook)\n'
		'\treturn st\n'
		'def _snap_idx_sizes(idx_dirs):\n'
		'\tsz = {}\n'
		'\tfor d in idx_dirs:\n'
		'\t\tif os.path.isdir(d):\n'
		'\t\t\tfor fn in os.listdir(d):\n'
		"\t\t\t\tif 'trace-index' in fn and not fn.endswith('.lock'):\n"
		'\t\t\t\t\tp = os.path.normcase(os.path.abspath(os.path.join(d, fn)))\n'
		'\t\t\t\t\ttry:\n\t\t\t\t\t\tsz[p] = os.path.getsize(p)\n'
		'\t\t\t\t\texcept OSError:\n\t\t\t\t\t\tpass\n'
		'\treturn sz\n'
		'def _measure_step(st, idx_dirs, fn, clear_fn, comp_ctr):\n'
		'\tif callable(clear_fn):\n\t\tclear_fn()\n'
		'\tpre = _snap_idx_sizes(idx_dirs)\n'
		"\tst.update({'appended': set(), 'overwritten': set(), 'replace_bytes': 0, 'replaced': set(), 'subprocesses': 0, 'tx_opens': 0})\n"
		'\tcomp_ctr[0] = 0\n'
		"\tst['active'] = True\n"
		'\ttry:\n\t\tfn()\n'
		"\tfinally:\n\t\tst['active'] = False\n"
		"\twritten = st['replace_bytes']\n"
		"\tfor np in st['overwritten']:\n"
		"\t\tif np not in st['replaced'] and os.path.isfile(np):\n"
		'\t\t\ttry:\n\t\t\t\twritten += os.path.getsize(np)\n'
		'\t\t\texcept OSError:\n\t\t\t\tpass\n'
		"\tfor np in st['appended']:\n"
		"\t\tif np not in st['overwritten'] and np not in st['replaced'] and os.path.isfile(np):\n"
		'\t\t\ttry:\n\t\t\t\twritten += max(0, os.path.getsize(np) - pre.get(np, 0))\n'
		'\t\t\texcept OSError:\n\t\t\t\tpass\n'
		"\treturn {'compactor_rescans': comp_ctr[0], 'index_bytes_written': written, 'subprocesses': st['subprocesses'], 'tx_opens': st['tx_opens']}\n"
		'def _start_hang_guard(hang_s, label):\n'
		'\tdef _on_hang():\n'
		'\t\tfaulthandler.dump_traceback(sys.stderr)\n'
		"\t\tsys.stderr.write(f'\\n{label} exceeded in-probe hang watchdog ({hang_s:g}s)\\n')\n"
		'\t\tsys.stderr.flush()\n\t\tos._exit(1)\n'
		'\ttm = threading.Timer(hang_s, _on_hang)\n\ttm.daemon = True\n\ttm.start()\n\treturn tm\n'
		'def _wire_trace_hooks():\n'
		'\tclear_fn, comp_ctr = (None, [0])\n'
		'\ttry:\n'
		'\t\tfrom Df.Harness.lib.hook_trace_cache import dfh_clear_in_process_trace_cache\n'
		'\t\tclear_fn = dfh_clear_in_process_trace_cache\n'
		'\texcept Exception:\n\t\tclear_fn = None\n'
		'\ttry:\n'
		'\t\tfrom Df.Harness.Hook.TracePayloadCompactor import TracePayloadCompactor\n'
		'\t\torig_compact = TracePayloadCompactor.compact_tool_calls.__func__\n'
		'\t\t@classmethod\n'
		'\t\tdef _spy_compact(cls, *a, **kw):\n\t\t\tcomp_ctr[0] += 1\n\t\t\treturn orig_compact(cls, *a, **kw)\n'
		'\t\tTracePayloadCompactor.compact_tool_calls = _spy_compact\n'
		'\texcept Exception:\n\t\tpass\n'
		'\treturn (clear_fn, comp_ctr)\n'
	)
	CANARY_PROBE = (
		'import importlib.util, json, pathlib, subprocess, sys, tempfile, time\n'
		+ AUDIT_HELPERS +
		'staging = pathlib.Path(sys.argv[1]).resolve()\n'
		'budget = json.loads(sys.argv[2])\n'
		'n_files = int(sys.argv[3])\n'
		"git_bin = sys.argv[4] if 4 < len(sys.argv) and sys.argv[4] else 'git'\n"
		"sdir = staging / 'scripts'\n"
		"ep = sdir / 'check_rules_and_server_gate.py'\n"
		'if not ep.is_file():\n'
		'\traise SystemExit(0)\n'
		'sys.path.insert(0, str(sdir))\n'
		"spec = importlib.util.spec_from_file_location('_canary_rg', ep)\n"
		'mod = importlib.util.module_from_spec(spec)\n'
		'spec.loader.exec_module(mod)\n'
		"eval_fn = getattr(mod, '_evaluate_payload', None)\n"
		'if not callable(eval_fn):\n'
		'\traise SystemExit(0)\n'
		"nw = getattr(subprocess, 'CREATE_NO_WINDOW', 0)\n"
		'def _g(repo, *a):\n'
		"\tsubprocess.run([git_bin, '--no-optional-locks', '-C', str(repo), *a], stdin=subprocess.DEVNULL, capture_output=True, check=True, timeout=30, creationflags=nw)\n"
		'with tempfile.TemporaryDirectory() as td:\n'
		'\tbase = pathlib.Path(td).resolve()\n'
		"\trepo = base / 'canary_repo'\n"
		'\trepo.mkdir(parents=True)\n'
		"\ttdir = repo / '\\ua616/data/turns'\n"
		'\ttdir.mkdir(parents=True, exist_ok=True)\n'
		"\t_g(repo, 'init', '-b', 'main')\n"
		"\tcfg = repo / '.git/config'\n"
		"\tcfg.write_text(cfg.read_text(encoding='utf-8') + '[user]\\n\\temail = c@example.com\\n\\tname = Canary\\n', encoding='utf-8')\n"
		# 2026-12-25 "Enforce Journal-mirrored numbered test layout across runners and verifiers": https://github.com/dmitry-ai/harness/issues/942
		"\ttest_f = repo / 'tests/1\\u201320/1.py'\n"
		'\ttest_f.parent.mkdir(parents=True, exist_ok=True)\n'
		"\ttest_f.write_text('# 2026-12-25 \"Canary\": https://github.com/example/canary/issues/1\\nimport unittest\\nclass T1(unittest.TestCase):\\n\\t# 2026-12-25 \"Canary\": https://github.com/example/canary/issues/1\\n\\tdef t1(self):\\n\\t\\tself.assertEqual(1, 1)\\n', encoding='utf-8')\n"
		"\trows = [{'step_index': 0, 'type': 'USER_INPUT', 'content': 'Canary multi-commit turn'}]\n"
		'\tstep = 1\n'
		'\tbatch = max(1, (n_files + 2) // 3)\n'
		'\tfor c_idx in range(3):\n'
		'\t\tstart_i = c_idx * batch\n'
		'\t\tend_i = min(n_files, start_i + batch)\n'
		'\t\tif start_i >= end_i:\n'
		'\t\t\tbreak\n'
		"\t\trows.append({'step_index': step, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'write_file', 'args': {'Path': json.dumps(str(test_f))}}]})\n"
		"\t\trows.append({'step_index': step + 1, 'type': 'GENERIC', 'content': 'Updated file.'})\n"
		"\t\trows.append({'step_index': step + 2, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'run_command', 'args': {'CommandLine': json.dumps(f'python -m unittest \"{test_f}\"')}}]})\n"
		"\t\trows.append({'step_index': step + 3, 'type': 'GENERIC', 'content': 'Command exited with code 1.\\nFAIL\\n'})\n"
		'\t\tstep += 4\n'
		'\t\tfor i in range(start_i, end_i):\n'
		"\t\t\tfp = repo / f'src/m_{i:02d}.py'\n"
		'\t\t\tfp.parent.mkdir(parents=True, exist_ok=True)\n'
		"\t\t\tfp.write_text(f'VAL = {i}\\n', encoding='utf-8')\n"
		"\t\t\trows.append({'step_index': step, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'write_file', 'args': {'Path': json.dumps(str(fp))}}]})\n"
		"\t\t\trows.append({'step_index': step + 1, 'type': 'GENERIC', 'content': 'Created file.'})\n"
		'\t\t\tstep += 2\n'
		"\t\t_g(repo, 'add', '.')\n"
		"\t\t_g(repo, 'commit', '--no-verify', '-m', f'c{c_idx}')\n"
		"\t\trows.append({'step_index': step, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'run_command', 'args': {'CommandLine': json.dumps(f'git -C \"{repo}\" commit -m c{c_idx}')}}]})\n"
		"\t\trows.append({'step_index': step + 1, 'type': 'GENERIC', 'content': 'Command exited with code 0.\\n[main 1111111] ok\\n'})\n"
		'\t\tstep += 2\n'
		"\trows.append({'step_index': step, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'write_file', 'args': {'Path': json.dumps(str(test_f))}}]})\n"
		"\trows.append({'step_index': step + 1, 'type': 'GENERIC', 'content': 'Updated file.'})\n"
		"\trows.append({'step_index': step + 2, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'run_command', 'args': {'CommandLine': json.dumps(f'python -m unittest \"{test_f}\"')}}]})\n"
		"\trows.append({'step_index': step + 3, 'type': 'GENERIC', 'content': 'Command exited with code 1.\\nFAIL\\n'})\n"
		'\tstep += 4\n'
		"\ttx = base / 'transcript_full.jsonl'\n"
		"\ttx.write_text(''.join((json.dumps(r) + '\\n' for r in rows)), encoding='utf-8')\n"
		'\tidx_dirs = (base, tdir)\n'
		'\tclear_fn, comp_ctr = _wire_trace_hooks()\n'
		'\taudit_st = _install_canary_audit(tx)\n'
		'\tscratch_payloads = (\n'
		"\t\t{'cwd': str(repo), 'transcriptPath': str(tx), 'toolCall': {'name': 'write_file', 'args': {'Path': str(repo / '\\ua616/data/scratch/answer-canary.md'), 'Content': 'Answer.  \\n'}}},\n"
		"\t\t{'cwd': str(repo), 'transcriptPath': str(tx), 'toolCall': {'name': 'run_command', 'args': {'CommandLine': 'python scripts/harness.py answer-prepare . --response-file x.md'}}},\n"
		'\t)\n'
		'\tcode_payloads = (\n'
		# 2026-12-25 "Enforce Journal-mirrored numbered test layout across runners and verifiers": https://github.com/dmitry-ai/harness/issues/942
		# 2026-12-26 "Enforce static AST test hygiene and zero-sleep budget": https://github.com/dmitry-ai/harness/issues/967
		"\t\t{'cwd': str(repo), 'transcriptPath': str(tx), 'toolCall': {'name': 'write_file', 'args': {'Path': str(repo / 'tests/1\\u201320/2.py'), 'Content': '# 2026-12-25 Dmitrii Fediuk https://github.com/dmitrii-fediuk\\nimport unittest\\n# 2026-12-25 \"Canary\": https://github.com/example/canary/issues/1\\nclass T2(unittest.TestCase):\\n\\t# 2026-12-25 \"Canary\": https://github.com/example/canary/issues/1\\n\\tdef t1(self):\\n\\t\\tself.assertEqual(1, len(str(1)))\\n'}}},\n"
		"\t\t{'cwd': str(repo), 'transcriptPath': str(tx), 'toolCall': {'name': 'write_file', 'args': {'Path': str(repo / 'src/m_next.py'), 'Content': 'X = 1\\n'}}},\n"
		'\t)\n'
		'\tmetrics = {\'cold_code_opens\': 0, \'compactor_rescans\': 0, \'index_bytes_written\': 0, \'scratch_opens\': 0, \'subprocesses\': 0}\n'
		"\thang_tm = _start_hang_guard(budget['hang_timeout_seconds'], 'PreToolUse canary')\n"
		'\tt0 = time.perf_counter()\n'
		'\ttry:\n'
		'\t\tfor pay in scratch_payloads:\n'
		'\t\t\tm = _measure_step(audit_st, idx_dirs, lambda p=pay: eval_fn(p), clear_fn, comp_ctr)\n'
		"\t\t\tmetrics['scratch_opens'] = max(metrics['scratch_opens'], m['tx_opens'])\n"
		"\t\t\tmetrics['index_bytes_written'] = max(metrics['index_bytes_written'], m['index_bytes_written'])\n"
		"\t\t\tmetrics['compactor_rescans'] = max(metrics['compactor_rescans'], m['compactor_rescans'])\n"
		"\t\t\tmetrics['subprocesses'] += m['subprocesses']\n"
		'\t\tm_init = _measure_step(audit_st, idx_dirs, lambda: eval_fn(code_payloads[0]), clear_fn, comp_ctr)\n'
		"\t\tmetrics['cold_code_opens'] = max(metrics['cold_code_opens'], m_init['tx_opens'])\n"
		"\t\tmetrics['subprocesses'] += m_init['subprocesses']\n"
		"\t\twith tx.open('a', encoding='utf-8') as fh:\n"
		"\t\t\tfh.write(json.dumps({'step_index': step, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'read_file', 'args': {'Path': json.dumps(str(test_f))}}]}) + '\\n')\n"
		"\t\t\tfh.write(json.dumps({'step_index': step + 1, 'type': 'GENERIC', 'content': 'Read ok.'}) + '\\n')\n"
		'\t\tm_next = _measure_step(audit_st, idx_dirs, lambda: eval_fn(code_payloads[1]), clear_fn, comp_ctr)\n'
		"\t\tmetrics['cold_code_opens'] = max(metrics['cold_code_opens'], m_next['tx_opens'])\n"
		"\t\tmetrics['index_bytes_written'] = max(metrics['index_bytes_written'], m_next['index_bytes_written'])\n"
		"\t\tmetrics['compactor_rescans'] = max(metrics['compactor_rescans'], m_next['compactor_rescans'])\n"
		"\t\tmetrics['subprocesses'] += m_next['subprocesses']\n"
		'\tfinally:\n'
		'\t\thang_tm.cancel()\n'
		'\telapsed = time.perf_counter() - t0\n'
		"\tprint(json.dumps({**metrics, 'elapsed': round(elapsed, 4)}))\n"
	)
	LARGE_CANARY_PROBE = (
		'import importlib.util, json, pathlib, statistics, subprocess, sys, tempfile, time\n'
		+ AUDIT_HELPERS +
		'staging = pathlib.Path(sys.argv[1]).resolve()\n'
		'budget = json.loads(sys.argv[2])\n'
		'runs = max(1, int(sys.argv[3]))\n'
		'target_b = int(sys.argv[4])\n'
		"git_bin = sys.argv[5] if 5 < len(sys.argv) and sys.argv[5] else 'git'\n"
		"sdir = staging / 'scripts'\n"
		"ep = sdir / 'check_rules_and_server_gate.py'\n"
		'if not ep.is_file():\n'
		'\traise SystemExit(0)\n'
		'sys.path.insert(0, str(sdir))\n'
		"spec = importlib.util.spec_from_file_location('_large_canary_rg', ep)\n"
		'mod = importlib.util.module_from_spec(spec)\n'
		'spec.loader.exec_module(mod)\n'
		"eval_fn = getattr(mod, '_evaluate_payload', None)\n"
		'if not callable(eval_fn):\n'
		'\traise SystemExit(0)\n'
		"nw = getattr(subprocess, 'CREATE_NO_WINDOW', 0)\n"
		'def _g(repo, *a):\n'
		"\tsubprocess.run([git_bin, '--no-optional-locks', '-C', str(repo), *a], stdin=subprocess.DEVNULL, capture_output=True, check=True, timeout=30, creationflags=nw)\n"
		'with tempfile.TemporaryDirectory() as td:\n'
		'\tbase = pathlib.Path(td).resolve()\n'
		"\trepo = base / 'canary_repo'\n"
		'\trepo.mkdir(parents=True)\n'
		"\ttdir = repo / '\\ua616/data/turns'\n"
		'\ttdir.mkdir(parents=True, exist_ok=True)\n'
		"\t_g(repo, 'init', '-b', 'main')\n"
		"\tcfg = repo / '.git/config'\n"
		'\tcfg.write_text(cfg.read_text(encoding=\'utf-8\') + \'[user]\\n\\temail = c@example.com\\n\\tname = Canary\\n[remote "origin"]\\n\\turl = https://github.com/example/canary.git\\n\', encoding=\'utf-8\')\n'
		"\tev = repo / '\\ua616/KB/Evidence/GitHub/example__canary/issue-1.json'\n"
		'\tev.parent.mkdir(parents=True, exist_ok=True)\n'
		"\tev.write_text(json.dumps({'number': 1, 'repo': 'example/canary', 'state': 'open', 'title': 'Canary', 'url': 'https://github.com/example/canary/issues/1'}), encoding='utf-8')\n"
		# 2026-12-25 "Enforce Journal-mirrored numbered test layout across runners and verifiers": https://github.com/dmitry-ai/harness/issues/942
		"\ttest_f = repo / 'tests/1\\u201320/1.py'\n"
		'\ttest_f.parent.mkdir(parents=True, exist_ok=True)\n'
		"\ttest_f.write_text('# 2026-12-25 \"Canary\": https://github.com/example/canary/issues/1\\nimport unittest\\nclass T1(unittest.TestCase):\\n\\t# 2026-12-25 \"Canary\": https://github.com/example/canary/issues/1\\n\\tdef t1(self):\\n\\t\\tself.assertEqual(1, 1)\\n', encoding='utf-8')\n"
		"\tprod_f = repo / 'src/m_00.py'\n"
		'\tprod_f.parent.mkdir(parents=True, exist_ok=True)\n'
		"\tbig_src = 'VAL = 0\\n' + ('# ballast ' + ('a' * 90) + '\\n') * 12\n"
		"\tprod_f.write_text(big_src, encoding='utf-8')\n"
		"\t_g(repo, 'add', 'tests/1\\u201320/1.py', 'src/m_00.py')\n"
		"\t_g(repo, 'commit', '--no-verify', '-m', 'init')\n"
		'\tlines = [\n'
		"\t\tjson.dumps({'step_index': 0, 'type': 'USER_INPUT', 'content': 'Large transcript canary for https://github.com/example/canary/issues/1'}) + '\\n',\n"
		"\t\tjson.dumps({'step_index': 1, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'run_command', 'args': {'CommandLine': json.dumps('python scripts/df_github_issue.py fetch --repo example/canary --issue 1')}}]}) + '\\n',\n"
		"\t\tjson.dumps({'step_index': 2, 'type': 'GENERIC', 'content': 'Command exited with code 0.\\n' + json.dumps({'ok': True, 'action': 'fetch', 'repo': 'example/canary', 'number': 1, 'state': 'open', 'html_url': 'https://github.com/example/canary/issues/1'}) + '\\n'}) + '\\n',\n"
		'\t]\n'
		"\tblob = ('tool output line ' + ('x' * 110) + '\\n') * 128\n"
		"\ttotal = sum((len(x.encode('utf-8')) for x in lines))\n"
		'\tstep = 3\n'
		'\twhile total < target_b:\n'
		'\t\tkind = step % 6\n'
		'\t\tif 3 == kind:\n'
		"\t\t\tp_ln = json.dumps({'step_index': step, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'write_file', 'args': {'Path': str(prod_f), 'Content': big_src}}]}) + '\\n'\n"
		'\t\telif 5 == kind:\n'
		"\t\t\tp_ln = json.dumps({'step_index': step, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'write_file', 'args': {'Path': str(repo / 'src/small.py'), 'Content': 'S = 1\\n'}}]}) + '\\n'\n"
		'\t\telse:\n'
		"\t\t\tp_ln = json.dumps({'step_index': step, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'run_command', 'args': {'CommandLine': json.dumps('git status --short')}}]}) + '\\n'\n"
		"\t\tg_ln = json.dumps({'step_index': step + 1, 'type': 'GENERIC', 'content': blob}) + '\\n'\n"
		'\t\tlines.extend((p_ln, g_ln))\n'
		"\t\ttotal += len(p_ln.encode('utf-8')) + len(g_ln.encode('utf-8'))\n"
		'\t\tstep += 2\n'
		'\tlines.extend((\n'
		"\t\tjson.dumps({'step_index': step, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'write_file', 'args': {'Path': json.dumps(str(test_f))}}]}) + '\\n',\n"
		"\t\tjson.dumps({'step_index': step + 1, 'type': 'GENERIC', 'content': 'Updated file.'}) + '\\n',\n"
		"\t\tjson.dumps({'step_index': step + 2, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'run_command', 'args': {'CommandLine': json.dumps(f'python -m unittest \"{test_f}\"')}}]}) + '\\n',\n"
		"\t\tjson.dumps({'step_index': step + 3, 'type': 'GENERIC', 'content': 'Command exited with code 1.\\nFAIL\\n'}) + '\\n',\n"
		'\t))\n'
		'\tstep += 4\n'
		"\ttx = base / 'transcript_full.jsonl'\n"
		"\ttx.write_text(''.join(lines), encoding='utf-8')\n"
		'\ttx_bytes = tx.stat().st_size\n'
		'\tidx_dirs = (base, tdir)\n'
		'\tclear_fn, comp_ctr = _wire_trace_hooks()\n'
		'\taudit_st = _install_canary_audit(tx)\n'
		"\tscratch_pay = {'cwd': str(repo), 'transcriptPath': str(tx), 'toolCall': {'name': 'write_file', 'args': {'Path': str(repo / '\\ua616/data/scratch/answer-canary.md'), 'Content': 'Answer.  \\n'}}}\n"
		"\ttable_pay = {'cwd': str(repo), 'transcriptPath': str(tx), 'toolCall': {'name': 'write_file', 'args': {'Path': str(repo / '\\ua616/data/scratch/answer-table.md'), 'Content': '# 1. Table\\n\\nSummary.  \\n\\n| A | B |\\n| --- | --- |\\n| 1 | 2 |\\n'}}}\n"
		"\tcode_pay = {'cwd': str(repo), 'transcriptPath': str(tx), 'toolCall': {'name': 'write_file', 'args': {'Path': str(repo / 'src/m_next.py'), 'Content': '# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk\\n# @used-by :mod:`m_next`\\ndef value() -> int:\\n\\treturn 1\\n'}}}\n"
		"\tmetrics = {'cold_code_opens': 0, 'compactor_rescans': 0, 'index_bytes_written': 0, 'scratch_opens': 0, 'subprocesses': 0, 'table_md_opens': 0}\n"
		"\thang_tm = _start_hang_guard(budget['hang_timeout_seconds'], 'Large-transcript PreToolUse canary')\n"
		'\tsamples = []\n'
		'\ttry:\n'
		'\t\teval_fn(code_pay)\n'
		'\t\tfor _ in range(runs):\n'
		"\t\t\twith tx.open('a', encoding='utf-8') as fh:\n"
		"\t\t\t\tfh.write(json.dumps({'step_index': step, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'read_file', 'args': {'Path': json.dumps(str(prod_f))}}]}) + '\\n')\n"
		"\t\t\t\tfh.write(json.dumps({'step_index': step + 1, 'type': 'GENERIC', 'content': 'Read ok.'}) + '\\n')\n"
		'\t\t\tstep += 2\n'
		'\t\t\tt0 = time.perf_counter()\n'
		'\t\t\tm_s = _measure_step(audit_st, idx_dirs, lambda: eval_fn(scratch_pay), clear_fn, comp_ctr)\n'
		'\t\t\tm_t = _measure_step(audit_st, idx_dirs, lambda: eval_fn(table_pay), clear_fn, comp_ctr)\n'
		'\t\t\tm_c = _measure_step(audit_st, idx_dirs, lambda: eval_fn(code_pay), clear_fn, comp_ctr)\n'
		'\t\t\tsamples.append(time.perf_counter() - t0)\n'
		"\t\t\tmetrics['scratch_opens'] = max(metrics['scratch_opens'], m_s['tx_opens'])\n"
		"\t\t\tmetrics['table_md_opens'] = max(metrics['table_md_opens'], m_t['tx_opens'])\n"
		"\t\t\tmetrics['cold_code_opens'] = max(metrics['cold_code_opens'], m_t['tx_opens'], m_c['tx_opens'])\n"
		"\t\t\tmetrics['index_bytes_written'] = max(metrics['index_bytes_written'], m_s['index_bytes_written'], m_t['index_bytes_written'], m_c['index_bytes_written'])\n"
		"\t\t\tmetrics['compactor_rescans'] = max(metrics['compactor_rescans'], m_s['compactor_rescans'], m_t['compactor_rescans'], m_c['compactor_rescans'])\n"
		"\t\t\tmetrics['subprocesses'] = max(metrics['subprocesses'], m_s['subprocesses'] + m_t['subprocesses'] + m_c['subprocesses'])\n"
		'\tfinally:\n'
		'\t\thang_tm.cancel()\n'
		'\tmedian_s = statistics.median(samples)\n'
		"\tprint(json.dumps({**metrics, 'median_seconds': round(median_s, 4), 'runs': runs, 'transcript_bytes': tx_bytes}))\n"
	)
