# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# "Implement PostDecisionObserver layer and FailfastMutator stage adapters":
# https://github.com/dmitry-ai/harness/issues/846
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
class AspectObserversAndMutatorsTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_failfast_mutator_normalizes_and_denies_via_gate_engine(self) -> None:
		from Df.Harness.Aspect.AspectRegistry import AspectRegistry
		from Df.Harness.Aspect.FailfastMutator import FailfastMutator
		from Df.Harness.Aspect.GateEngine import GateEngine
		from Df.Harness.Aspect.Stage import Stage
		from Df.Harness.Aspect.StageAdapter import StageAdapter
		from Df.Harness.Aspect.ToolCallMutator import ToolCallMutator
		mut = FailfastMutator()
		self.assertIsInstance(mut, ToolCallMutator)
		tgt, ctx = StageAdapter.for_pre_tool({'cwd': str(WT_ROOT), 'toolCall': {'name': 'run_command', 'args': {'CommandLine': 'pytest tests/test_a.py', 'WaitMsBeforeAsync': 500}}})
		self.assertEqual((None, None), mut.mutate(Stage.ANSWER_PREPARE, tgt, ctx))
		self.assertIsNone(ToolCallMutator.mutate(mut, Stage.PRE_TOOL, tgt, ctx))
		eng = GateEngine(AspectRegistry(), mutators=(mut,))
		with patch('agent_tools.failfast_gate.evaluate_pre_tool_use_test_failfast', return_value=(None, {'CommandLine': 'pytest -x tests/test_a.py', 'WaitMsBeforeAsync': 10000})):
			ok_r = eng.evaluate(Stage.PRE_TOOL, tgt, ctx)
		self.assertEqual('allow', ok_r['decision'])
		self.assertEqual({'CommandLine': 'pytest -x tests/test_a.py', 'WaitMsBeforeAsync': 10000}, ok_r['overwrite'])
		with patch('agent_tools.failfast_gate.evaluate_pre_tool_use_test_failfast', return_value=('missing timeout', None)):
			dn_r = eng.evaluate(Stage.PRE_TOOL, tgt, ctx)
		self.assertEqual('deny', dn_r['decision'])
		self.assertIsNone(dn_r['overwrite'])
		self.assertEqual('EXEC-2-TEST-FAILFAST-GATE', dn_r['violations'][0].aspect_id)
		self.assertIn('missing timeout', dn_r['violations'][0].message)
		oc_tgt, oc_ctx = StageAdapter.for_pre_tool({'cwd': str(WT_ROOT), 'toolCall': {'name': 'run_command', 'args': {'command': 'pytest tests/test_a.py'}}})
		self.assertEqual('pytest tests/test_a.py', oc_ctx.tool_args.get('CommandLine'))
		class _DenyMut:
			# @used-by :meth:`AspectObserversAndMutatorsTests.test_01_failfast_mutator_normalizes_and_denies_via_gate_engine()`
			def mutate(self, stage, target, ctx) -> tuple[str | None, dict | None]:
				return ('second-denied', None)
		with patch('agent_tools.failfast_gate.evaluate_pre_tool_use_test_failfast', return_value=(None, {'CommandLine': 'pytest -x tests/test_a.py'})):
			combo_r = GateEngine(AspectRegistry(), mutators=(mut, _DenyMut())).evaluate(Stage.PRE_TOOL, oc_tgt, oc_ctx)
		self.assertEqual(('deny', None), (combo_r['decision'], combo_r['overwrite']))
	# @used-by :mod:`unittest`
	def test_02_observers_fire_under_full_policy_bypass_and_skip_allow_receipts_on_deny(self) -> None:
		from Df.Harness.Aspect.AspectRegistry import AspectRegistry
		from Df.Harness.Aspect.AspectSpec import AspectSpec
		from Df.Harness.Aspect.GateEngine import GateEngine
		from Df.Harness.Aspect.Observers.PreToolReceiptObserver import PreToolReceiptObserver
		from Df.Harness.Aspect.Observers.StallCircuitObserver import StallCircuitObserver
		from Df.Harness.Aspect.Polarity import Polarity
		from Df.Harness.Aspect.PostDecisionObserver import PostDecisionObserver
		from Df.Harness.Aspect.Stage import Stage
		from Df.Harness.Aspect.StageAdapter import StageAdapter
		from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
		reg = AspectRegistry()
		reg.register(AspectSpec(id='doc4.markdown_table', rule_ref='DOC-4', polarity=Polarity.DEFAULT_ENFORCED, waivable=True, stages=frozenset({Stage.PRE_TOOL}), allowed_surfaces=frozenset({'any'}), module_path='_unused_mod', class_name='Unused'))
		rcpt_obs, stall_obs = (PreToolReceiptObserver(), StallCircuitObserver())
		self.assertIsInstance(rcpt_obs, PostDecisionObserver)
		self.assertIsInstance(stall_obs, PostDecisionObserver)
		eng = GateEngine(reg, observers=(rcpt_obs, stall_obs))
		pol = TurnAspectPolicy.from_dict({'effective': {'grants': {'doc4.markdown_table': ['any']}}, 'policy_sha256': 'p'})
		with tempfile.TemporaryDirectory() as td:
			wt = Path(td)
			(wt / '.git').write_text('gitdir: /tmp/x\n', encoding='utf-8')
			pyf = wt / 'app.py'
			payload = {'conversationId': 'cid-1', 'cwd': str(wt), 'toolCall': {'name': 'write_file', 'args': {'Path': str(pyf), 'Content': 'x = 1\n'}}}
			tgt, ctx = StageAdapter.for_pre_tool(payload)
			self.assertIsNone(PostDecisionObserver.on_decision(rcpt_obs, Stage.PRE_TOOL, tgt, ctx, {'decision': 'deny'}, ()))
			with patch('Df.Harness.Arch.WorktreeAuditPolicy.WorktreeAuditPolicy.record_allowed_worktree_edit') as p_wt, patch('Df.Harness.Tdd.WriteClassificationReceipt.WriteClassificationReceipt.record_allowed_write') as p_wc, patch('Df.Harness.Gate.TurnTelemetryRecorder.TurnTelemetryRecorder.record_allowed_telemetry') as p_tt, patch('Df.Harness.Gate.StallCircuitGate.StallCircuitGate.record_outcome') as p_st:
				res = eng.evaluate(Stage.PRE_TOOL, tgt, ctx, pol)
				self.assertEqual('allow', res['decision'])
				self.assertEqual((1, 1, 1, 1), (p_wt.call_count, p_wc.call_count, p_tt.call_count, p_st.call_count))
	# @used-by :mod:`unittest`
	def test_03_read_digest_and_deny_stall_observers_and_all_stage_adapters(self) -> None:
		from Df.Harness.Aspect.Observers.PreToolReceiptObserver import PreToolReceiptObserver
		from Df.Harness.Aspect.Observers.StallCircuitObserver import StallCircuitObserver
		from Df.Harness.Aspect.Stage import Stage
		from Df.Harness.Aspect.StageAdapter import StageAdapter
		from Df.Harness.Aspect.Violation import Violation
		read_payload = {'conversationId': 'cid-2', 'cwd': str(WT_ROOT), 'toolCall': {'name': 'read_file', 'args': {'Path': 'notes.md'}}}
		r_tgt, r_ctx = StageAdapter.for_pre_tool(read_payload)
		with patch('Df.Harness.Completion.CompactionHashVerifier.CompactionHashVerifier.record_pre_read_digest') as p_rd:
			PreToolReceiptObserver().on_decision(Stage.PRE_TOOL, r_tgt, r_ctx, {'decision': 'allow'}, ())
			PreToolReceiptObserver().on_decision(Stage.PRE_TOOL, r_tgt, r_ctx, {'decision': 'deny'}, ())
			self.assertEqual(1, p_rd.call_count)
		w_tgt, w_ctx = StageAdapter.for_pre_tool({'cwd': str(WT_ROOT), 'toolCall': {'name': 'write_file', 'args': {'Path': 'a.md'}}})
		deny_dec = {'decision': 'deny', 'violations': (Violation(aspect_id='doc4.hard_break', rule_ref='DOC-4', message='bad'),)}
		with patch('Df.Harness.Gate.StallCircuitGate.StallCircuitGate.record_outcome') as p_st:
			StallCircuitObserver().on_decision(Stage.PRE_TOOL, w_tgt, w_ctx, deny_dec, ())
			self.assertEqual(1, p_st.call_count)
			self.assertEqual('doc4.hard_break', p_st.call_args.kwargs['denied_gate'])
		ap_t, ap_c = StageAdapter.for_answer_prepare('Hello.  \n', surface='chat_reply', path='reply.md')
		gs_t, gs_c = StageAdapter.for_git_staged('scripts/a.py', 'x = 1\n', baseline_text='x = 0\n', repo_root=str(WT_ROOT))
		ts_t, ts_c = StageAdapter.for_turn_stop({'prepared': {'response_file': 'reply.md'}}, raw_text='Hello.  \n')
		self.assertEqual((Stage.ANSWER_PREPARE, 'chat_reply', 'Hello.  \n'), (ap_c.stage, ap_t.surface, ap_c.raw_text()))
		self.assertEqual((Stage.GIT_STAGED, '.py', 'x = 0\n'), (gs_c.stage, gs_t.file_ext, gs_c.baseline_text()))
		self.assertEqual((Stage.TURN_STOP, 'chat_reply'), (ts_c.stage, ts_t.surface))
		with tempfile.TemporaryDirectory() as td:
			rel_f = Path(td) / 'notes.md'
			rel_f.write_text('old baseline\n', encoding='utf-8')
			r_t, r_c = StageAdapter.for_pre_tool({'cwd': td, 'toolCall': {'name': 'write_file', 'args': {'Path': 'notes.md', 'Content': 'new body\n'}}})
			self.assertEqual((str(rel_f.resolve()), 'old baseline\n'), (r_t.path, r_c.baseline_text()))
			_, n_c = StageAdapter.for_pre_tool({'cwd': td, 'toolCall': {'name': 'write_file', 'args': {'Path': 'notes.md', 'Content': None}}})
			self.assertEqual('old baseline\n', n_c.raw_text())
	# @used-by :mod:`unittest`
	def test_04_observers_and_adapters_preserve_hook_startup_budgets(self) -> None:
		from Df.Harness.lib.hook_budget_ops import dfh_evaluate_hot_hook_transitive_budgets
		rels = [
			'scripts/Df/Harness/Aspect/FailfastMutator.py',
			'scripts/Df/Harness/Aspect/GateEngine.py',
			'scripts/Df/Harness/Aspect/Observers/PreToolReceiptObserver.py',
			'scripts/Df/Harness/Aspect/Observers/StallCircuitObserver.py',
			'scripts/Df/Harness/Aspect/PostDecisionObserver.py',
			'scripts/Df/Harness/Aspect/StageAdapter.py',
			'scripts/Df/Harness/Aspect/ToolCallMutator.py',
		]
		self.assertEqual([], dfh_evaluate_hot_hook_transitive_budgets(WT_ROOT, rels))
		for rel in rels:
			top = '\n'.join((ln for ln in (WT_ROOT / rel).read_text(encoding='utf-8').splitlines() if ln.startswith(('from ', 'import '))))
			self.assertNotIn('agent_tools', top, rel)
			self.assertNotIn('Df.Harness.Arch', top, rel)
			self.assertNotIn('Df.Harness.Completion', top, rel)
if '__main__' == __name__:
	unittest.main()