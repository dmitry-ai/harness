# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# "Clarify REVIEW-1 control-plane boundary and fix hook AST startup budgets": https://github.com/dmitry-ai/harness/issues/850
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
class HookStartupBudgetsTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_static_ast_policies_separate_dimension_from_dynamic_importtime(self) -> None:
		from Df.Harness.lib.hook_budget_ops import HOOK_IMPORTTIME_BUDGETS, HOOK_TRANSITIVE_POLICIES, _walk_hook_closure, dfh_evaluate_hot_hook_transitive_budgets
		self.assertEqual(160, HOOK_IMPORTTIME_BUDGETS['check_pre_invocation.py']['max_modules'])
		expected_ceilings = {'PreInvocationGate.py': 50, 'check_markdown_slop.py': 24, 'check_pre_invocation.py': 16, 'check_rules_and_server_gate.py': 24, 'check_stop_gate.py': 90}
		for hook_name, ceiling in expected_ceilings.items():
			pol = HOOK_TRANSITIVE_POLICIES[hook_name]
			self.assertIn('max_static_modules', pol, hook_name)
			self.assertNotIn('max_modules', pol, hook_name)
			self.assertLessEqual(int(pol['max_static_modules']), ceiling, hook_name)
			_, seen_mods = _walk_hook_closure(WT_ROOT, SCRIPTS, pol['roots'])
			self.assertLessEqual(len(seen_mods), int(pol['max_static_modules']), f'{hook_name}: {len(seen_mods)}')
			self.assertEqual([], dfh_evaluate_hot_hook_transitive_budgets(WT_ROOT, pol['roots']), hook_name)
	# @used-by :mod:`unittest`
	def test_02_pre_invocation_forbids_eager_policy_imports_and_enforces_tight_static_ceiling(self) -> None:
		from Df.Harness.lib.hook_budget_ops import dfh_evaluate_hook_source, dfh_evaluate_hot_hook_transitive_budgets
		bad_payload_src = 'def evaluate_pre_invocation_payload(payload):\n\tfrom Df.Harness.Policy.PolicyCircuitBreaker import PolicyCircuitBreaker\n\treturn {}\n'
		errs_payload = dfh_evaluate_hook_source('scripts/check_pre_invocation.py', bad_payload_src)
		self.assertTrue(any(('Df.Harness.Policy' in e for e in errs_payload)), errs_payload)
		lazy_begin_src = 'def _lazy_begin():\n\tfrom Df.Harness.Policy.PolicyCircuitBreaker import PolicyCircuitBreaker\n\treturn PolicyCircuitBreaker\ndef evaluate_pre_invocation_payload(payload):\n\treturn {}\n'
		self.assertEqual([], dfh_evaluate_hook_source('scripts/check_pre_invocation.py', lazy_begin_src))
		with tempfile.TemporaryDirectory() as td:
			repo = Path(td).resolve()
			(repo / 'scripts/Df/Harness/Hook').mkdir(parents=True)
			(repo / 'scripts/Df/Harness/Policy').mkdir(parents=True)
			(repo / 'scripts/Df/Harness/Policy/Stub.py').write_text('VAL = 1\n', encoding='utf-8')
			(repo / 'scripts/Df/Harness/Hook/PreInvocationGate.py').write_text('from Df.Harness.Policy.Stub import VAL\nclass PreInvocationGate:\n\tpass\n', encoding='utf-8')
			errs_gate = dfh_evaluate_hot_hook_transitive_budgets(repo, ['scripts/Df/Harness/Hook/PreInvocationGate.py'])
			self.assertTrue(any(('Df.Harness.Policy' in e for e in errs_gate)), errs_gate)
			(repo / 'scripts/Df/Harness/Hook/PreInvocationGate.py').write_text('class PreInvocationGate:\n\tdef run(self):\n\t\tfrom Df.Harness.Policy.Stub import VAL\n\t\treturn VAL\n', encoding='utf-8')
			self.assertEqual([], dfh_evaluate_hot_hook_transitive_budgets(repo, ['scripts/Df/Harness/Hook/PreInvocationGate.py']))
			imports = '\n'.join((f'import mod_{i}' for i in range(17))) + '\n'
			(repo / 'scripts/check_pre_invocation.py').write_text(imports, encoding='utf-8')
			errs_cap = dfh_evaluate_hot_hook_transitive_budgets(repo, ['scripts/check_pre_invocation.py'])
			self.assertTrue(any(('<= 16' in e for e in errs_cap)), errs_cap)
	# @used-by :mod:`unittest`
	def test_03_review1_and_platform_docs_separate_agent_plane_from_control_plane(self) -> None:
		r07 = (WT_ROOT / 'rules/07-review-and-delegation.md').read_text(encoding='utf-8')
		ag = (WT_ROOT / 'platforms/antigravity.md').read_text(encoding='utf-8')
		oc = (WT_ROOT / 'platforms/opencode.md').read_text(encoding='utf-8')
		self.assertIn('Agent Plane', r07)
		self.assertIn('Harness Control Plane', r07)
		self.assertIn('loopback', r07.lower())
		self.assertIn('LanguageServerService/GetModelResponse', ag)
		self.assertIn('Harness Control Plane', ag)
		self.assertIn('/api/experimental/generate/text', oc)
		self.assertIn('Harness Control Plane', oc)
if '__main__' == __name__:
	unittest.main()