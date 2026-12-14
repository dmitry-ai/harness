# 2026-12-10 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-10 "Enforce cross-repository DOC-5 issue ownership and problem-metadata conversation binding": https://github.com/dmitry-ai/harness/issues/658
from __future__ import annotations
from contextlib import closing
from pathlib import Path
from unittest.mock import patch
import json
import sqlite3
import subprocess
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = WT_ROOT / 'scripts'
TESTS_DIR = WT_ROOT / 'tests'
for _p in (SCRIPTS_DIR, TESTS_DIR):
	if str(_p) not in sys.path:
		sys.path.insert(0, str(_p))
from Df.Harness.Grounding.DfAnalysisValidator import DfAnalysisValidator
from Df.Harness.Grounding.ProblemIssueSpecification import ProblemIssueSpecification
from Df.Harness.Meta.Blocks import Blocks
from Df.Harness.lib.issue_turn import dfh_workspace_repo_slugs
from agent_tools import metadata
from agent_tools.env_isolation_contracts import isolated_subprocess_env
from git_fixture_cache import run_harness_inprocess
# @used-by :meth:`CrossRepoNullIssueAndProblemMetadataCliTests.test_01_workspace_repo_slugs_resolves_nested_monorepo_subdirectory()`
# @used-by :meth:`CrossRepoNullIssueAndProblemMetadataCliTests.test_02_df_analysis_and_problem_spec_reject_null_issue_with_github_source_project_path()`
# @used-by :meth:`CrossRepoNullIssueAndProblemMetadataCliTests.test_03_builders_reject_no_issue_on_github_project_or_source_project()`
# @used-by :meth:`CrossRepoNullIssueAndProblemMetadataCliTests.test_05_f1_to_f4_verified_clean_relative_path_platform_and_non_file_uri_hardening()`
# @used-by :meth:`test_upwork_intake_and_blocked_report_e2e.UpworkIntakeAndBlockedReportE2ETests.test_03_adversarial_monorepo_null_issue_readonly_cid_and_triage_conflicts()`
def _init_gh_repo(repo_dir: Path, slug: str='acme/upwork-mono') -> Path:
	repo_dir.mkdir(parents=True, exist_ok=True)
	subprocess.run(['git', 'init', '-q', str(repo_dir)], check=True, stdin=subprocess.DEVNULL, capture_output=True, timeout=30)
	subprocess.run(['git', '-C', str(repo_dir), 'remote', 'add', 'origin', f'https://github.com/{slug}.git'], check=True, stdin=subprocess.DEVNULL, capture_output=True, timeout=30)
	return repo_dir
# 2026-12-14 "Implement typed epistemic and Pareto candidate admissibility core": https://github.com/dmitry-ai/harness/issues/720
# @used-by :meth:`CrossRepoNullIssueAndProblemMetadataCliTests.test_02_df_analysis_and_problem_spec_reject_null_issue_with_github_source_project_path()`
# @used-by :meth:`CrossRepoNullIssueAndProblemMetadataCliTests.test_05_f1_to_f4_verified_clean_relative_path_platform_and_non_file_uri_hardening()`
def _mixed_null_issue_md(source_project: dict) -> str:
	meta = json.dumps({'Time': '2026-12-10 03:00:00 UTC+3', 'Issue': None, 'Project': {'Name': 'Client', 'Path': 'C:/tmp/client'}, 'Source Project': source_project}, indent='\t')
	return (
		'# \U0001d678. \u0427\u0442\u043e \u0441\u0434\u0435\u043b\u0430\u043d\u043e\n\n\u041f\u0440\u043e\u0432\u0435\u0440\u043a\u0430 \u0437\u0430\u0432\u0435\u0440\u0448\u0435\u043d\u0430.  \n\n'
		'# \U0001d678\U0001d678. \u041d\u043e\u0432\u044b\u0435 \u043f\u0440\u043e\u0431\u043b\u0435\u043c\u044b\n\n## 1. \u0421\u0431\u043e\u0439\n\n### 1.1. \u041c\u0435\u0442\u0430\u0434\u0430\u043d\u043d\u044b\u0435\n\n'
		f'```json\n{meta}\n```\n\n'
		'### 1.2. \u041e\u043f\u0438\u0441\u0430\u043d\u0438\u0435\n\n`DOC-4 violation on line 4`.  \n\n'
		'### 1.3. \u041f\u0440\u0438\u0447\u0438\u043d\u044b\n\n'
		'#### 1.3.1. H-1: \u0413\u0435\u043d\u0435\u0440\u0430\u0442\u043e\u0440\n- \u0421\u0442\u0430\u0442\u0443\u0441: hypothesis  \n- \u0421\u0443\u0442\u044c: A ([log](https://example.com/1#a)).  \n- \u0414\u043e\u0432\u043e\u0434\u044b \u0437\u0430: B.  \n- \u0414\u043e\u0432\u043e\u0434\u044b \u043f\u0440\u043e\u0442\u0438\u0432: C.  \n- \u041f\u0440\u043e\u0432\u0435\u0440\u043a\u0430 \u0434\u043b\u044f \u0432\u0435\u0440\u0438\u0444\u0438\u043a\u0430\u0446\u0438\u0438: \u041f\u0440\u043e\u0432\u0435\u0440\u0438\u0442\u044c \u0432\u044b\u0432\u043e\u0434 \u0433\u0435\u043d\u0435\u0440\u0430\u0442\u043e\u0440\u0430.  \n- \u042d\u043a\u0441\u043f\u0435\u0440\u0442\u043d\u0430\u044f \u043f\u0440\u0430\u0432\u0434\u043e\u043f\u043e\u0434\u043e\u0431\u043d\u043e\u0441\u0442\u044c: 75%.  \n\n'
		'#### 1.3.2. H-2: \u041f\u0440\u0430\u0432\u043a\u0430\n- \u0421\u0442\u0430\u0442\u0443\u0441: unverified_check  \n- \u0421\u0443\u0442\u044c: D ([log](https://example.com/1#b)).  \n- \u0414\u043e\u0432\u043e\u0434\u044b \u0437\u0430: E.  \n- \u0414\u043e\u0432\u043e\u0434\u044b \u043f\u0440\u043e\u0442\u0438\u0432: F.  \n- \u041f\u0440\u043e\u0432\u0435\u0440\u043a\u0430 \u0434\u043b\u044f \u0432\u0435\u0440\u0438\u0444\u0438\u043a\u0430\u0446\u0438\u0438: \u0421\u0432\u0435\u0440\u0438\u0442\u044c \u0434\u0438\u0444\u0444 \u0444\u0430\u0439\u043b\u0430.  \n- \u042d\u043a\u0441\u043f\u0435\u0440\u0442\u043d\u0430\u044f \u043f\u0440\u0430\u0432\u0434\u043e\u043f\u043e\u0434\u043e\u0431\u043d\u043e\u0441\u0442\u044c: 20%.  \n\n'
		'### 1.4. \u0412\u0438\u043d\u043e\u0432\u043d\u0438\u043a\n\n\u041f\u0440\u043e\u043f\u0443\u0441\u043a \u0432 \u0442\u0435\u0441\u0442\u0430\u0445, \u0436\u0443\u0440\u043d\u0430\u043b \u0446\u0435\u043b.  \n\n'
		'### 1.5. \u0421\u043f\u043e\u0441\u043e\u0431\u044b\n\n'
		'#### 1.5.1. M-1: \u041f\u0430\u0442\u0447\n- \u0421\u0442\u0430\u0442\u0443\u0441: selected  \n- \u0420\u0435\u0436\u0438\u043c: single_canonical_fix  \n- \u0426\u0435\u043b\u0435\u0432\u0430\u044f \u043f\u0440\u0438\u0447\u0438\u043d\u0430: H-1, H-2  \n- \u041f\u043e\u0447\u0435\u043c\u0443 \u0431\u0435\u0437 \u0440\u0430\u0437\u0432\u0438\u043b\u043a\u0438: \u0415\u0434\u0438\u043d\u044b\u0439 \u0438\u043d\u0432\u0430\u0440\u0438\u0430\u043d\u0442 \u043e\u0434\u043d\u043e\u0432\u0440\u0435\u043c\u0435\u043d\u043d\u043e \u0437\u0430\u043a\u0440\u044b\u0432\u0430\u0435\u0442 \u043e\u0431\u0435 \u043f\u0440\u0438\u0447\u0438\u043d\u044b \u0431\u0435\u0437 \u043a\u043e\u043c\u043f\u0440\u043e\u043c\u0438\u0441\u0441\u043e\u0432.  \n- \u0421\u0443\u0442\u044c: G.  \n- \u0414\u043e\u0432\u043e\u0434\u044b \u0437\u0430: H.  \n- \u0414\u043e\u0432\u043e\u0434\u044b \u043f\u0440\u043e\u0442\u0438\u0432: I.  \n- \u041e\u0446\u0435\u043d\u043a\u0430: 90%.  \n\n'
		'### 1.6. \u041f\u043b\u0430\u043d\n\n\u0412\u044b\u043f\u043e\u043b\u043d\u0438\u0442\u044c M-1 \u0432 worktree \u0438 \u043f\u0440\u043e\u0433\u043d\u0430\u0442\u044c \u0442\u0435\u0441\u0442\u044b.  \n'
	)
class CrossRepoNullIssueAndProblemMetadataCliTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_workspace_repo_slugs_resolves_nested_monorepo_subdirectory(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			repo = _init_gh_repo(base / 'upwork-repo', 'acme/upwork-mono')
			nested = repo / 'proposals/daily/2026/12/09/1 - demo'
			nested.mkdir(parents=True)
			self.assertEqual({'acme/upwork-mono'}, dfh_workspace_repo_slugs(nested))
			self.assertTrue(ProblemIssueSpecification.has_github_repo(nested))
			non_gh = base / 'plain-local'
			non_gh.mkdir()
			self.assertEqual(set(), dfh_workspace_repo_slugs(non_gh))
	# @used-by :mod:`unittest`
	def test_02_df_analysis_and_problem_spec_reject_null_issue_with_github_source_project_path(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			client_ws = base / 'client-non-gh'
			client_ws.mkdir()
			src_repo = _init_gh_repo(base / 'harness-src', 'dmitry-ai/harness')
			bad_md = _mixed_null_issue_md({'Name': 'Harness', 'Path': src_repo.as_posix()})
			errs = DfAnalysisValidator(bad_md, mode='auto', turn_context={'root': client_ws}).validate(include_scatter_banner=False)
			self.assertTrue(any(('NULL_PROBLEM_ISSUE' in e for e in errs)), errs)
			legacy_md = _mixed_null_issue_md({'Name': 'Harness'})
			self.assertEqual([], DfAnalysisValidator(legacy_md, mode='auto', turn_context={'root': client_ws}).validate(include_scatter_banner=False))
			sp_errs = ProblemIssueSpecification([{'issue': None, 'source_project': {'Name': 'Harness', 'Path': src_repo.as_posix()}}], root=client_ws, schema_mode='problem').validate()
			self.assertTrue(any(('NULL_PROBLEM_ISSUE' in e for e in sp_errs)), sp_errs)
	# @used-by :mod:`unittest`
	def test_03_builders_reject_no_issue_on_github_project_or_source_project(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			repo = _init_gh_repo(base / 'upwork-repo', 'acme/upwork-mono')
			nested = repo / 'proposals/daily/2026/12/09/1 - demo'
			nested.mkdir(parents=True)
			non_gh = base / 'local-only'
			non_gh.mkdir()
			with patch('agent_tools.metadata._resolve_ag_paths_safe', return_value=None):
				with self.assertRaisesRegex(ValueError, 'NULL_PROBLEM_ISSUE'):
					metadata.build_problem_metadata(project_root=nested, allow_no_issue=True, env={})
				with self.assertRaisesRegex(ValueError, 'NULL_PROBLEM_ISSUE'):
					metadata.build_problem_metadata(project_root=non_gh, source_project_root=repo, allow_no_issue=True, env={})
				ok = metadata.build_problem_metadata(project_root=non_gh, allow_no_issue=True, env={})
				self.assertIsNone(ok['Issue'])
	# @used-by :mod:`unittest`
	def test_04_problem_metadata_cli_conversation_flag_and_launcher_title_filter(self) -> None:
		cid_ag = 'aaaaaaaa-bbbb-4ccc-8ddd-eeeeeeeeeee1'
		cid_cx = 'aaaaaaaa-bbbb-4ccc-8ddd-eeeeeeeeeee2'
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj, launcher = (base / 'client-proj', base / 'launcher-ws')
			(proj / '\ua616/data/turns').mkdir(parents=True)
			launcher.mkdir()
			self.assertIsNone(Blocks.summary_title_for_root({'title': '3', 'workspace_uris': json.dumps([launcher.as_uri()])}, proj))
			self.assertEqual('3', Blocks.summary_title_for_root({'title': '3', 'workspace_uris': json.dumps([proj.as_uri()])}, proj))
			self.assertEqual('Custom Chat', Blocks.summary_title_for_root({'title': 'Custom Chat', 'workspace_uris': json.dumps([launcher.as_uri()])}, proj))
			ag_be = base / 'ag_be'
			ag_be.mkdir()
			with closing(sqlite3.connect(ag_be / 'conversation_summaries.db')) as conn:
				conn.execute('CREATE TABLE conversation_summaries(conversation_id TEXT, title TEXT, project_id TEXT, parent_conversation_id TEXT, workspace_uris TEXT)')
				conn.execute('INSERT INTO conversation_summaries VALUES (?,?,?,?,?)', (cid_ag, '3', 'p-launch', '', json.dumps([launcher.as_uri()])))
				conn.commit()
			fake_ag = {'instance': 'A6', 'backend_dir': ag_be, 'brain_dir': ag_be / 'brain', 'conversations_db': ag_be / 'conversation_summaries.db', 'conversations_dir': ag_be / 'conversations', 'projects_dir': base / 'ag_projs'}
			with patch('agent_tools.metadata._resolve_ag_paths_safe', return_value=fake_ag):
				no_steps = metadata.build_problem_metadata(project_root=proj, allow_no_issue=True, env={}, conversation_id=cid_ag)
				self.assertNotIn('Journal', no_steps)
				self.assertEqual(cid_ag, no_steps['Trace']['Conversation ID'])
			(proj / '\ua616/data/turns/tk1.json').write_text(json.dumps({'key': 'tk1', 'status': 'open', 'platform': 'antigravity', 'conversation_id': cid_ag, 'reserved_journal_steps': [1]}), encoding='utf-8')
			with patch('agent_tools.metadata._resolve_ag_paths_safe', return_value=fake_ag):
				with_steps = metadata.build_problem_metadata(project_root=proj, allow_no_issue=True, env={}, conversation_id=cid_ag)
				self.assertEqual({'Step': 1, 'Conversation': '1'}, with_steps['Journal'])
			(proj / '\ua616/data/turns/tk2.json').write_text(json.dumps({'key': 'tk2', 'status': 'open', 'platform': 'codex', 'conversation_id': cid_cx}), encoding='utf-8')
			with patch('agent_tools.metadata._resolve_codex_paths_safe', return_value={'instance': 'C1', 'home': base / 'cx'}):
				cx_meta = metadata.build_problem_metadata(project_root=proj, allow_no_issue=True, env={}, conversation_id=cid_cx)
				self.assertEqual(cid_cx, cx_meta['Trace']['Conversation ID'])
				self.assertEqual('Codex', cx_meta['Agent']['System'])
			proc = run_harness_inprocess(('problem-metadata', str(proj), '--no-issue', '--conversation', cid_ag, '--format', 'json'), cwd=proj, env=isolated_subprocess_env())
			self.assertEqual(0, proc.returncode, proc.stderr or proc.stdout)
			self.assertEqual(cid_ag, json.loads(proc.stdout)['metadata']['Trace']['Conversation ID'])
	# @used-by :mod:`unittest`
	def test_05_f1_to_f4_verified_clean_relative_path_platform_and_non_file_uri_hardening(self) -> None:
		cid_a = '11111111-2222-4333-8444-555555555551'
		cid_b = '11111111-2222-4333-8444-555555555552'
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			repo = _init_gh_repo(base / 'gh-repo', 'dmitry-ai/harness')
			nested = repo / 'sub/proj'
			nested.mkdir(parents=True)
			non_gh = base / 'client-ws'
			non_gh.mkdir()
			with patch('agent_tools.metadata._resolve_ag_paths_safe', return_value=None):
				clean = metadata.build_problem_metadata(project_root=nested, allow_no_issue=True, verified_clean=True, env={})
				self.assertIsNone(clean['Issue'])
			cli_clean = run_harness_inprocess(('problem-metadata', str(nested), '--no-issue', '--verified-clean', '--format', 'json'), cwd=non_gh, env=isolated_subprocess_env())
			self.assertEqual(0, cli_clean.returncode, cli_clean.stderr or cli_clean.stdout)
			self.assertIsNone(json.loads(cli_clean.stdout)['metadata']['Issue'])
			self.assertEqual(set(), dfh_workspace_repo_slugs(123))
			self.assertEqual(set(), dfh_workspace_repo_slugs('N/A'))
			self.assertEqual(set(), dfh_workspace_repo_slugs('https://example.com/a:b'))
			for bad_p in (123, ['x'], 'N/A', 'local-client', 'https://example.com/a:b'):
				md = _mixed_null_issue_md({'Name': 'Ext', 'Path': bad_p})
				self.assertEqual([], DfAnalysisValidator(md, mode='auto', turn_context={'root': non_gh}).validate(include_scatter_banner=False))
			cx_env = Blocks.env_with_conversation({'CODEX_THREAD_ID': cid_a}, cid_b, non_gh)
			self.assertEqual(cid_b, cx_env['CODEX_THREAD_ID'])
			self.assertNotIn('ANTIGRAVITY_CONVERSATION_ID', cx_env)
			ag_env = Blocks.env_with_conversation({'ANTIGRAVITY_CONVERSATION_ID': cid_a, 'CODEX_HOME': str(base / 'cx')}, cid_b, non_gh)
			self.assertEqual(cid_b, ag_env['ANTIGRAVITY_CONVERSATION_ID'])
			self.assertNotIn('CODEX_THREAD_ID', ag_env)
			self.assertIsNone(Blocks.summary_title_for_root({'title': '3', 'workspace_uris': json.dumps(['vscode-remote://ssh+host/work', 'file:///Z:/bad\x00path'])}, non_gh))
if '__main__' == __name__:
	unittest.main()
