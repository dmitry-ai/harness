# 2026-12-17 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# "Encapsulate GitHub release publishing and block unsafe PowerShell 5.1 release calls":
# https://github.com/dmitry-ai/harness/issues/777
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from urllib.parse import unquote
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
from Df.Harness.Gate.ExternalWriteGate import ExternalWriteGate
from Df.Harness.Git.GitHubReleaseService import GitHubReleaseService
from Df.Harness.Git.MagentoModuleReleaseSpecification import MagentoModuleReleaseSpecification
# @used-by :func:`_init_repo()`
# @used-by :meth:`GitHubReleaseServiceTests.test_02_create_rejects_dirty_tree_or_remote_tag_sha_mismatch()`
# @used-by :meth:`GitHubReleaseServiceTests.test_08_non_magento_override_draft_encoding_and_evidence_raw()`
def _git(repo: Path, *args: str) -> str:
	env = {**os.environ, 'GIT_OPTIONAL_LOCKS': '0'}
	proc = subprocess.run(['git', '--no-optional-locks', '-C', str(repo), *args], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', env=env, check=True, timeout=30)
	return proc.stdout.strip()
# @used-by :meth:`GitHubReleaseServiceTests.test_01_create_verifies_tag_sends_utf8_json_and_persists_evidence()`
# @used-by :meth:`GitHubReleaseServiceTests.test_02_create_rejects_dirty_tree_or_remote_tag_sha_mismatch()`
# @used-by :meth:`GitHubReleaseServiceTests.test_05_release_specification_rejects_corrupt_metadata_and_prescribes_cli()`
# @used-by :meth:`GitHubReleaseServiceTests.test_08_non_magento_override_draft_encoding_and_evidence_raw()`
# @used-by :meth:`GitHubReleaseServiceTests.test_09_gate_persistent_flags_delete_asset_bindings_and_intent_liveness()`
# @used-by :meth:`GitHubReleaseServiceTests.test_10_strict_spec_identity_edit_hint_consume_and_mutual_exclusion()`
# @used-by :meth:`GitHubReleaseServiceTests.test_11_allowlist_upwork_entrypoint_var_path_and_intent_precision()`
# @used-by :meth:`GitHubReleaseServiceTests.test_13_v2_turns_dir_non_git_root_and_batch_spec_file_ownership()`
def _init_repo(mod_dir: Path, bare_dir: Path | None, slug: str, version: str, *, push_tag: bool=True, magento: bool=True) -> str:
	mod_dir.mkdir(parents=True, exist_ok=True)
	subprocess.run(['git', 'init', '-b', 'main', str(mod_dir)], stdin=subprocess.DEVNULL, capture_output=True, check=True, timeout=30)
	cfg = mod_dir / '.git/config'
	extra = '[user]\n\temail = test@example.com\n\tname = Test\n'
	if None is not bare_dir:
		subprocess.run(['git', 'init', '--bare', '-b', 'main', str(bare_dir)], stdin=subprocess.DEVNULL, capture_output=True, check=True, timeout=30)
		extra += f'[remote "origin"]\n\turl = https://github.com/{slug}.git\n\tpushurl = {bare_dir.as_posix()}\n\tfetch = +refs/heads/*:refs/remotes/origin/*\n'
	cfg.write_text(cfg.read_text(encoding='utf-8') + extra, encoding='utf-8')
	if magento:
		(mod_dir / 'composer.json').write_text(json.dumps({'name': 'ngp/core', 'type': 'magento2-module', 'version': version}, indent=2) + '\n', encoding='utf-8')
		_git(mod_dir, 'add', 'composer.json')
	else:
		(mod_dir / 'README.md').write_text('demo\n', encoding='utf-8')
		_git(mod_dir, 'add', 'README.md')
	_git(mod_dir, 'commit', '--no-verify', '-m', version)
	if None is not bare_dir:
		_git(mod_dir, 'push', '-u', 'origin', 'main')
	sha = _git(mod_dir, 'rev-parse', 'HEAD')
	if push_tag:
		_git(mod_dir, 'tag', version)
		if None is not bare_dir:
			_git(mod_dir, 'push', 'origin', f'refs/tags/{version}')
	return sha
# @used-by :meth:`GitHubReleaseServiceTests.test_01_create_verifies_tag_sends_utf8_json_and_persists_evidence()`
# @used-by :meth:`GitHubReleaseServiceTests.test_02_create_rejects_dirty_tree_or_remote_tag_sha_mismatch()`
# @used-by :meth:`GitHubReleaseServiceTests.test_03_edit_and_readback_mismatch_failure()`
# @used-by :meth:`GitHubReleaseServiceTests.test_08_non_magento_override_draft_encoding_and_evidence_raw()`
# @used-by :meth:`GitHubReleaseServiceTests.test_11_allowlist_upwork_entrypoint_var_path_and_intent_precision()`
def _make_fake_gh(state: dict[str, dict], calls: list[dict], *, corrupt_readback: bool=False):
	# @used-by :func:`_make_fake_gh()`
	def _run(argv: list[str], *, input_text: str | None=None) -> SimpleNamespace:
		calls.append({'argv': list(argv), 'input': input_text})
		if '--method' in argv:
			method = argv[argv.index('--method') + 1]
			endpoint = argv[argv.index('--method') + 2]
			payload = json.loads(input_text or '{}')
			if 'POST' == method:
				tname = payload['tag_name']
				rid = max((v.get('id', 100) for v in state.values()), default=100) + 1
				rec = {'assets': [], 'id': rid, 'node_id': f'RE_{rid}', 'url': f'https://api.github.com/repos/o/r/releases/{rid}', 'html_url': f'https://github.com/national-glass-partitions/core/releases/tag/{tname}', 'published_at': '2026-12-17T20:00:00Z', **payload}
				state[tname] = rec
				r = SimpleNamespace(returncode=0, stdout=json.dumps(rec), stderr='')
			else:
				rid = int(endpoint.rsplit('/', 1)[1])
				target = next((v for v in state.values() if rid == v['id']), None)
				if None is target:
					r = SimpleNamespace(returncode=1, stdout='', stderr='HTTP 404 Not Found')
				else:
					target.update(payload)
					r = SimpleNamespace(returncode=0, stdout=json.dumps(target), stderr='')
		else:
			ep = argv[-1]
			if '/releases?per_page=100' in ep:
				r = SimpleNamespace(returncode=0, stdout=json.dumps(list(state.values())), stderr='')
			else:
				if '/releases/tags/' in ep:
					tag = unquote(ep.split('/releases/tags/', 1)[1])
					cand = state.get(tag)
					found = cand if None is not cand and (not cand.get('draft')) else None
				else:
					rid = int(ep.rsplit('/', 1)[1])
					found = next((v for v in state.values() if rid == v.get('id')), None)
				if None is found:
					r = SimpleNamespace(returncode=1, stdout='', stderr='HTTP 404 Not Found')
				else:
					out = {**found, 'name': '--notes'} if corrupt_readback else dict(found)
					r = SimpleNamespace(returncode=0, stdout=json.dumps(out), stderr='')
		return r
	return _run
# @used-by :meth:`GitHubReleaseServiceTests.test_07_cross_shell_cli_contract_preserves_empty_name_and_body()`
def _shell_invocations(cmd_str: str) -> list[tuple[str, list[str]]]:
	shells: list[tuple[str, list[str]]] = []
	if 'nt' == os.name:
		sys_root = Path(os.environ.get('SystemRoot', r'C:\Windows'))
		ps51 = sys_root / 'System32/WindowsPowerShell/v1.0/powershell.exe'
		if ps51.is_file():
			shells.append(('ps51', [str(ps51), '-NoProfile', '-NonInteractive', '-Command', f'& {cmd_str}']))
		pwsh = Path(os.environ.get('ProgramFiles', r'C:\Program Files')) / 'PowerShell/7/pwsh.exe'
		if not pwsh.is_file():
			pwsh = Path(os.environ.get('LOCALAPPDATA', '')) / 'Microsoft/WindowsApps/pwsh.exe'
		if pwsh.is_file():
			shells.append(('pwsh', [str(pwsh), '-NoProfile', '-NonInteractive', '-Command', f'& {cmd_str}']))
		bash = Path('C:/tools/cygwin/bin/bash.exe')
		if bash.is_file():
			shells.append(('bash', [str(bash), '-lc', cmd_str]))
	return shells
# @used-by :meth:`GitHubReleaseServiceTests.test_07_cross_shell_cli_contract_preserves_empty_name_and_body()`
def _write_gh_stub(bin_dir: Path) -> None:
	bin_dir.mkdir(parents=True, exist_ok=True)
	stub_py = bin_dir / 'gh_stub.py'
	code = '\n'.join((
		'import json, pathlib, sys',
		'args = sys.argv[1:]',
		'p = pathlib.Path(sys.argv[0]).parent.parent / "gh_stdin.json"',
		'base = {"id": 9, "html_url": "https://github.com/o/r/releases/tag/1.0.0", "published_at": "2026-12-17T00:00:00Z"}',
		'if "--method" in args:',
		'\tdata = sys.stdin.read()',
		'\tp.write_text(data, encoding="utf-8")',
		'\tpay = json.loads(data)',
		'else:',
		'\tpay = json.loads(p.read_text(encoding="utf-8")) if p.is_file() else {"tag_name": "1.0.0", "name": "--notes", "body": None, "draft": False, "prerelease": False}',
		'print(json.dumps({**base, **pay}))',
	)) + '\n'
	stub_py.write_text(code, encoding='utf-8')
	(bin_dir / 'gh.cmd').write_text(f'@echo off\r\n"{sys.executable}" "{stub_py}" %*\r\n', encoding='utf-8')
	(bin_dir / 'gh').write_text(f'#!/bin/sh\nexec "{Path(sys.executable).as_posix()}" "{stub_py.as_posix()}" "$@"\n', encoding='utf-8')
class GitHubReleaseServiceTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_create_verifies_tag_sends_utf8_json_and_persists_evidence(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			tmp = Path(td).resolve()
			proj, core = (tmp / 'proj', tmp / 'core')
			(proj / '\ua616/data').mkdir(parents=True)
			sha = _init_repo(core, tmp / 'core.git', 'national-glass-partitions/core', '0.1.7')
			state, calls = ({}, [])
			res = GitHubReleaseService(gh_runner=_make_fake_gh(state, calls)).create(repo_root=core, project_root=proj)
			self.assertTrue(res['ok'])
			self.assertTrue(res['verified'])
			self.assertEqual(('0.1.7', '', ''), (res['tag_name'], res['name'], res['body']))
			self.assertEqual(sha, json.loads(calls[0]['input'])['target_commitish'])
			self.assertIn('--input', calls[0]['argv'])
			ev_file = proj / '\ua616/KB/Evidence/GitHub/national-glass-partitions__core/release-0.1.7.json'
			ev = json.loads(ev_file.read_text(encoding='utf-8'))
			self.assertEqual({'id': 101, 'tag_name': '0.1.7', 'name': '', 'body': '', 'draft': False, 'prerelease': False}, {k: ev[k] for k in ('id', 'tag_name', 'name', 'body', 'draft', 'prerelease')})
	# @used-by :mod:`unittest`
	def test_02_create_rejects_dirty_tree_or_remote_tag_sha_mismatch(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			tmp = Path(td).resolve()
			core = tmp / 'core'
			_init_repo(core, tmp / 'core.git', 'national-glass-partitions/core', '0.1.7', push_tag=False)
			svc = GitHubReleaseService(gh_runner=_make_fake_gh({}, []))
			with self.assertRaises(RuntimeError):
				svc.create(repo_root=core)
			_git(core, 'tag', '0.1.7')
			_git(core, 'push', 'origin', 'refs/tags/0.1.7')
			(core / 'dirty.txt').write_text('x', encoding='utf-8')
			with self.assertRaises(RuntimeError):
				svc.create(repo_root=core)
			(core / 'dirty.txt').unlink()
			(core / 'composer.json').write_text(json.dumps({'name': 'ngp/core', 'type': 'magento2-module', 'version': '0.1.7', 'extra': {}}) + '\n', encoding='utf-8')
			_git(core, 'add', 'composer.json')
			_git(core, 'commit', '--no-verify', '-m', 'advance')
			with self.assertRaises(RuntimeError):
				svc.create(repo_root=core)
	# @used-by :mod:`unittest`
	def test_03_edit_and_readback_mismatch_failure(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			proj = Path(td).resolve() / 'proj'
			(proj / '\ua616/data').mkdir(parents=True)
			state = {'0.1.4': {'id': 486686469, 'tag_name': '0.1.4', 'name': '--notes', 'body': None, 'draft': False, 'prerelease': False, 'html_url': 'https://github.com/national-glass-partitions/core/releases/tag/0.1.4', 'published_at': '2026-12-17T16:36:47Z'}}
			res = GitHubReleaseService(gh_runner=_make_fake_gh(state, [])).edit(repo='national-glass-partitions/core', tag='0.1.4', project_root=proj)
			self.assertTrue(res['verified'])
			self.assertEqual(('', ''), (state['0.1.4']['name'], state['0.1.4']['body']))
			with self.assertRaises(RuntimeError):
				GitHubReleaseService(gh_runner=_make_fake_gh(state, [], corrupt_readback=True)).edit(repo='national-glass-partitions/core', tag='0.1.4', project_root=proj)
			from Df.Harness.lib.cli_registry_handlers import dfh_exec_github_release
			self.assertTrue(callable(dfh_exec_github_release))
	# @used-by :mod:`unittest`
	def test_04_external_write_gate_blocks_gh_release_and_checks_scope2(self) -> None:
		gate = ExternalWriteGate()
		for sub in ('create', 'edit', 'delete', 'upload'):
			err = gate.check('run_command', {'CommandLine': f'gh release {sub} 0.1.7 --repo national-glass-partitions/core'})
			self.assertIn('github-release', err or '', f'expected deny for gh release {sub}')
		self.assertIsNone(gate.check('run_command', {'CommandLine': 'gh release view 0.1.7 --repo national-glass-partitions/core'}))
		self.assertIsNone(gate.check('run_command', {'CommandLine': 'gh release list --repo national-glass-partitions/core'}))
		with tempfile.TemporaryDirectory() as td:
			up = Path(td).resolve()
			(up / '\ua616/data/turns').mkdir(parents=True)
			(up / '\ua616/project.json').write_text('{"name":"demo"}', encoding='utf-8')
			# 2026-12-18 "Replace EXTERNAL_WRITE_INTENT_RE with RepoOwnershipSpecification and update EXEC-1/SCOPE-2 rules": https://github.com/dmitry-ai/harness/issues/784
			tfile = up / '\ua616/data/turns/t1.json'
			tfile.write_text(json.dumps({'status': 'open', 'requests': [{'text': 'Please review only.'}]}), encoding='utf-8')
			self.assertIsNotNone(gate.check('run_command', {'CommandLine': f'python harness.py github-release create --repo national-glass-partitions/core --tag 0.1.7 --project-root "{up.as_posix()}"'}))
			tfile.write_text(json.dumps({'status': 'open', 'github_issues': {'https://github.com/dmitry-ai/harness/issues/1': {'repo': 'dmitry-ai/harness', 'state': 'open'}}, 'requests': [{'text': 'Please review only.'}]}), encoding='utf-8')
			self.assertIsNotNone(gate.check('run_command', {'CommandLine': f'python harness.py github-release create --repo national-glass-partitions/core --tag 0.1.7 --project-root "{up.as_posix()}"'}))
			tfile.write_text(json.dumps({'status': 'open', 'github_issues': {'https://github.com/national-glass-partitions/core/issues/1': {'repo': 'national-glass-partitions/core', 'state': 'open'}}, 'requests': [{'text': 'Please review only.'}]}), encoding='utf-8')
			self.assertIsNone(gate.check('run_command', {'CommandLine': f'python harness.py github-release create --repo national-glass-partitions/core --tag 0.1.7 --project-root "{up.as_posix()}"'}))
	# @used-by :mod:`unittest`
	def test_05_release_specification_rejects_corrupt_metadata_and_prescribes_cli(self) -> None:
		for bad in (
			None,
			{'tag_name': '0.1.4', 'draft': True, 'prerelease': False, 'name': '', 'body': ''},
			{'tag_name': '0.1.4', 'draft': False, 'prerelease': True, 'name': '', 'body': ''},
			{'tag_name': 'v0.1.4', 'draft': False, 'prerelease': False, 'name': '', 'body': ''},
			{'tag_name': '0.1.4', 'draft': False, 'prerelease': False, 'name': '--notes', 'body': None},
			{'tag_name': '0.1.4', 'draft': False, 'prerelease': False, 'name': None, 'body': None},
			{'tag_name': '0.1.4', 'draft': False, 'prerelease': False, 'name': 'Release 0.1.4', 'body': ''},
			{'tag_name': '0.1.4', 'draft': False, 'prerelease': False, 'name': '', 'body': 'extra'},
		):
			self.assertIsNotNone(MagentoModuleReleaseSpecification.release_metadata_error(bad, '0.1.4'), repr(bad))
		self.assertIsNone(MagentoModuleReleaseSpecification.release_metadata_error({'tag_name': '0.1.4', 'draft': False, 'prerelease': False, 'name': '', 'body': ''}, '0.1.4'))
		with tempfile.TemporaryDirectory() as td:
			core = Path(td).resolve() / 'core'
			_init_repo(core, Path(td).resolve() / 'core.git', 'national-glass-partitions/core', '0.1.4', push_tag=False)
			msg = MagentoModuleReleaseSpecification(release_lookup_fn=lambda _s, _t: None).verify_release_error(core) or ''
			self.assertIn('github-release create', msg)
			self.assertNotIn('--title ""', msg)
	# @used-by :mod:`unittest`
	def test_06_no_raw_gh_release_empty_quote_templates_in_repo(self) -> None:
		pat = re.compile(r'gh\s+release\s+create[^\n]*--title\s+""')
		hits = [
			fp.relative_to(WT_ROOT).as_posix()
			for sub in ('scripts', 'rules', 'skills', 'references')
			if (WT_ROOT / sub).is_dir()
			for fp in (WT_ROOT / sub).rglob('*')
			if fp.is_file() and fp.suffix.lower() in ('.py', '.md') and pat.search(fp.read_text(encoding='utf-8', errors='ignore'))
		]
		self.assertEqual([], hits)
	# @used-by :mod:`unittest`
	def test_07_cross_shell_cli_contract_preserves_empty_name_and_body(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			tmp = Path(td).resolve()
			bin_dir, log_file, proj = (tmp / 'bin', tmp / 'gh_stdin.json', tmp / 'proj')
			_write_gh_stub(bin_dir)
			(proj / '\ua616/data').mkdir(parents=True)
			py_posix = Path(sys.executable).as_posix()
			cli_posix = (SCRIPTS / 'harness.py').as_posix()
			cmd_str = f'"{py_posix}" "{cli_posix}" github-release edit --repo o/r --tag 1.0.0 --project-root "{proj.as_posix()}"'
			old_path = os.environ.get('PATH', '')
			env = {**os.environ, 'PATH': f'{bin_dir}{os.pathsep}{old_path}', 'HARNESS_TEST_WORKTREE_ROOT': str(WT_ROOT), 'GIT_OPTIONAL_LOCKS': '0'}
			for label, argv in _shell_invocations(cmd_str):
				if log_file.is_file():
					log_file.unlink()
				proc = subprocess.run(argv, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', env=env, check=False, timeout=30)
				self.assertEqual(0, proc.returncode, f'{label}: {proc.stderr or proc.stdout}')
				sent = json.loads(log_file.read_text(encoding='utf-8'))
				self.assertEqual(('', ''), (sent['name'], sent['body']), label)
	# @used-by :mod:`unittest`
	def test_08_non_magento_override_draft_encoding_and_evidence_raw(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			tmp = Path(td).resolve()
			proj, core, plain, no_orig = (tmp / 'proj', tmp / 'core', tmp / 'plain', tmp / 'no_orig')
			(proj / '\ua616/data').mkdir(parents=True)
			_init_repo(core, tmp / 'core.git', 'national-glass-partitions/core', '0.1.7')
			state, calls = ({}, [])
			svc = GitHubReleaseService(gh_runner=_make_fake_gh(state, calls))
			with self.assertRaises(RuntimeError):
				svc.create(repo_root=core, repo='other/repo')
			with self.assertRaises(ValueError):
				svc.create(repo_root=core, title='Bad Title')
			_git(core, 'tag', '0.1.8')
			_git(core, 'push', 'origin', 'refs/tags/0.1.8')
			self.assertEqual('0.1.8', svc.create(repo_root=core, tag='0.1.8', project_root=proj)['tag_name'])
			_init_repo(plain, tmp / 'plain.git', 'o/plain', '1.0.0', magento=False)
			# 2026-12-25 "Reject wildcard RATCHET-OK targets and closed-turn receipts in RatchetGuard": https://github.com/dmitry-ai/harness/issues/926
			self.assertEqual('1.0.0', svc.create(repo_root=plain, tag='1.0.0', title='v1', project_root=proj)['tag_name'])
			_init_repo(no_orig, None, 'o/none', '1.0.0', magento=False)
			with self.assertRaises(RuntimeError):
				svc.create(repo_root=no_orig, repo='o/none', tag='1.0.0')
			with self.assertRaises(ValueError):
				svc.create(repo='bad slug/x/y', tag='1.0.0')
			created = svc.create(repo='o/r', tag='1.0.0+build.1', draft=True, project_root=proj)
			self.assertTrue(created['draft'])
			edited = svc.edit(repo='o/r', tag='1.0.0+build.1', draft=False, project_root=proj)
			self.assertFalse(edited['draft'])
			self.assertTrue(any(('1.0.0%2Bbuild.1' in c['argv'][-1] for c in calls)))
			ev = json.loads((proj / '\ua616/KB/Evidence/GitHub/national-glass-partitions__core/release-0.1.8.json').read_text(encoding='utf-8'))
			self.assertEqual('RE_101', ev['raw']['node_id'])
	# @used-by :mod:`unittest`
	def test_09_gate_persistent_flags_delete_asset_bindings_and_intent_liveness(self) -> None:
		gate = ExternalWriteGate()
		for cmd in ('gh release delete-asset 0.1.7 a.zip --repo o/r', 'gh release -R o/r create 0.1.7', 'gh release --repo o/r edit 0.1.7', 'gh -R o/r release create 0.1.7'):
			self.assertIn('github-release', gate.check('run_command', {'CommandLine': cmd}) or '', cmd)
		with tempfile.TemporaryDirectory() as td:
			up = Path(td).resolve()
			(up / '\ua616/data/turns').mkdir(parents=True)
			(up / '\ua616/project.json').write_text('{"name":"demo"}', encoding='utf-8')
			from Df.Harness.Path.Registry import Registry
			self.assertFalse(hasattr(ExternalWriteGate, 'EXTERNAL_WRITE_INTENT_RE'))
			raw_paths = json.loads((WT_ROOT / 'paths.json').read_text(encoding='utf-8'))
			self.assertIn('dmitry-ai', Registry(WT_ROOT / 'paths.json', raw_paths).owned_github_owners)
			# 2026-12-20 "Add df-windows to owned_github_owners in paths.json": https://github.com/dmitry-ai/harness/issues/786
			self.assertIn('df-windows', Registry(WT_ROOT / 'paths.json', raw_paths).owned_github_owners)
			self.assertIn('national-glass-partitions', Registry(WT_ROOT / 'paths.json', raw_paths).owned_github_owners)
			core_repo = up / 'core_repo'
			_init_repo(core_repo, up / 'core.git', 'national-glass-partitions/core', '0.1.7', push_tag=True)
			tfile = up / '\ua616/data/turns/t1.json'
			tfile.write_text(json.dumps({'status': 'open', 'requests': [{'text': '\u041a\u0430\u043a \u0443\u0431\u0440\u0430\u0442\u044c PowerShell 5.1?'}]}), encoding='utf-8')
			self.assertIsNone(gate.check('run_command', {'CommandLine': f'python df_github_issue.py create --repo dmitry-ai/harness --project-root "{up.as_posix()}"'}))
			self.assertIsNone(gate.check('run_command', {'CommandLine': f'python df_github_issue.py create --repo df-windows/tools --project-root "{up.as_posix()}"'}))
			self.assertIsNone(gate.check('run_command', {'CommandLine': f'python df_github_issue.py edit --repo national-glass-partitions/core 1 --project-root "{up.as_posix()}"'}))
			self.assertIsNotNone(gate.check('run_command', {'CommandLine': f'python df_github_issue.py create --repo someone-else/repo --project-root "{up.as_posix()}"'}))
			self.assertIsNotNone(gate.check('run_command', {'CommandLine': f'python df_github_issue.py create --project-root "{up.as_posix()}"'}))
			err = gate.check('run_command', {'CommandLine': f'$h = "C:/x/harness.py"; python $h github-release create --repo-root "{core_repo.as_posix()}" --project-root "{up.as_posix()}"'}) or ''
			self.assertIn('github-release', err)
			tfile.write_text(json.dumps({'status': 'open', 'github_issues': {'https://github.com/national-glass-partitions/core/issues/9': {'repo': 'national-glass-partitions/core', 'state': 'open'}}, 'requests': [{'text': '\u041a\u0430\u043a \u0443\u0431\u0440\u0430\u0442\u044c PowerShell 5.1?'}]}), encoding='utf-8')
			self.assertIsNone(gate.check('run_command', {'CommandLine': f'python harness.py github-release create --repo-root "{core_repo.as_posix()}" --project-root "{up.as_posix()}"'}))
	# @used-by :mod:`unittest`
	def test_10_strict_spec_identity_edit_hint_consume_and_mutual_exclusion(self) -> None:
		for bad in (
			{'tag_name': '0.1.4', 'draft': None, 'prerelease': False, 'name': '', 'body': ''},
			{'tag_name': '0.1.4', 'draft': False, 'name': '', 'body': ''},
			{'tag_name': ' 0.1.4 ', 'draft': False, 'prerelease': False, 'name': '', 'body': ''},
		):
			self.assertIsNotNone(MagentoModuleReleaseSpecification.release_metadata_error(bad, '0.1.4'), repr(bad))
		with tempfile.TemporaryDirectory() as td:
			tmp = Path(td).resolve()
			core, proj = (tmp / 'core', tmp / 'proj')
			scratch = proj / '\ua616/data/scratch'
			scratch.mkdir(parents=True)
			_init_repo(core, tmp / 'core.git', 'national-glass-partitions/core', '0.1.4', push_tag=True)
			msg_edit = MagentoModuleReleaseSpecification(release_lookup_fn=lambda _s, _t: {'tag_name': '0.1.4', 'draft': False, 'prerelease': False, 'name': '--notes', 'body': None}).verify_release_error(core) or ''
			self.assertIn('github-release edit', msg_edit)
			outside = tmp / 'README.md'
			outside.write_text('keep', encoding='utf-8')
			ns_out = SimpleNamespace(action='create', repo='o/r', tag='1.0.0', title=None, title_file=None, notes=None, notes_file=outside, draft=False, prerelease=False, project_root=proj, repo_root=None, consume_input=True)
			with self.assertRaises(ValueError):
				GitHubReleaseService.execute_cli(ns_out)
			self.assertTrue(outside.is_file())
			ns_both = SimpleNamespace(action='create', repo='o/r', tag='1.0.0', title='a', title_file=scratch / 't.md', notes=None, notes_file=None, draft=False, prerelease=False, project_root=proj, repo_root=None, consume_input=False)
			with self.assertRaises(ValueError):
				GitHubReleaseService.execute_cli(ns_both)
			note = scratch / 'n.md'
			note.write_text('hello', encoding='utf-8')
			ns_ok = SimpleNamespace(action='create', repo='o/r', tag='1.0.0', title=None, title_file=None, notes=None, notes_file=note, draft=False, prerelease=False, project_root=proj, repo_root=None, consume_input=True)
			with patch.object(GitHubReleaseService, 'create', return_value={'ok': True, 'verified': True}):
				GitHubReleaseService.execute_cli(ns_ok)
			self.assertFalse(note.exists())
			note_mod = scratch / 'nm.md'
			note_mod.write_text('orig', encoding='utf-8')
			ns_mod = SimpleNamespace(action='create', repo='o/r', tag='1.0.0', title=None, title_file=None, notes=None, notes_file=note_mod, draft=False, prerelease=False, project_root=proj, repo_root=None, consume_input=True)
			with patch.object(GitHubReleaseService, 'create', side_effect=lambda **_kw: (note_mod.write_text('changed', encoding='utf-8'), {'ok': True, 'verified': True})[1]):
				GitHubReleaseService.execute_cli(ns_mod)
			self.assertEqual('changed', note_mod.read_text(encoding='utf-8'))
	# @used-by :mod:`unittest`
	def test_11_allowlist_upwork_entrypoint_var_path_and_intent_precision(self) -> None:
		gate = ExternalWriteGate()
		for bad_cmd in ('gh release new 0.1.7 --repo o/r', 'gh release --title x create 0.1.7', 'gh release -t x create 0.1.7', 'gh release -n x edit 0.1.7', 'gh release --target main create 0.1.7'):
			self.assertIn('github-release', gate.check('run_command', {'CommandLine': bad_cmd}) or '', bad_cmd)
		for ok_cmd in ('gh release download 0.1.7 --repo o/r', 'gh release -R o/r list', 'gh release view 0.1.7', 'gh release --help'):
			self.assertIsNone(gate.check('run_command', {'CommandLine': ok_cmd}), ok_cmd)
		with tempfile.TemporaryDirectory() as td:
			tmp = Path(td).resolve()
			up = tmp / 'up'
			(up / '\ua616/data/turns').mkdir(parents=True)
			(up / '\ua616/project.json').write_text('{"name":"demo"}', encoding='utf-8')
			# 2026-12-18 "Replace EXTERNAL_WRITE_INTENT_RE with RepoOwnershipSpecification and update EXEC-1/SCOPE-2 rules": https://github.com/dmitry-ai/harness/issues/784
			tfile = up / '\ua616/data/turns/t1.json'
			ro_prompt = 'Review the latest release notes and do not change anything.'
			tfile.write_text(json.dumps({'conversation_id': 'c1', 'status': 'open', 'requests': [{'text': ro_prompt}]}), encoding='utf-8')
			self.assertIsNotNone(gate.check('run_command', {'CommandLine': f'python upwork_project.py github-release create --repo national-glass-partitions/core --project-root "{up.as_posix()}"'}, {'conversationId': 'c1'}))
			self.assertIsNotNone(gate.check('run_command', {'CommandLine': f'$p = "{up.as_posix()}"; python harness.py github-release create --repo someone-else/repo --project-root $p'}, {'conversationId': 'c1'}))
			self.assertIsNone(gate.check('run_command', {'CommandLine': f'python harness.py github-release create --repo national-glass-partitions/core --project-root "{up.as_posix()}"'}, {'conversationId': 'c2'}))
			tfile.write_text(json.dumps({'conversation_id': 'c1', 'status': 'open', 'github_release_authorized': True, 'requests': [{'text': ro_prompt}]}), encoding='utf-8')
			self.assertIsNone(gate.check('run_command', {'CommandLine': f'python harness.py github-release create --repo national-glass-partitions/core --project-root "{up.as_posix()}"'}, {'conversationId': 'c1'}))
			self.assertIsNotNone(gate.check('run_command', {'CommandLine': f'python harness.py github-release create --repo someone-else/repo --project-root "{up.as_posix()}"'}, {'conversationId': 'c1'}))
			tfile.write_text(json.dumps({'conversation_id': 'c1', 'status': 'open', 'external_write_authorized_repos': ['someone-else/repo'], 'requests': [{'text': ro_prompt}]}), encoding='utf-8')
			self.assertIsNone(gate.check('run_command', {'CommandLine': f'python harness.py github-release create --repo someone-else/repo --project-root "{up.as_posix()}"'}, {'conversationId': 'c1'}))
			self.assertIsNotNone(gate.check('run_command', {'CommandLine': f'python harness.py github-release create --repo someone-else/other --project-root "{up.as_posix()}"'}, {'conversationId': 'c1'}))
			svc = GitHubReleaseService(gh_runner=_make_fake_gh({}, []))
			for bad_slug in ('../..', 'a/..', './b'):
				with self.assertRaises(ValueError):
					svc.create(repo=bad_slug, tag='1.0.0')
			core = tmp / 'core'
			_init_repo(core, tmp / 'core.git', 'o/core', '0.1.4', push_tag=True)
			msg_draft = MagentoModuleReleaseSpecification(release_lookup_fn=lambda _s, _t: {'tag_name': '0.1.4', 'draft': True, 'prerelease': False, 'name': '', 'body': 'does not exist'}).verify_release_error(core) or ''
			self.assertIn('github-release edit', msg_draft)
			self.assertNotIn('Bump "version"', msg_draft)
	# @used-by :mod:`unittest`
	def test_12_hoisted_gh_flags_cwd_multi_root_and_scoped_write_liveness(self) -> None:
		gate = ExternalWriteGate()
		for bad_cmd in ('gh --title x release create 0.1.7 --repo o/r', 'gh -t x release create 0.1.7 --repo o/r', 'gh --title x release new 0.1.7 --repo o/r', 'gh --notes x release edit 0.1.7 --repo o/r', 'gh --method POST api repos/o/r/releases', 'gh --title x issue create'):
			self.assertIsNotNone(gate.check('run_command', {'CommandLine': bad_cmd}), bad_cmd)
		for ok_cmd in ('gh --version', 'gh -h', 'gh --help', 'gh -R o/r release view 0.1.7', 'gh --hostname=github.com release list'):
			self.assertIsNone(gate.check('run_command', {'CommandLine': ok_cmd}), ok_cmd)
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			other, up = (base / 'other', base / 'up')
			for proj in (other, up):
				(proj / '\ua616/data/turns').mkdir(parents=True)
				(proj / '\ua616/project.json').write_text('{"name":"demo"}', encoding='utf-8')
			note = other / 'n.md'
			note.write_text('x', encoding='utf-8')
			tfile = up / '\ua616/data/turns/t1.json'
			tfile.write_text(json.dumps({'conversation_id': 'abc-123', 'status': 'open', 'requests': [{'text': 'Please review only.'}]}), encoding='utf-8')
			self.assertIsNotNone(gate.check('run_command', {'CommandLine': 'python harness.py github-release create --repo national-glass-partitions/core --project-root ./up'}, {'cwd': str(base), 'conversationId': 'abc-123'}))
			self.assertIsNotNone(gate.check('run_command', {'CommandLine': f'python harness.py github-release create --repo national-glass-partitions/core --project-root "{up.as_posix()}"'}, {'conversationId': 'ABC-123'}))
			self.assertIsNotNone(gate.check('run_command', {'CommandLine': f'python harness.py github-release create --repo national-glass-partitions/core --notes-file "{note.as_posix()}" --project-root "{up.as_posix()}"'}, {'sessionId': 'abc-123'}))
			self.assertIsNone(gate.check('run_command', {'CommandLine': f'python harness.py github-release create --repo national-glass-partitions/core --project-root "{up.as_posix()}"'}, {'session_id': 'other-session'}))
			self.assertIsNone(gate.check('run_command', {'CommandLine': f'python df_github_issue.py create --repo national-glass-partitions/core --project-root "{up.as_posix()}"'}, {'conversationId': 'abc-123'}))
			tfile.write_text(json.dumps({'conversation_id': 'abc-123', 'status': 'open', 'external_write_authorized': True, 'requests': [{'text': 'Analyze without edits.'}]}), encoding='utf-8')
			self.assertIsNone(gate.check('run_command', {'CommandLine': f'python harness.py github-release create --repo national-glass-partitions/core --project-root "{up.as_posix()}"'}, {'conversationId': 'abc-123'}))
			self.assertIsNotNone(gate.check('run_command', {'CommandLine': f'python df_github_issue.py create --repo foreign/repo --project-root "{up.as_posix()}"'}, {'conversationId': 'abc-123'}))
	# @used-by :mod:`unittest`
	def test_13_v2_turns_dir_non_git_root_and_batch_spec_file_ownership(self) -> None:
		gate = ExternalWriteGate()
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			v2 = base / 'v2_ws'
			v2_turns = v2 / '\ua616/data/turns'
			v2_turns.mkdir(parents=True)
			owned_git = v2 / 'owned_checkout'
			_init_repo(owned_git, base / 'owned.git', 'dmitry-ai/harness', '0.1.0', push_tag=False)
			(v2_turns / 't_v2.json').write_text(json.dumps({'conversation_id': 'v2-cid', 'status': 'open', 'external_write_authorized_repos': ['foreign/ok'], 'requests': [{'text': 'Diagnose.'}]}), encoding='utf-8')
			self.assertIsNone(gate.check('run_command', {'CommandLine': 'python df_github_issue.py create --repo foreign/ok'}, {'cwd': str(owned_git), 'conversationId': 'v2-cid'}))
			self.assertIsNotNone(gate.check('run_command', {'CommandLine': 'python harness.py github-release create --repo dmitry-ai/harness'}, {'cwd': str(owned_git), 'conversationId': 'v2-cid'}))
			non_git = base / 'plain_dir'
			non_git.mkdir()
			self.assertIsNotNone(gate.check('run_command', {'CommandLine': f'python df_github_issue.py create --repo-root "{non_git.as_posix()}"'}, {'cwd': str(owned_git), 'conversationId': 'v2-cid'}))
			self.assertIsNotNone(gate.check('run_command', {'CommandLine': 'python df_github_issue.py create --notes=https://github.com/dmitry-ai/harness'}, {'cwd': str(non_git), 'conversationId': 'v2-cid'}))
			batch_mixed = v2 / 'batch_mixed.json'
			batch_mixed.write_text(json.dumps([{'repo': 'dmitry-ai/harness', 'title': 'A'}, {'repo': 'foreign/denied', 'title': 'B'}]), encoding='utf-8')
			self.assertIsNotNone(gate.check('run_command', {'CommandLine': f'python df_github_issue.py batch-create --spec-file "{batch_mixed.as_posix()}"'}, {'cwd': str(owned_git), 'conversationId': 'v2-cid'}))
			self.assertIsNotNone(gate.check('run_command', {'CommandLine': f'python df_github_issue.py batch-create --repo dmitry-ai/harness --spec-file "{batch_mixed.as_posix()}"'}, {'cwd': str(owned_git), 'conversationId': 'v2-cid'}))
			self.assertIsNotNone(gate.check('run_command', {'CommandLine': f'python df_github_issue.py batch-create --repo dmitry-ai/harness -S{batch_mixed.as_posix()}'}, {'cwd': str(owned_git), 'conversationId': 'v2-cid'}))
			self.assertIsNotNone(gate.check('run_command', {'CommandLine': 'python df_github_issue.py create --repo dmitry-ai/harness --repo foreign/denied'}, {'cwd': str(owned_git), 'conversationId': 'v2-cid'}))
			batch_owned = v2 / 'batch_owned.json'
			batch_owned.write_text(json.dumps([{'repo': 'dmitry-ai/harness', 'title': 'A'}, {'repo': 'national-glass-partitions/core', 'title': 'B'}]), encoding='utf-8')
			self.assertIsNone(gate.check('run_command', {'CommandLine': f'python df_github_issue.py batch-create --spec-file "{batch_owned.as_posix()}"'}, {'cwd': str(non_git), 'conversationId': 'v2-cid'}))
if '__main__' == __name__:
	unittest.main()