# 2026-12-08 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-08 "Implement layer-neutral EvidenceExcerptHydrator and multi-anchor quote Memento": https://github.com/dmitry-ai/harness/issues/636
from __future__ import annotations
from pathlib import Path
from urllib.parse import urldefrag
import ast
import json
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
# @used-by :mod:`unittest`
class EvidenceExcerptHydratorTests(unittest.TestCase):
	# @used-by :meth:`EvidenceExcerptHydratorTests.test_04_package_preparer_and_input_receipt_expose_evidence_memento()`
	# @used-by :meth:`EvidenceExcerptHydratorTests.test_05_response_only_external_url_hydrated_into_evidence_memento()`
	@staticmethod
	def __build_analysis(url: str, obs: dict, meta: dict, quote_a: str, quote_b: str) -> dict:
		ev_a = {'id': 'E-1', 'kind': 'observation', 'source': f'{url}#auth', 'observation': obs['observation'], 'source_sha256': meta['body_sha256'], 'quote': quote_a, 'locator': {'type': 'anchor', 'value': 'auth'}}
		ev_b = {'id': 'E-2', 'kind': 'observation', 'source': f'{url}#limits', 'observation': obs['observation'], 'source_sha256': meta['body_sha256'], 'quote': quote_b, 'locator': {'type': 'anchor', 'value': 'limits'}}
		ev_id = {'id': 'E-3', 'kind': 'observation', 'source': f'{url}#auth', 'observation': obs['observation'], 'source_sha256': meta['body_sha256'], 'quote': quote_a, 'locator': {'type': 'anchor', 'value': 'auth'}}
		fact = {'id': 'F-1', 'essence': 'Auth and limit rules verified.', 'assessment_basis': 'Saved HTML.', 'knowledge_type': 'observation', 'verification_status': 'verified', 'scope': {'description': 'Docs.', 'sample': [url], 'limitations': ['Static.']}, 'properties': ['content'], 'derived_from': [], 'evidence': [ev_a, ev_b], 'missing_checks': [], 'materiality': 'routine', 'novelty': 'new', 'category': 'descriptive', 'impact': {'severity': 'unknown', 'basis': 'None.', 'evidence_claim_ids': []}}
		ident = {'id': 'H-ID', 'essence': 'Target site is docs.vendor.test.', 'assessment_basis': 'Saved HTML.', 'knowledge_type': 'hypothesis', 'verification_status': 'unverified', 'scope': {'description': 'Docs.', 'sample': [url], 'limitations': ['Static.']}, 'properties': ['content'], 'derived_from': [], 'evidence': [ev_id], 'missing_checks': ['DNS.'], 'materiality': 'routine', 'novelty': 'new', 'category': 'descriptive', 'impact': {'severity': 'unknown', 'basis': 'None.', 'evidence_claim_ids': []}, 'probability_percent': 70, 'addresses': [], 'for': [{'argument': 'Matches.', 'evidence_id': 'E-3'}], 'against': [], 'counterevidence': {'status': 'not_found', 'reviewed_sources': [url], 'limitations': 'Static.'}}
		return {'schema_version': 3, 'facts': [fact], 'identity': [ident], 'concerns': [], 'misconceptions': [], 'causes': [], 'methods': [], 'notes': {'concerns': 'None.', 'misconceptions': 'None.', 'causes': 'None.', 'methods': 'None.'}, 'websites': [{'role': 'target', 'url': url, 'basis_id': 'H-ID'}], 'red_flags': []}
	# @used-by :meth:`EvidenceExcerptHydratorTests.test_02_evidence_querier_multi_anchor_and_per_url_quote_windows()`
	# @used-by :meth:`EvidenceExcerptHydratorTests.test_03_hydrator_byte_budget_strict_mode_and_arch_delegation()`
	# @used-by :meth:`EvidenceExcerptHydratorTests.test_06_capacity_shared_budget_fits_all_40_review_and_12_arch_urls()`
	# @used-by :meth:`EvidenceExcerptHydratorTests.test_08_dense_anchor_and_multi_quote_compaction_preserves_centered_quotes()`
	@staticmethod
	def __write_http_bundle(root: Path, slug: str, url: str, html: str, anchors: list[str], *, title: str='Vendor Docs') -> None:
		bdir = root / '\ua616/KB/Evidence/HTTP' / slug
		bdir.mkdir(parents=True, exist_ok=True)
		(bdir / 'response.bin').write_bytes(html.encode('utf-8'))
		obs = {'url': url, 'final_url': url, 'kind': 'get', 'status': 200, 'content_type': 'text/html', 'charset': 'utf-8', 'observed_at': '2026-12-08T10:00:00+00:00', 'error': None}
		(bdir / 'observation.json').write_text(json.dumps(obs), encoding='utf-8')
		headings = [{'level': 2, 'text': a.title(), 'anchor': a, 'section_anchors': [a]} for a in anchors]
		extracted = {'title': title, 'h1': [title], 'word_count': 250, 'anchors': anchors, 'headings': headings, 'sections': [{'heading': a.title(), 'anchor': a} for a in anchors], 'text': html}
		(bdir / 'extracted-html.json').write_text(json.dumps(extracted), encoding='utf-8')
	# @used-by :mod:`unittest`
	def test_01_extract_external_doc_urls_caps_unique_base_urls_and_preserves_all_fragments(self) -> None:
		from Df.Harness.Research.EvidenceExcerptHydrator import EvidenceExcerptHydrator
		self.assertEqual(40, EvidenceExcerptHydrator.MAX_URLS)
		self.assertEqual(65536, EvidenceExcerptHydrator.MAX_TOTAL_BYTES)
		self.assertEqual(1500, EvidenceExcerptHydrator.MAX_EXCERPT_CHARS)
		parts = [
			'See https://docs.vendor.test/page-0#sec-a and https://docs.vendor.test/page-0#sec-b and dup https://docs.vendor.test/page-0#SEC-A.',
			'Ignore `https://docs.vendor.test/inline-code`, https://example.org/local, https://github.com/dmitry-ai/harness/issues/636.',
			'```text\nhttps://docs.vendor.test/fenced-ignored\n```',
		]
		for idx in range(1, 45):
			parts.append(f'Ref https://docs.vendor.test/page-{idx}#part-{idx}.')
		parts.append('Late fragment on selected base: https://docs.vendor.test/page-0#sec-c and https://docs.vendor.test/page-1#extra.')
		urls = EvidenceExcerptHydrator.extract_external_doc_urls('\n'.join(parts), exclude_slugs=('dmitry-ai/harness',))
		bases = {urldefrag(u)[0].rstrip('/').lower() for u in urls}
		self.assertEqual(40, len(bases))
		self.assertEqual(43, len(urls))
		for expected in ('https://docs.vendor.test/page-0#sec-a', 'https://docs.vendor.test/page-0#sec-b', 'https://docs.vendor.test/page-0#sec-c', 'https://docs.vendor.test/page-1#extra'):
			self.assertIn(expected, urls)
		self.assertNotIn('https://docs.vendor.test/page-0#SEC-A', urls)
		self.assertNotIn('https://docs.vendor.test/page-40#part-40', urls)
		self.assertNotIn('https://docs.vendor.test/inline-code', urls)
		self.assertNotIn('https://docs.vendor.test/fenced-ignored', urls)
	# @used-by :mod:`unittest`
	def test_02_evidence_querier_multi_anchor_and_per_url_quote_windows(self) -> None:
		from Df.Harness.Research.EvidenceQuerier import EvidenceQuerier
		filler = 'Boilerplate introduction text without target claims. ' * 250
		html = f'<html><head><title>Shiny Docs</title></head><body><h1>Guide</h1><p>{filler}</p><h2 id="auth">Auth</h2><p>Leading auth text. Shiny Server Pro requires a commercial\nlicense for LDAP ($20 USD) authentication.</p><h2 id="limits">Limits</h2><p>Leading limits text. Concurrent connections cap at 20 per process in OSS edition.</p></body></html>'
		q1 = 'commercial license for LDAP ($20 USD) authentication'
		q2 = 'Concurrent connections cap at 20 per process'
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			self.__write_http_bundle(root, 'shiny', 'https://www.docs.posit.co/shiny-server/', html, ['auth', 'limits'], title='Shiny Docs')
			urls = ['https://docs.posit.co/shiny-server/#auth', 'https://docs.posit.co/shiny-server/#limits']
			res_anchors = EvidenceQuerier(root, urls=urls, include_anchors=True, include_excerpts=True, max_excerpt_chars=400, exact_url_match=True, valid_only=True).query()
			self.assertEqual(1, res_anchors['observation_count'])
			obs_a = res_anchors['observations'][0]
			self.assertIn('#auth', obs_a.get('anchor_excerpts') or {})
			self.assertIn('#limits', obs_a.get('anchor_excerpts') or {})
			self.assertIn('LDAP', obs_a['excerpt'])
			self.assertIn('Concurrent connections', obs_a['excerpt'])
			self.assertLessEqual(len(obs_a['excerpt']), 400)
			res_q = EvidenceQuerier(root, urls=urls, per_url_quotes={'https://docs.posit.co/shiny-server': [q1, q2]}, include_anchors=True, include_excerpts=True, max_excerpt_chars=500, exact_url_match=True, valid_only=True).query()
			obs_q = res_q['observations'][0]
			self.assertEqual(2, len(obs_q.get('quote_windows') or ()))
			self.assertIn('LDAP ($20 USD)', obs_q['excerpt'])
			self.assertIn('Concurrent connections cap at 20 per process', obs_q['excerpt'])
			self.assertNotIn('Boilerplate introduction', obs_q['excerpt'])
			self.assertLessEqual(len(obs_q['excerpt']), 500)
			res_miss = EvidenceQuerier(root, urls=['https://docs.posit.co/shiny-server/'], per_url_quotes={'https://docs.posit.co/shiny-server/': ['Nonexistent quote text']}, include_anchors=True, include_excerpts=True, max_excerpt_chars=300, exact_url_match=True, valid_only=True).query()
			obs_m = res_miss['observations'][0]
			self.assertFalse(obs_m.get('quote_windows'))
			self.assertIn('Boilerplate introduction', obs_m['excerpt'])
	# @used-by :mod:`unittest`
	def test_03_hydrator_byte_budget_strict_mode_and_arch_delegation(self) -> None:
		from Df.Harness.Arch.EvidenceMementoHydrator import EvidenceMementoHydrator
		from Df.Harness.Research.EvidenceExcerptHydrator import EvidenceExcerptHydrator
		self.assertEqual(12, EvidenceMementoHydrator.MAX_URLS)
		self.assertEqual(24576, EvidenceMementoHydrator.MAX_TOTAL_BYTES)
		self.assertEqual(1500, EvidenceMementoHydrator.MAX_EXCERPT_CHARS)
		payload = 'Payload word ' * 120
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			for idx in range(5):
				body = f'<html><head><title>Doc {idx}</title></head><body><h2 id="a">A</h2><p>{payload}</p><h2 id="b">B</h2><p>Second section {idx}.</p></body></html>'
				self.__write_http_bundle(root, f'doc-{idx}', f'https://docs.vendor.test/d{idx}', body, ['a', 'b'], title=f'Doc {idx}')
			urls = [f'https://docs.vendor.test/d{idx}#a' for idx in range(5)] + ['https://docs.vendor.test/d0#b', 'https://docs.vendor.test/missing']
			errs_soft, ex_soft = EvidenceExcerptHydrator.hydrate(root, urls, max_total_bytes=1200, max_excerpt_chars=400, strict=False)
			self.assertEqual([], errs_soft)
			self.assertTrue(0 < len(ex_soft) < 5)
			self.assertLessEqual(len(json.dumps(ex_soft, ensure_ascii=False).encode('utf-8')), 1200)
			errs_strict, ex_strict = EvidenceExcerptHydrator.hydrate(root, urls, strict=True)
			self.assertTrue(errs_strict)
			self.assertEqual([], ex_strict)
			arch_spec = 'See https://docs.vendor.test/d0#a and https://docs.vendor.test/d0#b.'
			arch_errs, arch_ex = EvidenceMementoHydrator.hydrate(root, arch_spec, kind='design', strict_external_specs=True)
			self.assertEqual([], arch_errs)
			self.assertEqual(1, len(arch_ex))
			self.assertIn('#b', arch_ex[0].get('anchor_excerpts') or {})
			miss_errs, _ = EvidenceMementoHydrator.hydrate(root, 'See https://docs.vendor.test/absent.', kind='design', strict_external_specs=True)
			self.assertTrue(any(('UNCOLLECTED_EXTERNAL_SPEC' in e for e in miss_errs)))
		for rel, forbidden in (('scripts/Df/Harness/Research/EvidenceExcerptHydrator.py', ('Df.Harness.Arch', 'Df.Harness.Review')), ('scripts/Df/Harness/Review/PackagePreparer.py', ('Df.Harness.Arch',))):
			tree = ast.parse((WT_ROOT / rel).read_text(encoding='utf-8'))
			imports = {n.module or '' for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
			for pref in forbidden:
				self.assertFalse(any((m.startswith(pref) for m in imports)), f'Forbidden import {pref} in {rel}: {imports}')
	# @used-by :mod:`unittest`
	def test_04_package_preparer_and_input_receipt_expose_evidence_memento(self) -> None:
		from Df.Harness.Review.InputReceiptBuilder import InputReceiptBuilder
		from Df.Harness.Review.PackagePreparer import PackagePreparer
		from agent_tools import knowledge, research
		filler = 'Unrelated preamble content repeated many times. ' * 240
		q_auth = 'Commercial LDAP authentication requires Pro tier.'
		q_lim = 'Open source tier allows at most 20 concurrent connections.'
		html_b = f'<!doctype html><html><head><title>Vendor</title></head><body><h1>Docs</h1><p>{filler}</p><h2 id="auth">Auth</h2><p>{q_auth}</p><h2 id="limits">Limits</h2><p>{q_lim}</p></body></html>'.encode('utf-8')
		url = 'https://docs.vendor.test/guide'
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			(root / '\ua616/KB').mkdir(parents=True, exist_ok=True)
			(root / '\ua616/data').mkdir(parents=True, exist_ok=True)
			obs = research.collect(root, url, fetcher=lambda u, h, t: research.Response(u, 200, 'text/html', html_b))
			research.extract_observation(root, obs['observation'], 'html')
			meta = research.load_observation(root, obs['observation'])
			analysis = self.__build_analysis(url, obs, meta, q_auth, q_lim)
			(root / '\ua616/KB/Analysis.json').write_text(json.dumps(analysis), encoding='utf-8')
			(root / '.md').write_text('# Project\n', encoding='utf-8')
			knowledge.sync_website_card(root, analysis)
			(root / '\ua616/project.json').write_text(json.dumps({'schema_version': 1, 'job_id': '~01em'}), encoding='utf-8')
			(root / '\ua616/data/workflow.json').write_text(json.dumps({'schema_version': 1, 'project_root': str(root), 'job_id': '~01em', 'legacy': False, 'requests': [{'id': 'r1', 'text': 'Audit docs.'}], 'questions': {}, 'stages': {'finalize': {'status': 'pending'}}, 'reviews': [], 'events': []}), encoding='utf-8')
			spec = {'risk': 'routine', 'basis': 'Verified fact.', 'request_scope': 'Audit docs.', 'task_flags': [], 'claim_ids': ['F-1'], 'claims': [{'claim_id': 'F-1', 'response_excerpt': 'Auth and limit rules verified.', 'novelty': 'new'}]}
			pkg = PackagePreparer(root, 'p1', spec, 'Auth and limit rules verified.  \n').prepare()
			self.assertIn('auto_tier0_evidence', pkg)
			memento = pkg.get('evidence_memento') or []
			self.assertEqual(1, len(memento))
			self.assertIn(q_auth, memento[0]['excerpt'])
			self.assertIn(q_lim, memento[0]['excerpt'])
			self.assertIn('#auth', memento[0].get('anchor_excerpts') or {})
			self.assertIn('#limits', memento[0].get('anchor_excerpts') or {})
			receipt = InputReceiptBuilder(root, pkg['package']).build()
			self.assertIn('evidence_memento', receipt)
			self.assertEqual(memento, receipt.get('evidence_memento'))
	# @used-by :mod:`unittest`
	def test_05_response_only_external_url_hydrated_into_evidence_memento(self) -> None:
		from Df.Harness.Review.PackagePreparer import PackagePreparer
		from agent_tools import knowledge, research
		url_a = 'https://docs.vendor.test/base'
		url_b = 'https://docs.vendor.test/extra'
		html_a = b'<!doctype html><html><head><title>Base</title></head><body><h2 id="auth">Auth</h2><p>Base fact alpha.</p><h2 id="limits">Limits</h2><p>Base fact beta.</p></body></html>'
		html_b = b'<!doctype html><html><head><title>Extra</title></head><body><h2 id="note">Note</h2><p>Extra response citation detail.</p></body></html>'
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			(root / '\ua616/KB').mkdir(parents=True, exist_ok=True)
			(root / '\ua616/data').mkdir(parents=True, exist_ok=True)
			obs_a = research.collect(root, url_a, fetcher=lambda u, h, t: research.Response(u, 200, 'text/html', html_a))
			research.extract_observation(root, obs_a['observation'], 'html')
			obs_b = research.collect(root, url_b, fetcher=lambda u, h, t: research.Response(u, 200, 'text/html', html_b))
			research.extract_observation(root, obs_b['observation'], 'html')
			meta_a = research.load_observation(root, obs_a['observation'])
			analysis = self.__build_analysis(url_a, obs_a, meta_a, 'Base fact alpha.', 'Base fact beta.')
			(root / '\ua616/KB/Analysis.json').write_text(json.dumps(analysis), encoding='utf-8')
			(root / '.md').write_text('# Project\n', encoding='utf-8')
			knowledge.sync_website_card(root, analysis)
			(root / '\ua616/project.json').write_text(json.dumps({'schema_version': 1, 'job_id': '~01em'}), encoding='utf-8')
			(root / '\ua616/data/workflow.json').write_text(json.dumps({'schema_version': 1, 'project_root': str(root), 'job_id': '~01em', 'legacy': False, 'requests': [{'id': 'r1', 'text': 'Audit docs.'}], 'questions': {}, 'stages': {'finalize': {'status': 'pending'}}, 'reviews': [], 'events': []}), encoding='utf-8')
			spec = {'risk': 'routine', 'basis': 'Verified fact.', 'request_scope': 'Audit docs.', 'task_flags': [], 'claim_ids': ['F-1'], 'claims': [{'claim_id': 'F-1', 'response_excerpt': 'Base fact alpha.', 'novelty': 'new'}]}
			pkg = PackagePreparer(root, 'p1', spec, f'Base fact alpha.  \nSee [Extra]({url_b}#note).  \n').prepare()
			by_url = {m['url']: m for m in pkg.get('evidence_memento') or ()}
			self.assertIn(url_a, by_url)
			self.assertIn(url_b, by_url)
			self.assertIn('Extra response citation detail.', by_url[url_b]['excerpt'])
	# @used-by :mod:`unittest`
	def test_06_capacity_shared_budget_fits_all_40_review_and_12_arch_urls(self) -> None:
		from Df.Harness.Arch.EvidenceMementoHydrator import EvidenceMementoHydrator
		from Df.Harness.Research.EvidenceExcerptHydrator import EvidenceExcerptHydrator
		pad = 'Detailed technical specification narrative sentence. ' * 40
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			rev_urls: list[str] = []
			quotes: dict[str, list[str]] = {}
			arch_lines: list[str] = []
			for idx in range(40):
				base = f'https://docs.vendor.test/spec-{idx}'
				q1 = f'Requirement alpha-{idx} enforces strict validation.'
				q2 = f'Requirement beta-{idx} caps payload bytes.'
				html = f'<html><head><title>Spec {idx}</title></head><body><h2 id="a">A</h2><p>{pad} {q1}</p><h2 id="b">B</h2><p>{pad} {q2}</p></body></html>'
				self.__write_http_bundle(root, f'spec-{idx}', base, html, ['a', 'b'], title=f'Spec {idx}')
				rev_urls.extend((f'{base}#a', f'{base}#b'))
				quotes[base] = [q1, q2]
				if 12 > idx:
					arch_lines.append(f'See {base}#a.')
			errs_r, ex_r = EvidenceExcerptHydrator.hydrate(root, rev_urls, per_url_quotes=quotes, max_urls=40, max_total_bytes=65536, max_excerpt_chars=1500, strict=False)
			self.assertEqual([], errs_r)
			self.assertEqual(40, len(ex_r))
			self.assertLessEqual(len(json.dumps(ex_r, ensure_ascii=False).encode('utf-8')), 65536)
			self.assertIn('Requirement alpha-0', ex_r[0]['excerpt'])
			self.assertIn('Requirement beta-39', ex_r[-1]['excerpt'])
			self.assertTrue(all((x.get('quote_windows') and x.get('anchor_excerpts') for x in ex_r)))
			errs_a, ex_a = EvidenceMementoHydrator.hydrate(root, '\n'.join(arch_lines), kind='design', strict_external_specs=True)
			self.assertEqual([], errs_a)
			self.assertEqual(12, len(ex_a))
			self.assertEqual(1500, len(ex_a[0]['excerpt']))
			self.assertLessEqual(len(json.dumps(ex_a, ensure_ascii=False).encode('utf-8')), 24576)
	# @used-by :mod:`unittest`
	def test_07_pre_heading_quote_www_canonicalization_and_third_party_github_policy(self) -> None:
		from Df.Harness.Arch.EvidenceMementoHydrator import EvidenceMementoHydrator
		from Df.Harness.Research.EvidenceExcerptHydrator import EvidenceExcerptHydrator
		from Df.Harness.Research.EvidenceQuerier import EvidenceQuerier
		from agent_tools import research
		pre_q = 'Enterprise tier starts at $99/mo before the first heading.'
		faq_body = 'FAQ body text. ' * 120
		html_b = f'<!doctype html><html><head><title>Pricing</title></head><body><div class="hero"><p>{pre_q}</p></div><h2 id="faq">FAQ</h2><p>{faq_body}</p></body></html>'.encode('utf-8')
		url = 'https://pricing.vendor.test/plans'
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			obs = research.collect(root, url, fetcher=lambda u, h, t: research.Response(u, 200, 'text/html', html_b))
			research.extract_observation(root, obs['observation'], 'html')
			res = EvidenceQuerier(root, urls=[f'{url}#faq'], per_url_quotes={url: [pre_q]}, include_anchors=True, include_excerpts=True, max_excerpt_chars=400, exact_url_match=True, valid_only=True).query()
			item = res['observations'][0]
			self.assertEqual(1, len(item.get('quote_windows') or ()))
			self.assertIn(pre_q, item['excerpt'])
		www_lines = [f'See https://www.site{i}.test/doc#a' for i in range(40)] + ['Reply https://site0.test/doc#b and dup https://site0.test/doc#a']
		extracted = EvidenceExcerptHydrator.extract_external_doc_urls('\n'.join(www_lines), max_urls=40)
		self.assertEqual(41, len(extracted))
		self.assertIn('https://site0.test/doc#b', extracted)
		self.assertNotIn('https://site0.test/doc#a', extracted)
		gh_url = 'https://github.com/posit-dev/shiny-server/issues/42'
		self.assertEqual([gh_url], EvidenceExcerptHydrator.extract_external_doc_urls(f'See {gh_url}'))
		self.assertEqual([], EvidenceMementoHydrator.extract_external_doc_urls(f'See {gh_url}'))
	# @used-by :mod:`unittest`
	def test_08_dense_anchor_and_multi_quote_compaction_preserves_centered_quotes(self) -> None:
		from Df.Harness.Research.EvidenceExcerptHydrator import EvidenceExcerptHydrator
		pad = 'Preamble prose filler words before target claim. ' * 25
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			urls_a: list[str] = []
			quotes_a: dict[str, list[str]] = {}
			urls_b: list[str] = []
			quotes_b: dict[str, list[str]] = {}
			for idx in range(40):
				base_a = f'https://docs.dense.test/a-{idx}'
				qa1, qa2, qa3 = (f'Alpha-{idx} rule.', f'Beta-{idx} limit.', f'Gamma-{idx} guard.')
				anc_a = [f'sec-long-anchor-name-{k}' for k in range(15)]
				html_a = f'<html><head><title>A{idx}</title></head><body><h2 id="{anc_a[0]}">S0</h2><p>{pad} {qa1} {pad}</p><h2 id="{anc_a[1]}">S1</h2><p>{pad} {qa2} {pad} {qa3} {pad}</p></body></html>'
				self.__write_http_bundle(root, f'dense-a-{idx}', base_a, html_a, anc_a, title=f'A{idx}')
				urls_a.extend((f'{base_a}#{anc_a[0]}', f'{base_a}#{anc_a[1]}'))
				quotes_a[base_a] = [qa1, qa2, qa3]
				base_b = f'https://docs.dense.test/b-{idx}'
				qb = f'Centered-{idx} billing invariant.'
				anc_b = [f'very-long-section-identifier-anchor-name-{k:02d}' for k in range(35)]
				html_b = f'<html><head><title>B{idx}</title></head><body><h2 id="{anc_b[0]}">S0</h2><p>{pad} {qb} {pad}</p></body></html>'
				self.__write_http_bundle(root, f'dense-b-{idx}', base_b, html_b, anc_b, title=f'B{idx}')
				urls_b.append(f'{base_b}#{anc_b[0]}')
				quotes_b[base_b] = [qb]
			_, ex_a = EvidenceExcerptHydrator.hydrate(root, urls_a, per_url_quotes=quotes_a, max_urls=40, max_total_bytes=65536, max_excerpt_chars=1500, strict=False)
			self.assertEqual(40, len(ex_a))
			self.assertLessEqual(len(json.dumps(ex_a, ensure_ascii=False).encode('utf-8')), 65536)
			self.assertTrue(all((f'Gamma-{i} guard.' in ex_a[i]['excerpt'] for i in range(40))))
			_, ex_b = EvidenceExcerptHydrator.hydrate(root, urls_b, per_url_quotes=quotes_b, max_urls=40, max_total_bytes=65536, max_excerpt_chars=1500, strict=False)
			self.assertEqual(40, len(ex_b))
			self.assertLessEqual(len(json.dumps(ex_b, ensure_ascii=False).encode('utf-8')), 65536)
			self.assertTrue(all((f'Centered-{i} billing invariant.' in ex_b[i]['excerpt'] for i in range(40))))
if '__main__' == __name__:
	unittest.main()
