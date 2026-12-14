# 2026-12-14 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-14 "Complete cross-repo arch Evaluator scoping and retire BoundWorkspaceResolver": https://github.com/dmitry-ai/harness/issues/725
from __future__ import annotations
from contextlib import closing
from pathlib import Path
from unittest.mock import patch
import hashlib
import importlib
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
_NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
_CONV_A = '11111111-1111-4111-8111-111111111111'
_CONV_B = '22222222-2222-4222-8222-222222222222'
_CONV_CHILD = '33333333-3333-4333-8333-333333333333'
_REV_ID = '44444444-4444-4444-8444-444444444444'
_REV_ID_2 = '55555555-5555-4555-8555-555555555555'
_H_ISSUE = 'https://github.com/dmitry-ai/harness/issues/709'
_AGENT_ENV_PFX = ('ANTIGRAVITY_', 'CODEX_', 'OPENCODE_', 'HARNESS_', 'UPWORK_')
# @used-by :meth:`ArchEvaluatorCrossRepoAndRetireBoundResolverTests.test_03_enforcement_empty_env_zero_sqlite_source_metadata_and_child_parent_chain()`
# @used-by :meth:`ArchEvaluatorCrossRepoAndRetireBoundResolverTests.test_05b_r1_f3_f4_f5_tempdir_db_isolation_opencode_multi_ide_and_overlay_cold_roundtrip()`
def _clean_env(extra: dict[str, str]) -> dict[str, str]:
	env = {k: v for k, v in os.environ.items() if not k.upper().startswith(_AGENT_ENV_PFX)}
	env.update(extra)
	return env
# @used-by :func:`_init_fixture()`
# @used-by :meth:`ArchEvaluatorCrossRepoAndRetireBoundResolverTests.test_05b_r1_f3_f4_f5_tempdir_db_isolation_opencode_multi_ide_and_overlay_cold_roundtrip()`
def _git(cwd: Path, *args: str) -> str:
	proc = subprocess.run(['git', '--no-optional-locks', '-C', str(cwd), *args], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=30, check=False, creationflags=_NO_WINDOW)
	if 0 != proc.returncode:
		raise AssertionError(f'git {args} failed: {proc.stdout}\n{proc.stderr}')
	return proc.stdout.strip()
# @used-by :meth:`ArchEvaluatorCrossRepoAndRetireBoundResolverTests.test_01_evaluator_unions_touched_repos_and_created_edited_turn_issues()`
# @used-by :meth:`ArchEvaluatorCrossRepoAndRetireBoundResolverTests.test_02_evaluator_tempdir_isolation_symlink_refusal_and_blocked_report_liveness()`
# @used-by :meth:`ArchEvaluatorCrossRepoAndRetireBoundResolverTests.test_03_enforcement_empty_env_zero_sqlite_source_metadata_and_child_parent_chain()`
# @used-by :meth:`ArchEvaluatorCrossRepoAndRetireBoundResolverTests.test_05a_r1_f1_f2_real_junction_index_refusal_and_real_producer_schemas()`
# @used-by :meth:`ArchEvaluatorCrossRepoAndRetireBoundResolverTests.test_05b_r1_f3_f4_f5_tempdir_db_isolation_opencode_multi_ide_and_overlay_cold_roundtrip()`
def _init_fixture(base: Path) -> tuple[Path, Path, Path, Path]:
	client = base / 'client_proj'
	client.mkdir(parents=True)
	h_root = base / 'harness_proj'
	h_code = h_root / '\u2c0f/\u227b/\u2655/\u26ef'
	h_code.mkdir(parents=True)
	_git(h_code, 'init', '-b', 'main')
	_git(h_code, 'config', 'user.email', 'test@example.com')
	_git(h_code, 'config', 'user.name', 'Test User')
	_git(h_code, 'remote', 'add', 'origin', 'https://github.com/dmitry-ai/harness.git')
	(h_code / 'rules').mkdir(parents=True)
	(h_code / 'rules/12-architecture.md').write_text('# Architecture\n', encoding='utf-8')
	(h_code / 'scripts').mkdir(parents=True)
	(h_code / 'scripts/mod_a.py').write_text('class OldMod:\n\tpass\n', encoding='utf-8', newline='\n')
	_git(h_code, 'add', '.')
	_git(h_code, 'commit', '-m', 'seed')
	h_wt = h_root / '\ua616/data/worktrees/fix-725'
	h_wt.parent.mkdir(parents=True, exist_ok=True)
	_git(h_code, 'worktree', 'add', '-b', 'task/fix-725', str(h_wt))
	(h_wt / 'scripts/mod_a.py').write_text('class SampleFacade:\n\tdef run(self) -> int:\n\t\treturn 1\n', encoding='utf-8', newline='\n')
	_git(h_wt, 'add', 'scripts/mod_a.py')
	return (client.resolve(), h_root.resolve(), h_code.resolve(), h_wt.resolve())
# @used-by :meth:`ArchEvaluatorCrossRepoAndRetireBoundResolverTests.test_02_evaluator_tempdir_isolation_symlink_refusal_and_blocked_report_liveness()`
# @used-by :meth:`ArchEvaluatorCrossRepoAndRetireBoundResolverTests.test_05a_r1_f1_f2_real_junction_index_refusal_and_real_producer_schemas()`
def _make_dir_link(link_path: Path, target_path: Path) -> None:
	try:
		os.symlink(target_path, link_path, target_is_directory=True)
	except OSError:
		proc = subprocess.run(['cmd', '/c', 'mklink', '/J', str(link_path), str(target_path)], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=30, check=False, creationflags=_NO_WINDOW)
		if 0 != proc.returncode:
			raise AssertionError(f'mklink /J failed: {proc.stdout}\n{proc.stderr}')
# @used-by :meth:`ArchEvaluatorCrossRepoAndRetireBoundResolverTests.test_01_evaluator_unions_touched_repos_and_created_edited_turn_issues()`
# @used-by :meth:`ArchEvaluatorCrossRepoAndRetireBoundResolverTests.test_02_evaluator_tempdir_isolation_symlink_refusal_and_blocked_report_liveness()`
# @used-by :meth:`ArchEvaluatorCrossRepoAndRetireBoundResolverTests.test_03_enforcement_empty_env_zero_sqlite_source_metadata_and_child_parent_chain()`
# @used-by :meth:`ArchEvaluatorCrossRepoAndRetireBoundResolverTests.test_05a_r1_f1_f2_real_junction_index_refusal_and_real_producer_schemas()`
# @used-by :meth:`ArchEvaluatorCrossRepoAndRetireBoundResolverTests.test_05b_r1_f3_f4_f5_tempdir_db_isolation_opencode_multi_ide_and_overlay_cold_roundtrip()`
def _record_verdict(session_root: Path, prep: dict, *, parent_id: str=_CONV_A, reviewer_id: str=_REV_ID, repo: Path | None=None, result: str='approved', findings: list[dict] | None=None) -> dict:
	from Df.Harness.Arch.ReviewStore import ReviewStore
	v = {'schema_version': 1, 'review_mode': 'falsifier', 'package': prep['package'], 'package_sha256': prep['package_sha256'], 'result': result, 'summary': f'Verdict {result}', 'pattern_checks': [{'pattern': 'Facade', 'category': 'Structural', 'participants_verified': 'approved' == result, 'overengineering_risk': 'low', 'outcome': 'grounded' if 'approved' == result else 'pattern_washing', 'evidence': 'Checked.'}], 'findings': [] if None is findings else findings}
	raw = json.dumps(v).encode('utf-8')
	return ReviewStore(session_root, auth_fn=lambda *a, **kw: {'final_response_sha256': hashlib.sha256(raw).hexdigest(), 'proof': 'ok'}).record_review(raw, parent_id=parent_id, reviewer_id=reviewer_id, repo=repo)
# @used-by :meth:`ArchEvaluatorCrossRepoAndRetireBoundResolverTests.test_01_evaluator_unions_touched_repos_and_created_edited_turn_issues()`
# @used-by :meth:`ArchEvaluatorCrossRepoAndRetireBoundResolverTests.test_02_evaluator_tempdir_isolation_symlink_refusal_and_blocked_report_liveness()`
# @used-by :meth:`ArchEvaluatorCrossRepoAndRetireBoundResolverTests.test_03_enforcement_empty_env_zero_sqlite_source_metadata_and_child_parent_chain()`
# @used-by :meth:`ArchEvaluatorCrossRepoAndRetireBoundResolverTests.test_05a_r1_f1_f2_real_junction_index_refusal_and_real_producer_schemas()`
# @used-by :meth:`ArchEvaluatorCrossRepoAndRetireBoundResolverTests.test_05b_r1_f3_f4_f5_tempdir_db_isolation_opencode_multi_ide_and_overlay_cold_roundtrip()`
def _spec() -> str:
	return '- **Pattern:** Facade\n- **Category:** Structural\n- **Intent:** Scope cross-repo evaluation.\n- **Participants:** `scripts/mod_a.py` (`SampleFacade`)\n- **Collaboration:** Delegates cleanly.\n- **Consequences:** Owner-scoped storage.\n'
class ArchEvaluatorCrossRepoAndRetireBoundResolverTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_evaluator_unions_touched_repos_and_created_edited_turn_issues(self) -> None:
		from Df.Harness.Arch.Evaluator import Evaluator
		from Df.Harness.Arch.RepoReceiptSpecification import RepoReceiptSpecification
		from Df.Harness.Arch.ReviewStore import ReviewStore
		with tempfile.TemporaryDirectory() as td:
			client, h_root, _, h_wt = _init_fixture(Path(td).resolve())
			f_open = [{'id': 'F-H1', 'violation_class': 'other', 'severity': 'significant', 'target': 'scripts/mod_a.py', 'description': 'Unresolved Harness defect.', 'status': 'open'}]
			with patch.object(RepoReceiptSpecification, 'harness_arch_root', return_value=h_root):
				prep = ReviewStore.prepare_package(client, _CONV_A, kind='code_diff', spec_text=_spec(), repo=h_wt, files=['scripts/mod_a.py'], issue_url=_H_ISSUE)
				_record_verdict(client, prep, parent_id=_CONV_A, result='needs_changes', findings=f_open)
				self.assertFalse((client / '\ua616').exists())
				ev = Evaluator()
				res_file = ev.evaluate_response(client, {'touched_files': [str(h_wt / 'scripts/mod_a.py')], 'conversation_id': _CONV_A}, 'Status update.  \n', conversation_id=_CONV_A)
				self.assertFalse(res_file['verified'])
				self.assertTrue(any(('F-H1' in v for v in res_file['violations'])), res_file)
				res_foreign = ev.evaluate_response(client, {'touched_files': [str(h_wt / 'scripts/mod_a.py')], 'conversation_id': _CONV_B}, 'Status update.  \n', conversation_id=_CONV_B)
				self.assertTrue(res_foreign['verified'], res_foreign)
				res_lc = ev.evaluate_response(client, {}, 'Status update.  \n', conversation_id=_CONV_A, turn_state={'conversation_id': _CONV_A, 'code_lifecycle_check': {'touched_repos': {str(h_wt): ['scripts/mod_a.py']}}})
				self.assertFalse(res_lc['verified'])
				res_create = ev.evaluate_response(client, {'issue_actions': [{'action': 'create', 'url': _H_ISSUE}]}, 'Status update.  \n', conversation_id=_CONV_A)
				self.assertFalse(res_create['verified'])
				res_edit = ev.evaluate_response(client, {}, 'Status update.  \n', conversation_id=_CONV_A, turn_state={'conversation_id': _CONV_A, 'github_issues': [{'actions': ['edit'], 'url': _H_ISSUE}]})
				self.assertFalse(res_edit['verified'])
				res_fetch = ev.evaluate_response(client, {'issue_actions': [{'action': 'fetch', 'url': _H_ISSUE}]}, 'Status update.  \n', conversation_id=_CONV_A)
				self.assertTrue(res_fetch['verified'], res_fetch)
	# @used-by :mod:`unittest`
	def test_02_evaluator_tempdir_isolation_symlink_refusal_and_blocked_report_liveness(self) -> None:
		from Df.Harness.Arch.Evaluator import Evaluator
		from Df.Harness.Arch.RepoReceiptSpecification import RepoReceiptSpecification
		from Df.Harness.Arch.ReviewStore import ReviewStore
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			client, h_root, _, h_wt = _init_fixture(base)
			f_open = [{'id': 'F-H2', 'violation_class': 'other', 'severity': 'significant', 'target': 'scripts/mod_a.py', 'description': 'Blocked report check.', 'status': 'open'}]
			with patch.object(RepoReceiptSpecification, 'harness_arch_root', return_value=h_root):
				prep = ReviewStore.prepare_package(client, _CONV_A, kind='code_diff', spec_text=_spec(), repo=h_wt, files=['scripts/mod_a.py'], issue_url=_H_ISSUE)
				_record_verdict(client, prep, parent_id=_CONV_A, result='needs_changes', findings=f_open)
				res_blk = Evaluator().evaluate_response(client, {'touched_files': [str(h_wt / 'scripts/mod_a.py')]}, 'Blocked report.  \n', blocked_report=True, conversation_id=_CONV_A)
				self.assertTrue(res_blk['verified'], res_blk)
				wt_link = base / 'wt_link'
				_make_dir_link(wt_link, h_wt)
				res_lnk = Evaluator().evaluate_response(client, {'touched_files': [str(wt_link / 'scripts/mod_a.py')]}, 'Status update.  \n', conversation_id=_CONV_A)
				self.assertTrue(res_lnk['verified'], res_lnk)
			res_host = Evaluator().evaluate_response(client, {'touched_files': ['C:/nonexistent-host-outside-temp/app.py']}, 'Status update.  \n', conversation_id=_CONV_A)
			self.assertTrue(res_host['verified'], res_host)
	# @used-by :mod:`unittest`
	def test_03_enforcement_empty_env_zero_sqlite_source_metadata_and_child_parent_chain(self) -> None:
		from Df.Harness.Arch.Enforcement import Enforcement
		from Df.Harness.Arch.RepoReceiptSpecification import RepoReceiptSpecification
		from Df.Harness.Arch.ReviewStore import ReviewStore
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			client, h_root, _, h_wt = _init_fixture(base)
			with patch.object(RepoReceiptSpecification, 'harness_arch_root', return_value=h_root):
				prep = ReviewStore.prepare_package(client, _CONV_A, kind='code_diff', spec_text=_spec(), repo=h_wt, files=['scripts/mod_a.py'], issue_url=_H_ISSUE)
				_record_verdict(client, prep, parent_id=_CONV_A, result='approved')
				with patch.dict(os.environ, _clean_env({}), clear=True), patch('sqlite3.connect', side_effect=AssertionError('Clean commit must not open SQLite')):
					self.assertEqual([], Enforcement().verify_staged(h_wt, ['scripts/mod_a.py'], use_index=True))
				f_open = [{'id': 'F-CHILD', 'violation_class': 'other', 'severity': 'significant', 'target': 'spec_text', 'description': 'Parent design finding.', 'status': 'open'}]
				prep_d = ReviewStore.prepare_package(client, _CONV_A, kind='design', spec_text=_spec() + 'Extra detail.\n', repo=h_wt, issue_url='https://github.com/dmitry-ai/harness/issues/799')
				_record_verdict(client, prep_d, parent_id=_CONV_A, reviewer_id=_REV_ID_2, result='needs_changes', findings=f_open)
				ag_be = base / 'ag_be'
				ag_be.mkdir()
				with closing(sqlite3.connect(ag_be / 'conversation_summaries.db')) as conn:
					conn.execute('CREATE TABLE conversation_summaries (conversation_id TEXT PRIMARY KEY, parent_conversation_id TEXT, workspace_uris TEXT)')
					conn.execute('INSERT INTO conversation_summaries VALUES (?, ?, ?)', (_CONV_CHILD, _CONV_A, json.dumps([client.as_uri()])))
					conn.commit()
				meta_child = json.dumps({'tool': {'conversationId': _CONV_CHILD, 'stepIndex': 3}})
				with patch.dict(os.environ, _clean_env({'ANTIGRAVITY_SOURCE_METADATA': meta_child, 'ANTIGRAVITY_APP_DATA_DIR': str(ag_be)}), clear=True):
					errs = Enforcement().verify_staged(h_wt, ['scripts/mod_a.py'], use_index=True)
				self.assertTrue(any(('F-CHILD' in e for e in errs)), errs)
				meta_other = json.dumps({'tool': {'conversationId': _CONV_B, 'stepIndex': 3}})
				with patch.dict(os.environ, _clean_env({'ANTIGRAVITY_SOURCE_METADATA': meta_other, 'ANTIGRAVITY_APP_DATA_DIR': str(ag_be)}), clear=True):
					self.assertEqual([], Enforcement().verify_staged(h_wt, ['scripts/mod_a.py'], use_index=True))
	# @used-by :mod:`unittest`
	def test_04_bound_workspace_resolver_and_env_conversation_id_are_retired(self) -> None:
		from Df.Harness.Arch.Enforcement import Enforcement
		self.assertFalse((WT_ROOT / 'scripts/Df/Harness/Arch/BoundWorkspaceResolver.py').exists())
		with self.assertRaises(ModuleNotFoundError):
			importlib.import_module('Df.Harness.Arch.BoundWorkspaceResolver')
		self.assertFalse(hasattr(Enforcement, '_Enforcement__env_conversation_id'))
	# @used-by :mod:`unittest`
	def test_05a_r1_f1_f2_real_junction_index_refusal_and_real_producer_schemas(self) -> None:
		from Df.Harness.Arch.Evaluator import Evaluator
		from Df.Harness.Arch.RepoReceiptSpecification import RepoReceiptSpecification
		from Df.Harness.Arch.ReviewStore import ReviewStore
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			client, h_root, _, h_wt = _init_fixture(base)
			f_open = [{'id': 'F-SCH', 'violation_class': 'other', 'severity': 'significant', 'target': 'scripts/mod_a.py', 'description': 'Schema finding.', 'status': 'open'}]
			with patch.object(RepoReceiptSpecification, 'harness_arch_root', return_value=h_root):
				prep = ReviewStore.prepare_package(client, _CONV_A, kind='code_diff', spec_text=_spec(), repo=h_wt, files=['scripts/mod_a.py'], issue_url=_H_ISSUE)
				_record_verdict(client, prep, parent_id=_CONV_A, result='needs_changes', findings=f_open)
				j_root = base / 'j_h_root'
				_make_dir_link(j_root, h_root)
				merged_j, roots_j = RepoReceiptSpecification().load_scoped_index(client, [j_root / '\ua616/data/arch-reviews/index.json'], extra_cross_roots=(j_root,))
				self.assertEqual([], merged_j['open_findings'])
				self.assertNotIn(h_root, roots_j)
				ev = Evaluator()
				res_if = ev.evaluate_response(client, {}, 'Done.  \n', conversation_id=_CONV_A, turn_state={'conversation_id': _CONV_A, 'issue_first_check': {'repos': {'dmitry-ai/harness': {'repo_slug': 'dmitry-ai/harness', 'repo_root': str(h_wt)}}}})
				self.assertFalse(res_if['verified'])
				res_tdd = ev.evaluate_response(client, {}, 'Done.  \n', conversation_id=_CONV_A, turn_state={'conversation_id': _CONV_A, 'tdd_check': {'scopes': {f'{h_wt}::wt:fix-725': {'status': 'green'}}}})
				self.assertFalse(res_tdd['verified'])
				res_ev1 = ev.evaluate_response(client, {'issue_first_events': [{'kind': 'code_write', 'repo_root': str(h_wt)}]}, 'Done.  \n', conversation_id=_CONV_A)
				self.assertFalse(res_ev1['verified'])
				res_ev2 = ev.evaluate_response(client, {'tdd_events': [{'kind': 'command', 'commit_scope': f'{h_wt}::wt:fix-725'}]}, 'Done.  \n', conversation_id=_CONV_A)
				self.assertFalse(res_ev2['verified'])
	# @used-by :mod:`unittest`
	def test_05b_r1_f3_f4_f5_tempdir_db_isolation_opencode_multi_ide_and_overlay_cold_roundtrip(self) -> None:
		from Df.Harness.Arch.Enforcement import Enforcement
		from Df.Harness.Arch.RepoOwnerResolver import RepoOwnerResolver
		from Df.Harness.Arch.ReviewStore import ReviewStore
		from Df.Harness.Issue.TurnScopeResolver import TurnScopeResolver
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			_, h_root, _, h_wt = _init_fixture(base)
			with patch.dict(os.environ, _clean_env({'CODEX_HOME': 'C:/host-outside-temp/.codex', 'CODEX_THREAD_ID': _CONV_A}), clear=True), patch.object(TurnScopeResolver, 'resolve_primary_cid', side_effect=AssertionError('Must not query host DB for tempdir repo')):
				self.assertEqual((_CONV_A,), Enforcement._Enforcement__resolve_commit_cids(None, repo_root=h_wt))
			oc_dir = base / 'oc_data'
			oc_dir.mkdir(parents=True)
			with closing(sqlite3.connect(oc_dir / 'opencode.db')) as conn:
				conn.execute('CREATE TABLE session_v2 (id TEXT PRIMARY KEY, parent_id TEXT, directory TEXT)')
				conn.execute('INSERT INTO session_v2 VALUES (?, ?, ?)', ('ses_par1', None, str(base)))
				conn.execute('INSERT INTO session_v2 VALUES (?, ?, ?)', ('ses_chd1', 'ses_par1', str(base)))
				conn.commit()
			multi_env = _clean_env({'CODEX_HOME': 'C:/host-outside-temp/.codex', 'ANTIGRAVITY_CONVERSATION_ID': _CONV_B, 'OPENCODE_DATA_DIR': str(oc_dir)})
			with patch.dict(os.environ, multi_env, clear=True):
				cids = Enforcement._Enforcement__resolve_commit_cids('ses_chd1', repo_root=h_wt)
			self.assertEqual(('ses_chd1', 'ses_par1'), cids)
			ext_repo = base / 'external_standalone_repo'
			ext_repo.mkdir()
			_git(ext_repo, 'init', '-b', 'main')
			_git(ext_repo, 'config', 'user.email', 'test@example.com')
			_git(ext_repo, 'config', 'user.name', 'Test User')
			_git(ext_repo, 'remote', 'add', 'origin', 'https://github.com/acme/ext.git')
			(ext_repo / 'rules').mkdir()
			(ext_repo / 'rules/12-architecture.md').write_text('# Arch\n', encoding='utf-8')
			(ext_repo / 'scripts').mkdir()
			(ext_repo / 'scripts/mod_a.py').write_text('class SampleFacade:\n\tdef run(self) -> int:\n\t\treturn 1\n', encoding='utf-8', newline='\n')
			_git(ext_repo, 'add', 'scripts/mod_a.py')
			owner_w = base / 'overlay_owner_w'
			(owner_w / '\ua616').mkdir(parents=True)
			with patch.object(RepoOwnerResolver, 'resolve_repo_owner', side_effect=lambda r, allow_registry_scan=False, standalone_fallback=True: owner_w if allow_registry_scan else None):
				prep_e = ReviewStore.prepare_package(base, _CONV_A, kind='code_diff', spec_text=_spec(), repo=ext_repo, files=['scripts/mod_a.py'], issue_url='https://github.com/acme/ext/issues/1')
				_record_verdict(base, prep_e, parent_id=_CONV_A, repo=ext_repo, result='approved')
				self.assertEqual([], Enforcement().verify_staged(ext_repo, ['scripts/mod_a.py'], use_index=True))
if '__main__' == __name__:
	unittest.main()
