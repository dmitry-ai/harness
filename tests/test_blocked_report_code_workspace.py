# 2026-12-02 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# "Allow DOC-5 blocked-report preparation in tracked code workspaces without workflow.json":
# https://github.com/dmitry-ai/harness/issues/444
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
import json
import subprocess
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
TESTS = WT_ROOT / 'tests'
for _p in (SCRIPTS, TESTS):
	if str(_p) not in sys.path:
		sys.path.insert(0, str(_p))
from Df.Harness.Gate.AnswerChecksGate import AnswerChecksGate
from Df.Harness.Gate.StopChecksGate import StopChecksGate
from Df.Harness.Grounding.ContinuationBlockerSpecification import ContinuationBlockerSpecification
from Df.Harness.Grounding.ProblemIssueSpecification import ProblemIssueSpecification
from Df.Harness.Hook.StopGate import StopGate
from Df.Harness.Meta.HeaderRenderer import HeaderRenderer
from agent_tools import blocked_report, completion
from agent_tools.path_registry import project_paths
from test_blocked_report_hygiene_and_doc5_m2 import DOC5_HARNESS_BLOCKER
from test_stop_emergency_capture_and_foreign_sync import _seed_ag_conversation
# @used-by :meth:`BlockedReportCodeWorkspaceTests.test_blocked_report_prepared_turn_allows_stop_checks_and_stop_gate_e2e()`
# @used-by :meth:`BlockedReportCodeWorkspaceTests.test_blocked_report_rejects_context_rotation_compaction_and_budget_reasons()`
# @used-by :meth:`BlockedReportCodeWorkspaceTests.test_continuation_blocked_report_admits_documented_prior_conversation_blocker_issue_e2e()`
# @used-by :meth:`BlockedReportCodeWorkspaceTests.test_continuation_blocked_report_rejects_foreign_issue_on_normal_and_mixed_problem_reports()`
# @used-by :meth:`BlockedReportCodeWorkspaceTests.test_repo_local_evidence_passes_end_to_end_check_and_prepare()`
# @used-by :meth:`BlockedReportCodeWorkspaceTests.test_tracked_code_workspace_allows_4track_doc5_with_local_open_parent_issue_and_e2e_prepare()`
# @used-by :meth:`BlockedReportCodeWorkspaceTests.test_tracked_code_workspace_rejects_finalized_untracked_missing_cont_and_bad_issues()`
# @used-by :meth:`BlockedReportCodeWorkspaceTests.test_tracked_code_workspace_rejects_plain_incomplete_doc5_client_tags_and_upwork_stages()`
# @used-by :meth:`test_blocked_report_anti_escape_and_scoped_hygiene.BlockedReportAntiEscapeAndScopedHygieneTests.test_01_forbidden_convergence_lock_excuses_rejected_in_response_and_continuation()`
# @used-by :meth:`test_blocked_report_anti_escape_and_scoped_hygiene.BlockedReportAntiEscapeAndScopedHygieneTests.test_02_unblocked_independent_open_turn_issues_rejected_while_blocked_family_and_closed_allowed()`
# @used-by :meth:`test_blocked_report_anti_escape_and_scoped_hygiene.BlockedReportAntiEscapeAndScopedHygieneTests.test_03_scoped_hygiene_partition_blocks_non_deferrable_main_and_landed_violations_with_check_prepare_parity()`
# @used-by :meth:`test_blocked_report_anti_escape_and_scoped_hygiene.BlockedReportAntiEscapeAndScopedHygieneTests.test_04_real_issue_first_readcache_worktree_liveness_and_external_request_urls()`
# @used-by :meth:`test_blocked_report_anti_escape_and_scoped_hygiene.BlockedReportAntiEscapeAndScopedHygieneTests.test_05_repo_local_evidence_global_isolation_and_uncommitted_files_msg()`
# @used-by :meth:`test_blocked_report_input_spec.BlockedReportInputSpecTests.test_02_auditor_facade_and_ops_thread_response_path_and_preserve_629()`
# @used-by :meth:`test_blocked_report_input_spec.BlockedReportInputSpecTests.test_03_check_answer_and_prepare_reject_continuation_and_accept_scratch_e2e()`
# @used-by :meth:`test_blocked_report_input_spec.BlockedReportInputSpecTests.test_04_cli_execute_threads_response_file_without_type_error()`
# @used-by :meth:`test_blocked_report_local_defect.BlockedReportLocalDefectTests.test_01_prose_blaming_a_local_harness_defect_is_rejected()`
# @used-by :meth:`test_blocked_report_local_defect.BlockedReportLocalDefectTests.test_02_continuation_blocker_blaming_a_local_harness_defect_is_rejected()`
# @used-by :meth:`test_blocked_report_local_defect.BlockedReportLocalDefectTests.test_03_fenced_mentions_and_external_blockers_are_accepted()`
def _doc5_with_issue(url: str | None) -> str:
	rep = f'"Issue": "{url}"' if None is not url else '"Issue": null'
	return DOC5_HARNESS_BLOCKER.replace('"Issue": null', rep, 1)
# @used-by :func:`_seed_code_ws()`
def _git(repo: Path, *args: str) -> None:
	subprocess.run(['git', '--no-optional-locks', '-C', str(repo), *args], stdin=subprocess.DEVNULL, capture_output=True, check=True, timeout=30, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
# 2026-12-05 "Allow continuation blocked reports and progress-aware ThrashCircuitState": https://github.com/dmitry-ai/harness/issues/548
# @used-by :meth:`BlockedReportCodeWorkspaceTests.test_continuation_blocked_report_admits_documented_prior_conversation_blocker_issue_e2e()`
# @used-by :meth:`BlockedReportCodeWorkspaceTests.test_continuation_blocked_report_rejects_foreign_issue_on_normal_and_mixed_problem_reports()`
def _seed_traced_issue(proj: Path, num: int, owner_cid: str) -> str:
	url = f'https://github.com/acme/demo/issues/{num}'
	ev_dir = proj / '\ua616/KB/Evidence/GitHub/acme__demo'
	ev_dir.mkdir(parents=True, exist_ok=True)
	meta = {'Time': '2026-12-05 03:00:00 UTC+3', 'Issue': url, 'Trace': {'Conversation ID': owner_cid, 'Turn': {'Number': 1, 'Key': f'tk-prior-{num}'}}}
	body = f"```json\n{json.dumps(meta, ensure_ascii=False, indent='\t')}\n```\n\n## Problem\nActive blocker #{num}.\n"
	rec = {'body': body, 'html_url': url, 'issue_number': num, 'kind': 'issue', 'number': num, 'repo': 'acme/demo', 'state': 'open', 'title': f'Blocker issue {num}', 'url': url}
	(ev_dir / f'issue-{num}.json').write_text(json.dumps(rec, ensure_ascii=False, indent=2), encoding='utf-8')
	return url
# @used-by :meth:`BlockedReportCodeWorkspaceTests.test_blocked_report_prepared_turn_allows_stop_checks_and_stop_gate_e2e()`
# @used-by :meth:`BlockedReportCodeWorkspaceTests.test_blocked_report_rejects_context_rotation_compaction_and_budget_reasons()`
# @used-by :meth:`BlockedReportCodeWorkspaceTests.test_continuation_blocked_report_admits_documented_prior_conversation_blocker_issue_e2e()`
# @used-by :meth:`BlockedReportCodeWorkspaceTests.test_continuation_blocked_report_rejects_foreign_issue_on_normal_and_mixed_problem_reports()`
# @used-by :meth:`BlockedReportCodeWorkspaceTests.test_repo_local_evidence_passes_end_to_end_check_and_prepare()`
# @used-by :meth:`BlockedReportCodeWorkspaceTests.test_tracked_code_workspace_allows_4track_doc5_with_local_open_parent_issue_and_e2e_prepare()`
# @used-by :meth:`BlockedReportCodeWorkspaceTests.test_tracked_code_workspace_rejects_finalized_untracked_missing_cont_and_bad_issues()`
# @used-by :meth:`BlockedReportCodeWorkspaceTests.test_tracked_code_workspace_rejects_plain_incomplete_doc5_client_tags_and_upwork_stages()`
# @used-by :meth:`test_blocked_report_anti_escape_and_scoped_hygiene.BlockedReportAntiEscapeAndScopedHygieneTests.test_01_forbidden_convergence_lock_excuses_rejected_in_response_and_continuation()`
# @used-by :meth:`test_blocked_report_anti_escape_and_scoped_hygiene.BlockedReportAntiEscapeAndScopedHygieneTests.test_02_unblocked_independent_open_turn_issues_rejected_while_blocked_family_and_closed_allowed()`
# @used-by :meth:`test_blocked_report_anti_escape_and_scoped_hygiene.BlockedReportAntiEscapeAndScopedHygieneTests.test_03_scoped_hygiene_partition_blocks_non_deferrable_main_and_landed_violations_with_check_prepare_parity()`
# @used-by :meth:`test_blocked_report_anti_escape_and_scoped_hygiene.BlockedReportAntiEscapeAndScopedHygieneTests.test_04_real_issue_first_readcache_worktree_liveness_and_external_request_urls()`
# @used-by :meth:`test_blocked_report_anti_escape_and_scoped_hygiene.BlockedReportAntiEscapeAndScopedHygieneTests.test_05_repo_local_evidence_global_isolation_and_uncommitted_files_msg()`
# @used-by :meth:`test_blocked_report_input_spec.BlockedReportInputSpecTests.test_01_specification_rejects_continuation_variants_and_allows_scratch_and_stdin()`
# @used-by :meth:`test_blocked_report_input_spec.BlockedReportInputSpecTests.test_02_auditor_facade_and_ops_thread_response_path_and_preserve_629()`
# @used-by :meth:`test_blocked_report_input_spec.BlockedReportInputSpecTests.test_03_check_answer_and_prepare_reject_continuation_and_accept_scratch_e2e()`
# @used-by :meth:`test_blocked_report_input_spec.BlockedReportInputSpecTests.test_04_cli_execute_threads_response_file_without_type_error()`
# @used-by :meth:`test_blocked_report_local_defect.BlockedReportLocalDefectTests.test_01_prose_blaming_a_local_harness_defect_is_rejected()`
# @used-by :meth:`test_blocked_report_local_defect.BlockedReportLocalDefectTests.test_02_continuation_blocker_blaming_a_local_harness_defect_is_rejected()`
# @used-by :meth:`test_blocked_report_local_defect.BlockedReportLocalDefectTests.test_03_fenced_mentions_and_external_blockers_are_accepted()`
def _seed_code_ws(base: Path, *, with_repo: bool=True, with_cont: bool=True, write_issue: bool=True, issue_state: str='open', parent_number: int | None=None) -> Path:
	proj = base / 'proj'
	(proj / '\ua66e').mkdir(parents=True, exist_ok=True)
	(proj / '\ua616/data/turns').mkdir(parents=True, exist_ok=True)
	if with_cont:
		(proj / '\ua616/data/continuation.md').write_text('# Continuation\n\nBlocker: gate failure in tracked code workspace.\n', encoding='utf-8')
	if with_repo:
		code = proj / 'code'
		code.mkdir(parents=True, exist_ok=True)
		_git(code, 'init', '-b', 'main')
		_git(code, 'config', 'user.email', 't@example.com')
		_git(code, 'config', 'user.name', 'Test')
		_git(code, 'remote', 'add', 'origin', 'https://github.com/acme/demo.git')
		(code / 'app.py').write_text('x = 1\n', encoding='utf-8')
		_git(code, 'add', '.')
		_git(code, 'commit', '--no-verify', '-m', 'init')
	if write_issue:
		ev_dir = proj / '\ua616/KB/Evidence/GitHub/acme__demo'
		ev_dir.mkdir(parents=True, exist_ok=True)
		rec: dict = {'body': f'Parent: #{parent_number}\n' if None is not parent_number else '## Problem\nActive blocker.\n', 'html_url': 'https://github.com/acme/demo/issues/10', 'issue_number': 10, 'kind': 'issue', 'number': 10, 'repo': 'acme/demo', 'state': issue_state, 'title': 'Blocker issue', 'url': 'https://github.com/acme/demo/issues/10'}
		if None is not parent_number:
			rec['parent_number'] = parent_number
		(ev_dir / 'issue-10.json').write_text(json.dumps(rec, ensure_ascii=False, indent=2), encoding='utf-8')
	return proj
# @used-by :mod:`unittest`
class BlockedReportCodeWorkspaceTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_repo_local_evidence_passes_end_to_end_check_and_prepare(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj = _seed_code_ws(base, write_issue=False)
			url = 'https://github.com/acme/demo/issues/10'
			ev = proj / 'code/\ua616/KB/Evidence/GitHub/acme__demo'
			ev.mkdir(parents=True)
			(ev / 'issue-10.json').write_text(json.dumps({'body': '## Problem\nRepo-local blocker.\n', 'html_url': url, 'number': 10, 'repo': 'acme/demo', 'state': 'open', 'title': 'Blocker issue', 'url': url}), encoding='utf-8')
			backend = base / 'ag_backend'
			cid = '55555555-5555-4555-8555-555555555555'
			report = _doc5_with_issue(url)
			_seed_ag_conversation(backend, proj, cid, 'Fix repo-local blocker', None, status='CASCADE_RUN_STATUS_RUNNING', not_fully_idle=1)
			fake_if = {'repos': {}, 'verified': False, 'violations': ['EXEC-5 ISSUE-FIRST-GATE: fake.py']}
			fake_tdd = {'scopes': {}, 'verified': False, 'violations': ['EXEC-2 TDD-RED-GATE: fake.py']}
			fake_lc = {'verified': False, 'violations': ['EXEC-5 code lifecycle incomplete']}
			with patch.object(completion, '_issue_first_status', return_value=fake_if), patch.object(completion, '_tdd_status', return_value=fake_tdd), patch.object(completion, '_code_and_issue_lifecycle_status', return_value=fake_lc):
				chk = completion.check_answer(proj, report, cid, platform='antigravity', backend=backend, blocked_report=True)
				self.assertTrue(chk['valid'], chk)
				res = completion.prepare(proj, report, cid, platform='antigravity', backend=backend, blocked_report=True)
			self.assertTrue(res['ready'], res)
			self.assertEqual('blocked_report', res.get('completion_kind'))
	# @used-by :mod:`unittest`
	def test_tracked_code_workspace_allows_4track_doc5_with_local_open_parent_issue_and_e2e_prepare(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj = _seed_code_ws(base)
			backend = base / 'ag_backend'
			cid = '44444444-4444-4444-8444-444444444444'
			report = _doc5_with_issue('https://github.com/acme/demo/issues/10')
			pp = project_paths(proj, exact_root=True)
			self.assertEqual([], blocked_report.blocked_report_issues(pp, report, workflow_exists=False, is_finalized=False))
			_seed_ag_conversation(backend, proj, cid, 'Fix bug in tracked code workspace', None, status='CASCADE_RUN_STATUS_RUNNING', not_fully_idle=1)
			fake_if = {'repos': {}, 'verified': False, 'violations': ['EXEC-5 ISSUE-FIRST-GATE: fake.py']}
			fake_tdd = {'scopes': {}, 'verified': False, 'violations': ['EXEC-2 TDD-RED-GATE: fake.py']}
			fake_lc = {'verified': False, 'violations': ['EXEC-5 code lifecycle incomplete']}
			with patch.object(completion, '_issue_first_status', return_value=fake_if), patch.object(completion, '_tdd_status', return_value=fake_tdd), patch.object(completion, '_code_and_issue_lifecycle_status', return_value=fake_lc):
				chk_plain = completion.check_answer(proj, 'Blocked due to gate failure without DOC-5.', cid, platform='antigravity', backend=backend, blocked_report=True)
				self.assertFalse(chk_plain['valid'], chk_plain)
				chk = completion.check_answer(proj, report, cid, platform='antigravity', backend=backend, blocked_report=True)
				self.assertTrue(chk['valid'], chk)
				res = completion.prepare(proj, report, cid, platform='antigravity', backend=backend, blocked_report=True)
			self.assertTrue(res['ready'], res)
			self.assertEqual('blocked_report', res.get('completion_kind'))
			saved_state = json.loads((pp.turns_dir / f"{res['turn_key']}.json").read_text(encoding='utf-8'))
			diag = saved_state.get('blocked_hygiene_diagnostics') or {}
			self.assertIn('issue_first', diag)
			self.assertIn('code_lifecycle', diag)
			self.assertIn('tdd', diag)
	# @used-by :mod:`unittest`
	def test_tracked_code_workspace_rejects_finalized_untracked_missing_cont_and_bad_issues(self) -> None:
		url = 'https://github.com/acme/demo/issues/10'
		report = _doc5_with_issue(url)
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj_ok = _seed_code_ws(base / 'fin')
			self.assertTrue(blocked_report.blocked_report_issues(project_paths(proj_ok, exact_root=True), report, workflow_exists=True, is_finalized=True))
			proj_untracked = _seed_code_ws(base / 'untracked', with_repo=False)
			self.assertTrue(blocked_report.blocked_report_issues(project_paths(proj_untracked, exact_root=True), report, workflow_exists=False, is_finalized=False))
			proj_nocont = _seed_code_ws(base / 'nocont', with_cont=False)
			self.assertTrue(blocked_report.blocked_report_issues(project_paths(proj_nocont, exact_root=True), report, workflow_exists=False, is_finalized=False))
			proj_closed = _seed_code_ws(base / 'closed', issue_state='closed')
			self.assertTrue(blocked_report.blocked_report_issues(project_paths(proj_closed, exact_root=True), report, workflow_exists=False, is_finalized=False))
			proj_child = _seed_code_ws(base / 'child', parent_number=1)
			self.assertTrue(blocked_report.blocked_report_issues(project_paths(proj_child, exact_root=True), report, workflow_exists=False, is_finalized=False))
			child_json = proj_child / '\ua616/KB/Evidence/GitHub/acme__demo/issue-10.json'
			child_rec = json.loads(child_json.read_text(encoding='utf-8'))
			child_rec.pop('parent_number', None)
			child_json.write_text(json.dumps(child_rec, ensure_ascii=False), encoding='utf-8')
			self.assertTrue(blocked_report.blocked_report_issues(project_paths(proj_child, exact_root=True), report, workflow_exists=False, is_finalized=False))
			proj_repo_ev = _seed_code_ws(base / 'repo_ev', write_issue=False)
			repo_ev_dir = proj_repo_ev / 'code/\ua616/KB/Evidence/GitHub/acme__demo'
			repo_ev_dir.mkdir(parents=True)
			(repo_ev_dir / 'issue-10.json').write_text(json.dumps({'body': '## Problem\nRepo-local.\n', 'html_url': url, 'number': 10, 'repo': 'acme/demo', 'state': 'open'}), encoding='utf-8')
			self.assertEqual([], blocked_report.blocked_report_issues(project_paths(proj_repo_ev, exact_root=True), report, workflow_exists=False, is_finalized=False))
			proj_nolocal = _seed_code_ws(base / 'nolocal', write_issue=False)
			global_ev = base / 'global_ev/acme__demo'
			global_ev.mkdir(parents=True)
			(global_ev / 'issue-10.json').write_text(json.dumps({'body': '## Problem\nGlobal only.\n', 'html_url': url, 'number': 10, 'repo': 'acme/demo', 'state': 'open'}), encoding='utf-8')
			with patch('agent_tools.path_registry.store_path', return_value=base / 'global_ev'):
				self.assertTrue(blocked_report.blocked_report_issues(project_paths(proj_nolocal, exact_root=True), report, workflow_exists=False, is_finalized=False))
	# @used-by :mod:`unittest`
	def test_tracked_code_workspace_rejects_plain_incomplete_doc5_client_tags_and_upwork_stages(self) -> None:
		url = 'https://github.com/acme/demo/issues/10'
		report = _doc5_with_issue(url)
		with tempfile.TemporaryDirectory() as td:
			proj = _seed_code_ws(Path(td).resolve())
			pp = project_paths(proj, exact_root=True)
			self.assertTrue(blocked_report.blocked_report_issues(pp, 'Plain blocker prose without DOC-5.', workflow_exists=False, is_finalized=False))
			self.assertTrue(blocked_report.blocked_report_issues(pp, DOC5_HARNESS_BLOCKER, workflow_exists=False, is_finalized=False))
			one_track = report.split('\n---\n', 1)[0]
			self.assertTrue(blocked_report.blocked_report_issues(pp, one_track, workflow_exists=False, is_finalized=False))
			dup_tracks = '\n---\n'.join((one_track for _ in range(4)))
			self.assertTrue(blocked_report.blocked_report_issues(pp, dup_tracks, workflow_exists=False, is_finalized=False))
			self.assertTrue(blocked_report.blocked_report_issues(pp, report + '\n## H-SITE-1: Client\n', workflow_exists=False, is_finalized=False))
			self.assertTrue(blocked_report.blocked_report_issues(pp, report + '\n# 1. Client Identification\n', workflow_exists=False, is_finalized=False))
	# 2026-12-02 "Defer StopChecksGate hygiene checks on blocked_report turns": https://github.com/dmitry-ai/harness/issues/530
	# @used-by :mod:`unittest`
	def test_blocked_report_prepared_turn_allows_stop_checks_and_stop_gate_e2e(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj = _seed_code_ws(base)
			backend = base / 'ag_backend'
			cid = '55555555-5555-4555-8555-555555555555'
			req_text = 'Fix bug in tracked code workspace'
			report = _doc5_with_issue('https://github.com/acme/demo/issues/10')
			pp = project_paths(proj, exact_root=True)
			_seed_ag_conversation(backend, proj, cid, req_text, None, status='CASCADE_RUN_STATUS_RUNNING', not_fully_idle=1)
			fake_if = {'repos': {}, 'verified': False, 'violations': ['EXEC-5 ISSUE-FIRST-GATE: fake.py']}
			fake_tdd = {'scopes': {}, 'verified': False, 'violations': ['EXEC-2 TDD-RED-GATE: fake.py']}
			fake_lc = {'verified': False, 'violations': ['EXEC-5 code lifecycle incomplete']}
			with patch.object(completion, '_issue_first_status', return_value=fake_if), patch.object(completion, '_tdd_status', return_value=fake_tdd), patch.object(completion, '_code_and_issue_lifecycle_status', return_value=fake_lc):
				res = completion.prepare(proj, report, cid, platform='antigravity', backend=backend, blocked_report=True)
			self.assertTrue(res['ready'], res)
			self.assertEqual('blocked_report', res.get('completion_kind'))
			saved_state = json.loads((pp.turns_dir / f"{res['turn_key']}.json").read_text(encoding='utf-8'))
			self.assertIsNone(StopChecksGate().run(saved_state))
			prepared_body = HeaderRenderer.strip_leading(Path(res['response_file']).read_text(encoding='utf-8'))
			_seed_ag_conversation(backend, proj, cid, req_text, prepared_body, status='CASCADE_RUN_STATUS_IDLE', not_fully_idle=0)
			tx_path = next((backend / 'brain' / cid).rglob('transcript_full.jsonl'))
			stop_payload = {'hookEventName': 'Stop', 'cwd': str(proj), 'workspacePaths': [str(proj)], 'conversationId': cid, 'transcriptPath': str(tx_path), 'modelName': 'gemini-4-neon', 'lastUserInput': req_text, 'terminationReason': 'NO_TOOL_CALL', 'error': '', 'fullyIdle': True, 'continuationActive': False, 'executionNum': 0}
			with patch.object(completion, '_issue_first_status', return_value=fake_if), patch.object(completion, '_tdd_status', return_value=fake_tdd), patch.object(completion, '_code_and_issue_lifecycle_status', return_value=fake_lc):
				stop_res = StopGate(stop_payload, backend_override=backend).run()
			self.assertEqual('allow', stop_res['decision'], stop_res)
	# 2026-12-02 "Defer StopChecksGate hygiene checks on blocked_report turns": https://github.com/dmitry-ai/harness/issues/530
	# @used-by :mod:`unittest`
	def test_stop_checks_gate_blocked_report_matrix_preserves_non_deferred_guards(self) -> None:
		hygiene_fail = {'issue_first_check': {'verified': False, 'violations': ['ISSUE-FIRST']}, 'code_lifecycle_check': {'verified': False, 'violations': ['LIFECYCLE']}, 'tdd_check': {'verified': False, 'violations': ['TDD-RED']}}
		base_ok = {'status': 'prepared', 'completion_kind': 'blocked_report', 'prepared': {'response_file': 'r.md'}, 'readiness_check': {'verified': True}, 'arch_audit_check': {'verified': True}, 'problem_report_check': {'verified': True}, **hygiene_fail}
		self.assertIsNone(StopChecksGate().run(base_ok))
		via_prepared = {'status': 'delivered', 'prepared': {'completion_kind': 'blocked_report'}, 'readiness_check': {'verified': True}, **hygiene_fail}
		self.assertIsNone(StopChecksGate().run(via_prepared))
		for key, override, fragment in (
			('normal_kind', {'completion_kind': 'normal'}, 'ISSUE-FIRST'),
			('bad_status', {'status': 'open'}, 'not prepared'),
			('unready', {'readiness_check': {'verified': False, 'detail': 'blocked'}}, 'blocked'),
			('no_prepared', {'prepared': None}, 'not prepared'),
			('arch_fail', {'arch_audit_check': {'verified': False, 'violations': ['ARCH-1']}}, 'ARCH-1'),
			('prob_fail', {'problem_report_check': {'verified': False, 'violations': ['CLOSED_ISSUE']}}, 'CLOSED_ISSUE'),
		):
			with self.subTest(case=key):
				hit = StopChecksGate().run({**base_ok, **override})
				self.assertIsNotNone(hit, key)
				self.assertEqual('continue', hit['decision'])
				self.assertIn(fragment, hit['reason'])
	# 2026-12-05 "Allow continuation blocked reports and progress-aware ThrashCircuitState": https://github.com/dmitry-ai/harness/issues/548
	# @used-by :mod:`unittest`
	def test_continuation_blocked_report_admits_documented_prior_conversation_blocker_issue_e2e(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj = _seed_code_ws(base, write_issue=False)
			conv_a = '11111111-1111-4111-8111-111111111111'
			conv_b = '22222222-2222-4222-8222-222222222222'
			url_active = _seed_traced_issue(proj, 10, conv_a)
			url_done = _seed_traced_issue(proj, 11, conv_a)
			url_unlisted = _seed_traced_issue(proj, 12, conv_a)
			cont_md = f'# Continuation Plan\n\n## Active Blocker\n\n1. Primary blocker: [Issue #10]({url_active})\n```text\nhttps://github.com/acme/demo/issues/12\n```\n\n## Completed\n\n- Fixed blocker {url_done}\n'
			(proj / '\ua616/data/continuation.md').write_text(cont_md, encoding='utf-8')
			self.assertEqual({url_active.lower()}, ContinuationBlockerSpecification(proj).active_blocker_urls())
			backend = base / 'ag_backend'
			_seed_ag_conversation(backend, proj, conv_b, 'Continue steps 375-378', None, status='CASCADE_RUN_STATUS_RUNNING', not_fully_idle=1)
			fake_if = {'repos': {}, 'verified': False, 'violations': ['EXEC-5 ISSUE-FIRST-GATE: fake.py']}
			fake_tdd = {'scopes': {}, 'verified': False, 'violations': ['EXEC-2 TDD-RED-GATE: fake.py']}
			fake_lc = {'verified': False, 'violations': ['EXEC-5 code lifecycle incomplete']}
			with patch.object(completion, '_issue_first_status', return_value=fake_if), patch.object(completion, '_tdd_status', return_value=fake_tdd), patch.object(completion, '_code_and_issue_lifecycle_status', return_value=fake_lc):
				chk_ok = completion.check_answer(proj, _doc5_with_issue(url_active), conv_b, platform='antigravity', backend=backend, blocked_report=True)
				self.assertTrue(chk_ok['valid'], chk_ok)
				res = completion.prepare(proj, _doc5_with_issue(url_active), conv_b, platform='antigravity', backend=backend, blocked_report=True)
				self.assertTrue(res['ready'], res)
				self.assertEqual('blocked_report', res.get('completion_kind'))
				for bad_url in (url_done, url_unlisted):
					chk_bad = completion.check_answer(proj, _doc5_with_issue(bad_url), conv_b, platform='antigravity', backend=backend, blocked_report=True)
					self.assertFalse(chk_bad['valid'], chk_bad)
					self.assertTrue(any(('FOREIGN_PROBLEM_ISSUE' in str(it.get('message') or '') for it in chk_bad['issues'])), chk_bad['issues'])
	# 2026-12-05 "Allow continuation blocked reports and progress-aware ThrashCircuitState": https://github.com/dmitry-ai/harness/issues/548
	# @used-by :mod:`unittest`
	def test_continuation_blocked_report_rejects_foreign_issue_on_normal_and_mixed_problem_reports(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj = _seed_code_ws(base, write_issue=False)
			conv_a = '11111111-1111-4111-8111-111111111111'
			conv_b = '22222222-2222-4222-8222-222222222222'
			url_active = _seed_traced_issue(proj, 10, conv_a)
			url_inline = _seed_traced_issue(proj, 13, conv_a)
			cont_md = f'# Continuation\n\nBlocker tracked in {url_inline}.\n\n## Active Blocker\n\n- Unresolved {url_active}\n\n## Next Steps\n\n- Keep watching https://github.com/acme/demo/issues/14\n'
			(proj / '\ua616/data/continuation.md').write_text(cont_md, encoding='utf-8')
			self.assertEqual({url_active.lower(), url_inline.lower()}, ContinuationBlockerSpecification(proj).active_blocker_urls())
			self.assertEqual([], ProblemIssueSpecification([{'issue': url_active}], root=proj, schema_mode='problem', conversation_id=conv_b, blocked_report=True).validate())
			errs_normal = ProblemIssueSpecification([{'issue': url_active}], root=proj, schema_mode='problem', conversation_id=conv_b, blocked_report=False).validate()
			self.assertTrue(any(('FOREIGN_PROBLEM_ISSUE' in e for e in errs_normal)), errs_normal)
			errs_mixed = ProblemIssueSpecification([{'issue': url_active}], root=proj, schema_mode='mixed_problem', conversation_id=conv_b, blocked_report=True).validate()
			self.assertTrue(any(('FOREIGN_PROBLEM_ISSUE' in e for e in errs_mixed)), errs_mixed)
			lazy_ctx = {'role': 'primary', 'root': proj, 'turn': {'requests': [{'id': 'r1', 'text': 'Continue 375-378'}]}, 'value': {'conversation_id': conv_b}, 'native': {'conversation_id': conv_b}, 'response': _doc5_with_issue(url_active), 'blocked_report': True, 'doc4_errs': [], 'link_errs': [], 'prob_errs': [], 'source_errs': [], 'lang_errs': [], 'exec5_chk': {'verified': True}, 'http_chk': {'verified': True}, 'comp_chk': {'verified': True}, 'evicted_cited': [], 'del_chk': {'verified': True}, 'issue_first_chk': {'verified': True}, 'lifecycle_chk': {'verified': True}, 'tdd_chk': {'verified': True}, 'wf_errs': []}
			_, lazy_checks = AnswerChecksGate().run(lazy_ctx)
			self.assertTrue(lazy_checks['problem_report'])
	# 2026-12-05 "Allow continuation blocked reports and progress-aware ThrashCircuitState": https://github.com/dmitry-ai/harness/issues/548
	# @used-by :mod:`unittest`
	def test_continuation_blocker_specification_scopes_latest_h1_and_excludes_archived_russian_and_h1_leak(self) -> None:
		text = (
			'  # Continuation Blocker Plan (Step 382)\n\n'
			'  ## Active Blocker\n\n'
			'- Current: https://github.com/acme/demo/issues/10\n\n'
			'## Notes\n\n'
			'- Unrelated ref https://github.com/acme/demo/issues/20\n\n'
			'## Archived Blockers\n\n'
			'- Old blocker https://github.com/acme/demo/issues/21\n\n'
			'## Архивные блокеры\n\n'
			'- Старый блокер https://github.com/acme/demo/issues/22\n\n'
			'## Закрытые блокеры\n\n'
			'- Закрыто https://github.com/acme/demo/issues/23\n\n'
			'## Следующие шаги\n\n'
			'- Ошибка в плане https://github.com/acme/demo/issues/24\n\n'
			'# Continuation Plan (Step 379 Historical)\n\n'
			'## Active Blocker\n\n'
			'- Historical blocker https://github.com/acme/demo/issues/25\n'
		)
		self.assertEqual({'https://github.com/acme/demo/issues/10'}, ContinuationBlockerSpecification.extract_from_text(text))
	# 2026-12-08 "Disable client volume ceilings and prohibit rotation or compaction blocked-report exits": https://github.com/dmitry-ai/harness/issues/629
	# @used-by :mod:`unittest`
	def test_blocked_report_rejects_context_rotation_compaction_and_budget_reasons(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj = _seed_code_ws(base)
			pp = project_paths(proj, exact_root=True)
			base_report = _doc5_with_issue('https://github.com/acme/demo/issues/10')
			for bad_reason in ('CONTEXT_ROTATION_REQUIRED on issue', 'compaction_context_rotation triggered', 'autonomous_context_rotation needed', 'Blocked due to context compaction after 2 checkpoints', 'Превышения бюджета шагов и компакции контекста'):
				errs_resp = blocked_report.blocked_report_issues(pp, base_report + f'\n{bad_reason}.  \n', workflow_exists=False, is_finalized=False)
				self.assertTrue(any(('prohibited' in e.lower() or 'rotation' in e.lower() or 'compaction' in e.lower() for e in errs_resp)), (bad_reason, errs_resp))
				(proj / '\ua616/data/continuation.md').write_text(f'# Continuation\n\nBlocker: {bad_reason}.\n', encoding='utf-8')
				errs_cont = blocked_report.blocked_report_issues(pp, base_report, workflow_exists=False, is_finalized=False)
				self.assertTrue(any(('prohibited' in e.lower() or 'rotation' in e.lower() or 'compaction' in e.lower() for e in errs_cont)), (bad_reason, errs_cont))
			(proj / '\ua616/data/continuation.md').write_text('# Continuation\n\nBlocker: external API credentials missing in tracked workspace.\n', encoding='utf-8')
			self.assertEqual([], blocked_report.blocked_report_issues(pp, base_report, workflow_exists=False, is_finalized=False))
			errs_kw = blocked_report.blocked_report_issues(pp, base_report + '\nBlocked: graceful_checkpoint_required=True and max_tool_steps=120 exceeded.  \n', workflow_exists=False, is_finalized=False)
			self.assertTrue(any(('prohibited' in e.lower() for e in errs_kw)), errs_kw)
			archived_cont = '# Continuation\n\n## Active Blocker\n\nBlocker: external API credentials missing in tracked workspace.\n\n## Completed\n\n- Archived CONTEXT_ROTATION_REQUIRED and context compaction notes.\n\n# Old Continuation\n\n## Active Blocker\n\n- Old turn budget ceiling note.\n'
			(proj / '\ua616/data/continuation.md').write_text(archived_cont, encoding='utf-8')
			fenced_report = base_report + '\n```text\nCONTEXT_ROTATION_REQUIRED max_checkpoints graceful_checkpoint_required\n```\n'
			self.assertEqual([], blocked_report.blocked_report_issues(pp, fenced_report, workflow_exists=False, is_finalized=False))
			bare_symbol_report = base_report + '\nExternal API failure occurred while inspecting parameter max_checkpoints in config.  \n'
			self.assertEqual([], blocked_report.blocked_report_issues(pp, bare_symbol_report, workflow_exists=False, is_finalized=False))
if '__main__' == __name__:
	unittest.main()