# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from Df.Apps.Magento.Aspect.ComposerVersionDigitsCheck import ComposerVersionDigitsCheck
from Df.Apps.Magento.Common.ComposerVersionPolicy import ComposerVersionPolicy
from Df.Apps.Magento.ModuleRelease.ModuleReleaseSpecification import ModuleReleaseSpecification
from Df.Harness.App.AppRegistry import AppRegistry
from Df.Harness.Aspect.AspectCatalog import AspectCatalog
from Df.Harness.Aspect.StageAdapter import StageAdapter
from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
from Df.Harness.Gate.EmergencyCompletionSpecification import EmergencyCompletionSpecification
from Df.Harness.Gate.PlanDeliverableSpecification import PlanDeliverableSpecification
from Df.Harness.Git.GitHubReleaseService import GitHubReleaseService
from Df.Harness.Git.IssueCloseVerifier import IssueCloseVerifier
from Df.Harness.Git.RepoGate import RepoGate
from Df.Harness.Git.WorktreePathResolver import WorktreePathResolver
from Df.Harness.Issue.CompetingTurnChecker import CompetingTurnChecker
from Df.Harness.Issue.EvidenceWorkspace import EvidenceWorkspace
from Df.Harness.Issue.OrphanTurnIssueSpecification import OrphanTurnIssueSpecification
from Df.Harness.Issue.ParityAuditor import ParityAuditor
from Df.Harness.Issue.SessionDetector import SessionDetector
from Df.Harness.Issue.TurnAuditor import TurnAuditor
from Df.Harness.lib import completion_core
from agent_tools import python_integrity, repo_tag_gate
from agent_tools.tdd import diff_executability
import atexit
import json
import tempfile
import unittest
# 2026-12-30 "Enforce single-digit minor and patch Composer release versions by default":
# https://github.com/dmitry-ai/harness/issues/1316
class T166(unittest.TestCase):
	_TD: tempfile.TemporaryDirectory[str] | None = None
	# 2026-12-30 "Enforce single-digit minor and patch Composer release versions by default":
	# https://github.com/dmitry-ai/harness/issues/1316
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		for ok in ('0.0.0', '0.1.9', '11.6.9', '11.7.0', '2.9.9', '12.0.0'):
			self.assertTrue(ComposerVersionPolicy.is_single_digit_yz(ok), ok)
		for bad in ('11.6.18', '0.1.12', '0.1.13', '0.1.10', '1.10.0', '1.12.3', 'bad'):
			self.assertFalse(ComposerVersionPolicy.is_single_digit_yz(bad), bad)
		cases = (('0.0.0', '0.0.1'), ('0.1.8', '0.1.9'), ('0.1.9', '0.2.0'), ('0.1.13', '0.2.0'), ('11.6.18', '11.7.0'), ('1.9.9', '2.0.0'), ('1.9.12', '2.0.0'), ('1.12.3', '2.0.0'), ('11.9.9', '12.0.0'))
		for prev, want in cases:
			self.assertEqual(want, ComposerVersionPolicy.next_version(prev), prev)
		self.assertIsNone(ComposerVersionPolicy.next_version('invalid'))
		msg = ComposerVersionPolicy.violation_message('11.6.19', prev_version='11.6.18')
		self.assertTrue(None is not msg and '11.7.0' in msg and '0..9' in msg)
		self.assertIsNone(ComposerVersionPolicy.violation_message('11.7.0', prev_version='11.6.18'))
	# 2026-12-30 "Enforce single-digit minor and patch Composer release versions by default":
	# https://github.com/dmitry-ai/harness/issues/1316
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		root = self._case_dir('t2')
		chk = ComposerVersionDigitsCheck()
		mod_c = self._seed_pkg(root / 'ngp', 'ngp/core', 'magento2-module', '0.1.13')
		v_bad = chk.evaluate(self._pre_ctx(mod_c, json.dumps({'name': 'ngp/core', 'type': 'magento2-module', 'version': '0.1.14'}), json.dumps({'name': 'ngp/core', 'type': 'magento2-module', 'version': '0.1.13'})))
		self.assertTrue(1 == len(v_bad) and '0.2.0' in v_bad[0].message)
		self.assertEqual((), chk.evaluate(self._pre_ctx(mod_c, json.dumps({'name': 'ngp/core', 'type': 'magento2-module', 'version': '0.2.0'}), json.dumps({'name': 'ngp/core', 'type': 'magento2-module', 'version': '0.1.13'}))))
		self.assertEqual((), chk.evaluate(self._pre_ctx(mod_c, json.dumps({'description': 'x', 'name': 'ngp/core', 'type': 'magento2-module', 'version': '0.1.13'}), json.dumps({'name': 'ngp/core', 'type': 'magento2-module', 'version': '0.1.13'}))))
		lib_c = self._seed_pkg(root / 'lib', 'mage2pro/xml', 'library', '1.2.9')
		self.assertEqual(1, len(chk.evaluate(self._pre_ctx(lib_c, json.dumps({'name': 'mage2pro/xml', 'type': 'library', 'version': '1.2.10'}), json.dumps({'name': 'mage2pro/xml', 'type': 'library', 'version': '1.2.9'})))))
		prj_c = self._seed_pkg(root / 'store', 'magento/project-community-edition', 'project', '2.10.12')
		self.assertEqual((), chk.evaluate(self._pre_ctx(prj_c, json.dumps({'name': 'magento/project-community-edition', 'type': 'project', 'version': '2.10.13'}), json.dumps({'name': 'magento/project-community-edition', 'type': 'project', 'version': '2.10.12'}))))
	# 2026-12-30 "Enforce single-digit minor and patch Composer release versions by default":
	# https://github.com/dmitry-ai/harness/issues/1316
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		mod = self._case_dir('t3') / 'core'
		self._seed_pkg(mod, 'mage2pro/core', 'magento2-module', '11.6.18')
		chk = ComposerVersionDigitsCheck()
		base = json.dumps({'name': 'mage2pro/core', 'type': 'magento2-module', 'version': '11.6.18'})
		bad = json.dumps({'name': 'mage2pro/core', 'type': 'magento2-module', 'version': '11.6.19'})
		same = json.dumps({'description': 'doc', 'name': 'mage2pro/core', 'type': 'magento2-module', 'version': '11.6.18'})
		ok = json.dumps({'name': 'mage2pro/core', 'type': 'magento2-module', 'version': '11.7.0'})
		_, c_bad = StageAdapter.for_git_staged('composer.json', bad, baseline_text=base, repo_root=str(mod))
		_, c_same = StageAdapter.for_git_staged('composer.json', same, baseline_text=base, repo_root=str(mod))
		_, c_ok = StageAdapter.for_git_staged('composer.json', ok, baseline_text=base, repo_root=str(mod))
		v_bad = chk.evaluate(c_bad)
		self.assertTrue(1 == len(v_bad) and '11.7.0' in v_bad[0].message)
		self.assertEqual(((), ()), (chk.evaluate(c_same), chk.evaluate(c_ok)))
	# 2026-12-30 "Enforce single-digit minor and patch Composer release versions by default":
	# https://github.com/dmitry-ai/harness/issues/1316
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		leg_m, pend_m, sb_m, so_m = self._T4_MODS
		leg = self._eval_mock_repo(leg_m, ('11.6.18', '11.6.17'), has_release=True, check_digits=False)
		self.assertTrue(leg['released'])
		pend = self._eval_mock_repo(pend_m, ('11.6.19', '11.6.18'), has_release=False, check_digits=False)
		self.assertTrue((not pend['released']) and any(('11.7.0' in e for e in pend['errors'])))
		strict_bad = self._eval_mock_repo(sb_m, ('11.6.19', '11.6.18'), has_release=True, check_digits=True)
		self.assertTrue((not strict_bad['released']) and any(('11.7.0' in e for e in strict_bad['errors'])))
		strict_ok = self._eval_mock_repo(so_m, ('11.7.0', '11.6.18'), has_release=True, check_digits=True)
		self.assertTrue(strict_ok['released'])
	# 2026-12-30 "Enforce single-digit minor and patch Composer release versions by default":
	# https://github.com/dmitry-ai/harness/issues/1316
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		mod = self._case_dir('t5') / 'ngp-bad'
		self._seed_pkg(mod, 'ngp/core', 'magento2-module', '0.1.14')
		spec, fake_run = self._make_release_env('0.1.14', '0.1.13', has_release=True)
		with patch('subprocess.run', side_effect=fake_run):
			errs_default = spec.audit_turn_repo(mod, ('Plugin/A.php',), offline=False)
			errs_waived = spec.audit_turn_repo(mod, ('Plugin/A.php',), offline=False, check_version_digits=False)
		self.assertTrue(1 == len(errs_default) and '0.2.0' in errs_default[0])
		self.assertEqual([], errs_waived)
	# 2026-12-30 "Enforce single-digit minor and patch Composer release versions by default":
	# https://github.com/dmitry-ai/harness/issues/1316
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		root, mod_bad, mod_leg = self._T6_FIX
		_, fake_bad = self._make_release_env('11.6.19', '11.6.18', has_release=False)
		rel_json = json.dumps({'body': '', 'draft': False, 'html_url': 'https://github.com/mage2pro/core/releases/tag/11.6.18', 'id': 9, 'name': '', 'prerelease': False, 'tag_name': '11.6.18', 'target_commitish': 'a' * 40, 'url': 'https://api.github.com/repos/mage2pro/core/releases/9'})
		svc = GitHubReleaseService(gh_runner=lambda argv, input_text=None: SimpleNamespace(returncode=0, stderr='', stdout=rel_json))
		# 2026-12-31
		# "Add transactional verify-before-tag release publishing and Packagist parity":
		# https://github.com/dmitry-ai/harness/issues/1547
		with patch('Df.Harness.Git.GitHubReleaseService.replace_bytes'), patch('Df.Apps.Magento.ModuleRelease.PackagistParitySpecification.PackagistParitySpecification.fetch_package_versions', return_value=None), patch.object(StageAdapter, 'resolve_live_policy', return_value=TurnAspectPolicy.empty()), patch.object(SessionDetector, 'detect', return_value=('antigravity', '')), patch.object(EvidenceWorkspace, 'resolve_issue_targets', return_value=[(root / 'ev', 'project')]):
			with patch('subprocess.run', side_effect=fake_bad):
				with self.assertRaisesRegex(RuntimeError, '11\\.7\\.0'):
					svc.create(repo_root=mod_bad, project_root=root)
			ed = svc.edit(repo_root=mod_leg, tag='11.6.18', project_root=root)
		self.assertTrue(ed['verified'])
	# 2026-12-30 "Enforce single-digit minor and patch Composer release versions by default":
	# https://github.com/dmitry-ai/harness/issues/1316
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		mod = self._T7_MOD
		seen_turn, seen_close = ([], [])
		self._run_turn_audit(mod, None, seen_turn)
		self._run_turn_audit(mod, {'effective': {'grants': {'magento.composer_version_digits': ['any']}, 'restrictions': {}}, 'policy_sha256': 'g1'}, seen_turn)
		self.assertEqual([True, False], seen_turn)
		pol_grant = TurnAspectPolicy(grants={'magento.composer_version_digits': frozenset({'any'})}, policy_sha256='g1')
		self._run_close_verify(mod, None, seen_close)
		self._run_close_verify(mod, pol_grant, seen_close)
		self.assertEqual([True, False], seen_close)
	# 2026-12-30 "Enforce single-digit minor and patch Composer release versions by default":
	# https://github.com/dmitry-ai/harness/issues/1316
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		root, lib, mod_ok = self._T8_FIX
		_, fake_lib = self._make_release_env('1.2.10', '1.2.9', has_release=False)
		_, fake_ok = self._make_release_env('11.7.0', '11.6.18', has_release=False)
		rel_ok = json.dumps({'body': '', 'draft': False, 'html_url': 'https://github.com/mage2pro/core/releases/tag/11.7.0', 'id': 11, 'name': '', 'prerelease': False, 'tag_name': '11.7.0', 'target_commitish': 'a' * 40, 'url': 'https://api.github.com/repos/mage2pro/core/releases/11'})
		svc = GitHubReleaseService(gh_runner=lambda argv, input_text=None: SimpleNamespace(returncode=0, stderr='', stdout=rel_ok))
		# 2026-12-31
		# "Add transactional verify-before-tag release publishing and Packagist parity":
		# https://github.com/dmitry-ai/harness/issues/1547
		with patch('Df.Harness.Git.GitHubReleaseService.replace_bytes'), patch('Df.Apps.Magento.ModuleRelease.PackagistParitySpecification.PackagistParitySpecification.fetch_package_versions', return_value=None), patch.object(StageAdapter, 'resolve_live_policy', return_value=TurnAspectPolicy.empty()), patch.object(SessionDetector, 'detect', return_value=('antigravity', '')), patch.object(EvidenceWorkspace, 'resolve_issue_targets', return_value=[(root / 'ev', 'project')]):
			with patch('subprocess.run', side_effect=fake_lib):
				with self.assertRaisesRegex(RuntimeError, '1\\.3\\.0'):
					svc.create(repo_root=lib, tag='1.2.10', project_root=root)
			with patch('subprocess.run', side_effect=fake_ok):
				created = svc.create(repo_root=mod_ok, project_root=root)
		self.assertTrue(created['verified'] and '11.7.0' == created['tag_name'])
	# 2026-12-30 "Enforce single-digit minor and patch Composer release versions by default":
	# https://github.com/dmitry-ai/harness/issues/1316
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		root, vcs_lib, mod_diff = self._T9_FIX
		svc = GitHubReleaseService(gh_runner=lambda argv, input_text=None: SimpleNamespace(returncode=0, stderr='', stdout='{}'))
		# 2026-12-31
		# "Add transactional verify-before-tag release publishing and Packagist parity":
		# https://github.com/dmitry-ai/harness/issues/1547
		with patch('Df.Apps.Magento.ModuleRelease.PackagistParitySpecification.PackagistParitySpecification.fetch_package_versions', return_value=None), patch.object(StageAdapter, 'resolve_live_policy', return_value=TurnAspectPolicy.empty()):
			for repo_p, tag, want in ((vcs_lib, '1.2.10', '1\\.3\\.0'), (vcs_lib, 'v1.2.10', '1\\.3\\.0'), (mod_diff, '11.6.19', '11\\.7\\.0')):
				_, fake_run = self._make_release_env(tag, '1.2.9', has_release=False)
				with patch('subprocess.run', side_effect=fake_run), self.assertRaisesRegex(RuntimeError, want):
					svc.create(repo_root=repo_p, tag=tag, project_root=root)
		base_lib = json.dumps({'name': 'mage2pro/xml', 'type': 'library', 'version': '1.2.9'})
		cur_lib = json.dumps({'name': 'mage2pro/xml', 'type': 'library', 'version': '1.2.10'})
		with patch('Df.Apps.Magento.Common.ComposerVersionPolicy.df_git_read_text', side_effect=lambda _r, *a: base_lib if any(('^' in x or '~1' in x for x in a)) else cur_lib):
			err_lib = ComposerVersionPolicy.audit_repo_version_bump(self._T8_FIX[1], rel_paths=('composer.json',))
			err_commit = ComposerVersionPolicy.audit_repo_version_bump(self._T8_FIX[1], commit_sha='a' * 40)
			self.assertTrue(None is not err_lib and '1.3.0' in err_lib and None is not err_commit and '1.3.0' in err_commit)
		with patch('Df.Apps.Magento.Common.ComposerVersionPolicy.df_git_read_text', return_value=cur_lib):
			self.assertIsNone(ComposerVersionPolicy.audit_repo_version_bump(self._T8_FIX[1], commit_sha='a' * 40))
	# 2026-12-30 "Enforce single-digit minor and patch Composer release versions by default":
	# https://github.com/dmitry-ai/harness/issues/1316
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		lib = self._T8_FIX[1]
		base_lib = json.dumps({'name': 'mage2pro/xml', 'type': 'library', 'version': '1.2.9'})
		cur_lib = json.dumps({'name': 'mage2pro/xml', 'type': 'library', 'version': '1.2.10'})
		pol_rel = TurnAspectPolicy(grants={'magento.module_release': frozenset({'any'})}, policy_sha256='r1')
		with patch('Df.Apps.Magento.Common.ComposerVersionPolicy.df_git_read_text', side_effect=lambda _r, *a: base_lib if any(('^' in x or '~1' in x for x in a)) else cur_lib):
			with patch.object(EvidenceWorkspace, 'find_tracked_child_issues', return_value=[]), patch('agent_tools.repo_tag_gate.finalize_commit_close_check', return_value={'commit_sha': 'a' * 40, 'pushed': True, 'verified': True}), IssueCloseVerifier.scoped_policy(pol_rel), self.assertRaisesRegex(ValueError, '1\\.3\\.0'):
				IssueCloseVerifier(SimpleNamespace(root=lib)).verify('o/r', 1, git_cache=SimpleNamespace(dirty_referencing_issue=lambda *_a, **_k: [], find_commit_for_issue=lambda *_a, **_k: 'a' * 40, is_commit_on_upstream=lambda *_a, **_k: True))
			res = self._run_lib_turn_audit(lib, {'effective': {'grants': {'magento.module_release': ['any']}, 'restrictions': {}}, 'policy_sha256': 'r1'})
			self.assertTrue(any(('1.3.0' in v for v in res['violations'])))
	# 2026-12-30 "Enforce single-digit minor and patch Composer release versions by default":
	# https://github.com/dmitry-ai/harness/issues/1316
	# @used-by :mod:`unittest`
	def t11(self) -> None:
		pend_m = self._T4_MODS[1]
		spec, fake_run = self._make_release_env('11.6.19', '11.6.18', has_release=False)
		with patch('subprocess.run', side_effect=fake_run):
			waived = spec.evaluate_repo(pend_m, offline=False, check_version_digits=False)
		self.assertTrue((not waived['released']) and (not any(('11.7.0' in e for e in waived['errors']))) and any(('11.7.0' in w for w in waived['warnings'])))
		lib = self._T8_FIX[1]
		base_lib = json.dumps({'name': 'mage2pro/xml', 'type': 'library', 'version': '1.2.9'})
		cur_lib = json.dumps({'name': 'mage2pro/xml', 'type': 'library', 'version': '1.2.10'})
		pol_free = TurnAspectPolicy(presets=frozenset({'freestyle'}), policy_sha256='f1')
		with patch('Df.Apps.Magento.Common.ComposerVersionPolicy.df_git_read_text', side_effect=lambda _r, *a: base_lib if any(('^' in x or '~1' in x for x in a)) else cur_lib):
			with patch.object(EvidenceWorkspace, 'find_tracked_child_issues', return_value=[]), patch('agent_tools.repo_tag_gate.finalize_commit_close_check', return_value={'commit_sha': 'a' * 40, 'pushed': True, 'verified': True}), IssueCloseVerifier.scoped_policy(pol_free):
				ver = IssueCloseVerifier(SimpleNamespace(root=lib)).verify('o/r', 1, git_cache=SimpleNamespace(dirty_referencing_issue=lambda *_a, **_k: [], find_commit_for_issue=lambda *_a, **_k: 'a' * 40, is_commit_on_upstream=lambda *_a, **_k: True))
			res_free = self._run_lib_turn_audit(lib, {'effective': {'grants': {}, 'restrictions': {}}, 'policy_sha256': 'f1', 'presets': ['freestyle']})
		self.assertTrue(ver['verified'] and (not any(('1.3.0' in v for v in res_free['violations']))))
	# 2026-12-31 "Fix duplicate clone binding in TurnAuditor.__bind_issue_repos":
	# https://github.com/dmitry-ai/harness/issues/1581
	# @used-by :mod:`unittest`
	def t12(self) -> None:
		base = self._case_dir('t12')
		primary, stale = (base / 'primary', base / 'stale')
		self._seed_pkg(primary, 'mage2pro/core', 'magento2-module', '11.7.5')
		self._seed_pkg(stale, 'mage2pro/core', 'magento2-module', '11.6.2')
		url, seen = ('https://github.com/mage2pro/core/issues/526', [])
		ws = SimpleNamespace(evidence_issue_files=lambda *_a, **_k: [], evidence_issue_state=lambda *_a, **_k: 'closed', find_local_code_repo=lambda *_a, **_k: stale, origin_repo_slug=lambda p: 'mage2pro/core' if p in (primary, stale) else None)
		turn = {'issue_actions': [{'action': 'close', 'number': 526, 'repo': 'mage2pro/core', 'state': 'closed', 'state_reason': 'completed', 'url': url}], 'touched_files': [str(primary / 'composer.json')]}
		aud = TurnAuditor(base, turn, response=url, workspace=ws)
		aud.git_cache = SimpleNamespace(has_dirty_for_paths=lambda *_a, **_k: False, latest_commit_urls_for_files=lambda *_a, **_k: {url})
		pp = SimpleNamespace(code_repos=(), data_dir=base / 'data', evidence_dir=base / 'ev', similar_projects=(), turns_dir=base / 'turns')
		v_fn = lambda r, *_a, **_k: (seen.append(r), {'verified': r == primary, 'violations': [] if r == primary else [f'no commit in {r}']})[1]
		TurnAuditor.bind_runtime_hooks(verify_fn=v_fn)
		try:
			with patch.object(StageAdapter, 'resolve_live_policy', return_value=TurnAspectPolicy.empty()), patch.object(CompetingTurnChecker, 'has_competing', return_value=False), patch('agent_tools.path_registry.project_paths', return_value=pp), patch.object(RepoGate, 'is_issue_tracked', lambda s: s.root in (primary, stale)), patch.object(ParityAuditor, 'audit', return_value={}), patch.object(OrphanTurnIssueSpecification, 'audit_turn', return_value=[]), patch.object(ModuleReleaseSpecification, 'audit_turn_repo', return_value=[]), patch.object(WorktreePathResolver, 'resolve', return_value=(primary, 'composer.json')), patch('agent_tools.tdd.diff_executability.check_touched_mixed_commit_warning', return_value=None):
				res = aud.audit()
		finally:
			TurnAuditor.bind_runtime_hooks(verify_fn=None)
		self.assertTrue([primary] == seen and res['verified'] and (stale not in aud.repo_touched))
	# 2026-12-30 "Enforce single-digit minor and patch Composer release versions by default":
	# https://github.com/dmitry-ai/harness/issues/1316
	# @used-by :meth:`T166._seed_hot_fixtures()`
	# @used-by :meth:`T166.t12()`
	# @used-by :meth:`T166.t2()`
	# @used-by :meth:`T166.t3()`
	# @used-by :meth:`T166.t5()`
	# @used-by tests/161–180/166.py
	@classmethod
	def _case_dir(cls, name: str) -> Path:
		if None is cls._TD:
			cls._TD = tempfile.TemporaryDirectory()
			atexit.register(cls._TD.cleanup)
		d = Path(cls._TD.name).resolve() / name
		d.mkdir(parents=True, exist_ok=True)
		return d
	# 2026-12-30 "Enforce single-digit minor and patch Composer release versions by default":
	# https://github.com/dmitry-ai/harness/issues/1316
	# @used-by :meth:`T166.t4()`
	@classmethod
	def _eval_mock_repo(cls, mod: Path, vers: tuple[str, str], *, has_release: bool, check_digits: bool) -> dict:
		ver, prev = vers
		spec, fake_run = cls._make_release_env(ver, prev, has_release=has_release)
		with patch('subprocess.run', side_effect=fake_run):
			return spec.evaluate_repo(mod, offline=False, check_version_digits=True if check_digits else None)
	# 2026-12-30 "Enforce single-digit minor and patch Composer release versions by default":
	# https://github.com/dmitry-ai/harness/issues/1316
	# @used-by :meth:`T166._eval_mock_repo()`
	# @used-by :meth:`T166.t11()`
	# @used-by :meth:`T166.t5()`
	# @used-by :meth:`T166.t6()`
	# @used-by :meth:`T166.t8()`
	# @used-by :meth:`T166.t9()`
	@staticmethod
	def _make_release_env(ver: str, prev: str, *, has_release: bool) -> tuple[ModuleReleaseSpecification, object]:
		sha, prev_sha = ('a' * 40, 'b' * 40)
		out_map = {'rev-parse': sha, 'status': '', 'for-each-ref': f'{sha}\t\t{ver}\n{prev_sha}\t\t{prev}\n', 'rev-list': f'{sha}\n{prev_sha}\n', 'merge-base': '', 'ls-remote': f'{sha}\trefs/tags/{ver}\n{prev_sha}\trefs/tags/{prev}\n'}
		fake_run = lambda cmd, **_kw: SimpleNamespace(returncode=0, stdout=next((v for k, v in out_map.items() if k in cmd), ''), stderr='')
		rel_obj = {'body': '', 'draft': False, 'name': '', 'prerelease': False, 'tag_name': ver} if has_release else None
		# 2026-12-31
		# "Add transactional verify-before-tag release publishing and Packagist parity":
		# https://github.com/dmitry-ai/harness/issues/1547
		return (ModuleReleaseSpecification(packagist_lookup_fn=lambda _p: None, release_lookup_fn=lambda _s, _t: rel_obj, remote_tags_fn=lambda _r: {ver: sha}), fake_run)
	# 2026-12-30 "Enforce single-digit minor and patch Composer release versions by default":
	# https://github.com/dmitry-ai/harness/issues/1316
	# @used-by :meth:`T166.t2()`
	@staticmethod
	def _pre_ctx(target: Path, new_text: str, base_text: str):
		_, ctx = StageAdapter.for_pre_tool({'cwd': str(target.parent), 'toolCall': {'args': {'Path': str(target)}, 'name': 'edit_file'}}, raw_text=new_text, baseline_text=base_text)
		return ctx
	# 2026-12-30 "Enforce single-digit minor and patch Composer release versions by default":
	# https://github.com/dmitry-ai/harness/issues/1316
	# @used-by :meth:`T166.t7()`
	@staticmethod
	def _run_close_verify(mod: Path, policy: TurnAspectPolicy | None, seen: list[bool]) -> None:
		gate = SimpleNamespace(root=mod)
		cache = SimpleNamespace(dirty_referencing_issue=lambda *_a, **_k: [], find_commit_for_issue=lambda *_a, **_k: 'a' * 40, is_commit_on_upstream=lambda *_a, **_k: True)
		with patch.object(StageAdapter, 'resolve_live_policy', return_value=TurnAspectPolicy.empty()), patch.object(EvidenceWorkspace, 'find_tracked_child_issues', return_value=[]), patch('agent_tools.repo_tag_gate.finalize_commit_close_check', return_value={'commit_sha': 'a' * 40, 'pushed': True, 'verified': True}), patch.object(ModuleReleaseSpecification, 'commit_touches_programming', return_value=True), patch.object(ModuleReleaseSpecification, 'verify_release_error', side_effect=lambda _r, **kw: (seen.append(bool(kw.get('check_version_digits', True))), None)[1]):
			if None is policy:
				IssueCloseVerifier(gate).verify('o/r', 1, git_cache=cache)
			else:
				with IssueCloseVerifier.scoped_policy(policy):
					IssueCloseVerifier(gate).verify('o/r', 1, git_cache=cache)
	# 2026-12-30 "Enforce single-digit minor and patch Composer release versions by default":
	# https://github.com/dmitry-ai/harness/issues/1316
	# @used-by :meth:`T166.t10()`
	# @used-by :meth:`T166.t11()`
	@staticmethod
	def _run_lib_turn_audit(lib: Path, ap: dict) -> dict:
		ws = SimpleNamespace(evidence_issue_files=lambda *_a, **_k: [], evidence_issue_state=lambda *_a, **_k: None, find_local_code_repo=lambda *_a, **_k: None, origin_repo_slug=lambda *_a, **_k: 'o/r')
		aud = TurnAuditor(lib, {'touched_files': [str(lib / 'composer.json')]}, turn_state={'aspect_policy': ap}, workspace=ws)
		aud.git_cache = SimpleNamespace(has_dirty_for_paths=lambda *_a, **_k: False, latest_commit_urls_for_files=lambda *_a, **_k: set())
		pp = SimpleNamespace(code_repos=(), data_dir=lib / 'data', evidence_dir=lib / 'ev', similar_projects=(), turns_dir=lib / 'turns')
		with patch.object(StageAdapter, 'resolve_live_policy', return_value=TurnAspectPolicy.empty()), patch.object(CompetingTurnChecker, 'has_competing', return_value=False), patch('agent_tools.path_registry.project_paths', return_value=pp), patch.object(RepoGate, 'is_issue_tracked', lambda s: s.root == lib), patch.object(ParityAuditor, 'audit', return_value={}), patch.object(OrphanTurnIssueSpecification, 'audit_turn', return_value=[]), patch.object(WorktreePathResolver, 'resolve', return_value=(lib, 'composer.json')):
			return aud.audit()
	# 2026-12-30 "Enforce single-digit minor and patch Composer release versions by default":
	# https://github.com/dmitry-ai/harness/issues/1316
	# @used-by :meth:`T166.t7()`
	@staticmethod
	def _run_turn_audit(mod: Path, ap: dict | None, seen: list[bool]) -> None:
		ws = SimpleNamespace(evidence_issue_files=lambda *_a, **_k: [], evidence_issue_state=lambda *_a, **_k: None, find_local_code_repo=lambda *_a, **_k: None, origin_repo_slug=lambda *_a, **_k: 'o/r')
		eff_ap = ap if None is not ap else {'effective': {'grants': {}, 'restrictions': {}}, 'policy_sha256': 'e0'}
		aud = TurnAuditor(mod, {'touched_files': [str(mod / 'composer.json')]}, turn_state={'aspect_policy': eff_ap}, workspace=ws)
		aud.git_cache = SimpleNamespace(has_dirty_for_paths=lambda *_a, **_k: False, latest_commit_urls_for_files=lambda *_a, **_k: set())
		pp = SimpleNamespace(code_repos=(), data_dir=mod / 'data', evidence_dir=mod / 'ev', similar_projects=(), turns_dir=mod / 'turns')
		with patch.object(StageAdapter, 'resolve_live_policy', return_value=TurnAspectPolicy.empty()), patch.object(CompetingTurnChecker, 'has_competing', return_value=False), patch('agent_tools.path_registry.project_paths', return_value=pp), patch.object(RepoGate, 'is_issue_tracked', lambda s: s.root == mod), patch.object(ParityAuditor, 'audit', return_value={}), patch.object(OrphanTurnIssueSpecification, 'audit_turn', return_value=[]), patch.object(ModuleReleaseSpecification, 'audit_turn_repo', side_effect=lambda _r, _p, **kw: (seen.append(bool(kw.get('check_version_digits', True))), [])[1]), patch.object(WorktreePathResolver, 'resolve', return_value=(mod, 'composer.json')), patch('agent_tools.tdd.diff_executability.check_touched_mixed_commit_warning', return_value=None):
			aud.audit()
	# 2026-12-30 "Enforce single-digit minor and patch Composer release versions by default":
	# https://github.com/dmitry-ai/harness/issues/1316
	# @used-by :meth:`T166._seed_hot_fixtures()`
	# @used-by :meth:`T166.t12()`
	# @used-by :meth:`T166.t2()`
	# @used-by :meth:`T166.t3()`
	# @used-by :meth:`T166.t5()`
	@staticmethod
	def _seed_pkg(mod: Path, name: str, pkg_type: str, ver: str) -> Path:
		(mod / '.git').mkdir(parents=True, exist_ok=True)
		(mod / '.git/config').write_text('[remote "origin"]\n\turl = https://github.com/example-test/mod.git\n', encoding='utf-8')
		cj = mod / 'composer.json'
		cj.write_text(json.dumps({'name': name, 'type': pkg_type, 'version': ver}), encoding='utf-8')
		return cj
	# 2026-12-30 "Enforce single-digit minor and patch Composer release versions by default":
	# https://github.com/dmitry-ai/harness/issues/1316
	# @used-by tests/161–180/166.py
	@classmethod
	def _seed_hot_fixtures(cls) -> tuple[tuple[Path, Path, Path, Path], tuple[Path, Path, Path], Path, tuple[Path, Path, Path], tuple[Path, Path, Path]]:
		r4, r6, r7, r8, r9 = (cls._case_dir('t4'), cls._case_dir('t6'), cls._case_dir('t7'), cls._case_dir('t8'), cls._case_dir('t9'))
		t4_m = (r4 / 'leg', r4 / 'pend', r4 / 'sb', r4 / 'so')
		for mp, ver in zip(t4_m, ('11.6.18', '11.6.19', '11.6.19', '11.7.0')):
			cls._seed_pkg(mp, 'mage2pro/core', 'magento2-module', ver)
		m6b, m6l, m7, m8l, m8o, m9v, m9d = (r6 / 'core-bad', r6 / 'core-leg', r7 / 'mod', r8 / 'lib', r8 / 'core-ok', r9 / 'vcs-lib', r9 / 'mod-diff')
		cls._seed_pkg(m6b, 'mage2pro/core', 'magento2-module', '11.6.19')
		cls._seed_pkg(m6l, 'mage2pro/core', 'magento2-module', '11.6.18')
		m7.mkdir(parents=True, exist_ok=True)
		(m7 / 'composer.json').write_text(json.dumps({'name': 'ngp/core', 'type': 'magento2-module', 'version': '0.1.14'}), encoding='utf-8')
		cls._seed_pkg(m8l, 'mage2pro/xml', 'library', '1.2.10')
		cls._seed_pkg(m8o, 'mage2pro/core', 'magento2-module', '11.7.0')
		(m9v / '.git').mkdir(parents=True, exist_ok=True)
		(m9v / '.git/config').write_text('[remote "origin"]\n\turl = https://github.com/example-test/vcs.git\n', encoding='utf-8')
		(m9v / 'composer.json').write_text(json.dumps({'name': 'mage2pro/vcs', 'type': 'library'}), encoding='utf-8')
		cls._seed_pkg(m9d, 'mage2pro/core', 'magento2-module', '11.6.18')
		return (t4_m, (r6, m6b, m6l), m7, (r8, m8l, m8o), (r9, m9v, m9d))
# 2026-12-30 "Enforce single-digit minor and patch Composer release versions by default":
# https://github.com/dmitry-ai/harness/issues/1316
T166._T4_MODS, T166._T6_FIX, T166._T7_MOD, T166._T8_FIX, T166._T9_FIX = T166._seed_hot_fixtures()
T166._WARM = (AppRegistry.find_aspect_spec('magento.composer_version_digits'), AppRegistry.find_aspect_spec('magento.module_release'), AppRegistry.load_symbol('magento', 'module_release_spec'), AspectCatalog.default_registry(), EmergencyCompletionSpecification, PlanDeliverableSpecification, TurnAuditor(T166._case_dir('warm'), {'touched_files': []}).audit(), completion_core, diff_executability, python_integrity, repo_tag_gate)
