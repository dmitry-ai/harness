# 2026-12-29 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest.mock import MagicMock, patch
from Df.Apps.Magento.Common.ThemeTopologyResolver import ThemeTopologyResolver
from Df.Apps.Magento.Deploy.DeployGoalVector import DeployGoalVector
from Df.Apps.Magento.Deploy.MagentoDbPrivilegePreflight import MagentoDbPrivilegePreflight
from Df.Apps.Magento.Deploy.MagentoDeployPlanBuilder import MagentoDeployPlanBuilder
from Df.Harness.Deploy.PayloadWorkspace import PayloadWorkspace
from Df.Harness.Deploy.SshPosixTransport import SshPosixTransport
import tempfile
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
	# 2026-12-29
	# "Enforce try..finally RAII cleanup in SshPosixTransport and atomic writes in PayloadWorkspace":
	# https://github.com/dmitry-ai/harness/issues/1231
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		fake_proc = MagicMock(stdin=MagicMock(), stdout=MagicMock(), stderr=MagicMock())
		fake_proc.wait.return_value = 0
		with patch('subprocess.Popen', return_value=fake_proc), patch.object(SshPosixTransport, '_SshPosixTransport__start_stream_io', side_effect=RuntimeError('thread boom')):
			with self.assertRaises(RuntimeError):
				SshPosixTransport._SshPosixTransport__default_stream_runner(['ssh'], input_bytes=b'x', on_chunk=lambda _b: None)
		self.assertTrue(fake_proc.kill.called and fake_proc.wait.called and fake_proc.stdin.close.called and fake_proc.stdout.close.called and fake_proc.stderr.close.called)
		with tempfile.TemporaryDirectory() as td:
			out = Path(td) / 'partial.bin'
			# @used-by :meth:`T129.t3()`
			def _boom(_a, *, on_chunk, **_kw):
				on_chunk(b'partial')
				raise RuntimeError('mid-stream crash')
			with self.assertRaises(RuntimeError):
				SshPosixTransport(ssh_exe=Path('ssh'), stream_runner_fn=_boom).stream_script_to_file('u@h', 'echo hi', out)
			self.assertFalse(out.exists())
	# 2026-12-29
	# "Enforce try..finally RAII cleanup in SshPosixTransport and atomic writes in PayloadWorkspace":
	# https://github.com/dmitry-ai/harness/issues/1231
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root, seen = (Path(td).resolve(), [])
			orig = __import__('Df.Harness.Deploy.PayloadWorkspace', fromlist=['replace_bytes']).replace_bytes
			with patch('Df.Harness.Deploy.PayloadWorkspace.replace_bytes', side_effect=lambda p, b: (seen.append(Path(p).name) or orig(p, b))):
				pdir = PayloadWorkspace.stage_files(root / 'st', {'app/a.php': b'<?php\n'})
				ws = PayloadWorkspace.load(root, pdir)
				ws.save_rollback_blob('r1', 'app/a.php', b'<?php old\n', existed=True)
				ws.build_rollback_payload('r1', root / 'rb')
			self.assertEqual(2, seen.count('a.php'))
if '__main__' == __name__:
	unittest.main()
