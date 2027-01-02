# 2027-01-02 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Core.lib.fs import DF_DS, df_add_ds_right, df_cc_path, df_cc_path_p, df_cc_path_t, df_path_n, df_path_n_real, df_path_posix, df_trim_ds, df_trim_ds_left, df_trim_ds_right
from Df.Core.lib.fs.path.ds.const import DF_DS_REAL
from Df.Core.lib.url.check import df_check_https, df_is_url, df_is_url_absolute
from Df.Core.lib.url.parse import df_domain, df_url_base, df_url_bp, df_url_path, df_url_trim_index
import os
import unittest
# 2027-01-02
# "Port mage2pro/core fs/path/ds and url libraries into Df.Core (Slice P1)":
# https://github.com/dmitry-ai/harness/issues/1716
class T261(unittest.TestCase):
	# 2027-01-02
	# "Port mage2pro/core fs/path/ds and url libraries into Df.Core (Slice P1)":
	# https://github.com/dmitry-ai/harness/issues/1716
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t1(self) -> None:
		self.assertEqual(('/', os.sep), (DF_DS, DF_DS_REAL))
		self.assertEqual('a/b/c', df_path_n(r'a\b\/c'))
		self.assertEqual('a/b', df_path_posix(r'a\b'))
		self.assertEqual(os.sep.join(('a', 'b', 'c')), df_path_n_real(r'a\b/c'))
		self.assertEqual('a/b', df_trim_ds('/a/b\\'))
		self.assertEqual(['a', 'b'], df_trim_ds(['/a/', '\\b/']))
		self.assertEqual('a/b/', df_trim_ds_left('/\\a/b/'))
		self.assertEqual('/a/b', df_trim_ds_right('/a/b/\\'))
		self.assertEqual('a/b/', df_add_ds_right('a/b'))
		self.assertEqual('a/b/', df_add_ds_right('a/b/'))
	# 2027-01-02
	# "Port mage2pro/core fs/path/ds and url libraries into Df.Core (Slice P1)":
	# https://github.com/dmitry-ai/harness/issues/1716
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t2(self) -> None:
		self.assertEqual('a/b/c', df_cc_path('a/', ['b', '', None, '/c']))
		self.assertEqual('/a/b/', df_cc_path('/a', 'b/'))
		self.assertEqual('/', df_cc_path('/'))
		self.assertEqual('/', df_cc_path('/', '/'))
		self.assertEqual('/', df_cc_path('//'))
		self.assertEqual('a/b/', df_cc_path_t('a', 'b'))
		self.assertEqual('a/b/', df_cc_path_t('a', 'b/'))
		self.assertEqual(Path('a/b/c'), df_cc_path_p('a', ['b', 'c']))
	# 2027-01-02
	# "Port mage2pro/core fs/path/ds and url libraries into Df.Core (Slice P1)":
	# https://github.com/dmitry-ai/harness/issues/1716
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t3(self) -> None:
		self.assertTrue(df_is_url('https://github.com/dmitry-ai/harness'))
		self.assertFalse(df_is_url('/a/b/c'))
		self.assertTrue(df_check_https('HTTPS://example.com'))
		self.assertFalse(df_check_https('http://example.com'))
		self.assertTrue(df_is_url_absolute('https://mage2.pro') and df_is_url_absolute('//cdn.test/a.js') and (not df_is_url_absolute('/a/b')))
		self.assertEqual('mage2.pro', df_domain('https://www.mage2.pro/t/1'))
		self.assertEqual('www.mage2.pro', df_domain('https://www.mage2.pro/t/1', www=True))
		self.assertEqual(('https://mage2.pro', 'sandbox/dfe'), df_url_bp('https://mage2.pro/sandbox/dfe'))
		self.assertEqual(('http://example.com', 'a'), df_url_bp('http://example.com:80/a'))
		self.assertEqual(('http://127.0.0.1:9222', 'json'), df_url_bp('http://127.0.0.1:9222/json'))
		self.assertEqual(('', 'not-a-url'), df_url_bp('not-a-url'))
		self.assertEqual('https://mage2.pro', df_url_base('https://mage2.pro/a/b'))
		self.assertEqual('a/b', df_url_path('https://mage2.pro/a/b/'))
		self.assertEqual('https://mage2.pro/shop', df_url_trim_index('https://mage2.pro/shop/index/index/'))
	# 2027-01-02
	# "Port mage2pro/core fs/path/ds and url libraries into Df.Core (Slice P1)":
	# https://github.com/dmitry-ai/harness/issues/1716
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t4(self) -> None:
		for bad in ('http://[bad/a', 'http://example.com:abc/a', 'http://example.com:99999/a', 'http://:80/a'):
			self.assertFalse(df_is_url(bad), bad)
			self.assertEqual(('', bad), df_url_bp(bad))
		self.assertIsNone(df_domain('http://[bad/a'))
		self.assertEqual('', df_url_path('http://[bad/a'))
		self.assertEqual(('http://[::1]:8080', 'a'), df_url_bp('http://[::1]:8080/a'))
		self.assertEqual(('http://[::1]', 'a'), df_url_bp('http://[::1]/a'))
		self.assertEqual('/shop', df_url_trim_index('/shop/index/index/'))