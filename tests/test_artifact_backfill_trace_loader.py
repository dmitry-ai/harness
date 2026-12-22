# 2026-12-22 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-22 "Delegate ArtifactBackfillReconciler trace-index loading to dfh_load_disk_index": https://github.com/dmitry-ai/harness/issues/836
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
import json
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
# @used-by :mod:`unittest`
class ArtifactBackfillTraceLoaderTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_load_ag_rows_delegates_to_dfh_load_disk_index(self) -> None:
		from Df.Harness.Journal.ArtifactBackfillReconciler import ArtifactBackfillReconciler
		from Df.Harness.lib import hook_trace_cache as htc
		with tempfile.TemporaryDirectory() as td:
			proj = Path(td).resolve() / 'proj'
			turns_dir = proj / '\ua616/data/turns'
			turns_dir.mkdir(parents=True)
			cid = '11111111-2222-4333-8444-555555555555'
			idx_path = turns_dir / f'{cid}-trace-index.json'
			idx_path.write_text(json.dumps({'offset': 10, 'rows': [{'step_index': 0, 'type': 'USER_INPUT'}]}), encoding='utf-8')
			combined = {'offset': 20, 'rows': [{'step_index': 0, 'type': 'USER_INPUT'}, {'step_index': 1, 'type': 'PLANNER_RESPONSE'}]}
			rec = ArtifactBackfillReconciler(proj)
			with patch.object(htc, 'dfh_load_disk_index', return_value=combined) as spy_load:
				rows = rec._ArtifactBackfillReconciler__load_ag_rows(cid, None, None)
			self.assertEqual(1, spy_load.call_count)
			self.assertEqual([0, 1], [int(r['step_index']) for r in rows])
if '__main__' == __name__:
	unittest.main()