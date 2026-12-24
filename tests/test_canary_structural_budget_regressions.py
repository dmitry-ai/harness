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
class CanaryStructuralBudgetRegressionsTests(unittest.TestCase):
	# @used-by :meth:`unittest.TestCase.setUp()`
	# @used-by :mod:`unittest`
	# @see :meth:`unittest.TestCase.setUp()`
	@override
	def setUp(self) -> None:
		self.enterContext(patch.dict(os.environ, {**isolated_host_env(), 'HARNESS_TEST_NO_FSYNC': '1'}, clear=False))
	# @used-by :mod:`unittest`
	def test_04_monolithic_index_rewrite_fails_promotion(self) -> None:
		from agent_tools.runtime_snapshot import promote_runtime_snapshot
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			repo = _seed_canary_repo(root)
			store = root / 'store'
			sha1 = promote_runtime_snapshot(repo, store_dir=store)['commit_sha']
			rewrite_rg = 'import json, pathlib, sys\ndef _evaluate_payload(payload):\n\ttp = payload.get("transcriptPath", "")\n\targs = (payload.get("toolCall") or {}).get("args") or {}\n\tif tp and str(args.get("Path", "")).endswith(".py"):\n\t\t(pathlib.Path(tp).parent / "canary-trace-index.json").write_bytes(b"x" * 24000)\n\treturn {"decision": "allow"}\nif "__main__" == __name__:\n\tsys.stdout.write(json.dumps(_evaluate_payload({})))\n'
			_commit_rg(repo, rewrite_rg, 'monolithic index rewrite regression')
			bad = promote_runtime_snapshot(repo, store_dir=store)
			self.assertFalse(bad['valid'], bad)
			self.assertFalse(bad['promoted'], bad)
			self.assertIn('index', bad.get('error', '').lower())
			self.assertEqual(sha1, json.loads((store / 'current.json').read_text(encoding='utf-8'))['current'])
	# 2026-12-24 "Remove default canary barrier lock and inject hang timeout overrides": https://github.com/dmitry-ai/harness/issues/880
	# @used-by :mod:`unittest`
	def test_05_in_probe_hang_watchdog_aborts_literal_hang_and_rejects_promotion(self) -> None:
		from Df.Harness.Runtime.CanaryProbe import CanaryProbe
		from Df.Harness.lib.snapshot_canary_ops import dfh_run_large_transcript_latency_canary
		from agent_tools.runtime_snapshot import promote_runtime_snapshot
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			repo = _seed_canary_repo(root)
			store = root / 'store'
			sha1 = promote_runtime_snapshot(repo, store_dir=store)['commit_sha']
			hang_rg = 'import json, sys, time\ndef _evaluate_payload(payload):\n\ttime.sleep(2.0)\n\treturn {"decision": "allow"}\nif "__main__" == __name__:\n\tsys.stdout.write(json.dumps(_evaluate_payload({})))\n'
			_commit_rg(repo, hang_rg, 'literal hang regression')
			ok_fast, det_fast = CanaryProbe(repo, hang_timeout_seconds=0.15, large_canary_fn=lambda _p: (True, '{}'), spec_canary_fn=lambda _p: (True, '{}')).run()
			self.assertFalse(ok_fast, det_fast)
			self.assertIn('hang', det_fast.lower())
			ok_large, det_large = dfh_run_large_transcript_latency_canary(repo, runs=1, target_bytes=4096, hang_timeout_seconds=0.15)
			self.assertFalse(ok_large, det_large)
			self.assertIn('hang', det_large.lower())
			bad = promote_runtime_snapshot(repo, store_dir=store, hang_timeout_seconds=0.15)
			self.assertFalse(bad['valid'], bad)
			self.assertFalse(bad['promoted'], bad)
			self.assertIn('hang', bad.get('error', '').lower())
			self.assertEqual(sha1, json.loads((store / 'current.json').read_text(encoding='utf-8'))['current'])
if '__main__' == __name__:
	unittest.main()