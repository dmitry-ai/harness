# 2026-12-07 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-07 "Add canonical finding signatures and delta-pinned audit clustering": https://github.com/dmitry-ai/harness/issues/572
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
_ISSUE = 'https://github.com/dmitry-ai/harness/issues/572'
_PARENT = '4557acdd-b085-4a82-a7d4-4ae0a00c1844'
class DeltaPinnedAuditTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_finding_signature_normalizer_and_validator_symbol_rule_id(self) -> None:
		from Df.Harness.Arch.FindingSignatureNormalizer import FindingSignatureNormalizer
		from Df.Harness.Arch.ReviewValidator import ReviewValidator
		f1 = {'id': 'F-1', 'violation_class': 'participant_mismatch', 'severity': 'significant', 'status': 'open', 'target': '\ua616/data/worktrees/wt-561/scripts/Df/Harness/Git/ShellSegmenter.py:5', 'symbol': '_TOKEN_RE', 'rule_id': 'ARCH-1:PARTICIPANT_MISMATCH', 'description': 'First wording.'}
		f2 = {'id': 'F-9', 'violation_class': 'participant_mismatch', 'severity': 'significant', 'status': 'open', 'target': '\u2c0f/\u227b/\u2655/\u26ef/scripts/Df/Harness/Git/ShellSegmenter.py:12', 'symbol': '_token_re', 'rule_id': 'arch-1:participant_mismatch', 'description': 'Reworded.'}
		self.assertEqual(FindingSignatureNormalizer.signature(f1), FindingSignatureNormalizer.signature(f2))
		self.assertEqual('df/harness/git/shellsegmenter.py|_token_re|arch-1:participant_mismatch', FindingSignatureNormalizer.signature(f1))
		f_path = {'id': 'F-2', 'violation_class': 'pattern_washing', 'severity': 'significant', 'status': 'open', 'target': 'scripts/Df/Harness/Arch/ReviewStore.py:prepare_package', 'description': 'Path form.'}
		f_dot = {'id': 'F-3', 'violation_class': 'pattern_washing', 'severity': 'significant', 'status': 'open', 'target': 'Df.Harness.Arch.ReviewStore.ReviewStore.prepare_package', 'description': 'Dotted form.'}
		self.assertEqual(FindingSignatureNormalizer.signature(f_path), FindingSignatureNormalizer.signature(f_dot))
		self.assertEqual('df/harness/arch/reviewstore.py|prepare_package|pattern_washing', FindingSignatureNormalizer.signature(f_path))
		self.assertEqual({FindingSignatureNormalizer.signature(f1), FindingSignatureNormalizer.signature(f_path)}, FindingSignatureNormalizer.normalize_findings([f1, f_path, {**f2, 'status': 'resolved'}]))
		self.assertEqual(FindingSignatureNormalizer.signature(f1), FindingSignatureNormalizer.annotate_finding(f1)['canonical_signature'])
		pkg_rel, pkg_sha = ('\ua616/data/arch-reviews/packages/p.json', 'a' * 64)
		base_v = {'schema_version': 1, 'review_mode': 'falsifier', 'package': pkg_rel, 'package_sha256': pkg_sha, 'result': 'needs_changes', 'summary': 'Check.', 'pattern_checks': [{'pattern': 'Facade', 'category': 'Structural', 'participants_verified': True, 'overengineering_risk': 'low', 'outcome': 'grounded', 'evidence': 'Verified.'}], 'findings': [f1, f_path]}
		self.assertEqual([], ReviewValidator().validate(base_v, package_rel=pkg_rel, package_sha256=pkg_sha))
		self.assertTrue(any(('symbol' in e for e in ReviewValidator().validate({**base_v, 'findings': [{**f1, 'symbol': '   '}]}, package_rel=pkg_rel, package_sha256=pkg_sha))))
		self.assertTrue(any(('rule_id' in e for e in ReviewValidator().validate({**base_v, 'findings': [{**f1, 'rule_id': 123}]}, package_rel=pkg_rel, package_sha256=pkg_sha))))
	# @used-by :mod:`unittest`
	def test_02_partition_clusters_filters_non_paths_and_balances_boundaries(self) -> None:
		from Df.Harness.Arch.DeltaPinnedAudit import DeltaPinnedAudit
		from Df.Harness.Arch.ReviewStore import ReviewStore
		self.assertEqual([[f'scripts/m{i:02d}.py' for i in range(8)]], DeltaPinnedAudit.partition_clusters([f'scripts/m{i:02d}.py' for i in range(8)]))
		self.assertEqual([5, 4], [len(c) for c in DeltaPinnedAudit.partition_clusters([f'scripts/m{i:02d}.py' for i in range(9)])])
		seventeen = [f'scripts/m{i:02d}.py' for i in range(17)]
		dep_order = list(reversed(seventeen))
		clusters = DeltaPinnedAudit.partition_clusters(seventeen, dependency_order=dep_order)
		self.assertEqual([6, 6, 5], [len(c) for c in clusters])
		self.assertEqual(dep_order, [m for c in clusters for m in c])
		with tempfile.TemporaryDirectory() as td:
			proj = Path(td).resolve()
			small_spec = '- **Pattern:** Facade  \n- **Category:** Structural  \n- **Intent:** Small design.  \n- **Participants:** `scripts/a.py` (`Alpha`, `Alpha.m1`, `Alpha.m2`, `Alpha.m3`, `Alpha.m4`, `Alpha.m5`, `Alpha.m6`, `Alpha.m7`, `Alpha.m8`, `Alpha.m9`)  \n- **Collaboration:** Calls.  \n- **Consequences:** Single cluster.  \n'
			prep_small = ReviewStore.prepare_package(proj, _PARENT, kind='design', spec_text=small_spec, issue_url=_ISSUE)
			self.assertEqual([['scripts/a.py']], prep_small['audit_clusters'])
			self.assertNotIn('audit_clusters', json.loads((proj / prep_small['package']).read_text(encoding='utf-8')))
			parts = ', '.join((f'`scripts/m{i:02d}.py` (`M{i:02d}`)' for i in range(12)))
			big_spec = f'- **Pattern:** Facade  \n- **Category:** Structural  \n- **Intent:** Cluster 12 modules.  \n- **Participants:** {parts}  \n- **Collaboration:** Ordered facade layers.  \n- **Consequences:** Bounded audit scope.  \n'
			prep_big = ReviewStore.prepare_package(proj, _PARENT, kind='design', spec_text=big_spec, issue_url=_ISSUE)
			self.assertEqual([6, 6], [len(c) for c in prep_big['audit_clusters']])
			self.assertEqual(prep_big['audit_clusters'], json.loads((proj / prep_big['package']).read_text(encoding='utf-8'))['audit_clusters'])
	# @used-by :mod:`unittest`
	def test_03_clean_pinning_and_late_discovery_fail_closed_on_global_and_multi_module(self) -> None:
		from Df.Harness.Arch.DeltaPinnedAudit import DeltaPinnedAudit
		r1_hashes = {'scripts/a.py': 'sha-a1', 'scripts/b.py': 'sha-b1', 'scripts/c.py': 'sha-c1'}
		r1_findings = [{'id': 'F-1', 'violation_class': 'other', 'severity': 'significant', 'status': 'open', 'target': 'scripts/a.py', 'description': 'Fix A.'}]
		clean = DeltaPinnedAudit.compute_clean_module_hashes(r1_hashes, r1_findings)
		self.assertEqual({'scripts/b.py': 'sha-b1', 'scripts/c.py': 'sha-c1'}, clean)
		global_f = [{'id': 'F-GLOB', 'violation_class': 'other', 'severity': 'significant', 'status': 'open', 'target': 'Design architecture', 'description': 'Global scope defect.'}]
		self.assertEqual({}, DeltaPinnedAudit.compute_clean_module_hashes(r1_hashes, global_f))
		r2_hashes = {'scripts/a.py': 'sha-a2', 'scripts/b.py': 'sha-b1', 'scripts/c.py': 'sha-c2'}
		r2_findings = [
			{'id': 'F-2', 'violation_class': 'other', 'severity': 'significant', 'status': 'open', 'target': 'scripts/b.py', 'description': 'Late discovery on unchanged B.'},
			{'id': 'F-3', 'violation_class': 'other', 'severity': 'significant', 'status': 'open', 'target': 'scripts/c.py', 'description': 'Finding on edited C.'},
			{'id': 'F-4', 'violation_class': 'other', 'severity': 'significant', 'status': 'open', 'target': 'scripts/a.py', 'description': 'Previously flagged A.'},
			{'id': 'F-5', 'violation_class': 'other', 'severity': 'significant', 'status': 'open', 'target': 'scripts/b.py and scripts/c.py', 'description': 'Multi-module crossing edited C.'},
		]
		classified = DeltaPinnedAudit.classify_late_discoveries(r2_findings, round_index=2, round1_module_hashes=r1_hashes, current_module_hashes=r2_hashes, round1_flagged_modules={'scripts/a.py'})
		by_id = {f['id']: f for f in classified}
		self.assertTrue(by_id['F-2']['late_discovery'])
		self.assertIn('canonical_signature', by_id['F-2'])
		self.assertFalse(by_id['F-3']['late_discovery'])
		self.assertFalse(by_id['F-4']['late_discovery'])
		self.assertFalse(by_id['F-5']['late_discovery'])
		ctx = DeltaPinnedAudit.build_delta_verify_context(r2_hashes, base_approved_sha256='pkg-sha-r3', clean_module_hashes=clean, open_findings=r2_findings)
		self.assertEqual(['scripts/b.py'], ctx['unchanged_pinned_modules'])
		self.assertEqual(['scripts/a.py', 'scripts/c.py'], ctx['changed_modules_since_base'])
		self.assertEqual(4, len(ctx['open_finding_signatures']))
	# @used-by :mod:`unittest`
	def test_04_evaluate_delta_verify_matches_validator_approval_invariants(self) -> None:
		from Df.Harness.Arch.DeltaPinnedAudit import DeltaPinnedAudit
		ok_check = {'pattern': 'Facade', 'category': 'Structural', 'participants_verified': True, 'overengineering_risk': 'low', 'outcome': 'grounded', 'evidence': 'OK.'}
		other_f = [{'id': 'F-1', 'violation_class': 'other', 'severity': 'significant', 'status': 'open', 'target': 'scripts/b.py', 'description': 'Concrete defect.'}]
		dv_ok = DeltaPinnedAudit.evaluate_delta_verify({'result': 'needs_changes', 'pattern_checks': [ok_check], 'findings': other_f}, 'pkg-r3')
		self.assertTrue(dv_ok['eligible'])
		self.assertEqual('DELTA_VERIFY', dv_ok['mode'])
		self.assertEqual('pkg-r3', dv_ok['base_approved_sha256'])
		# 2026-12-08 "Implement ReviewLedgerWriter and bounded Round 2 delta convergence": https://github.com/dmitry-ai/harness/issues/611
		dv_pm = DeltaPinnedAudit.evaluate_delta_verify({'result': 'needs_changes', 'pattern_checks': [ok_check], 'findings': [{**other_f[0], 'violation_class': 'participant_mismatch'}]}, 'pkg-r3')
		self.assertTrue(dv_pm['eligible'])
		for bad_verdict in (
			{'result': 'needs_changes', 'pattern_checks': [], 'findings': other_f},
			{'result': 'needs_changes', 'pattern_checks': [{**ok_check, 'outcome': 'overengineered'}], 'findings': other_f},
			{'result': 'needs_changes', 'pattern_checks': [{**ok_check, 'overengineering_risk': 'high'}], 'findings': other_f},
			{'result': 'needs_changes', 'pattern_checks': [ok_check], 'findings': [{**other_f[0], 'violation_class': 'pattern_washing'}]},
		):
			res = DeltaPinnedAudit.evaluate_delta_verify(bad_verdict, 'pkg-r3')
			self.assertFalse(res['eligible'], bad_verdict)
			self.assertEqual('FULL_AUDIT', res['mode'])
			self.assertIsNone(res['base_approved_sha256'])
if '__main__' == __name__:
	unittest.main()
