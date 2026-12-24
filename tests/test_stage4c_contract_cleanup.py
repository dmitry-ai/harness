# 2026-12-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-24 "Retire legacy regex consent and journal opt-out parsers into AspectCatalog": https://github.com/dmitry-ai/harness/issues/874
from __future__ import annotations
from pathlib import Path
import json
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
_CID = '44444444-5555-4666-8777-888888888888'
_TK = 'd' * 40
# @used-by :mod:`unittest`
class Stage4cContractCleanupTests(unittest.TestCase):
	# 2026-12-24 "Enforce RefusalBannerSpecification and semantic AskQuestionGate while retiring LitePromptSpecification": https://github.com/dmitry-ai/harness/issues/881
	# @used-by :mod:`unittest`
	def test_01_legacy_regex_parsers_and_modules_are_retired(self) -> None:
		from Df.Harness.lib import hook_stop_ops
		self.assertFalse((SCRIPTS / 'Df/Harness/Gate/LiteModeAuthorizationSpecification.py').exists())
		self.assertFalse((SCRIPTS / 'Df/Harness/Gate/LitePromptSpecification.py').exists())
		self.assertFalse((SCRIPTS / 'Df/Harness/Grounding/MarkdownTablePermissionSpecification.py').exists())
		self.assertFalse(hasattr(hook_stop_ops, '_OPT_OUT_RE'))
	# 2026-12-24 "Enforce RefusalBannerSpecification and semantic AskQuestionGate while retiring LitePromptSpecification": https://github.com/dmitry-ai/harness/issues/881
	# @used-by :mod:`unittest`
	def test_02_lite_prompt_specification_and_ask_question_gate_preserve_prompt_rules(self) -> None:
		from Df.Harness.Gate.AskQuestionGate import AskQuestionGate
		from Df.Harness.Gate.RefusalBannerSpecification import RefusalBannerSpecification
		gate = AskQuestionGate()
		q_stop = {'options': ['(Recommended) Stay in strict mode', 'Authorize one-shot lite override for this turn only'], 'question': 'Stop Gate blocked this turn in a Harness gate loop. Authorize a one-shot lite override for this turn only?'}
		self.assertIsNotNone(gate.check('ask_question', {'questions': [q_stop]}, {}))
		q_ambig = {'options': ['Option A', 'Option B'], 'question': 'Which output directory should we use?'}
		self.assertIsNone(gate.check('ask_question', {'questions': [q_ambig]}, {}))
		self.assertTrue(RefusalBannerSpecification.validate_text('Plain refusal without banner.'))
	# @used-by :mod:`unittest`
	def test_03_journal_required_aspect_drives_stop_gate_opt_out_without_raw_text_regex(self) -> None:
		from Df.Harness.Aspect.AspectCatalog import AspectCatalog
		from Df.Harness.lib.hook_stop_ops import dfh_is_journal_opt_out
		reg = AspectCatalog.default_registry()
		spec = reg.get('file3.journal_required')
		self.assertIsNotNone(spec)
		self.assertTrue(spec.waivable)
		rows = [{'content': 'Answer briefly without journaling please', 'step_index': 0, 'type': 'USER_INPUT'}]
		self.assertFalse(dfh_is_journal_opt_out({'lastUserInput': 'skip journaling'}, rows, 0, None))
		self.assertFalse(dfh_is_journal_opt_out({'lastUserInput': 'skip journaling'}, rows, 0, {'aspect_policy': {'effective': {'grants': {}, 'restrictions': {}}}}))
		self.assertTrue(dfh_is_journal_opt_out({}, rows, 0, {'journal_required': False}))
		self.assertTrue(dfh_is_journal_opt_out({}, rows, 0, {'aspect_policy': {'effective': {'grants': {'file3.journal_required': ['any']}, 'restrictions': {}}}}))
		self.assertTrue(dfh_is_journal_opt_out({}, rows, 0, {'aspect_policy': {'effective': {'grants': {'file3.journal_required': ['chat_reply']}, 'restrictions': {}}}}))
	# @used-by :mod:`unittest`
	def test_04_lite_override_cli_reads_compiled_lite_preset_instead_of_regex_consent(self) -> None:
		from Df.Harness.Gate.LiteOverrideCli import LiteOverrideCli
		from unittest.mock import patch
		native = {'conversation_id': _CID, 'platform': 'antigravity'}
		with tempfile.TemporaryDirectory() as td:
			proj = Path(td).resolve() / 'proj'
			tdir = proj / '\ua616/data/turns'
			tdir.mkdir(parents=True)
			(tdir / f'{_TK}.json').write_text(json.dumps({'conversation_id': _CID, 'key': _TK, 'status': 'open'}), encoding='utf-8')
			deny_res = LiteOverrideCli._LiteOverrideCli__activate_if_consented(proj, native, _TK, {'requests': [{'id': 'r1', 'native_step': 0, 'text': 'Approve one-shot lite override for this turn.'}]}, {'conversation_id': _CID, 'key': _TK, 'status': 'open'}, 'Testing compiled preset requirement for lite-enable.')
			self.assertFalse(deny_res['valid'])
			for bad_st in ({'aspect_policy': {'presets': ['lite']}, 'conversation_id': '', 'key': _TK, 'status': 'open'}, {'aspect_policy': {'presets': ['lite']}, 'conversation_id': _CID, 'key': _TK, 'status': 'delivered'}, {'aspect_policy': {'presets': ['lite']}, 'conversation_id': _CID, 'key': _TK, 'status': 'handed_off'}):
				self.assertIsNone(LiteOverrideCli._LiteOverrideCli__compiled_lite_consent(bad_st, bad_st['conversation_id'], _TK))
			compiled_doc = {'effective': {'grants': {}, 'restrictions': {}}, 'policy_sha256': 'pol-midturn-874', 'presets': ['lite']}
			turn_clar = {'clarifications': [{'answer_step': 5, 'answers': [{'id': 'q1', 'text': 'Authorize one-shot lite override for this turn only'}]}], 'requests': [{'id': 'r1', 'native_step': 0, 'text': 'Fix task'}]}
			with patch('Df.Harness.Policy.PolicyCompilerService.PolicyCompilerService.compile_turn_policy', return_value=compiled_doc) as m_comp:
				ok_res = LiteOverrideCli._LiteOverrideCli__activate_if_consented(proj, native, _TK, turn_clar, {'conversation_id': _CID, 'key': _TK, 'status': 'open'}, 'Testing mid-turn clarification policy refresh.')
			self.assertEqual(1, m_comp.call_count)
			self.assertTrue(ok_res['valid'], ok_res)
			self.assertEqual('aspect_policy_preset', ok_res['lease']['consent_source'])
	# @used-by :mod:`unittest`
	def test_05_journal_required_check_via_gate_engine_and_stop_gate_handoff_opt_out(self) -> None:
		from Df.Harness.Aspect.AspectCatalog import AspectCatalog
		from Df.Harness.Aspect.GateEngine import GateEngine
		from Df.Harness.Aspect.Stage import Stage
		from Df.Harness.Aspect.StageAdapter import StageAdapter
		from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
		from Df.Harness.Hook.StopGate import StopGate
		engine = GateEngine(AspectCatalog.default_registry())
		open_st = {'conversation_id': _CID, 'key': _TK, 'status': 'open'}
		self.assertEqual(1, len(engine.evaluate(Stage.TURN_STOP, *StageAdapter.for_turn_stop(open_st))['violations']))
		prep_st = {'conversation_id': _CID, 'key': _TK, 'prepared': {'response_file': 'a.md'}, 'status': 'prepared'}
		self.assertEqual(0, len(engine.evaluate(Stage.TURN_STOP, *StageAdapter.for_turn_stop(prep_st))['violations']))
		bad_rc = {**prep_st, 'readiness_check': {'verified': False}}
		self.assertEqual(1, len(engine.evaluate(Stage.TURN_STOP, *StageAdapter.for_turn_stop(bad_rc))['violations']))
		opt_st = {**open_st, 'journal_required': False}
		self.assertEqual(0, len(engine.evaluate(Stage.TURN_STOP, *StageAdapter.for_turn_stop(opt_st))['violations']))
		pol = TurnAspectPolicy.from_dict({'effective': {'grants': {'file3.journal_required': ['chat_reply']}, 'restrictions': {}}})
		self.assertEqual(0, len(engine.evaluate(Stage.TURN_STOP, *StageAdapter.for_turn_stop(open_st, policy=pol), policy=pol)['violations']))
		with tempfile.TemporaryDirectory() as td:
			target_root = Path(td).resolve() / 'target'
			tdir = target_root / '\ua616/data/turns'
			tdir.mkdir(parents=True)
			t_state = {'aspect_policy': {'effective': {'grants': {'file3.journal_required': ['chat_reply']}, 'restrictions': {}}}, 'conversation_id': _CID, 'key': _TK, 'native_start_step': 0, 'status': 'open'}
			(tdir / f'{_TK}.json').write_text(json.dumps(t_state), encoding='utf-8')
			gate = StopGate({})
			ctx = {'canon_root': Path(td).resolve(), 'session_id': _CID}
			s_ctx = {'last_user_step': 0, 'matched_state': {'handed_off_to': {'project_root': str(target_root)}, 'status': 'handed_off'}, 'rows': [], 'segment': [], 't_dir': tdir}
			self.assertEqual({'decision': 'allow'}, gate._StopGate__evaluate_handoff(ctx, s_ctx))
	# 2026-12-24 "Enforce RefusalBannerSpecification and semantic AskQuestionGate while retiring LitePromptSpecification": https://github.com/dmitry-ai/harness/issues/881
	# @used-by :mod:`unittest`
	def test_06_hot_hook_budgets_preserved_after_stage4c_cleanup(self) -> None:
		from Df.Harness.lib.hook_budget_ops import dfh_evaluate_hot_hook_transitive_budgets
		targets = ('scripts/Df/Harness/Gate/AskQuestionGate.py', 'scripts/Df/Harness/Gate/RefusalBannerSpecification.py', 'scripts/Df/Harness/Hook/StopGate.py', 'scripts/Df/Harness/lib/hook_stop_ops.py')
		self.assertEqual([], dfh_evaluate_hot_hook_transitive_budgets(WT_ROOT, targets))
if '__main__' == __name__:
	unittest.main()