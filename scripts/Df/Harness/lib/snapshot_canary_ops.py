# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from contextlib import nullcontext
from datetime import datetime, timezone
from pathlib import Path
# 2026-12-08 "Remove runtime.py PATH shim side-effect and isolate CanaryProbe temp-repo git from shim": https://github.com/dmitry-ai/harness/issues/627
from Df.Core.Git.SystemGitResolver import SystemGitResolver
# 2026-12-06 "Add hook startup and manifest specifications to StagedGates and CanaryProbe": https://github.com/dmitry-ai/harness/issues/559
import json
import os
import subprocess
import sys
# 2026-11-26 "Move turn lifecycle subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/383
CANARY_COMMITTED_FILES = 20
CANARY_MAX_SECONDS = 2.0
CANARY_MAX_SUBPROCESSES = 5
DEFAULT_FALLBACK_SPIKE_THRESHOLD = 5
# 2026-12-06 "Add hook startup and manifest specifications to StagedGates and CanaryProbe": https://github.com/dmitry-ai/harness/issues/559
HOOK_SPEC_CANARY_PROBE = '\n'.join((
	'import hashlib, importlib, json, pathlib, sqlite3, subprocess, sys, tempfile',
	'staging = pathlib.Path(sys.argv[1]).resolve()',
	"sdir = staging / 'scripts'",
	"cid = '11111111-2222-4333-8444-555555555555'",
	"nw = getattr(subprocess, 'CREATE_NO_WINDOW', 0)",
	# 2026-12-08 "Add hermetic NestedWorkspaceCanarySpecification to snapshot promotion canary": https://github.com/dmitry-ai/harness/issues/599
	"out = {'canonical_hooks': None, 'errors': [], 'hook_modules': {}, 'nested_workspace_canary': None, 'probe_cid': cid, 'probe_turn_key': None, 'rules_server_gate_source': None, 'turn_begin_message': None}",
	'if not sdir.is_dir():',
	'\tprint(json.dumps(out))',
	'\traise SystemExit(0)',
	'sys.path.insert(0, str(sdir))',
	'def _parse_imp(stderr_s):',
	'\tmods = []',
	'\tfor ln in (stderr_s or "").splitlines():',
	'\t\tif ln.startswith("import time:") and "|" in ln:',
	'\t\t\tpts = ln.split("|")',
	'\t\t\tif 3 <= len(pts):',
	'\t\t\t\tm = pts[2].strip()',
	'\t\t\t\tif m and "imported package" != m and m not in mods:',
	'\t\t\t\t\tmods.append(m)',
	'\treturn mods',
	'with tempfile.TemporaryDirectory() as td:',
	'\tbase = pathlib.Path(td).resolve()',
	"\tproj = base / 'canary_proj'",
	"\ttdir = proj / '\\ua616/data/turns'",
	'\ttdir.mkdir(parents=True)',
	"\tbackend = base / 'ag_backend'",
	"\t(backend / 'conversations').mkdir(parents=True)",
	"\tlog = backend / 'brain' / cid / '.system_generated/logs/transcript_full.jsonl'",
	'\tlog.parent.mkdir(parents=True)',
	"\tlog.write_text(json.dumps({'step_index': 0, 'type': 'USER_INPUT', 'content': 'canary'}) + '\\n', encoding='utf-8')",
	"\tc1 = sqlite3.connect(backend / 'conversation_summaries.db')",
	"\tc1.execute('CREATE TABLE conversation_summaries(conversation_id TEXT, parent_conversation_id TEXT)')",
	"\tc1.execute('INSERT INTO conversation_summaries VALUES(?, ?)', (cid, ''))",
	'\tc1.commit()',
	'\tc1.close()',
	"\tc2 = sqlite3.connect(backend / 'conversations' / f'{cid}.db')",
	"\tc2.execute('CREATE TABLE steps(idx INTEGER, step_type INTEGER, status INTEGER)')",
	"\tc2.execute('INSERT INTO steps VALUES(0, 14, 3)')",
	'\tc2.commit()',
	'\tc2.close()',
	"\tident = ['antigravity', str(backend.resolve()), cid, f'ag-{cid}-0']",
	"\tkey = hashlib.sha256((json.dumps(ident, ensure_ascii=False, indent=2) + '\\n').encode('utf-8')).hexdigest()[:40]",
	"\t(tdir / f'{key}.json').write_text(json.dumps({'key': key, 'conversation_id': cid, 'native_turn_id': f'ag-{cid}-0', 'native_start_step': 0, 'status': 'open'}), encoding='utf-8')",
	"\tout['probe_turn_key'] = key",
	'\tprobes = (',
	"\t\t('check_pre_invocation.py', json.dumps({'conversationId': cid, 'cwd': str(proj), 'transcriptPath': str(log)})),",
	"\t\t('check_rules_and_server_gate.py', json.dumps({'toolCall': {'name': 'read_file', 'args': {'Path': str(base / 'demo.py')}}})),",
	"\t\t('check_markdown_slop.py', json.dumps({'toolCall': {'name': 'edit_file', 'args': {'Path': str(base / 'demo.py')}}})),",
	"\t\t('check_stop_gate.py', '{}'),",
	'\t)',
	'\tstaged_startup = None',
	"\tif (sdir / 'Df/Harness/Gate/HookStartupBudgetSpecification.py').is_file():",
	"\t\tstaged_startup = importlib.import_module('Df.Harness.Gate.HookStartupBudgetSpecification').HookStartupBudgetSpecification",
	'\tfor hname, pay in probes:',
	'\t\thp = sdir / hname',
	'\t\tif not hp.is_file():',
	"\t\t\tif (sdir / 'check_rules_and_server_gate.py').is_file():",
	"\t\t\t\tout['errors'].append(f'HookStartupBudgetSpecification: missing hook entrypoint {hname}')",
	'\t\t\tcontinue',
	"\t\tp = subprocess.run([sys.executable, '-I', '-X', 'importtime', str(hp)], input=pay, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=30, check=False, creationflags=nw)",
	'\t\tif 0 != p.returncode:',
	"\t\t\tout['errors'].append(f'{hname} exited with code {p.returncode}: {(p.stderr or p.stdout or \"\").strip()[:200]}')",
	'\t\telse:',
	'\t\t\tmods = list(staged_startup.parse_importtime(p.stderr)) if None is not staged_startup else _parse_imp(p.stderr)',
	"\t\t\tout['hook_modules'][hname] = mods",
	'\t\t\tif None is not staged_startup:',
	"\t\t\t\tout['errors'].extend(staged_startup.evaluate_importtime(hname, mods))",
	"\trg_p = sdir / 'Df/Harness/Hook/RulesServerGate.py'",
	"\trg_src = rg_p.read_text(encoding='utf-8', errors='replace') if rg_p.is_file() else None",
	"\tout['rules_server_gate_source'] = rg_src",
	"\tif (sdir / 'Df/Harness/Upwork/GlobalCustomizationManager.py').is_file():",
	'\t\ttry:',
	"\t\t\tgcm = importlib.import_module('Df.Harness.Upwork.GlobalCustomizationManager').GlobalCustomizationManager",
	'\t\t\thooks = gcm.canonical_global_hooks(staging)',
	"\t\t\tout['canonical_hooks'] = hooks",
	"\t\t\tif (sdir / 'Df/Harness/Gate/HookManifestOverlapSpecification.py').is_file():",
	"\t\t\t\tspec_m = importlib.import_module('Df.Harness.Gate.HookManifestOverlapSpecification').HookManifestOverlapSpecification",
	"\t\t\t\tout['errors'].extend(spec_m.evaluate_manifest(hooks, rg_src, source_label='GlobalCustomizationManager.canonical_global_hooks()'))",
	'\t\texcept Exception as exc:',
	"\t\t\tout['errors'].append(f'canonical_global_hooks probe failed: {type(exc).__name__}: {exc}')",
	"\tif (sdir / 'Df/Harness/lib/hook_pre_invocation_ops.py').is_file():",
	'\t\ttry:',
	"\t\t\tfmt_fn = importlib.import_module('Df.Harness.lib.hook_pre_invocation_ops').dfh_format_turn_begin_message",
	"\t\t\tmsg = fmt_fn(proj, {'turn_key': key, 'conversation_id': cid}, conversation_id=cid)",
	"\t\t\tout['turn_begin_message'] = msg",
	"\t\t\tif (sdir / 'Df/Harness/Gate/TurnBeginCommandSpecification.py').is_file():",
	"\t\t\t\tspec_t = importlib.import_module('Df.Harness.Gate.TurnBeginCommandSpecification').TurnBeginCommandSpecification",
	"\t\t\t\tout['errors'].extend(spec_t.evaluate_message(msg, expected_turn_key=key, expected_conversation_id=cid))",
	'\t\texcept Exception as exc:',
	"\t\t\tout['errors'].append(f'dfh_format_turn_begin_message probe failed: {type(exc).__name__}: {exc}')",
	# 2026-12-08 "Add hermetic NestedWorkspaceCanarySpecification to snapshot promotion canary": https://github.com/dmitry-ai/harness/issues/599
	"\tif (sdir / 'Df/Harness/Hook/PreInvocationGate.py').is_file():",
	'\t\ttry:',
	"\t\t\tspec_n = importlib.import_module('Df.Harness.Gate.NestedWorkspaceCanarySpecification').NestedWorkspaceCanarySpecification",
	'\t\t\tnested_res = spec_n.run_probe(staging)',
	"\t\t\tout['nested_workspace_canary'] = nested_res",
	"\t\t\tout['errors'].extend(spec_n.evaluate_result(nested_res))",
	'\t\texcept Exception as exc:',
	"\t\t\tout['errors'].append(f'nested_workspace_canary probe failed: {type(exc).__name__}: {exc}')",
	'print(json.dumps(out, ensure_ascii=False))',
))
LARGE_CANARY_MAX_MEDIAN_SECONDS = 1.5
LARGE_CANARY_RUNS = 3
LARGE_TRANSCRIPT_BYTES = 2_500_000
NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
CANARY_PROBE = (
	'import importlib.util, json, pathlib, subprocess, sys, tempfile, time\n'
	'staging = pathlib.Path(sys.argv[1]).resolve()\n'
	'max_secs = float(sys.argv[2])\n'
	'max_subs = int(sys.argv[3])\n'
	'n_files = int(sys.argv[4])\n'
	# 2026-12-08 "Remove runtime.py PATH shim side-effect and isolate CanaryProbe temp-repo git from shim": https://github.com/dmitry-ai/harness/issues/627
	"git_bin = sys.argv[5] if 5 < len(sys.argv) and sys.argv[5] else 'git'\n"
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
	"\t_g(repo, 'init', '-b', 'main')\n"
	"\tcfg = repo / '.git/config'\n"
	"\tcfg.write_text(cfg.read_text(encoding='utf-8') + '[user]\\n\\temail = c@example.com\\n\\tname = Canary\\n', encoding='utf-8')\n"
	"\ttest_f = repo / 'tests/test_canary.py'\n"
	'\ttest_f.parent.mkdir(parents=True, exist_ok=True)\n'
	"\ttest_f.write_text('import unittest\\nclass T(unittest.TestCase):\\n\\tdef test_ok(self):\\n\\t\\tself.assertEqual(1, 1)\\n', encoding='utf-8')\n"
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
	"\ttx = base / 'transcript_full.jsonl'\n"
	"\ttx.write_text(''.join((json.dumps(r) + '\\n' for r in rows)), encoding='utf-8')\n"
	'\torig_run = subprocess.run\n'
	'\tcalls = [0]\n'
	'\tdef _spy(*a, **kw):\n'
	'\t\tcalls[0] += 1\n'
	'\t\treturn orig_run(*a, **kw)\n'
	'\tsubprocess.run = _spy\n'
	'\tpayloads = (\n'
	"\t\t{'cwd': str(repo), 'transcriptPath': str(tx), 'toolCall': {'name': 'write_file', 'args': {'Path': str(repo / '\\ua616/data/scratch/answer-canary.md'), 'Content': 'Answer.\\n'}}},\n"
	"\t\t{'cwd': str(repo), 'transcriptPath': str(tx), 'toolCall': {'name': 'run_command', 'args': {'CommandLine': 'python scripts/harness.py answer-prepare . --response-file x.md'}}},\n"
	"\t\t{'cwd': str(repo), 'transcriptPath': str(tx), 'toolCall': {'name': 'write_file', 'args': {'Path': str(repo / 'tests/test_next.py'), 'Content': 'import unittest\\nclass T(unittest.TestCase):\\n\\tdef test_n(self):\\n\\t\\tself.assertEqual(1, 1)\\n'}}},\n"
	"\t\t{'cwd': str(repo), 'transcriptPath': str(tx), 'toolCall': {'name': 'write_file', 'args': {'Path': str(repo / 'src/m_next.py'), 'Content': 'X = 1\\n'}}},\n"
	'\t)\n'
	'\tt0 = time.perf_counter()\n'
	'\ttry:\n'
	'\t\tfor pay in payloads:\n'
	'\t\t\teval_fn(pay)\n'
	'\t\t\tif calls[0] > max_subs:\n'
	"\t\t\t\traise SystemExit(f'PreToolUse canary exceeded subprocess budget: {calls[0]} > {max_subs}')\n"
	'\t\t\tif 0.0 < max_secs and (time.perf_counter() - t0) > max_secs:\n'
	"\t\t\t\traise SystemExit(f'PreToolUse canary exceeded latency budget: {time.perf_counter() - t0:.3f}s > {max_secs:.2f}s')\n"
	'\tfinally:\n'
	'\t\tsubprocess.run = orig_run\n'
	'\telapsed = time.perf_counter() - t0\n'
	"\tprint(json.dumps({'elapsed': round(elapsed, 4), 'subprocesses': calls[0]}))\n"
)
LARGE_CANARY_PROBE = (
	'import importlib.util, json, pathlib, statistics, subprocess, sys, tempfile, time\n'
	'staging = pathlib.Path(sys.argv[1]).resolve()\n'
	'max_med = float(sys.argv[2])\n'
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
	"\t_g(repo, 'init', '-b', 'main')\n"
	"\tcfg = repo / '.git/config'\n"
	'\tcfg.write_text(cfg.read_text(encoding=\'utf-8\') + \'[user]\\n\\temail = c@example.com\\n\\tname = Canary\\n[remote "origin"]\\n\\turl = https://github.com/example/canary.git\\n\', encoding=\'utf-8\')\n'
	"\tev = repo / '\\ua616/KB/Evidence/GitHub/example__canary/issue-1.json'\n"
	'\tev.parent.mkdir(parents=True, exist_ok=True)\n'
	"\tev.write_text(json.dumps({'number': 1, 'repo': 'example/canary', 'state': 'open', 'title': 'Canary', 'url': 'https://github.com/example/canary/issues/1'}), encoding='utf-8')\n"
	"\ttest_f = repo / 'tests/test_canary.py'\n"
	'\ttest_f.parent.mkdir(parents=True, exist_ok=True)\n'
	"\ttest_f.write_text('import unittest\\nclass T(unittest.TestCase):\\n\\tdef test_ok(self):\\n\\t\\tself.assertEqual(1, 1)\\n', encoding='utf-8')\n"
	"\tprod_f = repo / 'src/m_00.py'\n"
	'\tprod_f.parent.mkdir(parents=True, exist_ok=True)\n'
	"\tprod_f.write_text('VAL = 0\\n', encoding='utf-8')\n"
	"\t_g(repo, 'add', 'tests/test_canary.py', 'src/m_00.py')\n"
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
	"\t\tp_ln = json.dumps({'step_index': step, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'read_file', 'args': {'Path': json.dumps(str(prod_f))}}]}) + '\\n'\n"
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
	"\ttx = base / 'transcript_full.jsonl'\n"
	"\ttx.write_text(''.join(lines), encoding='utf-8')\n"
	'\ttx_bytes = tx.stat().st_size\n'
	'\tpayloads = (\n'
	"\t\t{'cwd': str(repo), 'transcriptPath': str(tx), 'toolCall': {'name': 'write_file', 'args': {'Path': str(repo / '\\ua616/data/scratch/answer-canary.md'), 'Content': 'Answer.  \\n'}}},\n"
	"\t\t{'cwd': str(repo), 'transcriptPath': str(tx), 'toolCall': {'name': 'write_file', 'args': {'Path': str(repo / 'src/m_next.py'), 'Content': '# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk\\n# @used-by :mod:`m_next`\\ndef value() -> int:\\n\\treturn 1\\n'}}},\n"
	'\t)\n'
	'\teval_fn(payloads[0])\n'
	'\tsamples = []\n'
	'\tfor _ in range(runs):\n'
	'\t\tt0 = time.perf_counter()\n'
	'\t\tfor pay in payloads:\n'
	'\t\t\teval_fn(pay)\n'
	'\t\tsamples.append(time.perf_counter() - t0)\n'
	'\tmedian_s = statistics.median(samples)\n'
	'\tif median_s > max_med:\n'
	"\t\traise SystemExit(f'Large-transcript PreToolUse canary exceeded latency budget: median {median_s:.3f}s > {max_med:.2f}s across {runs} runs ({tx_bytes} bytes)')\n"
	"\tprint(json.dumps({'median_seconds': round(median_s, 4), 'runs': runs, 'transcript_bytes': tx_bytes}))\n"
)
# 2026-12-06 "Add hook startup and manifest specifications to StagedGates and CanaryProbe": https://github.com/dmitry-ai/harness/issues/559
# @used-by :func:`dfh_run_hook_spec_canary()`
def _evaluate_hook_spec_report(report: dict) -> list[str]:
	from Df.Harness.Gate.HookManifestOverlapSpecification import HookManifestOverlapSpecification
	from Df.Harness.Gate.HookStartupBudgetSpecification import HookStartupBudgetSpecification
	# 2026-12-08 "Add hermetic NestedWorkspaceCanarySpecification to snapshot promotion canary": https://github.com/dmitry-ai/harness/issues/599
	from Df.Harness.Gate.NestedWorkspaceCanarySpecification import NestedWorkspaceCanarySpecification
	from Df.Harness.Gate.TurnBeginCommandSpecification import TurnBeginCommandSpecification
	errs: list[str] = list(report.get('errors') or ())
	for hname, mods in (report.get('hook_modules') or {}).items():
		errs.extend(HookStartupBudgetSpecification.evaluate_importtime(hname, mods))
	if None is not report.get('canonical_hooks'):
		errs.extend(HookManifestOverlapSpecification.evaluate_manifest(report['canonical_hooks'], report.get('rules_server_gate_source'), source_label='GlobalCustomizationManager.canonical_global_hooks()'))
	if None is not report.get('turn_begin_message'):
		errs.extend(TurnBeginCommandSpecification.evaluate_message(report['turn_begin_message'], expected_turn_key=report.get('probe_turn_key'), expected_conversation_id=report.get('probe_cid')))
	if None is not report.get('nested_workspace_canary'):
		errs.extend(NestedWorkspaceCanarySpecification.evaluate_result(report['nested_workspace_canary']))
	return list(dict.fromkeys(errs))
# @used-by :func:`dfh_inspect_fallback_timeout_spike()`
def _parse_iso_ts(raw: str | None) -> datetime | None:
	r: datetime | None = None
	s = str(raw or '').strip()
	if s:
		try:
			dt = datetime.fromisoformat(f'{s[:-1]}+00:00' if s.endswith('Z') else s)
			r = dt.replace(tzinfo=timezone.utc) if None is dt.tzinfo else dt
		except ValueError:
			r = None
	return r
# 2026-12-20 "Stabilize parallel test worker isolation across cleanup locks and canary probes": https://github.com/dmitry-ai/harness/issues/794
# @used-by :func:`dfh_run_large_transcript_latency_canary()`
# @used-by :meth:`Df.Harness.Runtime.CanaryProbe.CanaryProbe.__run_pre_tool_probe()`
# @used-by :meth:`test_wave1_worker_isolation.Wave1WorkerIsolationTests.test_03_canary_probe_separates_wall_clock_and_uses_worker_barrier()`
def dfh_canary_barrier_ctx():
	if not dfh_is_parallel_worker_env():
		r = nullcontext()
	else:
		from Df.Harness.TestRunner.WorkerSemaphore import WorkerSemaphore
		r = WorkerSemaphore.exclusive_barrier()
	return r
# @used-by :func:`dfh_evaluate_stage_verdict()`
# @used-by :meth:`test_snapshot_latency_and_delegation_policy.SnapshotLatencyAndDelegationPolicyTests.test_inspect_fallback_timeout_spike_filters_timestamps_and_check_before_promote()`
# @used-by :mod:`agent_tools.snapshot_latency_canary`
def dfh_check_fallback_before_promote(store: Path, prior: dict, *, fail_on_fallback_spike: bool=False, spike_threshold: int=DEFAULT_FALLBACK_SPIKE_THRESHOLD) -> tuple[dict, str | None]:
	since_raw = prior.get('updated_at') if isinstance(prior, dict) else None
	since_iso = str(since_raw).strip() or None if None is not since_raw else None
	audit = dfh_inspect_fallback_timeout_spike(store, since_iso=since_iso, threshold=spike_threshold)
	err = f"Fallback TimeoutError spike detected ({audit['new_timeout_count']} >= {audit['threshold']} since {since_iso or 'start'})" if fail_on_fallback_spike and audit['spike_detected'] else None
	return (audit, err)
# 2026-12-21 "Stage runtime snapshot before ff-merge and unify launcher watchdog": https://github.com/dmitry-ai/harness/issues/801
# @used-by :func:`dfh_finalize_snapshot_promotion()`
# @used-by :meth:`Df.Harness.Runtime.SnapshotPromoter.SnapshotPromoter.stage_and_validate()`
def dfh_evaluate_stage_verdict(store: Path, prior: dict, sha: str, ok: bool, detail: str, *, fail_on_fallback_spike: bool=False) -> tuple[dict, dict | None]:
	fb_audit, fb_err = dfh_check_fallback_before_promote(store, prior, fail_on_fallback_spike=fail_on_fallback_spike)
	if not ok:
		fail: dict | None = {'commit_sha': sha, 'error': detail or 'Snapshot validation failed', 'fallback_audit': fb_audit, 'promoted': False, 'valid': False}
	elif None is not fb_err:
		fail = {'commit_sha': sha, 'error': fb_err, 'fallback_audit': fb_audit, 'promoted': False, 'valid': False}
	else:
		fail = None
	return (fb_audit, fail)
# @used-by :meth:`Df.Harness.Runtime.SnapshotPromoter.SnapshotPromoter.__promote_locked()`
# @used-by :mod:`agent_tools.snapshot_latency_canary`
def dfh_finalize_snapshot_promotion(store: Path, prior: dict, sha: str, ok: bool, detail: str, activate_fn, *, fail_on_fallback_spike: bool=False) -> dict:
	fb_audit, fail = dfh_evaluate_stage_verdict(store, prior, sha, ok, detail, fail_on_fallback_spike=fail_on_fallback_spike)
	return fail if None is not fail else {**activate_fn(), 'fallback_audit': fb_audit}
# @used-by :func:`dfh_check_fallback_before_promote()`
# @used-by :meth:`test_snapshot_latency_and_delegation_policy.SnapshotLatencyAndDelegationPolicyTests.test_inspect_fallback_timeout_spike_filters_timestamps_and_check_before_promote()`
# @used-by :mod:`agent_tools.snapshot_latency_canary`
def dfh_inspect_fallback_timeout_spike(store: Path, *, since_iso: str | None=None, threshold: int=DEFAULT_FALLBACK_SPIKE_THRESHOLD) -> dict:
	log_file = Path(store) / 'fallback.log'
	since_dt = _parse_iso_ts(since_iso)
	count = 0
	if log_file.is_file():
		for line in log_file.read_text(encoding='utf-8', errors='replace').splitlines():
			if 'TimeoutError' in line:
				line_dt = _parse_iso_ts(line.split(None, 1)[0]) if line.strip() else None
				if None is since_dt or (None is not line_dt and line_dt > since_dt):
					count += 1
	return {'new_timeout_count': count, 'since': since_iso, 'spike_detected': count >= threshold, 'threshold': threshold}
# 2026-12-20 "Stabilize parallel test worker isolation across cleanup locks and canary probes": https://github.com/dmitry-ai/harness/issues/794
# @used-by :func:`dfh_canary_barrier_ctx()`
# @used-by :meth:`test_hook_runner_e2e_budget.HookRunnerE2EBudgetTests.test_all_four_hooks_cold_start_budget_and_single_write_dispatch()`
# @used-by :meth:`test_hook_runner_e2e_budget.HookRunnerE2EBudgetTests.test_cold_start_runner_stays_within_25_percent_of_hooks_json_timeout()`
# @used-by :meth:`test_hook_startup_and_manifest_specs.HookStartupAndManifestSpecsTests.test_06_canary_probe_passes_live_checkout_and_rejects_spec_regressions()`
# @used-by :meth:`test_native_git_shim_and_pwsh_lock_finder.NativeGitShimAndPwshLockFinderTests.test_14_canary_probe_succeeds_even_with_shim_dir_on_path()`
# @used-by :meth:`test_native_git_shim_and_pwsh_lock_finder.NativeGitShimAndPwshLockFinderTests.test_15_system_git_resolver_and_canary_probe_from_shim_cwd()`
# @used-by :meth:`test_snapshot_canary_and_hook_crash_audit.SnapshotCanaryAndHookCrashAuditTests.test_live_worktree_passes_pre_tool_use_canary()`
# @used-by :meth:`test_wave1_worker_isolation.Wave1WorkerIsolationTests.test_03_canary_probe_separates_wall_clock_and_uses_worker_barrier()`
def dfh_is_parallel_worker_env() -> bool:
	return '1' == os.environ.get('HARNESS_TEST_IN_WORKER')
# 2026-12-06 "Add hook startup and manifest specifications to StagedGates and CanaryProbe": https://github.com/dmitry-ai/harness/issues/559
# @used-by :meth:`Df.Harness.Runtime.CanaryProbe.CanaryProbe.run()`
# @used-by :meth:`test_hook_startup_and_manifest_specs.HookStartupAndManifestSpecsTests.test_06_canary_probe_passes_live_checkout_and_rejects_spec_regressions()`
# @used-by :meth:`test_nested_workspace_canary_spec.NestedWorkspaceCanarySpecTests.test_02_canary_probe_passes_live_checkout_and_rejects_hijacking_snapshot()`
def dfh_run_hook_spec_canary(staging: Path, *, timeout_seconds: float=60.0) -> tuple[bool, str]:
	try:
		proc = subprocess.run([sys.executable, '-I', '-c', HOOK_SPEC_CANARY_PROBE, str(Path(staging).resolve())], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=timeout_seconds, check=False, creationflags=NO_WINDOW)
		raw = (proc.stdout or '').strip()
		if 0 != proc.returncode or not raw:
			r = (False, (proc.stderr or raw or f'Hook specification canary exited with code {proc.returncode}').strip())
		else:
			report = json.loads(raw)
			errs = _evaluate_hook_spec_report(report)
			# 2026-12-08 "Add hermetic NestedWorkspaceCanarySpecification to snapshot promotion canary": https://github.com/dmitry-ai/harness/issues/599
			summary = json.dumps({'hook_module_counts': {k: len(v) for k, v in (report.get('hook_modules') or {}).items()}, 'manifest_checked': None is not report.get('canonical_hooks'), 'nested_workspace_checked': None is not report.get('nested_workspace_canary'), 'turn_begin_checked': None is not report.get('turn_begin_message')}, sort_keys=True)
			r = (False, '; '.join(errs)) if errs else (True, summary)
	except (subprocess.TimeoutExpired, ValueError) as exc:
		r = (False, f'Hook specification canary failed: {exc}')
	return r
# @used-by :func:`agent_tools.snapshot_canary._large_canary_via_facade()`
# @used-by :meth:`Df.Harness.Runtime.CanaryProbe.CanaryProbe.run()`
# @used-by :meth:`test_snapshot_latency_and_delegation_policy.SnapshotLatencyAndDelegationPolicyTests.test_live_worktree_passes_large_transcript_latency_canary()`
# @used-by :mod:`agent_tools.snapshot_latency_canary`
def dfh_run_large_transcript_latency_canary(staging: Path, *, max_median_seconds: float=LARGE_CANARY_MAX_MEDIAN_SECONDS, runs: int=LARGE_CANARY_RUNS, target_bytes: int=LARGE_TRANSCRIPT_BYTES) -> tuple[bool, str]:
	timeout_s = max(45.0, float(max_median_seconds) * max(1, int(runs)) * 6.0)
	real_git = SystemGitResolver.resolve() or 'git'
	try:
		# 2026-12-20 "Stabilize parallel test worker isolation across cleanup locks and canary probes": https://github.com/dmitry-ai/harness/issues/794
		with dfh_canary_barrier_ctx():
			proc = subprocess.run([sys.executable, '-I', '-c', LARGE_CANARY_PROBE, str(Path(staging).resolve()), str(max_median_seconds), str(runs), str(target_bytes), real_git], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=timeout_s, check=False, creationflags=NO_WINDOW)
		detail = (proc.stderr or proc.stdout or '').strip()
		r = (0 == proc.returncode, detail)
	except subprocess.TimeoutExpired:
		r = (False, f'Large-transcript PreToolUse canary exceeded latency timeout ({timeout_s:g}s)')
	return r
