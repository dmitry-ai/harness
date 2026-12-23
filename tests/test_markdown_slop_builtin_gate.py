# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# "Register markdown_slop builtin gate and remove embedded RulesServerGate hook":
# https://github.com/dmitry-ai/harness/issues/859
from __future__ import annotations
from pathlib import Path
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
# @used-by :mod:`unittest`
class MarkdownSlopBuiltinGateTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_markdown_slop_registered_as_builtin_gate_and_deferrable_policy(self) -> None:
		from Df.Harness.Gate.GateEnforcementPolicy import GateEnforcementPolicy
		from Df.Harness.Gate.PreToolRegistry import PreToolRegistry
		from Df.Harness.Hook.RulesServerGate import RulesServerGate
		self.assertEqual(frozenset({'edit_file', 'write_file'}), PreToolRegistry.BUILTIN_TOOLS_MANIFEST.get('markdown_slop'))
		self.assertIn('markdown_slop', GateEnforcementPolicy.DEFERRABLE_PRE_TOOL_MODULES)
		gates = PreToolRegistry.discover(tool_name='write_file')
		hit = next((g for g in gates if 'agent_tools.gates.markdown_slop' == g['module']), None)
		self.assertIsNotNone(hit)
		self.assertEqual(140, hit['priority'])
		self.assertEqual('DOC-4 / VERIFY-1 Anti-Slop Hook', hit['name'])
		self.assertFalse(hasattr(RulesServerGate, '_RulesServerGate__apply_markdown_slop'))
	# @used-by :mod:`unittest`
	def test_02_markdown_slop_builtin_check_lazy_on_non_md_and_enforced_via_rules_server_gate(self) -> None:
		from Df.Harness.Hook.RulesServerGate import RulesServerGate
		from agent_tools.gates import markdown_slop
		sys.modules.pop('Df.Harness.Hook.MarkdownSlopGate', None)
		self.assertIsNone(markdown_slop.check('write_file', {'Content': 'x = 1\n', 'Path': 'demo.py'}, {}))
		self.assertNotIn('Df.Harness.Hook.MarkdownSlopGate', sys.modules)
		with tempfile.TemporaryDirectory() as td:
			md = Path(td).resolve() / '\ua616/data/scratch/answer-deadbeef.md'
			bad = 'First short sentence. Second sentence on same line.\n'
			err = markdown_slop.check('write_file', {'Content': bad, 'Path': str(md)}, {})
			self.assertIsNotNone(err)
			self.assertIn('multiple sentences', str(err))
			self.assertIsNotNone(markdown_slop.check('write_file', {'Content': bad, 'Path': str(md)}, {'toolCall': {}}))
			self.assertIsNotNone(markdown_slop.check('write_file', {'Content': bad, 'Path': str(md)}, {'toolCall': {'args': {'Path': 'other.py'}, 'name': 'read_file'}}))
			dec = RulesServerGate({'toolCall': {'args': {'Content': bad, 'Path': str(md)}, 'name': 'write_file'}}).run()
			self.assertEqual('deny', dec['decision'])
			self.assertIn('REJECTED (DOC-4 / VERIFY-1 Anti-Slop Hook):', dec['reason'])
	# @used-by :mod:`unittest`
	def test_03_hook_manifest_overlap_spec_retired_embedded_branch_and_keeps_duplicate_checks(self) -> None:
		from Df.Harness.Gate.HookManifestOverlapSpecification import HookManifestOverlapSpecification
		from Df.Harness.Upwork.GlobalCustomizationManager import GlobalCustomizationManager
		spec = HookManifestOverlapSpecification()
		self.assertFalse(hasattr(spec, 'EMBEDDED_GATE_SCRIPTS'))
		self.assertFalse(hasattr(spec, 'detect_embedded_gates'))
		self.assertFalse(hasattr(spec, 'RULES_SERVER_GATE_PATH'))
		live = GlobalCustomizationManager.canonical_global_hooks(WT_ROOT)
		self.assertEqual([], spec.evaluate_manifest(live))
		dup_md = {**live, 'doc4-anti-slop-gate': {'PreToolUse': [{'hooks': [{'command': 'python harness_hook_runner.py check_markdown_slop.py', 'timeout': 10, 'type': 'command'}], 'matcher': 'write_file|edit_file'}]}}
		self.assertTrue(spec.evaluate_manifest(dup_md))
		dup = {**live, 'extra-rules': {'PreToolUse': [{'hooks': [{'command': 'python harness_hook_runner.py check_rules_and_server_gate.py', 'timeout': 10, 'type': 'command'}], 'matcher': 'write_file'}]}}
		self.assertTrue(spec.evaluate_manifest(dup))
		bad_rx = {'bad': {'PreToolUse': [{'hooks': [{'command': 'python check_rules_and_server_gate.py', 'type': 'command'}], 'matcher': '[unclosed'}]}}
		self.assertTrue(spec.evaluate_manifest(bad_rx))
		self.assertTrue(spec.evaluate_manifest_json('{invalid'))
	# @used-by :mod:`unittest`
	def test_04_hot_hook_transitive_budgets_clean(self) -> None:
		from Df.Harness.lib.hook_budget_ops import dfh_evaluate_hot_hook_transitive_budgets
		targets = (
			'scripts/Df/Harness/Gate/GateEnforcementPolicy.py',
			'scripts/Df/Harness/Gate/HookManifestOverlapSpecification.py',
			'scripts/Df/Harness/Gate/PreToolRegistry.py',
			'scripts/Df/Harness/Hook/MarkdownSlopGate.py',
			'scripts/Df/Harness/Hook/RulesServerGate.py',
			'scripts/agent_tools/gates/markdown_slop.py',
		)
		self.assertEqual([], dfh_evaluate_hot_hook_transitive_budgets(WT_ROOT, targets))
if '__main__' == __name__:
	unittest.main()