# 2026-12-08 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-08 "Harden unified design supersession and Round 2 convergence gates": https://github.com/dmitry-ai/harness/issues/616
from __future__ import annotations
from pathlib import Path
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
_CONV_A = 'aaaaaaaa-1111-4111-8111-111111111111'
_CONV_B = 'bbbbbbbb-2222-4222-8222-222222222222'
_REV_PFX = 'eeeeeeee-5555-4555-8555-5555555555'
_PARENT = 'https://github.com/dmitry-ai/harness/issues/614'
_CHILD = 'https://github.com/dmitry-ai/harness/issues/616'
_OTHER = 'https://github.com/dmitry-ai/harness/issues/999'
# @used-by :meth:`ArchUnifiedSupersessionAndDeltaChecklistTests.test_01_unified_design_code_diff_supersedes_same_and_parent_design_findings_only_on_covered_modules()`
# @used-by :meth:`ArchUnifiedSupersessionAndDeltaChecklistTests.test_02a_round2_delta_checklist_promotes_clean_unrelated_pattern_finding()`
# @used-by :meth:`ArchUnifiedSupersessionAndDeltaChecklistTests.test_02b_round2_delta_checklist_fails_closed_on_neighbors_ungrounded_and_unclean()`
# @used-by :meth:`ArchUnifiedSupersessionAndDeltaChecklistTests.test_02c_round2_ungrounded_mixed_verdict_preserves_orig_findings_without_stripping_advisory()`
def _record(root: Path, prep: dict, rev_idx: int, *, parent: str=_CONV_A, result: str='needs_changes', outcome: str='grounded', risk: str='low', findings: list[dict] | None=None, invariant_checks: list[dict] | None=None) -> dict:
	from Df.Harness.Arch.ReviewStore import ReviewStore
	ok = 'approved' == result or 'grounded' == outcome
	check = {'pattern': 'Strategy', 'category': 'Behavioral', 'participants_verified': ok, 'overengineering_risk': risk, 'outcome': 'grounded' if 'approved' == result else outcome, 'evidence': 'Checked.'}
	verdict: dict = {'schema_version': 1, 'review_mode': 'falsifier', 'package': prep['package'], 'package_sha256': prep['package_sha256'], 'result': result, 'summary': f'R{rev_idx}.', 'pattern_checks': [check], 'findings': [] if 'approved' == result else (findings or [])}
	if None is not invariant_checks:
		verdict['invariant_checks'] = invariant_checks
	raw = json.dumps(verdict).encode('utf-8')
	return ReviewStore(root, auth_fn=lambda *_a, **_kw: {'final_response_sha256': hashlib.sha256(raw).hexdigest(), 'proof': 'ok'}).record_review(raw, parent_id=parent, reviewer_id=f'{_REV_PFX}{rev_idx:02d}')
# @used-by :meth:`ArchUnifiedSupersessionAndDeltaChecklistTests.test_02a_round2_delta_checklist_promotes_clean_unrelated_pattern_finding()`
# @used-by :meth:`ArchUnifiedSupersessionAndDeltaChecklistTests.test_02b_round2_delta_checklist_fails_closed_on_neighbors_ungrounded_and_unclean()`
# @used-by :meth:`ArchUnifiedSupersessionAndDeltaChecklistTests.test_02c_round2_ungrounded_mixed_verdict_preserves_orig_findings_without_stripping_advisory()`
def _seed_three_module_repo(repo: Path) -> None:
	(repo / 'scripts').mkdir(parents=True, exist_ok=True)
	(repo / 'scripts/a.py').write_text('from scripts.b import B\nclass A:\n\tpass\n', encoding='utf-8')
	(repo / 'scripts/b.py').write_text('class B:\n\tpass\n', encoding='utf-8')
	(repo / 'scripts/c.py').write_text('class C:\n\tpass\n', encoding='utf-8')
# @used-by :meth:`ArchUnifiedSupersessionAndDeltaChecklistTests.test_01_unified_design_code_diff_supersedes_same_and_parent_design_findings_only_on_covered_modules()`
# @used-by :meth:`ArchUnifiedSupersessionAndDeltaChecklistTests.test_02a_round2_delta_checklist_promotes_clean_unrelated_pattern_finding()`
# @used-by :meth:`ArchUnifiedSupersessionAndDeltaChecklistTests.test_02b_round2_delta_checklist_fails_closed_on_neighbors_ungrounded_and_unclean()`
# @used-by :meth:`ArchUnifiedSupersessionAndDeltaChecklistTests.test_02c_round2_ungrounded_mixed_verdict_preserves_orig_findings_without_stripping_advisory()`
def _spec(note: str, paths: tuple[str, ...]) -> str:
	parts = ', '.join((f'`{p}`' for p in paths))
	return f'- **Pattern:** Strategy  \n- **Category:** Behavioral  \n- **Intent:** {note}  \n- **Participants:** {parts}  \n- **Collaboration:** Isolated modules for {note}.  \n- **Consequences:** Bounded convergence ({note}).  \n'
class ArchUnifiedSupersessionAndDeltaChecklistTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_unified_design_code_diff_supersedes_same_and_parent_design_findings_only_on_covered_modules(self) -> None:
		from Df.Harness.Arch.ReviewIndexRepository import ReviewIndexRepository
		from Df.Harness.Arch.ReviewStore import ReviewStore
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj, main_repo = (base / 'proj', base / 'proj/code')
			(main_repo / 'src').mkdir(parents=True)
			(main_repo / 'src/engine.py').write_text('class Engine:\n\tdef run(self):\n\t\treturn 1\n', encoding='utf-8', newline='\n')
			(main_repo / 'src/helper.py').write_text('class Helper:\n\tdef help(self):\n\t\treturn 1\n', encoding='utf-8', newline='\n')
			for args in (('init', '-b', 'main'), ('config', 'user.email', 't@example.com'), ('config', 'user.name', 'Test'), ('add', '.'), ('commit', '--no-verify', '-m', 'init')):
				subprocess.run(['git', '--no-optional-locks', '-C', str(main_repo), *args], stdin=subprocess.DEVNULL, capture_output=True, timeout=30, check=True)
			wt_a = (proj / '\ua616/data/worktrees/wt-616').resolve()
			wt_a.parent.mkdir(parents=True, exist_ok=True)
			subprocess.run(['git', '--no-optional-locks', '-C', str(main_repo), 'worktree', 'add', '-b', 'task/616', str(wt_a), 'main'], stdin=subprocess.DEVNULL, capture_output=True, timeout=30, check=True)
			ev_dir = proj / '\ua616/KB/Evidence/GitHub/dmitry-ai__harness'
			ev_dir.mkdir(parents=True, exist_ok=True)
			(ev_dir / 'issue-614.json').write_text(json.dumps({'number': 614, 'state': 'closed', 'state_reason': 'completed'}), encoding='utf-8')
			(ev_dir / 'issue-616.json').write_text(json.dumps({'number': 616, 'state': 'open', 'parent_number': 614}), encoding='utf-8')
			(ev_dir / 'issue-999.json').write_text(json.dumps({'number': 999, 'state': 'open'}), encoding='utf-8')
			d_par = ReviewStore.prepare_package(proj, _CONV_B, kind='design', spec_text=_spec('par', ('src/engine.py', 'src/helper.py')), repo=main_repo, issue_url=_PARENT)
			_record(proj, d_par, 1, parent=_CONV_B, outcome='pattern_washing', findings=[{'id': 'D-PAR-COV', 'violation_class': 'pattern_washing', 'severity': 'significant', 'status': 'open', 'target': 'src/engine.py', 'description': 'Parent engine.'}, {'id': 'D-PAR-UNCOV', 'violation_class': 'pattern_washing', 'severity': 'significant', 'status': 'open', 'target': 'src/helper.py', 'description': 'Parent helper.'}, {'id': 'D-PAR-PROSE', 'violation_class': 'pattern_washing', 'severity': 'significant', 'status': 'open', 'target': 'spec_text', 'description': 'Parent prose.'}])
			d_same = ReviewStore.prepare_package(proj, _CONV_B, kind='design', spec_text=_spec('child', ('src/engine.py',)), issue_url=_CHILD)
			_record(proj, d_same, 2, parent=_CONV_B, outcome='pattern_washing', findings=[{'id': 'D-SAME-COV', 'violation_class': 'pattern_washing', 'severity': 'significant', 'status': 'open', 'target': 'src/engine.py', 'description': 'Child engine.'}])
			d_oth = ReviewStore.prepare_package(proj, _CONV_B, kind='design', spec_text=_spec('other', ('src/engine.py',)), repo=main_repo, issue_url=_OTHER)
			_record(proj, d_oth, 3, parent=_CONV_B, outcome='pattern_washing', findings=[{'id': 'D-OTHER', 'violation_class': 'pattern_washing', 'severity': 'significant', 'status': 'open', 'target': 'src/engine.py', 'description': 'Other issue.'}])
			non_uni = ReviewStore.prepare_package(proj, _CONV_A, kind='code_diff', spec_text=None, repo=wt_a, files=['src/engine.py'], issue_url=_CHILD)
			_record(proj, non_uni, 4, result='approved')
			self.assertEqual({'D-PAR-COV', 'D-PAR-UNCOV', 'D-PAR-PROSE', 'D-SAME-COV', 'D-OTHER'}, {f['id'] for f in ReviewIndexRepository.load(proj)['open_findings']})
			(wt_a / 'src/engine.py').write_text('class Engine:\n\tdef run(self):\n\t\treturn 2\n', encoding='utf-8', newline='\n')
			uni = ReviewStore.prepare_package(proj, _CONV_A, kind='code_diff', spec_text=_spec('unified 616', ('src/engine.py',)), repo=wt_a, files=['src/engine.py'], issue_url=_CHILD)
			self.assertTrue(json.loads((proj / uni['package']).read_text(encoding='utf-8')).get('unified_design'))
			_record(proj, uni, 5, result='approved')
			self.assertEqual({'D-PAR-UNCOV', 'D-PAR-PROSE', 'D-OTHER'}, {f['id'] for f in ReviewIndexRepository.load(proj)['open_findings']})
	# @used-by :mod:`unittest`
	def test_02a_round2_delta_checklist_promotes_clean_unrelated_pattern_finding(self) -> None:
		from Df.Harness.Arch.ConvergenceLedger import ConvergenceLedger
		from Df.Harness.Arch.DeltaPinnedAudit import DeltaPinnedAudit
		from Df.Harness.Arch.ReviewStore import ReviewStore
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj, repo = (base / 'proj', base / 'repo')
			_seed_three_module_repo(repo)
			files = ['scripts/a.py', 'scripts/b.py', 'scripts/c.py']
			p1 = ReviewStore.prepare_package(proj, _CONV_A, kind='code_diff', spec_text=_spec('r1', tuple(files)), repo=repo, files=files, issue_url=_CHILD)
			f1 = [{'id': 'F-1', 'violation_class': 'suboptimal_paradigm', 'severity': 'significant', 'status': 'open', 'target': 'scripts/a.py', 'symbol': 'A', 'rule_id': 'arch-1:suboptimal_paradigm', 'description': 'Fix A paradigm.'}]
			self.assertFalse(DeltaPinnedAudit.evaluate_delta_verify({'result': 'needs_changes', 'pattern_checks': [{'outcome': 'grounded', 'participants_verified': True, 'overengineering_risk': 'low'}], 'findings': f1}, 'sha-r1')['eligible'])
			r1 = _record(proj, p1, 1, outcome='suboptimal_paradigm', findings=f1)
			self.assertEqual(ConvergenceLedger.CONVERGING, r1['convergence']['state'])
			self.assertIn('scripts/c.py', r1['convergence']['clean_module_hashes'])
			(repo / 'scripts/a.py').write_text('from scripts.b import B\nclass A:\n\tx = 1\n', encoding='utf-8')
			p2 = ReviewStore.prepare_package(proj, _CONV_A, kind='code_diff', spec_text=_spec('r2 fixed A', tuple(files)), repo=repo, files=files, issue_url=_CHILD)
			pkg2 = json.loads((proj / p2['package']).read_text(encoding='utf-8'))
			self.assertEqual('DELTA_CHECKLIST', pkg2['delta_verify_context']['audit_mode'])
			f2 = [{'id': 'F-2', 'violation_class': 'suboptimal_paradigm', 'severity': 'significant', 'status': 'open', 'target': 'scripts/c.py', 'symbol': 'C', 'rule_id': 'arch-1:suboptimal_paradigm', 'description': 'Unrelated late paradigm gripe on clean C.'}]
			r2 = _record(proj, p2, 2, outcome='grounded', risk='low', findings=f2, invariant_checks=[{'invariant': 'runtime_budget', 'status': 'satisfied', 'evidence': 'Checked.'}])
			self.assertEqual('approved', r2['result'])
			self.assertEqual('needs_changes', r2['raw_result'])
			self.assertEqual('delta_scoped_convergence', r2['approval_provenance'])
			self.assertEqual(1, len(r2['advisory_backlog']))
			self.assertEqual([], r2['open_findings'])
	# @used-by :mod:`unittest`
	def test_02b_round2_delta_checklist_fails_closed_on_neighbors_ungrounded_and_unclean(self) -> None:
		from Df.Harness.Arch.DeltaPinnedAudit import DeltaPinnedAudit
		from Df.Harness.Arch.ReviewStore import ReviewStore
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			files = ['scripts/a.py', 'scripts/b.py', 'scripts/c.py']
			f1 = [{'id': 'F-1', 'violation_class': 'pattern_washing', 'severity': 'significant', 'status': 'open', 'target': 'scripts/a.py', 'symbol': 'A', 'rule_id': 'arch-1:pattern_washing', 'description': 'R1 A.'}]
			for case_name, target_mod, risk, inv_st in (('neighbor', 'scripts/b.py', 'low', 'satisfied'), ('high_risk', 'scripts/c.py', 'high', 'satisfied'), ('violated_inv', 'scripts/c.py', 'low', 'violated')):
				proj, repo = (base / f'p_{case_name}', base / f'r_{case_name}')
				_seed_three_module_repo(repo)
				p1 = ReviewStore.prepare_package(proj, _CONV_A, kind='code_diff', spec_text=_spec('r1', tuple(files)), repo=repo, files=files, issue_url=_CHILD)
				_record(proj, p1, 1, outcome='pattern_washing', findings=f1)
				(repo / 'scripts/a.py').write_text('from scripts.b import B\nclass A:\n\tx = 2\n', encoding='utf-8')
				p2 = ReviewStore.prepare_package(proj, _CONV_A, kind='code_diff', spec_text=_spec('r2', tuple(files)), repo=repo, files=files, issue_url=_CHILD)
				f2 = [{'id': 'F-2', 'violation_class': 'pattern_washing', 'severity': 'significant', 'status': 'open', 'target': target_mod, 'symbol': 'X', 'rule_id': 'arch-1:pattern_washing', 'description': f'R2 {case_name}.'}]
				r2 = _record(proj, p2, 2, outcome='grounded', risk=risk, findings=f2, invariant_checks=[{'invariant': 'liveness_no_self_lock', 'status': inv_st, 'evidence': 'Checked.'}])
				self.assertEqual('needs_changes', r2['result'], case_name)
				self.assertEqual('direct_verdict', r2['approval_provenance'], case_name)
				self.assertEqual([], r2['advisory_backlog'], case_name)
			pw_c = [{'id': 'F-PW', 'violation_class': 'pattern_washing', 'severity': 'significant', 'status': 'open', 'target': 'scripts/c.py', 'description': 'Late PW on C.'}]
			oth_c = [{'id': 'F-OTH', 'violation_class': 'other', 'severity': 'significant', 'status': 'open', 'target': 'scripts/c.py', 'description': 'Late other on C.'}]
			kept_empty, adv_empty = DeltaPinnedAudit.partition_round2_scope(pw_c, changed_targets={'scripts/a.py'}, target_neighbors={'scripts/a.py': ['scripts/b.py'], 'scripts/c.py': []}, round1_sigs=set(), all_targets=set(files), clean_module_hashes={}, current_module_hashes={'scripts/c.py': 'h1'})
			self.assertEqual((1, 0), (len(kept_empty), len(adv_empty)))
			kept_oth_empty, adv_oth_empty = DeltaPinnedAudit.partition_round2_scope(oth_c, changed_targets={'scripts/a.py'}, target_neighbors={'scripts/a.py': ['scripts/b.py'], 'scripts/c.py': []}, round1_sigs=set(), all_targets=set(files), clean_module_hashes={}, current_module_hashes={'scripts/c.py': 'h1'})
			self.assertEqual((1, 0), (len(kept_oth_empty), len(adv_oth_empty)))
			kept_missing, adv_missing = DeltaPinnedAudit.partition_round2_scope(pw_c, changed_targets={'scripts/a.py'}, target_neighbors={'scripts/a.py': ['scripts/b.py'], 'scripts/c.py': []}, round1_sigs=set(), all_targets=set(files), clean_module_hashes={'scripts/c.py': 'h1'}, current_module_hashes={})
			self.assertEqual((1, 0), (len(kept_missing), len(adv_missing)))
			kept_dirty, adv_dirty = DeltaPinnedAudit.partition_round2_scope(pw_c, changed_targets={'scripts/a.py'}, target_neighbors={'scripts/a.py': ['scripts/b.py'], 'scripts/c.py': []}, round1_sigs=set(), all_targets=set(files), clean_module_hashes={'scripts/c.py': 'h1'}, current_module_hashes={'scripts/c.py': 'h2'})
			self.assertEqual((1, 0), (len(kept_dirty), len(adv_dirty)))
			kept_clean, adv_clean = DeltaPinnedAudit.partition_round2_scope(pw_c, changed_targets={'scripts/a.py'}, target_neighbors={'scripts/a.py': ['scripts/b.py'], 'scripts/c.py': []}, round1_sigs=set(), all_targets=set(files), clean_module_hashes={'scripts/c.py': 'h1'}, current_module_hashes={'scripts/c.py': 'h1'})
			self.assertEqual((0, 1), (len(kept_clean), len(adv_clean)))
	# @used-by :mod:`unittest`
	def test_02c_round2_ungrounded_mixed_verdict_preserves_orig_findings_without_stripping_advisory(self) -> None:
		from Df.Harness.Arch.ReviewStore import ReviewStore
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj, repo = (base / 'proj', base / 'repo')
			_seed_three_module_repo(repo)
			files = ['scripts/a.py', 'scripts/b.py', 'scripts/c.py']
			p1 = ReviewStore.prepare_package(proj, _CONV_A, kind='code_diff', spec_text=_spec('r1', tuple(files)), repo=repo, files=files, issue_url=_CHILD)
			_record(proj, p1, 1, outcome='pattern_washing', findings=[{'id': 'F-1', 'violation_class': 'pattern_washing', 'severity': 'significant', 'status': 'open', 'target': 'scripts/a.py', 'symbol': 'A', 'rule_id': 'arch-1:pattern_washing', 'description': 'R1 A.'}])
			(repo / 'scripts/a.py').write_text('from scripts.b import B\nclass A:\n\tx = 3\n', encoding='utf-8')
			p2 = ReviewStore.prepare_package(proj, _CONV_A, kind='code_diff', spec_text=_spec('r2 mixed', tuple(files)), repo=repo, files=files, issue_url=_CHILD)
			f_mix = [{'id': 'F-IN', 'violation_class': 'other', 'severity': 'significant', 'status': 'open', 'target': 'scripts/a.py', 'symbol': 'A', 'rule_id': 'other', 'description': 'In-scope A.'}, {'id': 'F-OUT', 'violation_class': 'suboptimal_paradigm', 'severity': 'significant', 'status': 'open', 'target': 'scripts/c.py', 'symbol': 'C', 'rule_id': 'arch-1:suboptimal_paradigm', 'description': 'Out-of-scope C.'}]
			r2 = _record(proj, p2, 2, outcome='suboptimal_paradigm', risk='high', findings=f_mix, invariant_checks=[{'invariant': 'liveness_no_self_lock', 'status': 'violated', 'evidence': 'Bad.'}])
			self.assertEqual('needs_changes', r2['result'])
			self.assertEqual([], r2['advisory_backlog'])
			self.assertEqual({'F-IN', 'F-OUT'}, {f['id'] for f in r2['open_findings']})
	# @used-by :mod:`unittest`
	def test_03_adr_precedent_consent_accepts_multi_sentence_with_incidental_question_and_rejects_pure_questions(self) -> None:
		from Df.Harness.Arch.AdrPrecedentStore import AdrPrecedentStore
		for text in (
			'Yes, approve the ADR precedent for Strategy. Can you also update the tests?',
			'\u041e\u0434\u043e\u0431\u0440\u044f\u044e ADR-\u043f\u0440\u0435\u0446\u0435\u0434\u0435\u043d\u0442 \u0434\u043b\u044f Strategy. \u0421\u043a\u043e\u043b\u044c\u043a\u043e \u0432\u0440\u0435\u043c\u0435\u043d\u0438 \u0437\u0430\u0439\u043c\u0443\u0442 \u0442\u0435\u0441\u0442\u044b?',
			'Approve ADR precedent for src/AdrPrecedentStore.py. What is the next step?',
		):
			self.assertIsNotNone(AdrPrecedentStore.verify_user_adr_consent({'requests': [{'id': 'r1', 'native_step': 1, 'text': text}], 'clarifications': []}), text)
		ok_clar = {'requests': [], 'clarifications': [{'answer_step': 2, 'questions': ['Approve ADR precedent for Strategy?'], 'answers': [{'id': 'A1', 'text': 'Yes, confirmed! Will this unblock the commit?'}]}]}
		self.assertIsNotNone(AdrPrecedentStore.verify_user_adr_consent(ok_clar))
		for bad_text in (
			'Should we approve the ADR precedent for Strategy?',
			'\u041e\u0434\u043e\u0431\u0440\u0438\u0442\u044c ADR-\u043f\u0440\u0435\u0446\u0435\u0434\u0435\u043d\u0442 \u0434\u043b\u044f Strategy?',
			'Should we approve the ADR precedent for src/AdrPrecedentStore.py?',
			'Should we approve the ADR precedent, e.g. Strategy?',
			'\u041e\u0434\u043e\u0431\u0440\u0438\u0442\u044c ADR-\u043f\u0440\u0435\u0446\u0435\u0434\u0435\u043d\u0442, \u0442.\u0435. Strategy?',
			'Should we approve the ADR precedent\nfor Strategy?',
			'Okay, got it. I saw the ADR precedent note. Should we approve it?',
			'Okay. Should we approve the ADR precedent?',
			'Approve ADR precedent. No, cancel that?',
		):
			self.assertIsNone(AdrPrecedentStore.verify_user_adr_consent({'requests': [{'id': 'r1', 'native_step': 1, 'text': bad_text}], 'clarifications': []}), bad_text)
		bad_clar = {'requests': [], 'clarifications': [{'answer_step': 2, 'questions': ['Approve ADR precedent for Strategy?'], 'answers': [{'id': 'A1', 'text': 'Should I approve it?'}]}]}
		self.assertIsNone(AdrPrecedentStore.verify_user_adr_consent(bad_clar))
if '__main__' == __name__:
	unittest.main()
