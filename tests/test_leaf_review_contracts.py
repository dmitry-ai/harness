# 2026-12-08 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-08 "Extract zero-dependency leaf review contracts for Upwork and arch validators": https://github.com/dmitry-ai/harness/issues/637
from __future__ import annotations
from pathlib import Path
from sys import path as _SYS_PATH
import json
import subprocess
import sys
import unittest
_WT_ROOT = Path(__file__).resolve().parents[1]
_SCRIPTS = _WT_ROOT / 'scripts'
if str(_SCRIPTS) not in _SYS_PATH:
	_SYS_PATH.insert(0, str(_SCRIPTS))
# @used-by :meth:`LeafReviewContractsTests.test_04_arch_review_validator_behavioral_contract_parity()`
def _arch_verdict(result: str, findings: list[dict]) -> dict:
	return {
		'schema_version': 1,
		'review_mode': 'falsifier',
		'package': '\ua616/data/arch-reviews/packages/p.json',
		'package_sha256': 'a' * 64,
		'result': result,
		'summary': 'Verified architectural contract parity.',
		'pattern_checks': [{'pattern': 'Facade', 'category': 'Structural', 'participants_verified': True, 'overengineering_risk': 'low', 'outcome': 'grounded', 'evidence': 'Checked.'}],
		'findings': findings,
	}
# @used-by :meth:`LeafReviewContractsTests.test_01_cold_import_isolation_for_leaf_contracts()`
def _cold_loaded_modules(module_name: str) -> list[str]:
	code = f'import json, sys; sys.path.insert(0, {str(_SCRIPTS)!r}); __import__({module_name!r}); print(json.dumps(sorted(sys.modules)))'
	proc = subprocess.run([sys.executable, '-c', code], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', timeout=30, check=True)
	return json.loads(proc.stdout)
class LeafReviewContractsTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_cold_import_isolation_for_leaf_contracts(self) -> None:
		rev_mods = _cold_loaded_modules('Df.Harness.Review.ReportContract')
		rev_allowed = {'Df', 'Df.Harness', 'Df.Harness.Review', 'Df.Harness.Review.ReportContract'}
		rev_leaks = [m for m in rev_mods if (m.startswith(('Df.', 'agent_tools')) or 'Df' == m) and m not in rev_allowed]
		self.assertEqual([], rev_leaks, f'Unexpected imports loaded by ReportContract: {rev_leaks}')
		arch_mods = _cold_loaded_modules('Df.Harness.Arch.ArchReportContract')
		arch_allowed = {'Df', 'Df.Harness', 'Df.Harness.Arch', 'Df.Harness.Arch.ArchReportContract'}
		arch_leaks = [m for m in arch_mods if (m.startswith(('Df.', 'agent_tools')) or 'Df' == m) and m not in arch_allowed]
		self.assertEqual([], arch_leaks, f'Unexpected imports loaded by ArchReportContract: {arch_leaks}')
	# @used-by :mod:`unittest`
	def test_02_upwork_report_contract_single_source_of_truth_identity(self) -> None:
		from Df.Harness.Review import AlignmentValidator as align_mod
		from Df.Harness.Review import Classifier as clf_mod
		from Df.Harness.Review import InputReceiptBuilder as receipt_mod
		from Df.Harness.Review import ReportContract as contract_mod
		from Df.Harness.Review import ReportValidator as val_mod
		cls = contract_mod.ReportContract
		self.assertIs(cls.REPORT_CONTRACT, contract_mod.REPORT_CONTRACT)
		self.assertIs(cls.REVIEW_SCHEMA, contract_mod.REVIEW_SCHEMA)
		self.assertIs(cls.SCOPES, contract_mod.SCOPES)
		self.assertIs(cls.TARGET_CLAIM_RULE, contract_mod.TARGET_CLAIM_RULE)
		self.assertIs(cls.TASK_FLAGS, contract_mod.TASK_FLAGS)
		self.assertIsInstance(contract_mod.TASK_FLAGS, frozenset)
		self.assertIs(receipt_mod.REPORT_CONTRACT, contract_mod.REPORT_CONTRACT)
		self.assertIs(receipt_mod.REVIEW_SCHEMA, contract_mod.REVIEW_SCHEMA)
		self.assertIs(val_mod.REVIEW_SCHEMA, contract_mod.REVIEW_SCHEMA)
		self.assertIs(val_mod.SCOPES, contract_mod.SCOPES)
		self.assertIs(clf_mod.TASK_FLAGS, contract_mod.TASK_FLAGS)
		self.assertIs(align_mod.TARGET_CLAIM_RULE, contract_mod.TARGET_CLAIM_RULE)
		self.assertIn('summary', contract_mod.REPORT_CONTRACT['required_top_level_fields'])
		self.assertIn('summary', contract_mod.REPORT_CONTRACT['falsifier_required_top_level_fields'])
		self.assertEqual(2, contract_mod.REVIEW_SCHEMA)
		self.assertEqual(list(contract_mod.SCOPES), contract_mod.REPORT_CONTRACT['required_scope'])
		self.assertEqual(contract_mod.TARGET_CLAIM_RULE, contract_mod.REPORT_CONTRACT['target_claim_rule'])
		self.assertEqual(contract_mod.TARGET_CLAIM_RULE, contract_mod.REPORT_CONTRACT['claim_review_required']['test_alignment_required']['target_claim_rule'])
	# @used-by :mod:`unittest`
	def test_03_upwork_validators_behavioral_parity_with_leaf_contract(self) -> None:
		from Df.Harness.Review.AlignmentValidator import AlignmentValidator
		from Df.Harness.Review.Classifier import Classifier
		from Df.Harness.Review.ReportContract import REVIEW_SCHEMA, SCOPES, TASK_FLAGS
		from Df.Harness.Review.ReportValidator import ReportValidator
		pkg = {'schema_version': REVIEW_SCHEMA, 'risk': 'significant', 'scope': list(SCOPES), 'package_sha256': 'a' * 64, 'claims': [{'claim_id': 'C-1', 'essence': 'Site uses HTTPS.', 'response_excerpt': 'Site uses HTTPS.'}]}
		valid_rep = {'schema_version': REVIEW_SCHEMA, 'review_mode': 'falsifier', 'package': 'p.json', 'package_sha256': 'a' * 64, 'result': 'approved', 'scope': list(SCOPES), 'summary': 'Verified.', 'disproved_claims': [], 'findings': []}
		self.assertEqual([], ReportValidator(pkg, require_envelope=True).validate(valid_rep))
		bad_schema = {**valid_rep, 'schema_version': REVIEW_SCHEMA + 1}
		self.assertTrue(any((f'schema_version {REVIEW_SCHEMA}' in e for e in ReportValidator(pkg, require_envelope=True).validate(bad_schema))))
		bad_scope = {**valid_rep, 'scope': list(SCOPES[:-1])}
		self.assertTrue(any(('required subject scope' in e for e in ReportValidator(pkg, require_envelope=True).validate(bad_scope))))
		for flag in sorted(TASK_FLAGS):
			self.assertTrue(Classifier.has_significant_flags([{'materiality': 'routine'}], [flag]))
		self.assertFalse(Classifier.has_significant_flags([{'materiality': 'routine'}], ['unknown_flag']))
		self.assertEqual([], AlignmentValidator('C-1', {'target_claim': 'X', 'tested_claim': 'X', 'relationship': 'direct', 'rationale': 'Exact', 'counterexample': 'None'}, 'X').issues())
		self.assertTrue(AlignmentValidator('C-1', {'target_claim': 'Y', 'tested_claim': 'X', 'relationship': 'direct', 'rationale': 'Mismatch', 'counterexample': 'None'}, 'X').issues())
	# @used-by :mod:`unittest`
	def test_04_arch_review_validator_behavioral_contract_parity(self) -> None:
		from Df.Harness.Arch import ArchReportContract as arch_mod
		from Df.Harness.Arch.ReviewValidator import ReviewValidator
		cls = arch_mod.ArchReportContract
		self.assertIs(cls.ARCH_FINDING_FIELDS, arch_mod.ARCH_FINDING_FIELDS)
		self.assertIs(cls.ARCH_FINDING_TEXT_FIELDS, arch_mod.ARCH_FINDING_TEXT_FIELDS)
		self.assertIs(cls.ARCH_FINDING_CLASSES, arch_mod.ARCH_FINDING_CLASSES)
		self.assertIs(cls.ARCH_FINDING_SEVERITIES, arch_mod.ARCH_FINDING_SEVERITIES)
		self.assertIs(cls.ARCH_FINDING_STATUSES, arch_mod.ARCH_FINDING_STATUSES)
		self.assertIs(cls.ARCH_RESULT_OPTIONS, arch_mod.ARCH_RESULT_OPTIONS)
		self.assertIs(cls.ARCH_RESULTS, arch_mod.ARCH_RESULTS)
		self.assertEqual(set(arch_mod.ARCH_FINDING_FIELDS), set(arch_mod.ARCH_FINDING_TEXT_FIELDS) | {'violation_class', 'severity', 'status'})
		self.assertEqual(frozenset(arch_mod.ARCH_RESULT_OPTIONS), arch_mod.ARCH_RESULTS)
		val = ReviewValidator()
		pkg_rel, pkg_sha = ('\ua616/data/arch-reviews/packages/p.json', 'a' * 64)
		for vcls in sorted(arch_mod.ARCH_FINDING_CLASSES):
			for sev in sorted(arch_mod.ARCH_FINDING_SEVERITIES):
				finding = {'id': 'F-1', 'target': 'scripts/a.py', 'violation_class': vcls, 'severity': sev, 'description': 'Concrete issue.', 'status': 'open'}
				self.assertEqual([], val.validate(_arch_verdict('needs_changes', [finding]), package_rel=pkg_rel, package_sha256=pkg_sha))
		resolved_f = {'id': 'F-1', 'target': 'scripts/a.py', 'violation_class': 'other', 'severity': 'significant', 'description': 'Resolved.', 'status': 'resolved'}
		self.assertEqual([], val.validate(_arch_verdict('approved', [resolved_f]), package_rel=pkg_rel, package_sha256=pkg_sha))
		for fld in arch_mod.ARCH_FINDING_TEXT_FIELDS:
			bad_f = {**resolved_f, 'status': 'open', fld: '   '}
			self.assertTrue(any((f'.{fld} must be a non-empty string' in e for e in val.validate(_arch_verdict('needs_changes', [bad_f]), package_rel=pkg_rel, package_sha256=pkg_sha))))
		for fld, bad_val in (('violation_class', 'invented_class'), ('severity', 'blocker'), ('status', 'deferred')):
			bad_f = {**resolved_f, 'status': 'open', fld: bad_val}
			self.assertTrue(any((f'.{fld}' in e for e in val.validate(_arch_verdict('needs_changes', [bad_f]), package_rel=pkg_rel, package_sha256=pkg_sha))))
		self.assertTrue(any(('result must be' in e for e in val.validate(_arch_verdict('invalid_result', []), package_rel=pkg_rel, package_sha256=pkg_sha))))
if '__main__' == __name__:
	unittest.main()
