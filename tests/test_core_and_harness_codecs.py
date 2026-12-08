# 2026-12-08 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest import mock
import ast
import sys
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
# 2026-12-08 "Introduce layered Core and Harness text codecs with initial consumer migration": https://github.com/dmitry-ai/harness/issues/622
# @used-by :mod:`unittest`
class CoreAndHarnessCodecsTests(unittest.TestCase):
	# @used-by :meth:`CoreAndHarnessCodecsTests.test_layering_invariants_ast()`
	@staticmethod
	def __imported_modules(py_file: Path) -> set[str]:
		tree = ast.parse(py_file.read_text(encoding='utf-8'))
		mods: set[str] = set()
		for node in ast.walk(tree):
			if isinstance(node, ast.Import):
				mods.update((alias.name for alias in node.names))
			elif isinstance(node, ast.ImportFrom) and node.module:
				mods.add(node.module)
		return mods
	# @used-by :mod:`unittest`
	# @used-by pytest
	def test_consumer_delegation_and_behavior(self) -> None:
		from Df.Core.Codec.FileUriCodec import FileUriCodec
		from Df.Core.Codec.HtmlCodec import HtmlCodec
		from Df.Core.Html.Tag import Tag
		from Df.Core.lib.fs import df_uri_file_decode
		from Df.Core.lib.text.filter import df_e
		from Df.Harness.Codec.ShellArgCodec import ShellArgCodec
		from Df.Harness.Git.GitReadAudit import GitReadAudit
		self.assertFalse(hasattr(GitReadAudit, '_GitReadAudit__unquote'))
		with mock.patch.object(HtmlCodec, 'escape_single_quoted_attr', wraps=HtmlCodec.escape_single_quoted_attr) as m_attr:
			rendered = Tag('a', {'title': '5 < 6 & "x" \'y\''}, 'ok').render()
		self.assertEqual('<a title=\'5 &lt; 6 &amp; "x" &#39;y&#39;\'>ok</a>', rendered)
		m_attr.assert_called_once_with('5 < 6 & "x" \'y\'')
		with mock.patch.object(HtmlCodec, 'escape_text', wraps=HtmlCodec.escape_text) as m_text:
			escaped = df_e("<'>")
		self.assertEqual('&lt;&#x27;&gt;', escaped)
		m_text.assert_called_once_with("<'>")
		self.assertEqual(['a&amp;b', '&quot;c&quot;'], df_e(['a&b', '"c"']))
		with mock.patch.object(FileUriCodec, 'decode_file_uri', wraps=FileUriCodec.decode_file_uri) as m_uri:
			decoded = df_uri_file_decode('file://C:/work/test%20file.md')
		self.assertEqual('C:/work/test file.md', decoded)
		m_uri.assert_called_once_with('file://C:/work/test%20file.md')
		with mock.patch.object(ShellArgCodec, 'unquote_literal', wraps=ShellArgCodec.unquote_literal) as m_unq:
			self.assertEqual(['git -C "C:/repo" status'], GitReadAudit('exec_command(cmd: "git -C \\"C:/repo\\" status")').detect())
			self.assertEqual(['git diff --stat'], GitReadAudit("exec_command(cmd: 'git diff --stat')").detect())
			self.assertEqual(["git 'status'"], GitReadAudit("exec_command(cmd: 'git \\'status\\'')").detect())
			self.assertEqual([], GitReadAudit("exec_command(cmd: 'GIT_OPTIONAL_LOCKS=\\'0\\' git status')").detect())
			self.assertEqual(['git status'], GitReadAudit('exec_command(cmd: `git status`)').detect())
		self.assertEqual(5, m_unq.call_count)
	# @used-by :mod:`unittest`
	# @used-by pytest
	def test_file_uri_codec(self) -> None:
		from Df.Core.Codec.FileUriCodec import FileUriCodec
		self.assertFalse(hasattr(FileUriCodec, 'iter_step_output_paths'))
		self.assertFalse(hasattr(FileUriCodec, 'strip_local_file_scheme'))
		cases = (
			('file:///C:/a/b', 'C:/a/b'),
			('file:///C:/work/test%20file.md', 'C:/work/test file.md'),
			('file://localhost/C:/a/b', 'C:/a/b'),
			('file://LOCALHOST/C:/a/b', 'C:/a/b'),
			('file://localhost//D:/x.md', 'D:/x.md'),
			('file://C:/a/b', 'C:/a/b'),
			('file://C%3A/a/b', 'C:/a/b'),
			('file:///C%3A/a/b', 'C:/a/b'),
			('file:////D:/x.md', 'D:/x.md'),
			('file://///C:/a/b', 'C:/a/b'),
			('file://///D:/a%20b/c.md', 'D:/a b/c.md'),
			('file://server/share/x', '//server/share/x'),
			('file:////server/share/x', '//server/share/x'),
			('file:///usr/local/bin', '/usr/local/bin'),
			('file://localhost/usr/local/bin', '/usr/local/bin'),
		)
		for uri, expected in cases:
			self.assertEqual(expected, FileUriCodec.decode_file_uri(uri))
		self.assertEqual('C:/work/a.md', FileUriCodec.strip_local_file_scheme_prefix('file:///C:/work/a.md'))
		self.assertEqual('D:/x.md', FileUriCodec.strip_local_file_scheme_prefix('FILE:////D:/x.md'))
		self.assertEqual('prefix file:///C:/work/a.md', FileUriCodec.strip_local_file_scheme_prefix('prefix file:///C:/work/a.md'))
		self.assertEqual('file:///usr/local/bin', FileUriCodec.strip_local_file_scheme_prefix('file:///usr/local/bin'))
		self.assertEqual('C:\\work\\a.txt', FileUriCodec.strip_win_extended_prefix('\\\\?\\C:\\work\\a.txt'))
		self.assertEqual('\\\\server\\share\\a.txt', FileUriCodec.strip_win_extended_prefix('\\\\?\\UNC\\server\\share\\a.txt'))
		self.assertEqual('C:\\work\\a.txt', FileUriCodec.strip_win_extended_prefix('C:\\work\\a.txt'))
	# @used-by :mod:`unittest`
	# @used-by pytest
	def test_html_codec(self) -> None:
		from Df.Core.Codec.HtmlCodec import HtmlCodec
		self.assertEqual('a &lt; b &amp; "c" &#39;d&#39; &gt; e', HtmlCodec.escape_single_quoted_attr('a < b & "c" \'d\' > e'))
		self.assertEqual('123', HtmlCodec.escape_single_quoted_attr(123))
		self.assertEqual('a &lt; b &amp; &quot;c&quot; &#x27;d&#x27; &gt; e', HtmlCodec.escape_text('a < b & "c" \'d\' > e'))
		self.assertEqual('42', HtmlCodec.escape_text(42))
	# @used-by :mod:`unittest`
	# @used-by pytest
	def test_layering_invariants_ast(self) -> None:
		core_dir = SCRIPTS / 'Df' / 'Core' / 'Codec'
		harness_dir = SCRIPTS / 'Df' / 'Harness' / 'Codec'
		core_files = sorted(core_dir.glob('*.py'))
		harness_files = sorted(harness_dir.glob('*.py'))
		self.assertEqual(['FileUriCodec.py', 'HtmlCodec.py'], [p.name for p in core_files])
		# 2026-12-08 "Introduce PathUriCodec and migrate primary Harness path/URI consumers": https://github.com/dmitry-ai/harness/issues/623
		self.assertEqual(['MarkdownLinkCodec.py', 'PathUriCodec.py', 'ShellArgCodec.py'], [p.name for p in harness_files])
		stdlib = set(sys.stdlib_module_names) | {'__future__'}
		for py_file in core_files:
			for mod in self.__imported_modules(py_file):
				self.assertFalse(mod.startswith(('Df.Harness', 'agent_tools')), f'Forbidden import {mod} in {py_file}')
				self.assertIn(mod.split('.')[0], stdlib, f'Non-stdlib import {mod} in {py_file}')
		for py_file in harness_files:
			for mod in self.__imported_modules(py_file):
				top = mod.split('.')[0]
				self.assertTrue(top in stdlib or mod.startswith('Df.Core.Codec'), f'Forbidden import {mod} in {py_file}')
	# @used-by :mod:`unittest`
	# @used-by pytest
	def test_markdown_link_codec(self) -> None:
		from Df.Harness.Codec.MarkdownLinkCodec import MarkdownLinkCodec
		self.assertEqual('a\\\\\\[b\\]\\\\c', MarkdownLinkCodec.escape_label('a\\[b]\\c'))
		self.assertEqual('docs/readme.md', MarkdownLinkCodec.format_destination('docs/readme.md'))
		self.assertEqual('<docs/my file.md>', MarkdownLinkCodec.format_destination('docs/my file.md'))
		self.assertEqual('<docs/a(1).md>', MarkdownLinkCodec.format_destination('docs/a(1).md'))
		self.assertEqual('<docs/a\tb.md>', MarkdownLinkCodec.format_destination('docs/a\tb.md'))
		self.assertEqual('[Read \\[me\\]](<docs/a (1).md>)', MarkdownLinkCodec.format_link('Read [me]', 'docs/a (1).md'))
		self.assertEqual('[docs/\\[x\\].md](docs/[x].md)', MarkdownLinkCodec.format_link(None, 'docs/[x].md'))
		self.assertEqual('[](a.md)', MarkdownLinkCodec.format_link('', 'a.md'))
		for bad_target in ('a <b>', 'a\rb.md', 'a\nb.md', 'a<b.md', 'a>b.md'):
			with self.assertRaises(ValueError):
				MarkdownLinkCodec.format_destination(bad_target)
			with self.assertRaises(ValueError):
				MarkdownLinkCodec.format_link('x', bad_target)
	# @used-by :mod:`unittest`
	# @used-by pytest
	def test_shell_arg_codec(self) -> None:
		from Df.Harness.Codec.ShellArgCodec import ShellArgCodec
		for token, expected in (('', ''), ('a', 'a'), ('git', 'git'), ('"unclosed', '"unclosed'), ("'mismatch\"", "'mismatch\""), ("''", ''), ("'git status'", 'git status'), ("'\\\\server\\share'", '\\\\server\\share'), ("'a\\'b'", "a\\'b"), ('""', ''), ('"git status"', 'git status'), ('"git -C \\"C:/repo\\" status"', 'git -C "C:/repo" status'), ('"C:\\\\dir\\\\file"', 'C:\\dir\\file'), ('"foo\\\\\\"bar"', 'foo\\"bar'), ('"foo\\\\\\\\\\"bar"', 'foo\\\\"bar'), ('"a\\nb"', 'a\\nb')):
			self.assertEqual(expected, ShellArgCodec.unquote(token))
		for token, expected in (('', ''), ('git', 'git'), ('"unclosed', '"unclosed'), ("'mismatch\"", "'mismatch\""), ("''", ''), ('""', ''), ('``', ''), ("'git \\'status\\''", "git 'status'"), ("'GIT_OPTIONAL_LOCKS=\\'0\\' git status'", "GIT_OPTIONAL_LOCKS='0' git status"), ('"git -C \\"C:/repo\\" status"', 'git -C "C:/repo" status'), ('`git status`', 'git status'), ('`git \\`status\\``', 'git `status`'), ('"foo\\\\\\"bar"', 'foo\\"bar'), ("'a\\\\\\'b'", "a\\'b"), ('"C:\\\\dir\\\\file"', 'C:\\dir\\file')):
			self.assertEqual(expected, ShellArgCodec.unquote_literal(token))
if '__main__' == __name__:
	unittest.main()
