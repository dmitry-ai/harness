# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest import mock
from Df.Harness.Gate.HookWorkspaceLocator import HookWorkspaceLocator
from Df.Harness.Journal.JournalCoordinate import JournalCoordinate
from Df.Harness.Journal.JournalCoordinateResolver import JournalCoordinateResolver
from Df.Harness.Policy.JournalReferenceAttachmentReader import JournalReferenceAttachmentReader
from Df.Harness.lib.grounding import dfh_classify_provenance_tier
from Df.Harness.lib.path_resolve import dfh_project_paths, dfh_var_value
import atexit
import shutil
import tempfile
import unittest
# 2026-12-30
# "Implement JournalCoordinate value object, JournalCoordinateResolver, and manual journal provenance":
# https://github.com/dmitry-ai/harness/issues/1412
class T184(unittest.TestCase):
	_TMP = Path(tempfile.mkdtemp(prefix='df_t184_')).resolve()
	atexit.register(shutil.rmtree, _TMP, True)
	# 2026-12-30
	# "Implement JournalCoordinate value object, JournalCoordinateResolver, and manual journal provenance":
	# https://github.com/dmitry-ai/harness/issues/1412
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		c1 = JournalCoordinate.parse_one('ꙮ.634')
		self.assertEqual((None, False, '≺', 634, ''), (c1.project, c1.is_manual, c1.side, c1.step, c1.section))
		c2 = JournalCoordinate.parse_one('ꙮM.217')
		self.assertEqual((None, True, '≺', 217, ''), (c2.project, c2.is_manual, c2.side, c2.step, c2.section))
		c3 = JournalCoordinate.parse_one('ꙮ.≻.634')
		self.assertEqual((None, False, '≻', 634, ''), (c3.project, c3.is_manual, c3.side, c3.step, c3.section))
		c4 = JournalCoordinate.parse_one('ꙮM.req.217.9')
		self.assertEqual((None, True, '≻', 217, '9'), (c4.project, c4.is_manual, c4.side, c4.step, c4.section))
		c5 = JournalCoordinate.parse_one('NGP.ꙮM.49.2.1')
		self.assertEqual(('NGP', True, '≺', 49, '2.1'), (c5.project, c5.is_manual, c5.side, c5.step, c5.section))
		c6 = JournalCoordinate.parse_one('P.H.ꙮ.res.3')
		self.assertEqual(('P.H', False, '≺', 3, ''), (c6.project, c6.is_manual, c6.side, c6.step, c6.section))
		c7 = JournalCoordinate.parse_one('NGP.ꙮM')
		self.assertEqual(('NGP', True, '≺', None, ''), (c7.project, c7.is_manual, c7.side, c7.step, c7.section))
	# 2026-12-30
	# "Implement JournalCoordinate value object, JournalCoordinateResolver, and manual journal provenance":
	# https://github.com/dmitry-ai/harness/issues/1412
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		b1 = JournalCoordinate.parse_spec('{ꙮM.217, ꙮ.634}')
		self.assertEqual([('ꙮM.217', True, 217), ('ꙮ.634', False, 634)], [(c.canonical_label, c.is_manual, c.step) for c in b1])
		b2 = JournalCoordinate.parse_spec('{{ꙮ.51, ꙮM.1}}')
		self.assertEqual([51, 1], [c.step for c in b2])
		b3 = JournalCoordinate.parse_spec('M.{ꙮ.51, ꙮM.1}')
		self.assertEqual([('M', False, 51), ('M', True, 1)], [(c.project, c.is_manual, c.step) for c in b3])
		ex = JournalCoordinate.extract_from_text('Делай ꙮ.635 и сверься с ꙮM.≻.217.9, а также NGP.ꙮM.49 (журнал ꙮ)')
		self.assertEqual([(None, False, '≺', 635, ''), (None, True, '≻', 217, '9'), ('NGP', True, '≺', 49, '')], [(c.project, c.is_manual, c.side, c.step, c.section) for c in ex])
		with self.assertRaises(ValueError):
			JournalCoordinate.parse_one('not-a-coord')
	# 2026-12-30
	# "Implement JournalCoordinate value object, JournalCoordinateResolver, and manual journal provenance":
	# https://github.com/dmitry-ai/harness/issues/1412
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		root, ext = (self._TMP / 't3_proj', self._TMP / 't3_ngp')
		for d in (root / 'ꙮ/≺/21–40', root / 'ꙮ/≻/21–40', root / '🕮/ꙮM/≺/1-20', ext / '🕮/ꙮM/≺/41–60'):
			d.mkdir(parents=True)
		hdr = '```json\n{\n\t"Time": "2026-12-30",\n\t"Project": {"Name": "T", "Path": "C:/t"},\n\t"Journal": "ꙮ"\n}\n```\n\n'
		(root / 'ꙮ/≺/21–40/25.md').write_text(f'{hdr}# 1. Intro\nBody 1.\n## 1.2 Details\nSecret detail.\n', encoding='utf-8')
		(root / 'ꙮ/≻/21–40/25.md').write_text('User ask 25', encoding='utf-8')
		(root / '🕮/ꙮM/≺/1-20/3.md').write_text('# 1\nManual hyphen bucket', encoding='utf-8')
		(ext / '🕮/ꙮM/≺/41–60/49.md').write_text('# 1\nNGP manual entry', encoding='utf-8')
		r0 = JournalCoordinateResolver.read_entry(JournalCoordinate.parse_one('ꙮ.25'), root)
		r0_raw = JournalCoordinateResolver.read_entry(JournalCoordinate.parse_one('ꙮ.25'), root, options={'raw_header': True})
		self.assertTrue(r0['ok'] and 'ꙮ' == r0['metadata']['Journal'] and ('```json' not in r0['text']) and r0_raw['text'].startswith('```json'))
		r1 = JournalCoordinateResolver.read_entry(JournalCoordinate.parse_one('ꙮ.25.1.2'), root, options={'include_request': True})
		self.assertTrue(r1['ok'] and 'Secret detail.' in r1['text'] and 'User ask 25' == r1['request_text'])
		r2 = JournalCoordinateResolver.read_entry(JournalCoordinate.parse_one('ꙮM.3'), root)
		self.assertTrue(r2['ok'] and 'Manual hyphen bucket' in r2['text'])
		r3 = JournalCoordinateResolver.read_entry(JournalCoordinate.parse_one('NGP.ꙮM.49'), root, options={'project_map': {'NGP': ext}})
		self.assertTrue(r3['ok'] and 'NGP manual entry' in r3['text'])
		r4 = JournalCoordinateResolver.resolve(JournalCoordinate.parse_one('NGP.ꙮM.49'), root)
		self.assertEqual((False, 'unresolved_dynamic_project'), (r4['ok'], r4['error']))
	# 2026-12-30
	# "Implement JournalCoordinate value object, JournalCoordinateResolver, and manual journal provenance":
	# https://github.com/dmitry-ai/harness/issues/1412
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		root = self._TMP / 't4_v1'
		(root / 'ꙮ/res').mkdir(parents=True)
		(root / 'ꙮ/req').mkdir(parents=True)
		(root / 'ꙮ/res/7.md').write_text('V1 response 7', encoding='utf-8')
		(root / 'ꙮ/req/7.md').write_text('V1 request 7', encoding='utf-8')
		r_res = JournalCoordinateResolver.read_entry(JournalCoordinate.parse_one('ꙮ.7'), root)
		r_req = JournalCoordinateResolver.read_entry(JournalCoordinate.parse_one('ꙮ.≻.7'), root)
		r_root = JournalCoordinateResolver.resolve(JournalCoordinate.parse_one('ꙮ'), root)
		self.assertEqual(('V1 response 7', 'V1 request 7'), (r_res['text'], r_req['text']))
		self.assertEqual((True, 'root', 1, 7, 7), (r_root['ok'], r_root['kind'], r_root['res_steps']['count'], r_root['res_steps']['min'], r_root['res_steps']['max']))
		atts, _ = JournalReferenceAttachmentReader.load_for_turn(root, [{'text': 'Check ꙮ.≻.7 and ꙮ.7'}])
		self.assertEqual(2, len(atts))
		self.assertEqual(('ꙮ.≻.7', 'V1 request 7'), (atts[0]['label'], atts[0]['text']))
	# 2026-12-30
	# "Implement JournalCoordinate value object, JournalCoordinateResolver, and manual journal provenance":
	# https://github.com/dmitry-ai/harness/issues/1412
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		self.assertEqual('ꙮM', dfh_var_value('MANUAL_JOURNAL_DIR_NAME'))
		root = self._TMP / 't5_v2'
		(root / 'ꘖ').mkdir(parents=True)
		(root / 'ꘖ/paths.json').write_text('{"fs_version":2,"journal_version":3,"profile":"v2"}', encoding='utf-8')
		pp = dfh_project_paths(root, exact_root=True)
		self.assertEqual(root / '🕮/ꙮM', pp.path('manual_journal_dir'))
		self.assertEqual(root / '🕮/ꙮM/≻', pp.path('manual_journal_req_dir'))
		self.assertEqual(root / '🕮/ꙮM/≺', pp.path('manual_journal_res_dir'))
		self.assertEqual('tier_0', dfh_classify_provenance_tier(root / '🕮/ꙮM/≻/1–20/1.md'))
		self.assertEqual('tier_2', dfh_classify_provenance_tier(root / '🕮/ꙮM/≺/1–20/1.md'))
		self.assertEqual('tier_0', dfh_classify_provenance_tier(root / 'ꙮ/≻/1–20/1.md'))
		self.assertEqual('tier_2', dfh_classify_provenance_tier(root / 'ꙮ/≺/1–20/1.md'))
		self.assertTrue(JournalCoordinateResolver.is_readonly_journal_path(root / '🕮/ꙮM/≺/1–20/1.md'))
		self.assertTrue(JournalCoordinateResolver.is_readonly_journal_path(root / '🕮/ꙮL/old.md'))
		self.assertFalse(JournalCoordinateResolver.is_readonly_journal_path(root / 'ꘖ/data/turns/a.json'))
	# 2026-12-30
	# "Implement JournalCoordinate value object, JournalCoordinateResolver, and manual journal provenance":
	# https://github.com/dmitry-ai/harness/issues/1412
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		bad = 'path/to/NGP.ꙮ.634 https://example.com/NGP.ꙮ.634 Проект.ꙮ.634 ..ꙮ.634 ꙮ.634.2a ꙮ.634.1.2a ꙮ.634a'
		self.assertEqual((), JournalCoordinate.extract_from_text(bad, require_step=False))
		br = JournalCoordinate.extract_from_text('NGP.{ꙮ.51, ꙮM.1}.')
		self.assertEqual([('NGP', False, 51), ('NGP', True, 1)], [(c.project, c.is_manual, c.step) for c in br])
		self.assertEqual((), JournalCoordinate.extract_from_text('NGP.{ꙮ.51, ꙮM.1}.', local_only=True))
		root = self._TMP / 't6_sym'
		(root / '🕮/ꙮM/≺/1–20').mkdir(parents=True)
		(root / '🕮/ꙮM/≺/1–20/3.md').write_text('Manual 3', encoding='utf-8')
		(root / 'ꙮ/≺/1–20').mkdir(parents=True)
		(root / 'ꙮ/≺/1–20/7.md').write_text('Local 7', encoding='utf-8')
		many_ext = ' '.join((f'NGP.ꙮ.{i}' for i in range(1, 11))) + ' ꙮ.7'
		atts, _ = JournalReferenceAttachmentReader.load_for_turn(root, [{'text': many_ext}])
		self.assertEqual([('ꙮ.7', 'Local 7')], [(a['label'], a['text']) for a in atts])
		book_dir = (root / '🕮').resolve()
		with mock.patch.object(HookWorkspaceLocator, 'is_link', side_effect=lambda p: Path(p).resolve() == book_dir):
			self.assertFalse(JournalCoordinateResolver.resolve(JournalCoordinate.parse_one('ꙮM'), root)['ok'])
			self.assertFalse(JournalCoordinateResolver.resolve(JournalCoordinate.parse_one('ꙮM.3'), root)['ok'])
		self.assertIsNone(JournalCoordinateResolver.classify_journal_provenance(root / 'ꙮ/req'))
		self.assertIsNone(JournalCoordinateResolver.classify_journal_provenance(root / '🕮/ꙮM/res'))
if '__main__' == __name__:
	unittest.main()