# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
from Df.Harness.Aspect.AnswerPrepareReceipt import AnswerPrepareReceipt
from Df.Harness.Aspect.AspectCatalog import AspectCatalog
from Df.Harness.Aspect.GateEngine import GateEngine
from Df.Harness.Aspect.HarnessGateSpecs import HarnessGateSpecs
from Df.Harness.Aspect.StageAdapter import StageAdapter
from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
from Df.Harness.Completion.AnswerPreparer import AnswerPreparer
from Df.Harness.Completion.CompletionRefusalClassifier import CompletionRefusalClassifier
from Df.Harness.Gate.AnswerChecksGate import AnswerChecksGate
from Df.Harness.Gate.GateEnforcementPolicy import GateEnforcementPolicy
from Df.Harness.Gate.LandedRepoResolutionSpecification import LandedRepoResolutionSpecification
from Df.Harness.Gate.PlanDeliverableSpecification import PlanDeliverableSpecification
from Df.Harness.Gate.RefusalBannerSpecification import RefusalBannerSpecification
from Df.Harness.Gate.StopChecksGate import StopChecksGate
from Df.Harness.Gate.UnresolvedActionLedger import UnresolvedActionLedger
from Df.Harness.Grounding.HeadingTreeParser import HeadingTreeParser
from Df.Harness.Grounding.ProblemReportEvaluator import ProblemReportEvaluator
from Df.Harness.Meta.HeaderRenderer import HeaderRenderer
from Df.Harness.Policy.PriorAssistantContextReader import PriorAssistantContextReader
from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
from Df.Harness.lib import completion_commands, completion_links, hook_budget_ops, path_resolve
from agent_tools import causal_checks, response_grounding, scope_deferral, source_grounding
import atexit
import hashlib
import json
import os
import re
import tempfile
import time
import unittest
# 2026-12-27 "Wire unconditional unfinished-work refusal banner across completion and stop gates": https://github.com/dmitry-ai/harness/issues/1033
class T66(unittest.TestCase):
	_BDR = RefusalBannerSpecification.UNFINISHED_BORDER
	_CID = '11111111-1111-4111-8111-111111111111'
	_LN2 = RefusalBannerSpecification.UNFINISHED_LINE_2
	_PK_RE = re.compile(r'package_sha256:\s*([0-9a-f]{64})')
	_WT = Path(__file__).resolve().parents[2]
	_WARM = (completion_commands.dfh_check_answer(Path('.'), '# 1. W\nOk.  \n'), AspectCatalog.sub_registry(AspectCatalog.REFUSAL_BANNER_ASPECT_IDS), ExecutionReceiptRepository, GateEngine, HeaderRenderer, HeadingTreeParser, PlanDeliverableSpecification, PriorAssistantContextReader, ProblemReportEvaluator, StageAdapter, causal_checks, completion_links, hook_budget_ops.dfh_evaluate_hot_hook_transitive_budgets(_WT, [r for p in hook_budget_ops.HOOK_TRANSITIVE_POLICIES.values() for r in p['roots']]), path_resolve.dfh_load_registry(), response_grounding, scope_deferral, source_grounding)
	_td: tempfile.TemporaryDirectory[str] | None = None
	# 2026-12-27 "Wire unconditional unfinished-work refusal banner across completion and stop gates": https://github.com/dmitry-ai/harness/issues/1033
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		root = self._tmp_root('t1')
		self._seed_denial(root)
		resp = '# 1. Итог\nВсё реализовано.  \n# 5. Оставшееся\n## 5.3 Конфиги\nРазрешите править C:/server в следующем сообщении.  \n'
		issues, checks = AnswerChecksGate().run(self._ctx(root, resp, TurnAspectPolicy.empty()))
		self.assertFalse(checks['unfinished_work_banner'])
		self.assertTrue(any(('unfinished_work_banner' == it['gate_id'] for it in issues)))
	# 2026-12-27 "Wire unconditional unfinished-work refusal banner across completion and stop gates": https://github.com/dmitry-ai/harness/issues/1033
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		root = self._tmp_root('t2')
		self._seed_denial(root)
		good = f'{self._BDR}\n{self._LN2}\n{self._BDR}\n# 1. Невыполненное\nНе обновлён `12190-m-latest.conf` из-за `EXEC-5-WORKTREE-GATE`.  \n# 2. Выполненное\nКодовые задачи закрыты.  \n'
		ctx = self._ctx(root, good, TurnAspectPolicy.empty())
		issues, checks = AnswerChecksGate().run(ctx)
		self.assertEqual([], issues)
		self.assertTrue(checks['unfinished_work_banner'] and ctx['value']['unfinished_work_banner_check']['verified'])
	# 2026-12-27 "Wire unconditional unfinished-work refusal banner across completion and stop gates": https://github.com/dmitry-ai/harness/issues/1033
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		root = self._tmp_root('t3')
		self._seed_denial(root)
		self._seed_denial(root, decision='allow')
		issues, checks = AnswerChecksGate().run(self._ctx(root, '# 1. Итог\nВсе работы завершены.  \n', TurnAspectPolicy.empty()))
		self.assertEqual([], issues)
		self.assertTrue(checks['unfinished_work_banner'])
	# 2026-12-27 "Wire unconditional unfinished-work refusal banner across completion and stop gates": https://github.com/dmitry-ai/harness/issues/1033
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		CompletionRefusalClassifier.clear_cache()
		root = self._tmp_root('t4')
		ext = self._fake_extractor(True, ['Update 2190-m-latest.conf manually'])
		bad = '# 1. Итог\nПоправьте `2190-m-latest.conf` вручную.  \n'
		issues_b, checks_b = AnswerChecksGate().run(self._ctx(root, bad, TurnAspectPolicy.empty(), {'ops': {'completion_refusal_extractor': ext}}))
		self.assertFalse(checks_b['unfinished_work_banner'])
		self.assertTrue(any(('unfinished_work_banner' == it['gate_id'] for it in issues_b)))
		good = f'{self._BDR}\n{self._LN2}\n{self._BDR}\n# 1. Невыполненное\nТребуется обновление `2190-m-latest.conf`.  \n'
		issues_g, checks_g = AnswerChecksGate().run(self._ctx(root, good, TurnAspectPolicy.empty(), {'ops': {'completion_refusal_extractor': ext}}))
		self.assertEqual([], issues_g)
		self.assertTrue(checks_g['unfinished_work_banner'])
	# 2026-12-27 "Wire unconditional unfinished-work refusal banner across completion and stop gates": https://github.com/dmitry-ai/harness/issues/1033
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		root = self._tmp_root('t5')
		self._seed_denial(root)
		val_b = self._turn_state(root)
		prep_b = self._mk_preparer(root, '# 1. Итог\nСделано.  \n', val_b)
		with patch('Df.Harness.lib.blocked_report_ops._run_runner_audits'), patch('agent_tools.scope_deferral.check_runner_scope_deferral'), patch('Df.Harness.Completion.AnswerPreparer.dfh_unchanged'), patch('agent_tools.response_grounding.response_source_and_kb_issues', return_value=[]):
			with self.assertRaises(ValueError):
				prep_b.run()
		self.assertFalse(val_b['unfinished_work_banner_check']['verified'])
		good = f'{self._BDR}  \n{self._LN2}  \n{self._BDR}\n\n# 1. Невыполненное\nНе обновлён `12190-m-latest.conf` (`EXEC-5-WORKTREE-GATE`).  \n'
		val_g = self._turn_state(root)
		prep_g = self._mk_preparer(root, good, val_g)
		with patch('Df.Harness.lib.blocked_report_ops._run_runner_audits'), patch('agent_tools.scope_deferral.check_runner_scope_deferral'), patch('Df.Harness.Completion.AnswerPreparer.dfh_unchanged'), patch('agent_tools.response_grounding.response_source_and_kb_issues', return_value=[]), patch('Df.Harness.Completion.AnswerPreparer.dfh_sync_antigravity_conversation_title', return_value=None), patch.object(AnswerPreparer, '_AnswerPreparer__record_prepared_telemetry'):
			out = prep_g.run()
		self.assertTrue(out['ready'] and 'unfinished_work_banner' in val_g['prepared']['answer_prepare_receipt']['completed_gates'])
	# 2026-12-27 "Wire unconditional unfinished-work refusal banner across completion and stop gates": https://github.com/dmitry-ai/harness/issues/1033
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		root = self._tmp_root('t6')
		tdir = root / 'ꘖ/data/turns'
		self._seed_denial(root)
		rf = root / 'resp.md'
		rf.write_text('# 1. Итог\nВсё готово.  \n', encoding='utf-8')
		sha = hashlib.sha256(rf.read_bytes()).hexdigest()
		base = {'conversation_id': self._CID, 'key': 'tk66', 'prepared': {'body_sha256': sha, 'response_file': str(rf), 'response_sha256': sha}, 'project_root': str(root), 'readiness_check': {'verified': True}, 'status': 'prepared'}
		self.assertIn('UNFINISHED-WORK', str((StopChecksGate().run(dict(base), turns_dir=tdir) or {}).get('reason') or ''))
		self.assertIn('UNFINISHED-WORK', str((StopChecksGate().run({**base, 'unfinished_work_banner_check': {}}, turns_dir=tdir) or {}).get('reason') or ''))
		base_omit = {**base, 'prepared': dict(base['prepared']), 'unfinished_work_banner_check': {'unresolved_actions': UnresolvedActionLedger.read_unresolved(tdir, 'tk66', conversation_id=self._CID), 'verified': True}}
		AnswerPrepareReceipt.stamp_prepared(base_omit, deferred_gates=('unfinished_work_banner',))
		self.assertIn('UNFINISHED-WORK', str((StopChecksGate().run(base_omit, turns_dir=tdir) or {}).get('reason') or ''))
		AnswerPrepareReceipt.stamp_prepared(base)
		base['unfinished_work_banner_check'] = {'unresolved_actions': UnresolvedActionLedger.read_unresolved(tdir, 'tk66', conversation_id=self._CID), 'verified': True}
		self.assertIsNone(StopChecksGate().run(dict(base), turns_dir=tdir))
		self._seed_denial(root, gate='FILE-1-EXTERNAL-GATE')
		self.assertIn('UNFINISHED-WORK', str((StopChecksGate().run(dict(base), turns_dir=tdir) or {}).get('reason') or ''))
	# 2026-12-27 "Wire unconditional unfinished-work refusal banner across completion and stop gates": https://github.com/dmitry-ai/harness/issues/1033
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		self.assertIn('unfinished_work_banner', GateEnforcementPolicy.NON_WAIVABLE_ANSWER_GATES)
		self.assertIn('unfinished_work_banner', AnswerPrepareReceipt.CANONICAL_GATES)
		self.assertEqual(('file6.refusal_banner',), HarnessGateSpecs.aspect_ids_for_answer('unfinished_work_banner'))
		root = self._tmp_root('t7')
		tdir = root / 'ꘖ/data/turns'
		self._seed_denial(root)
		(tdir / 'tk66-lite-override.json').write_text(json.dumps({'conversation_id': self._CID, 'mode': 'lite', 'schema_version': 1, 'status': 'active', 'turn_key': 'tk66'}), encoding='utf-8')
		issues_l, _ = AnswerChecksGate().run(self._ctx(root, '# 1. Итог\nГотово.  \n', TurnAspectPolicy.empty()))
		self.assertTrue(any(('unfinished_work_banner' == it['gate_id'] for it in issues_l)))
		pol_g = TurnAspectPolicy(grants={'file6.refusal_banner': frozenset({'chat_reply'})}, policy_sha256='rf1')
		self.assertEqual([], AnswerChecksGate().run(self._ctx(root, '# 1. Итог\nГотово.  \n', pol_g))[0])
		st = {'aspect_policy': {'effective': {'grants': {'file6.refusal_banner': ['chat_reply']}, 'restrictions': {}}, 'policy_sha256': 'rf1'}, 'conversation_id': self._CID, 'key': 'tk66', 'prepared': {'response_file': str(root / 'missing.md')}, 'readiness_check': {'verified': True}, 'status': 'prepared', 'unfinished_work_banner_check': {'verified': False, 'violations': ['missing']}}
		self.assertIsNone(StopChecksGate().run(st, turns_dir=tdir))
	# 2026-12-27 "Wire unconditional unfinished-work refusal banner across completion and stop gates": https://github.com/dmitry-ai/harness/issues/1033
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		root = self._tmp_root('t8')
		self._seed_denial(root)
		extra = {'blocked_report': True, 'turn': {'issue_actions': [{'action': 'create', 'number': 1033, 'repo': 'dmitry-ai/harness', 'state': 'open'}]}}
		ctx = self._ctx(root, '# 1. Итог\nBlocked.  \n', TurnAspectPolicy.empty(), extra)
		issues, checks = AnswerChecksGate().run(ctx)
		self.assertEqual([], issues)
		self.assertTrue(checks['unfinished_work_banner'] and ctx['value']['unfinished_work_banner_check'].get('superseded_by_blocked_report'))
		tdir2 = root / 'clean/ꘖ/data/turns'
		ext = self._fake_extractor(True, ['Manual C:/server edit'])
		ops = {'code_lifecycle_status': lambda *_a, **_k: {'verified': True, 'violations': []}, 'completion_refusal_extractor': ext, 'folder': lambda _r: tdir2, 'issue_first_status': lambda *_a, **_k: {'verified': True, 'violations': []}, 'lang_issues': lambda *_a, **_k: [], 'native': lambda *_a, **_k: {'active_turn_id': 't1', 'conversation_id': self._CID, 'platform': 'antigravity', 'primary': True, 'turns': [{'aborted': False, 'completed': False, 'owned': True, 'requests': [{'id': 'r1', 'native_step': 1, 'text': 'Edit'}], 'start_step': 1, 'turn_id': 't1'}]}, 'state': lambda *_a, **_k: (tdir2 / 'tk66.json', self._turn_state(root)), 'tdd_status': lambda *_a, **_k: {'verified': True, 'violations': []}}
		res = completion_commands.dfh_check_answer(root, '# 1. Итог\nПоправьте вручную.  \n', self._CID, ops=ops)
		self.assertFalse(res['valid'])
		self.assertFalse(res['checks']['unfinished_work_banner'])
	# 2026-12-27 "Wire unconditional unfinished-work refusal banner across completion and stop gates": https://github.com/dmitry-ai/harness/issues/1033
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		all_roots = [r for p in hook_budget_ops.HOOK_TRANSITIVE_POLICIES.values() for r in p['roots']]
		# 2026-12-29
		# "Remove live-prose and live-config mirror tests from Harness test suite":
		# https://github.com/dmitry-ai/harness/issues/1236
		self.assertEqual([], hook_budget_ops.dfh_evaluate_hot_hook_transitive_budgets(self._WT, all_roots))
	# 2026-12-27 "Wire unconditional unfinished-work refusal banner across completion and stop gates": https://github.com/dmitry-ai/harness/issues/1033
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		root = self._tmp_root('t10')
		pol_sd = TurnAspectPolicy(grants={'gate.scope_deferral': frozenset({'chat_reply'})}, policy_sha256='sd1')
		ctx = self._ctx(root, '# 1. Итог\nГотово.  \n', pol_sd, {'scope_deferral_chk': None})
		fake_sd = {'deferred_children': [{'children': ['https://github.com/dmitry-ai/harness/issues/1034'], 'parent': 'https://github.com/dmitry-ai/harness/issues/1009'}], 'stop_consent': False, 'verified': False, 'violations': ['deferred #1034']}
		with patch('agent_tools.scope_deferral.evaluate_scope_deferral', return_value=fake_sd):
			issues, checks = AnswerChecksGate().run(ctx)
		self.assertFalse(checks['unfinished_work_banner'])
		self.assertTrue(any(('unfinished_work_banner' == it['gate_id'] for it in issues)))
		self.assertFalse(any(('scope_deferral' == it['gate_id'] for it in issues)))
	# 2026-12-27 "Resolve rebuilt generated artifacts and non-retryable FILE-3 denials in UnresolvedActionLedger": https://github.com/dmitry-ai/harness/issues/1046
	# @used-by :mod:`unittest`
	def t11(self) -> None:
		root = self._tmp_root('t11') / 'generated/code/store'
		(root / '.git').mkdir(parents=True, exist_ok=True)
		gen = root / 'pub/static/frontend/Magento/luma/en_US/Df_Core/my/uniform.js'
		src = root / 'app/code/My/Mod/foo.js'
		for fp in (gen, src):
			fp.parent.mkdir(parents=True, exist_ok=True)
			fp.write_text('old', encoding='utf-8')
			os.utime(fp, (time.time() - 120.0, time.time() - 120.0))
		self._seed_denial(root, 'pub/static/frontend/Magento/luma/en_US/Df_Core/my/uniform.js', gate='EXEC-2-TDD-GATE')
		self._seed_denial(root, 'app/code/My/Mod/foo.js', gate='EXEC-2-TDD-GATE')
		tdir = root / 'ꘖ/data/turns'
		self.assertEqual(2, len(UnresolvedActionLedger.read_unresolved(tdir, 'tk66')))
		for fp in (gen, src):
			os.utime(fp, (time.time() + 120.0, time.time() + 120.0))
		rem = UnresolvedActionLedger.read_unresolved(tdir, 'tk66')
		self.assertTrue(1 == len(rem) and rem[0]['target_display'].endswith('foo.js'))
	# 2026-12-27 "Resolve rebuilt generated artifacts and non-retryable FILE-3 denials in UnresolvedActionLedger": https://github.com/dmitry-ai/harness/issues/1046
	# @used-by :mod:`unittest`
	def t12(self) -> None:
		root = self._tmp_root('t12')
		tdir = root / 'ꘖ/data/turns'
		tdir.mkdir(parents=True, exist_ok=True)
		bind = {'session_id': self._CID, 'turn_key': 'tk66', 'turns_dir': tdir}
		f3_deny = {'decision': 'deny', 'reason': 'REJECTED (FILE-3-JOURNAL-GATE): Unsanctioned shell mutations targeting ꘖ/data/turns/**'}
		with patch.object(UnresolvedActionLedger, '_UnresolvedActionLedger__resolve_binding', return_value=bind):
			UnresolvedActionLedger.record_outcome('run_command', {'CommandLine': 'python -c "x"'}, {'cwd': str(root)}, f3_deny)
		self.assertEqual([], UnresolvedActionLedger.read_unresolved(tdir, 'tk66'))
		lp = UnresolvedActionLedger.ledger_path(tdir, 'tk66')
		lp.write_text(json.dumps({'conversation_id': self._CID, 'entries': {'cmd:exe:python:x': {'denied_at': '2026-12-27T06:00:00+00:00', 'gate_name': 'FILE-3-JOURNAL-GATE', 'repo_root': '', 'resolved': False, 'target_display': 'python -', 'target_key': 'cmd:exe:python:x'}}, 'turn_key': 'tk66'}), encoding='utf-8')
		self.assertEqual([], UnresolvedActionLedger.read_unresolved(tdir, 'tk66'))
		self._seed_denial(root)
		self.assertEqual(1, len(UnresolvedActionLedger.read_unresolved(tdir, 'tk66')))
	# 2026-12-27 "Resolve rebuilt generated artifacts and non-retryable FILE-3 denials in UnresolvedActionLedger": https://github.com/dmitry-ai/harness/issues/1046
	# @used-by :mod:`unittest`
	def t13(self) -> None:
		root = self._tmp_root('t13')
		(root / '.git').mkdir(parents=True, exist_ok=True)
		trapped = ('pub/static/.htaccess', 'tests/fixtures/pub/static/sample.js', 'generated/code')
		for rel in trapped:
			fp = root / rel
			fp.parent.mkdir(parents=True, exist_ok=True)
			fp.write_text('x', encoding='utf-8')
			self._seed_denial(root, rel, gate='EXEC-2-TDD-GATE')
			os.utime(fp, (time.time() + 120.0, time.time() + 120.0))
		tdir = root / 'ꘖ/data/turns'
		self.assertEqual(3, len(UnresolvedActionLedger.read_unresolved(tdir, 'tk66')))
		gen = root / 'pub/static/frontend/a.js'
		gen.parent.mkdir(parents=True, exist_ok=True)
		gen.write_text('x', encoding='utf-8')
		self._seed_denial(root, 'pub/static/frontend/a.js', gate='EXEC-2-TDD-GATE')
		orig_stat = Path.stat
		with patch.object(Path, 'stat', autospec=True, side_effect=lambda p: (_ for _ in ()).throw(PermissionError('locked')) if 'a.js' == p.name else orig_stat(p)):
			self.assertEqual(4, len(UnresolvedActionLedger.read_unresolved(tdir, 'tk66')))
	# 2026-12-28
	# "Skip REVIEWER-ISOLATION-GATE denials in UnresolvedActionLedger":
	# https://github.com/dmitry-ai/harness/issues/1153
	# @used-by :mod:`unittest`
	def t14(self) -> None:
		root = self._tmp_root('t14')
		tdir = root / 'ꘖ/data/turns'
		tdir.mkdir(parents=True, exist_ok=True)
		bind = {'session_id': self._CID, 'turn_key': 'tk66', 'turns_dir': tdir}
		ri_deny = {'decision': 'deny', 'reason': 'REJECTED (REVIEWER-ISOLATION-GATE): Disk-writing command blocked inside read-only arch-auditor'}
		with patch.object(UnresolvedActionLedger, '_UnresolvedActionLedger__resolve_binding', return_value=bind):
			UnresolvedActionLedger.record_outcome('run_command', {'CommandLine': 'python -c "x"'}, {'cwd': str(root)}, ri_deny)
		self.assertEqual([], UnresolvedActionLedger.read_unresolved(tdir, 'tk66'))
		lp = UnresolvedActionLedger.ledger_path(tdir, 'tk66')
		lp.write_text(json.dumps({'conversation_id': self._CID, 'entries': {'cmd:exe:cmd:x': {'denied_at': '2026-12-28T01:00:00+00:00', 'gate_name': 'REVIEWER-ISOLATION-GATE', 'repo_root': '', 'resolved': False, 'target_display': 'python -c "x"', 'target_key': 'cmd:exe:cmd:x'}}, 'turn_key': 'tk66'}), encoding='utf-8')
		self.assertEqual([], UnresolvedActionLedger.read_unresolved(tdir, 'tk66'))
	# 2026-12-30
	# "Resolve SCOPE-2 gh issue denials via verified df_github_issue receipts in LandedRepoResolutionSpecification":
	# https://github.com/dmitry-ai/harness/issues/1377
	# @used-by :mod:`unittest`
	def t15(self) -> None:
		root = self._tmp_root('t15')
		tdir = root / 'ꘖ/data/turns'
		tdir.mkdir(parents=True, exist_ok=True)
		entries = {'cmd:exe:curl:x': {'denied_at': '2026-12-30T11:04:10+00:00', 'gate_name': 'SCOPE-2-EXTERNAL-WRITE-GATE', 'reason': 'REJECTED (SCOPE-2-EXTERNAL-WRITE-GATE): Direct external API write prohibited', 'repo_root': str(root), 'resolved': False, 'target_display': 'curl -X POST https://api.example.test', 'target_key': 'cmd:exe:curl:x', 'tool_name': 'run_command'}, 'cmd:exe:gh:x': {'denied_at': '2026-12-30T11:04:10+00:00', 'gate_name': 'SCOPE-2-EXTERNAL-WRITE-GATE', 'reason': 'REJECTED (SCOPE-2-EXTERNAL-WRITE-GATE): EXEC-5 / SCOPE-2: Direct gh issue write commands in the shell are prohibited; use df_github_issue.py with UTF-8 file input.', 'repo_root': str(root), 'resolved': False, 'target_display': 'gh issue reopen 1337 -R dmitry-ai/harness', 'target_key': 'cmd:exe:gh:x', 'tool_name': 'run_command'}}
		UnresolvedActionLedger.ledger_path(tdir, 'tk66').write_text(json.dumps({'conversation_id': self._CID, 'entries': entries, 'turn_key': 'tk66'}), encoding='utf-8')
		rec_p = tdir / ExecutionReceiptRepository.RECEIPT_FILENAME
		bad = [{'action': 'fetch', 'conversation_id': self._CID, 'exit_code': 0, 'kind': 'issue_action', 'ts': '2026-12-30T11:05:00+00:00'}, {'action': 'edit', 'conversation_id': self._CID, 'exit_code': 1, 'kind': 'issue_action', 'ts': '2026-12-30T11:05:01+00:00'}, {'action': 'edit', 'conversation_id': self._CID, 'exit_code': 0, 'kind': 'issue_action', 'ts': '2026-12-30T11:00:00+00:00'}, {'action': 'edit', 'conversation_id': '22222222-2222-4222-8222-222222222222', 'exit_code': 0, 'kind': 'issue_action', 'ts': '2026-12-30T11:05:02+00:00'}]
		rec_p.write_text('\n'.join((json.dumps(r) for r in bad)) + '\n', encoding='utf-8')
		with patch.object(ExecutionReceiptRepository, 'resolve_turns_dir', return_value=tdir):
			self.assertEqual(['cmd:exe:curl:x', 'cmd:exe:gh:x'], [e['target_key'] for e in UnresolvedActionLedger.read_unresolved(tdir, 'tk66', conversation_id=self._CID)])
			rec_p.write_text(rec_p.read_text(encoding='utf-8') + json.dumps({'action': 'edit', 'conversation_id': self._CID, 'exit_code': 0, 'kind': 'issue_action', 'ts': '2026-12-30T11:05:10+00:00'}) + '\n', encoding='utf-8')
			spec = LandedRepoResolutionSpecification.for_turns([tdir], self._CID, lambda p: str(p).lower())
			self.assertTrue(spec.is_entry_resolved(entries['cmd:exe:gh:x'], ExecutionReceiptRepository.parse_iso_ts('2026-12-30T11:04:10+00:00')))
			self.assertEqual(['cmd:exe:curl:x'], [e['target_key'] for e in UnresolvedActionLedger.read_unresolved(tdir, 'tk66', conversation_id=self._CID)])
	# 2026-12-31
	# "Resolve nested-repo landings for superseded cleanups in LandedRepoResolutionSpecification":
	# https://github.com/dmitry-ai/harness/issues/1518
	# @used-by :mod:`unittest`
	def t16(self) -> None:
		root = self._tmp_root('t16')
		tdir, ws, sib = (root / 'ꘖ/data/turns', root / 'ws', root / 'ws2')
		tdir.mkdir(parents=True, exist_ok=True)
		nested, wt_m, wt_l = (ws / 'Ⰿ/≻/♕/⛯', ws / 'ꘖ/data/worktrees/w_meta', ws / 'ꘖ/data/worktrees/w_late')
		entries = {'file:m': {'denied_at': '2026-12-31T10:00:00+00:00', 'gate_name': 'EXEC-5-ISSUE-FIRST-GATE', 'repo_root': wt_m.as_posix(), 'resolved': False, 'target_display': 'm', 'target_key': 'file:m', 'tool_name': 'write_file'}, 'file:l': {'denied_at': '2026-12-31T10:06:30+00:00', 'gate_name': 'EXEC-5-ISSUE-FIRST-GATE', 'repo_root': wt_l.as_posix(), 'resolved': False, 'target_display': 'l', 'target_key': 'file:l', 'tool_name': 'write_file'}}
		UnresolvedActionLedger.ledger_path(tdir, 'tk66').write_text(json.dumps({'conversation_id': self._CID, 'entries': entries, 'turn_key': 'tk66'}), encoding='utf-8')
		rec_p = tdir / ExecutionReceiptRepository.RECEIPT_FILENAME
		base_recs = [{'branch': 'task/w_meta', 'conversation_id': self._CID, 'kind': 'worktree_cleanup', 'main_repo': ws.as_posix(), 'ok': True, 'ts': '2026-12-31T10:01:00+00:00', 'worktree_path': wt_m.as_posix()}, {'branch': 'task/w_late', 'conversation_id': self._CID, 'kind': 'worktree_cleanup', 'main_repo': ws.as_posix(), 'ok': True, 'ts': '2026-12-31T10:07:00+00:00', 'worktree_path': wt_l.as_posix()}, {'branch': 'task/s', 'conversation_id': self._CID, 'kind': 'worktree_land', 'main_repo': sib.as_posix(), 'ok': True, 'ts': '2026-12-31T10:05:00+00:00', 'worktree_path': (sib / 'ꘖ/data/worktrees/s').as_posix()}]
		rec_p.write_text('\n'.join((json.dumps(r) for r in base_recs)) + '\n', encoding='utf-8')
		with patch.object(ExecutionReceiptRepository, 'resolve_turns_dir', return_value=tdir):
			self.assertEqual(['file:l', 'file:m'], [e['target_key'] for e in UnresolvedActionLedger.read_unresolved(tdir, 'tk66', conversation_id=self._CID)])
			rec_p.write_text(rec_p.read_text(encoding='utf-8') + json.dumps({'branch': 'task/c', 'conversation_id': self._CID, 'kind': 'worktree_land', 'main_repo': nested.as_posix(), 'ok': True, 'ts': '2026-12-31T10:06:00+00:00', 'worktree_path': (ws / 'ꘖ/data/worktrees/c').as_posix()}) + '\n', encoding='utf-8')
			self.assertEqual(['file:l'], [e['target_key'] for e in UnresolvedActionLedger.read_unresolved(tdir, 'tk66', conversation_id=self._CID)])
	# 2026-12-27 "Wire unconditional unfinished-work refusal banner across completion and stop gates": https://github.com/dmitry-ai/harness/issues/1033
	# @used-by :meth:`T66.t1()`
	# @used-by :meth:`T66.t10()`
	# @used-by :meth:`T66.t2()`
	# @used-by :meth:`T66.t3()`
	# @used-by :meth:`T66.t4()`
	# @used-by :meth:`T66.t7()`
	# @used-by :meth:`T66.t8()`
	@classmethod
	def _ctx(cls, root: Path, resp: str, pol: TurnAspectPolicy, extra: dict | None=None) -> dict:
		ok = {'verified': True}
		base = {'addon_obs_chk': ok, 'arch_chk': ok, 'aspect_policy': pol, 'comp_chk': ok, 'del_chk': ok, 'doc4_errs': [], 'ephemeral_artifact_link_chk': ok, 'evicted_cited': [], 'exec5_chk': ok, 'heading_numbering_chk': ok, 'hook_crash_chk': ok, 'http_chk': ok, 'issue_first_chk': ok, 'lang_errs': [], 'lifecycle_chk': ok, 'link_errs': [], 'native': {'conversation_id': cls._CID, 'platform': 'antigravity'}, 'plan_deliverable_chk': ok, 'prob_errs': [], 'problem_report_chk': ok, 'response': resp, 'role': 'primary', 'root': root, 'scatter_banner_chk': {'issues': [], 'valid': True}, 'scope_deferral_chk': ok, 'source_errs': [], 'tdd_chk': ok, 'turn': {'requests': [{'id': 'r1', 'native_step': 1, 'text': 'Update C:/server configs'}]}, 'turn_key': 'tk66', 'turns_dir': root / 'ꘖ/data/turns', 'value': {'conversation_id': cls._CID, 'key': 'tk66'}, 'verification_observability_chk': ok, 'wf_errs': []}
		if extra:
			base.update(extra)
		return base
	# 2026-12-27 "Wire unconditional unfinished-work refusal banner across completion and stop gates": https://github.com/dmitry-ai/harness/issues/1033
	# @used-by :meth:`T66.t4()`
	# @used-by :meth:`T66.t8()`
	@classmethod
	def _fake_extractor(cls, flag: bool, items: list[str]):
		# @used-by :meth:`T66._fake_extractor()`
		def _extract(prompt: str, timeout: float=10.0) -> dict:
			m = cls._PK_RE.search(prompt)
			sha = m.group(1) if None is not m else ''
			return {'model': 'stub', 'platform': 'antigravity', 'raw_text': json.dumps({'has_unfulfilled_or_delegated_to_user_work': flag, 'package_sha256': sha, 'schema_version': 1, 'unfinished_items': items})}
		return type('_Ext', (), {'extract': staticmethod(_extract)})()
	# 2026-12-27 "Wire unconditional unfinished-work refusal banner across completion and stop gates": https://github.com/dmitry-ai/harness/issues/1033
	# @used-by :meth:`T66.t5()`
	@classmethod
	def _mk_preparer(cls, root: Path, resp: str, val: dict, extra_ops: dict | None=None) -> AnswerPreparer:
		tdir = root / 'ꘖ/data/turns'
		tdir.mkdir(parents=True, exist_ok=True)
		rf = root / 'prepared.md'
		rf.write_text(resp, encoding='utf-8')
		# @used-by :meth:`T66._mk_preparer()`
		def _rec(*_a, **_k):
			sha = hashlib.sha256(rf.read_bytes()).hexdigest()
			return ({'body_sha256': sha, 'group_file': str(root / 'g.json'), 'journal_steps': [1], 'response_file': str(rf), 'response_sha256': sha}, {'verified': True})
		ops = {'code_lifecycle_status': lambda *_a, **_k: {'verified': True, 'violations': []}, 'folder': lambda _r: tdir, 'issue_first_status': lambda *_a, **_k: {'verified': True, 'violations': []}, 'lang_issues': lambda *_a, **_k: [], 'now': lambda: '2026-12-27T00:00:00Z', 'persist': lambda _p, _v: None, 'record': _rec, 'state': lambda _r, _n, _t: (tdir / 'tk66.json', val), 'tdd_status': lambda *_a, **_k: {'verified': True, 'violations': []}}
		if extra_ops:
			ops.update(extra_ops)
		return AnswerPreparer(root, resp, {'turn_key': 'tk66'}, {'conversation_id': cls._CID, 'platform': 'antigravity'}, {'requests': [{'id': 'r1', 'native_step': 1, 'text': 'Update C:/server configs'}]}, _ops=ops)
	# 2026-12-27 "Wire unconditional unfinished-work refusal banner across completion and stop gates": https://github.com/dmitry-ai/harness/issues/1033
	# @used-by :meth:`T66.t1()`
	# @used-by :meth:`T66.t11()`
	# @used-by :meth:`T66.t12()`
	# @used-by :meth:`T66.t13()`
	# @used-by :meth:`T66.t2()`
	# @used-by :meth:`T66.t3()`
	# @used-by :meth:`T66.t5()`
	# @used-by :meth:`T66.t6()`
	# @used-by :meth:`T66.t7()`
	# @used-by :meth:`T66.t8()`
	@classmethod
	def _seed_denial(cls, root: Path, rel: str='server/apache/conf/sites/12190-m-latest.conf', decision: str='deny', gate: str='EXEC-5-WORKTREE-GATE') -> str:
		tdir = root / 'ꘖ/data/turns'
		tdir.mkdir(parents=True, exist_ok=True)
		path = (root / rel).as_posix()
		dec = {'decision': decision, 'gate': gate, 'reason': f'REJECTED ({gate}): blocked server edit'} if 'deny' == decision else {'decision': 'allow'}
		with patch.object(UnresolvedActionLedger, '_UnresolvedActionLedger__resolve_binding', return_value={'session_id': cls._CID, 'turn_key': 'tk66', 'turns_dir': tdir}):
			UnresolvedActionLedger.record_outcome('edit_file', {'Path': path}, {'cwd': str(root)}, dec)
		return path
	# 2026-12-27 "Wire unconditional unfinished-work refusal banner across completion and stop gates": https://github.com/dmitry-ai/harness/issues/1033
	# @used-by :meth:`T66.t1()`
	# @used-by :meth:`T66.t10()`
	# @used-by :meth:`T66.t11()`
	# @used-by :meth:`T66.t12()`
	# @used-by :meth:`T66.t13()`
	# @used-by :meth:`T66.t14()`
	# @used-by :meth:`T66.t15()`
	# @used-by :meth:`T66.t16()`
	# @used-by :meth:`T66.t2()`
	# @used-by :meth:`T66.t3()`
	# @used-by :meth:`T66.t4()`
	# @used-by :meth:`T66.t5()`
	# @used-by :meth:`T66.t6()`
	# @used-by :meth:`T66.t7()`
	# @used-by :meth:`T66.t8()`
	@classmethod
	def _tmp_root(cls, name: str) -> Path:
		if None is cls._td:
			cls._td = tempfile.TemporaryDirectory()
			atexit.register(cls._td.cleanup)
		root = Path(cls._td.name).resolve() / name
		root.mkdir(parents=True, exist_ok=True)
		return root
	# 2026-12-27 "Wire unconditional unfinished-work refusal banner across completion and stop gates": https://github.com/dmitry-ai/harness/issues/1033
	# @used-by :meth:`T66.t5()`
	# @used-by :meth:`T66.t8()`
	@classmethod
	def _turn_state(cls, root: Path, ap: dict | None=None) -> dict:
		base = {'compaction_check': {'occurred': False, 'verified': True}, 'conversation_id': cls._CID, 'delegation_check': {'aa_partial_read_violations': [], 'verified': True}, 'exec5_check': {'verified': True, 'violations': []}, 'http_fetch_check': {'verified': True, 'violations': []}, 'journal': str(root / 'ꙮ'), 'key': 'tk66', 'prepared': None, 'readiness_check': {'verified': True}, 'status': 'open'}
		if None is not ap:
			base['aspect_policy'] = ap
		return base
