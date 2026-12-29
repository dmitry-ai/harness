# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs
from Df.Harness.Deploy.SucuriWafClient import SucuriWafClient
from Df.Harness.lib import cli_registry_defs
import argparse
import io
import json
import os
import tempfile
import unittest
# 2026-12-27 "Add Sucuri WAF API client and sucuri-waf CLI command": https://github.com/dmitry-ai/harness/issues/1032
class T65(unittest.TestCase):
	# 2026-12-27 "Add Sucuri WAF API client and sucuri-waf CLI command": https://github.com/dmitry-ai/harness/issues/1032
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		payload = json.dumps({'messages': ['ok'], 'output': {'whitelist_list': ['1.2.3.4']}, 'status': 1})
		calls, http_fn = self._capture_http(200, payload)
		res = SucuriWafClient('k-secret', 's-secret', http_fn=http_fn).show_settings()
		self.assertTrue(res['valid'])
		self.assertEqual(1, len(calls))
		self.assertEqual('https://waf.sucuri.net/api?v2', calls[0]['url'])
		self.assertNotIn('k-secret', calls[0]['url'])
		form = parse_qs(calls[0]['body'])
		self.assertEqual(['show_settings'], form['a'])
		self.assertEqual(['k-secret'], form['k'])
		self.assertEqual(['s-secret'], form['s'])
		self.assertEqual(['1.2.3.4'], res['output']['whitelist_list'])
	# 2026-12-27 "Add Sucuri WAF API client and sucuri-waf CLI command": https://github.com/dmitry-ai/harness/issues/1032
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		payload = json.dumps({'messages': ['IP 176.89.64.0/19 allowed'], 'status': 1})
		calls, http_fn = self._capture_http(200, payload)
		res = SucuriWafClient('k1', 's1', http_fn=http_fn).allowlist_ip('176.89.64.0/19', duration=3600)
		self.assertTrue(res['valid'])
		form = parse_qs(calls[0]['body'])
		self.assertEqual(['whitelist_ip'], form['a'])
		self.assertEqual(['176.89.64.0/19'], form['ip'])
		self.assertEqual(['3600'], form['duration'])
	# 2026-12-27 "Add Sucuri WAF API client and sucuri-waf CLI command": https://github.com/dmitry-ai/harness/issues/1032
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		calls, http_fn = self._capture_http(200, '{}')
		cli = SucuriWafClient('k1', 's1', http_fn=http_fn)
		bad_ip = cli.allowlist_ip('not-an-ip')
		broad = cli.allowlist_ip('176.89.0.0/15')
		broad6 = cli.allowlist_ip('::/0')
		neg_dur = cli.allowlist_ip('176.89.82.207', duration=-60)
		self.assertFalse(bad_ip['valid'])
		self.assertFalse(broad['valid'])
		self.assertIn('/16', broad['error'])
		self.assertFalse(broad6['valid'])
		self.assertIn('/64', broad6['error'])
		self.assertFalse(neg_dur['valid'])
		self.assertIn('INVALID_DURATION', neg_dur['error'])
		self.assertEqual(0, len(calls))
	# 2026-12-27 "Add Sucuri WAF API client and sucuri-waf CLI command": https://github.com/dmitry-ai/harness/issues/1032
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		calls, http_fn = self._capture_http(200, json.dumps({'messages': ['done'], 'status': 1}))
		cli = SucuriWafClient('k1', 's1', http_fn=http_fn)
		r_del = cli.delete_allowlist_ip('176.89.64.0/19')
		r_v6 = cli.allowlist_ip('2001:db8::/64')
		self.assertTrue(r_del['valid'])
		self.assertTrue(r_v6['valid'])
		self.assertEqual(['delete_whitelist_ip'], parse_qs(calls[0]['body'])['a'])
		self.assertEqual(['2001:db8::/64'], parse_qs(calls[1]['body'])['ip'])
	# 2026-12-27 "Add Sucuri WAF API client and sucuri-waf CLI command": https://github.com/dmitry-ai/harness/issues/1032
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		calls, http_fn = self._capture_http(200, json.dumps({'messages': ['ok'], 'output': {'total_lines': 1}, 'status': 1}))
		cli = SucuriWafClient('k1', 's1', http_fn=http_fn)
		r_aud = cli.audit_trails(date='2026-12-27', query='DIR081', limit=20)
		r_clr = cli.clear_cache(path='/ngpmin/admin/cache/')
		self.assertTrue(r_aud['valid'])
		self.assertTrue(r_clr['valid'])
		form = parse_qs(calls[0]['body'])
		self.assertEqual(['audit_trails'], form['a'])
		self.assertEqual(['json'], form['format'])
		self.assertEqual(['2026-12-27'], form['date'])
		self.assertEqual(['DIR081'], form['query'])
		self.assertEqual(['20'], form['limit'])
		self.assertEqual(['clear_cache'], parse_qs(calls[1]['body'])['a'])
		self.assertEqual(['ngpmin/admin/cache/'], parse_qs(calls[1]['body'])['file'])
	# 2026-12-27 "Add Sucuri WAF API client and sucuri-waf CLI command": https://github.com/dmitry-ai/harness/issues/1032
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td)
			self._write_env(root, provider='cloudflare')
			r_prov = SucuriWafClient.from_project(root, env_name='production')
			self.assertFalse(r_prov['valid'])
			self.assertIn('SUCURI_PROVIDER_REQUIRED', r_prov['error'])
			self._write_env(root, provider='sucuri_waf')
			with patch.dict(os.environ, {'TEST_SUCURI_K': '', 'TEST_SUCURI_S': ''}, clear=False):
				r_cred = SucuriWafClient.from_project(root, env_name='production')
			self.assertFalse(r_cred['valid'])
			self.assertIn('SUCURI_CREDENTIALS_MISSING', r_cred['error'])
	# 2026-12-27 "Add Sucuri WAF API client and sucuri-waf CLI command": https://github.com/dmitry-ai/harness/issues/1032
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		_, http_fn = self._capture_http(500, 'fail with k=TOPKEY123 and s=TOPSEC456')
		res = SucuriWafClient('TOPKEY123', 'TOPSEC456', http_fn=http_fn).show_settings()
		self.assertFalse(res['valid'])
		dump = json.dumps(res)
		self.assertNotIn('TOPKEY123', dump)
		self.assertNotIn('TOPSEC456', dump)
	# 2026-12-27 "Add Sucuri WAF API client and sucuri-waf CLI command": https://github.com/dmitry-ai/harness/issues/1032
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		parser = argparse.ArgumentParser()
		sub = parser.add_subparsers(dest='cmd')
		self.assertTrue(cli_registry_defs.dfh_add_registered_parsers(sub, target_cmd='sucuri-waf'))
		with tempfile.TemporaryDirectory() as td:
			root = Path(td)
			self._write_env(root)
			calls, http_fn = self._capture_http(200, json.dumps({'messages': ['ok'], 'output': {'proxy_active': 1}, 'status': 1}))
			args = parser.parse_args(['sucuri-waf', 'show-settings', str(root), '--env', 'production', '--timeout', '15'])
			with patch.dict(os.environ, {'TEST_SUCURI_K': 'k9', 'TEST_SUCURI_S': 's9'}, clear=False):
				res = SucuriWafClient.execute_cli(args, http_fn=http_fn)
			self.assertTrue(res['valid'])
			self.assertEqual(1, len(calls))
			self.assertEqual(15.0, calls[0]['timeout'])
			self.assertEqual(1, res['output']['proxy_active'])
	# 2026-12-27 "Add Sucuri WAF API client and sucuri-waf CLI command": https://github.com/dmitry-ai/harness/issues/1032
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		class _Resp(io.BytesIO):
			status = 200
			# @used-by :meth:`T65.t9()`
			def __enter__(self):
				return self
			# @used-by :meth:`T65.t9()`
			def __exit__(self, *_a):
				return False
		with patch('Df.Harness.Deploy.SucuriWafClient.urlopen', return_value=_Resp(b'{"messages":["ok"],"output":{},"status":1}')):
			r_ok = SucuriWafClient('k1', 's1').show_settings()
		with patch('Df.Harness.Deploy.SucuriWafClient.urlopen', side_effect=HTTPError('https://waf.sucuri.net/api?v2', 403, 'denied', {}, io.BytesIO(b'denied'))):
			r_err = SucuriWafClient('k1', 's1').show_settings()
		with patch('Df.Harness.Deploy.SucuriWafClient.urlopen', side_effect=URLError('down')):
			r_net = SucuriWafClient('k1', 's1').show_settings()
		self.assertTrue(r_ok['valid'])
		self.assertEqual(403, r_err['status'])
		self.assertEqual(0, r_net['status'])
	# 2026-12-27 "Add Sucuri WAF API client and sucuri-waf CLI command": https://github.com/dmitry-ai/harness/issues/1032
	# @used-by :meth:`T65.t1()`
	# @used-by :meth:`T65.t2()`
	# @used-by :meth:`T65.t3()`
	# @used-by :meth:`T65.t4()`
	# @used-by :meth:`T65.t5()`
	# @used-by :meth:`T65.t7()`
	# @used-by :meth:`T65.t8()`
	@staticmethod
	def _capture_http(status: int, body: str) -> tuple[list[dict], object]:
		calls: list[dict] = []
		# @used-by :meth:`T65._capture_http()`
		def _http(url: str, *, body_bytes: bytes | None=None, headers: dict | None=None, timeout: float=30.0) -> tuple[int, str]:
			calls.append({'body': body_bytes.decode('utf-8') if body_bytes else '', 'headers': dict(headers or {}), 'timeout': timeout, 'url': url})
			return (status, body)
		return (calls, _http)
	# 2026-12-27 "Add Sucuri WAF API client and sucuri-waf CLI command": https://github.com/dmitry-ai/harness/issues/1032
	# @used-by :meth:`T65.t6()`
	# @used-by :meth:`T65.t8()`
	@staticmethod
	def _write_env(root: Path, provider: str='sucuri_waf') -> None:
		cfg_dir = root / '\ua616'
		cfg_dir.mkdir(parents=True, exist_ok=True)
		doc = {'environments': {'production': {'confinement_prefix': '/var/www', 'edge_cache': {'api_key_env': 'TEST_SUCURI_K', 'api_secret_env': 'TEST_SUCURI_S', 'provider': provider}, 'kind': 'remote', 'root_dir': '/var/www'}}, 'schema_version': 1}
		(cfg_dir / 'environments.json').write_text(json.dumps(doc), encoding='utf-8')
