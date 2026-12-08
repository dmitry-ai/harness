# 2026-12-07 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-07 "Remove ARCH-THRASH-GATE and ThrashCircuitState circuit breaker": https://github.com/dmitry-ai/harness/issues/569
from __future__ import annotations
from pathlib import Path
import hashlib
import json
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
_CONV_A = 'aaaaaaaa-1111-4111-8111-111111111111'
_ISSUE = 'https://github.com/dmitry-ai/harness/issues/569'
_REV_BASE = 'cccccccc-3333-4333-8333-33333333333'
_SPEC = '- **Pattern:** Registry\n- **Category:** Architectural\n- **Intent:** Track gates.\n- **Participants:** `PreToolRegistry`\n- **Collaboration:** Dispatches.\n- **Consequences:** Clean.\n'
class ArchThrashGateRemovedTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_arch_thrash_gate_is_deregistered_and_modules_deleted(self) -> None:
		from Df.Harness.Gate.GateEnforcementPolicy import GateEnforcementPolicy
		from Df.Harness.Gate.PreToolRegistry import PreToolRegistry
		import check_rules_and_server_gate as gate_hook
		self.assertNotIn('arch_thrash', PreToolRegistry.BUILTIN_TOOLS_MANIFEST)
		self.assertNotIn('arch_thrash', GateEnforcementPolicy.DEFERRABLE_PRE_TOOL_MODULES)
		self.assertNotIn('arch_thrash', GateEnforcementPolicy.NON_WAIVABLE_PRE_TOOL_MODULES)
		self.assertNotIn('check_arch_thrash_gate', gate_hook._LAZY_EXPORTS)
		names = {g['name'] for g in PreToolRegistry.discover()}
		self.assertNotIn('ARCH-THRASH-GATE', names)
		self.assertIn('ARCH-AUDIT-GATE', names)
		for rel in (
			'scripts/agent_tools/gates/arch_thrash.py',
			'scripts/Df/Harness/Gate/ArchThrashGate.py',
			'scripts/Df/Harness/Gate/ArchThrashCommandParser.py',
			'scripts/Df/Harness/Arch/ThrashCircuitState.py',
			'scripts/Df/Harness/Arch/LiteRecoveryCoordinator.py',
			'scripts/Df/Harness/Arch/VerdictProgressTracker.py',
			'scripts/Df/Harness/Arch/EscapeChurnTracker.py',
		):
			self.assertFalse((WT_ROOT / rel).exists(), rel)
	# @used-by :mod:`unittest`
	def test_02_review_store_allows_consecutive_rejections_without_tripped_lock(self) -> None:
		from Df.Harness.Arch.ReviewStore import ReviewStore
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			# 2026-12-08 "Implement ReviewLedgerWriter and bounded Round 2 delta convergence": https://github.com/dmitry-ai/harness/issues/611
			for idx in range(1, 3):
				prep = ReviewStore.prepare_package(root, _CONV_A, kind='design', spec_text=f'{_SPEC}Round {idx}.\n', issue_url=_ISSUE)
				verdict = {'schema_version': 1, 'review_mode': 'falsifier', 'package': prep['package'], 'package_sha256': prep['package_sha256'], 'result': 'needs_changes', 'summary': f'Round {idx}.', 'pattern_checks': [{'pattern': 'Registry', 'category': 'Architectural', 'outcome': 'pattern_washing', 'participants_verified': False, 'overengineering_risk': 'low', 'evidence': 'Check.'}], 'findings': [{'id': f'F-{idx}', 'violation_class': 'pattern_washing', 'severity': 'significant', 'status': 'open', 'target': f'scripts/m{idx}.py', 'description': f'Issue {idx}.'}]}
				raw = json.dumps(verdict).encode('utf-8')
				rec = ReviewStore(root, auth_fn=lambda *_a, **_kw: {'final_response_sha256': hashlib.sha256(raw).hexdigest(), 'proof': 'ok'}).record_review(raw, parent_id=_CONV_A, reviewer_id=f'{_REV_BASE}{idx}')
				self.assertEqual('needs_changes', rec['result'])
			status = ReviewStore.inspect_status(root, parent_id=_CONV_A, issue_url=_ISSUE)
			self.assertNotIn('tripped_circuits', status)
			self.assertFalse(hasattr(ReviewStore, 'check_prepare_command_thrash'))
			self.assertFalse(hasattr(ReviewStore, 'check_write_thrash'))
			self.assertFalse(hasattr(ReviewStore, 'inspect_thrash_state'))
if '__main__' == __name__:
	unittest.main()
