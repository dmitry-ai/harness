# 2026-12-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-24 "Enforce 300-SLOC test module budget and decompose top slow test monoliths": https://github.com/dmitry-ai/harness/issues/868
from __future__ import annotations
from pathlib import Path
from typing import override
from unittest.mock import patch
import json
import os
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
TESTS = WT_ROOT / 'tests'
for _p in (SCRIPTS, TESTS):
	if str(_p) not in sys.path:
		sys.path.insert(0, str(_p))
from agent_tools.env_isolation_contracts import isolated_host_env
from test_canary_structural_budget import _commit_rg, _seed_canary_repo
class CanaryStructuralBudgetLiveTests(unittest.TestCase):
	# @used-by :meth:`unittest.TestCase.setUp()`
	# @used-by :mod:`unittest`
	# @see :meth:`unittest.TestCase.setUp()`
	@override
	def setUp(self) -> None:
		self.enterContext(patch.dict(os.environ, {**isolated_host_env(), 'HARNESS_TEST_NO_FSYNC': '1'}, clear=False))
	# @used-by :mod:`unittest`
	def test_06_live_worktree_passes_structural_canary_with_zero_scratch_opens_and_rescans(self) -> None:
		from Df.Harness.Runtime.CanaryProbe import CanaryProbe
		from Df.Harness.Runtime.CanaryStructuralBudget import CanaryStructuralBudget
		from Df.Harness.lib.snapshot_canary_ops import dfh_run_large_transcript_latency_canary
		ok_large, det_large = dfh_run_large_transcript_latency_canary(WT_ROOT)
		self.assertTrue(ok_large, det_large)
		meta = json.loads(det_large)
		self.assertGreaterEqual(meta['transcript_bytes'], CanaryStructuralBudget.LARGE_TRANSCRIPT_BYTES)
		self.assertEqual(CanaryStructuralBudget.LARGE_CANARY_RUNS, meta['runs'])
		self.assertEqual(0, meta['scratch_opens'])
		self.assertLessEqual(meta['table_md_opens'], CanaryStructuralBudget.MAX_COLD_CODE_OPENS)
		self.assertLessEqual(meta['cold_code_opens'], CanaryStructuralBudget.MAX_COLD_CODE_OPENS)
		self.assertLessEqual(meta['index_bytes_written'], CanaryStructuralBudget.MAX_INDEX_WRITE_BYTES)
		self.assertEqual(0, meta['compactor_rescans'])
		ok_all, det_all = CanaryProbe(WT_ROOT).run()
		self.assertTrue(ok_all, det_all)
	# @used-by :mod:`unittest`
	def test_07_large_canary_blocks_tabled_md_transcript_reopen_regression(self) -> None:
		from agent_tools.runtime_snapshot import promote_runtime_snapshot
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			repo = _seed_canary_repo(root)
			store = root / 'store'
			sha1 = promote_runtime_snapshot(repo, store_dir=store)['commit_sha']
			bad_tbl_rg = 'import json, sys\ndef _evaluate_payload(payload):\n\ttp = payload.get("transcriptPath", "")\n\targs = (payload.get("toolCall") or {}).get("args") or {}\n\tif tp and "| --- |" in str(args.get("Content", "")):\n\t\tfor _ in range(5):\n\t\t\twith open(tp, "rb") as fh:\n\t\t\t\tfh.read(8)\n\treturn {"decision": "allow"}\nif "__main__" == __name__:\n\tsys.stdout.write(json.dumps(_evaluate_payload({})))\n'
			_commit_rg(repo, bad_tbl_rg, 'tabled md reopen regression')
			bad = promote_runtime_snapshot(repo, store_dir=store)
			self.assertFalse(bad['valid'], bad)
			self.assertFalse(bad['promoted'], bad)
			self.assertIn('open', bad.get('error', '').lower())
			self.assertEqual(sha1, json.loads((store / 'current.json').read_text(encoding='utf-8'))['current'])
if '__main__' == __name__:
	unittest.main()