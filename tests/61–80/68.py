# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest import mock
from Df.Harness.Aspect.Observers.PreToolReceiptObserver import PreToolReceiptObserver
from Df.Harness.Aspect.Stage import Stage
from Df.Harness.Aspect.StageAdapter import StageAdapter as _warm_sa
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.TargetDescriptor import TargetDescriptor
from Df.Harness.Command.ShellWriteTargetInspector import ShellWriteTargetInspector as _warm_swti
from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer as _warm_atp
from Df.Harness.Gate.HookWorkspaceLocator import HookWorkspaceLocator as _warm_hwl
from Df.Harness.Gate.PreToolRegistry import PreToolRegistry
from Df.Harness.Gate.StallCircuitGate import StallCircuitGate as _warm_scg
from Df.Harness.Hook.RulesServerGate import RulesServerGate
from Df.Harness.Issue.IssueFirstBgScanner import IssueFirstBgScanner
from Df.Harness.Issue.IssueFirstEvaluator import IssueFirstEvaluator as _warm_ife
from Df.Harness.Issue.IssueFirstPreToolEvaluator import IssueFirstPreToolEvaluator
from Df.Harness.Issue.IssueFirstPreToolReceipt import IssueFirstPreToolReceipt
from Df.Harness.Issue.RepoInitExtractor import RepoInitExtractor as _warm_rie
from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
from Df.Harness.Tdd.WriteClassificationReceipt import WriteClassificationReceipt as _warm_wcr
from Df.Harness.lib.completion_checks import dfh_issue_first_status
from agent_tools.issue_first_gate import record_shell_issue_first_events, resolve_unmapped_code_writes
from agent_tools.path_registry import project_paths as _warm_pp
import atexit
import hashlib
import importlib
import json
import os
import shutil
import tempfile
import unittest
# 2026-12-27 "Persist PreToolUse Issue-First receipts to eliminate TOCTOU drift": https://github.com/dmitry-ai/harness/issues/1031
class T68(unittest.TestCase):
	_TMP_ROOT = Path(tempfile.mkdtemp(prefix='df_t68_')).resolve()
	# 2026-12-29
	# "Pre-warm lazy imports in borderline T68 and T113 duration tests":
	# https://github.com/dmitry-ai/harness/issues/1292
	_WARM = (_warm_sa.resolve_policy_for_pre_tool({'cwd': str(_TMP_ROOT)}), _warm_scg(), _warm_wcr.classify_write('write_file', {'Content': 'x = 1'}, _TMP_ROOT / 'w.py', cwd=_TMP_ROOT), _warm_pp(_TMP_ROOT), _warm_swti.concrete_write_targets('echo ok', cwd=_TMP_ROOT), _warm_rie(0, 'echo ok', (), cwd=_TMP_ROOT, require_success=False).extract(), _warm_atp.resolve_turn_context({'conversationId': 'conv-warm', 'cwd': str(_TMP_ROOT)}), _warm_hwl.resolve_payload_workspace({'cwd': str(_TMP_ROOT)}), _warm_ife([{'action': 'create', 'kind': 'issue_action', 'number': 1, 'repo': 'acme/m2', 'state': 'open', 'step': 1, 'url': 'https://github.com/acme/m2/issues/1'}], project_root=_TMP_ROOT).evaluate(), dfh_issue_first_status(_TMP_ROOT, {'issue_first_events': []}), RulesServerGate({'cwd': str(_TMP_ROOT), 'toolCall': {'args': {}, 'name': 'read_file'}}).run(), RulesServerGate({'cwd': str(_TMP_ROOT), 'toolCall': {'args': {'CommandLine': 'echo ok'}, 'name': 'run_command'}}).run(), IssueFirstPreToolReceipt.record_allowed_call('run_command', {'CommandLine': 'python harness.py magento-sync pull-snapshot . --env production --mode delta'}, {'cwd': str(_TMP_ROOT)}, {'decision': 'allow'}), IssueFirstPreToolEvaluator.extract_antigravity_events(_TMP_ROOT / 'missing.jsonl', cwd=_TMP_ROOT, payload={'cwd': str(_TMP_ROOT)}), *(importlib.import_module(m) for m in ('agent_tools.failfast_gate', 'agent_tools.gates', 'agent_tools.trace_event_cache', 'Df.Harness.Arch.WorktreeAuditPolicy', 'Df.Harness.Command.CommandParser', 'Df.Harness.Completion.CompactionHashVerifier', 'Df.Harness.Gate.OnDemandRuleReadGate', 'Df.Harness.Gate.RepoTouchLedger', 'Df.Harness.Gate.TurnTelemetryRecorder', 'Df.Harness.Gate.UnresolvedActionLedger', 'Df.Harness.Hook.ActiveSegmentCache', 'Df.Harness.Hook.TranscriptSpanReader', 'Df.Harness.Issue.IssueFirstCheckpointStore', 'Df.Harness.Issue.TurnScopeResolver', 'Df.Harness.Platform.OpenCode.PreToolSnapshotCache', 'Df.Harness.Tdd.Enforcement')))
	atexit.register(shutil.rmtree, _TMP_ROOT, True)
	# 2026-12-27 "Persist PreToolUse Issue-First receipts to eliminate TOCTOU drift": https://github.com/dmitry-ai/harness/issues/1031
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		root, turns = self._case_dir('step3298')
		src, dst = (root / '2025-09-03', root / '2026-12-26')
		self._seed_git_repo(src, 'acme/m2')
		dst.mkdir()
		cmd = f"Copy-Item -Recurse '{(src / '.git').as_posix()}' '{(dst / '.git').as_posix()}'; foreach ($f in @('.gitignore', 'composer.json', 'composer.lock')) {{ Copy-Item \"{src.as_posix()}/$f\" \"{dst.as_posix()}/$f\" }}"
		pay = self._pay(root, '11111111-1111-1111-1111-111111111101', 'tk-3298')
		with mock.patch.dict(os.environ, {'HARNESS_EXECUTION_RECEIPTS_DIR': str(turns)}), _warm_atp.scoped_turn_context(), self._db_ctx():
			rec = IssueFirstPreToolReceipt.record_allowed_call('run_command', {'CommandLine': cmd}, pay, {'decision': 'allow'})
			self.assertIsNotNone(rec)
			self.assertEqual(hashlib.sha256(cmd.encode('utf-8')).hexdigest(), rec['command_sha256'])
			self.assertEqual({'.git', '.gitignore', 'composer.json', 'composer.lock'}, {t['rel_path'] for t in rec['resolved_targets']})
			shutil.rmtree(dst)
			turn_bad = {'conversation_id': '11111111-1111-1111-1111-111111111101', 'issue_first_events': [], 'start_step': 3298, 'step_timestamps': {'3298': '2026-12-27T00:00:00+00:00'}, 'tdd_events': [self._cmd_ev(3298, cmd)], 'turn_key': 'tk-3298'}
			self.assertFalse(dfh_issue_first_status(root, turn_bad, conversation_id='11111111-1111-1111-1111-111111111101', turn_key='tk-3298')['verified'])
			turn_ok = {**turn_bad, 'issue_first_events': [{'action': 'create', 'kind': 'issue_action', 'number': 62, 'repo': 'acme/m2', 'state': 'open', 'step': 10, 'url': 'https://github.com/acme/m2/issues/62'}]}
			self.assertTrue(dfh_issue_first_status(root, turn_ok, conversation_id='11111111-1111-1111-1111-111111111101', turn_key='tk-3298')['verified'])
	# 2026-12-27 "Persist PreToolUse Issue-First receipts to eliminate TOCTOU drift": https://github.com/dmitry-ai/harness/issues/1031
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		root, turns = self._case_dir('toctou')
		stage = root / 'stage'
		stage.mkdir()
		f_sh, f_wf = (stage / 'a.py', stage / 'b.py')
		cmd = f"Set-Content -Path '{f_sh.as_posix()}' -Value 'x = 1'"
		pay = self._pay(root, '11111111-1111-1111-1111-111111111102', 'tk-toctou')
		with mock.patch.dict(os.environ, {'HARNESS_EXECUTION_RECEIPTS_DIR': str(turns)}), _warm_atp.scoped_turn_context(), self._db_ctx():
			rec_sh = IssueFirstPreToolReceipt.record_allowed_call('run_command', {'CommandLine': cmd}, pay, {'decision': 'allow'})
			rec_wf = IssueFirstPreToolReceipt.record_allowed_call('write_file', {'Content': 'y = 2', 'Path': str(f_wf)}, pay, {'decision': 'allow'})
			self.assertEqual([], rec_sh['resolved_targets'])
			self.assertEqual([], rec_wf['resolved_targets'])
			f_sh.write_text('x = 1\n', encoding='utf-8')
			f_wf.write_text('y = 2\n', encoding='utf-8')
			self._seed_git_repo(stage, 'acme/m2')
			seg = [{'step_index': 1, 'tool_calls': [{'args': {'CommandLine': cmd}, 'name': 'run_command'}, {'args': {'Content': 'y = 2', 'Path': str(f_wf)}, 'name': 'write_file'}], 'type': 'PLANNER_RESPONSE'}, {'content': 'ok', 'step_index': 2, 'type': 'GENERIC'}]
			evs = IssueFirstBgScanner(seg, root, IssueFirstPreToolEvaluator.build_code_write_event, IssueFirstPreToolEvaluator.build_issue_action_events).extract()
			self.assertEqual(2, len(evs))
			self.assertTrue(dfh_issue_first_status(root, {'conversation_id': '11111111-1111-1111-1111-111111111102', 'issue_first_events': evs, 'start_step': 1, 'turn_key': 'tk-toctou'}, conversation_id='11111111-1111-1111-1111-111111111102', turn_key='tk-toctou')['verified'])
	# 2026-12-27 "Persist PreToolUse Issue-First receipts to eliminate TOCTOU drift": https://github.com/dmitry-ai/harness/issues/1031
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		root, turns = self._case_dir('pull_snap')
		store = root / 'store'
		self._seed_git_repo(store, 'acme/m2')
		(root / '\ua616/environments.json').write_text(json.dumps({'environments': {'local': {'root_dir': store.as_posix()}}}), encoding='utf-8')
		cmd = f'python harness.py magento-sync pull-snapshot "{root.as_posix()}" --env production --mode delta'
		pay = self._pay(root, '11111111-1111-1111-1111-111111111103', 'tk-pull')
		with mock.patch.dict(os.environ, {'HARNESS_EXECUTION_RECEIPTS_DIR': str(turns)}), _warm_atp.scoped_turn_context(), self._db_ctx():
			rec = IssueFirstPreToolReceipt.record_allowed_call('run_command', {'CommandLine': cmd}, pay, {'decision': 'allow'})
			self.assertIsNotNone(rec)
			self.assertEqual(['magento-sync:pull-snapshot'], [t['rel_path'] for t in rec['resolved_targets']])
			turn = {'conversation_id': '11111111-1111-1111-1111-111111111103', 'issue_first_events': [], 'start_step': 5, 'step_timestamps': {'5': '2026-12-27T00:00:00+00:00'}, 'tdd_events': [self._cmd_ev(5, cmd)], 'turn_key': 'tk-pull'}
			self.assertFalse(dfh_issue_first_status(root, turn, conversation_id='11111111-1111-1111-1111-111111111103', turn_key='tk-pull')['verified'])
			turn_ok = {**turn, 'issue_first_events': [{'action': 'create', 'kind': 'issue_action', 'number': 62, 'repo': 'acme/m2', 'state': 'open', 'step': 1, 'url': 'https://github.com/acme/m2/issues/62'}]}
			self.assertTrue(dfh_issue_first_status(root, turn_ok, conversation_id='11111111-1111-1111-1111-111111111103', turn_key='tk-pull')['verified'])
	# 2026-12-27 "Persist PreToolUse Issue-First receipts to eliminate TOCTOU drift": https://github.com/dmitry-ai/harness/issues/1031
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		root, turns = self._case_dir('observer')
		repo = root / 'repo'
		self._seed_git_repo(repo, 'acme/m2')
		f_py = repo / 'mod.py'
		pay = self._pay(root, '11111111-1111-1111-1111-111111111104', 'tk-obs')
		with mock.patch.dict(os.environ, {'HARNESS_EXECUTION_RECEIPTS_DIR': str(turns)}), _warm_atp.scoped_turn_context(), self._db_ctx():
			self.assertIsNone(IssueFirstPreToolReceipt.record_allowed_call('run_command', {'CommandLine': 'Get-Content mod.py'}, pay, {'decision': 'allow'}))
			self.assertIsNone(IssueFirstPreToolReceipt.record_allowed_call('write_file', {'Content': 'x', 'Path': str(f_py)}, pay, {'decision': 'deny'}))
			self.assertIsNone(IssueFirstPreToolReceipt.record_allowed_call('write_file', {'Content': 'x', 'Path': str(root / '\ua616/data/scratch/note.md')}, pay, {'decision': 'allow'}))
			ctx = StageContext(payload=pay, stage=Stage.PRE_TOOL, target=TargetDescriptor(path=str(f_py), repo_root=str(repo), surface='file', tool_name='write_file'), tool_args={'Content': 'a = 1', 'Path': str(f_py)})
			PreToolReceiptObserver().on_decision(Stage.PRE_TOOL, ctx.target, ctx, {'decision': 'allow'}, ())
			rows = ExecutionReceiptRepository.query(kind='issue_first_pretool', conversation_id='11111111-1111-1111-1111-111111111104', turn_key='tk-obs')
			self.assertEqual(1, len(rows))
			self.assertEqual(['mod.py'], [t['rel_path'] for t in rows[0]['resolved_targets']])
			sample = [{'kind': 'code_write', 'path': str(f_py), 'rel_path': 'mod.py', 'repo_root': str(repo), 'repo_slug': 'acme/m2', 'step': 2}]
			self.assertEqual(sample, IssueFirstPreToolReceipt.load_and_apply(sample, root, {'conversation_id': 'no-rec', 'turn_key': 'none'}))
	# 2026-12-27 "Persist PreToolUse Issue-First receipts to eliminate TOCTOU drift": https://github.com/dmitry-ai/harness/issues/1031
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		root, _ = self._case_dir('sha_tag')
		repo = root / 'repo'
		self._seed_git_repo(repo, 'acme/m2')
		cmd = f"Set-Content -Path '{(repo / 'x.py').as_posix()}' -Value '1'"
		exp_sha = hashlib.sha256(cmd.encode('utf-8')).hexdigest()
		acc: dict = {'issue_first_events': []}
		record_shell_issue_first_events(acc, 3, cmd, repo)
		self.assertEqual([exp_sha], [e.get('cmd_sha256') for e in acc['issue_first_events']])
		lst: list[dict] = []
		record_shell_issue_first_events(lst, 4, cmd, repo)
		self.assertEqual([exp_sha], [e.get('cmd_sha256') for e in lst])
		seg = [{'step_index': 5, 'tool_calls': [{'args': {'CommandLine': cmd}, 'name': 'run_command'}], 'type': 'PLANNER_RESPONSE'}, {'content': 'ok', 'step_index': 6, 'type': 'GENERIC'}]
		bg_evs = IssueFirstBgScanner(seg, repo, IssueFirstPreToolEvaluator.build_code_write_event, IssueFirstPreToolEvaluator.build_issue_action_events).extract()
		self.assertEqual([exp_sha], [e.get('cmd_sha256') for e in bg_evs])
	# 2026-12-27 "Persist PreToolUse Issue-First receipts to eliminate TOCTOU drift": https://github.com/dmitry-ai/harness/issues/1031
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		# 2026-12-29
		# "Pre-warm lazy imports in borderline T68 and T113 duration tests":
		# https://github.com/dmitry-ai/harness/issues/1292
		root, turns, repo, f_py, pay = self._T6_FIX
		with mock.patch.dict(os.environ, {'HARNESS_EXECUTION_RECEIPTS_DIR': str(turns)}), mock.patch.object(PreToolRegistry, 'discover', return_value=[]), mock.patch.object(_warm_sa, 'resolve_policy_for_pre_tool', return_value=None), _warm_atp.scoped_turn_context(), self._db_ctx():
			res = PreToolRegistry().run('write_file', {'Content': 'z = 3', 'Path': str(f_py)}, pay, record_stall=False)
			self.assertEqual('allow', res['decision'])
			rows = ExecutionReceiptRepository.query(kind='issue_first_pretool', conversation_id='11111111-1111-1111-1111-111111111106', turn_key='tk-reg')
			self.assertEqual(1, len(rows))
			self.assertEqual(['app.py'], [t['rel_path'] for t in rows[0]['resolved_targets']])
	# 2026-12-27 "Persist PreToolUse Issue-First receipts to eliminate TOCTOU drift": https://github.com/dmitry-ai/harness/issues/1031
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		root, turns = self._case_dir('pretool_fail')
		stage, cid = (root / 'stage', '11111111-1111-1111-1111-111111111107')
		stage.mkdir()
		f_sh = stage / 'a.py'
		cmd = f"Set-Content -Path '{f_sh.as_posix()}' -Value '1'"
		pay = self._pay(root, cid, 'tk-ptf')
		with mock.patch.dict(os.environ, {'HARNESS_EXECUTION_RECEIPTS_DIR': str(turns)}), _warm_atp.scoped_turn_context(), self._db_ctx():
			self.assertEqual([], IssueFirstPreToolReceipt.record_allowed_call('run_command', {'CommandLine': cmd}, pay, {'decision': 'allow'})['resolved_targets'])
			f_sh.write_text('1\n', encoding='utf-8')
			self._seed_git_repo(stage, 'acme/m2')
			tp = Path(pay['transcriptPath'])
			tp.parent.mkdir(parents=True, exist_ok=True)
			tp.write_text('\n'.join((json.dumps(r) for r in ({'content': 'go', 'step_index': 0, 'type': 'USER_INPUT'}, {'step_index': 1, 'tool_calls': [{'args': {'CommandLine': cmd}, 'name': 'run_command'}], 'type': 'PLANNER_RESPONSE'}, {'content': 'ok', 'step_index': 2, 'type': 'GENERIC'}))) + '\n', encoding='utf-8')
			pt_evs, _ = IssueFirstPreToolEvaluator.extract_antigravity_events(tp, cwd=root, payload=pay, turn_key='tk-ptf', turns_dir=turns)
			self.assertEqual([], pt_evs)
			self.assertIsNotNone(IssueFirstPreToolReceipt.record_allowed_call('write_file', {'Content': 'x', 'Path': str(stage / 'p.py')}, pay, {'decision': 'allow'}))
			self.assertTrue(dfh_issue_first_status(root, {'conversation_id': cid, 'issue_first_events': [], 'tdd_events': [self._cmd_ev(3, cmd, exit_code=1, is_failure=True)], 'turn_key': 'tk-ptf'}, conversation_id=cid, turn_key='tk-ptf')['verified'])
	# 2026-12-27 "Persist PreToolUse Issue-First receipts to eliminate TOCTOU drift": https://github.com/dmitry-ai/harness/issues/1031
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		root, turns = self._case_dir('failfast_skip')
		repo, cid = (root / 'repo', '11111111-1111-1111-1111-111111111108')
		self._seed_git_repo(repo, 'acme/m2')
		cmd1, cmd2 = (f"Set-Content -Path '{(repo / 'a.py').as_posix()}' -Value '1'", f"Set-Content -Path '{(repo / 'a.py').as_posix()}' -Value '2'")
		pay = self._pay(root, cid, 'tk-ff')
		with mock.patch.dict(os.environ, {'HARNESS_EXECUTION_RECEIPTS_DIR': str(turns)}), mock.patch.object(_warm_sa, 'resolve_policy_for_pre_tool', return_value=None), _warm_atp.scoped_turn_context(), self._db_ctx():
			self.assertIsNone(IssueFirstPreToolReceipt.record_allowed_call('write_file', {'Content': 'hi', 'Path': str(root / 'notes.md')}, pay, {'decision': 'allow'}))
			with mock.patch.object(PreToolRegistry, 'discover', return_value=[]), mock.patch('agent_tools.failfast_gate.evaluate_pre_tool_use_test_failfast', return_value=('blocked', None)):
				self.assertEqual('deny', RulesServerGate({**pay, 'toolCall': {'args': {'CommandLine': cmd1}, 'name': 'run_command'}}).run()['decision'])
			with mock.patch.object(PreToolRegistry, 'discover', return_value=[]), mock.patch('agent_tools.failfast_gate.evaluate_pre_tool_use_test_failfast', return_value=(None, {'CommandLine': cmd2})):
				self.assertEqual('allow', RulesServerGate({**pay, 'toolCall': {'args': {'CommandLine': cmd1}, 'name': 'run_command'}}).run()['decision'])
			rows = ExecutionReceiptRepository.query(kind='issue_first_pretool', conversation_id=cid, turn_key='tk-ff')
			self.assertEqual([hashlib.sha256(cmd2.encode('utf-8')).hexdigest()], [r.get('command_sha256') for r in rows])
	# 2026-12-27 "Persist PreToolUse Issue-First receipts to eliminate TOCTOU drift": https://github.com/dmitry-ai/harness/issues/1031
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		proj_l, turns_l = self._case_dir('handoff_l')
		proj_t, turns_t = self._case_dir('handoff_t')
		proj_o, turns_o = self._case_dir('handoff_o')
		repo_o, cid = (proj_o / 'repo', '11111111-1111-1111-1111-111111111109')
		self._seed_git_repo(repo_o, 'acme/other')
		pay = self._pay(proj_l, cid, 'tk-ho', handoff_root=proj_t)
		snake_pay = {'conversation_id': cid, 'cwd': str(proj_l), 'transcriptPath': pay['transcriptPath']}
		clean_env = {'HARNESS_EXECUTION_RECEIPTS_DIR': '', 'HARNESS_RECEIPT_SUPPRESS': '', 'HARNESS_TEST_IN_WORKER': '', 'PYTEST_CURRENT_TEST': '', 'PYTEST_XDIST_WORKER': ''}
		with mock.patch.dict(os.environ, clean_env), mock.patch.object(ExecutionReceiptRepository, 'is_suppressed', return_value=False), _warm_atp.scoped_turn_context(), self._db_ctx():
			rec = IssueFirstPreToolReceipt.record_allowed_call('write_file', {'Content': 'x = 1', 'Path': str(repo_o / 'a.py')}, snake_pay, {'decision': 'allow'})
			self.assertEqual('tk-ho', rec['turn_key'])
			self.assertEqual(1, len(ExecutionReceiptRepository.query(turns_dir=turns_t, kind='issue_first_pretool', conversation_id=cid)))
			self.assertEqual([], ExecutionReceiptRepository.query(turns_dir=turns_o, kind='issue_first_pretool', conversation_id=cid))
			self.assertEqual([], ExecutionReceiptRepository.query(turns_dir=turns_l, kind='issue_first_pretool', conversation_id=cid))
	# 2026-12-27 "Persist PreToolUse Issue-First receipts to eliminate TOCTOU drift": https://github.com/dmitry-ai/harness/issues/1031
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		root, turns = self._case_dir('wd_init_unmap')
		repo, new_r, cid = (root / 'repo', root / 'fresh', '11111111-1111-1111-1111-111111111110')
		self._seed_git_repo(repo, 'acme/m2')
		new_r.mkdir()
		pay, init_cmd = (self._pay(root, cid, 'tk-wd'), f"git -C '{new_r.as_posix()}' init; git -C '{new_r.as_posix()}' remote add origin https://github.com/acme/fresh.git")
		with mock.patch.dict(os.environ, {'HARNESS_EXECUTION_RECEIPTS_DIR': str(turns)}), _warm_atp.scoped_turn_context(), self._db_ctx():
			r_wd = IssueFirstPreToolReceipt.record_allowed_call('run_command', {'CommandLine': "Set-Content -Path 'sub.py' -Value '1'", 'workdir': str(repo)}, pay, {'decision': 'allow'})
			self.assertEqual(['sub.py'], [t['rel_path'] for t in r_wd['resolved_targets']])
			self.assertEqual([], IssueFirstPreToolReceipt.record_allowed_call('write_to_file', {'CodeContent': 'a = 1', 'Path': str(new_r / 'pre.py')}, pay, {'decision': 'allow'})['resolved_targets'])
			self.assertIsNotNone(IssueFirstPreToolReceipt.record_allowed_call('run_command', {'CommandLine': init_cmd}, pay, {'decision': 'allow'}))
			self.assertEqual(['acme/fresh'], [t['repo_slug'] for t in IssueFirstPreToolReceipt.record_allowed_call('write', {'Path': str(new_r / 'post.py'), 'content': 'b = 2'}, pay, {'decision': 'allow'})['resolved_targets']])
			evs = [{'classification': 'production', 'kind': 'code_write', 'path': str(new_r / 'pre.py'), 'rel_path': 'pre.py', 'repo_root': str(new_r), 'repo_slug': 'acme/fresh', 'step': 1}, {'action': 'git_init', 'kind': 'repo_init', 'repo_root': str(new_r), 'step': 2}]
			self.assertEqual(2, len(IssueFirstPreToolReceipt.load_and_apply(evs, root, {'conversation_id': cid, 'turn_key': 'tk-wd'})))
		cmd_u, acc = (f"Set-Content -Path '{(new_r / 'u.py').as_posix()}' -Value '1'", {'issue_first_events': []})
		record_shell_issue_first_events(acc, 1, cmd_u, root)
		acc['issue_first_events'].append({'action': 'git_remote_add', 'kind': 'repo_init', 'repo_root': str(new_r), 'repo_slug': 'acme/fresh', 'step': 2})
		resolve_unmapped_code_writes(acc)
		self.assertEqual([hashlib.sha256(cmd_u.encode('utf-8')).hexdigest()], [e.get('cmd_sha256') for e in acc['issue_first_events'] if 'code_write' == e.get('kind')])
	# 2026-12-27 "Persist PreToolUse Issue-First receipts to eliminate TOCTOU drift": https://github.com/dmitry-ai/harness/issues/1031
	# @used-by :mod:`unittest`
	def t11(self) -> None:
		root, turns = self._case_dir('causal_actor')
		f_p, cid, sub = (root / 'repo/a.py', '11111111-1111-1111-1111-111111111111', '22222222-2222-2222-2222-222222222211')
		sha = hashlib.sha256(b'echo write').hexdigest()
		recs = [{'actor_conversation_id': cid, 'conversation_id': cid, 'kind': 'issue_first_pretool', 'resolved_targets': [], 'target_path': str(f_p), 'tool': 'write_file', 'ts': '2026-12-27T10:00:01+00:00', 'turn_key': 'tk-ca'}, {'actor_conversation_id': cid, 'conversation_id': cid, 'kind': 'issue_first_pretool', 'resolved_targets': [{'classification': 'production', 'path': str(f_p), 'rel_path': 'a.py', 'repo_root': str(root / 'repo'), 'repo_slug': 'acme/m2'}], 'target_path': str(f_p), 'tool': 'write_file', 'ts': '2026-12-27T10:00:21+00:00', 'turn_key': 'tk-ca'}, {'actor_conversation_id': sub, 'conversation_id': cid, 'kind': 'issue_first_pretool', 'resolved_targets': [], 'target_path': str(f_p), 'tool': 'write_file', 'ts': '2026-12-27T10:00:21+00:00', 'turn_key': 'tk-ca'}, {'actor_conversation_id': cid, 'command_sha256': sha, 'conversation_id': cid, 'kind': 'issue_first_pretool', 'resolved_targets': [{'classification': 'production', 'path': str(f_p), 'rel_path': 'p1.py', 'repo_root': str(root / 'repo'), 'repo_slug': 'acme/m2'}], 'tool': 'run_command', 'ts': '2026-12-27T10:00:22+00:00', 'turn_key': 'tk-ca'}, {'actor_conversation_id': cid, 'command_sha256': sha, 'conversation_id': cid, 'kind': 'issue_first_pretool', 'resolved_targets': [{'classification': 'production', 'path': str(f_p), 'rel_path': 'p2.py', 'repo_root': str(root / 'repo'), 'repo_slug': 'acme/m2'}], 'tool': 'run_command', 'ts': '2026-12-27T10:00:23+00:00', 'turn_key': 'tk-ca'}]
		(turns / 'execution-receipts.jsonl').write_text('\n'.join((json.dumps(r) for r in recs)) + '\n', encoding='utf-8')
		evs = [{'kind': 'code_write', 'path': str(f_p), 'rel_path': 'orig.py', 'repo_root': str(root / 'repo'), 'repo_slug': 'acme/m2', 'step': 3}, {'kind': 'code_write', 'path': str(f_p), 'rel_path': 'sub.py', 'repo_root': str(root / 'repo'), 'repo_slug': 'acme/m2', 'step': 3, 'subagent_id': sub}, {'kind': 'code_write', 'path': str(f_p), 'rel_path': 'patch.py', 'repo_root': str(root / 'repo'), 'repo_slug': 'acme/m2', 'step': 3, 'tool': 'apply_patch'}, {'cmd_sha256': sha, 'kind': 'code_write', 'path': str(f_p), 'rel_path': 'a.py', 'repo_root': str(root / 'repo'), 'repo_slug': 'acme/m2', 'step': 3}, {'cmd_sha256': sha, 'kind': 'code_write', 'path': str(f_p), 'rel_path': 'a.py', 'repo_root': str(root / 'repo'), 'repo_slug': 'acme/m2', 'step': 3}]
		turn = {'conversation_id': cid, 'step_timestamps': {'1': '2026-12-27T10:00:00+00:00', '2': '2026-12-27T10:00:10+00:00', '3': '2026-12-27T10:00:20+00:00'}, 'turn_key': 'tk-ca'}
		with mock.patch.dict(os.environ, {'HARNESS_EXECUTION_RECEIPTS_DIR': str(turns)}):
			out = IssueFirstPreToolReceipt.load_and_apply(evs, root, turn)
			self.assertEqual(['a.py', 'patch.py', 'p1.py', 'p2.py'], [e['rel_path'] for e in out])
			r4_recs = [{'actor_conversation_id': sub, 'conversation_id': cid, 'kind': 'issue_first_pretool', 'resolved_targets': [], 'target_path': str(f_p), 'tool': 'write_file', 'ts': '2026-12-27T10:00:01+00:00', 'turn_key': 'tk-r4'}, {'actor_conversation_id': sub, 'conversation_id': cid, 'kind': 'issue_first_pretool', 'resolved_targets': [{'classification': 'production', 'path': str(f_p), 'rel_path': 'late.py', 'repo_root': str(root / 'repo'), 'repo_slug': 'acme/m2'}], 'target_path': str(f_p), 'tool': 'write_file', 'ts': '2026-12-27T10:00:09+00:00', 'turn_key': 'tk-r4'}, {'actor_conversation_id': sub, 'command_sha256': sha, 'conversation_id': cid, 'kind': 'issue_first_pretool', 'resolved_targets': [], 'tool': 'run_command', 'ts': '2026-12-27T10:00:02+00:00', 'turn_key': 'tk-r4'}, {'actor_conversation_id': sub, 'command_sha256': sha, 'conversation_id': cid, 'kind': 'issue_first_pretool', 'resolved_targets': [{'classification': 'production', 'path': str(f_p), 'rel_path': 'retry.py', 'repo_root': str(root / 'repo'), 'repo_slug': 'acme/m2'}], 'tool': 'run_command', 'ts': '2026-12-27T10:00:08+00:00', 'turn_key': 'tk-r4'}]
			(turns / 'execution-receipts.jsonl').write_text('\n'.join((json.dumps(r) for r in r4_recs)) + '\n', encoding='utf-8')
			r4_evs, r4_turn = ([{'kind': 'code_write', 'path': str(f_p), 'rel_path': 'sub_early.py', 'repo_root': str(root / 'repo'), 'repo_slug': 'acme/m2', 'step': 1, 'subagent_id': sub}, {'cmd_sha256': sha, 'kind': 'code_write', 'path': str(f_p), 'rel_path': 'sh_early.py', 'repo_root': str(root / 'repo'), 'repo_slug': 'acme/m2', 'step': 2, 'subagent_id': sub}], {'conversation_id': cid, 'tdd_events': [{'cmd': 'echo write', 'kind': 'command', 'outcome': {'exit_code': 0, 'is_failure': False}, 'step': 2, 'sub_step': 0, 'subagent_id': sub}, {'cmd': 'echo write', 'kind': 'command', 'outcome': {'exit_code': 1, 'is_failure': True}, 'step': 4, 'sub_step': 0, 'subagent_id': sub}], 'turn_key': 'tk-r4'})
			self.assertEqual([], IssueFirstPreToolReceipt.load_and_apply(r4_evs, root, r4_turn))
	# 2026-12-27 "Persist PreToolUse Issue-First receipts to eliminate TOCTOU drift": https://github.com/dmitry-ai/harness/issues/1031
	# @used-by :mod:`unittest`
	def t12(self) -> None:
		# 2026-12-28
		# "Pre-seed module fixtures for remaining borderline duration tests":
		# https://github.com/dmitry-ai/harness/issues/1138
		root, turns, wt_repo, cid, pay = self._T12_FIX
		wt_py, wt_meta = (wt_repo / 'scripts/mod.py', wt_repo / '\ua616/data/x.md')
		with mock.patch.dict(os.environ, {'HARNESS_EXECUTION_RECEIPTS_DIR': str(turns)}), mock.patch.object(PreToolRegistry, 'discover', return_value=[]), mock.patch.object(_warm_sa, 'resolve_policy_for_pre_tool', return_value=None), _warm_atp.scoped_turn_context(), self._db_ctx():
			self.assertEqual('allow', PreToolRegistry().run('write_file', {'Content': 'a = 1', 'Path': str(wt_py)}, pay, record_stall=False)['decision'])
			ctx = StageContext(payload=pay, stage=Stage.PRE_TOOL, target=TargetDescriptor(path=str(wt_py), repo_root=str(wt_repo), surface='file', tool_name='write_file'), tool_args={'Content': 'a = 1', 'Path': str(wt_py)})
			PreToolReceiptObserver().on_decision(Stage.PRE_TOOL, ctx.target, ctx, {'decision': 'allow'}, ())
			self.assertIsNone(IssueFirstPreToolReceipt.record_allowed_call('write_file', {'Content': 'x', 'Path': str(wt_meta)}, pay, {'decision': 'allow'}))
			self.assertEqual(2, len(ExecutionReceiptRepository.query(kind='issue_first_pretool', conversation_id=cid, turn_key='tk-wt')))
			stale = {'conversation_id': cid, 'kind': 'issue_first_pretool', 'repo_inits': [{'action': 'git_dir_copy', 'repo_root': str(root / 'unv'), 'repo_slug': 'acme/stale'}], 'resolved_targets': [], 'target_path': str(root / 'unv/a.py'), 'ts': '2026-12-27T01:00:00+00:00', 'turn_key': 'tk-wt'}
			(turns / 'execution-receipts.jsonl').write_text(json.dumps(stale) + '\n', encoding='utf-8')
			self.assertEqual([], IssueFirstPreToolReceipt.record_allowed_call('write_file', {'Content': 'a = 1', 'Path': str(root / 'unv/a.py')}, pay, {'decision': 'allow'})['resolved_targets'])
			evs = [{'classification': 'production', 'kind': 'code_write', 'path': str(root / 'unv/a.py'), 'rel_path': 'a.py', 'repo_root': str(root / 'unv'), 'repo_slug': 'acme/unscoped', 'step': 1}, {'action': 'gh_repo_create', 'kind': 'repo_init', 'repo_slug': 'acme/unscoped', 'step': 2}]
			self.assertEqual(2, len(IssueFirstPreToolReceipt.load_and_apply(evs, root, {'conversation_id': cid, 'turn_key': 'tk-wt'})))
	# 2026-12-27 "Persist PreToolUse Issue-First receipts to eliminate TOCTOU drift": https://github.com/dmitry-ai/harness/issues/1031
	# @used-by :mod:`unittest`
	def t13(self) -> None:
		# 2026-12-28
		# "Pre-seed module fixtures for remaining borderline duration tests":
		# https://github.com/dmitry-ai/harness/issues/1138
		proj_l, turns_t, stage, cid, sub, f_py, pay, tp = self._T13_FIX
		clean_env = {'HARNESS_EXECUTION_RECEIPTS_DIR': '', 'HARNESS_RECEIPT_SUPPRESS': '', 'HARNESS_TEST_IN_WORKER': '', 'PYTEST_CURRENT_TEST': '', 'PYTEST_XDIST_WORKER': ''}
		with mock.patch.dict(os.environ, clean_env), mock.patch.object(ExecutionReceiptRepository, 'is_suppressed', return_value=False), _warm_atp.scoped_turn_context(), self._db_ctx():
			pt_evs, _ = IssueFirstPreToolEvaluator.extract_antigravity_events(tp, cwd=proj_l, payload={'conversationId': cid, 'cwd': str(proj_l), 'transcriptPath': str(tp)})
			self.assertEqual(1, len(pt_evs))
			self.assertEqual('write_file', pt_evs[0].get('tool'))
			with mock.patch('Df.Harness.Issue.TurnScopeResolver.TurnScopeResolver.resolve_primary_cid', return_value=cid):
				sub_rec = IssueFirstPreToolReceipt.record_allowed_call('write_file', {'Content': 'y = 2', 'Path': str(stage / 'sub.py')}, {'conversationId': sub, 'cwd': str(proj_l), 'transcriptPath': str(proj_l / f'ag/brain/{sub}/.system_generated/logs/transcript_full.jsonl')}, {'decision': 'allow'})
			self.assertEqual('tk-cur', sub_rec['turn_key'])
			self.assertEqual(2, len(ExecutionReceiptRepository.query(turns_dir=turns_t, kind='issue_first_pretool', conversation_id=cid)))
	# 2026-12-27 "Persist PreToolUse Issue-First receipts to eliminate TOCTOU drift": https://github.com/dmitry-ai/harness/issues/1031
	# @used-by :mod:`unittest`
	def t14(self) -> None:
		root, turns = self._case_dir('patch_burst')
		f_p, cid = (root / 'repo/a.py', '11111111-1111-1111-1111-111111111114')
		s1, s2 = (hashlib.sha256(b'cmd1').hexdigest(), hashlib.sha256(b'cmd2').hexdigest())
		recs = [{'actor_conversation_id': cid, 'conversation_id': cid, 'kind': 'issue_first_pretool', 'resolved_targets': [], 'target_path': str(f_p), 'tool': 'write_file', 'ts': '2026-12-27T10:00:00.450+00:00', 'turn_key': 'tk-pb'}, {'actor_conversation_id': cid, 'command_sha256': s1, 'conversation_id': cid, 'kind': 'issue_first_pretool', 'resolved_targets': [{'classification': 'production', 'path': str(f_p), 'rel_path': 'b1.py', 'repo_root': str(root / 'repo'), 'repo_slug': 'acme/m2'}], 'tool': 'run_command', 'ts': '2026-12-27T10:00:00.400+00:00', 'turn_key': 'tk-pb'}, {'actor_conversation_id': cid, 'command_sha256': s2, 'conversation_id': cid, 'kind': 'issue_first_pretool', 'resolved_targets': [{'classification': 'production', 'path': str(f_p), 'rel_path': 'b2.py', 'repo_root': str(root / 'repo'), 'repo_slug': 'acme/m2'}], 'tool': 'run_command', 'ts': '2026-12-27T10:00:02.200+00:00', 'turn_key': 'tk-pb'}, {'actor_conversation_id': 'ses_oc1', 'command_sha256': s1, 'conversation_id': 'ses_oc1', 'kind': 'issue_first_pretool', 'resolved_targets': [], 'tool': 'bash', 'ts': '2026-12-27T10:00:00.500+00:00', 'turn_key': 'tk-oc'}, {'actor_conversation_id': 'ses_sub', 'command_sha256': s1, 'conversation_id': 'ses_oc1', 'kind': 'issue_first_pretool', 'resolved_targets': [], 'tool': 'bash', 'ts': '2026-12-27T10:00:00.500+00:00'}]
		(turns / 'execution-receipts.jsonl').write_text('\n'.join((json.dumps(r) for r in recs)) + '\n', encoding='utf-8')
		evs = [{'kind': 'code_write', 'path': str(f_p), 'rel_path': 'ap.py', 'repo_root': str(root / 'repo'), 'repo_slug': 'acme/m2', 'step': 1}, {'cmd_sha256': s1, 'kind': 'code_write', 'path': str(f_p), 'rel_path': 'x1.py', 'repo_root': str(root / 'repo'), 'repo_slug': 'acme/m2', 'step': 10}, {'cmd_sha256': s2, 'kind': 'code_write', 'path': str(f_p), 'rel_path': 'x2.py', 'repo_root': str(root / 'repo'), 'repo_slug': 'acme/m2', 'step': 11}]
		turn = {'conversation_id': cid, 'step_timestamps': {'1': '2026-12-27T10:00:00+00:00', '2': '2026-12-27T10:00:01+00:00', '10': '2026-12-27T10:00:00.100+00:00', '11': '2026-12-27T10:00:00.105+00:00', '12': '2026-12-27T10:00:02.100+00:00', '14': '2026-12-27T10:00:05.000+00:00'}, 'tdd_events': [{'kind': 'file_write', 'path': str(f_p), 'step': 1, 'tool': 'apply_patch'}], 'turn_key': 'tk-pb'}
		oc_snap = {'data_dir': root, 'loaded_ok': True, 'parent_ts': None, 'parts': [(1, 0, {'name': 'bash', 'state': {'input': {'command': 'cmd1'}, 'status': 'completed'}}, 1798365600000)], 'real_id': 'ses_oc1', 'start_iso': '2026-12-27T10:00:00+00:00'}
		with mock.patch.dict(os.environ, {'HARNESS_EXECUTION_RECEIPTS_DIR': str(turns)}):
			self.assertEqual(['ap.py', 'b1.py', 'b2.py'], [e['rel_path'] for e in IssueFirstPreToolReceipt.load_and_apply(evs, root, turn)])
			with mock.patch('Df.Harness.Platform.OpenCode.PreToolSnapshotCache.PreToolSnapshotCache.load', return_value=oc_snap), mock.patch.object(IssueFirstPreToolReceipt, 'resolve_turn_binding', return_value=('ses_oc1', turns, 'tk-oc')):
				oc_evs = IssueFirstPreToolEvaluator('write_file', {'Path': str(f_p)}, {'cwd': str(root), 'sessionID': 'ses_oc1', 'turn_key': 'tk-oc'})._IssueFirstPreToolEvaluator__reconcile_opencode_events([{'kind': 'code_write', 'path': str(f_p), 'rel_path': 'x1.py', 'repo_root': str(root / 'repo'), 'repo_slug': 'acme/m2', 'step': 1, 'sub_step': 0}], None)
			self.assertEqual([], oc_evs)
			with mock.patch('Df.Harness.Platform.OpenCode.PreToolSnapshotCache.PreToolSnapshotCache.load', return_value={**oc_snap, 'parent_ts': '2026-12-27T10:05:00+00:00', 'real_id': 'ses_sub'}), mock.patch.object(IssueFirstPreToolReceipt, 'resolve_turn_binding', return_value=('ses_oc1', turns, None)):
				self.assertEqual([], IssueFirstPreToolEvaluator('write_file', {'Path': str(f_p)}, {'cwd': str(root), 'sessionID': 'ses_sub'})._IssueFirstPreToolEvaluator__reconcile_opencode_events([{'kind': 'code_write', 'path': str(f_p), 'rel_path': 'x1.py', 'repo_root': str(root / 'repo'), 'repo_slug': 'acme/m2', 'step': 1, 'sub_step': 0, 'subagent_id': 'ses_sub'}], 'ses_oc1'))
			with mock.patch('Df.Harness.Issue.IssueFirstCheckpointStore.IssueFirstCheckpointStore.extract_incremental', side_effect=[([{'kind': 'issue_action', 'step': 1}], []), ([{'kind': 'code_write', 'step': 1}], [])]), mock.patch('agent_tools.trace_event_cache.load_transcript_rows_cached', side_effect=AssertionError('skip')), mock.patch.object(IssueFirstPreToolReceipt, 'resolve_turn_binding', return_value=(cid, turns, None)):
				self.assertEqual((1, 1), (len(IssueFirstPreToolEvaluator.extract_antigravity_events(root / 't.jsonl', cwd=root, payload={'conversationId': cid}, turn_key='tk-pb', turns_dir=turns)[0]), len(IssueFirstPreToolEvaluator.extract_antigravity_events(root / 't.jsonl', cwd=root, payload={'conversationId': cid}, turn_key='tk-none', turns_dir=turns)[0])))
			with mock.patch('agent_tools.trace_event_cache.load_transcript_rows_cached', return_value=[{'created_at': '2026-12-27T09:59:59+00:00', 'step_index': -1, 'type': 'USER_INPUT'}, {'created_at': '2026-12-27T10:00:00+00:00', 'step_index': 0, 'type': 'PLANNER_RESPONSE'}, {'created_at': '2026-12-27T10:00:01+00:00', 'step_index': 1, 'type': 'PLANNER_RESPONSE'}, {'created_at': '2026-12-27T10:00:02+00:00', 'step_index': 2, 'type': 'GENERIC'}, {'created_at': '2026-12-27T10:00:03+00:00', 'step_index': 3, 'type': 'SYSTEM_MESSAGE'}, {'created_at': '2026-12-27T10:00:04+00:00', 'step_index': 4, 'type': 'EPHEMERAL_MESSAGE'}]), mock.patch.object(IssueFirstPreToolReceipt, 'resolve_turn_binding', return_value=(cid, turns, 'tk-pb')):
				self.assertEqual({0: '2026-12-27T10:00:00+00:00', 1: '2026-12-27T10:00:01+00:00'}, IssueFirstPreToolEvaluator._IssueFirstPreToolEvaluator__antigravity_receipt_turn(root / 't.jsonl', root, {'conversationId': cid}, ('tk-pb', turns))[0]['step_timestamps'])
	# 2026-12-27 "Persist PreToolUse Issue-First receipts to eliminate TOCTOU drift": https://github.com/dmitry-ai/harness/issues/1031
	# @used-by :meth:`T68.t1()`
	# @used-by :meth:`T68.t10()`
	# @used-by :meth:`T68.t11()`
	# @used-by :meth:`T68.t14()`
	# @used-by :meth:`T68.t2()`
	# @used-by :meth:`T68.t3()`
	# @used-by :meth:`T68.t4()`
	# @used-by :meth:`T68.t5()`
	# @used-by :meth:`T68.t7()`
	# @used-by :meth:`T68.t8()`
	# @used-by :meth:`T68.t9()`
	# @used-by tests/61–80/68.py
	@classmethod
	def _case_dir(cls, name: str) -> tuple[Path, Path]:
		root = cls._TMP_ROOT / name
		turns = root / '\ua616/data/turns'
		turns.mkdir(parents=True, exist_ok=True)
		return (root, turns)
	# 2026-12-27 "Persist PreToolUse Issue-First receipts to eliminate TOCTOU drift": https://github.com/dmitry-ai/harness/issues/1031
	# @used-by :meth:`T68.t1()`
	# @used-by :meth:`T68.t3()`
	# @used-by :meth:`T68.t7()`
	@staticmethod
	def _cmd_ev(step: int, cmd: str, *, exit_code: int=0, is_failure: bool=False) -> dict:
		return {'cmd': cmd, 'kind': 'command', 'outcome': {'exit_code': exit_code, 'is_failure': is_failure}, 'step': step, 'sub_step': 0}
	# 2026-12-27 "Persist PreToolUse Issue-First receipts to eliminate TOCTOU drift": https://github.com/dmitry-ai/harness/issues/1031
	# @used-by :meth:`T68.t1()`
	# @used-by :meth:`T68.t10()`
	# @used-by :meth:`T68.t12()`
	# @used-by :meth:`T68.t13()`
	# @used-by :meth:`T68.t2()`
	# @used-by :meth:`T68.t3()`
	# @used-by :meth:`T68.t4()`
	# @used-by :meth:`T68.t6()`
	# @used-by :meth:`T68.t7()`
	# @used-by :meth:`T68.t8()`
	# @used-by :meth:`T68.t9()`
	@staticmethod
	def _db_ctx():
		return mock.patch.object(_warm_atp, '_ActiveTurnPointer__latest_user_step', staticmethod(lambda p: 1 if Path(p).is_file() else None))
	# 2026-12-27 "Persist PreToolUse Issue-First receipts to eliminate TOCTOU drift": https://github.com/dmitry-ai/harness/issues/1031
	# @used-by :meth:`T68.t1()`
	# @used-by :meth:`T68.t10()`
	# @used-by :meth:`T68.t2()`
	# @used-by :meth:`T68.t3()`
	# @used-by :meth:`T68.t4()`
	# @used-by :meth:`T68.t7()`
	# @used-by :meth:`T68.t8()`
	# @used-by :meth:`T68.t9()`
	# @used-by tests/61–80/68.py
	@classmethod
	def _pay(cls, root: Path, cid: str, tk: str, *, handoff_root: Path | None=None) -> dict:
		turns, be = (root / '\ua616/data/turns', root / 'ag')
		tp, db = (be / f'brain/{cid}/.system_generated/logs/transcript_full.jsonl', be / f'conversations/{cid}.db')
		db.parent.mkdir(parents=True, exist_ok=True)
		db.write_bytes(b'')
		doc = {'backend': str(be), 'canon_root': str(root), 'conversation_id': cid, 'native_start_step': 1, 'role': 'primary', 'schema_version': 1, 'state_sig': None, 't_path': str(tp), 'turn_key': tk, 'turns_dir': str(turns), **({} if None is handoff_root else {'handoff_target_root': str(handoff_root)})}
		(turns / f'{cid}-active-context.json').write_text(json.dumps(doc), encoding='utf-8')
		return {'conversationId': cid, 'cwd': str(root), 'transcriptPath': str(tp), 'turn_key': tk}
	# 2026-12-27 "Persist PreToolUse Issue-First receipts to eliminate TOCTOU drift": https://github.com/dmitry-ai/harness/issues/1031
	# @used-by :meth:`T68.t1()`
	# @used-by :meth:`T68.t10()`
	# @used-by :meth:`T68.t2()`
	# @used-by :meth:`T68.t3()`
	# @used-by :meth:`T68.t4()`
	# @used-by :meth:`T68.t5()`
	# @used-by :meth:`T68.t7()`
	# @used-by :meth:`T68.t8()`
	# @used-by :meth:`T68.t9()`
	# @used-by tests/61–80/68.py
	@staticmethod
	def _seed_git_repo(repo: Path, slug: str) -> None:
		(repo / '.git/refs/heads').mkdir(parents=True, exist_ok=True)
		(repo / '.git/HEAD').write_text('ref: refs/heads/main\n', encoding='utf-8')
		(repo / '.git/refs/heads/main').write_text('a' * 40 + '\n', encoding='utf-8')
		(repo / '.git/config').write_text(f'[core]\n\trepositoryformatversion = 0\n[remote "origin"]\n\turl = https://github.com/{slug}.git\n', encoding='utf-8')
# 2026-12-29
# "Pre-warm lazy imports in borderline T68 and T113 duration tests":
# https://github.com/dmitry-ai/harness/issues/1292
_t6_r, _t6_t = T68._case_dir('registry')
_t6_repo = _t6_r / 'repo'
T68._seed_git_repo(_t6_repo, 'acme/m2')
T68._T6_FIX = (_t6_r, _t6_t, _t6_repo, _t6_repo / 'app.py', T68._pay(_t6_r, '11111111-1111-1111-1111-111111111106', 'tk-reg'))
# 2026-12-28
# "Pre-seed module fixtures for remaining borderline duration tests":
# https://github.com/dmitry-ai/harness/issues/1138
_t12_r, _t12_t = T68._case_dir('wt_and_inits')
_t12_wt, _t12_cid = (_t12_r / '\ua616/data/worktrees/my-wt', '11111111-1111-1111-1111-111111111112')
T68._seed_git_repo(_t12_wt, 'acme/m2')
T68._T12_FIX = (_t12_r, _t12_t, _t12_wt, _t12_cid, T68._pay(_t12_r, _t12_cid, 'tk-wt'))
(_t13_pl, _t13_tl), (_t13_pt, _t13_tt) = (T68._case_dir('scope_l'), T68._case_dir('scope_t'))
_t13_st, _t13_c, _t13_s = (_t13_pt / 'stage', '11111111-1111-1111-1111-111111111113', '22222222-2222-2222-2222-222222222213')
T68._seed_git_repo(_t13_st, 'acme/m2')
_t13_fp, _t13_p = (_t13_st / 'a.py', T68._pay(_t13_pl, _t13_c, 'tk-cur', handoff_root=_t13_pt))
_t13_fp.write_text('x = 1\n', encoding='utf-8')
(_t13_tl / f'{_t13_s}-active-context.json').write_text('{"role":"child"}', encoding='utf-8')
(_t13_tt / 'execution-receipts.jsonl').write_text(json.dumps({'actor_conversation_id': _t13_c, 'conversation_id': _t13_c, 'kind': 'issue_first_pretool', 'resolved_targets': [], 'target_path': str(_t13_fp), 'tool': 'write_file', 'ts': '2026-12-27T01:00:00+00:00', 'turn_key': 'tk-old'}) + '\n', encoding='utf-8')
_t13_tp = Path(_t13_p['transcriptPath'])
_t13_tp.parent.mkdir(parents=True, exist_ok=True)
_t13_tp.write_text('\n'.join((json.dumps(r) for r in ({'content': 't2', 'created_at': '2026-12-27T02:00:00+00:00', 'step_index': 0, 'type': 'USER_INPUT'}, {'created_at': '2026-12-27T02:00:05+00:00', 'step_index': 1, 'tool_calls': [{'args': {'Content': 'x = 1', 'Path': str(_t13_fp)}, 'name': 'write_file'}], 'type': 'PLANNER_RESPONSE'}, {'content': 'ok', 'step_index': 2, 'type': 'GENERIC'}))) + '\n', encoding='utf-8')
T68._T13_FIX = (_t13_pl, _t13_tt, _t13_st, _t13_c, _t13_s, _t13_fp, _t13_p, _t13_tp)