# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Core.lib.sha256 import df_sha256
from Df.Harness.Review.AddressedReviewResolver import AddressedReviewResolver
from Df.Harness.Review.ApprovalChecker import ApprovalChecker
from Df.Harness.Review.QuorumEvaluator import QuorumEvaluator
import json
import tempfile
import unittest
# 2026-12-30
# "Key cross-revision review finding tracking by requests and operation":
# https://github.com/dmitry-ai/harness/issues/1313
class T160(unittest.TestCase):
	# 2026-12-30
	# "Key cross-revision review finding tracking by requests and operation":
	# https://github.com/dmitry-ai/harness/issues/1313
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		reqs = [{'id': 'q1', 'text': 'Fix checkout'}]
		e1 = {'operation': 'op-1', 'requests': reqs, 'subject_sha256': 's1'}
		p2 = {'operation': 'op-1', 'requests': reqs, 'subject_sha256': 's2'}
		p_other_op = {'operation': 'op-2', 'requests': reqs, 'subject_sha256': 's3'}
		p_other_req = {'operation': 'op-1', 'requests': [{'id': 'q2', 'text': 'Other'}], 'subject_sha256': 's4'}
		self.assertEqual(QuorumEvaluator.scope_key(e1), QuorumEvaluator.scope_key(p2))
		self.assertTrue(QuorumEvaluator.matches_scope(e1, p2))
		self.assertFalse(QuorumEvaluator.matches_scope(e1, p_other_op))
		self.assertFalse(QuorumEvaluator.matches_scope(e1, p_other_req))
		self.assertTrue(QuorumEvaluator.matches_scope({'subject_sha256': 's1'}, {'subject_sha256': 's1'}))
		self.assertTrue(QuorumEvaluator.matches_scope(e1, 's1'))
		self.assertFalse(QuorumEvaluator.matches_scope(e1, 's2'))
	# 2026-12-30
	# "Key cross-revision review finding tracking by requests and operation":
	# https://github.com/dmitry-ai/harness/issues/1313
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			r1_p, r2_p = T160._write_reports(root)
			reqs = [{'id': 'q1', 'text': 'Audit'}]
			pkg2 = {'operation': 'op-1', 'requests': reqs, 'risk': 'significant', 'subject_sha256': 's2'}
			e1 = {'addresses_reviews': [], 'dispositions': [], 'id': 'v1', 'independent': True, 'operation': 'op-1', 'proof': {}, 'report': r1_p, 'requests': reqs, 'result': 'needs_changes', 'reviewer_id': 'rev-1', 'schema_version': 2, 'subject_sha256': 's1'}
			e2_un = {'addresses_reviews': [], 'dispositions': [], 'id': 'v2', 'independent': True, 'operation': 'op-1', 'proof': {}, 'report': r2_p, 'requests': reqs, 'result': 'approved', 'reviewer_id': 'rev-2', 'schema_version': 2, 'subject_sha256': 's2'}
			ev_un = QuorumEvaluator(root, {'reviews': [e1, e2_un]})
			self.assertTrue(ev_un.has_unhandled_verdicts(pkg2))
			self.assertIsNone(ev_un.select_authorized_group({'pkg2.json': (pkg2, [e2_un])}))
			e2_ok = {**e2_un, 'addresses_reviews': ['v1']}
			ev_ok = QuorumEvaluator(root, {'reviews': [e1, e2_ok]})
			self.assertFalse(ev_ok.has_unhandled_verdicts(pkg2))
			self.assertIsNotNone(ev_ok.select_authorized_group({'pkg2.json': (pkg2, [e2_ok])}))
	# 2026-12-30
	# "Key cross-revision review finding tracking by requests and operation":
	# https://github.com/dmitry-ai/harness/issues/1313
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			ev_f = root / 'proof.json'
			ev_f.write_text('{}', encoding='utf-8')
			reqs = [{'id': 'q1', 'text': 'Audit'}]
			pkg2 = {'operation': 'op-1', 'requests': reqs, 'subject_sha256': 's2'}
			prior_same = {'id': 'v1', 'operation': 'op-1', 'requests': reqs, 'subject_sha256': 's1'}
			prior_diff = {'id': 'v9', 'operation': 'op-9', 'requests': reqs, 'subject_sha256': 's9'}
			data_ok = {'addresses_reviews': [{'basis': 'Fixed in draft v2', 'evidence': ['proof.json'], 'review_id': 'v1'}], 'result': 'approved'}
			ids, proofs = AddressedReviewResolver(root, data_ok, pkg2, True, [prior_same]).resolve_addressed()
			self.assertEqual((['v1'], ['proof.json']), (ids, proofs))
			data_bad = {'addresses_reviews': [{'basis': 'Wrong op', 'evidence': ['proof.json'], 'review_id': 'v9'}], 'result': 'approved'}
			with self.assertRaises(ValueError):
				AddressedReviewResolver(root, data_bad, pkg2, True, [prior_diff]).resolve_addressed()
	# 2026-12-30
	# "Key cross-revision review finding tracking by requests and operation":
	# https://github.com/dmitry-ai/harness/issues/1313
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			r1_p, r2_p = T160._write_reports(root)
			reqs = [{'id': 'q1', 'text': 'Audit'}]
			pkg2 = {'operation': 'op-1', 'requests': reqs, 'risk': 'significant', 'subject_sha256': 's2'}
			pkg_f = root / 'pkg2.json'
			pkg_b = json.dumps(pkg2).encode('utf-8')
			pkg_f.write_bytes(pkg_b)
			e1 = {'addresses_reviews': [], 'dispositions': [], 'id': 'v1', 'independent': True, 'operation': 'op-1', 'proof': {'missing.txt': '0' * 64}, 'report': r1_p, 'requests': reqs, 'result': 'needs_changes', 'reviewer_id': 'rev-1', 'schema_version': 2, 'subject_sha256': 's1'}
			e2 = {'addresses_reviews': ['v1'], 'dispositions': [], 'id': 'v2', 'independent': True, 'operation': 'op-1', 'proof': {}, 'report': r2_p, 'requests': reqs, 'result': 'approved', 'reviewer_id': 'rev-2', 'schema_version': 2, 'subject_sha256': 's2'}
			ev = QuorumEvaluator(root, {'reviews': [e1, e2]})
			self.assertTrue(ev.significant_findings(pkg2))
			appr = {'package': 'pkg2.json', 'package_sha256': df_sha256(pkg_b), 'review_ids': ['v2']}
			self.assertTrue(ApprovalChecker(root, {'reviews': [e1, e2]}, ev, appr, package_reader=lambda *_a, **_k: pkg2).check())
	# 2026-12-30
	# "Key cross-revision review finding tracking by requests and operation":
	# https://github.com/dmitry-ai/harness/issues/1313
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			r1_p, _ = T160._write_reports(root)
			(root / 'proof.json').write_text('{}', encoding='utf-8')
			reqs = [{'id': 'q1', 'text': 'Article audit'}]
			pkg1_b = json.dumps({'operation': 'op-txt', 'requests': reqs, 'subject_sha256': 's1'}).encode('utf-8')
			(root / 'pkg1-inputs.json').write_bytes(pkg1_b)
			pkg2 = {'operation': 'op-txt', 'requests': reqs, 'subject_sha256': 's2'}
			e_legacy = {'id': 'v1', 'package': 'pkg1-inputs.json', 'package_sha256': df_sha256(pkg1_b), 'proof': {r1_p: df_sha256((root / r1_p).read_bytes())}, 'report': r1_p, 'result': 'needs_changes', 'reviewer_id': 'rev-1', 'schema_version': 2, 'subject_sha256': 's1'}
			ev = QuorumEvaluator(root, {'reviews': [e_legacy]})
			self.assertTrue(QuorumEvaluator.matches_scope(e_legacy, pkg2, root=root) and ev.significant_findings(pkg2) and ev.has_unhandled_verdicts(pkg2))
			ids, _ = AddressedReviewResolver(root, {'addresses_reviews': [{'basis': 'Fixed', 'evidence': ['proof.json'], 'review_id': 'v1'}], 'result': 'approved'}, pkg2, True, [e_legacy]).resolve_addressed()
			self.assertEqual(['v1'], ids)
			e_tampered = {**e_legacy, 'proof': {r1_p: '0' * 64}}
			self.assertFalse(QuorumEvaluator(root, {'reviews': [e_tampered]}).significant_findings(pkg2))
	# 2026-12-30
	# "Key cross-revision review finding tracking by requests and operation":
	# https://github.com/dmitry-ai/harness/issues/1313
	# @used-by :meth:`T160.t2()`
	# @used-by :meth:`T160.t4()`
	# @used-by :meth:`T160.t5()`
	@staticmethod
	def _write_reports(root: Path) -> tuple[str, str]:
		(root / 'r1.json').write_text(json.dumps({'findings': [{'id': 'F1', 'severity': 'significant', 'status': 'open'}]}), encoding='utf-8')
		(root / 'r2.json').write_text(json.dumps({'findings': []}), encoding='utf-8')
		return ('r1.json', 'r2.json')
if '__main__' == __name__:
	unittest.main()