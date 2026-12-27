# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Harness.Aspect.Providers.EvidenceIndexProvider import EvidenceIndexProvider
from Df.Harness.Research.UserUrlPolicy import UserUrlPolicy
import tempfile
import unittest
# 2026-12-27 "Handle malformed bracketed URLs in UserUrlPolicy without raising ValueError": https://github.com/dmitry-ai/harness/issues/1016
class T52(unittest.TestCase):
	_MALFORMED = ('https://account.adobe.com][1', 'https://[bucket].s3.eu-central-1.amazonaws.com/[prefix]/tmp/phpLjGmHf')
	# 2026-12-27 "Handle malformed bracketed URLs in UserUrlPolicy without raising ValueError": https://github.com/dmitry-ai/harness/issues/1016
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		for url in self._MALFORMED:
			self.assertFalse(UserUrlPolicy.is_www_host(url))
			self.assertIsNone(UserUrlPolicy.non_www_alias(url))
			self.assertEqual('', UserUrlPolicy.apex_host(url))
		self.assertTrue(UserUrlPolicy.is_www_host('https://www.example.com/a'))
		self.assertEqual('https://example.com/a', UserUrlPolicy.non_www_alias('https://www.example.com/a'))
		self.assertEqual('example.com', UserUrlPolicy.apex_host('https://www.example.com/a'))
	# 2026-12-27 "Handle malformed bracketed URLs in UserUrlPolicy without raising ValueError": https://github.com/dmitry-ai/harness/issues/1016
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		for url in self._MALFORMED:
			self.assertEqual((None, None), UserUrlPolicy.classify_observation({'kind': 'http', 'status': 200, 'url': url}))
			self.assertEqual(url, UserUrlPolicy.format_card_url(url))
		self.assertEqual(('working', 'example.com'), UserUrlPolicy.classify_observation({'kind': 'http', 'status': 200, 'url': 'https://example.com/'}))
		self.assertEqual('https://example.com', UserUrlPolicy.format_card_url('https://www.example.com/'))
	# 2026-12-27 "Handle malformed bracketed URLs in UserUrlPolicy without raising ValueError": https://github.com/dmitry-ai/harness/issues/1016
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td)
			(root / '\ua616/KB').mkdir(parents=True, exist_ok=True)
			(root / '\ua616/project.json').write_text('{"name":"demo"}', encoding='utf-8')
			(root / '\U0001f56e').mkdir(parents=True, exist_ok=True)
			(root / '\U0001f56e/note.md').write_text('Ref [https://account.adobe.com][1]\nS3 https://[bucket].s3.eu-central-1.amazonaws.com/[prefix]/tmp/phpLjGmHf\nGood https://www.example.com/docs\n', encoding='utf-8')
			idx = EvidenceIndexProvider(root, 'Check https://example.com/docs')
			res = idx.kb_membership_index()
			self.assertIsNotNone(res)
			self.assertIn('https://example.com/docs', res[0])
if '__main__' == __name__:
	unittest.main()