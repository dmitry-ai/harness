# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import patch
from Df.Apps.Magento.Cli.MagentoCliAdapter import MagentoCliAdapter
from Df.Apps.Magento.Common.MagentoCommandClassifier import MagentoCommandClassifier
from Df.Apps.Magento.Common.MagentoProjectConfig import MagentoProjectConfig
from Df.Apps.Magento.Common.ThemeTopologyResolver import ThemeTopologyResolver
from Df.Apps.Magento.Deploy.ComposerBypassEvaluator import ComposerBypassEvaluator
# 2026-12-27 "Forbid cross-environment Magento artifact uploads and reckless Composer updates": https://github.com/dmitry-ai/harness/issues/1018
from Df.Apps.Magento.Deploy.DeployGoalResolver import DeployGoalResolver
from Df.Apps.Magento.Deploy.DeployGoalVector import DeployGoalVector
from Df.Apps.Magento.Deploy.HyvaLocalBuilder import HyvaLocalBuilder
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
from Df.Harness.Deploy.ProvenanceValidationOptions import ProvenanceValidationOptions
from Df.Harness.Deploy.SshPosixTransport import SshPosixTransport
from Df.Harness.Deploy.StorefrontVerifier import StorefrontVerifier
from Df.Harness.lib import cli_registry_defs
# 2026-12-29
# "Pre-warm T124 SQLite fixture creation to eliminate duration jitter":
# https://github.com/dmitry-ai/harness/issues/1293
from agent_tools import path_registry as _warm_path_registry
import argparse
import atexit
import json
import tempfile
import unittest
_TD_40 = tempfile.TemporaryDirectory()
atexit.register(_TD_40.cleanup)
_TMP_40 = Path(_TD_40.name).resolve()
for _tname in (f't{i}' for i in range(1, 16)):
	(_TMP_40 / _tname).mkdir(parents=True, exist_ok=True)
_WARM_40 = _warm_path_registry
# 2026-12-26 "Implement local Hyva Tailwind build and opt-in Magento deploy bypass flags": https://github.com/dmitry-ai/harness/issues/988
class T40(unittest.TestCase):
	# 2026-12-27 "Eliminate per-test TemporaryDirectory cleanup spikes in T40 and T49": https://github.com/dmitry-ai/harness/issues/1021
	_td: tempfile.TemporaryDirectory[str] | None = _TD_40
	# 2026-12-26 "Implement local Hyva Tailwind build and opt-in Magento deploy bypass flags": https://github.com/dmitry-ai/harness/issues/988
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		# 2026-12-27 "Eliminate per-test TemporaryDirectory cleanup spikes in T40 and T49": https://github.com/dmitry-ai/harness/issues/1021
		with patch('agent_tools.path_registry.project_paths', side_effect=FileNotFoundError):
			root = self._tmp_root('t1')
			store, cfg = self._seed(root, hyva=True)
			css_rel = 'app/design/frontend/Client/hyva/web/css/styles.css'
			(store / css_rel).write_bytes(b'body{color:#111}')
			topo = ThemeTopologyResolver.resolve(theme_rows=[{'area': 'frontend', 'code': 'Client/hyva', 'parent_id': None, 'theme_id': 1}], store_configs=[{'path': 'design/theme/theme_id', 'scope': 'default', 'scope_id': 0, 'value': '1'}], magento_root=store)
			phtml_rel = 'app/design/frontend/Client/hyva/Magento_Theme/templates/a.phtml'
			ws = PayloadWorkspace.load(root, PayloadWorkspace.stage_files(root / 'st1', {phtml_rel: b'<div class="p-1"/>'}))
			pref = {'core_version': '2.4.7-p4', 'errors': [], 'files': {css_rel: b'body{color:#111}'}, 'installed_packages': {}, 'topology': topo}
			o_same = MagentoDeployOrchestrator(root, store_root=store, config=cfg, hyva_builder_fn=lambda _s, _c: {css_rel: b'body{color:#111}'}, git_blob_fn=lambda _r, _p: None)
			p_same = o_same._build_execution_plan(o_same.registry.get('production'), ws, pref, {'dry_run': False, 'provenance': {}, 'run_id': 'h1'})
			self.assertTrue('HotOverlayPlan' == p_same['strategy'] and (not p_same['maintenance']) and ('npm run build-prod' not in p_same['script']))
			o_chg = MagentoDeployOrchestrator(root, store_root=store, config=cfg, hyva_builder_fn=lambda _s, _c: {css_rel: b'body{color:#222}'}, git_blob_fn=lambda _r, _p: None)
			p_chg = o_chg._build_execution_plan(o_chg.registry.get('production'), ws, pref, {'dry_run': False, 'provenance': {}, 'run_id': 'h2'})
			self.assertTrue('GuardedMaintenancePlan' == p_chg['strategy'] and css_rel in p_chg['script'] and ('npm run build-prod' not in p_chg['script']))
			self.assertEqual(({}, {}), HyvaLocalBuilder.build_changed_themes(store, topo, {phtml_rel: b'<div/>'}, (), dry_run=True))
	# 2026-12-26 "Implement local Hyva Tailwind build and opt-in Magento deploy bypass flags": https://github.com/dmitry-ai/harness/issues/988
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		self.assertFalse(HyvaLocalBuilder.needs_static_topology((),))
		self.assertFalse(HyvaLocalBuilder.needs_static_topology(('vendor/ngp/core/Model/A.php', 'vendor/ngp/core/Test/Unit/view/frontend/web/a.js')))
		self.assertTrue(HyvaLocalBuilder.needs_static_topology(('app/design/frontend/Client/hyva/web/js/a.js',)))
		self.assertTrue(HyvaLocalBuilder.needs_static_topology(('vendor/ngp/core/i18n/en_US.csv',)))
		# 2026-12-27 "Eliminate per-test TemporaryDirectory cleanup spikes in T40 and T49": https://github.com/dmitry-ai/harness/issues/1021
		with patch('agent_tools.path_registry.project_paths', side_effect=FileNotFoundError):
			root = self._tmp_root('t2')
			store, cfg = self._seed(root, hyva=True)
			seen_scripts: list[str] = []
			out_ok = json.dumps({'admin_locales': ['en_US'], 'autoload_classmap_files': [], 'classmap_authoritative': False, 'core_version': '2.4.7-p4', 'db_error': '', 'files_b64': {}, 'installed_packages': {}, 'store_configs': [{'path': 'design/theme/theme_id', 'scope': 'default', 'scope_id': 0, 'value': '1'}], 'stores': [], 'theme_rows': [{'area': 'frontend', 'code': 'Client/hyva', 'parent_id': None, 'theme_id': 1}]})
			tr = SshPosixTransport(ssh_exe=Path('ssh'), runner_fn=lambda _a, **kw: (seen_scripts.append(str(kw.get('input_text') or '')) or SimpleNamespace(returncode=0, stdout=out_ok, stderr='')))
			orch = MagentoDeployOrchestrator(root, store_root=store, config=cfg, transport=tr, git_blob_fn=lambda _r, _p: None)
			ws_php = PayloadWorkspace.load(root, PayloadWorkspace.stage_files(root / 's_php', {'app/code/A/B/C.php': b'<?php\n'}))
			ws_js = PayloadWorkspace.load(root, PayloadWorkspace.stage_files(root / 's_js', {'app/design/frontend/Client/hyva/web/js/a.js': b'1'}))
			sb1 = orch._capture_preflight(orch.registry.get('production'), ws_php, {'dry_run': True, 'run_id': 'r1'})
			orch._capture_preflight(orch.registry.get('production'), ws_js, {'dry_run': True, 'run_id': 'r2'})
			orch._capture_preflight(orch.registry.get('production'), ws_php, {'dry_run': False, 'run_id': 'r3'})
			# 2026-12-30
			# "Extract MagentoDbPrivilegePreflight remote PHP blob into preflight.php":
			# https://github.com/dmitry-ai/harness/issues/1368
			self.assertTrue(bool(MagentoDbPrivilegePreflight.PREFLIGHT_PHP) and "'1' )\n" in seen_scripts[0] and "'0' )\n" in seen_scripts[1] and "'0' )\n" in seen_scripts[2])
			self.assertEqual('hyva', sb1['topology']['areas']['frontend'][0]['engine'])
	# 2026-12-26 "Implement local Hyva Tailwind build and opt-in Magento deploy bypass flags": https://github.com/dmitry-ai/harness/issues/988
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		# 2026-12-27 "Eliminate per-test TemporaryDirectory cleanup spikes in T40 and T49": https://github.com/dmitry-ai/harness/issues/1021
		with patch('agent_tools.path_registry.project_paths', side_effect=FileNotFoundError):
			root = self._tmp_root('t3')
			store, cfg = self._seed(root)
			orch = self._sync_orch(root, store, cfg)
			p1 = orch.stage_payload({'vendor/ngp/core/A.php': b'<?php\n'})
			# 2026-12-27
			# "Encapsulate deploy options in Value Objects with per-path env config gating":
			# https://github.com/dmitry-ai/harness/issues/1092
			# 2026-12-27
			# "Enforce complete owned module release filesets in Composer bypass":
			# https://github.com/dmitry-ai/harness/issues/1100
			# RATCHET-OK: Issue #1100 requires resolved release_changed_files on version bump 1.0.0->1.0.1 for HotOverlayPlan bypass
			with patch.object(ComposerBypassEvaluator, 'resolve_release_changed_files', return_value=('A.php',)):
				self.assertTrue(orch.deploy('production', payload_dir=p1, repo_heads={'s': '1'}, options=DeployRunOptions(skip_upstream_receipts=True, skip_verify=True))['valid'])
			self.assertEqual({'ngp/core': 'ngp/core:1.0.1'}, ComposerBypassEvaluator.load_deferred_lock_sync(root).get('production'))
	# 2026-12-26 "Implement local Hyva Tailwind build and opt-in Magento deploy bypass flags": https://github.com/dmitry-ai/harness/issues/988
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		# 2026-12-27 "Eliminate per-test TemporaryDirectory cleanup spikes in T40 and T49": https://github.com/dmitry-ai/harness/issues/1021
		with patch('agent_tools.path_registry.project_paths', side_effect=FileNotFoundError):
			root = self._tmp_root('t4')
			store, cfg = self._seed(root, prod_extra={'edge_cache': {'api_key_env': 'W4B_MISS_K', 'api_secret_env': 'W4B_MISS_S', 'provider': 'sucuri_waf'}})
			pdir = PayloadWorkspace.stage_files(root / 's_byp', {'vendor/ngp/core/A.php': b'<?php\n'})
			ran, verified, purged = ([], [], [])
			tr = SshPosixTransport(ssh_exe=Path('ssh'), runner_fn=lambda _a, **kw: (ran.append(str(kw.get('input_text') or '')) or SimpleNamespace(returncode=0, stdout='ok', stderr='')))
			ver = StorefrontVerifier(probe_fn=lambda u, _t: (verified.append(u) or {'bytes': 0, 'errors': ['HTTP_STATUS: 500'], 'ok': False, 'status': 500, 'url': u}))
			pur = EdgeCachePurger(http_fn=lambda *_a, **_kw: (purged.append(1) or (500, 'fail')))
			rel_no = SimpleNamespace(evaluate_repo=lambda _r, offline=False: {'errors': ['unreleased'], 'name': 'ngp/core', 'released': False, 'version': '1.0.1'})
			rem_ok = {'ngp/core': {'composer_json': {'name': 'ngp/core', 'type': 'magento2-module', 'version': '1.0.1'}, 'modules': ['Ngp_Core'], 'version': '1.0.1'}}
			orch = MagentoDeployOrchestrator(root, store_root=store, config=cfg, transport=tr, verifier=ver, purger=pur, git_blob_fn=lambda _r, _p: None, release_spec=rel_no, preflight_fn=lambda _e, _w, _c: {'core_version': '2.4.8-p5', 'files': {}, 'installed_packages': rem_ok, 'topology': ThemeTopologyResolver.resolve()}, poll_sleep_fn=lambda _s: None)
			# 2026-12-27
			# "Encapsulate deploy options in Value Objects with per-path env config gating":
			# https://github.com/dmitry-ai/harness/issues/1092
			self.assertFalse(orch.deploy('production', payload_dir=pdir, repo_heads={'s': '1'})['valid'])
			r_byp = orch.deploy('production', payload_dir=pdir, repo_heads={'s': '1'}, options=DeployRunOptions(allow_core_mismatch=True, skip_edge_cache=True, skip_provenance=True, skip_upstream_receipts=True, skip_verify=True))
			self.assertTrue(r_byp['valid'] and 1 == len(ran) and 0 == len(verified) and 0 == len(purged) and None is r_byp['receipt'])
			self.assertTrue(any(('PROVENANCE_SKIPPED' in w for w in r_byp['warnings'])) and any(('CORE_VERSION_MISMATCH_ALLOWED' in w for w in r_byp['warnings'])))
			self.assertIsNone(orch.receipts.load('production'))
	# 2026-12-26 "Implement local Hyva Tailwind build and opt-in Magento deploy bypass flags": https://github.com/dmitry-ai/harness/issues/988
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		p = argparse.ArgumentParser(prog='harness')
		sub = p.add_subparsers(dest='cmd')
		cli_registry_defs.dfh_add_registered_parsers(sub, target_cmd='magento-deploy')
		a_def = p.parse_args(['magento-deploy', 'run', 'proj', '--env', 'production', '--dry-run'])
		self.assertEqual((False, False, False, False, False), (a_def.allow_core_mismatch, a_def.skip_edge_cache, a_def.skip_provenance, a_def.skip_upstream_receipts, a_def.skip_verify))
		a_on = p.parse_args(['magento-deploy', 'run', 'proj', '--env', 'production', '--dry-run', '--allow-core-mismatch', '--skip-edge-cache', '--skip-provenance', '--skip-upstream-receipts', '--skip-verify'])
		self.assertEqual((True, True, True, True, True), (a_on.allow_core_mismatch, a_on.skip_edge_cache, a_on.skip_provenance, a_on.skip_upstream_receipts, a_on.skip_verify))
		seen: list[dict[str, Any]] = []
		fake_orch = SimpleNamespace(config=MagentoProjectConfig(Path('.'), Path('c.json'), 'main', {}, {}), deploy=lambda env, **kw: (seen.append({'env': env, **kw}) or {'env': env, 'exit_code': 0, 'valid': True}))
		# 2026-12-27 "Eliminate per-test TemporaryDirectory cleanup spikes in T40 and T49": https://github.com/dmitry-ai/harness/issues/1021
		with patch('agent_tools.path_registry.project_paths', side_effect=FileNotFoundError):
			a_on.project = self._tmp_root('t5')
			res = MagentoCliAdapter.exec_deploy(a_on, orchestrator_factory=lambda _p: fake_orch, head_reader=lambda _p: 'a' * 40)
		# 2026-12-27
		# "Encapsulate deploy options in Value Objects with per-path env config gating":
		# https://github.com/dmitry-ai/harness/issues/1092
		# RATCHET-OK: Issue #1092 encapsulates deploy CLI flags into DeployRunOptions Value Object forwarded via options=
		self.assertTrue(res['valid'] and isinstance(seen[0]['options'], DeployRunOptions) and all((True is getattr(seen[0]['options'], k) for k in ('allow_core_mismatch', 'skip_edge_cache', 'skip_provenance', 'skip_upstream_receipts', 'skip_verify'))))
	# 2026-12-26 "Implement local Hyva Tailwind build and opt-in Magento deploy bypass flags": https://github.com/dmitry-ai/harness/issues/988
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		# 2026-12-27 "Eliminate per-test TemporaryDirectory cleanup spikes in T40 and T49": https://github.com/dmitry-ai/harness/issues/1021
		with patch('agent_tools.path_registry.project_paths', side_effect=FileNotFoundError):
			root = self._tmp_root('t6')
			store, cfg = self._seed(root, prod_extra={'private_repo_ssh_keys': {'ngp/core': '~/.ssh/ngp_core'}})
			ComposerBypassEvaluator.record_deferred_lock_sync(root, 'production', ('ngp/core:1.0.1',))
			orch = self._sync_orch(root, store, cfg)
			p2 = orch.stage_payload({'composer.json': b'{}'})
			# 2026-12-27
			# "Encapsulate deploy options in Value Objects with per-path env config gating":
			# https://github.com/dmitry-ai/harness/issues/1092
			self.assertTrue(orch.deploy('production', payload_dir=p2, repo_heads={'s': '2'}, options=DeployRunOptions(dry_run=True, skip_upstream_receipts=True))['valid'])
			self.assertEqual({'ngp/core': 'ngp/core:1.0.1'}, ComposerBypassEvaluator.load_deferred_lock_sync(root).get('production'))
			res2 = orch.deploy('production', payload_dir=p2, repo_heads={'s': '2'}, options=DeployRunOptions(skip_upstream_receipts=True, skip_verify=True))
			# 2026-12-27 "Forbid cross-environment Magento artifact uploads and reckless Composer updates": https://github.com/dmitry-ai/harness/issues/1018
			# RATCHET-OK: Issue #1018 replaces destructive composer require --update-with-dependencies with targeted composer update --no-dev --no-interaction without mutating composer.json
			self.assertTrue(res2['valid'] and "composer update 'ngp/core' --no-dev --no-interaction" in res2['plan']['script'] and 'GIT_SSH_COMMAND=' in res2['plan']['script'] and '~/.ssh/ngp_core' in res2['plan']['script'])
			self.assertEqual({}, ComposerBypassEvaluator.load_deferred_lock_sync(root).get('production'))
	# 2026-12-26 "Implement local Hyva Tailwind build and opt-in Magento deploy bypass flags": https://github.com/dmitry-ai/harness/issues/988
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		# 2026-12-27 "Eliminate per-test TemporaryDirectory cleanup spikes in T40 and T49": https://github.com/dmitry-ai/harness/issues/1021
		with patch('agent_tools.path_registry.project_paths', side_effect=FileNotFoundError):
			root = self._tmp_root('t7')
			store, cfg = self._seed(root, hyva=True)
			css_rel, phtml = ('app/design/frontend/Client/hyva/web/css/styles.css', 'app/design/frontend/Client/hyva/Magento_Theme/templates/a.phtml')
			(store / css_rel).write_bytes(b'body{color:#222}\r\n')
			topo = ThemeTopologyResolver.resolve(theme_rows=[{'area': 'frontend', 'code': 'Client/hyva', 'parent_id': None, 'theme_id': 1}], store_configs=[{'path': 'design/theme/theme_id', 'scope': 'default', 'scope_id': 0, 'value': '1'}], magento_root=store)
			ws = PayloadWorkspace.load(root, PayloadWorkspace.stage_files(root / 's_f1', {phtml: b'<div/>'}))
			orch = MagentoDeployOrchestrator(root, store_root=store, config=cfg, hyva_builder_fn=lambda _s, _c: {css_rel: b'body{color:#222}\n'}, git_blob_fn=lambda _r, _p: None)
			plan = orch._build_execution_plan(orch.registry.get('production'), ws, {'core_version': '2.4.7-p4', 'errors': [], 'files': {css_rel: b'body{color:#111}\n'}, 'installed_packages': {}, 'topology': topo}, {'dry_run': False, 'provenance': {}, 'run_id': 'rb1'})
			self.assertTrue('GuardedMaintenancePlan' == plan['strategy'] and css_rel in plan['script'] and ws.load_rollback_manifest('rb1').get('blobs', {}).get(css_rel, {}).get('existed'))
			seen_npm: list[tuple[list[str], dict[str, Any]]] = []
			with patch('Df.Apps.Magento.Deploy.HyvaLocalBuilder.shutil.which', return_value='C:/tools/nodejs/npm.CMD'):
				out_css = HyvaLocalBuilder.run_local_tailwind(store, 'Client/hyva', runner_fn=lambda a, **k: (seen_npm.append((a, k)) or SimpleNamespace(returncode=0, stdout='ok', stderr='')))
			self.assertTrue('C:/tools/nodejs/npm.CMD' == seen_npm[0][0][0] and b'body{color:#222}\n' == out_css[css_rel] and None is not seen_npm[0][1].get('stdin'))
			with self.assertRaises(RuntimeError):
				HyvaLocalBuilder.run_local_tailwind(store, 'Client/hyva', runner_fn=lambda a, **k: SimpleNamespace(returncode=1, stdout='', stderr='boom'))
	# 2026-12-26 "Implement local Hyva Tailwind build and opt-in Magento deploy bypass flags": https://github.com/dmitry-ai/harness/issues/988
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		# 2026-12-27 "Eliminate per-test TemporaryDirectory cleanup spikes in T40 and T49": https://github.com/dmitry-ai/harness/issues/1021
		with patch('agent_tools.path_registry.project_paths', side_effect=FileNotFoundError):
			root = self._tmp_root('t8')
			store, cfg = self._seed(root, prod_extra={'deploy_key': '/home/u/.ssh/default_k', 'private_repo_ssh_keys': {'ngp/core': '~/.ssh/ngp_core', 'ngp/core-pro': '~/.ssh/ngp_pro'}})
			orch = MagentoDeployOrchestrator(root, store_root=store, config=cfg, git_blob_fn=lambda _r, _p: None)
			# 2026-12-27
			# "Encapsulate deploy options in Value Objects with per-path env config gating":
			# https://github.com/dmitry-ai/harness/issues/1092
			r_env = orch.deploy('production', payload_dir=PayloadWorkspace.stage_files(root / 's_env', {'app/etc/env.php': b'<?php'}), repo_heads={'s': '1'}, options=DeployRunOptions(dry_run=True, skip_provenance=True, skip_upstream_receipts=True))
			self.assertTrue((not r_env['valid']) and any(('DENYLIST_PATH' in e for e in r_env['errors'])) and [] == super(MagentoDeployOrchestrator, orch)._validate_payload_safety({}, PayloadWorkspace.load(root, root / 's_env'), {}))
			pl_c = orch._build_execution_plan(orch.registry.get('production'), PayloadWorkspace.load(root, PayloadWorkspace.stage_files(root / 's_c', {'composer.json': b'{}'})), {'core_version': '2.4.7-p4', 'errors': [], 'files': {}, 'installed_packages': {}, 'topology': ThemeTopologyResolver.resolve()}, {'dry_run': True, 'provenance': {}, 'run_id': 'c1'})
			self.assertTrue('BatchMode=yes' in pl_c['script'] and '/home/u/.ssh/default_k' in pl_c['script'] and pl_c['script'].index('~/.ssh/ngp_pro') < pl_c['script'].index('~/.ssh/ngp_core'))
	# 2026-12-26 "Sanitize MagentoDeployOrchestrator dry-run preflight sets and bytes for JSON output": https://github.com/dmitry-ai/harness/issues/990
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		# 2026-12-27 "Eliminate per-test TemporaryDirectory cleanup spikes in T40 and T49": https://github.com/dmitry-ai/harness/issues/1021
		with patch('agent_tools.path_registry.project_paths', side_effect=FileNotFoundError):
			root = self._tmp_root('t9')
			store, cfg = self._seed(root)
			out_ok = json.dumps({'admin_locales': ['en_US'], 'autoload_classmap_files': ['vendor/ngp/core/A.php'], 'classmap_authoritative': False, 'core_version': '2.4.7-p4', 'db_error': '', 'files_b64': {'app/code/A/B/C.php': 'PD9waHAK'}, 'installed_packages': {}, 'store_configs': [], 'stores': [], 'theme_rows': []})
			tr = SshPosixTransport(ssh_exe=Path('ssh'), runner_fn=lambda _a, **_kw: SimpleNamespace(returncode=0, stdout=out_ok, stderr=''))
			orch = MagentoDeployOrchestrator(root, store_root=store, config=cfg, transport=tr, git_blob_fn=lambda _r, _p: None)
			pdir = PayloadWorkspace.stage_files(root / 's_dry', {})
			# 2026-12-27
			# "Encapsulate deploy options in Value Objects with per-path env config gating":
			# https://github.com/dmitry-ai/harness/issues/1092
			res = orch.deploy('production', payload_dir=pdir, repo_heads={'s': '1'}, options=DeployRunOptions(dry_run=True, skip_upstream_receipts=True))
			dumped = json.loads(json.dumps(res))
			self.assertTrue(dumped['valid'] and ['vendor/ngp/core/A.php'] == dumped['preflight']['autoload_classmap_files'] and 6 == dumped['preflight']['files']['app/code/A/B/C.php'])
	# 2026-12-27 "Forbid cross-environment Magento artifact uploads and reckless Composer updates": https://github.com/dmitry-ai/harness/issues/1018
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		with patch('agent_tools.path_registry.project_paths', side_effect=FileNotFoundError):
			root = self._tmp_root('t10')
			store, cfg = self._seed(root)
			deny_up = {'composer.lock': b'{}', 'auth.json': b'{}', '.env': b'X=1', '.env.prod': b'X=1', 'vendor/autoload.php': b'<?php', 'vendor/composer/installed.json': b'{}', 'vendor/bin/phpcs': b'#!/bin/sh', 'app/etc/k.key': b'k', 'vendor/third/x.php': b'<?php'}
			ws_deny = PayloadWorkspace.load(root, PayloadWorkspace.stage_files(root / 's_d', deny_up, delete_paths=('vendor/composer/autoload_real.php',)))
			ws_env = PayloadWorkspace.load(root, PayloadWorkspace.stage_files(root / 's_e', {'pub/.htaccess': b'RewriteEngine On\n', 'pub/robots.txt': b'User-agent: *\n', 'pub/get.php': b'<?php\n'}))
			blobs = {(store, '.gitignore'): b'*\n!*/\n!/pub/.htaccess\n!/pub/robots.txt\n!/pub/get.php\n', (store, 'pub/.htaccess'): b'RewriteEngine On\n', (store, 'pub/robots.txt'): b'User-agent: *\n', (store, 'pub/get.php'): b'<?php\n'}
			val = PayloadProvenanceValidator(store, cfg, git_blob_fn=lambda r, p: blobs.get((r, p)))
			e_safe, r_env = (val.validate_safety(ws_deny), val.validate_workspace(ws_env))
			# 2026-12-27
			# "Encapsulate deploy options in Value Objects with per-path env config gating":
			# https://github.com/dmitry-ai/harness/issues/1092
			# RATCHET-OK: Issue #1092 replaces coarse boolean allow_env_config with per-path allow_env_paths in ProvenanceValidationOptions
			r_allow = val.validate_workspace(ws_env, ProvenanceValidationOptions(allow_env_paths=('pub/.htaccess', 'pub/robots.txt')))
			self.assertTrue(all((any((p in e and 'DENYLIST_PATH' in e for e in e_safe)) for p in ('composer.lock', 'auth.json', '.env', 'vendor/autoload.php', 'vendor/composer/', 'vendor/bin/', 'k.key'))) and any(('FOREIGN_VENDOR_UPLOAD_FORBIDDEN' in e for e in e_safe)))
			self.assertTrue((not r_env['valid']) and any(('ENV_SENSITIVE_FILE_BLOCKED' in e and 'pub/.htaccess' in e for e in r_env['errors'])) and any(('ENV_SENSITIVE_FILE_BLOCKED' in e and 'pub/robots.txt' in e for e in r_env['errors'])) and r_allow['valid'])
	# 2026-12-27 "Forbid cross-environment Magento artifact uploads and reckless Composer updates": https://github.com/dmitry-ai/harness/issues/1018
	# @used-by :mod:`unittest`
	def t11(self) -> None:
		with patch('agent_tools.path_registry.project_paths', side_effect=FileNotFoundError):
			root = self._tmp_root('t11')
			store, cfg = self._seed(root, prod_extra={'private_repo_ssh_keys': {'ngp/core': '~/.ssh/ngp_core'}})
			env = MagentoDeployOrchestrator(root, store_root=store, config=cfg, git_blob_fn=lambda _r, _p: None).registry.get('production')
			rem_cj = json.dumps({'replace': {'mageworx/module-info': '*'}, 'require': {'php': '^8.3', 'ngp/core': '*'}}).encode('utf-8')
			loc_cj = json.dumps({'require': {'php': '^8.3', 'ngp/core': '*', 'mageworx/module-geoip': '2.3.12'}}).encode('utf-8')
			g_diff = DeployGoalResolver.resolve({'files': {'composer.json': rem_cj}, 'installed_packages': {}, 'topology': ThemeTopologyResolver.resolve()}, {'composer.json': loc_cj}, ())
			p_diff = MagentoDeployPlanBuilder.build(env, g_diff, uploads={'composer.json': loc_cj}, deletes=(), overlay_bytes={}, run_id='cu1', topology=ThemeTopologyResolver.resolve())
			# 2026-12-28
			# "Strip unchanged root composer.json uploads via full JSON semantic equality":
			# https://github.com/dmitry-ai/harness/issues/1183
			# RATCHET-OK: Issue #1183 skips composer update --lock on identical root composer.json; vary scripts to exercise --lock
			loc_lock = json.dumps({'require': {'php': '^8.3', 'ngp/core': '*', 'mageworx/module-geoip': '2.3.12'}, 'scripts': {'x': ['y']}}).encode('utf-8')
			g_lock = DeployGoalResolver.resolve({'files': {'composer.json': loc_cj}, 'installed_packages': {}, 'topology': ThemeTopologyResolver.resolve()}, {'composer.json': loc_lock}, ())
			p_lock = MagentoDeployPlanBuilder.build(env, g_lock, uploads={'composer.json': loc_lock}, deletes=(), overlay_bytes={}, run_id='cu2', topology=ThemeTopologyResolver.resolve())
			p_no = MagentoDeployPlanBuilder.build(env, DeployGoalVector(composer=True, maintenance=True), uploads={}, deletes=(), overlay_bytes={}, run_id='cu3', topology=ThemeTopologyResolver.resolve())
			self.assertTrue("composer update 'mageworx/module-geoip' 'mageworx/module-info' --no-dev --no-interaction" in p_diff['script'] and 'composer require' not in p_diff['script'] and '--update-with-dependencies' not in p_diff['script'])
			self.assertTrue('composer update --lock --no-dev --no-interaction' in p_lock['script'] and 'composer install --no-dev --no-interaction' in p_no['script'])
	# 2026-12-27 "Forbid cross-environment Magento artifact uploads and reckless Composer updates": https://github.com/dmitry-ai/harness/issues/1018
	# @used-by :mod:`unittest`
	def t12(self) -> None:
		with patch('agent_tools.path_registry.project_paths', side_effect=FileNotFoundError):
			root = self._tmp_root('t12')
			store, cfg = self._seed(root)
			(store / 'pub').mkdir(parents=True, exist_ok=True)
			(store / 'vendor/magento/mod').mkdir(parents=True, exist_ok=True)
			(store / 'pub/get.php').write_text('<?php\n', encoding='utf-8')
			(store / 'vendor/magento/mod/A.php').write_text('<?php\n', encoding='utf-8')
			gi = b'*\n!*/\n!/pub/get.php\n!/vendor/magento/mod/A.php\n'
			ov_raw = VendorOverlayRestorer.list_whitelisted_overlays(store, cfg, git_blob_fn=lambda _r, p: gi if '.gitignore' == p else None)
			ov_all = VendorOverlayRestorer.filter_overlays_for_remote(ov_raw)
			ov_ngp = VendorOverlayRestorer.filter_overlays_for_remote(ov_raw, touched_packages=('ngp/core',))
			ov_mag = VendorOverlayRestorer.filter_overlays_for_remote(ov_raw, touched_packages=('magento/mod',))
			p = argparse.ArgumentParser(prog='harness')
			cli_registry_defs.dfh_add_registered_parsers(p.add_subparsers(dest='cmd'), target_cmd='magento-deploy')
			# 2026-12-27
			# "Encapsulate deploy options in Value Objects with per-path env config gating":
			# https://github.com/dmitry-ai/harness/issues/1092
			# RATCHET-OK: Issue #1092 replaces coarse --allow-env-config boolean with repeatable per-path --allow-env-path CLI option
			a_ec = p.parse_args(['magento-deploy', 'run', 'proj', '--env', 'production', '--dry-run', '--allow-env-path', 'pub/.htaccess'])
			self.assertTrue(('pub/get.php', 'vendor/magento/mod/A.php') == ov_all and () == ov_ngp and ('vendor/magento/mod/A.php',) == ov_mag and ['pub/.htaccess'] == a_ec.allow_env_path)
			self.assertTrue(all((MagentoCommandClassifier.classify(c)['blocked'] for c in ('ftp prod.example', 'lftp sftp://u@h', 'plink u@h "rm -rf /"', 'pscp a u@h:/b', 'rclone copy staging: prod:', 'winscp u@h', 'winscp.com /command "put a b"'))))
	# 2026-12-27 "Forbid cross-environment Magento artifact uploads and reckless Composer updates": https://github.com/dmitry-ai/harness/issues/1018
	# @used-by :mod:`unittest`
	def t13(self) -> None:
		with patch('agent_tools.path_registry.project_paths', side_effect=FileNotFoundError):
			root = self._tmp_root('t13')
			store, cfg = self._seed(root)
			ov = ('pub/get.php', 'setup/a.php', 'vendor/magento/mod/A.php')
			self.assertEqual(((), ('pub/get.php', 'setup/a.php'), ov), (VendorOverlayRestorer.filter_overlays_for_remote(ov, touched_packages=()), VendorOverlayRestorer.filter_overlays_for_remote(ov, touched_packages=('magento/magento2-base',)), VendorOverlayRestorer.filter_overlays_for_remote(ov, touched_packages=None)))
			rem_cj, loc_cj = (b'{"require":{"php":"^8.3"}}', b'{"require":{"php":"^8.3","php-http/httplug":"^2.0"}}')
			g_hp = DeployGoalResolver.resolve({'files': {'composer.json': rem_cj}, 'installed_packages': {}, 'topology': ThemeTopologyResolver.resolve()}, {'composer.json': loc_cj}, ())
			self.assertEqual(('php-http/httplug',), g_hp.composer_packages)
			with self.assertRaises(ValueError):
				DeployGoalResolver.resolve({'files': {}, 'installed_packages': {}, 'topology': ThemeTopologyResolver.resolve()}, {'composer.json': loc_cj}, ())
			with self.assertRaises(ValueError):
				DeployGoalResolver.resolve({'files': {'composer.json': b'{bad'}, 'installed_packages': {}, 'topology': ThemeTopologyResolver.resolve()}, {'composer.json': loc_cj}, ())
			ws_n = PayloadWorkspace.load(root, PayloadWorkspace.stage_files(root / 'sn', {'sub/.env': b'A=1', 'app/etc/auth.json': b'{}', 'vendor/ngp/core/.git/config': b'[core]'}, delete_paths=('vendor/third/old.php',)))
			val = PayloadProvenanceValidator(store, cfg, git_blob_fn=lambda _r, p: b'RewriteEngine On\n' if 'pub/.htaccess' == p else None)
			es = val.validate_safety(ws_n)
			# 2026-12-27
			# "Encapsulate deploy options in Value Objects with per-path env config gating":
			# https://github.com/dmitry-ai/harness/issues/1092
			r_off = val.validate_workspace(PayloadWorkspace.load(root, PayloadWorkspace.stage_files(root / 'se', {'pub/.htaccess': b'RewriteEngine On\n'})), ProvenanceValidationOptions(offline=True))
			self.assertTrue(all((any((p in e and 'DENYLIST_PATH' in e for e in es)) for p in ('sub/.env', 'app/etc/auth.json', 'vendor/ngp/core/.git/config'))) and any(('FOREIGN_VENDOR_DELETE_FORBIDDEN' in e for e in es)))
			self.assertTrue((not r_off['valid']) and any(('ENV_SENSITIVE_FILE_BLOCKED' in e for e in r_off['errors'])))
	# 2026-12-27 "Forbid cross-environment Magento artifact uploads and reckless Composer updates": https://github.com/dmitry-ai/harness/issues/1018
	# @used-by :mod:`unittest`
	def t14(self) -> None:
		with patch('agent_tools.path_registry.project_paths', side_effect=FileNotFoundError):
			root = self._tmp_root('t14')
			store, cfg = self._seed(root)
			val = PayloadProvenanceValidator(store, cfg, git_blob_fn=lambda _r, _p: None)
			r_del = val.validate_workspace(PayloadWorkspace.load(root, PayloadWorkspace.stage_files(root / 'sd', {}, delete_paths=('vendor/third/old.php',))))
			self.assertTrue((not r_del['valid']) and any(('FOREIGN_VENDOR_DELETE_FORBIDDEN' in e for e in r_del['errors'])))
			loc_cj = b'{"require":{"mageworx/module-geoip":"2.3.12"}}'
			p_cj = PayloadWorkspace.stage_files(root / 'sc', {'composer.json': loc_cj})
			gb = lambda r, p: loc_cj if (store, 'composer.json') == (r, p) else None
			# 2026-12-27
			# "Encapsulate deploy options in Value Objects with per-path env config gating":
			# https://github.com/dmitry-ai/harness/issues/1092
			r_loc = MagentoDeployOrchestrator(root, store_root=store, config=cfg, git_blob_fn=gb).deploy('local', payload_dir=p_cj, repo_heads={'s': '1'}, options=DeployRunOptions(dry_run=True))
			orch_rem = MagentoDeployOrchestrator(root, store_root=store, config=cfg, git_blob_fn=gb, preflight_fn=lambda _e, _w, _c: {'core_version': '2.4.7-p4', 'errors': [], 'files': {}, 'installed_packages': {}, 'topology': ThemeTopologyResolver.resolve()})
			r_rem = orch_rem.deploy('production', payload_dir=p_cj, repo_heads={'s': '1'}, options=DeployRunOptions(dry_run=True, skip_upstream_receipts=True))
			self.assertTrue(r_loc['valid'] and 'LocalVerifyPlan' == r_loc['plan']['strategy'] and (not r_rem['valid']) and 'BlockedPreflight' == r_rem['plan']['strategy'] and any(('REMOTE_COMPOSER_JSON_MISSING' in e for e in r_rem['errors'])))
			self.assertEqual(((), ('ngp/core',), None), (VendorOverlayRestorer.touched_for_goal(DeployGoalVector(composer=True), {'composer.json': b'{}'}), VendorOverlayRestorer.touched_for_goal(DeployGoalVector(composer=True, composer_packages=('ngp/core',)), {}), VendorOverlayRestorer.touched_for_goal(DeployGoalVector(composer=True), {})))
	# 2026-12-27
	# "Encapsulate deploy options in Value Objects with per-path env config gating":
	# https://github.com/dmitry-ai/harness/issues/1092
	# @used-by :mod:`unittest`
	def t15(self) -> None:
		with patch('agent_tools.path_registry.project_paths', side_effect=FileNotFoundError):
			root = self._tmp_root('t15')
			store, cfg = self._seed(root)
			deny_ws = PayloadWorkspace.load(root, PayloadWorkspace.stage_files(root / 's15d', {'sub/composer.lock': b'{}', 'composer.phar': b'phar', 'tools/composer.phar': b'phar', 'app/etc/env.php.bak': b'<?php', 'app/etc/env.local.php': b'<?php', 'sub/env.php.old': b'<?php'}))
			ok_ws = PayloadWorkspace.load(root, PayloadWorkspace.stage_files(root / 's15ok', {'vendor/ngp/core/Model/Env.php': b'<?php\n', 'app/code/Acme/Core/Env.php': b'<?php\n'}))
			env_ws = PayloadWorkspace.load(root, PayloadWorkspace.stage_files(root / 's15e', {'pub/.htaccess': b'RewriteEngine On\n', 'pub/robots.txt': b'User-agent: *\n', 'app/etc/config.php': b'<?php return [];\n'}))
			blobs = {(store, '.gitignore'): b'*\n!*/\n!/pub/.htaccess\n!/pub/robots.txt\n!/app/etc/config.php\n', (store, 'pub/.htaccess'): b'RewriteEngine On\n', (store, 'pub/robots.txt'): b'User-agent: *\n', (store, 'app/etc/config.php'): b'<?php return [];\n'}
			val = PayloadProvenanceValidator(store, cfg, git_blob_fn=lambda r, p: blobs.get((r, p)))
			e_deny = val.validate_safety(deny_ws)
			self.assertTrue(all((any((p in e and 'DENYLIST_PATH' in e for e in e_deny)) for p in ('sub/composer.lock', 'composer.phar', 'tools/composer.phar', 'app/etc/env.php.bak', 'app/etc/env.local.php', 'sub/env.php.old'))) and [] == val.validate_safety(ok_ws))
			r_one = val.validate_workspace(env_ws, ProvenanceValidationOptions(allow_env_paths=('./pub/.htaccess',)))
			self.assertTrue((not r_one['valid']) and (not any(('pub/.htaccess' in e for e in r_one['errors']))) and any(('pub/robots.txt' in e for e in r_one['errors'])) and any(('app/etc/config.php' in e for e in r_one['errors'])))
			self.assertTrue(val.validate_workspace(env_ws, ProvenanceValidationOptions(allow_env_paths=(r'.\pub\.htaccess', '/pub/robots.txt', 'app/etc/config.php')))['valid'])
	# 2026-12-27
	# "Encapsulate deploy options in Value Objects with per-path env config gating":
	# https://github.com/dmitry-ai/harness/issues/1092
	# @used-by :mod:`unittest`
	def t16(self) -> None:
		self.assertIn('pub/.htaccess', PayloadProvenanceValidator.ENV_SENSITIVE_EXACT)
		self.assertEqual(('pub/.htaccess',), ProvenanceValidationOptions.from_context({'allow_env_paths': './pub/.htaccess'}, {'kind': 'local'}).allow_env_paths)
		opts = DeployRunOptions(allow_env_paths=(r'.\pub\.htaccess',), extra_context={'allow_env_paths': 'pub/robots.txt', 'owner': 'hijacked', 'custom': 1})
		with self.assertRaises(TypeError):
			opts.non_git_digests['k'] = 'v'
		ctx = opts.to_context('real', 'r1', 'sha', {})
		self.assertEqual(('real', ('pub/.htaccess',), 1), (ctx['owner'], ctx['allow_env_paths'], ctx['custom']))
		p = argparse.ArgumentParser(prog='harness')
		cli_registry_defs.dfh_add_registered_parsers(p.add_subparsers(dest='cmd'), target_cmd='magento-deploy')
		self.assertEqual(['pub/.htaccess', 'pub/robots.txt'], p.parse_args(['magento-deploy', 'run', 'proj', '--env', 'production', '--dry-run', '--allow-env-path', 'pub/.htaccess', '--allow-env-path', 'pub/robots.txt']).allow_env_path)
	# 2026-12-26 "Implement local Hyva Tailwind build and opt-in Magento deploy bypass flags": https://github.com/dmitry-ai/harness/issues/988
	# @used-by :meth:`T40.t1()`
	# @used-by :meth:`T40.t10()`
	# @used-by :meth:`T40.t11()`
	# @used-by :meth:`T40.t12()`
	# @used-by :meth:`T40.t13()`
	# @used-by :meth:`T40.t14()`
	# @used-by :meth:`T40.t15()`
	# @used-by :meth:`T40.t2()`
	# @used-by :meth:`T40.t3()`
	# @used-by :meth:`T40.t4()`
	# @used-by :meth:`T40.t6()`
	# @used-by :meth:`T40.t7()`
	# @used-by :meth:`T40.t8()`
	# @used-by :meth:`T40.t9()`
	@staticmethod
	def _seed(root: Path, *, hyva: bool=False, prod_extra: dict[str, Any] | None=None) -> tuple[Path, MagentoProjectConfig]:
		store = root / 'store'
		dirs = (root / '\ua616/apps/magento', store / 'app/design/frontend/Client/hyva/web/css', store / 'app/design/frontend/Client/hyva/web/tailwind', store / 'vendor/ngp/core/etc') if hyva else (root / '\ua616/apps/magento', store / 'vendor/ngp/core/etc')
		for d in dirs:
			d.mkdir(parents=True, exist_ok=True)
		(root / '\ua616/apps/magento/config.json').write_text(json.dumps({'default_branch': 'main', 'owned_modules': {'ngp/core': {'scope': 'dedicated'}}, 'schema_version': 1}), encoding='utf-8')
		prod: dict[str, Any] = {'confinement_prefix': '/srv/app', 'edge_cache': {'provider': 'none'}, 'kind': 'remote', 'requires_receipt_from': ['local'], 'root_dir': '/srv/app/html', 'ssh_target': 'u@prod', 'verify_urls': ['https://prod.example/']}
		prod.update(prod_extra or {})
		envs = {'environments': {'local': {'kind': 'local', 'root_dir': store.as_posix(), 'url': 'https://localhost:2266/'}, 'production': prod}, 'schema_version': 1}
		(root / '\ua616/environments.json').write_text(json.dumps(envs), encoding='utf-8')
		(store / 'composer.lock').write_text(json.dumps({'packages': [{'name': 'magento/product-community-edition', 'version': '2.4.7-p4'}]}), encoding='utf-8')
		(store / 'vendor/ngp/core/composer.json').write_text(json.dumps({'name': 'ngp/core', 'type': 'magento2-module', 'version': '1.0.1'}), encoding='utf-8')
		(store / 'vendor/ngp/core/etc/module.xml').write_text('<config><module name="Ngp_Core"/></config>', encoding='utf-8')
		return (store, MagentoProjectConfig.load(root))
	# 2026-12-26 "Implement local Hyva Tailwind build and opt-in Magento deploy bypass flags": https://github.com/dmitry-ai/harness/issues/988
	# @used-by :meth:`T40.t3()`
	# @used-by :meth:`T40.t6()`
	@staticmethod
	def _sync_orch(root: Path, store: Path, cfg: MagentoProjectConfig) -> MagentoDeployOrchestrator:
		mod = store / 'vendor/ngp/core'
		tr = SshPosixTransport(ssh_exe=Path('ssh'), runner_fn=lambda _a, **kw: SimpleNamespace(returncode=0, stdout='DF_WORKER_PID=9\n' if 'nohup' in str(kw.get('input_text') or '') else '{"alive":false,"status":{"done":true,"exit_code":0,"irreversible":true,"mutated":true,"ok":true,"phase":"done","pid":9}}\n', stderr=''))
		ver = StorefrontVerifier(probe_fn=lambda u, _t: {'bytes': 16, 'errors': [], 'ok': True, 'status': 200, 'url': u})
		rem_pkg = {'ngp/core': {'composer_json': {'name': 'ngp/core', 'type': 'magento2-module', 'version': '1.0.0'}, 'modules': ['Ngp_Core'], 'version': '1.0.0'}}
		rel_ok = SimpleNamespace(evaluate_repo=lambda _r, offline=False: {'errors': [], 'name': 'ngp/core', 'released': True, 'version': '1.0.1'})
		return MagentoDeployOrchestrator(root, store_root=store, config=cfg, transport=tr, verifier=ver, purger=EdgeCachePurger(), git_blob_fn=lambda r, p: b'<?php\n' if (mod, 'A.php') == (r, p) else (b'{}' if (store, 'composer.json') == (r, p) else None), release_spec=rel_ok, preflight_fn=lambda _e, _w, _c: {'core_version': '2.4.7-p4', 'files': {}, 'installed_packages': rem_pkg, 'topology': ThemeTopologyResolver.resolve()}, poll_sleep_fn=lambda _s: None)
	# 2026-12-27 "Eliminate per-test TemporaryDirectory cleanup spikes in T40 and T49": https://github.com/dmitry-ai/harness/issues/1021
	# @used-by :meth:`T40.t1()`
	# @used-by :meth:`T40.t10()`
	# @used-by :meth:`T40.t11()`
	# @used-by :meth:`T40.t12()`
	# @used-by :meth:`T40.t13()`
	# @used-by :meth:`T40.t14()`
	# @used-by :meth:`T40.t15()`
	# @used-by :meth:`T40.t2()`
	# @used-by :meth:`T40.t3()`
	# @used-by :meth:`T40.t4()`
	# @used-by :meth:`T40.t5()`
	# @used-by :meth:`T40.t6()`
	# @used-by :meth:`T40.t7()`
	# @used-by :meth:`T40.t8()`
	# @used-by :meth:`T40.t9()`
	@classmethod
	def _tmp_root(cls, name: str) -> Path:
		if None is cls._td:
			cls._td = tempfile.TemporaryDirectory()
			atexit.register(cls._td.cleanup)
		root = Path(cls._td.name).resolve() / name
		root.mkdir(parents=True, exist_ok=True)
		return root
