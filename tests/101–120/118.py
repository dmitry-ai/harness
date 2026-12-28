# 2026-12-28 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
from Df.Apps.Magento.Common.MagentoProjectConfig import MagentoProjectConfig
from Df.Apps.Magento.Common.ThemeTopologyResolver import ThemeTopologyResolver
from Df.Apps.Magento.Deploy.DeployGoalResolver import DeployGoalResolver
from Df.Apps.Magento.Deploy.DeployGoalVector import DeployGoalVector
from Df.Apps.Magento.Deploy.MagentoDbPrivilegePreflight import MagentoDbPrivilegePreflight
from Df.Apps.Magento.Deploy.MagentoDeployOrchestrator import MagentoDeployOrchestrator
from Df.Harness.Deploy.DeployRunOptions import DeployRunOptions
from Df.Harness.Deploy.EdgeCachePurger import EdgeCachePurger
from Df.Harness.Deploy.PayloadWorkspace import PayloadWorkspace
from Df.Harness.Deploy.SshPosixTransport import SshPosixTransport
from Df.Harness.Deploy.StorefrontVerifier import StorefrontVerifier
import atexit
import json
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
	# @used-by :meth:`T118.t3()`
	# @used-by :meth:`T118.t5()`
	@classmethod
	def _tmp_root(cls, name: str) -> Path:
		if None is cls._td:
			cls._td = tempfile.TemporaryDirectory()
			atexit.register(cls._td.cleanup)
		root = Path(cls._td.name).resolve() / name
		root.mkdir(parents=True, exist_ok=True)
		return root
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
		for d in (root / '\ua616/apps/magento', store):
			d.mkdir(parents=True, exist_ok=True)
		(root / '\ua616/apps/magento/config.json').write_text(json.dumps({'default_branch': 'main', 'owned_modules': {}, 'schema_version': 1}), encoding='utf-8')
		(root / '\ua616/environments.json').write_text(json.dumps({'environments': {'local': {'kind': 'local', 'root_dir': store.as_posix(), 'url': 'https://loc/'}, 'production': {'confinement_prefix': '/srv/app', 'edge_cache': {'provider': 'none'}, 'kind': 'remote', 'requires_receipt_from': ['local'], 'root_dir': '/srv/app/html', 'ssh_target': 'u@prod', 'verify_urls': ['https://prod/']}}, 'schema_version': 1}), encoding='utf-8')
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
		for d in (root / '\ua616/apps/magento', store / 'vendor/ngp/core/etc'):
			d.mkdir(parents=True, exist_ok=True)
		(root / '\ua616/apps/magento/config.json').write_text(json.dumps({'default_branch': 'main', 'owned_modules': {'ngp/core': {'scope': 'dedicated'}}, 'schema_version': 1}), encoding='utf-8')
		(root / '\ua616/environments.json').write_text(json.dumps({'environments': {'local': {'kind': 'local', 'root_dir': store.as_posix()}, 'production': {'confinement_prefix': '/srv/app', 'kind': 'remote', 'root_dir': '/srv/app/html', 'ssh_target': 'u@prod'}}, 'schema_version': 1}), encoding='utf-8')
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