# 2026-12-01 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-01 "Clear superseded null-issue response findings in ReviewStore.__update_approved_state": https://github.com/dmitry-ai/harness/issues/491
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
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
CONV_A = 'aaaaaaaa-1111-4111-8111-111111111111'
CONV_B = 'bbbbbbbb-2222-4222-8222-222222222222'
ISSUE = 'https://github.com/dmitry-ai/harness/issues/414'
SIG = '## Target Architecture\n\nImplement `src/engine.py` with `class StrategyEngine` in `PreToolUse` registry.  \n- **Pattern:** Strategy  \n- **Category:** Behavioral  \n- **Intent:** Swap rules.  \n- **Participants:** `StrategyEngine`  \n- **Collaboration:** Engine delegates.  \n- **Consequences:** Open for extension.  \n'
SPEC = '- **Pattern:** Strategy\n- **Category:** Behavioral\n- **Intent:** Swap engine rules.\n- **Participants:** `StrategyEngine`\n- **Collaboration:** Engine delegates to strategy.\n- **Consequences:** Open for extension.\n'
_REVIEWER = 'cccccccc-3333-4333-8333-333333333333'
# @used-by :func:`open_ids()`
# @used-by :func:`strip_finding_owners()`
# @used-by :meth:`FindingSupersessionTests.test_approved_code_diff_does_not_clear_foreign_response_finding_targeting_module()`
# @used-by :meth:`FindingSupersessionTests.test_legacy_findings_without_parent_id_are_superseded_via_reviews()`
# @used-by :meth:`FindingSupersessionTests.test_rejected_verdict_persists_owner_on_findings_and_package()`
# @used-by :meth:`test_arch_finding_scope.FindingScopeTests.test_blocking_findings_and_codex_session_scope()`
# @used-by :meth:`test_arch_finding_scope.FindingScopeTests.test_blocking_findings_resolves_legacy_review_owners_from_raw_index()`
# @used-by :meth:`test_arch_finding_scope.FindingScopeTests.test_legacy_findings_without_parent_id_resolve_owner_via_reviews()`
# @used-by :meth:`test_arch_finding_scope.FindingScopeTests.test_pre_tool_use_scopes_findings_by_conversation_and_target()`
# @used-by :meth:`test_response_unit_digest_specification.ResponseUnitDigestSpecificationTests.test_non_architectural_prose_edits_and_preamble_reuse_approved_receipt()`
def index_data(root: Path) -> dict:
	return json.loads((root / '\ua616/data/arch-reviews/index.json').read_text(encoding='utf-8'))
# @used-by :meth:`FindingSupersessionTests.test_approved_code_diff_clears_covered_module_findings_only_in_same_repo_scope()`
# @used-by :meth:`FindingSupersessionTests.test_approved_code_diff_clears_explicitly_resolved_findings_without_files_preserving_unrelated()`
# @used-by :meth:`FindingSupersessionTests.test_approved_code_diff_clears_test_file_finding_while_preserving_unreviewed_prod_module()`
# @used-by :meth:`FindingSupersessionTests.test_approved_code_diff_does_not_clear_foreign_response_finding_targeting_module()`
# @used-by :meth:`FindingSupersessionTests.test_approved_code_diff_preserves_issue_response_and_other_issue_design()`
# @used-by :meth:`FindingSupersessionTests.test_approved_revision_supersedes_only_own_findings_of_same_kind()`
# @used-by :meth:`FindingSupersessionTests.test_code_diff_ambiguous_basename_zero_files_and_suffixes()`
# @used-by :meth:`FindingSupersessionTests.test_code_diff_case_insensitive_module_matching_and_basename_coverage()`
# @used-by :meth:`FindingSupersessionTests.test_code_diff_dotfile_entrypoints_and_dockerfile_match_code_classifier()`
# @used-by :meth:`FindingSupersessionTests.test_code_diff_full_lifecycle_through_pretool_commit_and_stop_gate()`
# @used-by :meth:`FindingSupersessionTests.test_code_diff_null_issue_and_slash_target_supersession()`
# @used-by :meth:`FindingSupersessionTests.test_code_diff_partial_subset_and_same_issue_worktree_isolation()`
# @used-by :meth:`FindingSupersessionTests.test_code_diff_rejection_preserves_other_issue_worktree_and_foreign_findings()`
# @used-by :meth:`FindingSupersessionTests.test_legacy_findings_without_parent_id_are_superseded_via_reviews()`
# @used-by :meth:`FindingSupersessionTests.test_review_store_collect_modules_preserves_dotfile_and_forwards_rejection_covered_rels()`
# @used-by :meth:`FindingSupersessionTests.test_same_conversation_distinct_issue_designs_do_not_clear_each_other()`
# @used-by :meth:`FindingSupersessionTests.test_same_issue_preserves_cross_kind_and_unreviewed_module_findings()`
def open_ids(root: Path) -> set[str]:
	return {f['id'] for f in index_data(root)['open_findings']}
# @used-by :meth:`FindingSupersessionTests.test_approved_code_diff_clears_covered_module_findings_only_in_same_repo_scope()`
# @used-by :meth:`FindingSupersessionTests.test_approved_code_diff_clears_explicitly_resolved_findings_without_files_preserving_unrelated()`
# @used-by :meth:`FindingSupersessionTests.test_approved_code_diff_clears_test_file_finding_while_preserving_unreviewed_prod_module()`
# @used-by :meth:`FindingSupersessionTests.test_approved_code_diff_does_not_clear_foreign_response_finding_targeting_module()`
# @used-by :meth:`FindingSupersessionTests.test_approved_code_diff_preserves_issue_response_and_other_issue_design()`
# @used-by :meth:`FindingSupersessionTests.test_approved_revision_supersedes_only_own_findings_of_same_kind()`
# @used-by :meth:`FindingSupersessionTests.test_code_diff_ambiguous_basename_zero_files_and_suffixes()`
# @used-by :meth:`FindingSupersessionTests.test_code_diff_case_insensitive_module_matching_and_basename_coverage()`
# @used-by :meth:`FindingSupersessionTests.test_code_diff_dotfile_entrypoints_and_dockerfile_match_code_classifier()`
# @used-by :meth:`FindingSupersessionTests.test_code_diff_full_lifecycle_through_pretool_commit_and_stop_gate()`
# @used-by :meth:`FindingSupersessionTests.test_code_diff_null_issue_and_slash_target_supersession()`
# @used-by :meth:`FindingSupersessionTests.test_code_diff_partial_subset_and_same_issue_worktree_isolation()`
# @used-by :meth:`FindingSupersessionTests.test_code_diff_rejection_preserves_other_issue_worktree_and_foreign_findings()`
# @used-by :meth:`FindingSupersessionTests.test_legacy_findings_without_parent_id_are_superseded_via_reviews()`
# @used-by :meth:`FindingSupersessionTests.test_rejected_verdict_persists_owner_on_findings_and_package()`
# @used-by :meth:`FindingSupersessionTests.test_review_store_collect_modules_preserves_dotfile_and_forwards_rejection_covered_rels()`
# @used-by :meth:`FindingSupersessionTests.test_same_conversation_distinct_issue_designs_do_not_clear_each_other()`
# @used-by :meth:`FindingSupersessionTests.test_same_issue_preserves_cross_kind_and_unreviewed_module_findings()`
# @used-by :meth:`test_arch_finding_scope.FindingScopeTests.test_arch_check_parent_filters_foreign_findings()`
# @used-by :meth:`test_arch_finding_scope.FindingScopeTests.test_blocking_findings_and_codex_session_scope()`
# @used-by :meth:`test_arch_finding_scope.FindingScopeTests.test_blocking_findings_resolves_legacy_review_owners_from_raw_index()`
# @used-by :meth:`test_arch_finding_scope.FindingScopeTests.test_code_diff_owner_write_remediation_and_disjoint_worktree_commits()`
# @used-by :meth:`test_arch_finding_scope.FindingScopeTests.test_legacy_findings_without_parent_id_resolve_owner_via_reviews()`
# @used-by :meth:`test_arch_finding_scope.FindingScopeTests.test_pre_tool_use_scopes_findings_by_conversation_and_target()`
# @used-by :meth:`test_arch_finding_scope.FindingScopeTests.test_response_gates_isolate_foreign_conversation_findings()`
# @used-by :meth:`test_arch_finding_scope.FindingScopeTests.test_verify_staged_excludes_comment_only_diffs_from_foreign_design_findings()`
# @used-by :meth:`test_arch_finding_scope.FindingScopeTests.test_verify_staged_scopes_findings_by_conversation_and_staged_target()`
# @used-by :meth:`test_response_unit_digest_specification.ResponseUnitDigestSpecificationTests.test_arch_titled_doc5_containers_and_approved_ancestor_intro_stay_cached()`
# @used-by :meth:`test_response_unit_digest_specification.ResponseUnitDigestSpecificationTests.test_atomic_m_arch_units_and_ungrounded_ancestor_slices_fail_closed()`
# @used-by :meth:`test_response_unit_digest_specification.ResponseUnitDigestSpecificationTests.test_legacy_flat_doc5_and_non_chimera_lazy_package_extraction()`
# @used-by :meth:`test_response_unit_digest_specification.ResponseUnitDigestSpecificationTests.test_mutations_to_leaf_unit_problem_context_or_ancestor_slices_fail_closed()`
# @used-by :meth:`test_response_unit_digest_specification.ResponseUnitDigestSpecificationTests.test_non_architectural_prose_edits_and_preamble_reuse_approved_receipt()`
# @used-by :meth:`test_response_unit_digest_specification.ResponseUnitDigestSpecificationTests.test_preamble_candidate_metadata_header_and_missing_legacy_package()`
def record(root: Path, parent: str, fid: str | None=None, *, kind: str='response', text: str=SIG, issue: str | None=None, target: str='Participants', repo: Path | None=None, files: list[str] | None=None, findings: list[dict] | None=None) -> dict:
	from Df.Harness.Arch.ReviewStore import ReviewStore
	prep = ReviewStore.prepare_package(root, parent, kind=kind, response_text=text if 'response' == kind else None, spec_text=None if 'response' == kind else text, repo=repo, files=files, issue_url=issue)
	ok = None is fid and (not findings)
	verdict_findings = findings if None is not findings else ([] if ok else [{'id': fid, 'violation_class': 'pattern_washing', 'severity': 'significant', 'target': target, 'description': f'{fid} is open.', 'status': 'open'}])
	check = {'pattern': 'Strategy', 'category': 'Behavioral', 'participants_verified': ok, 'overengineering_risk': 'low', 'outcome': 'grounded' if ok else 'pattern_washing', 'evidence': 'Checked participants.'}
	verdict = {'schema_version': 1, 'review_mode': 'falsifier', 'package': prep['package'], 'package_sha256': prep['package_sha256'], 'result': 'approved' if ok else 'needs_changes', 'summary': 'Falsifier verdict.', 'pattern_checks': [check], 'findings': verdict_findings}
	raw = json.dumps(verdict).encode('utf-8')
	ReviewStore(root, auth_fn=lambda *a, **kw: {'final_response_sha256': hashlib.sha256(raw).hexdigest(), 'proof': 'ok'}).record_review(raw, parent_id=parent, reviewer_id=_REVIEWER)
	return prep
# 2026-12-02 "Fix FindingScopeSpecification code_diff scoping and supersession": https://github.com/dmitry-ai/harness/issues/529
# @used-by :meth:`FindingSupersessionTests.test_code_diff_ambiguous_basename_zero_files_and_suffixes()`
# @used-by :meth:`FindingSupersessionTests.test_code_diff_case_insensitive_module_matching_and_basename_coverage()`
# @used-by :meth:`FindingSupersessionTests.test_code_diff_dotfile_entrypoints_and_dockerfile_match_code_classifier()`
# @used-by :meth:`FindingSupersessionTests.test_code_diff_full_lifecycle_through_pretool_commit_and_stop_gate()`
# @used-by :meth:`FindingSupersessionTests.test_code_diff_null_issue_and_slash_target_supersession()`
# @used-by :meth:`FindingSupersessionTests.test_code_diff_partial_subset_and_same_issue_worktree_isolation()`
# @used-by :meth:`FindingSupersessionTests.test_code_diff_rejection_preserves_other_issue_worktree_and_foreign_findings()`
# @used-by :meth:`FindingSupersessionTests.test_review_store_collect_modules_preserves_dotfile_and_forwards_rejection_covered_rels()`
def seed_worktree_pair(base: Path) -> tuple[Path, Path, Path]:
	proj = base / 'proj'
	repo = proj / 'code'
	(repo / 'src').mkdir(parents=True)
	(repo / 'rules').mkdir(parents=True)
	(repo / 'rules/12-architecture.md').write_text('# Architecture\n', encoding='utf-8', newline='\n')
	(repo / 'src/engine.py').write_text('class StrategyEngine:\n\tdef run(self):\n\t\treturn 1\n', encoding='utf-8', newline='\n')
	(repo / 'src/helper.py').write_text('class HelperEngine:\n\tdef assist(self):\n\t\treturn 1\n', encoding='utf-8', newline='\n')
	(repo / 'src/other.py').write_text('class OtherEngine:\n\tdef run(self):\n\t\treturn 1\n', encoding='utf-8', newline='\n')
	for args in (('init', '-b', 'main'), ('config', 'user.email', 't@example.com'), ('config', 'user.name', 'Test'), ('add', '.'), ('commit', '--no-verify', '-m', 'init')):
		subprocess.run(['git', '--no-optional-locks', '-C', str(repo), *args], stdin=subprocess.DEVNULL, capture_output=True, timeout=30, check=True)
	wt_a = (proj / '\ua616/data/worktrees/wt-a').resolve()
	wt_b = (proj / '\ua616/data/worktrees/wt-b').resolve()
	wt_a.parent.mkdir(parents=True, exist_ok=True)
	for wt_p, br in ((wt_a, 'task/a'), (wt_b, 'task/b')):
		subprocess.run(['git', '--no-optional-locks', '-C', str(repo), 'worktree', 'add', '-b', br, str(wt_p), 'main'], stdin=subprocess.DEVNULL, capture_output=True, timeout=30, check=True)
	return (proj.resolve(), wt_a, wt_b)
# @used-by :meth:`FindingSupersessionTests.test_legacy_findings_without_parent_id_are_superseded_via_reviews()`
# @used-by :meth:`test_arch_finding_scope.FindingScopeTests.test_blocking_findings_resolves_legacy_review_owners_from_raw_index()`
# @used-by :meth:`test_arch_finding_scope.FindingScopeTests.test_legacy_findings_without_parent_id_resolve_owner_via_reviews()`
def strip_finding_owners(root: Path) -> None:
	data = index_data(root)
	data['open_findings'] = [{k: v for k, v in f.items() if 'parent_id' != k} for f in data['open_findings']]
	(root / '\ua616/data/arch-reviews/index.json').write_text(json.dumps(data), encoding='utf-8')
# 2026-12-07 "Remove ARCH-THRASH-GATE and ThrashCircuitState circuit breaker": https://github.com/dmitry-ai/harness/issues/569
class FindingSupersessionTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_approved_code_diff_clears_covered_module_findings_only_in_same_repo_scope(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			proj = Path(td).resolve()
			(proj / 'src').mkdir()
			(proj / 'src/engine.py').write_text('class StrategyEngine:\n\tpass\n', encoding='utf-8')
			record(proj, CONV_B, 'M-1', kind='code_diff', text=SPEC, target='src/engine.py', repo=proj, files=['src/engine.py'])
			record(proj, CONV_B, 'M-2', kind='code_diff', text=SPEC + 'Issue-bound.\n', issue=ISSUE, target='src/engine.py', repo=proj, files=['src/engine.py'])
			(proj / 'src/engine.py').write_text('class StrategyEngine:\n\tdef run(self):\n\t\treturn 1\n', encoding='utf-8')
			record(proj, CONV_A, kind='code_diff', text=SPEC + 'Fixed.\n', repo=proj, files=['src/engine.py'])
			self.assertEqual({'M-2'}, open_ids(proj))
	# 2026-12-01 "Implement FindingScopeSpec and conversation-scoped open_findings enforcement": https://github.com/dmitry-ai/harness/issues/459
	# @used-by :mod:`unittest`
	def test_approved_code_diff_does_not_clear_foreign_response_finding_targeting_module(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			proj = Path(td).resolve()
			(proj / 'src').mkdir()
			(proj / 'src/engine.py').write_text('class StrategyEngine:\n\tdef run(self):\n\t\treturn 1\n', encoding='utf-8')
			record(proj, CONV_B, 'R-MOD', kind='response', text=SIG, target='src/engine.py', repo=proj)
			record(proj, CONV_A, kind='code_diff', text=SPEC, repo=proj, files=['src/engine.py'])
			idx = index_data(proj)
			self.assertEqual({'R-MOD'}, open_ids(proj))
			self.assertEqual(_REVIEWER, idx['open_findings'][0].get('reviewer_id'))
			self.assertTrue(all((CONV_A == v.get('parent_id') for v in idx['approved_subjects'].values())))
			self.assertTrue(all((CONV_A == v.get('parent_id') for v in idx['approved_modules'].values())))
	# 2026-12-01 "Implement FindingScopeSpec and conversation-scoped open_findings enforcement": https://github.com/dmitry-ai/harness/issues/459
	# @used-by :mod:`unittest`
	def test_approved_code_diff_preserves_issue_response_and_other_issue_design(self) -> None:
		issue_459 = 'https://github.com/dmitry-ai/harness/issues/459'
		with tempfile.TemporaryDirectory() as td:
			proj = Path(td).resolve()
			(proj / 'src').mkdir()
			(proj / 'src/engine.py').write_text('class StrategyEngine:\n\tpass\n', encoding='utf-8')
			record(proj, CONV_A, 'R-ISS', kind='response', text=SIG, issue=issue_459, target='src/engine.py', repo=proj)
			record(proj, CONV_B, 'D-OTHER', kind='design', text=SPEC, issue=ISSUE, target='src/engine.py', repo=proj)
			record(proj, CONV_B, 'M-OTHER', kind='code_diff', text=SPEC, issue=ISSUE, target='src/engine.py', repo=proj, files=['src/engine.py'])
			(proj / 'src/engine.py').write_text('class StrategyEngine:\n\tdef run(self):\n\t\treturn 1\n', encoding='utf-8')
			record(proj, CONV_A, kind='code_diff', text=SPEC + '459.\n', issue=issue_459, repo=proj, files=['src/engine.py'])
			record(proj, CONV_A, kind='design', text=SPEC + '459 design.\n', issue=issue_459)
			self.assertEqual({'R-ISS', 'D-OTHER', 'M-OTHER'}, open_ids(proj))
			record(proj, CONV_A, kind='response', text=SIG + 'Fixed 459.  \n', issue=issue_459, repo=proj)
			self.assertEqual({'D-OTHER', 'M-OTHER'}, open_ids(proj))
	# @used-by :mod:`unittest`
	def test_approved_revision_supersedes_only_own_findings_of_same_kind(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			proj = Path(td).resolve()
			record(proj, CONV_A, 'R-1')
			record(proj, CONV_A, 'D-1', kind='design', text=SPEC)
			record(proj, CONV_A, 'I-1', kind='design', text=SPEC + 'Issue-bound.\n', issue=ISSUE)
			record(proj, CONV_B, 'B-1', text=SIG + 'Foreign.  \n')
			self.assertEqual({'R-1', 'D-1', 'I-1', 'B-1'}, open_ids(proj))
			record(proj, CONV_A, text=SIG + 'Revised.  \n')
			self.assertEqual({'D-1', 'I-1', 'B-1'}, open_ids(proj))
			record(proj, CONV_A, kind='design', text=SPEC + 'Revised.\n')
			self.assertEqual({'I-1', 'B-1'}, open_ids(proj))
			record(proj, CONV_A, 'R-2', text=SIG + 'Round 3.  \n')
			record(proj, CONV_A, 'R-3', text=SIG + 'Round 4.  \n')
			self.assertEqual({'R-3', 'I-1', 'B-1'}, open_ids(proj))
			record(proj, CONV_A, text=SIG + 'Round 5.  \n', issue=ISSUE)
			self.assertEqual({'I-1', 'B-1'}, open_ids(proj))
	# 2026-12-02 "Fix FindingScopeSpecification code_diff scoping and supersession": https://github.com/dmitry-ai/harness/issues/529
	# @used-by :mod:`unittest`
	def test_code_diff_ambiguous_basename_zero_files_and_suffixes(self) -> None:
		from Df.Harness.Arch.Enforcement import Enforcement
		from Df.Harness.Arch.FindingScopeSpecification import FindingScopeSpecification
		with tempfile.TemporaryDirectory() as td:
			proj, wt_a, _ = seed_worktree_pair(Path(td).resolve())
			for sub in ('src/a', 'src/b', 'hooks'):
				(wt_a / sub).mkdir(parents=True, exist_ok=True)
			(wt_a / 'src/deploy.ps1').write_text('Write-Host 1\n', encoding='utf-8', newline='\n')
			(wt_a / 'src/a/Enforcement.py').write_text('X = 1\n', encoding='utf-8', newline='\n')
			(wt_a / 'src/b/Enforcement.py').write_text('X = 2\n', encoding='utf-8', newline='\n')
			(wt_a / 'hooks/pre-commit').write_text('#!/bin/sh\nexit 0\n', encoding='utf-8', newline='\n')
			items = [
				{'id': 'SFX-PS1', 'violation_class': 'other', 'severity': 'significant', 'target': 'src/deploy.ps1 (patterns-catalog.json, .agents/rules.json)', 'description': 'PS1.', 'status': 'open'},
				{'id': 'SFX-HOOK', 'violation_class': 'other', 'severity': 'significant', 'target': 'hooks/pre-commit', 'description': 'Hook.', 'status': 'open'},
				{'id': 'SFX-AMB', 'violation_class': 'other', 'severity': 'significant', 'target': 'Enforcement.py', 'description': 'Ambiguous.', 'status': 'open'},
				{'id': 'SFX-PROSE', 'violation_class': 'other', 'severity': 'minor', 'target': 'Pattern/Participants', 'description': 'Prose.', 'status': 'open'},
			]
			record(proj, CONV_A, kind='code_diff', text=SPEC, issue=ISSUE, repo=wt_a, files=['src/deploy.ps1', 'src/a/Enforcement.py', 'hooks/pre-commit'], findings=items)
			record(proj, CONV_A, kind='code_diff', text=SPEC + 'Zero.\n', issue=ISSUE, repo=wt_a)
			self.assertEqual({'SFX-PS1', 'SFX-HOOK', 'SFX-AMB', 'SFX-PROSE'}, open_ids(proj))
			self.assertIn('SFX-PS1', Enforcement.evaluate_pre_tool_use('edit_file', {'Path': str(wt_a / 'src/deploy.ps1'), 'Target': '1', 'Replacement': '2'}, {'cwd': str(wt_a), 'conversationId': CONV_B}) or '')
			self.assertEqual('.agents/rules.json', getattr(FindingScopeSpecification, '_FindingScopeSpecification__norm_rel')('./.agents/rules.json'))
			record(proj, CONV_A, kind='code_diff', text=SPEC + 'Part.\n', issue=ISSUE, repo=wt_a, files=['src/deploy.ps1', 'src/a/Enforcement.py'])
			self.assertEqual({'SFX-HOOK', 'SFX-AMB'}, open_ids(proj))
			record(proj, CONV_A, kind='code_diff', text=SPEC + 'All.\n', issue=ISSUE, repo=wt_a, files=['src/a/Enforcement.py', 'src/b/Enforcement.py', 'hooks/pre-commit'])
			self.assertEqual(set(), open_ids(proj))
	# 2026-12-02 "Fix FindingScopeSpecification code_diff scoping and supersession": https://github.com/dmitry-ai/harness/issues/529
	# @used-by :mod:`unittest`
	def test_code_diff_case_insensitive_module_matching_and_basename_coverage(self) -> None:
		from Df.Harness.Arch.Enforcement import Enforcement
		from Df.Harness.Arch.FindingScopeSpecification import FindingScopeSpecification
		with tempfile.TemporaryDirectory() as td:
			proj, wt_a, _ = seed_worktree_pair(Path(td).resolve())
			(wt_a / 'src/Enforcement.py').write_text('VAL = 1\n', encoding='utf-8', newline='\n')
			items = [
				{'id': 'CASE-REL', 'violation_class': 'other', 'severity': 'significant', 'target': 'SRC/Engine.py (run)', 'description': 'Case rel.', 'status': 'open'},
				{'id': 'CASE-BASE', 'violation_class': 'other', 'severity': 'significant', 'target': 'enforcement.py', 'description': 'Case base.', 'status': 'open'},
			]
			record(proj, CONV_A, kind='code_diff', text=SPEC, issue=ISSUE, repo=wt_a, files=['src/engine.py', 'src/Enforcement.py'], findings=items)
			edit_e = {'Path': str(wt_a / 'src/engine.py'), 'Target': 'return 1', 'Replacement': 'return 2'}
			edit_f = {'Path': str(wt_a / 'src/Enforcement.py'), 'Target': 'VAL = 1', 'Replacement': 'VAL = 2'}
			self.assertIn('CASE-REL', Enforcement.evaluate_pre_tool_use('edit_file', edit_e, {'cwd': str(wt_a), 'conversationId': CONV_B}) or '')
			self.assertIn('CASE-BASE', Enforcement.evaluate_pre_tool_use('edit_file', edit_f, {'cwd': str(wt_a), 'conversationId': CONV_B}) or '')
			record(proj, CONV_A, kind='code_diff', text=SPEC + 'Other.\n', issue=ISSUE, repo=wt_a, files=['src/helper.py'])
			self.assertEqual({'CASE-REL', 'CASE-BASE'}, open_ids(proj))
			self.assertTrue(FindingScopeSpecification.is_superseded_by_approval({'subject_kind': 'code_diff', 'subject_sha256': 's1', 'issue_url': ISSUE, 'target': 'enforcement.py'}, {'subject_kind': 'code_diff', 'subject_sha256': 's2', 'issue_url': ISSUE}, CONV_A, ['src/Enforcement.py'], {}))
			self.assertTrue(FindingScopeSpecification.is_superseded_by_approval({'subject_kind': 'code_diff', 'subject_sha256': 's1', 'issue_url': ISSUE, 'target': 'SRC/Engine.py (run)'}, {'subject_kind': 'code_diff', 'subject_sha256': 's2', 'issue_url': ISSUE}, CONV_A, ['src/engine.py'], {}))
			record(proj, CONV_A, kind='code_diff', text=SPEC + 'Fixed.\n', issue=ISSUE, repo=wt_a, files=['src/engine.py', 'src/Enforcement.py'])
			self.assertEqual(set(), open_ids(proj))
	# 2026-12-02 "Fix FindingScopeSpecification code_diff scoping and supersession": https://github.com/dmitry-ai/harness/issues/529
	# @used-by :mod:`unittest`
	def test_code_diff_dotfile_entrypoints_and_dockerfile_match_code_classifier(self) -> None:
		from Df.Harness.Arch.Enforcement import Enforcement
		from Df.Harness.Arch.FindingScopeSpecification import FindingScopeSpecification
		with tempfile.TemporaryDirectory() as td:
			proj, wt_a, _ = seed_worktree_pair(Path(td).resolve())
			(wt_a / 'scripts/Df/Core/lib/array/select').mkdir(parents=True, exist_ok=True)
			(wt_a / 'docker').mkdir(parents=True, exist_ok=True)
			(wt_a / 'scripts/Df/Core/lib/array/select/.py').write_text('def dfa():\n\treturn 1\n', encoding='utf-8', newline='\n')
			(wt_a / 'docker/.dockerfile').write_text('FROM scratch\n', encoding='utf-8', newline='\n')
			items = [
				{'id': 'DOT-PY', 'violation_class': 'other', 'severity': 'significant', 'target': 'scripts/Df/Core/lib/array/select/.py (dfa)', 'description': 'Dot py.', 'status': 'open'},
				{'id': 'DOT-DF', 'violation_class': 'other', 'severity': 'significant', 'target': 'docker/.dockerfile', 'description': 'Dockerfile.', 'status': 'open'},
				{'id': 'DOT-PROSE', 'violation_class': 'other', 'severity': 'minor', 'target': 'use *.py, *.js, .ts, .ps1, .sh, .pyi or src/*.js glob', 'description': 'Glob prose.', 'status': 'open'},
			]
			record(proj, CONV_A, kind='code_diff', text=SPEC, issue=ISSUE, repo=wt_a, files=['scripts/Df/Core/lib/array/select/.py', 'docker/.dockerfile'], findings=items)
			self.assertIn('DOT-PY', Enforcement.evaluate_pre_tool_use('edit_file', {'Path': str(wt_a / 'scripts/Df/Core/lib/array/select/.py'), 'Target': '1', 'Replacement': '2'}, {'cwd': str(wt_a), 'conversationId': CONV_B}) or '')
			record(proj, CONV_A, kind='code_diff', text=SPEC + 'Other.\n', issue=ISSUE, repo=wt_a, files=['src/engine.py'])
			self.assertEqual({'DOT-PY', 'DOT-DF'}, open_ids(proj))
			self.assertTrue(FindingScopeSpecification.target_matches('.dockerfile', '.dockerfile'))
			self.assertFalse(FindingScopeSpecification.is_superseded_by_approval({'subject_kind': 'code_diff', 'subject_sha256': 's1', 'issue_url': ISSUE, 'target': '.dockerfile'}, {'subject_kind': 'code_diff', 'subject_sha256': 's2', 'issue_url': ISSUE}, CONV_A, ['src/engine.py'], {}))
			self.assertTrue(FindingScopeSpecification.is_superseded_by_approval({'subject_kind': 'code_diff', 'subject_sha256': 's1', 'issue_url': ISSUE, 'target': 'use *.js, .ts, .ps1, .sh, .pyi'}, {'subject_kind': 'code_diff', 'subject_sha256': 's2', 'issue_url': ISSUE}, CONV_A, ['src/engine.py'], {}))
			record(proj, CONV_A, kind='code_diff', text=SPEC + 'Fixed.\n', issue=ISSUE, repo=wt_a, files=['scripts/Df/Core/lib/array/select/.py', 'docker/.dockerfile'])
			self.assertEqual(set(), open_ids(proj))
	# 2026-12-02 "Fix FindingScopeSpecification code_diff scoping and supersession": https://github.com/dmitry-ai/harness/issues/529
	# @used-by :mod:`unittest`
	def test_code_diff_full_lifecycle_through_pretool_commit_and_stop_gate(self) -> None:
		from Df.Harness.Arch.Enforcement import Enforcement
		from Df.Harness.Arch.Evaluator import Evaluator
		from Df.Harness.Gate.StopChecksGate import StopChecksGate
		iss_527 = 'https://github.com/dmitry-ai/harness/issues/527'
		with tempfile.TemporaryDirectory() as td:
			proj, wt_a, _ = seed_worktree_pair(Path(td).resolve())
			r1_findings = [
				{'id': 'R1-E', 'violation_class': 'pattern_washing', 'severity': 'significant', 'target': 'src/engine.py (run, validate)', 'description': 'R1 engine.', 'status': 'open'},
				{'id': 'R1-H', 'violation_class': 'other', 'severity': 'significant', 'target': 'src/helper.py', 'description': 'R1 helper.', 'status': 'open'},
				{'id': 'R1-PKG', 'violation_class': 'participant_mismatch', 'severity': 'minor', 'target': '\ua616/data/arch-reviews/packages/code_diff-r1.json', 'description': 'R1 pkg.', 'status': 'open'},
			]
			record(proj, CONV_A, kind='code_diff', text=SPEC, issue=iss_527, repo=wt_a, files=['src/engine.py', 'src/helper.py'], findings=r1_findings)
			edit_1 = {'Path': str(wt_a / 'src/engine.py'), 'Target': 'return 1', 'Replacement': 'return 2'}
			edit_h = {'Path': str(wt_a / 'src/helper.py'), 'Target': 'return 1', 'Replacement': 'return 2'}
			self.assertIsNone(Enforcement.evaluate_pre_tool_use('edit_file', edit_1, {'cwd': str(wt_a), 'conversationId': CONV_A}))
			self.assertIsNone(Enforcement.evaluate_pre_tool_use('edit_file', edit_h, {'cwd': str(wt_a), 'conversationId': CONV_A}))
			self.assertIn('R1-E', Enforcement.evaluate_pre_tool_use('edit_file', edit_1, {'cwd': str(wt_a), 'conversationId': CONV_B}) or '')
			(wt_a / 'src/engine.py').write_text('class StrategyEngine:\n\tdef run(self):\n\t\treturn 2\n', encoding='utf-8', newline='\n')
			subprocess.run(['git', '--no-optional-locks', '-C', str(wt_a), 'add', 'src/engine.py', 'src/helper.py'], stdin=subprocess.DEVNULL, capture_output=True, timeout=30, check=True)
			self.assertTrue(any(('R1-E' in e for e in Enforcement().verify_staged(wt_a, ['src/engine.py', 'src/helper.py'], use_index=True, conversation_id=CONV_A))))
			r2_findings = [{'id': 'R2-E', 'violation_class': 'pattern_washing', 'severity': 'significant', 'target': 'src/engine.py (run) and src/helper.py (assist)', 'description': 'R2 combined.', 'status': 'open'}]
			record(proj, CONV_A, kind='code_diff', text=SPEC + 'R2.\n', issue=iss_527, repo=wt_a, files=['src/engine.py', 'src/helper.py'], findings=r2_findings)
			self.assertEqual({'R2-E'}, open_ids(proj))
			edit_2 = {'Path': str(wt_a / 'src/engine.py'), 'Target': 'return 2', 'Replacement': 'return 3'}
			self.assertIsNone(Enforcement.evaluate_pre_tool_use('edit_file', edit_2, {'cwd': str(wt_a), 'conversationId': CONV_A}))
			(wt_a / 'src/engine.py').write_text('class StrategyEngine:\n\tdef run(self):\n\t\treturn 3\n', encoding='utf-8', newline='\n')
			subprocess.run(['git', '--no-optional-locks', '-C', str(wt_a), 'add', 'src/engine.py', 'src/helper.py'], stdin=subprocess.DEVNULL, capture_output=True, timeout=30, check=True)
			record(proj, CONV_A, kind='code_diff', text=SPEC + 'R3.\n', issue=iss_527, repo=wt_a, files=['src/engine.py', 'src/helper.py'])
			self.assertEqual(set(), open_ids(proj))
			self.assertEqual([], Enforcement().verify_staged(wt_a, ['src/engine.py', 'src/helper.py'], use_index=True, conversation_id=CONV_A))
			self.assertTrue(Evaluator().evaluate_response(proj, {'conversation_id': CONV_A}, 'Plain update.  \n')['verified'])
			self.assertIsNone(StopChecksGate().run({'status': 'prepared', 'prepared': {}, 'readiness_check': {'verified': True}, 'arch_audit_check': {'verified': True}}))
	# 2026-12-02 "Fix FindingScopeSpecification code_diff scoping and supersession": https://github.com/dmitry-ai/harness/issues/529
	# @used-by :mod:`unittest`
	def test_code_diff_null_issue_and_slash_target_supersession(self) -> None:
		from Df.Harness.Arch.Enforcement import Enforcement
		with tempfile.TemporaryDirectory() as td:
			proj, wt_a, _ = seed_worktree_pair(Path(td).resolve())
			r1_items = [
				{'id': 'N-SLASH', 'violation_class': 'other', 'severity': 'significant', 'target': 'Pattern/Participants', 'description': 'Slash prose.', 'status': 'open'},
				{'id': 'N-ANNOT', 'violation_class': 'other', 'severity': 'significant', 'target': 'src/engine.py (run/validate)', 'description': 'Slash method.', 'status': 'open'},
				{'id': 'N-BARE', 'violation_class': 'other', 'severity': 'significant', 'target': 'helper.py', 'description': 'Bare name.', 'status': 'open'},
				{'id': 'N-PKG', 'violation_class': 'other', 'severity': 'minor', 'target': '\ua616/data/arch-reviews/packages/code_diff-null.json', 'description': 'Null pkg.', 'status': 'open'},
			]
			record(proj, CONV_A, kind='code_diff', text=SPEC, repo=wt_a, files=['src/engine.py', 'src/helper.py'], findings=r1_items)
			edit_e = {'Path': str(wt_a / 'src/engine.py'), 'Target': 'return 1', 'Replacement': 'return 2'}
			edit_h = {'Path': str(wt_a / 'src/helper.py'), 'Target': 'return 1', 'Replacement': 'return 2'}
			self.assertIn('N-ANNOT', Enforcement.evaluate_pre_tool_use('edit_file', edit_e, {'cwd': str(wt_a), 'conversationId': CONV_B}) or '')
			self.assertIn('N-BARE', Enforcement.evaluate_pre_tool_use('edit_file', edit_h, {'cwd': str(wt_a), 'conversationId': CONV_B}) or '')
			record(proj, CONV_A, 'N-NEW', kind='code_diff', text=SPEC + 'R2.\n', target='src/engine.py', repo=wt_a, files=['src/engine.py'])
			self.assertEqual({'N-NEW', 'N-BARE'}, open_ids(proj))
			(wt_a / 'src/engine.py').write_text('class StrategyEngine:\n\tdef run(self):\n\t\treturn 4\n', encoding='utf-8', newline='\n')
			record(proj, CONV_A, kind='code_diff', text=SPEC + 'R3.\n', repo=wt_a, files=['src/engine.py', 'src/helper.py'])
			self.assertEqual(set(), open_ids(proj))
	# 2026-12-02 "Fix FindingScopeSpecification code_diff scoping and supersession": https://github.com/dmitry-ai/harness/issues/529
	# @used-by :mod:`unittest`
	def test_code_diff_partial_subset_and_same_issue_worktree_isolation(self) -> None:
		from Df.Harness.Arch.Enforcement import Enforcement
		iss_527 = 'https://github.com/dmitry-ai/harness/issues/527'
		with tempfile.TemporaryDirectory() as td:
			proj, wt_a, wt_b = seed_worktree_pair(Path(td).resolve())
			r1_items = [
				{'id': 'P1-E', 'violation_class': 'other', 'severity': 'significant', 'target': 'src/engine.py (run)', 'description': 'Engine.', 'status': 'open'},
				{'id': 'P1-H', 'violation_class': 'other', 'severity': 'significant', 'target': 'src/helper.py (assist)', 'description': 'Helper.', 'status': 'open'},
				{'id': 'P1-BOTH', 'violation_class': 'participant_mismatch', 'severity': 'significant', 'target': 'src/engine.py (run) and src/helper.py (assist)', 'description': 'Both.', 'status': 'open'},
				{'id': 'P1-PKG', 'violation_class': 'other', 'severity': 'minor', 'target': '\ua616/data/arch-reviews/packages/code_diff-p1.json', 'description': 'Pkg.', 'status': 'open'},
			]
			record(proj, CONV_A, kind='code_diff', text=SPEC, issue=iss_527, repo=wt_a, files=['src/engine.py', 'src/helper.py'], findings=r1_items)
			wt_b_items = [
				{'id': 'WTB-MOD', 'violation_class': 'other', 'severity': 'significant', 'target': 'src/engine.py', 'description': 'WtB mod.', 'status': 'open'},
				{'id': 'WTB-PKG', 'violation_class': 'other', 'severity': 'minor', 'target': '\ua616/data/arch-reviews/packages/code_diff-wtb.json', 'description': 'WtB pkg.', 'status': 'open'},
			]
			record(proj, CONV_A, kind='code_diff', text=SPEC + 'WtB.\n', issue=iss_527, repo=wt_b, files=['src/engine.py'], findings=wt_b_items)
			record(proj, CONV_A, 'P2-E', kind='code_diff', text=SPEC + 'R2.\n', issue=iss_527, target='src/engine.py', repo=wt_a, files=['src/engine.py'])
			self.assertEqual({'P2-E', 'P1-H', 'P1-BOTH', 'WTB-MOD', 'WTB-PKG'}, open_ids(proj))
			record(proj, CONV_A, kind='code_diff', text=SPEC + 'R3.\n', issue=iss_527, repo=wt_a, files=['src/engine.py'])
			self.assertEqual({'P1-H', 'P1-BOTH', 'WTB-MOD', 'WTB-PKG'}, open_ids(proj))
			edit_a = {'Path': str(wt_a / 'src/engine.py'), 'Target': 'return 1', 'Replacement': 'return 2'}
			self.assertIn('P1-BOTH', Enforcement.evaluate_pre_tool_use('edit_file', edit_a, {'cwd': str(wt_a), 'conversationId': CONV_B}) or '')
			record(proj, CONV_A, kind='code_diff', text=SPEC + 'R4.\n', issue=iss_527, repo=wt_a, files=['src/engine.py', 'src/helper.py'])
			self.assertEqual({'WTB-MOD', 'WTB-PKG'}, open_ids(proj))
	# 2026-12-02 "Fix FindingScopeSpecification code_diff scoping and supersession": https://github.com/dmitry-ai/harness/issues/529
	# 2026-12-08 "Implement ReviewLedgerWriter and bounded Round 2 delta convergence": https://github.com/dmitry-ai/harness/issues/611
	# @used-by :mod:`unittest`
	def test_code_diff_rejection_preserves_other_issue_worktree_and_foreign_findings(self) -> None:
		iss_527 = 'https://github.com/dmitry-ai/harness/issues/527'
		iss_528 = 'https://github.com/dmitry-ai/harness/issues/528'
		with tempfile.TemporaryDirectory() as td:
			proj, wt_a, wt_b = seed_worktree_pair(Path(td).resolve())
			record(proj, CONV_A, 'R1-527', kind='code_diff', text=SPEC, issue=iss_527, target='src/engine.py', repo=wt_a, files=['src/engine.py'])
			record(proj, CONV_A, 'KEEP-ISS', kind='code_diff', text=SPEC, issue=ISSUE, target='src/other.py', repo=wt_a, files=['src/other.py'])
			record(proj, CONV_A, 'KEEP-WT', kind='code_diff', text=SPEC, issue=iss_527, target='src/other.py', repo=wt_b, files=['src/other.py'])
			record(proj, CONV_B, 'KEEP-FOR', kind='code_diff', text=SPEC, issue=iss_527, target='src/other.py', repo=wt_a, files=['src/other.py'])
			record(proj, CONV_A, 'KEEP-DES', kind='design', text=SPEC, issue=iss_527, target='spec_text')
			record(proj, CONV_A, 'R2-527', kind='code_diff', text=SPEC + 'R2.\n', issue=iss_527, target='src/engine.py', repo=wt_a, files=['src/engine.py'])
			self.assertEqual({'R2-527', 'KEEP-ISS', 'KEEP-WT', 'KEEP-FOR', 'KEEP-DES'}, open_ids(proj))
			record(proj, CONV_A, 'R1-528', kind='code_diff', text=SPEC, issue=iss_528, target='src/engine.py', repo=wt_a, files=['src/engine.py'])
			record(proj, CONV_B, 'KEEP-FOR2', kind='code_diff', text=SPEC, issue=iss_528, target='src/other.py', repo=wt_a, files=['src/other.py'])
			record(proj, CONV_A, kind='code_diff', text=SPEC + 'R3.\n', issue=iss_528, repo=wt_a, files=['src/engine.py'])
			self.assertEqual({'R2-527', 'KEEP-ISS', 'KEEP-WT', 'KEEP-FOR', 'KEEP-DES', 'KEEP-FOR2'}, open_ids(proj))
	# @used-by :mod:`unittest`
	def test_legacy_findings_without_parent_id_are_superseded_via_reviews(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			proj = Path(td).resolve()
			record(proj, CONV_A, 'L-1')
			record(proj, CONV_B, 'L-2', text=SIG + 'Foreign.  \n')
			strip_finding_owners(proj)
			record(proj, CONV_A, text=SIG + 'Revised.  \n')
			self.assertEqual({'L-2'}, open_ids(proj))
			self.assertEqual([CONV_B], [f.get('parent_id') for f in index_data(proj)['open_findings']])
	# @used-by :mod:`unittest`
	def test_rejected_verdict_persists_owner_on_findings_and_package(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			proj = Path(td).resolve()
			prep = record(proj, CONV_A, 'F-1')
			idx = index_data(proj)
			self.assertEqual([CONV_A], [f.get('parent_id') for f in idx['open_findings']])
			self.assertEqual(CONV_A, idx['packages'][prep['package_sha256']].get('parent_id'))
	# 2026-12-02 "Fix FindingScopeSpecification code_diff scoping and supersession": https://github.com/dmitry-ai/harness/issues/529
	# @used-by :mod:`unittest`
	def test_review_store_collect_modules_preserves_dotfile_and_forwards_rejection_covered_rels(self) -> None:
		from Df.Harness.Arch.FindingScopeSpecification import FindingScopeSpecification
		from Df.Harness.Arch.ReviewStore import ReviewStore
		with tempfile.TemporaryDirectory() as td:
			proj, wt_a, _ = seed_worktree_pair(Path(td).resolve())
			(wt_a / '.dockerfile').write_text('FROM scratch\n', encoding='utf-8', newline='\n')
			prep = ReviewStore.prepare_package(proj, CONV_A, kind='code_diff', spec_text=SPEC, repo=wt_a, files=['./.dockerfile', '.dockerfile'], issue_url=ISSUE)
			self.assertEqual(['.dockerfile'], list(prep['module_hashes']))
			r1 = [
				{'id': 'DF-1', 'violation_class': 'other', 'severity': 'significant', 'target': '.dockerfile', 'description': 'Root dockerfile.', 'status': 'open'},
				{'id': 'ENG-1', 'violation_class': 'other', 'severity': 'significant', 'target': 'src/engine.py', 'description': 'Engine.', 'status': 'open'},
			]
			record(proj, CONV_A, kind='code_diff', text=SPEC, issue=ISSUE, repo=wt_a, files=['.dockerfile', 'src/engine.py'], findings=r1)
			with patch.object(FindingScopeSpecification, 'is_superseded_by_rejection', wraps=FindingScopeSpecification.is_superseded_by_rejection) as spy:
				record(proj, CONV_A, 'DF-2', kind='code_diff', text=SPEC + 'R2.\n', issue=ISSUE, target='.dockerfile', repo=wt_a, files=['.dockerfile'])
			self.assertTrue(any((kw.get('covered_rels') == {'.dockerfile'} for _, kw in spy.call_args_list)))
			self.assertEqual({'DF-2', 'ENG-1'}, open_ids(proj))
			record(proj, CONV_A, kind='code_diff', text=SPEC + 'R3.\n', issue=ISSUE, repo=wt_a, files=['.dockerfile', 'src/engine.py'])
			self.assertEqual(set(), open_ids(proj))
	# 2026-12-01 "Implement FindingScopeSpec and conversation-scoped open_findings enforcement": https://github.com/dmitry-ai/harness/issues/459
	# @used-by :mod:`unittest`
	def test_same_conversation_distinct_issue_designs_do_not_clear_each_other(self) -> None:
		issue_415 = 'https://github.com/dmitry-ai/harness/issues/415'
		with tempfile.TemporaryDirectory() as td:
			proj = Path(td).resolve()
			record(proj, CONV_A, 'D-414', kind='design', text=SPEC, issue=ISSUE)
			record(proj, CONV_A, kind='design', text=SPEC + 'Issue 415.\n', issue=issue_415)
			self.assertEqual({'D-414'}, open_ids(proj))
			record(proj, CONV_A, kind='design', text=SPEC + 'Fixed 414.\n', issue=ISSUE)
			self.assertEqual(set(), open_ids(proj))
	# 2026-12-01 "Implement FindingScopeSpec and conversation-scoped open_findings enforcement": https://github.com/dmitry-ai/harness/issues/459
	# @used-by :mod:`unittest`
	def test_same_issue_preserves_cross_kind_and_unreviewed_module_findings(self) -> None:
		issue_459 = 'https://github.com/dmitry-ai/harness/issues/459'
		with tempfile.TemporaryDirectory() as td:
			proj = Path(td).resolve()
			(proj / 'src').mkdir()
			(proj / 'src/a.py').write_text('class ModA:\n\tpass\n', encoding='utf-8')
			(proj / 'src/b.py').write_text('class ModB:\n\tpass\n', encoding='utf-8')
			record(proj, CONV_B, 'D-459', kind='design', text=SPEC, issue=issue_459, target='spec_text')
			record(proj, CONV_B, 'M-A', kind='code_diff', text=SPEC, issue=issue_459, target='src/a.py', repo=proj, files=['src/a.py'])
			# 2026-12-02 "Implement ThrashCircuitState and ArchThrashGate anti-thrashing circuit breaker": https://github.com/dmitry-ai/harness/issues/520
			record(proj, 'dddddddd-4444-4444-8444-444444444444', 'M-B', kind='code_diff', text=SPEC, issue=issue_459, target='src/b.py', repo=proj, files=['src/b.py'])
			(proj / 'src/b.py').write_text('class ModB:\n\tdef ok(self):\n\t\treturn 1\n', encoding='utf-8')
			record(proj, CONV_A, kind='code_diff', text=SPEC + 'Review B.\n', issue=issue_459, repo=proj, files=['src/b.py'])
			self.assertEqual({'D-459', 'M-A'}, open_ids(proj))
			record(proj, CONV_A, kind='design', text=SPEC + 'Fixed design.\n', issue=issue_459)
			self.assertEqual({'M-A'}, open_ids(proj))
			(proj / 'src/a.py').write_text('class ModA:\n\tdef ok(self):\n\t\treturn 1\n', encoding='utf-8')
			record(proj, CONV_A, kind='code_diff', text=SPEC + 'Review A.\n', issue=issue_459, repo=proj, files=['src/a.py'])
			self.assertEqual(set(), open_ids(proj))
	# 2026-12-16 "FindingScopeSpecification.is_superseded_by_approval leaves code_diff test-file findings open": https://github.com/dmitry-ai/harness/issues/767
	# @used-by :mod:`unittest`
	def test_approved_code_diff_clears_test_file_finding_while_preserving_unreviewed_prod_module(self) -> None:
		issue_767 = 'https://github.com/dmitry-ai/harness/issues/767'
		with tempfile.TemporaryDirectory() as td:
			proj = Path(td).resolve()
			(proj / 'src').mkdir()
			(proj / 'tests').mkdir()
			(proj / 'src/a.py').write_text('class ModA:\n\tpass\n', encoding='utf-8')
			(proj / 'src/b.py').write_text('class ModB:\n\tpass\n', encoding='utf-8')
			(proj / 'tests/test_sample.py').write_text('import unittest\nclass SampleTests(unittest.TestCase):\n\tdef test_ok(self) -> None:\n\t\tself.assertTrue(True)\n', encoding='utf-8')
			record(proj, CONV_A, 'F-TEST', kind='code_diff', text=SPEC, issue=issue_767, target='tests/test_sample.py', repo=proj, files=['src/a.py'])
			record(proj, CONV_B, 'M-PROD', kind='code_diff', text=SPEC, issue=issue_767, target='src/b.py', repo=proj, files=['src/b.py'])
			self.assertEqual({'F-TEST', 'M-PROD'}, open_ids(proj))
			record(proj, CONV_A, kind='code_diff', text=SPEC + 'Zero files review.\n', issue=issue_767, repo=proj, files=[])
			self.assertEqual({'F-TEST', 'M-PROD'}, open_ids(proj))
			(proj / 'src/a.py').write_text('class ModA:\n\tdef ok(self) -> int:\n\t\treturn 1\n', encoding='utf-8')
			record(proj, CONV_A, kind='code_diff', text=SPEC + 'Fixed test isolation.\n', issue=issue_767, repo=proj, files=['src/a.py'])
			self.assertEqual({'M-PROD'}, open_ids(proj))
	# 2026-12-17 "Supersede resolved findings on approved verdicts and auto-collect code_diff files in arch-prepare": https://github.com/dmitry-ai/harness/issues/771
	# @used-by :mod:`unittest`
	def test_approved_code_diff_clears_explicitly_resolved_findings_without_files_preserving_unrelated(self) -> None:
		from Df.Harness.Arch.ReviewStore import ReviewStore
		issue_771 = 'https://github.com/dmitry-ai/harness/issues/771'
		with tempfile.TemporaryDirectory() as td:
			proj = Path(td).resolve()
			(proj / 'src').mkdir()
			(proj / 'src/a.py').write_text('class ModA:\n\tpass\n', encoding='utf-8')
			(proj / 'src/b.py').write_text('class ModB:\n\tpass\n', encoding='utf-8')
			(proj / 'src/c.py').write_text('class ModC:\n\tpass\n', encoding='utf-8')
			r1_items = [
				{'id': 'F-1', 'violation_class': 'pattern_washing', 'severity': 'significant', 'target': 'src/a.py', 'symbol': 'ModA', 'description': 'Fix A.', 'status': 'open'},
				{'id': 'F-2', 'violation_class': 'pattern_washing', 'severity': 'significant', 'target': 'src/b.py', 'symbol': 'ModB', 'description': 'Fix B.', 'status': 'open'},
				{'id': 'F-UNRESOLVED', 'violation_class': 'pattern_washing', 'severity': 'significant', 'target': 'src/c.py', 'symbol': 'ModC', 'description': 'Still open.', 'status': 'open'},
			]
			record(proj, CONV_A, kind='code_diff', text=SPEC, issue=issue_771, repo=proj, findings=r1_items)
			record(proj, CONV_B, 'F-FOREIGN', kind='code_diff', text=SPEC + 'Foreign.\n', issue=issue_771, target='src/a.py', repo=proj)
			self.assertEqual({'F-1', 'F-2', 'F-UNRESOLVED', 'F-FOREIGN'}, open_ids(proj))
			prep2 = ReviewStore.prepare_package(proj, CONV_A, kind='code_diff', spec_text=SPEC + 'Round 2.\n', repo=proj, files=None, issue_url=issue_771)
			r2_verdict = {
				'schema_version': 1,
				'review_mode': 'falsifier',
				'package': prep2['package'],
				'package_sha256': prep2['package_sha256'],
				'result': 'approved',
				'summary': 'Round 2 resolved F-1 and F-2.',
				'pattern_checks': [{'pattern': 'Strategy', 'category': 'Behavioral', 'participants_verified': True, 'overengineering_risk': 'low', 'outcome': 'grounded', 'evidence': 'Checked.'}],
				'findings': [
					{'id': 'F-1', 'violation_class': 'pattern_washing', 'severity': 'significant', 'target': 'src/a.py', 'symbol': 'ModA', 'description': 'Resolved A.', 'status': 'resolved'},
					{'id': 'F-2', 'violation_class': 'pattern_washing', 'severity': 'significant', 'target': 'src/b.py', 'symbol': 'ModB', 'description': 'Resolved B.', 'status': 'resolved'},
				],
			}
			raw2 = json.dumps(r2_verdict).encode('utf-8')
			ReviewStore(proj, auth_fn=lambda *a, **kw: {'final_response_sha256': hashlib.sha256(raw2).hexdigest(), 'proof': 'ok'}).record_review(raw2, parent_id=CONV_A, reviewer_id=_REVIEWER)
			self.assertEqual({'F-UNRESOLVED', 'F-FOREIGN'}, open_ids(proj))
if '__main__' == __name__:
	unittest.main()
