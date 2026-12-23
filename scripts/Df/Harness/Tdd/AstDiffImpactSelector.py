# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-23 "Implement AstDiffImpactSelector and LandSuiteRunner for selective worktree landings": https://github.com/dmitry-ai/harness/issues/865
from __future__ import annotations
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from Df.Harness.Git.RepoGate import RepoGate
from Df.Harness.Tdd.AstSymbolHasher import AstSymbolHasher
from Df.Harness.Tdd.TestImpactIndex import TestImpactIndex
import hashlib
import json
class AstDiffImpactSelector:
	@dataclass(frozen=True)
	class Plan:
		browser_subgraph_sha256: str
		changed_aspects: tuple[str, ...]
		fallback_reason: str | None
		impact_proof_sha256: str
		live_modules: tuple[str, ...]
		mode: str
		run_live_tier: bool
		tier1_modules: tuple[str, ...]
		# @used-by :meth:`test_w3_selective_land_runner.W3SelectiveLandRunnerTests.test_07_config_aspects_to_dict_and_overlay_composition_with_subset_diff_cov()`
		def to_dict(self) -> dict[str, Any]:
			return {'browser_subgraph_sha256': self.browser_subgraph_sha256, 'changed_aspects': list(self.changed_aspects), 'fallback_reason': self.fallback_reason, 'impact_proof_sha256': self.impact_proof_sha256, 'live_modules': list(self.live_modules), 'mode': self.mode, 'run_live_tier': self.run_live_tier, 'tier1_modules': list(self.tier1_modules)}
	DEFAULT_MAX_FANOUT = 0.40
	DEFAULT_MAX_SELECTIVE_COMMITS = 8
	__BROWSER_FILES = frozenset({'scripts/Df/Harness/TestRunner/ProcessTree.py', 'scripts/Df/Harness/TestRunner/WorkerSemaphore.py'})
	__BROWSER_PREFIXES = ('scripts/Df/Harness/Text/Browser/', 'tests/live/')
	__GLOBAL_INFRA_FILES = frozenset({'paths.json', 'pyproject.toml', 'pytest.ini', 'runtime.json', 'tests/conftest.py'})
	__GLOBAL_INFRA_PREFIXES = ('scripts/Df/Harness/TestRunner/',)
	# @used-by :meth:`AstDiffImpactSelector.__eval_config_file()`
	# @used-by :meth:`AstDiffImpactSelector.__map_changed_symbols()`
	# @used-by :meth:`AstDiffImpactSelector.__merge_xref_tests()`
	@staticmethod
	def __add_nodeid(nodeid: str, ctx: dict[str, Any]) -> None:
		fp = str(nodeid or '').split('::', 1)[0].replace('\\', '/').lstrip('./')
		name = Path(fp).name
		if fp.startswith(('tests/live/', 'live/')):
			if name in ctx['all_live']:
				ctx['sel_live'].add(name)
				ctx['run_live'] = True
		elif name in ctx['all_t1']:
			ctx['sel_t1'].add(name)
	# 2026-12-23 "Implement AstDiffImpactSelector and LandSuiteRunner for selective worktree landings": https://github.com/dmitry-ai/harness/issues/865
	# @used-by :meth:`AstDiffImpactSelector.select()`
	@classmethod
	def __browser_subgraph_sha(cls, wt_path: Path) -> str:
		targets = [*sorted(cls.__BROWSER_FILES), *(p.rstrip('/') for p in cls.__BROWSER_PREFIXES)]
		proc = RepoGate(wt_path).run_read(['ls-tree', '-r', 'HEAD', '--', *targets], check=False)
		lines = sorted((ln.strip() for ln in proc.stdout.decode('utf-8', errors='replace').splitlines() if ln.strip())) if 0 == proc.returncode else []
		return hashlib.sha256('\n'.join(lines).encode('utf-8')).hexdigest()
	# @used-by :meth:`AstDiffImpactSelector.select()`
	@staticmethod
	def __build_plan(*, mode: str, tier1_modules: tuple[str, ...], run_live_tier: bool, live_modules: tuple[str, ...], browser_sha: str, changed_aspects: tuple[str, ...], fallback_reason: str | None, anchor_sha: str, base_tree: str, cand_tree: str) -> AstDiffImpactSelector.Plan:
		proof_obj = {'anchor_commit_sha': anchor_sha, 'base_tree_sha': base_tree, 'browser_subgraph_sha256': browser_sha, 'candidate_tree_sha': cand_tree, 'changed_aspects': list(changed_aspects), 'live_modules': list(live_modules), 'mode': mode, 'run_live_tier': run_live_tier, 'tier1_modules': list(tier1_modules)}
		proof = hashlib.sha256(json.dumps(proof_obj, sort_keys=True, separators=(',', ':')).encode('utf-8')).hexdigest()
		return AstDiffImpactSelector.Plan(browser_subgraph_sha256=browser_sha, changed_aspects=changed_aspects, fallback_reason=fallback_reason, impact_proof_sha256=proof, live_modules=live_modules, mode=mode, run_live_tier=run_live_tier, tier1_modules=tier1_modules)
	# @used-by :meth:`AstDiffImpactSelector.select()`
	@staticmethod
	def __collect_test_modules(tests_dir: Path) -> tuple[list[str], list[str]]:
		t1 = sorted((p.name for p in tests_dir.glob('test_*.py') if p.is_file())) if tests_dir.is_dir() else []
		live_dir = tests_dir / 'live'
		live = sorted((p.name for p in live_dir.glob('test_*.py') if p.is_file())) if live_dir.is_dir() else []
		return (t1, live)
	# @used-by :meth:`AstDiffImpactSelector.select()`
	@staticmethod
	def __diff_entries(wt_path: Path, target_branch: str) -> tuple[list[tuple[str, str, str | None]], bool]:
		proc = RepoGate(wt_path).run_read(['diff', '--name-status', '-z', '-M', f'{target_branch}..HEAD'], check=False)
		toks = [t for t in (proc.stdout.decode('utf-8', errors='replace') if 0 == proc.returncode else '').split('\x00') if t]
		idx, out = (0, [])
		while idx + 1 < len(toks):
			st = toks[idx]
			step = 3 if st[:1].upper() in ('R', 'C') and idx + 2 < len(toks) else 2
			out.append((st, toks[idx + step - 1].replace('\\', '/'), toks[idx + 1].replace('\\', '/') if 3 == step else None))
			idx += step
		return (out, 0 == proc.returncode)
	# @used-by :meth:`AstDiffImpactSelector.__eval_entry()`
	@classmethod
	def __eval_config_file(cls, st: str, path: str, old_path: str | None, index: dict[str, Any] | None, ctx: dict[str, Any]) -> None:
		if cls.__is_global_infra(path) or (None is not old_path and cls.__is_global_infra(old_path)):
			ctx['global_infra'] = True
		else:
			asp = f'cfg:{old_path or path}'
			ctx['aspects'].add(asp)
			mapped = TestImpactIndex.tests_for_aspects(index, {asp}) if None is not index else set()
			for nid in mapped:
				cls.__add_nodeid(nid, ctx)
			if (not mapped) and 'A' != st[:1].upper():
				ctx['unmapped'] = True
	# 2026-12-23 "Implement AstDiffImpactSelector and LandSuiteRunner for selective worktree landings": https://github.com/dmitry-ai/harness/issues/865
	# @used-by :meth:`AstDiffImpactSelector.select()`
	@classmethod
	def __eval_entry(cls, wt_path: Path, target_branch: str, entry: tuple[str, str, str | None], index: dict[str, Any] | None, ctx: dict[str, Any]) -> None:
		st, path, old_path = entry
		if None is not old_path and old_path.startswith('scripts/') and (not path.startswith('scripts/')):
			if old_path.endswith('.py'):
				cls.__eval_script_py(wt_path, target_branch, 'D', old_path, None, index, ctx)
			else:
				ctx['unindexed_non_py'] = True
		if path.startswith('tests/') or (None is not old_path and old_path.startswith('tests/')):
			cls.__eval_test_file(wt_path, st, path, old_path, ctx)
		elif (path.startswith('scripts/') and path.endswith('.py')) or (None is not old_path and old_path.startswith('scripts/') and old_path.endswith('.py')):
			cls.__eval_script_py(wt_path, target_branch, st, path, old_path, index, ctx)
		elif AstSymbolHasher.is_tracked_config_rel(path) or (None is not old_path and AstSymbolHasher.is_tracked_config_rel(old_path)):
			cls.__eval_config_file(st, path, old_path, index, ctx)
		elif path.startswith('scripts/'):
			if cls.__is_browser_path(path):
				ctx['run_live'] = True
				ctx['aspects'].add(f'file:{path}')
			else:
				ctx['unindexed_non_py'] = True
	# @used-by :meth:`AstDiffImpactSelector.__eval_entry()`
	@classmethod
	def __eval_script_py(cls, wt_path: Path, target_branch: str, st: str, path: str, old_path: str | None, index: dict[str, Any] | None, ctx: dict[str, Any]) -> None:
		base_rel = old_path or path
		before_m = AstSymbolHasher.hash_source(cls.__git_show(wt_path, target_branch, base_rel), base_rel)
		head_fp = wt_path / path
		head_src = head_fp.read_text(encoding='utf-8', errors='replace') if 'D' != st[:1].upper() and head_fp.is_file() else ''
		after_m = AstSymbolHasher.hash_source(head_src, path)
		changed = AstSymbolHasher.diff_symbol_maps(before_m, after_m)
		if changed:
			if cls.__is_global_infra(path) or (None is not old_path and cls.__is_global_infra(old_path)):
				ctx['global_infra'] = True
			if cls.__is_browser_path(path) or (None is not old_path and cls.__is_browser_path(old_path)):
				ctx['run_live'] = True
			cls.__map_changed_symbols(changed, before_m, index, ctx)
	# @used-by :meth:`AstDiffImpactSelector.__eval_entry()`
	@classmethod
	def __eval_test_file(cls, wt_path: Path, st: str, path: str, old_path: str | None, ctx: dict[str, Any]) -> None:
		if cls.__is_global_infra(path) or (None is not old_path and cls.__is_global_infra(old_path)):
			ctx['global_infra'] = True
		elif path.startswith('tests/live/'):
			ctx['run_live'] = True
			if 'D' != st[:1].upper() and Path(path).name in ctx['all_live']:
				ctx['sel_live'].add(Path(path).name)
		elif path.startswith('tests/test_') and path.endswith('.py') and 2 == len(Path(path).parts):
			if 'D' != st[:1].upper() and (wt_path / path).is_file():
				ctx['sel_t1'].add(Path(path).name)
		else:
			ctx['global_infra'] = True
	# @used-by :meth:`AstDiffImpactSelector.__eval_script_py()`
	@staticmethod
	def __git_show(wt_path: Path, ref: str, rel: str) -> str:
		proc = RepoGate(wt_path).run_read(['show', f'{ref}:{rel}'], check=False)
		return proc.stdout.decode('utf-8', errors='replace') if 0 == proc.returncode else ''
	# @used-by :meth:`AstDiffImpactSelector.select()`
	@staticmethod
	def __git_tree_sha(wt_path: Path, rev: str) -> str:
		proc = RepoGate(wt_path).run_read(['rev-parse', '--verify', f'{rev}^{{tree}}'], check=False)
		return proc.stdout.decode('utf-8', errors='replace').strip() if 0 == proc.returncode else ''
	# @used-by :meth:`AstDiffImpactSelector.__eval_entry()`
	# @used-by :meth:`AstDiffImpactSelector.__eval_script_py()`
	@classmethod
	def __is_browser_path(cls, rel: str) -> bool:
		return rel in cls.__BROWSER_FILES or rel.startswith(cls.__BROWSER_PREFIXES)
	# @used-by :meth:`AstDiffImpactSelector.__eval_config_file()`
	# @used-by :meth:`AstDiffImpactSelector.__eval_script_py()`
	# @used-by :meth:`AstDiffImpactSelector.__eval_test_file()`
	@classmethod
	def __is_global_infra(cls, rel: str) -> bool:
		return rel in cls.__GLOBAL_INFRA_FILES or rel.startswith(cls.__GLOBAL_INFRA_PREFIXES)
	# @used-by :meth:`AstDiffImpactSelector.__eval_script_py()`
	@classmethod
	def __map_changed_symbols(cls, changed: set[str], before_m: dict[str, str], index: dict[str, Any] | None, ctx: dict[str, Any]) -> None:
		for sym in sorted(changed):
			asp = f'sym:{sym}'
			ctx['aspects'].add(asp)
			mapped = TestImpactIndex.tests_for_aspects(index, {asp}) if None is not index else set()
			for nid in mapped:
				cls.__add_nodeid(nid, ctx)
			if (not mapped) and sym in before_m:
				ctx['unmapped'] = True
	# @used-by :meth:`AstDiffImpactSelector.select()`
	@classmethod
	def __merge_xref_tests(cls, xref_test_modules: Sequence[str], ctx: dict[str, Any]) -> None:
		for mod in xref_test_modules:
			cls.__add_nodeid(str(mod), ctx)
	# @used-by :meth:`AstDiffImpactSelector.select()`
	@staticmethod
	def __resolve_fallback(*, force_full_anchor: bool, diff_ok: bool, all_t1: list[str], index: dict[str, Any] | None, max_selective_commits: int, max_fanout_ratio: float, ctx: dict[str, Any]) -> str | None:
		checks = ((force_full_anchor, 'force_full_anchor'), (not diff_ok, 'git_diff_error'), (not all_t1, 'no_tier1_modules'), (None is index, 'missing_or_invalid_index'), (None is not index and int(index.get('selective_commits_since_anchor') or 0) >= max_selective_commits, 'anchor_drift_limit'), (ctx['global_infra'], 'global_infra_changed'), (ctx['unindexed_non_py'], 'unindexed_non_py_change'), (ctx['unmapped'], 'unmapped_aspect'), (not ctx['sel_t1'], 'empty_selection'), (bool(all_t1) and len(ctx['sel_t1']) > max_fanout_ratio * len(all_t1), 'fanout_threshold_exceeded'))
		return next((reason for cond, reason in checks if cond), None)
	# @used-by :meth:`Df.Harness.Git.LandSuiteRunner.LandSuiteRunner.select_plan()`
	# @used-by :meth:`Df.Harness.Git.LandTimeoutEscalationSpecification.LandTimeoutEscalationSpecification.__related_test_stems()`
	# @used-by :meth:`test_w3_selective_land_runner.W3SelectiveLandRunnerTests.test_01_ast_diff_impact_selector_subset_comment_invariance_and_xref_union()`
	# @used-by :meth:`test_w3_selective_land_runner.W3SelectiveLandRunnerTests.test_02_ast_diff_impact_selector_fail_closed_fallbacks()`
	# @used-by :meth:`test_w3_selective_land_runner.W3SelectiveLandRunnerTests.test_07_config_aspects_to_dict_and_overlay_composition_with_subset_diff_cov()`
	# @used-by :meth:`test_w3_selective_land_runner.W3SelectiveLandRunnerTests.test_08_f1_to_f4_live_cache_rebase_hit_staged_promotion_anchor_live_cov_and_fixture_fail_closed()`
	@classmethod
	def select(cls, wt_path: Path | str, target_branch: str, *, index_path: Path | None=None, force_full_anchor: bool=False, max_selective_commits: int=DEFAULT_MAX_SELECTIVE_COMMITS, max_fanout_ratio: float=DEFAULT_MAX_FANOUT, xref_test_modules: Sequence[str]=()) -> AstDiffImpactSelector.Plan:
		wt = Path(wt_path).resolve()
		all_t1, all_live = cls.__collect_test_modules(wt / 'tests')
		entries, diff_ok = cls.__diff_entries(wt, target_branch)
		index = TestImpactIndex.load(index_path) if None is not index_path else None
		ctx: dict[str, Any] = {'all_live': set(all_live), 'all_t1': set(all_t1), 'aspects': set(), 'global_infra': False, 'run_live': False, 'sel_live': set(), 'sel_t1': set(), 'unindexed_non_py': False, 'unmapped': False}
		for entry in entries:
			cls.__eval_entry(wt, target_branch, entry, index, ctx)
		cls.__merge_xref_tests(xref_test_modules, ctx)
		fb = cls.__resolve_fallback(force_full_anchor=force_full_anchor, diff_ok=diff_ok, all_t1=all_t1, index=index, max_selective_commits=max_selective_commits, max_fanout_ratio=max_fanout_ratio, ctx=ctx)
		mode = 'impact_subset' if None is fb else 'full_anchor'
		t1_mods = tuple(sorted(ctx['sel_t1'])) if 'impact_subset' == mode else ()
		run_live = bool(ctx['run_live'] and all_live)
		live_mods = (tuple(sorted(ctx['sel_live'])) if ctx['sel_live'] else tuple(all_live)) if run_live else ()
		return cls.__build_plan(mode=mode, tier1_modules=t1_mods, run_live_tier=run_live, live_modules=live_mods, browser_sha=cls.__browser_subgraph_sha(wt), changed_aspects=tuple(sorted(ctx['aspects'])), fallback_reason=fb, anchor_sha=str((index or {}).get('anchor_commit_sha') or ''), base_tree=cls.__git_tree_sha(wt, target_branch), cand_tree=cls.__git_tree_sha(wt, 'HEAD'))
