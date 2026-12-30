# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
from Df.Apps.Magento.Cli.MagentoCliAdapter import MagentoCliAdapter
from Df.Apps.Magento.Common.CleanCoreReferenceProvider import CleanCoreReferenceProvider
from Df.Apps.Magento.Common.MagentoProjectConfig import MagentoProjectConfig
from Df.Apps.Magento.Common.WinAdaptationCatalog import WinAdaptationCatalog
from Df.Apps.Magento.Deploy.MagentoDeployOrchestrator import MagentoDeployOrchestrator
from Df.Apps.Magento.ModuleRelease.ModuleReleaseSpecification import ModuleReleaseSpecification
from Df.Apps.Magento.Sync.CoreModificationAuditor import CoreModificationAuditor
from Df.Apps.Magento.Sync.GitignoreRegistrySynchronizer import GitignoreRegistrySynchronizer
from Df.Apps.Magento.Sync.MagentoSnapshotReconciler import MagentoSnapshotReconciler
from Df.Apps.Magento.Sync.SnapshotPolicySpecification import SnapshotPolicySpecification
# 2026-12-29
# "Encapsulate Magento snapshot pull options in frozen SnapshotPullRequest":
# https://github.com/dmitry-ai/harness/issues/1201
from Df.Apps.Magento.Sync.SnapshotPullRequest import SnapshotPullRequest
from Df.Harness.App.AppRegistry import AppRegistry
# 2026-12-30 "Fix brittle positional Magento aspect assertions in T16 and T36":
# https://github.com/dmitry-ai/harness/issues/1417
from Df.Harness.Aspect.Polarity import Polarity
from Df.Harness.Deploy.EnvironmentRegistry import EnvironmentRegistry
from Df.Harness.Deploy.SshPosixTransport import SshPosixTransport
from Df.Harness.lib import cli_registry_defs, completion_checks, path_schema, request_binding, runtime_snapshot_ops
from Df.Harness.lib.path_resolve import dfh_load_registry
# 2026-12-27
# "Pre-seed module fixtures for slow unit test cases":
# https://github.com/dmitry-ai/harness/issues/1128
from agent_tools.path_registry import project_paths
import argparse
import atexit
import io
import json
import tarfile
import tempfile
import unittest
# 2026-12-26 "Implement Magento clean-core sync subsystem and declarative apps/magento package": https://github.com/dmitry-ai/harness/issues/964
class T16(unittest.TestCase):
	_REG = dfh_load_registry()
	# 2026-12-27 "Eliminate per-test TemporaryDirectory cleanup spikes in remaining duration-gate tests": https://github.com/dmitry-ai/harness/issues/1022
	# 2026-12-27
	# "Pre-seed module fixtures for slow unit test cases":
	# https://github.com/dmitry-ai/harness/issues/1128
	_T4_FIX: tuple[Path, Path, Path, MagentoProjectConfig, EnvironmentRegistry, bytes, bytes] | None = None
	_td: tempfile.TemporaryDirectory[str] | None = None
	# 2026-12-26 "Implement Magento clean-core sync subsystem and declarative apps/magento package": https://github.com/dmitry-ai/harness/issues/964
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		# 2026-12-27 "Eliminate per-test TemporaryDirectory cleanup spikes in remaining duration-gate tests": https://github.com/dmitry-ai/harness/issues/1022
		root = self._tmp_root('t1')
		store, ref_root, cfg = self._seed_store(root)
		ref_v = ref_root / '2.4.7-p4'
		clean_get = "<?php\n$fileAbsolutePath = __DIR__ . '/' . $relativePath;\n"
		(ref_v / 'pub/get.php').write_text(clean_get, encoding='utf-8', newline='\n')
		(store / 'pub/get.php').write_text(WinAdaptationCatalog.apply_to_text('pub/get.php', clean_get), encoding='utf-8', newline='\r\n')
		(ref_v / 'lib/web/underscore.js').write_text('var a = 1;\n', encoding='utf-8', newline='\n')
		(store / 'lib/web/underscore.js').write_text('var a = 2;\n', encoding='utf-8', newline='\n')
		(ref_v / 'vendor/magento/module-email/F.php').write_text('<?php\nreturn 1;\n', encoding='utf-8', newline='\n')
		(store / 'vendor/magento/module-email/F.php').write_text('<?php\nreturn 1;\r\n', encoding='utf-8', newline='\n')
		(store / 'vendor/magento/module-email/F.php.orig').write_text('leftover', encoding='utf-8')
		(store / 'vendor/ngp/core/A.php').write_text('<?php\n', encoding='utf-8')
		(store / 'vendor/amasty/x/C.php').write_text('<?php\n', encoding='utf-8')
		(store / '.gitignore').write_text('*\n!*/\n!/vendor/magento/module-email/F.php\n!/vendor/amasty/x/C.php', encoding='utf-8', newline='\n')
		aud = CoreModificationAuditor(store, cfg, reference_provider=CleanCoreReferenceProvider(store, config=cfg, local_versions_root=ref_root))
		res = aud.audit()
		self.assertEqual((('pub/get.php',), ('lib/web/underscore.js',), ('lib/web/underscore.js', 'pub/get.php'), ('vendor/magento/module-email/F.php',)), (res['win_adaptations'], res['core_modifications'], res['untracked_modifications'], res['stale_clean_entries']))
	# 2026-12-26 "Implement Magento clean-core sync subsystem and declarative apps/magento package": https://github.com/dmitry-ai/harness/issues/964
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		# 2026-12-27 "Eliminate per-test TemporaryDirectory cleanup spikes in remaining duration-gate tests": https://github.com/dmitry-ai/harness/issues/1022
		root = self._tmp_root('t2')
		store, ref_root, cfg = self._seed_store(root)
		ref_v = ref_root / '2.4.7-p4'
		(ref_v / 'lib/web/u.js').write_text('a\n', encoding='utf-8', newline='\n')
		(store / 'lib/web/u.js').write_text('b\n', encoding='utf-8', newline='\n')
		(ref_v / 'vendor/magento/module-email/S.php').write_text('s\n', encoding='utf-8', newline='\n')
		(store / 'vendor/magento/module-email/S.php').write_text('s\n', encoding='utf-8', newline='\n')
		(store / 'vendor/amasty/x/Keep.php').write_text('k\n', encoding='utf-8', newline='\n')
		(store / '.gitignore').write_text('# keep comment\n*\n!*/\n!/vendor/amasty/x/Keep.php\n!/vendor/magento/module-email/S.php', encoding='utf-8', newline='\n')
		prov = CleanCoreReferenceProvider(store, config=cfg, local_versions_root=ref_root)
		syncer = GitignoreRegistrySynchronizer(store, cfg, reference_provider=prov)
		chk = syncer.sync(check=True)
		self.assertEqual((False, False, ('lib/web/u.js',), ('vendor/magento/module-email/S.php',)), (chk['valid'], chk['in_sync'], chk['added'], chk['removed']))
		# 2026-12-28
		# "Enforce read-only magento-sync diagnostics with explicit stage-core-baseline staging":
		# https://github.com/dmitry-ai/harness/issues/1140
		orig_gi = (store / '.gitignore').read_text(encoding='utf-8')
		app = syncer.sync(check=False)
		self.assertTrue((not app['valid']) and (not app['changed']) and app['read_only'] and orig_gi == (store / '.gitignore').read_text(encoding='utf-8'))
		self.assertEqual((('lib/web/u.js',), ('vendor/magento/module-email/S.php',)), (app['added'], app['removed']))
	# 2026-12-26 "Implement Magento clean-core sync subsystem and declarative apps/magento package": https://github.com/dmitry-ai/harness/issues/964
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		# 2026-12-27 "Eliminate per-test TemporaryDirectory cleanup spikes in remaining duration-gate tests": https://github.com/dmitry-ai/harness/issues/1022
		root = self._tmp_root('t3')
		store, ref_root, cfg = self._seed_store(root, core_ver='2.4.3')
		(store / '.gitignore').write_text('*\n!*/\n!/pub/get.php\n!/lib/web/u.js', encoding='utf-8', newline='\n')
		(store / 'pub/get.php').write_text('<?php\necho 1;\n', encoding='utf-8', newline='\n')
		(store / 'lib/web/u.js').write_text('var x=1;\n', encoding='utf-8', newline='\n')
		rem_ok = json.dumps({'core_version': '2.4.8-p5', 'hashes': {'pub/get.php': '0000'}})
		tr = SshPosixTransport(ssh_exe='ssh', runner_fn=lambda argv, input_text=None, timeout=60.0: SimpleNamespace(returncode=0, stdout=rem_ok, stderr=''))
		rec = MagentoSnapshotReconciler(root, store_root=store, config=cfg, transport=tr, local_versions_root=ref_root)
		dr = rec.audit_drift('production')
		self.assertEqual((False, False, '2.4.3', '2.4.8-p5', ('pub/get.php',), ('lib/web/u.js',)), (dr['valid'], dr['core_version_match'], dr['local_core_version'], dr['remote_core_version'], dr['modified_files'], dr['missing_remote']))
		tr_bad = SshPosixTransport(ssh_exe='ssh', runner_fn=lambda argv, input_text=None, timeout=60.0: SimpleNamespace(returncode=255, stdout='', stderr='conn refused'))
		self.assertFalse(MagentoSnapshotReconciler(root, store_root=store, config=cfg, transport=tr_bad).audit_drift('production')['valid'])
	# 2026-12-26 "Implement Magento clean-core sync subsystem and declarative apps/magento package": https://github.com/dmitry-ai/harness/issues/964
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		# 2026-12-27
		# "Pre-seed module fixtures for slow unit test cases":
		# https://github.com/dmitry-ai/harness/issues/1128
		root, store, ref_root, cfg, reg, tar_gz, evil_tar = self._T4_FIX if None is not self._T4_FIX else self._seed_t4_fix()
		inv = {'core_version': '2.4.8-p5', 'estimated_allowlist_bytes': 1024, 'estimated_allowlist_files': 2, 'junk_hits': [], 'large_files': [], 'secret_hits': [], 'top_level': [{'bytes': 0, 'name': 'pub', 'type': 'dir'}]}
		tr = self._stream_transport(inv, tar_gz)
		rec = MagentoSnapshotReconciler(root, store_root=store, config=cfg, registry=reg, transport=tr, local_versions_root=ref_root)
		# 2026-12-27 "Switch magento-sync pull-snapshot to strict in-place reconciliation": https://github.com/dmitry-ai/harness/issues/1000
		# 2026-12-29
		# "Encapsulate Magento snapshot pull options in frozen SnapshotPullRequest":
		# https://github.com/dmitry-ai/harness/issues/1201
		dry = rec.pull_snapshot('production', SnapshotPullRequest(dry_run=True))
		self.assertTrue(dry['valid'] and dry['dry_run'] and ('/home/u/site/html' in dry['remote_script']) and ('-xdev' in dry['remote_script']) and ('base64' not in dry['remote_script']))
		pulled = rec.pull_snapshot('production', SnapshotPullRequest(dry_run=False))
		self.assertTrue(pulled['valid'] and ('pub/get.php' in pulled['win_adaptations']['applied']) and ('pub/get.php' in pulled['gitignore_sync']['audit']['win_adaptations']))
	# 2026-12-26 "Implement Magento clean-core sync subsystem and declarative apps/magento package": https://github.com/dmitry-ai/harness/issues/964
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		wt_root = Path(__file__).resolve().parents[2]
		self.assertIn('apps', runtime_snapshot_ops.ARCHIVE_TARGETS)
		specs = AppRegistry.aspect_specs_for_apps(('magento',), primary=wt_root)
		# 2026-12-26 "Enable universal SCOPE-1 waivability across Harness and App aspect registries": https://github.com/dmitry-ai/harness/issues/980
		# 2026-12-27 "Implement PhpTestHygieneCheck Magento app aspect": https://github.com/dmitry-ai/harness/issues/1020
		# 2026-12-27 "Magento DI/ABI compatibility": https://github.com/dmitry-ai/harness/issues/1084
		# 2026-12-28
		# "Enforce SCOPE-1 gating for privileged magento-deploy flags and setup:db:status classification":
		# https://github.com/dmitry-ai/harness/issues/1158
		# RATCHET-OK: Issue #1158 adds registered waivable Magento aspect magento.env_config_transfer (priority 132) to apps/magento/app.json
		# 2026-12-30
		# "Enforce shared module scope for Magento core di.xml bindings":
		# https://github.com/dmitry-ai/harness/issues/1328
		# RATCHET-OK: Issue #1328 adds registered waivable Magento aspect magento.core_fix_module_scope (priority 147) to apps/magento/app.json
		# 2026-12-30 "Enforce single-digit minor and patch Composer release versions by default":
		# https://github.com/dmitry-ai/harness/issues/1316
		# RATCHET-OK: Issue #1316 adds registered waivable Magento aspect magento.composer_version_digits (priority 136) to apps/magento/app.json
		# 2026-12-30
		# "Enforce Magento module mirroring and optional-module compatibility":
		# https://github.com/dmitry-ai/harness/issues/1333
		# RATCHET-OK: Issue #1333 adds registered waivable Magento aspect magento.module_mirror_compat (priority 148) to apps/magento/app.json
		# 2026-12-30
		# "Enforce mage2pro/core reuse-first policy and 3x-in-5-years helper uniqueness gate":
		# https://github.com/dmitry-ai/harness/issues/1336
		# RATCHET-OK: Issue #1336 adds registered waivable Magento aspect magento.core_reuse_first (priority 149) to apps/magento/app.json
		# 2026-12-30
		# "Enforce inline 130-column PHPDoc @var placement and Interface|Implementation unions":
		# https://github.com/dmitry-ai/harness/issues/1386
		# RATCHET-OK: Issue #1386 adds registered waivable Magento aspect magento.php_doc_style (priority 150) to apps/magento/app.json
		# 2026-12-30 "Fix brittle positional Magento aspect assertions in T16 and T36":
		# https://github.com/dmitry-ai/harness/issues/1417
		by_id, prios = ({s.id: s for s in specs}, tuple((s.priority for s in specs)))
		self.assertTrue(bool(specs) and len(by_id) == len(specs) and prios == tuple(sorted(prios)) and all((Polarity.DEFAULT_ENFORCED == s.polarity and s.waivable and bool(s.description) and ((not s.stages) or bool(s.module_path)) for s in specs)) and ('Df.Apps.Magento.Aspect.MagentoEnvConfigTransferCheck', 'Df.Apps.Magento.Aspect.CoreFixModuleScopeCheck', 'Df.Apps.Magento.Aspect.MagentoModuleMirrorCompatCheck', 'Df.Apps.Magento.Aspect.MagentoCoreReuseCheck') == tuple((by_id[k].module_path for k in ('magento.env_config_transfer', 'magento.core_fix_module_scope', 'magento.module_mirror_compat', 'magento.core_reuse_first'))))
		expected = {'core_modification_auditor': CoreModificationAuditor, 'deploy_orchestrator': MagentoDeployOrchestrator, 'gitignore_synchronizer': GitignoreRegistrySynchronizer, 'module_release_spec': ModuleReleaseSpecification, 'snapshot_reconciler': MagentoSnapshotReconciler}
		for ep, cls_obj in expected.items():
			self.assertIs(cls_obj, AppRegistry.load_symbol('magento', ep, primary=wt_root))
		self.assertTrue((wt_root / 'apps/magento/rules/20-magento-boundaries.md').is_file() and (wt_root / 'apps/magento/rules/21-magento-deploy-lockdown.md').is_file())
		for sk in ('magento-deploy', 'magento-module-release', 'magento-sync'):
			self.assertTrue((wt_root / 'apps/magento/skills' / sk / 'SKILL.md').is_file())
	# 2026-12-26 "Implement Magento clean-core sync subsystem and declarative apps/magento package": https://github.com/dmitry-ai/harness/issues/964
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		reg = dfh_load_registry()
		# 2026-12-27 "Eliminate per-test TemporaryDirectory cleanup spikes in remaining duration-gate tests": https://github.com/dmitry-ai/harness/issues/1022
		app_p, up_p, bad_p, empty_p = self._seed_app_projects(self._tmp_root('t6'))
		self.assertEqual((True, False, False), (path_schema.dfh_is_app_only_project_json(app_p / '\ua616/project.json'), path_schema.dfh_is_app_only_project_json(up_p / '\ua616/project.json'), path_schema.dfh_is_app_only_project_json(bad_p / '\ua616/project.json')))
		self.assertFalse(path_schema.dfh_is_app_only_project_json(empty_p / '\ua616/project.json'))
		self.assertEqual(('default', 'upwork', 'v2', 'v2_upwork'), (path_schema.dfh_infer_default_profile(app_p, None, reg), path_schema.dfh_infer_default_profile(up_p, None, reg), path_schema.dfh_infer_default_profile(app_p, None, reg, explicit_fs_version=2), path_schema.dfh_infer_default_profile(up_p, None, reg, explicit_fs_version=2)))
		self.assertTrue(request_binding.dfh_completion_project_id(app_p).startswith('text-'))
		tid = request_binding.dfh_text_project_id(app_p)
		(app_p / '\ua616/data/text-project.json').write_text(json.dumps({'id': tid, 'kind': 'client_text_workspace', 'project_root': app_p.as_posix(), 'schema_version': 1}), encoding='utf-8')
		self.assertEqual((tid, 'client_text_workspace'), (request_binding.dfh_native_project_id(app_p), request_binding.dfh_native_project_fields(app_p, role='AA')['project_kind']))
		self.assertEqual('upwork_job', request_binding.dfh_native_project_fields(up_p, role='ARCH')['project_kind'])
		with self.assertRaises(ValueError):
			request_binding.dfh_native_project_id(bad_p)
		turn_bulk = {'delegation': {'subagent_step_count': 0, 'tool_step_count': 50}}
		self.assertEqual((True, False), (completion_checks.dfh_delegation_status(app_p, turn_bulk)['verified'], completion_checks.dfh_delegation_status(up_p, turn_bulk)['verified']))
	# 2026-12-26 "Implement Magento clean-core sync subsystem and declarative apps/magento package": https://github.com/dmitry-ai/harness/issues/964
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		# 2026-12-27 "Eliminate per-test TemporaryDirectory cleanup spikes in remaining duration-gate tests": https://github.com/dmitry-ai/harness/issues/1022
		root = self._tmp_root('t7')
		store, ref_root, cfg = self._seed_store(root)
		ref_v = ref_root / '2.4.7-p4'
		(ref_v / 'app/bootstrap.php').write_text('<?php\n', encoding='utf-8', newline='\n')
		(store / 'app/bootstrap.php').write_text('<?php\n// mod\n', encoding='utf-8', newline='\n')
		(ref_v / 'pub/static/.htaccess').write_text('Options +FollowSymLinks\n', encoding='utf-8', newline='\n')
		(store / 'pub/static/.htaccess').write_text('Options -Indexes\n', encoding='utf-8', newline='\n')
		prov = CleanCoreReferenceProvider(store, config=cfg, local_versions_root=ref_root)
		# 2026-12-28
		# "Enforce read-only magento-sync diagnostics with explicit stage-core-baseline staging":
		# https://github.com/dmitry-ai/harness/issues/1140
		res = GitignoreRegistrySynchronizer(store, cfg, reference_provider=prov).sync(check=False)
		self.assertTrue((not res['valid']) and (not res['changed']) and res['read_only'] and (not (store / '.gitignore').exists()))
		self.assertEqual(('app/bootstrap.php', 'pub/static/.htaccess'), res['added'])
		tr_json_err = SshPosixTransport(ssh_exe='ssh', runner_fn=lambda argv, input_text=None, timeout=60.0: SimpleNamespace(returncode=0, stdout='not-json', stderr=''))
		rec = MagentoSnapshotReconciler(root, store_root=store, config=cfg, transport=tr_json_err, local_versions_root=ref_root)
		self.assertFalse(rec.audit_drift('production')['valid'])
		# 2026-12-27 "Switch magento-sync pull-snapshot to strict in-place reconciliation": https://github.com/dmitry-ai/harness/issues/1000
		self.assertFalse(rec.pull_snapshot('production')['valid'])
	# 2026-12-26 "Implement Magento clean-core sync subsystem and declarative apps/magento package": https://github.com/dmitry-ai/harness/issues/964
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		# 2026-12-27 "Eliminate per-test TemporaryDirectory cleanup spikes in remaining duration-gate tests": https://github.com/dmitry-ai/harness/issues/1022
		root = self._tmp_root('t8')
		store, ref_root, _ = self._seed_store(root)
		(store / '.gitignore').write_text('*\n!*/\n!/.editorconfig\n!/custom.txt\n!/../outside.txt', encoding='utf-8', newline='\n')
		self.assertNotIn('../outside.txt', CoreModificationAuditor.read_gitignore_whitelist(store))
		(store / '.editorconfig').write_text('root = true\n', encoding='utf-8')
		(store / 'custom.txt').write_text('custom\n', encoding='utf-8')
		res_fp = GitignoreRegistrySynchronizer.for_project(root, local_versions_root=ref_root).sync(check=True)
		self.assertTrue(res_fp['valid'])
		# 2026-12-27 "Switch magento-sync pull-snapshot to strict in-place reconciliation": https://github.com/dmitry-ai/harness/issues/1000
		tr = SshPosixTransport(ssh_exe='ssh', runner_fn=lambda argv, input_text=None, timeout=60.0: SimpleNamespace(returncode=0, stdout=json.dumps({'core_version': '2.4.7-p4', 'junk_hits': [], 'large_files': [], 'secret_hits': [], 'top_level': []}), stderr=''))
		rec = MagentoSnapshotReconciler(root, transport=tr)
		# 2026-12-29
		# "Encapsulate Magento snapshot pull options in frozen SnapshotPullRequest":
		# https://github.com/dmitry-ai/harness/issues/1201
		dry = rec.pull_snapshot('production', SnapshotPullRequest(dry_run=True))
		self.assertTrue(dry['valid'] and store.as_posix() == dry['target_dir'])
		with self.assertRaises(TypeError):
			rec.pull_snapshot('production', snapshot_name='../bad', dry_run=True)
	# 2026-12-26 "Exclude Composer vendor/bin shims in CoreModificationAuditor": https://github.com/dmitry-ai/harness/issues/966
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		# 2026-12-27 "Eliminate per-test TemporaryDirectory cleanup spikes in remaining duration-gate tests": https://github.com/dmitry-ai/harness/issues/1022
		store, ref_root, cfg = self._seed_store(self._tmp_root('t9'))
		for bdir, txt in ((ref_root / '2.4.7-p4/vendor/bin', '#!/bin/sh\n'), (store / 'vendor/bin', '@echo off\n')):
			bdir.mkdir(parents=True, exist_ok=True)
			(bdir / 'phpunit').write_text(txt, encoding='utf-8')
		res = CoreModificationAuditor(store, cfg, reference_provider=CleanCoreReferenceProvider(store, config=cfg, local_versions_root=ref_root)).audit()
		self.assertEqual(((), ()), (res['core_modifications'], res['untracked_modifications']))
	# 2026-12-26 "Redesign magento-sync snapshot pipeline with preflight allowlisting and fail-closed clean references": https://github.com/dmitry-ai/harness/issues/986
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		# 2026-12-27 "Eliminate per-test TemporaryDirectory cleanup spikes in remaining duration-gate tests": https://github.com/dmitry-ai/harness/issues/1022
		root = self._tmp_root('t10')
		store, ref_root, cfg = self._seed_store(root, core_ver='2.4.8-p5')
		(store / 'lib/web/a.js').write_text('x\n', encoding='utf-8')
		prov_miss = CleanCoreReferenceProvider.for_project(root, store, config=cfg, local_versions_root=root / 'no_m2v')
		self.assertFalse(prov_miss.has_reference_source())
		aud_miss = CoreModificationAuditor(store, cfg, reference_provider=prov_miss).audit()
		self.assertTrue((not aud_miss['valid']) and ('CLEAN_REFERENCE_MISSING:2.4.8-p5' in aud_miss['errors']))
		sync_miss = GitignoreRegistrySynchronizer(store, cfg, reference_provider=prov_miss).sync(check=False)
		self.assertTrue((not sync_miss['valid']) and (not sync_miss['changed']) and (not (store / '.gitignore').exists()))
		mono_tag = root / 'm2_mono/.git-cache/magento2.git/refs/tags'
		mono_tag.mkdir(parents=True)
		(mono_tag / '2.4.8-p5').write_text('0' * 40 + '\n', encoding='utf-8')
		self.assertTrue(CleanCoreReferenceProvider.for_project(root, store, config=cfg, local_versions_root=root / 'm2_mono').has_reference_source())
	# 2026-12-26 "Redesign magento-sync snapshot pipeline with preflight allowlisting and fail-closed clean references": https://github.com/dmitry-ai/harness/issues/986
	# @used-by :mod:`unittest`
	def t11(self) -> None:
		pol = SnapshotPolicySpecification(extra_includes=('custom_tools',), max_file_bytes=100, max_total_bytes=200, max_files=2)
		self.assertTrue(pol.is_path_allowed('app/code/A/B.php')[0] and pol.is_path_allowed('pub/static/.htaccess')[0] and pol.is_path_allowed('custom_tools/run.php')[0])
		for bad in ('app/etc/env.php', 'auth.json', 'backup.sql', 'pub/media/a.jpg', 'pub/static/a.js', 'var/log/a.log', 'vendor/bin/php', 'app/.git/HEAD', 'weird/x.php'):
			self.assertFalse(pol.is_path_allowed(bad)[0], bad)
		self.assertIsNotNone(pol.validate_member('app/code/A/B.php', 150, total_files=1, total_bytes=150))
		pol_unlim = SnapshotPolicySpecification(max_file_bytes=0, max_total_bytes=0, max_files=0)
		self.assertIsNone(pol_unlim.validate_member('app/code/A/B.php', 99999999, total_files=999999, total_bytes=999999999))
		anom = pol.classify_anomalies({'junk_hits': ['db.sql'], 'large_files': [{'bytes': 999, 'path': 'app/big.bin'}], 'secret_hits': ['app/etc/env.php'], 'top_level': [{'bytes': 0, 'name': 'junk_dir', 'type': 'dir'}]})
		self.assertTrue(bool(anom['blocking']) and any(('junk_dir' in a for a in anom['blocking'])))
	# 2026-12-26 "Redesign magento-sync snapshot pipeline with preflight allowlisting and fail-closed clean references": https://github.com/dmitry-ai/harness/issues/986
	# @used-by :mod:`unittest`
	def t12(self) -> None:
		# 2026-12-27 "Eliminate per-test TemporaryDirectory cleanup spikes in remaining duration-gate tests": https://github.com/dmitry-ai/harness/issues/1022
		root = self._tmp_root('t12')
		store, ref_root, cfg = self._seed_store(root, core_ver='2.4.8-p5')
		dirty_inv = {'core_version': '2.4.8-p5', 'estimated_allowlist_bytes': 128, 'estimated_allowlist_files': 1, 'junk_hits': ['dump.sql'], 'large_files': [], 'secret_hits': ['auth.json'], 'top_level': [{'bytes': 0, 'name': 'rogue_dir', 'type': 'dir'}]}
		tar_ok = self._make_tar_gz({'./composer.lock': json.dumps({'packages': [{'name': 'magento/product-community-edition', 'version': '2.4.8-p5'}]}).encode('utf-8'), './app/code/Demo/A.php': b'<?php\n'})
		rec = MagentoSnapshotReconciler(root, store_root=store, config=cfg, transport=self._stream_transport(dirty_inv, tar_ok), local_versions_root=ref_root)
		insp = rec.inspect_remote('production')
		self.assertTrue((not insp['valid']) and bool(insp['blocking_anomalies']))
		# 2026-12-27 "Switch magento-sync pull-snapshot to strict in-place reconciliation": https://github.com/dmitry-ai/harness/issues/1000
		# 2026-12-29
		# "Encapsulate Magento snapshot pull options in frozen SnapshotPullRequest":
		# https://github.com/dmitry-ai/harness/issues/1201
		blk = rec.pull_snapshot('production', SnapshotPullRequest(apply_win_adaptations=False, reconcile_gitignore=False))
		self.assertTrue((not blk['valid']) and any(('PREFLIGHT_ANOMALIES_BLOCKED' in e for e in blk['errors'])))
		ok = MagentoSnapshotReconciler(root, store_root=root / 'snap_ok', config=cfg, transport=self._stream_transport(dirty_inv, tar_ok), local_versions_root=ref_root).pull_snapshot('production', SnapshotPullRequest(allow_anomalies=True, apply_win_adaptations=False, reconcile_gitignore=False))
		self.assertTrue(ok['valid'] and (root / 'snap_ok/app/code/Demo/A.php').is_file() and (not list((root / '\ua616/data/staging').glob('*.tar.gz'))))
		over = MagentoSnapshotReconciler(root, store_root=root / 'snap_over', config=cfg, transport=self._stream_transport(dirty_inv, tar_ok), local_versions_root=ref_root).pull_snapshot('production', SnapshotPullRequest(allow_anomalies=True, apply_win_adaptations=False, max_total_bytes=10, reconcile_gitignore=False))
		self.assertFalse(over['valid'])
	# 2026-12-26 "Redesign magento-sync snapshot pipeline with preflight allowlisting and fail-closed clean references": https://github.com/dmitry-ai/harness/issues/986
	# @used-by :mod:`unittest`
	def t13(self) -> None:
		# 2026-12-27 "Eliminate per-test TemporaryDirectory cleanup spikes in remaining duration-gate tests": https://github.com/dmitry-ai/harness/issues/1022
		root = self._tmp_root('t13')
		store, ref_root, cfg = self._seed_store(root, core_ver='2.4.8-p5')
		(ref_root / '2.4.8-p5/vendor/magento/module-email/Clean.php').write_text('<?php\nreturn 1;\n', encoding='utf-8')
		(ref_root / '2.4.8-p5/vendor/magento/module-email/Mod.php').write_text('<?php\nreturn 1;\n', encoding='utf-8')
		dest = root / 'snap_delta'
		env_f, mod_f = (dest / 'app/etc/env.php', dest / 'vendor/magento/module-email/Mod.php')
		for keep_p, body in ((dest / '.git/HEAD', 'ref: refs/heads/main\n'), (dest / 'vendor/ngp/core/.git/HEAD', 'ref: refs/heads/main\n'), (env_f, '<?php return ["local" => 1];')):
			keep_p.parent.mkdir(parents=True, exist_ok=True)
			keep_p.write_text(body, encoding='utf-8')
		inv = {'core_version': '2.4.8-p5', 'estimated_allowlist_bytes': 256, 'estimated_allowlist_files': 2, 'junk_hits': [], 'large_files': [], 'secret_hits': [], 'top_level': [{'bytes': 0, 'name': 'vendor', 'type': 'dir'}]}
		tar_delta = self._make_tar_gz({'./composer.lock': json.dumps({'packages': [{'name': 'magento/product-community-edition', 'version': '2.4.8-p5'}]}).encode('utf-8'), './vendor/magento/module-email/Mod.php': b'<?php\nreturn 2;\n'})
		# 2026-12-27 "Switch magento-sync pull-snapshot to strict in-place reconciliation": https://github.com/dmitry-ai/harness/issues/1000
		rec = MagentoSnapshotReconciler(root, store_root=dest, config=cfg, transport=self._stream_transport(inv, tar_delta), local_versions_root=ref_root)
		# 2026-12-29
		# "Encapsulate Magento snapshot pull options in frozen SnapshotPullRequest":
		# https://github.com/dmitry-ai/harness/issues/1201
		res = rec.pull_snapshot('production', SnapshotPullRequest(apply_win_adaptations=False, mode='delta', reconcile_gitignore=False))
		self.assertTrue(res['valid'] and (dest / 'vendor/magento/module-email/Clean.php').is_file() and (b'return 2;' in mod_f.read_bytes()) and ('refs/heads/main' in (dest / '.git/HEAD').read_text(encoding='utf-8')) and ('refs/heads/main' in (dest / 'vendor/ngp/core/.git/HEAD').read_text(encoding='utf-8')) and (b'"local"' in env_f.read_bytes()))
		cli_res = MagentoCliAdapter.exec_sync(SimpleNamespace(action='inspect-remote', env='production', m2_versions_root=ref_root, project=root, store_root=store), reconciler_factory=lambda *a, **k: rec)
		self.assertTrue(cli_res['valid'] and ('2.4.8-p5' == cli_res['core_version']))
	# 2026-12-26 "Redesign magento-sync snapshot pipeline with preflight allowlisting and fail-closed clean references": https://github.com/dmitry-ai/harness/issues/986
	# @used-by :mod:`unittest`
	def t14(self) -> None:
		p = argparse.ArgumentParser()
		sub = p.add_subparsers(dest='cmd')
		cli_registry_defs.dfh_add_registered_parsers(sub, target_cmd='magento-sync')
		ns_s = p.parse_args(['magento-sync', 'pull-snapshot', 'proj', '--env', 'production', '--mode', 'full', '--allow-anomalies', '--force', '--include-path', 'custom', '--max-total-bytes', '0'])
		ns_i = p.parse_args(['magento-sync', 'inspect-remote', 'proj', '--env', 'production', '--include-path', 'custom', '--max-file-bytes', '0'])
		self.assertTrue(ns_s.allow_anomalies and ns_s.force and ('full' == ns_s.mode) and (0 == ns_s.max_total_bytes) and ('custom' in ns_i.include_path) and (0 == ns_i.max_file_bytes))
	# 2026-12-28
	# "Enforce read-only magento-sync diagnostics with explicit stage-core-baseline staging":
	# https://github.com/dmitry-ai/harness/issues/1140
	# @used-by :mod:`unittest`
	def t15(self) -> None:
		root, _, ref_root, cfg, reg, tar_gz, evil_tar = self._T4_FIX if None is not self._T4_FIX else self._seed_t4_fix()
		inv = {'core_version': '2.4.8-p5', 'estimated_allowlist_bytes': 1024, 'estimated_allowlist_files': 2, 'junk_hits': [], 'large_files': [], 'secret_hits': [], 'top_level': [{'bytes': 0, 'name': 'pub', 'type': 'dir'}]}
		# 2026-12-29
		# "Encapsulate Magento snapshot pull options in frozen SnapshotPullRequest":
		# https://github.com/dmitry-ai/harness/issues/1201
		pulled_fb = MagentoSnapshotReconciler(root, store_root=root / 'snap_fb', config=cfg, registry=reg, transport=self._stream_transport(inv, tar_gz), local_versions_root=root / 'empty_m2v').pull_snapshot('production', SnapshotPullRequest(dry_run=False))
		self.assertTrue((not pulled_fb['valid']) and any(('CLEAN_REFERENCE_MISSING:2.4.8-p5' in e for e in pulled_fb['errors'])) and (not (root / 'snap_fb/.gitignore').exists()))
		evil_tr = self._stream_transport(inv, evil_tar)
		self.assertTrue((not MagentoSnapshotReconciler(root, store_root=root / 'snap2', config=cfg, registry=reg, transport=evil_tr, local_versions_root=ref_root).pull_snapshot('production')['valid']) and (not (root / 'snap2/good.txt').exists()))
	# 2026-12-26 "Implement Magento clean-core sync subsystem and declarative apps/magento package": https://github.com/dmitry-ai/harness/issues/964
	# @used-by :meth:`T16.t6()`
	@staticmethod
	def _seed_app_projects(base: Path) -> tuple[Path, Path, Path, Path]:
		app_p, up_p, bad_p, empty_p = (base / 'app_only', base / 'upwork_app', base / 'bad_upwork', base / 'empty_apps')
		for p in (app_p, up_p, bad_p, empty_p):
			(p / '\ua616/data').mkdir(parents=True, exist_ok=True)
		(app_p / '\ua616/project.json').write_text(json.dumps({'apps': ['magento']}), encoding='utf-8')
		(up_p / '\ua616/project.json').write_text(json.dumps({'apps': ['magento'], 'job_id': '~022114446200656909202'}), encoding='utf-8')
		(bad_p / '\ua616/project.json').write_text(json.dumps({'job_id': 'text-bad'}), encoding='utf-8')
		(empty_p / '\ua616/project.json').write_text(json.dumps({'apps': ['']}), encoding='utf-8')
		return (app_p, up_p, bad_p, empty_p)
	# 2026-12-26 "Redesign magento-sync snapshot pipeline with preflight allowlisting and fail-closed clean references": https://github.com/dmitry-ai/harness/issues/986
	# @used-by :meth:`T16._seed_t4_fix()`
	# @used-by :meth:`T16.t12()`
	# @used-by :meth:`T16.t13()`
	@staticmethod
	def _make_tar_gz(files: dict[str, bytes]) -> bytes:
		buf = io.BytesIO()
		with tarfile.open(fileobj=buf, mode='w:gz') as tf:
			for name, data in files.items():
				info = tarfile.TarInfo(name=name)
				info.size = len(data)
				tf.addfile(info, io.BytesIO(data))
		return buf.getvalue()
	# 2026-12-26 "Redesign magento-sync snapshot pipeline with preflight allowlisting and fail-closed clean references": https://github.com/dmitry-ai/harness/issues/986
	# @used-by :meth:`T16.t12()`
	# @used-by :meth:`T16.t13()`
	# @used-by :meth:`T16.t15()`
	# @used-by :meth:`T16.t4()`
	@staticmethod
	def _stream_transport(preflight_doc: dict, tar_bytes: bytes, *, seen: list[str] | None=None) -> SshPosixTransport:
		# @used-by :meth:`T16._stream_transport()`
		def _run(argv, input_text=None, timeout=60.0):
			if None is not seen:
				seen.append(str(input_text or ''))
			return SimpleNamespace(returncode=0, stdout=json.dumps(preflight_doc), stderr='')
		# @used-by :meth:`T16._stream_transport()`
		def _stream(argv, input_bytes, on_chunk, timeout=60.0):
			if None is not seen:
				seen.append(input_bytes.decode('utf-8', errors='replace'))
			on_chunk(tar_bytes)
			return (0, '', False)
		return SshPosixTransport(ssh_exe='ssh', runner_fn=_run, stream_runner_fn=_stream)
	# 2026-12-26 "Implement Magento clean-core sync subsystem and declarative apps/magento package": https://github.com/dmitry-ai/harness/issues/964
	# @used-by :meth:`T16._seed_t4_fix()`
	# @used-by :meth:`T16.t1()`
	# @used-by :meth:`T16.t10()`
	# @used-by :meth:`T16.t12()`
	# @used-by :meth:`T16.t13()`
	# @used-by :meth:`T16.t2()`
	# @used-by :meth:`T16.t3()`
	# @used-by :meth:`T16.t7()`
	# @used-by :meth:`T16.t8()`
	# @used-by :meth:`T16.t9()`
	@staticmethod
	def _seed_store(root: Path, *, core_ver: str='2.4.7-p4') -> tuple[Path, Path, MagentoProjectConfig]:
		store, ref_root = (root / 'store', root / 'm2v')
		ref_v = ref_root / core_ver
		for d in (root / '\ua616/apps/magento', store / 'app/etc', store / 'lib/web', store / 'pub/static', store / 'vendor/ngp/core', store / 'vendor/magento/module-email', store / 'vendor/amasty/x', ref_v / 'app/etc', ref_v / 'lib/web', ref_v / 'pub/static', ref_v / 'vendor/magento/module-email'):
			d.mkdir(parents=True, exist_ok=True)
		cfg_doc = {'default_branch': 'main', 'owned_modules': {'mage2pro/core': {'scope': 'shared'}, 'ngp/core': {'scope': 'dedicated'}}, 'reference_policy': {'local_versions_root_var': 'M2_VERSIONS_ROOT'}, 'schema_version': 1}
		(root / '\ua616/apps/magento/config.json').write_text(json.dumps(cfg_doc), encoding='utf-8')
		envs = {'environments': {'local': {'kind': 'local', 'root_dir': store.as_posix(), 'url': 'http://localhost.com:2266'}, 'production': {'confinement_prefix': '/home/u/site/html', 'kind': 'remote', 'requires_receipt_from': ['local'], 'root_dir': '/home/u/site/html', 'ssh_target': 'u@host', 'verify_urls': ['https://example.com/']}}, 'schema_version': 1}
		(root / '\ua616/environments.json').write_text(json.dumps(envs), encoding='utf-8')
		lock_doc = {'packages': [{'name': 'magento/product-community-edition', 'version': core_ver}, {'name': 'magento/module-email', 'version': '101.0.0'}]}
		for base in (store, ref_v):
			(base / 'composer.lock').write_text(json.dumps(lock_doc), encoding='utf-8')
		return (store, ref_root, MagentoProjectConfig.load(root))
	# 2026-12-27
	# "Pre-seed module fixtures for slow unit test cases":
	# https://github.com/dmitry-ai/harness/issues/1128
	# @used-by :meth:`T16.t15()`
	# @used-by :meth:`T16.t4()`
	# @used-by tests/1–20/16.py
	@classmethod
	def _seed_t4_fix(cls) -> tuple[Path, Path, Path, MagentoProjectConfig, EnvironmentRegistry, bytes, bytes]:
		root = cls._tmp_root('t4')
		store, ref_root, cfg = cls._seed_store(root, core_ver='2.4.8-p5')
		clean_get = "<?php\n$fileAbsolutePath = __DIR__ . '/' . $relativePath;\n"
		(ref_root / '2.4.8-p5/pub/get.php').write_text(clean_get, encoding='utf-8', newline='\n')
		tar_gz = cls._make_tar_gz({'./composer.lock': json.dumps({'packages': [{'name': 'magento/product-community-edition', 'version': '2.4.8-p5'}]}).encode('utf-8'), './pub/get.php': clean_get.encode('utf-8')})
		evil_tar = cls._make_tar_gz({'./good.txt': b'ok', '../escape.txt': b'bad'})
		project_paths(root)
		return (root, store, ref_root, cfg, EnvironmentRegistry.load(root), tar_gz, evil_tar)
	# 2026-12-27 "Eliminate per-test TemporaryDirectory cleanup spikes in remaining duration-gate tests": https://github.com/dmitry-ai/harness/issues/1022
	# @used-by :meth:`T16._seed_t4_fix()`
	# @used-by :meth:`T16.t1()`
	# @used-by :meth:`T16.t10()`
	# @used-by :meth:`T16.t12()`
	# @used-by :meth:`T16.t13()`
	# @used-by :meth:`T16.t2()`
	# @used-by :meth:`T16.t3()`
	# @used-by :meth:`T16.t6()`
	# @used-by :meth:`T16.t7()`
	# @used-by :meth:`T16.t8()`
	# @used-by :meth:`T16.t9()`
	@classmethod
	def _tmp_root(cls, name: str) -> Path:
		if None is cls._td:
			cls._td = tempfile.TemporaryDirectory()
			atexit.register(cls._td.cleanup)
		root = Path(cls._td.name).resolve() / name
		root.mkdir(parents=True, exist_ok=True)
		return root
# 2026-12-27
# "Pre-seed module fixtures for slow unit test cases":
# https://github.com/dmitry-ai/harness/issues/1128
T16._T4_FIX = T16._seed_t4_fix()