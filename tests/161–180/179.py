# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest import mock
from Df.Harness.Runtime.LauncherRenderer import LauncherRenderer
from Df.Harness.lib import runtime_launcher_templates, runtime_watchdog_templates
from Df.Harness.lib.templates import git_main, hook_runner_template, runner_common, watchdog_analytical, watchdog_routing
import ast
import atexit
import importlib
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
# 2026-12-30
# "Extract runtime watchdog and launcher templates into native modules":
# https://github.com/dmitry-ai/harness/issues/1384
class T179(unittest.TestCase):
	_TMP = Path(tempfile.mkdtemp(prefix='df_t179_')).resolve()
	_WT = Path(__file__).resolve().parents[2]
	_WARM = LauncherRenderer(_WT, kind='hook_runner').run()
	atexit.register(shutil.rmtree, _TMP, True)
	# 2026-12-30
	# "Extract runtime watchdog and launcher templates into native modules":
	# https://github.com/dmitry-ai/harness/issues/1384
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		tdir = self._WT / 'scripts/Df/Harness/lib/templates'
		names = ('git_hook_wrapper.sh', 'git_main.py', 'hook_runner_template.py', 'runner_common.py', 'watchdog_analytical.py', 'watchdog_routing.py')
		self.assertTrue(all(((tdir / n).is_file() for n in names)))
		self.assertFalse((tdir / '__init__.py').exists())
		hook_src = LauncherRenderer(self._WT, kind='hook_runner').run()
		git_src = LauncherRenderer(self._WT, kind='git_hook').run()
		ast.parse(hook_src)
		ast.parse(git_src)
		self.assertNotIn('Df.Harness', hook_src)
		self.assertNotIn('Df.Harness', git_src)
		self.assertTrue(hook_src.startswith(runtime_launcher_templates.HOOK_RUNNER_HEADER))
		self.assertTrue(git_src.startswith(runtime_launcher_templates.GIT_HOOK_LAUNCHER_HEADER))
		self.assertIn(runtime_watchdog_templates.WATCHDOG_ROUTING, runtime_launcher_templates.RUNNER_COMMON)
	# 2026-12-30
	# "Extract runtime watchdog and launcher templates into native modules":
	# https://github.com/dmitry-ai/harness/issues/1384
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		root = self._TMP / 't10'
		(root / 'scripts').mkdir(parents=True, exist_ok=True)
		(root / 'scripts/ok.py').write_text('print("OK")\n', encoding='utf-8')
		out = io.StringIO()
		# 2026-12-31
		# "Isolate sys.modules in T179::t6 during runner_common snapshot fallback test":
		# https://github.com/dmitry-ai/harness/issues/1543
		cfg = {'FALLBACK_PRIMARY': str(root), 'RUNTIME_STORE': str(root / 'store'), 'TIMING_LOG_FILENAME': 't.jsonl', 'TIMING_SCHEMA_FIELDS': ('ts', 'script', 'event', 'cid', 'ms', 'decision', 'sha')}
		with mock.patch.dict(sys.modules, {}, clear=False), mock.patch.dict(hook_runner_template.__dict__, cfg), mock.patch.object(sys, 'argv', ['runner', 'ok.py']), mock.patch.object(sys, 'stdin', io.StringIO('')), mock.patch.object(sys, 'stdout', out):
			hook_runner_template.main()
		self.assertEqual('OK\n', out.getvalue())
		with mock.patch.object(git_main, '_run_from_snapshot', return_value=(True, 0)), mock.patch.object(sys, 'argv', ['launcher', '--hook', 'pre-commit']), self.assertRaises(SystemExit) as se:
			git_main.main()
		self.assertEqual(0, se.exception.code)
	# 2026-12-30
	# "Admit read-only journal commands in analytical watchdog template":
	# https://github.com/dmitry-ai/harness/issues/1411
	# @used-by :mod:`unittest`
	def t11(self) -> None:
		h_py = self._WT / 'scripts/harness.py'
		with mock.patch.dict(watchdog_analytical.__dict__, {'FALLBACK_PRIMARY': str(self._WT)}):
			for ok in ('cat ꙮ/≺/1.md', 'Get-Content 🕮/ꙮM/≺/1.md', f'python "{h_py}" journal-read ꙮ.1', f'python "{h_py}" journal-resolve ꙮM.1'):
				self.assertTrue(watchdog_analytical._is_analytical_safe_cmd(ok), ok)
			for bad in ('cat ꘖ/data/turns/a.json', 'python record_step.py', 'cat ꙮ/≺/1.md > out.txt', 'cat ꙮ/≺/1.md; rm x'):
				self.assertFalse(watchdog_analytical._is_analytical_safe_cmd(bad), bad)
	# 2026-12-30 "Fix watchdog rejection of compound safe shell command chains":
	# https://github.com/dmitry-ai/harness/issues/1410
	# @used-by :mod:`unittest`
	def t12(self) -> None:
		self.assertEqual([['git', 'status']], watchdog_analytical._split_compound_safe_cmds('git status'))
		self.assertEqual([['git', 'status'], ['git', 'diff', '--stat'], ['echo', 'a && b; c']], watchdog_analytical._split_compound_safe_cmds('git status && git diff --stat; echo "a && b; c"'))
		bad_cmds = ('git status | cat', 'git status &', 'git status || true', 'git status > x', 'git status < x', 'echo `id`', 'echo $(id)', 'echo ${HOME}', 'echo @(a)', 'git status\nid', 'git status &&', '&& git status', 'git status; ; echo ok', 'echo (a)', 'echo "unclosed', 'echo \\"x\\"', 'echo "a” ; echo x ; echo “b"', "echo 'a’ && echo x && echo ‘b'", 'echo ‚x„', 'echo ‛x')
		for bad in bad_cmds:
			self.assertEqual([], watchdog_analytical._split_compound_safe_cmds(bad), bad)
		self.assertTrue(watchdog_analytical._is_analytical_safe_cmd('git status && git diff --stat; echo "a && b"'))
		self.assertFalse(watchdog_analytical._is_analytical_safe_cmd('git status && rm -rf x'))
		self.assertFalse(watchdog_analytical._is_analytical_safe_cmd('git status | cat'))
	# 2026-12-30 "Fix watchdog rejection of compound safe shell command chains":
	# https://github.com/dmitry-ai/harness/issues/1410
	# @used-by :mod:`unittest`
	def t13(self) -> None:
		wt = 'C:/p/ꘖ/data/worktrees/w1'
		mk = lambda c: watchdog_routing._watchdog_timeout_response('check_rules_and_server_gate.py', json.dumps({'toolCall': {'args': {'CommandLine': c}, 'name': 'run_command'}}))[2]
		wt_ok = (f'git -C {wt} add -A && git -C {wt} commit -m "https://github.com/dmitry-ai/harness/issues/1410"', f'python harness.py xref-sync {wt} && python harness.py xref-check {wt} && git -C {wt} status', f'python harness.py worktree-land {wt} --push --tag --remove', 'python harness.py worktree-land --wait-ticket 0000123-abc --shell-wait-budget 60', f'git -C {wt} status; python harness.py worktree-land {wt} --push')
		for cmd in wt_ok:
			self.assertEqual('timeout_self_repair_allow', mk(cmd), cmd)
		self.assertEqual('timeout_recovery_allow', mk('python harness.py recover-checkpoint . && python harness.py answer-prepare .'))
		denied = (f'git -C {wt} add -A && rm -rf /', f'git -C {wt} status | cat', 'python harness.py worktree-land C:/main/repo --push', 'python harness.py worktree-land --wait-ticket ../bad', f'git -C {wt} commit --no-verify -m x && git -C {wt} status', 'python harness.py worktree-land --push')
		for cmd in denied:
			self.assertEqual('timeout_deny', mk(cmd), cmd)
	# 2026-12-31
	# "Enforce sidecar-locked crash-durable timing writes in hook_runner_template":
	# https://github.com/dmitry-ai/harness/issues/1438
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t14(self) -> None:
		lp = self._TMP / 't14-timings.jsonl'
		lp.write_bytes(b'{"id":1}' + b'\x00' * 8192)
		seen, calls = ([], [])
		with mock.patch.dict(os.environ, {'HARNESS_TEST_NO_FSYNC': '0'}, clear=False), mock.patch('os.fsync', side_effect=lambda fd: (calls.append(fd), seen.append(lp.read_bytes()))):
			hook_runner_template._write_timing_bytes(lp, b'{"id":2}\n')
		self.assertEqual(1, len(calls))
		self.assertTrue(Path(f'{lp}.lock').is_file())
		self.assertEqual(b'{"id":1}\n{"id":2}\n', lp.read_bytes())
		self.assertEqual([b'{"id":1}\n{"id":2}\n'], seen)
	# 2026-12-31
	# "Enforce sidecar-locked crash-durable timing writes in hook_runner_template":
	# https://github.com/dmitry-ai/harness/issues/1438
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t15(self) -> None:
		store, orig_rep, attempts = (self._TMP / 't15', os.replace, [0])
		store.mkdir(parents=True, exist_ok=True)
		lp, bak = (store / 't.jsonl', store / 't.bak')
		lp.write_bytes(b'{"old":1234567890}\n')
		# 2026-12-31
		# "Enforce sidecar-locked crash-durable timing writes in hook_runner_template":
		# https://github.com/dmitry-ai/harness/issues/1438
		# @used-by :meth:`T179.t15()`
		def _flaky_replace(src: Path, dst: Path) -> None:
			attempts[0] += 1
			if 1 == attempts[0]:
				raise PermissionError('busy')
			orig_rep(src, dst)
		with mock.patch.dict(hook_runner_template.__dict__, {'TIMING_MAX_BYTES': 10}), mock.patch.dict(os.environ, {'HARNESS_TEST_NO_FSYNC': '1'}, clear=False), mock.patch('os.replace', side_effect=_flaky_replace), mock.patch('os.fsync') as m_fsync, mock.patch('time.sleep'):
			hook_runner_template._write_timing_bytes(lp, b'{"new":2}\n', bak)
		self.assertEqual((2, 0, b'{"old":1234567890}\n', b'{"new":2}\n'), (attempts[0], m_fsync.call_count, bak.read_bytes(), lp.read_bytes()))
	# 2026-12-31
	# "Add unrestricted freestyle and emergency fast-path to hook runner templates":
	# https://github.com/dmitry-ai/harness/issues/1479
	# @used-by :mod:`unittest`
	def t16(self) -> None:
		root, h_py, cid, ch_cid = (self._TMP / 't16', self._WT / 'scripts/harness.py', '55555555-5555-4555-8555-555555555555', '66666666-6666-4666-8666-666666666666')
		turns = root / 'ꘖ/data/turns'
		turns.mkdir(parents=True, exist_ok=True)
		(turns / f'{cid}-active-context.json').write_text(json.dumps({'conversation_id': cid, 'role': 'primary', 'turns_dir': str(turns)}), encoding='utf-8')
		(turns / f'{ch_cid}-active-context.json').write_text(json.dumps({'agent': 'research', 'conversation_id': ch_cid, 'parent_cid': cid, 'role': 'child', 'turns_dir': str(turns)}), encoding='utf-8')
		mk = lambda n, a, ex={}: watchdog_routing._watchdog_timeout_response('check_rules_and_server_gate.py', json.dumps({'conversationId': cid, 'cwd': str(root), 'toolCall': {'args': a, 'name': n}, **ex}))[2]
		# 2027-01-01
		# "Record PRETOOL-MUTATION-BYPASS on mutating Emergency calls in watchdog templates":
		# https://github.com/dmitry-ai/harness/issues/1643
		with mock.patch.dict(watchdog_routing.__dict__, {'FALLBACK_PRIMARY': str(self._WT)}), mock.patch('os.fsync'):
			self.assertEqual('timeout_recovery_allow', mk('bash', {'CommandLine': f'python "{h_py}" emergency-enable . --reason x'}))
			for bad_em in (('python harness.py emergency-enable . --reason x', {}), (f'python "{h_py}" emergency-enable . --reason x', {'conversationId': ch_cid}), (f'python "{h_py}" emergency-enable . --reason x', {'parentConversationId': cid}), (f'python "{h_py}" emergency-enable . --reason x', {'cwd': str(self._TMP / 'no_ptr')})):
				self.assertEqual('timeout_deny', mk('bash', {'CommandLine': bad_em[0]}, bad_em[1]), bad_em)
			(turns / f'{cid}-emergency.json').write_text(json.dumps({'bypassed_gates': [], 'conversation_id': cid, 'schema_version': 1, 'status': 'active'}), encoding='utf-8')
			self.assertEqual('timeout_recovery_allow', mk('exec', {'CommandLine': 'git commit -m ok'}))
			for bad in (('run_command', {'CommandLine': 'git commit -m x'}, {'conversationId': ch_cid}), ('run_command', {'CommandLine': 'git commit -m x'}, {'role': 'arch-auditor'}), ('browser_navigate', {'url': 'https://example.com'}, {}), ('mcp_foo', {'x': 1}, {}), ('run_command', {'CommandLine': 'python harness.py arch-prepare .'}, {}), ('run_command', {'CommandLine': 'git commit -m x'}, {'cwd': str(root / 'Profile')}), ('run_command', {'CommandLine': 'python run.py freestyle enable'}, {}), ('run_command', {'CommandLine': 'x=free; y=style-enable; python harness.py "$x$y" .'}, {})):
				self.assertEqual('timeout_deny', mk(*bad), bad)
			(turns / f'{cid}-emergency.json').unlink()
			(turns / f'{cid}-freestyle.json').write_text(json.dumps({'status': 'active'}), encoding='utf-8')
			self.assertEqual('timeout_analytical_allow', mk('write_file', {'Path': str(root / 'notes.md')}))
			for bad in (('write_file', {'Path': str(root / 'ꙮ/≺/1–20/1.md')}, {}), ('write_file', {'Path': 'C:\\x\\ua66e\\1.md'}, {}), ('run_command', {'CommandLine': 'python record_step.py'}, {}), ('write_file', {'Path': 'a.md'}, {'cwd': str(root / 'ꙮ')})):
				self.assertEqual('timeout_deny', mk(*bad), bad)
	# 2026-12-31
	# "Add unrestricted freestyle and emergency fast-path to hook runner templates":
	# https://github.com/dmitry-ai/harness/issues/1479
	# @used-by :mod:`unittest`
	def t17(self) -> None:
		root, cid, turns = (self._TMP / 't17', '77777777-7777-4777-8777-777777777777', self._TMP / 't17/ꘖ/data/turns')
		turns.mkdir(parents=True, exist_ok=True)
		(turns / f'{cid}-active-context.json').write_text(json.dumps({'conversation_id': cid, 'role': 'primary', 'turns_dir': str(turns)}), encoding='utf-8')
		em_p = turns / f'{cid}-emergency.json'
		em_p.write_text(json.dumps({'bypassed_gates': [], 'conversation_id': cid, 'schema_version': 1, 'status': 'active'}), encoding='utf-8')
		# 2027-01-01
		# "Record PRETOOL-MUTATION-BYPASS on mutating Emergency calls in watchdog templates":
		# https://github.com/dmitry-ai/harness/issues/1643
		mk_p = lambda n, a: json.dumps({'conversationId': cid, 'cwd': str(root), 'toolCall': {'args': a, 'name': n}})
		out, patches = (io.StringIO(), {'RUNTIME_STORE': str(root / 'store'), 'TIMING_BACKUP_FILENAME': 't.bak', 'TIMING_DIAGNOSTIC_DECISIONS': ('deny',), 'TIMING_LOG_FILENAME': 't.jsonl', 'TIMING_MAX_BYTES': 4096, 'TIMING_MAX_DIAGNOSTIC_CHARS': 80, 'TIMING_OPTIONAL_DIAGNOSTIC_FIELDS': ('cwd',), 'TIMING_SCHEMA_FIELDS': ('ts', 'script', 'event', 'cid', 'ms', 'decision', 'sha')})
		with mock.patch.dict(hook_runner_template.__dict__, patches), mock.patch.object(hook_runner_template, '_run_from_snapshot', return_value=(True, 0)) as m_snap, mock.patch.object(sys, 'argv', ['runner', 'check_rules_and_server_gate.py']), mock.patch.object(sys, 'stdout', out):
			for pay, exp_snap, exp_g in ((mk_p('run_command', {'CommandLine': 'git status'}), 0, []), (mk_p('read', {'Path': str(root / 'a.py')}), 0, []), (mk_p('glob', {'Path': str(root)}), 0, []), (mk_p('view_file_outline', {'Path': str(root / 'a.py')}), 0, []), (mk_p('write_file', {'Path': str(root / 'a.py')}), 0, ['PRETOOL-MUTATION-BYPASS']), (mk_p('run_command', {'CommandLine': 'python harness.py freestyle-enable .'}), 1, ['PRETOOL-MUTATION-BYPASS'])):
				with mock.patch.object(sys, 'stdin', io.StringIO(pay)):
					hook_runner_template.main()
				self.assertEqual((exp_snap, exp_g), (m_snap.call_count, json.loads(em_p.read_text(encoding='utf-8'))['bypassed_gates']))
		rec = json.loads(em_p.read_text(encoding='utf-8'))
		self.assertEqual(('{"decision":"allow"}\n' * 5, True, True), (out.getvalue(), bool(rec.get('updated_at')), (turns / f'{cid}-emergency.lock').is_file()))
		em_p.write_text(json.dumps({'bypassed_gates': [], 'conversation_id': cid, 'schema_version': 1, 'status': 'revoked'}), encoding='utf-8')
		watchdog_analytical._wd_write_emergency_locked(turns, cid)
		self.assertEqual(([], 'revoked'), ((d := json.loads(em_p.read_text(encoding='utf-8')))['bypassed_gates'], d['status']))
	# 2027-01-01
	# "Record PRETOOL-MUTATION-BYPASS on mutating Emergency calls in watchdog templates":
	# https://github.com/dmitry-ai/harness/issues/1643
	# @used-by :mod:`unittest`
	def t18(self) -> None:
		root, cid, turns = (self._TMP / 't18', '88888888-8888-4888-8888-888888888888', self._TMP / 't18/ꘖ/data/turns')
		turns.mkdir(parents=True, exist_ok=True)
		(turns / f'{cid}-active-context.json').write_text(json.dumps({'conversation_id': cid, 'role': 'primary', 'turns_dir': str(turns)}), encoding='utf-8')
		em_p = turns / f'{cid}-emergency.json'
		em_p.write_text(json.dumps({'bypassed_gates': [], 'conversation_id': cid, 'schema_version': 1, 'status': 'active'}), encoding='utf-8')
		mk = lambda n, a: watchdog_routing._watchdog_timeout_response('check_rules_and_server_gate.py', json.dumps({'conversationId': cid, 'cwd': str(root), 'toolCall': {'args': a, 'name': n}}))[2]
		for ro_t in ('read_file', 'read', 'glob', 'grep', 'view_file_outline'):
			self.assertEqual('timeout_fallback', mk(ro_t, {'Path': str(root / 'a.py')}), ro_t)
		self.assertEqual('timeout_recovery_allow', mk('run_command', {'CommandLine': 'git status'}))
		self.assertEqual([], json.loads(em_p.read_text(encoding='utf-8'))['bypassed_gates'])
		self.assertEqual('timeout_recovery_allow', mk('exec', {'CommandLine': 'git commit -m ok'}))
		self.assertEqual(['PRETOOL-MUTATION-BYPASS'], json.loads(em_p.read_text(encoding='utf-8'))['bypassed_gates'])
	# 2026-12-30
	# "Extract runtime watchdog and launcher templates into native modules":
	# https://github.com/dmitry-ai/harness/issues/1384
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		ns = runtime_launcher_templates.dfh_compile_runner_common()
		self.assertEqual('_SyncedTemplateNamespace', type(ns).__name__)
		wa = importlib.import_module('Df.Harness.lib.templates.watchdog_analytical')
		orig = ns.get('FALLBACK_PRIMARY')
		try:
			ns['FALLBACK_PRIMARY'] = 'C:/fake/primary'
			self.assertEqual(('C:/fake/primary', 'C:/fake/primary'), (getattr(wa, 'FALLBACK_PRIMARY', None), dict(ns)['FALLBACK_PRIMARY']))
			self.assertEqual('v', ns.setdefault('_T179_PROBE', 'v'))
			ns.update({'_T179_PROBE': 'v2'})
			self.assertEqual('v2', ns.pop('_T179_PROBE'))
			ns['_T179_DEL'] = 1
			del ns['_T179_DEL']
			self.assertNotIn('_T179_DEL', wa.__dict__)
		finally:
			ns.pop('FALLBACK_PRIMARY', None) if None is orig else ns.__setitem__('FALLBACK_PRIMARY', orig)
	# 2026-12-30
	# "Extract runtime watchdog and launcher templates into native modules":
	# https://github.com/dmitry-ai/harness/issues/1384
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		sh = runtime_launcher_templates.dfh_git_hook_shell_wrapper('pre-commit', version_info=(3, 15))
		self.assertTrue(sh.startswith('#!/bin/sh\n' + runtime_launcher_templates.GIT_HOOK_LAUNCHER_HEADER))
		self.assertIn('python -X lazy_imports=all "$LAUNCHER" --hook pre-commit "$@"', sh)
		sh_old = runtime_launcher_templates.dfh_git_hook_shell_wrapper('pre-push', version_info=(3, 14))
		self.assertIn('python "$LAUNCHER" --hook pre-push "$@"', sh_old)
	# 2026-12-30
	# "Extract runtime watchdog and launcher templates into native modules":
	# https://github.com/dmitry-ai/harness/issues/1384
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		root, h_py = (self._TMP / 't4', self._WT / 'scripts/harness.py')
		turns = root / 'ꘖ/data/turns'
		turns.mkdir(parents=True, exist_ok=True)
		cid = '33333333-3333-4333-8333-333333333333'
		(turns / f'{cid}-active-context.json').write_text(json.dumps({'conversation_id': cid, 'role': 'primary', 'turn_key': 'tk', 'turns_dir': str(turns)}), encoding='utf-8')
		(turns / f'{cid}-freestyle.json').write_text(json.dumps({'status': 'active'}), encoding='utf-8')
		data = {'conversationId': cid, 'cwd': str(root)}
		ok, owners = watchdog_analytical._is_analytical_turn_active(data)
		self.assertTrue(ok and root.resolve() in owners)
		self.assertTrue(watchdog_analytical._is_analytical_write_safe({'Content': 'ok'}, 'ꘖ/data/scratch/a.txt', data, owners))
		with mock.patch.dict(watchdog_analytical.__dict__, {'FALLBACK_PRIMARY': str(self._WT)}):
			self.assertTrue(watchdog_analytical._is_analytical_safe_cmd('git status'))
			self.assertTrue(watchdog_analytical._is_analytical_safe_cmd(f'python "{h_py}" doctor'))
			self.assertFalse(watchdog_analytical._is_analytical_safe_cmd('git status && rm -rf x'))
	# 2026-12-30
	# "Extract runtime watchdog and launcher templates into native modules":
	# https://github.com/dmitry-ai/harness/issues/1384
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		wt_dir = 'C:/p/ꘖ/data/worktrees/w1'
		mk = lambda n, a: watchdog_routing._watchdog_timeout_response('check_rules_and_server_gate.py', json.dumps({'toolCall': {'args': a, 'name': n}}))[2]
		self.assertEqual(8.0, watchdog_routing._watchdog_seconds('check_post_tool_delta.py'))
		self.assertEqual('timeout_fallback', watchdog_routing._watchdog_timeout_response('check_stop_gate.py', '')[2])
		self.assertEqual('timeout_fallback', mk('read_file', {'Path': 'a.py'}))
		self.assertEqual('timeout_recovery_allow', mk('write_file', {'Path': 'C:/p/ꘖ/data/scratch/a.md'}))
		self.assertEqual('timeout_recovery_allow', mk('run_command', {'CommandLine': 'python harness.py answer-prepare .'}))
		self.assertEqual('timeout_self_repair_allow', mk('write_file', {'Path': f'{wt_dir}/a.py'}))
		for cmd in (f'git -C {wt_dir} status', f'pytest {wt_dir}/t.py', f'python harness.py arch-prepare --repo {wt_dir}', 'python harness.py arch-record-review --report C:/p/ꘖ/data/scratch/r.json'):
			self.assertEqual('timeout_self_repair_allow', mk('run_command', {'CommandLine': cmd}), cmd)
		self.assertEqual('timeout_deny', mk('run_command', {'CommandLine': 'rm -rf /'}))
	# 2026-12-30
	# "Extract runtime watchdog and launcher templates into native modules":
	# https://github.com/dmitry-ai/harness/issues/1384
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		store = self._TMP / 't6'
		for sha, body in (('cur', 'raise RuntimeError("boom")\n'), ('prev', 'print("PREV")\nraise SystemExit(0)\n')):
			sp = store / 'releases' / sha / 'scripts/s.py'
			sp.parent.mkdir(parents=True, exist_ok=True)
			sp.write_text(body, encoding='utf-8')
		(store / 'current.json').write_text(json.dumps({'current': 'cur', 'previous': 'prev'}), encoding='utf-8')
		# 2026-12-31
		# "Isolate sys.modules in T179::t6 during runner_common snapshot fallback test":
		# https://github.com/dmitry-ai/harness/issues/1543
		mod = importlib.import_module('agent_tools.repo_tag_gate')
		meta, out, err = ({}, io.StringIO(), io.StringIO())
		with mock.patch.dict(sys.modules, {}, clear=False), mock.patch.object(sys, 'stdout', out), mock.patch.object(sys, 'stderr', err):
			handled, rc = runner_common._run_from_snapshot(store, 's.py', [], {'capture_stdout': True, 'meta': meta, 'raw_stdin': '', 'watchdog_s': 5.0})
		self.assertEqual((True, 0, 'prev', 'PREV\n'), (handled, rc, meta.get('sha'), out.getvalue()))
		self.assertIs(mod, sys.modules.get('agent_tools.repo_tag_gate'))
		self.assertTrue((store / 'fallback.log').is_file())
	# 2026-12-30
	# "Extract runtime watchdog and launcher templates into native modules":
	# https://github.com/dmitry-ai/harness/issues/1384
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		store, out, err = (self._TMP / 't7', io.StringIO(), io.StringIO())
		with mock.patch.object(os, '_exit') as m_exit:
			runner_common._timeout_fallback_exit(store, ('c1', 'p1'), {'script': 'check_pre_invocation.py', 'stdin': '', 't0': None, 'timeout_s': 2.0}, (out, err))
		self.assertEqual(('{}', 0), (out.getvalue(), m_exit.call_args[0][0]))
		self.assertIn('Hook watchdog timeout', err.getvalue())
	# 2026-12-30
	# "Extract runtime watchdog and launcher templates into native modules":
	# https://github.com/dmitry-ai/harness/issues/1384
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		base = self._TMP / 't8'
		ag_dir = base / 'prim/platforms/antigravity'
		ag_dir.mkdir(parents=True, exist_ok=True)
		(ag_dir / 'rules.json').write_text(json.dumps({'entries': [{'path': 'rules/a.md'}]}), encoding='utf-8')
		cfg = base / 'cfg'
		cfg.mkdir(parents=True, exist_ok=True)
		(cfg / 'rules.json').write_text(json.dumps({'entries': [{'path': str(base / 'code/rules')}], 'inherits': [{'path': str(ag_dir / 'rules.json')}]}), encoding='utf-8')
		with mock.patch.object(hook_runner_template, '__file__', str(cfg / 'runner.py')), mock.patch.object(hook_runner_template, 'FALLBACK_PRIMARY', str(base / 'Ⰿ/≻/♕/⛯')):
			prims = hook_runner_template._discover_primaries()
		self.assertIn((base / 'prim').resolve(), prims)
		self.assertIn((base / 'Ⰿ/≻/♕/⛯').resolve(), prims)
	# 2026-12-30
	# "Extract runtime watchdog and launcher templates into native modules":
	# https://github.com/dmitry-ai/harness/issues/1384
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		store = self._TMP / 't9'
		cid = '44444444-4444-4444-8444-444444444444'
		raw_in = json.dumps({'transcriptPath': f'C:/ag/brain/{cid}/logs/t.jsonl', 'workspacePaths': ['C:/work/m']})
		out_json = json.dumps({'decision': 'deny', 'reason': 'blocked'})
		patches = {'TIMING_BACKUP_FILENAME': 't.bak', 'TIMING_DIAGNOSTIC_DECISIONS': ('deny',), 'TIMING_LOG_FILENAME': 't.jsonl', 'TIMING_MAX_BYTES': 1024, 'TIMING_MAX_DIAGNOSTIC_CHARS': 80, 'TIMING_OPTIONAL_DIAGNOSTIC_FIELDS': ('cwd', 'detail'), 'TIMING_SCHEMA_FIELDS': ('ts', 'script', 'event', 'cid', 'ms', 'decision', 'sha')}
		with mock.patch.dict(hook_runner_template.__dict__, patches):
			hook_runner_template._append_hook_timing(store, 'check_rules_and_server_gate.py', {'elapsed_ms': 1.5, 'out': out_json, 'raw_stdin': raw_in, 'rc': 0, 'snapshot_sha': 'abc'})
		rec = json.loads((store / 't.jsonl').read_text(encoding='utf-8').splitlines()[-1])
		self.assertEqual((cid, 'deny', 'C:/work/m', 'blocked'), (rec['cid'], rec['decision'], rec['cwd'], rec['detail']))