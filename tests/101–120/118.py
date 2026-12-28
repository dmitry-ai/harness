# 2026-12-28 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
from Df.Apps.Magento.Common.MagentoProjectConfig import MagentoProjectConfig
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