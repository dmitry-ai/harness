# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import MagicMock, patch
from Df.Apps.Magento.Cli.MagentoCliAdapter import MagentoCliAdapter
from Df.Apps.Magento.Common.MagentoProjectConfig import MagentoProjectConfig
from Df.Apps.Magento.Deploy.MagentoDeployOrchestrator import MagentoDeployOrchestrator
from Df.Apps.Magento.Deploy.PayloadProvenanceValidator import PayloadProvenanceValidator
from Df.Apps.Magento.Deploy.VendorOverlayRestorer import VendorOverlayRestorer
from Df.Harness.Deploy.AbstractDeployOrchestrator import AbstractDeployOrchestrator
from Df.Harness.Deploy.DeployReceiptStore import DeployReceiptStore
from Df.Harness.Deploy.EdgeCachePurger import EdgeCachePurger
from Df.Harness.Deploy.PayloadWorkspace import PayloadWorkspace
from Df.Harness.Deploy.SshPosixTransport import SshPosixTransport
from Df.Harness.Deploy.StorefrontVerifier import StorefrontVerifier
import atexit
import hashlib
import io
import json
import tempfile
import unittest
# 2026-12-26 "Harden streaming SSH transport and end-to-end deploy provenance verification": https://github.com/dmitry-ai/harness/issues/977
class T32(unittest.TestCase):
	# 2026-12-27
	# "Pre-seed module fixtures for slow unit test cases":
	# https://github.com/dmitry-ai/harness/issues/1128
	_td: tempfile.TemporaryDirectory[str] | None = None
	# 2026-12-26 "Harden streaming SSH transport and end-to-end deploy provenance verification": https://github.com/dmitry-ai/harness/issues/977
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		uploads = {'app/code/A/B/Block.php': b'<?php\n', 'app/design/frontend/A/b/t.phtml': b'<div/>\n', 'app/code/A/B/etc/di.xml': b'<config/>\n', 'pub/media/x.txt': b'hi\n'}
		sw = SshPosixTransport.build_atomic_switch_script('/srv/app/html', '/srv/app', uploads, ('app/code/A/B/Old.php',), run_id='r2', post_switch_cmds=('echo done',))
		self.assertIn('/srv/app/html/var/locks/.staging-r2', sw)
		self.assertNotIn('.df_tmp_', sw)
		self.assertTrue('tar -xzf' in sw and 'sha256sum -c' in sw and 'trap _df_cleanup EXIT' in sw)
		i_sha = sw.index('sha256sum -c')
		i_php = sw.index("mv -f '/srv/app/html/var/locks/.staging-r2/")
		i_mv_php = sw.index("'/srv/app/html/app/code/A/B/Block.php'")
		i_mv_xml = sw.index("'/srv/app/html/app/code/A/B/etc/di.xml'")
		i_mv_phtml = sw.index("'/srv/app/html/app/design/frontend/A/b/t.phtml'")
		i_mv_txt = sw.index("'/srv/app/html/pub/media/x.txt'")
		i_del = sw.index("rm -f '/srv/app/html/app/code/A/B/Old.php'")
		self.assertTrue(i_sha < i_php <= i_mv_php < i_mv_xml < i_mv_phtml < i_mv_txt < sw.index('echo done') < i_del)
	# 2026-12-26 "Harden streaming SSH transport and end-to-end deploy provenance verification": https://github.com/dmitry-ai/harness/issues/977
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		# 2026-12-27
		# "Pre-seed module fixtures for slow unit test cases":
		# https://github.com/dmitry-ai/harness/issues/1128
		root = self._tmp_root('t2')
		chunks_ok = [b'tar-part-1-', b'tar-part-2']
		# @used-by :meth:`T32.t2()`
		def _ok_stream(_argv: list[str], *, input_bytes: bytes, on_chunk: Any, timeout: float) -> tuple[int, str, bool]:
			for ch in chunks_ok:
				on_chunk(ch)
			return (0, '', False)
		tr_ok = SshPosixTransport(ssh_exe=Path('ssh'), stream_runner_fn=_ok_stream)
		out1 = root / 'snap.tar.gz'
		r1 = tr_ok.stream_script_to_file('u@h', 'tar -czf - .', out1, confinement_prefix='/srv/app', max_bytes=1024)
		self.assertTrue(r1['ok'] and b'tar-part-1-tar-part-2' == out1.read_bytes() and 21 == r1['bytes_written'])
		out2 = root / 'bomb.tar.gz'
		r2 = tr_ok.stream_script_to_file('u@h', 'tar -czf - .', out2, confinement_prefix='/srv/app', max_bytes=12)
		self.assertTrue((not r2['ok']) and r2['limit_exceeded'] and (not out2.exists()) and 'STREAM_MAX_BYTES_EXCEEDED' in r2['error'])
	# 2026-12-26 "Harden streaming SSH transport and end-to-end deploy provenance verification": https://github.com/dmitry-ai/harness/issues/977
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		seen_hdrs: list[dict[str, str]] = []
		big_bad = (b'a' * 300000) + b'Fatal error: late crash'
		# @used-by :meth:`T32.t3()`
		def _fake_open(req: Any, **_kw: Any) -> Any:
			seen_hdrs.append(dict(req.header_items()))
			body = big_bad if 'late' in req.full_url else (b'<html>404</html>' if req.full_url.endswith('.woff2') else b'body{}')
			ct = 'text/html; charset=utf-8' if ('late' in req.full_url or req.full_url.endswith('.woff2')) else 'text/css'
			cm = MagicMock()
			cm.__enter__.return_value = SimpleNamespace(headers={'Content-Type': ct}, read=lambda n=-1: io.BytesIO(body).read(n), status=200)
			return cm
		with patch('Df.Harness.Deploy.StorefrontVerifier.urlopen', side_effect=_fake_open):
			v = StorefrontVerifier()
			r_late = v.verify(('https://example.test/late',), headers={'X-Verify': '1'})
			r_asset_bad = v.verify(('https://example.test/style.css',), asset_urls=('https://example.test/font.woff2',))
			r_asset_ok = v.verify(('https://example.test/style.css',), asset_urls=('https://example.test/style.css',))
		self.assertTrue((not r_late['valid']) and any(('SERVER_ERROR_MARKER' in e for e in r_late['errors'])))
		self.assertTrue('Mozilla/5.0' in seen_hdrs[0].get('User-agent', '') and '1' == seen_hdrs[0].get('X-verify', ''))
		self.assertTrue((not r_asset_bad['valid']) and any(('ASSET_CONTENT_TYPE_MISMATCH' in e for e in r_asset_bad['errors'])))
		self.assertTrue(r_asset_ok['valid'])
	# 2026-12-26 "Harden streaming SSH transport and end-to-end deploy provenance verification": https://github.com/dmitry-ai/harness/issues/977
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		# 2026-12-27
		# "Pre-seed module fixtures for slow unit test cases":
		# https://github.com/dmitry-ai/harness/issues/1128
		store = DeployReceiptStore(self._tmp_root('t4') / 'receipts')
		h_a, h_b = ({'store': 'a' * 40}, {'store': 'b' * 40})
		store.save('local', repo_heads=h_a, valid=True, payload_sha256='1' * 64)
		store.save('local', repo_heads=h_b, valid=True, payload_sha256='2' * 64)
		ok_a, msg_a = store.verify('local', repo_heads=h_a, payload_sha256='1' * 64)
		ok_b, msg_b = store.verify('local', repo_heads=h_b, payload_sha256='2' * 64)
		self.assertEqual((True, 'matched', True, 'matched'), (ok_a, msg_a, ok_b, msg_b))
		store.save('local', repo_heads=h_a, valid=False, payload_sha256='1' * 64)
		store.save('local', repo_heads=h_b, valid=True, payload_sha256='2' * 64)
		ok_inv, msg_inv = store.verify('local', repo_heads=h_a, payload_sha256='1' * 64)
		self.assertTrue((not ok_inv) and 'not valid' in msg_inv)
	# 2026-12-26 "Harden streaming SSH transport and end-to-end deploy provenance verification": https://github.com/dmitry-ai/harness/issues/977
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		# 2026-12-27
		# "Pre-seed module fixtures for slow unit test cases":
		# https://github.com/dmitry-ai/harness/issues/1128
		root, (store, cfg) = (self._tmp_root('t5'), self._STORES['t5'])
		(store / '.git').mkdir()
		(store / '.gitignore').write_text('*\n!*/\n!/vendor/third/x.php\n', encoding='utf-8')
		blobs = {(store, '.gitignore'): b'*\n!*/\n', (store, 'vendor/third/x.php'): b'<?php\n', (store, 'pub/media/shell.php'): b'<?php\n'}
		val = PayloadProvenanceValidator(store, cfg, git_blob_fn=lambda r, p: blobs.get((r, p)))
		ws = PayloadWorkspace.load(root, PayloadWorkspace.stage_files(root / 's', {'pub/media/ok.png': b'\x89PNG', 'pub/media/shell.php': b'<?php\n', 'pub/media/.htaccess': b'Deny', 'vendor/third/x.php': b'<?php\n'}, delete_paths=('pub/media/old.png',)))
		res = val.validate_workspace(ws)
		self.assertFalse(res['valid'])
		self.assertTrue(any(('NON_GIT_EXECUTABLE_FORBIDDEN' in e and 'shell.php' in e for e in res['errors'])))
		self.assertTrue(any(('NON_GIT_EXECUTABLE_FORBIDDEN' in e and '.htaccess' in e for e in res['errors'])))
		self.assertTrue(any(('GITIGNORE_UNREGISTERED' in e and 'vendor/third/x.php' in e for e in res['errors'])))
		ng = PayloadProvenanceValidator.compute_non_git_digests(ws, cfg)
		self.assertEqual({'pub/media/ok.png': hashlib.sha256(b'\x89PNG').hexdigest(), 'pub/media/old.png': 'DELETED'}, ng)
	# 2026-12-26 "Harden streaming SSH transport and end-to-end deploy provenance verification": https://github.com/dmitry-ai/harness/issues/977
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		# 2026-12-27
		# "Pre-seed module fixtures for slow unit test cases":
		# https://github.com/dmitry-ai/harness/issues/1128
		store, cfg = self._STORES['t6']
		(store / '.git').mkdir()
		(store / '.gitignore').write_text('*\n!*/\n!/pub/get.php\n!/vendor/dirty/hack.php\n', encoding='utf-8')
		(store / 'pub/get.php').write_text('<?php\n', encoding='utf-8')
		(store / 'vendor/dirty').mkdir(parents=True)
		(store / 'vendor/dirty/hack.php').write_text('<?php\n', encoding='utf-8')
		ov = VendorOverlayRestorer.list_whitelisted_overlays(store, cfg, git_blob_fn=lambda _r, p: b'*\n!*/\n!/pub/get.php\n' if '.gitignore' == p else None)
		self.assertEqual(('pub/get.php',), ov)
	# 2026-12-26 "Harden streaming SSH transport and end-to-end deploy provenance verification": https://github.com/dmitry-ai/harness/issues/977
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		# 2026-12-27
		# "Pre-seed module fixtures for slow unit test cases":
		# https://github.com/dmitry-ai/harness/issues/1128
		root = self._tmp_root('t7')
		(root / '\ua616').mkdir()
		envs = {'environments': {'local': {'kind': 'local', 'root_dir': (root / 's').as_posix(), 'url': 'https://localhost:2272/'}, 'production': {'confinement_prefix': '/srv/app', 'edge_cache': {'provider': 'none'}, 'kind': 'remote', 'requires_receipt_from': ['local'], 'root_dir': '/srv/app/html', 'ssh_target': 'u@prod', 'url': 'https://prod.example/', 'verify_headers': {'X-Token': 'abc'}}}, 'schema_version': 1}
		(root / '\ua616/environments.json').write_text(json.dumps(envs), encoding='utf-8')
		pdir = PayloadWorkspace.stage_files(root / 'st', {'a.txt': b'hi\n'})
		order, hdrs_seen = ([], [])
		ver = SimpleNamespace(verify=lambda urls, *, asset_urls=(), timeout=30.0, headers=None: (hdrs_seen.append(headers) or {'checks': [{'ok': True}], 'errors': [], 'valid': True}))
		stub_cls = type('_W2OrdOrch', (AbstractDeployOrchestrator,), {'_build_execution_plan': lambda _s, e, _w, _p, _c: {'env': e['name']}, '_capture_preflight': lambda _s, _e, _w, _c: {'ok': True}, '_execute_plan': lambda _s, _e, _w, _p, _c: {'exit_code': 0, 'ok': True, 'timed_out': False}, '_rollback': lambda _s, _e, _w, _rid, _c: {'ok': True}, '_validate_payload': lambda _s, _e, _w, _c: (order.append('validate') or [])})
		orch = stub_cls(root, verifier=ver, purger=EdgeCachePurger())
		orig_vu = orch.receipts.verify_upstreams
		orch.receipts.verify_upstreams = lambda *a, **kw: (order.append('upstreams') or orig_vu(*a, **kw))
		orch.receipts.save('local', repo_heads={'store': '1' * 40}, payload_sha256=PayloadWorkspace.load(root, pdir).payload_sha256(), valid=True)
		res = orch.deploy('production', payload_dir=pdir, repo_heads={'store': '1' * 40})
		self.assertTrue(res['valid'] and ['validate', 'upstreams'] == order and {'X-Token': 'abc'} == hdrs_seen[0])
	# 2026-12-26 "Harden streaming SSH transport and end-to-end deploy provenance verification": https://github.com/dmitry-ai/harness/issues/977
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		# 2026-12-27
		# "Pre-seed module fixtures for slow unit test cases":
		# https://github.com/dmitry-ai/harness/issues/1128
		root, (store, cfg) = (self._tmp_root('t8'), self._STORES['t8'])
		with patch('agent_tools.path_registry.project_paths', side_effect=FileNotFoundError):
			(store / 'pub/media/banner.png').write_bytes(b'\x89PNG1')
			ok_ver = StorefrontVerifier(probe_fn=lambda u, _t: {'bytes': 32, 'errors': [], 'ok': True, 'status': 200, 'url': u})
			pref = lambda _e, _w, _c: {'core_version': '2.4.7-p4', 'errors': [], 'files': {}, 'installed_packages': {}, 'topology': {}}
			orch = MagentoDeployOrchestrator(root, store_root=store, config=cfg, verifier=ok_ver, preflight_fn=pref, git_blob_fn=lambda _r, _p: None)
			st1 = MagentoCliAdapter.exec_deploy(SimpleNamespace(action='stage', delete=[], file=['pub/media/banner.png'], project=root, run_id='ng1', store_root=store), orchestrator_factory=lambda _p: orch)
			v_res = MagentoCliAdapter.exec_verify_local(SimpleNamespace(asset_url=[], conversation='', env='local', http_timeout=30.0, owner='bot', payload_dir=Path(st1['payload_dir']), project=root, store_root=store, url=[]), orchestrator_factory=lambda _p: orch, verifier_factory=lambda: ok_ver, head_reader=lambda _p: 'a' * 40)
			self.assertEqual({'pub/media/banner.png': hashlib.sha256(b'\x89PNG1').hexdigest()}, v_res['receipt']['non_git_digests'])
			run_ok = MagentoCliAdapter.exec_deploy(SimpleNamespace(action='run', conversation='', delete=[], dry_run=True, env='production', file=[], owner='bot', payload_dir=Path(st1['payload_dir']), project=root, run_id='d1', store_root=store, timeout=60.0, ttl=60.0, wait=False), orchestrator_factory=lambda _p: orch, head_reader=lambda _p: 'a' * 40)
			self.assertTrue(run_ok['valid'])
	# 2026-12-26 "Harden streaming SSH transport and end-to-end deploy provenance verification": https://github.com/dmitry-ai/harness/issues/977
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		# 2026-12-27
		# "Pre-seed module fixtures for slow unit test cases":
		# https://github.com/dmitry-ai/harness/issues/1128
		root, (store, cfg) = (self._tmp_root('t9'), self._STORES['t9'])
		with patch('agent_tools.path_registry.project_paths', side_effect=FileNotFoundError):
			(store / 'pub/media/banner.png').write_bytes(b'\x89PNG2')
			ok_ver = StorefrontVerifier(probe_fn=lambda u, _t: {'bytes': 32, 'errors': [], 'ok': True, 'status': 200, 'url': u})
			pref = lambda _e, _w, _c: {'core_version': '2.4.7-p4', 'errors': [], 'files': {}, 'installed_packages': {}, 'topology': {}}
			orch = MagentoDeployOrchestrator(root, store_root=store, config=cfg, verifier=ok_ver, preflight_fn=pref, git_blob_fn=lambda _r, _p: None)
			orch.receipts.save('local', repo_heads={}, non_git_digests={'pub/media/banner.png': hashlib.sha256(b'\x89PNG1').hexdigest()}, valid=True)
			st2 = MagentoCliAdapter.exec_deploy(SimpleNamespace(action='stage', delete=[], file=['pub/media/banner.png'], project=root, run_id='ng2', store_root=store), orchestrator_factory=lambda _p: orch)
			run_bad = MagentoCliAdapter.exec_deploy(SimpleNamespace(action='run', conversation='', delete=[], dry_run=True, env='production', file=[], owner='bot', payload_dir=Path(st2['payload_dir']), project=root, run_id='d2', store_root=store, timeout=60.0, ttl=60.0, wait=False), orchestrator_factory=lambda _p: orch, head_reader=lambda _p: 'a' * 40)
			self.assertTrue((not run_bad['valid']) and any(('UPSTREAM_RECEIPT_MISSING' in e for e in run_bad['errors'])))
	# 2026-12-26 "Harden streaming SSH transport and end-to-end deploy provenance verification": https://github.com/dmitry-ai/harness/issues/977
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		raw_err, err_read = (io.BytesIO(b'E' * 200000), [0])
		err_io = SimpleNamespace(closed=False, close=lambda: setattr(err_io, 'closed', True), read=lambda n=-1: (b := raw_err.read(n), err_read.__setitem__(0, err_read[0] + len(b)))[0])
		out_io, in_io = (io.BytesIO(b'OUT'), io.BytesIO())
		fake_proc = SimpleNamespace(kill=MagicMock(side_effect=OSError('gone')), stderr=err_io, stdin=in_io, stdout=out_io, wait=lambda timeout=5: 0)
		chunks: list[bytes] = []
		with patch('Df.Harness.Deploy.SshPosixTransport.subprocess.Popen', return_value=fake_proc):
			rc, err_txt, timed_out = SshPosixTransport._SshPosixTransport__default_stream_runner(['ssh'], input_bytes=b'cmd', on_chunk=chunks.append, timeout=5.0)
		self.assertEqual((0, False, b'OUT', 65536, 200000), (rc, timed_out, b''.join(chunks), len(err_txt), err_read[0]))
		self.assertTrue(in_io.closed and out_io.closed and err_io.closed)
		# 2026-12-27
		# "Pre-seed module fixtures for slow unit test cases":
		# https://github.com/dmitry-ai/harness/issues/1128
		root = self._tmp_root('t10')
		pdir = PayloadWorkspace.stage_files(root / 'st', {'pub/media/a.png': b'123'})
		with self.assertRaises(FileNotFoundError):
			MagentoCliAdapter.collect_non_git_digests(root, pdir)
		cfg = MagentoProjectConfig(root, root / 'c.json', 'main', {}, {})
		self.assertEqual({'pub/media/a.png': hashlib.sha256(b'123').hexdigest()}, MagentoCliAdapter.collect_non_git_digests(root, pdir, config=cfg))
	# 2026-12-26 "Harden streaming SSH transport and end-to-end deploy provenance verification": https://github.com/dmitry-ai/harness/issues/977
	# @used-by :mod:`unittest`
	def t11(self) -> None:
		# 2026-12-27
		# "Pre-seed module fixtures for slow unit test cases":
		# https://github.com/dmitry-ai/harness/issues/1128
		root, (store, cfg) = (self._tmp_root('t11'), self._STORES['t11'])
		with patch('agent_tools.path_registry.project_paths', side_effect=FileNotFoundError):
			(store / '.git').mkdir()
			(store / '.gitignore').write_text('*\n!*/\n!/vendor/dirty/x.php\n', encoding='utf-8')
			(store / 'vendor/dirty').mkdir(parents=True)
			(store / 'vendor/dirty/x.php').write_text('<?php\n', encoding='utf-8')
			orch = MagentoDeployOrchestrator(root, store_root=store, config=cfg, git_blob_fn=lambda _r, p: b'*\n!*/\n' if '.gitignore' == p else None)
			# 2026-12-27 "Forbid composer.lock uploads and run targeted remote composer update in Magento deploy": https://github.com/dmitry-ai/harness/issues/1018
			pdir = PayloadWorkspace.stage_files(root / 'c', {'composer.json': b'{}'})
			plan = orch._build_execution_plan(orch.registry.get('production'), PayloadWorkspace.load(root, pdir), {'core_version': '2.4.7-p4', 'errors': [], 'files': {}, 'installed_packages': {}, 'topology': {}}, {'provenance': {'touched_owned': ()}, 'run_id': 'r11'})
			self.assertNotIn('vendor/dirty/x.php', plan['script'])
	# 2026-12-26 "Harden streaming SSH transport and end-to-end deploy provenance verification": https://github.com/dmitry-ai/harness/issues/977
	# @used-by :mod:`unittest`
	def t12(self) -> None:
		# 2026-12-27
		# "Pre-seed module fixtures for slow unit test cases":
		# https://github.com/dmitry-ai/harness/issues/1128
		root, (store, cfg) = (self._tmp_root('t12'), self._STORES['t12'])
		with patch('agent_tools.path_registry.project_paths', side_effect=FileNotFoundError):
			seen_hdrs: list[Any] = []
			ver = SimpleNamespace(verify=lambda urls, *, asset_urls=(), timeout=30.0, headers=None: (seen_hdrs.append(headers) or {'checks': [{'ok': True}], 'errors': [], 'valid': True}))
			env_doc = json.loads((root / '\ua616/environments.json').read_text(encoding='utf-8'))
			env_doc['environments']['local']['verify_headers'] = {'X-Local': '1'}
			(root / '\ua616/environments.json').write_text(json.dumps(env_doc), encoding='utf-8')
			orch = MagentoDeployOrchestrator(root, store_root=store, config=cfg, verifier=ver, git_blob_fn=lambda _r, _p: None)
			orch.verify_local(repo_heads={})
			MagentoCliAdapter.exec_verify_local(SimpleNamespace(asset_url=[], conversation='', env='local', http_timeout=15.0, owner='bot', payload_dir=None, project=root, store_root=store, url=['https://localhost:2271/']), orchestrator_factory=lambda _p: orch, verifier_factory=lambda: ver, head_reader=lambda _p: '')
			self.assertEqual([{'X-Local': '1'}, {'X-Local': '1'}], seen_hdrs)
	# 2026-12-30 "Enrich Cygwin SSH exit-255 ENOBUFS stderr diagnostics in SshPosixTransport":
	# https://github.com/dmitry-ai/harness/issues/1372
	# @used-by :mod:`unittest`
	def t13(self) -> None:
		root = self._tmp_root('t13')
		tr_err = SshPosixTransport(ssh_exe=Path('ssh'), runner_fn=lambda *_a, **_kw: SimpleNamespace(returncode=255, stdout='', stderr='socket: No buffer space available'), stream_runner_fn=lambda *_a, **_kw: (255, 'socket: No buffer space available', False))
		r_run = tr_err.run_script('u@h', 'echo hi')
		r_str = tr_err.stream_script_to_file('u@h', 'echo hi', root / 's.bin', confinement_prefix='/srv')
		self.assertTrue((not r_run['ok']) and 'wsock_events' in r_run['stderr'] and 'ssh-agent.exe' in r_run['stderr'])
		self.assertTrue((not r_str['ok']) and 'wsock_events' in r_str['stderr'] and 'wsock_events' in r_str['error'])
		tr_other = SshPosixTransport(ssh_exe=Path('ssh'), runner_fn=lambda *_a, **_kw: SimpleNamespace(returncode=255, stdout='', stderr='Permission denied'))
		self.assertNotIn('wsock_events', tr_other.run_script('u@h', 'echo hi')['stderr'])
		tr_rc1 = SshPosixTransport(ssh_exe=Path('ssh'), runner_fn=lambda *_a, **_kw: SimpleNamespace(returncode=1, stdout='', stderr='No buffer space available'))
		self.assertNotIn('wsock_events', tr_rc1.run_script('u@h', 'echo hi')['stderr'])
	# 2026-12-26 "Harden streaming SSH transport and end-to-end deploy provenance verification": https://github.com/dmitry-ai/harness/issues/977
	# @used-by tests/21–40/32.py
	@staticmethod
	def _seed_store(root: Path) -> tuple[Path, MagentoProjectConfig]:
		store = root / 'store'
		for d in (root / '\ua616/apps/magento', store / 'pub/media', store / 'vendor/ngp/core'):
			d.mkdir(parents=True, exist_ok=True)
		(root / '\ua616/apps/magento/config.json').write_text(json.dumps({'default_branch': 'main', 'owned_modules': {'ngp/core': {'scope': 'dedicated'}}, 'schema_version': 1}), encoding='utf-8')
		envs = {'environments': {'local': {'kind': 'local', 'root_dir': store.as_posix(), 'url': 'https://localhost:2271/', 'verify_urls': ['https://localhost:2271/']}, 'production': {'confinement_prefix': '/srv/app', 'edge_cache': {'provider': 'none'}, 'kind': 'remote', 'requires_receipt_from': ['local'], 'root_dir': '/srv/app/html', 'ssh_target': 'u@prod', 'verify_urls': ['https://prod.example/']}}, 'schema_version': 1}
		(root / '\ua616/environments.json').write_text(json.dumps(envs), encoding='utf-8')
		(store / 'composer.lock').write_text(json.dumps({'packages': [{'name': 'magento/product-community-edition', 'version': '2.4.7-p4'}]}), encoding='utf-8')
		return (store, MagentoProjectConfig.load(root))
	# 2026-12-27
	# "Pre-seed module fixtures for slow unit test cases":
	# https://github.com/dmitry-ai/harness/issues/1128
	# @used-by :meth:`T32.t10()`
	# @used-by :meth:`T32.t11()`
	# @used-by :meth:`T32.t12()`
	# @used-by :meth:`T32.t13()`
	# @used-by :meth:`T32.t2()`
	# @used-by :meth:`T32.t4()`
	# @used-by :meth:`T32.t5()`
	# @used-by :meth:`T32.t7()`
	# @used-by :meth:`T32.t8()`
	# @used-by :meth:`T32.t9()`
	# @used-by tests/21–40/32.py
	@classmethod
	def _tmp_root(cls, name: str) -> Path:
		if None is cls._td:
			cls._td = tempfile.TemporaryDirectory()
			atexit.register(cls._td.cleanup)
		root = Path(cls._td.name).resolve() / name
		root.mkdir(parents=True, exist_ok=True)
		return root
# 2026-12-27
# "Pre-seed module fixtures for slow unit test cases":
# https://github.com/dmitry-ai/harness/issues/1128
T32._STORES = {n: T32._seed_store(T32._tmp_root(n)) for n in ('t5', 't6', 't8', 't9', 't11', 't12')}