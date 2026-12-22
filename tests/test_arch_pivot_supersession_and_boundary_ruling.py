# 2026-12-22 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
import hashlib
import json
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WT_ROOT / 'scripts'))
_PARENT = '11111111-1111-4111-8111-111111111111'
_REV_1 = '22222222-2222-4222-8222-222222222222'
_ISSUE = 'https://github.com/dmitry-ai/harness/issues/822'
# @used-by :meth:`ArchPivotSupersessionAndBoundaryRulingTests.test_03_scoped_boundary_ruling_changes_subject_digest_and_artifact_hash_without_code_edit()`
# @used-by :meth:`ArchPivotSupersessionAndBoundaryRulingTests.test_04_ruling_downgrades_out_of_scope_vectors_on_r1_and_r2_but_never_waives_data_flow_or_violated_invariant()`
# @used-by :meth:`ArchPivotSupersessionAndBoundaryRulingTests.test_05_r1_isolation_pattern_gate_and_violated_persistence()`
# @used-by :meth:`ArchPivotSupersessionAndBoundaryRulingTests.test_06_r1_r2_delta_composition_pivot_scope_and_remediation()`
def _spec(tag: str='v1') -> str:
	return f'## Architecture (Software Design Patterns)\n- **Pattern:** Strategy\n- **Category:** Behavioral\n- **Intent:** Encapsulate {tag} processing.\n- **Participants:** `src/a.py` (`Alpha`)\n- **Collaboration:** `Alpha.run` executes strategy.\n- **Consequences:** Compact module boundary.\n'
# @used-by :meth:`ArchPivotSupersessionAndBoundaryRulingTests.test_04_ruling_downgrades_out_of_scope_vectors_on_r1_and_r2_but_never_waives_data_flow_or_violated_invariant()`
# @used-by :meth:`ArchPivotSupersessionAndBoundaryRulingTests.test_05_r1_isolation_pattern_gate_and_violated_persistence()`
# @used-by :meth:`ArchPivotSupersessionAndBoundaryRulingTests.test_06_r1_r2_delta_composition_pivot_scope_and_remediation()`
def _verdict(pkg_rel: str, pkg_sha: str, findings: list[dict], *, result: str='needs_changes', inv_status: str='satisfied') -> dict:
	invs = [{'invariant': inv, 'status': inv_status if 0 == idx else 'satisfied', 'evidence': 'Checked.'} for idx, inv in enumerate(('source_of_truth_boundary', 'external_spec_conformance', 'producer_consumer_roundtrip', 'liveness_no_self_lock', 'runtime_budget'))]
	return {'schema_version': 1, 'review_mode': 'falsifier', 'package': pkg_rel, 'package_sha256': pkg_sha, 'result': result, 'summary': 'Audit result.', 'pattern_checks': [{'pattern': 'Strategy', 'category': 'Behavioral', 'participants_verified': True, 'overengineering_risk': 'low', 'outcome': 'grounded', 'evidence': 'Verified.'}], 'invariant_checks': invs, 'findings': findings}
# 2026-12-22 "Implement PivotSupersessionSpecification and ScopedBoundaryRulingSpecification with hash integration": https://github.com/dmitry-ai/harness/issues/822
class ArchPivotSupersessionAndBoundaryRulingTests(unittest.TestCase):
	# @used-by :meth:`ArchPivotSupersessionAndBoundaryRulingTests.test_03_scoped_boundary_ruling_changes_subject_digest_and_artifact_hash_without_code_edit()`
	# @used-by :meth:`ArchPivotSupersessionAndBoundaryRulingTests.test_04_ruling_downgrades_out_of_scope_vectors_on_r1_and_r2_but_never_waives_data_flow_or_violated_invariant()`
	# @used-by :meth:`ArchPivotSupersessionAndBoundaryRulingTests.test_05_r1_isolation_pattern_gate_and_violated_persistence()`
	# @used-by :meth:`ArchPivotSupersessionAndBoundaryRulingTests.test_06_r1_r2_delta_composition_pivot_scope_and_remediation()`
	@staticmethod
	def _seed_repo(base: Path) -> tuple[Path, Path]:
		proj = (base / 'proj').resolve()
		(proj / 'src').mkdir(parents=True)
		(proj / 'src/a.py').write_text('class Alpha:\n\tdef run(self):\n\t\treturn 1\n', encoding='utf-8')
		return (proj, proj)
	# @used-by :mod:`unittest`
	def test_01_pivot_supersession_marks_deleted_and_reset_module_findings_non_blocking(self) -> None:
		from Df.Harness.Arch.ConvergenceLedger import ConvergenceLedger
		from Df.Harness.Arch.DesignProxyEvaluator import DesignProxyEvaluator
		from Df.Harness.Arch.Enforcement import Enforcement
		from Df.Harness.Arch.PivotSupersessionSpecification import PivotSupersessionSpecification
		repo_a = 'C:/work/wt-a'
		repo_b = 'C:/work/wt-b'
		key_a = ConvergenceLedger.artifact_key(_ISSUE, 'code_diff', target_repo=repo_a)
		index = {'open_findings': [
			{'id': 'F-27', 'status': 'open', 'severity': 'critical', 'target': 'scripts/CmdLineParser.py', 'subject_kind': 'code_diff', 'issue_url': _ISSUE, 'target_repo': repo_a, 'description': 'Deleted parser'},
			{'id': 'F-31', 'status': 'open', 'severity': 'significant', 'target': 'scripts/CmdLineWord.py', 'subject_kind': 'code_diff', 'issue_url': _ISSUE, 'target_repo': repo_a, 'description': 'Reset helper'},
			{'id': 'F-99', 'status': 'open', 'severity': 'critical', 'target': 'scripts/CmdLineParser.py', 'subject_kind': 'code_diff', 'issue_url': _ISSUE, 'target_repo': repo_b, 'description': 'Sibling repo untouched'},
		], 'accepted_adr_precedents': {}, 'approved_subjects': {}, 'approved_modules': {}}
		changed = PivotSupersessionSpecification.apply_pivot_supersession(index, artifact_key=key_a, issue_url=_ISSUE, target_repo=repo_a, removed_modules=('scripts/CmdLineParser.py',), reset_modules=('scripts/CmdLineWord.py',), pivot_id='piv-1')
		self.assertEqual(['F-27', 'F-31'], changed)
		self.assertEqual('superseded_by_pivot', index['open_findings'][0]['status'])
		self.assertEqual('piv-1', index['open_findings'][0]['superseded_by_pivot_id'])
		self.assertEqual('superseded_by_pivot', index['open_findings'][1]['status'])
		self.assertEqual('open', index['open_findings'][2]['status'])
		blocking = Enforcement.blocking_findings(index)
		self.assertEqual(['F-99'], [f['id'] for f in blocking])
		index['open_findings'] = index['open_findings'][:2]
		self.assertEqual([], Enforcement.blocking_findings(index))
		self.assertFalse(DesignProxyEvaluator._DesignProxyEvaluator__has_blocking_issue_finding(index, _ISSUE))
	# @used-by :mod:`unittest`
	def test_02_scoped_boundary_ruling_validation_cap_and_never_waivable_invariants(self) -> None:
		from Df.Harness.Arch.ScopedBoundaryRulingSpecification import ScopedBoundaryRulingSpecification
		valid = {'ruling_id': 'rul-1', 'artifact_key': f'{_ISSUE}::code_diff', 'issue_url': _ISSUE, 'pivot_id': 'piv-1', 'target_scope': ['src/a.py'], 'in_scope_guarantees': ['Blocks PowerShell 5.1 command execution'], 'excluded_vector_tags': ['nested_base64_obfuscation'], 'allowed_violation_classes': ['other', 'arch-1:overengineering']}
		self.assertEqual([], ScopedBoundaryRulingSpecification.validate_ruling(valid))
		bad_waive = {**valid, 'allowed_violation_classes': ['arch-2:data_flow_defect']}
		self.assertTrue(bool(ScopedBoundaryRulingSpecification.validate_ruling(bad_waive)))
		bad_code4 = {**valid, 'allowed_violation_classes': ['code-4:file_sloc']}
		self.assertTrue(bool(ScopedBoundaryRulingSpecification.validate_ruling(bad_code4)))
		bad_empty = {**valid, 'in_scope_guarantees': []}
		self.assertTrue(bool(ScopedBoundaryRulingSpecification.validate_ruling(bad_empty)))
		idx: dict = {}
		stored = ScopedBoundaryRulingSpecification.record_ruling(idx, valid)
		self.assertEqual('rul-1', stored['ruling_id'])
		with self.assertRaisesRegex(ValueError, 'at most 1|already exists'):
			ScopedBoundaryRulingSpecification.record_ruling(idx, {**valid, 'ruling_id': 'rul-2'})
	# @used-by :mod:`unittest`
	def test_03_scoped_boundary_ruling_changes_subject_digest_and_artifact_hash_without_code_edit(self) -> None:
		from Df.Harness.Arch.ConvergenceLedger import ConvergenceLedger
		from Df.Harness.Arch.ConvergenceMetricsEvaluator import ConvergenceMetricsEvaluator
		from Df.Harness.Arch.ReviewIndexRepository import ReviewIndexRepository
		from Df.Harness.Arch.ReviewStore import ReviewStore
		from Df.Harness.Arch.ScopedBoundaryRulingSpecification import ScopedBoundaryRulingSpecification
		with tempfile.TemporaryDirectory() as td:
			proj, repo = self._seed_repo(Path(td))
			p1 = ReviewStore.prepare_package(proj, _PARENT, kind='code_diff', spec_text=_spec('r1'), repo=repo, files=['src/a.py'], issue_url=_ISSUE)
			h1 = ConvergenceMetricsEvaluator.artifact_hash(_spec('r1'), p1['module_hashes'])[0]
			key = ConvergenceLedger.artifact_key(_ISSUE, 'code_diff', target_repo=repo.as_posix())
			ruling = {'ruling_id': 'rul-1', 'artifact_key': key, 'issue_url': _ISSUE, 'pivot_id': 'piv-1', 'target_scope': ['src/a.py'], 'in_scope_guarantees': ['Direct shell match'], 'excluded_vector_tags': ['red_team_obfuscation'], 'allowed_violation_classes': ['other']}
			h2 = ConvergenceMetricsEvaluator.artifact_hash(_spec('r1'), p1['module_hashes'], scoped_boundary_ruling=ruling)[0]
			self.assertNotEqual(h1, h2)
			ReviewIndexRepository.locked_update(proj, lambda idx: (ScopedBoundaryRulingSpecification.record_ruling(idx, ruling), True))
			p2 = ReviewStore.prepare_package(proj, _PARENT, kind='code_diff', spec_text=_spec('r1'), repo=repo, files=['src/a.py'], issue_url=_ISSUE)
			self.assertNotEqual(p1['subject_sha256'], p2['subject_sha256'])
			pkg_data = json.loads(Path(p2['package_abspath']).read_text(encoding='utf-8'))
			self.assertEqual('rul-1', (pkg_data.get('scoped_boundary_ruling') or {}).get('ruling_id'))
	# @used-by :mod:`unittest`
	def test_04_ruling_downgrades_out_of_scope_vectors_on_r1_and_r2_but_never_waives_data_flow_or_violated_invariant(self) -> None:
		from Df.Harness.Arch.ConvergenceLedger import ConvergenceLedger
		from Df.Harness.Arch.Enforcement import Enforcement
		from Df.Harness.Arch.RepoReceiptSpecification import RepoReceiptSpecification
		from Df.Harness.Arch.ReviewIndexRepository import ReviewIndexRepository
		from Df.Harness.Arch.ReviewStore import ReviewStore
		from Df.Harness.Arch.ScopedBoundaryRulingSpecification import ScopedBoundaryRulingSpecification
		with tempfile.TemporaryDirectory() as td:
			proj, repo = self._seed_repo(Path(td))
			key = ConvergenceLedger.artifact_key(_ISSUE, 'code_diff', target_repo=repo.as_posix())
			ruling = {'ruling_id': 'rul-1', 'artifact_key': key, 'issue_url': _ISSUE, 'pivot_id': 'piv-1', 'target_scope': ['src/a.py'], 'in_scope_guarantees': ['Blocks direct ps51'], 'excluded_vector_tags': ['nested_obfuscation'], 'allowed_violation_classes': ['other']}
			ReviewIndexRepository.locked_update(proj, lambda idx: (ScopedBoundaryRulingSpecification.record_ruling(idx, ruling), True))
			p1 = ReviewStore.prepare_package(proj, _PARENT, kind='code_diff', spec_text=_spec('post1'), repo=repo, files=['src/a.py'], issue_url=_ISSUE)
			oos_f = [{'id': 'F-1', 'target': 'src/a.py', 'symbol': 'Alpha.run', 'rule_id': 'other', 'violation_class': 'other', 'severity': 'significant', 'status': 'open', 'description': 'Nested obfuscation vector'}]
			unrelated_f = {'id': 'F-2', 'target': 'src/a.py', 'symbol': 'Alpha.run', 'rule_id': 'other', 'violation_class': 'other', 'severity': 'significant', 'status': 'open', 'description': 'Missing timeout check'}
			self.assertFalse(ScopedBoundaryRulingSpecification.is_covered_by_ruling(None, unrelated_f, ruling=ruling))
			v_bad_inv = json.dumps(_verdict(p1['package'], p1['package_sha256'], oos_f, inv_status='violated')).encode('utf-8')
			r_inv = ReviewStore(proj, auth_fn=lambda *_a, **_kw: {'final_response_sha256': hashlib.sha256(v_bad_inv).hexdigest(), 'proof': 'ok'}).record_review(v_bad_inv, parent_id=_PARENT, reviewer_id=_REV_1)
			self.assertEqual('needs_changes', r_inv['result'])
			(repo / 'src/a.py').write_text('class Alpha:\n\tdef run(self):\n\t\treturn 2\n', encoding='utf-8')
			p2 = ReviewStore.prepare_package(proj, _PARENT, kind='code_diff', spec_text=_spec('post2'), repo=repo, files=['src/a.py'], issue_url=_ISSUE, remediation_log=['F-1=Checked'])
			df_f = [{'id': 'F-33', 'target': 'src/a.py', 'symbol': 'Alpha.run', 'rule_id': 'arch-2:data_flow_defect', 'violation_class': 'suboptimal_paradigm', 'severity': 'critical', 'status': 'open', 'description': 'Real data flow bug'}]
			v_df = json.dumps(_verdict(p2['package'], p2['package_sha256'], df_f)).encode('utf-8')
			r_df = ReviewStore(proj, auth_fn=lambda *_a, **_kw: {'final_response_sha256': hashlib.sha256(v_df).hexdigest(), 'proof': 'ok'}).record_review(v_df, parent_id=_PARENT, reviewer_id=_REV_1)
			self.assertEqual('needs_changes', r_df['result'])
			(repo / 'src/a.py').write_text('class Alpha:\n\tdef run(self):\n\t\treturn 3\n', encoding='utf-8')
			p3 = ReviewStore.prepare_package(proj, _PARENT, kind='code_diff', spec_text=_spec('post3'), repo=repo, files=['src/a.py'], issue_url=_ISSUE, remediation_log=['F-33=Fixed data flow'])
			v_ok = json.dumps(_verdict(p3['package'], p3['package_sha256'], oos_f)).encode('utf-8')
			r_ok = ReviewStore(proj, auth_fn=lambda *_a, **_kw: {'final_response_sha256': hashlib.sha256(v_ok).hexdigest(), 'proof': 'ok'}).record_review(v_ok, parent_id=_PARENT, reviewer_id=_REV_1)
			self.assertEqual('approved', r_ok['result'])
			self.assertEqual('scoped_boundary_ruling', r_ok['approval_provenance'])
			self.assertEqual(1, len(r_ok['advisory_backlog']))
			scoped_idx, _ = RepoReceiptSpecification().load_scoped_index(repo, [ReviewIndexRepository.index_path(proj)])
			self.assertIn(key, scoped_idx.get('scoped_boundary_rulings') or {})
			self.assertEqual([], Enforcement.blocking_findings(scoped_idx))
			self.assertEqual([], ReviewStore.inspect_status(proj, parent_id=_PARENT, issue_url=_ISSUE)['blocking_findings'])
	# @used-by :mod:`unittest`
	def test_05_r1_isolation_pattern_gate_and_violated_persistence(self) -> None:
		from Df.Harness.Arch.ConvergenceLedger import ConvergenceLedger
		from Df.Harness.Arch.Enforcement import Enforcement
		from Df.Harness.Arch.ReviewIndexRepository import ReviewIndexRepository
		from Df.Harness.Arch.ReviewStore import ReviewStore
		from Df.Harness.Arch.ScopedBoundaryRulingSpecification import ScopedBoundaryRulingSpecification
		with tempfile.TemporaryDirectory() as td:
			proj, repo = self._seed_repo(Path(td))
			other_issue = 'https://github.com/dmitry-ai/harness/issues/999'
			key_a = ConvergenceLedger.artifact_key(_ISSUE, 'code_diff', target_repo=repo.as_posix())
			ruling_a = {'ruling_id': 'rul-a', 'artifact_key': key_a, 'issue_url': _ISSUE, 'pivot_id': 'piv-1', 'target_scope': ['src/a.py'], 'in_scope_guarantees': ['Direct match'], 'excluded_vector_tags': ['nested_obfuscation'], 'allowed_violation_classes': ['other']}
			ReviewIndexRepository.locked_update(proj, lambda idx: (ScopedBoundaryRulingSpecification.record_ruling(idx, ruling_a), True))
			punct_f = {'id': 'F-P', 'target': 'src/a.py', 'symbol': 'Alpha.run', 'rule_id': 'other', 'violation_class': 'other', 'severity': 'significant', 'status': 'open', 'description': 'Nested obfuscation.'}
			self.assertTrue(ScopedBoundaryRulingSpecification.is_covered_by_ruling(None, punct_f, ruling=ruling_a))
			p_other = ReviewStore.prepare_package(proj, _PARENT, kind='code_diff', spec_text=_spec('other'), repo=repo, files=['src/a.py'], issue_url=other_issue)
			v_other = json.dumps(_verdict(p_other['package'], p_other['package_sha256'], [punct_f])).encode('utf-8')
			r_other = ReviewStore(proj, auth_fn=lambda *_a, **_kw: {'final_response_sha256': hashlib.sha256(v_other).hexdigest(), 'proof': 'ok'}).record_review(v_other, parent_id=_PARENT, reviewer_id=_REV_1)
			self.assertEqual('needs_changes', r_other['result'])
			self.assertTrue(any(('F-P' == f['id'] and other_issue == f.get('issue_url') for f in r_other['open_findings'])))
			p_a1 = ReviewStore.prepare_package(proj, _PARENT, kind='code_diff', spec_text=_spec('a1'), repo=repo, files=['src/a.py'], issue_url=_ISSUE)
			v_bad_pat = _verdict(p_a1['package'], p_a1['package_sha256'], [punct_f])
			v_bad_pat['pattern_checks'][0]['outcome'] = 'pattern_washing'
			raw_bp = json.dumps(v_bad_pat).encode('utf-8')
			r_bp = ReviewStore(proj, auth_fn=lambda *_a, **_kw: {'final_response_sha256': hashlib.sha256(raw_bp).hexdigest(), 'proof': 'ok'}).record_review(raw_bp, parent_id=_PARENT, reviewer_id=_REV_1)
			self.assertEqual('needs_changes', r_bp['result'])
			self.assertTrue(any(('F-P' == f['id'] and _ISSUE == f.get('issue_url') for f in Enforcement.blocking_findings(ReviewIndexRepository.load(proj)))))
	# @used-by :mod:`unittest`
	def test_06_r1_r2_delta_composition_pivot_scope_and_remediation(self) -> None:
		from Df.Harness.Arch.ConvergenceLedger import ConvergenceLedger
		from Df.Harness.Arch.PivotSupersessionSpecification import PivotSupersessionSpecification
		from Df.Harness.Arch.ReviewIndexRepository import ReviewIndexRepository
		from Df.Harness.Arch.ReviewStore import ReviewStore
		from Df.Harness.Arch.ScopedBoundaryRulingSpecification import ScopedBoundaryRulingSpecification
		with tempfile.TemporaryDirectory() as td:
			proj, repo = self._seed_repo(Path(td))
			(repo / 'src/b.py').write_text('class Beta:\n\tdef run(self):\n\t\treturn 1\n', encoding='utf-8')
			key_a = ConvergenceLedger.artifact_key(_ISSUE, 'code_diff', target_repo=repo.as_posix())
			p1 = ReviewStore.prepare_package(proj, _PARENT, kind='code_diff', spec_text=_spec('r1'), repo=repo, files=['src/a.py', 'src/b.py'], issue_url=_ISSUE)
			f1 = {'id': 'F-W', 'target': 'src/a.py', 'symbol': 'Alpha.run', 'rule_id': 'other', 'violation_class': 'other', 'severity': 'significant', 'status': 'open', 'description': 'Nested obfuscation.'}
			v1 = json.dumps(_verdict(p1['package'], p1['package_sha256'], [f1])).encode('utf-8')
			ReviewStore(proj, auth_fn=lambda *_a, **_kw: {'final_response_sha256': hashlib.sha256(v1).hexdigest(), 'proof': 'ok'}).record_review(v1, parent_id=_PARENT, reviewer_id=_REV_1)
			ruling_a = {'ruling_id': 'rul-a', 'artifact_key': key_a, 'issue_url': _ISSUE, 'pivot_id': 'piv-1', 'target_scope': ['src/a.py'], 'in_scope_guarantees': ['Direct match'], 'excluded_vector_tags': ['nested_obfuscation'], 'allowed_violation_classes': ['other']}
			ReviewIndexRepository.locked_update(proj, lambda idx: (ScopedBoundaryRulingSpecification.record_ruling(idx, ruling_a), True))
			self.assertEqual([], ScopedBoundaryRulingSpecification.filter_unwaived_finding_ids(ReviewIndexRepository.load(proj), ['F-W'], issue_url=_ISSUE, kind='code_diff', target_repo=repo.as_posix()))
			(repo / 'src/a.py').write_text('class Alpha:\n\tdef run(self):\n\t\treturn 2\n', encoding='utf-8')
			p2 = ReviewStore.prepare_package(proj, _PARENT, kind='code_diff', spec_text=_spec('r1'), repo=repo, files=['src/a.py', 'src/b.py'], issue_url=_ISSUE, require_remediation=True)
			v2 = json.dumps(_verdict(p2['package'], p2['package_sha256'], [f1, {'id': 'F-B', 'target': 'src/b.py', 'symbol': 'Beta.run', 'rule_id': 'arch-1:overengineering', 'violation_class': 'overengineering', 'severity': 'significant', 'status': 'open', 'description': 'Unrelated clean file'}])).encode('utf-8')
			r2 = ReviewStore(proj, auth_fn=lambda *_a, **_kw: {'final_response_sha256': hashlib.sha256(v2).hexdigest(), 'proof': 'ok'}).record_review(v2, parent_id=_PARENT, reviewer_id=_REV_1)
			self.assertEqual('approved', r2['result'])
			self.assertEqual(2, len(r2['advisory_backlog']))
			piv_idx = {'open_findings': [{'id': 'F-D', 'status': 'open', 'target': 'src/a.py', 'subject_kind': 'design', 'issue_url': _ISSUE, 'target_repo': repo.as_posix()}, {'id': 'F-N', 'status': 'open', 'target': 'src/a.py', 'subject_kind': 'code_diff', 'issue_url': None, 'target_repo': repo.as_posix()}]}
			self.assertEqual([], PivotSupersessionSpecification.apply_pivot_supersession(piv_idx, artifact_key=key_a, issue_url=_ISSUE, target_repo=repo.as_posix(), removed_modules=('src/a.py',), pivot_id='piv-2'))
if '__main__' == __name__:
	unittest.main()