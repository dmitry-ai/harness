# 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import patch
# 2026-12-31
# "Support per-file Magento verification receipts in release and close gates":
# https://github.com/dmitry-ai/harness/issues/1472
from Df.Apps.Magento.Common.MagentoWorkspaceRouter import MagentoWorkspaceRouter
from Df.Apps.Magento.ModuleRelease.ModuleReleaseSpecification import ModuleReleaseSpecification
from Df.Apps.Magento.Verify.MagentoReleaseVerificationPolicy import MagentoReleaseVerificationPolicy
from Df.Apps.Magento.Verify.MagentoWorktreeAnalysisSandbox import MagentoWorktreeAnalysisSandbox
from Df.Harness.App.AppRegistry import AppRegistry
from Df.Harness.Aspect.StageAdapter import StageAdapter
from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
# 2026-12-31
# "Fix T201.t4 finalize_commit_close_check patch target": https://github.com/dmitry-ai/harness/issues/1542
from Df.Harness.Gate.RepoTagGate import RepoTagGate
from Df.Harness.Git.IssueCloseVerifier import IssueCloseVerifier
from Df.Harness.Git.VerificationSpecResolver import VerificationSpecResolver
from Df.Harness.Issue.EvidenceWorkspace import EvidenceWorkspace
import atexit
import tempfile
import unittest
# 2026-12-31
# "Enforce Magento PHPStan and IDEA receipts across release and close gates":
# https://github.com/dmitry-ai/harness/issues/1453
class T201(unittest.TestCase):
	_PHP = '<?php\n'
	_TMP: Path | None = None
	# 2026-12-31
	# "Enforce Magento PHPStan and IDEA receipts across release and close gates":
	# https://github.com/dmitry-ai/harness/issues/1453
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		wt_root = Path(__file__).resolve().parents[2]
		self.assertIs(MagentoReleaseVerificationPolicy, AppRegistry.load_symbol('magento', 'release_verification_policy', primary=wt_root))
		ws, mod, empty_mod = self._seed_env(self._base() / 't1')
		self.assertEqual([], MagentoReleaseVerificationPolicy.missing_receipt_errors(empty_mod, project_root=ws, m_latest_root=ws))
		errs0 = MagentoReleaseVerificationPolicy.missing_receipt_errors(mod, project_root=ws, m_latest_root=ws)
		self.assertTrue(2 == len(errs0) and any(('magento_phpstan' in e for e in errs0)) and any(('magento_idea_inspect' in e for e in errs0)))
		MagentoWorktreeAnalysisSandbox.write_receipt(ws, 'magento_phpstan', mod, {'level': '2', 'problem_count': 0, 'valid': True})
		MagentoWorktreeAnalysisSandbox.write_receipt(ws, 'magento_idea_inspect', mod, {'min_severity': 'ERROR', 'problem_count': 0, 'valid': True})
		self.assertEqual(2, len(MagentoReleaseVerificationPolicy.missing_receipt_errors(mod, project_root=ws, m_latest_root=ws)))
		MagentoWorktreeAnalysisSandbox.write_receipt(ws, 'magento_phpstan', mod, {'level': '5', 'problem_count': 0, 'valid': True})
		MagentoWorktreeAnalysisSandbox.write_receipt(ws, 'magento_idea_inspect', mod, {'min_severity': 'WARNING', 'problem_count': 0, 'valid': True})
		self.assertEqual([], MagentoReleaseVerificationPolicy.missing_receipt_errors(mod, project_root=ws, m_latest_root=ws))
		(mod / 'Plugin/A.php').write_text(self._PHP + '// drift\n', encoding='utf-8')
		self.assertEqual(2, len(MagentoReleaseVerificationPolicy.missing_receipt_errors(mod, project_root=ws, m_latest_root=ws)))
	# 2026-12-31
	# "Enforce Magento PHPStan and IDEA receipts across release and close gates":
	# https://github.com/dmitry-ai/harness/issues/1453
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		ws, mod, empty_mod = self._seed_env(self._base() / 't2')
		reg = SimpleNamespace(env={}, raw={'repo_verification': {}}, resolved_variables={})
		with patch('Df.Harness.Git.VerificationSpecResolver.load_registry', return_value=reg):
			spec = VerificationSpecResolver(mod, mod, slug='mage2pro/demo').resolve()
			spec_empty = VerificationSpecResolver(empty_mod, empty_mod, slug='mage2pro/empty').resolve()
		self.assertIsNotNone(spec)
		self.assertTrue('magento-phpstan-check' in spec['test_command'] and str(mod.resolve()) in spec['test_command'] and '.' == spec['test_cwd'])
		self.assertIsNone(spec_empty)
		self.assertIsNone(MagentoReleaseVerificationPolicy.auto_verification_spec(ws))
	# 2026-12-31
	# "Enforce Magento PHPStan and IDEA receipts across release and close gates":
	# https://github.com/dmitry-ai/harness/issues/1453
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		ws, mod, _ = self._seed_env(self._base() / 't3')
		payload = {'body': '', 'draft': False, 'name': '', 'prerelease': False, 'tag_name': '1.0.1'}
		opts = {'is_create': True, 'is_magento': True, 'project_root': ws, 'require_bump': False}
		waive = TurnAspectPolicy(grants={MagentoReleaseVerificationPolicy.ASPECT_ID: frozenset({'any'})}, policy_sha256='w1')
		# 2026-12-31
		# "Support per-file Magento verification receipts in release and close gates":
		# https://github.com/dmitry-ai/harness/issues/1472
		# 2027-01-01
		# "Enforce PHPStan release verification across Strict, Freestyle, and Emergency modes":
		# https://github.com/dmitry-ai/harness/issues/1656
		fail_stan = lambda *_a, **_k: {'errors': ['stan boom'], 'valid': False}
		with patch.object(MagentoWorkspaceRouter, 'DEFAULT_M_LATEST', ws):
			with patch.object(StageAdapter, 'resolve_live_policy', return_value=TurnAspectPolicy.empty()):
				with self.assertRaisesRegex(RuntimeError, 'PHPStan|magento_phpstan'):
					ModuleReleaseSpecification.validate_github_release(mod, '1.0.1', payload, opts={**opts, 'phpstan_runner_fn': fail_stan})
			with patch.object(StageAdapter, 'resolve_live_policy', return_value=waive):
				with self.assertRaisesRegex(RuntimeError, 'stan boom'):
					ModuleReleaseSpecification.validate_github_release(mod, '1.0.1', payload, opts={**opts, 'phpstan_runner_fn': fail_stan})
			MagentoWorktreeAnalysisSandbox.write_receipt(ws, 'magento_phpstan', mod, {'level': 'max', 'problem_count': 0, 'valid': True})
			with patch.object(StageAdapter, 'resolve_live_policy', return_value=waive):
				ModuleReleaseSpecification.validate_github_release(mod, '1.0.1', payload, opts=opts)
			MagentoWorktreeAnalysisSandbox.write_receipt(ws, 'magento_idea_inspect', mod, {'min_severity': 'WARNING', 'problem_count': 0, 'valid': True})
			with patch.object(StageAdapter, 'resolve_live_policy', return_value=TurnAspectPolicy.empty()):
				ModuleReleaseSpecification.validate_github_release(mod, '1.0.1', payload, opts=opts)
	# 2026-12-31
	# "Enforce Magento PHPStan and IDEA receipts across release and close gates":
	# https://github.com/dmitry-ai/harness/issues/1453
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		ws, mod, _ = self._seed_env(self._base() / 't4')
		gate = SimpleNamespace(root=mod)
		cache = SimpleNamespace(dirty_referencing_issue=lambda *_a, **_k: [], find_commit_for_issue=lambda *_a, **_k: 'a' * 40, is_commit_on_upstream=lambda *_a, **_k: True)
		waive = TurnAspectPolicy(grants={MagentoReleaseVerificationPolicy.ASPECT_ID: frozenset({'any'})}, policy_sha256='w2')
		# 2026-12-31
		# "Support per-file Magento verification receipts in release and close gates":
		# https://github.com/dmitry-ai/harness/issues/1472
		# 2026-12-31
		# "Fix T201.t4 finalize_commit_close_check patch target":
		# https://github.com/dmitry-ai/harness/issues/1542
		with IssueCloseVerifier.scoped_linkage(skip=True), patch.object(MagentoWorkspaceRouter, 'DEFAULT_M_LATEST', ws), patch.object(StageAdapter, 'resolve_live_policy', return_value=TurnAspectPolicy.empty()), patch.object(EvidenceWorkspace, 'find_tracked_child_issues', return_value=[]), patch.object(RepoTagGate, 'finalize_close_check', return_value={'commit_sha': 'a' * 40, 'pushed': True, 'verified': True}), patch.object(ModuleReleaseSpecification, 'commit_touches_programming', return_value=True), patch.object(ModuleReleaseSpecification, 'verify_release_error', return_value=None):
			with self.assertRaisesRegex(ValueError, 'magento_phpstan'):
				IssueCloseVerifier(gate).verify('mage2pro/demo', 1, project_root=ws, git_cache=cache)
			with IssueCloseVerifier.scoped_policy(waive):
				self.assertTrue(IssueCloseVerifier(gate).verify('mage2pro/demo', 1, project_root=ws, git_cache=cache)['verified'])
			MagentoWorktreeAnalysisSandbox.write_receipt(ws, 'magento_phpstan', mod, {'level': '5', 'problem_count': 0, 'valid': True})
			MagentoWorktreeAnalysisSandbox.write_receipt(ws, 'magento_idea_inspect', mod, {'min_severity': 'WARNING', 'problem_count': 0, 'valid': True})
			self.assertTrue(IssueCloseVerifier(gate).verify('mage2pro/demo', 1, project_root=ws, git_cache=cache)['verified'])
	# 2026-12-31
	# "Enforce Magento PHPStan and IDEA receipts across release and close gates":
	# https://github.com/dmitry-ai/harness/issues/1453
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		ws, mod, _ = self._seed_env(self._base() / 't5')
		mirror = ws / 'store/vendor/mage2pro/demo'
		(mirror / 'Plugin').mkdir(parents=True, exist_ok=True)
		(mirror / 'Plugin/A.php').write_text(self._PHP, encoding='utf-8')
		MagentoWorktreeAnalysisSandbox.write_receipt(ws, 'magento_phpstan', mirror, {'level': '5', 'problem_count': 0, 'valid': True})
		MagentoWorktreeAnalysisSandbox.write_receipt(ws, 'magento_idea_inspect', mirror, {'min_severity': 'WARNING', 'problem_count': 0, 'valid': True})
		self.assertEqual([], MagentoReleaseVerificationPolicy.missing_receipt_errors(mod, project_root=ws, m_latest_root=ws))
		client_store, client_mod, other_ws = (self._base() / 't5/client_store', self._base() / 't5/client_store/vendor/acme/mod', self._base() / 't5/other_ws')
		for d in (client_store / 'app/etc', client_mod / 'Model', other_ws):
			d.mkdir(parents=True, exist_ok=True)
		(client_store / 'vendor/autoload.php').write_text(self._PHP, encoding='utf-8')
		(client_mod / 'composer.json').write_text('{"name":"acme/mod","type":"magento2-module","version":"1.0.1"}', encoding='utf-8')
		(client_mod / 'Model/X.php').write_text(self._PHP, encoding='utf-8')
		MagentoWorktreeAnalysisSandbox.write_receipt(client_store, 'magento_phpstan', client_mod, {'level': '5', 'problem_count': 0, 'valid': True})
		MagentoWorktreeAnalysisSandbox.write_receipt(client_store, 'magento_idea_inspect', client_mod, {'min_severity': 'WARNING', 'problem_count': 0, 'valid': True})
		self.assertEqual([], MagentoReleaseVerificationPolicy.missing_receipt_errors(client_mod, project_root=other_ws, m_latest_root=ws))
	# 2026-12-31
	# "Support per-file Magento verification receipts in release and close gates":
	# https://github.com/dmitry-ai/harness/issues/1472
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		ws, mod, wt_copy = self._seed_git_legacy('t6')
		git_fn = self._fake_git_runner({'diff-tree': 'Plugin/A.php\ncomposer.json\n'})
		with patch.object(MagentoReleaseVerificationPolicy, 'DEFAULT_GIT_RUNNER', staticmethod(git_fn)):
			errs0 = MagentoReleaseVerificationPolicy.missing_receipt_errors(mod, project_root=ws, m_latest_root=ws, commit_sha='b' * 40)
			self.assertTrue(2 == len(errs0) and all(('Plugin/A.php' in e and 'Legacy/Old.php' not in e for e in errs0)))
			MagentoWorktreeAnalysisSandbox.write_file_receipts(ws, 'magento_phpstan', (wt_copy,), {'level': '2', 'problem_count': 0, 'valid': True})
			MagentoWorktreeAnalysisSandbox.write_file_receipts(ws, 'magento_idea_inspect', (wt_copy,), {'min_severity': 'ERROR', 'problem_count': 0, 'valid': True})
			self.assertEqual(2, len(MagentoReleaseVerificationPolicy.missing_receipt_errors(mod, project_root=ws, m_latest_root=ws, commit_sha='b' * 40)))
			MagentoWorktreeAnalysisSandbox.write_file_receipts(ws, 'magento_phpstan', (wt_copy,), {'level': '5', 'problem_count': 0, 'valid': True})
			MagentoWorktreeAnalysisSandbox.write_file_receipts(ws, 'magento_idea_inspect', (wt_copy,), {'min_severity': 'WARNING', 'problem_count': 0, 'valid': True})
			self.assertEqual([], MagentoReleaseVerificationPolicy.missing_receipt_errors(mod, project_root=ws, m_latest_root=ws, commit_sha='b' * 40))
			(mod / 'Plugin/A.php').write_text(self._PHP + '// drift\n', encoding='utf-8')
			self.assertEqual(2, len(MagentoReleaseVerificationPolicy.missing_receipt_errors(mod, project_root=ws, m_latest_root=ws, commit_sha='b' * 40)))
	# 2026-12-31
	# "Support per-file Magento verification receipts in release and close gates":
	# https://github.com/dmitry-ai/harness/issues/1472
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		ws, mod, _ = self._seed_git_legacy('t7')
		s1, s2 = ('1' * 40, '2' * 40)
		git_fn = self._fake_git_runner({'diff': 'Plugin/A.php\n', 'for-each-ref': f'{s1}\t\t1.0.0\n{s2}\t\t1.0.1\n{s1}\t\t2026-12-31\n', 'rev-list': f'{s2}\n{s1}\n', 'rev-parse': f'{s2}\n'})
		with patch.object(MagentoReleaseVerificationPolicy, 'DEFAULT_GIT_RUNNER', staticmethod(git_fn)):
			self.assertEqual(2, len(MagentoReleaseVerificationPolicy.missing_receipt_errors(mod, project_root=ws, m_latest_root=ws)))
			MagentoWorktreeAnalysisSandbox.write_file_receipts(ws, 'magento_phpstan', (mod / 'Plugin/A.php',), {'level': '5', 'problem_count': 0, 'valid': True})
			MagentoWorktreeAnalysisSandbox.write_file_receipts(ws, 'magento_idea_inspect', (mod / 'Plugin/A.php',), {'min_severity': 'WARNING', 'problem_count': 0, 'valid': True})
			self.assertEqual([], MagentoReleaseVerificationPolicy.missing_receipt_errors(mod, project_root=ws, m_latest_root=ws))
		with patch.object(MagentoReleaseVerificationPolicy, 'DEFAULT_GIT_RUNNER', staticmethod(self._fake_git_runner({'diff-tree': 'composer.json\nDeleted.php\n'}))):
			self.assertEqual([], MagentoReleaseVerificationPolicy.missing_receipt_errors(mod, project_root=ws, m_latest_root=ws, commit_sha='c' * 40))
	# 2026-12-31
	# "Support per-file Magento verification receipts in release and close gates":
	# https://github.com/dmitry-ai/harness/issues/1472
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		ws, mod, _ = self._seed_git_legacy('t8')
		sha = '2' * 40
		gate = SimpleNamespace(root=mod)
		cache = SimpleNamespace(dirty_referencing_issue=lambda *_a, **_k: [], find_commit_for_issue=lambda *_a, **_k: sha, is_commit_on_upstream=lambda *_a, **_k: True)
		MagentoWorktreeAnalysisSandbox.write_file_receipts(ws, 'magento_phpstan', (mod / 'Plugin/A.php',), {'level': '5', 'problem_count': 0, 'valid': True})
		MagentoWorktreeAnalysisSandbox.write_file_receipts(ws, 'magento_idea_inspect', (mod / 'Plugin/A.php',), {'min_severity': 'WARNING', 'problem_count': 0, 'valid': True})
		# 2026-12-31
		# "Fix T201.t4 finalize_commit_close_check patch target":
		# https://github.com/dmitry-ai/harness/issues/1542
		with IssueCloseVerifier.scoped_linkage(skip=True), patch.object(MagentoWorkspaceRouter, 'DEFAULT_M_LATEST', ws), patch.object(MagentoReleaseVerificationPolicy, 'DEFAULT_GIT_RUNNER', staticmethod(self._fake_git_runner({'diff-tree': 'Plugin/A.php\n'}))), patch.object(StageAdapter, 'resolve_live_policy', return_value=TurnAspectPolicy.empty()), patch.object(EvidenceWorkspace, 'find_tracked_child_issues', return_value=[]), patch.object(RepoTagGate, 'finalize_close_check', return_value={'commit_sha': sha, 'pushed': True, 'verified': True}), patch.object(ModuleReleaseSpecification, 'commit_touches_programming', return_value=True), patch.object(ModuleReleaseSpecification, 'verify_release_error', return_value=None):
			self.assertTrue(IssueCloseVerifier(gate).verify('mage2pro/demo', 2, project_root=ws, git_cache=cache)['verified'])
	# 2027-01-01
	# "Enforce PHPStan release verification across Strict, Freestyle, and Emergency modes":
	# https://github.com/dmitry-ai/harness/issues/1656
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		ws, mod, _ = self._seed_env(self._base() / 't9')
		calls: list[tuple[tuple[Path, ...], Any]] = []
		ok_stan = lambda tgts, **kw: (calls.append((tuple(tgts), kw.get('project_root'))), {'valid': True})[1]
		fs_user, fs_intr, emerg = (TurnAspectPolicy.empty().with_freestyle(True, intrinsic=False), TurnAspectPolicy.empty().with_freestyle(True, intrinsic=True), TurnAspectPolicy.empty().with_emergency(True))
		with patch.object(StageAdapter, 'resolve_live_policy', return_value=fs_user):
			r_fs = MagentoReleaseVerificationPolicy.verify_release_receipts(mod, project_root=ws, m_latest_root=ws, phpstan_runner_fn=ok_stan)
			self.assertTrue(r_fs['phpstan_autorun'] and 1 == len(calls) and (mod.resolve(),) == calls[0][0])
			with self.assertRaisesRegex(RuntimeError, 'Emergency Mode'):
				MagentoReleaseVerificationPolicy.verify_release_receipts(mod, project_root=ws, m_latest_root=ws, skip_verify_emergency=True, skip_verify_reason='hotfix')
		with patch.object(StageAdapter, 'resolve_live_policy', return_value=fs_intr), self.assertRaisesRegex(RuntimeError, 'magento_idea_inspect'):
			MagentoReleaseVerificationPolicy.verify_release_receipts(mod, project_root=ws, m_latest_root=ws, phpstan_runner_fn=ok_stan)
		with patch.object(StageAdapter, 'resolve_live_policy', return_value=emerg):
			r_e1 = MagentoReleaseVerificationPolicy.verify_release_receipts(mod, project_root=ws, m_latest_root=ws, phpstan_runner_fn=ok_stan)
			self.assertTrue(r_e1['phpstan_autorun'] and 3 == len(calls))
			with self.assertRaisesRegex(ValueError, '--reason'):
				MagentoReleaseVerificationPolicy.verify_release_receipts(mod, project_root=ws, m_latest_root=ws, skip_verify_emergency=True, skip_verify_reason='  ')
			r_e2 = MagentoReleaseVerificationPolicy.verify_release_receipts(mod, project_root=ws, m_latest_root=ws, phpstan_runner_fn=ok_stan, skip_verify_emergency=True, skip_verify_reason='live outage hotfix')
			self.assertTrue(r_e2['skip_verify_emergency'] and (not r_e2['phpstan_autorun']) and 3 == len(calls))
	# 2027-01-01
	# "Enforce PHPStan release verification across Strict, Freestyle, and Emergency modes":
	# https://github.com/dmitry-ai/harness/issues/1656
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		ws, mod, _ = self._seed_git_legacy('t10')
		ml, cs, empty_ml = (self._base() / 't10/ml', self._base() / 't10/cs', self._base() / 't10/empty_ml')
		ml_s, c_mod = (ml / 'Ⰿ/≻/♕/⛯/𝐖/2/latest/⛯', self._base() / 't10/wt-acme')
		for d in (ml_s / 'app/etc', ml_s / 'vendor/mage2pro/demo', cs / 'app/etc', cs / 'vendor', c_mod / 'Model', empty_ml):
			d.mkdir(parents=True, exist_ok=True)
		(ml_s / 'vendor/autoload.php').write_text(self._PHP, encoding='utf-8')
		(ml_s / 'vendor/mage2pro/demo/composer.json').write_text('{"name":"mage2pro/demo","type":"magento2-module","version":"1.0.0"}', encoding='utf-8')
		(cs / 'vendor/autoload.php').write_text(self._PHP, encoding='utf-8')
		(c_mod / 'composer.json').write_text('{"name":"acme/m","type":"magento2-module","version":"1.0.1"}', encoding='utf-8')
		(c_mod / 'Model/X.php').write_text(self._PHP, encoding='utf-8')
		s1, s2 = ('1' * 40, '2' * 40)
		git_fn = self._fake_git_runner({'diff': 'Plugin/A.php\n', 'for-each-ref': f'{s1}\t\t1.0.0\n{s2}\t\t1.0.1\n', 'rev-list': f'{s2}\n{s1}\n', 'rev-parse': f'{s2}\n'})
		calls: list[tuple[tuple[Path, ...], Any]] = []
		ok_stan = lambda tgts, **kw: (calls.append((tuple(tgts), kw.get('project_root'))), {'valid': True})[1]
		fs_user = TurnAspectPolicy.empty().with_freestyle(True, intrinsic=False)
		with patch.object(MagentoReleaseVerificationPolicy, 'DEFAULT_GIT_RUNNER', staticmethod(git_fn)), patch.object(StageAdapter, 'resolve_live_policy', return_value=fs_user):
			MagentoReleaseVerificationPolicy.verify_release_receipts(mod, project_root=ws, m_latest_root=ml, phpstan_runner_fn=ok_stan)
			MagentoReleaseVerificationPolicy.verify_release_receipts(c_mod, project_root=cs, m_latest_root=empty_ml, phpstan_runner_fn=ok_stan)
		self.assertEqual([(((mod / 'Plugin/A.php').resolve(),), None), ((c_mod.resolve(),), cs)], calls)
	# 2026-12-31
	# "Enforce Magento PHPStan and IDEA receipts across release and close gates":
	# https://github.com/dmitry-ai/harness/issues/1453
	# @used-by :meth:`T201._seed_git_legacy()`
	# @used-by :meth:`T201.t1()`
	# @used-by :meth:`T201.t10()`
	# @used-by :meth:`T201.t2()`
	# @used-by :meth:`T201.t3()`
	# @used-by :meth:`T201.t4()`
	# @used-by :meth:`T201.t5()`
	# @used-by :meth:`T201.t9()`
	@classmethod
	def _base(cls) -> Path:
		if None is cls._TMP:
			td = tempfile.TemporaryDirectory()
			atexit.register(td.cleanup)
			cls._TMP = Path(td.name).resolve()
		return cls._TMP
	# 2026-12-31
	# "Support per-file Magento verification receipts in release and close gates":
	# https://github.com/dmitry-ai/harness/issues/1472
	# @used-by :meth:`T201.t10()`
	# @used-by :meth:`T201.t6()`
	# @used-by :meth:`T201.t7()`
	# @used-by :meth:`T201.t8()`
	@staticmethod
	def _fake_git_runner(outputs: dict[str, str]):
		# @used-by :meth:`T201._fake_git_runner()`
		def _run(cmd: list[str], **_kw) -> SimpleNamespace:
			sub = next((tok for tok in cmd if tok in outputs), '')
			return SimpleNamespace(returncode=0 if sub else 1, stderr='', stdout=outputs.get(sub, ''))
		return _run
	# 2026-12-31
	# "Enforce Magento PHPStan and IDEA receipts across release and close gates":
	# https://github.com/dmitry-ai/harness/issues/1453
	# @used-by :meth:`T201._seed_git_legacy()`
	# @used-by :meth:`T201.t1()`
	# @used-by :meth:`T201.t2()`
	# @used-by :meth:`T201.t3()`
	# @used-by :meth:`T201.t4()`
	# @used-by :meth:`T201.t5()`
	# @used-by :meth:`T201.t9()`
	@classmethod
	def _seed_env(cls, root: Path) -> tuple[Path, Path, Path]:
		ws, m_root = (root / 'm', root / 'm/store')
		mod, empty_mod = (root / 'wt-demo', root / 'wt-empty')
		for d in (ws / 'ꘖ/data', m_root / 'app/etc', m_root / 'vendor/mage2pro/demo', mod / 'Plugin', empty_mod):
			d.mkdir(parents=True, exist_ok=True)
		(m_root / 'vendor/autoload.php').write_text(cls._PHP, encoding='utf-8')
		(m_root / 'vendor/mage2pro/demo/composer.json').write_text('{"name":"mage2pro/demo","type":"magento2-module","version":"1.0.0"}', encoding='utf-8')
		(mod / 'composer.json').write_text('{"name":"mage2pro/demo","type":"magento2-module","version":"1.0.1"}', encoding='utf-8')
		(mod / 'Plugin/A.php').write_text(cls._PHP, encoding='utf-8')
		(empty_mod / 'composer.json').write_text('{"name":"mage2pro/empty","type":"magento2-module","version":"1.0.1"}', encoding='utf-8')
		return (ws, mod, empty_mod)
	# 2026-12-31
	# "Support per-file Magento verification receipts in release and close gates":
	# https://github.com/dmitry-ai/harness/issues/1472
	# @used-by :meth:`T201.t10()`
	# @used-by :meth:`T201.t6()`
	# @used-by :meth:`T201.t7()`
	# @used-by :meth:`T201.t8()`
	@classmethod
	def _seed_git_legacy(cls, name: str) -> tuple[Path, Path, Path]:
		ws, mod, _ = cls._seed_env(cls._base() / name)
		(mod / '.git').mkdir(exist_ok=True)
		(mod / 'Legacy').mkdir(exist_ok=True)
		(mod / 'Legacy/Old.php').write_text(cls._PHP + 'class Old {}\n', encoding='utf-8')
		wt_copy = cls._base() / f'{name}/other-wt/Plugin/A.php'
		wt_copy.parent.mkdir(parents=True, exist_ok=True)
		wt_copy.write_text(cls._PHP, encoding='utf-8')
		return (ws, mod, wt_copy)
if '__main__' == __name__:
	unittest.main()