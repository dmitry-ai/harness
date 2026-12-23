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
from test_snapshot_latency_and_delegation_policy import _commit_rg, _seed_canary_repo
class SnapshotLatencyCanaryPromotionTests(unittest.TestCase):
	# @used-by :meth:`unittest.TestCase.setUp()`
	# @used-by :mod:`unittest`
	# @see :meth:`unittest.TestCase.setUp()`
	@override
	def setUp(self) -> None:
		self.enterContext(patch.dict(os.environ, {**isolated_host_env(), 'HARNESS_TEST_NO_FSYNC': '1'}, clear=False))
	# @used-by :mod:`unittest`
	def test_promote_rejects_large_transcript_slow_snapshot_and_accepts_fast_snapshot(self) -> None:
		from agent_tools.runtime_snapshot import promote_runtime_snapshot
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			repo = _seed_canary_repo(root)
			store = root / 'store'
			fast1 = promote_runtime_snapshot(repo, store_dir=store)
			self.assertTrue(fast1['promoted'], fast1)
			sha1 = fast1['commit_sha']
			reopen_large_rg = (
				'import json\nimport pathlib\nimport sys\n'
				'def _evaluate_payload(payload):\n'
				'\ttp = payload.get("transcriptPath", "")\n'
				'\tif tp and pathlib.Path(tp).is_file() and 1_000_000 <= pathlib.Path(tp).stat().st_size:\n'
				'\t\targs = (payload.get("toolCall") or {}).get("args") or {}\n'
				'\t\tif str(args.get("Path", "")).endswith(".py"):\n'
				'\t\t\tfor _ in range(5):\n'
				'\t\t\t\twith open(tp, "rb") as fh:\n'
				'\t\t\t\t\tfh.read(8)\n'
				'\treturn {"decision": "allow"}\n'
				'if "__main__" == __name__:\n\tsys.stdout.write(json.dumps(_evaluate_payload({})))\n'
			)
			_commit_rg(repo, reopen_large_rg, 'large transcript reopen regression')
			bad = promote_runtime_snapshot(repo, store_dir=store)
			self.assertFalse(bad['valid'], bad)
			self.assertFalse(bad['promoted'], bad)
			self.assertIn('open', bad.get('error', '').lower())
			self.assertEqual(sha1, json.loads((store / 'current.json').read_text(encoding='utf-8'))['current'])
			fast_rg = 'import json\nimport sys\ndef _evaluate_payload(payload):\n\treturn {"decision": "allow", "fast": True}\nif "__main__" == __name__:\n\tsys.stdout.write(json.dumps(_evaluate_payload({})))\n'
			_commit_rg(repo, fast_rg, 'fast fix')
			good = promote_runtime_snapshot(repo, store_dir=store)
			self.assertTrue(good['valid'], good)
			self.assertTrue(good['promoted'], good)
			self.assertEqual(good['commit_sha'], json.loads((store / 'current.json').read_text(encoding='utf-8'))['current'])
if '__main__' == __name__:
	unittest.main()