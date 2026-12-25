# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-23 "Implement PEP 669 dynamic test impact recording and atomic index persistence": https://github.com/dmitry-ai/harness/issues/864
from __future__ import annotations
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
# 2026-12-24 "Isolate TestImpactIndex in dedicated test-impact cache with module-level interning": https://github.com/dmitry-ai/harness/issues/904
from Df.Harness.Git.WorktreeExcludeManager import WorktreeExcludeManager
from Df.Harness.Tdd.AstSymbolHasher import AstSymbolHasher
from agent_tools.path_registry import project_paths
from agent_tools.runtime import PRIMARY
from agent_tools.storage import replace_bytes
import json
class TestImpactIndex:
	# 2026-12-24 "Isolate TestImpactIndex in dedicated test-impact cache with module-level interning": https://github.com/dmitry-ai/harness/issues/904
	LEGACY_SCHEMA_VERSION = 1
	SCHEMA_VERSION = 2
	# @used-by :meth:`TestImpactIndex.merge_incremental_shards()`
	# @used-by :meth:`TestImpactIndex.merge_shards()`
	# @uses :meth:`Df.Harness.Tdd.AstSymbolHasher.AstSymbolHasher.hash_config_bytes()`
	# @uses :meth:`Df.Harness.Tdd.AstSymbolHasher.AstSymbolHasher.iter_tracked_config_files()`
	@staticmethod
	def __collect_config_hashes(repo_root: Path) -> dict[str, str]:
		return {rel: AstSymbolHasher.hash_config_bytes(fp.read_bytes()) for rel, fp in AstSymbolHasher.iter_tracked_config_files(repo_root)}
	# @used-by :meth:`TestImpactIndex.merge_incremental_shards()`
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
	# 2026-12-24 "Isolate TestImpactIndex in dedicated test-impact cache with module-level interning": https://github.com/dmitry-ai/harness/issues/904
	# @used-by :meth:`TestImpactIndex.merge_incremental_shards()`
	# @used-by :meth:`TestImpactIndex.merge_shards()`
	# @used-by :meth:`TestImpactIndex.save()`
	@staticmethod
	def __compact_payload(payload: dict[str, Any]) -> dict[str, Any]:
		raw_table = payload.get('aspect_to_tests') if isinstance(payload.get('aspect_to_tests'), dict) else {}
		old_pool = [str(m) for m in (payload.get('modules') or ()) if str(m).strip()] if isinstance(payload.get('modules'), list) else []
		aspect_mods = {str(k): sorted(TestImpactIndex.__resolve_entry_modules(v, old_pool)) for k, v in raw_table.items() if str(k).strip()}
		modules = sorted({m for mods in aspect_mods.values() for m in mods})
		mod_idx = {m: idx for idx, m in enumerate(modules)}
		packed = {k: TestImpactIndex.__encode_indices([mod_idx[m] for m in mods]) for k, mods in sorted(aspect_mods.items())}
		base = {k: v for k, v in payload.items() if k not in ('aspect_to_tests', 'modules', 'schema_version')}
		return {**base, 'aspect_to_tests': packed, 'modules': modules, 'schema_version': TestImpactIndex.SCHEMA_VERSION}
	# 2026-12-24 "Isolate TestImpactIndex in dedicated test-impact cache with module-level interning": https://github.com/dmitry-ai/harness/issues/904
	# @used-by :meth:`TestImpactIndex.__resolve_entry_modules()`
	# @used-by :meth:`TestImpactIndex.__resolve_entry_stems()`
	@staticmethod
	def __decode_indices(packed: str, count: int) -> list[int]:
		out: list[int] = []
		for tok in packed.split(','):
			out.extend(TestImpactIndex.__parse_span(tok.strip(), count))
		return out
	# 2026-12-25 "Eliminate ModuleSubgraphCache global invalidation traps and TestDurationRatchet baseline poisoning": https://github.com/dmitry-ai/harness/issues/914
	# @used-by :meth:`TestImpactIndex.merge_incremental_shards()`
	@staticmethod
	def __decode_table_sets(existing: dict[str, Any] | None, drop_stems: set[str], active_t1: set[str] | None) -> dict[str, set[str]]:
		raw_tbl = existing.get('aspect_to_tests') if isinstance(existing, dict) and isinstance(existing.get('aspect_to_tests'), dict) else {}
		pool = [str(m) for m in (existing.get('modules') or ())] if isinstance(existing, dict) and isinstance(existing.get('modules'), list) else []
		out: dict[str, set[str]] = {}
		for key, val in raw_tbl.items():
			kept = {m for m in TestImpactIndex.__resolve_entry_modules(val, pool) if (Path(m).stem not in drop_stems) and (None is active_t1 or m.startswith(('tests/integration/', 'tests/live/')) or Path(m).stem in active_t1)}
			if kept:
				out[str(key)] = kept
		return out
	# 2026-12-24 "Isolate TestImpactIndex in dedicated test-impact cache with module-level interning": https://github.com/dmitry-ai/harness/issues/904
	# @used-by :meth:`TestImpactIndex.__compact_payload()`
	@staticmethod
	def __encode_indices(indices: list[int]) -> str:
		spans: list[str] = []
		if indices:
			lo = hi = indices[0]
			for idx in indices[1:]:
				if idx == hi + 1:
					hi = idx
				else:
					spans.append(str(lo) if lo == hi else f'{lo}-{hi}')
					lo = hi = idx
			spans.append(str(lo) if lo == hi else f'{lo}-{hi}')
		return ','.join(spans)
	# 2026-12-24 "Isolate TestImpactIndex in dedicated test-impact cache with module-level interning": https://github.com/dmitry-ai/harness/issues/904
	# @used-by :meth:`TestImpactIndex.save()`
	@staticmethod
	def __ensure_parent_excluded(parent: Path) -> None:
		if 'test-impact' == parent.name and ((not parent.is_dir()) or (not any(parent.iterdir()))):
			try:
				WorktreeExcludeManager(parent).ensure()
			except (OSError, RuntimeError, ValueError):
				pass
	# 2026-12-25 "Resolve unmapped module symbols via sibling aspects in AstDiffImpactSelector": https://github.com/dmitry-ai/harness/issues/924
	# @used-by :meth:`TestImpactIndex.tests_for_aspects()`
	@staticmethod
	def __expand_module_keys(table: dict[str, Any], aspect_keys: set[str]) -> set[str]:
		out: set[str] = set()
		for key in aspect_keys:
			if key.startswith('sym:') and key.endswith('::<module>'):
				pfx = key[:-8]
				out.update((k for k in table if k.startswith(pfx)))
			else:
				out.add(key)
		return out
	# 2026-12-24 "Isolate TestImpactIndex in dedicated test-impact cache with module-level interning": https://github.com/dmitry-ai/harness/issues/904
	# @used-by :meth:`TestImpactIndex.load()`
	@staticmethod
	def __migrate_legacy(path: Path) -> dict[str, Any] | None:
		r: dict[str, Any] | None = None
		if 'test-impact' == path.parent.name and 'test-impact-index.json' == path.name:
			data_dir = path.parent.parent
			for cand in (data_dir / 'land-cache' / 'test-impact-index.json', data_dir / 'test-impact-index.json'):
				parsed = TestImpactIndex.__parse_file(cand)
				if None is not parsed:
					TestImpactIndex.save(path, parsed)
					cand.unlink(missing_ok=True)
					r = TestImpactIndex.__parse_file(path)
					break
		return r
	# 2026-12-24 "Isolate TestImpactIndex in dedicated test-impact cache with module-level interning": https://github.com/dmitry-ai/harness/issues/904
	# @used-by :meth:`TestImpactIndex.__resolve_entry_modules()`
	# @used-by :meth:`TestImpactIndex.__resolve_entry_stems()`
	# @used-by :meth:`TestImpactIndex.aspect_module_stems()`
	@staticmethod
	def __normalize_module_path(raw_target: Any) -> str:
		return str(raw_target or '').strip().split('::', 1)[0].replace('\\', '/').lstrip('./')
	# 2026-12-24 "Isolate TestImpactIndex in dedicated test-impact cache with module-level interning": https://github.com/dmitry-ai/harness/issues/904
	# @used-by :meth:`TestImpactIndex.__migrate_legacy()`
	# @used-by :meth:`TestImpactIndex.load()`
	@staticmethod
	def __parse_file(path: Path) -> dict[str, Any] | None:
		r: dict[str, Any] | None = None
		if path.is_file():
			try:
				raw = json.loads(path.read_text(encoding='utf-8'))
				ver = raw.get('schema_version') if isinstance(raw, dict) else None
				has_mods = TestImpactIndex.SCHEMA_VERSION != ver or isinstance(raw.get('modules'), list)
				if isinstance(raw, dict) and ver in (TestImpactIndex.LEGACY_SCHEMA_VERSION, TestImpactIndex.SCHEMA_VERSION) and has_mods and isinstance(raw.get('aspect_to_tests'), dict):
					r = raw
			except (OSError, ValueError):
				r = None
		return r
	# 2026-12-24 "Isolate TestImpactIndex in dedicated test-impact cache with module-level interning": https://github.com/dmitry-ai/harness/issues/904
	# @used-by :meth:`TestImpactIndex.__decode_indices()`
	@staticmethod
	def __parse_span(part: str, count: int) -> range:
		r = range(0)
		if part:
			lo_s, sep, hi_s = part.partition('-')
			if lo_s.isdigit() and ((not sep) or hi_s.isdigit()):
				lo, hi = (int(lo_s), int(hi_s) if sep else int(lo_s))
				if 0 <= lo <= hi < count:
					r = range(lo, hi + 1)
		return r
	# 2026-12-25 "Eliminate ModuleSubgraphCache global invalidation traps and TestDurationRatchet baseline poisoning": https://github.com/dmitry-ai/harness/issues/914
	# @used-by :meth:`TestImpactIndex.merge_incremental_shards()`
	# @used-by :meth:`TestImpactIndex.merge_shards()`
	@staticmethod
	def __read_shard_sets(shards_dir: Path | None) -> dict[str, set[str]]:
		merged: dict[str, set[str]] = {}
		if None is not shards_dir and shards_dir.is_dir():
			for sf in sorted(shards_dir.glob('*.json')):
				try:
					raw = json.loads(sf.read_text(encoding='utf-8'))
				except (OSError, ValueError):
					continue
				if isinstance(raw, dict):
					for key, nodes in raw.items():
						if isinstance(nodes, list):
							merged.setdefault(str(key), set()).update((str(n) for n in nodes if str(n).strip()))
		return merged
	# 2026-12-24 "Isolate TestImpactIndex in dedicated test-impact cache with module-level interning": https://github.com/dmitry-ai/harness/issues/904
	# @used-by :meth:`TestImpactIndex.__compact_payload()`
	# @used-by :meth:`TestImpactIndex.__decode_table_sets()`
	# @used-by :meth:`TestImpactIndex.tests_for_aspects()`
	@staticmethod
	def __resolve_entry_modules(val: Any, pool: list[str]) -> set[str]:
		out: set[str] = set()
		if isinstance(val, str):
			out.update((pool[idx] for idx in TestImpactIndex.__decode_indices(val, len(pool))))
		elif isinstance(val, list):
			for item in val:
				if int is type(item) and 0 <= item < len(pool):
					out.add(pool[item])
				else:
					norm = TestImpactIndex.__normalize_module_path(item)
					if norm:
						out.add(norm)
		return out
	# 2026-12-25 "Resolve unmapped module symbols via sibling aspects in AstDiffImpactSelector": https://github.com/dmitry-ai/harness/issues/924
	# @used-by :meth:`TestImpactIndex.aspect_module_stems()`
	@staticmethod
	def __resolve_entry_stems(val: Any, pool_stems: list[str]) -> set[str]:
		out: set[str] = set()
		if isinstance(val, str):
			out.update((pool_stems[idx] for idx in TestImpactIndex.__decode_indices(val, len(pool_stems))))
		elif isinstance(val, list):
			for item in val:
				if int is type(item) and 0 <= item < len(pool_stems):
					out.add(pool_stems[item])
				else:
					norm = TestImpactIndex.__normalize_module_path(item)
					if norm:
						out.add(Path(norm).stem)
		return out
	# 2026-12-25 "Resolve unmapped module symbols via sibling aspects in AstDiffImpactSelector": https://github.com/dmitry-ai/harness/issues/924
	# @used-by :func:`test_test_impact_index_isolation_and_packing._assert_f8_f9_unmapped_guards()`
	# @used-by :meth:`Df.Harness.Tdd.ModuleSubgraphCache.ModuleSubgraphCache.__aspect_digests_by_module()`
	@staticmethod
	def aspect_module_stems(index: dict[str, Any] | None) -> dict[str, set[str]]:
		table = index.get('aspect_to_tests') if isinstance(index, dict) else None
		out: dict[str, set[str]] = {}
		if isinstance(table, dict):
			raw_pool = index.get('modules') if isinstance(index.get('modules'), list) else ()
			pool_stems = [Path(TestImpactIndex.__normalize_module_path(m)).stem for m in raw_pool]
			mod_union: dict[str, set[str]] = {}
			for raw_k, val in table.items():
				key = str(raw_k)
				stems = TestImpactIndex.__resolve_entry_stems(val, pool_stems)
				out[key] = stems
				if key.startswith('sym:'):
					mod_rel = key[4:].split('::', 1)[0]
					mod_union.setdefault(f'sym:{mod_rel}::<module>', set()).update(stems)
			for mod_k, stems in mod_union.items():
				out[mod_k] = stems
		return out
	# 2026-12-24 "Isolate TestImpactIndex in dedicated test-impact cache with module-level interning": https://github.com/dmitry-ai/harness/issues/904
	# @used-by :meth:`Df.Harness.Git.LandSuiteRunner.LandSuiteRunner.__effective_index_path()`
	# @used-by :meth:`Df.Harness.Git.LandSuiteRunner.LandSuiteRunner.finalize_landed_impact_index()`
	# @used-by :meth:`Df.Harness.Git.LandTimeoutEscalationSpecification.LandTimeoutEscalationSpecification.__collect_scope()`
	# @used-by :meth:`Df.Harness.Tdd.ModuleSubgraphCache.ModuleSubgraphCache.partition_modules()`
	# @used-by :meth:`Df.Harness.TestRunner.SuiteRunner.SuiteRunner.__resolve_storage_paths()`
	# @used-by :meth:`test_test_impact_index_isolation_and_packing.TestImpactIndexIsolationAndPackingTests.test_01_dedicated_test_impact_dir_survives_phase1_cache_pruning_and_self_excludes()`
	# @used-by :meth:`test_test_impact_index_isolation_and_packing.TestImpactIndexIsolationAndPackingTests.test_04_cold_start_default_path_staging_and_automatic_drift_anchor_refresh()`
	# @used-by :meth:`test_test_impact_index_isolation_and_packing.TestImpactIndexIsolationAndPackingTests.test_05_module_subgraph_cache_skips_unchanged_in_full_anchor_and_invalidates_precisely()`
	# @used-by :meth:`test_w2_impact_recorder_and_index.W2ImpactRecorderAndIndexTests.test_02_test_impact_index_atomic_save_load_merge_shards_and_selective_counter()`
	@staticmethod
	def default_path(project_root: Path | None=None) -> Path:
		return project_paths(PRIMARY if None is project_root else project_root).data_dir / 'test-impact' / 'test-impact-index.json'
	# @used-by :func:`test_test_impact_index_isolation_and_packing._assert_drift_incremental_refresh()`
	# @used-by :meth:`Df.Harness.Git.LandSuiteRunner.LandSuiteRunner.finalize_landed_impact_index()`
	# @used-by :meth:`test_test_impact_index_isolation_and_packing.TestImpactIndexIsolationAndPackingTests.test_01_dedicated_test_impact_dir_survives_phase1_cache_pruning_and_self_excludes()`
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
	# 2026-12-24 "Isolate TestImpactIndex in dedicated test-impact cache with module-level interning": https://github.com/dmitry-ai/harness/issues/904
	# @used-by :func:`test_test_impact_index_isolation_and_packing._assert_drift_incremental_refresh()`
	# @used-by :meth:`Df.Harness.Git.LandSuiteRunner.LandSuiteRunner.__finalize_recorded_anchor()`
	# @used-by :meth:`Df.Harness.Git.LandSuiteRunner.LandSuiteRunner.__run_tier1_anchor()`
	# @used-by :meth:`Df.Harness.Git.LandSuiteRunner.LandSuiteRunner.__scoped_ratchet_stems()`
	# @used-by :meth:`Df.Harness.Git.LandSuiteRunner.LandSuiteRunner.__should_record_impact()`
	# @used-by :meth:`Df.Harness.Git.LandSuiteRunner.LandSuiteRunner.finalize_landed_impact_index()`
	# @used-by :meth:`Df.Harness.Git.LandTimeoutEscalationSpecification.LandTimeoutEscalationSpecification.__collect_scope()`
	# @used-by :meth:`Df.Harness.Tdd.AstDiffImpactSelector.AstDiffImpactSelector.select()`
	# @used-by :meth:`Df.Harness.Tdd.ModuleSubgraphCache.ModuleSubgraphCache.partition_modules()`
	# @used-by :meth:`TestImpactIndex.increment_selective_commits()`
	# @used-by :meth:`test_test_impact_index_isolation_and_packing.TestImpactIndexIsolationAndPackingTests.test_01_dedicated_test_impact_dir_survives_phase1_cache_pruning_and_self_excludes()`
	# @used-by :meth:`test_test_impact_index_isolation_and_packing.TestImpactIndexIsolationAndPackingTests.test_02_module_interned_range_packed_v2_compression_and_v1_backward_compatibility()`
	# @used-by :meth:`test_w2_impact_recorder_and_index.W2ImpactRecorderAndIndexTests.test_02_test_impact_index_atomic_save_load_merge_shards_and_selective_counter()`
	# @used-by :meth:`test_w3_selective_land_runner.W3SelectiveLandRunnerTests.test_04_land_suite_runner_selective_anchor_recording_and_live_tier_execution()`
	# @used-by :meth:`test_w3_selective_land_runner.W3SelectiveLandRunnerTests.test_05_worktree_lander_and_batch_lander_dual_channel_proof_and_selective_counter()`
	@staticmethod
	def load(path: Path) -> dict[str, Any] | None:
		parsed = TestImpactIndex.__parse_file(path)
		return parsed if None is not parsed else TestImpactIndex.__migrate_legacy(path)
	# 2026-12-25 "Eliminate ModuleSubgraphCache global invalidation traps and TestDurationRatchet baseline poisoning": https://github.com/dmitry-ai/harness/issues/914
	# @used-by :meth:`Df.Harness.Git.LandSuiteRunner.LandSuiteRunner.__stage_impact_index()`
	@staticmethod
	def merge_incremental_shards(existing: dict[str, Any] | None, shards_dir: Path | None, *, repo_root: Path, anchor_commit_sha: str, refreshed_stems: set[str], active_t1_stems: set[str] | None=None) -> dict[str, Any]:
		merged = TestImpactIndex.__decode_table_sets(existing, refreshed_stems, active_t1_stems)
		for key, nodes in TestImpactIndex.__read_shard_sets(shards_dir).items():
			merged.setdefault(key, set()).update(nodes)
		root = repo_root.resolve()
		return TestImpactIndex.__compact_payload({'anchor_commit_sha': str(anchor_commit_sha or '').strip(), 'aspect_to_tests': {k: sorted(v) for k, v in sorted(merged.items()) if v}, 'config_hashes': TestImpactIndex.__collect_config_hashes(root), 'selective_commits_since_anchor': 0, 'symbol_hashes': TestImpactIndex.__collect_symbol_hashes(root), 'updated_at': datetime.now(timezone.utc).isoformat()})
	# 2026-12-24 "Isolate TestImpactIndex in dedicated test-impact cache with module-level interning": https://github.com/dmitry-ai/harness/issues/904
	# @used-by :meth:`Df.Harness.Git.LandSuiteRunner.LandSuiteRunner.__stage_impact_index()`
	# @used-by :meth:`test_w2_impact_recorder_and_index.W2ImpactRecorderAndIndexTests.test_02_test_impact_index_atomic_save_load_merge_shards_and_selective_counter()`
	@staticmethod
	def merge_shards(shards_dir: Path, *, repo_root: Path, anchor_commit_sha: str) -> dict[str, Any]:
		merged = TestImpactIndex.__read_shard_sets(shards_dir)
		root = repo_root.resolve()
		return TestImpactIndex.__compact_payload({'anchor_commit_sha': str(anchor_commit_sha or '').strip(), 'aspect_to_tests': {k: sorted(v) for k, v in sorted(merged.items())}, 'config_hashes': TestImpactIndex.__collect_config_hashes(root), 'selective_commits_since_anchor': 0, 'symbol_hashes': TestImpactIndex.__collect_symbol_hashes(root), 'updated_at': datetime.now(timezone.utc).isoformat()})
	# 2026-12-24 "Isolate TestImpactIndex in dedicated test-impact cache with module-level interning": https://github.com/dmitry-ai/harness/issues/904
	# @used-by :func:`test_test_impact_index_isolation_and_packing._assert_drift_incremental_refresh()`
	# @used-by :func:`test_w3_selective_land_runner._write_index()`
	# @used-by :meth:`Df.Harness.Git.LandSuiteRunner.LandSuiteRunner.__stage_impact_index()`
	# @used-by :meth:`Df.Harness.Git.LandSuiteRunner.LandSuiteRunner.finalize_landed_impact_index()`
	# @used-by :meth:`TestImpactIndex.__migrate_legacy()`
	# @used-by :meth:`TestImpactIndex.increment_selective_commits()`
	# @used-by :meth:`test_test_impact_index_isolation_and_packing.TestImpactIndexIsolationAndPackingTests.test_01_dedicated_test_impact_dir_survives_phase1_cache_pruning_and_self_excludes()`
	# @used-by :meth:`test_test_impact_index_isolation_and_packing.TestImpactIndexIsolationAndPackingTests.test_02_module_interned_range_packed_v2_compression_and_v1_backward_compatibility()`
	# @used-by :meth:`test_test_impact_index_isolation_and_packing.TestImpactIndexIsolationAndPackingTests.test_05_module_subgraph_cache_skips_unchanged_in_full_anchor_and_invalidates_precisely()`
	# @used-by :meth:`test_w2_impact_recorder_and_index.W2ImpactRecorderAndIndexTests.test_02_test_impact_index_atomic_save_load_merge_shards_and_selective_counter()`
	# @used-by :meth:`test_w4_land_timeout_escalation.W4LandTimeoutEscalationTests.test_06_f1_to_f6_production_turn_state_default_workers_index_batch_repair_lease_and_kind()`
	@staticmethod
	def save(path: Path, payload: dict[str, Any]) -> Path:
		TestImpactIndex.__ensure_parent_excluded(path.parent)
		path.parent.mkdir(parents=True, exist_ok=True)
		compact = TestImpactIndex.__compact_payload(payload)
		replace_bytes(path, (json.dumps(compact, ensure_ascii=False, indent='\t', sort_keys=True) + '\n').encode('utf-8'))
		return path
	# 2026-12-24 "Isolate TestImpactIndex in dedicated test-impact cache with module-level interning": https://github.com/dmitry-ai/harness/issues/904
	# 2026-12-25 "Resolve unmapped module symbols via sibling aspects in AstDiffImpactSelector": https://github.com/dmitry-ai/harness/issues/924
	# @used-by :func:`test_test_impact_index_isolation_and_packing._assert_drift_incremental_refresh()`
	# @used-by :meth:`Df.Harness.Git.LandSuiteRunner.LandSuiteRunner.__scoped_ratchet_stems()`
	# @used-by :meth:`Df.Harness.Git.LandTimeoutEscalationSpecification.LandTimeoutEscalationSpecification.__related_test_stems()`
	# @used-by :meth:`Df.Harness.Tdd.AstDiffImpactSelector.AstDiffImpactSelector.__eval_config_file()`
	# @used-by :meth:`Df.Harness.Tdd.AstDiffImpactSelector.AstDiffImpactSelector.__map_changed_symbols()`
	# @used-by :meth:`test_test_impact_index_isolation_and_packing.TestImpactIndexIsolationAndPackingTests.test_02_module_interned_range_packed_v2_compression_and_v1_backward_compatibility()`
	# @used-by :meth:`test_w2_impact_recorder_and_index.W2ImpactRecorderAndIndexTests.test_02_test_impact_index_atomic_save_load_merge_shards_and_selective_counter()`
	@staticmethod
	def tests_for_aspects(index: dict[str, Any], aspect_keys: set[str]) -> set[str]:
		table = index.get('aspect_to_tests') if isinstance(index, dict) else None
		pool = [str(m) for m in (index.get('modules') or ())] if isinstance(index, dict) and isinstance(index.get('modules'), list) else []
		out: set[str] = set()
		if isinstance(table, dict):
			for key in TestImpactIndex.__expand_module_keys(table, aspect_keys):
				out.update(TestImpactIndex.__resolve_entry_modules(table.get(key), pool))
		return out
