# 2026-12-28 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
from Df.Apps.Magento.Cli.MagentoCliAdapter import MagentoCliAdapter
from Df.Apps.Magento.Common.MagentoProjectConfig import MagentoProjectConfig
from Df.Apps.Magento.Common.ThemeTopologyResolver import ThemeTopologyResolver
from Df.Apps.Magento.Deploy.DeployGoalResolver import DeployGoalResolver
from Df.Apps.Magento.Deploy.DeployGoalVector import DeployGoalVector
from Df.Apps.Magento.Deploy.MagentoDbPrivilegePreflight import MagentoDbPrivilegePreflight
from Df.Apps.Magento.Deploy.MagentoDeployOrchestrator import MagentoDeployOrchestrator
from Df.Apps.Magento.Deploy.MagentoDeployPlanBuilder import MagentoDeployPlanBuilder
from Df.Apps.Magento.Deploy.MagentoEmergencyRecoverer import MagentoEmergencyRecoverer
from Df.Harness.Deploy.DeployRunOptions import DeployRunOptions
from Df.Harness.Deploy.DualEnvironmentLease import DualEnvironmentLease
from Df.Harness.Deploy.EdgeCachePurger import EdgeCachePurger
from Df.Harness.Deploy.PayloadWorkspace import PayloadWorkspace
from Df.Harness.Deploy.SshPosixTransport import SshPosixTransport
from Df.Harness.Deploy.StorefrontVerifier import StorefrontVerifier
from Df.Harness.lib.cli_registry_defs import REGISTRY, dfh_ensure_builtin_plugins
import atexit
# 2026-12-30
# "Extract MagentoDbPrivilegePreflight remote PHP blob into preflight.php":
# https://github.com/dmitry-ai/harness/issues/1368
import base64
import json
import re
import tempfile
import unittest
# 2026-12-28
# "Extract Magento DB privilege preflight and gate setup:upgrade before maintenance":
# https://github.com/dmitry-ai/harness/issues/1182
class T118(unittest.TestCase):
	_td: tempfile.TemporaryDirectory[str] | None = None
	# 2026-12-28
	# "Extract Magento DB privilege preflight and gate setup:upgrade before maintenance":
	# https://github.com/dmitry-ai/harness/issues/1182
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		for path in ('app/etc/config.php', 'composer.json', 'vendor/ngp/core/Model/A.php', 'app/code/A/B/etc/db_schema.xml', 'app/code/A/B/etc/module.xml', 'app/code/A/B/Setup/Patch/Data/Fix.php', 'app/code/A/B/Setup/UpgradeData.php'):
			self.assertTrue(MagentoDbPrivilegePreflight.may_require_upgrade((path,)), path)
		for path in ('pub/media/a.png', 'app/design/frontend/A/b/web/css/a.css', 'vendor/ngp/core/Test/Unit/X.php', 'app/code/A/B/Model/Helper.php'):
			self.assertFalse(MagentoDbPrivilegePreflight.may_require_upgrade((path,)), path)
	# 2026-12-28
	# "Extract Magento DB privilege preflight and gate setup:upgrade before maintenance":
	# https://github.com/dmitry-ai/harness/issues/1182
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		upg, no_upg = (DeployGoalVector(upgrade=True), DeployGoalVector(upgrade=False))
		self.assertEqual([], MagentoDbPrivilegePreflight.missing_upgrade_privileges({'db_checked': True, 'db_grants': (), 'db_name': 'ngp_db', 'db_temp_table_ok': False}, no_upg))
		self.assertTrue(any(('PREFLIGHT_DB_PRIVILEGES_UNCHECKED' in e for e in MagentoDbPrivilegePreflight.missing_upgrade_privileges({'db_checked': False}, upg))))
		part = MagentoDbPrivilegePreflight.missing_upgrade_privileges({'db_checked': True, 'db_grants': ("GRANT SELECT, INSERT ON `ngp_db`.* TO 'u'@'localhost'",), 'db_name': 'ngp_db', 'db_temp_table_ok': True}, upg)
		self.assertTrue(any(('PREFLIGHT_DB_PRIVILEGES_MISSING' in e and 'TRIGGER' in e and 'CREATE TEMPORARY TABLES' in e for e in part)))
		self.assertEqual([], MagentoDbPrivilegePreflight.missing_upgrade_privileges({'db_checked': True, 'db_grants': ("GRANT ALL PRIVILEGES ON `ngp_db`.* TO 'u'@'localhost'",), 'db_name': 'ngp_db', 'db_temp_table_ok': True}, upg))
		self.assertEqual([], MagentoDbPrivilegePreflight.missing_upgrade_privileges({'db_checked': True, 'db_grants': ("GRANT ALL ON `ngp\\_%`.* TO 'u'@'localhost'",), 'db_name': 'ngp_db', 'db_temp_table_ok': True}, upg))
		self.assertTrue(bool(MagentoDbPrivilegePreflight.missing_upgrade_privileges({'db_checked': True, 'db_grants': ("GRANT ALL ON `ngp\\_x%`.* TO 'u'@'localhost'",), 'db_name': 'ngp_db', 'db_temp_table_ok': True}, upg)))
		tmp_fail = MagentoDbPrivilegePreflight.missing_upgrade_privileges({'db_checked': True, 'db_grants': ("GRANT ALL ON *.* TO 'u'@'localhost'",), 'db_name': 'ngp_db', 'db_temp_table_error': 'Access denied', 'db_temp_table_ok': False}, upg)
		self.assertTrue(any(('PREFLIGHT_DB_TEMP_TABLE_FAILED' in e for e in tmp_fail)))
	# 2026-12-28
	# "Extract Magento DB privilege preflight and gate setup:upgrade before maintenance":
	# https://github.com/dmitry-ai/harness/issues/1182
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		root = self._tmp_root('m1_orch')
		store = root / 'store'
		for d in (root / 'ꘖ/apps/magento', store):
			d.mkdir(parents=True, exist_ok=True)
		(root / 'ꘖ/apps/magento/config.json').write_text(json.dumps({'default_branch': 'main', 'owned_modules': {}, 'schema_version': 1}), encoding='utf-8')
		(root / 'ꘖ/environments.json').write_text(json.dumps({'environments': {'local': {'kind': 'local', 'root_dir': store.as_posix(), 'url': 'https://loc/'}, 'production': {'confinement_prefix': '/srv/app', 'edge_cache': {'provider': 'none'}, 'kind': 'remote', 'requires_receipt_from': ['local'], 'root_dir': '/srv/app/html', 'ssh_target': 'u@prod', 'verify_urls': ['https://prod/']}}, 'schema_version': 1}), encoding='utf-8')
		(store / 'composer.lock').write_text(json.dumps({'packages': [{'name': 'magento/product-community-edition', 'version': '2.4.7-p4'}]}), encoding='utf-8')
		pdir = PayloadWorkspace.stage_files(root / 'st', {'app/code/A/B/etc/db_schema.xml': b'<schema/>'})
		seen: list[str] = []
		pf_json = json.dumps({'core_version': '2.4.7-p4', 'db_checked': True, 'db_grants': ["GRANT SELECT, INSERT ON `a1891293_el9ndb`.* TO 'u'@'localhost'"], 'db_name': 'a1891293_el9ndb', 'db_temp_table_error': 'denied', 'db_temp_table_ok': False})
		tr = SshPosixTransport(ssh_exe=Path('ssh'), runner_fn=lambda _a, **kw: (seen.append(str(kw.get('input_text') or '')) or SimpleNamespace(returncode=0, stdout=pf_json, stderr='')))
		orch = MagentoDeployOrchestrator(root, store_root=store, config=MagentoProjectConfig.load(root), transport=tr, verifier=StorefrontVerifier(probe_fn=lambda u, _t: {'bytes': 8, 'errors': [], 'ok': True, 'status': 200, 'url': u}), purger=EdgeCachePurger(), git_blob_fn=lambda _r, _p: b'<schema/>')
		orch.receipts.save('local', repo_heads={'s': '1' * 40}, payload_sha256=PayloadWorkspace.load(root, pdir).payload_sha256(), valid=True)
		res = orch.deploy('production', payload_dir=pdir, repo_heads={'s': '1' * 40}, options=DeployRunOptions(dry_run=True))
		self.assertTrue((not res['valid']) and 1 == len(seen) and "'0'" in seen[0] and any(('PREFLIGHT_DB_PRIVILEGES_MISSING' in e for e in res['errors'])) and any(('PREFLIGHT_DB_TEMP_TABLE_FAILED' in e for e in res['errors'])))
		php = getattr(MagentoDeployOrchestrator, '_MagentoDeployOrchestrator__PREFLIGHT_PHP')
		self.assertTrue(php == MagentoDbPrivilegePreflight.PREFLIGHT_PHP and 'SHOW GRANTS FOR CURRENT_USER()' in php and 'CURRENT_ROLE()' in php and 'CREATE TEMPORARY TABLE' in php)
	# 2026-12-28
	# "Strip unchanged root composer.json uploads via full JSON semantic equality":
	# https://github.com/dmitry-ai/harness/issues/1183
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		topo = ThemeTopologyResolver.resolve()
		base = {'autoload': {'psr-4': {'A\\': 'src/'}}, 'conflict': {'x/y': '*'}, 'provide': {'p/q': '1.0'}, 'require': {'ext-intl': '*', 'ngp/core': '*', 'php': '^8.3'}, 'scripts': {'post-install-cmd': ['echo ok']}}
		rem = json.dumps(base, sort_keys=True, indent=2).encode('utf-8')
		same = json.dumps(base, separators=(',', ':')).encode('utf-8')
		g_same = DeployGoalResolver.resolve({'files': {'composer.json': rem}, 'installed_packages': {}, 'topology': topo}, {'composer.json': same}, ())
		self.assertTrue(g_same.root_composer_unchanged and g_same.to_dict()['root_composer_unchanged'] and (not g_same.composer))
		for key, val in (('autoload', {'psr-4': {'B\\': 'src/'}}), ('conflict', {'x/z': '*'}), ('provide', {'p/q': '2.0'}), ('require', {**base['require'], 'php': '^8.4'}), ('require', {**base['require'], 'ext-intl': '>=1.0'}), ('scripts', {'post-install-cmd': ['echo changed']})):
			chg = json.dumps({**base, key: val}).encode('utf-8')
			g_chg = DeployGoalResolver.resolve({'files': {'composer.json': rem}, 'installed_packages': {}, 'topology': topo}, {'composer.json': chg}, ())
			self.assertTrue((not g_chg.root_composer_unchanged) and g_chg.composer, key)
	# 2026-12-28
	# "Strip unchanged root composer.json uploads via full JSON semantic equality":
	# https://github.com/dmitry-ai/harness/issues/1183
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		root = self._tmp_root('m2_orch')
		store = root / 'store'
		for d in (root / 'ꘖ/apps/magento', store / 'vendor/ngp/core/etc'):
			d.mkdir(parents=True, exist_ok=True)
		(root / 'ꘖ/apps/magento/config.json').write_text(json.dumps({'default_branch': 'main', 'owned_modules': {'ngp/core': {'scope': 'dedicated'}}, 'schema_version': 1}), encoding='utf-8')
		(root / 'ꘖ/environments.json').write_text(json.dumps({'environments': {'local': {'kind': 'local', 'root_dir': store.as_posix()}, 'production': {'confinement_prefix': '/srv/app', 'kind': 'remote', 'root_dir': '/srv/app/html', 'ssh_target': 'u@prod'}}, 'schema_version': 1}), encoding='utf-8')
		(store / 'vendor/ngp/core/composer.json').write_text(json.dumps({'name': 'ngp/core', 'type': 'magento2-module', 'version': '0.1.10'}), encoding='utf-8')
		(store / 'vendor/ngp/core/etc/module.xml').write_text('<config><module name="NGP_Core"/></config>', encoding='utf-8')
		orch = MagentoDeployOrchestrator(root, store_root=store, config=MagentoProjectConfig.load(root), git_blob_fn=lambda _r, _p: None)
		rem_cj = json.dumps({'require': {'ngp/core': '*'}, 'scripts': {'a': '1'}}, indent=2).encode('utf-8')
		ws_same = PayloadWorkspace.load(root, PayloadWorkspace.stage_files(root / 'st_same', {'app/etc/config.php': b'<?php return [];\n', 'composer.json': json.dumps({'require': {'ngp/core': '*'}, 'scripts': {'a': '1'}}).encode('utf-8'), 'vendor/ngp/core/Model/A.php': b'<?php\n'}))
		inst = {'ngp/core': {'composer_json': {'name': 'ngp/core', 'type': 'magento2-module', 'version': '0.1.10'}, 'modules': ['NGP_Core'], 'version': '0.1.10'}}
		pref = {'core_version': '2.4.7-p4', 'errors': [], 'files': {'composer.json': rem_cj}, 'installed_packages': inst, 'topology': ThemeTopologyResolver.resolve()}
		pl_same = orch._build_execution_plan(orch.registry.get('production'), ws_same, pref, {'dry_run': True, 'provenance': {}, 'run_id': 'm2a'})
		self.assertTrue(pl_same['goal']['root_composer_unchanged'] and 'composer install --no-dev --no-interaction' in pl_same['script'] and 'composer update --lock' not in pl_same['script'])
		ws_chg = PayloadWorkspace.load(root, PayloadWorkspace.stage_files(root / 'st_chg', {'composer.json': json.dumps({'require': {'ngp/core': '*'}, 'scripts': {'a': '2'}}).encode('utf-8')}))
		pl_chg = orch._build_execution_plan(orch.registry.get('production'), ws_chg, pref, {'dry_run': True, 'provenance': {}, 'run_id': 'm2b'})
		self.assertTrue((not pl_chg['goal']['root_composer_unchanged']) and 'composer update --lock --no-dev --no-interaction' in pl_chg['script'])
	# 2026-12-28
	# "Add reversible Composer snapshot rollback and post-failure HTTP 503 probe":
	# https://github.com/dmitry-ai/harness/issues/1185
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		topo = ThemeTopologyResolver.resolve()
		env = {'confinement_prefix': '/srv/app', 'critical_assets': [], 'extra': {}, 'lock_wait_seconds': 300, 'name': 'production', 'opcache_reset_cmd': 'cachetool opcache:reset', 'root_dir': '/srv/app/html'}
		g_comp = DeployGoalVector(composer=True, composer_packages=('ngp/core',), maintenance=True)
		sc = MagentoDeployPlanBuilder.build(env, g_comp, uploads={'app/code/A/B/X.php': b'<?php\n', 'composer.json': b'{"require":{"ngp/core":"*"}}'}, deletes=(), overlay_bytes={'pub/get.php': b'<?php\n'}, run_id='m3a', topology=topo)['script']
		self.assertTrue('/srv/app/html/var/.df_deploy_snap_m3a' in sc and 'extra' in sc and 'existed_pkgs.list' in sc and 'new_pkgs.list' in sc and '_DF_HAS_COMP_SNAP=1' in sc)
		self.assertTrue('if [ 1 -eq "$_DF_HAS_COMP_SNAP" ]; then _df_phase composer 1 0; else _df_phase composer 1 1; fi' in sc and '_df_phase post_composer_files 1 1' in sc)
		self.assertTrue('set +e;' in sc and '_df_restore_composer_snap' in sc and '"rolled_back":%s' in sc and '_DF_ROLLED_BACK=1' in sc and '_DF_IRREV=1; _DF_MUTATED=1; _DF_ROLLED_BACK=0' in sc and 'rm -rf' in sc)
		self.assertTrue(sc.index('_df_phase composer 1 0') < sc.index('_df_phase post_composer_files 1 1'))
		sf = MagentoDeployPlanBuilder.build(env, DeployGoalVector(di=True, maintenance=True), uploads={'app/code/A/B/X.php': b'<?php\n'}, deletes=(), overlay_bytes={}, run_id='m3f', topology=topo)['script']
		self.assertTrue('_df_phase files 1 0' in sf and '_DF_HAS_COMP_SNAP=1' not in sf)
	# 2026-12-28
	# "Add reversible Composer snapshot rollback and post-failure HTTP 503 probe":
	# https://github.com/dmitry-ai/harness/issues/1185
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		root = self._tmp_root('m3_orch')
		store = root / 'store'
		for d in (root / 'ꘖ/apps/magento', store):
			d.mkdir(parents=True, exist_ok=True)
		(root / 'ꘖ/apps/magento/config.json').write_text(json.dumps({'default_branch': 'main', 'owned_modules': {}, 'schema_version': 1}), encoding='utf-8')
		(root / 'ꘖ/environments.json').write_text(json.dumps({'environments': {'local': {'kind': 'local', 'root_dir': store.as_posix()}, 'production': {'confinement_prefix': '/srv/app', 'edge_cache': {'provider': 'none'}, 'kind': 'remote', 'requires_receipt_from': ['local'], 'root_dir': '/srv/app/html', 'ssh_target': 'u@prod', 'verify_headers': {'X-Probe': '1'}, 'verify_urls': ['https://prod/']}}, 'schema_version': 1}), encoding='utf-8')
		(store / 'composer.lock').write_text(json.dumps({'packages': [{'name': 'magento/product-community-edition', 'version': '2.4.7-p4'}]}), encoding='utf-8')
		pdir = PayloadWorkspace.stage_files(root / 'st', {'app/code/A/B/etc/db_schema.xml': b'<schema/>'})
		seq = [SimpleNamespace(returncode=0, stdout='DF_WORKER_PID=51\n', stderr=''), SimpleNamespace(returncode=0, stdout='{"done":true,"exit_code":1,"irreversible":false,"mutated":false,"ok":false,"phase":"composer","rolled_back":true}\n', stderr=''), SimpleNamespace(returncode=0, stdout='DF_WORKER_PID=52\n', stderr=''), SimpleNamespace(returncode=0, stdout='{"done":true,"exit_code":1,"irreversible":true,"mutated":true,"ok":false,"phase":"setup_upgrade","rolled_back":false}\n', stderr='')]
		idx, probe_status = ({'n': 0}, {'code': 200})
		tr = SshPosixTransport(ssh_exe=Path('ssh'), runner_fn=lambda *_a, **_kw: seq[min(idx.__setitem__('n', idx['n'] + 1) or (idx['n'] - 1), len(seq) - 1)])
		ver = StorefrontVerifier(probe_fn=lambda u, _t: {'bytes': 10, 'errors': [] if 200 == probe_status['code'] else ['HTTP_STATUS: 503'], 'ok': 200 == probe_status['code'], 'status': probe_status['code'], 'url': u})
		orch = MagentoDeployOrchestrator(root, store_root=store, config=MagentoProjectConfig.load(root), transport=tr, verifier=ver, purger=EdgeCachePurger(), git_blob_fn=lambda _r, _p: b'<schema/>', preflight_fn=lambda *_a: {'core_version': '2.4.7-p4', 'files': {}, 'installed_packages': {}, 'topology': ThemeTopologyResolver.resolve()}, poll_sleep_fn=lambda _s: None)
		orch.receipts.save('local', repo_heads={'s': '1' * 40}, payload_sha256=PayloadWorkspace.load(root, pdir).payload_sha256(), valid=True)
		r_rb = orch.deploy('production', payload_dir=pdir, repo_heads={'s': '1' * 40})
		self.assertTrue((not r_rb['valid']) and r_rb['exec']['rolled_back'] and (not r_rb['quarantined']) and r_rb['post_failure_probe']['valid'] and (not r_rb.get('emergency_recovery_required')))
		probe_status['code'] = 503
		r_503 = orch.deploy('production', payload_dir=pdir, repo_heads={'s': '1' * 40})
		self.assertTrue((not r_503['valid']) and (not r_503['exec']['rolled_back']) and r_503['quarantined'] and (not r_503['post_failure_probe']['valid']) and r_503.get('emergency_recovery_required'))
	# 2026-12-28
	# "Add bounded-flock idempotent magento-deploy recover command":
	# https://github.com/dmitry-ai/harness/issues/1186
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		root = self._tmp_root('m4_guards')
		(root / 'ꘖ').mkdir(parents=True, exist_ok=True)
		(root / 'ꘖ/environments.json').write_text(json.dumps({'environments': {'local': {'kind': 'local', 'root_dir': (root / 's').as_posix()}, 'production': {'confinement_prefix': '/srv/app', 'kind': 'remote', 'opcache_reset_cmd': 'cachetool opcache:reset', 'root_dir': '/srv/app/html', 'ssh_target': 'u@prod', 'verify_urls': ['https://prod/']}}, 'schema_version': 1}), encoding='utf-8')
		rec = MagentoEmergencyRecoverer(root, transport=SshPosixTransport(ssh_exe=Path('ssh'), runner_fn=lambda *_a, **_kw: SimpleNamespace(returncode=0, stdout='', stderr='')), verifier=StorefrontVerifier(probe_fn=lambda u, _t: {'bytes': 8, 'errors': [], 'ok': True, 'status': 200, 'url': u}))
		r_loc = rec.recover('local')
		self.assertTrue((not r_loc['valid']) and any(('RECOVER_REMOTE_ONLY' in e for e in r_loc['errors'])))
		leases = DualEnvironmentLease(root / 'ꘖ/data/deploy/leases')
		leases.acquire('production', owner='other-agent', env_kind='remote')
		r_act = rec.recover('production')
		self.assertTrue((not r_act['valid']) and any(('ACTIVE_LEASE_RECOVERY_REQUIRES_FORCE' in e for e in r_act['errors'])))
		leases.quarantine('production', owner='other-agent', reason='setup_upgrade failed')
		r_q1 = rec.recover('production', force=True, reason='')
		r_q2 = rec.recover('production', force=False, reason='verified dead')
		self.assertTrue((not r_q1['valid']) and any(('QUARANTINE_RECOVERY_REQUIRES_CONFIRMATION' in e for e in r_q1['errors'])))
		self.assertTrue((not r_q2['valid']) and any(('QUARANTINE_RECOVERY_REQUIRES_CONFIRMATION' in e for e in r_q2['errors'])))
	# 2026-12-28
	# "Add bounded-flock idempotent magento-deploy recover command":
	# https://github.com/dmitry-ai/harness/issues/1186
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		root = self._tmp_root('m4_exec')
		(root / 'ꘖ').mkdir(parents=True, exist_ok=True)
		(root / 'ꘖ/environments.json').write_text(json.dumps({'environments': {'production': {'confinement_prefix': '/srv/app', 'kind': 'remote', 'opcache_reset_cmd': 'cachetool opcache:reset', 'root_dir': '/srv/app/html', 'ssh_target': 'u@prod', 'verify_headers': {'X-Key': 'ok'}, 'verify_urls': ['https://prod/']}}, 'schema_version': 1}), encoding='utf-8')
		leases = DualEnvironmentLease(root / 'ꘖ/data/deploy/leases')
		leases.quarantine('production', owner='a', reason='hung')
		scripts, code = ([], {'status': 503})
		tr = SshPosixTransport(ssh_exe=Path('ssh'), runner_fn=lambda _a, **kw: (scripts.append(str(kw.get('input_text') or '')) or SimpleNamespace(returncode=0, stdout='RECOVER_OK\n', stderr='')))
		ver = StorefrontVerifier(probe_fn=lambda u, _t: {'bytes': 12, 'errors': [] if 200 == code['status'] else ['HTTP_STATUS: 503'], 'ok': 200 == code['status'], 'status': code['status'], 'url': u})
		rec = MagentoEmergencyRecoverer(root, transport=tr, verifier=ver)
		r_503 = rec.recover('production', force=True, reason='confirmed pid exited')
		self.assertTrue((not r_503['valid']) and (not r_503['quarantine_cleared']) and r_503['emergency_recovery_required'] and leases.status('production', env_kind='remote')['quarantined'])
		code['status'] = 200
		r_ok = rec.recover('production', force=True, reason='confirmed pid exited')
		self.assertTrue(r_ok['valid'] and r_ok['quarantine_cleared'] and (not r_ok['emergency_recovery_required']) and (not leases.status('production', env_kind='remote')['quarantined']))
		sc = scripts[-1]
		self.assertTrue('flock -w 15 9' in sc and 'RECOVER_FLOCK_BUSY' in sc and 'exit 75' in sc and 'maintenance:disable || rm -f var/.maintenance.flag' in sc and 'cachetool opcache:reset' in sc)
		self.assertTrue('AMBIGUOUS_MAINT_IP_STASH' in MagentoEmergencyRecoverer.build_recovery_script({'confinement_prefix': '/srv/app', 'opcache_reset_cmd': 'cachetool opcache:reset', 'root_dir': '/srv/app/html'}, force=False))
	# 2026-12-28
	# "Add bounded-flock idempotent magento-deploy recover command":
	# https://github.com/dmitry-ai/harness/issues/1186
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		dfh_ensure_builtin_plugins('core')
		spec = REGISTRY['magento-deploy']['specs']
		act_meta = next((meta for name, meta in spec if 'action' == name))
		opt_names = {name for name, _meta in spec if isinstance(name, str)}
		self.assertTrue('recover' in act_meta['choices'] and '--force' in opt_names and '--reason' in opt_names)
		seen: list[tuple[str, bool, str]] = []
		r_miss = MagentoCliAdapter.exec_deploy(SimpleNamespace(action='recover', env='', force=False, project=Path('.'), reason=''))
		self.assertTrue((not r_miss['valid']) and any(('MISSING_ENV' in e for e in r_miss['errors'])))
		r_ok = MagentoCliAdapter.exec_deploy(SimpleNamespace(action='recover', env='production', force=True, project=Path('.'), reason='worker dead'), recoverer_factory=lambda _p: SimpleNamespace(recover=lambda env, **kw: (seen.append((env, bool(kw.get('force')), str(kw.get('reason') or ''))) or {'env': env, 'exit_code': 0, 'valid': True})))
		self.assertTrue(r_ok['valid'] and [('production', True, 'worker dead')] == seen)
	# 2026-12-30
	# "Extract MagentoDbPrivilegePreflight remote PHP blob into preflight.php":
	# https://github.com/dmitry-ai/harness/issues/1368
	# @used-by :mod:`unittest`
	def t11(self) -> None:
		seen: list[str] = []
		out = json.dumps({'core_version': '2.4.7-p4', 'db_checked': True, 'db_grants': [], 'db_name': 'm2', 'db_temp_table_ok': True, 'files_b64': {}, 'installed_packages': {}})
		tr = SshPosixTransport(ssh_exe=Path('ssh'), runner_fn=lambda _a, **kw: (seen.append(str(kw.get('input_text') or '')), SimpleNamespace(returncode=0, stderr='', stdout=out))[1])
		ws = SimpleNamespace(delete_paths=(), upload_paths=('app/code/A/B/X.php',))
		env = {'confinement_prefix': '/srv/app', 'deploy_key': '', 'env_vars': {}, 'root_dir': '/srv/app/html', 'ssh_options': (), 'ssh_target': 'u@prod'}
		res = MagentoDbPrivilegePreflight(tr, Path('.')).capture(env, ws, skip_db=False)
		# 2027-01-01
		# "Refactor preflight.php into DbPrivilegePreflight class":
		# https://github.com/dmitry-ai/harness/issues/1658
		php_dir = (Path(__file__).resolve().parents[2] / 'scripts/Df/Apps/Magento/Php').resolve()
		self.assertTrue((php_dir / 'DbPrivilegePreflight.php').is_file() and (not (php_dir / 'preflight.php').exists()) and '2.4.7-p4' == res['core_version'] and 1 == len(seen))
		sc = seen[0]
		self.assertNotIn(' -r ', sc)
		self.assertIn('( _df_php=$(mktemp); trap \'rm -f "$_df_php"\' EXIT;', sc)
		m = re.search(r"printf '%s' '([A-Za-z0-9+/=]+)' \| base64 -d > \"\$_df_php\"; php -f \"\$_df_php\" -- ", sc)
		self.assertIsNotNone(m)
		dec = base64.b64decode(m.group(1)).decode('utf-8')
		self.assertTrue(dec.startswith('<?php') and 'final class DbPrivilegePreflight' in dec and 'SHOW GRANTS FOR CURRENT_USER()' in dec and MagentoDbPrivilegePreflight.DB_VALIDATOR_REL in dec)
	# 2026-12-30
	# "Extract MagentoDeployPlanBuilder remote PHP blobs into native PHP files":
	# https://github.com/dmitry-ai/harness/issues/1369
	# @used-by :mod:`unittest`
	def t12(self) -> None:
		topo = ThemeTopologyResolver.resolve()
		env = {'confinement_prefix': '/srv/app', 'critical_assets': [], 'extra': {}, 'lock_wait_seconds': 300, 'name': 'production', 'opcache_reset_cmd': 'cachetool opcache:reset', 'root_dir': '/srv/app/html'}
		g = DeployGoalVector(composer=True, composer_packages=('ngp/core',), maintenance=True, upgrade=True)
		sc = MagentoDeployPlanBuilder.build(env, g, uploads={'composer.json': b'{"require":{"ngp/core":"*"}}'}, deletes=(), overlay_bytes={}, run_id='b2', topology=topo)['script']
		php_dir = (Path(__file__).resolve().parents[2] / 'scripts/Df/Apps/Magento/Php').resolve()
		# 2027-01-01
		# "Refactor composer_extra_map.php and db_fingerprint.php into OOP probe classes":
		# https://github.com/dmitry-ai/harness/issues/1657
		self.assertTrue((php_dir / 'DbFingerprintProbe.php').is_file() and (php_dir / 'ComposerExtraMapProbe.php').is_file() and (not (php_dir / 'db_fingerprint.php').exists()) and (not (php_dir / 'composer_extra_map.php').exists()))
		# RATCHET-OK: Narrow T118::t12 check from substring ' -r ' (falsely matching bash read -r) to php flag regex for #1348
		self.assertTrue('-r' not in re.findall(r'php\s+(-\w)', sc) and '$((' not in sc and 'trap _df_on_exit EXIT' in sc)
		self.assertTrue('_df_db_pre=$( _df_php=$(mktemp); trap \'rm -f "$_df_php"\' EXIT;' in sc and '_df_db_post=$( _df_php=$(mktemp); trap \'rm -f "$_df_php"\' EXIT;' in sc and '_df_extra_map=$( _df_php=$(mktemp); trap \'rm -f "$_df_php"\' EXIT;' in sc)
		b64s = re.findall(r"printf '%s' '([A-Za-z0-9+/=]+)' \| base64 -d > \"\$_df_php\"; php -f \"\$_df_php\" --", sc)
		decs = [base64.b64decode(b).decode('utf-8') for b in b64s]
		self.assertEqual(3, len(decs))
		self.assertTrue(all((d.startswith('<?php') for d in decs)))
		self.assertTrue(any(('final class DbFingerprintProbe' in d and 'setup_module' in d and 'patch_list' in d for d in decs)) and any(('final class ComposerExtraMapProbe' in d and 'composer.lock' in d and 'extra' in d for d in decs)))
	# 2026-12-28
	# "Extract Magento DB privilege preflight and gate setup:upgrade before maintenance":
	# https://github.com/dmitry-ai/harness/issues/1182
	# @used-by :meth:`T118.t3()`
	# @used-by :meth:`T118.t5()`
	# @used-by :meth:`T118.t7()`
	# @used-by :meth:`T118.t8()`
	# @used-by :meth:`T118.t9()`
	@classmethod
	def _tmp_root(cls, name: str) -> Path:
		if None is cls._td:
			cls._td = tempfile.TemporaryDirectory()
			atexit.register(cls._td.cleanup)
		root = Path(cls._td.name).resolve() / name
		root.mkdir(parents=True, exist_ok=True)
		return root