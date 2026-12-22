# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# "Replace wall-clock canary thresholds with deterministic CanaryStructuralBudget":
# https://github.com/dmitry-ai/harness/issues/838
from __future__ import annotations
from pathlib import Path
from typing import override
from unittest.mock import patch
import json
import os
import subprocess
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
from git_fixture_cache import clone_template_committed_pair
# @used-by :meth:`CanaryStructuralBudgetTests.test_02_os_scheduler_sleep_without_io_regression_passes_promote_runtime_snapshot()`
# @used-by :meth:`CanaryStructuralBudgetTests.test_03_pure_python_reopen_regression_fails_promotion()`
# @used-by :meth:`CanaryStructuralBudgetTests.test_04_monolithic_index_rewrite_fails_promotion()`
# @used-by :meth:`CanaryStructuralBudgetTests.test_05_in_probe_hang_watchdog_aborts_literal_hang_and_rejects_promotion()`
# @used-by :meth:`CanaryStructuralBudgetTests.test_07_large_canary_blocks_tabled_md_transcript_reopen_regression()`
def _commit_rg(repo: Path, source: str, message: str) -> None:
	(repo / 'scripts/check_rules_and_server_gate.py').write_text(source, encoding='utf-8')
	_git(repo, 'add', 'scripts/check_rules_and_server_gate.py')
	_git(repo, 'commit', '--no-verify', '-m', message)
# @used-by :func:`_commit_rg()`
def _git(repo: Path, *args: str) -> str:
	proc = subprocess.run(['git', '--no-optional-locks', '-C', str(repo), *args], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=30, check=True)
	return (proc.stdout or '').strip()
# @used-by :meth:`CanaryStructuralBudgetTests.test_02_os_scheduler_sleep_without_io_regression_passes_promote_runtime_snapshot()`
# @used-by :meth:`CanaryStructuralBudgetTests.test_03_pure_python_reopen_regression_fails_promotion()`
# @used-by :meth:`CanaryStructuralBudgetTests.test_04_monolithic_index_rewrite_fails_promotion()`
# @used-by :meth:`CanaryStructuralBudgetTests.test_05_in_probe_hang_watchdog_aborts_literal_hang_and_rejects_promotion()`
# @used-by :meth:`CanaryStructuralBudgetTests.test_07_large_canary_blocks_tabled_md_transcript_reopen_regression()`
def _seed_canary_repo(base: Path) -> Path:
	repo = base / 'proj/\u2c0f/\u227b/\u2655/\u26ef'
	good_rg = 'import json\nimport sys\ndef _evaluate_payload(payload):\n\treturn {"decision": "allow"}\nif "__main__" == __name__:\n\tsys.stdout.write(json.dumps(_evaluate_payload({})))\n'
	allow_src = 'import json\nimport sys\nif "__main__" == __name__:\n\tsys.stdout.write(json.dumps({"decision": "allow"}))\n'
	shim_src = 'import sys\nif "__main__" == __name__:\n\traise SystemExit(0)\n'
	files: dict[str, str] = {
		'paths.json': (WT_ROOT / 'paths.json').read_text(encoding='utf-8'),
		'runtime.json': (WT_ROOT / 'runtime.json').read_text(encoding='utf-8'),
		'scripts/agent_tools/__init__.py': '',
		'scripts/agent_tools/gates/__init__.py': 'def discover_pre_tool_gates():\n\treturn []\n',
		'scripts/check_markdown_slop.py': allow_src,
		'scripts/check_pre_invocation.py': allow_src,
		'scripts/check_rules_and_server_gate.py': good_rg,
		'scripts/check_stop_gate.py': allow_src,
		'scripts/git_shim.py': shim_src,
	}
	for rel in ('scripts/Df/__init__.py', 'scripts/Df/Core/Codec/FileUriCodec.py', 'scripts/Df/Core/Git/SystemGitResolver.py', 'scripts/Df/Core/lib/fs/.py', 'scripts/Df/Core/lib/git.py', 'scripts/Df/Harness/Codec/PathUriCodec.py', 'scripts/Df/Harness/Path/CacheStore.py', 'scripts/Df/Harness/Path/PathReporter.py', 'scripts/Df/Harness/Path/ProjectPaths.py', 'scripts/Df/Harness/Path/Registry.py', 'scripts/Df/Harness/Path/SimilarProjectAuditor.py', 'scripts/Df/Harness/Path/SlotResolver.py', 'scripts/Df/Harness/Path/TrackedWorkspaceSpecification.py', 'scripts/Df/Harness/lib/path_discovery.py', 'scripts/Df/Harness/lib/path_resolve.py', 'scripts/Df/Harness/lib/path_schema.py', 'scripts/Df/Harness/lib/path_state.py', 'scripts/Df/Harness/lib/path_template.py', 'scripts/Df/Harness/lib/uri.py', 'scripts/agent_tools/path_cache.py', 'scripts/agent_tools/path_registry.py', 'scripts/agent_tools/runtime_snapshot.py'):
		src = WT_ROOT / rel
		if src.is_file():
			files[rel] = src.read_text(encoding='utf-8')
	clone_template_committed_pair(repo, base / '.seed-origin.git', key='canary-structural-budget', files=files, commit_message='init')
	return repo
class CanaryStructuralBudgetTests(unittest.TestCase):
	# @used-by :meth:`unittest.TestCase.setUp()`
	# @used-by :mod:`unittest`
	# @see :meth:`unittest.TestCase.setUp()`
	@override
	def setUp(self) -> None:
		self.enterContext(patch.dict(os.environ, {**isolated_host_env(), 'HARNESS_TEST_NO_FSYNC': '1'}, clear=False))
	# @used-by :mod:`unittest`
	def test_01_budget_spec_constants_and_predicates_are_deterministic(self) -> None:
		from Df.Harness.Runtime.CanaryStructuralBudget import CanaryStructuralBudget
		self.assertEqual(5, CanaryStructuralBudget.MAX_SUBPROCESSES)
		self.assertEqual(0, CanaryStructuralBudget.MAX_SCRATCH_OPENS)
		self.assertEqual(3, CanaryStructuralBudget.MAX_COLD_CODE_OPENS)
		self.assertEqual(16384, CanaryStructuralBudget.MAX_INDEX_WRITE_BYTES)
		self.assertEqual(0, CanaryStructuralBudget.MAX_COMPACTOR_RESCANS)
		self.assertEqual(15.0, CanaryStructuralBudget.IN_PROBE_HANG_WATCHDOG_SECONDS)
		self.assertEqual(45.0, CanaryStructuralBudget.SUBPROCESS_TIMEOUT_SECONDS)
		ok_small = {'cold_code_opens': 2, 'compactor_rescans': 0, 'index_bytes_written': 2048, 'scratch_opens': 0, 'subprocesses': 2}
		self.assertEqual([], CanaryStructuralBudget.evaluate_small_metrics(ok_small))
		bad_small = {'cold_code_opens': 4, 'compactor_rescans': 1, 'index_bytes_written': 20000, 'scratch_opens': 1, 'subprocesses': 6}
		self.assertEqual(5, len(CanaryStructuralBudget.evaluate_small_metrics(bad_small)))
		self.assertEqual([], CanaryStructuralBudget.evaluate_large_metrics(ok_small))
		self.assertEqual(4, len(CanaryStructuralBudget.evaluate_large_metrics(bad_small)))
		self.assertEqual((True, ''), CanaryStructuralBudget.evaluate_probe_output(0, '', '', include_subprocesses=True))
		self.assertFalse(CanaryStructuralBudget.evaluate_probe_output(0, json.dumps(bad_small), '', include_subprocesses=True)[0])
		self.assertFalse(CanaryStructuralBudget.evaluate_probe_output(0, 'not-json', '', include_subprocesses=False)[0])
		from Df.Harness.Runtime.CanaryProbe import CanaryProbe
		with patch('subprocess.run', side_effect=subprocess.TimeoutExpired(['py'], 45.0)):
			ok_to, det_to = CanaryProbe(WT_ROOT, large_canary_fn=lambda _p: (True, '{}'), spec_canary_fn=lambda _p: (True, '{}')).run()
		self.assertFalse(ok_to, det_to)
		self.assertIn('timeout', det_to.lower())
	# @used-by :mod:`unittest`
	def test_02_os_scheduler_sleep_without_io_regression_passes_promote_runtime_snapshot(self) -> None:
		from agent_tools.runtime_snapshot import promote_runtime_snapshot
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			repo = _seed_canary_repo(root)
			store = root / 'store'
			self.assertTrue(promote_runtime_snapshot(repo, store_dir=store)['promoted'])
			jitter_rg = 'import json, sys, time\n_SLEPT = [False]\ndef _evaluate_payload(payload):\n\tif not _SLEPT[0]:\n\t\t_SLEPT[0] = True\n\t\ttime.sleep(2.5)\n\treturn {"decision": "allow"}\nif "__main__" == __name__:\n\tsys.stdout.write(json.dumps(_evaluate_payload({})))\n'
			_commit_rg(repo, jitter_rg, 'simulate os scheduler pause')
			res = promote_runtime_snapshot(repo, store_dir=store)
			self.assertTrue(res['valid'], res)
			self.assertTrue(res['promoted'], res)
			self.assertEqual(res['commit_sha'], json.loads((store / 'current.json').read_text(encoding='utf-8'))['current'])
	# @used-by :mod:`unittest`
	def test_03_pure_python_reopen_regression_fails_promotion(self) -> None:
		from agent_tools.runtime_snapshot import promote_runtime_snapshot
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			repo = _seed_canary_repo(root)
			store = root / 'store'
			sha1 = promote_runtime_snapshot(repo, store_dir=store)['commit_sha']
			reopen_rg = 'import json, sys\ndef _evaluate_payload(payload):\n\ttp = payload.get("transcriptPath", "")\n\targs = (payload.get("toolCall") or {}).get("args") or {}\n\tif tp and str(args.get("Path", "")).endswith(".py"):\n\t\tfor _ in range(5):\n\t\t\twith open(tp, "rb") as fh:\n\t\t\t\tfh.read(8)\n\treturn {"decision": "allow"}\nif "__main__" == __name__:\n\tsys.stdout.write(json.dumps(_evaluate_payload({})))\n'
			_commit_rg(repo, reopen_rg, 'reopen transcript regression')
			bad = promote_runtime_snapshot(repo, store_dir=store)
			self.assertFalse(bad['valid'], bad)
			self.assertFalse(bad['promoted'], bad)
			self.assertIn('open', bad.get('error', '').lower())
			self.assertEqual(sha1, json.loads((store / 'current.json').read_text(encoding='utf-8'))['current'])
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
			hang_rg = 'import json, sys, time\ndef _evaluate_payload(payload):\n\ttime.sleep(20)\n\treturn {"decision": "allow"}\nif "__main__" == __name__:\n\tsys.stdout.write(json.dumps(_evaluate_payload({})))\n'
			_commit_rg(repo, hang_rg, 'literal hang regression')
			ok_fast, det_fast = CanaryProbe(repo, hang_timeout_seconds=0.8, large_canary_fn=lambda _p: (True, '{}'), spec_canary_fn=lambda _p: (True, '{}')).run()
			self.assertFalse(ok_fast, det_fast)
			self.assertIn('hang', det_fast.lower())
			ok_large, det_large = dfh_run_large_transcript_latency_canary(repo, runs=1, target_bytes=4096, hang_timeout_seconds=0.8)
			self.assertFalse(ok_large, det_large)
			self.assertIn('hang', det_large.lower())
			bad = promote_runtime_snapshot(repo, store_dir=store)
			self.assertFalse(bad['valid'], bad)
			self.assertFalse(bad['promoted'], bad)
			self.assertIn('hang', bad.get('error', '').lower())
			self.assertEqual(sha1, json.loads((store / 'current.json').read_text(encoding='utf-8'))['current'])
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
