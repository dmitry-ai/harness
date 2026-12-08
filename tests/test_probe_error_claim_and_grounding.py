# 2026-12-08 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-08 "Wire probe_error claims and scoped ResponseAuditor error-probe grounding": https://github.com/dmitry-ai/harness/issues/640
from __future__ import annotations
from pathlib import Path
import hashlib
import json
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
# @used-by :func:`_seed_grounding_project()`
# @used-by :meth:`ProbeErrorClaimAndGroundingTests.test_01_claim_graph_verifies_probe_error_facts_and_rejects_invalid_variants()`
# @used-by :meth:`ProbeErrorClaimAndGroundingTests.test_02_multi_property_2xx_json_claim_verifies_response_bin_not_obs_json()`
# @used-by :meth:`ProbeErrorClaimAndGroundingTests.test_03_evidence_auditor_counterevidence_still_rejects_error_probes()`
# @used-by :meth:`ProbeErrorClaimAndGroundingTests.test_04_bundle_loader_and_ingestor_isolate_error_probes_and_aliases()`
# @used-by :meth:`ProbeErrorClaimAndGroundingTests.test_06_evidence_querier_and_hydrator_admit_scoped_error_probes_only_when_allowed()`
# @used-by :meth:`ProbeErrorClaimAndGroundingTests.test_07_error_probe_querier_ignores_untrusted_body_and_preserves_key_order()`
# @used-by :meth:`ProbeErrorClaimAndGroundingTests.test_08_evidence_querier_enforces_one_way_failed_apex_www_isolation()`
# @used-by :meth:`ProbeErrorClaimAndGroundingTests.test_09_evidence_excerpt_hydrator_preserves_distinct_hosts_for_allowed_error_probes()`
# @used-by :meth:`ProbeErrorClaimAndGroundingTests.test_10_failed_apex_valid_isolation_error_probe_metadata_only_and_nondict_locator_fail_closed()`
def _collect_http(root: Path, url: str, fetcher) -> tuple[dict, Path, str]:
	from Df.Harness.Research.Collector import Collector
	obs = Collector(root, url, fetcher=fetcher).collect()
	obs_path = root / '\ua616/KB' / obs['observation']
	obs_sha = hashlib.sha256(obs_path.read_bytes()).hexdigest()
	return (obs, obs_path, obs_sha)
# @used-by :func:`_seed_grounding_project()`
# @used-by :meth:`ProbeErrorClaimAndGroundingTests.test_01_claim_graph_verifies_probe_error_facts_and_rejects_invalid_variants()`
# @used-by :meth:`ProbeErrorClaimAndGroundingTests.test_02_multi_property_2xx_json_claim_verifies_response_bin_not_obs_json()`
# @used-by :meth:`ProbeErrorClaimAndGroundingTests.test_10_failed_apex_valid_isolation_error_probe_metadata_only_and_nondict_locator_fail_closed()`
def _make_claim(cid: str, ev_id: str, url: str, obs_ref: str, sha: str, quote: str, ptr: str, *, essence: str, props: list[str], status: str='verified', loc_type: str='json_pointer', missing: list[str] | None=None) -> dict:
	return {'id': cid, 'essence': essence, 'assessment_basis': 'Saved HTTP observation metadata.', 'knowledge_type': 'observation', 'verification_status': status, 'scope': {'description': 'Single HTTP probe.', 'sample': [url], 'limitations': ['Public unauthenticated GET only.']}, 'properties': props, 'missing_checks': list(missing or []), 'derived_from': [], 'materiality': 'routine', 'novelty': 'new', 'category': 'descriptive', 'impact': {'severity': 'unknown', 'basis': 'Diagnostic probe fact only.', 'evidence_claim_ids': []}, 'evidence': [{'id': ev_id, 'kind': 'observation', 'source': url, 'observation': obs_ref, 'source_sha256': sha, 'quote': quote, 'locator': {'type': loc_type, 'value': ptr}}], 'for': [{'argument': 'Matches saved observation.', 'evidence_id': ev_id}], 'against': []}
# @used-by :func:`_seed_grounding_project()`
# @used-by :meth:`ProbeErrorClaimAndGroundingTests.test_01_claim_graph_verifies_probe_error_facts_and_rejects_invalid_variants()`
# @used-by :meth:`ProbeErrorClaimAndGroundingTests.test_02_multi_property_2xx_json_claim_verifies_response_bin_not_obs_json()`
# @used-by :meth:`ProbeErrorClaimAndGroundingTests.test_03_evidence_auditor_counterevidence_still_rejects_error_probes()`
# @used-by :meth:`ProbeErrorClaimAndGroundingTests.test_10_failed_apex_valid_isolation_error_probe_metadata_only_and_nondict_locator_fail_closed()`
def _make_v3(facts: list[dict], *, identity: list[dict] | None=None) -> dict:
	notes = {sec: 'No claim in this section.' for sec in ('identity', 'concerns', 'misconceptions', 'causes', 'methods')}
	return {'schema_version': 3, 'facts': facts, 'identity': list(identity or []), 'concerns': [], 'misconceptions': [], 'causes': [], 'methods': [], 'notes': notes}
# @used-by :func:`_seed_grounding_project()`
# @used-by :meth:`ProbeErrorClaimAndGroundingTests.test_01_claim_graph_verifies_probe_error_facts_and_rejects_invalid_variants()`
# @used-by :meth:`ProbeErrorClaimAndGroundingTests.test_03_evidence_auditor_counterevidence_still_rejects_error_probes()`
# @used-by :meth:`ProbeErrorClaimAndGroundingTests.test_04_bundle_loader_and_ingestor_isolate_error_probes_and_aliases()`
# @used-by :meth:`ProbeErrorClaimAndGroundingTests.test_06_evidence_querier_and_hydrator_admit_scoped_error_probes_only_when_allowed()`
# @used-by :meth:`ProbeErrorClaimAndGroundingTests.test_07_error_probe_querier_ignores_untrusted_body_and_preserves_key_order()`
# @used-by :meth:`ProbeErrorClaimAndGroundingTests.test_08_evidence_querier_enforces_one_way_failed_apex_www_isolation()`
# @used-by :meth:`ProbeErrorClaimAndGroundingTests.test_09_evidence_excerpt_hydrator_preserves_distinct_hosts_for_allowed_error_probes()`
# @used-by :meth:`ProbeErrorClaimAndGroundingTests.test_10_failed_apex_valid_isolation_error_probe_metadata_only_and_nondict_locator_fail_closed()`
def _raise_timeout(*_args):
	raise TimeoutError('connect timed out')
# @used-by :meth:`ProbeErrorClaimAndGroundingTests.test_05_response_auditor_credits_verified_probe_error_and_blocks_spoofs()`
def _seed_grounding_project(root: Path) -> None:
	from Df.Harness.Research.Response import Response
	from agent_tools.path_registry import project_paths
	pp = project_paths(root, exact_root=True)
	pp.kb_dir.mkdir(parents=True, exist_ok=True)
	pp.project_json.parent.mkdir(parents=True, exist_ok=True)
	pp.project_json.write_text(json.dumps({'name': 'ProbeErrorTest'}), encoding='utf-8')
	obs_to, _, sha_to = _collect_http(root, 'https://timeout.example.test/', _raise_timeout)
	obs_404, _, sha_404 = _collect_http(root, 'https://missing.example.test/page', lambda u, *_a: Response(u, 404, 'text/html', b'<html><title>404 Not Found</title></html>'))
	_collect_http(root, 'https://okapex.example.test/', lambda u, *_a: Response(u, 200, 'text/html', b'<html><title>Ok</title><body><p>Live apex page.</p></body></html>'))
	obs_www404, _, sha_www404 = _collect_http(root, 'https://www.okapex.example.test/gone', lambda u, *_a: Response(u, 404, 'text/plain', b'gone'))
	_collect_http(root, 'https://unclaimed404.example.test/page', lambda u, *_a: Response(u, 404, 'text/plain', b'missing'))
	_collect_http(root, 'https://blocked403.example.test/', lambda u, *_a: Response(u, 403, 'text/html', b'<html><title>Attention Required</title></html>'))
	_collect_http(root, 'https://server500.example.test/', lambda u, *_a: Response(u, 500, 'text/plain', b'internal error'))
	obs_unver, _, sha_unver = _collect_http(root, 'https://unverified-err.example.test/', _raise_timeout)
	obs_forged, _, _ = _collect_http(root, 'https://forged-sha.example.test/', lambda u, *_a: Response(u, 404, 'text/plain', b'nope'))
	_collect_http(root, 'https://cross-spoof.example.test/', lambda u, *_a: Response(u, 403, 'text/plain', b'denied'))
	obs_chl, chl_path, sha_chl = _collect_http(root, 'https://jsshell.example.test/', lambda u, *_a: Response(u, 200, 'text/html', b'<html><title>Just a moment...</title></html>'))
	(chl_path.parent / 'extracted-html.json').write_text(json.dumps({'browser_check_required': True, 'word_count': 0, 'headings': [], 'text': ''}), encoding='utf-8')
	facts = [
		_make_claim('F-TO', 'E-TO', obs_to['url'], obs_to['observation'], sha_to, 'tcp_timeout', '/error_kind', essence='Timeout probe tcp_timeout.', props=['probe_error']),
		_make_claim('F-404', 'E-404', obs_404['url'], obs_404['observation'], sha_404, '404', '/status', essence='HTTP probe returned 404.', props=['probe_error']),
		_make_claim('F-WWW', 'E-WWW', obs_www404['url'], obs_www404['observation'], sha_www404, '404', '/status', essence='WWW subpage returned 404.', props=['probe_error']),
		_make_claim('F-UNV', 'E-UNV', obs_unver['url'], obs_unver['observation'], sha_unver, 'tcp_timeout', '/error_kind', essence='Unverified timeout.', props=['probe_error'], status='unverified', missing=['Confirm timeout.']),
		_make_claim('F-FRG', 'E-FRG', obs_forged['url'], obs_forged['observation'], '0' * 64, '404', '/status', essence='Forged hash 404.', props=['probe_error']),
		_make_claim('F-XSP', 'E-XSP', 'https://cross-spoof.example.test/', obs_to['observation'], sha_to, 'tcp_timeout', '/error_kind', essence='Cross URL spoof.', props=['probe_error']),
		_make_claim('F-CHL', 'E-CHL', obs_chl['url'], obs_chl['observation'], sha_chl, '200', '/status', essence='JS shell spoof 200.', props=['probe_error']),
	]
	(pp.kb_dir / 'Analysis.json').write_text(json.dumps(_make_v3(facts), ensure_ascii=False, indent='\t'), encoding='utf-8')
# @used-by :mod:`unittest`
class ProbeErrorClaimAndGroundingTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_claim_graph_verifies_probe_error_facts_and_rejects_invalid_variants(self) -> None:
		from Df.Harness.Analysis.ClaimGraph import ClaimGraph
		from Df.Harness.Analysis.EvidenceAuditor import EvidenceAuditor
		from Df.Harness.Research.Response import Response
		with tempfile.TemporaryDirectory() as tmp:
			root = Path(tmp).resolve()
			obs_to, _, sha_to = _collect_http(root, 'https://timeout.example.test/', _raise_timeout)
			obs_404, _, sha_404 = _collect_http(root, 'https://missing.example.test/page', lambda u, *_a: Response(u, 404, 'text/html', b'<html><h1>Not Found</h1></html>'))
			obs_503, _, sha_503 = _collect_http(root, 'https://down.example.test/', lambda u, *_a: Response(u, 503, 'text/plain', b'unavailable'))
			f_to = _make_claim('F-TO', 'E-TO', obs_to['url'], obs_to['observation'], sha_to, 'tcp_timeout', '/error_kind', essence='HTTP GET timed out with tcp_timeout.', props=['probe_error'])
			f_404 = _make_claim('F-404', 'E-404', obs_404['url'], obs_404['observation'], sha_404, '404', '/status', essence='HTTP GET returned status 404.', props=['probe_error'])
			f_503 = _make_claim('F-503', 'E-503', obs_503['url'], obs_503['observation'], sha_503, '503', '/status', essence='HTTP GET returned status 503.', props=['probe_error'])
			valid = _make_v3([f_to, f_404, f_503])
			self.assertEqual([], ClaimGraph(valid, root=root).evidence_issues())
			self.assertEqual([], EvidenceAuditor(root, valid).issues())
			bad_prop = _make_v3([_make_claim('F-BP', 'E-BP', obs_to['url'], obs_to['observation'], sha_to, 'tcp_timeout', '/error_kind', essence='HTTP GET timed out with tcp_timeout.', props=['content'])])
			self.assertTrue(any(('primary.unconfirmed' == i['code'] for i in ClaimGraph(bad_prop, root=root).evidence_issues())))
			bad_loc = _make_v3([_make_claim('F-BL', 'E-BL', obs_to['url'], obs_to['observation'], sha_to, 'tcp_timeout', 'tcp_timeout', essence='HTTP GET timed out with tcp_timeout.', props=['probe_error'], loc_type='text')])
			self.assertTrue(any(('primary.unconfirmed' == i['code'] for i in ClaimGraph(bad_loc, root=root).evidence_issues())))
			bad_hash = _make_v3([_make_claim('F-BH', 'E-BH', obs_to['url'], obs_to['observation'], obs_to['body_sha256'], 'tcp_timeout', '/error_kind', essence='HTTP GET timed out with tcp_timeout.', props=['probe_error'])])
			self.assertTrue(any(('primary.unconfirmed' == i['code'] for i in ClaimGraph(bad_hash, root=root).evidence_issues())))
			bad_dns = _make_v3([_make_claim('F-DNS', 'E-DNS', obs_to['url'], obs_to['observation'], sha_to, 'tcp_timeout', '/error_kind', essence='DNS resolution failed (NXDOMAIN) on timeout.example.test.', props=['probe_error'])])
			self.assertTrue(any(('claim.unverified_dns' == i['code'] for i in ClaimGraph(bad_dns, root=root).evidence_issues())))
	# @used-by :mod:`unittest`
	def test_02_multi_property_2xx_json_claim_verifies_response_bin_not_obs_json(self) -> None:
		from Df.Harness.Analysis.Claim.PrimaryCapabilities import PrimaryCapabilities
		from Df.Harness.Analysis.ClaimGraph import ClaimGraph
		from Df.Harness.Research.Response import Response
		with tempfile.TemporaryDirectory() as tmp:
			root = Path(tmp).resolve()
			obs_2xx, _, obs_sha = _collect_http(root, 'https://api.example.test/info.json', lambda u, *_a: Response(u, 200, 'application/json', b'{"status": "live"}'))
			good = _make_claim('F-API', 'E-API', obs_2xx['url'], obs_2xx['observation'], obs_2xx['body_sha256'], 'live', '/status', essence='API payload reports live status.', props=['content', 'probe_error'], status='limited', missing=['Collect separate error probe.'])
			self.assertEqual([], ClaimGraph(_make_v3([good]), root=root).evidence_issues())
			caps, _ = PrimaryCapabilities(root, good['evidence'][0]).resolve()
			self.assertIn('content', caps)
			wrong_hash = _make_claim('F-API2', 'E-API2', obs_2xx['url'], obs_2xx['observation'], obs_sha, 'live', '/status', essence='API payload reports live status.', props=['content', 'probe_error'], status='limited', missing=['Collect separate error probe.'])
			issues = ClaimGraph(_make_v3([wrong_hash]), root=root).evidence_issues()
			self.assertTrue(any(('primary.unconfirmed' == i['code'] for i in issues)), issues)
	# @used-by :mod:`unittest`
	def test_03_evidence_auditor_counterevidence_still_rejects_error_probes(self) -> None:
		from Df.Harness.Analysis.EvidenceAuditor import EvidenceAuditor
		from Df.Harness.Research.Response import Response
		with tempfile.TemporaryDirectory() as tmp:
			root = Path(tmp).resolve()
			obs_to, _, _ = _collect_http(root, 'https://timeout.example.test/', _raise_timeout)
			obs_404, _, _ = _collect_http(root, 'https://missing.example.test/page', lambda u, *_a: Response(u, 404, 'text/plain', b'missing'))
			val = _make_v3([], identity=[{'id': 'H-1', 'against': [], 'counterevidence': {'status': 'not_found', 'reviewed_sources': [obs_to['url'], obs_404['observation']], 'limitations': 'Both probes failed.'}}])
			issues = EvidenceAuditor(root, val, skip_structural=True).issues()
			ce_issues = [i for i in issues if 'counterevidence.unconfirmed' == i['code']]
			self.assertEqual(2, len(ce_issues), issues)
	# @used-by :mod:`unittest`
	def test_04_bundle_loader_and_ingestor_isolate_error_probes_and_aliases(self) -> None:
		from Df.Harness.Analysis.ObservationBundleLoader import ObservationBundleLoader
		from Df.Harness.Grounding.EvidenceBundleIngestor import EvidenceBundleIngestor
		from Df.Harness.Grounding.ResponseAuditor import ResponseAuditor
		from Df.Harness.Research.Response import Response
		with tempfile.TemporaryDirectory() as tmp:
			root = Path(tmp).resolve()
			obs_to, to_path, _ = _collect_http(root, 'https://timeout.example.test/', _raise_timeout)
			obs_404, p404, _ = _collect_http(root, 'https://www.okapex.example.test/missing', lambda u, *_a: Response(u, 404, 'text/html', b'<html><title>404</title></html>'))
			_collect_http(root, 'https://okapex.example.test/', lambda u, *_a: Response(u, 200, 'text/html', b'<html><title>Home</title><body><p>Welcome home storefront.</p></body></html>'))
			_collect_http(root, 'https://badapex.example.test/', _raise_timeout)
			_collect_http(root, 'https://www.badapex.example.test/sub', lambda u, *_a: Response(u, 404, 'text/plain', b'gone'))
			obs_chl, chl_path, _ = _collect_http(root, 'https://chl.example.test/', lambda u, *_a: Response(u, 200, 'text/html', b'<html><title>Just a moment...</title><body>Enable JavaScript and cookies to continue</body></html>'))
			(chl_path.parent / 'extracted-html.json').write_text(json.dumps({'browser_check_required': True, 'word_count': 0, 'headings': [], 'text': ''}), encoding='utf-8')
			b_to = ObservationBundleLoader(to_path, obs_to, max_bytes=1024 * 1024).load()
			b_404 = ObservationBundleLoader(p404, obs_404, max_bytes=1024 * 1024).load()
			b_chl = ObservationBundleLoader(chl_path, obs_chl, max_bytes=1024 * 1024).load()
			self.assertFalse(b_to['valid'])
			self.assertTrue(b_to['is_error_probe'])
			self.assertIn('tcp_timeout', b_to['error_probe_text'])
			self.assertFalse(b_404['valid'])
			self.assertTrue(b_404['is_error_probe'])
			self.assertFalse(b_chl['valid'])
			self.assertFalse(b_chl['is_error_probe'])
			self.assertEqual('', b_chl['error_probe_text'])
			aud = ResponseAuditor(root, 'Check [home](https://okapex.example.test/).  \n', [], skip_df_analysis=True)
			EvidenceBundleIngestor(aud).ingest()
			self.assertNotIn('https://timeout.example.test', aud.observed_urls)
			self.assertNotIn('https://timeout.example.test', aud.observed_http_urls)
			self.assertIn('https://timeout.example.test', aud.observed_error_probes)
			self.assertIn('https://okapex.example.test/missing', aud.observed_error_probes)
			self.assertIn('https://www.badapex.example.test/sub', aud.observed_error_probes)
			self.assertNotIn('https://badapex.example.test/sub', aud.observed_error_probes)
			self.assertNotIn('https://chl.example.test', aud.observed_error_probes)
	# @used-by :mod:`unittest`
	def test_05_response_auditor_credits_verified_probe_error_and_blocks_spoofs(self) -> None:
		from Df.Harness.Grounding.ResponseAuditor import ResponseAuditor
		with tempfile.TemporaryDirectory() as tmp:
			root = Path(tmp).resolve()
			_seed_grounding_project(root)
			ok_to = 'Probe [timeout.example.test](https://timeout.example.test/) recorded «"error_kind": "tcp_timeout", "dns_resolved": null».  \n'
			self.assertEqual([], ResponseAuditor(root, ok_to, [], skip_df_analysis=True).validate())
			ok_404 = 'Probe [missing.example.test](https://missing.example.test/page) returned «"status": 404, "http_status_verified": true».  \n'
			self.assertEqual([], ResponseAuditor(root, ok_404, [], skip_df_analysis=True).validate())
			ok_alias = 'Probe [okapex.example.test](https://okapex.example.test/gone) returned status 404.  \n'
			self.assertEqual([], ResponseAuditor(root, ok_alias, [], skip_df_analysis=True).validate())
			local_ev = root / '\ua616/KB/Evidence/host-note.txt'
			local_ev.parent.mkdir(parents=True, exist_ok=True)
			local_ev.write_text('Target host check logged.\n', encoding='utf-8')
			mixed_resp = 'Context [host-note.txt](\ua616/KB/Evidence/host-note.txt) and probe [missing.example.test](https://missing.example.test/page) returned status 404 with «"status": 404, "http_status_verified": true».  \n'
			self.assertEqual([], ResponseAuditor(root, mixed_resp, [], skip_df_analysis=True).validate())
			touched_md = root / 'notes.md'
			touched_md.write_text(mixed_resp, encoding='utf-8')
			self.assertEqual([], ResponseAuditor(root, ok_404, [str(touched_md)], skip_df_analysis=True).validate())
			for bad_url in ('https://unclaimed404.example.test/page', 'https://blocked403.example.test/', 'https://server500.example.test/', 'https://unverified-err.example.test/', 'https://forged-sha.example.test/', 'https://cross-spoof.example.test/', 'https://jsshell.example.test/'):
				errs = ResponseAuditor(root, f'See [target]({bad_url}).  \n', [], skip_df_analysis=True).validate()
				self.assertTrue(any(('VERIFY-1 / KB-3' in e for e in errs)), f'Expected rejection for {bad_url}: {errs}')
			false_quote = 'Probe [timeout.example.test](https://timeout.example.test/) recorded «"error_kind": "fabricated_tls_handshake_failure"».  \n'
			fq_errs = ResponseAuditor(root, false_quote, [], skip_df_analysis=True).validate()
			self.assertTrue(any(('VERIFY-1 / LINK-1' in e for e in fq_errs)), fq_errs)
	# @used-by :mod:`unittest`
	def test_06_evidence_querier_and_hydrator_admit_scoped_error_probes_only_when_allowed(self) -> None:
		from Df.Harness.Research.EvidenceExcerptHydrator import EvidenceExcerptHydrator
		from Df.Harness.Research.EvidenceQuerier import EvidenceQuerier
		from Df.Harness.Research.Response import Response
		with tempfile.TemporaryDirectory() as tmp:
			root = Path(tmp).resolve()
			_collect_http(root, 'https://timeout.example.test/', _raise_timeout)
			_collect_http(root, 'https://unclaimed404.example.test/page', lambda u, *_a: Response(u, 404, 'text/plain', b'missing'))
			_, chl_path, _ = _collect_http(root, 'https://jsshell.example.test/', lambda u, *_a: Response(u, 200, 'text/html', b'<html><title>Just a moment...</title></html>'))
			(chl_path.parent / 'extracted-html.json').write_text(json.dumps({'browser_check_required': True, 'word_count': 0, 'headings': [], 'text': ''}), encoding='utf-8')
			default_q = EvidenceQuerier(root, urls=['https://timeout.example.test/'], include_excerpts=True, exact_url_match=True, valid_only=True).query()
			self.assertEqual([], default_q['observations'])
			scoped_q = EvidenceQuerier(root, urls=['https://timeout.example.test/', 'https://unclaimed404.example.test/page', 'https://jsshell.example.test/'], include_excerpts=True, exact_url_match=True, valid_only=True, allowed_error_probe_urls=['https://timeout.example.test/', 'https://jsshell.example.test/']).query()
			self.assertEqual(1, len(scoped_q['observations']))
			self.assertEqual('https://timeout.example.test/', scoped_q['observations'][0]['url'])
			self.assertTrue(scoped_q['observations'][0]['is_error_probe'])
			self.assertIn('tcp_timeout', scoped_q['observations'][0]['excerpt'])
			errs, ex = EvidenceExcerptHydrator.hydrate(root, ['https://timeout.example.test/', 'https://unclaimed404.example.test/page'], per_url_quotes={'https://timeout.example.test/': ['tcp_timeout']}, allowed_error_probe_urls=['https://timeout.example.test/'], strict=False)
			self.assertEqual([], errs)
			self.assertEqual(1, len(ex))
			self.assertIn('tcp_timeout', ex[0]['excerpt'])
	# @used-by :mod:`unittest`
	def test_07_error_probe_querier_ignores_untrusted_body_and_preserves_key_order(self) -> None:
		from Df.Harness.Research.EvidenceExcerptHydrator import EvidenceExcerptHydrator
		from Df.Harness.Research.EvidenceQuerier import EvidenceQuerier
		from Df.Harness.Research.Response import Response
		with tempfile.TemporaryDirectory() as tmp:
			root = Path(tmp).resolve()
			_collect_http(root, 'https://timeout.example.test/', _raise_timeout)
			_collect_http(root, 'https://body404.example.test/page', lambda u, *_a: Response(u, 404, 'text/html', b'<html><head><title>CF</title></head><body><h2 id="err">Untrusted</h2><p>Untrusted challenge body</p></body></html>'))
			q = EvidenceQuerier(root, urls=['https://timeout.example.test/', 'https://body404.example.test/page#err'], include_anchors=True, include_excerpts=True, exact_url_match=True, valid_only=True, per_url_quotes={'https://body404.example.test/page': ['"status": 404, "http_status_verified": true']}, allowed_error_probe_urls=['https://timeout.example.test/', 'https://body404.example.test/page']).query()
			by_u = {it['url']: it for it in q['observations']}
			self.assertIn('"error_kind": "tcp_timeout", "dns_resolved": null', by_u['https://timeout.example.test/']['excerpt'])
			b404 = by_u['https://body404.example.test/page']
			self.assertIn('"status": 404, "http_status_verified": true', b404['excerpt'])
			self.assertNotIn('Untrusted', b404['excerpt'])
			self.assertEqual([], b404.get('anchors') or [])
			self.assertEqual({}, b404.get('anchor_excerpts') or {})
			self.assertTrue(b404.get('quote_windows'))
			grep_bad = EvidenceQuerier(root, urls=['https://body404.example.test/page'], grep_pattern='Untrusted', exact_url_match=True, valid_only=True, allowed_error_probe_urls=['https://body404.example.test/page']).query()
			self.assertEqual(0, grep_bad['observations'][0]['match_count'])
			grep_ok = EvidenceQuerier(root, urls=['https://body404.example.test/page'], grep_pattern='http_status_verified', exact_url_match=True, valid_only=True, allowed_error_probe_urls=['https://body404.example.test/page']).query()
			self.assertGreaterEqual(grep_ok['observations'][0]['match_count'], 1)
			errs, ex = EvidenceExcerptHydrator.hydrate(root, ['https://body404.example.test/page'], per_url_quotes={'https://body404.example.test/page': ['"status": 404, "http_status_verified": true']}, allowed_error_probe_urls=['https://body404.example.test/page'], strict=False)
			self.assertEqual([], errs)
			self.assertEqual(1, len(ex))
			self.assertNotIn('Untrusted', ex[0]['excerpt'])
	# @used-by :mod:`unittest`
	def test_08_evidence_querier_enforces_one_way_failed_apex_www_isolation(self) -> None:
		from Df.Harness.Research.EvidenceQuerier import EvidenceQuerier
		from Df.Harness.Research.Response import Response
		with tempfile.TemporaryDirectory() as tmp:
			root = Path(tmp).resolve()
			_collect_http(root, 'https://badapex.example.test/', _raise_timeout)
			_collect_http(root, 'https://www.badapex.example.test/', lambda u, *_a: Response(u, 404, 'text/plain', b'www-404'))
			_collect_http(root, 'https://badapex.example.test/sub', lambda u, *_a: Response(u, 404, 'text/plain', b'apex-sub'))
			_collect_http(root, 'https://www.badapex.example.test/sub', lambda u, *_a: Response(u, 404, 'text/plain', b'www-sub'))
			_collect_http(root, 'https://okapex.example.test/', lambda u, *_a: Response(u, 200, 'text/html', b'<html><title>Ok</title><body><p>Live.</p></body></html>'))
			_collect_http(root, 'https://www.okapex.example.test/gone', lambda u, *_a: Response(u, 404, 'text/plain', b'www-gone'))
			_collect_http(root, 'https://okapex.example.test/onlyapex', lambda u, *_a: Response(u, 404, 'text/plain', b'apex-only'))
			q1 = EvidenceQuerier(root, urls=['https://badapex.example.test/', 'https://www.badapex.example.test/'], exact_url_match=True, valid_only=True, allowed_error_probe_urls=['https://badapex.example.test/']).query()
			self.assertEqual(['https://badapex.example.test/'], [it['url'] for it in q1['observations']])
			q2 = EvidenceQuerier(root, urls=['https://badapex.example.test/sub', 'https://www.badapex.example.test/sub'], exact_url_match=True, valid_only=True, allowed_error_probe_urls=['https://www.badapex.example.test/sub']).query()
			self.assertEqual(['https://www.badapex.example.test/sub'], [it['url'] for it in q2['observations']])
			q3 = EvidenceQuerier(root, urls=['https://okapex.example.test/gone'], exact_url_match=True, valid_only=True, allowed_error_probe_urls=['https://okapex.example.test/gone']).query()
			self.assertEqual(['https://www.okapex.example.test/gone'], [it['url'] for it in q3['observations']])
			q4 = EvidenceQuerier(root, urls=['https://okapex.example.test/onlyapex'], exact_url_match=True, valid_only=True, allowed_error_probe_urls=['https://www.okapex.example.test/onlyapex']).query()
			self.assertEqual([], q4['observations'])
	# @used-by :mod:`unittest`
	def test_09_evidence_excerpt_hydrator_preserves_distinct_hosts_for_allowed_error_probes(self) -> None:
		from Df.Harness.Research.EvidenceExcerptHydrator import EvidenceExcerptHydrator
		from Df.Harness.Research.Response import Response
		with tempfile.TemporaryDirectory() as tmp:
			root = Path(tmp).resolve()
			_collect_http(root, 'https://www.client.test/', lambda u, *_a: Response(u, 200, 'text/html', b'<html><title>Client Live</title><body><p>Live storefront.</p></body></html>'))
			_collect_http(root, 'https://client.test/', _raise_timeout)
			_collect_http(root, 'https://badapex.example.test/', _raise_timeout)
			_collect_http(root, 'https://badapex.example.test/sub', lambda u, *_a: Response(u, 404, 'text/plain', b'apex-sub'))
			_collect_http(root, 'https://www.badapex.example.test/sub', lambda u, *_a: Response(u, 404, 'text/plain', b'www-sub'))
			_collect_http(root, 'https://okapex.example.test/', lambda u, *_a: Response(u, 200, 'text/html', b'<html><title>Ok</title><body><p>Live.</p></body></html>'))
			_collect_http(root, 'https://okapex.example.test/onlyapex', lambda u, *_a: Response(u, 404, 'text/plain', b'apex-only'))
			errs1, ex1 = EvidenceExcerptHydrator.hydrate(root, ['https://www.client.test/', 'https://client.test/'], allowed_error_probe_urls=['https://client.test/'], strict=True)
			self.assertEqual([], errs1)
			self.assertEqual({'https://www.client.test/', 'https://client.test/'}, {it['url'] for it in ex1})
			errs1_txt, ex1_txt = EvidenceExcerptHydrator.hydrate(root, 'Live [store](https://www.client.test/) and apex timeout [apex](https://client.test/).', allowed_error_probe_urls=['https://client.test/'], strict=True)
			self.assertEqual([], errs1_txt)
			self.assertEqual({'https://www.client.test/', 'https://client.test/'}, {it['url'] for it in ex1_txt})
			errs2, ex2 = EvidenceExcerptHydrator.hydrate(root, ['https://www.badapex.example.test/sub', 'https://badapex.example.test/sub'], allowed_error_probe_urls=['https://badapex.example.test/sub', 'https://www.badapex.example.test/sub'], strict=True)
			self.assertEqual([], errs2)
			self.assertEqual({'https://badapex.example.test/sub', 'https://www.badapex.example.test/sub'}, {it['url'] for it in ex2})
			errs3, ex3 = EvidenceExcerptHydrator.hydrate(root, ['https://www.okapex.example.test/onlyapex', 'https://okapex.example.test/onlyapex'], allowed_error_probe_urls=['https://okapex.example.test/onlyapex'], strict=False)
			self.assertEqual([], errs3)
			self.assertEqual(['https://okapex.example.test/onlyapex'], [it['url'] for it in ex3])
			self.assertEqual(['https://www.client.test/'], EvidenceExcerptHydrator.extract_external_doc_urls('Compare https://www.client.test/ and https://client.test/'))
	# @used-by :mod:`unittest`
	def test_10_failed_apex_valid_isolation_error_probe_metadata_only_and_nondict_locator_fail_closed(self) -> None:
		from Df.Harness.Analysis.ClaimGraph import ClaimGraph
		from Df.Harness.Grounding.ResponseAuditor import ResponseAuditor
		from Df.Harness.Research.EvidenceExcerptHydrator import EvidenceExcerptHydrator
		from Df.Harness.Research.EvidenceQuerier import EvidenceQuerier
		from Df.Harness.Research.Response import Response
		with tempfile.TemporaryDirectory() as tmp:
			root = Path(tmp).resolve()
			_collect_http(root, 'https://www.client.test/', lambda u, *_a: Response(u, 200, 'text/html', b'<html><head><title>Client Live</title></head><body><h2 id="intro">Live Intro</h2><p>Live storefront text.</p></body></html>'))
			obs_to, _, to_sha = _collect_http(root, 'https://client.test/', _raise_timeout)
			_collect_http(root, 'https://body404.example.test/page', lambda u, *_a: Response(u, 404, 'text/html', b'<html><head><title>CF</title></head><body><h1>Untrusted H1</h1><h2 id="err">Untrusted</h2><p>Untrusted challenge body</p></body></html>'))
			q_deny = EvidenceQuerier(root, urls=['https://client.test/'], exact_url_match=True, valid_only=True).query()
			self.assertEqual([], q_deny['observations'])
			self.assertEqual(['https://client.test/'], q_deny['missing_urls'])
			q_allow = EvidenceQuerier(root, urls=['https://client.test/'], exact_url_match=True, valid_only=True, allowed_error_probe_urls=['https://client.test/']).query()
			self.assertEqual(['https://client.test/'], [it['url'] for it in q_allow['observations']])
			q_pair = EvidenceQuerier(root, urls=['https://www.client.test/', 'https://client.test/#intro'], per_url_quotes={'https://www.client.test/': ['Live storefront'], 'https://client.test/': ['tcp_timeout']}, include_excerpts=True, exact_url_match=True, valid_only=True, allowed_error_probe_urls=['https://client.test/']).query()
			by_u = {it['url']: it for it in q_pair['observations']}
			self.assertEqual({'https://www.client.test/', 'https://client.test/'}, set(by_u))
			self.assertNotIn('#intro', by_u['https://www.client.test/'].get('anchor_excerpts') or {})
			self.assertEqual(['Live storefront'], [w['quote'] for w in (by_u['https://www.client.test/'].get('quote_windows') or ())])
			self.assertEqual(['tcp_timeout'], [w['quote'] for w in (by_u['https://client.test/'].get('quote_windows') or ())])
			q_404 = EvidenceQuerier(root, urls=['https://body404.example.test/page'], include_anchors=True, include_excerpts=True, exact_url_match=True, valid_only=True, allowed_error_probe_urls=['https://body404.example.test/page']).query()
			obs404 = q_404['observations'][0]
			self.assertIsNone(obs404['title'])
			self.assertIsNone(obs404['h1'])
			self.assertEqual([], obs404['h1_headings'])
			self.assertIsNone(obs404['word_count'])
			self.assertNotIn('github_line_range', obs404)
			_, hyd404 = EvidenceExcerptHydrator.hydrate(root, ['https://body404.example.test/page'], allowed_error_probe_urls=['https://body404.example.test/page'], strict=True)
			self.assertIsNone(hyd404[0]['title'])
			bad_claim = _make_claim('C-BADLOC', 'E-BADLOC', obs_to['url'], obs_to['observation'], to_sha, 'tcp_timeout', '/error_kind', essence='Malformed locator probe claim.', props=['probe_error'])
			bad_claim['evidence'][0]['locator'] = None
			bad_doc = _make_v3([bad_claim])
			(root / '\ua616/KB/Analysis.json').parent.mkdir(parents=True, exist_ok=True)
			(root / '\ua616/KB/Analysis.json').write_text(json.dumps(bad_doc, ensure_ascii=False), encoding='utf-8')
			errs_ra = ResponseAuditor(root, 'See [apex](https://client.test/).  \n', [], skip_df_analysis=True).validate()
			self.assertTrue(any(('VERIFY-1 / KB-3' in e for e in errs_ra)), errs_ra)
			cg_errs = ClaimGraph(bad_doc, root=root).evidence_issues(skip_structural=True)
			self.assertTrue(cg_errs)
if '__main__' == __name__:
	unittest.main()
