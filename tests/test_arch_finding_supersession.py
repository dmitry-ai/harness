# 2026-12-01 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-01 "Clear superseded null-issue response findings in ReviewStore.__update_approved_state": https://github.com/dmitry-ai/harness/issues/491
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
# @used-by :meth:`FindingSupersessionTests.test_approved_code_diff_does_not_clear_foreign_response_finding_targeting_module()`
# @used-by :meth:`FindingSupersessionTests.test_approved_code_diff_preserves_issue_response_and_other_issue_design()`
# @used-by :meth:`FindingSupersessionTests.test_approved_revision_supersedes_only_own_findings_of_same_kind()`
# @used-by :meth:`FindingSupersessionTests.test_legacy_findings_without_parent_id_are_superseded_via_reviews()`
# @used-by :meth:`FindingSupersessionTests.test_same_conversation_distinct_issue_designs_do_not_clear_each_other()`
# @used-by :meth:`FindingSupersessionTests.test_same_issue_preserves_cross_kind_and_unreviewed_module_findings()`
def open_ids(root: Path) -> set[str]:
	return {f['id'] for f in index_data(root)['open_findings']}
# @used-by :meth:`FindingSupersessionTests.test_approved_code_diff_clears_covered_module_findings_only_in_same_repo_scope()`
# @used-by :meth:`FindingSupersessionTests.test_approved_code_diff_does_not_clear_foreign_response_finding_targeting_module()`
# @used-by :meth:`FindingSupersessionTests.test_approved_code_diff_preserves_issue_response_and_other_issue_design()`
# @used-by :meth:`FindingSupersessionTests.test_approved_revision_supersedes_only_own_findings_of_same_kind()`
# @used-by :meth:`FindingSupersessionTests.test_legacy_findings_without_parent_id_are_superseded_via_reviews()`
# @used-by :meth:`FindingSupersessionTests.test_rejected_verdict_persists_owner_on_findings_and_package()`
# @used-by :meth:`FindingSupersessionTests.test_same_conversation_distinct_issue_designs_do_not_clear_each_other()`
# @used-by :meth:`FindingSupersessionTests.test_same_issue_preserves_cross_kind_and_unreviewed_module_findings()`
# @used-by :meth:`test_arch_finding_scope.FindingScopeTests.test_arch_check_parent_filters_foreign_findings()`
# @used-by :meth:`test_arch_finding_scope.FindingScopeTests.test_blocking_findings_and_codex_session_scope()`
# @used-by :meth:`test_arch_finding_scope.FindingScopeTests.test_blocking_findings_resolves_legacy_review_owners_from_raw_index()`
# @used-by :meth:`test_arch_finding_scope.FindingScopeTests.test_legacy_findings_without_parent_id_resolve_owner_via_reviews()`
# @used-by :meth:`test_arch_finding_scope.FindingScopeTests.test_pre_tool_use_scopes_findings_by_conversation_and_target()`
# @used-by :meth:`test_arch_finding_scope.FindingScopeTests.test_response_gates_isolate_foreign_conversation_findings()`
# @used-by :meth:`test_arch_finding_scope.FindingScopeTests.test_verify_staged_scopes_findings_by_conversation_and_staged_target()`
# @used-by :meth:`test_response_unit_digest_specification.ResponseUnitDigestSpecificationTests.test_arch_titled_doc5_containers_and_approved_ancestor_intro_stay_cached()`
# @used-by :meth:`test_response_unit_digest_specification.ResponseUnitDigestSpecificationTests.test_atomic_m_arch_units_and_ungrounded_ancestor_slices_fail_closed()`
# @used-by :meth:`test_response_unit_digest_specification.ResponseUnitDigestSpecificationTests.test_legacy_flat_doc5_and_non_chimera_lazy_package_extraction()`
# @used-by :meth:`test_response_unit_digest_specification.ResponseUnitDigestSpecificationTests.test_mutations_to_leaf_unit_problem_context_or_ancestor_slices_fail_closed()`
# @used-by :meth:`test_response_unit_digest_specification.ResponseUnitDigestSpecificationTests.test_non_architectural_prose_edits_and_preamble_reuse_approved_receipt()`
# @used-by :meth:`test_response_unit_digest_specification.ResponseUnitDigestSpecificationTests.test_preamble_candidate_metadata_header_and_missing_legacy_package()`
def record(root: Path, parent: str, fid: str | None=None, *, kind: str='response', text: str=SIG, issue: str | None=None, target: str='Participants', repo: Path | None=None, files: list[str] | None=None) -> dict:
	from Df.Harness.Arch.ReviewStore import ReviewStore
	prep = ReviewStore.prepare_package(root, parent, kind=kind, response_text=text if 'response' == kind else None, spec_text=None if 'response' == kind else text, repo=repo, files=files, issue_url=issue)
	ok = None is fid
	findings = [] if ok else [{'id': fid, 'violation_class': 'pattern_washing', 'severity': 'significant', 'target': target, 'description': f'{fid} is open.', 'status': 'open'}]
	check = {'pattern': 'Strategy', 'category': 'Behavioral', 'participants_verified': ok, 'overengineering_risk': 'low', 'outcome': 'grounded' if ok else 'pattern_washing', 'evidence': 'Checked participants.'}
	verdict = {'schema_version': 1, 'review_mode': 'falsifier', 'package': prep['package'], 'package_sha256': prep['package_sha256'], 'result': 'approved' if ok else 'needs_changes', 'summary': 'Falsifier verdict.', 'pattern_checks': [check], 'findings': findings}
	raw = json.dumps(verdict).encode('utf-8')
	ReviewStore(root, auth_fn=lambda *a, **kw: {'final_response_sha256': hashlib.sha256(raw).hexdigest(), 'proof': 'ok'}).record_review(raw, parent_id=parent, reviewer_id=_REVIEWER)
	return prep
# @used-by :meth:`FindingSupersessionTests.test_legacy_findings_without_parent_id_are_superseded_via_reviews()`
# @used-by :meth:`test_arch_finding_scope.FindingScopeTests.test_blocking_findings_resolves_legacy_review_owners_from_raw_index()`
# @used-by :meth:`test_arch_finding_scope.FindingScopeTests.test_legacy_findings_without_parent_id_resolve_owner_via_reviews()`
def strip_finding_owners(root: Path) -> None:
	data = index_data(root)
	data['open_findings'] = [{k: v for k, v in f.items() if 'parent_id' != k} for f in data['open_findings']]
	(root / '\ua616/data/arch-reviews/index.json').write_text(json.dumps(data), encoding='utf-8')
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
			record(proj, CONV_B, 'M-B', kind='code_diff', text=SPEC, issue=issue_459, target='src/b.py', repo=proj, files=['src/b.py'])
			(proj / 'src/b.py').write_text('class ModB:\n\tdef ok(self):\n\t\treturn 1\n', encoding='utf-8')
			record(proj, CONV_A, kind='code_diff', text=SPEC + 'Review B.\n', issue=issue_459, repo=proj, files=['src/b.py'])
			self.assertEqual({'D-459', 'M-A'}, open_ids(proj))
			record(proj, CONV_A, kind='design', text=SPEC + 'Fixed design.\n', issue=issue_459)
			self.assertEqual({'M-A'}, open_ids(proj))
			(proj / 'src/a.py').write_text('class ModA:\n\tdef ok(self):\n\t\treturn 1\n', encoding='utf-8')
			record(proj, CONV_A, kind='code_diff', text=SPEC + 'Review A.\n', issue=issue_459, repo=proj, files=['src/a.py'])
			self.assertEqual(set(), open_ids(proj))
if '__main__' == __name__:
	unittest.main()
