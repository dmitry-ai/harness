# 2027-01-01 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch
# 2027-01-02
# "Route compaction recovery and arch review lookups to V3 contours (Slice B4)":
# https://github.com/dmitry-ai/harness/issues/1713
from Df.Harness.Arch.ReviewStorageRouter import ReviewStorageRouter
from Df.Harness.Research.BatchCollector import BatchCollector
from Df.Harness.Research.BrowserCollector import BrowserCollector
from Df.Harness.Research.Collector import Collector
from Df.Harness.Research.HttpCollector import HttpCollector
from Df.Harness.Text.SourceEvaluator import SourceEvaluator
# 2027-01-02
# "Route compaction recovery and arch review lookups to V3 contours (Slice B4)":
# https://github.com/dmitry-ai/harness/issues/1713
from Df.Harness.lib import completion_compaction
from Df.Harness.lib.text_sources import SOURCE_MAX_AGE
from agent_tools import research
import inspect
import json
import tempfile
import unittest
# 2027-01-01 "Set external source freshness SOURCE_MAX_AGE to 7 days across collectors and evaluator":
# https://github.com/dmitry-ai/harness/issues/1663
class T253(unittest.TestCase):
	# 2027-01-01 "Set external source freshness SOURCE_MAX_AGE to 7 days across collectors and evaluator":
	# https://github.com/dmitry-ai/harness/issues/1663
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		self.assertEqual(604800, SOURCE_MAX_AGE)
		for fn in (Collector.__init__, BrowserCollector.__init__, HttpCollector.__init__, BatchCollector.collect_browser_batch, BatchCollector.collect_http_batch, research.collect, research.collect_browser, research.collect_browser_batch, research.collect_http, research.collect_http_batch):
			self.assertEqual(604800, inspect.signature(fn).parameters['max_age'].default)
	# 2027-01-01 "Set external source freshness SOURCE_MAX_AGE to 7 days across collectors and evaluator":
	# https://github.com/dmitry-ai/harness/issues/1663
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		now = datetime(2027, 1, 10, 12, 0, tzinfo=timezone.utc)
		fresh_obs = (now - timedelta(days=6)).isoformat()
		stale_obs = (now - timedelta(days=8)).isoformat()
		url = 'https://example.test/docs#intro'
		spec = {'currency': 'current', 'currency_basis': 'live docs', 'url': url}
		with tempfile.TemporaryDirectory() as td:
			ev = SourceEvaluator(Path(td), f'See {url}', spec)
			with patch('Df.Harness.Text.SourceEvaluator.dfh_source_datetime', return_value=type('D', (datetime,), {'now': classmethod(lambda cls, tz=None: now)})), patch('Df.Harness.Text.SourceEvaluator.dfh_source_attempt', return_value=None):
				ev._SourceEvaluator__check_freshness({'final_url': 'https://example.test/docs', 'observed_at': fresh_obs})
				with self.assertRaisesRegex(ValueError, 'older than 7 days'):
					ev._SourceEvaluator__check_freshness({'final_url': 'https://example.test/docs', 'observed_at': stale_obs})
	# 2027-01-01 "Set external source freshness SOURCE_MAX_AGE to 7 days across collectors and evaluator":
	# https://github.com/dmitry-ai/harness/issues/1663
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		seen: list[float] = []
		fake = lambda *a, **kw: (seen.append(kw['max_age']), type('H', (), {'collect': lambda s: {'url': a[1]}})())[1]
		with tempfile.TemporaryDirectory() as td, patch('Df.Harness.Research.BatchCollector.HttpCollector', side_effect=fake):
			BatchCollector(Path(td), {'requests': [{'url': 'https://example.test/a'}]})._BatchCollector__run_plan_entry({'url': 'https://example.test/a'}, 0, {}, False)
		self.assertEqual([604800], seen)
	# 2027-01-02
	# "Route compaction recovery and arch review lookups to V3 contours (Slice B4)":
	# https://github.com/dmitry-ai/harness/issues/1713
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t4(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			v3 = Path(td).resolve() / 'v3'
			v3.mkdir(parents=True)
			self.assertEqual(v3, ReviewStorageRouter.extract_root_from_package_ref(f'{v3.as_posix()}/ꘖ/♺/arch-reviews/packages/p.json'))
			self.assertEqual(v3, ReviewStorageRouter.extract_root_from_package_ref(f'{v3.as_posix()}/ꘖ/Ⰿ/♕/arch-reviews/packages/p.json'))
	# 2027-01-02
	# "Route compaction recovery and arch review lookups to V3 contours (Slice B4)":
	# https://github.com/dmitry-ai/harness/issues/1713
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t5(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			v3 = Path(td).resolve() / 'v3'
			tdir = v3 / 'ꘖ/Ⰿ/♕/turns'
			tdir.mkdir(parents=True)
			(v3 / 'ꘖ/Ⰿ/♕/.v3-layout.json').write_text('{"version":3}\n', encoding='utf-8')
			rel_idx = completion_compaction.dfh_write_compaction_index_file(v3, 'tk2', {'compaction': {'occurred': True}}, {'occurred': True}, folder_fn=lambda r: r / 'ꘖ/Ⰿ/♕/turns', now_fn=lambda: 'now', json_fn=lambda d: json.dumps(d).encode('utf-8'))
			self.assertEqual('ꘖ/♺/turns/tk2/recovery/index.json', rel_idx)
			(v3 / 'ꘖ/♺/turns/tk2/checkpoint-recovery.json').write_text(json.dumps({'covered_checkpoint_step': 5, 'file_hashes': {}}), encoding='utf-8')
			st = completion_compaction.dfh_compaction_status(v3, 'tk2', {'compaction': {'checkpoint_steps': [5], 'last_checkpoint_step': 5, 'occurred': True, 'pre_checkpoint_tool_steps': [1], 'recovered_in_trace': False}}, folder_fn=lambda r: r / 'ꘖ/Ⰿ/♕/turns', read_fn=lambda p: json.loads(Path(p).read_text(encoding='utf-8')), is_deliv_fn=lambda _w, _r: False)
			self.assertTrue(st['verified'] and st['recovered_via_receipt'] and 'ꘖ/♺/turns/tk2/recovery/index.json' == st['index_file'])
			ev_path = (v3 / 'ꘖ/Ⰿ/♕/KB/Evidence/a.json').as_posix()
			self.assertEqual([ev_path], completion_compaction._collect_unreread_analysis_sources(['draft.md'], {ev_path.lower(): ev_path}, 'x/', v3, lambda _w, _r: True))
