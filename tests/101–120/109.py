# 2026-12-28 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest import mock
from Df.Harness.Command.ShellWriteTargetInspector import ShellWriteTargetInspector as _warm_swti
from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer as _warm_atp
from Df.Harness.Gate.HookWorkspaceLocator import HookWorkspaceLocator as _warm_hwl
from Df.Harness.Gate.RepoOwnershipSpecification import RepoOwnershipSpecification as _warm_ros
from Df.Harness.Git.RepoGate import RepoGate as _warm_rg
from Df.Harness.Issue.IssueFirstEvaluator import IssueFirstEvaluator as _warm_ife
from Df.Harness.Issue.IssueFirstPostToolReceipt import IssueFirstPostToolReceipt
from Df.Harness.Issue.IssueFirstPreToolEvaluator import IssueFirstPreToolEvaluator as _warm_ipe
from Df.Harness.Issue.IssueFirstPreToolReceipt import IssueFirstPreToolReceipt
from Df.Harness.Issue.IssueFirstReceiptReconciler import IssueFirstReceiptReconciler as _warm_irr
from Df.Harness.Issue.RepoInitExtractor import RepoInitExtractor as _warm_rie
from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
from Df.Harness.Receipt.ReceiptEventAdapter import ReceiptEventAdapter as _warm_rea
from Df.Harness.Tdd.CodeClassifier import CodeClassifier as _warm_cc
from Df.Harness.lib.completion_checks import dfh_issue_first_status
from agent_tools.path_registry import project_paths as _warm_pp
import atexit
import hashlib
import json
import os
import shutil
import tempfile
import time
import unittest
# 2026-12-28
# "Implement PostToolUse Git-delta Issue-First receipt reconciliation":
# https://github.com/dmitry-ai/harness/issues/1156
class T109(unittest.TestCase):
	_TMP_ROOT = Path(tempfile.mkdtemp(prefix='df_t109_')).resolve()
	_WARM = (_warm_atp.resolve_turn_context({'conversationId': 'conv-w', 'cwd': str(_TMP_ROOT)}), _warm_hwl.resolve_payload_workspace({'cwd': str(_TMP_ROOT)}), _warm_swti.concrete_write_targets('echo ok', cwd=_TMP_ROOT), _warm_rie(0, 'echo ok', (), cwd=_TMP_ROOT, require_success=False).extract(), _warm_ipe.resolve_target(_TMP_ROOT / 'w.py'), _warm_ife([]).evaluate(), _warm_pp(_TMP_ROOT), _warm_rg(_TMP_ROOT).is_issue_tracked(), _warm_ros.governed_origin_slug(_TMP_ROOT), _warm_cc(_TMP_ROOT / 'w.py').classify(), _warm_rea.receipt_actor({}), _warm_irr.pair_receipts((), (), None), dfh_issue_first_status(_TMP_ROOT, {'issue_first_events': []}), IssueFirstPostToolReceipt.merge_targets((), ()), IssueFirstPreToolReceipt.load_and_apply([], _TMP_ROOT, {'conversation_id': 'w', 'turn_key': 'w'}))
	atexit.register(shutil.rmtree, _TMP_ROOT, True)
	# 2026-12-28
	# "Implement PostToolUse Git-delta Issue-First receipt reconciliation":
	# https://github.com/dmitry-ai/harness/issues/1156
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		root, turns, repo = self._case('delta_kinds')
		(repo / 'dirty.py').write_text('v1\n', encoding='utf-8')
		(repo / 'keep.py').write_text('stay\n', encoding='utf-8')
		state = [b' M dirty.py\x00 M keep.py\x00']
		pay = self._pay(root, '11111111-1111-1111-1111-111111111201', 'tk-1', ('tc-1', 4))
		pay['cwd'] = str(repo)
		ctx = {'actor_cid': pay['conversationId'], 'cmd_sha': hashlib.sha256(b'python gen.py').hexdigest(), 'exec_cwd': repo, 'platform': 'antigravity', 'primary_cid': pay['conversationId'], 'tool': 'run_command', 'turn_key': 'tk-1', 'turns_dir': turns}
		with mock.patch.dict(os.environ, {'HARNESS_EXECUTION_RECEIPTS_DIR': str(turns)}):
			snap = IssueFirstPostToolReceipt.capture_pre_call_snapshot({'CommandLine': 'python gen.py'}, pay, ctx, status_fn=lambda _: (True, state[0]))
			self.assertIsNotNone(snap)
			(repo / 'dirty.py').write_text('v2\n', encoding='utf-8')
			(repo / 'new.py').write_text('n = 1\n', encoding='utf-8')
			(repo / 'ren dir').mkdir()
			(repo / 'ren dir/файл.py').write_text('u = 1\n', encoding='utf-8')
			state[0] = ' M dirty.py\x00 M keep.py\x00?? new.py\x00 D gone.py\x00R  ren dir/файл.py\x00old.py\x00'.encode('utf-8')
			rec = IssueFirstPostToolReceipt.record_post_tool_delta({'CommandLine': 'python gen.py'}, pay, ctx, status_fn=lambda _: (True, state[0]))
			self.assertTrue(rec['delta_captured'])
			self.assertEqual({'dirty.py', 'gone.py', 'new.py', 'ren dir/файл.py'}, {t['rel_path'] for t in rec['resolved_targets']})
			self.assertFalse(snap.exists())
	# 2026-12-28
	# "Implement PostToolUse Git-delta Issue-First receipt reconciliation":
	# https://github.com/dmitry-ai/harness/issues/1156
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		root, turns, repo = self._case('git_add_commit')
		(repo / 'a.py').write_text('same\n', encoding='utf-8')
		pay = self._pay(root, '11111111-1111-1111-1111-111111111202', 'tk-2', ('tc-add', 2))
		pay['cwd'] = str(repo)
		ctx = {'actor_cid': pay['conversationId'], 'cmd_sha': hashlib.sha256(b'git add a.py').hexdigest(), 'exec_cwd': repo, 'platform': 'antigravity', 'primary_cid': pay['conversationId'], 'tool': 'run_command', 'turn_key': 'tk-2', 'turns_dir': turns}
		with mock.patch.dict(os.environ, {'HARNESS_EXECUTION_RECEIPTS_DIR': str(turns)}):
			IssueFirstPostToolReceipt.capture_pre_call_snapshot({'CommandLine': 'git add a.py'}, pay, ctx, status_fn=lambda _: (True, b' M a.py\x00'))
			r_add = IssueFirstPostToolReceipt.record_post_tool_delta({'CommandLine': 'git add a.py'}, pay, ctx, status_fn=lambda _: (True, b'M  a.py\x00'))
			self.assertTrue(r_add['delta_captured'])
			self.assertEqual([], r_add['resolved_targets'])
			pay_c = self._pay(root, pay['conversationId'], 'tk-2', ('tc-commit', 3))
			pay_c['cwd'] = str(repo)
			IssueFirstPostToolReceipt.capture_pre_call_snapshot({'CommandLine': 'git commit -m x'}, pay_c, ctx, status_fn=lambda _: (True, b'M  a.py\x00'))
			r_com = IssueFirstPostToolReceipt.record_post_tool_delta({'CommandLine': 'git commit -m x'}, pay_c, ctx, status_fn=lambda _: (True, b''))
			self.assertTrue(r_com['delta_captured'])
			self.assertEqual([], r_com['resolved_targets'])
	# 2026-12-28
	# "Implement PostToolUse Git-delta Issue-First receipt reconciliation":
	# https://github.com/dmitry-ai/harness/issues/1156
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		root, turns, _ = self._case('v2_and_filters')
		v2_code, up_repo = (root / 'store', root / 'up')
		self._seed_git(v2_code, 'acme/core')
		self._seed_git(up_repo, 'magento/magento2')
		pay = self._pay(root, '11111111-1111-1111-1111-111111111203', 'tk-3', ('tc-v2', 5))
		pay['workspacePaths'] = [str(root), str(up_repo)]
		ctx = {'actor_cid': pay['conversationId'], 'cmd_sha': hashlib.sha256(b'python build.py').hexdigest(), 'exec_cwd': root, 'platform': 'antigravity', 'primary_cid': pay['conversationId'], 'tool': 'run_command', 'turn_key': 'tk-3', 'turns_dir': turns}
		seen: list[Path] = []
		st_fn = lambda rr: (seen.append(rr), (True, b'' if 1 == len(seen) else '?? ꘖ/data/tmp.py\x00?? notes.txt\x00?? scripts/gen.py\x00'.encode('utf-8')))[1]
		with mock.patch.dict(os.environ, {'HARNESS_EXECUTION_RECEIPTS_DIR': str(turns)}):
			IssueFirstPostToolReceipt.capture_pre_call_snapshot({'CommandLine': 'python build.py'}, pay, ctx, status_fn=st_fn)
			(v2_code / 'scripts').mkdir()
			(v2_code / 'scripts/gen.py').write_text('x = 1\n', encoding='utf-8')
			(v2_code / 'notes.txt').write_text('plain\n', encoding='utf-8')
			rec = IssueFirstPostToolReceipt.record_post_tool_delta({'CommandLine': 'python build.py'}, pay, ctx, status_fn=st_fn)
			self.assertTrue(rec['delta_captured'])
			self.assertEqual([v2_code.resolve(), v2_code.resolve()], seen)
			self.assertEqual(['scripts/gen.py'], [t['rel_path'] for t in rec['resolved_targets']])
	# 2026-12-28
	# "Implement PostToolUse Git-delta Issue-First receipt reconciliation":
	# https://github.com/dmitry-ai/harness/issues/1156
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		root, turns, repo = self._case('fail_closed_delta')
		cid, sha = ('11111111-1111-1111-1111-111111111204', hashlib.sha256(b'python x.py').hexdigest())
		pay = self._pay(root, cid, 'tk-4', ('tc-miss', 6))
		pay['cwd'] = str(repo)
		ctx = {'actor_cid': cid, 'cmd_sha': sha, 'exec_cwd': repo, 'platform': 'antigravity', 'primary_cid': cid, 'tool': 'run_command', 'turn_key': 'tk-4', 'turns_dir': turns}
		with mock.patch.dict(os.environ, {'HARNESS_EXECUTION_RECEIPTS_DIR': str(turns)}):
			r_miss = IssueFirstPostToolReceipt.record_post_tool_delta({'CommandLine': 'python x.py'}, pay, ctx, status_fn=lambda _: (True, b' M predirty.py\x00'))
			self.assertFalse(r_miss['delta_captured'])
			self.assertEqual([], r_miss['resolved_targets'])
			pay_tr = self._pay(root, cid, 'tk-4', ('tc-trunc', 7))
			pay_tr['cwd'] = str(repo)
			big = b''.join((f'?? f{i}.py\x00'.encode('utf-8') for i in range(IssueFirstPostToolReceipt.MAX_SNAPSHOT_ENTRIES + 2)))
			IssueFirstPostToolReceipt.capture_pre_call_snapshot({'CommandLine': 'python x.py'}, pay_tr, ctx, status_fn=lambda _: (True, big))
			r_tr = IssueFirstPostToolReceipt.record_post_tool_delta({'CommandLine': 'python x.py'}, pay_tr, ctx, status_fn=lambda _: (True, b''))
			self.assertFalse(r_tr['delta_captured'])
			evs = [{'cmd_sha256': sha, 'kind': 'code_write', 'path': str(repo / 'keep.py'), 'rel_path': 'keep.py', 'repo_root': str(repo), 'repo_slug': 'acme/m2', 'step': 6}]
			self.assertEqual(['keep.py'], [e['rel_path'] for e in IssueFirstPreToolReceipt.load_and_apply(evs, root, {'conversation_id': cid, 'turn_key': 'tk-4'})])
	# 2026-12-28
	# "Implement PostToolUse Git-delta Issue-First receipt reconciliation":
	# https://github.com/dmitry-ai/harness/issues/1156
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		root, turns, repo = self._case('live_vs_canary')
		cid = '11111111-1111-1111-1111-111111111205'
		pay_legacy = self._pay(root, cid, 'tk-5')
		pay_live = self._pay(root, cid, 'tk-5', ('tc-live', 9))
		pay_live['workspacePaths'] = [str(root), str(repo)]
		calls: list[Path] = []
		with mock.patch.dict(os.environ, {'HARNESS_EXECUTION_RECEIPTS_DIR': str(turns)}), mock.patch.object(IssueFirstPostToolReceipt, '_IssueFirstPostToolReceipt__run_git_status', side_effect=lambda rr: (calls.append(rr), (True, b''))[1]), _warm_atp.scoped_turn_context(), self._db_ctx():
			self.assertIsNone(IssueFirstPreToolReceipt.record_allowed_call('run_command', {'CommandLine': 'python gen.py'}, pay_legacy, {'decision': 'allow'}))
			self.assertEqual([], calls)
			self.assertIsNone(IssueFirstPreToolReceipt.record_allowed_call('run_command', {'CommandLine': 'python gen.py'}, pay_live, {'decision': 'allow'}))
			self.assertEqual([repo.resolve()], calls)
			w_rec = IssueFirstPreToolReceipt.record_allowed_call('write_file', {'Content': 'a = 1', 'Path': str(repo / 'w.py')}, pay_live, {'decision': 'allow'})
			self.assertEqual(('tc-live', 9), (w_rec['tool_call_id'], w_rec['step_idx']))
	# 2026-12-28
	# "Implement PostToolUse Git-delta Issue-First receipt reconciliation":
	# https://github.com/dmitry-ai/harness/issues/1156
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		root, turns, repo = self._case('indirect_emit')
		cid = '11111111-1111-1111-1111-111111111206'
		pay = self._pay(root, cid, 'tk-6', ('tc-ind', 11))
		pay['workspacePaths'] = [str(root), str(repo)]
		state = [b'']
		with mock.patch.dict(os.environ, {'HARNESS_EXECUTION_RECEIPTS_DIR': str(turns)}), mock.patch.object(IssueFirstPostToolReceipt, '_IssueFirstPostToolReceipt__run_git_status', side_effect=lambda _: (True, state[0])), _warm_atp.scoped_turn_context(), self._db_ctx():
			IssueFirstPreToolReceipt.record_allowed_call('run_command', {'CommandLine': 'python build.py'}, pay, {'decision': 'allow'})
			(repo / 'gen.py').write_text('ok = 1\n', encoding='utf-8')
			state[0] = b'?? gen.py\x00'
			rec = IssueFirstPreToolReceipt.record_post_tool_call('run_command', {'CommandLine': 'python build.py'}, pay)
			self.assertTrue(rec['delta_captured'])
			out = IssueFirstPreToolReceipt.load_and_apply([], root, {'conversation_id': cid, 'turn_key': 'tk-6'})
			self.assertEqual([(11, 'gen.py', True)], [(e['step'], e['rel_path'], e['from_receipt']) for e in out])
	# 2026-12-28
	# "Implement PostToolUse Git-delta Issue-First receipt reconciliation":
	# https://github.com/dmitry-ai/harness/issues/1156
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		root, turns, repo = self._case('pair_union')
		cid, sha = ('11111111-1111-1111-1111-111111111207', hashlib.sha256(b'cmd').hexdigest())
		t_a = {'classification': 'production', 'path': str(repo / 'a.py'), 'rel_path': 'a.py', 'repo_root': str(repo), 'repo_slug': 'acme/m2'}
		t_b = {'classification': 'production', 'path': str(repo / 'b.py'), 'rel_path': 'b.py', 'repo_root': str(repo), 'repo_slug': 'acme/m2'}
		recs = [
			{'actor_conversation_id': cid, 'command_sha256': sha, 'conversation_id': cid, 'kind': 'issue_first_pretool', 'resolved_targets': [t_a], 'step_idx': 5, 'tool': 'run_command', 'tool_call_id': 'tc-u1', 'ts': '2026-12-28T01:00:00+00:00', 'turn_key': 'tk-7'},
			{'actor_conversation_id': cid, 'command_sha256': sha, 'conversation_id': cid, 'delta_captured': True, 'kind': 'issue_first_posttool', 'resolved_targets': [t_a, t_b], 'step_idx': 5, 'tool': 'run_command', 'tool_call_id': 'tc-u1', 'ts': '2026-12-28T01:00:01+00:00', 'turn_key': 'tk-7'},
		]
		(turns / 'execution-receipts.jsonl').write_text('\n'.join((json.dumps(r) for r in recs)) + '\n', encoding='utf-8')
		with mock.patch.dict(os.environ, {'HARNESS_EXECUTION_RECEIPTS_DIR': str(turns)}):
			out = IssueFirstPreToolReceipt.load_and_apply([], root, {'conversation_id': cid, 'turn_key': 'tk-7'})
			self.assertEqual([(5, 'a.py'), (5, 'b.py')], [(e['step'], e['rel_path']) for e in out])
	# 2026-12-28
	# "Implement PostToolUse Git-delta Issue-First receipt reconciliation":
	# https://github.com/dmitry-ai/harness/issues/1156
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		root, turns, repo = self._case('toctou_suppress')
		cid, s_orig, s_rw = ('11111111-1111-1111-1111-111111111208', hashlib.sha256(b'orig').hexdigest(), hashlib.sha256(b'rewritten').hexdigest())
		recs = [{'actor_conversation_id': cid, 'command_sha256': s_rw, 'conversation_id': cid, 'delta_captured': True, 'kind': 'issue_first_posttool', 'resolved_targets': [], 'step_idx': 3, 'tool': 'run_command', 'tool_call_id': 'tc-3', 'ts': '2026-12-28T01:00:01+00:00', 'turn_key': 'tk-8'}]
		(turns / 'execution-receipts.jsonl').write_text(json.dumps(recs[0]) + '\n', encoding='utf-8')
		evs = [
			{'cmd_sha256': s_orig, 'kind': 'code_write', 'path': str(repo / 'stale1.py'), 'rel_path': 'stale1.py', 'repo_root': str(repo), 'repo_slug': 'acme/m2', 'step': 3},
			{'cmd_sha256': hashlib.sha256(b'split').hexdigest(), 'kind': 'code_write', 'path': str(repo / 'stale2.py'), 'rel_path': 'stale2.py', 'repo_root': str(repo), 'repo_slug': 'acme/m2', 'step': 3},
			{'kind': 'code_write', 'path': str(repo / 'patch.py'), 'rel_path': 'patch.py', 'repo_root': str(repo), 'repo_slug': 'acme/m2', 'step': 3, 'tool': 'apply_patch'},
			{'cmd_sha256': s_orig, 'kind': 'code_write', 'path': str(repo / 'uncovered.py'), 'rel_path': 'uncovered.py', 'repo_root': str(repo), 'repo_slug': 'acme/m2', 'step': 4},
		]
		turn = {'conversation_id': cid, 'tdd_events': [{'cmd': 'orig', 'kind': 'command', 'outcome': {'exit_code': 0, 'is_failure': False}, 'step': 3}], 'turn_key': 'tk-8'}
		with mock.patch.dict(os.environ, {'HARNESS_EXECUTION_RECEIPTS_DIR': str(turns)}):
			self.assertEqual(['patch.py', 'uncovered.py'], [e['rel_path'] for e in IssueFirstPreToolReceipt.load_and_apply(evs, root, turn)])
	# 2026-12-28
	# "Implement PostToolUse Git-delta Issue-First receipt reconciliation":
	# https://github.com/dmitry-ai/harness/issues/1156
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		root, turns, repo = self._case('step_iso_prune')
		cid, sub, sha = ('11111111-1111-1111-1111-111111111209', '22222222-2222-2222-2222-222222222209', hashlib.sha256(b'same').hexdigest())
		sdir = turns / IssueFirstPostToolReceipt.SNAPSHOT_DIR
		sdir.mkdir(parents=True, exist_ok=True)
		old_f = sdir / 'stale.json'
		old_f.write_text('{}', encoding='utf-8')
		# 2027-01-02
		# "Remove STALE_SECONDS TTL from IssueFirstPostToolReceipt and route V3 snapshots (Slice S6)":
		# https://github.com/dmitry-ai/harness/issues/1686
		old_t = time.time() - 7200.0
		os.utime(old_f, (old_t, old_t))
		pay = self._pay(root, cid, 'tk-9', ('tc-p', 2))
		pay['cwd'] = str(repo)
		ctx = {'actor_cid': cid, 'cmd_sha': sha, 'exec_cwd': repo, 'platform': 'antigravity', 'primary_cid': cid, 'tool': 'run_command', 'turn_key': 'tk-9', 'turns_dir': turns}
		with mock.patch.dict(os.environ, {'HARNESS_EXECUTION_RECEIPTS_DIR': str(turns)}):
			IssueFirstPostToolReceipt.capture_pre_call_snapshot({'CommandLine': 'same'}, pay, ctx, status_fn=lambda _: (True, b''))
			self.assertTrue(old_f.exists())
			recs = [{'actor_conversation_id': cid, 'command_sha256': sha, 'conversation_id': cid, 'delta_captured': True, 'kind': 'issue_first_posttool', 'resolved_targets': [], 'step_idx': 5, 'tool': 'run_command', 'ts': '2026-12-28T01:00:01+00:00', 'turn_key': 'tk-9'}]
			(turns / 'execution-receipts.jsonl').write_text(json.dumps(recs[0]) + '\n', encoding='utf-8')
			evs = [{'cmd_sha256': sha, 'kind': 'code_write', 'path': str(repo / 'step8.py'), 'rel_path': 'step8.py', 'repo_root': str(repo), 'repo_slug': 'acme/m2', 'step': 8}, {'cmd_sha256': sha, 'kind': 'code_write', 'path': str(repo / 'sub5.py'), 'rel_path': 'sub5.py', 'repo_root': str(repo), 'repo_slug': 'acme/m2', 'step': 5, 'subagent_id': sub}]
			self.assertEqual(['step8.py', 'sub5.py'], [e['rel_path'] for e in IssueFirstPreToolReceipt.load_and_apply(evs, root, {'conversation_id': cid, 'turn_key': 'tk-9'})])
	# 2026-12-28
	# "Implement PostToolUse Git-delta Issue-First receipt reconciliation":
	# https://github.com/dmitry-ai/harness/issues/1156
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		root, turns, repo = self._case('e2e_status')
		cid = '11111111-1111-1111-1111-111111111210'
		pay = self._pay(root, cid, 'tk-10', ('tc-e2e', 10))
		pay['workspacePaths'] = [str(root), str(repo)]
		state = [b'']
		with mock.patch.dict(os.environ, {'HARNESS_EXECUTION_RECEIPTS_DIR': str(turns)}), mock.patch.object(IssueFirstPostToolReceipt, '_IssueFirstPostToolReceipt__run_git_status', side_effect=lambda _: (True, state[0])), _warm_atp.scoped_turn_context(), self._db_ctx():
			IssueFirstPreToolReceipt.record_allowed_call('run_command', {'CommandLine': 'python gen.py'}, pay, {'decision': 'allow'})
			(repo / 'out.py').write_text('x = 1\n', encoding='utf-8')
			state[0] = b'?? out.py\x00'
			IssueFirstPreToolReceipt.record_post_tool_call('run_command', {'CommandLine': 'python gen.py'}, pay)
			turn_bad = {'conversation_id': cid, 'issue_first_events': [], 'start_step': 1, 'turn_key': 'tk-10'}
			self.assertFalse(dfh_issue_first_status(root, turn_bad, conversation_id=cid, turn_key='tk-10')['verified'])
			turn_ok = {**turn_bad, 'issue_first_events': [{'action': 'create', 'kind': 'issue_action', 'number': 9, 'repo': 'acme/m2', 'state': 'open', 'step': 2, 'url': 'https://github.com/acme/m2/issues/9'}]}
			self.assertTrue(dfh_issue_first_status(root, turn_ok, conversation_id=cid, turn_key='tk-10')['verified'])
			self.assertEqual(1, len(ExecutionReceiptRepository.query(kind=IssueFirstPostToolReceipt.RECEIPT_KIND, conversation_id=cid, turn_key='tk-10')))
	# 2026-12-28
	# "Implement PostToolUse Git-delta Issue-First receipt reconciliation":
	# https://github.com/dmitry-ai/harness/issues/1156
	# @used-by :mod:`unittest`
	def t11(self) -> None:
		root, turns, _ = self._case('v2_tracked')
		v2_code = root / 'Ⰿ/≻/♕/⛯'
		self._seed_git(v2_code, 'acme/core')
		pay = self._pay(root, '11111111-1111-1111-1111-111111111211', 'tk-11', ('tc-v2t', 5))
		ctx = {'actor_cid': pay['conversationId'], 'cmd_sha': hashlib.sha256(b'python build.py').hexdigest(), 'exec_cwd': root, 'platform': 'antigravity', 'primary_cid': pay['conversationId'], 'tool': 'run_command', 'turn_key': 'tk-11', 'turns_dir': turns}
		seen: list[Path] = []
		st_fn = lambda rr: (seen.append(rr), (True, b'' if 1 == len(seen) else '?? ꘖ/data/tmp.py\x00?? notes.txt\x00?? scripts/gen.py\x00'.encode('utf-8')))[1]
		with mock.patch.dict(os.environ, {'HARNESS_EXECUTION_RECEIPTS_DIR': str(turns)}):
			IssueFirstPostToolReceipt.capture_pre_call_snapshot({'CommandLine': 'python build.py'}, pay, ctx, status_fn=st_fn)
			(v2_code / 'scripts').mkdir()
			(v2_code / 'scripts/gen.py').write_text('x = 1\n', encoding='utf-8')
			(v2_code / 'notes.txt').write_text('plain\n', encoding='utf-8')
			rec = IssueFirstPostToolReceipt.record_post_tool_delta({'CommandLine': 'python build.py'}, pay, ctx, status_fn=st_fn)
			self.assertTrue(rec['delta_captured'])
			self.assertEqual([v2_code.resolve(), v2_code.resolve()], seen)
			self.assertEqual(['notes.txt', 'scripts/gen.py'], [t['rel_path'] for t in rec['resolved_targets']])
	# 2026-12-28
	# "Implement PostToolUse Git-delta Issue-First receipt reconciliation":
	# https://github.com/dmitry-ai/harness/issues/1156
	# @used-by :mod:`unittest`
	def t12(self) -> None:
		root, turns, _ = self._case('cd_ghost_partial')
		sub_r, cid = (root / 'sub_repo', '11111111-1111-1111-1111-111111111212')
		self._seed_git(sub_r, 'acme/sub')
		pay = self._pay(root, cid, 'tk-12', ('tc-cd', 7))
		pay['workspacePaths'] = str(root)
		ctx = {'actor_cid': cid, 'cmd_sha': hashlib.sha256(b'cd sub_repo && python gen.py').hexdigest(), 'exec_cwd': root, 'platform': 'antigravity', 'primary_cid': cid, 'tool': 'run_command', 'turn_key': 'tk-12', 'turns_dir': turns}
		state = [b'']
		with mock.patch.dict(os.environ, {'HARNESS_EXECUTION_RECEIPTS_DIR': str(turns)}):
			IssueFirstPostToolReceipt.capture_pre_call_snapshot({'CommandLine': 'cd sub_repo && python gen.py'}, pay, ctx, status_fn=lambda _: (True, state[0]))
			(sub_r / 'x.py').write_text('x = 1\n', encoding='utf-8')
			state[0] = b'?? x.py\x00'
			rec = IssueFirstPostToolReceipt.record_post_tool_delta({'CommandLine': 'cd sub_repo && python gen.py'}, pay, ctx, status_fn=lambda _: (True, state[0]))
			self.assertEqual(['x.py'], [t['rel_path'] for t in rec['resolved_targets']])
			ghost = {'actor_conversation_id': cid, 'conversation_id': cid, 'kind': 'issue_first_pretool', 'resolved_targets': [{'classification': 'production', 'path': str(sub_r / 'ghost.py'), 'rel_path': 'ghost.py', 'repo_root': str(sub_r), 'repo_slug': 'acme/sub'}], 'step_idx': 2, 'target_path': str(sub_r / 'ghost.py'), 'tool': 'write_file', 'ts': '2026-12-28T01:00:00+00:00', 'turn_key': 'tk-g'}
			part = {'actor_conversation_id': cid, 'command_sha256': ctx['cmd_sha'], 'conversation_id': cid, 'delta_captured': False, 'kind': 'issue_first_posttool', 'resolved_targets': [{'classification': 'production', 'path': str(sub_r / 'p1.py'), 'rel_path': 'p1.py', 'repo_root': str(sub_r), 'repo_slug': 'acme/sub'}], 'step_idx': 7, 'tool': 'run_command', 'ts': '2026-12-28T01:00:02+00:00', 'turn_key': 'tk-g'}
			(turns / 'execution-receipts.jsonl').write_text(json.dumps(ghost) + '\n' + json.dumps(part) + '\n', encoding='utf-8')
			evs = [{'cmd_sha256': ctx['cmd_sha'], 'kind': 'code_write', 'path': str(sub_r / 'p2.py'), 'rel_path': 'p2.py', 'repo_root': str(sub_r), 'repo_slug': 'acme/sub', 'step': 7}]
			self.assertEqual(['p2.py', 'p1.py'], [e['rel_path'] for e in IssueFirstPreToolReceipt.load_and_apply(evs, root, {'conversation_id': cid, 'turn_key': 'tk-g'})])
	# 2026-12-28
	# "Implement PostToolUse Git-delta Issue-First receipt reconciliation":
	# https://github.com/dmitry-ai/harness/issues/1156
	# @used-by :mod:`unittest`
	def t13(self) -> None:
		root, turns, repo = self._case('sub_and_failed')
		cid, sub, s_sub, s_fail = ('11111111-1111-1111-1111-111111111213', '22222222-2222-2222-2222-222222222213', hashlib.sha256(b'sub_gen').hexdigest(), hashlib.sha256(b'fail_cmd').hexdigest())
		t_sub = {'classification': 'production', 'path': str(repo / 'sub.py'), 'rel_path': 'sub.py', 'repo_root': str(repo), 'repo_slug': 'acme/m2'}
		t_fail = {'classification': 'production', 'path': str(repo / 'fail.py'), 'rel_path': 'fail.py', 'repo_root': str(repo), 'repo_slug': 'acme/m2'}
		recs = [{'actor_conversation_id': sub, 'command_sha256': s_sub, 'conversation_id': cid, 'delta_captured': True, 'kind': 'issue_first_posttool', 'resolved_targets': [t_sub], 'step_idx': 2, 'tool': 'run_command', 'tool_call_id': 'tc-s', 'ts': '2026-12-28T01:00:01+00:00', 'turn_key': 'tk-13'}, {'actor_conversation_id': sub, 'conversation_id': cid, 'kind': 'issue_first_pretool', 'resolved_targets': [], 'step_idx': 3, 'target_path': str(repo / 'w.py'), 'tool': 'write_file', 'ts': '2026-12-28T01:00:02+00:00', 'turn_key': 'tk-13'}, {'actor_conversation_id': cid, 'command_sha256': s_fail, 'conversation_id': cid, 'kind': 'issue_first_pretool', 'resolved_targets': [t_fail], 'step_idx': 12, 'tool': 'run_command', 'tool_call_id': 'tc-f', 'ts': '2026-12-28T01:00:03+00:00', 'turn_key': 'tk-13'}, {'actor_conversation_id': cid, 'captured_repos': [repo.as_posix().lower()], 'command_sha256': s_fail, 'conversation_id': cid, 'delta_captured': True, 'kind': 'issue_first_posttool', 'resolved_targets': [], 'step_idx': 12, 'tool': 'run_command', 'tool_call_id': 'tc-f', 'ts': '2026-12-28T01:00:04+00:00', 'turn_key': 'tk-13'}]
		(turns / 'execution-receipts.jsonl').write_text('\n'.join((json.dumps(r) for r in recs)) + '\n', encoding='utf-8')
		evs = [{'kind': 'code_write', 'path': str(repo / 'w.py'), 'rel_path': 'w.py', 'repo_root': str(repo), 'repo_slug': 'acme/m2', 'step': 50, 'subagent_id': sub, 'tool': 'write_file'}]
		turn = {'conversation_id': cid, 'tdd_events': [{'cmd': 'sub_gen', 'kind': 'command', 'outcome': {'exit_code': 0, 'is_failure': False}, 'step': 50, 'subagent_id': sub}, {'cmd': 'fail_cmd', 'kind': 'command', 'outcome': {'exit_code': 1, 'is_failure': True}, 'step': 12}], 'turn_key': 'tk-13'}
		with mock.patch.dict(os.environ, {'HARNESS_EXECUTION_RECEIPTS_DIR': str(turns)}):
			self.assertEqual([(50, 'sub.py', sub)], [(e['step'], e['rel_path'], e.get('subagent_id')) for e in IssueFirstPreToolReceipt.load_and_apply(evs, root, turn)])
	# 2026-12-28
	# "Implement PostToolUse Git-delta Issue-First receipt reconciliation":
	# https://github.com/dmitry-ai/harness/issues/1156
	# @used-by :mod:`unittest`
	def t14(self) -> None:
		root, turns, repo = self._case('patch_and_auth')
		cid, s1, s2 = ('11111111-1111-1111-1111-111111111214', hashlib.sha256(b'c1').hexdigest(), hashlib.sha256(b'c2').hexdigest())
		recs = [{'actor_conversation_id': cid, 'conversation_id': cid, 'kind': 'issue_first_pretool', 'resolved_targets': [], 'step_idx': 6, 'target_path': str(repo / 'p.py'), 'tool': 'write_file', 'ts': '2026-12-28T01:00:00+00:00', 'turn_key': 'tk-14'}, {'actor_conversation_id': cid, 'command_sha256': s1, 'conversation_id': cid, 'delta_captured': True, 'kind': 'issue_first_posttool', 'resolved_targets': [], 'step_idx': 6, 'tool': 'run_command', 'tool_call_id': 'tc-1', 'ts': '2026-12-28T01:00:01+00:00', 'turn_key': 'tk-14'}]
		(turns / 'execution-receipts.jsonl').write_text('\n'.join((json.dumps(r) for r in recs)) + '\n', encoding='utf-8')
		evs = [{'kind': 'code_write', 'path': str(repo / 'p.py'), 'rel_path': 'p.py', 'repo_root': str(repo), 'repo_slug': 'acme/m2', 'step': 6, 'tool': 'apply_patch'}, {'cmd_sha256': s2, 'kind': 'code_write', 'path': str(repo / 'par.py'), 'rel_path': 'par.py', 'repo_root': str(repo), 'repo_slug': 'acme/m2', 'step': 6}]
		with mock.patch.dict(os.environ, {'HARNESS_EXECUTION_RECEIPTS_DIR': str(turns)}):
			self.assertEqual(['p.py', 'par.py'], [e['rel_path'] for e in IssueFirstPreToolReceipt.load_and_apply(evs, root, {'conversation_id': cid, 'turn_key': 'tk-14'})])
			with mock.patch.object(IssueFirstPostToolReceipt, 'record_post_tool_delta', side_effect=AssertionError('must skip')):
				self.assertIsNone(IssueFirstPreToolReceipt.record_post_tool_call('run_command', {'CommandLine': 'echo hi'}, {'cwd': str(repo)}))
	# 2026-12-28
	# "Implement PostToolUse Git-delta Issue-First receipt reconciliation":
	# https://github.com/dmitry-ai/harness/issues/1156
	# @used-by :mod:`unittest`
	def t15(self) -> None:
		root, turns, r0 = self._case('seed_taint_git')
		sub, cid = (root / 'sub_new', '11111111-1111-1111-1111-111111111215')
		self._seed_git(sub, 'acme/sub')
		pay, pay_t, pay_m = (self._pay(root, cid, 'tk-15', ('tc-new', 4)), self._pay(root, cid, 'tk-15', ('tc-taint', 5)), {**self._pay(root, cid, 'tk-15', ('tc-max', 6)), 'workspacePaths': [str(r0), str(sub)]})
		ctx = {'actor_cid': cid, 'cmd_sha': 'a', 'exec_cwd': root, 'extra_roots': [sub / 'newdir/new.py'], 'platform': 'antigravity', 'primary_cid': cid, 'tool': 'run_command', 'turn_key': 'tk-15', 'turns_dir': turns}
		with mock.patch.dict(os.environ, {'HARNESS_EXECUTION_RECEIPTS_DIR': str(turns)}):
			IssueFirstPostToolReceipt.capture_pre_call_snapshot({'CommandLine': 'python gen.py'}, pay, ctx, status_fn=lambda _: (True, b''))
			rec = IssueFirstPostToolReceipt.record_post_tool_delta({'CommandLine': 'python gen.py'}, pay, ctx, status_fn=lambda _: (True, b'R  notes.txt\x00src/moved.py\x00'))
			IssueFirstPostToolReceipt.capture_pre_call_snapshot({'CommandLine': 'cd $D && python gen.py'}, pay_t, ctx, status_fn=lambda _: (True, b''))
			r_t = IssueFirstPostToolReceipt.record_post_tool_delta({'CommandLine': 'cd $D && python gen.py'}, pay_t, ctx, status_fn=lambda _: (True, b''))
			with mock.patch.object(IssueFirstPostToolReceipt, 'MAX_REPOS', 1):
				IssueFirstPostToolReceipt.capture_pre_call_snapshot({'CommandLine': 'python gen.py'}, pay_m, ctx, status_fn=lambda _: (True, b''))
			r_m = IssueFirstPostToolReceipt.record_post_tool_delta({'CommandLine': 'python gen.py'}, pay_m, ctx, status_fn=lambda _: (True, b''))
			seen: list[tuple[list[str], dict]] = []
			with mock.patch('Df.Core.Git.SystemGitResolver.SystemGitResolver.resolve', return_value='/usr/bin/sysgit'), mock.patch('Df.Harness.Issue.IssueFirstPostToolReceipt.subprocess.run', side_effect=lambda cmd, **kw: (seen.append((cmd, kw.get('env') or {})), mock.Mock(returncode=0, stdout=b''))[1]):
				self.assertEqual((True, b''), IssueFirstPostToolReceipt._IssueFirstPostToolReceipt__run_git_status(sub))
		self.assertTrue(rec['delta_captured'] and ['src/moved.py'] == [t['rel_path'] for t in rec['resolved_targets']] and (not r_t['delta_captured']) and (not r_m['delta_captured']) and '/usr/bin/sysgit' == seen[0][0][0] and '0' == seen[0][1].get('GIT_OPTIONAL_LOCKS'))
	# 2026-12-28
	# "Implement PostToolUse Git-delta Issue-First receipt reconciliation":
	# https://github.com/dmitry-ai/harness/issues/1156
	# @used-by :mod:`unittest`
	def t16(self) -> None:
		(root, turns, repo), cid, s1, s2, s3 = (self._case('f2_f7_guard'), '11111111-1111-1111-1111-111111111216', hashlib.sha256(b'pair_ext').hexdigest(), hashlib.sha256(b'retry_cmd').hexdigest(), hashlib.sha256(b'fail_part').hexdigest())
		(turns / 'execution-receipts.jsonl').write_text('\n'.join((json.dumps(r) for r in [{'actor_conversation_id': cid, 'command_sha256': s1, 'conversation_id': cid, 'kind': 'issue_first_pretool', 'resolved_targets': [{'classification': 'production', 'path': str(root / 'repo2/ext.py'), 'rel_path': 'ext.py', 'repo_root': str(root / 'repo2'), 'repo_slug': 'acme/r2'}, {'classification': 'production', 'path': str(repo / 'post.py'), 'rel_path': 'post.py', 'repo_root': str(repo), 'repo_slug': 'acme/m2'}], 'step_idx': 4, 'tool': 'run_command', 'tool_call_id': 'tc-e1', 'ts': '2026-12-28T01:00:00+00:00', 'turn_key': 'tk-16'}, {'actor_conversation_id': cid, 'captured_repos': [repo.as_posix().lower()], 'command_sha256': s1, 'conversation_id': cid, 'delta_captured': True, 'kind': 'issue_first_posttool', 'resolved_targets': [{'classification': 'production', 'path': str(repo / 'post.py'), 'rel_path': 'post.py', 'repo_root': str(repo), 'repo_slug': 'acme/m2'}], 'step_idx': 4, 'tool': 'run_command', 'tool_call_id': 'tc-e1', 'ts': '2026-12-28T01:00:01+00:00', 'turn_key': 'tk-16'}, {'actor_conversation_id': cid, 'command_sha256': s1, 'conversation_id': cid, 'kind': 'issue_first_pretool', 'resolved_targets': [{'classification': 'production', 'path': str(repo / 'ghost4.py'), 'rel_path': 'ghost4.py', 'repo_root': str(repo), 'repo_slug': 'acme/m2'}], 'step_idx': 4, 'tool': 'run_command', 'tool_call_id': 'tc-e2', 'ts': '2026-12-28T01:00:02+00:00', 'turn_key': 'tk-16'}, {'actor_conversation_id': cid, 'command_sha256': s1, 'conversation_id': cid, 'delta_captured': False, 'kind': 'issue_first_posttool', 'resolved_targets': [], 'step_idx': 4, 'tool': 'run_command', 'tool_call_id': 'tc-e2', 'ts': '2026-12-28T01:00:03+00:00', 'turn_key': 'tk-16'}, {'actor_conversation_id': cid, 'command_sha256': s2, 'conversation_id': cid, 'delta_captured': True, 'kind': 'issue_first_posttool', 'resolved_targets': [], 'step_idx': 3, 'tool': 'run_command', 'tool_call_id': 'tc-r3', 'ts': '2026-12-28T01:00:04+00:00', 'turn_key': 'tk-16'}, {'actor_conversation_id': cid, 'command_sha256': s2, 'conversation_id': cid, 'kind': 'issue_first_pretool', 'resolved_targets': [{'classification': 'production', 'path': str(repo / 'ghost7.py'), 'rel_path': 'ghost7.py', 'repo_root': str(repo), 'repo_slug': 'acme/m2'}], 'step_idx': 7, 'tool': 'run_command', 'tool_call_id': 'tc-r7', 'ts': '2026-12-28T01:00:05+00:00', 'turn_key': 'tk-16'}, {'actor_conversation_id': cid, 'command_sha256': s2, 'conversation_id': cid, 'delta_captured': False, 'kind': 'issue_first_posttool', 'resolved_targets': [], 'step_idx': 7, 'tool': 'run_command', 'tool_call_id': 'tc-r7', 'ts': '2026-12-28T01:00:06+00:00', 'turn_key': 'tk-16'}, {'actor_conversation_id': cid, 'command_sha256': s3, 'conversation_id': cid, 'kind': 'issue_first_pretool', 'resolved_targets': [{'classification': 'production', 'path': str(root / 'repo2/fail_ext.py'), 'rel_path': 'fail_ext.py', 'repo_root': str(root / 'repo2'), 'repo_slug': 'acme/r2'}], 'step_idx': 8, 'tool': 'run_command', 'tool_call_id': 'tc-f8', 'ts': '2026-12-28T01:00:07+00:00', 'turn_key': 'tk-16'}, {'actor_conversation_id': cid, 'captured_repos': [repo.as_posix().lower()], 'command_sha256': s3, 'conversation_id': cid, 'delta_captured': True, 'kind': 'issue_first_posttool', 'resolved_targets': [{'classification': 'production', 'path': str(repo / 'fail_disk.py'), 'rel_path': 'fail_disk.py', 'repo_root': str(repo), 'repo_slug': 'acme/m2'}], 'step_idx': 8, 'tool': 'run_command', 'tool_call_id': 'tc-f8', 'ts': '2026-12-28T01:00:08+00:00', 'turn_key': 'tk-16'}])) + '\n', encoding='utf-8')
		with mock.patch.dict(os.environ, {'HARNESS_EXECUTION_RECEIPTS_DIR': str(turns)}):
			self.assertEqual([(4, 'ext.py'), (4, 'post.py'), (8, 'fail_disk.py')], [(e['step'], e['rel_path']) for e in IssueFirstPreToolReceipt.load_and_apply([], root, {'conversation_id': cid, 'tdd_events': [{'cmd': 'pair_ext', 'kind': 'command', 'outcome': {'exit_code': 0, 'is_failure': False}, 'step': 4}, {'cmd': 'pair_ext', 'kind': 'command', 'outcome': {'exit_code': 1, 'is_failure': True}, 'step': 4}, {'cmd': 'retry_cmd', 'kind': 'command', 'outcome': {'exit_code': 0, 'is_failure': False}, 'step': 3}, {'cmd': 'retry_cmd', 'kind': 'command', 'outcome': {'exit_code': 1, 'is_failure': True}, 'step': 7}, {'cmd': 'fail_part', 'kind': 'command', 'outcome': {'exit_code': 1, 'is_failure': True}, 'step': 8}], 'turn_key': 'tk-16'})])
	# 2026-12-28
	# "Implement PostToolUse Git-delta Issue-First receipt reconciliation":
	# https://github.com/dmitry-ai/harness/issues/1156
	# @used-by :meth:`T109.t1()`
	# @used-by :meth:`T109.t10()`
	# @used-by :meth:`T109.t11()`
	# @used-by :meth:`T109.t12()`
	# @used-by :meth:`T109.t13()`
	# @used-by :meth:`T109.t14()`
	# @used-by :meth:`T109.t15()`
	# @used-by :meth:`T109.t16()`
	# @used-by :meth:`T109.t2()`
	# @used-by :meth:`T109.t3()`
	# @used-by :meth:`T109.t4()`
	# @used-by :meth:`T109.t5()`
	# @used-by :meth:`T109.t6()`
	# @used-by :meth:`T109.t7()`
	# @used-by :meth:`T109.t8()`
	# @used-by :meth:`T109.t9()`
	@classmethod
	def _case(cls, name: str) -> tuple[Path, Path, Path]:
		root = cls._TMP_ROOT / name
		turns, repo = (root / 'ꘖ/data/turns', root / 'repo')
		turns.mkdir(parents=True, exist_ok=True)
		cls._seed_git(repo, 'acme/m2')
		return (root, turns, repo)
	# 2026-12-28
	# "Implement PostToolUse Git-delta Issue-First receipt reconciliation":
	# https://github.com/dmitry-ai/harness/issues/1156
	# @used-by :meth:`T109.t10()`
	# @used-by :meth:`T109.t5()`
	# @used-by :meth:`T109.t6()`
	@staticmethod
	def _db_ctx():
		return mock.patch.object(_warm_atp, '_ActiveTurnPointer__latest_user_step', staticmethod(lambda p: 1 if Path(p).is_file() else None))
	# 2026-12-28
	# "Implement PostToolUse Git-delta Issue-First receipt reconciliation":
	# https://github.com/dmitry-ai/harness/issues/1156
	# @used-by :meth:`T109.t1()`
	# @used-by :meth:`T109.t10()`
	# @used-by :meth:`T109.t11()`
	# @used-by :meth:`T109.t12()`
	# @used-by :meth:`T109.t15()`
	# @used-by :meth:`T109.t2()`
	# @used-by :meth:`T109.t3()`
	# @used-by :meth:`T109.t4()`
	# @used-by :meth:`T109.t5()`
	# @used-by :meth:`T109.t6()`
	# @used-by :meth:`T109.t9()`
	@staticmethod
	def _pay(root: Path, cid: str, tk: str, call: tuple[str, int] | None=None) -> dict:
		turns, be = (root / 'ꘖ/data/turns', root / 'ag')
		tp, db = (be / f'brain/{cid}/.system_generated/logs/transcript_full.jsonl', be / f'conversations/{cid}.db')
		db.parent.mkdir(parents=True, exist_ok=True)
		db.write_bytes(b'')
		(turns / f'{cid}-active-context.json').write_text(json.dumps({'backend': str(be), 'canon_root': str(root), 'conversation_id': cid, 'native_start_step': 1, 'role': 'primary', 'schema_version': 1, 'state_sig': None, 't_path': str(tp), 'turn_key': tk, 'turns_dir': str(turns)}), encoding='utf-8')
		extra = {'stepIdx': call[1], 'toolCall': {'id': call[0], 'name': 'run_command'}} if None is not call else {}
		return {'conversationId': cid, 'cwd': str(root), 'transcriptPath': str(tp), 'turn_key': tk, 'workspacePaths': [str(root)], **extra}
	# 2026-12-28
	# "Implement PostToolUse Git-delta Issue-First receipt reconciliation":
	# https://github.com/dmitry-ai/harness/issues/1156
	# @used-by :meth:`T109._case()`
	# @used-by :meth:`T109.t11()`
	# @used-by :meth:`T109.t12()`
	# @used-by :meth:`T109.t15()`
	# @used-by :meth:`T109.t3()`
	@staticmethod
	def _seed_git(repo: Path, slug: str) -> None:
		(repo / '.git/refs/heads').mkdir(parents=True, exist_ok=True)
		(repo / '.git/HEAD').write_text('ref: refs/heads/main\n', encoding='utf-8')
		(repo / '.git/refs/heads/main').write_text('a' * 40 + '\n', encoding='utf-8')
		(repo / '.git/config').write_text(f'[core]\n\trepositoryformatversion = 0\n[remote "origin"]\n\turl = https://github.com/{slug}.git\n', encoding='utf-8')