# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
# 2026-12-30
# "Extract ChromePipeRunner inline Node.js blob into chrome_pipe_install.mjs":
# https://github.com/dmitry-ai/harness/issues/1374
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from Df.Apps.Magento.Aspect.MagentoCommentDiffSpecification import MagentoCommentDiffSpecification
from Df.Harness.Text.Browser.ChromePipeRunner import ChromePipeRunner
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
	# 2026-12-30
	# "Extract ChromePipeRunner inline Node.js blob into chrome_pipe_install.mjs":
	# https://github.com/dmitry-ai/harness/issues/1374
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		seen: list[tuple[list[str], dict[str, str]]] = []
		out = json.dumps([{'extension_id': 'hid', 'path': 'e1', 'profile_directory': 'Default'}])
		# @used-by :meth:`T176.t3()`
		def _run(cmd: list[str], **kw: object) -> SimpleNamespace:
			seen.append((list(cmd), dict(kw.get('env') or {})))
			return SimpleNamespace(returncode=0, stderr='', stdout=out)
		with patch('Df.Harness.Text.Browser.ChromePipeRunner.dfh_node_binary', return_value='node'), patch('Df.Harness.Text.Browser.ChromePipeRunner.WorkerSemaphore.browser_slot', return_value=nullcontext()), patch('Df.Harness.Text.Browser.ChromePipeRunner.subprocess.run', side_effect=_run):
			res = ChromePipeRunner({}).run(chrome_exe=Path('chrome.exe'), launch_args=['--x'], profile_name='Default', profile_dir=Path('p'), ext_paths=['e1'], harness_extension_id='hid')
		expected = (Path(__file__).resolve().parents[2] / 'scripts/Df/Harness/Text/Browser/Js/chrome_pipe_install.mjs').resolve()
		self.assertTrue(expected.is_file() and 1 == len(res) and 'hid' == res[0]['extension_id'])
		self.assertEqual(['node', str(expected)], seen[0][0])
		self.assertTrue('-e' not in seen[0][0] and '--input-type=module' not in seen[0][0])
		cfg = json.loads(seen[0][1]['HARNESS_EXT_INSTALL_CFG'])
		self.assertEqual(('Default', 'hid'), (cfg['profileName'], cfg['harnessExtensionId']))