# 2026-12-08 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-08 "Add ObservationLoadStrategy for saved error-probe metadata verification": https://github.com/dmitry-ai/harness/issues/634
from __future__ import annotations
from pathlib import Path
import hashlib
import json
import socket
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
# @used-by :meth:`ProbeErrorObservationStrategyTests.test_02_observation_resolver_gates_error_probes_by_flag()`
# @used-by :meth:`ProbeErrorObservationStrategyTests.test_03_strategy_protocol_and_probe_metadata_loading()`
# @used-by :meth:`ProbeErrorObservationStrategyTests.test_04_content_loader_double_guard_preserves_2xx_json_and_html()`
# @used-by :meth:`ProbeErrorObservationStrategyTests.test_05_saved_source_loader_and_quote_verifier_end_to_end()`
def _collect_http(root: Path, url: str, fetcher) -> tuple[dict, Path, str]:
	from Df.Harness.Research.Collector import Collector
	obs = Collector(root, url, fetcher=fetcher).collect()
	obs_path = root / '\ua616/KB' / obs['observation']
	obs_sha = hashlib.sha256(obs_path.read_bytes()).hexdigest()
	return (obs, obs_path, obs_sha)
# @used-by :meth:`ProbeErrorObservationStrategyTests.test_02_observation_resolver_gates_error_probes_by_flag()`
# @used-by :meth:`ProbeErrorObservationStrategyTests.test_04_content_loader_double_guard_preserves_2xx_json_and_html()`
# @used-by :meth:`ProbeErrorObservationStrategyTests.test_05_saved_source_loader_and_quote_verifier_end_to_end()`
def _raise_timeout(*_args):
	raise TimeoutError('connect timed out')
# @used-by :mod:`unittest`
class ProbeErrorObservationStrategyTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_error_probe_classification_and_capabilities(self) -> None:
		from Df.Harness.lib.research import dfh_is_error_probe, dfh_observation_capabilities
		from agent_tools.research import observation_capabilities
		err_cases = (
			{'kind': 'http', 'method': 'GET', 'status': 0, 'error': 'TimeoutError', 'error_kind': 'tcp_timeout'},
			{'kind': 'http', 'method': 'GET', 'status': 0, 'error': 'URLError', 'error_kind': 'dns_error'},
			{'kind': 'http', 'method': 'GET', 'status': 403, 'error': None},
			{'kind': 'http', 'method': 'GET', 'status': 404, 'error': None},
			{'kind': 'http', 'method': 'GET', 'status': 429, 'error': None},
			{'kind': 'http', 'method': 'GET', 'status': 503, 'error': None},
			{'status': 500, 'error': None},
		)
		for meta in err_cases:
			self.assertTrue(dfh_is_error_probe(meta))
			self.assertEqual({'probe_error'}, dfh_observation_capabilities(meta))
			self.assertEqual({'probe_error'}, observation_capabilities(meta))
		non_err_cases = (
			{'kind': 'http', 'method': 'GET', 'status': 200, 'error': None},
			{'kind': 'http', 'method': 'GET', 'status': 302, 'error': None},
			{'kind': 'http', 'method': 'GET', 'status': 0, 'error': None},
			{'kind': 'http', 'method': 'GET', 'status': True, 'error': None},
			{'kind': 'dom', 'method': 'READ_DOM', 'status': None, 'error': None},
			{'kind': 'dom', 'method': 'READ_DOM', 'status': None, 'error': 'ValueError'},
			{'kind': 'browser', 'method': 'GET', 'status': 404, 'error': None},
			{'kind': 'browser', 'method': 'GET', 'status': 0, 'error': 'TimeoutError'},
		)
		for meta in non_err_cases:
			self.assertFalse(dfh_is_error_probe(meta))
		self.assertFalse(dfh_is_error_probe(None))
		self.assertEqual({'content', 'markup', 'platform_capability'}, dfh_observation_capabilities({'kind': 'http', 'method': 'GET', 'status': 200, 'error': None}))
		self.assertEqual({'content', 'markup', 'dom', 'platform_capability'}, dfh_observation_capabilities({'kind': 'dom', 'method': 'READ_DOM', 'status': None, 'error': None}))
		self.assertEqual(set(), dfh_observation_capabilities({'kind': 'dom', 'method': 'READ_DOM', 'status': None, 'error': 'ValueError'}))
		self.assertEqual(set(), dfh_observation_capabilities({'kind': 'browser', 'method': 'GET', 'status': 200}))
	# @used-by :mod:`unittest`
	def test_02_observation_resolver_gates_error_probes_by_flag(self) -> None:
		from Df.Harness.Analysis.EvidenceAuditor import EvidenceAuditor
		from Df.Harness.Analysis.ObservationResolver import ObservationResolver
		from Df.Harness.Research.Collector import Collector
		from Df.Harness.Research.Response import Response
		with tempfile.TemporaryDirectory() as tmp:
			root = Path(tmp).resolve()
			obs_to, _, _ = _collect_http(root, 'https://timeout.example.test/', _raise_timeout)
			obs_503, _, _ = _collect_http(root, 'https://down.example.test/', lambda url, *_a: Response(url, 503, 'text/plain', b'unavailable'))
			obs_302, _, _ = _collect_http(root, 'https://redir.example.test/', lambda url, *_a: Response(url, 302, 'text/plain', b''))
			obs_dom_err = Collector(root, 'https://dom.example.test/', fetcher=lambda *_a: (_ for _ in ()).throw(ValueError('cdp drift')), observation_kind='dom').collect()
			for obs in (obs_to, obs_503):
				with self.assertRaisesRegex(ValueError, 'unavailable'):
					ObservationResolver(root, obs['url'], obs['observation']).resolve()
				ref, meta = ObservationResolver(root, obs['url'], obs['observation'], allow_probe_metadata=True).resolve()
				self.assertEqual(obs['observation'], ref)
				self.assertEqual(obs['url'], meta['url'])
			with self.assertRaises(FileNotFoundError):
				ObservationResolver(root, 'https://missing.example.test/', allow_probe_metadata=True).resolve()
			with self.assertRaisesRegex(ValueError, 'different URL'):
				ObservationResolver(root, 'https://other.example.test/', obs_to['observation'], allow_probe_metadata=True).resolve()
			with self.assertRaisesRegex(ValueError, 'unavailable'):
				ObservationResolver(root, obs_302['url'], obs_302['observation'], allow_probe_metadata=True).resolve()
			with self.assertRaisesRegex(ValueError, 'unavailable'):
				ObservationResolver(root, obs_dom_err['url'], obs_dom_err['observation'], allow_probe_metadata=True).resolve()
			val = {'schema_version': 2, 'identity': [{'id': 'H-1', 'against': [], 'counterevidence': {'status': 'not_found', 'reviewed_sources': [obs_to['url']]}}], 'concerns': [], 'misconceptions': [], 'causes': [], 'methods': []}
			issues = EvidenceAuditor(root, val).issues()
			self.assertTrue(any(('counterevidence.unconfirmed' == i['code'] for i in issues)))
	# @used-by :mod:`unittest`
	def test_03_strategy_protocol_and_probe_metadata_loading(self) -> None:
		from Df.Harness.Analysis.ContentObservationStrategy import ContentObservationStrategy
		from Df.Harness.Analysis.ObservationLoadStrategy import ObservationLoadStrategy
		from Df.Harness.Analysis.ProbeMetadataObservationStrategy import ProbeMetadataObservationStrategy
		content_strat = ContentObservationStrategy()
		probe_strat = ProbeMetadataObservationStrategy()
		self.assertIsInstance(content_strat, ObservationLoadStrategy)
		self.assertIsInstance(probe_strat, ObservationLoadStrategy)
		with tempfile.TemporaryDirectory() as tmp:
			root = Path(tmp).resolve()
			# @used-by :meth:`ProbeErrorObservationStrategyTests.test_03_strategy_protocol_and_probe_metadata_loading()`
			def _raise_dns(*_args):
				raise socket.gaierror(11001, 'getaddrinfo failed')
			obs, obs_path, obs_sha = _collect_http(root, 'https://nx.example.test/', _raise_dns)
			meta = json.loads(obs_path.read_text(encoding='utf-8'))
			res_kind = probe_strat.load(obs_path.parent, meta, fragment='/error_kind', need_sections=False)
			self.assertEqual('json', res_kind['kind'])
			self.assertEqual('dns_error', res_kind['text'])
			self.assertEqual('/error_kind', res_kind['fragment'])
			self.assertEqual(obs_sha, res_kind['sha256'])
			self.assertNotEqual(obs['body_sha256'], res_kind['sha256'])
			self.assertIs(True, res_kind['probe_metadata'])
			res_dns = probe_strat.load(obs_path.parent, meta, fragment='/dns_resolved', need_sections=False)
			self.assertEqual('false', res_dns['text'])
			res_full = probe_strat.load(obs_path.parent, meta, fragment='', need_sections=False)
			self.assertIn('"error_kind": "dns_error"', res_full['text'])
			with self.assertRaisesRegex(ValueError, 'RFC 6901'):
				probe_strat.load(obs_path.parent, meta, fragment='bad-pointer', need_sections=False)
			with self.assertRaises(KeyError):
				probe_strat.load(obs_path.parent, meta, fragment='/no_such_field', need_sections=False)
	# @used-by :mod:`unittest`
	def test_04_content_loader_double_guard_preserves_2xx_json_and_html(self) -> None:
		from Df.Harness.Analysis.ObservationContentLoader import ObservationContentLoader
		from Df.Harness.Research.Response import Response
		with tempfile.TemporaryDirectory() as tmp:
			root = Path(tmp).resolve()
			obs_json, _, _ = _collect_http(root, 'https://api.example.test/data', lambda url, *_a: Response(url, 200, 'application/json', b'{"price": 42, "currency": "USD"}'))
			obs_html, _, _ = _collect_http(root, 'https://web.example.test/doc', lambda url, *_a: Response(url, 200, 'text/html', b'<html><h1 id="sec1">Intro</h1><p>Body text.</p></html>'))
			obs_md, _, _ = _collect_http(root, 'https://web.example.test/guide.md', lambda url, *_a: Response(url, 200, 'text/markdown', b'# Guide\nMarkdown content.\n'))
			obs_err, _, err_sha = _collect_http(root, 'https://timeout.example.test/', _raise_timeout)
			loaded_json = ObservationContentLoader(root, obs_json['observation'], obs_json, fragment='/price', allow_probe_metadata=True).load()
			self.assertEqual('json', loaded_json['kind'])
			self.assertEqual('42', loaded_json['text'])
			self.assertNotIn('probe_metadata', loaded_json)
			self.assertNotIn('sha256', loaded_json)
			loaded_html = ObservationContentLoader(root, obs_html['observation'], obs_html, fragment='sec1', allow_probe_metadata=True).load()
			self.assertEqual('html', loaded_html['kind'])
			self.assertIs(True, loaded_html['challenge_checked'])
			loaded_md = ObservationContentLoader(root, obs_md['observation'], obs_md, allow_probe_metadata=True).load()
			self.assertEqual('html', loaded_md['kind'])
			self.assertIs(True, loaded_md['is_markdown'])
			with self.assertRaisesRegex(ValueError, 'fragment locator'):
				ObservationContentLoader(root, obs_err['observation'], obs_err, fragment='/error_kind', allow_probe_metadata=False).load()
			loaded_err = ObservationContentLoader(root, obs_err['observation'], obs_err, fragment='/error_kind', allow_probe_metadata=True).load()
			self.assertEqual('tcp_timeout', loaded_err['text'])
			self.assertEqual(err_sha, loaded_err['sha256'])
			self.assertIs(True, loaded_err['probe_metadata'])
	# @used-by :mod:`unittest`
	def test_05_saved_source_loader_and_quote_verifier_end_to_end(self) -> None:
		from Df.Harness.Analysis.SavedQuoteVerifier import SavedQuoteVerifier
		from Df.Harness.Analysis.SavedSourceLoader import SavedSourceLoader
		from Df.Harness.Research.Response import Response
		with tempfile.TemporaryDirectory() as tmp:
			root = Path(tmp).resolve()
			obs_to, to_path, to_sha = _collect_http(root, 'https://timeout.example.test/', _raise_timeout)
			obs_404, _, sha_404 = _collect_http(root, 'https://missing.example.test/page', lambda url, *_a: Response(url, 404, 'text/html', b'<html><h1>Not Found</h1></html>'))
			obs_ok, _, _ = _collect_http(root, 'https://ok.example.test/info.json', lambda url, *_a: Response(url, 200, 'application/json', b'{"status": "live"}'))
			loaded_to = SavedSourceLoader(root, obs_to['url'] + '#/error_kind', obs_to['observation'], allow_probe_metadata=True).load()
			self.assertEqual('tcp_timeout', loaded_to['text'])
			self.assertEqual(to_sha, loaded_to['sha256'])
			ver_to = SavedQuoteVerifier(root, obs_to['url'] + '#/error_kind', 'tcp_timeout', expected_hash=to_sha, require_hash=True, observation=obs_to['observation'], locator={'type': 'json_pointer', 'value': '/error_kind'}, allow_probe_metadata=True).verify()
			self.assertIs(True, ver_to['probe_metadata'])
			ver_404 = SavedQuoteVerifier(root, obs_404['url'] + '#/status', '404', expected_hash=sha_404, require_hash=True, observation=obs_404['observation'], locator={'type': 'json_pointer', 'value': '/status'}, allow_probe_metadata=True).verify()
			self.assertEqual('404', ver_404['text'])
			ver_ok = SavedQuoteVerifier(root, obs_ok['url'] + '#/status', 'live', expected_hash=obs_ok['body_sha256'], require_hash=True, observation=obs_ok['observation'], locator={'type': 'json_pointer', 'value': '/status'}, allow_probe_metadata=True).verify()
			self.assertEqual('live', ver_ok['text'])
			self.assertNotIn('probe_metadata', ver_ok)
			with self.assertRaisesRegex(ValueError, 'unavailable'):
				SavedQuoteVerifier(root, obs_to['url'] + '#/error_kind', 'tcp_timeout', expected_hash=to_sha, require_hash=True, observation=obs_to['observation']).verify()
			with self.assertRaisesRegex(ValueError, 'hash differs'):
				SavedQuoteVerifier(root, obs_to['url'] + '#/error_kind', 'tcp_timeout', expected_hash=obs_to['body_sha256'], require_hash=True, observation=obs_to['observation'], allow_probe_metadata=True).verify()
			with self.assertRaisesRegex(ValueError, 'Quote is absent'):
				SavedQuoteVerifier(root, obs_to['url'] + '#/error_kind', 'dns_error', expected_hash=to_sha, require_hash=True, observation=obs_to['observation'], allow_probe_metadata=True).verify()
			to_path.write_text(to_path.read_text(encoding='utf-8') + ' ', encoding='utf-8')
			with self.assertRaisesRegex(ValueError, 'hash differs'):
				SavedQuoteVerifier(root, obs_to['url'] + '#/error_kind', 'tcp_timeout', expected_hash=to_sha, require_hash=True, observation=obs_to['observation'], allow_probe_metadata=True).verify()
			from Df.Harness.Analysis.ObservationLoadStrategy import ObservationLoadStrategy
			self.assertIsNone(ObservationLoadStrategy.load(None, root, obs_to))
if '__main__' == __name__:
	unittest.main()
