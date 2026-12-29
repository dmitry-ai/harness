# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from Df.Apps.Magento.Common.MagentoProjectConfig import MagentoProjectConfig
from Df.Apps.Magento.Common.ThemeTopologyResolver import ThemeTopologyResolver
from Df.Apps.Magento.Deploy.DeployGoalVector import DeployGoalVector
from Df.Apps.Magento.Deploy.MagentoDeployOrchestrator import MagentoDeployOrchestrator
from Df.Apps.Magento.Deploy.MagentoDeployPlanBuilder import MagentoDeployPlanBuilder
from Df.Harness.Deploy.AbstractDeployOrchestrator import AbstractDeployOrchestrator
# 2026-12-27
# "Encapsulate deploy options in Value Objects with per-path env config gating":
# https://github.com/dmitry-ai/harness/issues/1092
from Df.Harness.Deploy.DeployRunOptions import DeployRunOptions
from Df.Harness.Deploy.EdgeCachePurger import EdgeCachePurger
from Df.Harness.Deploy.EnvironmentRegistry import EnvironmentRegistry
from Df.Harness.Deploy.PayloadWorkspace import PayloadWorkspace
from Df.Harness.Deploy.SshPosixTransport import SshPosixTransport
from Df.Harness.Deploy.StorefrontVerifier import StorefrontVerifier
import json
import os
import tempfile
import unittest
# 2026-12-26 "Harden detached maintenance deployment and non-blocking cache warming": https://github.com/dmitry-ai/harness/issues/972
class T30(unittest.TestCase):
	# 2026-12-26 "Harden detached maintenance deployment and non-blocking cache warming": https://github.com/dmitry-ai/harness/issues/972
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		self.assertFalse(EdgeCachePurger.validate_config({'api_key_env': 'DF_MISS_K', 'api_secret_env': 'DF_MISS_S', 'provider': 'sucuri_waf'})['ok'])
		opt = EdgeCachePurger.validate_config({'api_key_env': 'DF_MISS_K', 'api_secret_env': 'DF_MISS_S', 'provider': 'sucuri_waf', 'required': False})
		self.assertTrue(opt['ok'] and bool(opt['warnings']))
		self.assertFalse(EdgeCachePurger.validate_config({'provider': 'bogus'})['ok'])
		env_bk = {k: os.environ.get(k) for k in ('W1_SK', 'W1_SS', 'W1_CF')}
		os.environ.update({'W1_CF': 'tok', 'W1_SK': 'k', 'W1_SS': 's'})
		try:
			p_bad_suc = EdgeCachePurger(http_fn=lambda *_a, **_kw: (200, '{"status":0,"messages":["Invalid key"]}'))
			self.assertFalse(p_bad_suc.purge({'api_key_env': 'W1_SK', 'api_secret_env': 'W1_SS', 'provider': 'sucuri_waf'})['ok'])
			p_ok_suc = EdgeCachePurger(http_fn=lambda *_a, **_kw: (200, '{"status":1,"messages":["Cache cleared"]}'))
			self.assertTrue(p_ok_suc.purge({'api_key_env': 'W1_SK', 'api_secret_env': 'W1_SS', 'provider': 'sucuri_waf'})['ok'])
			p_bad_cf = EdgeCachePurger(http_fn=lambda *_a, **_kw: (200, '{"success":false,"errors":[{"message":"denied"}]}'))
			self.assertFalse(p_bad_cf.purge({'api_token_env': 'W1_CF', 'provider': 'cloudflare', 'zone_id': 'z1'})['ok'])
			opt_res = p_bad_cf.purge({'api_token_env': 'W1_CF', 'provider': 'cloudflare', 'required': False, 'zone_id': 'z1'})
			self.assertTrue(opt_res['ok'] and bool(opt_res.get('warnings')))
		finally:
			for k, val in env_bk.items():
				os.environ.pop(k, None) if None is val else os.environ.__setitem__(k, val)
	# 2026-12-26 "Harden detached maintenance deployment and non-blocking cache warming": https://github.com/dmitry-ai/harness/issues/972
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			pdir = self._seed_simple(root, prod_extra={'edge_cache': {'api_key_env': 'W1_NO_SUCH_KEY', 'api_secret_env': 'W1_NO_SUCH_SEC', 'provider': 'sucuri_waf'}})
			events, rbs, heads = ([], [], {'store': 'a' * 40})
			orch = self._make_stub_orch(root, exec_res={'exit_code': 0, 'ok': True, 'timed_out': False}, events=events, rollbacks=rbs)
			orch.receipts.save('local', repo_heads=heads, payload_sha256=PayloadWorkspace.load(root, pdir).payload_sha256(), valid=True)
			# 2026-12-27
			# "Encapsulate deploy options in Value Objects with per-path env config gating":
			# https://github.com/dmitry-ai/harness/issues/1092
			pre_fail = orch.deploy('production', payload_dir=pdir, repo_heads=heads, options=DeployRunOptions(dry_run=True))
			self.assertTrue((not pre_fail['valid']) and 0 == len(events) and any(('SUCURI_CREDENTIALS_MISSING' in e for e in pre_fail['errors'])))
	# 2026-12-26 "Harden detached maintenance deployment and non-blocking cache warming": https://github.com/dmitry-ai/harness/issues/972
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			pdir = self._seed_simple(root)
			heads = {'store': 'b' * 40}
			p_sha = PayloadWorkspace.load(root, pdir).payload_sha256()
			rbs1, ev1 = ([], [])
			orch1 = self._make_stub_orch(root, exec_res={'error': 'compile failed', 'exit_code': 1, 'irreversible': False, 'ok': False, 'phase': 'files', 'timed_out': False}, events=ev1, rollbacks=rbs1)
			orch1.receipts.save('local', repo_heads=heads, payload_sha256=p_sha, valid=True)
			res1 = orch1.deploy('production', payload_dir=pdir, repo_heads=heads)
			self.assertTrue((not res1['valid']) and (not res1['quarantined']) and 1 == len(rbs1) and res1['rollback']['ok'])
	# 2026-12-26 "Harden detached maintenance deployment and non-blocking cache warming": https://github.com/dmitry-ai/harness/issues/972
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		topo = ThemeTopologyResolver.resolve()
		env = {'confinement_prefix': '/srv/app', 'critical_assets': [], 'extra': {}, 'lock_wait_seconds': 300, 'name': 'production', 'opcache_reset_cmd': 'cachetool opcache:reset', 'root_dir': '/srv/app/html'}
		goal = DeployGoalVector(affected_themes=({'area': 'frontend', 'code': 'Smartwave/porto', 'engine': 'luma', 'locales': ('en_GB',)},), cache=('all',), di=True, maintenance=True, opcache_reset=True, static=True, upgrade=True)
		pm = MagentoDeployPlanBuilder.build(env, goal, uploads={'vendor/ngp/core/A.php': b'<?php\n'}, deletes=(), overlay_bytes={}, run_id='r42', topology=topo)
		s = pm['script']
		self.assertTrue(pm.get('detached') and '/srv/app/html/var/log/df-deploy-r42.json' == pm.get('status_file'))
		self.assertTrue('nohup' in s and "trap '' HUP" in s and 'var/.maintenance.flag' in s)
		# 2026-12-29
		# "Make MagentoDeployPlanBuilder rollback-safe for generated/ and pre-DB-mutation setup:upgrade failures":
		# https://github.com/dmitry-ai/harness/issues/1230
		self.assertTrue('gen_bak/code' in s and 'gen_bak/metadata' in s and 'rm -rf var/view_preprocessed/pub/static/*' in s)
		self.assertTrue('php -d memory_limit=-1 bin/magento setup:di:compile' in s and 'php -d memory_limit=-1 bin/magento setup:static-content:deploy' in s)
		self.assertTrue(s.index('_df_phase cache_and_opcache') < s.index('cache:flush') < s.rindex('cachetool opcache:reset') < s.index('_df_phase maintenance_disable') < s.rindex('maintenance:disable'))
		self.assertNotIn('opcache_reset()', s)
		ph = MagentoDeployPlanBuilder.build(env, DeployGoalVector(cache=('block_html',), opcache_reset=True), uploads={'vendor/ngp/core/A.php': b'<?php\n'}, deletes=(), overlay_bytes={}, run_id='r43', topology=topo)
		self.assertTrue('cachetool opcache:reset' in ph['script'] and 'opcache_reset()' not in ph['script'])
	# 2026-12-26 "Harden detached maintenance deployment and non-blocking cache warming": https://github.com/dmitry-ai/harness/issues/972
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			store, cfg, pdir, blobs = self._seed_magento(root)
			responses = [SimpleNamespace(returncode=0, stdout='DF_WORKER_PID=4321\n', stderr=''), SimpleNamespace(returncode=255, stdout='', stderr='ssh reset'), SimpleNamespace(returncode=0, stdout='{"done":false,"irreversible":false,"phase":"di_compile"}\n', stderr=''), SimpleNamespace(returncode=0, stdout='{"done":true,"exit_code":0,"irreversible":true,"ok":true,"phase":"done"}\n', stderr='')]
			idx = {'n': 0}
			# @used-by :meth:`T30.t5()`
			def _run(_argv: list[str], **_kw: Any) -> Any:
				cur = responses[min(idx['n'], len(responses) - 1)]
				idx['n'] += 1
				return cur
			tr = SshPosixTransport(ssh_exe=Path('ssh'), runner_fn=_run)
			ver = StorefrontVerifier(probe_fn=lambda u, _t: {'bytes': 20, 'errors': [], 'ok': True, 'status': 200, 'url': u})
			orch = MagentoDeployOrchestrator(root, store_root=store, config=cfg, transport=tr, verifier=ver, purger=EdgeCachePurger(), git_blob_fn=lambda r, p: blobs.get((r, p)), preflight_fn=lambda _e, _w, _c: {'core_version': '2.4.7-p4', 'files': {}, 'installed_packages': {}, 'topology': ThemeTopologyResolver.resolve()}, poll_sleep_fn=lambda _s: None)
			orch.receipts.save('local', repo_heads={'store': 'c' * 40}, payload_sha256=PayloadWorkspace.load(root, pdir).payload_sha256(), valid=True)
			res = orch.deploy('production', payload_dir=pdir, repo_heads={'store': 'c' * 40})
			self.assertTrue(res['valid'] and 4 == idx['n'] and res['exec']['detached'] and (not res['quarantined']))
	# 2026-12-26 "Harden detached maintenance deployment and non-blocking cache warming": https://github.com/dmitry-ai/harness/issues/972
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			store, cfg, pdir, blobs = self._seed_magento(root)
			seq = [SimpleNamespace(returncode=0, stdout='DF_WORKER_PID=99\n', stderr=''), SimpleNamespace(returncode=0, stdout='{"done":true,"exit_code":1,"irreversible":true,"ok":false,"phase":"setup_upgrade"}\n', stderr='')]
			idx = {'n': 0}
			# @used-by :meth:`T30.t6()`
			def _run(_argv: list[str], **_kw: Any) -> Any:
				cur = seq[min(idx['n'], len(seq) - 1)]
				idx['n'] += 1
				return cur
			tr = SshPosixTransport(ssh_exe=Path('ssh'), runner_fn=_run)
			ver = StorefrontVerifier(probe_fn=lambda u, _t: {'bytes': 20, 'errors': [], 'ok': True, 'status': 200, 'url': u})
			orch = MagentoDeployOrchestrator(root, store_root=store, config=cfg, transport=tr, verifier=ver, purger=EdgeCachePurger(), git_blob_fn=lambda r, p: blobs.get((r, p)), preflight_fn=lambda _e, _w, _c: {'core_version': '2.4.7-p4', 'files': {}, 'installed_packages': {}, 'topology': ThemeTopologyResolver.resolve()}, poll_sleep_fn=lambda _s: None)
			orch.receipts.save('local', repo_heads={'store': 'd' * 40}, payload_sha256=PayloadWorkspace.load(root, pdir).payload_sha256(), valid=True)
			res = orch.deploy('production', payload_dir=pdir, repo_heads={'store': 'd' * 40})
			self.assertTrue((not res['valid']) and res['quarantined'] and 2 == idx['n'] and None is res.get('rollback'))
	# 2026-12-26 "Harden detached maintenance deployment and non-blocking cache warming": https://github.com/dmitry-ai/harness/issues/972
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			pdir = self._seed_simple(root, prod_extra={'opcache_reset_cmd': 'cachetool opcache:reset --fcgi=${PHP_FPM_SOCK}'})
			self.assertEqual('cachetool opcache:reset --fcgi=${PHP_FPM_SOCK}', EnvironmentRegistry.load(root).get('production')['opcache_reset_cmd'])
			op_fb = '\n'.join(MagentoDeployPlanBuilder.opcache_commands({'extra': {}}, required=True))
			self.assertTrue('_df_ct=$(command -v cachetool.phar' in op_fb and 'php "$_df_ct" opcache:reset' in op_fb)
			rbs, ev, heads = ([], [], {'store': 'e' * 40})
			stub_cls = type('_IrrevVerifyOrch', (AbstractDeployOrchestrator,), {'_build_execution_plan': lambda _s, e, w, _p, _c: {'env': e['name']}, '_capture_preflight': lambda _s, _e, _w, _c: {'ok': True}, '_execute_plan': lambda _s, _e, _w, _p, _c: {'exit_code': 0, 'irreversible': True, 'ok': True, 'phase': 'done', 'timed_out': False}, '_rollback': lambda _s, _e, _w, rid, _c: (rbs.append(rid) or {'ok': True}), '_validate_payload': lambda _s, _e, _w, _c: []})
			orch = stub_cls(root, verifier=StorefrontVerifier(probe_fn=lambda u, _t: {'bytes': 0, 'errors': ['HTTP_STATUS: 500'], 'ok': False, 'status': 500, 'url': u}), purger=EdgeCachePurger())
			orch.receipts.save('local', repo_heads=heads, payload_sha256=PayloadWorkspace.load(root, pdir).payload_sha256(), valid=True)
			res = orch.deploy('production', payload_dir=pdir, repo_heads=heads)
			self.assertTrue((not res['valid']) and res['quarantined'] and 2 == res['exit_code'] and 0 == len(rbs) and None is res['rollback'] and 0 == len(ev))
	# 2026-12-26 "Harden detached maintenance deployment and non-blocking cache warming": https://github.com/dmitry-ai/harness/issues/972
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			store, cfg, pdir, blobs = self._seed_magento(root)
			topo = ThemeTopologyResolver.resolve()
			env = {'confinement_prefix': '/srv/app', 'critical_assets': [], 'extra': {}, 'lock_wait_seconds': 300, 'name': 'production', 'root_dir': '/srv/app/html'}
			s = MagentoDeployPlanBuilder.build(env, DeployGoalVector(di=True, maintenance=True), uploads={'a.php': b'<?php\n'}, deletes=(), overlay_bytes={}, run_id='r8', topology=topo)['script']
			# 2026-12-29
			# "Make MagentoDeployPlanBuilder rollback-safe for generated/ and pre-DB-mutation setup:upgrade failures":
			# https://github.com/dmitry-ai/harness/issues/1230
			self.assertTrue('_DF_MUTATED=0' in s and '_df_phase di_compile 1 0' in s and '_df_phase pre_open_gate 1 0' in s and '_df_restore_gen_snap' in s and 'flock_wait' in s and s.index('flock -w') < s.index('trap _df_on_exit EXIT'))
			seq_kill = [SimpleNamespace(returncode=0, stdout='DF_WORKER_PID=77\n', stderr=''), SimpleNamespace(returncode=0, stdout='{"alive":false,"status":{"done":false,"irreversible":true,"mutated":true,"phase":"di_compile"}}\n', stderr='')]
			idx = {'n': 0}
			# @used-by :meth:`T30.t8()`
			def _run_k(_a: list[str], **_kw: Any) -> Any:
				cur = seq_kill[min(idx['n'], len(seq_kill) - 1)]
				idx['n'] += 1
				return cur
			orch = MagentoDeployOrchestrator(root, store_root=store, config=cfg, transport=SshPosixTransport(ssh_exe=Path('ssh'), runner_fn=_run_k), verifier=StorefrontVerifier(probe_fn=lambda u, _t: {'bytes': 10, 'errors': [], 'ok': True, 'status': 200, 'url': u}), purger=EdgeCachePurger(), git_blob_fn=lambda r, p: blobs.get((r, p)), preflight_fn=lambda _e, _w, _c: {'core_version': '2.4.7-p4', 'files': {}, 'installed_packages': {}, 'topology': topo}, poll_sleep_fn=lambda _s: None)
			orch.receipts.save('local', repo_heads={'store': 'f' * 40}, payload_sha256=PayloadWorkspace.load(root, pdir).payload_sha256(), valid=True)
			res_k = orch.deploy('production', payload_dir=pdir, repo_heads={'store': 'f' * 40})
			self.assertTrue((not res_k['valid']) and res_k['quarantined'] and 2 == idx['n'] and 'di_compile' == res_k['exec']['phase'])
	# 2026-12-26 "Harden detached maintenance deployment and non-blocking cache warming": https://github.com/dmitry-ai/harness/issues/972
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			store, cfg, pdir, blobs = self._seed_magento(root)
			seq = [SimpleNamespace(returncode=255, stdout='', stderr='ssh drop'), SimpleNamespace(returncode=0, stdout='{"alive":false,"status":null}\n', stderr='')]
			idx = {'n': 0}
			# @used-by :meth:`T30.t9()`
			def _run(_a: list[str], **_kw: Any) -> Any:
				cur = seq[min(idx['n'], len(seq) - 1)]
				idx['n'] += 1
				return cur
			orch = MagentoDeployOrchestrator(root, store_root=store, config=cfg, transport=SshPosixTransport(ssh_exe=Path('ssh'), runner_fn=_run), verifier=StorefrontVerifier(probe_fn=lambda u, _t: {'bytes': 10, 'errors': [], 'ok': True, 'status': 200, 'url': u}), purger=EdgeCachePurger(), git_blob_fn=lambda r, p: blobs.get((r, p)), preflight_fn=lambda _e, _w, _c: {'core_version': '2.4.7-p4', 'files': {}, 'installed_packages': {}, 'topology': ThemeTopologyResolver.resolve()}, poll_sleep_fn=lambda _s: None)
			orch.receipts.save('local', repo_heads={'store': '9' * 40}, payload_sha256=PayloadWorkspace.load(root, pdir).payload_sha256(), valid=True)
			res = orch.deploy('production', payload_dir=pdir, repo_heads={'store': '9' * 40})
			self.assertTrue((not res['valid']) and res['quarantined'] and 2 == res['exit_code'] and 2 == idx['n'])
	# 2026-12-26 "Harden detached maintenance deployment and non-blocking cache warming": https://github.com/dmitry-ai/harness/issues/972
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			store, cfg, pdir, blobs = self._seed_magento(root)
			topo = ThemeTopologyResolver.resolve()
			seq_rec = [SimpleNamespace(returncode=255, stdout='', stderr='drop'), SimpleNamespace(returncode=0, stdout='{"alive":true,"status":{"done":false,"irreversible":false,"mutated":false,"phase":"maintenance_enable","pid":512}}\n', stderr=''), SimpleNamespace(returncode=0, stdout='{"alive":false,"status":{"done":true,"exit_code":0,"irreversible":true,"mutated":true,"ok":true,"phase":"done","pid":512}}\n', stderr='')]
			seen, idx = ([], {'n': 0})
			# @used-by :meth:`T30.t10()`
			def _run_rec(_a: list[str], **kw: Any) -> Any:
				seen.append(str(kw.get('input_text') or ''))
				cur = seq_rec[min(idx['n'], len(seq_rec) - 1)]
				idx['n'] += 1
				return cur
			orch = MagentoDeployOrchestrator(root, store_root=store, config=cfg, transport=SshPosixTransport(ssh_exe=Path('ssh'), runner_fn=_run_rec), verifier=StorefrontVerifier(probe_fn=lambda u, _t: {'bytes': 10, 'errors': [], 'ok': True, 'status': 200, 'url': u}), purger=EdgeCachePurger(), git_blob_fn=lambda r, p: blobs.get((r, p)), preflight_fn=lambda _e, _w, _c: {'core_version': '2.4.7-p4', 'files': {}, 'installed_packages': {}, 'topology': topo}, poll_sleep_fn=lambda _s: None)
			orch.receipts.save('local', repo_heads={'store': '1' * 40}, payload_sha256=PayloadWorkspace.load(root, pdir).payload_sha256(), valid=True)
			res_ok = orch.deploy('production', payload_dir=pdir, repo_heads={'store': '1' * 40})
			self.assertTrue(res_ok['valid'] and 3 == idx['n'] and "_p='512'" in seen[2] and '"pid":%s' in seen[0])
	# 2026-12-26 "Harden detached maintenance deployment and non-blocking cache warming": https://github.com/dmitry-ai/harness/issues/972
	# @used-by :mod:`unittest`
	def t11(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			pdir = self._seed_simple(root)
			heads = {'store': '8' * 40}
			stub_cls = type('_FailRbOrch', (AbstractDeployOrchestrator,), {'_build_execution_plan': lambda _s, e, _w, _p, _c: {'env': e['name']}, '_capture_preflight': lambda _s, _e, _w, _c: {'ok': True}, '_execute_plan': lambda _s, _e, _w, _p, _c: {'exit_code': 1, 'irreversible': False, 'mutated': True, 'ok': False, 'phase': 'files', 'timed_out': False}, '_rollback': lambda _s, _e, _w, _rid, _c: {'exit_code': 255, 'ok': False, 'timed_out': False}, '_validate_payload': lambda _s, _e, _w, _c: []})
			orch = stub_cls(root, verifier=StorefrontVerifier(probe_fn=lambda u, _t: {'bytes': 10, 'errors': [], 'ok': True, 'status': 200, 'url': u}), purger=EdgeCachePurger())
			orch.receipts.save('local', repo_heads=heads, payload_sha256=PayloadWorkspace.load(root, pdir).payload_sha256(), valid=True)
			res = orch.deploy('production', payload_dir=pdir, repo_heads=heads)
			self.assertTrue((not res['valid']) and res['quarantined'] and 2 == res['exit_code'] and orch.leases.status('production')['quarantined'])
	# 2026-12-26 "Harden detached maintenance deployment and non-blocking cache warming": https://github.com/dmitry-ai/harness/issues/972
	# @used-by :mod:`unittest`
	def t12(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			store, cfg, pdir, blobs = self._seed_magento(root)
			topo = ThemeTopologyResolver.resolve()
			seq_fl = [SimpleNamespace(returncode=0, stdout='DF_WORKER_PID=78\n', stderr=''), SimpleNamespace(returncode=0, stdout='{"alive":false,"status":{"done":true,"exit_code":75,"irreversible":false,"mutated":false,"ok":false,"phase":"flock_wait"}}\n', stderr='')]
			idx = {'n': 0}
			# @used-by :meth:`T30.t12()`
			def _run_f(_a: list[str], **_kw: Any) -> Any:
				cur = seq_fl[min(idx['n'], len(seq_fl) - 1)]
				idx['n'] += 1
				return cur
			orch = MagentoDeployOrchestrator(root, store_root=store, config=cfg, transport=SshPosixTransport(ssh_exe=Path('ssh'), runner_fn=_run_f), verifier=StorefrontVerifier(probe_fn=lambda u, _t: {'bytes': 10, 'errors': [], 'ok': True, 'status': 200, 'url': u}), purger=EdgeCachePurger(), git_blob_fn=lambda r, p: blobs.get((r, p)), preflight_fn=lambda _e, _w, _c: {'core_version': '2.4.7-p4', 'files': {}, 'installed_packages': {}, 'topology': topo}, poll_sleep_fn=lambda _s: None)
			orch.receipts.save('local', repo_heads={'store': 'f' * 40}, payload_sha256=PayloadWorkspace.load(root, pdir).payload_sha256(), valid=True)
			res_f = orch.deploy('production', payload_dir=pdir, repo_heads={'store': 'f' * 40})
			self.assertTrue((not res_f['valid']) and (not res_f['quarantined']) and None is res_f['rollback'] and 2 == idx['n'])
	# 2026-12-26 "Harden detached maintenance deployment and non-blocking cache warming": https://github.com/dmitry-ai/harness/issues/972
	# @used-by :mod:`unittest`
	def t13(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			store, cfg, pdir, blobs = self._seed_magento(root)
			topo = ThemeTopologyResolver.resolve()
			seq_kill = [SimpleNamespace(returncode=0, stdout='DF_WORKER_PID=513\n', stderr=''), SimpleNamespace(returncode=0, stdout='{"alive":false,"status":{"done":false,"irreversible":false,"mutated":false,"phase":"maintenance_enable","pid":513}}\n', stderr='')]
			idx = {'n': 0}
			# @used-by :meth:`T30.t13()`
			def _run_k(_a: list[str], **_kw: Any) -> Any:
				cur = seq_kill[min(idx['n'], len(seq_kill) - 1)]
				idx['n'] += 1
				return cur
			orch = MagentoDeployOrchestrator(root, store_root=store, config=cfg, transport=SshPosixTransport(ssh_exe=Path('ssh'), runner_fn=_run_k), verifier=StorefrontVerifier(probe_fn=lambda u, _t: {'bytes': 10, 'errors': [], 'ok': True, 'status': 200, 'url': u}), purger=EdgeCachePurger(), git_blob_fn=lambda r, p: blobs.get((r, p)), preflight_fn=lambda _e, _w, _c: {'core_version': '2.4.7-p4', 'files': {}, 'installed_packages': {}, 'topology': topo}, poll_sleep_fn=lambda _s: None)
			orch.receipts.save('local', repo_heads={'store': '1' * 40}, payload_sha256=PayloadWorkspace.load(root, pdir).payload_sha256(), valid=True)
			res_k = orch.deploy('production', payload_dir=pdir, repo_heads={'store': '1' * 40})
			self.assertTrue((not res_k['valid']) and res_k['quarantined'] and 2 == res_k['exit_code'] and None is res_k['rollback'])
	# 2026-12-26 "Harden detached maintenance deployment and non-blocking cache warming": https://github.com/dmitry-ai/harness/issues/972
	# @used-by :mod:`unittest`
	def t14(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			pdir2 = self._seed_simple(root, prod_extra={'post_deploy_warm_commands': ['php bin/magento page-cache:warm --all']})
			self.assertEqual(('php bin/magento page-cache:warm --all',), EnvironmentRegistry.load(root).get('production')['post_deploy_warm_commands'])
			events, rbs, heads = ([], [], {'store': 'a' * 40})
			# @used-by :meth:`T30.t14()`
			def _warm_to(_a: list[str], **_kw: Any) -> Any:
				events.append('warm')
				raise TimeoutError('warm timed out')
			orch2 = self._make_stub_orch(root, exec_res={'exit_code': 0, 'ok': True, 'timed_out': False}, events=events, rollbacks=rbs, tr_fn=_warm_to)
			orch2.receipts.save('local', repo_heads=heads, payload_sha256=PayloadWorkspace.load(root, pdir2).payload_sha256(), valid=True)
			res = orch2.deploy('production', payload_dir=pdir2, repo_heads=heads)
			self.assertTrue(res['valid'] and (not res['quarantined']) and 0 == len(rbs) and bool(res.get('warnings')))
			self.assertTrue(events.index('verify:https://prod.example/') < events.index('warm'))
	# 2026-12-26 "Harden detached maintenance deployment and non-blocking cache warming": https://github.com/dmitry-ai/harness/issues/972
	# @used-by :mod:`unittest`
	def t15(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			pdir = self._seed_simple(root)
			heads = {'store': 'b' * 40}
			rbs2, ev2 = ([], [])
			orch2 = self._make_stub_orch(root, exec_res={'error': 'db upgrade failed', 'exit_code': 1, 'irreversible': True, 'ok': False, 'phase': 'setup_upgrade', 'timed_out': False}, events=ev2, rollbacks=rbs2)
			orch2.receipts.save('local', repo_heads=heads, payload_sha256=PayloadWorkspace.load(root, pdir).payload_sha256(), valid=True)
			res2 = orch2.deploy('production', payload_dir=pdir, repo_heads=heads)
			self.assertTrue((not res2['valid']) and res2['quarantined'] and 0 == len(rbs2) and 2 == res2['exit_code'])
			self.assertTrue(orch2.leases.status('production')['quarantined'])
	# 2026-12-26 "Harden detached maintenance deployment and non-blocking cache warming": https://github.com/dmitry-ai/harness/issues/972
	# @used-by :meth:`T30.t14()`
	# @used-by :meth:`T30.t15()`
	# @used-by :meth:`T30.t2()`
	# @used-by :meth:`T30.t3()`
	@staticmethod
	def _make_stub_orch(root: Path, *, exec_res: dict[str, Any], events: list[str], rollbacks: list[str], tr_fn: Any=None) -> AbstractDeployOrchestrator:
		stub_cls = type('_W1StubOrch', (AbstractDeployOrchestrator,), {'_build_execution_plan': lambda _s, e, w, p, _c: {'env': e['name'], 'files': list(w.upload_paths)}, '_capture_preflight': lambda _s, _e, _w, _c: {'ok': True}, '_execute_plan': lambda _s, _e, _w, _p, _c: (events.append('exec') or dict(exec_res)), '_rollback': lambda _s, _e, _w, rid, _c: (rollbacks.append(rid) or {'ok': True, 'timed_out': False}), '_validate_payload': lambda _s, _e, _w, _c: []})
		probe = lambda u, _t: (events.append(f'verify:{u}') or {'bytes': 16, 'errors': [], 'ok': True, 'status': 200, 'url': u})
		return stub_cls(root, transport=SshPosixTransport(ssh_exe=Path('ssh'), runner_fn=tr_fn), verifier=StorefrontVerifier(probe_fn=probe), purger=EdgeCachePurger(http_fn=lambda *_a, **_kw: (200, '{"success":true}')))
	# 2026-12-26 "Harden detached maintenance deployment and non-blocking cache warming": https://github.com/dmitry-ai/harness/issues/972
	# @used-by :meth:`T30.t10()`
	# @used-by :meth:`T30.t12()`
	# @used-by :meth:`T30.t13()`
	# @used-by :meth:`T30.t5()`
	# @used-by :meth:`T30.t6()`
	# @used-by :meth:`T30.t8()`
	# @used-by :meth:`T30.t9()`
	@staticmethod
	def _seed_magento(root: Path) -> tuple[Path, MagentoProjectConfig, Path, dict[tuple[Path, str], bytes]]:
		store = root / 'store'
		for d in (root / '\ua616/apps/magento', store / 'pub'):
			d.mkdir(parents=True, exist_ok=True)
		(root / '\ua616/apps/magento/config.json').write_text(json.dumps({'default_branch': 'main', 'owned_modules': {'ngp/core': {'scope': 'dedicated'}}, 'schema_version': 1}), encoding='utf-8')
		envs = {'environments': {'local': {'kind': 'local', 'root_dir': store.as_posix(), 'url': 'https://localhost:2266/'}, 'production': {'confinement_prefix': '/srv/app', 'edge_cache': {'provider': 'none'}, 'kind': 'remote', 'opcache_reset_cmd': 'cachetool opcache:reset', 'requires_receipt_from': ['local'], 'root_dir': '/srv/app/html', 'ssh_target': 'u@prod', 'verify_urls': ['https://prod.example/']}}, 'schema_version': 1}
		(root / '\ua616/environments.json').write_text(json.dumps(envs), encoding='utf-8')
		(store / 'composer.lock').write_text(json.dumps({'packages': [{'name': 'magento/product-community-edition', 'version': '2.4.7-p4'}]}), encoding='utf-8')
		(store / '.gitignore').write_text('*\n!*/\n!/pub/get.php\n', encoding='utf-8')
		pdir = PayloadWorkspace.stage_files(root / 'stage-di', {'app/code/A/B/etc/db_schema.xml': b'<schema/>'})
		return (store, MagentoProjectConfig.load(root), pdir, {(store, 'app/code/A/B/etc/db_schema.xml'): b'<schema/>'})
	# 2026-12-26 "Harden detached maintenance deployment and non-blocking cache warming": https://github.com/dmitry-ai/harness/issues/972
	# @used-by :meth:`T30.t11()`
	# @used-by :meth:`T30.t14()`
	# @used-by :meth:`T30.t15()`
	# @used-by :meth:`T30.t2()`
	# @used-by :meth:`T30.t3()`
	# @used-by :meth:`T30.t7()`
	@staticmethod
	def _seed_simple(root: Path, *, prod_extra: dict[str, Any] | None=None) -> Path:
		(root / '\ua616').mkdir(parents=True, exist_ok=True)
		prod: dict[str, Any] = {'confinement_prefix': '/srv/app', 'edge_cache': {'provider': 'none'}, 'kind': 'remote', 'requires_receipt_from': ['local'], 'root_dir': '/srv/app/html', 'ssh_target': 'u@prod', 'url': 'https://prod.example/'}
		prod.update(prod_extra or {})
		envs = {'environments': {'local': {'kind': 'local', 'root_dir': (root / 'site').as_posix(), 'url': 'https://localhost:2269/'}, 'production': prod}, 'schema_version': 1}
		(root / '\ua616/environments.json').write_text(json.dumps(envs), encoding='utf-8')
		return PayloadWorkspace.stage_files(root / 'stage', {'a.txt': b'hello\n'})