# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import MagicMock, patch
from Df.Harness.Deploy.AbstractDeployOrchestrator import AbstractDeployOrchestrator
from Df.Harness.Deploy.DeployReceiptStore import DeployReceiptStore
# 2026-12-27
# "Encapsulate deploy options in Value Objects with per-path env config gating":
# https://github.com/dmitry-ai/harness/issues/1092
from Df.Harness.Deploy.DeployRunOptions import DeployRunOptions
from Df.Harness.Deploy.DualEnvironmentLease import DualEnvironmentLease
from Df.Harness.Deploy.EdgeCachePurger import EdgeCachePurger
from Df.Harness.Deploy.EnvironmentRegistry import EnvironmentRegistry
from Df.Harness.Deploy.PayloadWorkspace import PayloadWorkspace
from Df.Harness.Deploy.SshPosixTransport import SshPosixTransport
from Df.Harness.Deploy.StorefrontVerifier import StorefrontVerifier
# 2026-12-30 "Pre-warm CodeSizeChecker with shared temp root in T21":
# https://github.com/dmitry-ai/harness/issues/1294
import atexit
import json
import os
import shutil
import tempfile
import unittest
# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
class T7(unittest.TestCase):
	# 2026-12-30 "Pre-warm CodeSizeChecker with shared temp root in T21":
	# https://github.com/dmitry-ai/harness/issues/1294
	_ROOT = Path(tempfile.mkdtemp(prefix='t7_')).resolve()
	_ROOT_CLEAN = atexit.register(shutil.rmtree, _ROOT, True)
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		# 2026-12-30 "Pre-warm CodeSizeChecker with shared temp root in T21":
		# https://github.com/dmitry-ai/harness/issues/1294
		root, _ = self._seed_project(T7._dir('t1'))
		reg = EnvironmentRegistry.load(root)
		self.assertEqual(('local', 'production', 'staging'), reg.env_names())
		self.assertEqual(('local', 'staging'), reg.upstream_chain('production'))
		bad_cyc = {'environments': {'a': {'kind': 'remote', 'requires_receipt_from': ['b'], 'root_dir': '/x'}, 'b': {'kind': 'remote', 'requires_receipt_from': ['a'], 'root_dir': '/x'}}, 'schema_version': 1}
		(root / '\ua616/environments.json').write_text(json.dumps(bad_cyc), encoding='utf-8')
		with self.assertRaises(ValueError):
			EnvironmentRegistry.load(root)
		bad_esc = {'environments': {'p': {'confinement_prefix': '/srv/site1', 'kind': 'remote', 'root_dir': '/srv/site2/html'}}, 'schema_version': 1}
		(root / '\ua616/environments.json').write_text(json.dumps(bad_esc), encoding='utf-8')
		with self.assertRaises(ValueError):
			EnvironmentRegistry.load(root)
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		# 2026-12-30 "Pre-warm CodeSizeChecker with shared temp root in T21":
		# https://github.com/dmitry-ai/harness/issues/1294
		store = DeployReceiptStore(T7._dir('t2') / 'receipts')
		heads = {'core': 'a' * 40, 'store': 'b' * 40}
		ng = {'pub/media/logo.png': 'c' * 64}
		rec = store.save('local', repo_heads=heads, non_git_digests=ng, valid=True, checks=[{'ok': True}])
		self.assertTrue(rec['valid'])
		ok, reason = store.verify('local', repo_heads=heads, non_git_digests=ng)
		self.assertEqual((True, 'matched'), (ok, reason))
		ok2, _ = store.verify('local', repo_heads={'core': 'f' * 40, 'store': 'b' * 40}, non_git_digests=ng)
		self.assertFalse(ok2)
		dag_bad = store.verify_upstreams(('local', 'staging'), repo_heads=heads, non_git_digests=ng)
		self.assertFalse(dag_bad['valid'])
		self.assertTrue(any(('staging' in e for e in dag_bad['errors'])))
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		# 2026-12-30 "Pre-warm CodeSizeChecker with shared temp root in T21":
		# https://github.com/dmitry-ai/harness/issues/1294
		leases = DualEnvironmentLease(T7._dir('t3') / 'leases')
		loc = leases.acquire('local', owner='o1', wait=False)
		rem = leases.acquire('production', owner='o2', wait=False)
		self.assertTrue(loc['acquired'] and rem['acquired'])
		q = leases.quarantine('production', owner='o2', reason='SSH timeout after 180s')
		self.assertEqual('QUARANTINED', q['state'])
		blocked = leases.acquire('production', owner='o3', wait=False)
		self.assertFalse(blocked['acquired'])
		self.assertTrue(blocked['quarantined'])
		rel_blocked = leases.release('production', owner='o2', force=False)
		self.assertFalse(rel_blocked['valid'])
		cleared = leases.clear_quarantine('production', reason='Verified remote worker exited', force=True)
		self.assertTrue(cleared['valid'])
		self.assertTrue(leases.acquire('production', owner='o3', wait=False)['acquired'])
		self.assertTrue(leases.release('local', owner='o1')['valid'])
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		# 2026-12-30 "Pre-warm CodeSizeChecker with shared temp root in T21":
		# https://github.com/dmitry-ai/harness/issues/1294
		root, pdir = self._seed_project(T7._dir('t4'))
		(pdir / 'files/img.png').write_bytes(b'\x89PNG\r\n\x1a\n\x00\x01')
		ws = PayloadWorkspace.load(root, pdir)
		self.assertEqual(('a.txt', 'img.png'), ws.upload_paths)
		self.assertEqual(('obsolete.txt',), ws.delete_paths)
		self.assertEqual(b'new-a\n', ws.read_upload_bytes('a.txt'))
		self.assertEqual(b'\x89PNG\r\n\x1a\n\x00\x01', ws.read_upload_bytes('img.png'))
		ws.save_rollback_blob('r1', 'a.txt', b'orig\n', existed=True)
		ws.save_rollback_blob('r1', 'new_only.txt', b'', existed=False)
		rb_dir = ws.build_rollback_payload('r1', root / 'rb-stage')
		rb_ws = PayloadWorkspace.load(root, rb_dir)
		self.assertEqual(('a.txt',), rb_ws.upload_paths)
		self.assertEqual(('new_only.txt',), rb_ws.delete_paths)
		(pdir / 'delete.json').write_text('["../escape.txt"]', encoding='utf-8')
		with self.assertRaises(ValueError):
			PayloadWorkspace.load(root, pdir)
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		seen: list[tuple[list[str], str | None]] = []
		fake_run = lambda argv, **_kw: (seen.append((list(argv), _kw.get('input_text'))) or SimpleNamespace(returncode=0, stdout='ok\n', stderr=''))
		tr = SshPosixTransport(ssh_exe=Path('C:/tools/cygwin/bin/ssh.exe'), runner_fn=fake_run)
		self.assertEqual('/srv/app/html/a.php', SshPosixTransport.assert_confined('/srv/app/html/a.php', '/srv/app'))
		with self.assertRaises(ValueError):
			SshPosixTransport.assert_confined('/srv/other/a.php', '/srv/app')
		res = tr.run_script('u@h', 'echo hi\r\n', confinement_prefix='/srv/app', deploy_key='~/.ssh/ngp_key')
		self.assertTrue(res['ok'])
		self.assertNotIn('\r', str(seen[0][1]))
		self.assertIn('GIT_SSH_COMMAND=', str(seen[0][1]))
		sw = tr.build_atomic_switch_script('/srv/app/html', '/srv/app', {'a.txt': b'hello\n'}, ('old.txt',), run_id='r9')
		self.assertIn('mv -f', sw)
		self.assertIn('rm -f', sw)
		fl = SshPosixTransport.wrap_flock_script('/tmp/d.lock', 'echo ok', wait_seconds=30)
		self.assertIn('flock -w 30', fl)
		tr_to = SshPosixTransport(ssh_exe=Path('C:/tools/cygwin/bin/ssh.exe'), runner_fn=lambda *_a, **_kw: (_ for _ in ()).throw(TimeoutError('ssh hung')))
		self.assertTrue(tr_to.run_script('u@h', 'echo x')['timed_out'])
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		probes = {'https://ok/': (200, '<html>ok</html>'), 'https://php/': (200, 'Fatal error: boom'), 'https://empty/font.woff2': (200, '')}
		v = StorefrontVerifier(probe_fn=lambda u, _t: StorefrontVerifier.evaluate_response(u, probes[u][0], probes[u][1].encode('utf-8')))
		self.assertTrue(v.verify(('https://ok/',))['valid'])
		self.assertFalse(v.verify(('https://php/',))['valid'])
		self.assertFalse(v.verify(('https://empty/font.woff2',))['valid'])
		calls: list[str] = []
		# 2026-12-26 "Harden detached maintenance deployment and non-blocking cache warming": https://github.com/dmitry-ai/harness/issues/972
		purger = EdgeCachePurger(http_fn=lambda url, **_kw: (calls.append(url) or (200, '{"status":1,"messages":["Cache cleared"]}' if 'sucuri' in url else '{"success":true}')), command_fn=lambda cmd: (calls.append(cmd) or {'ok': True}))
		env_bk = {k: os.environ.get(k) for k in ('TEST_SUCURI_K', 'TEST_SUCURI_S', 'TEST_CF_TOK')}
		os.environ.update({'TEST_CF_TOK': 'tok1', 'TEST_SUCURI_K': 'k1', 'TEST_SUCURI_S': 's1'})
		try:
			r_suc = purger.purge({'api_key_env': 'TEST_SUCURI_K', 'api_secret_env': 'TEST_SUCURI_S', 'provider': 'sucuri_waf'})
			r_cf = purger.purge({'api_token_env': 'TEST_CF_TOK', 'provider': 'cloudflare', 'zone_id': 'z9'}, post_deploy_commands=('bin/magento cache:flush',))
		finally:
			for k, val in env_bk.items():
				os.environ.pop(k, None) if None is val else os.environ.__setitem__(k, val)
		self.assertTrue(r_suc['ok'] and r_cf['ok'])
		self.assertEqual(3, len(calls))
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		# 2026-12-30 "Pre-warm CodeSizeChecker with shared temp root in T21":
		# https://github.com/dmitry-ai/harness/issues/1294
		root, pdir = self._seed_project(T7._dir('t7'))
		heads = {'store': '1' * 40}
		orch = self._make_orchestrator(root, exec_res={'exit_code': 0, 'ok': True, 'timed_out': False})
		# 2026-12-27
		# "Encapsulate deploy options in Value Objects with per-path env config gating":
		# https://github.com/dmitry-ai/harness/issues/1092
		blocked = orch.deploy('staging', payload_dir=pdir, repo_heads=heads, options=DeployRunOptions(owner='o1'))
		self.assertFalse(blocked['valid'])
		self.assertTrue(any(('local' in e for e in blocked['errors'])))
		orch.receipts.save('local', repo_heads=heads, payload_sha256=PayloadWorkspace.load(root, pdir).payload_sha256(), valid=True, checks=[{'ok': True}])
		ok_res = orch.deploy('staging', payload_dir=pdir, repo_heads=heads, options=DeployRunOptions(owner='o1'))
		self.assertTrue(ok_res['valid'])
		self.assertTrue(orch.leases.status('staging')['free'])
		self.assertTrue(orch.receipts.verify('staging', repo_heads=heads)[0])
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		# 2026-12-30 "Pre-warm CodeSizeChecker with shared temp root in T21":
		# https://github.com/dmitry-ai/harness/issues/1294
		root, pdir = self._seed_project(T7._dir('t8'))
		heads = {'store': '2' * 40}
		orch_to = self._make_orchestrator(root, exec_res={'exit_code': 124, 'ok': False, 'stderr': 'ssh timeout', 'timed_out': True})
		orch_to.receipts.save('local', repo_heads=heads, payload_sha256=PayloadWorkspace.load(root, pdir).payload_sha256(), valid=True, checks=[{'ok': True}])
		# 2026-12-27
		# "Encapsulate deploy options in Value Objects with per-path env config gating":
		# https://github.com/dmitry-ai/harness/issues/1092
		res_to = orch_to.deploy('staging', payload_dir=pdir, repo_heads=heads, options=DeployRunOptions(owner='o1'))
		self.assertFalse(res_to['valid'])
		self.assertTrue(res_to['quarantined'])
		self.assertTrue(orch_to.leases.status('staging')['quarantined'])
		orch_to.leases.clear_quarantine('staging', reason='cleared', force=True)
		rbs: list[str] = []
		orch_rb = self._make_orchestrator(root, exec_res={'exit_code': 0, 'ok': True, 'timed_out': False}, probe_ok=False, rollbacks=rbs)
		res_rb = orch_rb.deploy('staging', payload_dir=pdir, repo_heads=heads, options=DeployRunOptions(owner='o2'))
		self.assertFalse(res_rb['valid'])
		self.assertEqual(1, len(rbs))
		self.assertFalse(orch_rb.leases.status('staging')['quarantined'])
		self.assertTrue(orch_rb.leases.status('staging')['free'])
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		# 2026-12-30 "Pre-warm CodeSizeChecker with shared temp root in T21":
		# https://github.com/dmitry-ai/harness/issues/1294
		root, pdir = self._seed_project(T7._dir('t9'))
		envs = json.loads((root / '\ua616/environments.json').read_text(encoding='utf-8'))
		envs['environments']['local']['store_domain'] = 'loc.test'
		envs['environments']['staging']['post_deploy_commands'] = ['echo warmed']
		(root / '\ua616/environments.json').write_text(json.dumps(envs), encoding='utf-8')
		reg = EnvironmentRegistry.load(root)
		self.assertEqual('loc.test', reg.get('local')['extra']['store_domain'])
		heads, ssh_cmds = ({'store': '9' * 40}, [])
		tr_fn = lambda _a, **_kw: (ssh_cmds.append(str(_kw.get('input_text') or '')) or SimpleNamespace(returncode=0, stdout='ok', stderr=''))
		orch = self._make_orchestrator(root, exec_res={'exit_code': 0, 'ok': True, 'timed_out': False}, tr_runner=tr_fn)
		p_sha = PayloadWorkspace.load(root, pdir).payload_sha256()
		orch.receipts.save('local', repo_heads=heads, payload_sha256='stale-payload', valid=True, checks=[{'ok': True}])
		self.assertFalse(orch.deploy('staging', payload_dir=pdir, repo_heads=heads)['valid'])
		orch.receipts.save('local', repo_heads=heads, payload_sha256=p_sha, valid=True, checks=[{'ok': True}])
		ok_res = orch.deploy('staging', payload_dir=pdir, repo_heads=heads)
		self.assertTrue(ok_res['valid'] and any(('echo warmed' in c for c in ssh_cmds)))
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		# 2026-12-30 "Pre-warm CodeSizeChecker with shared temp root in T21":
		# https://github.com/dmitry-ai/harness/issues/1294
		root, pdir = self._seed_project(T7._dir('t10'))
		envs = json.loads((root / '\ua616/environments.json').read_text(encoding='utf-8'))
		envs['environments']['staging']['url'] = ''
		envs['environments']['staging']['verify_urls'] = []
		(root / '\ua616/environments.json').write_text(json.dumps(envs), encoding='utf-8')
		heads, p_sha = ({'store': 'a' * 40}, PayloadWorkspace.load(root, pdir).payload_sha256())
		orch = self._make_orchestrator(root, exec_res={'exit_code': 0, 'ok': True, 'timed_out': False}, rb_res={'ok': False, 'timed_out': True})
		orch.receipts.save('local', repo_heads=heads, payload_sha256=p_sha, valid=True, checks=[{'ok': True}])
		res = orch.deploy('staging', payload_dir=pdir, repo_heads=heads)
		self.assertFalse(res['valid'])
		self.assertTrue(any(('MISSING_VERIFY_URLS' in e for e in res['errors'])))
		self.assertTrue(res['quarantined'] and orch.leases.status('staging', env_kind='remote')['quarantined'])
		self.assertFalse(orch.leases.release('staging', force=True, env_kind='remote')['valid'])
		self.assertTrue(orch.leases.acquire('staging', owner='w', env_kind='remote', wait=True, timeout=0.01, poll_interval=0.005)['quarantined'])
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :mod:`unittest`
	def t11(self) -> None:
		with self.assertRaises(ValueError):
			SshPosixTransport.assert_confined('/srv/app', '/')
		for bad_rel in ('../sibling/x', '/srv/app/sibling/x', '.'):
			with self.assertRaises(ValueError):
				SshPosixTransport.assert_relative_target('/srv/app/html', bad_rel, '/srv/app')
		sw = SshPosixTransport.build_atomic_switch_script('/srv/app/html', '/srv/app', {'a.txt': b'x'}, (), run_id='r11')
		self.assertIn('trap _df_cleanup EXIT', sw)
		# 2026-12-30 "Pre-warm CodeSizeChecker with shared temp root in T21":
		# https://github.com/dmitry-ai/harness/issues/1294
		root = T7._dir('t11')
		(root / '\ua616').mkdir(exist_ok=True)
		for bad in ({'p': {'confinement_prefix': '/', 'kind': 'remote', 'root_dir': '/srv/a'}}, {'p': {'kind': 'remote', 'root_dir': ''}}):
			(root / '\ua616/environments.json').write_text(json.dumps({'environments': bad, 'schema_version': 1}), encoding='utf-8')
			with self.assertRaises(ValueError):
				EnvironmentRegistry.load(root)
		with self.assertRaises(ValueError):
			DualEnvironmentLease(root / 'leases').acquire('../bad', owner='x')
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :mod:`unittest`
	def t12(self) -> None:
		for bad_c in ('//', '///'):
			with self.assertRaises(ValueError):
				SshPosixTransport.assert_confined('/etc/passwd', bad_c)
		for bad_rel in ('a//b', 'a/b/'):
			with self.assertRaises(ValueError):
				PayloadWorkspace.normalize_rel_path(bad_rel)
		sw = SshPosixTransport.build_atomic_switch_script('/srv/app/html', '/srv/app', {'a.txt': b'x'}, (), run_id='r12')
		self.assertTrue(sw.startswith('(\n') and sw.endswith('\n)\n'))
		self.assertIn('(\necho ok\n)', SshPosixTransport.wrap_flock_script('/tmp/l.lock', 'echo ok', cleanup_trap='rm -f x'))
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :mod:`unittest`
	def t13(self) -> None:
		# 2026-12-30 "Pre-warm CodeSizeChecker with shared temp root in T21":
		# https://github.com/dmitry-ai/harness/issues/1294
		root, pdir = self._seed_project(T7._dir('t13'))
		envs = json.loads((root / '\ua616/environments.json').read_text(encoding='utf-8'))
		envs['environments']['staging']['post_deploy_commands'] = ['cmd1', 'cmd2']
		(root / '\ua616/environments.json').write_text(json.dumps(envs), encoding='utf-8')
		seen, rbs = ([], [])
		tr_to = lambda _a, **_kw: (seen.append(str(_kw.get('input_text') or '')) or (_ for _ in ()).throw(TimeoutError('hung')))
		orch = self._make_orchestrator(root, exec_res={'exit_code': 0, 'ok': True, 'timed_out': False}, rollbacks=rbs, tr_runner=tr_to)
		heads, p_sha = ({'store': 'c' * 40}, PayloadWorkspace.load(root, pdir).payload_sha256())
		orch.receipts.save('local', repo_heads=heads, payload_sha256=p_sha, valid=True, checks=[{'ok': True}])
		res = orch.deploy('staging', payload_dir=pdir, repo_heads=heads)
		self.assertTrue(res['quarantined'] and 1 == len(seen) and 0 == len(rbs))
		envs['environments']['staging']['confinement_prefix'] = '//'
		(root / '\ua616/environments.json').write_text(json.dumps(envs), encoding='utf-8')
		with self.assertRaises(ValueError):
			EnvironmentRegistry.load(root)
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :mod:`unittest`
	def t14(self) -> None:
		# 2026-12-30 "Pre-warm CodeSizeChecker with shared temp root in T21":
		# https://github.com/dmitry-ai/harness/issues/1294
		root, _ = self._seed_project(T7._dir('t14'))
		reg = EnvironmentRegistry.load(root)
		self.assertTrue(reg.config_path.is_file() and 'staging' in reg.all_environments())
		self.assertEqual(('staging',), reg.direct_upstreams('production'))
		self.assertEqual(root.as_posix(), reg.to_dict()['project_root'])
		staged = PayloadWorkspace.stage_files(root / 's2', {'k.txt': b'v\n'}, ('d.txt',))
		ws = PayloadWorkspace.load(root, staged)
		self.assertEqual((staged, {'k.txt': b'v\n'}), (ws.payload_dir, ws.upload_map()))
		orch = self._make_orchestrator(root, exec_res={'exit_code': 0, 'ok': True, 'timed_out': False})
		self.assertIsInstance(orch.registry, EnvironmentRegistry)
		self.assertIsInstance(orch.transport, SshPosixTransport)
		for meth, args in ((AbstractDeployOrchestrator._build_execution_plan, ({}, ws, {}, {})), (AbstractDeployOrchestrator._capture_preflight, ({}, ws, {})), (AbstractDeployOrchestrator._execute_plan, ({}, ws, {}, {})), (AbstractDeployOrchestrator._rollback, ({}, ws, 'r', {})), (AbstractDeployOrchestrator._validate_payload, ({}, ws, {}))):
			with self.assertRaises(NotImplementedError):
				meth(orch, *args)
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :mod:`unittest`
	def t15(self) -> None:
		resp = MagicMock()
		resp.__enter__.return_value = SimpleNamespace(read=lambda _n=0: b'<html>ok</html>', status=200)
		with patch('Df.Harness.Deploy.StorefrontVerifier.urlopen', return_value=resp):
			self.assertTrue(StorefrontVerifier().verify(('https://localhost:2269/',))['valid'])
		with patch('Df.Harness.Deploy.EdgeCachePurger.urlopen', return_value=resp):
			st, body = EdgeCachePurger._EdgeCachePurger__default_http('https://example.test/')
			self.assertEqual((200, '<html>ok</html>'), (st, body))
		with patch('subprocess.run', return_value=SimpleNamespace(returncode=0, stdout='hi', stderr='')):
			tr = SshPosixTransport(ssh_exe=Path('C:/tools/cygwin/bin/ssh.exe'))
			self.assertTrue(tr.run_script('u@h', 'echo hi')['ok'])
	# 2026-12-26 "Harden streaming SSH transport and end-to-end deploy provenance verification": https://github.com/dmitry-ai/harness/issues/977
	# @used-by :mod:`unittest`
	def t16(self) -> None:
		# 2026-12-30 "Pre-warm CodeSizeChecker with shared temp root in T21":
		# https://github.com/dmitry-ai/harness/issues/1294
		root, pdir = self._seed_project(T7._dir('t16'))
		heads, p_sha = ({'store': 'a' * 40}, PayloadWorkspace.load(root, pdir).payload_sha256())
		orch = self._make_orchestrator(root, exec_res={'exit_code': 0, 'ok': True, 'timed_out': False})
		orch.receipts.save('local', repo_heads=heads, payload_sha256=p_sha, valid=True, checks=[{'ok': True}])
		orch.leases.quarantine('staging', owner='o0', reason='timeout')
		orch.leases.clear_quarantine('staging', reason='verified', force=True, env_kind='remote')
		self.assertTrue(orch.leases.acquire('staging', owner='other', env_kind='remote', wait=False)['acquired'])
		self.assertNotEqual('other', orch.deploy('staging', payload_dir=pdir, repo_heads=heads)['lease']['owner'])
	# 2026-12-30 "Default Cygwin SSH subprocess HOME from SHELL_HOME in SshPosixTransport":
	# https://github.com/dmitry-ai/harness/issues/1370
	# @used-by :mod:`unittest`
	def t17(self) -> None:
		seen_run, seen_pop, root = ([], [], T7._dir('t17'))
		fake_proc = MagicMock(stdin=MagicMock(), stdout=MagicMock(read=MagicMock(side_effect=[b'ok', b''])), stderr=MagicMock(read=MagicMock(return_value=b'')), wait=MagicMock(return_value=0))
		tr = SshPosixTransport(ssh_exe=Path('C:/tools/cygwin/bin/ssh.exe'))
		with patch.dict('os.environ', {}, clear=True), patch('Df.Harness.Deploy.SshPosixTransport.var_value', return_value='C:/tools/shell/home'), patch('subprocess.run', side_effect=lambda *_a, **kw: (seen_run.append(kw.get('env')) or SimpleNamespace(returncode=0, stdout='ok', stderr=''))), patch('subprocess.Popen', side_effect=lambda *_a, **kw: (seen_pop.append(kw.get('env')) or fake_proc)):
			self.assertTrue(tr.run_script('u@h', 'echo ok')['ok'])
			self.assertTrue(tr.stream_script_to_file('u@h', 'echo ok', root / 'o.bin', confinement_prefix='/srv')['ok'])
		self.assertEqual('C:/tools/shell/home', (seen_run[0] or {}).get('HOME'))
		self.assertEqual('C:/tools/shell/home', (seen_pop[0] or {}).get('HOME'))
		with patch.dict('os.environ', {'HOME': 'C:/custom'}, clear=True), patch('subprocess.run', side_effect=lambda *_a, **kw: (seen_run.append(kw.get('env')) or SimpleNamespace(returncode=0, stdout='ok', stderr=''))):
			self.assertTrue(tr.run_script('u@h', 'echo ok')['ok'])
		self.assertEqual('C:/custom', (seen_run[1] or {}).get('HOME'))
	# 2026-12-30 "Pre-warm CodeSizeChecker with shared temp root in T21":
	# https://github.com/dmitry-ai/harness/issues/1294
	# @used-by :meth:`T7.t1()`
	# @used-by :meth:`T7.t10()`
	# @used-by :meth:`T7.t11()`
	# @used-by :meth:`T7.t13()`
	# @used-by :meth:`T7.t14()`
	# @used-by :meth:`T7.t16()`
	# @used-by :meth:`T7.t17()`
	# @used-by :meth:`T7.t2()`
	# @used-by :meth:`T7.t3()`
	# @used-by :meth:`T7.t4()`
	# @used-by :meth:`T7.t7()`
	# @used-by :meth:`T7.t8()`
	# @used-by :meth:`T7.t9()`
	@classmethod
	def _dir(cls, name: str) -> Path:
		p = cls._ROOT / name
		p.mkdir(parents=True, exist_ok=True)
		return p
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`T7.t10()`
	# @used-by :meth:`T7.t13()`
	# @used-by :meth:`T7.t14()`
	# @used-by :meth:`T7.t16()`
	# @used-by :meth:`T7.t7()`
	# @used-by :meth:`T7.t8()`
	# @used-by :meth:`T7.t9()`
	# @uses :meth:`Df.Harness.Deploy.AbstractDeployOrchestrator.AbstractDeployOrchestrator.__init__()`
	@staticmethod
	def _make_orchestrator(root: Path, *, exec_res: dict[str, Any], probe_ok: bool=True, rollbacks: list[str] | None=None, rb_res: dict[str, Any] | None=None, tr_runner: Any=None) -> AbstractDeployOrchestrator:
		rb = rollbacks if None is not rollbacks else []
		stub_cls = type('_StubOrch', (AbstractDeployOrchestrator,), {'_build_execution_plan': lambda _s, e, w, p, _c: {'env': e['name'], 'files': list(w.upload_paths), 'preflight': p}, '_capture_preflight': lambda _s, _e, w, c: (w.save_rollback_blob(c['run_id'], 'a.txt', b'old-a\n', existed=True) and {'snapshot': 'ok'}), '_execute_plan': lambda _s, _e, _w, _p, _c: dict(exec_res), '_rollback': lambda _s, _e, w, rid, _c: (rb.append(rid) or (dict(rb_res) if None is not rb_res else {'ok': True, 'restored': list(w.load_rollback_manifest(rid).get('blobs') or ())})), '_validate_payload': lambda _s, _e, _w, _c: []})
		probe = lambda u, _t: {'bytes': 12, 'errors': [] if probe_ok else ['HTTP_STATUS: 500'], 'ok': probe_ok, 'status': 200 if probe_ok else 500, 'url': u}
		return stub_cls(root, transport=SshPosixTransport(ssh_exe=Path('C:/tools/cygwin/bin/ssh.exe'), runner_fn=tr_runner), verifier=StorefrontVerifier(probe_fn=probe), purger=EdgeCachePurger(http_fn=lambda *_a, **_kw: (200, '{}')))
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`T7.t1()`
	# @used-by :meth:`T7.t10()`
	# @used-by :meth:`T7.t13()`
	# @used-by :meth:`T7.t14()`
	# @used-by :meth:`T7.t16()`
	# @used-by :meth:`T7.t4()`
	# @used-by :meth:`T7.t7()`
	# @used-by :meth:`T7.t8()`
	# @used-by :meth:`T7.t9()`
	@staticmethod
	def _seed_project(root: Path) -> tuple[Path, Path]:
		(root / '\ua616').mkdir(parents=True, exist_ok=True)
		envs = {'environments': {'local': {'kind': 'local', 'root_dir': (root / 'site').as_posix(), 'url': 'https://localhost:2269/'}, 'staging': {'confinement_prefix': '/srv/app', 'edge_cache': {'provider': 'none'}, 'kind': 'remote', 'requires_receipt_from': ['local'], 'root_dir': '/srv/app/html', 'ssh_target': 'u@stg', 'url': 'https://stg.example/'}, 'production': {'confinement_prefix': '/srv/app', 'edge_cache': {'provider': 'none'}, 'kind': 'remote', 'requires_receipt_from': ['staging'], 'root_dir': '/srv/app/html', 'ssh_target': 'u@prod', 'url': 'https://prod.example/'}}, 'schema_version': 1}
		(root / '\ua616/environments.json').write_text(json.dumps(envs, indent='\t'), encoding='utf-8')
		pdir = root / 'stage-run'
		(pdir / 'files').mkdir(parents=True, exist_ok=True)
		(pdir / 'files/a.txt').write_bytes(b'new-a\r\n')
		(pdir / 'delete.json').write_text('["obsolete.txt"]', encoding='utf-8')
		return (root, pdir)