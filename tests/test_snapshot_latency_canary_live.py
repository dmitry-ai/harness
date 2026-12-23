# 2026-12-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-24 "Enforce 300-SLOC test module budget and decompose top slow test monoliths": https://github.com/dmitry-ai/harness/issues/868
from __future__ import annotations
from datetime import datetime, timedelta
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
from test_snapshot_latency_and_delegation_policy import _commit_rg, _seed_canary_repo, _write_fallback_lines
class SnapshotLatencyCanaryLiveTests(unittest.TestCase):
	# @used-by :meth:`unittest.TestCase.setUp()`
	# @used-by :mod:`unittest`
	# @see :meth:`unittest.TestCase.setUp()`
	@override
	def setUp(self) -> None:
		self.enterContext(patch.dict(os.environ, {**isolated_host_env(), 'HARNESS_TEST_NO_FSYNC': '1'}, clear=False))
	# @used-by :mod:`unittest`
	def test_fallback_spike_blocks_promotion_only_when_strict_and_ignores_historical_lines(self) -> None:
		from agent_tools.runtime_snapshot import promote_runtime_snapshot
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			repo = _seed_canary_repo(root)
			store = root / 'store'
			r1 = promote_runtime_snapshot(repo, store_dir=store)
			self.assertTrue(r1['promoted'], r1)
			self.assertEqual(0, r1['fallback_audit']['new_timeout_count'])
			self.assertFalse(r1['fallback_audit']['spike_detected'])
			t_ptr1 = datetime.fromisoformat(json.loads((store / 'current.json').read_text(encoding='utf-8'))['updated_at'])
			old_entries = [(t_ptr1 - timedelta(seconds=20 - i), 'TimeoutError: Hook watchdog timeout after 6s') for i in range(6)]
			old_entries.append((t_ptr1, 'TimeoutError: Hook watchdog timeout after 6s'))
			_write_fallback_lines(store, old_entries)
			_commit_rg(repo, 'import json\nimport sys\ndef _evaluate_payload(payload):\n\treturn {"decision": "allow", "v": 2}\nif "__main__" == __name__:\n\tsys.stdout.write(json.dumps(_evaluate_payload({})))\n', 'v2')
			r2 = promote_runtime_snapshot(repo, store_dir=store, fail_on_fallback_spike=True)
			self.assertTrue(r2['promoted'], r2)
			sha2 = r2['commit_sha']
			t_ptr2 = datetime.fromisoformat(json.loads((store / 'current.json').read_text(encoding='utf-8'))['updated_at'])
			new_entries = old_entries + [(t_ptr2 + timedelta(seconds=1 + i), 'RuntimeError: boom') for i in range(2)] + [(t_ptr2 + timedelta(seconds=10 + i), 'TimeoutError: Hook watchdog timeout after 6s') for i in range(5)]
			_write_fallback_lines(store, new_entries)
			_commit_rg(repo, 'import json\nimport sys\ndef _evaluate_payload(payload):\n\treturn {"decision": "allow", "v": 3}\nif "__main__" == __name__:\n\tsys.stdout.write(json.dumps(_evaluate_payload({})))\n', 'v3')
			blocked = promote_runtime_snapshot(repo, store_dir=store, fail_on_fallback_spike=True)
			self.assertFalse(blocked['valid'], blocked)
			self.assertFalse(blocked['promoted'], blocked)
			self.assertEqual(5, blocked['fallback_audit']['new_timeout_count'])
			self.assertEqual(sha2, json.loads((store / 'current.json').read_text(encoding='utf-8'))['current'])
			hotfix = promote_runtime_snapshot(repo, store_dir=store, fail_on_fallback_spike=False)
			self.assertTrue(hotfix['promoted'], hotfix)
			self.assertTrue(hotfix['fallback_audit']['spike_detected'])
			self.assertEqual(5, hotfix['fallback_audit']['new_timeout_count'])
	# @used-by :mod:`unittest`
	def test_live_worktree_passes_large_transcript_latency_canary(self) -> None:
		from Df.Harness.Runtime.CanaryStructuralBudget import CanaryStructuralBudget
		from agent_tools.snapshot_latency_canary import LARGE_CANARY_MAX_MEDIAN_SECONDS, LARGE_CANARY_RUNS, LARGE_TRANSCRIPT_BYTES, run_large_transcript_latency_canary
		self.assertEqual(1.5, LARGE_CANARY_MAX_MEDIAN_SECONDS)
		ok, detail = run_large_transcript_latency_canary(WT_ROOT)
		self.assertTrue(ok, detail)
		meta = json.loads(detail)
		self.assertGreaterEqual(meta['transcript_bytes'], LARGE_TRANSCRIPT_BYTES)
		self.assertEqual(LARGE_CANARY_RUNS, meta['runs'])
		self.assertEqual(0, meta['scratch_opens'])
		self.assertLessEqual(meta['cold_code_opens'], CanaryStructuralBudget.MAX_COLD_CODE_OPENS)
		self.assertLessEqual(meta['index_bytes_written'], CanaryStructuralBudget.MAX_INDEX_WRITE_BYTES)
		self.assertEqual(0, meta['compactor_rescans'])
if '__main__' == __name__:
	unittest.main()