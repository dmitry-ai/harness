# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# "Implement stdlib AspectCore metadata registry and violation ratchet":
# https://github.com/dmitry-ai/harness/issues/844
from __future__ import annotations
from pathlib import Path
import sys
import types
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
class AspectCoreRegistryTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_hard_invariant_forbids_waivable_and_excludes_from_waivable_schema(self) -> None:
		from Df.Harness.Aspect.AspectRegistry import AspectRegistry
		from Df.Harness.Aspect.AspectSpec import AspectSpec
		from Df.Harness.Aspect.Polarity import Polarity
		from Df.Harness.Aspect.Stage import Stage
		with self.assertRaises(ValueError):
			AspectSpec(
				id='file3.turn_state_perimeter',
				rule_ref='FILE-3',
				polarity=Polarity.HARD_INVARIANT,
				waivable=True,
				stages=frozenset({Stage.PRE_TOOL}),
				allowed_surfaces=frozenset({'any'}),
				module_path='Df.Harness.Aspect.Checks.Dummy',
				class_name='DummyCheck',
			)
		reg = AspectRegistry()
		reg.register(AspectSpec(
			id='file3.turn_state_perimeter',
			rule_ref='FILE-3',
			polarity=Polarity.HARD_INVARIANT,
			waivable=False,
			stages=frozenset({Stage.PRE_TOOL}),
			allowed_surfaces=frozenset({'any'}),
			module_path='Df.Harness.Aspect.Checks.TurnPerimeter',
			class_name='TurnPerimeterCheck',
		))
		reg.register(AspectSpec(
			id='doc4.markdown_table',
			rule_ref='DOC-4',
			polarity=Polarity.DEFAULT_ENFORCED,
			waivable=True,
			stages=frozenset({Stage.PRE_TOOL, Stage.ANSWER_PREPARE}),
			allowed_surfaces=frozenset({'chat_reply', 'plan_artifact'}),
			module_path='Df.Harness.Aspect.Checks.Doc4Table',
			class_name='Doc4TableCheck',
			default_lifetime='conversation',
		))
		self.assertEqual(frozenset({'doc4.markdown_table'}), reg.waivable_ids())
		self.assertEqual(('doc4.markdown_table',), tuple((s.id for s in reg.waivable_specs())))
	# @used-by :mod:`unittest`
	def test_02_registry_select_filters_stage_surface_and_tool_with_zero_imports(self) -> None:
		from Df.Harness.Aspect.AspectRegistry import AspectRegistry
		from Df.Harness.Aspect.AspectSpec import AspectSpec
		from Df.Harness.Aspect.Polarity import Polarity
		from Df.Harness.Aspect.Stage import Stage
		from Df.Harness.Aspect.TargetDescriptor import TargetDescriptor
		ghost_mod = '_aspect_never_imported_sentinel_mod'
		sys.modules.pop(ghost_mod, None)
		reg = AspectRegistry()
		reg.register(AspectSpec(
			id='browser.mcp_config_autoconnect',
			rule_ref='EXEC-3',
			polarity=Polarity.HARD_INVARIANT,
			waivable=False,
			stages=frozenset({Stage.PRE_TOOL}),
			allowed_surfaces=frozenset({'any'}),
			module_path=ghost_mod,
			class_name='GhostCheck',
			tool_selector=frozenset({'mcp_*', 'write_file'}),
			priority=10,
		))
		reg.register(AspectSpec(
			id='doc4.markdown_table',
			rule_ref='DOC-4',
			polarity=Polarity.DEFAULT_ENFORCED,
			waivable=True,
			stages=frozenset({Stage.PRE_TOOL, Stage.ANSWER_PREPARE}),
			allowed_surfaces=frozenset({'chat_reply'}),
			module_path=ghost_mod,
			class_name='GhostTableCheck',
			tool_selector=frozenset({'write_file', 'edit_file'}),
			priority=20,
		))
		mcp_hit = reg.select(Stage.PRE_TOOL, TargetDescriptor(surface='any', tool_name='mcp_chrome_click'))
		self.assertEqual(('browser.mcp_config_autoconnect',), tuple((s.id for s in mcp_hit)))
		chat_hit = reg.select(Stage.ANSWER_PREPARE, TargetDescriptor(surface='chat_reply'))
		self.assertEqual(('doc4.markdown_table',), tuple((s.id for s in chat_hit)))
		rule_miss = reg.select(Stage.PRE_TOOL, TargetDescriptor(surface='rule_file', tool_name='read_file'))
		self.assertEqual((), rule_miss)
		self.assertNotIn(ghost_mod, sys.modules)
	# @used-by :mod:`unittest`
	def test_03_registry_lazy_load_version_hash_and_duplicate_rejection(self) -> None:
		from Df.Harness.Aspect.AspectRegistry import AspectRegistry
		from Df.Harness.Aspect.AspectSpec import AspectSpec
		from Df.Harness.Aspect.AtomicCheck import AtomicCheck
		from Df.Harness.Aspect.Polarity import Polarity
		from Df.Harness.Aspect.Stage import Stage
		from Df.Harness.Aspect.Violation import Violation
		mod_name = '_aspect_test_dynamic_check_mod'
		dyn_mod = types.ModuleType(mod_name)
		class _SampleCheck:
			# @used-by :meth:`AspectCoreRegistryTests.test_03_registry_lazy_load_version_hash_and_duplicate_rejection()`
			def evaluate(self, ctx: object) -> tuple[Violation, ...]:
				return (Violation(aspect_id='doc4.sample', rule_ref='DOC-4', message='hit', line=1),)
		dyn_mod.SampleCheck = _SampleCheck
		sys.modules[mod_name] = dyn_mod
		try:
			reg = AspectRegistry()
			spec = AspectSpec(id='doc4.sample', rule_ref='DOC-4', polarity=Polarity.DEFAULT_ENFORCED, waivable=True, stages=frozenset({Stage.ANSWER_PREPARE}), allowed_surfaces=frozenset({'chat_reply'}), module_path=mod_name, class_name='SampleCheck')
			v0 = reg.registry_version()
			reg.register(spec)
			self.assertEqual(spec, reg.get('doc4.sample'))
			self.assertIsNone(reg.get('doc4.missing'))
			v1 = reg.registry_version()
			self.assertNotEqual(v0, v1)
			self.assertEqual(v1, reg.registry_version())
			with self.assertRaises(ValueError):
				reg.register(spec)
			inst = reg.load_check(spec)
			self.assertIsInstance(inst, AtomicCheck)
			self.assertIsNone(AtomicCheck.evaluate(inst, None))
			self.assertIs(inst, reg.load_check(spec))
			res = inst.evaluate(None)
			self.assertEqual(1, len(res))
			self.assertEqual('doc4.sample', res[0].aspect_id)
		finally:
			sys.modules.pop(mod_name, None)
	# @used-by :mod:`unittest`
	def test_04_violation_ratchet_suppresses_baseline_and_reports_new_occurrences(self) -> None:
		from Df.Harness.Aspect.Violation import Violation
		from Df.Harness.Aspect.ViolationRatchet import ViolationRatchet
		old_a = Violation(aspect_id='doc4.hard_break', rule_ref='DOC-4', message='missing spaces', line=2, fingerprint='fp-a')
		new_a_dup = Violation(aspect_id='doc4.hard_break', rule_ref='DOC-4', message='missing spaces', line=8, fingerprint='fp-a')
		new_b = Violation(aspect_id='doc4.hard_break', rule_ref='DOC-4', message='other line', line=10, fingerprint='fp-b')
		kept = ViolationRatchet.filter_new((old_a, new_a_dup, new_b), (old_a,))
		self.assertEqual((new_a_dup, new_b), kept)
		self.assertEqual((), ViolationRatchet.filter_new((old_a,), (old_a,)))
	# @used-by :mod:`unittest`
	def test_05_aspect_core_is_stdlib_only_and_preserves_hook_startup_budgets(self) -> None:
		from Df.Harness.lib.hook_budget_ops import dfh_evaluate_hot_hook_transitive_budgets
		target_rels = [
			'scripts/Df/Harness/Aspect/AspectRegistry.py',
			'scripts/Df/Harness/Aspect/AspectSpec.py',
			'scripts/Df/Harness/Aspect/AtomicCheck.py',
			'scripts/Df/Harness/Aspect/Polarity.py',
			'scripts/Df/Harness/Aspect/Stage.py',
			'scripts/Df/Harness/Aspect/TargetDescriptor.py',
			'scripts/Df/Harness/Aspect/Violation.py',
			'scripts/Df/Harness/Aspect/ViolationRatchet.py',
		]
		self.assertEqual([], dfh_evaluate_hot_hook_transitive_budgets(WT_ROOT, target_rels))
		for rel in target_rels:
			src = (WT_ROOT / rel).read_text(encoding='utf-8')
			self.assertNotIn('markdown_it', src)
			self.assertNotIn('agent_tools', src)
if '__main__' == __name__:
	unittest.main()