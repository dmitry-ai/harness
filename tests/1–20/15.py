# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import patch
from Df.Apps.Magento.Common.MagentoProjectConfig import MagentoProjectConfig
from Df.Apps.Magento.Common.ThemeTopologyResolver import ThemeTopologyResolver
from Df.Apps.Magento.Deploy.AffectedThemeSelector import AffectedThemeSelector
from Df.Apps.Magento.Deploy.ComposerBypassEvaluator import ComposerBypassEvaluator
from Df.Apps.Magento.Deploy.DeployGoalResolver import DeployGoalResolver
from Df.Apps.Magento.Deploy.DeployGoalVector import DeployGoalVector
# 2026-12-30
# "Extract MagentoDbPrivilegePreflight remote PHP blob into preflight.php":
# https://github.com/dmitry-ai/harness/issues/1368
from Df.Apps.Magento.Deploy.MagentoDbPrivilegePreflight import MagentoDbPrivilegePreflight
from Df.Apps.Magento.Deploy.MagentoDeployOrchestrator import MagentoDeployOrchestrator
from Df.Apps.Magento.Deploy.MagentoDeployPlanBuilder import MagentoDeployPlanBuilder
from Df.Apps.Magento.Deploy.PayloadProvenanceValidator import PayloadProvenanceValidator
from Df.Apps.Magento.Deploy.VendorOverlayRestorer import VendorOverlayRestorer
# 2026-12-27
# "Encapsulate deploy options in Value Objects with per-path env config gating":
# https://github.com/dmitry-ai/harness/issues/1092
from Df.Harness.Deploy.DeployRunOptions import DeployRunOptions
from Df.Harness.Deploy.EdgeCachePurger import EdgeCachePurger
from Df.Harness.Deploy.PayloadWorkspace import PayloadWorkspace
from Df.Harness.Deploy.SshPosixTransport import SshPosixTransport
from Df.Harness.Deploy.StorefrontVerifier import StorefrontVerifier
import atexit
import json
import tempfile
import unittest
# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
class T15(unittest.TestCase):
	# 2026-12-30
	# "Eliminate cold-import and NTFS fixture spikes in T15":
	# https://github.com/dmitry-ai/harness/issues/1330
	_SEEDED: dict[tuple[str, str], tuple[Path, MagentoProjectConfig]] = {}
	_STAGED: dict[tuple[str, str], Path] = {}
	_TD: tempfile.TemporaryDirectory[str] = tempfile.TemporaryDirectory()
	_TD_ROOT: Path = Path(_TD.name).resolve()
	atexit.register(_TD.cleanup)
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		g = DeployGoalVector(cache=('block_html',), opcache_reset=True, reasons=('phtml_changed',))
		self.assertTrue(g.is_hot_overlay())
		self.assertEqual(('block_html',), g.to_dict()['cache'])
		self.assertFalse(DeployGoalVector(di=True, maintenance=True).is_hot_overlay())
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		# 2026-12-27 "Eliminate per-test TemporaryDirectory cleanup spikes in duration-gate tests": https://github.com/dmitry-ai/harness/issues/1021
		root = self._tmp_root('t10')
		store, cfg = self._seed_project(root, core_ver='2.4.3')
		# 2026-12-30
		# "Eliminate cold-import and NTFS fixture spikes in T15":
		# https://github.com/dmitry-ai/harness/issues/1330
		pdir = self._stage(root, 'stage', {'pub/media/banner.png': b'\x89PNG\r\n\x1a\n123'})
		calls: list[str] = []
		tr, ver = (self._fake_transport(calls), StorefrontVerifier(probe_fn=lambda u, t: {'bytes': 0, 'errors': ['HTTP_STATUS: 500'], 'ok': False, 'status': 500, 'url': u}))
		orch2 = MagentoDeployOrchestrator(root, store_root=store, config=cfg, transport=tr, verifier=ver, purger=EdgeCachePurger(), git_blob_fn=lambda r, p: None, preflight_fn=lambda e, w, c: {'core_version': '2.4.3', 'files': {'pub/media/banner.png': b'OLD'}, 'installed_packages': {}, 'topology': self._topology()})
		# 2026-12-27
		# "Encapsulate deploy options in Value Objects with per-path env config gating":
		# https://github.com/dmitry-ai/harness/issues/1092
		res_rb = orch2.deploy('production', payload_dir=pdir, repo_heads={'store': 'abc'})
		self.assertTrue((not res_rb['valid']) and res_rb['rollback']['ok'] and 2 == len(calls) and orch2.lease_action('status', 'production')['valid'])
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :mod:`unittest`
	def t11(self) -> None:
		# 2026-12-27 "Eliminate per-test TemporaryDirectory cleanup spikes in duration-gate tests": https://github.com/dmitry-ai/harness/issues/1021
		root = self._tmp_root('t11')
		store, cfg = self._seed_project(root)
		val_def = PayloadProvenanceValidator(store, cfg)
		# 2026-12-30
		# "Eliminate cold-import and NTFS fixture spikes in T15":
		# https://github.com/dmitry-ai/harness/issues/1330
		ws_d = PayloadWorkspace.load(root, self._stage(root, 'sd', {'composer.json': b'{"extra":{"patches":{"a/b":{"k":"p"}}}}'}, delete_paths=('app/etc/env.php', 'pub/get.php', 'pub/media/old.png')))
		rd = val_def.validate_workspace(ws_d)
		self.assertFalse(rd['valid'])
		self.assertTrue(any(('PATCH_ARTIFACT_FORBIDDEN' in e for e in rd['errors'])) and any(('GITIGNORE_STALE_DELETE' in e for e in rd['errors'])))
		ov = VendorOverlayRestorer.load_overlay_bytes(store, ('pub/get.php',), staged_uploads={})
		self.assertIn('pub/get.php', ov)
		g_del = DeployGoalResolver.resolve({'files': {}, 'installed_packages': {}, 'topology': self._topology()}, {'view/frontend/layout/x.xml': b'<page/>', 'app/code/A/B/Setup/Patch/Data/P.php': b'<?php\n'}, ('vendor/ngp/core/Removed.php',))
		self.assertTrue(g_del.di and g_del.upgrade and g_del.maintenance)
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :mod:`unittest`
	def t12(self) -> None:
		# 2026-12-27 "Eliminate per-test TemporaryDirectory cleanup spikes in duration-gate tests": https://github.com/dmitry-ai/harness/issues/1021
		root = self._tmp_root('t12')
		store, cfg = self._seed_project(root)
		mod = store / 'vendor/ngp/core'
		out_json = json.dumps({'admin_locales': ['en_US'], 'autoload_classmap_files': [], 'classmap_authoritative': False, 'core_version': '2.4.7-p4', 'files_b64': {}, 'installed_packages': {'ngp/core': {'composer_json': {'name': 'ngp/core', 'type': 'magento2-module', 'version': '1.0.0'}, 'modules': ['Ngp_Core'], 'version': '1.0.0'}}, 'store_configs': [], 'stores': [], 'theme_rows': []})
		tr = SshPosixTransport(ssh_exe='ssh', runner_fn=lambda argv, input_text=None, timeout=60.0: SimpleNamespace(returncode=0, stdout=out_json, stderr=''))
		rel_ok = SimpleNamespace(evaluate_repo=lambda repo, offline=False: {'errors': [], 'name': 'ngp/core', 'released': True, 'version': '1.0.1'})
		orch = MagentoDeployOrchestrator(root, config=cfg, transport=tr, verifier=StorefrontVerifier(probe_fn=lambda u, t: {'bytes': 10, 'errors': [], 'ok': True, 'status': 200, 'url': u}), git_blob_fn=lambda r, p: b'<?php\n' if (mod, 'A.php') == (r, p) else None, release_spec=rel_ok)
		# 2026-12-30
		# "Eliminate cold-import and NTFS fixture spikes in T15":
		# https://github.com/dmitry-ai/harness/issues/1330
		pdir = self._stage(root, 'stage', {'vendor/ngp/core/A.php': b'<?php\n'})
		# 2026-12-27
		# "Encapsulate deploy options in Value Objects with per-path env config gating":
		# https://github.com/dmitry-ai/harness/issues/1092
		# 2026-12-27
		# "Enforce complete owned module release filesets in Composer bypass":
		# https://github.com/dmitry-ai/harness/issues/1100
		# RATCHET-OK: Issue #1100 requires resolved release_changed_files on version bump 1.0.0->1.0.1 for HotOverlayPlan bypass
		with patch.object(ComposerBypassEvaluator, 'resolve_release_changed_files', return_value=('A.php',)):
			res = orch.deploy('production', payload_dir=pdir, repo_heads={'store': 'h'}, options=DeployRunOptions(dry_run=True))
		self.assertTrue(res['valid'] and ('HotOverlayPlan' == res['plan']['strategy']))
		env_url = {'confinement_prefix': '/home/u/site/html', 'critical_assets': ['https://example.com/static/version12345/frontend/Smartwave/porto/en_GB/font/a.woff2'], 'extra': {'opcache_reset_cmd': 'cachetool opcache:reset'}, 'lock_wait_seconds': 300, 'name': 'production', 'root_dir': '/home/u/site/html'}
		# 2026-12-27 "Forbid cross-environment Magento artifact uploads and reckless Composer updates": https://github.com/dmitry-ai/harness/issues/1018
		# RATCHET-OK: Issue #1018 forbids uploading local composer.lock to remote servers per explicit user SCOPE-1 directive
		pm = MagentoDeployPlanBuilder.build(env_url, DeployGoalVector(composer=True, di=True, hyva_build_themes=('Client/hyva',), maintenance=True, opcache_reset=True), uploads={'composer.json': b'{}'}, deletes=(), overlay_bytes={}, run_id='r3', topology=self._topology())
		s = pm['script']
		# 2026-12-26 "Implement local Hyva Tailwind build and opt-in Magento deploy bypass flags": https://github.com/dmitry-ai/harness/issues/988
		# RATCHET-OK: Issue #988 removes remote npm run build-prod in favor of local Hyva Tailwind compilation
		self.assertTrue('/home/u/site/html/pub/static/frontend/Smartwave/porto/en_GB/font/a.woff2' in s and s.index('composer.json') < s.index('composer update') and 'npm run build-prod' not in s and 'cachetool opcache:reset' in s)
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :mod:`unittest`
	def t13(self) -> None:
		topo = self._topology()
		r_mod = AffectedThemeSelector.select(topo, ('app/design/frontend/Smartwave/porto/Magento_Catalog/web/js/p.js',))
		self.assertEqual((True, ('Smartwave/porto',)), (r_mod['requires_static'], tuple((t['code'] for t in r_mod['affected_themes']))))
		r_both = AffectedThemeSelector.select(topo, ('app/design/frontend/Client/hyva/web/tailwind/a.css', 'app/design/frontend/Client/hyva/Magento_Theme/web/js/b.js'), hyva_css_hashes={'Client/hyva': ('a', 'b')})
		self.assertEqual((True, ('Client/hyva',)), (r_both['requires_static'], r_both['hyva_build_themes']))
		env = {'confinement_prefix': '/home/u/site/html', 'critical_assets': [], 'extra': {}, 'lock_wait_seconds': 300, 'name': 'production', 'root_dir': '/home/u/site/html'}
		ph = MagentoDeployPlanBuilder.build(env, DeployGoalVector(cache=('full_page',), dump_autoload=True), uploads={}, deletes=('vendor/ngp/core/Old.php',), overlay_bytes={}, run_id='r4', topology=topo)
		self.assertTrue(ph['script'].index('rm -f') < ph['script'].index('composer dump-autoload'))
		# 2026-12-27 "Eliminate per-test TemporaryDirectory cleanup spikes in duration-gate tests": https://github.com/dmitry-ai/harness/issues/1021
		root = self._tmp_root('t13')
		store, cfg = self._seed_project(root)
		self.assertEqual(store / 'vendor/ngp/core', PayloadProvenanceValidator(store, cfg).resolve_owned_repo('ngp/core'))
		# 2026-12-30
		# "Eliminate cold-import and NTFS fixture spikes in T15":
		# https://github.com/dmitry-ai/harness/issues/1330
		pdir = self._stage(root, 'sl', {'pub/media/x.png': b'\x89PNG'})
		orch = MagentoDeployOrchestrator(root, store_root=store, config=cfg, verifier=StorefrontVerifier(probe_fn=lambda u, t: {'bytes': 10, 'errors': [], 'ok': True, 'status': 200, 'url': u}), git_blob_fn=lambda r, p: None)
		# 2026-12-27
		# "Encapsulate deploy options in Value Objects with per-path env config gating":
		# https://github.com/dmitry-ai/harness/issues/1092
		self.assertEqual('LocalVerifyPlan', orch.deploy('local', payload_dir=pdir, repo_heads={'store': 'h'}, options=DeployRunOptions(dry_run=True))['plan']['strategy'])
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :mod:`unittest`
	def t14(self) -> None:
		php = getattr(MagentoDeployOrchestrator, '_MagentoDeployOrchestrator__PREFLIGHT_PHP')
		# 2026-12-30
		# "Extract MagentoDbPrivilegePreflight remote PHP blob into preflight.php":
		# https://github.com/dmitry-ai/harness/issues/1368
		self.assertEqual(MagentoDbPrivilegePreflight.PREFLIGHT_PHP, php)
		self.assertIn(r"""preg_match('/<module\b[^>]*\bname=["\']([^"\']+)["\']/', $mxml, $mm)""", php)
		self.assertIn("$cv = $pkgs['magento/product-community-edition']['version'] ?? $pkgs['magento/product-enterprise-edition']['version'] ?? $pkgs['magento/magento2-base']['version'] ?? '';", php)
		# 2026-12-27 "Eliminate per-test TemporaryDirectory cleanup spikes in duration-gate tests": https://github.com/dmitry-ai/harness/issues/1021
		root = self._tmp_root('t14')
		store, cfg = self._seed_project(root, core_ver='2.4.7-p4')
		# 2026-12-30
		# "Eliminate cold-import and NTFS fixture spikes in T15":
		# https://github.com/dmitry-ai/harness/issues/1330
		pdir = self._stage(root, 'srb', {'pub/media/new_bad.png': b'\x89PNG', 'pub/media/old.png': b'\x89PNG2'})
		calls: list[str] = []
		orch = MagentoDeployOrchestrator(root, store_root=store, config=cfg, transport=self._fake_transport(calls), verifier=StorefrontVerifier(probe_fn=lambda u, t: {'bytes': 0, 'errors': ['HTTP_STATUS: 500'], 'ok': False, 'status': 500, 'url': u}), purger=EdgeCachePurger(), git_blob_fn=lambda r, p: None, preflight_fn=lambda e, w, c: {'core_version': '2.4.7-p4', 'files': {'pub/media/old.png': b'OLD'}, 'installed_packages': {}, 'topology': self._topology()})
		# 2026-12-27
		# "Encapsulate deploy options in Value Objects with per-path env config gating":
		# https://github.com/dmitry-ai/harness/issues/1092
		res = orch.deploy('production', payload_dir=pdir, repo_heads={'store': 'h'})
		rb_cmd = calls[-1]
		self.assertTrue((not res['valid']) and res['rollback']['ok'] and ('flock -w' in rb_cmd))
		# 2026-12-26 "Harden detached maintenance deployment and non-blocking cache warming": https://github.com/dmitry-ai/harness/issues/972
		self.assertTrue(rb_cmd.index("rm -f '/home/u/site/html/pub/media/new_bad.png'") < rb_cmd.index('opcache:reset') < rb_cmd.index('cache:clean') and 'opcache_reset()' not in rb_cmd)
	# 2026-12-26 "Harden detached maintenance deployment and non-blocking cache warming": https://github.com/dmitry-ai/harness/issues/972
	# @used-by :mod:`unittest`
	def t15(self) -> None:
		# 2026-12-27 "Eliminate per-test TemporaryDirectory cleanup spikes in duration-gate tests": https://github.com/dmitry-ai/harness/issues/1021
		root = self._tmp_root('t15')
		store, cfg = self._seed_project(root, core_ver='2.4.3')
		# 2026-12-30
		# "Eliminate cold-import and NTFS fixture spikes in T15":
		# https://github.com/dmitry-ai/harness/issues/1330
		pdir = self._stage(root, 'stage', {'pub/media/banner.png': b'\x89PNG\r\n\x1a\n123'})
		calls: list[str] = []
		tr, ver = (self._fake_transport(calls), StorefrontVerifier(probe_fn=lambda u, t: {'bytes': 0, 'errors': ['HTTP_STATUS: 500'], 'ok': False, 'status': 500, 'url': u}))
		orch = MagentoDeployOrchestrator(root, store_root=store, config=cfg, transport=tr, verifier=ver, purger=EdgeCachePurger(), git_blob_fn=lambda r, p: None, preflight_fn=lambda e, w, c: {'core_version': '2.4.8-p5', 'files': {}, 'installed_packages': {}, 'topology': self._topology()})
		# 2026-12-27
		# "Encapsulate deploy options in Value Objects with per-path env config gating":
		# https://github.com/dmitry-ai/harness/issues/1092
		res_mis = orch.deploy('production', payload_dir=pdir, repo_heads={'store': 'abc'}, options=DeployRunOptions(dry_run=True))
		self.assertTrue((not res_mis['valid']) and any(('CORE_VERSION_MISMATCH' in e for e in res_mis['errors'])))
	# 2026-12-26 "Harden streaming SSH transport and end-to-end deploy provenance verification": https://github.com/dmitry-ai/harness/issues/977
	# @used-by :mod:`unittest`
	def t16(self) -> None:
		# 2026-12-27 "Eliminate per-test TemporaryDirectory cleanup spikes in duration-gate tests": https://github.com/dmitry-ai/harness/issues/1021
		root = self._tmp_root('t16')
		store, cfg = self._seed_project(root)
		# 2026-12-30
		# "Eliminate cold-import and NTFS fixture spikes in T15":
		# https://github.com/dmitry-ai/harness/issues/1330
		pdir = self._stage(root, 'sl', {'pub/media/x.png': b'\x89PNG'})
		tr_bad = SshPosixTransport(ssh_exe='ssh', runner_fn=lambda argv, input_text=None, timeout=60.0: SimpleNamespace(returncode=0, stdout='{"db_error":"Access denied","core_version":"2.4.7-p4"}', stderr=''))
		orch = MagentoDeployOrchestrator(root, store_root=store, config=cfg, transport=tr_bad, verifier=StorefrontVerifier(probe_fn=lambda u, t: {'bytes': 10, 'errors': [], 'ok': True, 'status': 200, 'url': u}), git_blob_fn=lambda r, p: None)
		# 2026-12-27
		# "Encapsulate deploy options in Value Objects with per-path env config gating":
		# https://github.com/dmitry-ai/harness/issues/1092
		res_db = orch.deploy('production', payload_dir=pdir, repo_heads={'store': 'h'}, options=DeployRunOptions(dry_run=True))
		self.assertTrue((not res_db['valid']) and any(('PREFLIGHT_DB_ERROR' in e for e in res_db['errors'])))
	# 2026-12-29
	# "Relocate Magento deploy payload staging directory into ꘖ/data/deploy/staged":
	# https://github.com/dmitry-ai/harness/issues/1295
	# @used-by :mod:`unittest`
	def t17(self) -> None:
		root = self._tmp_root('t17')
		store, cfg = self._seed_project(root)
		orch = MagentoDeployOrchestrator(root, store_root=store, config=cfg, git_blob_fn=lambda r, p: None)
		pdir = orch.stage_payload({'pub/get.php': b'<?php\n'}, run_id='stage-loc')
		self.assertEqual(root / 'ꘖ/data/deploy/staged/stage-loc', pdir)
		self.assertTrue((pdir / 'files/pub/get.php').is_file())
		self.assertFalse((root / 'Ⰿ/≻/♙/deploy').exists())
		for bad in ('', '   ', '.', '..', '../escape', 'a/b', 'a\\b', 'C:/abs', 'bad\x00id'):
			with self.assertRaises(ValueError):
				orch.stage_payload({'pub/get.php': b'<?php\n'}, run_id=bad)
	# 2026-12-30
	# "Eliminate cold-import and NTFS fixture spikes in T15":
	# https://github.com/dmitry-ai/harness/issues/1330
	# @used-by :mod:`unittest`
	def t18(self) -> None:
		root = self._tmp_root('t18')
		store, cfg = self._seed_project(root, core_ver='2.4.3')
		orch = MagentoDeployOrchestrator(root, store_root=store, config=cfg, git_blob_fn=lambda r, p: None)
		orch.leases.quarantine('production', owner='op', reason='ssh timeout')
		self.assertFalse(orch.lease_action('clear-quarantine', 'production', force=False, reason='checked')['valid'])
		q_ok = orch.lease_action('clear-quarantine', 'production', force=True, reason='verified remote flock exited')
		self.assertTrue(q_ok['valid'] and q_ok['cleared'])
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		# 2026-12-27 "Eliminate per-test TemporaryDirectory cleanup spikes in duration-gate tests": https://github.com/dmitry-ai/harness/issues/1021
		root = self._tmp_root('t2')
		store, cfg = self._seed_project(root)
		blobs = {(store, 'pub/get.php'): b'<?php\necho 1;\n', (store, 'app/design/frontend/A/b/a.phtml'): b'<div/>'}
		val = PayloadProvenanceValidator(store, cfg, git_blob_fn=lambda r, p: blobs.get((r, p)))
		# 2026-12-30
		# "Eliminate cold-import and NTFS fixture spikes in T15":
		# https://github.com/dmitry-ai/harness/issues/1330
		ws_ok = PayloadWorkspace.load(root, self._stage(root, 's1', {'app/design/frontend/A/b/a.phtml': b'<div/>', 'pub/get.php': b'<?php\r\necho 1;\r\n', 'pub/media/a.png': b'\x89PNG\r\n\x1a\n'}))
		r_ok = val.validate_workspace(ws_ok)
		self.assertEqual((True, ('pub/media/a.png',)), (r_ok['valid'], r_ok['non_git_paths']))
		ws_bad = PayloadWorkspace.load(root, self._stage(root, 's2', {'app/etc/env.php': b'<?php', 'pub/get.php': b'<?php\necho 2;\n', 'vendor/third/pkg/X.php': b'<?php'}))
		r_bad = val.validate_workspace(ws_bad)
		self.assertFalse(r_bad['valid'])
		self.assertTrue(any(('DENYLIST' in e for e in r_bad['errors'])) and any(('GIT_HEAD_MISMATCH' in e for e in r_bad['errors'])) and any(('GITIGNORE' in e for e in r_bad['errors'])))
		self.assertEqual([], val.check_core_version_parity('2.4.7-p4', '2.4.7-p4'))
		self.assertTrue(any(('CORE_VERSION_MISMATCH' in e for e in val.check_core_version_parity('2.4.3', '2.4.8-p5'))))
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		# 2026-12-27 "Eliminate per-test TemporaryDirectory cleanup spikes in duration-gate tests": https://github.com/dmitry-ai/harness/issues/1021
		root = self._tmp_root('t3')
		store, cfg = self._seed_project(root)
		mod = store / 'vendor/ngp/core'
		rel_ok = SimpleNamespace(evaluate_repo=lambda repo, offline=False: {'errors': [], 'name': 'ngp/core', 'released': True, 'version': '1.0.1'})
		rel_no = SimpleNamespace(evaluate_repo=lambda repo, offline=False: {'errors': ['not tagged'], 'name': 'ngp/core', 'released': False, 'version': '1.0.1'})
		# 2026-12-30
		# "Eliminate cold-import and NTFS fixture spikes in T15":
		# https://github.com/dmitry-ai/harness/issues/1330
		ws = PayloadWorkspace.load(root, self._stage(root, 's', {'vendor/ngp/core/Plugin/A.php': b'<?php\n'}))
		v_ok = PayloadProvenanceValidator(store, cfg, git_blob_fn=lambda r, p: b'<?php\n' if (mod, 'Plugin/A.php') == (r, p) else None, release_spec=rel_ok)
		v_no = PayloadProvenanceValidator(store, cfg, git_blob_fn=lambda r, p: b'<?php\n' if (mod, 'Plugin/A.php') == (r, p) else None, release_spec=rel_no)
		self.assertTrue(v_ok.validate_workspace(ws)['valid'])
		self.assertFalse(v_no.validate_workspace(ws)['valid'])
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		base_cj = {'autoload': {'psr-4': {'Ngp\\Core\\': ''}}, 'name': 'ngp/core', 'require': {'php': '>=8.1'}, 'type': 'magento2-module', 'version': '1.0.0'}
		sb = {'autoload_classmap_files': {'vendor/ngp/core/Old.php'}, 'classmap_authoritative': False, 'installed_packages': {'ngp/core': {'composer_json': base_cj, 'modules': ['Ngp_Core'], 'version': '1.0.0'}}}
		# 2026-12-27
		# "Enforce complete owned module release filesets in Composer bypass":
		# https://github.com/dmitry-ai/harness/issues/1100
		# RATCHET-OK: Issue #1100 fails closed when release_changed_files is omitted on owned module version bump 1.0.0->1.0.1
		r1 = ComposerBypassEvaluator.evaluate({'ngp/core': {'deletes': (), 'local_composer_json': {**base_cj, 'version': '1.0.1'}, 'local_modules': ('Ngp_Core',), 'release_changed_files': ('Model/A.php',), 'released_version': '1.0.1', 'uploads': {'vendor/ngp/core/Model/A.php': b'<?php'}}}, sb)
		self.assertEqual((False, ('ngp/core:1.0.1',), False), (r1['requires_composer'], r1['deferred_lock_sync'], r1['dump_autoload']))
		r2 = ComposerBypassEvaluator.evaluate({'ngp/core': {'deletes': ('vendor/ngp/core/Old.php',), 'local_composer_json': {**base_cj, 'version': '1.0.1'}, 'local_modules': ('Ngp_Core',), 'release_changed_files': ('Old.php',), 'released_version': '1.0.1', 'uploads': {}}}, sb)
		self.assertEqual((False, True), (r2['requires_composer'], r2['dump_autoload']))
		r3 = ComposerBypassEvaluator.evaluate({'ngp/core': {'deletes': (), 'local_composer_json': {**base_cj, 'require': {'php': '>=8.2'}, 'version': '1.0.2'}, 'local_modules': ('Ngp_Core',), 'released_version': '1.0.2', 'uploads': {}}}, sb)
		self.assertEqual((True, ('ngp/core:1.0.2',)), (r3['requires_composer'], r3['composer_packages']))
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		topo = self._topology()
		r_fe = AffectedThemeSelector.select(topo, ('app/design/frontend/Smartwave/porto/web/css/a.less',))
		self.assertEqual((True, ('frontend',), ('Smartwave/porto',)), (r_fe['requires_static'], r_fe['static_areas'], tuple((t['code'] for t in r_fe['affected_themes']))))
		r_adm = AffectedThemeSelector.select(topo, ('vendor/ngp/core/view/adminhtml/web/js/a.js',))
		self.assertEqual((True, ('adminhtml',)), (r_adm['requires_static'], r_adm['static_areas']))
		r_cut = AffectedThemeSelector.select(topo, ('app/design/frontend/Client/hyva/web/tailwind/tailwind.config.js',), hyva_css_hashes={'Client/hyva': ('aaa', 'aaa')})
		self.assertFalse(r_cut['requires_static'])
		r_ch = AffectedThemeSelector.select(topo, ('app/design/frontend/Client/hyva/web/tailwind/tailwind.config.js',), hyva_css_hashes={'Client/hyva': ('aaa', 'bbb')})
		self.assertEqual((True, ('Client/hyva',)), (r_ch['requires_static'], r_ch['hyva_build_themes']))
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		topo = self._topology()
		p1 = '<?php\nnamespace Ngp\\Core\\Model;\nclass A { public function f(int $x): int { return $x + 1; } }\n'
		sb = {'files': {'vendor/ngp/core/Model/A.php': p1, 'vendor/ngp/core/etc/di.xml': '<config/>', 'vendor/ngp/core/etc/events.xml': '<config/>'}, 'installed_packages': {}, 'topology': topo}
		g_hot = DeployGoalResolver.resolve(sb, {'vendor/ngp/core/Model/A.php': p1.replace('+ 1', '+ 2').encode(), 'vendor/ngp/core/etc/events.xml': b'<config><event name="x"/></config>'}, ())
		self.assertEqual((False, False, False, False, True), (g_hot.composer, g_hot.di, g_hot.static, g_hot.maintenance, g_hot.opcache_reset))
		g_di = DeployGoalResolver.resolve(sb, {'vendor/ngp/core/Model/A.php': p1.replace('int $x', 'string $x').encode()}, ())
		self.assertTrue(g_di.di and g_di.maintenance)
		g_up = DeployGoalResolver.resolve(sb, {'vendor/ngp/core/etc/db_schema.xml': b'<schema><table name="t"/></schema>'}, ())
		self.assertTrue(g_up.upgrade and g_up.maintenance)
		g_adm = DeployGoalResolver.resolve(sb, {'vendor/ngp/core/view/adminhtml/web/js/a.js': b'define([],function(){});'}, ())
		self.assertEqual((True, ('adminhtml',), False), (g_adm.static, g_adm.static_areas, g_adm.maintenance))
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		# 2026-12-27 "Eliminate per-test TemporaryDirectory cleanup spikes in duration-gate tests": https://github.com/dmitry-ai/harness/issues/1021
		root = self._tmp_root('t7')
		store, cfg = self._seed_project(root)
		items = VendorOverlayRestorer.list_whitelisted_overlays(store, cfg)
		self.assertEqual(('pub/get.php',), items)
		script = VendorOverlayRestorer.build_restore_script('/home/u/site/html', '/home/u/site/html', {'pub/get.php': b'<?php\necho 1;\n'}, run_id='r1')
		self.assertIn('php -l', script)
		self.assertIn('sha256sum', script)
		self.assertIn('/home/u/site/html/pub/get.php', script)
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		env = {'confinement_prefix': '/home/u/site/html', 'critical_assets': ['pub/static/frontend/Smartwave/porto/en_GB/icon-fonts/font/porto-icons.woff2'], 'extra': {}, 'lock_wait_seconds': 300, 'name': 'production', 'root_dir': '/home/u/site/html'}
		p_hot = MagentoDeployPlanBuilder.build(env, DeployGoalVector(cache=('block_html',), opcache_reset=True), uploads={'vendor/ngp/core/A.php': b'<?php'}, deletes=(), overlay_bytes={}, run_id='r1', topology=self._topology())
		self.assertEqual('HotOverlayPlan', p_hot['strategy'])
		self.assertNotIn('maintenance:enable', p_hot['script'])
		self.assertIn('cache:clean block_html', p_hot['script'])
		g_m = DeployGoalVector(affected_themes=({'area': 'frontend', 'code': 'Smartwave/porto', 'engine': 'luma', 'locales': ('en_GB',)},), cache=('all',), composer=True, composer_packages=('ngp/core:1.0.1',), di=True, maintenance=True, static=True, static_areas=('frontend',), upgrade=True)
		p_m = MagentoDeployPlanBuilder.build(env, g_m, uploads={}, deletes=(), overlay_bytes={'pub/get.php': b'<?php\n'}, run_id='r2', topology=self._topology())
		self.assertEqual('GuardedMaintenancePlan', p_m['strategy'])
		# 2026-12-27 "Forbid composer.lock uploads and run targeted remote composer update in Magento deploy": https://github.com/dmitry-ai/harness/issues/1018
		# RATCHET-OK: Issue #1018 replaces destructive composer require --update-with-dependencies with targeted composer update --no-dev
		self.assertIn("composer update 'ngp/core' --no-dev --no-interaction", p_m['script'])
		self.assertNotIn('--update-with-dependencies', p_m['script'])
		self.assertNotIn('composer remove', p_m['script'])
		self.assertIn('maintenance:enable', p_m['script'])
		self.assertIn('porto-icons.woff2', p_m['script'])
		self.assertIn('php -l', p_m['script'])
		p_dir = MagentoDeployPlanBuilder.build(env, DeployGoalVector(di=True, maintenance=True), uploads={'vendor/ngp/core/A.php': b'<?php\n'}, deletes=(), overlay_bytes={}, run_id='r2b', topology=self._topology())
		self.assertIn('vendor/ngp/core/A.php', p_dir['script'])
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		# 2026-12-27 "Eliminate per-test TemporaryDirectory cleanup spikes in duration-gate tests": https://github.com/dmitry-ai/harness/issues/1021
		root = self._tmp_root('t9')
		store, cfg = self._seed_project(root)
		# 2026-12-30
		# "Eliminate cold-import and NTFS fixture spikes in T15":
		# https://github.com/dmitry-ai/harness/issues/1330
		pdir = self._stage(root, 'stage', {'pub/get.php': b'<?php\necho 1;\n'})
		ran: list[str] = []
		tr = self._fake_transport(ran)
		ver = StorefrontVerifier(probe_fn=lambda u, t: {'bytes': 50, 'errors': [], 'ok': True, 'status': 200, 'url': u})
		orch = MagentoDeployOrchestrator(root, store_root=store, config=cfg, transport=tr, verifier=ver, purger=EdgeCachePurger(), git_blob_fn=lambda r, p: b'<?php\necho 1;\n' if (store, 'pub/get.php') == (r, p) else None, preflight_fn=lambda e, w, c: {'core_version': '2.4.7-p4', 'files': {'pub/get.php': '<?php\necho 0;\n'}, 'installed_packages': {}, 'topology': self._topology()})
		vloc = orch.verify_local(repo_heads={'store': 'abc'}, payload_sha256=PayloadWorkspace.load(root, pdir).payload_sha256())
		self.assertTrue(vloc['valid'])
		# 2026-12-27
		# "Encapsulate deploy options in Value Objects with per-path env config gating":
		# https://github.com/dmitry-ai/harness/issues/1092
		res = orch.deploy('production', payload_dir=pdir, repo_heads={'store': 'abc'})
		self.assertEqual((True, 'HotOverlayPlan', 1), (res['valid'], res['plan']['strategy'], len(ran)))
	# 2026-12-30
	# "Eliminate cold-import and NTFS fixture spikes in T15":
	# https://github.com/dmitry-ai/harness/issues/1330
	# @used-by :meth:`T15._preseed()`
	# @used-by :meth:`T15._seed_project()`
	@staticmethod
	def _build_project(root: Path, *, core_ver: str='2.4.7-p4') -> tuple[Path, MagentoProjectConfig]:
		store = root / 'store'
		for d in (root / 'ꘖ/apps/magento', root / 'ꘖ/data/deploy/leases', root / 'ꘖ/data/deploy/receipts', root / 'ꘖ/data/deploy/rollback-blobs', root / 'ꘖ/data/deploy/staged', store / 'app/etc', store / 'pub', store / 'vendor/ngp/core', store / 'vendor/third/pkg'):
			d.mkdir(parents=True, exist_ok=True)
		cfg_doc = {'default_branch': 'main', 'owned_modules': {'mage2pro/core': {'scope': 'shared'}, 'ngp/core': {'scope': 'dedicated'}}, 'reference_policy': {'local_versions_root_var': 'M2_VERSIONS_ROOT'}, 'schema_version': 1}
		(root / 'ꘖ/apps/magento/config.json').write_text(json.dumps(cfg_doc), encoding='utf-8')
		envs = {'environments': {'local': {'kind': 'local', 'root_dir': store.as_posix(), 'url': 'http://localhost.com:2266'}, 'production': {'confinement_prefix': '/home/u/site/html', 'critical_assets': ['pub/static/frontend/Smartwave/porto/en_GB/icon-fonts/font/porto-icons.woff2'], 'edge_cache': {'provider': 'none'}, 'kind': 'remote', 'requires_receipt_from': ['local'], 'root_dir': '/home/u/site/html', 'ssh_target': 'u@host', 'verify_urls': ['https://example.com/']}}, 'schema_version': 1}
		(root / 'ꘖ/environments.json').write_text(json.dumps(envs), encoding='utf-8')
		(store / 'composer.lock').write_text(json.dumps({'packages': [{'name': 'magento/product-community-edition', 'version': core_ver}]}), encoding='utf-8')
		(store / '.gitignore').write_text('*\n!*/\n!/pub/get.php\n', encoding='utf-8', newline='\n')
		(store / 'pub/get.php').write_text('<?php\necho 1;\n', encoding='utf-8', newline='\n')
		(store / 'vendor/ngp/core/composer.json').write_text(json.dumps({'name': 'ngp/core', 'type': 'magento2-module', 'version': '1.0.1'}), encoding='utf-8')
		return (store, MagentoProjectConfig.load(root))
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :meth:`T15._warm_deploy()`
	# @used-by :meth:`T15.t10()`
	# @used-by :meth:`T15.t14()`
	# @used-by :meth:`T15.t15()`
	# @used-by :meth:`T15.t9()`
	@staticmethod
	def _fake_transport(log: list[str]) -> SshPosixTransport:
		# @used-by :meth:`T15._fake_transport()`
		def _run(argv: list[str], *, input_text: str | None=None, timeout: float=60.0) -> Any:
			log.append(input_text or '')
			return SimpleNamespace(returncode=0, stdout='ok', stderr='')
		return SshPosixTransport(ssh_exe='ssh', runner_fn=_run)
	# 2026-12-30
	# "Eliminate cold-import and NTFS fixture spikes in T15":
	# https://github.com/dmitry-ai/harness/issues/1330
	# @used-by tests/1–20/15.py
	@classmethod
	def _preseed(cls) -> None:
		for name, cv in (('t2', '2.4.7-p4'), ('t3', '2.4.7-p4'), ('t7', '2.4.7-p4'), ('t9', '2.4.7-p4'), ('t10', '2.4.3'), ('t11', '2.4.7-p4'), ('t12', '2.4.7-p4'), ('t13', '2.4.7-p4'), ('t14', '2.4.7-p4'), ('t15', '2.4.3'), ('t16', '2.4.7-p4'), ('t17', '2.4.7-p4'), ('t18', '2.4.3'), ('warm', '2.4.7-p4')):
			cls._SEEDED[(name, cv)] = cls._build_project(cls._TD_ROOT / name, core_ver=cv)
		mod12 = cls._SEEDED[('t12', '2.4.7-p4')][0] / 'vendor/ngp/core/etc'
		mod12.mkdir(parents=True, exist_ok=True)
		(mod12 / 'module.xml').write_text('<config><module name="Ngp_Core"/></config>', encoding='utf-8')
		for nm, sub, fls, dels in (('t2', 's1', {'app/design/frontend/A/b/a.phtml': b'<div/>', 'pub/get.php': b'<?php\r\necho 1;\r\n', 'pub/media/a.png': b'\x89PNG\r\n\x1a\n'}, ()), ('t2', 's2', {'app/etc/env.php': b'<?php', 'pub/get.php': b'<?php\necho 2;\n', 'vendor/third/pkg/X.php': b'<?php'}, ()), ('t3', 's', {'vendor/ngp/core/Plugin/A.php': b'<?php\n'}, ()), ('t9', 'stage', {'pub/get.php': b'<?php\necho 1;\n'}, ()), ('t10', 'stage', {'pub/media/banner.png': b'\x89PNG\r\n\x1a\n123'}, ()), ('t11', 'sd', {'composer.json': b'{"extra":{"patches":{"a/b":{"k":"p"}}}}'}, ('app/etc/env.php', 'pub/get.php', 'pub/media/old.png')), ('t12', 'stage', {'vendor/ngp/core/A.php': b'<?php\n'}, ()), ('t13', 'sl', {'pub/media/x.png': b'\x89PNG'}, ()), ('t14', 'srb', {'pub/media/new_bad.png': b'\x89PNG', 'pub/media/old.png': b'\x89PNG2'}, ()), ('t15', 'stage', {'pub/media/banner.png': b'\x89PNG\r\n\x1a\n123'}, ()), ('t16', 'sl', {'pub/media/x.png': b'\x89PNG'}, ())):
			cls._STAGED[(nm, sub)] = PayloadWorkspace.stage_files(cls._TD_ROOT / nm / sub, fls, delete_paths=dels)
		for nm, cv, sub, head in (('t10', '2.4.3', 'stage', 'abc'), ('t12', '2.4.7-p4', 'stage', 'h'), ('t14', '2.4.7-p4', 'srb', 'h'), ('t15', '2.4.3', 'stage', 'abc'), ('t16', '2.4.7-p4', 'sl', 'h')):
			r_dir, (st, cf) = (cls._TD_ROOT / nm, cls._SEEDED[(nm, cv)])
			MagentoDeployOrchestrator(r_dir, store_root=st, config=cf, git_blob_fn=lambda r, p: None).receipts.save('local', repo_heads={'store': head}, non_git_digests={}, payload_sha256=PayloadWorkspace.load(r_dir, cls._STAGED[(nm, sub)]).payload_sha256(), valid=True)
		cls._warm_deploy()
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# 2026-12-30
	# "Eliminate cold-import and NTFS fixture spikes in T15":
	# https://github.com/dmitry-ai/harness/issues/1330
	# @used-by :meth:`T15.t10()`
	# @used-by :meth:`T15.t11()`
	# @used-by :meth:`T15.t12()`
	# @used-by :meth:`T15.t13()`
	# @used-by :meth:`T15.t14()`
	# @used-by :meth:`T15.t15()`
	# @used-by :meth:`T15.t16()`
	# @used-by :meth:`T15.t17()`
	# @used-by :meth:`T15.t18()`
	# @used-by :meth:`T15.t2()`
	# @used-by :meth:`T15.t3()`
	# @used-by :meth:`T15.t7()`
	# @used-by :meth:`T15.t9()`
	@classmethod
	def _seed_project(cls, root: Path, *, core_ver: str='2.4.7-p4') -> tuple[Path, MagentoProjectConfig]:
		hit = cls._SEEDED.get((root.name, core_ver))
		return hit if None is not hit else cls._build_project(root, core_ver=core_ver)
	# 2026-12-30
	# "Eliminate cold-import and NTFS fixture spikes in T15":
	# https://github.com/dmitry-ai/harness/issues/1330
	# @used-by :meth:`T15.t10()`
	# @used-by :meth:`T15.t11()`
	# @used-by :meth:`T15.t12()`
	# @used-by :meth:`T15.t13()`
	# @used-by :meth:`T15.t14()`
	# @used-by :meth:`T15.t15()`
	# @used-by :meth:`T15.t16()`
	# @used-by :meth:`T15.t2()`
	# @used-by :meth:`T15.t3()`
	# @used-by :meth:`T15.t9()`
	@classmethod
	def _stage(cls, root: Path, sub: str, files: dict[str, bytes], *, delete_paths: tuple[str, ...]=()) -> Path:
		hit = cls._STAGED.get((root.name, sub))
		return hit if None is not hit else PayloadWorkspace.stage_files(root / sub, files, delete_paths=delete_paths)
	# 2026-12-27 "Eliminate per-test TemporaryDirectory cleanup spikes in duration-gate tests": https://github.com/dmitry-ai/harness/issues/1021
	# @used-by :meth:`T15.t10()`
	# @used-by :meth:`T15.t11()`
	# @used-by :meth:`T15.t12()`
	# @used-by :meth:`T15.t13()`
	# @used-by :meth:`T15.t14()`
	# @used-by :meth:`T15.t15()`
	# @used-by :meth:`T15.t16()`
	# @used-by :meth:`T15.t17()`
	# @used-by :meth:`T15.t18()`
	# @used-by :meth:`T15.t2()`
	# @used-by :meth:`T15.t3()`
	# @used-by :meth:`T15.t7()`
	# @used-by :meth:`T15.t9()`
	@classmethod
	def _tmp_root(cls, name: str) -> Path:
		# 2026-12-30
		# "Eliminate cold-import and NTFS fixture spikes in T15":
		# https://github.com/dmitry-ai/harness/issues/1330
		root = cls._TD_ROOT / name
		if not root.is_dir():
			root.mkdir(parents=True, exist_ok=True)
		return root
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :meth:`T15._warm_deploy()`
	# @used-by :meth:`T15.t10()`
	# @used-by :meth:`T15.t11()`
	# @used-by :meth:`T15.t12()`
	# @used-by :meth:`T15.t13()`
	# @used-by :meth:`T15.t14()`
	# @used-by :meth:`T15.t15()`
	# @used-by :meth:`T15.t5()`
	# @used-by :meth:`T15.t6()`
	# @used-by :meth:`T15.t8()`
	# @used-by :meth:`T15.t9()`
	@staticmethod
	def _topology() -> dict[str, Any]:
		rows = [{'area': 'frontend', 'code': 'Magento/blank', 'parent_id': None, 'theme_id': 1}, {'area': 'frontend', 'code': 'Smartwave/porto', 'parent_id': 1, 'theme_id': 2}, {'area': 'frontend', 'code': 'Hyva/default', 'parent_id': None, 'theme_id': 3}, {'area': 'frontend', 'code': 'Client/hyva', 'parent_id': 3, 'theme_id': 4}, {'area': 'adminhtml', 'code': 'Magento/backend', 'parent_id': None, 'theme_id': 5}]
		cfgs = [{'path': 'design/theme/theme_id', 'scope': 'stores', 'scope_id': 1, 'value': '2'}, {'path': 'general/locale/code', 'scope': 'stores', 'scope_id': 1, 'value': 'en_GB'}, {'path': 'design/theme/theme_id', 'scope': 'stores', 'scope_id': 2, 'value': '4'}, {'path': 'general/locale/code', 'scope': 'stores', 'scope_id': 2, 'value': 'en_US'}, {'path': 'dev/static/sign', 'scope': 'default', 'scope_id': 0, 'value': '1'}]
		return ThemeTopologyResolver.resolve(theme_rows=rows, store_configs=cfgs, admin_locales=('en_US',))
	# 2026-12-30
	# "Eliminate cold-import and NTFS fixture spikes in T15":
	# https://github.com/dmitry-ai/harness/issues/1330
	# @used-by :meth:`T15._preseed()`
	@classmethod
	def _warm_deploy(cls) -> None:
		w_root, (w_store, w_cfg) = (cls._TD_ROOT / 'warm', cls._SEEDED[('warm', '2.4.7-p4')])
		orch = MagentoDeployOrchestrator(w_root, store_root=w_store, config=w_cfg, transport=cls._fake_transport([]), verifier=StorefrontVerifier(probe_fn=lambda u, t: {'bytes': 0, 'errors': ['HTTP_STATUS: 500'], 'ok': False, 'status': 500, 'url': u}), purger=EdgeCachePurger(), git_blob_fn=lambda r, p: None, preflight_fn=lambda e, w, c: {'core_version': '2.4.7-p4', 'files': {'pub/media/w.png': b'OLD'}, 'installed_packages': {}, 'topology': cls._topology()})
		pdir = orch.stage_payload({'pub/media/w.png': b'\x89PNG'})
		ws = PayloadWorkspace.load(w_root, pdir)
		val = PayloadProvenanceValidator(w_store, w_cfg, git_blob_fn=lambda r, p: None)
		val.validate_workspace(ws)
		val.validate_workspace(PayloadWorkspace.load(w_root, PayloadWorkspace.stage_files(w_root / 's_bad', {'vendor/third/pkg/X.php': b'<?php'})))
		DeployGoalResolver.resolve({'files': {}, 'installed_packages': {}, 'topology': cls._topology()}, {'pub/media/w.png': b'\x89PNG'}, ())
		orch.verify_local(repo_heads={'store': 'w'}, payload_sha256=ws.payload_sha256())
		orch.deploy('production', payload_dir=pdir, repo_heads={'store': 'w'})
		orch.leases.quarantine('production', owner='w', reason='warm')
		orch.lease_action('clear-quarantine', 'production', force=True, reason='warm')
T15._preseed()