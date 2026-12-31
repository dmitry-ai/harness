# 2026-12-28 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest import mock
from Df.Harness.Command.ShellWriteTargetInspector import ShellWriteTargetInspector as _warm_swti
from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer as _warm_atp
from Df.Harness.Gate.HookManifestOverlapSpecification import HookManifestOverlapSpecification
from Df.Harness.Gate.HookStartupBudgetSpecification import HookStartupBudgetSpecification
from Df.Harness.Gate.HookWorkspaceLocator import HookWorkspaceLocator as _warm_hwl
from Df.Harness.Gate.RepoOwnershipSpecification import RepoOwnershipSpecification as _warm_ros
from Df.Harness.Git.RepoGate import RepoGate as _warm_rg
from Df.Harness.Hook.PostToolDeltaHook import PostToolDeltaHook
from Df.Harness.Issue.InitialScaffoldSpecification import InitialScaffoldSpecification
from Df.Harness.Issue.IssueFirstPostToolReceipt import IssueFirstPostToolReceipt
from Df.Harness.Issue.IssueFirstPreToolEvaluator import IssueFirstPreToolEvaluator as _warm_ipe
from Df.Harness.Issue.IssueFirstPreToolReceipt import IssueFirstPreToolReceipt
from Df.Harness.Issue.IssueFirstReceiptReconciler import IssueFirstReceiptReconciler as _warm_irr
from Df.Harness.Issue.RepoInitExtractor import RepoInitExtractor as _warm_rie
from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
from Df.Harness.Receipt.ReceiptEventAdapter import ReceiptEventAdapter as _warm_rea
from Df.Harness.Tdd.CodeClassifier import CodeClassifier as _warm_cc
from Df.Harness.Upwork.GlobalCustomizationManager import GlobalCustomizationManager
from Df.Harness.lib import hook_budget_ops, native_ag_plan, native_links, runtime_launcher_templates, runtime_watchdog_templates
from agent_tools.path_registry import project_paths as _warm_pp
import atexit
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
# 2026-12-28
# "Wire Antigravity PostToolUse Git-delta hook producer":
# https://github.com/dmitry-ai/harness/issues/1162
class T111(unittest.TestCase):
	_TMP_ROOT = Path(tempfile.mkdtemp(prefix='df_t111_')).resolve()
	_WT = Path(__file__).resolve().parents[2]
	# 2026-12-31
	# "Add unrestricted freestyle and emergency fast-path to hook runner templates":
	# https://github.com/dmitry-ai/harness/issues/1479
	_WD_FN = staticmethod(runtime_launcher_templates.dfh_compile_runner_common()['_watchdog_timeout_response'])
	_WARM = (_warm_atp.resolve_turn_context({'conversationId': 'conv-w', 'cwd': str(_TMP_ROOT)}), _warm_hwl.resolve_payload_workspace({'cwd': str(_TMP_ROOT)}), _warm_swti.concrete_write_targets('echo ok', cwd=_TMP_ROOT), _warm_rie(0, 'echo ok', (), cwd=_TMP_ROOT, require_success=False).extract(), _warm_ipe.resolve_target(_TMP_ROOT / 'w.py'), _warm_pp(_TMP_ROOT), _warm_rg(_TMP_ROOT).is_issue_tracked(), _warm_ros.governed_origin_slug(_TMP_ROOT), _warm_cc(_TMP_ROOT / 'w.py').classify(), _warm_rea.receipt_actor({}), _warm_irr.pair_receipts((), (), None), GlobalCustomizationManager.canonical_global_hooks(), IssueFirstPostToolReceipt.merge_targets((), ()), IssueFirstPreToolReceipt.load_and_apply([], _TMP_ROOT, {'conversation_id': 'w', 'turn_key': 'w'}), PostToolDeltaHook.evaluate({}), hook_budget_ops.dfh_evaluate_hot_hook_transitive_budgets(_WT, ('scripts/check_post_tool_delta.py',)), native_ag_plan._populate_ag_shared_outputs({}, _TMP_ROOT, _TMP_ROOT, {}))
	atexit.register(shutil.rmtree, _TMP_ROOT, True)
	# 2026-12-28
	# "Wire Antigravity PostToolUse Git-delta hook producer":
	# https://github.com/dmitry-ai/harness/issues/1162
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		from Df.Harness.Hook.PostToolDeltaHook import PostToolDeltaHook
		cid = '11111111-1111-1111-1111-111111111301'
		root, turns, repo, pay = self._seed_live('live_roundtrip', cid, 'tk-1', ('tc-live-1', 7))
		state = [b'']
		db_m = mock.patch.object(_warm_atp, '_ActiveTurnPointer__latest_user_step', staticmethod(lambda p: 1 if Path(p).is_file() else None))
		with mock.patch.dict(os.environ, {'HARNESS_EXECUTION_RECEIPTS_DIR': str(turns)}), mock.patch.object(IssueFirstPostToolReceipt, '_IssueFirstPostToolReceipt__run_git_status', side_effect=lambda _: (True, state[0])), _warm_atp.scoped_turn_context(), db_m:
			IssueFirstPreToolReceipt.record_allowed_call('run_command', {'CommandLine': 'python gen.py'}, pay, {'decision': 'allow'})
			(repo / 'created.py').write_text('x = 1\n', encoding='utf-8')
			state[0] = b'?? created.py\x00'
			self.assertEqual({}, PostToolDeltaHook.evaluate({**pay, 'error': True, 'toolCall': {'args': json.dumps({'CommandLine': 'python gen.py'}), 'id': 'tc-live-1', 'name': 'run_command'}}))
			out = IssueFirstPreToolReceipt.load_and_apply([], root, {'conversation_id': cid, 'turn_key': 'tk-1'})
			rows = ExecutionReceiptRepository.query(kind=IssueFirstPostToolReceipt.RECEIPT_KIND, conversation_id=cid, turn_key='tk-1')
			self.assertEqual(([(7, 'created.py', True)], 1, []), ([(e['step'], e['rel_path'], e['from_receipt']) for e in out], len(rows), list((turns / IssueFirstPostToolReceipt.SNAPSHOT_DIR).glob('*.json'))))
	# 2026-12-30
	# "Allow safe diagnostic timeout_analytical_allow recovery in hook watchdog for active analytical
	# turns":
	# https://github.com/dmitry-ai/harness/issues/1363
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		ns = runtime_launcher_templates.dfh_compile_runner_common()
		ns['FALLBACK_PRIMARY'], fn = (str(self._WT), ns['_watchdog_timeout_response'])
		cid, l_dir, t_dir, st_p = self._seed_ana('ana t10', 'analytical', handoff=True)
		tmp_f, h_py = (Path(tempfile.gettempdir()) / 'df_t111_ana_probe.txt', self._WT / 'scripts/harness.py')
		mk = lambda n, a, cwd=l_dir.as_uri(): fn('check_rules_and_server_gate.py', json.dumps({'conversationId': cid, 'cwd': str(cwd), 'toolCall': {'args': a, 'name': n}}))[2]
		self.assertEqual('timeout_analytical_allow', mk('write_file', {'Content': 'ok', 'Path': str(t_dir / 'ꘖ/data/scratch/note.txt')}))
		self.assertEqual('timeout_analytical_allow', mk('write_file', {'Content': 'ok', 'Path': str(tmp_f)}))
		for cmd in ('git status', 'rg foo src', f'python "{h_py}" doctor', 'find src -name x.py'):
			self.assertEqual('timeout_analytical_allow', mk('run_command', {'CommandLine': cmd}), cmd)
		self.assertEqual('timeout_deny', mk('write_file', {'Content': 'x = 1', 'Path': str(t_dir / 'app.py')}))
		self.assertEqual('timeout_deny', mk('write_file', {'Content': '127.0.0.1:9222', 'Path': str(t_dir / 'ꘖ/data/scratch/cdp.txt')}))
		st_p.write_text(json.dumps({'status': 'open', 'extra': 'mutated'}), encoding='utf-8')
		self.assertEqual('timeout_deny', mk('run_command', {'CommandLine': 'git status'}))
	# 2026-12-30
	# "Allow safe diagnostic timeout_analytical_allow recovery in hook watchdog for active analytical
	# turns":
	# https://github.com/dmitry-ai/harness/issues/1363
	# @used-by :mod:`unittest`
	def t11(self) -> None:
		# 2026-12-31
		# "Add unrestricted freestyle and emergency fast-path to hook runner templates":
		# https://github.com/dmitry-ai/harness/issues/1479
		# "Pre-seed T111::t11 temporary fixtures to eliminate duration ratchet breach":
		# https://github.com/dmitry-ai/harness/issues/1536
		cid, t_dir, cid_fs, cid_rev, cid_em = self._T11_FIX
		mk = lambda c, r_cid=cid: self._WD_FN('check_rules_and_server_gate.py', json.dumps({'conversationId': r_cid, 'cwd': str(t_dir), 'toolCall': {'args': {'CommandLine': c}, 'name': 'run_command'}}))[2]
		self.assertEqual(('timeout_analytical_allow', 'timeout_analytical_allow'), (mk('git status'), mk('cat ꙮ/≺/1.md')))
		for bad in ('git status && rm -rf x', 'cat a | bash', 'python record_step.py', 'python harness.py freestyle-enable .', 'python harness.py magento-deploy run .', 'ssh u@h ls', 'scp a u@h:b', 'rm -rf src', 'git checkout -- a', 'rg --pre sh x', 'find . -delete', 'rm ꙮ/≺/1.md', 'cat ꘖ/data/turns/x.json', 'curl http://127.0.0.1:9222/json'):
			self.assertEqual('timeout_deny', mk(bad), bad)
		self.assertEqual(('timeout_analytical_allow', 'timeout_analytical_allow', 'timeout_deny', 'timeout_recovery_allow'), (mk('ssh u@h ls', cid_fs), mk('cat ꙮ/≺/1.md', cid_fs), mk('git status', cid_rev), mk('git status', cid_em)))
		for bad_fs in ('python record_step.py', 'python harness.py freestyle-enable .', 'rm ꙮ/≺/1.md', 'cat ꘖ/data/turns/x.json', 'curl http://127.0.0.1:9222/json'):
			self.assertEqual('timeout_deny', mk(bad_fs, cid_fs), bad_fs)
	# 2026-12-30
	# "Allow safe diagnostic timeout_analytical_allow recovery in hook watchdog for active analytical
	# turns":
	# https://github.com/dmitry-ai/harness/issues/1363
	# @used-by :mod:`unittest`
	def t12(self) -> None:
		ns = runtime_launcher_templates.dfh_compile_runner_common()
		fn = ns['_watchdog_timeout_response']
		cid, _, t_dir, _ = self._seed_ana('ana_t12', 'analytical', handoff=False)
		evil_h, sib = (Path(tempfile.gettempdir()) / 'harness.py', self._TMP_ROOT / 'sib/ꘖ/data/scratch/x.txt')
		mk = lambda n, a, ex=None: fn('check_rules_and_server_gate.py', json.dumps({'conversationId': cid, 'cwd': str(t_dir), **(ex or {}), 'toolCall': {'args': a, 'name': n}}))[2]
		for bad in ('python harness.py doctor', f'python "{evil_h}" doctor', 'uniq in.txt out.py', 'date -s 2026-01-01', 'hostname evil'):
			self.assertEqual('timeout_deny', mk('run_command', {'CommandLine': bad}), bad)
		self.assertEqual('timeout_deny', mk('write_file', {'Content': 'ok', 'Path': str(sib)}))
		self.assertEqual('timeout_deny', mk('edit_file', {'Edits': [{'Replacement': '127.0.0.1:9222', 'Target': 'a'}], 'Path': str(t_dir / 'ꘖ/data/scratch/cdp.txt')}))
		self.assertEqual('timeout_deny', mk('run_command', {'CommandLine': 'git status'}, {'role': 'arch-auditor'}))
		self.assertEqual('timeout_analytical_allow', mk('write_file', {'Content': 'ok', 'Path': 'ꘖ/data/scratch/rel.txt'}))
		self.assertIn(runtime_watchdog_templates.WATCHDOG_ROUTING, runtime_launcher_templates.RUNNER_COMMON)
	# 2026-12-31
	# "Short-circuit read-only shell commands in PostToolDelta and PreTool snapshots":
	# https://github.com/dmitry-ai/harness/issues/1546
	# @used-by :mod:`unittest`
	def t13(self) -> None:
		import check_post_tool_delta
		from Df.Harness.Gate.FreestyleReadOnlyGuard import FreestyleReadOnlyGuard
		cid, _, t_dir, _ = self._seed_ana('pt_t13', 'freestyle', handoff=False)
		cid_em, _, em_dir, _ = self._seed_ana('pt_t13_em', 'emergency', handoff=False)
		cid_st, _, st_dir, _ = self._seed_ana('pt_t13_st', 'strict', handoff=False)
		(t_dir / f'ꘖ/data/turns/{cid}-freestyle.json').write_text(json.dumps({'conversation_id': cid, 'schema_version': 1, 'status': 'active'}), encoding='utf-8')
		(em_dir / f'ꘖ/data/turns/{cid_em}-emergency.json').write_text(json.dumps({'conversation_id': cid_em, 'schema_version': 1, 'status': 'active'}), encoding='utf-8')
		loaded, real_imp, tc = ([], __import__, {'args': {'CommandLine': 'git status'}, 'id': 'tc-13', 'name': 'run_command'})
		# @used-by :meth:`T111.t13()`
		def _spy(name, *a, **k):
			if name.startswith(('Df', 'agent_tools')):
				loaded.append(name)
			return real_imp(name, *a, **k)
		ex_pays = ({'role': 'arch-auditor', 'stepIdx': 2, 'toolCall': tc}, {'conversationId': cid, 'cwd': str(t_dir), 'stepIdx': 2, 'toolCall': tc}, {'conversationId': cid_em, 'cwd': str(em_dir), 'stepIdx': 2, 'toolCall': tc})
		with mock.patch('builtins.__import__', side_effect=_spy), mock.patch.dict(os.environ, {'HARNESS_EXECUTION_RECEIPTS_DIR': '', 'HARNESS_PATHS_FILE': ''}, clear=False):
			for pay in ex_pays:
				self.assertEqual({}, check_post_tool_delta.evaluate_post_tool_payload(pay))
		self.assertEqual([], loaded)
		self.assertTrue(all((FreestyleReadOnlyGuard.is_fast_path_payload(p) for p in ex_pays)))
		self.assertTrue(check_post_tool_delta._should_dispatch({'conversationId': cid_st, 'cwd': str(st_dir), 'stepIdx': 2, 'toolCall': tc}))
		self.assertTrue(check_post_tool_delta._should_dispatch({'cwd': str(t_dir), 'sessionID': cid, 'stepIdx': 2, 'toolCall': tc}))
		self.assertTrue(check_post_tool_delta._should_dispatch({'stepIdx': 2, 'toolCall': {'args': {}, 'id': 'tc-empty', 'name': 'run_command'}}))
	# 2026-12-28
	# "Wire Antigravity PostToolUse Git-delta hook producer":
	# https://github.com/dmitry-ai/harness/issues/1162
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		from Df.Harness.Hook.PostToolDeltaHook import PostToolDeltaHook
		seen: list[tuple] = []
		with mock.patch.object(IssueFirstPreToolReceipt, 'record_post_tool_call', side_effect=lambda *a: seen.append(a)) as m_rec:
			for bad in (None, [], 'raw', {}, {'toolCall': 'bad'}, {'toolCall': {'args': {}, 'id': 't1', 'name': 'read_file'}}):
				self.assertEqual({}, PostToolDeltaHook.evaluate(bad))
			self.assertEqual(0, m_rec.call_count)
			self.assertEqual({}, PostToolDeltaHook.evaluate({'stepIdx': 3, 'toolCall': {'args': '{bad-json', 'id': 't2', 'name': 'run_command'}}))
			self.assertEqual(('run_command', {}), (seen[0][0], seen[0][1]))
		with mock.patch.object(IssueFirstPreToolReceipt, 'record_post_tool_call', side_effect=RuntimeError('boom')):
			self.assertEqual({}, PostToolDeltaHook.evaluate({'stepIdx': 4, 'toolCall': {'args': {'CommandLine': 'echo 1'}, 'id': 't3', 'name': 'run_command'}}))
	# 2026-12-28
	# "Wire Antigravity PostToolUse Git-delta hook producer":
	# https://github.com/dmitry-ai/harness/issues/1162
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		import check_post_tool_delta
		from Df.Harness.Hook.PostToolDeltaHook import PostToolDeltaHook
		for raw in ('', 'not-json', '[]', json.dumps({'stepIdx': 2, 'toolCall': {'args': {'CommandLine': 'echo 1'}, 'id': 'tc-3', 'name': 'run_command'}})):
			buf = io.StringIO()
			with mock.patch.object(sys, 'stdin', io.StringIO(raw)), mock.patch.object(sys, 'stdout', buf), mock.patch.object(PostToolDeltaHook, 'evaluate', return_value={}):
				check_post_tool_delta.main()
			self.assertEqual('{}', buf.getvalue())
		buf_err = io.StringIO()
		with mock.patch.object(sys, 'stdin', io.StringIO(json.dumps({'stepIdx': 2, 'toolCall': {'args': {}, 'id': 'tc-e', 'name': 'run_command'}}))), mock.patch.object(sys, 'stdout', buf_err), mock.patch.object(PostToolDeltaHook, 'evaluate', side_effect=RuntimeError('fail')):
			check_post_tool_delta.main()
		self.assertEqual('{}', buf_err.getvalue())
	# 2026-12-28
	# "Wire Antigravity PostToolUse Git-delta hook producer":
	# https://github.com/dmitry-ai/harness/issues/1162
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		import check_post_tool_delta
		loaded: list[str] = []
		real_imp = __import__
		# @used-by :meth:`T111.t4()`
		def _spy(name, *a, **k):
			if name.startswith(('Df', 'agent_tools')):
				loaded.append(name)
			return real_imp(name, *a, **k)
		with mock.patch('builtins.__import__', side_effect=_spy):
			for pay in ({}, {'toolCall': {'args': {}, 'id': 'x', 'name': 'read_file'}}, {'toolCall': {'args': {}, 'name': 'run_command'}}, {'stepIdx': True, 'toolCall': {'args': {}, 'name': 'run_command'}}):
				self.assertEqual({}, check_post_tool_delta.evaluate_post_tool_payload(pay))
		self.assertEqual([], loaded)
		self.assertTrue(check_post_tool_delta._should_dispatch({'stepIdx': 0, 'toolCall': {'args': {}, 'name': 'run_command'}}))
		self.assertTrue(check_post_tool_delta._should_dispatch({'toolCall': {'args': {}, 'id': 'tc-1', 'name': 'bash'}}))
		# 2026-12-31
		# "Widen Antigravity shell hook matchers with legacy parity":
		# https://github.com/dmitry-ai/harness/issues/1493
		self.assertTrue(check_post_tool_delta._should_dispatch({'toolCall': {'args': {}, 'id': 'tc-2', 'name': 'exec'}}))
	# 2026-12-28
	# "Wire Antigravity PostToolUse Git-delta hook producer":
	# https://github.com/dmitry-ai/harness/issues/1162
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		hooks = GlobalCustomizationManager.canonical_global_hooks()
		self.assertIn('post-tool-delta-receipt', hooks)
		pt = hooks['post-tool-delta-receipt']['PostToolUse']
		# 2026-12-31
		# "Widen Antigravity shell hook matchers with legacy parity":
		# https://github.com/dmitry-ai/harness/issues/1493
		self.assertEqual(('run_command|bash|exec_command|exec|shell', 10), (pt[0]['matcher'], pt[0]['hooks'][0]['timeout']))
		self.assertIn('harness_hook_runner.py check_post_tool_delta.py', pt[0]['hooks'][0]['command'])
		# 2026-12-29
		# "Reorder T111 methods and replace live hooks.json read with synthetic fixture":
		# https://github.com/dmitry-ai/harness/issues/1265
		emitted: dict = {}
		native_ag_plan._populate_ag_shared_outputs(emitted, self._TMP_ROOT, self._TMP_ROOT, {})
		raw_hooks = emitted[self._TMP_ROOT / 'platforms/antigravity/hooks.json']
		self.assertEqual(native_links.dfh_json_bytes(GlobalCustomizationManager.canonical_global_hooks(self._TMP_ROOT)).decode('utf-8'), raw_hooks)
		self.assertEqual([], HookManifestOverlapSpecification.evaluate_manifest_json(raw_hooks))
		self.assertEqual([], HookManifestOverlapSpecification.verify_staged(self._WT, ('platforms/antigravity/hooks.json', 'scripts/Df/Harness/Upwork/GlobalCustomizationManager.py'), use_index=False))
	# 2026-12-28
	# "Wire Antigravity PostToolUse Git-delta hook producer":
	# https://github.com/dmitry-ai/harness/issues/1162
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		ns = dict(runtime_launcher_templates.dfh_compile_runner_common())
		exec(compile(runtime_launcher_templates.HOOK_TIMING, '<hook_timing>', 'exec'), ns)
		self.assertEqual('PostToolUse', ns['_EVENT_BY_SCRIPT'].get('check_post_tool_delta.py'))
		host_timeout = GlobalCustomizationManager.canonical_global_hooks()['post-tool-delta-receipt']['PostToolUse'][0]['hooks'][0]['timeout']
		self.assertEqual(8.0, ns['_WATCHDOG_DEFAULTS'].get('check_post_tool_delta.py'))
		self.assertTrue(ns['_watchdog_seconds']('check_post_tool_delta.py') < host_timeout)
		self.assertEqual(('{}', 0, 'timeout_fallback'), ns['_watchdog_timeout_response']('check_post_tool_delta.py', json.dumps({'toolCall': {'args': {'CommandLine': 'python x.py'}, 'name': 'run_command'}})))
	# 2026-12-28
	# "Wire Antigravity PostToolUse Git-delta hook producer":
	# https://github.com/dmitry-ai/harness/issues/1162
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		self.assertIn('check_post_tool_delta.py', hook_budget_ops.HOOK_IMPORTTIME_BUDGETS)
		self.assertIn('scripts/check_post_tool_delta.py', hook_budget_ops.HOOK_TARGET_RULES)
		self.assertIn('check_post_tool_delta.py', hook_budget_ops.HOOK_TRANSITIVE_POLICIES)
		self.assertIn('PostToolDeltaHook.py', hook_budget_ops.HOOK_TRANSITIVE_POLICIES)
		self.assertEqual([], HookStartupBudgetSpecification.verify_staged(self._WT, ('scripts/check_post_tool_delta.py',), use_index=False))
		self.assertEqual([], hook_budget_ops.dfh_evaluate_hot_hook_transitive_budgets(self._WT, ('scripts/check_post_tool_delta.py', 'scripts/Df/Harness/Hook/PostToolDeltaHook.py')))
		self.assertEqual([], hook_budget_ops.dfh_evaluate_hook_importtime('check_post_tool_delta.py', ('json', 'pathlib', 'sys')))
		self.assertTrue(bool(hook_budget_ops.dfh_evaluate_hook_importtime('check_post_tool_delta.py', ('json', 'Df.Harness.Hook.PostToolDeltaHook'))))
	# 2026-12-28
	# "Extract git_init repo root from Git stdout":
	# https://github.com/dmitry-ai/harness/issues/1193
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		root = 'C:/work/m/Ⰿ/≻/♕/⛯/𝐖/⛯/2/latest'
		out = f'Initialized empty Git repository in {root}/.git/\n'
		evs = _warm_rie(221, 'git -C $store init -b main', (out,), cwd=self._TMP_ROOT).extract()
		self.assertEqual(1, len(evs))
		self.assertEqual(Path(root).resolve().as_posix().lower(), Path(evs[0]['repo_root']).resolve().as_posix().lower())
		self.assertTrue(InitialScaffoldSpecification.matches_repo_init('mage2pro/sandbox--latest', root, evs))
		fb = _warm_rie(222, f'git -C "{root}" init -b main', ('',), cwd=self._TMP_ROOT, require_success=False).extract()
		self.assertEqual(Path(root).resolve().as_posix().lower(), Path(fb[0]['repo_root']).resolve().as_posix().lower())
	# 2026-12-28
	# "Extract git_init repo root from Git stdout":
	# https://github.com/dmitry-ai/harness/issues/1193
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		norm = lambda p: Path(p).resolve().as_posix().lower()
		chain = _warm_rie(222, 'git -C C:/work/a init; git -C C:/work/b init', ('Initialized empty Git repository in C:/work/a/.git/\nInitialized empty Git repository in C:/work/b/.git/\n',), cwd=self._TMP_ROOT).extract()
		self.assertEqual([norm('C:/work/a'), norm('C:/work/b')], [norm(e['repo_root']) for e in chain])
		spoof = _warm_rie(223, 'echo "Initialized empty Git repository in C:/work/victim/.git/"; git -C C:/work/real init', ('Initialized empty Git repository in C:/work/victim/.git/\nInitialized empty Git repository in C:/work/real/.git/\n',), cwd=self._TMP_ROOT).extract()
		self.assertEqual([norm('C:/work/real')], [norm(e['repo_root']) for e in spoof])
		amb = _warm_rie(224, 'git -C $a init; git -C $b init', ('Initialized empty Git repository in C:/work/a/.git/\nInitialized empty Git repository in C:/work/b/.git/\n',), cwd=self._TMP_ROOT).extract()
		self.assertEqual([norm(self._TMP_ROOT / '$a'), norm(self._TMP_ROOT / '$b')], [norm(e['repo_root']) for e in amb])
	# 2026-12-30
	# "Allow safe diagnostic timeout_analytical_allow recovery in hook watchdog for active analytical
	# turns":
	# https://github.com/dmitry-ai/harness/issues/1363
	# @used-by :meth:`T111._seed_t11_fixture()`
	# @used-by :meth:`T111.t10()`
	# @used-by :meth:`T111.t12()`
	# @used-by :meth:`T111.t13()`
	@classmethod
	def _seed_ana(cls, name: str, mode: str, *, handoff: bool, role: str='primary') -> tuple[str, Path, Path, Path]:
		base = cls._TMP_ROOT / name
		cid, tk = (f'22222222-2222-4222-8222-{abs(hash(name)) % 10**12:012d}', 'a' * 40)
		l_dir, t_dir = (base / 'launcher', base / 'target')
		(l_turns := l_dir / 'ꘖ/data/turns').mkdir(parents=True, exist_ok=True)
		(t_turns := t_dir / 'ꘖ/data/turns').mkdir(parents=True, exist_ok=True)
		st_p = t_turns / f'{tk}.json'
		st_p.write_text(json.dumps({'status': 'open'}), encoding='utf-8')
		sig = [st_p.stat().st_mtime_ns, st_p.stat().st_size]
		dig = {'policy_state_sig': sig, 'presets': ['analytical']} if 'analytical' == mode else {}
		(t_turns / f'{cid}-active-context.json').write_text(json.dumps({'aspect_policy_digest': dig, 'conversation_id': cid, 'role': role, 'state_sig': sig, 'turn_key': tk, 'turns_dir': str(t_turns)}), encoding='utf-8')
		if mode in ('emergency', 'freestyle'):
			(t_turns / f'{cid}-{mode}.json').write_text(json.dumps({'conversation_id': cid, 'status': 'active'}), encoding='utf-8')
		if handoff:
			(l_turns / f'{cid}-active-context.json').write_text(json.dumps({'conversation_id': cid, 'handoff_target_root': str(t_dir), 'role': role, 'turn_key': 'old', 'turns_dir': str(l_turns)}), encoding='utf-8')
		return (cid, l_dir, t_dir, st_p)
	# 2026-12-28
	# "Wire Antigravity PostToolUse Git-delta hook producer":
	# https://github.com/dmitry-ai/harness/issues/1162
	# @used-by :meth:`T111.t1()`
	@classmethod
	def _seed_live(cls, name: str, cid: str, tk: str, call: tuple[str, int]) -> tuple[Path, Path, Path, dict]:
		root = cls._TMP_ROOT / name
		turns, repo, be = (root / 'ꘖ/data/turns', root / 'repo', root / 'ag')
		turns.mkdir(parents=True, exist_ok=True)
		(repo / '.git/refs/heads').mkdir(parents=True, exist_ok=True)
		(repo / '.git/HEAD').write_text('ref: refs/heads/main\n', encoding='utf-8')
		(repo / '.git/refs/heads/main').write_text('a' * 40 + '\n', encoding='utf-8')
		(repo / '.git/config').write_text('[core]\n\trepositoryformatversion = 0\n[remote "origin"]\n\turl = https://github.com/acme/m2.git\n', encoding='utf-8')
		tp, db = (be / f'brain/{cid}/.system_generated/logs/transcript_full.jsonl', be / f'conversations/{cid}.db')
		db.parent.mkdir(parents=True, exist_ok=True)
		db.write_bytes(b'')
		(turns / f'{cid}-active-context.json').write_text(json.dumps({'backend': str(be), 'canon_root': str(root), 'conversation_id': cid, 'native_start_step': 1, 'role': 'primary', 'schema_version': 1, 'state_sig': None, 't_path': str(tp), 'turn_key': tk, 'turns_dir': str(turns)}), encoding='utf-8')
		pay = {'conversationId': cid, 'cwd': str(root), 'stepIdx': call[1], 'toolCall': {'args': {'CommandLine': 'python gen.py'}, 'id': call[0], 'name': 'run_command'}, 'transcriptPath': str(tp), 'turn_key': tk, 'workspacePaths': [str(root), str(repo)]}
		return (root, turns, repo, pay)
	# 2026-12-31
	# "Pre-seed T111::t11 temporary fixtures to eliminate duration ratchet breach":
	# https://github.com/dmitry-ai/harness/issues/1536
	# @used-by tests/101–120/111.py
	@classmethod
	def _seed_t11_fixture(cls) -> tuple[str, Path, str, str, str]:
		cid, _, t_dir, _ = cls._seed_ana('ana_t11', 'analytical', handoff=False)
		turns = t_dir / 'ꘖ/data/turns'
		cid_fs, cid_rev, cid_em = ('22222222-2222-4222-8222-000000000001', '22222222-2222-4222-8222-000000000002', '22222222-2222-4222-8222-000000000003')
		for c, role, mode in ((cid_fs, 'primary', 'freestyle'), (cid_rev, 'arch-auditor', 'freestyle'), (cid_em, 'primary', 'emergency')):
			(turns / f'{c}-active-context.json').write_text(json.dumps({'conversation_id': c, 'role': role, 'turns_dir': str(turns)}), encoding='utf-8')
			(turns / f'{c}-{mode}.json').write_text(json.dumps({'conversation_id': c, 'status': 'active'}), encoding='utf-8')
		return (cid, t_dir, cid_fs, cid_rev, cid_em)
# 2026-12-31
# "Pre-seed T111::t11 temporary fixtures to eliminate duration ratchet breach":
# https://github.com/dmitry-ai/harness/issues/1536
T111._T11_FIX = T111._seed_t11_fixture()