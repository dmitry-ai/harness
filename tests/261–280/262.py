# 2027-01-02 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from enum import StrEnum
from pathlib import Path
from Df.Apps.Magento.Common.MagentoPathLayout import MagentoPathLayout as ML
from Df.Apps.Magento.Common.MagentoPathNameContract import MagentoPathNameContract as M
from Df.Harness.Path.Layout import Layout
from Df.Harness.Path.PathNameContract import PathNameContract as N
from Df.Harness.Path.Urls import Urls
import json
import sys
import tempfile
import unittest
# 2027-01-02
# "Add canonical path and URL composition facades": https://github.com/dmitry-ai/harness/issues/1717
class T262(unittest.TestCase):
	# 2027-01-02
	# "Add canonical path and URL composition facades": https://github.com/dmitry-ai/harness/issues/1717
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		for cls in (N, M):
			self.assertTrue(issubclass(cls, StrEnum))
			self.assertTrue(10 < len(cls))
			for item in cls:
				self.assertTrue(bool(item.value))
				self.assertNotIn('/', item.value)
				self.assertNotIn('\\', item.value)
		for sym in (N, Layout, Urls):
			mod = sys.modules[sym.__module__]
			self.assertTrue(sym.__module__.startswith('Df.Harness.Path.'))
			self.assertFalse(any((str(getattr(val, '__module__', '') or getattr(val, '__name__', '')).startswith('Df.Apps') for val in vars(mod).values())))
		self.assertTrue(M.__module__.startswith('Df.Apps.Magento.Common.'))
		self.assertTrue(ML.__module__.startswith('Df.Apps.Magento.Common.'))
	# 2027-01-02
	# "Add canonical path and URL composition facades": https://github.com/dmitry-ai/harness/issues/1717
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			proj = Path(td).resolve() / 'p'
			tracked = proj / N.AGENT / N.ARTIFACTS / N.DELIVERABLES
			tracked.mkdir(parents=True)
			(tracked / N.V3_SENTINEL).write_text('{"version": 3}\n', encoding='utf-8')
			self.assertEqual(tracked / N.TURNS, Layout.turns_dir(proj))
			self.assertEqual(tracked / N.TURNS, Layout.turns_dir(proj, fast=True))
			self.assertEqual(tracked / N.KB, Layout.kb_dir(proj))
			self.assertEqual(tracked / N.KB / N.EVIDENCE, Layout.evidence_dir(proj, fast=True))
			self.assertEqual(proj / N.AGENT / N.ARTIFACTS / N.INTERMEDIARY / 'c', Layout.local(proj, 'c'))
			self.assertFalse((proj / N.AGENT / N.ARTIFACTS / N.INTERMEDIARY / N.GITIGNORE).exists())
			Layout.local(proj, 'c', fast=True, ensure_gitignore=True)
			Layout.temp(proj, N.SCRATCH, ensure_gitignore=True)
			self.assertEqual(b'*\n', (proj / N.AGENT / N.ARTIFACTS / N.INTERMEDIARY / N.GITIGNORE).read_bytes())
			self.assertEqual(b'*\n', (proj / N.AGENT / N.RECYCLABLE / N.GITIGNORE).read_bytes())
	# 2027-01-02
	# "Add canonical path and URL composition facades": https://github.com/dmitry-ai/harness/issues/1717
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		self.assertEqual('https://example.com', Urls.origin('example.com'))
		self.assertEqual('http://[::1]:8080', Urls.origin('::1', scheme='http', port=8080))
		self.assertEqual('http://[::1]:8080', Urls.origin('[::1]', scheme='http', port=8080))
		self.assertEqual('http://127.0.0.1:9222/json/version', Urls.loopback(9222, 'json', 'version'))
		self.assertEqual('https://github.com/dmitry-ai/harness/issues/1717', Urls.github_issue('dmitry-ai', 'harness', 1717))
		self.assertEqual('https://github.com/dmitry-ai/harness/blob/2027-01-02/scripts/a.py', Urls.github_blob('dmitry-ai', 'harness', '2027-01-02', 'scripts', 'a.py'))
		self.assertEqual('https://api.github.com/repos/dmitry-ai/harness/issues/1717', Urls.github_repo_api('dmitry-ai', 'harness', 'issues', '1717'))
		self.assertEqual('https://github.com/a/b', Urls.join('https://github.com/', '/a/', '/b'))
		for bad in (('', {}), ('example.com:8080', {}), ('example.com', {'scheme': 'http://evil'}), ('example.com', {'port': 70000}), ('example.com', {'port': True})):
			with self.assertRaises(ValueError):
				Urls.origin(bad[0], **bad[1])
	# 2027-01-02
	# "Add canonical path and URL composition facades": https://github.com/dmitry-ai/harness/issues/1717
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			proj = Path(td).resolve() / 'mproj'
			tracked = proj / N.AGENT / N.ARTIFACTS / N.DELIVERABLES
			tracked.mkdir(parents=True)
			(tracked / N.V3_SENTINEL).write_text(json.dumps({'version': 3}), encoding='utf-8')
			loc = proj / N.AGENT / N.ARTIFACTS / N.INTERMEDIARY
			self.assertEqual(loc / M.CATALOGS / M.CORE_HELPER_CATALOG, ML.core_helper_cache_dir(proj))
			self.assertEqual(loc / M.CATALOGS / M.EXEMPLAR_CACHE, ML.exemplar_cache_dir(proj))
			self.assertEqual(loc / M.CATALOGS / M.EXEMPLAR_PRIME, ML.exemplar_prime_dir(proj))
			self.assertEqual(loc / M.VERIFY_RECEIPTS, ML.verify_receipts_dir(proj))
			self.assertEqual(loc / M.PHPSTAN / 's1', ML.phpstan_cache_dir(proj, 's1'))
			self.assertEqual(loc / M.DEPLOY / M.STAGED / 'r1', ML.deploy_staged_dir(proj, 'r1'))
			self.assertEqual(loc / M.DEPLOY / M.DEFERRED_LOCK_SYNC_JSON, ML.deferred_lock_sync_file(proj))
			cands = ML.verify_receipts_candidates(proj)
			self.assertEqual((loc / M.VERIFY_RECEIPTS, proj / N.AGENT / N.DATA / M.LEGACY_VERIFY_RECEIPTS, proj / N.META_LEGACY / N.AGENT / N.DATA / M.LEGACY_VERIFY_RECEIPTS), cands)
			self.assertFalse((loc / N.GITIGNORE).exists())
			self.assertEqual('https://github.com/magento/magento2.git', ML.official_git_repo_url())
	# 2027-01-02
	# "Add canonical path and URL composition facades": https://github.com/dmitry-ai/harness/issues/1717
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			v2 = Path(td).resolve() / 'v2'
			(v2 / N.AGENT / N.DATA).mkdir(parents=True)
			self.assertEqual(v2 / N.AGENT / N.KB, Layout.kb_dir(v2))
			self.assertEqual(v2 / N.AGENT / N.KB, Layout.kb_dir(v2, fast=True))
			self.assertEqual(v2 / N.AGENT / N.KB / N.EVIDENCE, Layout.evidence_dir(v2))
			self.assertEqual(v2 / N.AGENT / N.DATA / N.TURNS, Layout.turns_dir(v2, fast=True))
			self.assertEqual(v2 / N.AGENT / N.ENVIRONMENTS_JSON, Layout.environments_file(v2))
			self.assertEqual(v2 / N.AGENT / N.APPS / M.MAGENTO / M.CONFIG_JSON, ML.app_config_file(v2))
			self.assertEqual(v2 / N.AGENT / N.DATA / M.LEGACY_VERIFY_RECEIPTS, ML.verify_receipts_dir(v2))
			Layout.local(v2, 'x', fast=True, ensure_gitignore=True)
			self.assertFalse((v2 / N.AGENT / N.ARTIFACTS).exists())
			ov = Path(td).resolve() / 'ov'
			tracked = ov / N.AGENT / N.ARTIFACTS / N.DELIVERABLES
			tracked.mkdir(parents=True)
			(tracked / N.V3_SENTINEL).write_text('{"version": 3}\n', encoding='utf-8')
			(tracked / N.PATHS_JSON).write_text(json.dumps({'paths': {'turns_dir': '${PROJECT_ROOT}/custom-turns'}, 'version': 1}), encoding='utf-8')
			self.assertEqual(ov / 'custom-turns', Layout.turns_dir(ov))
			self.assertEqual(ov / 'Ⰿ/≻/♕/⛯/𝐖/2/latest/⛯/vendor/mage2pro/core', ML.m_latest_core_dir(ov))
	# 2027-01-02
	# "Add canonical path and URL composition facades": https://github.com/dmitry-ai/harness/issues/1717
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			proj = Path(td).resolve() / 'p'
			tracked = proj / N.AGENT / N.ARTIFACTS / N.DELIVERABLES
			tracked.mkdir(parents=True)
			(tracked / N.V3_SENTINEL).write_text('{"version": 3}\n', encoding='utf-8')
			self.assertEqual(tracked / N.ARCH_REVIEWS / 'p', Layout.arch_reviews_dir(proj, 'p', fast=True))
			self.assertEqual(tracked / 'x', Layout.data_candidates(proj, 'x', fast=True)[0])
			self.assertEqual(proj / N.GIT / 'HEAD', Layout.git_dir(proj, 'HEAD'))
			self.assertEqual(proj / N.IDEA / 'misc.xml', Layout.idea_dir(proj, 'misc.xml'))
			self.assertEqual(proj / N.AGENT / N.RECYCLABLE / N.LOCKS / 'a', Layout.locks_dir(proj, 'a', fast=True))
			self.assertEqual(tracked / N.PATHS_JSON, Layout.paths_overlay_file(proj, fast=True))
			self.assertEqual(proj / N.AGENT / N.RECYCLABLE / N.SCRATCH / 'a.txt', Layout.scratch_dir(proj, 'a.txt', fast=True))
			self.assertEqual(proj / N.AGENT / N.RECYCLABLE / 't', Layout.temp_candidates(proj, 't', fast=True)[0])
			self.assertEqual(proj / N.AGENT / N.RECYCLABLE / N.WORKTREES / 'w', Layout.worktrees_dir(proj, 'w', fast=True))
	# 2027-01-02
	# "Add canonical path and URL composition facades": https://github.com/dmitry-ai/harness/issues/1717
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			proj = Path(td).resolve() / 'mp'
			tracked = proj / N.AGENT / N.ARTIFACTS / N.DELIVERABLES
			tracked.mkdir(parents=True)
			(tracked / N.V3_SENTINEL).write_text('{"version": 3}\n', encoding='utf-8')
			loc, tmp = (proj / N.AGENT / N.ARTIFACTS / N.INTERMEDIARY, proj / N.AGENT / N.RECYCLABLE)
			self.assertFalse(ML.has_app_config(proj, fast=True))
			self.assertEqual(proj / M.CORE / M.LIB, ML.core_lib_dir(proj))
			self.assertEqual(loc / M.DEPLOY / M.DEFERRED_LOCK_SYNC_JSON, ML.deferred_lock_sync_candidates(proj, fast=True)[0])
			self.assertEqual(loc / M.DEPLOY / M.DRY_RUN_STAGE / 'd', ML.deploy_dry_run_stage_dir(proj, 'd', fast=True))
			self.assertEqual(loc / M.DEPLOY / M.LEASES / 'l', ML.deploy_leases_dir(proj, 'l', fast=True))
			self.assertEqual(loc / M.DEPLOY / M.ROLLBACK_STAGE / 'r', ML.deploy_rollback_stage_dir(proj, 'r', fast=True))
			self.assertEqual(loc / M.IDEA_INSPECT / 'i1', ML.idea_inspect_dir(proj, 'i1', fast=True))
			self.assertEqual(tmp / M.IDEA_INSPECT_SANDBOX / 's1', ML.idea_sandbox_dir(proj, 's1', fast=True))
			self.assertEqual(tmp / N.STAGING / 'a.tgz', ML.snapshot_staging_dir(proj, 'a.tgz', fast=True))
			self.assertEqual(proj / M.APP / M.ETC / M.ENV_PHP, ML.store_app_etc(proj, M.ENV_PHP))
			self.assertEqual(proj / M.VENDOR / M.MAGE2PRO / M.CORE_PKG, ML.store_vendor(proj, M.MAGE2PRO, M.CORE_PKG))
			self.assertEqual(proj / M.VENDOR / M.MAGE2PRO / M.CORE_PKG, ML.vendor_mage2pro_core(proj))
if '__main__' == __name__:
	unittest.main()