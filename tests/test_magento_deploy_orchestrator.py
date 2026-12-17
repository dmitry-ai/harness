# 2026-12-17 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# "Add serialized Magento build and deploy CLI orchestrator":
# https://github.com/dmitry-ai/harness/issues/781
from __future__ import annotations
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from types import SimpleNamespace
import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
# @used-by :func:`_init_magento_workspace()`
# @used-by :meth:`MagentoDeployOrchestratorTests.test_03_git_state_fingerprint_and_local_verify_receipt_roundtrip()`
def _commit(repo: Path, rel: str, content: str, msg: str='init') -> str:
	p = repo / rel
	p.parent.mkdir(parents=True, exist_ok=True)
	p.write_text(content, encoding='utf-8')
	_git(repo, 'add', rel)
	_git(repo, 'commit', '--no-verify', '-m', msg)
	return _git(repo, 'rev-parse', 'HEAD')
# @used-by :func:`_commit()`
# @used-by :func:`_init_git_repo()`
# @used-by :meth:`MagentoDeployOrchestratorTests.test_15_default_runner_executes_real_local_and_remote_stdin_subprocesses()`
def _git(repo: Path, *args: str) -> str:
	env = {**os.environ, 'GIT_OPTIONAL_LOCKS': '0'}
	proc = subprocess.run(['git', '--no-optional-locks', '-C', str(repo), *args], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', env=env, check=True, timeout=30)
	return proc.stdout.strip()
# @used-by :func:`_init_magento_workspace()`
def _init_git_repo(repo: Path) -> None:
	repo.mkdir(parents=True, exist_ok=True)
	_git(repo, 'init', '-b', 'main')
	_git(repo, 'config', 'user.email', 'test@example.com')
	_git(repo, 'config', 'user.name', 'Test')
# @used-by :meth:`MagentoDeployOrchestratorTests.test_08_timeout_hold_lease_composer_modes_and_handler_coverage()`
def _timeout_runner(argv: list[str], *, cwd: Path | None=None, input_text: str | None=None, timeout: float=60.0):
	raise subprocess.TimeoutExpired(argv, timeout, output='partial')
# @used-by :meth:`MagentoDeployOrchestratorTests.test_01_config_resolves_project_paths_nginx_url_json_and_cli_overrides()`
# @used-by :meth:`MagentoDeployOrchestratorTests.test_02_dual_fifo_leases_isolate_local_remote_prevent_self_race_and_support_hold_release()`
# @used-by :meth:`MagentoDeployOrchestratorTests.test_03_git_state_fingerprint_and_local_verify_receipt_roundtrip()`
# @used-by :meth:`MagentoDeployOrchestratorTests.test_04_guard_enforces_readonly_turn_local_verify_local_lease_and_git_vendor_safety()`
# @used-by :meth:`MagentoDeployOrchestratorTests.test_05_plan_builder_generates_upgrade_md_remote_script_and_cygwin_ssh_argv()`
# @used-by :meth:`MagentoDeployOrchestratorTests.test_06_orchestrator_local_cleanup_preserves_htaccess_verify_and_remote_execution()`
# @used-by :meth:`MagentoDeployOrchestratorTests.test_07_cli_commands_registration_help_dry_run_and_exit_codes()`
# @used-by :meth:`MagentoDeployOrchestratorTests.test_08_timeout_hold_lease_composer_modes_and_handler_coverage()`
# @used-by :meth:`MagentoDeployOrchestratorTests.test_09_remediation_f1_f6_f7_quoting_setup_upgrade_and_nested_git_root()`
# @used-by :meth:`MagentoDeployOrchestratorTests.test_10_remediation_f2_f3_f4_f5_holds_heartbeat_ambiguous_turns_and_toctou()`
# @used-by :meth:`MagentoDeployOrchestratorTests.test_11_force_release_with_active_conversation_and_no_hold()`
# @used-by :meth:`MagentoDeployOrchestratorTests.test_12_r2_f1_guard_fail_closed_duplicate_cid_unmatched_cid_and_codex_unavailable()`
# @used-by :meth:`MagentoDeployOrchestratorTests.test_13_r2_f2_f3_f4_remote_self_hold_verify_release_errors_and_keyed_stale_holds()`
# @used-by :meth:`MagentoDeployOrchestratorTests.test_14_r3_f1_codex_live_rollout_scan_allows_writes_and_blocks_readonly()`
# @used-by :meth:`MagentoDeployOrchestratorTests.test_15_default_runner_executes_real_local_and_remote_stdin_subprocesses()`
def _init_magento_workspace(tmp: Path, *, with_config: bool=True) -> dict[str, Path]:
	proj, m_root, srv_dir, nginx_conf = (tmp / 'client-proj', tmp / 'client-proj/site', tmp / 'client-proj/server', tmp / '2266-demo.conf')
	core_mod = m_root / 'vendor/ngp/core'
	fake_php, fake_ssh, fake_comp = (tmp / 'php.exe', tmp / 'ssh.exe', tmp / 'composer')
	for f in (fake_php, fake_ssh, fake_comp):
		f.write_text('stub', encoding='utf-8')
	nginx_conf.write_text('server {\n\tlisten 2266 ssl;\n\tserver_name localhost.com;\n}\n', encoding='utf-8')
	_init_git_repo(m_root)
	_commit(m_root, 'composer.json', json.dumps({'name': 'magento/project-community-edition', 'type': 'project'}), 'init-m')
	_commit(m_root, 'bin/magento', '#!/usr/bin/env php\n', 'bin-m')
	_init_git_repo(core_mod)
	_commit(core_mod, 'composer.json', json.dumps({'name': 'ngp/core', 'type': 'magento2-module', 'version': '0.1.6'}), '0.1.6')
	_commit(m_root, '.gitignore', '/generated/\n/pub/static/\n/var/\n/vendor/\n', 'ignore-runtime')
	srv_dir.mkdir(parents=True, exist_ok=True)
	ov = proj / '\ua616/paths.json'
	ov.parent.mkdir(parents=True, exist_ok=True)
	ov.write_text(json.dumps({'version': 1, 'fs_version': 2, 'profile': 'v2', 'paths': {'client_code_dir': m_root.as_posix(), 'nginx_vhost_conf': nginx_conf.as_posix(), 'server_code_dir': srv_dir.as_posix()}, 'tools': {'composer': fake_comp.as_posix(), 'php': fake_php.as_posix(), 'ssh': fake_ssh.as_posix()}, 'code_repos': [m_root.as_posix(), core_mod.as_posix()]}), encoding='utf-8')
	if with_config:
		(proj / '\ua616/magento-deploy.json').write_text(json.dumps({'schema_version': 1, 'local': {'url': 'https://localhost.com:2266/'}, 'remote': {'ssh_target': 'a1891293_2@165.84.217.49', 'dir': '~/845d9b784f.nxcli.io/html', 'lock_wait_seconds': 900, 'required_static_files': ['pub/static/frontend/Smartwave/porto/en_GB/icon-fonts/font/porto-icons.woff2']}, 'locales': ['en_US', 'en_GB'], 'themes': [{'area': 'adminhtml', 'theme': 'Magento/backend'}, {'area': 'frontend', 'theme': 'Smartwave/porto'}]}), encoding='utf-8')
	return {'proj': proj, 'm_root': m_root, 'core_mod': core_mod, 'php': fake_php, 'ssh': fake_ssh, 'composer': fake_comp}
# @used-by :meth:`MagentoDeployOrchestratorTests.test_06_orchestrator_local_cleanup_preserves_htaccess_verify_and_remote_execution()`
# @used-by :meth:`MagentoDeployOrchestratorTests.test_08_timeout_hold_lease_composer_modes_and_handler_coverage()`
# @used-by :meth:`MagentoDeployOrchestratorTests.test_10_remediation_f2_f3_f4_f5_holds_heartbeat_ambiguous_turns_and_toctou()`
# @used-by :meth:`MagentoDeployOrchestratorTests.test_11_force_release_with_active_conversation_and_no_hold()`
# @used-by :meth:`MagentoDeployOrchestratorTests.test_13_r2_f2_f3_f4_remote_self_hold_verify_release_errors_and_keyed_stale_holds()`
def _make_stub_runner(calls: list[tuple[list[str], str | None]], *, rc: int=0, stderr: str=''):
	# @used-by :func:`_make_stub_runner()`
	def _run(argv: list[str], *, cwd: Path | None=None, input_text: str | None=None, timeout: float=60.0):
		calls.append((list(argv), input_text))
		return SimpleNamespace(returncode=rc, stdout='ok\n' if 0 == rc else '', stderr=stderr)
	return _run
# @used-by :meth:`MagentoDeployOrchestratorTests.test_07_cli_commands_registration_help_dry_run_and_exit_codes()`
def _run_cli(*argv: str, extra_env: dict[str, str] | None=None) -> subprocess.CompletedProcess:
	env = {**os.environ, 'GIT_OPTIONAL_LOCKS': '0', 'HARNESS_TEST_WORKTREE_ROOT': str(WT_ROOT)}
	for k in ('ANTIGRAVITY_AGENT', 'ANTIGRAVITY_CONVERSATION_ID', 'CODEX_THREAD_ID', 'OPENCODE_SESSION_ID'):
		env.pop(k, None)
	if None is not extra_env:
		env.update(extra_env)
	return subprocess.run([sys.executable, str(SCRIPTS / 'harness.py'), *argv], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', env=env, check=False, timeout=30)
# @used-by :meth:`MagentoDeployOrchestratorTests.test_04_guard_enforces_readonly_turn_local_verify_local_lease_and_git_vendor_safety()`
# @used-by :meth:`MagentoDeployOrchestratorTests.test_10_remediation_f2_f3_f4_f5_holds_heartbeat_ambiguous_turns_and_toctou()`
# @used-by :meth:`MagentoDeployOrchestratorTests.test_12_r2_f1_guard_fail_closed_duplicate_cid_unmatched_cid_and_codex_unavailable()`
def _seed_turn(proj: Path, cid: str, key: str, *, code_writes: int=0) -> None:
	tdir = proj / '\ua616/data/turns'
	tdir.mkdir(parents=True, exist_ok=True)
	(tdir / f'{key}.json').write_text(json.dumps({'key': key, 'status': 'open', 'platform': 'antigravity', 'conversation_id': cid, 'updated_at': '2026-12-17T20:00:00+00:00'}), encoding='utf-8')
	(tdir / f'{key}-budget.json').write_text(json.dumps({'turn_key': key, 'tracked_code_write_count': code_writes, 'production_write_count': code_writes}), encoding='utf-8')
# @used-by :meth:`MagentoDeployOrchestratorTests.test_06_orchestrator_local_cleanup_preserves_htaccess_verify_and_remote_execution()`
# @used-by :meth:`MagentoDeployOrchestratorTests.test_08_timeout_hold_lease_composer_modes_and_handler_coverage()`
# @used-by :meth:`MagentoDeployOrchestratorTests.test_10_remediation_f2_f3_f4_f5_holds_heartbeat_ambiguous_turns_and_toctou()`
# @used-by :meth:`MagentoDeployOrchestratorTests.test_12_r2_f1_guard_fail_closed_duplicate_cid_unmatched_cid_and_codex_unavailable()`
# @used-by :meth:`MagentoDeployOrchestratorTests.test_13_r2_f2_f3_f4_remote_self_hold_verify_release_errors_and_keyed_stale_holds()`
# @used-by :meth:`MagentoDeployOrchestratorTests.test_14_r3_f1_codex_live_rollout_scan_allows_writes_and_blocks_readonly()`
# @used-by :meth:`MagentoDeployOrchestratorTests.test_15_default_runner_executes_real_local_and_remote_stdin_subprocesses()`
def _start_probe_server(status: int, body: str) -> tuple[HTTPServer, str]:
	class _Handler(BaseHTTPRequestHandler):
		# @used-by :func:`_start_probe_server()`
		def do_GET(self) -> None:
			raw = body.encode('utf-8')
			self.send_response(status)
			self.send_header('Content-Type', 'text/html; charset=utf-8')
			self.send_header('Content-Length', str(len(raw)))
			self.end_headers()
			self.wfile.write(raw)
		# @used-by :func:`_start_probe_server()`
		def log_message(self, _fmt: str, *_args) -> None:
			return None
	srv = HTTPServer(('127.0.0.1', 0), _Handler)
	threading.Thread(target=srv.serve_forever, daemon=True).start()
	return (srv, f'http://127.0.0.1:{srv.server_address[1]}/')
class MagentoDeployOrchestratorTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_config_resolves_project_paths_nginx_url_json_and_cli_overrides(self) -> None:
		from Df.Harness.Magento.DeployConfig import DeployConfig
		with tempfile.TemporaryDirectory() as td:
			ws = _init_magento_workspace(Path(td).resolve(), with_config=False)
			cfg = DeployConfig.load(ws['proj'])
			self.assertEqual(ws['m_root'].resolve(), cfg.magento_root)
			self.assertEqual('https://localhost.com:2266/', cfg.local_url)
			self.assertEqual(ws['php'].resolve(), cfg.php_exe)
			self.assertEqual(ws['ssh'].resolve(), cfg.ssh_exe)
			self.assertEqual(ws['composer'].resolve(), cfg.composer_phar)
			ov_cfg = DeployConfig.load(ws['proj'], ssh_target='u@1.2.3.4', remote_dir='~/app/html', locales=('en_GB',), themes=('frontend:Smartwave/porto',))
			self.assertEqual('u@1.2.3.4', ov_cfg.remote_target)
			self.assertEqual('~/app/html', ov_cfg.remote_dir)
			self.assertEqual(('en_GB',), ov_cfg.locales)
			self.assertEqual((('frontend', 'Smartwave/porto'),), ov_cfg.themes)
			with self.assertRaises(ValueError):
				DeployConfig.parse_module_spec('bad;rm -rf /')
			with self.assertRaises(ValueError):
				DeployConfig.parse_locale('en_US;whoami')
			with self.assertRaises(ValueError):
				DeployConfig.parse_theme_spec('badarea:Smartwave/porto')
	# @used-by :mod:`unittest`
	def test_02_dual_fifo_leases_isolate_local_remote_prevent_self_race_and_support_hold_release(self) -> None:
		from Df.Harness.Magento.DeployConfig import DeployConfig
		from Df.Harness.Magento.DeployStateStore import DeployStateStore
		with tempfile.TemporaryDirectory() as td:
			ws = _init_magento_workspace(Path(td).resolve())
			store = DeployStateStore(DeployConfig.load(ws['proj']))
			loc1 = store.acquire_lease('local', owner='run-a6-100', wait=False, ttl=60.0)
			rem1 = store.acquire_lease('remote', owner='run-a6-100', wait=False, ttl=60.0)
			self.assertTrue(loc1['acquired'] and rem1['acquired'])
			self_race = store.acquire_lease('local', owner='run-a6-200', wait=False, ttl=60.0)
			self.assertFalse(self_race['acquired'])
			self.assertEqual(1, self_race['position'])
			store.record_local_hold('conv-a6', 'run-a6-100')
			self.assertFalse(store.release_local_hold('conv-a0')['released'])
			self.assertTrue(store.release_local_hold('conv-a6')['released'])
			self.assertTrue(store.lease_status('local')['free'])
			self.assertTrue(store.acquire_lease('local', owner='holder-a', wait=False, ttl=60.0)['acquired'])
			threading.Timer(0.15, lambda: store.release_lease('local', owner='holder-a')).start()
			waited = store.acquire_lease('local', owner='waiter-b', wait=True, timeout=5.0, poll_interval=0.05, ttl=60.0)
			self.assertTrue(waited['acquired'])
			store.release_lease('local', owner='waiter-b')
			store.release_lease('remote', owner='run-a6-100')
	# @used-by :mod:`unittest`
	def test_03_git_state_fingerprint_and_local_verify_receipt_roundtrip(self) -> None:
		from Df.Harness.Magento.DeployConfig import DeployConfig
		from Df.Harness.Magento.DeployStateStore import DeployStateStore
		with tempfile.TemporaryDirectory() as td:
			ws = _init_magento_workspace(Path(td).resolve())
			store = DeployStateStore(DeployConfig.load(ws['proj']))
			st1 = store.inspect_git_state()
			self.assertTrue(st1['clean'])
			self.assertIn('ngp/core', st1['module_heads'])
			rec = store.save_local_verify_receipt(st1, local_url='https://localhost.com:2266/', checks=[{'url': 'https://localhost.com:2266/', 'status': 200, 'ok': True}], conversation_id='cid-1')
			self.assertTrue(rec['valid'])
			matched, reason = store.match_local_verify(st1)
			self.assertTrue(matched, reason)
			_commit(ws['core_mod'], 'registration.php', '<?php\n', 'bump')
			st2 = store.inspect_git_state()
			self.assertNotEqual(st1['state_sha256'], st2['state_sha256'])
			matched2, reason2 = store.match_local_verify(st2)
			self.assertFalse(matched2)
			self.assertIn('state_sha256', reason2)
	# @used-by :mod:`unittest`
	def test_04_guard_enforces_readonly_turn_local_verify_local_lease_and_git_vendor_safety(self) -> None:
		from Df.Harness.Magento.DeployConfig import DeployConfig
		from Df.Harness.Magento.DeployGuard import DeployGuard
		from Df.Harness.Magento.DeployStateStore import DeployStateStore
		with tempfile.TemporaryDirectory() as td:
			ws = _init_magento_workspace(Path(td).resolve())
			cfg = DeployConfig.load(ws['proj'])
			store = DeployStateStore(cfg)
			guard, st = (DeployGuard(cfg, store), store.inspect_git_state())
			_seed_turn(ws['proj'], 'cid-ro', 'turn-ro', code_writes=0)
			res_ro = guard.check_remote(conversation_id='cid-ro', env={'ANTIGRAVITY_AGENT': '1', 'ANTIGRAVITY_CONVERSATION_ID': 'cid-ro'})
			self.assertFalse(res_ro['valid'])
			self.assertTrue(any(('READ_ONLY_TURN' in e for e in res_ro['errors'])))
			self.assertTrue(any(('MISSING_LOCAL_VERIFY' in e for e in res_ro['errors'])))
			_seed_turn(ws['proj'], 'cid-rw', 'turn-rw', code_writes=1)
			rw_env = {'ANTIGRAVITY_AGENT': '1', 'ANTIGRAVITY_CONVERSATION_ID': 'cid-rw'}
			store.save_local_verify_receipt(st, local_url='https://localhost.com:2266/', checks=[{'url': 'https://localhost.com:2266/', 'status': 200, 'ok': True}], conversation_id='cid-rw')
			store.acquire_lease('local', owner='busy-local', wait=False, ttl=60.0)
			res_busy = guard.check_remote(conversation_id='cid-rw', env=rw_env)
			self.assertTrue((not res_busy['valid']) and any(('LOCAL_LEASE_BUSY' in e for e in res_busy['errors'])))
			store.release_lease('local', owner='busy-local')
			(ws['core_mod'] / 'dirty.php').write_text('<?php\n', encoding='utf-8')
			res_dirty = guard.check_remote(conversation_id='cid-rw', env=rw_env)
			self.assertTrue((not res_dirty['valid']) and any(('DIRTY_WORKING_TREE' in e for e in res_dirty['errors'])))
			(ws['core_mod'] / 'dirty.php').unlink()
			self.assertTrue(guard.check_remote(conversation_id='cid-rw', env=rw_env)['valid'])
			loc_bad = guard.check_local(composer_mode='reinstall', modules=(('ngp/core', '*'),), allow_replace_git_vendor=False)
			self.assertTrue((not loc_bad['valid']) and any(('LOCAL_GIT_VENDOR_PROTECTED' in e for e in loc_bad['errors'])))
			self.assertTrue(guard.check_local(composer_mode='reinstall', modules=(('ngp/core', '*'),), allow_replace_git_vendor=True)['valid'])
	# @used-by :mod:`unittest`
	def test_05_plan_builder_generates_upgrade_md_remote_script_and_cygwin_ssh_argv(self) -> None:
		from Df.Harness.Magento.DeployConfig import DeployConfig
		from Df.Harness.Magento.DeployPlanBuilder import DeployPlanBuilder
		with tempfile.TemporaryDirectory() as td:
			ws = _init_magento_workspace(Path(td).resolve())
			cfg = DeployConfig.load(ws['proj'])
			plan = DeployPlanBuilder(cfg).build_remote(mode='upgrade', modules=(('ngp/core', '*'),), composer_mode='reinstall')
			argv, script = (plan['ssh_argv'], plan['remote_script'])
			self.assertEqual(str(ws['ssh'].resolve()), argv[0])
			self.assertIn('a1891293_2@165.84.217.49', argv)
			self.assertEqual(['bash', '-s'], argv[-2:])
			self.assertFalse(any(('powershell' in a.lower() for a in argv)))
			self.assertLess(script.index('. "$HOME/.profile"'), script.index('set -euo pipefail'))
			self.assertIn('flock -w 900 9', script)
			self.assertLess(script.index('maintenance:enable'), script.index('composer remove ngp/core'))
			self.assertIn("composer require 'ngp/core:*' --no-interaction", script)
			self.assertIn('rm -rf var/di var/generation generated/*', script)
			self.assertIn('php bin/magento setup:upgrade', script)
			self.assertIn('php bin/magento cache:enable', script)
			self.assertIn('php bin/magento setup:di:compile', script)
			self.assertIn('rm -rf pub/static/* var/cache var/page_cache var/view_preprocessed', script)
			self.assertIn('setup:static-content:deploy --area adminhtml --force --theme Magento/backend en_US en_GB', script)
			self.assertIn('setup:static-content:deploy --area frontend --force --theme Smartwave/porto en_US en_GB', script)
			self.assertIn('deployed_version.txt', script)
			self.assertIn('porto-icons.woff2', script)
			self.assertLess(script.index('vendor/autoload.php'), script.index('maintenance:disable'))
			custom_plan = DeployPlanBuilder(DeployConfig.load(ws['proj'], remote_script='~/bin/ngp-deploy')).build_remote(mode='upgrade', modules=(('ngp/core', '*'),), composer_mode='reinstall')
			self.assertEqual('', custom_plan['remote_script'])
			self.assertIn('"$HOME"/bin/ngp-deploy', custom_plan['ssh_argv'])
			self.assertIn("'ngp/core:*'", custom_plan['ssh_argv'])
	# @used-by :mod:`unittest`
	def test_06_orchestrator_local_cleanup_preserves_htaccess_verify_and_remote_execution(self) -> None:
		from Df.Harness.Magento.DeployOrchestrator import DeployOrchestrator
		with tempfile.TemporaryDirectory() as td:
			ws = _init_magento_workspace(Path(td).resolve())
			m_root, calls = (ws['m_root'], [])
			for rel in ('generated/.htaccess', 'generated/code/Foo.php', 'pub/static/.htaccess', 'pub/static/frontend/a.css', 'var/cache/x', 'var/page_cache/y', 'var/view_preprocessed/z'):
				(p := m_root / rel).parent.mkdir(parents=True, exist_ok=True)
				p.write_text('x', encoding='utf-8')
			srv_bad, bad_url = _start_probe_server(200, '<b>Warning</b>: require(vendor/autoload.php): Failed to open stream')
			try:
				bad_ver = DeployOrchestrator(ws['proj']).verify_local(urls=(bad_url,))
				self.assertTrue((not bad_ver['valid']) and any(('PHP_ERROR_MARKER' in e for e in bad_ver['errors'])))
			finally:
				srv_bad.shutdown()
				srv_bad.server_close()
			srv_ok, ok_url = _start_probe_server(200, '<html><body>National Glass Partitions</body></html>')
			try:
				orch = DeployOrchestrator(ws['proj'], runner_fn=_make_stub_runner(calls))
				loc_res = orch.deploy(env_name='local', mode='full', local_url=ok_url, verify=True)
				self.assertTrue(loc_res['valid'], loc_res)
				self.assertTrue((m_root / 'generated/.htaccess').is_file() and (not (m_root / 'generated/code').exists()))
				self.assertTrue((m_root / 'pub/static/.htaccess').is_file() and (not (m_root / 'pub/static/frontend').exists()))
				rem_res = orch.deploy(env_name='remote', modules=('ngp/core',), env={})
				self.assertTrue(rem_res['valid'], rem_res)
				self.assertEqual(str(ws['ssh'].resolve()), calls[-1][0][0])
				self.assertIn('composer remove ngp/core', calls[-1][1] or '')
			finally:
				srv_ok.shutdown()
				srv_ok.server_close()
			busy_res = DeployOrchestrator(ws['proj'], runner_fn=_make_stub_runner([], rc=75, stderr='Remote deploy lock busy\n')).deploy(env_name='remote', modules=('ngp/core',), env={})
			self.assertTrue((not busy_res['valid']) and busy_res['retryable'])
	# @used-by :mod:`unittest`
	def test_07_cli_commands_registration_help_dry_run_and_exit_codes(self) -> None:
		from agent_tools.cli_registry import registered_commands
		from agent_tools.path_registry import tool_path
		cmds = registered_commands()
		for name in ('magento-deploy', 'magento-deploy-lease', 'magento-verify-local'):
			self.assertIn(name, cmds)
		self.assertTrue(str(tool_path('composer')).endswith('composer'))
		with tempfile.TemporaryDirectory() as td:
			ws = _init_magento_workspace(Path(td).resolve())
			st_p = _run_cli('magento-deploy-lease', str(ws['proj']), 'status')
			self.assertEqual(0, st_p.returncode, st_p.stderr)
			st_doc = json.loads(st_p.stdout)
			self.assertTrue(st_doc['valid'] and st_doc['leases']['local']['free'])
			loc_dry = _run_cli('magento-deploy', str(ws['proj']), '--env', 'local', '--dry-run', '--format', 'text')
			self.assertEqual(0, loc_dry.returncode, loc_dry.stderr)
			self.assertIn('dry_run=True', loc_dry.stdout)
			rem_dry = _run_cli('magento-deploy', str(ws['proj']), '--env', 'remote', '--module', 'ngp/core', '--dry-run')
			self.assertEqual(2, rem_dry.returncode, rem_dry.stdout)
			rem_doc = json.loads(rem_dry.stdout)
			self.assertTrue((not rem_doc['valid']) and any(('MISSING_LOCAL_VERIFY' in e for e in rem_doc['errors'])))
	# @used-by :mod:`unittest`
	def test_08_timeout_hold_lease_composer_modes_and_handler_coverage(self) -> None:
		from Df.Harness.Magento.DeployConfig import DeployConfig
		from Df.Harness.Magento.DeployOrchestrator import DeployOrchestrator
		from Df.Harness.Magento.DeployPlanBuilder import DeployPlanBuilder
		from Df.Harness.lib.cli_registry_handlers import dfh_exec_magento_deploy, dfh_exec_magento_deploy_lease, dfh_exec_magento_verify_local, dfh_format_magento_deploy
		with tempfile.TemporaryDirectory() as td:
			ws = _init_magento_workspace(Path(td).resolve())
			pb = DeployPlanBuilder(DeployConfig.load(ws['proj']))
			self.assertIn('composer update ngp/core --no-interaction', pb.build_remote(modules=(('ngp/core', '*'),), composer_mode='update')['remote_script'])
			self.assertIn('composer install --no-interaction', pb.build_remote(composer_mode='install')['remote_script'])
			self.assertTrue(any(('composer_update' == s['name'] for s in pb.build_local(modules=(('ngp/core', '*'),), composer_mode='update')['steps'])))
			self.assertTrue(any(('composer_install' == s['name'] for s in pb.build_local(composer_mode='install')['steps'])))
			srv_ok, ok_url = _start_probe_server(200, '<html>ok</html>')
			try:
				orch = DeployOrchestrator(ws['proj'], runner_fn=_make_stub_runner([]))
				held = orch.deploy(env_name='local', hold_lease=True, conversation_id='cid-hold', env={})
				self.assertTrue(held['valid'] and held['lease_held'])
				self.assertFalse(orch.status()['leases']['local']['free'])
				ver = dfh_exec_magento_verify_local(SimpleNamespace(project=ws['proj'], url=[ok_url], asset_url=[], evidence=[], http_timeout=10.0, owner=None, release_lease=True, conversation='cid-hold'))
				self.assertTrue(ver['valid'] and orch.status()['leases']['local']['free'])
				t_res = DeployOrchestrator(ws['proj'], runner_fn=_timeout_runner).deploy(env_name='remote', modules=('ngp/core',), env={})
				self.assertTrue((not t_res['valid']) and t_res['timed_out'] and t_res['retryable'] and t_res['maintenance_may_be_active'])
				self.assertTrue(orch.status()['leases']['remote']['free'])
				acq = dfh_exec_magento_deploy_lease(SimpleNamespace(project=ws['proj'], action='acquire', env='remote', ssh_target=None, remote_dir=None, owner='o1', wait=False, timeout=5.0, ttl=60.0, poll_interval=0.1, pid=None, force=False, conversation=None))
				rel = dfh_exec_magento_deploy_lease(SimpleNamespace(project=ws['proj'], action='release', env='remote', ssh_target=None, remote_dir=None, owner='o1', wait=False, timeout=5.0, ttl=60.0, poll_interval=0.1, pid=None, force=False, conversation=None))
				self.assertTrue(acq['acquired'] and rel['released'])
				d_res = dfh_exec_magento_deploy(SimpleNamespace(project=ws['proj'], env='local', mode='auto', module=[], composer_mode='auto', composer_arg=[], area=[], theme=[], locale=[], setup_upgrade=False, keep_generated=False, di_compile=False, skip_static=False, cache_flush=False, ssh_target=None, remote_dir=None, remote_script=None, local_url=ok_url, url=[], asset_url=[], verify=False, hold_lease=False, allow_replace_git_vendor=False, owner=None, no_wait=False, timeout=30.0, ttl=60.0, poll_interval=0.1, lock_wait_seconds=None, conversation=None, dry_run=True))
				self.assertIsNone(dfh_format_magento_deploy(d_res, SimpleNamespace(format='json')))
				self.assertIn('valid=True', dfh_format_magento_deploy(d_res, SimpleNamespace(format='text')) or '')
			finally:
				srv_ok.shutdown()
				srv_ok.server_close()
	# @used-by :mod:`unittest`
	def test_09_remediation_f1_f6_f7_quoting_setup_upgrade_and_nested_git_root(self) -> None:
		from Df.Harness.Magento.DeployConfig import DeployConfig
		from Df.Harness.Magento.DeployPlanBuilder import DeployPlanBuilder
		from Df.Harness.Magento.DeployStateStore import DeployStateStore
		self.assertEqual('.htaccess', DeployConfig.parse_safe_rel_path('./.htaccess'))
		for bad in ('a"b', 'a&b', 'a|b', '../x', '/abs'):
			with self.assertRaises(ValueError):
				DeployConfig.parse_safe_rel_path(bad)
		with self.assertRaises(ValueError):
			DeployConfig.parse_area('frontend;id')
		with tempfile.TemporaryDirectory() as td:
			ws = _init_magento_workspace(Path(td).resolve())
			c_cfg = DeployConfig.load(ws['proj'], remote_script='~/bin/ngp-deploy')
			c_plan = DeployPlanBuilder(c_cfg).build_remote(mode='upgrade', modules=(('ngp/core', '>=1.0 <2.0'),), composer_mode='reinstall', areas=('frontend',))
			self.assertIn('"$HOME"/bin/ngp-deploy', c_plan['ssh_argv'])
			self.assertIn("'ngp/core:>=1.0 <2.0'", c_plan['ssh_argv'])
			st_up = DeployPlanBuilder(DeployConfig.load(ws['proj'])).build_remote(mode='static', setup_upgrade=True)['remote_script']
			self.assertIn('php bin/magento setup:upgrade', st_up)
			self.assertIn("echo 'ERROR: Missing required static artifact:", st_up)
			sub_m = ws['m_root'] / 'sub/magento'
			sub_m.mkdir(parents=True)
			ov_p = ws['proj'] / '\ua616/paths.json'
			ov_data = json.loads(ov_p.read_text(encoding='utf-8'))
			ov_data['paths']['client_code_dir'] = sub_m.as_posix()
			ov_p.write_text(json.dumps(ov_data), encoding='utf-8')
			st_sub = DeployStateStore(DeployConfig.load(ws['proj'])).inspect_git_state()
			self.assertTrue(bool(st_sub['magento_head']))
	# @used-by :mod:`unittest`
	def test_10_remediation_f2_f3_f4_f5_holds_heartbeat_ambiguous_turns_and_toctou(self) -> None:
		from Df.Harness.Magento.DeployConfig import DeployConfig
		from Df.Harness.Magento.DeployGuard import DeployGuard
		from Df.Harness.Magento.DeployOrchestrator import DeployOrchestrator
		from Df.Harness.Magento.DeployStateStore import DeployStateStore
		with tempfile.TemporaryDirectory() as td:
			ws = _init_magento_workspace(Path(td).resolve())
			cfg = DeployConfig.load(ws['proj'])
			store, orch = (DeployStateStore(cfg), DeployOrchestrator(ws['proj'], runner_fn=_make_stub_runner([])))
			self.assertTrue(any(('HOLD_LEASE_IDENTITY_REQUIRED' in e for e in orch.deploy(env_name='local', hold_lease=True, env={})['errors'])))
			self.assertTrue(orch.deploy(env_name='local', hold_lease=True, conversation_id='cid-self', env={})['lease_held'])
			self.assertTrue(any(('LOCAL_SELF_HOLD_ACTIVE' in e for e in orch.deploy(env_name='local', conversation_id='cid-self', env={})['errors'])))
			self.assertTrue(orch.lease_action('release', env_name='local', conversation_id='cid-self', env={})['released'])
			self.assertTrue(any(('LEASE_OWNER_REQUIRED' in e for e in orch.lease_action('acquire', env_name='remote', env={})['errors'])))
			self.assertTrue(orch.lease_action('acquire', env_name='remote', conversation_id='cid-r', env={})['acquired'])
			self.assertFalse(orch.lease_action('release', env_name='remote', owner='wrong-o', env={})['valid'])
			self.assertTrue(orch.lease_action('release', env_name='remote', conversation_id='cid-r', env={})['released'])
			store.acquire_lease('local', owner='explicit-o', wait=False, ttl=60.0)
			srv, ok_url = _start_probe_server(200, '<html>ok</html>')
			try:
				ver = orch.verify_local(urls=(ok_url,), owner='explicit-o', release_lease=True, conversation_id='cid-other')
				self.assertTrue(ver['valid'] and store.lease_status('local')['free'])
			finally:
				srv.shutdown()
				srv.server_close()
			_seed_turn(ws['proj'], 'cid-a', 't-a', code_writes=0)
			_seed_turn(ws['proj'], 'cid-b', 't-b', code_writes=1)
			self.assertTrue(any(('READ_ONLY_TURN_AMBIGUOUS' in e for e in DeployGuard(cfg, store).check_remote(env={})['errors'])))
			calls: list[tuple[list[str], str | None]] = []
			store.acquire_lease('remote', owner='other-rem', wait=False, ttl=60.0)
			# @used-by :meth:`MagentoDeployOrchestratorTests.test_10_remediation_f2_f3_f4_f5_holds_heartbeat_ambiguous_turns_and_toctou()`
			def _dirty_and_release() -> None:
				(ws['core_mod'] / 'race.php').write_text('<?php\n', encoding='utf-8')
				store.release_lease('remote', owner='other-rem')
			threading.Timer(0.15, _dirty_and_release).start()
			toctou = DeployOrchestrator(ws['proj'], runner_fn=_make_stub_runner(calls)).deploy(env_name='remote', modules=('ngp/core',), conversation_id='cid-b', env={'ANTIGRAVITY_CONVERSATION_ID': 'cid-b'}, poll_interval=0.05, timeout=5.0)
			self.assertTrue((not toctou['valid']) and (0 == len(calls)) and any(('DIRTY_WORKING_TREE' in e for e in toctou['errors'])))
			(ws['core_mod'] / 'race.php').unlink()
			# @used-by :meth:`MagentoDeployOrchestratorTests.test_10_remediation_f2_f3_f4_f5_holds_heartbeat_ambiguous_turns_and_toctou()`
			def _steal_lease(_argv: list[str], *, cwd: Path | None=None, input_text: str | None=None, timeout: float=60.0):
				store.release_lease('local', force=True)
				store.acquire_lease('local', owner='intruder', wait=False, ttl=60.0)
				return SimpleNamespace(returncode=0, stdout='ok\n', stderr='')
			lost = DeployOrchestrator(ws['proj'], runner_fn=_steal_lease).deploy(env_name='local', mode='full', env={})
			self.assertTrue((not lost['valid']) and any(('LOCAL_LEASE_LOST' in e for e in lost['errors'])))
			store.release_lease('local', owner='intruder')
	# @used-by :mod:`unittest`
	def test_11_force_release_with_active_conversation_and_no_hold(self) -> None:
		from Df.Harness.Magento.DeployConfig import DeployConfig
		from Df.Harness.Magento.DeployOrchestrator import DeployOrchestrator
		from Df.Harness.Magento.DeployStateStore import DeployStateStore
		with tempfile.TemporaryDirectory() as td:
			ws = _init_magento_workspace(Path(td).resolve())
			store = DeployStateStore(DeployConfig.load(ws['proj']))
			orch = DeployOrchestrator(ws['proj'], runner_fn=_make_stub_runner([]))
			store.acquire_lease('remote', owner='stuck-ext', wait=False, ttl=60.0)
			rel = orch.lease_action('release', env_name='remote', conversation_id='cid-any', force=True, env={})
			self.assertTrue(rel['valid'] and rel['released'] and store.lease_status('remote')['free'])
	# @used-by :mod:`unittest`
	def test_12_r2_f1_guard_fail_closed_duplicate_cid_unmatched_cid_and_codex_unavailable(self) -> None:
		from Df.Harness.Magento.DeployConfig import DeployConfig
		from Df.Harness.Magento.DeployGuard import DeployGuard
		from Df.Harness.Magento.DeployOrchestrator import DeployOrchestrator
		from Df.Harness.Magento.DeployStateStore import DeployStateStore
		with tempfile.TemporaryDirectory() as td:
			ws = _init_magento_workspace(Path(td).resolve())
			cfg = DeployConfig.load(ws['proj'])
			store, guard = (DeployStateStore(cfg), DeployGuard(cfg, DeployStateStore(cfg)))
			srv, ok_url = _start_probe_server(200, '<html>ok</html>')
			try:
				self.assertTrue(DeployOrchestrator(ws['proj']).verify_local(urls=(ok_url,))['valid'])
			finally:
				srv.shutdown()
				srv.server_close()
			_seed_turn(ws['proj'], 'cid-dup', 't-dup-1', code_writes=1)
			_seed_turn(ws['proj'], 'cid-dup', 't-dup-2', code_writes=0)
			dup_res = guard.check_remote(conversation_id='cid-dup', env={})
			self.assertTrue((not dup_res['valid']) and any(('READ_ONLY_TURN_AMBIGUOUS' in e for e in dup_res['errors'])))
			(ws['proj'] / '\ua616/data/turns/t-dup-2.json').unlink()
			unmatched = guard.check_remote(conversation_id='cid-other', env={})
			self.assertTrue((not unmatched['valid']) and any(('READ_ONLY_TURN_AMBIGUOUS' in e for e in unmatched['errors'])))
			self.assertTrue(guard.check_remote(conversation_id='cid-dup', env={})['valid'])
			(ws['proj'] / '\ua616/data/turns/t-dup-1.json').unlink()
			tdir = ws['proj'] / '\ua616/data/turns'
			(tdir / 't-cx.json').write_text(json.dumps({'key': 't-cx', 'status': 'open', 'platform': 'codex', 'conversation_id': 'cid-cx'}), encoding='utf-8')
			(tdir / 't-cx-budget.json').write_text(json.dumps({'tracked_code_write_count': 0, 'production_write_count': 0}), encoding='utf-8')
			cx_res = guard.check_remote(conversation_id='cid-cx', env={'CODEX_HOME': str(Path(td) / 'missing-codex-home'), 'CODEX_THREAD_ID': 'cid-cx'})
			self.assertTrue((not cx_res['valid']) and any(('READ_ONLY_TURN' in e for e in cx_res['errors'])))
	# @used-by :mod:`unittest`
	def test_13_r2_f2_f3_f4_remote_self_hold_verify_release_errors_and_keyed_stale_holds(self) -> None:
		from Df.Harness.Magento.DeployConfig import DeployConfig
		from Df.Harness.Magento.DeployOrchestrator import DeployOrchestrator
		from Df.Harness.Magento.DeployStateStore import DeployStateStore
		with tempfile.TemporaryDirectory() as td:
			ws = _init_magento_workspace(Path(td).resolve())
			store = DeployStateStore(DeployConfig.load(ws['proj']))
			calls: list[tuple[list[str], str | None]] = []
			orch = DeployOrchestrator(ws['proj'], runner_fn=_make_stub_runner(calls))
			srv, ok_url = _start_probe_server(200, '<html>ok</html>')
			try:
				store.acquire_lease('local', owner='owner-a', wait=False, ttl=60.0)
				bad_own = orch.verify_local(urls=(ok_url,), owner='wrong-o', release_lease=True, env={})
				self.assertTrue((not bad_own['valid']) and 2 == bad_own['exit_code'] and any(('LEASE_OWNER_MISMATCH' in e for e in bad_own['errors'])))
				no_id = orch.verify_local(urls=(ok_url,), release_lease=True, env={})
				self.assertTrue((not no_id['valid']) and 2 == no_id['exit_code'] and any(('LEASE_OWNER_REQUIRED' in e for e in no_id['errors'])))
				ok_rel = orch.verify_local(urls=(ok_url,), owner='owner-a', release_lease=True, env={})
				self.assertTrue(ok_rel['valid'] and 0 == ok_rel['exit_code'] and store.lease_status('local')['free'])
			finally:
				srv.shutdown()
				srv.server_close()
			self.assertTrue(orch.lease_action('acquire', env_name='remote', conversation_id='cid-rem', env={})['acquired'])
			self_rem = orch.deploy(env_name='remote', modules=('ngp/core',), conversation_id='cid-rem', env={})
			self.assertTrue((not self_rem['valid']) and (0 == len(calls)) and any(('REMOTE_SELF_HOLD_ACTIVE' in e for e in self_rem['errors'])))
			self.assertTrue(store.release_lease('remote', force=True)['released'])
			self.assertTrue(store.release_hold('remote', 'cid-other')['valid'])
			store.record_hold('local', 'cid-stale', 'dead-owner')
			self.assertTrue(store.release_hold('local', 'cid-other')['valid'])
			orch_a = DeployOrchestrator(ws['proj'], ssh_target='u@host-a', remote_dir='/a')
			orch_b = DeployOrchestrator(ws['proj'], ssh_target='u@host-b', remote_dir='/b')
			self.assertTrue(orch_a.lease_action('acquire', env_name='remote', conversation_id='cid-a', env={})['acquired'])
			self.assertTrue(orch_b.lease_action('acquire', env_name='remote', conversation_id='cid-b', env={})['acquired'])
			self.assertTrue(DeployStateStore(DeployConfig.load(ws['proj'], ssh_target='u@host-a', remote_dir='/a')).is_same_conversation_hold('remote', 'cid-a'))
			self.assertTrue(DeployStateStore(DeployConfig.load(ws['proj'], ssh_target='u@host-b', remote_dir='/b')).is_same_conversation_hold('remote', 'cid-b'))
			self.assertTrue(orch_a.lease_action('release', env_name='remote', conversation_id='cid-a', env={})['released'])
			self.assertTrue(orch_b.lease_action('release', env_name='remote', conversation_id='cid-b', env={})['released'])
	# @used-by :mod:`unittest`
	def test_14_r3_f1_codex_live_rollout_scan_allows_writes_and_blocks_readonly(self) -> None:
		from Df.Harness.Magento.DeployConfig import DeployConfig
		from Df.Harness.Magento.DeployGuard import DeployGuard
		from Df.Harness.Magento.DeployOrchestrator import DeployOrchestrator
		from Df.Harness.Magento.DeployStateStore import DeployStateStore
		import sqlite3
		# @used-by :meth:`MagentoDeployOrchestratorTests.test_14_r3_f1_codex_live_rollout_scan_allows_writes_and_blocks_readonly()`
		def _write_codex(home: Path, proj: Path, cid: str, with_edit: bool) -> None:
			sdir = home / 'sessions/2026/12/17'
			sdir.mkdir(parents=True, exist_ok=True)
			rows = [{'payload': {'cwd': proj.as_posix(), 'id': cid}, 'timestamp': '2026-12-17T10:00:00Z', 'type': 'session_meta'}, {'payload': {'turn_id': 'cx-1', 'type': 'task_started'}, 'timestamp': '2026-12-17T10:00:01Z', 'type': 'event_msg'}, {'payload': {'content': [{'text': 'Deploy fix', 'type': 'input_text'}], 'role': 'user', 'type': 'message'}, 'timestamp': '2026-12-17T10:00:02Z', 'type': 'response_item'}]
			if with_edit:
				rows.append({'payload': {'call_id': 'c1', 'input': '*** Begin Patch\n*** Update File: app/code/Ngp/Core/Fix.php\n@@\n+<?php\n*** End Patch\n', 'name': 'apply_patch', 'type': 'custom_tool_call'}, 'timestamp': '2026-12-17T10:00:03Z', 'type': 'response_item'})
			rollout = sdir / f'rollout-2026-12-17T10-00-00-{cid}.jsonl'
			rollout.write_text('\n'.join((json.dumps(r) for r in rows)) + '\n', encoding='utf-8')
			conn = sqlite3.connect(home / 'state_5.sqlite')
			try:
				conn.execute('CREATE TABLE IF NOT EXISTS threads (id TEXT PRIMARY KEY, rollout_path TEXT, cwd TEXT)')
				conn.execute('INSERT OR REPLACE INTO threads VALUES (?,?,?)', (cid, str(rollout), proj.as_posix()))
				conn.commit()
			finally:
				conn.close()
		with tempfile.TemporaryDirectory() as td:
			ws = _init_magento_workspace(Path(td).resolve())
			cfg = DeployConfig.load(ws['proj'])
			guard = DeployGuard(cfg, DeployStateStore(cfg))
			srv, ok_url = _start_probe_server(200, '<html>ok</html>')
			try:
				self.assertTrue(DeployOrchestrator(ws['proj']).verify_local(urls=(ok_url,))['valid'])
			finally:
				srv.shutdown()
				srv.server_close()
			tdir = ws['proj'] / '\ua616/data/turns'
			tdir.mkdir(parents=True, exist_ok=True)
			cid = '11111111-2222-4333-8444-555555555555'
			(tdir / 't-cx.json').write_text(json.dumps({'key': 't-cx', 'status': 'open', 'platform': 'codex', 'conversation_id': cid}), encoding='utf-8')
			(tdir / 't-cx-budget.json').write_text(json.dumps({'tracked_code_write_count': 0, 'production_write_count': 0}), encoding='utf-8')
			cx_home = Path(td).resolve() / 'codex_home'
			cx_env = {'CODEX_HOME': str(cx_home), 'CODEX_THREAD_ID': cid}
			_write_codex(cx_home, ws['proj'], cid, with_edit=False)
			ro_res = guard.check_remote(conversation_id=cid, env=cx_env)
			self.assertTrue((not ro_res['valid']) and any(('READ_ONLY_TURN' in e for e in ro_res['errors'])), ro_res)
			_write_codex(cx_home, ws['proj'], cid, with_edit=True)
			ok_res = guard.check_remote(conversation_id=cid, env=cx_env)
			self.assertTrue(ok_res['valid'], ok_res)
	# @used-by :mod:`unittest`
	def test_15_default_runner_executes_real_local_and_remote_stdin_subprocesses(self) -> None:
		from Df.Harness.Magento.DeployOrchestrator import DeployOrchestrator
		with tempfile.TemporaryDirectory() as td:
			ws = _init_magento_workspace(Path(td).resolve())
			(ws['m_root'] / 'bin/magento').write_text('import sys; print("OK:" + " ".join(sys.argv[1:]))\n', encoding='utf-8')
			_git(ws['m_root'], 'add', 'bin/magento')
			_git(ws['m_root'], 'commit', '-m', 'python bin/magento stub')
			p_ov = ws['proj'] / '\ua616/paths.json'
			ov = json.loads(p_ov.read_text(encoding='utf-8'))
			ov['tools']['php'] = Path(sys.executable).as_posix()
			ov['tools']['ssh'] = Path(sys.executable).as_posix()
			p_ov.write_text(json.dumps(ov), encoding='utf-8')
			cfg_p = ws['proj'] / '\ua616/magento-deploy.json'
			cfg_d = json.loads(cfg_p.read_text(encoding='utf-8'))
			cfg_d['remote']['ssh_options'] = ['-c', 'import sys; sys.stdout.write(sys.stdin.read())']
			cfg_p.write_text(json.dumps(cfg_d), encoding='utf-8')
			srv, ok_url = _start_probe_server(200, '<html><body>Real Runner OK</body></html>')
			try:
				orch = DeployOrchestrator(ws['proj'])
				loc = orch.deploy(env_name='local', mode='static', local_url=ok_url, verify=True, env={})
				self.assertTrue(loc['valid'], loc)
				self.assertTrue(any(('OK:setup:static-content:deploy' in str(s.get('stdout_tail') or '') for s in loc['steps'])))
				rem = orch.deploy(env_name='remote', modules=('ngp/core',), env={})
				self.assertTrue(rem['valid'], rem)
				self.assertIn('php bin/magento maintenance:enable', rem['stdout_tail'])
				self.assertIn('composer remove ngp/core', rem['stdout_tail'])
			finally:
				srv.shutdown()
				srv.server_close()
if '__main__' == __name__:
	unittest.main()
