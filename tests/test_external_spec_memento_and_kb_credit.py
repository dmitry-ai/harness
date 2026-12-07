# 2026-12-07 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-07 "Implement external specification Memento hydration and HTTP-only KB auto-credit": https://github.com/dmitry-ai/harness/issues/577
from __future__ import annotations
from pathlib import Path
import json
import sys
import tempfile
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from Df.Harness.Arch.ReviewStore import ReviewStore
from Df.Harness.Grounding.ResponseAuditor import ResponseAuditor
from Df.Harness.Research.EvidenceQuerier import EvidenceQuerier
_CID = '44444444-4444-4444-4444-444444444444'
class ExternalSpecMementoAndKbCreditTests(unittest.TestCase):
	# @used-by :meth:`ExternalSpecMementoAndKbCreditTests.test_01_evidence_querier_exact_match_valid_only_and_bounded_excerpts()`
	# @used-by :meth:`ExternalSpecMementoAndKbCreditTests.test_02_memento_hydrator_filters_code_spans_caps_payload_and_fails_closed()`
	# @used-by :meth:`ExternalSpecMementoAndKbCreditTests.test_03_response_auditor_auto_credits_verified_http_only_with_non_www_aliases()`
	@staticmethod
	def __write_http_bundle(root: Path, slug: str, url: str, html: str, *, status: int=200, valid: bool=True) -> None:
		bdir = root / '\ua616/KB/Evidence/HTTP' / slug
		bdir.mkdir(parents=True, exist_ok=True)
		(bdir / 'response.bin').write_bytes(html.encode('utf-8'))
		obs = {'url': url, 'final_url': url, 'kind': 'get', 'status': status, 'content_type': 'text/html', 'charset': 'utf-8', 'observed_at': '2026-12-07T10:00:00+00:00', 'error': None if valid else 'blocked'}
		(bdir / 'observation.json').write_text(json.dumps(obs), encoding='utf-8')
		extracted = {'title': 'Shlex Docs', 'h1': ['shlex module'], 'word_count': 42 if valid else 0, 'anchors': ['shlex-parsing-rules'], 'headings': [{'level': 2, 'text': 'Parsing Rules', 'anchor': 'shlex-parsing-rules', 'section_anchors': ['shlex-parsing-rules']}], 'sections': [{'heading': 'Parsing Rules', 'anchor': 'shlex-parsing-rules'}], 'text': 'shlex only targets POSIX shells and does not model Windows PowerShell backtick escaping.' if valid else ''}
		(bdir / 'extracted-html.json').write_text(json.dumps(extracted), encoding='utf-8')
	# @used-by :mod:`unittest`
	def test_01_evidence_querier_exact_match_valid_only_and_bounded_excerpts(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			html = '<html><head><title>Shlex Docs</title></head><body><h1>shlex module</h1><h2 id="shlex-parsing-rules">Parsing Rules</h2><p>' + ('PowerShell does not use backslash escapes. ' * 80) + '</p></body></html>'
			self.__write_http_bundle(root, 'shlex-ok', 'https://www.docs.python.org/3/library/shlex.html', html, valid=True)
			self.__write_http_bundle(root, 'shlex-bad', 'https://docs.python.org/3/library/bad.html', '<html></html>', status=403, valid=False)
			q = EvidenceQuerier(root, urls=['https://docs.python.org/3/library/shlex.html#shlex-parsing-rules', 'https://docs.python.org/3/library/shlex'], include_anchors=True, include_excerpts=True, max_excerpt_chars=300, exact_url_match=True, valid_only=True)
			res = q.query()
			self.assertIn('https://docs.python.org/3/library/shlex', res['missing_urls'])
			self.assertEqual(1, len(res['observations']))
			obs = res['observations'][0]
			self.assertTrue(obs['valid_for_citation'])
			self.assertIn('PowerShell', obs.get('excerpt') or '')
			self.assertLessEqual(len(obs.get('excerpt') or ''), 320)
			q_bad = EvidenceQuerier(root, urls=['https://docs.python.org/3/library/bad.html'], exact_url_match=True, valid_only=True)
			res_bad = q_bad.query()
			self.assertEqual(['https://docs.python.org/3/library/bad.html'], res_bad['missing_urls'])
	# @used-by :mod:`unittest`
	def test_02_memento_hydrator_filters_code_spans_caps_payload_and_fails_closed(self) -> None:
		from Df.Harness.Arch.EvidenceMementoHydrator import EvidenceMementoHydrator
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			html = '<html><head><title>Shlex Docs</title></head><body><h2 id="shlex-parsing-rules">Parsing Rules</h2><p>POSIX shells only.</p></body></html>'
			self.__write_http_bundle(root, 'shlex', 'https://docs.python.org/3/library/shlex.html', html, valid=True)
			spec = '## Architecture (Software Design Patterns)\n- **Pattern:** Interpreter\n- **Category:** Behavioral\n- **Intent:** Replace shlex ([shlex docs](https://docs.python.org/3/library/shlex.html#shlex-parsing-rules)); ignore inline `https://example.org/ignored` and template `https://github.com/.../blob/<ref>/<rel>` and author https://github.com/dmitrii-fediuk and repo [Spec.py](https://github.com/dmitry-ai/harness/blob/2026-12-07--14/scripts/Df/Harness/Arch/SpecValidator.py).\n```text\nhttps://uncollected.example.net/in-fence\n```\n- **Participants:** `ShellLexer`\n- **Collaboration:** Lexes PowerShell.\n- **Consequences:** Bounded Memento.\n'
			urls = EvidenceMementoHydrator.extract_external_doc_urls(spec, exclude_slugs=('dmitry-ai/harness',))
			self.assertEqual(['https://docs.python.org/3/library/shlex.html#shlex-parsing-rules'], urls)
			errs, excerpts = EvidenceMementoHydrator.hydrate(root, spec, kind='design', strict_external_specs=True)
			self.assertEqual([], errs)
			self.assertEqual(1, len(excerpts))
			self.assertIn('POSIX shells', excerpts[0]['excerpt'])
			prep = ReviewStore.prepare_package(root, _CID, kind='design', spec_text=spec)
			pkg = json.loads((root / prep['package']).read_text(encoding='utf-8'))
			self.assertEqual(1, len(pkg.get('external_spec_excerpts') or ()))
			missing_spec = spec.replace('https://docs.python.org/3/library/shlex.html#shlex-parsing-rules', 'https://docs.python.org/3/library/missing_spec.html')
			errs_miss, _ = EvidenceMementoHydrator.hydrate(root, missing_spec, kind='design', strict_external_specs=True)
			self.assertTrue(any(('UNCOLLECTED_EXTERNAL_SPEC' in e for e in errs_miss)), errs_miss)
	# @used-by :mod:`unittest`
	def test_03_response_auditor_auto_credits_verified_http_only_with_non_www_aliases(self) -> None:
		from agent_tools.path_registry import project_paths
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			pp = project_paths(root, exact_root=True)
			pp.kb_dir.mkdir(parents=True, exist_ok=True)
			pp.project_json.parent.mkdir(parents=True, exist_ok=True)
			pp.project_json.write_text(json.dumps({'name': 'Test'}), encoding='utf-8')
			html = '<html><head><title>Shlex Docs</title></head><body><h2 id="shlex-parsing-rules">Parsing Rules</h2><p>POSIX shells only.</p></body></html>'
			self.__write_http_bundle(root, 'shlex', 'https://www.docs.python.org/3/library/shlex.html', html, valid=True)
			gh_dir = root / '\ua616/KB/Evidence/GitHub/org__repo'
			gh_dir.mkdir(parents=True, exist_ok=True)
			(gh_dir / 'issue-1.json').write_text(json.dumps({'url': 'https://ext.example.com/issue/1', 'html_url': 'https://ext.example.com/issue/1', 'title': 'External Issue', 'body': 'External issue body.'}), encoding='utf-8')
			resp_http = 'See [Shlex Docs](https://docs.python.org/3/library/shlex.html#shlex-parsing-rules).  \n'
			errs_http = ResponseAuditor(root, resp_http, [], skip_df_analysis=True).validate()
			kb_errs_http = [e for e in errs_http if 'KB-1 / KB-3' in e]
			self.assertEqual([], kb_errs_http, errs_http)
			resp_gh = 'See [External Issue](https://ext.example.com/issue/1).  \n'
			errs_gh = ResponseAuditor(root, resp_gh, [], skip_df_analysis=True).validate()
			kb_errs_gh = [e for e in errs_gh if 'KB-1 / KB-3' in e]
			self.assertTrue(bool(kb_errs_gh), f'Non-HTTP Evidence/GitHub JSON must not auto-credit KB-1: {errs_gh}')
if '__main__' == __name__:
	unittest.main()