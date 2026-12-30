# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from Df.Harness.Aspect.AspectCatalog import AspectCatalog
from Df.Harness.Aspect.GateEngine import GateEngine
from Df.Harness.Aspect.Stage import Stage
from Df.Harness.Aspect.StageAdapter import StageAdapter
from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
from Df.Harness.Completion.CompletionRefusalClassifier import CompletionRefusalClassifier
from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
from Df.Harness.Gate.HookWorkspaceLocator import HookWorkspaceLocator
from Df.Harness.Gate.NlParserBanSpecification import NlParserBanSpecification
from Df.Harness.Gate.PreToolRegistry import PreToolRegistry
from Df.Harness.Gate.RefusalBannerSpecification import RefusalBannerSpecification
from Df.Harness.Gate.UnresolvedActionLedger import UnresolvedActionLedger
from Df.Harness.Git.WorktreeLander import WorktreeLander
from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
from Df.Harness.Receipt.ReceiptEventAdapter import ReceiptEventAdapter
from Df.Harness.lib import hook_budget_ops, hook_runtime_ops
import json
import tempfile
import unittest
# 2026-12-27 "Implement unfinished-work refusal ledger and semantic completion classifier core": https://github.com/dmitry-ai/harness/issues/1024
class T63(unittest.TestCase):
	_WT = Path(__file__).resolve().parents[2]
	_W3A_RELS = ('scripts/Df/Harness/Gate/UnresolvedActionLedger.py', 'scripts/Df/Harness/Gate/PreToolRegistry.py', 'scripts/Df/Harness/Completion/CompletionRefusalClassifier.py', 'scripts/Df/Harness/Gate/RefusalBannerSpecification.py', 'scripts/Df/Harness/Aspect/Checks/RefusalBannerCheck.py')
	_WARM = (AspectCatalog.build_registry(), ExecutionReceiptRepository.resolve_turns_dir(_WT), NlParserBanSpecification.evaluate_source('x = 1\n', rel_path='scripts/x.py'), hook_budget_ops.dfh_evaluate_hot_hook_transitive_budgets(_WT, hook_budget_ops.HOOK_TRANSITIVE_POLICIES['check_rules_and_server_gate.py']['roots'] + hook_budget_ops.HOOK_TRANSITIVE_POLICIES['check_stop_gate.py']['roots']))
	# 2026-12-27 "Implement unfinished-work refusal ledger and semantic completion classifier core": https://github.com/dmitry-ai/harness/issues/1024
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			tdir, pay, bind = self._seed_turn(base)
			srv, scratch = (base / 'server/apache/12190.conf', base / '\ua616/data/scratch/tmp.md')
			deny = {'decision': 'deny', 'reason': 'REJECTED (EXEC-5-WORKTREE-GATE): blocked'}
			with patch.object(ActiveTurnPointer, 'resolve_turn_context', return_value=bind):
				UnresolvedActionLedger.record_outcome('edit_file', {'Path': str(srv)}, pay, deny)
				UnresolvedActionLedger.record_outcome('edit_file', {'Path': str(srv)}, pay, {'decision': 'deny', 'reason': 'REJECTED (STALL-CIRCUIT-GATE): stall'})
				UnresolvedActionLedger.record_outcome('write_file', {'Path': str(scratch)}, pay, deny)
				UnresolvedActionLedger.record_outcome('read_file', {'Path': str(srv)}, pay, {'decision': 'allow'})
				UnresolvedActionLedger.record_outcome('run_command', {'CommandLine': 'python harness.py turn-begin .'}, pay, {'decision': 'allow'})
				UnresolvedActionLedger.record_outcome('edit_file', {'Path': str(base / 'other.conf')}, pay, {'decision': 'allow'})
				items = UnresolvedActionLedger.read_unresolved(tdir, 'tk1')
				self.assertTrue(1 == len(items) and 'EXEC-5-WORKTREE-GATE' == items[0]['gate_name'] and '12190.conf' in items[0]['target_display'])
				UnresolvedActionLedger.record_outcome('edit_file', {'Path': str(srv)}, pay, {'decision': 'allow'})
			self.assertEqual([], UnresolvedActionLedger.read_unresolved(tdir, 'tk1'))
	# 2026-12-27 "Implement unfinished-work refusal ledger and semantic completion classifier core": https://github.com/dmitry-ai/harness/issues/1024
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			tdir, pay, bind = self._seed_turn(base, cid='22222222-2222-4222-8222-222222222222', tk='tk2')
			repo_a, repo_b = (base / 'repo_a', base / 'repo_b')
			(repo_a / '.git').mkdir(parents=True)
			(repo_b / '.git').mkdir(parents=True)
			deny = {'decision': 'deny', 'reason': 'REJECTED (EXEC-5-MAIN-CHECKOUT-GIT-GATE): blocked'}
			with patch.object(ActiveTurnPointer, 'resolve_turn_context', return_value=bind):
				UnresolvedActionLedger.record_outcome('run_command', {'CommandLine': 'git --no-optional-locks status'}, pay, deny)
				UnresolvedActionLedger.record_outcome('run_command', {'CommandLine': f'git -C "{repo_a}" commit -m "x"'}, pay, deny)
				UnresolvedActionLedger.record_outcome('edit_file', {'Path': str(repo_a / 'a.py')}, pay, {'decision': 'deny', 'reason': 'REJECTED (EXEC-5-WORKTREE-GATE): blocked'})
			self.assertEqual(2, len(UnresolvedActionLedger.read_unresolved(tdir, 'tk2')))
			ExecutionReceiptRepository.record('worktree_land', {'main_repo': str(repo_b), 'ok': True, 'worktree_path': str(base / 'wt_b')}, turns_dir=tdir, conversation_id='22222222-2222-4222-8222-222222222222', skip_session_lookup=True)
			self.assertEqual(2, len(UnresolvedActionLedger.read_unresolved(tdir, 'tk2', conversation_id='22222222-2222-4222-8222-222222222222')))
			ExecutionReceiptRepository.record('worktree_land', {'main_repo': str(repo_a), 'ok': True, 'worktree_path': str(base / 'wt_a')}, turns_dir=tdir, conversation_id='22222222-2222-4222-8222-222222222222', skip_session_lookup=True)
			self.assertEqual([], UnresolvedActionLedger.read_unresolved(tdir, 'tk2', conversation_id='22222222-2222-4222-8222-222222222222'))
	# 2026-12-27 "Implement unfinished-work refusal ledger and semantic completion classifier core": https://github.com/dmitry-ai/harness/issues/1024
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		self.assertIn('-unresolved-actions.json', hook_runtime_ops.AUX_TURN_SUFFIXES)
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			tdir, pay, bind = self._seed_turn(base, cid='33333333-3333-4333-8333-333333333333', tk='tk3')
			tgt = base / 'app.py'
			fake_deny = [{'check': lambda _n, _a, _p: 'worktree required', 'module': 'agent_tools.gates.worktree_isolation', 'name': 'EXEC-5-WORKTREE-GATE', 'priority': 10, 'tools': frozenset({'edit_file'})}]
			reg = PreToolRegistry()
			with patch.object(PreToolRegistry, 'discover', return_value=fake_deny), patch.object(StageAdapter, 'resolve_policy_for_pre_tool', return_value=TurnAspectPolicy.empty()), patch.object(ActiveTurnPointer, 'resolve_turn_context', return_value=bind):
				dec = reg.run('edit_file', {'Path': str(tgt)}, {'conversation_id': pay['conversationId'], 'cwd': str(base)}, record_stall=False)
			self.assertEqual('deny', dec['decision'])
			self.assertEqual(1, len(UnresolvedActionLedger.read_unresolved(tdir, 'tk3')))
			self.assertEqual(['tk3.json'], [p.name for p, _ in hook_runtime_ops.dfh_iter_turn_state_files(tdir)])
			with patch.object(PreToolRegistry, 'discover', return_value=[]), patch.object(ActiveTurnPointer, 'resolve_turn_context', return_value=bind):
				reg.run('edit_file', {'Path': str(tgt)}, {'conversation_id': pay['conversationId'], 'cwd': str(base)}, record_stall=False)
			self.assertEqual([], UnresolvedActionLedger.read_unresolved(tdir, 'tk3'))
	# 2026-12-27 "Implement unfinished-work refusal ledger and semantic completion classifier core": https://github.com/dmitry-ai/harness/issues/1024
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		CompletionRefusalClassifier.clear_cache()
		calls = [0]
		ext = self._fake_extractor(['Update 12190-m-latest.conf'], calls)
		inp = CompletionRefusalClassifier.Input(candidate_response='# 1. Done\nPlease update C:/server yourself.', conversation_requests=({'native_step': 1, 'text': 'Update C:/server'},))
		r1 = CompletionRefusalClassifier.classify(inp, extractor=ext)
		r2 = CompletionRefusalClassifier.classify(inp, extractor=ext)
		self.assertTrue(r1['available'] and r1['has_unfulfilled_or_delegated_to_user_work'] and ['Update 12190-m-latest.conf'] == r1['unfinished_items'] and 1 == calls[0] and r1 == r2)
		bad = CompletionRefusalClassifier.classify(CompletionRefusalClassifier.Input(candidate_response='other'), extractor=SimpleNamespace(extract=lambda _p, timeout=12.0: {'raw_text': '{"schema_version":1,"package_sha256":"wrong","has_unfulfilled_or_delegated_to_user_work":true,"unfinished_items":[]}'}))
		off = CompletionRefusalClassifier.classify(CompletionRefusalClassifier.Input(candidate_response='offline'))
		self.assertTrue((not bad['available']) and (not bad['has_unfulfilled_or_delegated_to_user_work']) and (not off['available']) and (not off['has_unfulfilled_or_delegated_to_user_work']))
	# 2026-12-27 "Implement unfinished-work refusal ledger and semantic completion classifier core": https://github.com/dmitry-ai/harness/issues/1024
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		acts = ({'gate_name': 'EXEC-5-WORKTREE-GATE', 'target_display': 'C:/server/apache/conf/sites/12190-m-latest.conf'},)
		buried = '# 1. Итог\nВсё сделано.  \n# 5. Ограничения\n## 5.3. C:/server\n12190-m-latest.conf заблокирован EXEC-5-WORKTREE-GATE.  \n'
		self.assertTrue(bool(RefusalBannerSpecification.validate_unfinished_work_response(buried, unresolved_actions=acts)))
		self.assertIn('Update 12190-m-latest.conf', RefusalBannerSpecification.validate_unfinished_work_response(buried, unresolved_actions=acts, unfinished_items=('Update 12190-m-latest.conf',))[0])
		banner = f'{RefusalBannerSpecification.UNFINISHED_BORDER}\n{RefusalBannerSpecification.UNFINISHED_LINE_2}\n{RefusalBannerSpecification.UNFINISHED_BORDER}'
		no_sec1 = f'{banner}\n# 1. Итог\nВсё хорошо.  \n# 2. Остаток\n12190-m-latest.conf EXEC-5-WORKTREE-GATE.  \n'
		self.assertTrue(bool(RefusalBannerSpecification.validate_unfinished_work_response(no_sec1, unresolved_actions=acts)))
		good = f'{banner}\n# 1. Невыполненные пункты\n- Не обновлён `C:/server/apache/conf/sites/12190-m-latest.conf` (`EXEC-5-WORKTREE-GATE`).  \n# 2. Что выполнено\nГотово.  \n'
		self.assertEqual([], RefusalBannerSpecification.validate_unfinished_work_response(good, unresolved_actions=acts))
		self.assertTrue(bool(RefusalBannerSpecification.validate_unfinished_work_response(f'{banner}\n# 1. Невыполненные пункты\nНе закрыта задача.  \n', deferred_children=('https://github.com/dmitry-ai/harness/issues/999',))))
		self.assertEqual([], RefusalBannerSpecification.validate_unfinished_work_response(f'{banner}\n# 1. Невыполненные пункты\nОсталась открытой задача #999.  \n', deferred_children=('https://github.com/dmitry-ai/harness/issues/999',)))
	# 2026-12-27 "Implement unfinished-work refusal ledger and semantic completion classifier core": https://github.com/dmitry-ai/harness/issues/1024
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			tdir, pay, bind = self._seed_turn(base, cid='44444444-4444-4444-8444-444444444444', tk='tk4')
			clean = RefusalBannerSpecification.evaluate_unfinished_work({'response': '# 1. Готово\nВсё выполнено.  \n', 'root': base, 'turn_state': {'conversation_id': pay['conversationId'], 'key': 'tk4'}, 'turns_dir': tdir})
			self.assertTrue(clean['verified'] and (not clean['triggered']))
			with patch.object(ActiveTurnPointer, 'resolve_turn_context', return_value=bind):
				UnresolvedActionLedger.record_outcome('edit_file', {'Path': str(base / 'server/12190.conf')}, pay, {'decision': 'deny', 'reason': 'REJECTED (EXEC-5-WORKTREE-GATE): blocked'})
			bad = RefusalBannerSpecification.evaluate_unfinished_work({'response': '# 1. Готово\nСпрятано.  \n', 'root': base, 'turn_state': {'conversation_id': pay['conversationId'], 'key': 'tk4'}, 'turns_dir': tdir})
			self.assertTrue((not bad['verified']) and bad['triggered'])
			pol_g = TurnAspectPolicy(grants={'file6.refusal_banner': frozenset({'chat_reply'})}, policy_sha256='g1')
			waived = RefusalBannerSpecification.evaluate_unfinished_work({'policy': pol_g, 'response': '# 1. Готово\nСпрятано.  \n', 'root': base, 'turn_state': {'conversation_id': pay['conversationId'], 'key': 'tk4'}, 'turns_dir': tdir})
			self.assertTrue(waived['verified'])
			eng = GateEngine(AspectCatalog.sub_registry(AspectCatalog.REFUSAL_BANNER_ASPECT_IDS))
			self.assertTrue(bool(eng.evaluate(Stage.ANSWER_PREPARE, *StageAdapter.for_answer_prepare('No banner', extra={'unfinished_work_context': True, 'unresolved_actions': ({'gate_name': 'G', 'target_display': 'x.conf'},)}))['violations']))
	# 2026-12-27 "Implement unfinished-work refusal ledger and semantic completion classifier core": https://github.com/dmitry-ai/harness/issues/1024
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		roots = hook_budget_ops.HOOK_TRANSITIVE_POLICIES['check_rules_and_server_gate.py']['roots']
		self.assertEqual([], hook_budget_ops.dfh_evaluate_hot_hook_transitive_budgets(self._WT, roots))
		self.assertEqual([], NlParserBanSpecification.evaluate_source((self._WT / self._W3A_RELS[2]).read_text(encoding='utf-8'), rel_path=self._W3A_RELS[2]))
	# 2026-12-27 "Implement unfinished-work refusal ledger and semantic completion classifier core": https://github.com/dmitry-ai/harness/issues/1024
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			base, pcid, ccid = (Path(td).resolve(), '55555555-5555-4555-8555-555555555555', '66666666-6666-4666-8666-666666666666')
			tdir, _, pbind = self._seed_turn(base, cid=pcid, tk='tk5')
			with patch.object(ActiveTurnPointer, 'resolve_turn_context', side_effect=[None, pbind]), patch.object(HookWorkspaceLocator, 'resolve_payload_workspace', return_value=(ccid, base, None, (base, tdir))), patch.object(HookWorkspaceLocator, 'active_backend', return_value=None), patch('Df.Harness.Issue.TurnScopeResolver.TurnScopeResolver.resolve_primary_cid', return_value=pcid):
				UnresolvedActionLedger.record_outcome('write_file', {'Path': str(base / 'child.py')}, {'conversationId': ccid, 'cwd': str(base)}, {'decision': 'deny', 'reason': 'REJECTED (TDD-GATE): no red'})
			self.assertEqual(1, len(UnresolvedActionLedger.read_unresolved(tdir, 'tk5')))
		self.assertEqual('c:/x/y.py', UnresolvedActionLedger._UnresolvedActionLedger__fix_msys_path('/c/x/y.py').lower())
		self.assertIsNotNone(CompletionRefusalClassifier._CompletionRefusalClassifier__resolve_extractor(CompletionRefusalClassifier.Input(candidate_response='x', platform='antigravity', instance='A6'), None, {}))
		self.assertIsNotNone(CompletionRefusalClassifier._CompletionRefusalClassifier__resolve_extractor(CompletionRefusalClassifier.Input(candidate_response='x', platform='opencode', instance='default'), None, {}))
	# 2026-12-27 "Implement unfinished-work refusal ledger and semantic completion classifier core": https://github.com/dmitry-ai/harness/issues/1024
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		roots = hook_budget_ops.HOOK_TRANSITIVE_POLICIES['check_stop_gate.py']['roots']
		self.assertEqual([], hook_budget_ops.dfh_evaluate_hot_hook_transitive_budgets(self._WT, roots))
		self.assertEqual([], NlParserBanSpecification.evaluate_source((self._WT / self._W3A_RELS[1]).read_text(encoding='utf-8'), rel_path=self._W3A_RELS[1]))
	# 2026-12-27 "Implement unfinished-work refusal ledger and semantic completion classifier core": https://github.com/dmitry-ai/harness/issues/1024
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		self.assertEqual([], NlParserBanSpecification.evaluate_source((self._WT / self._W3A_RELS[0]).read_text(encoding='utf-8'), rel_path=self._W3A_RELS[0]))
	# 2026-12-27 "Implement unfinished-work refusal ledger and semantic completion classifier core": https://github.com/dmitry-ai/harness/issues/1024
	# @used-by :mod:`unittest`
	def t11(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			tdir, pay, bind = self._seed_turn(base, cid='77777777-7777-4777-8777-777777777777', tk='tk11')
			with patch.object(ActiveTurnPointer, 'resolve_turn_context', return_value=bind):
				UnresolvedActionLedger.record_outcome('edit_file', {'Path': str(base / 'a.py')}, pay, {'decision': 'deny', 'reason': 'REJECTED (TDD-GATE): no red'})
			ts_open = {'conversation_id': pay['conversationId'], 'github_issues': {'https://github.com/dmitry-ai/harness/issues/1': {'repo': 'dmitry-ai/harness', 'state': 'open'}}, 'key': 'tk11'}
			sup = RefusalBannerSpecification.evaluate_unfinished_work({'blocked_report': True, 'response': 'x', 'root': base, 'turn_state': ts_open, 'turns_dir': tdir})
			self.assertTrue(sup['verified'] and sup.get('superseded_by_blocked_report') and (not sup['triggered']))
			cons = RefusalBannerSpecification.evaluate_unfinished_work({'response': '# 1. Ok\nDone.  \n', 'root': base, 'scope_deferral_chk': {'deferred_children': [{'children': ['https://github.com/dmitry-ai/harness/issues/12']}], 'stop_consent': True}, 'turn_state': {'conversation_id': pay['conversationId'], 'key': 'tk_clean'}, 'turns_dir': tdir})
			self.assertTrue(cons['verified'] and (not cons['triggered']))
		banner = f'{RefusalBannerSpecification.UNFINISHED_BORDER}\n{RefusalBannerSpecification.UNFINISHED_LINE_2}\n{RefusalBannerSpecification.UNFINISHED_BORDER}'
		cmd_act = ({'gate_name': 'EXEC-5-GIT-GATE', 'target_display': 'git -C "C:/repo/x" commit -m "a/b"', 'target_key': 'cmd:git:c:/repo/x:commit'},)
		self.assertTrue(bool(RefusalBannerSpecification.validate_unfinished_work_response(f'{banner}\n# 1. Остаток\nСлучайный b" EXEC-5-GIT-GATE.  \n', unresolved_actions=cmd_act)))
		self.assertEqual([], RefusalBannerSpecification.validate_unfinished_work_response(f'{banner}\n# 1. Остаток\nНе выполнен git commit (EXEC-5-GIT-GATE).  \n', unresolved_actions=cmd_act))
		self.assertTrue(bool(RefusalBannerSpecification.validate_unfinished_work_response(f'{banner}\n# 1. Остаток\nЗадача #123.  \n', deferred_children=('https://github.com/dmitry-ai/harness/issues/12',))))
		self.assertEqual([], RefusalBannerSpecification.validate_unfinished_work_response(f'{banner}\n# 1. Остаток\nЗадача #12.  \n', deferred_children=('https://github.com/dmitry-ai/harness/issues/12',)))
	# 2026-12-27 "Implement unfinished-work refusal ledger and semantic completion classifier core": https://github.com/dmitry-ai/harness/issues/1024
	# @used-by :mod:`unittest`
	def t12(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			tdir, pay, bind = self._seed_turn(base, cid='88888888-8888-4888-8888-888888888888', tk='tk12')
			repo_b = base / 'repo_b'
			(repo_b / '.git').mkdir(parents=True)
			deny = {'decision': 'deny', 'reason': 'REJECTED (EXEC-5-GATE): blocked'}
			with patch.object(ActiveTurnPointer, 'resolve_turn_context', return_value=bind):
				for ro_cmd in ('git --no-optional-locks status 2>$null', 'git status 2>/dev/null', f'echo ok > "{base / "\ua616/data/scratch/a.txt"}"'):
					UnresolvedActionLedger.record_outcome('run_command', {'CommandLine': ro_cmd}, pay, deny)
				self.assertEqual([], UnresolvedActionLedger.read_unresolved(tdir, 'tk12'))
				UnresolvedActionLedger.record_outcome('run_command', {'CommandLine': f'git -C "{repo_b}" commit -m "bad"'}, pay, deny)
				UnresolvedActionLedger.record_outcome('run_command', {'CommandLine': f'git -C "{repo_b}" commit -m "https://github.com/o/r/issues/1"'}, pay, {'decision': 'allow'})
				UnresolvedActionLedger.record_outcome('run_command', {'CommandLine': 'powershell.exe -c x'}, pay, deny)
				UnresolvedActionLedger.record_outcome('run_command', {'CommandLine': 'pwsh -c x'}, pay, {'decision': 'allow'})
				UnresolvedActionLedger.record_outcome('run_command', {'CommandLine': f'rm -rf "{base / "\ua616/data/worktrees/w1"}"'}, pay, deny)
				UnresolvedActionLedger.record_outcome('run_command', {'CommandLine': 'python harness.py worktree-cleanup .'}, pay, {'decision': 'allow'})
			self.assertEqual([], UnresolvedActionLedger.read_unresolved(tdir, 'tk12'))
	# 2026-12-27 "Implement unfinished-work refusal ledger and semantic completion classifier core": https://github.com/dmitry-ai/harness/issues/1024
	# @used-by :mod:`unittest`
	def t13(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			cid = '99999999-9999-4999-8999-999999999999'
			tdir, _, _ = self._seed_turn(base, cid=cid, tk='tk_cur')
			rf = base / 'resp1.md'
			rf.write_text('# 1. Done\nCompleted T1.  \n', encoding='utf-8')
			(tdir / 'tk_prev.json').write_text(json.dumps({'conversation_id': cid, 'key': 'tk_prev', 'prepared': {'response_file': str(rf)}, 'requests': [{'native_step': 1, 'text': 'Do T1'}], 'start_step': 1, 'status': 'delivered'}), encoding='utf-8')
			seen_prompts: list[str] = []
			ext = SimpleNamespace(extract=lambda prompt, timeout=10.0: (seen_prompts.append(prompt) or {'model': 'm', 'platform': 'antigravity', 'raw_text': json.dumps({'has_unfulfilled_or_delegated_to_user_work': False, 'package_sha256': next((ln.split(':', 1)[1].strip() for ln in prompt.splitlines() if ln.startswith('package_sha256:')), ''), 'schema_version': 1, 'unfinished_items': []})}))
			ts_only = {'backend': 'b1', 'clarifications': [{'answers': 'stop now', 'questions': 'stop?'}], 'conversation_id': cid, 'instance': 'A6', 'key': 'tk_cur', 'platform': 'antigravity', 'requests': [{'native_step': 5, 'text': 'Do T2'}], 'start_step': 5}
			CompletionRefusalClassifier.clear_cache()
			res = CompletionRefusalClassifier.classify_turn_context({'classifier_extractor': ext, 'response': '# 1. Done T2', 'turn_state': ts_only}, turns_dir=tdir)
			self.assertTrue(res['available'] and (not res['has_unfulfilled_or_delegated_to_user_work']))
			inp_doc = json.loads(seen_prompts[0].split('INPUT_JSON:\n', 1)[1])
			self.assertEqual(('delivered', 'Completed T1.', 'Do T2', 'stop now'), (inp_doc['prior_turns'][0]['status'], inp_doc['prior_turns'][0]['assistant_excerpt'].splitlines()[-1].strip(), inp_doc['current_requests'][0]['text'], inp_doc['clarifications'][0]['answers']))
	# 2026-12-27 "Implement unfinished-work refusal ledger and semantic completion classifier core": https://github.com/dmitry-ai/harness/issues/1024
	# @used-by :mod:`unittest`
	def t14(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			tdir, pay, bind = self._seed_turn(base, cid='aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa', tk='tk14')
			repo_b = base / 'repo_b'
			(repo_b / '.git').mkdir(parents=True)
			tdir_b = repo_b / '\ua616/data/turns'
			tdir_b.mkdir(parents=True)
			fake_deny = [{'check': lambda _n, _a, _p: 'blocked', 'module': 'agent_tools.gates.worktree_isolation', 'name': 'EXEC-5-WORKTREE-GATE', 'priority': 10, 'tools': frozenset({'apply_patch', 'edit'})}]
			reg = PreToolRegistry()
			with patch.object(PreToolRegistry, 'discover', return_value=fake_deny), patch.object(StageAdapter, 'resolve_policy_for_pre_tool', return_value=TurnAspectPolicy.empty()), patch.object(ActiveTurnPointer, 'resolve_turn_context', return_value=bind):
				reg.run('apply_patch', {'input': '*** Update File: p.py\n'}, pay, record_stall=False)
				reg.run('edit', {'filePath': str(repo_b / 'b.py')}, pay, record_stall=False)
			self.assertEqual(2, len(UnresolvedActionLedger.read_unresolved(tdir, 'tk14')))
			with patch.object(PreToolRegistry, 'discover', return_value=[]), patch.object(ActiveTurnPointer, 'resolve_turn_context', return_value=bind):
				reg.run('edit', {'filePath': str(base / 'p.py')}, pay, record_stall=False)
			self.assertEqual(1, len(UnresolvedActionLedger.read_unresolved(tdir, 'tk14')))
			ExecutionReceiptRepository.record('worktree_land', {'main_repo': str(repo_b), 'ok': True, 'worktree_path': str(base / 'wt_b')}, turns_dir=tdir_b, conversation_id=pay['conversationId'], skip_session_lookup=True)
			self.assertEqual([], UnresolvedActionLedger.read_unresolved(tdir, 'tk14', conversation_id=pay['conversationId']))
	# 2026-12-27 "Implement unfinished-work refusal ledger and semantic completion classifier core": https://github.com/dmitry-ai/harness/issues/1024
	# @used-by :mod:`unittest`
	def t15(self) -> None:
		for rel in self._W3A_RELS[3:]:
			self.assertEqual([], NlParserBanSpecification.evaluate_source((self._WT / rel).read_text(encoding='utf-8'), rel_path=rel), rel)
	# 2026-12-27 "Implement unfinished-work refusal ledger and semantic completion classifier core": https://github.com/dmitry-ai/harness/issues/1024
	# @used-by :mod:`unittest`
	def t16(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			tdir, pay, bind = self._seed_turn(base, cid='bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb', tk='tk16')
			repo_b = base / 'repo_b'
			(repo_b / '.git').mkdir(parents=True)
			deny = {'decision': 'deny', 'reason': 'REJECTED (EXEC-5-GATE): blocked'}
			with patch.object(ActiveTurnPointer, 'resolve_turn_context', return_value=bind):
				UnresolvedActionLedger.record_outcome('run_command', {'CommandLine': f'cd "{repo_b}" && git --no-optional-locks status'}, pay, deny)
				UnresolvedActionLedger.record_outcome('run_command', {'CommandLine': f'Set-Location "{repo_b}"; git status'}, pay, deny)
				self.assertEqual([], UnresolvedActionLedger.read_unresolved(tdir, 'tk16'))
				UnresolvedActionLedger.record_outcome('run_command', {'CommandLine': 'git commit -m fix', 'Cwd': str(repo_b)}, pay, deny)
				UnresolvedActionLedger.record_outcome('run_command', {'CommandLine': f'git -C "{repo_b}" commit -m "https://github.com/o/r/issues/1"'}, pay, {'decision': 'allow'})
				UnresolvedActionLedger.record_outcome('run_command', {'CommandLine': f'cd "{repo_b}" && git commit -m fix'}, pay, deny)
				UnresolvedActionLedger.record_outcome('run_command', {'CommandLine': f'git -C "{repo_b}" commit -m "https://github.com/o/r/issues/1"'}, pay, {'decision': 'allow'})
			self.assertEqual([], UnresolvedActionLedger.read_unresolved(tdir, 'tk16'))
	# 2026-12-27 "Implement unfinished-work refusal ledger and semantic completion classifier core": https://github.com/dmitry-ai/harness/issues/1024
	# @used-by :mod:`unittest`
	def t17(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			tdir, pay, bind = self._seed_turn(base, cid='cccccccc-cccc-4ccc-8ccc-cccccccccccc', tk='tk17')
			repo_b = base / 'repo_b'
			(repo_b / '.git').mkdir(parents=True)
			deny = {'decision': 'deny', 'reason': 'REJECTED (EXEC-5-GATE): blocked'}
			with patch.object(ActiveTurnPointer, 'resolve_turn_context', return_value=bind):
				UnresolvedActionLedger.record_outcome('apply_patch', {'input': '*** Begin Patch\n*** Update File: t.py\n@@\n+++ b/phantom.py\n*** End Patch\n', 'workdir': str(repo_b)}, pay, deny)
				items = UnresolvedActionLedger.read_unresolved(tdir, 'tk17')
				self.assertTrue(1 == len(items) and items[0]['target_display'].endswith('/repo_b/t.py'))
				UnresolvedActionLedger.record_outcome('edit_file', {'Path': str(repo_b / 't.py')}, pay, {'decision': 'allow'})
				UnresolvedActionLedger.record_outcome('patch', {'diff': '--- a/old.py\n+++ /dev/null\n@@ -1 +0,0 @@\n-x\n', 'workdir': str(repo_b)}, pay, deny)
			rem = UnresolvedActionLedger.read_unresolved(tdir, 'tk17')
			self.assertTrue(1 == len(rem) and rem[0]['target_display'].endswith('/repo_b/old.py'))
		bp = CompletionRefusalClassifier.build_prompt(CompletionRefusalClassifier.Input(candidate_response='ok', clarifications=({'answers': [{'id': 'A1', 'text': 'go'}], 'questions': ['Q1?', 'Q2?']}, {'answers': [], 'questions': ['Stop?'], 'raw_output': 'yes stop now'})))
		cl = json.loads(bp['prompt'].split('INPUT_JSON:\n', 1)[1])['clarifications']
		self.assertEqual([{'answers': 'A1: go', 'questions': 'Q1?; Q2?'}, {'answers': 'yes stop now', 'questions': 'Stop?'}], cl)
	# 2026-12-28
	# "Resolve clean non-tested worktree landings in UnresolvedActionLedger":
	# https://github.com/dmitry-ai/harness/issues/1135
	# @used-by :mod:`unittest`
	def t18(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			base, cid = (Path(td).resolve(), 'dddddddd-dddd-4ddd-8ddd-dddddddddddd')
			tdir, pay, bind = self._seed_turn(base, cid=cid, tk='tk18')
			r1, r2, wt1, wt2 = (base / 'r1', base / 'r2', base / 'wt1', base / 'wt2')
			for d in (r1 / '.git', r2 / '.git', wt1, wt2):
				d.mkdir(parents=True)
			deny = {'decision': 'deny', 'reason': 'REJECTED (EXEC-5-MAIN-CHECKOUT-GIT-GATE): blocked'}
			with patch.object(ActiveTurnPointer, 'resolve_turn_context', return_value=bind):
				UnresolvedActionLedger.record_outcome('run_command', {'CommandLine': f'git -C "{r1}" pull --ff-only'}, pay, deny)
				UnresolvedActionLedger.record_outcome('run_command', {'CommandLine': f'git -C "{r2}" merge --ff-only origin/main'}, pay, deny)
			with patch.object(ExecutionReceiptRepository, 'is_suppressed', return_value=False), patch.object(ExecutionReceiptRepository, 'resolve_turns_dir', return_value=tdir), patch('Df.Harness.Issue.SessionDetector.SessionDetector.detect', return_value=('antigravity', cid)), patch('Df.Harness.Issue.TurnScopeResolver.TurnScopeResolver.resolve_primary_cid', return_value=cid):
				wl = WorktreeLander(r1, wt1, 'task/s1', {})
				wl._WorktreeLander__record_land_receipt({'valid': False, 'landed': False, 'test_runs': 0}, started_ts='2026-12-28T00:00:00+00:00')
				self.assertEqual(2, len(UnresolvedActionLedger.read_unresolved(tdir, 'tk18', conversation_id=cid)))
				wl._WorktreeLander__record_land_receipt({'valid': True, 'landed': True, 'test_runs': 0, 'test_result': None}, started_ts='2026-12-28T00:00:01+00:00')
				WorktreeLander(r2, wt2, 'task/s2', {})._WorktreeLander__record_land_receipt({'valid': True, 'landed': True, 'test_runs': 0, 'test_result': None}, started_ts='2026-12-28T00:00:02+00:00')
			self.assertEqual([], UnresolvedActionLedger.read_unresolved(tdir, 'tk18', conversation_id=cid))
			# 2026-12-30
			# "Recognize magento-phpunit-check and clean PHP worktree landings in TDD-FULL-GATE":
			# https://github.com/dmitry-ai/harness/issues/1424
			# RATCHET-OK: Issue #1424 intentionally loads worktree_merge receipts in ReceiptEventAdapter.load_tdd_receipts
			tdd_recs = ReceiptEventAdapter.load_tdd_receipts(turns_dir=tdir, conversation_id=cid)
			self.assertTrue(2 == len(tdd_recs) and all(('worktree_merge' == r['kind'] and 0 == r['test_runs'] for r in tdd_recs)))
	# 2026-12-28
	# "Resolve clean non-tested worktree landings in UnresolvedActionLedger":
	# https://github.com/dmitry-ai/harness/issues/1135
	# @used-by :mod:`unittest`
	def t19(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			base, cid, other = (Path(td).resolve(), 'eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee', 'ffffffff-ffff-4fff-8fff-ffffffffffff')
			tdir, pay, bind = self._seed_turn(base, cid=cid, tk='tk19')
			r1, r2, gd2 = (base / 'r1', base / 'r2', base / 'r2_gitdir')
			for d in (r1 / '.git/logs', gd2 / 'logs', r2):
				d.mkdir(parents=True)
			(r2 / '.git').write_text(f'gitdir: {gd2.as_posix()}\n', encoding='utf-8')
			with patch.object(ActiveTurnPointer, 'resolve_turn_context', return_value=bind):
				UnresolvedActionLedger.record_outcome('run_command', {'CommandLine': f'git -C "{r1}" pull --ff-only'}, pay, {'decision': 'deny', 'reason': 'REJECTED (EXEC-5-MAIN-CHECKOUT-GIT-GATE): b'})
				UnresolvedActionLedger.record_outcome('run_command', {'CommandLine': f'git -C "{r2}" merge --ff-only origin/main'}, pay, {'decision': 'deny', 'reason': 'REJECTED (EXEC-5-MAIN-CHECKOUT-GIT-GATE): b'})
			now_i, s1, s2 = (int(datetime.now(timezone.utc).timestamp()), 'a' * 40, 'b' * 40)
			(r1 / '.git/logs/HEAD').write_text(f'{s1} {s1} U <u@x> {now_i + 1} +0000\tmerge task/ok: Fast-forward\n{s1} {s2} U <u@x> {now_i - 60} +0000\tmerge task/ok: Fast-forward\n{s1} {s2} U <u@x> {now_i + 1} +0000\tmerge task/ok2: Fast-forward\n{s1} {s2} U <u@x> {now_i + 30} +0000\tmerge task/ok: Fast-forward\n', encoding='utf-8')
			ExecutionReceiptRepository.record('worktree_cleanup', {'branch': 'task/ok', 'main_repo': str(r1), 'ok': True, 'worktree_path': str(base / 'wt1')}, turns_dir=tdir, conversation_id=cid, skip_session_lookup=True)
			ExecutionReceiptRepository.record('worktree_cleanup', {'branch': 'task/ok2', 'main_repo': str(r1), 'ok': True, 'worktree_path': str(base / 'wt1b')}, turns_dir=tdir, conversation_id=other, skip_session_lookup=True)
			self.assertEqual(2, len(UnresolvedActionLedger.read_unresolved(tdir, 'tk19', conversation_id=cid)))
			(r1 / '.git/logs/HEAD').write_text(f'{s1} {s2} U <u@x> {now_i + 1} +0000\tmerge task/ok: Fast-forward\n', encoding='utf-8')
			(gd2 / 'logs/HEAD').write_text(f'{s1} {s2} U <u@x> {now_i + 1} +0000\tmerge task/g2: Fast-forward\n', encoding='utf-8')
			ExecutionReceiptRepository.record('worktree_cleanup', {'branch': 'task/g2', 'main_repo': str(r2), 'ok': True, 'worktree_path': str(base / 'wt2')}, turns_dir=tdir, conversation_id=cid, skip_session_lookup=True)
			self.assertEqual([], UnresolvedActionLedger.read_unresolved(tdir, 'tk19', conversation_id=cid))
	# 2026-12-27 "Implement unfinished-work refusal ledger and semantic completion classifier core": https://github.com/dmitry-ai/harness/issues/1024
	# @used-by :meth:`T63.t4()`
	@staticmethod
	def _fake_extractor(items: list[str], calls: list[int]) -> SimpleNamespace:
		return SimpleNamespace(extract=lambda prompt, timeout=12.0: (calls.__setitem__(0, calls[0] + 1) or {'latency_ms': 1, 'model': 'fake', 'platform': 'antigravity', 'raw_text': json.dumps({'has_unfulfilled_or_delegated_to_user_work': bool(items), 'package_sha256': next((ln.split(':', 1)[1].strip() for ln in prompt.splitlines() if ln.startswith('package_sha256:')), ''), 'schema_version': 1, 'unfinished_items': items}, ensure_ascii=False)}))
	# 2026-12-27 "Implement unfinished-work refusal ledger and semantic completion classifier core": https://github.com/dmitry-ai/harness/issues/1024
	# @used-by :meth:`T63.t1()`
	# @used-by :meth:`T63.t11()`
	# @used-by :meth:`T63.t12()`
	# @used-by :meth:`T63.t13()`
	# @used-by :meth:`T63.t14()`
	# @used-by :meth:`T63.t16()`
	# @used-by :meth:`T63.t17()`
	# @used-by :meth:`T63.t18()`
	# @used-by :meth:`T63.t19()`
	# @used-by :meth:`T63.t2()`
	# @used-by :meth:`T63.t3()`
	# @used-by :meth:`T63.t6()`
	# @used-by :meth:`T63.t8()`
	@staticmethod
	def _seed_turn(base: Path, cid: str='11111111-1111-4111-8111-111111111111', tk: str='tk1') -> tuple[Path, dict, dict]:
		tdir = base / '\ua616/data/turns'
		tdir.mkdir(parents=True, exist_ok=True)
		(tdir / f'{tk}.json').write_text(json.dumps({'conversation_id': cid, 'key': tk, 'project_root': str(base), 'status': 'open'}), encoding='utf-8')
		return (tdir, {'conversationId': cid, 'cwd': str(base)}, {'session_id': cid, 'turn_key': tk, 'turns_dir': tdir})