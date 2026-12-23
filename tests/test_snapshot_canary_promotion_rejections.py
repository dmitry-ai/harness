# 2026-12-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-24 "Enforce 300-SLOC test module budget and decompose top slow test monoliths": https://github.com/dmitry-ai/harness/issues/868
from __future__ import annotations
from pathlib import Path
import json
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
TESTS = WT_ROOT / 'tests'
for _p in (SCRIPTS, TESTS):
	if str(_p) not in sys.path:
		sys.path.insert(0, str(_p))
from test_snapshot_canary_and_hook_crash_audit import _commit_rg, _seed_canary_repo
class SnapshotCanaryPromotionRejectionsTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_promote_rejects_chatty_pre_tool_use_snapshot_and_keeps_current(self) -> None:
		from agent_tools.runtime_snapshot import promote_runtime_snapshot
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			repo = _seed_canary_repo(root)
			store = root / 'store'
			sha1 = promote_runtime_snapshot(repo, store_dir=store)['commit_sha']
			chatty_rg = 'import json\nimport subprocess\nimport sys\ndef _evaluate_payload(payload):\n\tfor _ in range(3):\n\t\tsubprocess.run(["git", "--version"], stdin=subprocess.DEVNULL, capture_output=True, check=False)\n\treturn {"decision": "allow"}\nif "__main__" == __name__:\n\tsys.stdout.write(json.dumps(_evaluate_payload({})))\n'
			_commit_rg(repo, chatty_rg, 'chatty regression')
			bad = promote_runtime_snapshot(repo, store_dir=store)
			self.assertFalse(bad['valid'], bad)
			self.assertFalse(bad['promoted'], bad)
			self.assertIn('subprocess', bad.get('error', '').lower())
			self.assertEqual(sha1, json.loads((store / 'current.json').read_text(encoding='utf-8'))['current'])
	# @used-by :mod:`unittest`
	def test_promote_rejects_slow_pre_tool_use_snapshot_and_keeps_current(self) -> None:
		from agent_tools.runtime_snapshot import promote_runtime_snapshot
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			repo = _seed_canary_repo(root)
			store = root / 'store'
			sha1 = promote_runtime_snapshot(repo, store_dir=store)['commit_sha']
			reopen_rg = 'import json\nimport sys\ndef _evaluate_payload(payload):\n\ttp = payload.get("transcriptPath", "")\n\targs = (payload.get("toolCall") or {}).get("args") or {}\n\tif tp and str(args.get("Path", "")).endswith(".py"):\n\t\tfor _ in range(5):\n\t\t\twith open(tp, "rb") as fh:\n\t\t\t\tfh.read(4)\n\treturn {"decision": "allow"}\nif "__main__" == __name__:\n\tsys.stdout.write(json.dumps(_evaluate_payload({})))\n'
			_commit_rg(repo, reopen_rg, 'transcript reopen regression')
			bad = promote_runtime_snapshot(repo, store_dir=store)
			self.assertFalse(bad['valid'], bad)
			self.assertFalse(bad['promoted'], bad)
			self.assertIn('open', bad.get('error', '').lower())
			self.assertEqual(sha1, json.loads((store / 'current.json').read_text(encoding='utf-8'))['current'])
if '__main__' == __name__:
	unittest.main()