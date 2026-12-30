# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from Df.Apps.Magento.Aspect.MagentoCommentDiffSpecification import MagentoCommentDiffSpecification
import json
import unittest
# 2026-12-30
# "Extract MagentoCommentDiffSpecification tokenizer PHP blob into comment_diff_tokenize.php":
# https://github.com/dmitry-ai/harness/issues/1358
class T176(unittest.TestCase):
	_PHP_DIR = Path(__file__).resolve().parents[2] / 'scripts/Df/Apps/Magento/Php'
	# 2026-12-30
	# "Extract MagentoCommentDiffSpecification tokenizer PHP blob into comment_diff_tokenize.php":
	# https://github.com/dmitry-ai/harness/issues/1358
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		seen: list[list[str]] = []
		toks = json.dumps([[['T_OPEN_TAG', 0, 6], ['T_VARIABLE', 6, 2]], [['T_OPEN_TAG', 0, 6], ['T_COMMENT', 6, 6], ['T_VARIABLE', 12, 2]]]).encode('utf-8')
		# @used-by :meth:`T176.t1()`
		def _run(cmd: list[str], **_kw: object) -> SimpleNamespace:
			seen.append(list(cmd))
			return SimpleNamespace(returncode=0, stderr=b'', stdout=toks)
		with patch('Df.Apps.Magento.Aspect.MagentoCommentDiffSpecification.subprocess.run', side_effect=_run):
			ok = MagentoCommentDiffSpecification.is_comment_only('a.php', '<?php\n$x', '<?php\n// ok\n$x')
		expected = (self._PHP_DIR / 'comment_diff_tokenize.php').resolve()
		self.assertTrue(ok and expected.is_file())
		self.assertEqual(['php', '-d', 'short_open_tag=0', str(expected)], seen[0])
		self.assertNotIn('-r', seen[0])
	# 2026-12-30
	# "Extract MagentoCommentDiffSpecification tokenizer PHP blob into comment_diff_tokenize.php":
	# https://github.com/dmitry-ai/harness/issues/1358
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		with patch('Df.Apps.Magento.Aspect.MagentoCommentDiffSpecification.subprocess.run', return_value=SimpleNamespace(returncode=2, stderr=b'', stdout=b'')):
			self.assertFalse(MagentoCommentDiffSpecification.is_comment_only('a.php', '<?php\n$x', '<?php\n// ok\n$x'))