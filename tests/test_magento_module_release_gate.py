# 2026-12-16 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# "Implement MagentoModuleReleaseSpecification and Harness release validation gates":
# https://github.com/dmitry-ai/harness/issues/766
from __future__ import annotations
from pathlib import Path
import json
import os
import subprocess
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
from Df.Harness.Git.RepoGate import RepoGate
from Df.Harness.Issue.TurnAuditor import TurnAuditor
# @used-by :func:`_init_module_repo()`
# @used-by :meth:`MagentoModuleReleaseGateTests.test_02_evaluate_repo_rejects_unbumped_dirty_untagged_unpushed_and_draft_releases()`
# @used-by :meth:`MagentoModuleReleaseGateTests.test_03_turn_auditor_and_issue_close_verifier_enforce_release_lifecycle()`
# @used-by :meth:`MagentoModuleReleaseGateTests.test_05_doc_only_turn_does_not_require_release()`
def _commit_file(repo: Path, rel: str, content: str, msg: str, *, push: bool=True) -> str:
	p = repo / rel
	p.parent.mkdir(parents=True, exist_ok=True)
	p.write_text(content, encoding='utf-8')
	_git(repo, 'add', rel)
	_git(repo, 'commit', '--no-verify', '-m', msg)
	if push:
		_git(repo, 'push', '-u', 'origin', 'main')
	return _git(repo, 'rev-parse', 'HEAD')
# @used-by :func:`_commit_file()`
# @used-by :func:`_tag_and_push()`
# @used-by :meth:`MagentoModuleReleaseGateTests.test_02_evaluate_repo_rejects_unbumped_dirty_untagged_unpushed_and_draft_releases()`
# @used-by :meth:`MagentoModuleReleaseGateTests.test_07_gh_release_lookup_and_ls_remote_parser_coverage()`
def _git(repo: Path, *args: str) -> str:
	env = {**os.environ, 'GIT_OPTIONAL_LOCKS': '0'}
	proc = subprocess.run(['git', '--no-optional-locks', '-C', str(repo), *args], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', env=env, check=True, timeout=30)
	return proc.stdout.strip()
# @used-by :meth:`MagentoModuleReleaseGateTests.test_07_gh_release_lookup_and_ls_remote_parser_coverage()`
def _fake_net_subprocess(real_run, head_sha: str, release_payload: str | None, *, release_rc: int=0, release_err: str=''):
	# @used-by :func:`_fake_net_subprocess()`
	def _runner(cmd, *args, **kwargs):
		from types import SimpleNamespace
		if 'ls-remote' in cmd:
			out = f'deadbeef\trefs/tags/0.1.2\n{head_sha}\trefs/tags/0.1.2^{{}}\n'
			r = SimpleNamespace(returncode=0, stdout=out, stderr='')
		elif cmd and 'gh' == cmd[0]:
			r = SimpleNamespace(returncode=release_rc, stdout=release_payload or '', stderr=release_err)
		else:
			r = real_run(cmd, *args, **kwargs)
		return r
	return _runner
# @used-by :meth:`MagentoModuleReleaseGateTests.test_01_discover_modules_finds_direct_and_vendor_composer_magento2_modules()`
# @used-by :meth:`MagentoModuleReleaseGateTests.test_02_evaluate_repo_rejects_unbumped_dirty_untagged_unpushed_and_draft_releases()`
# @used-by :meth:`MagentoModuleReleaseGateTests.test_03_turn_auditor_and_issue_close_verifier_enforce_release_lifecycle()`
# @used-by :meth:`MagentoModuleReleaseGateTests.test_04_cli_magento_module_release_check_json_and_text_exit_codes()`
# @used-by :meth:`MagentoModuleReleaseGateTests.test_05_doc_only_turn_does_not_require_release()`
# @used-by :meth:`MagentoModuleReleaseGateTests.test_06_cli_handler_and_formatter_contract()`
# @used-by :meth:`MagentoModuleReleaseGateTests.test_07_gh_release_lookup_and_ls_remote_parser_coverage()`
def _init_module_repo(mod_dir: Path, bare_dir: Path, slug: str, pkg_name: str, version: str, *, pkg_type: str='magento2-module') -> None:
	mod_dir.mkdir(parents=True, exist_ok=True)
	subprocess.run(['git', 'init', '--bare', '-b', 'main', str(bare_dir)], stdin=subprocess.DEVNULL, capture_output=True, check=True, timeout=30)
	subprocess.run(['git', 'init', '-b', 'main', str(mod_dir)], stdin=subprocess.DEVNULL, capture_output=True, check=True, timeout=30)
	cfg = mod_dir / '.git/config'
	cfg.write_text(cfg.read_text(encoding='utf-8') + f'[user]\n\temail = test@example.com\n\tname = Test\n[remote "origin"]\n\turl = https://github.com/{slug}.git\n\tpushurl = {bare_dir.as_posix()}\n\tfetch = +refs/heads/*:refs/remotes/origin/*\n', encoding='utf-8')
	_commit_file(mod_dir, 'composer.json', json.dumps({'name': pkg_name, 'type': pkg_type, 'version': version}, indent=2) + '\n', version)
# @used-by :meth:`MagentoModuleReleaseGateTests.test_04_cli_magento_module_release_check_json_and_text_exit_codes()`
def _run_cli(*argv: str) -> subprocess.CompletedProcess:
	env = {**os.environ, 'GIT_OPTIONAL_LOCKS': '0', 'HARNESS_TEST_WORKTREE_ROOT': str(WT_ROOT)}
	return subprocess.run([sys.executable, str(SCRIPTS / 'harness.py'), *argv], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', env=env, check=False, timeout=30)
# @used-by :meth:`MagentoModuleReleaseGateTests.test_02_evaluate_repo_rejects_unbumped_dirty_untagged_unpushed_and_draft_releases()`
# @used-by :meth:`MagentoModuleReleaseGateTests.test_03_turn_auditor_and_issue_close_verifier_enforce_release_lifecycle()`
# @used-by :meth:`MagentoModuleReleaseGateTests.test_04_cli_magento_module_release_check_json_and_text_exit_codes()`
# @used-by :meth:`MagentoModuleReleaseGateTests.test_05_doc_only_turn_does_not_require_release()`
# @used-by :meth:`MagentoModuleReleaseGateTests.test_06_cli_handler_and_formatter_contract()`
# @used-by :meth:`MagentoModuleReleaseGateTests.test_07_gh_release_lookup_and_ls_remote_parser_coverage()`
def _tag_and_push(repo: Path, tag: str, *, annotated: bool=False, push: bool=True) -> None:
	_git(repo, 'tag', '-a', tag, '-m', tag) if annotated else _git(repo, 'tag', tag)
	if push:
		_git(repo, 'push', 'origin', f'refs/tags/{tag}')
# @used-by :meth:`MagentoModuleReleaseGateTests.test_03_turn_auditor_and_issue_close_verifier_enforce_release_lifecycle()`
# @used-by :meth:`MagentoModuleReleaseGateTests.test_05_doc_only_turn_does_not_require_release()`
def _write_issue_evidence(proj_root: Path, slug: str, num: int, state: str, *, code_repo: Path) -> None:
	repo_dir = slug.replace('/', '__')
	for base in (proj_root / '\ua616/KB/Evidence/GitHub' / repo_dir, code_repo / '\ua616/KB/Evidence/GitHub' / repo_dir):
		base.mkdir(parents=True, exist_ok=True)
		(base / f'issue-{num}.json').write_text(json.dumps({'number': num, 'state': state, 'html_url': f'https://github.com/{slug}/issues/{num}', 'title': 'Fix module', 'body': 'Fix\n'}), encoding='utf-8')
# @used-by :meth:`MagentoModuleReleaseGateTests.test_01_discover_modules_finds_direct_and_vendor_composer_magento2_modules()`
# @used-by :meth:`MagentoModuleReleaseGateTests.test_03_turn_auditor_and_issue_close_verifier_enforce_release_lifecycle()`
# @used-by :meth:`MagentoModuleReleaseGateTests.test_05_doc_only_turn_does_not_require_release()`
def _write_overlay(proj_root: Path, code_repos: list[Path]) -> None:
	ov = proj_root / '\ua616/paths.json'
	ov.parent.mkdir(parents=True, exist_ok=True)
	ov.write_text(json.dumps({'version': 1, 'fs_version': 2, 'profile': 'v2', 'code_repos': [r.as_posix() for r in code_repos]}), encoding='utf-8')
class MagentoModuleReleaseGateTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_discover_modules_finds_direct_and_vendor_composer_magento2_modules(self) -> None:
		from Df.Harness.Git.MagentoModuleReleaseSpecification import MagentoModuleReleaseSpecification
		with tempfile.TemporaryDirectory() as td:
			tmp = Path(td).resolve()
			proj, m_root = (tmp / 'proj', tmp / 'proj/site')
			m_root.mkdir(parents=True)
			(m_root / 'composer.json').write_text(json.dumps({'name': 'magento/project-community-edition', 'type': 'project'}), encoding='utf-8')
			_write_overlay(proj, [m_root])
			ngp, m2p, lib, ext = (m_root / 'vendor/ngp/core', m_root / 'vendor/mage2pro/core', m_root / 'vendor/acme/lib', m_root / 'vendor/thirdparty/mod')
			_init_module_repo(ngp, tmp / 'ngp.git', 'national-glass-partitions/core', 'ngp/core', '0.1.2')
			_init_module_repo(m2p, tmp / 'm2p.git', 'mage2pro/core', 'mage2pro/core', '11.5.8')
			_init_module_repo(lib, tmp / 'lib.git', 'acme/lib', 'acme/lib', '1.0.0', pkg_type='library')
			ext.mkdir(parents=True)
			(ext / 'composer.json').write_text(json.dumps({'name': 'thirdparty/mod', 'type': 'magento2-module', 'version': '2.0.0'}), encoding='utf-8')
			spec = MagentoModuleReleaseSpecification()
			self.assertEqual([m2p.resolve(), ngp.resolve()], spec.discover_modules(proj))
			self.assertEqual([ngp.resolve()], spec.discover_modules(proj, module_filters=('ngp/core',)))
	# @used-by :mod:`unittest`
	def test_02_evaluate_repo_rejects_unbumped_dirty_untagged_unpushed_and_draft_releases(self) -> None:
		from Df.Harness.Git.MagentoModuleReleaseSpecification import MagentoModuleReleaseSpecification
		with tempfile.TemporaryDirectory() as td:
			tmp, core = (Path(td).resolve(), Path(td).resolve() / 'core')
			_init_module_repo(core, tmp / 'core.git', 'national-glass-partitions/core', 'ngp/core', '0.1.2')
			_tag_and_push(core, '0.1.2')
			# 2026-12-17 "Encapsulate GitHub release publishing and block unsafe PowerShell 5.1 release calls": https://github.com/dmitry-ai/harness/issues/777
			rel_db: dict[tuple[str, str], dict] = {('national-glass-partitions/core', '0.1.2'): {'tag_name': '0.1.2', 'draft': False, 'prerelease': False, 'name': '', 'body': ''}}
			spec = MagentoModuleReleaseSpecification(release_lookup_fn=lambda slug, tag: rel_db.get((slug, tag)))
			self.assertTrue(spec.evaluate_repo(core)['released'])
			_commit_file(core, 'Plugin/Fix.php', '<?php // change\n', 'https://github.com/national-glass-partitions/core/issues/25')
			self.assertFalse(spec.evaluate_repo(core)['released'])
			(core / 'Plugin/Dirty.php').write_text('<?php // dirty\n', encoding='utf-8')
			self.assertFalse(spec.evaluate_repo(core)['working_tree_clean'])
			(core / 'Plugin/Dirty.php').unlink()
			_commit_file(core, 'composer.json', json.dumps({'name': 'ngp/core', 'type': 'magento2-module', 'version': '0.1.3'}) + '\n', 'https://github.com/national-glass-partitions/core/issues/25')
			self.assertFalse(spec.evaluate_repo(core)['head_tagged'])
			_tag_and_push(core, '0.1.3', push=False)
			self.assertFalse(spec.evaluate_repo(core)['tag_pushed'])
			_git(core, 'push', 'origin', 'refs/tags/0.1.3')
			self.assertFalse(spec.evaluate_repo(core)['github_release_verified'])
			rel_db[('national-glass-partitions/core', '0.1.3')] = {'tag_name': '0.1.3', 'draft': True}
			self.assertFalse(spec.evaluate_repo(core)['github_release_verified'])
			rel_db[('national-glass-partitions/core', '0.1.3')] = {'tag_name': '0.1.3', 'draft': False, 'prerelease': False, 'name': '', 'body': ''}
			self.assertTrue(spec.evaluate_repo(core)['released'])
	# @used-by :mod:`unittest`
	def test_03_turn_auditor_and_issue_close_verifier_enforce_release_lifecycle(self) -> None:
		from Df.Harness.Git.MagentoModuleReleaseSpecification import MagentoModuleReleaseSpecification
		with tempfile.TemporaryDirectory() as td:
			tmp, slug = (Path(td).resolve(), 'national-glass-partitions/core')
			proj, core = (tmp / 'proj', tmp / 'proj/vendor/ngp/core')
			_init_module_repo(core, tmp / 'core.git', slug, 'ngp/core', '0.1.2')
			_write_overlay(proj, [core])
			_tag_and_push(core, '0.1.2')
			rel_db: dict[tuple[str, str], dict] = {(slug, '0.1.2'): {'tag_name': '0.1.2', 'draft': False, 'prerelease': False, 'name': '', 'body': ''}}
			MagentoModuleReleaseSpecification.bind_runtime_hooks(release_lookup_fn=lambda s, t: rel_db.get((s, t)))
			try:
				_commit_file(core, 'Plugin/Fix.php', '<?php\n// fix\n', f'https://github.com/{slug}/issues/25')
				_tag_and_push(core, '2026-12-16')
				_write_issue_evidence(proj, slug, 25, 'closed', code_repo=core)
				turn = {'touched_files': [str(core / 'Plugin/Fix.php')], 'issue_actions': [{'url': f'https://github.com/{slug}/issues/25', 'repo': slug, 'number': 25, 'state': 'closed', 'last_action': 'close', 'actions': ['close']}]}
				self.assertFalse(TurnAuditor(proj, turn).audit()['verified'])
				with self.assertRaises(ValueError):
					RepoGate(core, strict=True).verify_issue_ready_for_close(slug, 25, project_root=proj)
				_commit_file(core, 'composer.json', json.dumps({'name': 'ngp/core', 'type': 'magento2-module', 'version': '0.1.3'}) + '\n', f'https://github.com/{slug}/issues/25')
				_tag_and_push(core, '0.1.3', annotated=True)
				rel_db[(slug, '0.1.3')] = {'tag_name': '0.1.3', 'draft': False, 'prerelease': False, 'name': '', 'body': ''}
				self.assertTrue(RepoGate(core, strict=True).verify_issue_ready_for_close(slug, 25, project_root=proj)['verified'])
				self.assertTrue(TurnAuditor(proj, turn).audit()['verified'])
			finally:
				MagentoModuleReleaseSpecification.bind_runtime_hooks(release_lookup_fn=None)
	# @used-by :mod:`unittest`
	def test_04_cli_magento_module_release_check_json_and_text_exit_codes(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			tmp, m_root = (Path(td).resolve(), Path(td).resolve() / 'magento')
			m_root.mkdir()
			(m_root / 'composer.json').write_text(json.dumps({'name': 'magento/project-community-edition', 'type': 'project'}), encoding='utf-8')
			core = m_root / 'vendor/ngp/core'
			_init_module_repo(core, tmp / 'core.git', 'national-glass-partitions/core', 'ngp/core', '0.1.2')
			fail_proc = _run_cli('magento-module-release-check', str(m_root), '--offline', '--format', 'json')
			self.assertEqual(2, fail_proc.returncode, fail_proc.stderr or fail_proc.stdout)
			self.assertEqual(1, json.loads(fail_proc.stdout)['unreleased_count'])
			_tag_and_push(core, '0.1.2')
			ok_proc = _run_cli('magento-module-release-check', str(m_root), '--offline', '--format', 'text')
			self.assertEqual(0, ok_proc.returncode, ok_proc.stderr or ok_proc.stdout)
			self.assertIn('ngp/core', ok_proc.stdout)
	# @used-by :mod:`unittest`
	def test_05_doc_only_turn_does_not_require_release(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			tmp, slug = (Path(td).resolve(), 'national-glass-partitions/core')
			proj, core = (tmp / 'proj', tmp / 'proj/vendor/ngp/core')
			_init_module_repo(core, tmp / 'core.git', slug, 'ngp/core', '0.1.2')
			_write_overlay(proj, [core])
			_tag_and_push(core, '0.1.2')
			_commit_file(core, 'README.md', '# Docs\n', f'https://github.com/{slug}/issues/26')
			_tag_and_push(core, '2026-12-16')
			_write_issue_evidence(proj, slug, 26, 'closed', code_repo=core)
			turn = {'touched_files': [str(core / 'README.md')], 'issue_actions': [{'url': f'https://github.com/{slug}/issues/26', 'repo': slug, 'number': 26, 'state': 'closed', 'last_action': 'close', 'actions': ['close']}]}
			self.assertTrue(TurnAuditor(proj, turn).audit()['verified'])
	# @used-by :mod:`unittest`
	def test_06_cli_handler_and_formatter_contract(self) -> None:
		from Df.Harness.lib.cli_registry_handlers import dfh_exec_magento_module_release_check, dfh_format_magento_module_release_check
		from types import SimpleNamespace
		with tempfile.TemporaryDirectory() as td:
			tmp, core = (Path(td).resolve(), Path(td).resolve() / 'core')
			_init_module_repo(core, tmp / 'core.git', 'national-glass-partitions/core', 'ngp/core', '0.1.2')
			_tag_and_push(core, '0.1.2')
			args_json = SimpleNamespace(target=core, module=(), offline=True, format='json')
			res = dfh_exec_magento_module_release_check(args_json)
			self.assertIsNone(dfh_format_magento_module_release_check(res, args_json))
			args_txt = SimpleNamespace(target=core, module=(), offline=True, format='text')
			self.assertIn('[OK] ngp/core v0.1.2', dfh_format_magento_module_release_check(res, args_txt) or '')
	# @used-by :mod:`unittest`
	def test_07_gh_release_lookup_and_ls_remote_parser_coverage(self) -> None:
		from Df.Harness.Git.MagentoModuleReleaseSpecification import MagentoModuleReleaseSpecification
		from unittest.mock import patch
		real_run = subprocess.run
		with tempfile.TemporaryDirectory() as td:
			tmp, core = (Path(td).resolve(), Path(td).resolve() / 'core')
			_init_module_repo(core, tmp / 'core.git', 'national-glass-partitions/core', 'ngp/core', '0.1.2')
			_tag_and_push(core, '0.1.2', annotated=True)
			head_sha = _git(core, 'rev-parse', 'HEAD')
			self.assertEqual('ngp/core', (MagentoModuleReleaseSpecification.read_composer_manifest(core) or {}).get('name'))
			(core / '.git/config').write_text('[core]\n\trepositoryformatversion = 0\n[remote "origin"]\n\turl = https://github.com/national-glass-partitions/core.git\n', encoding='utf-8')
			ok_fn = _fake_net_subprocess(real_run, head_sha, json.dumps({'tag_name': '0.1.2', 'draft': False, 'prerelease': False, 'name': '', 'body': ''}))
			with patch('Df.Harness.Git.MagentoModuleReleaseSpecification.subprocess.run', side_effect=ok_fn):
				self.assertTrue(MagentoModuleReleaseSpecification().evaluate_repo(core)['released'])
			err_fn = _fake_net_subprocess(real_run, head_sha, '', release_rc=1, release_err='HTTP 404 Not Found')
			with patch('Df.Harness.Git.MagentoModuleReleaseSpecification.subprocess.run', side_effect=err_fn):
				self.assertFalse(MagentoModuleReleaseSpecification().evaluate_repo(core)['released'])
if '__main__' == __name__:
	unittest.main()
