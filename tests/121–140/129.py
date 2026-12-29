# 2026-12-29 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from Df.Apps.Magento.Common.ThemeTopologyResolver import ThemeTopologyResolver
from Df.Apps.Magento.Deploy.DeployGoalVector import DeployGoalVector
from Df.Apps.Magento.Deploy.MagentoDbPrivilegePreflight import MagentoDbPrivilegePreflight
from Df.Apps.Magento.Deploy.MagentoDeployPlanBuilder import MagentoDeployPlanBuilder
import unittest
# 2026-12-29
# "Make MagentoDeployPlanBuilder rollback-safe for generated/ and pre-DB-mutation setup:upgrade failures":
# https://github.com/dmitry-ai/harness/issues/1230
class T129(unittest.TestCase):
	# 2026-12-29
	# "Make MagentoDeployPlanBuilder rollback-safe for generated/ and pre-DB-mutation setup:upgrade failures":
	# https://github.com/dmitry-ai/harness/issues/1230
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		topo = ThemeTopologyResolver.resolve()
		env = {'confinement_prefix': '/srv/app', 'critical_assets': [], 'extra': {}, 'lock_wait_seconds': 300, 'name': 'production', 'opcache_reset_cmd': 'cachetool opcache:reset', 'root_dir': '/srv/app/html'}
		g_all = DeployGoalVector(composer=True, composer_packages=('ngp/core',), di=True, maintenance=True, static=True, upgrade=True)
		sc = MagentoDeployPlanBuilder.build(env, g_all, uploads={'vendor/ngp/core/composer.json': b'{}'}, deletes=(), overlay_bytes={}, run_id='a1a', topology=topo)['script']
		self.assertIn('_df_phase setup_upgrade 1 0', sc)
		self.assertNotIn('_df_phase setup_upgrade 1 1', sc)
		self.assertIn('_df_db_pre=', sc)
		self.assertIn('_df_db_post=', sc)
		self.assertIn('_df_phase di_compile 1 0', sc)
		self.assertIn('gen_bak/code', sc)
		self.assertIn('_DF_HAS_GEN_SNAP=1', sc)
		self.assertIn('_df_restore_gen_snap', sc)
		self.assertIn('_df_phase pre_open_gate 1 0', sc)
		self.assertNotIn('_df_phase pre_open_gate 1 1', sc)
	# 2026-12-29
	# "Make MagentoDeployPlanBuilder rollback-safe for generated/ and pre-DB-mutation setup:upgrade failures":
	# https://github.com/dmitry-ai/harness/issues/1230
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		topo = ThemeTopologyResolver.resolve()
		env = {'confinement_prefix': '/srv/app', 'critical_assets': [], 'extra': {}, 'lock_wait_seconds': 300, 'name': 'production', 'opcache_reset_cmd': 'cachetool opcache:reset', 'root_dir': '/srv/app/html'}
		sc = MagentoDeployPlanBuilder.build(env, DeployGoalVector(di=True, maintenance=True), uploads={'app/code/A/B/X.php': b'<?php\n'}, deletes=(), overlay_bytes={}, run_id='a1b', topology=topo)['script']
		self.assertIn('_df_restore_gen_snap', sc)
		self.assertIn('elif [ 1 -eq "$_DF_HAS_GEN_SNAP" ] && [ 0 -eq "$_DF_IRREV" ];', sc)
		upg = DeployGoalVector(upgrade=True)
		nex = "GRANT SELECT, INSERT, UPDATE, DELETE, CREATE, DROP, INDEX, ALTER, CREATE TEMPORARY TABLES, LOCK TABLES, EXECUTE, CREATE VIEW, SHOW VIEW, TRIGGER ON `ngp_db`.* TO 'u'@'localhost'"
		errs = MagentoDbPrivilegePreflight.missing_upgrade_privileges({'db_checked': True, 'db_grants': (nex,), 'db_name': 'ngp_db', 'db_temp_table_ok': True}, upg)
		self.assertTrue(1 == len(errs) and 'shared-hosting DbValidator routine-only gate' in errs[0])
		core_miss = MagentoDbPrivilegePreflight.missing_upgrade_privileges({'db_checked': True, 'db_grants': ("GRANT SELECT ON `ngp_db`.* TO 'u'@'localhost'",), 'db_name': 'ngp_db', 'db_temp_table_ok': True}, upg)
		self.assertTrue(1 == len(core_miss) and 'shared-hosting DbValidator routine-only gate' not in core_miss[0])
if '__main__' == __name__:
	unittest.main()
