# 2026-12-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-24 "Preserve SPA URL fragments in DOM collector navigation and cache keys": https://github.com/dmitry-ai/harness/issues/878
from __future__ import annotations
from pathlib import Path
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
from Df.Harness.Research.Collector import Collector
from Df.Harness.Research.Response import Response
class DomUrlFragmentTests(unittest.TestCase):
	# @used-by :meth:`DomUrlFragmentTests.test_01_dom_collection_preserves_fragment_and_isolates_cache_keys()`
	# @used-by :meth:`DomUrlFragmentTests.test_02_http_collection_still_defragments_url_and_shares_cache()`
	def __seed_project(self, base: Path) -> Path:
		proj = base / 'proj'
		for rel in ('\ua616/data', '\ua616/KB/Evidence'):
			(proj / rel).mkdir(parents=True, exist_ok=True)
		return proj
	# @used-by :mod:`unittest`
	def test_01_dom_collection_preserves_fragment_and_isolates_cache_keys(self) -> None:
		with tempfile.TemporaryDirectory() as tmp:
			proj = self.__seed_project(Path(tmp))
			seen: list[str] = []
			# @used-by :meth:`DomUrlFragmentTests.test_01_dom_collection_preserves_fragment_and_isolates_cache_keys()`
			def fake_dom(url: str, _headers: dict, _timeout: float) -> Response:
				seen.append(url)
				return Response(url, 0, 'text/html', f'<html><body>{url}</body></html>'.encode('utf-8'))
			u_acc = 'https://mail.google.com/mail/u/0/#settings/accounts'
			u_inb = 'https://mail.google.com/mail/u/0/#inbox'
			r1 = Collector(proj, u_acc, scope='CDP-session:chrome-default', observation_kind='dom', fetcher=fake_dom).collect()
			r2 = Collector(proj, u_inb, scope='CDP-session:chrome-default', observation_kind='dom', fetcher=fake_dom).collect()
			r3 = Collector(proj, u_acc, scope='CDP-session:chrome-default', observation_kind='dom', fetcher=fake_dom).collect()
			self.assertEqual([u_acc, u_inb], seen)
			self.assertEqual('https://mail.google.com/mail/u/0/', r1['url'])
			self.assertEqual(u_acc, r1['final_url'])
			self.assertEqual(u_inb, r2['final_url'])
			self.assertNotEqual(r1['request_key'], r2['request_key'])
			self.assertFalse(r1['cached'])
			self.assertFalse(r2['cached'])
			self.assertTrue(r3['cached'])
			self.assertEqual(r1['observation'], r3['observation'])
	# @used-by :mod:`unittest`
	def test_02_http_collection_still_defragments_url_and_shares_cache(self) -> None:
		with tempfile.TemporaryDirectory() as tmp:
			proj = self.__seed_project(Path(tmp))
			seen: list[str] = []
			# @used-by :meth:`DomUrlFragmentTests.test_02_http_collection_still_defragments_url_and_shares_cache()`
			def fake_http(url: str, _headers: dict, _timeout: float) -> Response:
				seen.append(url)
				return Response(url, 200, 'text/html', b'<html><body>ok</body></html>')
			r1 = Collector(proj, 'https://example.test/docs#a', scope='public', observation_kind='http', fetcher=fake_http).collect()
			r2 = Collector(proj, 'https://example.test/docs#b', scope='public', observation_kind='http', fetcher=fake_http).collect()
			self.assertEqual(['https://example.test/docs'], seen)
			self.assertEqual('https://example.test/docs', r1['url'])
			self.assertFalse(r1['cached'])
			self.assertTrue(r2['cached'])
if '__main__' == __name__:
	unittest.main()
