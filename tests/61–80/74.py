# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from Df.Harness.Arch.ArchReportContract import ARCH_FINDING_CLASSES, ArchReportContract
from Df.Harness.Arch.ReviewValidator import ReviewValidator
import unittest
# 2026-12-27 "Add bundled_concerns defect class to ArchReportContract and ReviewValidator": https://github.com/dmitry-ai/harness/issues/1048
class T74(unittest.TestCase):
	# 2026-12-27 "Add bundled_concerns defect class to ArchReportContract and ReviewValidator": https://github.com/dmitry-ai/harness/issues/1048
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		self.assertIn('bundled_concerns', ArchReportContract.ARCH_FINDING_CLASSES)
		self.assertIn('bundled_concerns', ARCH_FINDING_CLASSES)
		self.assertIn('exec-5:bundled_concerns', ReviewValidator.CANONICAL_RULE_IDS)
		finding = {'description': 'Bundles two independent tasks.', 'id': 'F-1', 'rule_id': 'exec-5:bundled_concerns', 'severity': 'significant', 'status': 'open', 'symbol': 'TaskA', 'target': 'scripts/a.py', 'violation_class': 'bundled_concerns'}
		self.assertEqual([], ReviewValidator().validate(self._verdict('needs_changes', [finding])))
		bad_rule = {**finding, 'rule_id': 'exec-5:unknown_rule'}
		self.assertTrue(any(('CANONICAL_RULE_IDS' in err for err in ReviewValidator().validate(self._verdict('needs_changes', [bad_rule])))))
	# 2026-12-27 "Add bundled_concerns defect class to ArchReportContract and ReviewValidator": https://github.com/dmitry-ai/harness/issues/1048
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		open_sig = {'description': 'Two unrelated concerns in one diff.', 'id': 'F-1', 'rule_id': 'exec-5:bundled_concerns', 'severity': 'significant', 'status': 'open', 'symbol': 'ModA', 'target': 'scripts/a.py', 'violation_class': 'bundled_concerns'}
		errs = ReviewValidator().validate(self._verdict('approved', [open_sig]))
		self.assertTrue(any(('cannot contain open significant or critical findings' in err for err in errs)))
		resolved = {**open_sig, 'status': 'resolved'}
		self.assertEqual([], ReviewValidator().validate(self._verdict('approved', [resolved])))
		minor_open = {**open_sig, 'severity': 'minor'}
		self.assertEqual([], ReviewValidator().validate(self._verdict('approved', [minor_open])))
	# 2026-12-31
	# "Add author_style_divergence defect class to arch-auditor contract":
	# https://github.com/dmitry-ai/harness/issues/1465
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		self.assertIn('author_style_divergence', ArchReportContract.ARCH_FINDING_CLASSES)
		self.assertIn('author_style_divergence', ARCH_FINDING_CLASSES)
		self.assertIn('arch-2:author_style_divergence', ReviewValidator.CANONICAL_RULE_IDS)
		finding = {'description': 'Diverges from 11.6.6 plugin exemplar.', 'id': 'F-1', 'rule_id': 'arch-2:author_style_divergence', 'severity': 'significant', 'status': 'open', 'symbol': 'Image::afterGet', 'target': 'Catalog/Plugin/Image.php', 'violation_class': 'author_style_divergence'}
		self.assertEqual([], ReviewValidator().validate(self._verdict('needs_changes', [finding])))
		errs = ReviewValidator().validate(self._verdict('approved', [finding]))
		self.assertTrue(any(('cannot contain open significant or critical findings' in err for err in errs)))
	# 2026-12-27 "Add bundled_concerns defect class to ArchReportContract and ReviewValidator": https://github.com/dmitry-ai/harness/issues/1048
	# @used-by :meth:`T74.t1()`
	# @used-by :meth:`T74.t2()`
	# @used-by :meth:`T74.t3()`
	@staticmethod
	def _verdict(result: str, findings: list[dict]) -> dict:
		return {
			'findings': findings,
			'package': 'pkg.json',
			'package_sha256': 'a' * 64,
			'pattern_checks': [{'category': 'Behavioral', 'evidence': 'Verified.', 'outcome': 'grounded', 'overengineering_risk': 'low', 'participants_verified': True, 'pattern': 'Specification'}],
			'result': result,
			'review_mode': 'falsifier',
			'schema_version': 1,
			'summary': 'Checked.',
		}
