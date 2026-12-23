# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-23 "Implement PEP 669 dynamic test impact recording and atomic index persistence": https://github.com/dmitry-ai/harness/issues/864
from __future__ import annotations
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from Df.Harness.Tdd.AstSymbolHasher import AstSymbolHasher
from agent_tools.path_registry import project_paths
from agent_tools.runtime import PRIMARY
from agent_tools.storage import replace_bytes
import json
class TestImpactIndex:
	SCHEMA_VERSION = 1
	# @used-by :meth:`TestImpactIndex.merge_shards()`
	# @uses :meth:`Df.Harness.Tdd.AstSymbolHasher.AstSymbolHasher.hash_config_bytes()`
	# @uses :meth:`Df.Harness.Tdd.AstSymbolHasher.AstSymbolHasher.iter_tracked_config_files()`
	@staticmethod
	def __collect_config_hashes(repo_root: Path) -> dict[str, str]:
		return {rel: AstSymbolHasher.hash_config_bytes(fp.read_bytes()) for rel, fp in AstSymbolHasher.iter_tracked_config_files(repo_root)}
	# @used-by :meth:`TestImpactIndex.merge_shards()`
	# @uses :meth:`Df.Harness.Tdd.AstSymbolHasher.AstSymbolHasher.hash_file()`
	@staticmethod
	def __collect_symbol_hashes(repo_root: Path) -> dict[str, str]:
		sym_hashes: dict[str, str] = {}
		scripts_dir = repo_root / 'scripts'
		if scripts_dir.is_dir():
			for py_file in sorted(scripts_dir.rglob('*.py')):
				if py_file.is_file() and '__pycache__' not in py_file.parts:
					sym_hashes.update(AstSymbolHasher.hash_file(py_file, py_file.relative_to(repo_root).as_posix()))
		return sym_hashes
	# @used-by :meth:`Df.Harness.Git.LandSuiteRunner.LandSuiteRunner.__effective_index_path()`
	# @used-by :meth:`Df.Harness.Git.LandSuiteRunner.LandSuiteRunner.finalize_landed_impact_index()`
	# @used-by :meth:`Df.Harness.Git.LandTimeoutEscalationSpecification.LandTimeoutEscalationSpecification.__collect_scope()`
	# @used-by :meth:`test_w2_impact_recorder_and_index.W2ImpactRecorderAndIndexTests.test_02_test_impact_index_atomic_save_load_merge_shards_and_selective_counter()`
	@staticmethod
	def default_path(project_root: Path | None=None) -> Path:
		return project_paths(PRIMARY if None is project_root else project_root).data_dir / 'test-impact-index.json'
	# @used-by :meth:`Df.Harness.Git.LandSuiteRunner.LandSuiteRunner.finalize_landed_impact_index()`
	# @used-by :meth:`test_w2_impact_recorder_and_index.W2ImpactRecorderAndIndexTests.test_02_test_impact_index_atomic_save_load_merge_shards_and_selective_counter()`
	@staticmethod
	def increment_selective_commits(path: Path) -> int:
		data = TestImpactIndex.load(path)
		r = 0
		if None is not data:
			r = int(data.get('selective_commits_since_anchor') or 0) + 1
			data['selective_commits_since_anchor'] = r
			data['updated_at'] = datetime.now(timezone.utc).isoformat()
			TestImpactIndex.save(path, data)
		return r
	# @used-by :meth:`Df.Harness.Git.LandSuiteRunner.LandSuiteRunner.finalize_landed_impact_index()`
	# @used-by :meth:`Df.Harness.Git.LandTimeoutEscalationSpecification.LandTimeoutEscalationSpecification.__collect_scope()`
	# @used-by :meth:`Df.Harness.Tdd.AstDiffImpactSelector.AstDiffImpactSelector.select()`
	# @used-by :meth:`TestImpactIndex.increment_selective_commits()`
	# @used-by :meth:`test_w2_impact_recorder_and_index.W2ImpactRecorderAndIndexTests.test_02_test_impact_index_atomic_save_load_merge_shards_and_selective_counter()`
	# @used-by :meth:`test_w3_selective_land_runner.W3SelectiveLandRunnerTests.test_04_land_suite_runner_selective_anchor_recording_and_live_tier_execution()`
	# @used-by :meth:`test_w3_selective_land_runner.W3SelectiveLandRunnerTests.test_05_worktree_lander_and_batch_lander_dual_channel_proof_and_selective_counter()`
	@staticmethod
	def load(path: Path) -> dict[str, Any] | None:
		r: dict[str, Any] | None = None
		if path.is_file():
			try:
				raw = json.loads(path.read_text(encoding='utf-8'))
				if isinstance(raw, dict) and TestImpactIndex.SCHEMA_VERSION == raw.get('schema_version') and isinstance(raw.get('aspect_to_tests'), dict):
					r = raw
			except (OSError, ValueError):
				r = None
		return r
	# @used-by :meth:`Df.Harness.Git.LandSuiteRunner.LandSuiteRunner.__stage_impact_index()`
	# @used-by :meth:`test_w2_impact_recorder_and_index.W2ImpactRecorderAndIndexTests.test_02_test_impact_index_atomic_save_load_merge_shards_and_selective_counter()`
	@staticmethod
	def merge_shards(shards_dir: Path, *, repo_root: Path, anchor_commit_sha: str) -> dict[str, Any]:
		merged: dict[str, set[str]] = {}
		if shards_dir.is_dir():
			for sf in sorted(shards_dir.glob('*.json')):
				try:
					raw = json.loads(sf.read_text(encoding='utf-8'))
				except (OSError, ValueError):
					continue
				if isinstance(raw, dict):
					for key, nodes in raw.items():
						if isinstance(nodes, list):
							merged.setdefault(str(key), set()).update((str(n) for n in nodes if str(n).strip()))
		root = repo_root.resolve()
		return {'anchor_commit_sha': str(anchor_commit_sha or '').strip(), 'aspect_to_tests': {k: sorted(v) for k, v in sorted(merged.items())}, 'config_hashes': TestImpactIndex.__collect_config_hashes(root), 'schema_version': TestImpactIndex.SCHEMA_VERSION, 'selective_commits_since_anchor': 0, 'symbol_hashes': TestImpactIndex.__collect_symbol_hashes(root), 'updated_at': datetime.now(timezone.utc).isoformat()}
	# @used-by :func:`test_w3_selective_land_runner._write_index()`
	# @used-by :meth:`Df.Harness.Git.LandSuiteRunner.LandSuiteRunner.__stage_impact_index()`
	# @used-by :meth:`Df.Harness.Git.LandSuiteRunner.LandSuiteRunner.finalize_landed_impact_index()`
	# @used-by :meth:`TestImpactIndex.increment_selective_commits()`
	# @used-by :meth:`test_w2_impact_recorder_and_index.W2ImpactRecorderAndIndexTests.test_02_test_impact_index_atomic_save_load_merge_shards_and_selective_counter()`
	# @used-by :meth:`test_w4_land_timeout_escalation.W4LandTimeoutEscalationTests.test_06_f1_to_f6_production_turn_state_default_workers_index_batch_repair_lease_and_kind()`
	@staticmethod
	def save(path: Path, payload: dict[str, Any]) -> Path:
		path.parent.mkdir(parents=True, exist_ok=True)
		replace_bytes(path, (json.dumps(payload, ensure_ascii=False, indent='\t', sort_keys=True) + '\n').encode('utf-8'))
		return path
	# @used-by :meth:`Df.Harness.Git.LandTimeoutEscalationSpecification.LandTimeoutEscalationSpecification.__related_test_stems()`
	# @used-by :meth:`Df.Harness.Tdd.AstDiffImpactSelector.AstDiffImpactSelector.__eval_config_file()`
	# @used-by :meth:`Df.Harness.Tdd.AstDiffImpactSelector.AstDiffImpactSelector.__map_changed_symbols()`
	# @used-by :meth:`test_w2_impact_recorder_and_index.W2ImpactRecorderAndIndexTests.test_02_test_impact_index_atomic_save_load_merge_shards_and_selective_counter()`
	@staticmethod
	def tests_for_aspects(index: dict[str, Any], aspect_keys: set[str]) -> set[str]:
		table = index.get('aspect_to_tests') if isinstance(index, dict) else None
		out: set[str] = set()
		if isinstance(table, dict):
			for key in aspect_keys:
				out.update((str(n) for n in (table.get(key) or ()) if str(n).strip()))
		return out
