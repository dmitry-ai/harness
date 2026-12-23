# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# "Implement StageContext flyweight providers and GateEngine pipeline":
# https://github.com/dmitry-ai/harness/issues/845
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
import sys
import tempfile
import types
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
class AspectGateEngineTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_turn_aspect_policy_polarities_and_from_dict(self) -> None:
		from Df.Harness.Aspect.AspectSpec import AspectSpec
		from Df.Harness.Aspect.Polarity import Polarity
		from Df.Harness.Aspect.Stage import Stage
		from Df.Harness.Aspect.TargetDescriptor import TargetDescriptor
		from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
		empty = TurnAspectPolicy.empty()
		pol = TurnAspectPolicy.from_dict({
			'effective': {
				'grants': {'doc4.markdown_table': ['chat_reply'], 'file3.turn_state_perimeter': ['any']},
				'restrictions': {'turn.read_only': ['any']},
			},
			'policy_sha256': 'abc123',
			'policy_verification_required': True,
			'presets': ['lite'],
		})
		hard = AspectSpec(id='file3.turn_state_perimeter', rule_ref='FILE-3', polarity=Polarity.HARD_INVARIANT, waivable=False, stages=frozenset({Stage.PRE_TOOL}), allowed_surfaces=frozenset({'any'}), module_path='m', class_name='C')
		waiv = AspectSpec(id='doc4.markdown_table', rule_ref='DOC-4', polarity=Polarity.DEFAULT_ENFORCED, waivable=True, stages=frozenset({Stage.ANSWER_PREPARE}), allowed_surfaces=frozenset({'chat_reply', 'rule_file'}), module_path='m', class_name='C')
		opt = AspectSpec(id='turn.read_only', rule_ref='SCOPE-1', polarity=Polarity.OPT_IN_RESTRICTION, waivable=True, stages=frozenset({Stage.PRE_TOOL}), allowed_surfaces=frozenset({'any'}), module_path='m', class_name='C')
		chat_t = TargetDescriptor(surface='chat_reply')
		rule_t = TargetDescriptor(surface='rule_file')
		self.assertTrue(pol.is_active(hard, chat_t))
		self.assertFalse(pol.is_active(waiv, chat_t))
		self.assertTrue(pol.is_active(waiv, rule_t))
		self.assertFalse(empty.is_active(opt, chat_t))
		self.assertTrue(pol.is_active(opt, chat_t))
		self.assertEqual('GRANT', (pol.applied_event(waiv, chat_t) or {}).get('action'))
		self.assertEqual('RESTRICT', (pol.applied_event(opt, chat_t) or {}).get('action'))
		self.assertIsNone(pol.applied_event(hard, chat_t))
		self.assertEqual(('abc123', True, frozenset({'lite'})), (pol.policy_sha256, pol.policy_verification_required, pol.presets))
	# @used-by :mod:`unittest`
	def test_02_stage_context_memoizes_all_lazy_providers_once(self) -> None:
		from Df.Harness.Aspect.Providers.CommandAstProvider import CommandAstProvider
		from Df.Harness.Aspect.Providers.CommonMarkProvider import CommonMarkProvider
		from Df.Harness.Aspect.Providers.PythonAstProvider import PythonAstProvider
		from Df.Harness.Aspect.Providers.Tier0IndexProvider import Tier0IndexProvider
		from Df.Harness.Aspect.Stage import Stage
		from Df.Harness.Aspect.StageContext import StageContext
		from Df.Harness.Aspect.TargetDescriptor import TargetDescriptor
		with tempfile.TemporaryDirectory() as td:
			root = Path(td)
			src_f = root / 'sample.py'
			src_f.write_text('x = 1\n', encoding='utf-8')
			(root / 'source.md').write_text('Metric: 42\n', encoding='utf-8')
			tgt = TargetDescriptor(surface='code_file', path=str(src_f), tool_name='run_command', file_ext='.py', repo_root=str(root))
			ctx = StageContext(stage=Stage.PRE_TOOL, target=tgt, tool_args={'CommandLine': 'python -V'}, extra={'tier0_paths': [str(root / 'source.md')]})
			with patch.object(CommonMarkProvider, 'parse', wraps=CommonMarkProvider.parse) as p_cm, patch.object(PythonAstProvider, 'parse', wraps=PythonAstProvider.parse) as p_py, patch.object(CommandAstProvider, 'parse', wraps=CommandAstProvider.parse) as p_cmd, patch.object(Tier0IndexProvider, 'build', wraps=Tier0IndexProvider.build) as p_t0:
				self.assertEqual('x = 1\n', ctx.raw_text())
				self.assertIsNone(ctx.baseline_text())
				pre_ctx = StageContext(stage=Stage.PRE_TOOL, target=tgt, raw_text='x = 2\n')
				self.assertEqual('x = 1\n', pre_ctx.baseline_text())
				self.assertIs(pre_ctx.for_baseline(), pre_ctx.for_baseline())
				self.assertIsNone(pre_ctx.for_baseline().baseline_text())
				self.assertIs(ctx.commonmark_tokens(), ctx.commonmark_tokens())
				self.assertIs(ctx.py_ast(), ctx.py_ast())
				self.assertIs(ctx.parsed_commands(), ctx.parsed_commands())
				self.assertIs(ctx.tier0_index(), ctx.tier0_index())
				with self.assertRaises(TypeError):
					ctx.tier0_index()['mut'] = 'bad'
				self.assertEqual(1, p_cm.call_count)
				self.assertEqual(1, p_py.call_count)
				self.assertEqual(1, p_cmd.call_count)
				self.assertEqual(1, p_t0.call_count)
			self.assertIsNone(PythonAstProvider.parse('def broken(:\n'))
			with patch.dict(sys.modules, {'markdown_it': None}):
				self.assertEqual((), CommonMarkProvider.parse('# Title\n'))
			self.assertEqual('custom', ctx.get_or_compute('k', lambda: 'custom'))
			self.assertEqual('custom', ctx.get_or_compute('k', lambda: 'other'))
			ctx2 = ctx.with_tool_args({'CommandLine': 'git status'})
			self.assertEqual('git', ctx2.parsed_commands()[0].executable)
	# @used-by :mod:`unittest`
	def test_03_gate_engine_short_circuits_granted_aspect_with_zero_imports_and_runs_observers(self) -> None:
		from Df.Harness.Aspect.AspectRegistry import AspectRegistry
		from Df.Harness.Aspect.AspectSpec import AspectSpec
		from Df.Harness.Aspect.GateEngine import GateEngine
		from Df.Harness.Aspect.Polarity import Polarity
		from Df.Harness.Aspect.Stage import Stage
		from Df.Harness.Aspect.StageContext import StageContext
		from Df.Harness.Aspect.TargetDescriptor import TargetDescriptor
		from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
		ghost = '_aspect_engine_never_imported_mod'
		sys.modules.pop(ghost, None)
		reg = AspectRegistry()
		reg.register(AspectSpec(id='doc4.markdown_table', rule_ref='DOC-4', polarity=Polarity.DEFAULT_ENFORCED, waivable=True, stages=frozenset({Stage.ANSWER_PREPARE}), allowed_surfaces=frozenset({'chat_reply'}), module_path=ghost, class_name='NeverLoaded'))
		observed: list[tuple] = []
		class _Obs:
			# 2026-12-23 "Implement PostDecisionObserver layer and FailfastMutator stage adapters": https://github.com/dmitry-ai/harness/issues/846
			# @used-by :meth:`AspectGateEngineTests.test_03_gate_engine_short_circuits_granted_aspect_with_zero_imports_and_runs_observers()`
			def on_decision(self, stage, target, ctx, decision, applied_events) -> None:
				observed.append((stage, target.surface, decision['decision'], len(applied_events)))
		pol = TurnAspectPolicy.from_dict({'effective': {'grants': {'doc4.markdown_table': ['chat_reply']}}, 'policy_sha256': 'p1'})
		eng = GateEngine(reg, observers=(_Obs(),))
		tgt = TargetDescriptor(surface='chat_reply')
		res = eng.evaluate(Stage.ANSWER_PREPARE, tgt, StageContext(stage=Stage.ANSWER_PREPARE, target=tgt, raw_text='| a | b |\n'), pol)
		self.assertEqual('allow', res['decision'])
		self.assertEqual((), res['violations'])
		self.assertNotIn(ghost, sys.modules)
		self.assertEqual([(Stage.ANSWER_PREPARE, 'chat_reply', 'allow', 1)], observed)
	# @used-by :mod:`unittest`
	def test_04_gate_engine_applies_ratchet_and_mutators(self) -> None:
		from Df.Harness.Aspect.AspectRegistry import AspectRegistry
		from Df.Harness.Aspect.AspectSpec import AspectSpec
		from Df.Harness.Aspect.GateEngine import GateEngine
		from Df.Harness.Aspect.Polarity import Polarity
		from Df.Harness.Aspect.Stage import Stage
		from Df.Harness.Aspect.StageContext import StageContext
		from Df.Harness.Aspect.TargetDescriptor import TargetDescriptor
		from Df.Harness.Aspect.Violation import Violation
		mod_name = '_aspect_engine_ratchet_mod'
		dyn = types.ModuleType(mod_name)
		class _BadLineCheck:
			# @used-by :meth:`AspectGateEngineTests.test_04_gate_engine_applies_ratchet_and_mutators()`
			def evaluate(self, ctx: StageContext) -> tuple[Violation, ...]:
				return tuple((Violation(aspect_id='doc4.bad', rule_ref='DOC-4', message=ln, line=i + 1, fingerprint=ln) for i, ln in enumerate(ctx.raw_text().splitlines()) if 'BAD' in ln))
		dyn.BadLineCheck = _BadLineCheck
		sys.modules[mod_name] = dyn
		class _Mut:
			# @used-by :meth:`AspectGateEngineTests.test_04_gate_engine_applies_ratchet_and_mutators()`
			def mutate(self, stage, target, ctx) -> tuple[str | None, dict | None]:
				return (None, {'CommandLine': 'pytest -x'}) if 'run_command' == target.tool_name else ('blocked-by-mut', None)
		try:
			reg = AspectRegistry()
			reg.register(AspectSpec(id='doc4.bad', rule_ref='DOC-4', polarity=Polarity.DEFAULT_ENFORCED, waivable=True, stages=frozenset({Stage.PRE_TOOL}), allowed_surfaces=frozenset({'markdown_file'}), module_path=mod_name, class_name='BadLineCheck', ratchet_legacy=True))
			eng = GateEngine(reg)
			tgt = TargetDescriptor(surface='markdown_file', tool_name='edit_file')
			ok_r = eng.evaluate(Stage.PRE_TOOL, tgt, StageContext(stage=Stage.PRE_TOOL, target=tgt, raw_text='BAD1\nOK\n', baseline_text='BAD1\n'))
			self.assertEqual('allow', ok_r['decision'])
			bad_r = eng.evaluate(Stage.PRE_TOOL, tgt, StageContext(stage=Stage.PRE_TOOL, target=tgt, raw_text='BAD1\nBAD2\n', baseline_text='BAD1\n'))
			self.assertEqual('deny', bad_r['decision'])
			self.assertEqual(('BAD2',), tuple((v.message for v in bad_r['violations'])))
			m_eng = GateEngine(AspectRegistry(), mutators=(_Mut(),))
			ov_r = m_eng.evaluate(Stage.PRE_TOOL, TargetDescriptor(surface='any', tool_name='run_command'), StageContext(stage=Stage.PRE_TOOL, target=TargetDescriptor(surface='any', tool_name='run_command'), tool_args={'CommandLine': 'pytest'}))
			self.assertEqual(('allow', {'CommandLine': 'pytest -x'}), (ov_r['decision'], ov_r['overwrite']))
			dn_r = m_eng.evaluate(Stage.PRE_TOOL, tgt, StageContext(stage=Stage.PRE_TOOL, target=tgt))
			self.assertEqual('deny', dn_r['decision'])
		finally:
			sys.modules.pop(mod_name, None)
	# @used-by :mod:`unittest`
	def test_05_stage_context_and_providers_preserve_hook_startup_budgets(self) -> None:
		from Df.Harness.lib.hook_budget_ops import dfh_evaluate_hot_hook_transitive_budgets
		rels = [
			'scripts/Df/Harness/Aspect/GateEngine.py',
			'scripts/Df/Harness/Aspect/Providers/CommandAstProvider.py',
			'scripts/Df/Harness/Aspect/Providers/CommonMarkProvider.py',
			'scripts/Df/Harness/Aspect/Providers/PythonAstProvider.py',
			'scripts/Df/Harness/Aspect/Providers/TextBaselineProvider.py',
			'scripts/Df/Harness/Aspect/Providers/Tier0IndexProvider.py',
			'scripts/Df/Harness/Aspect/StageContext.py',
			'scripts/Df/Harness/Aspect/TurnAspectPolicy.py',
		]
		self.assertEqual([], dfh_evaluate_hot_hook_transitive_budgets(WT_ROOT, rels))
		for rel in rels:
			top = '\n'.join((ln for ln in (WT_ROOT / rel).read_text(encoding='utf-8').splitlines() if ln.startswith(('from ', 'import '))))
			self.assertNotIn('markdown_it', top, rel)
			self.assertNotIn('agent_tools', top, rel)
if '__main__' == __name__:
	unittest.main()