# 2026-12-14 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-14 "Implement RepoOwnerResolver for arbitrary-depth repository owner resolution": https://github.com/dmitry-ai/harness/issues/715
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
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
# @used-by :func:`_init_repo()`
# @used-by :meth:`RepoOwnerResolverTests.test_02a_linked_worktrees_subdirs_and_foreign_worktree_dir()`
# @used-by :meth:`RepoOwnerResolverTests.test_02b_dual_nested_subproject_and_mock_worktree()`
# @used-by :meth:`RepoOwnerResolverTests.test_05_enforcement_worktree_policy_fresh_dual_repo_and_hotpath_budget()`
def _git(cwd: Path, *args: str) -> str:
	proc = subprocess.run(['git', '-C', str(cwd), *args], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=30, check=False, creationflags=_NO_WINDOW)
	if 0 != proc.returncode:
		raise AssertionError(f'git {args} failed: {proc.stdout}\n{proc.stderr}')
	return proc.stdout.strip()
# @used-by :meth:`RepoOwnerResolverTests.test_01_arbitrary_depth_owner_resolution_1_to_12_and_v2_topologies()`
# @used-by :meth:`RepoOwnerResolverTests.test_02a_linked_worktrees_subdirs_and_foreign_worktree_dir()`
# @used-by :meth:`RepoOwnerResolverTests.test_02b_dual_nested_subproject_and_mock_worktree()`
# @used-by :meth:`RepoOwnerResolverTests.test_04_registry_reverse_lookup_overrides_and_tempdir_isolation()`
# @used-by :meth:`RepoOwnerResolverTests.test_05_enforcement_worktree_policy_fresh_dual_repo_and_hotpath_budget()`
def _init_repo(repo: Path, remote_url: str='https://github.com/dmitry-ai/harness.git') -> Path:
	repo.mkdir(parents=True, exist_ok=True)
	_git(repo, 'init', '-b', 'main')
	_git(repo, 'config', 'user.email', 'test@example.com')
	_git(repo, 'config', 'user.name', 'Test User')
	_git(repo, 'remote', 'add', 'origin', remote_url)
	(repo / 'README.md').write_text('seed\n', encoding='utf-8')
	_git(repo, 'add', 'README.md')
	_git(repo, 'commit', '-m', 'seed')
	return repo.resolve()
class RepoOwnerResolverTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_arbitrary_depth_owner_resolution_1_to_12_and_v2_topologies(self) -> None:
		from Df.Harness.Arch.RepoOwnerResolver import RepoOwnerResolver
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj = base / 'deep_client'
			(proj / '\ua616').mkdir(parents=True)
			cur = proj
			for depth in range(1, 13):
				cur = cur / f'lvl{depth}'
				cur.mkdir(parents=True, exist_ok=True)
				self.assertEqual(proj, RepoOwnerResolver.resolve_repo_owner(cur))
			idea = base / 'IntelliJ_IDEA'
			idea_sub = _init_repo(idea / '\u2c0f/\u227b/\u2655/\u26ef/\U0001d40f', 'https://github.com/dmitry-ai/idea-plugin.git')
			self.assertEqual(idea, RepoOwnerResolver.resolve_repo_owner(idea_sub))
			(idea / '\ua616').mkdir(parents=True)
			self.assertEqual(idea, RepoOwnerResolver.resolve_repo_owner(idea_sub))
			ngp = base / 'client_multi'
			ngp_core = _init_repo(ngp / '\u2c0f/\u227b/\u2655/\u26ef/Nexcess/19432193/vendor/ngp/core', 'https://github.com/acme/ngp-core.git')
			self.assertEqual(ngp, RepoOwnerResolver.resolve_repo_owner(ngp_core))
			en_v2 = base / 'en_v2_proj'
			en_sub = _init_repo(en_v2 / 'Artifacts/\u227b/Deliverables/\u26ef/sub/pkg', 'https://github.com/acme/pkg.git')
			self.assertEqual(en_v2, RepoOwnerResolver.resolve_repo_owner(en_sub))
			dual = base / 'dual_proj'
			(dual / '_/\ua616').mkdir(parents=True)
			dual_code = _init_repo(dual / 'code', 'https://github.com/acme/dual.git')
			self.assertEqual(dual, RepoOwnerResolver.resolve_repo_owner(dual_code))
			self.assertEqual(dual, RepoOwnerResolver.resolve_repo_owner(dual / '_'))
			standalone = _init_repo(base / 'standalone_repo', 'https://github.com/acme/solo.git')
			self.assertEqual(standalone, RepoOwnerResolver.resolve_repo_owner(standalone))
			plain = base / 'plain_dir'
			plain.mkdir()
			self.assertIsNone(RepoOwnerResolver.resolve_repo_owner(plain))
	# @used-by :mod:`unittest`
	def test_02a_linked_worktrees_subdirs_and_foreign_worktree_dir(self) -> None:
		from Df.Harness.Arch.RepoOwnerResolver import RepoOwnerResolver
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			h_root = base / 'harness_proj'
			(h_root / '\ua616/data/worktrees').mkdir(parents=True)
			h_code = _init_repo(h_root / '\u2c0f/\u227b/\u2655/\u26ef')
			wt_own = h_root / '\ua616/data/worktrees/wt-own'
			_git(h_code, 'worktree', 'add', '-b', 'task/own', str(wt_own))
			self.assertEqual(h_code, RepoOwnerResolver.gitdir_main_repo(wt_own))
			self.assertEqual(h_root, RepoOwnerResolver.resolve_repo_owner(wt_own))
			client = base / 'client_proj'
			(client / '\ua616/data/worktrees').mkdir(parents=True)
			wt_foreign = client / '\ua616/data/worktrees/wt-foreign'
			_git(h_code, 'worktree', 'add', '-b', 'task/foreign', str(wt_foreign))
			wt_foreign_sub = wt_foreign / 'scripts/nested'
			wt_foreign_sub.mkdir(parents=True)
			self.assertEqual(h_root, RepoOwnerResolver.resolve_repo_owner(wt_foreign))
			self.assertEqual(h_root, RepoOwnerResolver.resolve_repo_owner(wt_foreign_sub))
			idea = base / 'idea_proj'
			idea_sub = _init_repo(idea / '\u2c0f/\u227b/\u2655/\u26ef/\U0001d40f', 'https://github.com/dmitry-ai/idea.git')
			wt_ext = base / 'external-wt-712'
			_git(idea_sub, 'worktree', 'add', '-b', 'task/ext-712', str(wt_ext))
			wt_ext_sub = wt_ext / 'src/deep'
			wt_ext_sub.mkdir(parents=True)
			self.assertEqual(idea, RepoOwnerResolver.resolve_repo_owner(wt_ext))
			self.assertEqual(idea, RepoOwnerResolver.resolve_repo_owner(wt_ext_sub))
	# @used-by :mod:`unittest`
	def test_02b_dual_nested_subproject_and_mock_worktree(self) -> None:
		from Df.Harness.Arch.RepoOwnerResolver import RepoOwnerResolver
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			dual = base / 'dual_proj'
			(dual / '_/\ua616/data/worktrees').mkdir(parents=True)
			dual_code = _init_repo(dual / 'code', 'https://github.com/acme/dual.git')
			wt_dual = dual / '_/\ua616/data/worktrees/wt-dual'
			_git(dual_code, 'worktree', 'add', '-b', 'task/dual', str(wt_dual))
			self.assertEqual(dual, RepoOwnerResolver.resolve_repo_owner(wt_dual))
			outer = base / 'outer_proj'
			(outer / '\ua616/data/worktrees').mkdir(parents=True)
			nested = outer / 'nested_sub'
			(nested / '\ua616').mkdir(parents=True)
			nested_code = _init_repo(nested / 'code', 'https://github.com/acme/nested.git')
			wt_nested = outer / '\ua616/data/worktrees/wt-nested'
			_git(nested_code, 'worktree', 'add', '-b', 'task/nested', str(wt_nested))
			self.assertEqual(nested, RepoOwnerResolver.resolve_repo_owner(wt_nested))
			mock_wt = outer / '\ua616/data/worktrees/mock-wt/sub'
			mock_wt.mkdir(parents=True)
			self.assertEqual(outer, RepoOwnerResolver.resolve_repo_owner(mock_wt))
	# @used-by :mod:`unittest`
	def test_03_gitdir_posix_host_paths_multiline_and_commondir_conformance(self) -> None:
		from Df.Harness.Arch.RepoOwnerResolver import RepoOwnerResolver
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj = base / 'posix_proj'
			(proj / '\ua616').mkdir(parents=True)
			main_repo = proj / 'repo'
			gdir = main_repo / '.git/worktrees/wt-msys'
			gdir.mkdir(parents=True)
			wt = base / 'wt-msys'
			wt.mkdir()
			gdir_posix = gdir.as_posix()
			msys_path = f'/{gdir_posix[0].lower()}{gdir_posix[2:]}' if 2 <= len(gdir_posix) and ':' == gdir_posix[1] else gdir_posix
			(wt / '.git').write_text(f'gitdir: {msys_path}\nextra_ignored_line\n', encoding='utf-8')
			self.assertEqual(main_repo, RepoOwnerResolver.gitdir_main_repo(wt))
			self.assertEqual(proj, RepoOwnerResolver.resolve_repo_owner(wt))
			bare_proj = base / 'bare_proj'
			(bare_proj / '\ua616').mkdir(parents=True)
			sep_git = bare_proj / 'repo.git'
			sep_wt_gdir = sep_git / 'worktrees/wt-bare'
			sep_wt_gdir.mkdir(parents=True)
			(sep_wt_gdir / 'commondir').write_text('../..\n', encoding='utf-8')
			wt_bare = base / 'wt-bare'
			wt_bare.mkdir()
			(wt_bare / '.git').write_text(f'gitdir: {sep_wt_gdir.as_posix()}\n', encoding='utf-8')
			self.assertEqual(sep_git, RepoOwnerResolver.gitdir_main_repo(wt_bare))
			self.assertEqual(bare_proj, RepoOwnerResolver.resolve_repo_owner(wt_bare))
	# @used-by :mod:`unittest`
	def test_04_registry_reverse_lookup_overrides_and_tempdir_isolation(self) -> None:
		from Df.Harness.Arch.RepoOwnerResolver import RepoOwnerResolver
		from Df.Harness.lib.path_state import OVERLAY_REVERSE_MAP
		from Df.Harness.lib.path_template import dfh_path_key
		from agent_tools.path_registry import clear_registry_cache
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj = base / 'owner_proj'
			(proj / '\ua616').mkdir(parents=True)
			outer_marker = base / 'outer_marker'
			(outer_marker / '\ua616').mkdir(parents=True)
			ext_repo = _init_repo(outer_marker / 'hosted_ext/ext_code', 'https://github.com/acme/ext.git')
			(proj / '\ua616/paths.json').write_text(json.dumps({'version': 1, 'code_repos': [ext_repo.as_posix()]}), encoding='utf-8')
			ws_ov_repo = _init_repo(outer_marker / 'override_ws', 'https://github.com/acme/ov.git')
			reg_data = json.loads((WT_ROOT / 'paths.json').read_text(encoding='utf-8-sig'))
			reg_data['project_overlays']['discovery_roots'] = [proj.as_posix()]
			reg_data['project_overlays']['discovery_globs'] = []
			reg_data['workspace_overrides'][ws_ov_repo.as_posix()] = {'tracked': True}
			reg_file = base / 'paths.json'
			reg_file.write_text(json.dumps(reg_data), encoding='utf-8')
			clear_registry_cache()
			try:
				with patch.dict(os.environ, {'HARNESS_PATHS_FILE': str(reg_file)}):
					clear_registry_cache()
					self.assertEqual(proj, RepoOwnerResolver.resolve_repo_owner(ext_repo, allow_registry_scan=True))
					self.assertEqual(ws_ov_repo, RepoOwnerResolver.resolve_repo_owner(ws_ov_repo, allow_registry_scan=True))
				OVERLAY_REVERSE_MAP[dfh_path_key(ext_repo)] = proj
				self.assertEqual(proj, RepoOwnerResolver.resolve_repo_owner(ext_repo, allow_registry_scan=False))
			finally:
				clear_registry_cache()
			solo = _init_repo(base / 'isolated_solo', 'https://github.com/acme/solo.git')
			self.assertEqual(solo, RepoOwnerResolver.resolve_repo_owner(solo))
	# @used-by :mod:`unittest`
	def test_05_enforcement_worktree_policy_fresh_dual_repo_and_hotpath_budget(self) -> None:
		from Df.Harness.Arch.Enforcement import Enforcement
		from Df.Harness.Arch.RepoOwnerResolver import RepoOwnerResolver
		from Df.Harness.Arch.WorktreeAuditPolicy import WorktreeAuditPolicy
		import Df.Harness.lib.path_discovery as path_discovery
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			idea = base / 'idea_712'
			(idea / '\ua616/data/arch-reviews').mkdir(parents=True)
			idea_sub = _init_repo(idea / '\u2c0f/\u227b/\u2655/\u26ef/\U0001d40f', 'https://github.com/dmitry-ai/idea.git')
			idea_wt = base / 'wt-idea-712'
			_git(idea_sub, 'worktree', 'add', '-b', 'task/idea-712', str(idea_wt))
			fresh_dual = base / 'fresh_dual_715'
			(fresh_dual / '_').mkdir(parents=True)
			dual_code = _init_repo(fresh_dual / 'code', 'https://github.com/acme/dual.git')
			dual_wt = base / 'wt-fresh-dual'
			_git(dual_code, 'worktree', 'add', '-b', 'task/fresh-dual', str(dual_wt))
			standalone = _init_repo(base / 'standalone_hot', 'https://github.com/acme/hot.git')
			with patch.object(sqlite3, 'connect', side_effect=AssertionError('SQLite must not be opened')), patch.object(path_discovery, 'dfh_refresh_known_overlay_links', side_effect=AssertionError('Hot path must not run overlay discovery scan')):
				idx_idea = Enforcement.arch_index_paths(idea_wt, None)
				self.assertIn(idea / '\ua616/data/arch-reviews/index.json', idx_idea)
				self.assertEqual(idea, WorktreeAuditPolicy.owning_project_root(idea_wt))
				self.assertTrue(RepoOwnerResolver.is_dual_repo_root(fresh_dual))
				self.assertEqual(fresh_dual / '_/\ua616/data/arch-reviews/worktree-edits', WorktreeAuditPolicy.tracker_path(dual_wt).parent)
				WorktreeAuditPolicy.record_allowed_worktree_edit(dual_wt, 'src/app.py')
				self.assertFalse((fresh_dual / '\ua616').exists())
				self.assertTrue(WorktreeAuditPolicy.tracker_path(dual_wt).is_file())
				dual_idx_file = fresh_dual / '_/\ua616/data/arch-reviews/index.json'
				dual_idx_file.parent.mkdir(parents=True, exist_ok=True)
				dual_idx_file.write_text(json.dumps({'schema_version': 1, 'approved_modules': {}, 'approved_subjects': {}, 'open_findings': []}), encoding='utf-8')
				idx_dual = Enforcement.arch_index_paths(dual_wt, None)
				self.assertIn(dual_idx_file, idx_dual)
				_, roots = Enforcement.load_merged_index(idx_dual)
				self.assertIn(fresh_dual, roots)
				self.assertNotIn(fresh_dual / '_', roots)
				self.assertEqual(fresh_dual, RepoOwnerResolver.root_from_index_path(dual_idx_file))
				idx_solo = Enforcement.arch_index_paths(standalone, None)
				self.assertIn(standalone / '\ua616/data/arch-reviews/index.json', idx_solo)
				self.assertEqual(standalone, WorktreeAuditPolicy.owning_project_root(standalone))
if '__main__' == __name__:
	unittest.main()
