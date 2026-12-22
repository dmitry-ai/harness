# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from datetime import datetime, timedelta, timezone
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
# 2026-12-21 "Migrate WT-5.2 slow test fixtures to git_fixture_cache": https://github.com/dmitry-ai/harness/issues/805
from agent_tools.env_isolation_contracts import isolated_host_env
from git_fixture_cache import clone_template_committed_pair
# @used-by :meth:`SnapshotLatencyAndDelegationPolicyTests.test_fallback_spike_blocks_promotion_only_when_strict_and_ignores_historical_lines()`
# @used-by :meth:`SnapshotLatencyAndDelegationPolicyTests.test_promote_rejects_large_transcript_slow_snapshot_and_accepts_fast_snapshot()`
def _commit_rg(repo: Path, source: str, message: str) -> None:
	(repo / 'scripts/check_rules_and_server_gate.py').write_text(source, encoding='utf-8')
	_git(repo, 'add', 'scripts/check_rules_and_server_gate.py')
	_git(repo, 'commit', '--no-verify', '-m', message)
# @used-by :func:`_commit_rg()`
def _git(repo: Path, *args: str) -> str:
	proc = subprocess.run(['git', '--no-optional-locks', '-C', str(repo), *args], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=30, check=True)
	return (proc.stdout or '').strip()
# 2026-12-21 "Migrate WT-5.2 slow test fixtures to git_fixture_cache": https://github.com/dmitry-ai/harness/issues/805
# @used-by :meth:`SnapshotLatencyAndDelegationPolicyTests.test_fallback_spike_blocks_promotion_only_when_strict_and_ignores_historical_lines()`
# @used-by :meth:`SnapshotLatencyAndDelegationPolicyTests.test_promote_rejects_large_transcript_slow_snapshot_and_accepts_fast_snapshot()`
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
	# 2026-11-26 "Extract general duplicated helpers into Df/Core and Df/Qa": https://github.com/dmitry-ai/harness/issues/378
	# 2026-11-26 "Move turn lifecycle subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/383
	# 2026-12-08 "Extract TrackedWorkspaceSpecification with exact canonical root boundary": https://github.com/dmitry-ai/harness/issues/596
	# 2026-12-08 "Introduce layered Core and Harness text codecs with initial consumer migration": https://github.com/dmitry-ai/harness/issues/622
	# 2026-12-08 "Remove runtime.py PATH shim side-effect and isolate CanaryProbe temp-repo git from shim": https://github.com/dmitry-ai/harness/issues/627
	# 2026-12-08 "Introduce PathUriCodec and migrate primary Harness path/URI consumers": https://github.com/dmitry-ai/harness/issues/623
	for rel in ('scripts/Df/__init__.py', 'scripts/Df/Core/Codec/FileUriCodec.py', 'scripts/Df/Core/Git/SystemGitResolver.py', 'scripts/Df/Core/lib/fs/.py', 'scripts/Df/Core/lib/git.py', 'scripts/Df/Harness/Codec/PathUriCodec.py', 'scripts/Df/Harness/Path/CacheStore.py', 'scripts/Df/Harness/Path/PathReporter.py', 'scripts/Df/Harness/Path/ProjectPaths.py', 'scripts/Df/Harness/Path/Registry.py', 'scripts/Df/Harness/Path/SimilarProjectAuditor.py', 'scripts/Df/Harness/Path/SlotResolver.py', 'scripts/Df/Harness/Path/TrackedWorkspaceSpecification.py', 'scripts/Df/Harness/lib/path_discovery.py', 'scripts/Df/Harness/lib/path_resolve.py', 'scripts/Df/Harness/lib/path_schema.py', 'scripts/Df/Harness/lib/path_state.py', 'scripts/Df/Harness/lib/path_template.py', 'scripts/Df/Harness/lib/uri.py', 'scripts/agent_tools/path_cache.py', 'scripts/agent_tools/path_registry.py', 'scripts/agent_tools/runtime_snapshot.py'):
		src = WT_ROOT / rel
		if src.is_file():
			files[rel] = src.read_text(encoding='utf-8')
	clone_template_committed_pair(repo, base / '.seed-origin.git', key='snapshot-latency-canary', files=files, commit_message='init')
	return repo
# @used-by :meth:`SnapshotLatencyAndDelegationPolicyTests.test_fallback_spike_blocks_promotion_only_when_strict_and_ignores_historical_lines()`
# @used-by :meth:`SnapshotLatencyAndDelegationPolicyTests.test_inspect_fallback_timeout_spike_filters_timestamps_and_check_before_promote()`
def _write_fallback_lines(store: Path, entries: list[tuple[datetime, str]]) -> None:
	store.mkdir(parents=True, exist_ok=True)
	lines = [f'{ts.isoformat()} fallback script=check_rules_and_server_gate.py current=aaa previous=bbb error={err}\n' for ts, err in entries]
	(store / 'fallback.log').write_text(''.join(lines), encoding='utf-8')
# 2026-11-26 "Add multi-MB hook latency canary and codify multi-track delegation policy": https://github.com/dmitry-ai/harness/issues/357
class SnapshotLatencyAndDelegationPolicyTests(unittest.TestCase):
	# 2026-12-21 "Migrate WT-5.2 slow test fixtures to git_fixture_cache": https://github.com/dmitry-ai/harness/issues/805
	# @used-by :meth:`unittest.TestCase.setUp()`
	# @used-by :mod:`unittest`
	# @see :meth:`unittest.TestCase.setUp()`
	@override
	def setUp(self) -> None:
		self.enterContext(patch.dict(os.environ, {**isolated_host_env(), 'HARNESS_TEST_NO_FSYNC': '1'}, clear=False))
	# @used-by :mod:`unittest`
	def test_delegation_rule_and_worktree_doc_codify_multi_track_policy_and_pass_audits(self) -> None:
		from agent_tools import links, rules_audit
		import check_markdown_slop
		rule_path = WT_ROOT / 'rules/07-review-and-delegation.md'
		doc_path = WT_ROOT / 'scripts/docs/worktrees-and-testing.md'
		rule_bytes = rule_path.read_bytes()
		rule_text = rule_bytes.decode('utf-8')
		doc_text = doc_path.read_text(encoding='utf-8')
		self.assertLessEqual(len(rule_bytes), 6000)
		for token in ('>= 3', 'self', 'worktree', 'main'):
			self.assertIn(token, rule_text)
		# 2026-12-23 "Replace wall-clock canary thresholds with deterministic CanaryStructuralBudget": https://github.com/dmitry-ai/harness/issues/838
		for token in ('worktree', 'parallel', 'fallback.log', 'TimeoutError', 'CanaryStructuralBudget'):
			self.assertIn(token, doc_text)
		audit = rules_audit.audit_rules(WT_ROOT)
		self.assertTrue(audit['valid'], audit)
		self.assertEqual([], audit['issues'])
		self.assertLessEqual(audit['total_always_on_bytes'], 24000)
		self.assertEqual([], links.validate_file(rule_path, local_anchors=True, readable_links=True))
		self.assertEqual([], links.validate_file(doc_path, local_anchors=True, readable_links=True))
		self.assertEqual([], check_markdown_slop.markdown_slop_issues(rule_text))
		self.assertEqual([], check_markdown_slop.markdown_slop_issues(doc_text))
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
	def test_inspect_fallback_timeout_spike_filters_timestamps_and_check_before_promote(self) -> None:
		from agent_tools.snapshot_latency_canary import check_fallback_before_promote, inspect_fallback_timeout_spike
		with tempfile.TemporaryDirectory() as td:
			store = Path(td).resolve() / 'store'
			empty = inspect_fallback_timeout_spike(store)
			self.assertEqual(0, empty['new_timeout_count'])
			self.assertFalse(empty['spike_detected'])
			self.assertIsNone(empty['since'])
			base = datetime(2026, 11, 26, 10, 0, 0, tzinfo=timezone.utc)
			entries = [(base - timedelta(seconds=10 - i), 'TimeoutError: old timeout') for i in range(6)]
			entries.append((base, 'TimeoutError: exact boundary timeout'))
			entries.append((base + timedelta(seconds=2), 'RuntimeError: unrelated'))
			entries.extend([(base + timedelta(seconds=5 + i), 'TimeoutError: fresh timeout') for i in range(5)])
			_write_fallback_lines(store, entries)
			all_cnt = inspect_fallback_timeout_spike(store, since_iso=None, threshold=5)
			self.assertEqual(12, all_cnt['new_timeout_count'])
			self.assertTrue(all_cnt['spike_detected'])
			since_res = inspect_fallback_timeout_spike(store, since_iso=base.isoformat(), threshold=5)
			self.assertEqual(5, since_res['new_timeout_count'])
			self.assertTrue(since_res['spike_detected'])
			self.assertEqual(base.isoformat(), since_res['since'])
			self.assertFalse(inspect_fallback_timeout_spike(store, since_iso=base.isoformat(), threshold=6)['spike_detected'])
			audit_ok, err_ok = check_fallback_before_promote(store, {'updated_at': base.isoformat()}, fail_on_fallback_spike=False)
			self.assertTrue(audit_ok['spike_detected'])
			self.assertIsNone(err_ok)
			audit_fail, err_fail = check_fallback_before_promote(store, {'updated_at': base.isoformat()}, fail_on_fallback_spike=True)
			self.assertEqual(5, audit_fail['new_timeout_count'])
			self.assertIsNotNone(err_fail)
	# 2026-12-23 "Replace wall-clock canary thresholds with deterministic CanaryStructuralBudget": https://github.com/dmitry-ai/harness/issues/838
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
	# 2026-12-23 "Replace wall-clock canary thresholds with deterministic CanaryStructuralBudget": https://github.com/dmitry-ai/harness/issues/838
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
	# 2026-12-08 "Replace upfront sequential child-issue creation in REVIEW-1 with step-by-step creation": https://github.com/dmitry-ai/harness/issues/619
	# @used-by :mod:`unittest`
	def test_review_1_and_docs_require_step_by_step_sequential_child_issues(self) -> None:
		from agent_tools import links
		import check_markdown_slop
		rule_text = (WT_ROOT / 'rules/07-review-and-delegation.md').read_text(encoding='utf-8')
		skill_path = WT_ROOT / 'skills/df-github-issue/SKILL.md'
		skill_text = skill_path.read_text(encoding='utf-8')
		wt_text = (WT_ROOT / 'scripts/docs/worktrees-and-testing.md').read_text(encoding='utf-8')
		self.assertNotIn('open the parent and per-track child GitHub issues first', rule_text)
		for tok in ('step by step', 'one subtask at a time', 'parallel `self` subagents'):
			self.assertIn(tok, rule_text)
		for tok in ('step by step', 'one subtask at a time'):
			self.assertIn(tok, skill_text)
			self.assertIn(tok, wt_text)
		self.assertEqual([], links.validate_file(skill_path, local_anchors=True, readable_links=True))
		self.assertEqual([], check_markdown_slop.markdown_slop_issues(skill_text))
if '__main__' == __name__:
	unittest.main()
