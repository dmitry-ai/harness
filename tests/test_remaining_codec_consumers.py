# 2026-12-08 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest import mock
import sys
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
# 2026-12-08 "Migrate remaining codec consumers and replace ConditionAuditor string unescaping": https://github.com/dmitry-ai/harness/issues/624
# @used-by :mod:`unittest`
class RemainingCodecConsumersTests(unittest.TestCase):
	# @used-by :meth:`RemainingCodecConsumersTests.test_condition_auditor_structural_session_modes()`
	@staticmethod
	def __audit_session(mode: str, result, *, tool_name: str='browser_get_state') -> list[str]:
		from Df.Harness.Experiment.ConditionAuditor import ConditionAuditor
		ev = {'id': 'e1', 'name': tool_name, 'successful': True, 'arguments': {}, 'result': result}
		run = {'requirement': {'method': 'browser_scenario'}, 'conditions': {'session': {'mode': mode, 'verification': 'verified', 'evidence': ['a1']}}}
		return ConditionAuditor(run, {'a1': {'id': 'a1'}}, lambda _ids: [ev]).issues()
	# @used-by :mod:`unittest`
	# @used-by pytest
	def test_completion_links_and_markdown_decode_file_uri(self) -> None:
		from Df.Core.Codec.FileUriCodec import FileUriCodec
		from Df.Harness.lib import completion_links as cl, markdown as md
		with mock.patch.object(FileUriCodec, 'decode_file_uri', wraps=FileUriCodec.decode_file_uri) as m_uri:
			for href, expected in (
				('file:///C:/a/b%20c.md#L1', 'C:/a/b c.md'),
				('file://LOCALHOST/C:/a/b.md', 'C:/a/b.md'),
				('file://C:/a/b.md', 'C:/a/b.md'),
				('file://server/share/a%20b.md#sec', '//server/share/a b.md'),
				('file:////D:/x.md', 'D:/x.md'),
			):
				self.assertEqual(expected, cl._normalize_file_href_path(href, cl.urlsplit(href), False))
			self.assertEqual('C:/a/b c.md', cl._normalize_file_href_path('C:/a/b%20c.md#L1', cl.urlsplit('C:/a/b%20c.md#L1'), True))
			self.assertEqual('doc 1.md', cl._normalize_file_href_path('doc%201.md#h', cl.urlsplit('doc%201.md#h'), False))
		self.assertEqual(5, m_uri.call_count)
		with mock.patch.object(FileUriCodec, 'decode_file_uri', wraps=FileUriCodec.decode_file_uri) as m_md:
			self.assertEqual('C:/a/b c.md', md.dfh_decode_file_uri('file:///C:/a/b%20c.md#sec'))
			self.assertEqual('C:/a/b.txt', md.dfh_decode_file_uri('file://LOCALHOST/C:/a/b.txt', reject_remote=True))
			self.assertEqual('D:/x.md', md.dfh_decode_file_uri('file:////D:/x.md'))
			self.assertEqual('//server/share/a.md', md.dfh_decode_file_uri('file://server/share/a.md', reject_remote=False))
			self.assertEqual('KB/note 1.md', md.dfh_decode_file_uri('KB/note%201.md#top'))
			with self.assertRaises(ValueError):
				md.dfh_decode_file_uri('file://remote-host/share/a.md', reject_remote=True)
		self.assertEqual(4, m_md.call_count)
	# @used-by :mod:`unittest`
	# @used-by pytest
	def test_condition_auditor_structural_session_modes(self) -> None:
		from Df.Harness.Experiment import ConditionAuditor as ca_mod
		from Df.Harness.Experiment.RunValidator import RunValidator
		self.assertIs(ca_mod.MODE_PATTERNS, RunValidator.MODE_PATTERNS)
		self.assertNotIn('re', ca_mod.__dict__)
		self.assertTrue(ca_mod.MODE_PATTERNS and all((isinstance(entry, tuple) and 2 == len(entry) and isinstance(entry[0], tuple) and bool is type(entry[1]) for entry in ca_mod.MODE_PATTERNS.values())))
		self.assertEqual([], self.__audit_session('incognito', {'incognito': True}))
		self.assertEqual([], self.__audit_session('incognito', [{'type': 'text', 'text': '{"incognito": true}'}]))
		self.assertEqual([], self.__audit_session('normal', {'isIncognito': False}))
		self.assertEqual([], self.__audit_session('normal', {'content': [{'type': 'text', 'text': 'Context:\n{"context": {"isIncognito": false}}\nDone'}]}))
		self.assertEqual([], self.__audit_session('isolated', {'isolated': True}))
		self.assertEqual([], self.__audit_session('isolated', '{"payload": "{\\"isolated\\": true}"}'))
		for mode, bad_result in (
			('incognito', {'incognito': False}),
			('incognito', {'note': 'spoofed "incognito": true in plain text'}),
			('incognito', {'incognito': 1}),
			('incognito', {'incognito': 'true'}),
			('normal', {'isIncognito': 0}),
			('normal', {'note': 'spoofed "isIncognito": false in plain text'}),
			('isolated', {'isolated': False}),
			('unknown', {'incognito': True}),
		):
			self.assertTrue(self.__audit_session(mode, bad_result), (mode, bad_result))
		self.assertTrue(self.__audit_session('incognito', {'incognito': True}, tool_name='read_browser_dom'))
	# @used-by :mod:`unittest`
	# @used-by pytest
	def test_file_uri_codec_decode_percent_and_research_helpers(self) -> None:
		from Df.Core.Codec.FileUriCodec import FileUriCodec
		from Df.Harness.Codec.MarkdownLinkCodec import MarkdownLinkCodec
		from Df.Harness.lib import research as res
		self.assertEqual('C:/a%20b/%EA%98%96%23x.md', FileUriCodec.decode_file_uri('file:///C:/a%20b/%EA%98%96%23x.md', decode_percent=False))
		self.assertEqual('D:/a%20b.md', FileUriCodec.decode_file_uri('file:////D:/a%20b.md', decode_percent=False))
		self.assertEqual('C:/a%20b.md', FileUriCodec.decode_file_uri('file://LOCALHOST/C:/a%20b.md', decode_percent=False))
		self.assertEqual('C:/a%20b.md', FileUriCodec.decode_file_uri('file://C:/a%20b.md', decode_percent=False))
		self.assertEqual('//server/share/a%20b.md', FileUriCodec.decode_file_uri('file://server/share/a%20b.md', decode_percent=False))
		with mock.patch.object(FileUriCodec, 'decode_file_uri', wraps=FileUriCodec.decode_file_uri) as m_uri:
			self.assertEqual('C:/work/a b/\ua616%23x.json', res.dfh_readable_reference('file:///C:/work/a%20b/%EA%98%96%23x.json'))
			self.assertEqual('C:/a b.md', res.dfh_readable_reference('file://LOCALHOST/C:/a%20b.md'))
			self.assertEqual('D:/a b.md', res.dfh_readable_reference('file:////D:/a%20b.md'))
			self.assertEqual('C:/a b.md', res.dfh_readable_reference('file://C:/a%20b.md'))
			self.assertEqual('//server/share/a b.md', res.dfh_readable_reference('file://server/share/a%20b.md'))
		self.assertEqual(5, m_uri.call_count)
		for call in m_uri.call_args_list:
			self.assertIs(False, call.kwargs.get('decode_percent'))
		with mock.patch.object(MarkdownLinkCodec, 'format_link', wraps=MarkdownLinkCodec.format_link) as m_fmt:
			link = res.dfh_markdown_link('Source [1]', 'file:///C:/work/a%20b/%EA%98%96.json')
			with self.assertRaises(ValueError):
				res.dfh_markdown_link('Bad', 'a<b>.md')
		self.assertEqual('[Source \\[1\\]](<C:/work/a b/\ua616.json>)', link)
		self.assertEqual(2, m_fmt.call_count)
	# @used-by :mod:`unittest`
	# @used-by pytest
	def test_outcome_parser_and_trace_common_file_uri_delegation(self) -> None:
		from Df.Core.Codec.FileUriCodec import FileUriCodec
		from Df.Harness.Tdd.OutcomeParser import OutcomeParser
		from Df.Harness.lib import trace_common as tc
		with mock.patch.object(FileUriCodec, 'decode_file_uri', wraps=FileUriCodec.decode_file_uri) as m_uri:
			self.assertEqual(Path('C:/demo/a b.log'), OutcomeParser.uri_to_local_path('file:///C:/demo/a%20b.log'))
			self.assertEqual(Path('C:/demo/a.log'), OutcomeParser.uri_to_local_path('file://C:/demo/a.log'))
			self.assertEqual(Path('D:/demo/a.log'), OutcomeParser.uri_to_local_path('file:////D:/demo/a.log'))
			self.assertEqual(Path('//server/share/a.log'), OutcomeParser.uri_to_local_path('file://server/share/a.log'))
			self.assertEqual(Path('C:/demo/a.log'), OutcomeParser.uri_to_local_path('C:/demo/a.log'))
			self.assertIsNone(OutcomeParser.uri_to_local_path(''))
		self.assertEqual(4, m_uri.call_count)
		with mock.patch.object(FileUriCodec, 'strip_win_extended_prefix', wraps=FileUriCodec.strip_win_extended_prefix) as m_strip:
			self.assertEqual('C:\\work\\a.txt', tc._strip_win_extended_prefix('\\\\?\\C:\\work\\a.txt'))
			self.assertEqual('\\\\srv\\sh\\a.txt', tc._strip_win_extended_prefix('\\\\?\\UNC\\srv\\sh\\a.txt'))
		self.assertEqual(2, m_strip.call_count)
		with mock.patch.object(FileUriCodec, 'decode_file_uri', wraps=FileUriCodec.decode_file_uri) as m_tc_uri, mock.patch.object(FileUriCodec, 'strip_win_extended_prefix', wraps=FileUriCodec.strip_win_extended_prefix) as m_tc_strip:
			p1 = tc.dfh_local_uri_to_path('file:///C:/work/test%201.md')
			p2 = tc.dfh_local_uri_to_path('FILE:////C:/work/test.md')
		self.assertEqual(Path('C:/work/test 1.md').resolve(), p1)
		self.assertEqual(Path('C:/work/test.md').resolve(), p2)
		self.assertEqual(2, m_tc_uri.call_count)
		self.assertGreaterEqual(m_tc_strip.call_count, 4)
	# @used-by :mod:`unittest`
	# @used-by pytest
	def test_shell_audit_unquote_and_cygdrive_dedup(self) -> None:
		from Df.Harness.Codec.ShellArgCodec import ShellArgCodec
		from Df.Harness.Git import HostPathNormalizer as hpn
		from agent_tools import git_gate, shell_audit
		self.assertIs(hpn._CYGDRIVE_RE, shell_audit._CYGDRIVE_RE)
		self.assertIs(hpn._CYGDRIVE_RE, git_gate._CYGDRIVE_RE)
		with mock.patch.object(ShellArgCodec, 'unquote', wraps=ShellArgCodec.unquote) as m_unq:
			for token, expected in (
				('"foo\\\\\\"bar"', 'foo\\"bar'),
				('"C:\\\\dir\\\\file"', 'C:\\dir\\file'),
				("'\\\\server\\share'", '\\\\server\\share'),
				("'a\\'b'", "a\\'b"),
				('`git status`', '`git status`'),
				('git', 'git'),
				('"unclosed', '"unclosed'),
			):
				self.assertEqual(expected, shell_audit._unquote(token))
		self.assertEqual(7, m_unq.call_count)
if '__main__' == __name__:
	unittest.main()
