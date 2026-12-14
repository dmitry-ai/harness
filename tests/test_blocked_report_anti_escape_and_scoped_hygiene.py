# 2026-12-14 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-14 "Block escaped blocked-report exits and enforce scoped blocked hygiene": https://github.com/dmitry-ai/harness/issues/734
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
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
from test_blocked_report_code_workspace import _doc5_with_issue, _seed_code_ws
_NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
# @used-by :meth:`BlockedReportAntiEscapeAndScopedHygieneTests.test_02_unblocked_independent_open_turn_issues_rejected_while_blocked_family_and_closed_allowed()`
# @used-by :meth:`BlockedReportAntiEscapeAndScopedHygieneTests.test_04_real_issue_first_readcache_worktree_liveness_and_external_request_urls()`
def _seed_issue(proj: Path, num: int, *, state: str='open', parent_number: int | None=None) -> str:
	url = f'https://github.com/acme/demo/issues/{num}'
	ev_dir = proj / '\ua616/KB/Evidence/GitHub/acme__demo'
	ev_dir.mkdir(parents=True, exist_ok=True)
	rec: dict = {'body': f'Parent: [Issue #{parent_number}](https://github.com/acme/demo/issues/{parent_number})\n' if None is not parent_number else '## Problem\nIssue.\n', 'html_url': url, 'issue_number': num, 'kind': 'issue', 'number': num, 'repo': 'acme/demo', 'state': state, 'title': f'Issue {num}', 'url': url}
	if None is not parent_number:
		rec['parent_number'] = parent_number
	(ev_dir / f'issue-{num}.json').write_text(json.dumps(rec), encoding='utf-8')
	return url
# @used-by :meth:`BlockedReportAntiEscapeAndScopedHygieneTests.test_03_scoped_hygiene_partition_blocks_non_deferrable_main_and_landed_violations_with_check_prepare_parity()`
def _make_check_ctx(proj: Path, report: str, if_chk: dict, lc_chk: dict, tdd_chk: dict) -> dict:
	return {'root': proj, 'role': 'primary', 'blocked_report': True, 'response': report, 'turn': {'requests': []}, 'value': {'key': 'tk1', 'conversation_id': 'c1'}, 'native': {'conversation_id': 'c1'}, 'doc4_errs': [], 'link_errs': [], 'prob_errs': [], 'source_errs': [], 'lang_errs': [], 'wf_errs': [], 'exec5_chk': {'verified': True}, 'http_chk': {'verified': True}, 'comp_chk': {'verified': True}, 'evicted_cited': [], 'del_chk': {'verified': True}, 'arch_chk': {'verified': True}, 'problem_report_chk': {'verified': True}, 'heading_numbering_chk': {'verified': True}, 'scatter_banner_chk': {'valid': True}, 'scope_deferral_chk': {'verified': True}, 'addon_obs_chk': {'verified': True}, 'verification_observability_chk': {'verified': True}, 'hook_crash_chk': {'verified': True}, 'issue_first_chk': if_chk, 'lifecycle_chk': lc_chk, 'tdd_chk': tdd_chk}
class BlockedReportAntiEscapeAndScopedHygieneTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_forbidden_convergence_lock_excuses_rejected_in_response_and_continuation(self) -> None:
		from Df.Harness.lib.blocked_report_ops import dfh_blocked_report_issues
		from agent_tools.path_registry import project_paths
		url = 'https://github.com/acme/demo/issues/10'
		base_report = _doc5_with_issue(url)
		with tempfile.TemporaryDirectory() as td:
			proj = _seed_code_ws(Path(td).resolve())
			pp = project_paths(proj, exact_root=True)
			self.assertEqual([], dfh_blocked_report_issues(pp, base_report, workflow_exists=False, is_finalized=False))
			for phrase in ('Blocked by HARD_BLOCKED state.', 'Hit HARD_MAX_ROUNDS on audit.', 'Stopped due to USER_ADR_REQUIRED.', 'Hit RECOVERY_SUBTASK_REQUIRED.', 'Stopped at arch-auditor round limit.', '\u041f\u0440\u0435\u0432\u044b\u0448\u0435\u043d \u043b\u0438\u043c\u0438\u0442 \u0440\u0430\u0443\u043d\u0434\u043e\u0432 arch-auditor.'):
				errs = dfh_blocked_report_issues(pp, f'{base_report}\n{phrase}  \n', workflow_exists=False, is_finalized=False)
				self.assertTrue(errs, f'Expected rejection for: {phrase}')
			fenced = f'{base_report}\n```text\nHARD_BLOCKED / USER_ADR_REQUIRED\n```\n'
			self.assertEqual([], dfh_blocked_report_issues(pp, fenced, workflow_exists=False, is_finalized=False))
			pp.continuation_md.write_text('# Continuation\n\nBlocker: stopped at HARD_MAX_ROUNDS after arch-auditor round cap.\n', encoding='utf-8')
			self.assertTrue(dfh_blocked_report_issues(pp, base_report, workflow_exists=False, is_finalized=False))
	# @used-by :mod:`unittest`
	def test_02_unblocked_independent_open_turn_issues_rejected_while_blocked_family_and_closed_allowed(self) -> None:
		from Df.Harness.lib.blocked_report_ops import dfh_blocked_report_issues
		from agent_tools.path_registry import project_paths
		with tempfile.TemporaryDirectory() as td:
			proj = _seed_code_ws(Path(td).resolve())
			pp = project_paths(proj, exact_root=True)
			u10 = 'https://github.com/acme/demo/issues/10'
			u11 = _seed_issue(proj, 11, state='open', parent_number=10)
			u20 = _seed_issue(proj, 20, state='open')
			u30 = _seed_issue(proj, 30, state='closed')
			report = _doc5_with_issue(u10)
			turn_unblocked = {'requests': [{'text': f'Implement {u10} and {u20}'}], 'issue_actions': [{'url': u10, 'repo': 'acme/demo', 'number': 10, 'action': 'fetch', 'state': 'open'}, {'url': u20, 'repo': 'acme/demo', 'number': 20, 'action': 'fetch', 'state': 'open'}]}
			errs = dfh_blocked_report_issues(pp, report, workflow_exists=False, is_finalized=False, turn=turn_unblocked, turn_state={})
			self.assertTrue(any((u20 in e for e in errs)), errs)
			turn_family_and_closed = {'requests': [{'text': f'Implement {u10}, {u11}, {u30}'}], 'issue_actions': [{'url': u11, 'repo': 'acme/demo', 'number': 11, 'action': 'create', 'state': 'open', 'parent_number': 10}, {'url': u30, 'repo': 'acme/demo', 'number': 30, 'action': 'close', 'state': 'closed'}]}
			self.assertEqual([], dfh_blocked_report_issues(pp, report, workflow_exists=False, is_finalized=False, turn=turn_family_and_closed, turn_state={}))
	# @used-by :mod:`unittest`
	def test_03_scoped_hygiene_partition_blocks_non_deferrable_main_and_landed_violations_with_check_prepare_parity(self) -> None:
		from Df.Harness.Completion.BlockedReportScopeSpecification import BlockedReportScopeSpecification
		from Df.Harness.Gate.AnswerChecksGate import AnswerChecksGate
		from Df.Harness.lib.blocked_report_ops import dfh_evaluate_runner_code_hygiene
		with tempfile.TemporaryDirectory() as td:
			proj = _seed_code_ws(Path(td).resolve())
			main_repo = (proj / 'code').resolve()
			wt_dir = (proj / '\ua616/data/worktrees/wt-blocked').as_posix()
			u10 = 'https://github.com/acme/demo/issues/10'
			report = _doc5_with_issue(u10)
			wt_viol = f'Modified files in {wt_dir} are not committed: x.py'
			main_dirty = f'Modified files in {main_repo.as_posix()} are not committed: app.py'
			unparented = 'EXEC-5 violation: multi-commit subtask issue https://github.com/acme/demo/issues/22 created in acme/demo lacks a --parent link to a parent problem issue'
			unclosed_parent = 'EXEC-5 violation: parent issue https://github.com/acme/demo/issues/5 in acme/demo remains open after all tracked child subtask issues are closed; close it via df_github_issue.py close'
			if_chk = {'repos': {}, 'verified': False, 'violations': ['EXEC-5 ISSUE-FIRST-GATE: fake.py']}
			lc_chk = {'verified': False, 'violations': [wt_viol, main_dirty, unparented, unclosed_parent]}
			tdd_chk = {'scopes': {}, 'verified': False, 'violations': ['EXEC-2 TDD-RED-GATE: fake.py']}
			blocking, deferred = BlockedReportScopeSpecification.partition_hygiene_violations(proj, report, if_chk, lc_chk, tdd_chk)
			self.assertEqual([main_dirty, unparented, unclosed_parent], blocking['code_lifecycle'])
			self.assertEqual([wt_viol], deferred['code_lifecycle'])
			self.assertEqual(['EXEC-5 ISSUE-FIRST-GATE: fake.py'], deferred['issue_first'])
			issues, _ = AnswerChecksGate().run(_make_check_ctx(proj, report, if_chk, lc_chk, tdd_chk))
			gate_msgs = [it['message'] for it in issues if 'code_lifecycle' == it['gate_id']]
			self.assertEqual(3, len(gate_msgs), issues)
			self.assertFalse(any(('wt-blocked' in m for m in gate_msgs)))
			failed: list[tuple[str, str]] = []
			runner = SimpleNamespace(root=proj, turn={'requests': []}, value={'key': 'tk1', 'conversation_id': 'c1'}, native={'conversation_id': 'c1'}, response=report, blocked_report=True, _fail_gate=lambda gid, msg: failed.append((gid, msg)))
			dfh_evaluate_runner_code_hygiene(runner, issue_first_fn=lambda *a, **kw: if_chk, lifecycle_fn=lambda *a, **kw: lc_chk, tdd_fn=lambda *a, **kw: tdd_chk)
			self.assertTrue(any(('code_lifecycle' == gid and 'lacks a --parent' in msg for gid, msg in failed)), failed)
			self.assertEqual([wt_viol], runner.value['blocked_hygiene_diagnostics']['code_lifecycle'])
	# @used-by :mod:`unittest`
	def test_04_real_issue_first_readcache_worktree_liveness_and_external_request_urls(self) -> None:
		from Df.Harness.Completion.BlockedReportScopeSpecification import BlockedReportScopeSpecification
		from Df.Harness.lib.blocked_report_ops import dfh_blocked_report_issues
		from agent_tools.path_registry import project_paths
		with tempfile.TemporaryDirectory() as td:
			proj = _seed_code_ws(Path(td).resolve())
			pp = project_paths(proj, exact_root=True)
			main_repo = (proj / 'code').resolve()
			wt_dir = (proj / '\ua616/data/worktrees/wt-blocked').resolve()
			u10 = 'https://github.com/acme/demo/issues/10'
			_seed_issue(proj, 11, state='open', parent_number=10)
			_seed_issue(proj, 20, state='open')
			report = _doc5_with_issue(u10)
			if_main = {'repos': {'acme/demo': {'repo_slug': 'acme/demo', 'repo_root': main_repo.as_posix()}}, 'verified': False, 'violations': ['EXEC-5 ISSUE-FIRST-GATE: Edited app.py in acme/demo before creating/fetching an open parent issue']}
			if_wt = {'repos': {'acme/demo': {'repo_slug': 'acme/demo', 'repo_root': wt_dir.as_posix()}}, 'verified': False, 'violations': ['EXEC-5 ISSUE-FIRST-GATE: Edited app.py in acme/demo before creating/fetching an open parent issue']}
			unpushed_main = f'EXEC-5 violation: commit abcdef123456 referencing {u10} in {main_repo.as_posix()} has not been pushed to upstream (run git push before df_github_issue.py close)'
			unpushed_wt = f'EXEC-5 violation: commit abcdef123456 referencing {u10} in {wt_dir.as_posix()} has not been pushed to upstream (run git push before df_github_issue.py close)'
			wt_new_file = f'Latest commit for new_mod.py in {wt_dir.as_posix()} does not reference a GitHub Issue URL'
			wt_tag = f'EXEC-5 / LINK-6 violation: commit abcdef123456 in {wt_dir.as_posix()} lacks a pushed daily tag (run harness.py repo-tag)'
			child_open = 'GitHub issue https://github.com/acme/demo/issues/11 remains open; close it via df_github_issue.py close after git push before answer-prepare'
			indep_open = 'GitHub issue https://github.com/acme/demo/issues/20 remains open; close it via df_github_issue.py close after git push before answer-prepare'
			blk, dfd = BlockedReportScopeSpecification.partition_hygiene_violations(proj, report, if_main, {'verified': False, 'violations': [unpushed_main, unpushed_wt, wt_new_file, wt_tag, child_open, indep_open]}, {'scopes': {}, 'verified': True, 'violations': []})
			self.assertEqual(if_main['violations'], blk['issue_first'])
			self.assertEqual([unpushed_main, indep_open], blk['code_lifecycle'])
			self.assertEqual([unpushed_wt, wt_new_file, wt_tag, child_open], dfd['code_lifecycle'])
			blk_wt, dfd_wt = BlockedReportScopeSpecification.partition_hygiene_violations(proj, report, if_wt, {'verified': True, 'violations': []}, {'scopes': {}, 'verified': True, 'violations': []})
			self.assertEqual([], blk_wt['issue_first'])
			self.assertEqual(if_wt['violations'], dfd_wt['issue_first'])
			turn_ext = {'requests': [{'text': 'Compare https://github.com/external/upstream/issues/999 and uncached https://github.com/acme/demo/issues/9999'}], 'issue_actions': []}
			self.assertEqual([], dfh_blocked_report_issues(pp, report, workflow_exists=False, is_finalized=False, turn=turn_ext, turn_state={}))
	# @used-by :mod:`unittest`
	def test_05_repo_local_evidence_global_isolation_and_uncommitted_files_msg(self) -> None:
		from Df.Harness.Completion.BlockedReportScopeSpecification import BlockedReportScopeSpecification
		from Df.Harness.lib.blocked_report_ops import dfh_blocked_report_issues
		from agent_tools.path_registry import project_paths
		with tempfile.TemporaryDirectory() as td:
			proj = _seed_code_ws(Path(td).resolve())
			pp = project_paths(proj, exact_root=True)
			main_repo = (proj / 'code').resolve()
			wt_dir = (proj / '\ua616/data/worktrees/wt-blocked').resolve()
			u10 = 'https://github.com/acme/demo/issues/10'
			report = _doc5_with_issue(u10)
			repo_ev = main_repo / '\ua616/KB/Evidence/GitHub/acme__demo'
			repo_ev.mkdir(parents=True, exist_ok=True)
			(repo_ev / 'issue-11.json').write_text(json.dumps({'number': 11, 'state': 'open', 'parent_number': 10, 'repo': 'acme/demo', 'html_url': 'https://github.com/acme/demo/issues/11', 'body': f'Parent: {u10}\n'}), encoding='utf-8')
			turn_global_ref = {'requests': [{'text': 'See https://github.com/dmitry-ai/harness/issues/734 for reference.'}], 'issue_actions': []}
			self.assertEqual([], dfh_blocked_report_issues(pp, report, workflow_exists=False, is_finalized=False, turn=turn_global_ref, turn_state={}))
			child_open = 'GitHub issue https://github.com/acme/demo/issues/11 remains open; close it via df_github_issue.py close after git push before answer-prepare'
			uncomm_main = f'EXEC-5 violation: uncommitted file(s) in {main_repo.as_posix()} still reference {u10}: app.py'
			uncomm_wt = f'EXEC-5 violation: uncommitted file(s) in {wt_dir.as_posix()} still reference {u10}: app.py'
			blk, dfd = BlockedReportScopeSpecification.partition_hygiene_violations(proj, report, {'repos': {}, 'verified': True, 'violations': []}, {'verified': False, 'violations': [child_open, uncomm_main, uncomm_wt]}, {'scopes': {}, 'verified': True, 'violations': []})
			self.assertEqual([uncomm_main], blk['code_lifecycle'])
			self.assertEqual([child_open, uncomm_wt], dfd['code_lifecycle'])
if '__main__' == __name__:
	unittest.main()