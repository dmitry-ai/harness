# 2026-12-08 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest import mock
import ast
import json
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
# 2026-12-08 "Introduce PathUriCodec and migrate primary Harness path/URI consumers": https://github.com/dmitry-ai/harness/issues/623
# @used-by :mod:`unittest`
class PathUriCodecTests(unittest.TestCase):
	# @used-by :meth:`PathUriCodecTests.test_layering_and_import_lightness()`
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
	def test_host_path_normalizer_and_ntfs_whitespace(self) -> None:
		from Df.Harness.Codec.PathUriCodec import PathUriCodec
		from Df.Harness.Git import HostPathNormalizer as hpn_mod
		self.assertIs(PathUriCodec.CYGDRIVE_RE, hpn_mod._CYGDRIVE_RE)
		cases = (
			('/cygdrive/c/work/test', Path('C:/work/test')),
			('/mnt/d/a/b.txt', Path('D:/a/b.txt')),
			('/cygdrive/e', Path('E:/')),
			('/cygdrive/e/', Path('E:/')),
			('\\cygdrive\\c\\work\\test', Path('C:/work/test')),
			(Path('/cygdrive/c/work/test'), Path('C:/work/test')),
			('/cygdrive/c/work/test\r\n', Path('C:/work/test')),
			('C:/work/test\n', Path('C:/work/test')),
			(' leading_dir/file.txt', Path(' leading_dir/file.txt')),
			('C:/work/trailing_space ', Path('C:/work/trailing_space ')),
			('/cygdrive/c/work/ lead_and_trail ', Path('C:/work/ lead_and_trail ')),
			(' /cygdrive/c/work/test', Path(' /cygdrive/c/work/test')),
		)
		for raw, expected in cases:
			self.assertEqual(expected, PathUriCodec.normalize_host_path(raw))
			self.assertEqual(str(expected), str(PathUriCodec.normalize_host_path(raw)))
		with mock.patch.object(PathUriCodec, 'normalize_host_path', wraps=PathUriCodec.normalize_host_path) as m_norm:
			self.assertEqual(' leading/file ', hpn_mod.HostPathNormalizer(' leading/file ').normalize().as_posix())
			self.assertEqual(Path('C:/work/file '), hpn_mod.HostPathNormalizer('/cygdrive/c/work/file ').normalize())
		self.assertEqual(2, m_norm.call_count)
	# @used-by :mod:`unittest`
	# @used-by pytest
	def test_iter_step_output_paths_and_trace_consumers(self) -> None:
		from Df.Harness.Codec.PathUriCodec import PathUriCodec
		from Df.Harness.Platform.Antigravity.TurnScanner import TurnScanner
		from Df.Harness.lib.completion_child_trace import _collect_following_outputs, dfh_scan_child_trace_turn
		p1 = 'C:/Users/u/brain/cid/.system_generated/steps/12/output.txt'
		p2 = 'D:/work/brain/cid/.system_generated/steps/99/output.txt'
		p3_raw = 'C:/Users/u\\sub/.system_generated/steps/7/output.txt'
		sample = f'Saved to <file:///{p1}> and "file:////{p2}" and `{p3_raw}` plus file:///{p3_raw} and file:///C:/other/out.txt'
		self.assertEqual([p1, p2, p3_raw.replace('\\', '/')], PathUriCodec.iter_step_output_paths(sample))
		self.assertEqual([], PathUriCodec.iter_step_output_paths(''))
		with mock.patch.object(PathUriCodec, 'iter_step_output_paths', wraps=PathUriCodec.iter_step_output_paths) as m_iter:
			reads: list[tuple[int, str]] = []
			scanner = TurnScanner.__new__(TurnScanner)
			scanner._TurnScanner__record_step_output_reads(sample, 4, reads)
			self.assertEqual([(4, p1), (4, p2), (4, p3_raw.replace('\\', '/'))], reads)
			rows = [
				{'step_index': 2, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'run_command', 'args': {'CommandLine': 'echo ok'}}]},
				{'step_index': 3, 'type': 'GENERIC', 'content': f'Full output: file:///{p1}'},
			]
			seg: dict[str, list] = {'file_reads': []}
			outs = _collect_following_outputs(rows, 0, 2, seg)
			self.assertEqual([f'Full output: file:///{p1}'], outs)
			self.assertEqual([(2, p1)], seg['file_reads'])
			with tempfile.TemporaryDirectory() as td:
				root = Path(td).resolve()
				trace = root / 'child.jsonl'
				trace.write_text('\n'.join((json.dumps(r) for r in rows)) + '\n', encoding='utf-8')
				scanned = dfh_scan_child_trace_turn(root, 'child-1', {'turns': [], 'source_file': str(trace)})
				self.assertEqual('child-child-1', scanned['turn_id'])
		self.assertEqual(3, m_iter.call_count)
	# @used-by :mod:`unittest`
	# @used-by pytest
	def test_layering_and_import_lightness(self) -> None:
		codec_file = SCRIPTS / 'Df' / 'Harness' / 'Codec' / 'PathUriCodec.py'
		self.assertTrue(codec_file.is_file(), f'Missing {codec_file}')
		stdlib = set(sys.stdlib_module_names) | {'__future__'}
		for mod in self.__imported_modules(codec_file):
			top = mod.split('.')[0]
			self.assertTrue(top in stdlib or 'Df.Core.Codec.FileUriCodec' == mod, f'Forbidden import {mod} in {codec_file}')
	# @used-by :mod:`unittest`
	# @used-by pytest
	def test_link_auditor_delegates_to_file_uri_codec(self) -> None:
		from Df.Core.Codec.FileUriCodec import FileUriCodec
		from Df.Harness.Research.LinkAuditor import LinkAuditor
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			target = root / 'my doc.md'
			target.write_text('# Intro\n\nBody.\n', encoding='utf-8')
			doc = root / 'index.md'
			enc_target = target.as_posix().replace(' ', '%20')
			uri = f'file:///{enc_target}#intro'
			doc.write_text(f'[Doc]({uri}) [Rel](<my doc.md#intro>) [Ext](https://example.com)\n', encoding='utf-8')
			with mock.patch.object(FileUriCodec, 'decode_file_uri', wraps=FileUriCodec.decode_file_uri) as m_dec:
				errs = LinkAuditor(doc).validate_file()
			self.assertEqual([], errs)
			self.assertGreaterEqual(m_dec.call_count, 1)
			unenc = f'[Doc](<file:///{target.as_posix()}>)\n'
			with mock.patch.object(FileUriCodec, 'strip_local_file_scheme_prefix', wraps=FileUriCodec.strip_local_file_scheme_prefix) as m_strip:
				self.assertEqual([], LinkAuditor.readable_link_issues(unenc, allow_unencoded_file_uri=True))
			self.assertEqual(1, m_strip.call_count)
	# @used-by :mod:`unittest`
	# @used-by pytest
	def test_local_uri_to_path_and_uri_lib_delegation(self) -> None:
		from Df.Core.Codec.FileUriCodec import FileUriCodec
		from Df.Harness.Codec.PathUriCodec import PathUriCodec
		from Df.Harness.lib import uri as uri_mod
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			sample = root / 'sub dir' / 'note.md'
			sample.parent.mkdir(parents=True)
			sample.write_text('ok', encoding='utf-8')
			enc_sample = sample.as_posix().replace(' ', '%20')
			enc_uri = f'file:///{enc_sample}'
			with mock.patch.object(FileUriCodec, 'decode_file_uri', wraps=FileUriCodec.decode_file_uri) as m_dec, mock.patch.object(FileUriCodec, 'strip_win_extended_prefix', wraps=FileUriCodec.strip_win_extended_prefix) as m_ext:
				self.assertEqual(sample, PathUriCodec.local_uri_to_path(enc_uri, require_absolute=True))
				self.assertEqual(sample, PathUriCodec.local_uri_to_path(f'FILE://///{sample.as_posix()}', require_absolute=True))
				self.assertEqual(sample, PathUriCodec.local_uri_to_path(sample, require_absolute=True))
				self.assertEqual(sample, PathUriCodec.local_uri_to_path('\\\\?\\' + str(sample), require_absolute=True))
			self.assertEqual(2, m_dec.call_count)
			self.assertEqual(8, m_ext.call_count)
			for bad in ('', None, 123):
				with self.assertRaisesRegex(ValueError, 'Missing workspace path'):
					PathUriCodec.local_uri_to_path(bad)
			with self.assertRaisesRegex(ValueError, 'Workspace path must be absolute'):
				PathUriCodec.local_uri_to_path('relative/path', require_absolute=True)
			self.assertTrue(PathUriCodec.local_uri_to_path('relative/path', require_absolute=False).is_absolute())
			with mock.patch.object(PathUriCodec, 'local_uri_to_path', wraps=PathUriCodec.local_uri_to_path) as m_loc, mock.patch.object(FileUriCodec, 'strip_win_extended_prefix', wraps=FileUriCodec.strip_win_extended_prefix) as m_win:
				self.assertEqual(sample, uri_mod.dfh_local_uri_to_path(enc_uri, require_absolute=True))
				self.assertEqual('C:\\a', uri_mod._strip_win_extended_prefix('\\\\?\\C:\\a'))
			m_loc.assert_called_once_with(enc_uri, require_absolute=True)
			self.assertGreaterEqual(m_win.call_count, 1)
	# @used-by :mod:`unittest`
	# @used-by pytest
	def test_strip_local_file_scheme_and_journal_delegation(self) -> None:
		from Df.Harness.Codec.PathUriCodec import PathUriCodec
		from Df.Harness.lib import journal as j_mod, journal_core as jc_mod
		text = 'See file:///C:/a/b.md and FILE:////D:/x.md plus file:///usr/local/bin  \r\n'
		expected = 'See C:/a/b.md and D:/x.md plus file:///usr/local/bin'
		self.assertEqual(expected, PathUriCodec.strip_local_file_scheme(text))
		self.assertEqual('', PathUriCodec.strip_local_file_scheme(''))
		with mock.patch.object(PathUriCodec, 'strip_local_file_scheme', wraps=PathUriCodec.strip_local_file_scheme) as m_strip:
			self.assertEqual(expected, j_mod.dfh_strip_local_file_scheme(text))
			self.assertEqual(expected, jc_mod.dfh_strip_local_file_scheme(text))
		self.assertEqual(2, m_strip.call_count)
if '__main__' == __name__:
	unittest.main()
