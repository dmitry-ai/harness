# 2026-12-28 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from Df.Apps.Magento.Aspect.CorePatchAnnotationSpecification import CorePatchAnnotationSpecification
from Df.Apps.Magento.Aspect.VendorPatchHygieneCheck import VendorPatchHygieneCheck
from Df.Apps.Magento.Cli.MagentoCliAdapter import MagentoCliAdapter
from Df.Apps.Magento.Common.CleanCoreReferenceProvider import CleanCoreReferenceProvider
from Df.Apps.Magento.Common.MagentoMonorepoPathMapper import MagentoMonorepoPathMapper
from Df.Apps.Magento.Common.MagentoProjectConfig import MagentoProjectConfig
from Df.Apps.Magento.Sync import CoreBaselineStager as cbs_mod
from Df.Apps.Magento.Sync.CoreBaselineStager import CoreBaselineStager
from Df.Apps.Magento.Sync.CoreModificationAuditor import CoreModificationAuditor
from Df.Apps.Magento.Sync.GitignoreRegistrySynchronizer import GitignoreRegistrySynchronizer
from Df.Apps.Magento.Sync.MagentoSnapshotReconciler import MagentoSnapshotReconciler
# 2026-12-29
# "Encapsulate Magento snapshot pull options in frozen SnapshotPullRequest":
# https://github.com/dmitry-ai/harness/issues/1201
from Df.Apps.Magento.Sync.SnapshotPullRequest import SnapshotPullRequest
from Df.Harness.Deploy.SshPosixTransport import SshPosixTransport
from Df.Harness.lib import cli_registry_defs
from agent_tools.path_registry import project_paths
import argparse
import atexit
import io
import json
import tarfile
import tempfile
import unittest
# 2026-12-28
# "Enforce read-only magento-sync diagnostics with explicit stage-core-baseline staging":
# https://github.com/dmitry-ai/harness/issues/1140
class T104(unittest.TestCase):
	_FX: dict[str, tuple[Path, Path, MagentoProjectConfig]] = {}
	_WARM = (project_paths(Path(__file__).resolve().parents[2]), VendorPatchHygieneCheck, CorePatchAnnotationSpecification)
	_td: tempfile.TemporaryDirectory[str] | None = None
	# 2026-12-28
	# "Enforce read-only magento-sync diagnostics with explicit stage-core-baseline staging":
	# https://github.com/dmitry-ai/harness/issues/1140
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		store, ref_root, cfg = self._FX['t1']
		root = store.parent
		prov = CleanCoreReferenceProvider(store, config=cfg, local_versions_root=ref_root)
		self.assertTrue(prov.is_package_version_matched('magento/module-email'))
		self.assertFalse(prov.is_package_version_matched('magento/module-catalog'))
		self.assertFalse(prov.is_package_version_matched('magento/module-unknown'))
		(ref_root / '2.4.7-p4/vendor/magento/module-email').rmdir()
		self.assertFalse(prov.is_package_version_matched('magento/module-email'))
		mapper = MagentoMonorepoPathMapper({'magento/module-email': 'app/code/Magento/Email'}, pkg_versions={'magento/module-email': '101.0.0'})
		prov_m = CleanCoreReferenceProvider(store, config=cfg, monorepo_mapper=mapper, git_blob_fn=lambda _t, _p: None)
		self.assertTrue(prov_m.is_package_version_matched('magento/module-email'))
		self.assertFalse(prov_m.is_package_version_matched('magento/module-catalog'))
		bare = root / 'bare'
		bare.mkdir()
		(bare / 'composer.lock').write_text(json.dumps({'packages': [{'name': 'magento/module-email', 'version': '101.0.0'}]}), encoding='utf-8')
		self.assertFalse(CleanCoreReferenceProvider(bare, config=cfg, monorepo_mapper=mapper, git_blob_fn=lambda _t, _p: None).is_package_version_matched('magento/module-email'))
	# 2026-12-28
	# "Enforce read-only magento-sync diagnostics with explicit stage-core-baseline staging":
	# https://github.com/dmitry-ai/harness/issues/1140
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		store, ref_root, cfg = self._FX['t2']
		ref_v = ref_root / '2.4.7-p4'
		(ref_v / 'vendor/magento/module-email/Filter.php').write_text('<?php\n$a = 1;\n', encoding='utf-8', newline='\n')
		(store / 'vendor/magento/module-email/Filter.php').write_text('<?php\n$a = 2;\n$b = 3;\n', encoding='utf-8', newline='\n')
		(store / 'vendor/magento/module-email/Deferred.php').write_text('<?php\nclass Deferred {}\n', encoding='utf-8', newline='\n')
		(store / 'vendor/magento/module-email/.github/workflows').mkdir(parents=True)
		(store / 'vendor/magento/module-email/.github/workflows/ci.yml').write_text('name: ci\n', encoding='utf-8')
		(store / 'vendor/magento/module-catalog/Upgraded.php').write_text('<?php\n', encoding='utf-8')
		(ref_v / 'lib/web/icon.png').write_bytes(b'\x89PNG\r\n\x00\x01')
		(store / 'lib/web/icon.png').write_bytes(b'\x89PNG\r\n\x00\x02')
		(store / '.gitignore').write_text('*\n!*/', encoding='utf-8', newline='\n')
		res = CoreModificationAuditor(store, cfg, reference_provider=CleanCoreReferenceProvider(store, config=cfg, local_versions_root=ref_root)).audit()
		self.assertEqual(('vendor/magento/module-email/Deferred.php',), res['patch_added_files'])
		self.assertIn('vendor/magento/module-email/Deferred.php', res['untracked_modifications'])
		self.assertNotIn('vendor/magento/module-catalog/Upgraded.php', res['patch_added_files'])
		self.assertNotIn('vendor/magento/module-email/.github/workflows/ci.yml', res['core_modifications'])
		self.assertEqual({'added_lines': 2, 'hunks': 1, 'removed_lines': 1, 'status': 'modified'}, res['diffs_summary']['vendor/magento/module-email/Filter.php'])
		self.assertEqual({'added_lines': 2, 'hunks': 1, 'removed_lines': 0, 'status': 'patch_added'}, res['diffs_summary']['vendor/magento/module-email/Deferred.php'])
		self.assertEqual('binary_modified', res['diffs_summary']['lib/web/icon.png']['status'])
	# 2026-12-28
	# "Enforce read-only magento-sync diagnostics with explicit stage-core-baseline staging":
	# https://github.com/dmitry-ai/harness/issues/1140
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		store, ref_root, cfg = self._FX['t3']
		(store / 'vendor/magento/module-email/Deferred.php').write_text('<?php\n// 2026-12-28 Dmitrii Fediuk https://github.com/o/r/issues/1\nclass Deferred {}\n', encoding='utf-8', newline='\n')
		(store / '.gitignore').write_text('*\n!*/\n# 2026-12-28 Dmitrii Fediuk https://github.com/o/r/issues/1\n!/vendor/magento/module-email/Deferred.php', encoding='utf-8', newline='\n')
		res = CoreModificationAuditor(store, cfg, reference_provider=CleanCoreReferenceProvider(store, config=cfg, local_versions_root=ref_root)).audit()
		self.assertEqual(('vendor/magento/module-email/Deferred.php',), res['patch_added_files'])
		self.assertEqual(((), ()), (res['untracked_modifications'], res['stale_clean_entries']))
		self.assertTrue(res['valid'])
	# 2026-12-28
	# "Enforce read-only magento-sync diagnostics with explicit stage-core-baseline staging":
	# https://github.com/dmitry-ai/harness/issues/1140
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		store, ref_root, cfg = self._FX['t4']
		(ref_root / '2.4.7-p4/lib/web/u.js').write_text('var a = 1;\n', encoding='utf-8', newline='\n')
		(store / 'lib/web/u.js').write_text('var a = 2;\n', encoding='utf-8', newline='\n')
		prov = CleanCoreReferenceProvider(store, config=cfg, local_versions_root=ref_root)
		syncer = GitignoreRegistrySynchronizer(store, cfg, reference_provider=prov)
		miss = syncer.sync(check=False)
		self.assertTrue(miss['read_only'] and (not miss['changed']) and (not miss['valid']) and (not miss['gitignore_exists']) and (not (store / '.gitignore').exists()))
		orig = '*\n!*/'
		(store / '.gitignore').write_text(orig, encoding='utf-8', newline='\n')
		res = syncer.sync(check=False)
		self.assertEqual((True, False, False, False, ('lib/web/u.js',), orig), (res['read_only'], res['changed'], res['in_sync'], res['valid'], res['added'], (store / '.gitignore').read_text(encoding='utf-8')))
	# 2026-12-28
	# "Enforce read-only magento-sync diagnostics with explicit stage-core-baseline staging":
	# https://github.com/dmitry-ai/harness/issues/1140
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		store, ref_root, cfg = self._FX['t5']
		(ref_root / '2.4.7-p4/lib/web/u.js').write_text('var a = 1;\n', encoding='utf-8', newline='\n')
		(store / 'lib/web/u.js').write_text('var a = 2;\n', encoding='utf-8', newline='\n')
		(store / '.gitignore').write_text('*\n!*/\n!/lib/web/u.js', encoding='utf-8', newline='\n')
		prov = CleanCoreReferenceProvider(store, config=cfg, local_versions_root=ref_root)
		syncer = GitignoreRegistrySynchronizer(store, cfg, reference_provider=prov)
		bad = syncer.sync(check=True)
		self.assertTrue((not bad['valid']) and (not bad['in_sync']) and (not bad['added']) and (not bad['removed']) and bool(bad['hygiene_violations']))
		(store / '.gitignore').write_text('*\n!*/\n# 2026-12-28 Dmitrii Fediuk https://github.com/o/r/issues/1\n!/lib/web/u.js', encoding='utf-8', newline='\n')
		(store / 'lib/web/u.js').write_text('// 2026-12-28 Dmitrii Fediuk https://github.com/o/r/issues/1\nvar a = 2;\n', encoding='utf-8', newline='\n')
		ok = syncer.sync(check=True)
		self.assertTrue(ok['valid'] and ok['in_sync'] and (not ok['hygiene_violations']))
		(store / '.gitignore').write_text('# 2026-12-28 Dmitrii Fediuk https://github.com/o/r/issues/1\n!/lib/web/u.js', encoding='utf-8', newline='\n')
		no_scaf = syncer.sync(check=True)
		self.assertTrue((not no_scaf['valid']) and any(("'*'" in e for e in no_scaf['hygiene_violations'])) and any(("'!*/'" in e for e in no_scaf['hygiene_violations'])))
	# 2026-12-28
	# "Enforce read-only magento-sync diagnostics with explicit stage-core-baseline staging":
	# https://github.com/dmitry-ai/harness/issues/1140
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		store, ref_root, cfg = self._FX['t6']
		root = store.parent
		clean_get = "<?php\n$fileAbsolutePath = __DIR__ . '/' . $relativePath;\n"
		(ref_root / '2.4.8-p5/pub/get.php').write_text(clean_get, encoding='utf-8', newline='\n')
		orig_gi = '*\n!*/\n# untouched'
		(store / '.gitignore').write_text(orig_gi, encoding='utf-8', newline='\n')
		inv = {'core_version': '2.4.8-p5', 'junk_hits': [], 'large_files': [], 'secret_hits': [], 'top_level': []}
		tar_gz = self._make_tar_gz({'./composer.lock': json.dumps({'packages': [{'name': 'magento/product-community-edition', 'version': '2.4.8-p5'}]}).encode('utf-8'), './pub/get.php': clean_get.encode('utf-8')})
		tr = SshPosixTransport(ssh_exe='ssh', runner_fn=lambda a, input_text=None, timeout=60.0: SimpleNamespace(returncode=0, stdout=json.dumps(inv), stderr=''), stream_runner_fn=lambda a, input_bytes, on_chunk, timeout=60.0: (on_chunk(tar_gz), (0, '', False))[1])
		# 2026-12-29
		# "Encapsulate Magento snapshot pull options in frozen SnapshotPullRequest":
		# https://github.com/dmitry-ai/harness/issues/1201
		pulled = MagentoSnapshotReconciler(root, store_root=store, config=cfg, transport=tr, local_versions_root=ref_root).pull_snapshot('production', SnapshotPullRequest(dry_run=False))
		gi_sync = pulled['gitignore_sync']
		self.assertTrue(pulled['valid'] and gi_sync['read_only'] and (not gi_sync['changed']) and ('pub/get.php' in gi_sync['added']) and orig_gi == (store / '.gitignore').read_text(encoding='utf-8'))
	# 2026-12-28
	# "Enforce read-only magento-sync diagnostics with explicit stage-core-baseline staging":
	# https://github.com/dmitry-ai/harness/issues/1140
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		store, ref_root, cfg = self._FX['t7']
		clean_b, dirty_b = (b'<?php\n$x = 1;\n', b'<?php\n// patched\n$x = 2;\n')
		rel = 'vendor/magento/module-email/Filter.php'
		tgt = store / rel
		(ref_root / '2.4.7-p4' / rel).write_bytes(clean_b)
		tgt.write_bytes(dirty_b)
		gi_txt = f'*\n!*/\n# 2026-12-28 Dmitrii Fediuk https://github.com/o/r/issues/1\n!/{rel}'
		(store / '.gitignore').write_text(gi_txt, encoding='utf-8', newline='\n')
		staged: dict[str, bytes] = {}
		prov = CleanCoreReferenceProvider(store, config=cfg, local_versions_root=ref_root)
		stager = CoreBaselineStager(store, cfg, reference_provider=prov, index_stage_fn=lambda _r, ents: (staged.update(ents), {k: f'oid-{i}' for i, k in enumerate(ents)})[1])
		res = stager.stage_baseline((rel,))
		self.assertTrue(res['valid'] and (not res['gitignore_sorted']) and (rel,) == res['staged_files'])
		self.assertEqual((clean_b, dirty_b, gi_txt.encode('utf-8')), (staged[rel], tgt.read_bytes(), staged['.gitignore']))
		self.assertEqual((), CorePatchAnnotationSpecification(prov).validate_staged(rel, staged[rel], status='A'))
	# 2026-12-28
	# "Enforce read-only magento-sync diagnostics with explicit stage-core-baseline staging":
	# https://github.com/dmitry-ai/harness/issues/1140
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		store, ref_root, cfg = self._FX['t8']
		(ref_root / '2.4.7-p4/lib/web/a.js').write_bytes(b'a\n')
		(ref_root / '2.4.7-p4/vendor/magento/module-email/Z.php').write_bytes(b'z\n')
		unsorted = '*\n!*/\n# 2026-12-28 Dmitrii Fediuk https://github.com/o/r/issues/2\n!/vendor/magento/module-email/Z.php\n# 2026-12-28 Dmitrii Fediuk https://github.com/o/r/issues/1\n!/lib/web/a.js'
		(store / '.gitignore').write_text(unsorted, encoding='utf-8', newline='\n')
		staged: dict[str, bytes] = {}
		prov = CleanCoreReferenceProvider(store, config=cfg, local_versions_root=ref_root)
		stager = CoreBaselineStager(store, cfg, reference_provider=prov, index_stage_fn=lambda _r, ents: (staged.update(ents), {k: '0' * 40 for k in ents})[1])
		res = stager.stage_baseline(('vendor/magento/module-email/Z.php', 'lib/web/a.js'), sort_gitignore=True)
		disk_gi = (store / '.gitignore').read_text(encoding='utf-8')
		self.assertTrue(res['valid'] and res['gitignore_sorted'] and disk_gi.index('!/lib/web/a.js') < disk_gi.index('!/vendor/magento/module-email/Z.php'))
		self.assertEqual(disk_gi.encode('utf-8'), staged['.gitignore'])
	# 2026-12-28
	# "Enforce read-only magento-sync diagnostics with explicit stage-core-baseline staging":
	# https://github.com/dmitry-ai/harness/issues/1140
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		store, ref_root, cfg = self._FX['t9']
		root = store.parent
		(ref_root / '2.4.7-p4/lib/web/a.js').write_bytes(b'a\n')
		calls: list[str] = []
		prov = CleanCoreReferenceProvider(store, config=cfg, local_versions_root=ref_root)
		stager = CoreBaselineStager(store, cfg, reference_provider=prov, index_stage_fn=lambda _r, ents: (calls.extend(ents), {k: '0' * 40 for k in ents})[1])
		for bad_args in ((), ('',), ('/',), ('./',), ('.gitignore',), ('../escape.php',), ('lib/web/a.js', 'lib/web/A.js'), ('lib/web/a.js',)):
			self.assertFalse(stager.stage_baseline(bad_args)['valid'], bad_args)
		(store / '.gitignore').write_text('*\n!*/\n!/lib/web/a.js', encoding='utf-8', newline='\n')
		self.assertFalse(stager.stage_baseline(('lib/web/a.js',))['valid'])
		(store / '.gitignore').write_text('*\n!*/\n# 2026-12-28 Dmitrii Fediuk https://github.com/o/r/issues/1\n!/lib/web/a.js\n# 2026-12-28 Dmitrii Fediuk https://github.com/o/r/issues/2\n!/vendor/magento/module-email/New.php', encoding='utf-8', newline='\n')
		self.assertFalse(stager.stage_baseline(('lib/web/A.js',))['valid'])
		self.assertFalse(stager.stage_baseline(('lib/web/a.js', 'vendor/magento/module-email/New.php'))['valid'])
		self.assertFalse(stager.stage_baseline(('lib/web/missing.js',))['valid'])
		no_ref = CleanCoreReferenceProvider(store, config=cfg, local_versions_root=root / 'empty')
		self.assertFalse(CoreBaselineStager(store, cfg, reference_provider=no_ref, index_stage_fn=lambda _r, ents: (calls.extend(ents), {k: '0' * 40 for k in ents})[1]).stage_baseline(('lib/web/a.js',))['valid'])
		self.assertEqual([], calls)
	# 2026-12-28
	# "Enforce read-only magento-sync diagnostics with explicit stage-core-baseline staging":
	# https://github.com/dmitry-ai/harness/issues/1140
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		store, ref_root, cfg = self._FX['t10']
		(ref_root / '2.4.7-p4/lib/web/a.js').write_bytes(b'a\n')
		(ref_root / '2.4.7-p4/vendor/magento/module-email/Z.php').write_bytes(b'z\n')
		unsorted = '*\n!*/\n# 2026-12-28 Dmitrii Fediuk https://github.com/o/r/issues/2\n!/vendor/magento/module-email/Z.php\n# 2026-12-28 Dmitrii Fediuk https://github.com/o/r/issues/1\n!/lib/web/a.js'
		(store / '.gitignore').write_text(unsorted, encoding='utf-8', newline='\n')
		# @used-by :meth:`T104.t10()`
		def _boom(_r: Path, _ents: dict[str, bytes]) -> dict[str, str]:
			te = getattr(cbs_mod.subprocess, 'TimeoutExpired')
			raise te(['git'], 30)
		prov = CleanCoreReferenceProvider(store, config=cfg, local_versions_root=ref_root)
		res = CoreBaselineStager(store, cfg, reference_provider=prov, index_stage_fn=_boom).stage_baseline(('lib/web/a.js',), sort_gitignore=True)
		self.assertTrue((not res['valid']) and any(('timed out' in e for e in res['errors'])) and unsorted == (store / '.gitignore').read_text(encoding='utf-8'))
		seen_calls: list[list[str]] = []
		# 2026-12-31
		# "Route Magento sync store writes through atomic fsync streams":
		# https://github.com/dmitry-ai/harness/issues/1460
		with patch.object(cbs_mod, 'dfh_replace_bytes', side_effect=OSError('disk full')):
			r_wr = CoreBaselineStager(store, cfg, reference_provider=prov, index_stage_fn=lambda _r, ents: (seen_calls.append(list(ents)), {})[1]).stage_baseline(('lib/web/a.js',), sort_gitignore=True)
		self.assertTrue((not r_wr['valid']) and any(('disk full' in e for e in r_wr['errors'])) and [] == seen_calls)
	# 2026-12-28
	# "Enforce read-only magento-sync diagnostics with explicit stage-core-baseline staging":
	# https://github.com/dmitry-ai/harness/issues/1140
	# @used-by :mod:`unittest`
	def t11(self) -> None:
		p = argparse.ArgumentParser()
		sub = p.add_subparsers(dest='cmd')
		cli_registry_defs.dfh_add_registered_parsers(sub, target_cmd='magento-sync')
		ns = p.parse_args(['magento-sync', 'stage-core-baseline', 'proj', '--file', 'lib/web/a.js', '--file', 'pub/get.php', '--sort-gitignore'])
		self.assertEqual(('stage-core-baseline', ['lib/web/a.js', 'pub/get.php'], True), (ns.action, ns.file, ns.sort_gitignore))
		store, ref_root, cfg = self._FX['t11']
		root = store.parent
		(ref_root / '2.4.7-p4/lib/web/a.js').write_bytes(b'clean\n')
		(store / '.gitignore').write_text('*\n!*/\n# 2026-12-28 Dmitrii Fediuk https://github.com/o/r/issues/1\n!/lib/web/a.js', encoding='utf-8', newline='\n')
		fake = CoreBaselineStager(store, cfg, reference_provider=CleanCoreReferenceProvider(store, config=cfg, local_versions_root=ref_root), index_stage_fn=lambda _r, ents: {k: 'a' * 40 for k in ents})
		with patch.object(CoreBaselineStager, 'for_project', return_value=fake):
			res = MagentoCliAdapter.exec_sync(SimpleNamespace(action='stage-core-baseline', file=['lib/web/a.js'], m2_versions_root=ref_root, project=root, sort_gitignore=False, store_root=store))
		self.assertTrue(res['valid'] and ('lib/web/a.js',) == res['staged_files'])
	# 2026-12-28
	# "Enforce read-only magento-sync diagnostics with explicit stage-core-baseline staging":
	# https://github.com/dmitry-ai/harness/issues/1140
	# @used-by :mod:`unittest`
	def t12(self) -> None:
		store, ref_root, cfg = self._FX['t12']
		root = store.parent
		(ref_root / '2.4.7-p4/lib/web/a.js').write_bytes(b'clean\n')
		(store / '.gitignore').write_text('*\n!*/\n# 2026-12-28 Dmitrii Fediuk https://github.com/o/r/issues/1\n!/lib/web/a.js', encoding='utf-8', newline='\n')
		st_res, m2v_res = GitignoreRegistrySynchronizer.resolve_project_store(root, None, cfg, ref_root)
		self.assertEqual((store.resolve(), ref_root.resolve()), (st_res, m2v_res))
		fp_stager = CoreBaselineStager.for_project(root, local_versions_root=ref_root)
		no_git = fp_stager.stage_baseline(('lib/web/a.js',))
		self.assertTrue((not no_git['valid']) and any(('NOT_A_GIT_REPO' in e for e in no_git['errors'])))
	# 2026-12-28
	# "Enforce read-only magento-sync diagnostics with explicit stage-core-baseline staging":
	# https://github.com/dmitry-ai/harness/issues/1140
	# @used-by :mod:`unittest`
	def t13(self) -> None:
		store, ref_root, cfg = self._FX['t13']
		(store / '.git').mkdir()
		(ref_root / '2.4.7-p4/lib/web/a.js').write_bytes(b'a\n')
		(ref_root / '2.4.7-p4/lib/web/b.js').write_bytes(b'b\n')
		(store / '.gitignore').write_text('*\n!*/\n# 2026-12-28 Dmitrii Fediuk https://github.com/o/r/issues/1\n!/lib/web/a.js\n!/lib/web/b.js', encoding='utf-8', newline='\n')
		calls: list[tuple[list[str], bytes]] = []
		prov = CleanCoreReferenceProvider(store, config=cfg, local_versions_root=ref_root)
		with patch.object(cbs_mod.subprocess, 'run', side_effect=lambda cmd, **kw: (calls.append((cmd, kw.get('input', b''))), SimpleNamespace(returncode=0, stdout=f'{len(calls):040x}\n'.encode('ascii'), stderr=b''))[1]):
			ok = CoreBaselineStager(store, cfg, reference_provider=prov).stage_baseline(('lib/web/a.js', 'lib/web/b.js'))
		self.assertTrue(ok['valid'] and 4 == len(calls) and ['update-index', '-z', '--index-info'] == calls[-1][0][3:])
		self.assertIn(b'100644 0000000000000000000000000000000000000002\tlib/web/a.js\x00', calls[-1][1])
		calls.clear()
		with patch.object(cbs_mod.subprocess, 'run', side_effect=lambda cmd, **kw: (calls.append((cmd, kw.get('input', b''))), SimpleNamespace(returncode=1 if 2 == len(calls) else 0, stdout=b'a' * 40 + b'\n', stderr=b'hash boom'))[1]):
			bad = CoreBaselineStager(store, cfg, reference_provider=prov).stage_baseline(('lib/web/a.js', 'lib/web/b.js'))
		self.assertTrue((not bad['valid']) and all(('update-index' not in c[0] for c in calls)))
	# 2026-12-28
	# "Enforce read-only magento-sync diagnostics with explicit stage-core-baseline staging":
	# https://github.com/dmitry-ai/harness/issues/1140
	# @used-by :mod:`unittest`
	def t14(self) -> None:
		store, ref_root, cfg = self._FX['t14']
		(store / 'vendor/magento/module-catalog/A.php').write_text('<?php\n', encoding='utf-8')
		(store / 'vendor/magento/module-catalog/B.php').write_text('<?php\n', encoding='utf-8')
		prov = CleanCoreReferenceProvider(store, config=cfg, local_versions_root=ref_root)
		with patch.object(prov, 'is_package_version_matched', wraps=prov.is_package_version_matched) as spy:
			CoreModificationAuditor(store, cfg, reference_provider=prov).audit()
			self.assertEqual(1, spy.call_count)
	# 2026-12-28
	# "Enforce read-only magento-sync diagnostics with explicit stage-core-baseline staging":
	# https://github.com/dmitry-ai/harness/issues/1140
	# @used-by :meth:`T104.t6()`
	@staticmethod
	def _make_tar_gz(files: dict[str, bytes]) -> bytes:
		buf = io.BytesIO()
		with tarfile.open(fileobj=buf, mode='w:gz') as tf:
			for name, data in files.items():
				info = tarfile.TarInfo(name=name)
				info.size = len(data)
				tf.addfile(info, io.BytesIO(data))
		return buf.getvalue()
	# 2026-12-28
	# "Enforce read-only magento-sync diagnostics with explicit stage-core-baseline staging":
	# https://github.com/dmitry-ai/harness/issues/1140
	# @used-by tests/101–120/104.py
	@staticmethod
	def _seed(root: Path, *, core_ver: str='2.4.7-p4') -> tuple[Path, Path, MagentoProjectConfig]:
		store, ref_root = (root / 'store', root / 'm2v')
		ref_v = ref_root / core_ver
		for d in (root / '\ua616/apps/magento', store / 'lib/web', store / 'pub', store / 'vendor/magento/module-email', store / 'vendor/magento/module-catalog', ref_v / 'lib/web', ref_v / 'pub', ref_v / 'vendor/magento/module-email', ref_v / 'vendor/magento/module-catalog'):
			d.mkdir(parents=True, exist_ok=True)
		(root / '\ua616/apps/magento/config.json').write_text(json.dumps({'default_branch': 'main', 'owned_modules': {'ngp/core': {'scope': 'dedicated'}}, 'reference_policy': {'local_versions_root_var': 'M2_VERSIONS_ROOT'}, 'schema_version': 1}), encoding='utf-8')
		(root / '\ua616/environments.json').write_text(json.dumps({'environments': {'local': {'kind': 'local', 'root_dir': store.as_posix(), 'url': 'http://localhost.com:2266'}, 'production': {'confinement_prefix': '/home/u/site/html', 'kind': 'remote', 'requires_receipt_from': ['local'], 'root_dir': '/home/u/site/html', 'ssh_target': 'u@host', 'verify_urls': ['https://example.com/']}}, 'schema_version': 1}), encoding='utf-8')
		s_lock = {'packages': [{'name': 'magento/product-community-edition', 'version': core_ver}, {'name': 'magento/module-email', 'version': '101.0.0'}, {'name': 'magento/module-catalog', 'version': '104.0.9'}]}
		r_lock = {'packages': [{'name': 'magento/product-community-edition', 'version': core_ver}, {'name': 'magento/module-email', 'version': '101.0.0'}, {'name': 'magento/module-catalog', 'version': '104.0.0'}]}
		(store / 'composer.lock').write_text(json.dumps(s_lock), encoding='utf-8')
		(ref_v / 'composer.lock').write_text(json.dumps(r_lock), encoding='utf-8')
		return (store, ref_root, MagentoProjectConfig.load(root))
	# 2026-12-28
	# "Enforce read-only magento-sync diagnostics with explicit stage-core-baseline staging":
	# https://github.com/dmitry-ai/harness/issues/1140
	# @used-by tests/101–120/104.py
	@classmethod
	def _tmp(cls, name: str) -> Path:
		if None is cls._td:
			cls._td = tempfile.TemporaryDirectory()
			atexit.register(cls._td.cleanup)
		p = Path(cls._td.name).resolve() / name
		p.mkdir(parents=True, exist_ok=True)
		return p
T104._FX = {n: T104._seed(T104._tmp(n), core_ver='2.4.8-p5' if 't6' == n else '2.4.7-p4') for n in ('t1', 't2', 't3', 't4', 't5', 't6', 't7', 't8', 't9', 't10', 't11', 't12', 't13', 't14')}