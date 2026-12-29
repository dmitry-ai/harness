# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
from Df.Apps.Magento.Common.MagentoProjectConfig import MagentoProjectConfig
from Df.Apps.Magento.Common.ThemeTopologyResolver import ThemeTopologyResolver
from Df.Apps.Magento.Deploy.DeployGoalResolver import DeployGoalResolver
from Df.Apps.Magento.Deploy.DeployGoalVector import DeployGoalVector
from Df.Apps.Magento.Deploy.MagentoDeployOrchestrator import MagentoDeployOrchestrator
from Df.Apps.Magento.Deploy.MagentoDeployPlanBuilder import MagentoDeployPlanBuilder
from Df.Harness.Deploy.DeployRunOptions import DeployRunOptions
from Df.Harness.Deploy.PayloadWorkspace import PayloadWorkspace
from Df.Harness.lib import cli_registry_defs
import argparse
import atexit
import json
import tempfile
import unittest
# 2026-12-27
# "Harden Magento remote Composer plan diffing and removal guard":
# https://github.com/dmitry-ai/harness/issues/1115
class T95(unittest.TestCase):
	_td: tempfile.TemporaryDirectory[str] | None = None
	# 2026-12-27
	# "Harden Magento remote Composer plan diffing and removal guard":
	# https://github.com/dmitry-ai/harness/issues/1115
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		p = argparse.ArgumentParser(prog='harness')
		cli_registry_defs.dfh_add_registered_parsers(p.add_subparsers(dest='cmd'), target_cmd='magento-deploy')
		# RATCHET-OK: Issue #1115 arch-auditor F2 restricts --composer-package to bare vendor/package names matching composer update
		ns = p.parse_args(['magento-deploy', 'run', 'proj', '--env', 'production', '--composer-package', 'Ngp/Core', '--composer-package', 'mage2pro/core', '--allow-package-removal'])
		opts = DeployRunOptions.from_cli_args(ns)
		ctx = opts.to_context('op', 'r1', 'sha', {})
		self.assertEqual((True, ('mage2pro/core', 'ngp/core')), (opts.allow_package_removal, opts.composer_packages))
		self.assertEqual((True, ('mage2pro/core', 'ngp/core')), (ctx['allow_package_removal'], ctx['composer_packages']))
		for bad in ('--evil', 'ngp/core;rm', 'no-slash', 'ngp/../core', 'ngp/core bad', 'mage2pro/core:11.6.3'):
			with self.assertRaises(ValueError):
				DeployRunOptions(composer_packages=(bad,))
	# 2026-12-27
	# "Harden Magento remote Composer plan diffing and removal guard":
	# https://github.com/dmitry-ai/harness/issues/1115
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		topo = ThemeTopologyResolver.resolve()
		rem = json.dumps({'minimum-stability': 'stable', 'repositories': [{'type': 'composer', 'url': 'https://a.example'}], 'require': {'ngp/core': '*'}}).encode('utf-8')
		loc = json.dumps({'minimum-stability': 'beta', 'prefer-stable': True, 'repositories': [{'type': 'git', 'url': 'git@github.com:ngp/core.git'}], 'require': {'ngp/core': '*'}, 'require-dev': {'phpunit/phpunit': '^10.0'}}).encode('utf-8')
		g = DeployGoalResolver.resolve({'allow_package_removal': True, 'composer_packages': ('ngp/core',), 'files': {'composer.json': rem}, 'installed_packages': {}, 'topology': topo}, {'composer.json': loc}, ())
		self.assertTrue(g.composer and g.allow_package_removal and g.to_dict()['allow_package_removal'])
		self.assertEqual(('ngp/core', 'phpunit/phpunit'), g.composer_packages)
		self.assertTrue('root_composer_structural_changed' in g.reasons and 'explicit_composer_packages' in g.reasons)
		g_exp = DeployGoalResolver.resolve({'composer_packages': ('ngp/core',), 'files': {}, 'installed_packages': {}, 'topology': topo}, {}, ())
		self.assertTrue(g_exp.composer and ('ngp/core',) == g_exp.composer_packages and 'explicit_composer_packages' in g_exp.reasons)
		with self.assertRaises(ValueError):
			DeployGoalResolver.resolve({'files': {}, 'installed_packages': {}, 'topology': topo}, {'composer.json': b'{"repositories":[]}'}, ())
	# 2026-12-27
	# "Harden Magento remote Composer plan diffing and removal guard":
	# https://github.com/dmitry-ai/harness/issues/1115
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		topo = ThemeTopologyResolver.resolve()
		base = {'confinement_prefix': '/home/u/html', 'critical_assets': [], 'lock_wait_seconds': 300, 'root_dir': '/home/u/html'}
		goal = DeployGoalVector(composer=True, composer_packages=('ngp/core',), maintenance=True)
		s_prod = MagentoDeployPlanBuilder.build({**base, 'extra': {}, 'name': 'production'}, goal, uploads={}, deletes=(), overlay_bytes={}, run_id='p1', topology=topo)['script']
		s_stg = MagentoDeployPlanBuilder.build({**base, 'extra': {}, 'name': 'staging'}, goal, uploads={}, deletes=(), overlay_bytes={}, run_id='p2', topology=topo)['script']
		s_stg_on = MagentoDeployPlanBuilder.build({**base, 'extra': {'composer_no_dev': True}, 'name': 'staging'}, goal, uploads={}, deletes=(), overlay_bytes={}, run_id='p3', topology=topo)['script']
		s_prod_off = MagentoDeployPlanBuilder.build({**base, 'extra': {'composer_no_dev': False}, 'name': 'production'}, goal, uploads={}, deletes=(), overlay_bytes={}, run_id='p4', topology=topo)['script']
		self.assertIn("composer update 'ngp/core' --no-dev --no-interaction", s_prod)
		self.assertTrue("composer update 'ngp/core' --no-interaction" in s_stg and '--no-dev' not in s_stg)
		self.assertIn("composer update 'ngp/core' --no-dev --no-interaction", s_stg_on)
		self.assertTrue("composer update 'ngp/core' --no-interaction" in s_prod_off and '--no-dev' not in s_prod_off)
	# 2026-12-27
	# "Harden Magento remote Composer plan diffing and removal guard":
	# https://github.com/dmitry-ai/harness/issues/1115
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		topo = ThemeTopologyResolver.resolve()
		env = {'confinement_prefix': '/home/u/html', 'critical_assets': [], 'extra': {}, 'lock_wait_seconds': 300, 'name': 'production', 'root_dir': '/home/u/html'}
		cj = b'{"require":{"ngp/core":"*"}}'
		s_guard = MagentoDeployPlanBuilder.build(env, DeployGoalVector(composer=True, composer_packages=('ngp/core',), maintenance=True), uploads={'composer.json': cj}, deletes=(), overlay_bytes={}, run_id='g1', topology=topo)['script']
		self.assertTrue(s_guard.index('_df_phase composer_preflight 0 0') < s_guard.index('_df_phase composer 1 1'))
		self.assertTrue("COMPOSER='.df_preflight_g1_composer.json'" in s_guard and '--dry-run' in s_guard and 'COMPOSER_UNEXPECTED_REMOVAL_BLOCKED' in s_guard and 'exit 42' in s_guard)
		self.assertTrue('rm -f' in s_guard and '.df_preflight_g1_composer.json' in s_guard and '.df_preflight_g1_composer.lock' in s_guard)
		self.assertTrue('<<< "$_df_pf_out"' in s_guard and '| grep -Eq' not in s_guard)
		self.assertTrue("_df_on_exit() { rc=$?; rm -f '.df_preflight_g1_composer.json' '.df_preflight_g1_composer.lock';" in s_guard and "trap 'exit 130' INT" in s_guard and "trap 'exit 143' TERM" in s_guard)
		self.assertTrue(s_guard.index('composer.json') < s_guard.index('composer update'))
		s_allow = MagentoDeployPlanBuilder.build(env, DeployGoalVector(allow_package_removal=True, composer=True, composer_packages=('ngp/core',), maintenance=True), uploads={'composer.json': cj}, deletes=(), overlay_bytes={}, run_id='g2', topology=topo)['script']
		self.assertTrue('_df_phase composer_preflight 0 0' not in s_allow and 'COMPOSER_UNEXPECTED_REMOVAL_BLOCKED' not in s_allow)
	# 2026-12-27
	# "Harden Magento remote Composer plan diffing and removal guard":
	# https://github.com/dmitry-ai/harness/issues/1115
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		with patch('agent_tools.path_registry.project_paths', side_effect=FileNotFoundError):
			root = self._tmp_root('t5')
			store = root / 'store'
			(root / '\ua616/apps/magento').mkdir(parents=True, exist_ok=True)
			store.mkdir(parents=True, exist_ok=True)
			(root / '\ua616/apps/magento/config.json').write_text(json.dumps({'default_branch': 'main', 'owned_modules': {'ngp/core': {'scope': 'dedicated'}}, 'schema_version': 1}), encoding='utf-8')
			(root / '\ua616/environments.json').write_text(json.dumps({'environments': {'local': {'kind': 'local', 'root_dir': store.as_posix()}, 'staging': {'composer_no_dev': False, 'confinement_prefix': '/home/u/html', 'kind': 'remote', 'root_dir': '/home/u/html', 'ssh_target': 'u@h'}}, 'schema_version': 1}), encoding='utf-8')
			orch = MagentoDeployOrchestrator(root, store_root=store, config=MagentoProjectConfig.load(root), git_blob_fn=lambda _r, _p: None)
			ws = PayloadWorkspace.load(root, PayloadWorkspace.stage_files(root / 'st', {}))
			pref = {'core_version': '2.4.7-p4', 'errors': [], 'files': {}, 'installed_packages': {}, 'topology': ThemeTopologyResolver.resolve()}
			pl = orch._build_execution_plan(orch.registry.get('staging'), ws, pref, {'allow_package_removal': False, 'composer_packages': ('ngp/core',), 'dry_run': True, 'provenance': {}, 'run_id': 'e1'})
			self.assertTrue(pl['goal']['composer'] and ('ngp/core',) == pl['goal']['composer_packages'] and '--dry-run' in pl['script'] and '--no-dev' not in pl['script'])
	# 2026-12-27
	# "Harden Magento remote Composer plan diffing and removal guard":
	# https://github.com/dmitry-ai/harness/issues/1115
	# @used-by :meth:`T95.t5()`
	@classmethod
	def _tmp_root(cls, name: str) -> Path:
		if None is cls._td:
			cls._td = tempfile.TemporaryDirectory()
			atexit.register(cls._td.cleanup)
		root = Path(cls._td.name).resolve() / name
		root.mkdir(parents=True, exist_ok=True)
		return root