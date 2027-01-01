# 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from urllib.error import HTTPError
from Df.Apps.Magento.ModuleRelease.ModuleReleaseSpecification import ModuleReleaseSpecification
from Df.Harness.Aspect.StageAdapter import StageAdapter
from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
from Df.Harness.Git.GitHubReleaseService import GitHubReleaseService
from Df.Harness.Issue.EvidenceWorkspace import EvidenceWorkspace
from Df.Harness.Issue.SessionDetector import SessionDetector
from Df.Harness.lib import cli_registry_defs
import argparse
import atexit
import io
import json
import shutil
import tempfile
import unittest
# 2026-12-31
# "Add transactional verify-before-tag release publishing and Packagist parity":
# https://github.com/dmitry-ai/harness/issues/1547
class T227(unittest.TestCase):
	_TMP = Path(tempfile.mkdtemp(prefix='df_t224_')).resolve()
	atexit.register(shutil.rmtree, _TMP, True)
	# 2026-12-31
	# "Add transactional verify-before-tag release publishing and Packagist parity":
	# https://github.com/dmitry-ai/harness/issues/1547
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		from Df.Apps.Magento.ModuleRelease.PackagistParitySpecification import PackagistParitySpecification
		s1, s2, s3 = ('1' * 40, '2' * 40, '3' * 40)
		entries = [
			{'name': 'mage2pro/core', 'source': {'reference': s2, 'type': 'git'}, 'version': '11.7.5'},
			{'dist': {'reference': s3}, 'source': {'reference': s1}, 'version': '11.7.4'},
			{'source': '__unset', 'version': '11.7.3'},
		]
		self.assertEqual({'11.7.3': s3, '11.7.4': s1, '11.7.5': s2}, PackagistParitySpecification.expand_p2_versions(entries))
		payload = json.dumps({'minified': 'composer/2.0', 'packages': {'mage2pro/core': entries}}).encode('utf-8')
		ok_open = lambda _req, **_k: io.BytesIO(payload)
		self.assertEqual({'11.7.3': s3, '11.7.4': s1, '11.7.5': s2}, PackagistParitySpecification.fetch_package_versions('mage2pro/core', opener=ok_open))
		err404 = lambda _req, **_k: (_ for _ in ()).throw(HTTPError('u', 404, 'Not Found', {}, None))
		err500 = lambda _req, **_k: (_ for _ in ()).throw(HTTPError('u', 500, 'Boom', {}, None))
		self.assertIsNone(PackagistParitySpecification.fetch_package_versions('mage2pro/newpkg', opener=err404))
		with self.assertRaisesRegex(RuntimeError, 'Packagist p2 lookup failed'):
			PackagistParitySpecification.fetch_package_versions('mage2pro/core', opener=err500)
		with self.assertRaises(ValueError):
			PackagistParitySpecification.fetch_package_versions('../bad')
	# 2026-12-31
	# "Add transactional verify-before-tag release publishing and Packagist parity":
	# https://github.com/dmitry-ai/harness/issues/1547
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		from Df.Apps.Magento.ModuleRelease.PackagistParitySpecification import PackagistParitySpecification
		a, b, c = ('a' * 40, 'b' * 40, 'c' * 40)
		self.assertEqual([], PackagistParitySpecification.check_parity('mage2pro/core', '11.7.5', b, {'local': {'11.7.5': b}, 'packagist': {'11.7.5': b}, 'remote': {'11.7.5': b}}))
		col = PackagistParitySpecification.check_parity('mage2pro/core', '11.7.4', b, {'local': {}, 'packagist': {'11.7.4': a}, 'remote': {}})
		self.assertTrue(col and any(('Packagist' in e and '11.7.4' in e for e in col)))
		drift = PackagistParitySpecification.check_parity('mage2pro/core', '11.7.4', b, {'local': {'11.7.4': b}, 'packagist': {'11.7.4': a}, 'remote': {'11.7.4': a}})
		self.assertTrue(any(('origin' in e or 'Packagist' in e for e in drift)))
		best = PackagistParitySpecification.max_cross_source_semver(b, ({'11.7.3': c}, {'11.7.4': a}, {'11.7.6': a}))
		self.assertEqual('11.7.6', best[1] if None is not best else None)
	# 2026-12-31
	# "Add transactional verify-before-tag release publishing and Packagist parity":
	# https://github.com/dmitry-ai/harness/issues/1547
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		a, b = ('a' * 40, 'b' * 40)
		mod = self._mk_mod('t3_mod', 'mage2pro/core', '11.7.5')
		fake_git = self._git_map({'for-each-ref': f'{a}\t\t11.7.4\n', 'merge-base': ('', 1), 'rev-list': f'{b}\n{a}\n', 'rev-parse': b, 'status': ''})
		opts = {'allow_missing_tag': True, 'check_github_release': False, 'check_packagist': True, 'require_branch_pushed': False}
		with patch('subprocess.run', side_effect=fake_git):
			ok = ModuleReleaseSpecification(packagist_lookup_fn=lambda _p: {'11.7.4': a}, remote_tags_fn=lambda _r: {'11.7.4': a}).evaluate_repo(mod, offline=False, check_version_digits=True, policy_opts=opts)
			col = ModuleReleaseSpecification(packagist_lookup_fn=lambda _p: {'11.7.5': a}, remote_tags_fn=lambda _r: {'11.7.4': a}).evaluate_repo(mod, offline=False, check_version_digits=True, policy_opts=opts)
			low = ModuleReleaseSpecification(packagist_lookup_fn=lambda _p: {'11.7.6': a}, remote_tags_fn=lambda _r: {'11.7.4': a}).evaluate_repo(mod, offline=False, check_version_digits=True, policy_opts=opts)
		self.assertTrue(ok['released'] and ok['packagist_verified'])
		self.assertTrue((not col['released']) and any(('Packagist' in e for e in col['errors'])))
		self.assertTrue((not low['released']) and any(('11.7.6' in e for e in low['errors'])))
		calls: list[str] = []
		bare = self._mk_mod('t3_bare', 'mage2pro/core', '11.7.5', origin=str(self._TMP))
		with patch('subprocess.run', side_effect=fake_git):
			off = ModuleReleaseSpecification(packagist_lookup_fn=lambda p: (calls.append(p), None)[1], remote_tags_fn=lambda _r: {'11.7.4': a}).evaluate_repo(mod, offline=True, policy_opts=opts)
			loc = ModuleReleaseSpecification(remote_tags_fn=lambda _r: {'11.7.4': a}).evaluate_repo(bare, offline=False, policy_opts=opts)
		self.assertEqual(([], None, None), (calls, off['packagist_verified'], loc['packagist_verified']))
	# 2026-12-31
	# "Add transactional verify-before-tag release publishing and Packagist parity":
	# https://github.com/dmitry-ai/harness/issues/1547
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		from Df.Harness.Git.ReleaseTagPublisher import ReleaseTagPublisher
		a, b = ('a' * 40, 'b' * 40)
		mod = self._mk_mod('t4_mod', 'mage2pro/core', '11.7.5')
		cmds: list[list[str]] = []
		# 2026-12-31 "Harden idempotent release retries in GitHubReleaseService":
		# https://github.com/dmitry-ai/harness/issues/1569
		fake_run = lambda argv, **_kw: (cmds.append(list(argv)), SimpleNamespace(returncode=1 if 'merge-base' in argv else 0, stderr='', stdout=b if 'rev-parse' in argv else ''))[1]
		with patch('Df.Harness.Git.ReleaseTagPublisher.SystemGitResolver.resolve', return_value='/usr/bin/git'):
			res = ReleaseTagPublisher(git_runner=fake_run).publish(mod, '11.7.5', head_sha=b, create_tag=True)
		writes = [c for c in cmds if any((k in c for k in ('push', 'tag')))]
		self.assertEqual((True, True, True), (res['branch_pushed'], res['tag_created'], res['tag_pushed']))
		self.assertEqual([['/usr/bin/git', '-C', str(mod), 'push', 'origin', 'HEAD'], ['/usr/bin/git', '-C', str(mod), 'tag', '11.7.5', b], ['/usr/bin/git', '-C', str(mod), 'push', 'origin', 'refs/tags/11.7.5']], writes)
		noop_fn = lambda argv, **_k: SimpleNamespace(returncode=0, stderr='', stdout=f'{b}\t\t11.7.5\n' if 'for-each-ref' in argv else f'{b}\trefs/tags/11.7.5\n')
		noop_res = ReleaseTagPublisher(git_runner=noop_fn).publish(mod, '11.7.5', head_sha=b, create_tag=True)
		self.assertEqual((False, False, False), (noop_res['branch_pushed'], noop_res['tag_created'], noop_res['tag_pushed']))
		with self.assertRaisesRegex(RuntimeError, 'not tagged'):
			ReleaseTagPublisher(git_runner=fake_run).publish(mod, '11.7.5', head_sha=b, create_tag=False)
		col_fn = lambda argv, **_k: SimpleNamespace(returncode=0, stderr='', stdout=f'{a}\t\t11.7.5\n' if 'for-each-ref' in argv else '')
		with self.assertRaisesRegex(RuntimeError, 'already exists'):
			ReleaseTagPublisher(git_runner=col_fn).publish(mod, '11.7.5', head_sha=b, create_tag=True)
	# 2026-12-31
	# "Add transactional verify-before-tag release publishing and Packagist parity":
	# https://github.com/dmitry-ai/harness/issues/1547
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		b = 'b' * 40
		mod = self._mk_mod('t5_mod', 'mage2pro/core', '11.7.5')
		unacc = self._run_fail_step3(mod, b, False)
		acc = self._run_fail_step3(mod, b, True)
		self.assertTrue(any((['tag', '-d', '11.7.5'] == c[-3:] for c in unacc)))
		self.assertFalse(any((['tag', '-d', '11.7.5'] == c[-3:] for c in acc)))
		probe_err = self._run_fail_step3(mod, b, 'probe_fail')
		self.assertFalse(any((['tag', '-d', '11.7.5'] == c[-3:] for c in probe_err)))
	# 2026-12-31
	# "Add transactional verify-before-tag release publishing and Packagist parity":
	# https://github.com/dmitry-ai/harness/issues/1547
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		from Df.Apps.Magento.ModuleRelease.PackagistParitySpecification import PackagistParitySpecification
		a, b = ('a' * 40, 'b' * 40)
		mod = self._mk_mod('t6_mod', 'mage2pro/core', '11.7.5')
		events: list[str] = []
		fake_pub = SimpleNamespace(inspect_tag_state=lambda _r, _t: {'head_sha': b, 'local_sha': None, 'remote_sha': None}, publish=lambda *_a, **_k: (events.append('publish'), {'branch_pushed': True, 'head_sha': b, 'tag_created': True, 'tag_pushed': True})[1])
		rel_json = json.dumps({'body': '', 'draft': False, 'html_url': 'https://github.com/mage2pro/core/releases/tag/11.7.5', 'id': 55, 'name': '', 'prerelease': False, 'tag_name': '11.7.5', 'target_commitish': b, 'url': 'https://api.github.com/repos/mage2pro/core/releases/55'})
		gh_fn = lambda argv, input_text=None: (events.append(f"gh:{argv[2] if 2 < len(argv) else 'GET'}"), SimpleNamespace(returncode=0, stderr='', stdout=rel_json))[1]
		svc = GitHubReleaseService(gh_runner=gh_fn).with_options(create_tag=True, offline=False, publisher=fake_pub)
		with patch('Df.Harness.Git.GitHubReleaseService.replace_bytes'), patch.object(SessionDetector, 'detect', return_value=('antigravity', '')), patch.object(EvidenceWorkspace, 'resolve_issue_targets', return_value=[(self._TMP / 'ev', 'project')]), patch.object(StageAdapter, 'resolve_live_policy', return_value=TurnAspectPolicy.empty()):
			with patch.object(ModuleReleaseSpecification, 'validate_github_release', side_effect=RuntimeError('receipt missing')), self.assertRaisesRegex(RuntimeError, 'receipt missing'):
				svc.create(repo_root=mod, project_root=self._TMP)
			self.assertEqual([], events)
			with patch.object(PackagistParitySpecification, 'fetch_package_versions', return_value={'11.7.4': a}), patch.object(ModuleReleaseSpecification, 'validate_github_release', side_effect=lambda *_a, **_k: events.append('validate')):
				res = svc.create(repo_root=mod, project_root=self._TMP)
		self.assertTrue(res['verified'] and ['validate', 'publish', 'gh:POST', 'gh:GET'] == events)
	# 2026-12-31
	# "Add transactional verify-before-tag release publishing and Packagist parity":
	# https://github.com/dmitry-ai/harness/issues/1547
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		sha = '43c7ee10c0c219d7bc0b1db357396a807642d1a3'
		cli_registry_defs.dfh_ensure_builtin_plugins('github-release')
		flags = {item[0] for item in cli_registry_defs.REGISTRY['github-release']['specs']}
		self.assertTrue({'--create-tag', '--no-create-tag', '--offline', '--target-commitish'}.issubset(flags))
		sent: list[dict] = []
		ok_rel = json.dumps({'body': '', 'draft': False, 'html_url': 'https://github.com/mage2pro/core/releases/tag/11.7.4', 'id': 504971588, 'name': '', 'prerelease': False, 'tag_name': '11.7.4', 'target_commitish': sha, 'url': 'https://api.github.com/repos/mage2pro/core/releases/504971588'})
		fake_gh = lambda _a, input_text=None: ((sent.append(json.loads(input_text)) if None is not input_text else None), SimpleNamespace(returncode=0, stderr='', stdout=ok_rel))[1]
		svc = GitHubReleaseService(gh_runner=fake_gh).with_options(target_commitish=sha)
		with patch('Df.Harness.Git.GitHubReleaseService.replace_bytes'), patch.object(SessionDetector, 'detect', return_value=('antigravity', '')), patch.object(EvidenceWorkspace, 'resolve_issue_targets', return_value=[(self._TMP / 'ev', 'project')]):
			res = svc.edit(repo='mage2pro/core', tag='11.7.4', project_root=self._TMP)
		self.assertEqual((True, sha), (res['verified'], sent[0].get('target_commitish')))
		bad_gh = lambda _a, input_text=None: SimpleNamespace(returncode=0, stderr='', stdout=json.dumps({'body': '', 'draft': False, 'id': 1, 'name': '', 'prerelease': False, 'tag_name': '11.7.4', 'target_commitish': '0' * 40}))
		with self.assertRaisesRegex(RuntimeError, 'target_commitish'):
			GitHubReleaseService(gh_runner=bad_gh).with_options(target_commitish=sha).edit(repo='mage2pro/core', tag='11.7.4', project_root=self._TMP)
		args = argparse.Namespace(action='edit', close_issue=False, consume_input=False, create_tag=False, draft=False, issue=None, notes='', notes_file=None, offline=True, prerelease=False, project_root=self._TMP, repo='mage2pro/core', repo_root=None, tag='11.7.4', target_commitish=sha, title='', title_file=None)
		with patch.object(GitHubReleaseService, 'edit', return_value={'ok': True, 'verified': True}) as m_ed:
			GitHubReleaseService.execute_cli(args)
		m_ed.assert_called_once()
	# 2026-12-31
	# "Add transactional verify-before-tag release publishing and Packagist parity":
	# https://github.com/dmitry-ai/harness/issues/1547
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		from Df.Harness.Git.ReleaseTagPublisher import ReleaseTagPublisher
		a, b, mod = ('a' * 40, 'b' * 40, self._mk_mod('t8_mod', 'mage2pro/core', '11.7.5'))
		ls_fail = self._git_map({'for-each-ref': f'{a}\t\t11.7.4\n', 'ls-remote': ('', 128), 'merge-base': ('', 1), 'rev-list': f'{b}\n{a}\n', 'rev-parse': b, 'status': ''})
		opts = {'allow_missing_tag': True, 'check_github_release': False, 'check_packagist': True, 'require_branch_pushed': False}
		with patch('subprocess.run', side_effect=ls_fail):
			fail_ls = ModuleReleaseSpecification(packagist_lookup_fn=lambda _p: {'11.7.4': a}).evaluate_repo(mod, offline=False, check_version_digits=True, policy_opts=opts)
		self.assertTrue((not fail_ls['released']) and any(('ls-remote' in e for e in fail_ls['errors'])))
		with self.assertRaisesRegex(RuntimeError, 'Unable to query origin tags'):
			ReleaseTagPublisher(git_runner=lambda av: SimpleNamespace(returncode=128 if 'ls-remote' in av else 0, stderr='net', stdout=b if 'rev-parse' in av else '')).inspect_tag_state(mod, '11.7.5')
		unp_cmds: list[list[str]] = []
		unp_fn = lambda av: (unp_cmds.append(list(av)), SimpleNamespace(returncode=1 if 'merge-base' in av else 0, stderr='', stdout=f'{b}\t\t11.7.5\n' if 'for-each-ref' in av else (f'{b}\trefs/tags/11.7.5\n' if 'ls-remote' in av else 'origin/master')))[1]
		res_unp = ReleaseTagPublisher(git_runner=unp_fn).publish(mod, '11.7.5', head_sha=b, create_tag=True)
		self.assertTrue(res_unp['branch_pushed'] and (not res_unp['tag_created']) and any((['push', 'origin', 'HEAD'] == c[-3:] for c in unp_cmds)))
		fake_pub = SimpleNamespace(inspect_tag_state=lambda _r, _t: {'head_sha': b, 'local_sha': None, 'remote_sha': None}, publish=lambda *_a, **_k: (_ for _ in ()).throw(AssertionError('no')))
		with patch.object(StageAdapter, 'resolve_live_policy', return_value=TurnAspectPolicy.empty()):
			with self.assertRaisesRegex(ValueError, 'target-commitish'):
				GitHubReleaseService(gh_runner=lambda *_a, **_k: None).with_options(create_tag=True, target_commitish=a, publisher=fake_pub).create(repo_root=mod, project_root=self._TMP)
			with self.assertRaisesRegex(RuntimeError, 'must match composer.json'):
				GitHubReleaseService(gh_runner=lambda *_a, **_k: None).with_options(create_tag=True, publisher=fake_pub).create(repo_root=mod, tag='11.7.6', project_root=self._TMP)
	# 2026-12-31
	# "Scope Packagist parity to public packages with non-blocking CDN warnings":
	# https://github.com/dmitry-ai/harness/issues/1564
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		from Df.Apps.Magento.ModuleRelease.PackagistParitySpecification import PackagistParitySpecification
		a, b = ('a' * 40, 'b' * 40)
		priv = self._mk_mod('t9_priv', 'ngp/core', '0.2.2', origin='https://github.com/national-glass-partitions/core.git')
		pub = self._mk_mod('t9_pub', 'mage2pro/core', '11.7.5')
		fake_priv = self._git_map({'for-each-ref': f'{b}\t\t0.2.2\n', 'merge-base': '', 'rev-list': f'{b}\n{a}\n', 'rev-parse': b, 'status': ''})
		fake_pub = self._git_map({'for-each-ref': f'{b}\t\t11.7.5\n{a}\t\t11.7.4\n', 'merge-base': '', 'rev-list': f'{b}\n{a}\n', 'rev-parse': b, 'status': ''})
		calls: list[str] = []
		opts = {'check_github_release': False}
		with patch('subprocess.run', side_effect=fake_priv):
			r_priv = ModuleReleaseSpecification(packagist_lookup_fn=lambda p: (calls.append(p), {'0.2.2': a})[1], remote_tags_fn=lambda _r: {'0.2.2': b}).evaluate_repo(priv, offline=False, policy_opts=opts)
		with patch('subprocess.run', side_effect=fake_pub):
			r_cdn = ModuleReleaseSpecification(packagist_lookup_fn=lambda _p: (_ for _ in ()).throw(RuntimeError('Packagist p2 lookup failed: HTTP 503')), remote_tags_fn=lambda _r: {'11.7.4': a, '11.7.5': b}).evaluate_repo(pub, offline=False, policy_opts=opts)
			t_cdn = ModuleReleaseSpecification(packagist_lookup_fn=lambda _p: (_ for _ in ()).throw(RuntimeError('Packagist p2 lookup failed: HTTP 503')), remote_tags_fn=lambda _r: {'11.7.4': a, '11.7.5': b}, release_lookup_fn=lambda _s, _t: {'body': '', 'draft': False, 'name': '', 'prerelease': False, 'tag_name': '11.7.5'}).evaluate_target(pub, offline=False)
		self.assertEqual(([], True, None, []), (calls, r_priv['released'], r_priv['packagist_verified'], r_priv['warnings']))
		self.assertTrue(r_cdn['released'] and None is r_cdn['packagist_verified'] and any(('HTTP 503' in w for w in r_cdn['warnings'])))
		self.assertTrue(t_cdn['valid'] and any(('HTTP 503' in w for w in t_cdn['warnings'])))
		entries = [{'source': {'reference': a, 'url': 'https://github.com/other/core.git'}, 'version': '11.7.5'}, {'source': {'reference': b, 'url': 'git@github.com:mage2pro/core.git'}, 'version': '11.7.4'}]
		self.assertEqual({'11.7.4': b}, PackagistParitySpecification.expand_p2_versions(entries, origin_url='https://github.com/mage2pro/core.git'))
	# 2026-12-31 "Harden idempotent release retries in GitHubReleaseService":
	# https://github.com/dmitry-ai/harness/issues/1569
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		from Df.Harness.Git.ReleaseTagPublisher import ReleaseTagPublisher
		a, b = ('a' * 40, 'b' * 40)
		mod, cmds = (self._mk_mod('t10_mod', 'mage2pro/core', '11.7.5'), [])
		pushed_fn = lambda av: (cmds.append(list(av)), SimpleNamespace(returncode=0, stderr='', stdout=b if 'rev-parse' in av else ''))[1]
		res_p = ReleaseTagPublisher(git_runner=pushed_fn).publish(mod, '11.7.5', head_sha=b, create_tag=True)
		self.assertEqual((False, True, True), (res_p['branch_pushed'], res_p['tag_created'], res_p['tag_pushed']))
		self.assertFalse(any((['push', 'origin', 'HEAD'] == c[-3:] for c in cmds)))
		rel_ok = json.dumps({'body': '', 'draft': False, 'html_url': 'https://github.com/mage2pro/core/releases/tag/11.7.5', 'id': 77, 'name': '', 'prerelease': False, 'tag_name': '11.7.5', 'target_commitish': b, 'url': 'https://api.github.com/repos/mage2pro/core/releases/77'})
		gh_422 = lambda av, input_text=None: SimpleNamespace(returncode=1, stderr='HTTP 422: already_exists', stdout='') if 'POST' in av else SimpleNamespace(returncode=0, stderr='', stdout=rel_ok)
		fake_pub = SimpleNamespace(inspect_tag_state=lambda _r, _t, **_k: {'head_sha': b, 'local_sha': b, 'remote_sha': b}, publish=lambda *_a, **_k: {'branch_pushed': False, 'head_sha': b, 'tag_created': False, 'tag_pushed': False})
		with patch('Df.Harness.Git.GitHubReleaseService.replace_bytes'), patch.object(SessionDetector, 'detect', return_value=('antigravity', '')), patch.object(EvidenceWorkspace, 'resolve_issue_targets', return_value=[(self._TMP / 'ev', 'project')]), patch.object(ModuleReleaseSpecification, 'validate_github_release'):
			res_422 = GitHubReleaseService(gh_runner=gh_422).with_options(create_tag=True, publisher=fake_pub).create(repo_root=mod, project_root=self._TMP)
			hist_repo = self._TMP / 't10_hist'
			(hist_repo / '.git').mkdir(parents=True, exist_ok=True)
			(hist_repo / '.git/config').write_text('[remote "origin"]\n\turl = https://github.com/example/app.git\n', encoding='utf-8')
			rel_h = json.dumps({'body': '', 'draft': False, 'html_url': 'https://github.com/example/app/releases/tag/1.0.0', 'id': 88, 'name': '', 'prerelease': False, 'tag_name': '1.0.0', 'target_commitish': a, 'url': 'https://api.github.com/repos/example/app/releases/88'})
			res_h = GitHubReleaseService(gh_runner=lambda *_a, **_k: SimpleNamespace(returncode=0, stderr='', stdout=rel_h)).with_options(create_tag=False, target_commitish=a, publisher=fake_pub).create(repo_root=hist_repo, tag='1.0.0', project_root=self._TMP)
		self.assertTrue(res_422['verified'] and 77 == res_422['id'] and res_h['verified'] and 88 == res_h['id'])
	# 2026-12-31 "Harden idempotent release retries in GitHubReleaseService":
	# https://github.com/dmitry-ai/harness/issues/1569
	# @used-by :mod:`unittest`
	def t11(self) -> None:
		from Df.Harness.Git.ReleaseTagPublisher import ReleaseTagPublisher
		a, b = ('a' * 40, 'b' * 40)
		mod = self._mk_mod('t11_mod', 'mage2pro/core', '11.7.5')
		git_fn = lambda av: SimpleNamespace(returncode=0, stderr='', stdout=f'{a}\n' if '--verify' in av else (b if 'rev-parse' in av else (f'{a}\t\t1.0.0\n' if 'for-each-ref' in av else (f'{a}\trefs/tags/1.0.0\n' if 'ls-remote' in av else ''))))
		st = ReleaseTagPublisher(git_runner=git_fn).inspect_tag_state(mod, '1.0.0', expected_sha='aaaaaaa')
		self.assertEqual((b, a), (st['head_sha'], st['target_sha']))
		rel_ok = json.dumps({'body': '', 'draft': False, 'html_url': 'https://github.com/mage2pro/core/releases/tag/11.7.5', 'id': 77, 'name': '', 'prerelease': False, 'tag_name': '11.7.5', 'target_commitish': b, 'url': 'https://api.github.com/repos/mage2pro/core/releases/77'})
		rel_stale = json.dumps({'body': '', 'draft': False, 'html_url': 'https://github.com/mage2pro/core/releases/tag/11.7.5', 'id': 77, 'name': '', 'prerelease': False, 'tag_name': '11.7.5', 'target_commitish': a, 'url': 'https://api.github.com/repos/mage2pro/core/releases/77'})
		patched: list[str] = []
		gh_patch = lambda av, input_text=None: SimpleNamespace(returncode=1, stderr='HTTP 422: already_exists', stdout='') if 'POST' in av else ((patched.append('PATCH'), SimpleNamespace(returncode=0, stderr='', stdout=rel_ok))[1] if 'PATCH' in av else SimpleNamespace(returncode=0, stderr='', stdout=rel_ok if patched else rel_stale))
		fake_pub = SimpleNamespace(inspect_tag_state=lambda _r, _t, **_k: {'head_sha': b, 'local_sha': b, 'remote_sha': b}, publish=lambda *_a, **_k: {'branch_pushed': False, 'head_sha': b, 'tag_created': False, 'tag_pushed': False})
		with patch('Df.Harness.Git.GitHubReleaseService.replace_bytes'), patch.object(SessionDetector, 'detect', return_value=('antigravity', '')), patch.object(EvidenceWorkspace, 'resolve_issue_targets', return_value=[(self._TMP / 'ev', 'project')]), patch.object(ModuleReleaseSpecification, 'validate_github_release'):
			res = GitHubReleaseService(gh_runner=gh_patch).with_options(create_tag=True, publisher=fake_pub).create(repo_root=mod, project_root=self._TMP)
		self.assertTrue(res['verified'] and ['PATCH'] == patched)
	# 2026-12-31 "Harden idempotent release retries in GitHubReleaseService":
	# https://github.com/dmitry-ai/harness/issues/1569
	# @used-by :mod:`unittest`
	def t12(self) -> None:
		from Df.Harness.Git.ReleaseTagPublisher import ReleaseTagPublisher
		b, mod, cmds = ('b' * 40, self._mk_mod('t12_mod', 'mage2pro/core', '11.7.5'), [])
		no_up = lambda av: (cmds.append(list(av)), SimpleNamespace(returncode=128 if '@{u}' in av else 0, stderr='no upstream' if '@{u}' in av else '', stdout=''))[1]
		res_up = ReleaseTagPublisher(git_runner=no_up).publish(mod, '11.7.5', head_sha=b, create_tag=True)
		self.assertTrue(res_up['branch_pushed'] and any((['push', 'origin', 'HEAD'] == c[-3:] for c in cmds)))
		rel_ok = json.dumps({'body': '', 'draft': False, 'html_url': 'https://github.com/mage2pro/core/releases/tag/11.7.5', 'id': 91, 'name': '', 'prerelease': False, 'tag_name': '11.7.5', 'target_commitish': b, 'url': 'https://api.github.com/repos/mage2pro/core/releases/91'})
		err_json = json.dumps({'errors': [{'code': 'already_exists', 'field': 'tag_name', 'resource': 'Release'}], 'message': 'Validation Failed'})
		gh_real = lambda av, input_text=None: SimpleNamespace(returncode=1, stderr='gh: Validation Failed (HTTP 422)\n', stdout=err_json) if 'POST' in av else SimpleNamespace(returncode=0, stderr='', stdout=rel_ok)
		fake_pub = SimpleNamespace(inspect_tag_state=lambda _r, _t, **_k: {'head_sha': b, 'local_sha': b, 'remote_sha': b}, publish=lambda *_a, **_k: {'branch_pushed': False, 'head_sha': b, 'tag_created': False, 'tag_pushed': False})
		with patch('Df.Harness.Git.GitHubReleaseService.replace_bytes'), patch.object(SessionDetector, 'detect', return_value=('antigravity', '')), patch.object(EvidenceWorkspace, 'resolve_issue_targets', return_value=[(self._TMP / 'ev', 'project')]), patch.object(ModuleReleaseSpecification, 'validate_github_release'):
			res = GitHubReleaseService(gh_runner=gh_real).with_options(create_tag=True, publisher=fake_pub).create(repo_root=mod, project_root=self._TMP)
		self.assertTrue(res['verified'] and 91 == res['id'])
	# 2027-01-01
	# "Enforce PHPStan release verification across Strict, Freestyle, and Emergency modes":
	# https://github.com/dmitry-ai/harness/issues/1656
	# @used-by :mod:`unittest`
	def t13(self) -> None:
		cli_registry_defs.dfh_ensure_builtin_plugins('github-release')
		flags = {item[0] for item in cli_registry_defs.REGISTRY['github-release']['specs']}
		self.assertTrue({'--reason', '--skip-verify-emergency'}.issubset(flags))
		b, mod, saved = ('b' * 40, self._mk_mod('t13_mod', 'mage2pro/core', '11.7.5'), [])
		rel_ok = json.dumps({'body': '', 'draft': False, 'html_url': 'https://github.com/mage2pro/core/releases/tag/11.7.5', 'id': 99, 'name': '', 'prerelease': False, 'tag_name': '11.7.5', 'target_commitish': b, 'url': 'https://api.github.com/repos/mage2pro/core/releases/99'})
		gh_ok = lambda *_a, **_k: SimpleNamespace(returncode=0, stderr='', stdout=rel_ok)
		fake_pub = SimpleNamespace(inspect_tag_state=lambda _r, _t, **_k: {'head_sha': b, 'local_sha': b, 'remote_sha': b}, publish=lambda *_a, **_k: {'branch_pushed': False, 'head_sha': b, 'tag_created': False, 'tag_pushed': False})
		with self.assertRaisesRegex(ValueError, 'create'):
			GitHubReleaseService(gh_runner=gh_ok).with_options(reason='hotfix', skip_verify_emergency=True).edit(repo='mage2pro/core', tag='11.7.5', project_root=self._TMP)
		with self.assertRaisesRegex(ValueError, 'Magento'):
			GitHubReleaseService(gh_runner=gh_ok).with_options(reason='hotfix', skip_verify_emergency=True).create(repo='example/app', tag='1.0.0', project_root=self._TMP)
		with self.assertRaisesRegex(ValueError, '--reason'):
			GitHubReleaseService(gh_runner=gh_ok).with_options(reason='', skip_verify_emergency=True, publisher=fake_pub).create(repo_root=mod, project_root=self._TMP)
		with patch.object(StageAdapter, 'resolve_live_policy', return_value=TurnAspectPolicy.empty()):
			with self.assertRaisesRegex(RuntimeError, 'Emergency Mode'):
				GitHubReleaseService(gh_runner=gh_ok).with_options(reason='outage', skip_verify_emergency=True, publisher=fake_pub).create(repo_root=mod, project_root=self._TMP)
		with patch('Df.Harness.Git.GitHubReleaseService.replace_bytes', side_effect=lambda _p, raw: saved.append(json.loads(raw.decode('utf-8')))), patch.object(SessionDetector, 'detect', return_value=('antigravity', '')), patch.object(EvidenceWorkspace, 'resolve_issue_targets', return_value=[(self._TMP / 'ev', 'project')]), patch.object(StageAdapter, 'resolve_live_policy', return_value=TurnAspectPolicy.empty().with_emergency(True)), patch.object(ModuleReleaseSpecification, 'validate_github_release'):
			res = GitHubReleaseService(gh_runner=gh_ok).with_options(create_tag=True, publisher=fake_pub, reason='live checkout 503', skip_verify_emergency=True).create(repo_root=mod, project_root=self._TMP)
		self.assertTrue(res['verified'] and saved[0]['skip_verify_emergency'] and 'live checkout 503' == saved[0]['skip_verify_reason'])
	# 2026-12-31
	# "Add transactional verify-before-tag release publishing and Packagist parity":
	# https://github.com/dmitry-ai/harness/issues/1547
	# @used-by :meth:`T227.t5()`
	def _run_fail_step3(self, mod: Path, sha: str, accepted: bool | str) -> list[list[str]]:
		from Df.Harness.Git.ReleaseTagPublisher import ReleaseTagPublisher
		seen: list[list[str]] = []
		# 2026-12-31
		# "Add transactional verify-before-tag release publishing and Packagist parity":
		# https://github.com/dmitry-ai/harness/issues/1547
		# @used-by :meth:`T227._run_fail_step3()`
		def _fn(argv, **_kw):
			seen.append(list(argv))
			after_tag = any(('tag' in c for c in seen))
			if 'push' in argv and 'refs/tags/11.7.5' in argv:
				r = SimpleNamespace(returncode=1, stderr='network drop', stdout='')
			elif 'ls-remote' in argv and after_tag and 'probe_fail' == accepted:
				r = SimpleNamespace(returncode=128, stderr='offline', stdout='')
			elif 'ls-remote' in argv:
				r = SimpleNamespace(returncode=0, stderr='', stdout=f'{sha}\trefs/tags/11.7.5\n' if True is accepted and after_tag else '')
			else:
				r = SimpleNamespace(returncode=0, stderr='', stdout='')
			return r
		with patch('Df.Harness.Git.ReleaseTagPublisher.SystemGitResolver.resolve', return_value='/usr/bin/git'), self.assertRaisesRegex(RuntimeError, 'network drop'):
			ReleaseTagPublisher(git_runner=_fn).publish(mod, '11.7.5', head_sha=sha, create_tag=True)
		return seen
	# 2026-12-31
	# "Add transactional verify-before-tag release publishing and Packagist parity":
	# https://github.com/dmitry-ai/harness/issues/1547
	# @used-by :meth:`T227.t3()`
	# @used-by :meth:`T227.t8()`
	# @used-by :meth:`T227.t9()`
	@staticmethod
	def _git_map(out_map: dict[str, str | tuple[str, int]]):
		# 2026-12-31
		# "Add transactional verify-before-tag release publishing and Packagist parity":
		# https://github.com/dmitry-ai/harness/issues/1547
		# @used-by :meth:`T227._git_map()`
		def _run(cmd, **kw):
			hit = next((v for k, v in out_map.items() if k in cmd), '')
			out, rc = hit if isinstance(hit, tuple) else (hit, 0)
			val = out if kw.get('text') else out.encode('utf-8')
			return SimpleNamespace(returncode=rc, stderr='' if kw.get('text') else b'', stdout=val)
		return _run
	# 2026-12-31
	# "Add transactional verify-before-tag release publishing and Packagist parity":
	# https://github.com/dmitry-ai/harness/issues/1547
	# @used-by :meth:`T227.t10()`
	# @used-by :meth:`T227.t11()`
	# @used-by :meth:`T227.t12()`
	# @used-by :meth:`T227.t13()`
	# @used-by :meth:`T227.t3()`
	# @used-by :meth:`T227.t4()`
	# @used-by :meth:`T227.t5()`
	# @used-by :meth:`T227.t6()`
	# @used-by :meth:`T227.t8()`
	# @used-by :meth:`T227.t9()`
	@classmethod
	def _mk_mod(cls, name: str, pkg: str, ver: str, *, origin: str='https://github.com/mage2pro/core.git') -> Path:
		mod = cls._TMP / name
		(mod / '.git').mkdir(parents=True, exist_ok=True)
		(mod / '.git/config').write_text(f'[remote "origin"]\n\turl = {origin}\n', encoding='utf-8')
		(mod / 'composer.json').write_text(json.dumps({'name': pkg, 'type': 'magento2-module', 'version': ver}), encoding='utf-8')
		return mod
if '__main__' == __name__:
	unittest.main()