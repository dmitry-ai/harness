# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
from Df.Apps.Magento.Common.CleanCoreReferenceProvider import CleanCoreReferenceProvider
from Df.Apps.Magento.Common.WinAdaptationCatalog import WinAdaptationCatalog
from Df.Core.Git.GitBatchBlobReader import GitBatchBlobReader
from Df.Harness.App.AppRegistry import AppRegistry
from Df.Harness.Aspect.Stage import Stage
from Df.Harness.Gate.NonPyCodeStyleSpecification import NonPyCodeStyleSpecification
from Df.Harness.Gate.RepoOwnershipSpecification import RepoOwnershipSpecification
from Df.Harness.Git.RepoGate import RepoGate
from Df.Harness.Issue.IssueFirstPreToolEvaluator import IssueFirstPreToolEvaluator
from Df.Harness.Issue.IssueFirstPreToolReceipt import IssueFirstPreToolReceipt
from Df.Harness.Tdd.DiffExecutability import DiffExecutability
from Df.Harness.Tdd.MechanicalExemption import MechanicalExemption
from agent_tools.path_registry import load_registry
import atexit
import json
import os
import tempfile
import unittest
# 2026-12-27 "Unblock canonical Magento Windows adaptations in upstream read-only repositories and client stores": https://github.com/dmitry-ai/harness/issues/1039
class T71(unittest.TestCase):
	_FX: tuple[Path, Path, Path, Path, Path] | None = None
	_WARM = (load_registry(), AppRegistry.load_symbol('magento', 'win_adaptation_catalog'), AppRegistry.load_symbol('magento', 'vendor_path_classifier'), CleanCoreReferenceProvider, NonPyCodeStyleSpecification(None, 'a.php', '', stage=Stage.PRE_TOOL).violations())
	_GET_CLEAN = "<?php\n$fileAbsolutePath = __DIR__ . '/' . $relativePath;\n"
	_GET_ADAPT = "<?php\n$fileAbsolutePath = str_replace('\\\\', '/', __DIR__) . '/' . $relativePath;\n"
	_GET_TAMPER = "<?php\n$fileAbsolutePath = str_replace('\\\\', '/', __DIR__) . '/' . $relativePath;\n$x = 1;\n"
	# 2026-12-27 "Unblock canonical Magento Windows adaptations in upstream read-only repositories and client stores": https://github.com/dmitry-ai/harness/issues/1039
	# @used-by :meth:`T71.t10()`
	# @used-by :meth:`T71.t11()`
	# @used-by :meth:`T71.t12()`
	# @used-by :meth:`T71.t13()`
	# @used-by :meth:`T71.t6()`
	# @used-by :meth:`T71.t7()`
	# @used-by :meth:`T71.t8()`
	# @used-by :meth:`T71.t9()`
	@classmethod
	def _fixtures(cls) -> tuple[Path, Path, Path, Path, Path]:
		if None is cls._FX:
			tmp = tempfile.TemporaryDirectory()
			atexit.register(tmp.cleanup)
			root = Path(tmp.name).resolve()
			store, m2v = cls._seed_composer_store(root)
			(store / 'bin').mkdir(parents=True, exist_ok=True)
			(store / 'bin/magento').write_text('#!/usr/bin/env php\n', encoding='utf-8')
			up = cls._seed_v2_repo(root / 'up', 'https://github.com/magento/magento2.git')
			cli = cls._seed_v2_repo(root / 'cli', 'https://github.com/keyclampstore-com/m.git')
			cls._FX = (root, store, m2v, up, cli)
		return cls._FX
	# 2026-12-27 "Unblock canonical Magento Windows adaptations in upstream read-only repositories and client stores": https://github.com/dmitry-ai/harness/issues/1039
	# @used-by :meth:`T71._fixtures()`
	# @used-by :meth:`T71.t2()`
	# @used-by :meth:`T71.t3()`
	@staticmethod
	def _seed_v2_repo(root: Path, origin_url: str) -> Path:
		code = root / '\u2c0f/\u227b/\u2655/\u26ef'
		(root / '\ua616').mkdir(parents=True, exist_ok=True)
		(code / '.git').mkdir(parents=True, exist_ok=True)
		(code / '.git/config').write_text(f'[remote "origin"]\n\turl = {origin_url}\n', encoding='utf-8')
		(code / 'pub').mkdir(parents=True, exist_ok=True)
		(code / 'pub/get.php').write_text(T71._GET_CLEAN, encoding='utf-8', newline='\n')
		return code
	# 2026-12-27 "Unblock canonical Magento Windows adaptations in upstream read-only repositories and client stores": https://github.com/dmitry-ai/harness/issues/1039
	# @used-by :meth:`T71._fixtures()`
	# @used-by :meth:`T71.t12()`
	# @used-by :meth:`T71.t4()`
	# @used-by :meth:`T71.t5()`
	@staticmethod
	def _seed_composer_store(root: Path) -> tuple[Path, Path]:
		store, m2v = (root / 'store', root / 'm2v')
		(store / '.git').mkdir(parents=True, exist_ok=True)
		(store / '.git/config').write_text('[core]\n', encoding='utf-8')
		(store / 'pub').mkdir(parents=True, exist_ok=True)
		(store / 'composer.json').write_text(json.dumps({'require': {'magento/product-community-edition': '2.4.8-p3'}}), encoding='utf-8')
		(store / 'pub/get.php').write_text(T71._GET_CLEAN, encoding='utf-8', newline='\n')
		dist = m2v / '2.4.8-p3'
		(dist / 'pub').mkdir(parents=True, exist_ok=True)
		(dist / 'pub/get.php').write_text(T71._GET_CLEAN, encoding='utf-8', newline='\n')
		return (store, m2v)
	# 2026-12-27 "Unblock canonical Magento Windows adaptations in upstream read-only repositories and client stores": https://github.com/dmitry-ai/harness/issues/1039
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		reg = load_registry()
		self.assertIn('magento/magento2', reg.upstream_readonly_repos)
		self.assertTrue(RepoOwnershipSpecification.is_upstream_readonly_repo('Magento/Magento2'))
		self.assertTrue(RepoOwnershipSpecification.is_upstream_readonly_repo('magento/magento2ce'))
		self.assertFalse(RepoOwnershipSpecification.is_upstream_readonly_repo('dmitry-ai/harness'))
		self.assertFalse(RepoOwnershipSpecification.is_upstream_readonly_repo('keyclampstore-com/m'))
		self.assertFalse(RepoOwnershipSpecification.is_upstream_readonly_repo(None))
	# 2026-12-27 "Unblock canonical Magento Windows adaptations in upstream read-only repositories and client stores": https://github.com/dmitry-ai/harness/issues/1039
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			up = self._seed_v2_repo(Path(td) / 'up', 'https://github.com/magento/magento2.git')
			cli = self._seed_v2_repo(Path(td) / 'cli', 'https://github.com/keyclampstore-com/m.git')
			self.assertFalse(RepoGate(up).is_issue_tracked())
			self.assertTrue(RepoGate(cli).is_issue_tracked())
	# 2026-12-27 "Unblock canonical Magento Windows adaptations in upstream read-only repositories and client stores": https://github.com/dmitry-ai/harness/issues/1039
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			up = self._seed_v2_repo(Path(td) / 'up', 'https://github.com/magento/magento2.git')
			cli = self._seed_v2_repo(Path(td) / 'cli', 'https://github.com/keyclampstore-com/m.git')
			self.assertIsNone(IssueFirstPreToolEvaluator.resolve_target(up / 'pub/get.php'))
			self.assertIsNone(IssueFirstPreToolEvaluator('edit_file', {'Path': str(up / 'pub/get.php')}, {'cwd': str(up.parents[3])}).evaluate())
			self.assertEqual('keyclampstore-com/m', (IssueFirstPreToolEvaluator.resolve_target(cli / 'pub/get.php') or {}).get('repo_slug'))
			err = IssueFirstPreToolEvaluator('edit_file', {'Path': str(cli / 'pub/get.php')}, {'cwd': str(cli.parents[3])}).evaluate()
			self.assertIn('keyclampstore-com/m', err or '')
	# 2026-12-27 "Unblock canonical Magento Windows adaptations in upstream read-only repositories and client stores": https://github.com/dmitry-ai/harness/issues/1039
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			store, m2v = self._seed_composer_store(root)
			with patch.dict(os.environ, {'M2_VERSIONS_ROOT': str(m2v)}):
				self.assertTrue(WinAdaptationCatalog.matches_store_adaptation(store, store / 'pub/get.php', (self._GET_CLEAN, self._GET_ADAPT)))
				self.assertFalse(WinAdaptationCatalog.matches_store_adaptation(store, store / 'pub/get.php', (self._GET_CLEAN, self._GET_TAMPER)))
				self.assertFalse(WinAdaptationCatalog.matches_store_adaptation(store, store / 'pub/other.php', (self._GET_CLEAN, self._GET_ADAPT)))
			mono = root / 'mono'
			(mono / '.git').mkdir(parents=True, exist_ok=True)
			(mono / '.git/config').write_text('[core]\n', encoding='utf-8')
			(mono / 'lib/internal/Magento').mkdir(parents=True, exist_ok=True)
			(mono / 'composer.json').write_text(json.dumps({'name': 'magento/magento2'}), encoding='utf-8')
			with patch.dict(os.environ, {'M2_VERSIONS_ROOT': str(root / 'missing')}), patch.object(GitBatchBlobReader, 'read_batch_bytes', return_value={'HEAD:pub/get.php': self._GET_CLEAN.encode('utf-8')}):
				self.assertTrue(WinAdaptationCatalog.matches_store_adaptation(mono, mono / 'pub/get.php', (self._GET_CLEAN, self._GET_ADAPT)))
				self.assertFalse(WinAdaptationCatalog.matches_store_adaptation(mono, mono / 'pub/get.php', (self._GET_CLEAN, self._GET_TAMPER)))
	# 2026-12-27 "Unblock canonical Magento Windows adaptations in upstream read-only repositories and client stores": https://github.com/dmitry-ai/harness/issues/1039
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			store, m2v = self._seed_composer_store(Path(td).resolve())
			with patch.dict(os.environ, {'M2_VERSIONS_ROOT': str(m2v)}), patch.object(MechanicalExemption, 'find_matching_recipes', return_value=[]):
				self.assertEqual('canonical_win_adaptation', DiffExecutability.classify_text_diff(store / 'pub/get.php', self._GET_CLEAN, self._GET_ADAPT, repo_root=store, project_root=store))
				self.assertTrue(DiffExecutability.is_non_executable_diff(store / 'pub/get.php', self._GET_CLEAN, self._GET_ADAPT, repo_root=store, project_root=store))
				self.assertEqual('executable', DiffExecutability.classify_text_diff(store / 'pub/get.php', self._GET_CLEAN, self._GET_TAMPER, repo_root=store, project_root=store))
				self.assertFalse(DiffExecutability.is_non_executable_diff(store / 'pub/get.php', self._GET_CLEAN, self._GET_TAMPER, repo_root=store, project_root=store))
	# 2026-12-27 "Unblock canonical Magento Windows adaptations in upstream read-only repositories and client stores": https://github.com/dmitry-ai/harness/issues/1039
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		_, store, m2v, _, _ = self._fixtures()
		blobs_ok = {'BASE:pub/get.php': self._GET_CLEAN.encode('utf-8'), 'HEAD:pub/get.php': self._GET_ADAPT.encode('utf-8')}
		blobs_bad = {'BASE:pub/get.php': self._GET_CLEAN.encode('utf-8'), 'HEAD:pub/get.php': self._GET_TAMPER.encode('utf-8')}
		with patch.dict(os.environ, {'M2_VERSIONS_ROOT': str(m2v)}), patch.object(MechanicalExemption, 'find_matching_recipes', return_value=[]), patch.object(DiffExecutability, '_DiffExecutability__git_diff_entries', return_value=[('M', 'pub/get.php', None)]):
			with patch.object(GitBatchBlobReader, 'read_batch_bytes', return_value=blobs_ok):
				ok = DiffExecutability.classify_git_range(store, 'BASE', 'HEAD', project_root=store)
			with patch.object(GitBatchBlobReader, 'read_batch_bytes', return_value=blobs_bad):
				bad = DiffExecutability.classify_git_range(store, 'BASE', 'HEAD', project_root=store)
		self.assertFalse(ok['is_executable'])
		self.assertEqual('canonical_win_adaptation', ok['classification'])
		self.assertTrue(bad['is_executable'])
	# 2026-12-27 "Unblock canonical Magento Windows adaptations in upstream read-only repositories and client stores": https://github.com/dmitry-ai/harness/issues/1039
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		_, store, _, _, _ = self._fixtures()
		php_src = "<?php\nuse Magento\\Framework\\UrlInterface;\n$a = 1;\n"
		for rel in ('pub/get.php', 'vendor/magento/module-catalog/Model/View/Asset/Image.php', 'app/code/Magento/Catalog/Model/View/Asset/Image.php'):
			self.assertEqual([], NonPyCodeStyleSpecification(store, rel, php_src, stage=Stage.PRE_TOOL).violations(), rel)
		owned = NonPyCodeStyleSpecification(store, 'vendor/mage2pro/core/Test.php', php_src, stage=Stage.PRE_TOOL).violations()
		self.assertTrue(any(('CODE-1' in m for m in owned)))
		self.assertTrue(any(('CODE-2' in m for m in owned)))
	# 2026-12-27 "Unblock canonical Magento Windows adaptations in upstream read-only repositories and client stores": https://github.com/dmitry-ai/harness/issues/1039
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		_, store, m2v, _, _ = self._fixtures()
		blobs_ok = {'HEAD:pub/get.php': self._GET_ADAPT.encode('utf-8')}
		blobs_bad = {'HEAD:pub/get.php': self._GET_TAMPER.encode('utf-8')}
		with patch.dict(os.environ, {'M2_VERSIONS_ROOT': str(m2v)}), patch.object(MechanicalExemption, 'find_matching_recipes', return_value=[]):
			self.assertEqual('canonical_win_adaptation', DiffExecutability.classify_text_diff(store / 'pub/get.php', None, self._GET_ADAPT, repo_root=store, project_root=store))
			self.assertEqual('executable', DiffExecutability.classify_text_diff(store / 'pub/get.php', None, self._GET_TAMPER, repo_root=store, project_root=store))
			with patch.object(GitBatchBlobReader, 'read_cached_head', return_value=None):
				self.assertEqual('canonical_win_adaptation', DiffExecutability.classify_git_path(store, 'pub/get.php', disk_text=self._GET_ADAPT, project_root=store))
				self.assertEqual('executable', DiffExecutability.classify_git_path(store, 'pub/get.php', disk_text=self._GET_TAMPER, project_root=store))
			with patch.object(DiffExecutability, '_DiffExecutability__git_diff_entries', return_value=[('A', 'pub/get.php', None)]):
				with patch.object(GitBatchBlobReader, 'read_batch_bytes', return_value=blobs_ok):
					self.assertFalse(DiffExecutability.classify_git_range(store, 'BASE', 'HEAD', project_root=store)['is_executable'])
				with patch.object(GitBatchBlobReader, 'read_batch_bytes', return_value=blobs_bad):
					self.assertTrue(DiffExecutability.classify_git_range(store, 'BASE', 'HEAD', project_root=store)['is_executable'])
	# 2026-12-27 "Unblock canonical Magento Windows adaptations in upstream read-only repositories and client stores": https://github.com/dmitry-ai/harness/issues/1039
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		_, _, _, up, cli = self._fixtures()
		up_tgts = IssueFirstPreToolReceipt._IssueFirstPreToolReceipt__resolve_shell_targets((), (up,), (), ())
		cli_tgts = IssueFirstPreToolReceipt._IssueFirstPreToolReceipt__resolve_shell_targets((), (cli,), (), ())
		self.assertEqual([], up_tgts)
		self.assertEqual(['keyclampstore-com/m'], [t['repo_slug'] for t in cli_tgts])
	# 2026-12-27 "Unblock canonical Magento Windows adaptations in upstream read-only repositories and client stores": https://github.com/dmitry-ai/harness/issues/1039
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		root, store, m2v, _, _ = self._fixtures()
		proj = root / 'proj_custom'
		(proj / '\ua616/apps/magento').mkdir(parents=True, exist_ok=True)
		(proj / '\ua616/apps/magento/config.json').write_text(json.dumps({'reference_policy': {'local_versions_root_var': 'CUSTOM_M2V'}, 'schema_version': 1}), encoding='utf-8')
		(proj / '\ua616/paths.json').write_text(json.dumps({'variables': {'CUSTOM_M2V': m2v.as_posix()}, 'version': 1}), encoding='utf-8')
		with patch.dict(os.environ, {'CUSTOM_M2V': '', 'M2_VERSIONS_ROOT': ''}), patch.object(MechanicalExemption, 'find_matching_recipes', return_value=[]):
			self.assertTrue(WinAdaptationCatalog.matches_store_adaptation(store, store / 'pub/get.php', (self._GET_CLEAN, self._GET_ADAPT), project_root=proj))
			self.assertEqual('canonical_win_adaptation', DiffExecutability.classify_text_diff(store / 'pub/get.php', self._GET_CLEAN, self._GET_ADAPT, repo_root=store, project_root=proj))
	# 2026-12-27 "Unblock canonical Magento Windows adaptations in upstream read-only repositories and client stores": https://github.com/dmitry-ai/harness/issues/1039
	# @used-by :mod:`unittest`
	def t11(self) -> None:
		root, store, m2v, up, _ = self._fixtures()
		with patch.object(IssueFirstPreToolEvaluator, 'extract_antigravity_events', side_effect=AssertionError('transcript read')) as mock_ext:
			self.assertIsNone(IssueFirstPreToolEvaluator('edit_file', {'Path': str(up / 'pub/get.php')}, {'cwd': str(up.parents[3]), 'transcriptPath': str(root / 't.jsonl')}).evaluate())
			mock_ext.assert_not_called()
		php_src = "<?php\nuse Magento\\Framework\\UrlInterface;\n$a = 1;\n"
		self.assertEqual([], NonPyCodeStyleSpecification(store, 'pub/GET.PHP', php_src, stage=Stage.PRE_TOOL).violations())
		with patch.dict(os.environ, {'M2_VERSIONS_ROOT': str(m2v)}), patch.object(MechanicalExemption, 'find_matching_recipes', return_value=[]):
			self.assertEqual('canonical_win_adaptation', DiffExecutability.classify_text_diff(store / 'pub/GET.PHP', self._GET_CLEAN, self._GET_ADAPT, repo_root=store, project_root=store))
	# 2026-12-27 "Unblock canonical Magento Windows adaptations in upstream read-only repositories and client stores": https://github.com/dmitry-ai/harness/issues/1039
	# @used-by :mod:`unittest`
	def t12(self) -> None:
		root, _, m2v, _, _ = self._fixtures()
		cwd_proj, cli_proj = (root / 'cwd_paths_only', root / 'cli_paths_only')
		(cwd_proj / '\ua616').mkdir(parents=True, exist_ok=True)
		(cwd_proj / '\ua616/paths.json').write_text(json.dumps({'version': 1}), encoding='utf-8')
		(cli_proj / '\ua616').mkdir(parents=True, exist_ok=True)
		(cli_proj / '\ua616/paths.json').write_text(json.dumps({'variables': {'M2_VERSIONS_ROOT': m2v.as_posix()}, 'version': 1}), encoding='utf-8')
		cli_store, _ = self._seed_composer_store(cli_proj)
		with patch.dict(os.environ, {'M2_VERSIONS_ROOT': ''}), patch.object(MechanicalExemption, 'find_matching_recipes', return_value=[]):
			self.assertEqual('canonical_win_adaptation', DiffExecutability.classify_text_diff(cli_store / 'pub/get.php', self._GET_CLEAN, self._GET_ADAPT, repo_root=cli_store, project_root=cwd_proj))
			self.assertEqual('executable', DiffExecutability.classify_text_diff(cli_store / 'pub/get.php', self._GET_CLEAN, self._GET_TAMPER, repo_root=cli_store, project_root=cwd_proj))
	# 2026-12-27 "Unblock canonical Magento Windows adaptations in upstream read-only repositories and client stores": https://github.com/dmitry-ai/harness/issues/1039
	# @used-by :mod:`unittest`
	def t13(self) -> None:
		root = self._fixtures()[0]
		mono = root / 'mono_f6'
		(mono / '.git').mkdir(parents=True, exist_ok=True)
		(mono / '.git/config').write_text('[core]\n', encoding='utf-8')
		(mono / 'lib/internal/Magento').mkdir(parents=True, exist_ok=True)
		(mono / 'composer.json').write_text(json.dumps({'name': 'magento/magento2'}), encoding='utf-8')
		ok_b = {'BASE:pub/get.php': self._GET_CLEAN.encode('utf-8'), 'HEAD:pub/get.php': self._GET_ADAPT.encode('utf-8')}
		bad_b = {'BASE:pub/get.php': self._GET_CLEAN.encode('utf-8'), 'HEAD:pub/get.php': self._GET_TAMPER.encode('utf-8')}
		with patch.dict(os.environ, {'M2_VERSIONS_ROOT': str(root / 'no_m2v')}), patch.object(MechanicalExemption, 'find_matching_recipes', return_value=[]):
			with patch.object(DiffExecutability, '_DiffExecutability__git_diff_entries', return_value=[('M', 'pub/get.php', None)]):
				with patch.object(GitBatchBlobReader, 'read_batch_bytes', return_value=bad_b):
					self.assertTrue(DiffExecutability.classify_git_range(mono, 'BASE', 'HEAD', project_root=mono)['is_executable'])
				with patch.object(GitBatchBlobReader, 'read_batch_bytes', return_value=ok_b):
					self.assertFalse(DiffExecutability.classify_git_range(mono, 'BASE', 'HEAD', project_root=mono)['is_executable'])
			with patch.object(DiffExecutability, '_DiffExecutability__git_diff_entries', return_value=[('A', 'pub/get.php', None)]), patch.object(GitBatchBlobReader, 'read_batch_bytes', return_value={'HEAD:pub/get.php': self._GET_ADAPT.encode('utf-8')}):
				self.assertTrue(DiffExecutability.classify_git_range(mono, 'BASE', 'HEAD', project_root=mono)['is_executable'])