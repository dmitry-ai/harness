# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
import importlib.util
import sys
import tempfile
import unittest
import uuid
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
# 2026-12-23 "Implement POLICY provenance verification and circuit breaker": https://github.com/dmitry-ai/harness/issues/849
# 2026-12-23 "Remove POLICY subagent role from pre-tool gates and provenance provers": https://github.com/dmitry-ai/harness/issues/856
# @used-by :mod:`unittest`
class PolicyProvenanceAndCircuitBreakerTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_policy_subagent_adapters_and_strategist_policy_role_are_retired(self) -> None:
		from Df.Harness.Arch.StrategistTracePolicy import StrategistTracePolicy
		from Df.Harness.lib.request_binding import dfh_review_project_id
		self.assertFalse((SCRIPTS / 'Df/Harness/Policy/SubagentPolicyVerifierAdapter.py').exists())
		self.assertFalse((SCRIPTS / 'Df/Harness/Policy/PolicyVerifierPort.py').exists())
		self.assertIsNone(importlib.util.find_spec('Df.Harness.Policy.SubagentPolicyVerifierAdapter'))
		self.assertIsNone(importlib.util.find_spec('Df.Harness.Policy.PolicyVerifierPort'))
		self.assertFalse(hasattr(StrategistTracePolicy, 'ROLE_POLICY'))
		self.assertFalse(hasattr(StrategistTracePolicy, 'is_policy'))
		self.assertEqual('AA', StrategistTracePolicy.infer_role({'agent_name': 'policy-verifier'}))
		self.assertEqual('upwork_review_input', StrategistTracePolicy.receipt_key('POLICY'))
		self.assertFalse(StrategistTracePolicy.package_stem_matches_sha('policy-0123456789ab', '0123456789abcdef' * 4))
		with tempfile.TemporaryDirectory() as td:
			bare = Path(td).resolve() / 'bare-repo'
			(bare / '.git').mkdir(parents=True)
			with self.assertRaises(ValueError):
				dfh_review_project_id(bare, role='POLICY')
	# @used-by :mod:`unittest`
	def test_02_executor_metadata_readers_reject_retired_policy_role(self) -> None:
		from Df.Harness.Platform.Antigravity.ExecutorMetadataReader import ExecutorMetadataReader as AgReader
		from Df.Harness.Platform.Codex.ExecutorMetadataReader import ExecutorMetadataReader as CxReader
		from Df.Harness.Platform.OpenCode.ExecutorMetadataReader import ExecutorMetadataReader as OcReader
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			for cls, kw in ((AgReader, {'backend': root / 'ag'}), (CxReader, {'backend': root / 'cx'}), (OcReader, {'backend': root / 'oc/opencode.db'})):
				with self.assertRaisesRegex(ValueError, 'Unknown executor role'):
					cls(root, str(uuid.uuid4()), role='POLICY', parent_id=str(uuid.uuid4()), **kw).run()
	# @used-by :mod:`unittest`
	def test_03_policy_circuit_breaker_blocks_unchanged_retries_and_opens_on_change(self) -> None:
		from Df.Harness.Policy.PolicyCircuitBreaker import PolicyCircuitBreaker
		from Df.Harness.lib.hook_budget_ops import dfh_evaluate_hot_hook_transitive_budgets
		key1 = PolicyCircuitBreaker.compute_key('req-1', 'clar-1', 'reg-1')
		self.assertEqual(64, len(key1))
		first = PolicyCircuitBreaker.check(None, requests_sha256='req-1', clarifications_sha256='clar-1', registry_version='reg-1')
		self.assertTrue(first['allowed'])
		self.assertFalse(first['cached'])
		existing = {'circuit_key': key1, 'policy_sha256': 'pol-sha-1', 'policy_verification_required': False}
		dup = PolicyCircuitBreaker.check(existing, requests_sha256='req-1', clarifications_sha256='clar-1', registry_version='reg-1')
		self.assertFalse(dup['allowed'])
		self.assertTrue(dup['cached'])
		self.assertEqual('pol-sha-1', dup['policy_sha256'])
		pending = {**existing, 'policy_verification_required': True}
		self.assertTrue(PolicyCircuitBreaker.check(pending, requests_sha256='req-1', clarifications_sha256='clar-1', registry_version='reg-1')['allowed'])
		self.assertTrue(PolicyCircuitBreaker.check(existing, requests_sha256='req-2', clarifications_sha256='clar-1', registry_version='reg-1')['allowed'])
		self.assertTrue(PolicyCircuitBreaker.check(existing, requests_sha256='req-1', clarifications_sha256='clar-2', registry_version='reg-1')['allowed'])
		self.assertTrue(PolicyCircuitBreaker.check(existing, requests_sha256='req-1', clarifications_sha256='clar-1', registry_version='reg-2')['allowed'])
		self.assertEqual([], dfh_evaluate_hot_hook_transitive_budgets(WT_ROOT, ['scripts/Df/Harness/Arch/StrategistTracePolicy.py', 'scripts/Df/Harness/Policy/PolicyCircuitBreaker.py']))
if '__main__' == __name__:
	unittest.main()