# 2026-12-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-24 "Memoize immutable commit-addressed Git reads in ImmutableGitReadCache": https://github.com/dmitry-ai/harness/issues/908
from __future__ import annotations
from collections import OrderedDict
from collections.abc import Sequence
from pathlib import Path
from typing import Any
from Df.Core.Git.SystemGitResolver import SystemGitResolver
import hashlib
import os
import re
import subprocess
import threading
class ImmutableGitReadCache:
	MAX_ENTRIES = 512
	_DECORATE_FMT_RE = re.compile(r'%(?:[dDS]|\((?:decorate|describe)\b)')
	_HEX40_RE = re.compile(r'^[0-9a-f]{40}$')
	_KNOWN_ANCESTORS: OrderedDict[tuple[str, str], set[str]] = OrderedDict()
	_LOCK = threading.Lock()
	_LRU: OrderedDict[tuple[Any, ...], str | None] = OrderedDict()
	_NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
	_ORIG_RUN = subprocess.run
	# @used-by :meth:`ImmutableGitReadCache.__extract_verified_ancestors()`
	@classmethod
	def __ancestors_from_rs_records(cls, value: str) -> set[str]:
		r: set[str] = set()
		for seg in value.split('\x1e')[1:]:
			if 40 < len(seg) and '\x1f' == seg[40] and cls._HEX40_RE.match(seg[:40]):
				r.add(seg[:40])
		return r
	# @used-by :meth:`ImmutableGitReadCache.read_text()`
	@classmethod
	def __cache_get(cls, key: tuple[Any, ...]) -> tuple[bool, str | None]:
		with cls._LOCK:
			hit = key in cls._LRU
			val = cls._LRU.get(key)
			if hit:
				cls._LRU.move_to_end(key)
		return (hit, val)
	# @used-by :meth:`ImmutableGitReadCache.__store_miss()`
	@classmethod
	def __cache_put(cls, key: tuple[Any, ...], value: str | None, anc_scope: tuple[str, str] | None=None, found: set[str] | None=None) -> None:
		with cls._LOCK:
			cls._LRU[key] = value
			cls._LRU.move_to_end(key)
			while cls.MAX_ENTRIES < len(cls._LRU):
				cls._LRU.popitem(last=False)
			if found and None is not anc_scope:
				bucket = cls._KNOWN_ANCESTORS.setdefault(anc_scope, set())
				bucket.update(found)
				cls._KNOWN_ANCESTORS.move_to_end(anc_scope)
				while cls.MAX_ENTRIES < len(cls._KNOWN_ANCESTORS):
					cls._KNOWN_ANCESTORS.popitem(last=False)
	# @used-by :meth:`ImmutableGitReadCache.read_text()`
	@classmethod
	def __classify_key(cls, ctx: tuple[Path, str, str], args: tuple[str, ...]) -> tuple[tuple[Any, ...] | None, tuple[str, str] | None, str, bool]:
		common_dir, head_oid, shallow_sig = ctx
		fmt = cls.__extract_log_format(args)
		if None is not fmt:
			r: tuple[tuple[Any, ...] | None, tuple[str, str] | None, str, bool] = ((head_oid, shallow_sig, 'log', args), (head_oid, shallow_sig), fmt, False)
		elif 2 == len(args) and 'show' == args[0]:
			s_key, allow_neg = cls.__classify_show_key(common_dir, head_oid, shallow_sig, args[1])
			r = (s_key, None, '', allow_neg)
		else:
			r = (None, None, '', False)
		return r
	# @used-by :meth:`ImmutableGitReadCache.__classify_key()`
	@classmethod
	def __classify_show_key(cls, common_dir: Path, head_oid: str, shallow_sig: str, spec: str) -> tuple[tuple[Any, ...] | None, bool]:
		r: tuple[tuple[Any, ...] | None, bool] = (None, False)
		rev, sep, rel = spec.partition(':')
		if sep and rel and (not spec.startswith('-')):
			if rev in ('HEAD', 'HEAD^'):
				r = ((head_oid, shallow_sig, 'show', f'{head_oid}{rev[4:]}:{rel}'), True)
			elif cls.__is_hex_commit_rev(rev):
				base_sha = rev[:-1] if rev.endswith('^') else rev
				with cls._LOCK:
					known = base_sha == head_oid or base_sha in cls._KNOWN_ANCESTORS.get((head_oid, shallow_sig), ())
				norm = f'{rev}:{rel}'
				r = ((head_oid, shallow_sig, 'show', norm), True) if known else ((str(common_dir), head_oid, shallow_sig, 'show', norm), False)
		return r
	# @used-by :meth:`ImmutableGitReadCache.read_text()`
	@staticmethod
	def __exec_git(repo: str | Path, args: tuple[str, ...], timeout: int) -> tuple[int, str | None]:
		env = {**os.environ, 'GIT_OPTIONAL_LOCKS': '0'}
		git_bin = SystemGitResolver.resolve() or 'git'
		proc = subprocess.run([git_bin, '--no-optional-locks', '-C', str(Path(repo)), *args], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', errors='replace', env=env, timeout=timeout, check=False, creationflags=ImmutableGitReadCache._NO_WINDOW)
		out = proc.stdout.decode('utf-8', errors='replace') if isinstance(proc.stdout, (bytes, bytearray)) else proc.stdout
		return (proc.returncode, out if 0 == proc.returncode else None)
	# @used-by :meth:`ImmutableGitReadCache.__classify_key()`
	@classmethod
	def __extract_log_format(cls, args: tuple[str, ...]) -> str | None:
		bounds = cls.__log_bounds(args)
		r: str | None = None
		if None is not bounds:
			idx, end = bounds
			fmt: str | None = ''
			while idx < end and None is not fmt:
				idx, fmt = cls.__step_log_token(args, idx, end, fmt)
			r = fmt or None
		return r
	# @used-by :meth:`ImmutableGitReadCache.__store_miss()`
	@classmethod
	def __extract_verified_ancestors(cls, args: tuple[str, ...], fmt: str, value: str | None) -> set[str]:
		txt = value or ''
		if not txt:
			r: set[str] = set()
		elif fmt.startswith('%x1e%H%x1f'):
			r = cls.__ancestors_from_rs_records(txt)
		elif '%H' == fmt and (not {'--name-only', '--name-status'}.intersection(args)):
			r = set(filter(cls._HEX40_RE.match, map(str.strip, txt.splitlines())))
		elif fmt.startswith(('%H%x00', '%H%x1f', '%H ')) and cls.__is_single_commit_log(args):
			r = set(filter(cls._HEX40_RE.match, (txt[:40],)))
		else:
			r = set()
		return r
	# @used-by :meth:`ImmutableGitReadCache.resolve_head_context()`
	@staticmethod
	def __has_history_overrides(common_dir: Path, git_dir: Path) -> bool:
		r = (common_dir / 'info' / 'grafts').is_file() or (git_dir / 'info' / 'grafts').is_file()
		if not r:
			rep = common_dir / 'refs' / 'replace'
			r = rep.is_dir() and any((p.is_file() for p in rep.rglob('*')))
		if (not r) and (common_dir / 'packed-refs').is_file():
			try:
				r = 'refs/replace/' in (common_dir / 'packed-refs').read_text(encoding='utf-8', errors='replace')
			except OSError:
				r = True
		return r
	# @used-by :meth:`ImmutableGitReadCache.__step_log_token()`
	@staticmethod
	def __is_head_log_token(tok: str) -> bool:
		if tok in ('--fixed-strings', '--name-only', '--name-status', '--no-decorate', 'HEAD'):
			r = True
		elif (tok.startswith('-n') and tok[2:].isdigit()) or (tok.startswith('--max-count=') and tok[12:].isdigit()) or tok.startswith('--grep='):
			r = True
		else:
			r = False
		return r
	# @used-by :meth:`ImmutableGitReadCache.__classify_show_key()`
	@classmethod
	def __is_hex_commit_rev(cls, rev: str) -> bool:
		base = rev[:-1] if rev.endswith('^') else rev
		return bool(cls._HEX40_RE.match(base))
	# @used-by :meth:`ImmutableGitReadCache.__extract_verified_ancestors()`
	@staticmethod
	def __is_single_commit_log(args: tuple[str, ...]) -> bool:
		bounds = ImmutableGitReadCache.__log_bounds(args)
		toks = args[bounds[0]:bounds[1]] if None is not bounds else ()
		has_flag = '-n1' in toks or '--max-count=1' in toks
		has_pair = any((('-n', '1') == toks[i:i + 2] for i in range(len(toks))))
		return has_flag or has_pair
	# @used-by :meth:`ImmutableGitReadCache.__store_miss()`
	@staticmethod
	def __is_tree_show_output(args: tuple[str, ...], out: str | None) -> bool:
		return 2 == len(args) and 'show' == args[0] and isinstance(out, str) and out.startswith(f'tree {args[1]}\n\n')
	# @used-by :meth:`ImmutableGitReadCache.__extract_log_format()`
	# @used-by :meth:`ImmutableGitReadCache.__is_single_commit_log()`
	@staticmethod
	def __log_bounds(args: tuple[str, ...]) -> tuple[int, int] | None:
		start = 2 if ('-c', 'core.quotepath=false') == args[:2] else 0
		r: tuple[int, int] | None = None
		if start < len(args) and 'log' == args[start]:
			end = args.index('--', start + 1) if '--' in args[start + 1:] else len(args)
			r = (start + 1, end)
		return r
	# @used-by :meth:`ImmutableGitReadCache.__step_log_token()`
	@classmethod
	def __parse_custom_format(cls, tok: str) -> str | None:
		raw = tok.split('=', 1)[1]
		tpl = raw[8:] if raw.startswith('tformat:') else (raw[7:] if raw.startswith('format:') else raw)
		return tpl if '%' in tpl and (not cls._DECORATE_FMT_RE.search(tpl)) else None
	# @used-by :meth:`ImmutableGitReadCache.resolve_head_context()`
	@staticmethod
	def __shallow_signature(common_dir: Path, git_dir: Path) -> str | None:
		paths = (common_dir / 'shallow',) if common_dir == git_dir else (common_dir / 'shallow', git_dir / 'shallow')
		present = [p for p in paths if p.is_file()]
		r: str | None = ''
		if present:
			try:
				h = hashlib.sha256()
				for idx, p in enumerate(present):
					lines = sorted((ln.strip() for ln in p.read_text(encoding='utf-8', errors='replace').splitlines() if ln.strip()))
					h.update((f'{idx}:' + '|'.join(lines) + '\n').encode('utf-8'))
				r = h.hexdigest()
			except OSError:
				r = None
		return r
	# @used-by :meth:`ImmutableGitReadCache.__extract_log_format()`
	@classmethod
	def __step_log_token(cls, args: tuple[str, ...], idx: int, end: int, fmt: str) -> tuple[int, str | None]:
		tok = args[idx]
		if '-n' == tok and idx + 1 < end and args[idx + 1].isdigit():
			r: tuple[int, str | None] = (idx + 2, fmt)
		elif tok.startswith(('--format=', '--pretty=')):
			r = (idx + 1, cls.__parse_custom_format(tok))
		elif cls.__is_head_log_token(tok):
			r = (idx + 1, fmt)
		else:
			r = (end, None)
		return r
	# @used-by :meth:`ImmutableGitReadCache.read_text()`
	@classmethod
	def __store_miss(cls, tup: tuple[str, ...], meta: tuple[tuple[Any, ...] | None, tuple[str, str] | None, str, bool], code: int, out: str | None) -> None:
		key, anc_scope, fmt, allow_neg = meta
		if None is not key:
			if 0 == code and (not cls.__is_tree_show_output(tup, out)):
				cls.__cache_put(key, out, anc_scope, cls.__extract_verified_ancestors(tup, fmt, out))
			elif allow_neg and 128 == code:
				cls.__cache_put(key, None)
	# @used-by :meth:`test_immutable_git_read_memoization.ImmutableGitReadMemoizationTests.test_01_df_git_read_text_memoizes_commit_reads_and_invalidates_on_head_advance()`
	# @used-by :meth:`test_immutable_git_read_memoization.ImmutableGitReadMemoizationTests.test_02_mutable_index_working_tree_branch_and_override_reads_never_cache()`
	# @used-by :meth:`test_immutable_git_read_memoization.ImmutableGitReadMemoizationTests.test_03_read_cache_shares_immutable_head_log_across_instances_and_keeps_dirty_extrinsic()`
	# @used-by :meth:`test_immutable_git_read_memoization.ImmutableGitReadMemoizationTests.test_04_shallow_boundary_digest_and_verified_ancestor_negative_caching()`
	# @used-by :meth:`test_immutable_git_read_memoization.ImmutableGitReadMemoizationTests.test_05_custom_log_format_and_tree_header_isolation()`
	@classmethod
	def clear(cls) -> None:
		with cls._LOCK:
			cls._LRU.clear()
			cls._KNOWN_ANCESTORS.clear()
	# @used-by :meth:`Df.Harness.Gate.XrefChecker.XrefChecker.has_worktree_xref_diff()`
	# @used-by :meth:`Df.Harness.Issue.ReadCache.ReadCache.__read_head_oid()`
	# @used-by :meth:`ImmutableGitReadCache.resolve_head_context()`
	@classmethod
	def read_head_oid(cls, repo: str | Path) -> str:
		gdir = cls.resolve_git_dir(Path(repo).resolve())
		r = ''
		if None is not gdir and (gdir / 'HEAD').is_file():
			try:
				head_txt = (gdir / 'HEAD').read_text(encoding='utf-8', errors='replace').strip()
			except OSError:
				head_txt = ''
			if not head_txt.startswith('ref:'):
				r = head_txt
			else:
				ref_name = head_txt.split(':', 1)[1].strip()
				r = cls.read_ref_oid(gdir, cls.resolve_common_dir(gdir), ref_name) or head_txt
		return r
	# @used-by :meth:`Df.Harness.Issue.ReadCache.ReadCache.__read_packed_ref()`
	# @used-by :meth:`ImmutableGitReadCache.read_ref_oid()`
	@staticmethod
	def read_packed_ref(gdir: Path, ref_name: str) -> str:
		r = ''
		packed = gdir / 'packed-refs'
		if packed.is_file():
			try:
				for line in packed.read_text(encoding='utf-8', errors='replace').splitlines():
					if line and (not line.startswith(('#', '^'))) and line.endswith(' ' + ref_name):
						r = line.split(' ', 1)[0].strip()
						break
			except OSError:
				r = ''
		return r
	# @used-by :meth:`Df.Harness.Gate.XrefChecker.XrefChecker.has_worktree_xref_diff()`
	# @used-by :meth:`Df.Harness.Issue.ReadCache.ReadCache.__read_ref_oid()`
	# @used-by :meth:`ImmutableGitReadCache.read_head_oid()`
	@classmethod
	def read_ref_oid(cls, gdir: Path, common_dir: Path, ref_name: str) -> str:
		r = ''
		for base in (gdir, common_dir) if common_dir != gdir else (gdir,):
			ref_file = base / ref_name
			if ref_file.is_file():
				try:
					r = ref_file.read_text(encoding='utf-8', errors='replace').strip()
				except OSError:
					r = ''
				if r:
					break
		if not r:
			r = cls.read_packed_ref(common_dir, ref_name) or (cls.read_packed_ref(gdir, ref_name) if common_dir != gdir else '')
		return r
	# @used-by :func:`Df.Core.lib.git.df_git_read_text()`
	# @used-by :func:`Df.Core.lib.json_io.df_json_dict_load()`
	# @used-by :func:`Df.Harness.lib.ag_daemon._parse_daemon_file()`
	# @used-by :func:`Df.Harness.lib.ag_daemon.dfh_read_current_conversation_title()`
	# @used-by :func:`Df.Harness.lib.ag_inputs.dfh_project_roots()`
	# @used-by :func:`Df.Harness.lib.cleanup_lifecycle_ops._safe_json_dict()`
	# @used-by :func:`Df.Harness.lib.cleanup_lifecycle_ops._step_response_time()`
	# @used-by :func:`Df.Harness.lib.cleanup_store_ops._extract_legacy_job_id()`
	# @used-by :func:`Df.Harness.lib.cleanup_store_ops.dfh_read_store_json()`
	# @used-by :func:`Df.Harness.lib.cli_domain_ops._merge_prior_collection()`
	# @used-by :func:`Df.Harness.lib.cli_input._check_parallel_answer_md_guard()`
	# @used-by :func:`Df.Harness.lib.code_size_ops.dfh_build_ast_module_manifest()`
	# @used-by :func:`Df.Harness.lib.completion_checks._scan_kb_touched_file()`
	# @used-by :func:`Df.Harness.lib.completion_compaction._is_pre_checkpoint_authored()`
	# @used-by :func:`Df.Harness.lib.completion_links._validate_fragment()`
	# @used-by :func:`Df.Harness.lib.completion_links._validate_line_fragment()`
	# @used-by :func:`Df.Harness.lib.config_blocks.dfh_load_discovery_manifest()`
	# @used-by :func:`Df.Harness.lib.env_isolation_ops._extract_worktree_land_gates()`
	# @used-by :func:`Df.Harness.lib.env_isolation_ops._verify_contract_test_ref()`
	# @used-by :func:`Df.Harness.lib.env_isolation_ops.dfh_audit_metadata_test_env_isolation()`
	# @used-by :func:`Df.Harness.lib.grounding.dfh_load_fact_ledger()`
	# @used-by :func:`Df.Harness.lib.hook_addon_ops.dfh_inspect_companion_runtime_health()`
	# @used-by :func:`Df.Harness.lib.hook_budget_ops._cached_top_imports()`
	# @used-by :func:`Df.Harness.lib.hook_crash_ops._issue_evidence_mentions_crash()`
	# @used-by :func:`Df.Harness.lib.hook_crash_ops._load_turn_state_optional()`
	# @used-by :func:`Df.Harness.lib.hook_crash_ops.dfh_load_turn_rows()`
	# @used-by :func:`Df.Harness.lib.hook_crash_ops.dfh_load_violation_receipt()`
	# @used-by :func:`Df.Harness.lib.hook_markdown_ops.dfh_resolve_markdown_content_with_baseline()`
	# @used-by :func:`Df.Harness.lib.hook_runtime_ops.dfh_iter_turn_state_files()`
	# @used-by :func:`Df.Harness.lib.hook_runtime_ops.dfh_read_jsonl_dicts()`
	# @used-by :func:`Df.Harness.lib.hook_stop_ops.dfh_load_guard()`
	# @used-by :func:`Df.Harness.lib.hook_subagent_ops._read_turn_segment()`
	# @used-by :func:`Df.Harness.lib.hook_trace_cache._load_base_disk_index()`
	# @used-by :func:`Df.Harness.lib.issue_turn.dfh_load_issue_record()`
	# @used-by :func:`Df.Harness.lib.journal_records.dfh_recover_step()`
	# @used-by :func:`Df.Harness.lib.journal_records.dfh_verify_answer()`
	# @used-by :func:`Df.Harness.lib.journal_sync_ops.dfh_read_index_doc()`
	# @used-by :func:`Df.Harness.lib.journal_upgrade._overlay_needs_sync()`
	# @used-by :func:`Df.Harness.lib.journal_upgrade._rewrite_journal_readme()`
	# @used-by :func:`Df.Harness.lib.journal_upgrade._sync_overlay_journal_slot()`
	# @used-by :func:`Df.Harness.lib.journal_upgrade._unit_needs_upgrade()`
	# @used-by :func:`Df.Harness.lib.lite_lease._load_disk_turn_state()`
	# @used-by :func:`Df.Harness.lib.lite_lease.dfh_load_lite_lease()`
	# @used-by :func:`Df.Harness.lib.native_ag_plan._plan_ag_hooks()`
	# @used-by :func:`Df.Harness.lib.native_ag_plan._plan_ag_mcp_json()`
	# @used-by :func:`Df.Harness.lib.native_codex_plan._plan_codex_roles()`
	# @used-by :func:`Df.Harness.lib.native_codex_plan._plan_codex_skills()`
	# @used-by :func:`Df.Harness.lib.native_links.dfh_load_state()`
	# @used-by :func:`Df.Harness.lib.path_discovery._project_file_matches_root()`
	# @used-by :func:`Df.Harness.lib.path_resolve.dfh_load_registry()`
	# @used-by :func:`Df.Harness.lib.path_schema._project_json_fs_profile()`
	# @used-by :func:`Df.Harness.lib.project.dfh_rewrite_json_file()`
	# @used-by :func:`Df.Harness.lib.proof_metadata.dfh_reuse_equivalent_proof()`
	# @used-by :func:`Df.Harness.lib.request_binding._validate_text_project_marker()`
	# @used-by :func:`Df.Harness.lib.request_binding.dfh_native_project_id()`
	# @used-by :func:`Df.Harness.lib.research.dfh_observed_use()`
	# @used-by :func:`Df.Harness.lib.rule_splitter.dfh_split_rules()`
	# @used-by :func:`Df.Harness.lib.runtime_cache._load_uncached_settings()`
	# @used-by :func:`Df.Harness.lib.runtime_snapshot_ops.dfh_read_pointer()`
	# @used-by :func:`Df.Harness.lib.shadow_clone.dfh_build_stop_transcript()`
	# @used-by :func:`Df.Harness.lib.shadow_command._stage_ag_from_receipt()`
	# @used-by :func:`Df.Harness.lib.snapshot_canary_ops.dfh_inspect_fallback_timeout_spike()`
	# @used-by :func:`Df.Harness.lib.text_claims._collect_ref_inputs()`
	# @used-by :func:`Df.Harness.lib.text_core._load_ban_candidates()`
	# @used-by :func:`Df.Harness.lib.text_review.dfh_text_review_state()`
	# @used-by :func:`Df.Harness.lib.text_sources.dfh_check_claim_sources()`
	# @used-by :func:`Df.Harness.lib.text_sources.dfh_source_attempt()`
	# @used-by :func:`Df.Harness.lib.trace_review._update_candidate_read_entry()`
	# @used-by :func:`Df.Harness.lib.worktree.dfh_has_origin_remote()`
	# @used-by :func:`agent_tools.gates.reviewer_isolation._is_candidate_child_context()`
	# @used-by :func:`check_pre_invocation._fast_overlay_allows_default()`
	# @used-by :func:`git_fixture_cache._append_origin_remote()`
	# @used-by :func:`git_fixture_cache.clone_template_committed_pair()`
	# @used-by :func:`git_fixture_cache.clone_template_git_repo()`
	# @used-by :func:`test_answer_prepare_receipt._prepare_turn()`
	# @used-by :func:`test_arch_audit_gates._seed_governed_repo()`
	# @used-by :func:`test_arch_finding_supersession.index_data()`
	# @used-by :func:`test_atomic_prepare_and_narrowed_reconcile_m7._init_review_ready_project()`
	# @used-by :func:`test_canary_structural_budget._seed_canary_repo()`
	# @used-by :func:`test_clarification_stop_consent._build_fixture()`
	# @used-by :func:`test_conflict_reservation_adopt._patch_reservation_steps()`
	# @used-by :func:`test_conflict_reservation_adopt._patch_turn_failed_readiness()`
	# @used-by :func:`test_contract_invariants._init_tracked_project()`
	# @used-by :func:`test_cross_repo_arch_audit._seed_repo()`
	# @used-by :func:`test_df_harness_s11_wave2e_arch._seed_repo()`
	# @used-by :func:`test_dirty_diff_issue_scope._init_repo()`
	# @used-by :func:`test_doc5_golden_feature_turn._extract_fixture_issue_actions()`
	# @used-by :func:`test_finalized_project_contract._complete_review_and_finalize()`
	# @used-by :func:`test_git_lifecycle_memoization._init_multi_issue_repo()`
	# @used-by :func:`test_github_release_service._init_repo()`
	# @used-by :func:`test_hook_runner_e2e_budget._configured_hook_specs()`
	# @used-by :func:`test_hook_runner_e2e_budget._configured_rules_gate_timeout()`
	# @used-by :func:`test_hook_runner_watchdog._seed_two_releases()`
	# @used-by :func:`test_incomplete_scope_regression_matrix._build_step_281_fixture()`
	# @used-by :func:`test_issue_conversation_isolation._init_code_repo()`
	# @used-by :func:`test_issue_first_pre_tool_use._init_github_project()`
	# @used-by :func:`test_magento_module_release_gate._init_module_repo()`
	# @used-by :func:`test_markdown_ratchet._init_git_repo()`
	# @used-by :func:`test_open_child_deferral_gate._init_repo()`
	# @used-by :func:`test_parent_child_commit_specification._init_repo()`
	# @used-by :func:`test_path_cache_and_diff_cov_perf._seed_cov_repo()`
	# @used-by :func:`test_project_rename._assert_renamed_journal_and_state()`
	# @used-by :func:`test_project_rename._assert_renamed_registrations()`
	# @used-by :func:`test_project_rename._seed_dual_antigravity()`
	# @used-by :func:`test_project_rename._target_analysis()`
	# @used-by :func:`test_repo_link_gate._init_tagged_repo()`
	# @used-by :func:`test_repo_tag_close_gate._init_tracked_repo()`
	# @used-by :func:`test_runtime_snapshot._seed_harness_git_repo()`
	# @used-by :func:`test_snapshot_canary_and_hook_crash_audit._seed_canary_repo()`
	# @used-by :func:`test_snapshot_latency_and_delegation_policy._seed_canary_repo()`
	# @used-by :func:`test_stop_emergency_capture_and_foreign_sync._reserve_foreign()`
	# @used-by :func:`test_tdd_comment_exemption._init_repo()`
	# @used-by :func:`test_tdd_completion._init_project_with_git_code()`
	# @used-by :func:`test_tdd_fast_path._init_repo()`
	# @used-by :func:`test_tdd_mechanical_exemption._init_repo()`
	# @used-by :func:`test_tdd_pre_tool_use._init_git_repo()`
	# @used-by :func:`test_tdd_pre_tool_use_perf._seed_multicommit_transcript()`
	# @used-by :func:`test_turn_scanner_and_stop_gate_prose._setup_phantom_action_trace()`
	# @used-by :func:`test_upwork_init_e2e._significant_analysis()`
	# @used-by :func:`test_upwork_init_e2e._write_falsifier_auditor()`
	# @used-by :func:`test_upwork_intake_and_blocked_report_e2e._assert_all_kb_dual_mode_doc4()`
	# @used-by :func:`turn_completion_bases.completed_tail_is_immutable()`
	# @used-by :meth:`Df.Harness.Analysis.Claim.ManifestPrimaryVerifier.ManifestPrimaryVerifier.__load_state()`
	# @used-by :meth:`Df.Harness.Analysis.Claim.ManifestPrimaryVerifier.ManifestPrimaryVerifier.verify()`
	# @used-by :meth:`Df.Harness.Analysis.ClaimGraph.ClaimGraph.__has_http_dns_error()`
	# @used-by :meth:`Df.Harness.Analysis.CodeOutlineCli.CodeOutlineCli.__read_json_dict()`
	# @used-by :meth:`Df.Harness.Analysis.CodeOutlineCli.CodeOutlineCli.__read_local_evidence()`
	# @used-by :meth:`Df.Harness.Analysis.CodeOutlineCli.CodeOutlineCli.code_outline()`
	# @used-by :meth:`Df.Harness.Analysis.Merger.Merger.__load_base()`
	# @used-by :meth:`Df.Harness.Analysis.ObservationBundleLoader.ObservationBundleLoader.__scan_ext_files()`
	# @used-by :meth:`Df.Harness.Analysis.ObservationHtmlResolver.ObservationHtmlResolver.__load_saved()`
	# @used-by :meth:`Df.Harness.Analysis.ObservationResolver.ObservationResolver.__lookup_index()`
	# @used-by :meth:`Df.Harness.Analysis.OwnedPublisher.OwnedPublisher.__commit_locked()`
	# @used-by :meth:`Df.Harness.Analysis.RedFlagSyncer.RedFlagSyncer.__sync_locked()`
	# @used-by :meth:`Df.Harness.App.AppBoundarySpecification.AppBoundarySpecification.scan_tree()`
	# @used-by :meth:`Df.Harness.App.AppRegistry.AppRegistry.__load_manifest()`
	# @used-by :meth:`Df.Harness.Arch.AdrPrecedentStore.AdrPrecedentStore.resolve_active_turn_consent()`
	# @used-by :meth:`Df.Harness.Arch.Catalog.Catalog.load()`
	# @used-by :meth:`Df.Harness.Arch.ConvergenceLedger.ConvergenceLedger.__jsonl_compacted()`
	# @used-by :meth:`Df.Harness.Arch.DesignIssueScopeResolver.DesignIssueScopeResolver.__lookup_parent_num()`
	# @used-by :meth:`Df.Harness.Arch.DesignIssueScopeResolver.DesignIssueScopeResolver.scan_turn_file()`
	# @used-by :meth:`Df.Harness.Arch.DesignProxyEvaluator.DesignProxyEvaluator.__load_package()`
	# @used-by :meth:`Df.Harness.Arch.Enforcement.Enforcement.__build_staged_entry()`
	# @used-by :meth:`Df.Harness.Arch.Enforcement.Enforcement.__is_comment_only_staged()`
	# @used-by :meth:`Df.Harness.Arch.Enforcement.Enforcement.load_merged_index()`
	# @used-by :meth:`Df.Harness.Arch.FactualClaimVerifier.FactualClaimVerifier.verify()`
	# @used-by :meth:`Df.Harness.Arch.ImpactManifestBuilder.ImpactManifestBuilder.__breaking_changes()`
	# @used-by :meth:`Df.Harness.Arch.ImpactManifestBuilder.ImpactManifestBuilder.__consumer_imports_for_file()`
	# @used-by :meth:`Df.Harness.Arch.ImpactManifestBuilder.ImpactManifestBuilder.__expand_used_by()`
	# @used-by :meth:`Df.Harness.Arch.ImpactManifestBuilder.ImpactManifestBuilder.__scan_consumers()`
	# @used-by :meth:`Df.Harness.Arch.ImpactManifestBuilder.ImpactManifestBuilder.derive_allowed_cross_imports()`
	# @used-by :meth:`Df.Harness.Arch.IssueSpecHydrator.IssueSpecHydrator.__read_candidate()`
	# @used-by :meth:`Df.Harness.Arch.IssueSpecHydrator.IssueSpecHydrator.requires_design_spec()`
	# @used-by :meth:`Df.Harness.Arch.ModuleBlobStore.ModuleBlobStore.__collect_active_package_hashes()`
	# @used-by :meth:`Df.Harness.Arch.PivotDivergenceSpecification.PivotDivergenceSpecification.__find_context_pointer()`
	# @used-by :meth:`Df.Harness.Arch.PrePrepareStaticGate.PrePrepareStaticGate.__check_python_file()`
	# @used-by :meth:`Df.Harness.Arch.PrePrepareStaticGate.PrePrepareStaticGate.__filter_code_budgets()`
	# @used-by :meth:`Df.Harness.Arch.PrePrepareStaticGate.PrePrepareStaticGate.__is_semantic_diff()`
	# @used-by :meth:`Df.Harness.Arch.ReadOnlyTurnSpecification.ReadOnlyTurnSpecification.__read_json_dict()`
	# @used-by :meth:`Df.Harness.Arch.RegressionGenealogySpecification.RegressionGenealogySpecification.__load_issue_json()`
	# @used-by :meth:`Df.Harness.Arch.RegressionGenealogySpecification.RegressionGenealogySpecification.__module_defect_tokens()`
	# @used-by :meth:`Df.Harness.Arch.RegressionGenealogySpecification.RegressionGenealogySpecification.__parse_open_defect_file()`
	# @used-by :meth:`Df.Harness.Arch.RegressionGenealogySpecification.RegressionGenealogySpecification.evaluate_markdown()`
	# @used-by :meth:`Df.Harness.Arch.RepoOwnerResolver.RepoOwnerResolver.__commondir_main_repo()`
	# @used-by :meth:`Df.Harness.Arch.RepoOwnerResolver.RepoOwnerResolver.gitdir_main_repo()`
	# @used-by :meth:`Df.Harness.Arch.RepoReceiptSpecification.RepoReceiptSpecification.__read_index()`
	# @used-by :meth:`Df.Harness.Arch.RepoReceiptSpecification.RepoReceiptSpecification.repo_slug()`
	# @used-by :meth:`Df.Harness.Arch.ResponseUnitDigestSpecification.ResponseUnitDigestSpecification.__load_legacy_response()`
	# @used-by :meth:`Df.Harness.Arch.ReviewIndexRepository.ReviewIndexRepository.load()`
	# @used-by :meth:`Df.Harness.Arch.SiblingSupersessionSpecification.SiblingSupersessionSpecification.__read_evidence_issue()`
	# @used-by :meth:`Df.Harness.Arch.SingleCodecAstChecker.SingleCodecAstChecker.scan_tree()`
	# @used-by :meth:`Df.Harness.Arch.StrategicPivotPackager.StrategicPivotPackager.__extract_turn_request()`
	# @used-by :meth:`Df.Harness.Arch.StrategicPivotPackager.StrategicPivotPackager.__read_safe_json()`
	# @used-by :meth:`Df.Harness.Arch.StrategicPivotValidator.StrategicPivotValidator.__ast_has_symbol()`
	# @used-by :meth:`Df.Harness.Arch.SymbolContractVerifier.SymbolContractVerifier.__class_members_in_file()`
	# @used-by :meth:`Df.Harness.Arch.TriageIssuePolicy.TriageIssuePolicy.__read_json_dict()`
	# @used-by :meth:`Df.Harness.Arch.WorktreeAuditPolicy.WorktreeAuditPolicy.__read_source()`
	# @used-by :meth:`Df.Harness.Arch.WorktreeAuditPolicy.WorktreeAuditPolicy.load_tracked_files()`
	# @used-by :meth:`Df.Harness.Arch.WorktreePivotResetter.WorktreePivotResetter.__build_archive_patch()`
	# @used-by :meth:`Df.Harness.Aspect.AspectPolicyPresenter.AspectPolicyPresenter.__load_state()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.LinkLocalTargetCheck.LinkLocalTargetCheck.__check_touched_markdown()`
	# @used-by :meth:`Df.Harness.Aspect.Providers.EvidenceIndexProvider.EvidenceIndexProvider.__collect_client_urls()`
	# @used-by :meth:`Df.Harness.Aspect.Providers.EvidenceIndexProvider.EvidenceIndexProvider.__read_project_job_id()`
	# @used-by :meth:`Df.Harness.Aspect.Providers.EvidenceIndexProvider.EvidenceIndexProvider.kb_membership_index()`
	# @used-by :meth:`Df.Harness.Aspect.Providers.TextBaselineProvider.TextBaselineProvider.read_baseline()`
	# @used-by :meth:`Df.Harness.Aspect.Providers.TextBaselineProvider.TextBaselineProvider.resolve_text()`
	# @used-by :meth:`Df.Harness.Aspect.Providers.Tier0IndexProvider.Tier0IndexProvider.build()`
	# @used-by :meth:`Df.Harness.Aspect.StageAdapter.StageAdapter.__read_turn_state_json()`
	# @used-by :meth:`Df.Harness.Cli.Dispatcher.Dispatcher.__run_validate_links()`
	# @used-by :meth:`Df.Harness.Completion.BlockedReportPolicySpecification.BlockedReportPolicySpecification.__workflow_events()`
	# @used-by :meth:`Df.Harness.Completion.BlockedReportPolicySpecification.BlockedReportPolicySpecification.continuation_issue()`
	# @used-by :meth:`Df.Harness.Completion.BlockedReportScopeSpecification.BlockedReportScopeSpecification.__load_evidence_state_parent()`
	# @used-by :meth:`Df.Harness.Completion.BlockedReportScopeSpecification.BlockedReportScopeSpecification.__scan_pivot_index()`
	# @used-by :meth:`Df.Harness.Completion.CompactionHashVerifier.CompactionHashVerifier.__persist_read_digest()`
	# @used-by :meth:`Df.Harness.Completion.CompactionHashVerifier.CompactionHashVerifier.__read_json_mapping()`
	# @used-by :meth:`Df.Harness.Completion.TurnSidecarCleaner.TurnSidecarCleaner.__open_turn_keys()`
	# @used-by :meth:`Df.Harness.Completion.TurnTelemetryRepository.TurnTelemetryRepository.__is_matching_launcher_turn()`
	# @used-by :meth:`Df.Harness.Completion.TurnTelemetryRepository.TurnTelemetryRepository.__read_budget_snapshot()`
	# @used-by :meth:`Df.Harness.Experiment.PlanLoader.PlanLoader.load_plan()`
	# @used-by :meth:`Df.Harness.Experiment.RunLoader.RunLoader.__load_raw()`
	# @used-by :meth:`Df.Harness.Gate.ActiveTurnPointer.ActiveTurnPointer.__state_file_fresh()`
	# @used-by :meth:`Df.Harness.Gate.ActiveTurnPointer.ActiveTurnPointer.read()`
	# @used-by :meth:`Df.Harness.Gate.CodeSizeStagedGate.CodeSizeStagedGate.verify()`
	# @used-by :meth:`Df.Harness.Gate.CodeStyleStagedGate.CodeStyleStagedGate.__read_staged_text()`
	# @used-by :meth:`Df.Harness.Gate.CommandRegexBanSpecification.CommandRegexBanSpecification.__read_target_text()`
	# @used-by :meth:`Df.Harness.Gate.CommandRegexBanSpecification.CommandRegexBanSpecification.scan_tree()`
	# @used-by :meth:`Df.Harness.Gate.GatePolicyInvariantSpecification.GatePolicyInvariantSpecification.verify_staged()`
	# @used-by :meth:`Df.Harness.Gate.HookManifestOverlapSpecification.HookManifestOverlapSpecification.__read_repo_text()`
	# @used-by :meth:`Df.Harness.Gate.HookStartupBudgetSpecification.HookStartupBudgetSpecification.__read_target_text()`
	# @used-by :meth:`Df.Harness.Gate.HookWorkspaceLocator.HookWorkspaceLocator.__overlay_allows()`
	# @used-by :meth:`Df.Harness.Gate.IssueCommentPreToolGate.IssueCommentPreToolGate.check()`
	# @used-by :meth:`Df.Harness.Gate.IssueCommentStagedGate.IssueCommentStagedGate.verify()`
	# @used-by :meth:`Df.Harness.Gate.LiteOverrideCli.LiteOverrideCli.__read_turn_state_readonly()`
	# @used-by :meth:`Df.Harness.Gate.LiteOverrideStore.LiteOverrideStore.load_lease()`
	# @used-by :meth:`Df.Harness.Gate.NestedWorkspaceCanarySpecification.NestedWorkspaceCanarySpecification.__seed_hermetic_paths()`
	# @used-by :meth:`Df.Harness.Gate.NestedWorkspaceCanarySpecification.NestedWorkspaceCanarySpecification.__seed_hermetic_runtime()`
	# @used-by :meth:`Df.Harness.Gate.NonPyCodeStyleSpecification.NonPyCodeStyleSpecification.is_magento_repo()`
	# @used-by :meth:`Df.Harness.Gate.PythonIntegrity.PythonIntegrity.verify_directory()`
	# @used-by :meth:`Df.Harness.Gate.PythonIntegrity.PythonIntegrity.verify_file()`
	# @used-by :meth:`Df.Harness.Gate.PythonIntegrity.PythonIntegrity.verify_touched()`
	# @used-by :meth:`Df.Harness.Gate.PythonIntegrity.PythonIntegrity.verify_worktree()`
	# @used-by :meth:`Df.Harness.Gate.RefusalBannerSpecification.RefusalBannerSpecification.__has_stall_denial()`
	# @used-by :meth:`Df.Harness.Gate.RefusalBannerSpecification.RefusalBannerSpecification.__read_json_dict()`
	# @used-by :meth:`Df.Harness.Gate.RepoLinkGate.RepoLinkGate.__read_staged_markdown()`
	# @used-by :meth:`Df.Harness.Gate.RepoOwnershipSpecification.RepoOwnershipSpecification.__extract_spec_file_repos()`
	# @used-by :meth:`Df.Harness.Gate.RepoTagGate.RepoTagGate.__resolve_origin_push_target()`
	# @used-by :meth:`Df.Harness.Gate.ReviewerIsolationPreToolGate.ReviewerIsolationPreToolGate.__load_active_context()`
	# @used-by :meth:`Df.Harness.Gate.RulesAuditChecker.RulesAuditChecker.__collect_skill_fingerprints()`
	# @used-by :meth:`Df.Harness.Gate.RulesAuditChecker.RulesAuditChecker.check_instruction_drift()`
	# @used-by :meth:`Df.Harness.Gate.RulesAuditor.RulesAuditor.__load_rule_entries()`
	# @used-by :meth:`Df.Harness.Gate.RulesAuditor.RulesAuditor.__prospective_rule_text()`
	# @used-by :meth:`Df.Harness.Gate.RulesManifest.RulesManifest.__split_codex_rule_paths()`
	# @used-by :meth:`Df.Harness.Gate.ScheduleGate.ScheduleGate.__read_transcript_rows()`
	# @used-by :meth:`Df.Harness.Gate.SingleCodecAstVisitor.SingleCodecAstVisitor.__read_target_text()`
	# @used-by :meth:`Df.Harness.Gate.StagedGates.StagedGates.__is_live_turn()`
	# @used-by :meth:`Df.Harness.Gate.StagedGates.StagedGates.__read_staged_text()`
	# @used-by :meth:`Df.Harness.Gate.StopChecksGate.StopChecksGate.__audit_prepared_ephemeral_links()`
	# @used-by :meth:`Df.Harness.Gate.StopChecksGate.StopChecksGate.__audit_prepared_heading_numbering()`
	# @used-by :meth:`Df.Harness.Gate.StopChecksGate.StopChecksGate.__audit_prepared_scatter_banner()`
	# @used-by :meth:`Df.Harness.Gate.SubagentConcurrencyPreToolGate.SubagentConcurrencyPreToolGate.__read_json_dict()`
	# @used-by :meth:`Df.Harness.Gate.SubprocessHygieneStagedGate.SubprocessHygieneStagedGate.verify()`
	# @used-by :meth:`Df.Harness.Gate.TurnBeginCommandSpecification.TurnBeginCommandSpecification.__read_target_text()`
	# @used-by :meth:`Df.Harness.Gate.WorktreeIsolationGate.WorktreeIsolationGate.__active_turn_id()`
	# @used-by :meth:`Df.Harness.Gate.XrefChecker.XrefChecker.is_governed_repo()`
	# @used-by :meth:`Df.Harness.Gate.XrefChecker.XrefChecker.is_repo_lang_synced()`
	# @used-by :meth:`Df.Harness.Gate.XrefStagedGate.XrefStagedGate.__staged_overrides()`
	# @used-by :meth:`Df.Harness.Gate.XrefWorktreeGate.XrefWorktreeGate.verify()`
	# @used-by :meth:`Df.Harness.Git.ActiveWorktreeLocator.ActiveWorktreeLocator.__read_head_branch()`
	# @used-by :meth:`Df.Harness.Git.ActiveWorktreeLocator.ActiveWorktreeLocator.__read_worktree_entry()`
	# @used-by :meth:`Df.Harness.Git.GitHubReleaseService.GitHubReleaseService.__read_origin_target()`
	# @used-by :meth:`Df.Harness.Git.GlobalIgnoreSyncer.GlobalIgnoreSyncer.__plan()`
	# @used-by :meth:`Df.Harness.Git.HookRunner.HookRunner.__run_commit_msg()`
	# @used-by :meth:`Df.Harness.Git.IssueWorkflowVerifier.IssueWorkflowVerifier.__load_json_dict()`
	# @used-by :meth:`Df.Harness.Git.LandAttemptLedger.LandAttemptLedger.__load_lines()`
	# @used-by :meth:`Df.Harness.Git.LandAttemptLedger.LandAttemptLedger.__read_json_dict()`
	# @used-by :meth:`Df.Harness.Git.LandBootstrapPolicy.LandBootstrapPolicy.is_active()`
	# @used-by :meth:`Df.Harness.Git.MagentoComposerLocator.MagentoComposerLocator.read_manifest()`
	# @used-by :meth:`Df.Harness.Git.MagentoModuleReleaseSpecification.MagentoModuleReleaseSpecification.__read_origin_config()`
	# @used-by :meth:`Df.Harness.Git.MainCheckoutMutationSpecification.MainCheckoutMutationSpecification.__linked_worktree_from_gitdir()`
	# @used-by :meth:`Df.Harness.Git.MainCheckoutMutationSpecification.MainCheckoutMutationSpecification.__load_auth()`
	# @used-by :meth:`Df.Harness.Git.Phase1VerificationCache.Phase1VerificationCache.__load_entry()`
	# @used-by :meth:`Df.Harness.Git.PolyglotTestRunner.PolyglotTestRunner.__snapshot_one()`
	# @used-by :meth:`Df.Harness.Git.PushValidator.PushValidator.__read_commit_msg()`
	# @used-by :meth:`Df.Harness.Git.RepoGate.RepoGate.main_repo()`
	# @used-by :meth:`Df.Harness.Git.VerificationSpecResolver.VerificationSpecResolver.__auto_node_spec()`
	# @used-by :meth:`Df.Harness.Git.WorktreeExcludeManager.WorktreeExcludeManager.__append_pattern()`
	# @used-by :meth:`Df.Harness.Git.WorktreeRebaseVerifier.WorktreeRebaseVerifier.__collect_node_tags()`
	# @used-by :meth:`Df.Harness.Grounding.CommandHygieneAuditSpecification.CommandHygieneAuditSpecification.__load_jsonl_incidents()`
	# @used-by :meth:`Df.Harness.Grounding.ContinuationBlockerSpecification.ContinuationBlockerSpecification.active_blocker_prose()`
	# @used-by :meth:`Df.Harness.Grounding.DeliveredIssueTracker.DeliveredIssueTracker.__extract_response_body_urls()`
	# @used-by :meth:`Df.Harness.Grounding.DeliveredIssueTracker.DeliveredIssueTracker.__scan_turn_file()`
	# @used-by :meth:`Df.Harness.Grounding.Doc5ReplayAuditor.Doc5ReplayAuditor.__audit_one_contrast()`
	# @used-by :meth:`Df.Harness.Grounding.Doc5ReplayAuditor.Doc5ReplayAuditor.__audit_one_fixture()`
	# @used-by :meth:`Df.Harness.Grounding.Doc5ReplayAuditor.Doc5ReplayAuditor.__is_problem_response()`
	# @used-by :meth:`Df.Harness.Grounding.Doc5ReplayAuditor.Doc5ReplayAuditor.__load_saved_turn_entry()`
	# @used-by :meth:`Df.Harness.Grounding.DomainFactExtractor.DomainFactExtractor.__load_text()`
	# @used-by :meth:`Df.Harness.Grounding.EvidenceBundleIngestor.EvidenceBundleIngestor.__ingest_json_file()`
	# @used-by :meth:`Df.Harness.Grounding.EvidenceBundleIngestor.EvidenceBundleIngestor.__read_json_dict()`
	# @used-by :meth:`Df.Harness.Grounding.LocalSourceAuditor.LocalSourceAuditor.__audit_linked_analyses()`
	# @used-by :meth:`Df.Harness.Grounding.MarkdownBaselineResolver.MarkdownBaselineResolver.__read_snapshot()`
	# @used-by :meth:`Df.Harness.Grounding.StatementDirValidator.StatementDirValidator.validate()`
	# @used-by :meth:`Df.Harness.Hook.TracePayloadCompactor.TracePayloadCompactor.__git_dir_from_dot()`
	# @used-by :meth:`Df.Harness.Hook.TracePayloadCompactor.TracePayloadCompactor.__resolve_objects_dir()`
	# @used-by :meth:`Df.Harness.Hook.TraceStepJournal.TraceStepJournal.__read_base_dict()`
	# @used-by :meth:`Df.Harness.Issue.AcceptanceGate.AcceptanceGate.__load_receipt()`
	# @used-by :meth:`Df.Harness.Issue.BgTaskRecorder.BgTaskRecorder.__bg_fin_outputs()`
	# @used-by :meth:`Df.Harness.Issue.CompetingTurnChecker.CompetingTurnChecker.has_competing()`
	# @used-by :meth:`Df.Harness.Issue.EvidenceWorkspace.EvidenceWorkspace.__collect_child_issue_file()`
	# @used-by :meth:`Df.Harness.Issue.EvidenceWorkspace.EvidenceWorkspace.__scan_open_turn_files()`
	# @used-by :meth:`Df.Harness.Issue.EvidenceWorkspace.EvidenceWorkspace.__update_single_turn_locked()`
	# @used-by :meth:`Df.Harness.Issue.EvidenceWorkspace.EvidenceWorkspace.evidence_issue_state()`
	# @used-by :meth:`Df.Harness.Issue.EvidenceWorkspace.EvidenceWorkspace.find_existing_issue_comments()`
	# @used-by :meth:`Df.Harness.Issue.EvidenceWorkspace.EvidenceWorkspace.load_saved_issue_container_text()`
	# @used-by :meth:`Df.Harness.Issue.EvidenceWorkspace.EvidenceWorkspace.saved_issue_parent_number()`
	# @used-by :meth:`Df.Harness.Issue.InitialScaffoldSpecification.InitialScaffoldSpecification.__head_ref_target()`
	# @used-by :meth:`Df.Harness.Issue.InitialScaffoldSpecification.InitialScaffoldSpecification.__packed_has_ref()`
	# @used-by :meth:`Df.Harness.Issue.IssueFirstBgScanner.IssueFirstBgScanner.__bg_fin_outputs()`
	# @used-by :meth:`Df.Harness.Issue.IssueFirstCheckpointStore.IssueFirstCheckpointStore.__load_raw_checkpoint()`
	# @used-by :meth:`Df.Harness.Issue.IssueFirstEvaluator.IssueFirstEvaluator.__parse_evidence_file()`
	# @used-by :meth:`Df.Harness.Issue.IssueFirstInheritor.IssueFirstInheritor.__evidence_issue_data()`
	# @used-by :meth:`Df.Harness.Issue.IssueFirstInheritor.IssueFirstInheritor.__read_transcript_rows()`
	# @used-by :meth:`Df.Harness.Issue.ParentRequirementSpecification.ParentRequirementSpecification.__find_open_turn()`
	# @used-by :meth:`Df.Harness.Issue.ParentRequirementSpecification.ParentRequirementSpecification.__load_evidence()`
	# @used-by :meth:`Df.Harness.Issue.ParityAuditor.ParityAuditor.__load_exemptions()`
	# @used-by :meth:`Df.Harness.Issue.PendingPeerFinder.PendingPeerFinder.__recorded_open_turn_repos()`
	# @used-by :meth:`Df.Harness.Issue.PendingRepoResolver.PendingRepoResolver.__has_configured_remote()`
	# @used-by :meth:`Df.Harness.Issue.ReadCache.ReadCache.__file_urls()`
	# @used-by :meth:`Df.Harness.Issue.ReadCache.ReadCache.__load_log()`
	# @used-by :meth:`Df.Harness.Issue.RepoLocator.RepoLocator.__config_may_have_origin()`
	# @used-by :meth:`Df.Harness.Issue.RepoLocator.RepoLocator.extract_config_slugs()`
	# @used-by :meth:`Df.Harness.Issue.Service.Service.__load_cached_parent_issue()`
	# @used-by :meth:`Df.Harness.Issue.TurnAuditor.TurnAuditor.__check_comments_evidence()`
	# @used-by :meth:`Df.Harness.Issue.TurnAuditor.TurnAuditor.__check_issue_file_evidence()`
	# @used-by :meth:`Df.Harness.Issue.TurnAuditor.TurnAuditor.inspect_touched_code_file()`
	# @used-by :meth:`Df.Harness.Issue.TurnAuditor.TurnAuditor.resolve_parent_number()`
	# @used-by :meth:`Df.Harness.Issue.TurnScopeResolver.TurnScopeResolver.__read_codex_parent_from_rollout()`
	# @used-by :meth:`Df.Harness.Journal.ArtifactBackfillReconciler.ArtifactBackfillReconciler.__fallback_disk_artifacts()`
	# @used-by :meth:`Df.Harness.Journal.ArtifactBackfillReconciler.ArtifactBackfillReconciler.__read_indexed_jsonl()`
	# @used-by :meth:`Df.Harness.Journal.ArtifactBackfillReconciler.ArtifactBackfillReconciler.__read_json_dict()`
	# @used-by :meth:`Df.Harness.Journal.ArtifactBackfillReconciler.ArtifactBackfillReconciler.__resolve_target_steps()`
	# @used-by :meth:`Df.Harness.Journal.ArtifactBackfillReconciler.ArtifactBackfillReconciler.__step_matches_all()`
	# @used-by :meth:`Df.Harness.Journal.Publisher.Publisher.__load_existing_group()`
	# @used-by :meth:`Df.Harness.Journal.Publisher.Publisher.__write_pending_step()`
	# @used-by :meth:`Df.Harness.Magento.DeployConfig.DeployConfig.__infer_nginx_url()`
	# @used-by :meth:`Df.Harness.Magento.DeployConfig.DeployConfig.__load_json_config()`
	# @used-by :meth:`Df.Harness.Magento.DeployGuard.DeployGuard.__read_json_dict()`
	# @used-by :meth:`Df.Harness.Magento.DeployStateStore.DeployStateStore.__read_json()`
	# @used-by :meth:`Df.Harness.Meta.Blocks.Blocks.__load_turn_clarifications()`
	# @used-by :meth:`Df.Harness.Meta.Blocks.Blocks.__load_turn_state()`
	# @used-by :meth:`Df.Harness.Meta.MetricsSummarizer.MetricsSummarizer.__append_executor_receipt()`
	# @used-by :meth:`Df.Harness.Meta.MetricsSummarizer.MetricsSummarizer.__collect_project_executors()`
	# @used-by :meth:`Df.Harness.Meta.MetricsSummarizer.MetricsSummarizer.__scan_ag_file()`
	# @used-by :meth:`Df.Harness.Meta.MetricsSummarizer.MetricsSummarizer.project_metrics()`
	# @used-by :meth:`Df.Harness.Meta.ProjectIdentity.ProjectIdentity.__read_json_dict()`
	# @used-by :meth:`Df.Harness.Meta.TranscriptReader.TranscriptReader.__iter_indexed_jsonl_dicts()`
	# @used-by :meth:`Df.Harness.Meta.TranscriptReader.TranscriptReader.__turn_state_candidate()`
	# @used-by :meth:`Df.Harness.Path.CacheStore.CacheStore.__linked_worktree_main_repo()`
	# @used-by :meth:`Df.Harness.Path.CacheStore.CacheStore.__snapshot_canonical_primary()`
	# @used-by :meth:`Df.Harness.Perf.HookTimingLogRepository.HookTimingLogRepository.__read_file()`
	# @used-by :meth:`Df.Harness.Perf.SuiteProfiler.SuiteProfiler.__run_worker()`
	# @used-by :meth:`Df.Harness.Perf.TelemetryBackfillCli.TelemetryBackfillCli.__read_lines()`
	# @used-by :meth:`Df.Harness.Perf.TelemetryBackfillCli.TelemetryBackfillCli.__read_turn_state()`
	# @used-by :meth:`Df.Harness.Perf.TelemetryDigestWriter.TelemetryDigestWriter.__read_text_lines()`
	# @used-by :meth:`Df.Harness.Perf.TimesheetCommon.TimesheetCommon.resolve_journal_step_meta()`
	# @used-by :meth:`Df.Harness.Platform.Antigravity.ProjectRegistrar.ProjectRegistrar.__find_preferred_id()`
	# @used-by :meth:`Df.Harness.Platform.Antigravity.ProjectRegistrar.ProjectRegistrar.__resolve_day()`
	# @used-by :meth:`Df.Harness.Platform.Antigravity.ProjectRegistrar.ProjectRegistrar.__upsert_project_file()`
	# @used-by :meth:`Df.Harness.Platform.Antigravity.ProjectRegistrar.ProjectRegistrar.__write_folders()`
	# @used-by :meth:`Df.Harness.Platform.Antigravity.TurnArtifactAdapter.TurnArtifactAdapter.__build_descriptor()`
	# @used-by :meth:`Df.Harness.Platform.Antigravity.TurnArtifactAdapter.TurnArtifactAdapter.__read_sidecar()`
	# @used-by :meth:`Df.Harness.Platform.OpenCode.DaemonPolicyAdapter.DaemonPolicyAdapter.__read_service_json()`
	# @used-by :meth:`Df.Harness.Platform.OpenCode.ReviewProver.ReviewProver.__read_saved_shell_out()`
	# @used-by :meth:`Df.Harness.Platform.OpenCode.TitleSyncer.TitleSyncer.__read_service_json()`
	# @used-by :meth:`Df.Harness.Policy.PolicyCompilerService.PolicyCompilerService.__read_json_dict()`
	# @used-by :meth:`Df.Harness.Policy.TurnPolicyRepository.TurnPolicyRepository.__load_state_readonly()`
	# @used-by :meth:`Df.Harness.Policy.TurnPolicyRepository.TurnPolicyRepository.__load_state_strict()`
	# @used-by :meth:`Df.Harness.Project.AttachmentKbSyncer.AttachmentKbSyncer.sync()`
	# @used-by :meth:`Df.Harness.Project.CardSyncAuditor.CardSyncAuditor.__identity_mismatches()`
	# @used-by :meth:`Df.Harness.Project.CardSyncer.CardSyncer.__read_state()`
	# @used-by :meth:`Df.Harness.Project.Context.ContextAssembler.ContextAssembler.__collect_journal_steps()`
	# @used-by :meth:`Df.Harness.Project.Context.ContextGenerator.ContextGenerator.__load_manifest()`
	# @used-by :meth:`Df.Harness.Project.Context.LetterDiscoverer.LetterDiscoverer.resolve_letter_file()`
	# @used-by :meth:`Df.Harness.Project.ExtraSourceBuilder.ExtraSourceBuilder.__resolve_loom_body()`
	# @used-by :meth:`Df.Harness.Project.ExtraSourceBuilder.ExtraSourceBuilder.load_media_descriptions()`
	# @used-by :meth:`Df.Harness.Project.LinkAudit.LinkAudit.audit()`
	# @used-by :meth:`Df.Harness.Project.RegistrationAttemptStarter.RegistrationAttemptStarter.begin()`
	# @used-by :meth:`Df.Harness.Project.RegistrationExpectation.RegistrationExpectation.build()`
	# @used-by :meth:`Df.Harness.Project.RegistrationStore.RegistrationStore.save()`
	# @used-by :meth:`Df.Harness.Project.Rename.PostRenameVerifier.PostRenameVerifier.__launcher_stale_files()`
	# @used-by :meth:`Df.Harness.Project.Rename.ProjectRenamer.ProjectRenamer.__extract_prior_ag_id()`
	# @used-by :meth:`Df.Harness.Project.Rename.ProjectRenamer.ProjectRenamer.__scan_ag_dirs_for_uri()`
	# @used-by :meth:`Df.Harness.Project.Rename.ProjectRenamer.ProjectRenamer.__validate_inputs()`
	# @used-by :meth:`Df.Harness.Project.Rename.ProjectRenamer.ProjectRenamer.maybe_promote_domain()`
	# @used-by :meth:`Df.Harness.Project.Rename.RenameLineage.RenameLineage.__rename_lineage_roots()`
	# @used-by :meth:`Df.Harness.Project.Rename.StateRewriter.StateRewriter.__rewrite_json_file()`
	# @used-by :meth:`Df.Harness.Project.Rename.StateRewriter.StateRewriter.__update_folder_rule()`
	# @used-by :meth:`Df.Harness.Project.Rename.StateRewriter.StateRewriter.rewrite()`
	# @used-by :meth:`Df.Harness.Project.Rename.StateRewriter.StateRewriter.rewrite_launcher_handoffs()`
	# @used-by :meth:`Df.Harness.Project.WebsiteCardSyncer.WebsiteCardSyncer.__read_render_state()`
	# @used-by :meth:`Df.Harness.Receipt.AtomicJsonlAppender.AtomicJsonlAppender.__read_single()`
	# @used-by :meth:`Df.Harness.Receipt.ExecutionReceiptRepository.ExecutionReceiptRepository.__find_open_turn_key()`
	# @used-by :meth:`Df.Harness.Research.Collector.Collector.__persist_fresh()`
	# @used-by :meth:`Df.Harness.Research.Collector.Collector.collect()`
	# @used-by :meth:`Df.Harness.Research.Collector.Collector.load_observation()`
	# @used-by :meth:`Df.Harness.Research.EvidenceQuerier.EvidenceQuerier.__summarize_bundle()`
	# @used-by :meth:`Df.Harness.Research.Extractor.Extractor.__read_cached()`
	# @used-by :meth:`Df.Harness.Research.LinkAuditor.LinkAuditor.__validate_target_fragment()`
	# @used-by :meth:`Df.Harness.Research.LinkAuditor.LinkAuditor.validate_file()`
	# @used-by :meth:`Df.Harness.Research.ObservationBundleScanner.ObservationBundleScanner.__scan_ext_files()`
	# @used-by :meth:`Df.Harness.Research.SiteSummarizer.SiteSummarizer.__load_html_ext()`
	# @used-by :meth:`Df.Harness.Research.UserUrlPolicy.UserUrlPolicy.__read_json_dict()`
	# @used-by :meth:`Df.Harness.Research.UserUrlPolicy.UserUrlPolicy.from_evidence_dir()`
	# @used-by :meth:`Df.Harness.Review.FalsifierValidator.FalsifierValidator.__check_tier0_source()`
	# @used-by :meth:`Df.Harness.Review.MerkleCacheUpdater.MerkleCacheUpdater.__default_analysis()`
	# @used-by :meth:`Df.Harness.Review.MerkleDeltaCalculator.MerkleDeltaCalculator.load_cache()`
	# @used-by :meth:`Df.Harness.Review.PackageEnvelopeReader.PackageEnvelopeReader.load_analysis()`
	# @used-by :meth:`Df.Harness.Runtime.AddonsProfileAdapter.AddonsProfileAdapter.__read_profiles_file()`
	# @used-by :meth:`Df.Harness.Tdd.AstDiffImpactSelector.AstDiffImpactSelector.__eval_script_py()`
	# @used-by :meth:`Df.Harness.Tdd.AstSymbolHasher.AstSymbolHasher.hash_file()`
	# @used-by :meth:`Df.Harness.Tdd.DiffContract.DiffContract.check_staged_mixed_commit_warning()`
	# @used-by :meth:`Df.Harness.Tdd.DiffContract.DiffContract.check_touched_mixed_commit_warning()`
	# @used-by :meth:`Df.Harness.Tdd.DiffCoverage.DiffCoverage.__collect_hit_lines()`
	# @used-by :meth:`Df.Harness.Tdd.DiffCoverage.DiffCoverage.__filter_tests_by_tokens()`
	# @used-by :meth:`Df.Harness.Tdd.DiffCoverage.DiffCoverage.find_added_production_functions()`
	# @used-by :meth:`Df.Harness.Tdd.DiffExecutability.DiffExecutability.__read_current_git_text()`
	# @used-by :meth:`Df.Harness.Tdd.Enforcement.Enforcement.__git_head_sha()`
	# @used-by :meth:`Df.Harness.Tdd.Enforcement.Enforcement.__resolve_worktree_git_dirs()`
	# @used-by :meth:`Df.Harness.Tdd.Enforcement.Enforcement.__staged_entry_texts()`
	# @used-by :meth:`Df.Harness.Tdd.Enforcement.Enforcement.compute_edited_content()`
	# @used-by :meth:`Df.Harness.Tdd.Evaluator.Evaluator.git_main_repo_root()`
	# @used-by :meth:`Df.Harness.Tdd.Exemption.Exemption.verify_staged_issue_urls()`
	# @used-by :meth:`Df.Harness.Tdd.MechanicalExemption.MechanicalExemption.__load_recipe_entries()`
	# @used-by :meth:`Df.Harness.Tdd.MechanicalExemption.MechanicalExemption.__read_disk_text()`
	# @used-by :meth:`Df.Harness.Tdd.ModuleSubgraphCache.ModuleSubgraphCache.__read_json_dict()`
	# @used-by :meth:`Df.Harness.Tdd.OutcomeParser.OutcomeParser.__infer_from_log_files()`
	# @used-by :meth:`Df.Harness.Tdd.OutcomeParser.OutcomeParser.__read_worktree_land_logs()`
	# @used-by :meth:`Df.Harness.Tdd.RatchetGuard.RatchetGuard.__match_issue_evidence_file()`
	# @used-by :meth:`Df.Harness.Tdd.RatchetTurnScope.RatchetTurnScope.__is_active_turn_state()`
	# @used-by :meth:`Df.Harness.Tdd.RatchetTurnScope.RatchetTurnScope.__read_receipt_payload()`
	# @used-by :meth:`Df.Harness.Tdd.TddCheckpointProjection.TddCheckpointProjection.__load_raw_checkpoint()`
	# @used-by :meth:`Df.Harness.Tdd.TestImpactIndex.TestImpactIndex.__parse_file()`
	# @used-by :meth:`Df.Harness.Tdd.TestImpactIndex.TestImpactIndex.__read_shard_sets()`
	# @used-by :meth:`Df.Harness.Tdd.WorktreeLandParityChecker.WorktreeLandParityChecker.__scan_open_turn()`
	# @used-by :meth:`Df.Harness.Tdd.WriteClassificationReceipt.WriteClassificationReceipt.resolve_write_texts()`
	# @used-by :meth:`Df.Harness.TestRunner.ParallelRunner.ParallelRunner.load_timings()`
	# @used-by :meth:`Df.Harness.TestRunner.PytestWorkstealRunner.PytestWorkstealRunner.__execute_pytest()`
	# @used-by :meth:`Df.Harness.TestRunner.WorkerSemaphore.WorkerSemaphore.__browser_lease_alive()`
	# @used-by :meth:`Df.Harness.TestRunner.WorkerSemaphore.WorkerSemaphore.__read_live_slots()`
	# @used-by :meth:`Df.Harness.TestRunner.WorkerSemaphore.WorkerSemaphore.__release_browser_lease()`
	# @used-by :meth:`Df.Harness.TestRunner.WorkerSemaphore.WorkerSemaphore.__renew_browser_lease()`
	# @used-by :meth:`Df.Harness.TestRunner.WorkerSemaphore.WorkerSemaphore.renew()`
	# @used-by :meth:`Df.Harness.Text.ApprovalIntegrityChecker.ApprovalIntegrityChecker.__check_native_proof()`
	# @used-by :meth:`Df.Harness.Text.Browser.ChromeExtensionInstaller.ChromeExtensionInstaller.__devtools_port_reachable()`
	# @used-by :meth:`Df.Harness.Text.Browser.ChromeWindowSnapshot.ChromeWindowSnapshot.__cdp_endpoint()`
	# @used-by :meth:`Df.Harness.Text.Browser.ChromeWindowSnapshot.ChromeWindowSnapshot.__read_active_profiles()`
	# @used-by :meth:`Df.Harness.Text.ClaimMapValidator.ClaimMapValidator.__load_registry()`
	# @used-by :meth:`Df.Harness.Text.DiagnosticsScanner.DiagnosticsScanner.__discover_references()`
	# @used-by :meth:`Df.Harness.Text.DiagnosticsScanner.DiagnosticsScanner.__inspect_native_toml()`
	# @used-by :meth:`Df.Harness.Text.DraftSnapshotter.DraftSnapshotter.__verify_existing()`
	# @used-by :meth:`Df.Harness.Text.IntakeSourceEvaluator.IntakeSourceEvaluator.__load_verified_project_state()`
	# @used-by :meth:`Df.Harness.Text.IntakeSourceEvaluator.IntakeSourceEvaluator.evaluate()`
	# @used-by :meth:`Df.Harness.Upwork.DoctorAuditor.DoctorAuditor.__check_ag_arch_auditor()`
	# @used-by :meth:`Df.Harness.Upwork.DoctorAuditor.DoctorAuditor.__check_opencode_arch_auditor()`
	# @used-by :meth:`Df.Harness.Upwork.ProjectConfigurator.ProjectConfigurator.__sync_context_config()`
	# @used-by :meth:`Df.Harness.Upwork.ProjectDirResolver.ProjectDirResolver.__matches_job()`
	# @used-by :meth:`Df.Harness.Upwork.ProjectDirResolver.ProjectDirResolver.resolve_or_create()`
	# @used-by :meth:`Df.Harness.Upwork.ProjectInitializer.ProjectInitializer.__load_and_prepare_fs()`
	# @used-by :meth:`Df.Harness.Workflow.AnswerRecorder.AnswerRecorder.__check_red_flags()`
	# @used-by :meth:`Df.Harness.Workflow.AttachmentAuditor.AttachmentAuditor.__kb_targets()`
	# @used-by :meth:`Df.Harness.Workflow.AttachmentAuditor.AttachmentAuditor.__load_snapshot()`
	# @used-by :meth:`Df.Harness.Workflow.HealthAuditor.HealthAuditor.__check_deliverable_links()`
	# @used-by :meth:`Df.Harness.Workflow.KbAuditor.KbAuditor.issues()`
	# @used-by :meth:`Df.Harness.Workflow.QuestionRefresher.QuestionRefresher.__is_formatting_only_history()`
	# @used-by :meth:`Df.Harness.Workflow.RegistrationStatusChecker.RegistrationStatusChecker.status()`
	# @used-by :meth:`Df.Harness.Workflow.StageCompleter.StageCompleter.__check_prereqs()`
	# @used-by :meth:`Df.Harness.Workflow.StateLoader.StateLoader.load()`
	# @used-by :meth:`Df.Harness.Workflow.WorkflowResumer.WorkflowResumer.__apply()`
	# @used-by :meth:`Df.Harness.Xref.Java.Graph.Graph.__add_external_entry_edges()`
	# @used-by :meth:`Df.Harness.Xref.Java.Graph.Graph.__scan_plugin_xml_classes()`
	# @used-by :meth:`Df.Harness.Xref.Java.Model.Model.discover_files()`
	# @used-by :meth:`Df.Harness.Xref.Js.Model.Model.discover_files()`
	# @used-by :meth:`Df.Harness.Xref.Python.Model.Model.discover_files()`
	# @used-by :meth:`ImmutableGitReadCache.__has_history_overrides()`
	# @used-by :meth:`ImmutableGitReadCache.__shallow_signature()`
	# @used-by :meth:`ImmutableGitReadCache.read_head_oid()`
	# @used-by :meth:`ImmutableGitReadCache.read_packed_ref()`
	# @used-by :meth:`ImmutableGitReadCache.read_ref_oid()`
	# @used-by :meth:`ImmutableGitReadCache.resolve_common_dir()`
	# @used-by :meth:`ImmutableGitReadCache.resolve_git_dir()`
	# @used-by :meth:`helpers.ShimSubprocessHarness.ShimSubprocessHarness.__init_fresh_repo()`
	# @used-by :meth:`helpers.ShimSubprocessHarness.ShimSubprocessHarness.__init_seeded_repo()`
	# @used-by :meth:`historical_admission_base.HistoricalAdmissionBase.check_and_review()`
	# @used-by :meth:`historical_admission_base.HistoricalAdmissionBase.reconcile_manual_baseline()`
	# @used-by :meth:`historical_admission_base.HistoricalAdmissionBase.state()`
	# @used-by :meth:`live.test_live_chrome_extension_installer.LiveChromeExtensionInstallerTests._assert_persisted()`
	# @used-by :meth:`live.test_live_headless_shell.LiveHeadlessShellTests.test_01_live_headless_shell_emits_modern_ua_sec_ch_ua_and_js_identity()`
	# @used-by :meth:`live.test_live_headless_shell.LiveHeadlessShellTests.test_02_live_headless_shell_public_spa_dom_capture()`
	# @used-by :meth:`test_abandoned_active_turn_pointer_cleanup.AbandonedActiveTurnPointerCleanupTests.test_01_prune_abandoned_clears_matching_pointers_and_preserves_newer_turn()`
	# @used-by :meth:`test_active_turn_pointer.ActiveTurnPointerTests.test_05_stale_step_cache_miss_and_overlay_fail_closed_to_lazy_fallback()`
	# @used-by :meth:`test_active_turn_pointer.ActiveTurnPointerTests.test_07_handoff_fast_exit_and_replay_pipeline_zero_launcher_orphans()`
	# @used-by :meth:`test_active_turn_pointer.ActiveTurnPointerTests.test_10_r2_fail_closed_backend_missing_step_and_delivered_fast_exit_no_resurrect()`
	# @used-by :meth:`test_active_turn_pointer.ActiveTurnPointerTests.test_11_r2_same_step_handoff_invalidates_stale_launcher_pointer_and_cleans_on_delivery()`
	# @used-by :meth:`test_active_turn_pointer.ActiveTurnPointerTests.test_12_r3_handed_off_delivered_no_resurrect_and_missing_target_pointer_backfill()`
	# @used-by :meth:`test_active_worktrees_diagnostics.ActiveWorktreesDiagnosticsTests.test_02_active_worktrees_included_in_recover_checkpoint_dry_run_live_and_compaction_index()`
	# @used-by :meth:`test_addon_observability.AddonObservabilityTests.test_conflict_recording_and_reconciliation_prune_terminal_reservations()`
	# @used-by :meth:`test_addons_profile_adapter.AddonsProfileAdapterTests.test_cache_invalidates_for_profiles_and_paths_registry_coherently()`
	# @used-by :meth:`test_addons_profile_adapter.AddonsProfileAdapterTests.test_live_runtime_uses_addons_profiles_json_source_and_paths_registers_profile_manager_tests()`
	# @used-by :meth:`test_agent_tools.ContextTests.test_generate_context_cli_supports_positional_root_and_default_config()`
	# @used-by :meth:`test_agent_tools.ContextTests.test_output_cannot_overwrite_input_or_escape_root()`
	# @used-by :meth:`test_agent_tools.JournalTests.test_concurrent_real_processes_same_request_get_distinct_pairs()`
	# @used-by :meth:`test_agent_tools.JournalTests.test_explicit_occupied_slot_and_overwrite_rejected()`
	# @used-by :meth:`test_agent_tools.JournalTests.test_failed_second_write_recovers_with_token()`
	# @used-by :meth:`test_agent_tools.JournalTests.test_process_crash_releases_lock_and_reservation_is_recoverable()`
	# @used-by :meth:`test_agent_tools.JournalTests.test_recovery_does_not_overwrite_conflict()`
	# @used-by :meth:`test_agents_loader.AgentsLoaderTests.test_guidance_uses_current_canonical_loader_without_copying_rule_bodies()`
	# @used-by :meth:`test_agents_loader.AgentsLoaderTests.test_new_source_path_updates_guidance_and_existing_toml_together()`
	# @used-by :meth:`test_analysis_workflow.ContinuationTests.test_resume_uses_existing_capture_and_agent_kb_without_reading_context()`
	# @used-by :meth:`test_analysis_workflow.NativeReviewTests.test_full_workflow_requires_native_review_and_current_kb_then_exports_complete_context()`
	# @used-by :meth:`test_analysis_workflow.NativeReviewTests.test_native_review_rejects_prompt_bias_and_reviewer_isolation_violations()`
	# @used-by :meth:`test_analysis_workflow.NativeReviewTests.test_parent_model_selection_allowed_and_observed_mismatch_rejected()`
	# @used-by :meth:`test_analysis_workflow.NativeReviewTests.test_void_elements_compact_extracted_disk_json_and_max_bytes_guard()`
	# @used-by :meth:`test_analysis_workflow.ProjectCase.review_package()`
	# @used-by :meth:`test_analysis_workflow.ProjectCase.valid_review_analysis()`
	# @used-by :meth:`test_analysis_workflow.PublicationTests.test_interrupted_state_write_preserves_published_output_for_recovery()`
	# @used-by :meth:`test_analysis_workflow.PublicationTests.test_repeat_render_updates_owned_file_and_archives_previous_bytes()`
	# @used-by :meth:`test_analysis_workflow.PublicationTests.test_untracked_or_manually_edited_file_is_preserved_with_candidate()`
	# @used-by :meth:`test_analysis_workflow.ResearchTests.test_concurrent_and_repeated_fetches_reuse_one_saved_response()`
	# @used-by :meth:`test_anchor_extension_junction.AnchorExtensionJunctionTests.test_01_missing_stable_path_becomes_a_junction_to_the_current_extension_folder()`
	# @used-by :meth:`test_anchor_extension_junction.AnchorExtensionJunctionTests.test_02_stale_junction_is_repointed_without_touching_the_old_target()`
	# @used-by :meth:`test_anchor_extension_junction.AnchorExtensionJunctionTests.test_03_real_directory_and_missing_target_are_reported_without_changes()`
	# @used-by :meth:`test_anchor_junction_diagnostics.AnchorJunctionDiagnosticsTests.test_03_a_real_directory_is_reported_blocked_and_left_alone()`
	# @used-by :meth:`test_app_registry_and_boundaries.AppRegistryAndBoundariesTests.test_04_codex_rule_projection_includes_app_rules_only_when_opted_in()`
	# @used-by :meth:`test_app_registry_and_boundaries.AppRegistryAndBoundariesTests.test_06_round1_registry_roundtrip_and_confinement()`
	# @used-by :meth:`test_app_registry_and_boundaries.AppRegistryAndBoundariesTests.test_07_round1_codex_publish_and_latency_budget()`
	# @used-by :meth:`test_app_registry_and_boundaries.AppRegistryAndBoundariesTests.test_10_policy_compiler_and_project_configurator()`
	# @used-by :meth:`test_app_registry_and_boundaries.AppRegistryAndBoundariesTests.test_11_payload_uri_args_cmd_turn_fallback_temp_bound_and_owned_owners()`
	# @used-by :meth:`test_arch_audit_gates.ArchAuditGatesTests.test_stage4_docs_document_arch_audit_gate_and_lint_cleanly()`
	# @used-by :meth:`test_arch_auditor_tools.ArchAuditorToolsTests.test_native_role_and_canonical_arch_auditor_declare_shell_tools_and_bare_json()`
	# @used-by :meth:`test_arch_bounded_delta_convergence.ArchBoundedDeltaConvergenceTests.test_03_target_neighbors_delta_verify_and_round2_advisory_promotion()`
	# @used-by :meth:`test_arch_bounded_delta_convergence.ArchBoundedDeltaConvergenceTests.test_05_cli_remediation_flags_parser_and_protocol()`
	# @used-by :meth:`test_arch_clean_slate_cegar_pivot.ArchCleanSlateCegarPivotReplayTests.test_06_controlled_pivot_escalation_policy_and_sibling_closure_integration()`
	# @used-by :meth:`test_arch_delta_pinned_audit.DeltaPinnedAuditTests.test_02_partition_clusters_filters_non_paths_and_balances_boundaries()`
	# @used-by :meth:`test_arch_design_proxy.ArchDesignProxyTests.test_05_legacy_package_fallback_avoids_full_repo_manifest_build()`
	# @used-by :meth:`test_arch_epistemic_convergence.EpistemicConvergenceTests.test_01_replay_a388_556_converges_and_routes_r3_to_delta_verify()`
	# @used-by :meth:`test_arch_m92_wt1_projector_and_blobs.ArchM92Wt1ProjectorAndBlobsTests.test_02_review_input_projector_r1_compaction_and_r2_code_diff()`
	# @used-by :meth:`test_arch_m92_wt2_isolation_gate.ArchM92Wt2IsolationGateTests.test_03_paradigm_matrix_tier0_strawman_rejection_and_remediation_stagnation()`
	# @used-by :meth:`test_arch_m92_wt3a_platform_round_slice.ArchM92Wt3aPlatformRoundSliceTests._seed_package()`
	# @used-by :meth:`test_arch_m92_wt3a_platform_round_slice.ArchM92Wt3aPlatformRoundSliceTests.test_01_antigravity_nested_json_truncated_receipt_and_model_ids_slice()`
	# @used-by :meth:`test_arch_m92_wt3a_platform_round_slice.ArchM92Wt3aPlatformRoundSliceTests.test_02_codex_round_slice_and_executor_verification_recomputation()`
	# @used-by :meth:`test_arch_m92_wt3a_platform_round_slice.ArchM92Wt3aPlatformRoundSliceTests.test_04_r2_fixes_parent_prompt_bounding_empty_slice_legacy_codex_and_ag_exit0()`
	# @used-by :meth:`test_arch_m92_wt3a_platform_round_slice.ArchM92Wt3aPlatformRoundSliceTests.test_05_r3_fixes_codex_trailing_token_count_r1_survival_and_prompt_bounds()`
	# @used-by :meth:`test_arch_m92_wt4_warm_continuation.ArchM92Wt4WarmContinuationTests.test_04_arch_dispatch_cli_registration_and_docs_parity()`
	# @used-by :meth:`test_arch_m92_wt5_code_worker_role.ArchM92Wt5CodeWorkerRoleTests.test_01_native_role_generates_opencode_codex_code_worker_and_ag_exclude_default_components()`
	# @used-by :meth:`test_arch_m92_wt5_code_worker_role.ArchM92Wt5CodeWorkerRoleTests.test_04_docs_preserve_810_quota_guards_and_document_quota_gated_flat_orchestration()`
	# @used-by :meth:`test_arch_pre_prepare_static_gate.PrePrepareStaticGateTests.test_04_transitive_consumers_used_by_and_cycles_in_impact_manifest()`
	# @used-by :meth:`test_arch_readonly_and_design_draft.ArchReadOnlyAndDesignDraftTests.test_03_turn_budget_counter_atomic_sidecar_preserves_telemetry()`
	# @used-by :meth:`test_arch_review_cli.ArchReviewCliTests.test_native_profiles_generates_arch_auditor_for_antigravity_and_codex()`
	# @used-by :meth:`test_arch_rules_contract.ArchRulesContractTests.test_architecture_rule_is_compact_always_on_and_passes_doctor_and_rules_audit()`
	# @used-by :meth:`test_arch_rules_contract.ArchRulesContractTests.test_df_architecture_skill_discovered_and_lints_cleanly()`
	# @used-by :meth:`test_arch_rules_contract.ArchRulesContractTests.test_patterns_catalog_covers_wikipedia_taxonomy_and_required_fields()`
	# @used-by :meth:`test_arch_storage_owner_routing.ArchStorageOwnerRoutingTests.test_06_symlink_refusal_and_locate_package_root_with_local_client_index()`
	# @used-by :meth:`test_arch_storage_owner_routing.ArchStorageOwnerRoutingTests.test_07_real_registry_overlay_discovery_roots_and_no_issue_artifact_key()`
	# @used-by :meth:`test_arch_strategist_role_and_envelope.ArchStrategistRoleAndEnvelopeTests.test_01_native_role_and_codex_generate_read_only_arch_strategist_across_three_platforms()`
	# @used-by :meth:`test_arch_unified_supersession_and_delta_checklist.ArchUnifiedSupersessionAndDeltaChecklistTests.test_01_unified_design_code_diff_supersedes_same_and_parent_design_findings_only_on_covered_modules()`
	# @used-by :meth:`test_arch_unified_supersession_and_delta_checklist.ArchUnifiedSupersessionAndDeltaChecklistTests.test_02a_round2_delta_checklist_promotes_clean_unrelated_pattern_finding()`
	# @used-by :meth:`test_arch_verdict_and_abort.ArchVerdictAndAbortTests.test_abort_dispatch_crashed_antigravity_and_codex_fallback_guards()`
	# @used-by :meth:`test_arch_worktree_claims_and_adr_precedents.ArchWorktreeClaimsAndAdrPrecedentsTests.test_03_unified_worktree_code_diff_with_spec_runs_full_design_invariants_and_satisfies_proxy()`
	# @used-by :meth:`test_arch_worktree_claims_and_adr_precedents.ArchWorktreeClaimsAndAdrPrecedentsTests.test_04b_post_round2_normative_escalation_and_adr_unblock_lifecycle()`
	# @used-by :meth:`test_arch_worktree_claims_and_adr_precedents.ArchWorktreeClaimsAndAdrPrecedentsTests.test_05_cli_commands_registration_and_protocol_parity()`
	# @used-by :meth:`test_artifact_backfill_reconciler.ArtifactBackfillReconcilerTests.test_01_dry_run_and_live_backfill_prepared_turn_then_journal_sync_delivers()`
	# @used-by :meth:`test_artifact_backfill_reconciler.ArtifactBackfillReconcilerTests.test_02_backfill_delivered_turn_and_unrecoverable_legacy_step()`
	# @used-by :meth:`test_artifact_backfill_reconciler.ArtifactBackfillReconcilerTests.test_03_unprepared_journal_reconciler_packages_turn_artifacts_policy_and_cli_registry()`
	# @used-by :meth:`test_artifact_backfill_reconciler.ArtifactBackfillReconcilerTests.test_06_multistep_backfill_preserves_canonical_first_step_response_file()`
	# @used-by :meth:`test_artifact_backfill_reconciler.ArtifactBackfillReconcilerTests.test_09_codex_task_started_positive_recovery_with_blank_line_and_backend_precedence()`
	# @used-by :meth:`test_ask_question_clarifications_m8.AskQuestionClarificationsM8Tests.test_antigravity_scanner_and_turn_state_preserve_clarifications_without_breaking_user_turns()`
	# @used-by :meth:`test_ask_question_clarifications_m8.AskQuestionClarificationsM8Tests.test_skill_and_turn_completion_docs_prohibit_ask_question_stop_gate_bypass()`
	# @used-by :meth:`test_ask_question_pre_tool_gate.AskQuestionPreToolGateTests.test_hooks_manifest_and_canonical_hooks_include_ask_question()`
	# @used-by :meth:`test_ask_question_pre_tool_gate.AskQuestionPreToolGateTests.test_pre_tool_gate_blocks_stop_gate_bypass_and_docs_codify_rule()`
	# @used-by :meth:`test_aspect_core_registry.AspectCoreRegistryTests.test_05_aspect_core_is_stdlib_only_and_preserves_hook_startup_budgets()`
	# @used-by :meth:`test_aspect_gate_engine.AspectGateEngineTests.test_05_stage_context_and_providers_preserve_hook_startup_budgets()`
	# @used-by :meth:`test_aspect_observers_and_mutators.AspectObserversAndMutatorsTests.test_04_observers_and_adapters_preserve_hook_startup_budgets()`
	# @used-by :meth:`test_aspect_policy_end_to_end.AspectPolicyEndToEndTests.test_01_policy_verifier_manifests_role_and_pretool_filters_are_retired()`
	# @used-by :meth:`test_authenticated_batch_capture.AuthenticatedBatchCaptureTests.test_01_three_urls_share_one_tab_and_one_close()`
	# @used-by :meth:`test_batch_worktree_lander.BatchWorktreeLanderTests.test_01_batch_land_resolves_shared_xref_overlap_runs_single_suite_tags_both_tips_and_passes_close_verifier()`
	# @used-by :meth:`test_batch_worktree_lander_conflicts.BatchWorktreeLanderConflictsTests.test_04_three_way_replay_preserves_concurrent_main_edits_manual_uses_and_blocks_empty_issue_drop()`
	# @used-by :meth:`test_blocked_report_code_workspace.BlockedReportCodeWorkspaceTests.test_blocked_report_prepared_turn_allows_stop_checks_and_stop_gate_e2e()`
	# @used-by :meth:`test_blocked_report_code_workspace.BlockedReportCodeWorkspaceTests.test_tracked_code_workspace_allows_4track_doc5_with_local_open_parent_issue_and_e2e_prepare()`
	# @used-by :meth:`test_blocked_report_code_workspace.BlockedReportCodeWorkspaceTests.test_tracked_code_workspace_rejects_finalized_untracked_missing_cont_and_bad_issues()`
	# @used-by :meth:`test_blocked_report_hygiene_and_doc5_m2.BlockedReportHygieneAndDoc5M2Tests.test_blocked_report_records_journal_despite_hygiene_failures_and_allows_doc5()`
	# @used-by :meth:`test_blocked_report_local_defect.BlockedReportLocalDefectTests.test_05_exec_1_rule_states_the_invariant()`
	# @used-by :meth:`test_blocked_report_policy_and_review3_guard.BlockedReportPolicyAndReview3GuardTests.test_04_blocked_report_emits_workflow_adoption_diagnostics_for_orphaned_and_unadopted_requests()`
	# @used-by :meth:`test_bounded_foreign_sync.BoundedForeignSyncTests.test_reconcile_foreign_does_not_create_index_when_only_own_turn_prepared()`
	# @used-by :meth:`test_bounded_foreign_sync.BoundedForeignSyncTests.test_reconcile_foreign_enforces_batch_cap_recency_order_and_index()`
	# @used-by :meth:`test_bounded_foreign_sync.BoundedForeignSyncTests.test_reconcile_foreign_stops_on_time_budget_while_all_open_sweeps_all()`
	# @used-by :meth:`test_budget_status_scoping.BudgetStatusScopingTests.test_turn_completion_doc_describes_client_artifact_budget_scoping()`
	# @used-by :meth:`test_canary_structural_budget.CanaryStructuralBudgetTests.test_02_os_scheduler_sleep_without_io_regression_passes_promote_runtime_snapshot()`
	# @used-by :meth:`test_canary_structural_budget.CanaryStructuralBudgetTests.test_03_pure_python_reopen_regression_fails_promotion()`
	# @used-by :meth:`test_canary_structural_budget_live.CanaryStructuralBudgetLiveTests.test_07_large_canary_blocks_tabled_md_transcript_reopen_regression()`
	# @used-by :meth:`test_canary_structural_budget_regressions.CanaryStructuralBudgetRegressionsTests.test_04_monolithic_index_rewrite_fails_promotion()`
	# @used-by :meth:`test_canary_structural_budget_regressions.CanaryStructuralBudgetRegressionsTests.test_05_in_probe_hang_watchdog_aborts_literal_hang_and_rejects_promotion()`
	# @used-by :meth:`test_chrome_extension_installer.ChromeExtensionInstallerTests.test_01_paths_declares_chrome_exe_and_cli_registers_chrome_install_ext()`
	# @used-by :meth:`test_chrome_ua_extension.ChromeUaExtensionTests.test_01_paths_and_runtime_point_to_chrome_extensions_repo_without_harness_code_junctions()`
	# @used-by :meth:`test_chrome_ua_extension.ChromeUaExtensionTests.test_02_manifest_and_static_rules_define_mv3_modify_headers_with_owner_suffix()`
	# @used-by :meth:`test_chrome_ua_extension.ChromeUaExtensionTests.test_05_standalone_manifest_key_and_http_matches()`
	# @used-by :meth:`test_claim_graph_rehash_derived.ClaimGraphRehashDerivedTests.test_04_save_merged_analysis_rehash_derived_partial_and_full_commit()`
	# @used-by :meth:`test_cleanup.CleanupReportTests.test_exact_answer_and_filename_use_the_same_istanbul_time_across_utc_midnight()`
	# @used-by :meth:`test_cleanup.CleanupTests.make_legacy()`
	# @used-by :meth:`test_cleanup.CleanupTests.test_changed_native_payload_during_final_check_is_never_unlinked()`
	# @used-by :meth:`test_cleanup.CleanupTests.test_init_persists_creation_time_and_repeat_never_resets_it()`
	# @used-by :meth:`test_cleanup.CleanupTests.test_multi_root_projects_and_non_init_projects_are_preserved()`
	# @used-by :meth:`test_cleanup_audit.CleanupAuditTests.test_apply_persists_sidecar_manifest_with_rollback_snapshots_while_dry_run_stays_readonly()`
	# @used-by :meth:`test_cleanup_audit.CleanupAuditTests.test_cleanup_report_writes_metadata_header_links_manifest_and_consumes_scratch_file()`
	# @used-by :meth:`test_cleanup_integration.CleanupIntegrationTests._init_and_register()`
	# @used-by :meth:`test_cleanup_integration.CleanupIntegrationTests.test_apply_and_cleanup_report_manifest_and_metadata_roundtrip()`
	# @used-by :meth:`test_cleanup_integration.CleanupIntegrationTests.test_init_handoff_delayed_finalize_preserved_as_recent()`
	# @used-by :meth:`test_cleanup_integration.CleanupIntegrationTests.test_rename_project_cleanup_recent_and_old_path_history()`
	# @used-by :meth:`test_cli_command_grounding.CliCommandGroundingTests.test_exec2_rule_contains_shadow_replay_requirement_and_passes_rules_audit()`
	# @used-by :meth:`test_cli_registry.CliRegistryTests.test_modular_docs_and_per_feature_test_rule_valid()`
	# @used-by :meth:`test_code_formatting_rules.CodeFormattingRulesContractTests._assert_clean_doc()`
	# @used-by :meth:`test_code_formatting_rules.CodeFormattingRulesContractTests.test_general_rule_passes_doctor_native_bootstrap_and_lint()`
	# @used-by :meth:`test_code_size_gate.CodeSizeGateTests.test_rules_doc_codifies_code4_size_ratchet()`
	# @used-by :meth:`test_comment_exemption_and_denied_writes.CommentExemptionAndDeniedWritesTests.test_issue_comment_gate_skips_body_misalignment_on_comment_only_diff()`
	# @used-by :meth:`test_compaction_sha256_recovery.CompactionSha256RecoveryTests.test_01_unchanged_pre_checkpoint_file_auto_verified_after_recover_checkpoint()`
	# @used-by :meth:`test_compaction_sha256_recovery.CompactionSha256RecoveryTests.test_02_modified_or_deleted_file_after_checkpoint_still_blocks_evicted_citations()`
	# @used-by :meth:`test_compaction_sha256_recovery.CompactionSha256RecoveryTests.test_04_r1_no_circular_self_hash_multi_checkpoint_baseline_unreread_analysis_and_file_uri_decoding()`
	# @used-by :meth:`test_compaction_sha256_recovery.CompactionSha256RecoveryTests.test_04b_r1_file_uri_decoding_and_v1_active_worktrees()`
	# @used-by :meth:`test_compaction_sha256_recovery.CompactionSha256RecoveryTests.test_05b_r2_legacy_v1_relative_digest_root_resolution()`
	# @used-by :meth:`test_conflict_reservation_adopt.ConflictReservationAdoptTests.test_all_open_prune_then_all_open_adopt_conflict_reuses_reserved_steps()`
	# @used-by :meth:`test_conflict_reservation_adopt.ConflictReservationAdoptTests.test_conflict_sync_prune_and_adopt_conflict_preserves_multi_step_reservation()`
	# @used-by :meth:`test_conflict_reservation_adopt.ConflictReservationAdoptTests.test_stale_released_conflict_pruning_and_acknowledged_gap_rejection()`
	# @used-by :meth:`test_continuation_binding.AntigravityContinuationTests.test_historical_explicit_project_root_receipt_reconciles_without_rewriting_saved_state()`
	# @used-by :meth:`test_convergence_sibling_supersession_and_not_planned.ConvergenceSiblingAndNotPlannedTests.test_01_anti_ping_pong_hash_block_and_dead_post_adr_bonus_removed()`
	# @used-by :meth:`test_convergence_sibling_supersession_and_not_planned.ConvergenceSiblingAndNotPlannedTests.test_02_sibling_code_diff_supersedes_only_closed_cleaned_sibling()`
	# @used-by :meth:`test_convergence_sibling_supersession_and_not_planned.ConvergenceSiblingAndNotPlannedTests.test_03_not_planned_preflight_blocks_worktree_and_enforces_cap()`
	# @used-by :meth:`test_convergence_sibling_supersession_and_not_planned.ConvergenceSiblingAndNotPlannedTests.test_04_not_planned_ignores_open_approved_ledger_and_refuses_linked_index()`
	# @used-by :meth:`test_convergence_unlimited_rounds.ConvergenceUnlimitedRoundsTests.test_02_legacy_retired_lock_states_unblocked_while_single_flight_enforced()`
	# @used-by :meth:`test_core_and_harness_codecs.CoreAndHarnessCodecsTests.__imported_modules()`
	# @used-by :meth:`test_cross_gate_readonly_and_lite_regressions.CrossGateReadOnlyAndLiteRegressionsTests.test_04_lite_isolation_consent_and_post_turn_auto_expiration()`
	# @used-by :meth:`test_cross_gate_readonly_and_lite_regressions.CrossGateReadOnlyAndLiteRegressionsTests.test_05_doc5_requirement_checker_excludes_arch_check_only()`
	# @used-by :meth:`test_cross_repo_arch_audit.CrossRepoArchAuditTests.test_review_store_scopes_cross_repo_module_cache_and_finding_clearing()`
	# @used-by :meth:`test_deliverable_reconciliation_parity.DeliverableReconciliationParityTests.test_03_journal_reconciler_transitions_prepared_composite_to_delivered_and_detects_tamper()`
	# @used-by :meth:`test_df_analysis_companion_tracks.DfAnalysisCompanionTracksTests.test_skill_rules_and_docs_codify_mandatory_separate_companion_tracks()`
	# @used-by :meth:`test_df_analysis_rules_contract.DfAnalysisRulesAndSkillContractTests.test_df_analysis_skill_discovered_by_native_profiles_and_lints_cleanly()`
	# @used-by :meth:`test_df_analysis_rules_contract.DfAnalysisRulesAndSkillContractTests.test_rules_adapters_and_docs_codify_df_analysis_and_pass_lint()`
	# @used-by :meth:`test_df_analysis_rules_contract.DfAnalysisRulesAndSkillContractTests.test_unified_heading_numbering_codified_across_rules_and_docs()`
	# @used-by :meth:`test_df_article.LexiconAndProjectionTests.test_build_native_uses_shared_skills_without_project_wrappers()`
	# @used-by :meth:`test_df_article.ReferenceArticleTests.test_deleted_premise_blocks_rendering_until_dependents_are_resolved()`
	# @used-by :meth:`test_df_article.ReferenceArticleTests.test_keyed_view_round_trip_changes_only_normalizations()`
	# @used-by :meth:`test_df_article.ReferenceArticleTests.test_reference_article_has_no_errors_and_only_known_warnings()`
	# @used-by :meth:`test_df_article.ReferenceArticleTests.test_render_renumbers_references_and_reports_removed_sections()`
	# @used-by :meth:`test_df_article.SlopDetectionTests.test_project_bans_are_discovered_from_the_project_root()`
	# @used-by :meth:`test_df_harness_lib_s10.DfHarnessLibS10Tests.test_cli_journal_and_project_helpers()`
	# @used-by :meth:`test_df_harness_s11_final_338.DfHarnessS11Final338Tests.test_draft_snapshotter_and_facade_cover_capture_verify_and_errors()`
	# @used-by :meth:`test_df_harness_s11_final_338.DfHarnessS11Final338Tests.test_whole_repo_s11_invariants_after_final_migration()`
	# @used-by :meth:`test_df_harness_s11_wave2a.DfHarnessS11Wave2aTests.test_analysis_merger_and_lifecycle_classes()`
	# @used-by :meth:`test_df_harness_s11_wave2a.DfHarnessS11Wave2aTests.test_z_project_sync_and_schema_paths()`
	# @used-by :meth:`test_df_harness_s11_wave2a_upwork.DfHarnessS11Wave2aUpworkTests.test_z_upwork_docx_pdf_csv_and_config_coverage()`
	# @used-by :meth:`test_df_harness_s11_wave2a_workflow.DfHarnessS11Wave2aWorkflowTests.test_z_workflow_attachment_auditor_branches()`
	# @used-by :meth:`test_df_harness_s11_wave2b_tdd_cov2.DfHarnessS11Wave2bTddCov2Tests.test_wildcard_and_closed_turn_ratchet_rejection()`
	# @used-by :meth:`test_df_harness_s11_wave2c_grounding.DfHarnessS11Wave2CGroundingTests.test_domain_fact_extractor_and_contradiction_checker()`
	# @used-by :meth:`test_df_harness_s11_wave2c_issues.DfHarnessS11Wave2CIssuesTests.__init_repo()`
	# @used-by :meth:`test_df_harness_s11_wave2c_text_docs.DfHarnessS11Wave2CTextDocsTests.test_diagnostics_scanner_and_response_checker()`
	# @used-by :meth:`test_df_harness_s11_wave2d.DfHarnessS11Wave2DTests.test_journal_subsystem_classes()`
	# @used-by :meth:`test_df_harness_s11_wave2d.DfHarnessS11Wave2DTests.test_path_subsystem_classes()`
	# @used-by :meth:`test_df_harness_s11_wave2d_completion_cov.DfHarnessS11Wave2dCompletionCovTests.test_compaction_and_response_links()`
	# @used-by :meth:`test_df_harness_s11_wave2d_hook_cov.DfHarnessS11Wave2dHookCovTests.test_turn_begin_message_answer_prepare_cmd_executes_first_try()`
	# @used-by :meth:`test_df_harness_s11_wave2d_journal_path_cov.DfHarnessS11Wave2dJournalPathCovTests.test_journal_sync_and_upgrade()`
	# @used-by :meth:`test_df_harness_s11_wave2d_tail_cov.DfHarnessS11Wave2dTailCovTests.test_shadow_tail()`
	# @used-by :meth:`test_df_harness_s11_wave2e_arch.DfHarnessArchWave2eTests.test_s11_arch_invariants_and_zero_class_facades()`
	# @used-by :meth:`test_diff_executability_contract.DiffExecutabilityContractTests.test_docs_and_rules_codify_contract_within_rules_audit_budgets()`
	# @used-by :meth:`test_diff_executability_contract.DiffExecutabilityContractTests.test_runtime_snapshot_canary_skips_non_executable_and_runs_for_code_or_config()`
	# @used-by :meth:`test_diff_executability_contract.DiffExecutabilityContractTests.test_worktree_land_passes_prev_head_base_ref_and_skips_canary_for_non_exec()`
	# @used-by :meth:`test_evidence_contract.EvidenceContractTests.test_e3_network_error_classification_and_unverified_dns_claim_rejection()`
	# @used-by :meth:`test_evidence_contract.EvidenceContractTests.test_e5_and_e6_html_sitemap_and_site_summary_diagnostics()`
	# @used-by :meth:`test_evidence_contract.EvidenceContractTests.test_full_real_intake_receipt_binds_source_to_snapshot_and_rejects_relabelled_note()`
	# @used-by :meth:`test_evidence_excerpt_hydrator.EvidenceExcerptHydratorTests.test_03_hydrator_byte_budget_strict_mode_and_arch_delegation()`
	# @used-by :meth:`test_experiments.ExperimentTests.rewrite_native()`
	# @used-by :meth:`test_explicit_chrome_profile.ExplicitChromeProfileTests.test_04_guarded_cdp_secondary_create_capture_and_post_creation_mismatch_close()`
	# @used-by :meth:`test_explicit_profile_collectors_and_upwork.ExplicitProfileCollectorsTests.test_01_cdp_dom_and_browser_collector_profile_isolation_and_scope()`
	# @used-by :meth:`test_explicit_profile_collectors_and_upwork.ExplicitProfileCollectorsTests.test_02_dom_capturer_profile_validation_and_provenance_invariance()`
	# @used-by :meth:`test_explicit_profile_collectors_and_upwork.ExplicitProfileCollectorsTests.test_05_source_evaluator_and_experiment_schema_profile_provenance()`
	# @used-by :meth:`test_external_spec_memento_and_kb_credit.ExternalSpecMementoAndKbCreditTests.test_02_memento_hydrator_filters_code_spans_caps_payload_and_fails_closed()`
	# @used-by :meth:`test_failfast_and_schedule_gate.FailFastAndScheduleGateTests.test_hooks_manifest_and_canonical_hooks_match_schedule()`
	# @used-by :meth:`test_failfast_parent_requirement_guard.FailFastParentRequirementGuardTests.test_06_r1_f3_f4_fetch_uncommitted_doc5_second_commit_and_subagent_walk()`
	# @used-by :meth:`test_finalized_project_contract.FinalizedProjectContractTests.test_rename_project_preserves_all_seven_stages_config_journal_handoff_and_review_lineage()`
	# @used-by :meth:`test_finalized_project_contract.FinalizedProjectContractTests.test_render_analysis_promote_domain_preserves_finalized_invariants()`
	# @used-by :meth:`test_gate_policy_invariant_spec.GatePolicyInvariantSpecTests.test_04_git_index_isolation_and_staged_gates_integration()`
	# @used-by :meth:`test_git_fixture_cache.GitFixtureCacheTests.test_clone_template_committed_pair_caches_commit_and_push_and_isolates()`
	# @used-by :meth:`test_git_ignore.GlobalGitIgnoreTests.test_install_global_check_and_apply_preserve_user_rules_and_are_idempotent()`
	# @used-by :meth:`test_git_ignore.GlobalGitIgnoreTests.test_malformed_managed_markers_fail_without_corrupting_file()`
	# @used-by :meth:`test_github_issue.TestGitHubIssueTool.test_create_prepends_tab_indented_json_metadata_header_and_supports_opt_out()`
	# @used-by :meth:`test_github_issue.TestGitHubIssueTool.test_idempotent_comment_gate_blocks_duplicate_comment_without_comment_id()`
	# @used-by :meth:`test_github_issue.TestGitHubIssueTool.test_parent_child_issue_linking_bundled_subtasks_and_parent_closure()`
	# @used-by :meth:`test_github_issue.TestGitHubIssueTool.test_transfer_repo_verifies_readback_and_persists_evidence()`
	# @used-by :meth:`test_github_release_service.GitHubReleaseServiceTests.test_01_create_verifies_tag_sends_utf8_json_and_persists_evidence()`
	# @used-by :meth:`test_github_release_service.GitHubReleaseServiceTests.test_06_no_raw_gh_release_empty_quote_templates_in_repo()`
	# @used-by :meth:`test_github_release_service.GitHubReleaseServiceTests.test_07_cross_shell_cli_contract_preserves_empty_name_and_body()`
	# @used-by :meth:`test_github_release_service.GitHubReleaseServiceTests.test_08_non_magento_override_draft_encoding_and_evidence_raw()`
	# @used-by :meth:`test_github_release_service.GitHubReleaseServiceTests.test_09_gate_persistent_flags_delete_asset_bindings_and_intent_liveness()`
	# @used-by :meth:`test_github_release_service.GitHubReleaseServiceTests.test_10_strict_spec_identity_edit_hint_consume_and_mutual_exclusion()`
	# @used-by :meth:`test_headless_user_agent.HeadlessUserAgentTests.test_01_paths_and_runtime_configure_stable_159_and_owner_suffix()`
	# @used-by :meth:`test_historical_admission.HistoricalAdmissionTests.test_legacy_record_has_visible_proof_gap_and_unchanged_history()`
	# @used-by :meth:`test_historical_admission.HistoricalAdmissionTests.test_unrelated_registry_revision_and_target_do_not_invalidate_selected_history()`
	# @used-by :meth:`test_historical_admission_legacy.HistoricalAdmissionLegacyTests.test_historical_successor_lineage_preserves_history_when_later_reviewer_trace_is_unverified()`
	# @used-by :meth:`test_historical_admission_legacy.HistoricalAdmissionLegacyTests.test_real_pre_change_legacy_conflict_remains_conflict_permanently()`
	# @used-by :meth:`test_historical_admission_legacy.HistoricalAdmissionLegacyTests.test_real_pre_change_legacy_record_reports_legacy_proof_gap_and_remains_stable()`
	# @used-by :meth:`test_historical_admission_revisions.HistoricalAdmissionRevisionsTests.test_replaying_an_older_applied_target_is_not_a_later_legitimate_revision()`
	# @used-by :meth:`test_historical_admission_revisions.HistoricalAdmissionRevisionsTests.test_selected_review_entry_mutation_or_deletion_remains_conflict()`
	# @used-by :meth:`test_historical_admission_revisions.HistoricalAdmissionRevisionsTests.test_unrelated_review_entry_does_not_reapprove_or_invalidate_history()`
	# @used-by :meth:`test_hook_consolidation_and_scratch_fastpath.HookConsolidationAndScratchFastpathTests.test_canonical_hooks_and_manifest_omit_doc4_anti_slop_gate()`
	# @used-by :meth:`test_hook_consolidation_and_scratch_fastpath.HookConsolidationAndScratchFastpathTests.test_install_native_profiles_retires_owned_doc4_hook_and_preserves_custom_hook()`
	# @used-by :meth:`test_hook_payload_contracts.HookPayloadContractsTests.test_01_live_antigravity_hooks_json_registers_only_supported_events()`
	# @used-by :meth:`test_hook_runner_watchdog.HookRunnerWatchdogTests.test_default_watchdog_falls_back_to_lkg_on_8s_delay_within_10s()`
	# @used-by :meth:`test_hook_runner_watchdog.HookRunnerWatchdogTests.test_watchdog_env_override_terminates_hung_child_process_and_keeps_ascii_header()`
	# @used-by :meth:`test_hook_startup_and_manifest_specs.HookStartupAndManifestSpecsTests.test_05_staged_gates_enforces_all_three_specs_using_git_index_isolation()`
	# @used-by :meth:`test_hook_startup_and_manifest_specs.HookStartupAndManifestSpecsTests.test_06_canary_probe_passes_live_checkout_and_rejects_spec_regressions()`
	# @used-by :meth:`test_hook_startup_budgets.HookStartupBudgetsTests.test_03_review1_and_platform_docs_separate_agent_plane_from_control_plane()`
	# @used-by :meth:`test_hook_timing_diagnostics.HookTimingDiagnosticsTests.test_02_launcher_renderer_and_runner_capture_terminate_and_error_diagnostics()`
	# @used-by :meth:`test_hook_trace_cache_and_watchdog.HookTraceCacheAndWatchdogTests.test_concurrent_subprocesses_trace_event_cache_share_lock_cleanly()`
	# @used-by :meth:`test_hook_trace_cache_and_watchdog.HookTraceCacheAndWatchdogTests.test_lazy_proxy_truncation_safety_and_legacy_v1_invalidation()`
	# @used-by :meth:`test_hook_trace_cache_and_watchdog.HookTraceCacheAndWatchdogTests.test_lazy_proxy_v2_index_memoization_and_null_content()`
	# @used-by :meth:`test_hook_trace_cache_and_watchdog.HookTraceCacheAndWatchdogTests.test_single_process_watchdog_and_hung_timeout_lkg_fallback()`
	# @used-by :meth:`test_hypothesis_coverage_and_multi_issue.HypothesisCoverageAndMultiIssueTests.test_02_issue_hypothesis_divergence_292_track3_and_header_stripping()`
	# @used-by :meth:`test_incomplete_scope_regression_matrix.IncompleteScopeRegressionMatrixTests.test_live_pre_tool_subprocess_intercepts_ask_question_via_hooks_matcher()`
	# @used-by :meth:`test_instances_config.RuntimeInstancesTests.test_antigravity_verify_native_proof_tool_trace_and_custom_system_paths()`
	# @used-by :meth:`test_instances_config.RuntimeInstancesTests.test_dynamic_folders_json_and_cleanup_without_homes()`
	# @used-by :meth:`test_intake.IntakeTests.test_all_unique_bytes_retained_deduped_and_reachable_without_executable_js()`
	# @used-by :meth:`test_intake.IntakeTests.test_changed_attachment_and_incomplete_initialization_are_preserved()`
	# @used-by :meth:`test_intake_doc4_and_question_recovery.IntakeDoc4MigrationTests.test_01_intake_indexer_emits_dual_mode_doc4_compliant_markdown()`
	# @used-by :meth:`test_intake_doc4_and_question_recovery.IntakeDoc4MigrationTests.test_02_owned_publisher_migrates_legacy_line4_and_preserves_manual_notes()`
	# @used-by :meth:`test_intake_doc4_and_question_recovery.QuestionRecoveryTests.test_04_f1_to_f6_marker_spoof_crlf_reclaim_cycle_running_supersede_and_cli_parity()`
	# @used-by :meth:`test_issue45_to_48.Issue45To48Tests.test_issue45_post_checkpoint_res_citation_and_issue48_recursive_subagent_aggregation()`
	# @used-by :meth:`test_issue45_to_48.Issue45To48Tests.test_issue45_provenance_tiers_and_tier2_rejection()`
	# @used-by :meth:`test_issue_conversation_isolation.IssueConversationIsolationTests.test_record_issue_isolates_by_antigravity_env_metadata_and_explicit_arg()`
	# @used-by :meth:`test_issue_conversation_isolation.IssueConversationIsolationTests.test_record_issue_skips_broadcast_when_env_unknown_with_multiple_open_turns()`
	# @used-by :meth:`test_issue_decomposition.IssueDecompositionTests.test_issue_evidence_workspace_uses_locked_atomic_turn_updates()`
	# @used-by :meth:`test_issue_first_completion.IssueFirstTurnCompletionAndGitTests.test_cli_issue_first_check_read_only_and_legacy_delivered_immutability()`
	# @used-by :meth:`test_issue_first_github_cli.IssueFirstGitHubCliTests.test_create_parent_issue_blocked_on_dirty_tree_while_open_parent_child_create_allowed()`
	# @used-by :meth:`test_issue_first_github_cli.IssueFirstGitHubCliTests.test_fetch_persists_open_issue_and_parent_evidence_and_rejects_pull_requests()`
	# @used-by :meth:`test_issue_first_rules_contract.IssueFirstRulesAndDocsContractTests.test_rules_skill_and_docs_codify_issue_first_before_tdd_and_pass_lint()`
	# @used-by :meth:`test_java_xref.JavaXrefTests.test_java_anonymous_class_overloads_and_plugin_xml()`
	# @used-by :meth:`test_java_xref.JavaXrefTests.test_java_sync_and_check_overrides_records_and_uses()`
	# @used-by :meth:`test_journal_clarifications_and_disclosure.JournalClarificationsAndDisclosureTests.test_build_journal_metadata_includes_clarifications_and_preserves_user_input_hash()`
	# @used-by :meth:`test_journal_clarifications_and_disclosure.JournalClarificationsAndDisclosureTests.test_turn_completion_doc_covers_clarifications_header_and_deferral_disclosure()`
	# @used-by :meth:`test_journal_idle_sync_and_liveness.JournalIdleSyncAndLivenessTests.test_all_open_syncs_idle_prepared_turn()`
	# @used-by :meth:`test_journal_idle_sync_and_liveness.JournalIdleSyncAndLivenessTests.test_idle_prepared_turn_transitions_to_delivered_via_foreign_sync_and_all_open_without_mutating_journal()`
	# @used-by :meth:`test_journal_idle_sync_and_liveness.JournalIdleSyncAndLivenessTests.test_live_running_parallel_reservation_not_orphaned_while_idle_stuck_is_orphaned()`
	# @used-by :meth:`test_journal_integrity.JournalIntegrityM4Tests.test_finalize_stage_blocks_step_gap_dangling_reservation_and_reconciliation_error()`
	# @used-by :meth:`test_journal_integrity.JournalIntegrityM4Tests.test_handoff_launcher_turn_cascades_followup_without_job_url_and_clears_reservation()`
	# @used-by :meth:`test_journal_metadata.JournalMetadataIntegrationTests.test_antigravity_prepare_prepends_metadata_and_stop_gate_and_sync_accept_clean_chat_reply()`
	# @used-by :meth:`test_journal_metadata.JournalMetadataIntegrationTests.test_codex_prepare_reprepare_and_unprepared_recovery_prepend_metadata()`
	# @used-by :meth:`test_js_xref.JsXrefTests.test_js_global_assignment_and_top_level_listener_edges()`
	# @used-by :meth:`test_js_xref.JsXrefTests.test_js_override_and_ts_override_require_see_and_modifier()`
	# @used-by :meth:`test_js_xref.JsXrefTests.test_js_sync_and_check_commonjs_esm_classes_and_uses()`
	# @used-by :meth:`test_land_attempt_exclude_guard.LandAttemptExcludeGuardTests.test_01_land_attempt_ledger_uses_isolated_subdir_and_preserves_telemetry_visibility()`
	# @used-by :meth:`test_land_attempt_exclude_guard.LandAttemptExcludeGuardTests.test_02_worktree_exclude_manager_rejects_protected_container_roots()`
	# @used-by :meth:`test_landing_lease.LandingLeaseTests.test_exec4_documents_fifo_lease_and_swarm()`
	# @used-by :meth:`test_lazy_startup_and_native_reuse.LazyStartupAndNativeReuseTests.test_begin_live_window_mutation_invalidates_cached_native_and_blocks_superseded_prepare()`
	# @used-by :meth:`test_lazy_startup_and_native_reuse.LazyStartupAndNativeReuseTests.test_native_stat_fingerprint_hardens_missing_dbs_transcript_promotion_and_codex_subagents()`
	# @used-by :meth:`test_lazy_startup_and_native_reuse.LazyStartupAndNativeReuseTests.test_prepare_once_reuses_begin_native_scan_and_invalidates_on_mutation()`
	# @used-by :meth:`test_legacy_powershell_gate.LegacyPowerShellGateTests.test_05_no_hardcoded_legacy_powershell_paths_in_governed_dirs()`
	# @used-by :meth:`test_lite_gate_enforcement_policy.LiteGateEnforcementPolicyTests.test_03_causal_probability_relocation_rejects_strict_and_defers_under_lite()`
	# @used-by :meth:`test_lite_gate_enforcement_policy.LiteGateEnforcementPolicyTests.test_06_stop_gate_handoff_reconciler_consume_and_next_turn_strict()`
	# @used-by :meth:`test_lite_gate_enforcement_policy.LiteGateEnforcementPolicyTests.test_11_r1_header_body_sha_binding_and_stale_diagnostics_cleanup()`
	# @used-by :meth:`test_liveness_tail_and_abandoned_turns.LivenessTailAndAbandonedTurnsTests.test_02_foreign_batch_routes_idle_pending_uncompleted_to_pruning_without_starving_later_completed()`
	# @used-by :meth:`test_liveness_tail_and_abandoned_turns.LivenessTailAndAbandonedTurnsTests.test_03_open_turn_syncer_transitions_unreserved_and_reserved_abandoned_open_files_preserving_codex_and_prepared()`
	# @used-by :meth:`test_liveness_tail_and_abandoned_turns.LivenessTailAndAbandonedTurnsTests.test_05_retires_superseded_and_unowned_committed_prepared_turns_from_pending_index()`
	# @used-by :meth:`test_magento_deploy_orchestrator.MagentoDeployOrchestratorTests.test_09_remediation_f1_f6_f7_quoting_setup_upgrade_and_nested_git_root()`
	# @used-by :meth:`test_magento_deploy_orchestrator.MagentoDeployOrchestratorTests.test_15_default_runner_executes_real_local_and_remote_stdin_subprocesses()`
	# @used-by :meth:`test_main_checkout_git_mutation_guard.MainCheckoutGitMutationGuardTests.test_08_r2_f01_to_f04_windows_push_gitdir_chained_c_and_pwsh_env()`
	# @used-by :meth:`test_metadata_rules_contract.MetadataRulesAndDocsContractTests.test_rules_skill_and_docs_codify_json_metadata_headers_and_pass_lint()`
	# @used-by :meth:`test_mixed_commit_audit.MixedCommitAuditTests.test_df_github_issue_skill_documents_decomposition_and_passes_lint()`
	# @used-by :meth:`test_native_profiles.NativeProfileTests.former_role_config()`
	# @used-by :meth:`test_native_profiles.NativeProfileTests.test_antigravity_inherits_and_preserves_unrelated_fields_and_hooks()`
	# @used-by :meth:`test_native_profiles.NativeProfileTests.test_build_native_publishes_shared_hooks_and_upgrades_stop_only_final_turn_gate()`
	# @used-by :meth:`test_native_profiles.NativeProfileTests.test_changed_created_link_does_not_stop_other_guarded_rollback()`
	# @used-by :meth:`test_native_profiles.NativeProfileTests.test_concurrent_personal_edit_does_not_stop_other_guarded_rollback()`
	# @used-by :meth:`test_native_profiles.NativeProfileTests.test_concurrent_preimage_change_is_preserved_before_application()`
	# @used-by :meth:`test_native_profiles.NativeProfileTests.test_concurrent_replacement_during_skill_rollback_is_preserved()`
	# @used-by :meth:`test_native_profiles.NativeProfileTests.test_custom_same_name_role_and_personal_loader_edit_are_preserved()`
	# @used-by :meth:`test_native_profiles.NativeProfileTests.test_edited_obsolete_shared_role_is_preserved()`
	# @used-by :meth:`test_native_profiles.NativeProfileTests.test_edited_owned_config_role_block_is_preserved()`
	# @used-by :meth:`test_native_profiles.NativeProfileTests.test_edited_wrapper_is_not_retired_or_replaced()`
	# @used-by :meth:`test_native_profiles.NativeProfileTests.test_existing_compact_loader_manual_edit_is_not_overwritten()`
	# @used-by :meth:`test_native_profiles.NativeProfileTests.test_install_global_recovers_dangling_relocated_codex_links_when_receipt_already_points_to_primary()`
	# @used-by :meth:`test_native_profiles.NativeProfileTests.test_install_global_rewrites_manifests_and_codex_links_even_when_compatibility_junction_exists()`
	# @used-by :meth:`test_native_profiles.NativeProfileTests.test_m4_and_m5_scrub_antigravity_cdp_grant_mcp_hooks_and_codex_chrome_plugin()`
	# @used-by :meth:`test_native_profiles.NativeProfileTests.test_manually_replaced_obsolete_skill_directory_is_preserved()`
	# @used-by :meth:`test_native_profiles.NativeProfileTests.test_owned_config_role_block_is_retired_preserving_other_edits()`
	# @used-by :meth:`test_native_profiles.NativeProfileTests.test_pilot_changes_only_selected_profiles_and_links_original_content()`
	# @used-by :meth:`test_native_profiles.NativeProfileTests.test_project_retirement_requires_exact_ownership_and_keeps_unrelated_files()`
	# @used-by :meth:`test_native_profiles.NativeProfileTests.test_role_parent_link_injected_immediately_before_creation_cannot_escape()`
	# @used-by :meth:`test_native_profiles.NativeProfileTests.test_role_rename_retires_only_owned_links_and_shared_definition()`
	# @used-by :meth:`test_native_profiles.NativeProfileTests.test_shared_manual_edit_is_preserved()`
	# @used-by :meth:`test_native_profiles.NativeProfileTests.test_skill_parent_link_injected_during_backup_is_preserved_without_escape()`
	# @used-by :meth:`test_native_profiles.NativeProfileTests.test_skill_parent_link_injected_immediately_before_creation_cannot_escape()`
	# @used-by :meth:`test_native_profiles.NativeProfileTests.test_v2_unicode_primary_generates_ascii_hook_runner_upgrades_legacy_hooks_and_runs_via_cmd_exe()`
	# @used-by :meth:`test_onboarding.AttachmentTests.test_docx_and_text_attachments_saved_in_source_and_both_kbs()`
	# @used-by :meth:`test_onboarding.CapturedProjectTests.test_real_captures_preserve_description_port_and_curated_work()`
	# @used-by :meth:`test_onboarding.InitializationTests.test_attachment_evidence_retained_with_hash()`
	# @used-by :meth:`test_onboarding.InitializationTests.test_existing_neighbor_material_is_untouched()`
	# @used-by :meth:`test_onboarding.InitializationTests.test_native_manifests_and_full_initial_port()`
	# @used-by :meth:`test_onboarding.InitializationTests.test_reinit_preserves_legacy_v1_project_without_v2_migration()`
	# @used-by :meth:`test_onboarding.InitializationTests.test_repeat_preserves_every_curated_file_and_configuration()`
	# @used-by :meth:`test_onboarding.IsolationTests.test_incomplete_journal_does_not_replace_context()`
	# @used-by :meth:`test_onboarding.IsolationTests.test_pending_journal_cannot_be_recovered_into_another()`
	# @used-by :meth:`test_onboarding.RegistrationTests._generated_ag_agent_files()`
	# @used-by :meth:`test_onboarding.RegistrationTests.test_existing_native_file_uri_is_matched_without_replacing_settings()`
	# @used-by :meth:`test_onboarding.RegistrationTests.test_global_install_repairs_profile_without_rules_and_merges_missing_hooks()`
	# @used-by :meth:`test_onboarding.RegistrationTests.test_parallel_registration_retains_all_assignments()`
	# @used-by :meth:`test_opencode_hooks.OpenCodeLifecycleHooksTests.test_04_turn_begin_command_spec_and_startup_budget()`
	# @used-by :meth:`test_opencode_lifecycle_and_liveness.OpenCodeLifecycleAndLivenessTests.test_04_prune_stale_open_reservations_and_mixed_case_run_probe()`
	# @used-by :meth:`test_opencode_lifecycle_and_liveness.OpenCodeLifecycleAndLivenessTests.test_07_running_shell_job_mixed_case_steps_unknown_platform_and_scanner_settings()`
	# @used-by :meth:`test_opencode_native_profiles.OpenCodeNativeProfilesTests.test_01_native_role_populate_opencode_emits_v2_frontmatter()`
	# @used-by :meth:`test_opencode_native_profiles.OpenCodeNativeProfilesTests.test_02_build_native_and_install_global_deploy_opencode_runner_and_agents()`
	# @used-by :meth:`test_opencode_native_profiles.OpenCodeNativeProfilesTests.test_03_doctor_auditor_opencode_validates_v2_read_only_permissions()`
	# @used-by :meth:`test_opencode_native_profiles.OpenCodeNativeProfilesTests.test_04_doctor_auditor_opencode_alias_scoped_bypasses_globs_and_unclosed_fm()`
	# @used-by :meth:`test_opencode_native_profiles.OpenCodeNativeProfilesTests.test_05_opencode_override_isolation_case_rename_and_shared_retirement()`
	# @used-by :meth:`test_opencode_pretool_hooks.OpenCodePreToolHooksTests.test_03_turn_telemetry_recorder_opencode_primary_and_child_attribution()`
	# @used-by :meth:`test_opencode_pretool_hooks.OpenCodePreToolHooksTests.test_05_tdd_enforcement_pre_tool_opencode_red_first_gate()`
	# @used-by :meth:`test_opencode_pretool_hooks.OpenCodePreToolHooksTests.test_06_hook_startup_budget_zero_violations_for_wave6b()`
	# @used-by :meth:`test_opencode_pretool_latency_and_cache.OpenCodePreToolLatencyAndCacheTests.test_01_scoped_snapshot_opens_sqlite_once_across_issue_first_and_tdd()`
	# @used-by :meth:`test_opencode_runtime_config.OpenCodeRuntimeConfigTests._write_oc_fixture()`
	# @used-by :meth:`test_opencode_runtime_config.OpenCodeRuntimeConfigTests.test_01_live_runtime_and_paths_register_opencode_a0o_a6o_without_ag_collision()`
	# @used-by :meth:`test_opencode_turn_scanner_and_runner_env.OpenCodeTurnScannerAndRunnerEnvTests._seed_fast_db()`
	# @used-by :meth:`test_opener_tab_creation.OpenerTabCreationTests.test_06_default_opener_tab_passes_source_evaluator_and_rejects_secondary_profile()`
	# @used-by :meth:`test_optimistic_worktree_land.OptimisticWorktreeLandTests.test_concurrent_main_advance_retries_optimistically_and_lands()`
	# @used-by :meth:`test_optimistic_worktree_land.OptimisticWorktreeLandTests.test_optimistic_phase1_runs_tests_without_holding_fifo_lease()`
	# @used-by :meth:`test_optimistic_worktree_land.OptimisticWorktreeLandTests.test_repeated_main_collisions_fall_back_to_fifo_lease()`
	# @used-by :meth:`test_paradigm_invariants_and_contract_locks.ParadigmInvariantsAndContractLocksTests.test_01_paradigm_matrix_taxonomic_orthogonality_invariants_and_scoped_activation()`
	# @used-by :meth:`test_paradigm_invariants_and_contract_locks.ParadigmInvariantsAndContractLocksTests.test_05_executable_lazy_import_layer_and_protocol_contract_locks()`
	# @used-by :meth:`test_paradigm_proxy_and_contrast_corpus.ParadigmProxyAndContrastCorpusTests.test_03_strawman_contract_adr_precedent_declared_alternatives_and_acyclic_arch()`
	# @used-by :meth:`test_paradigm_proxy_and_contrast_corpus.ParadigmProxyAndContrastCorpusTests.test_04_doc5_replay_auditor_contrast_corpus_and_single_subprocess()`
	# @used-by :meth:`test_paradigm_proxy_and_contrast_corpus.ParadigmProxyAndContrastCorpusTests.test_05_cli_delta_audit_docs_and_spec_validator_heading_precision()`
	# @used-by :meth:`test_parallel_runner.ParallelRunnerTests.test_parallel_runner_failfast_kills_slow_siblings()`
	# @used-by :meth:`test_parallel_test_runner.ParallelTestRunnerTests.test_fail_fast_cancels_slow_sibling_processes_quickly()`
	# @used-by :meth:`test_parallel_test_runner.ParallelTestRunnerTests.test_module_timeout_terminates_hung_worker_and_fails_fast()`
	# @used-by :meth:`test_path_registry.PathRegistryTests.test_cross_root_relocation_workflow_completion_review_and_antigravity_registration()`
	# @used-by :meth:`test_path_registry.PathRegistryTests.test_live_registry_and_runtime_contain_no_hardcoded_host_paths_outside_r_and_validate_five_overlays()`
	# @used-by :meth:`test_path_registry.PathRegistryTests.test_v1_journal_only_upgrade_preserves_v1_project_layout_and_historical_receipts()`
	# @used-by :meth:`test_path_registry_perf.PathRegistryPerformanceTests.test_canonical_global_hooks_omits_duplicate_markdown_slop_gate_entry()`
	# @used-by :meth:`test_path_uri_codec.PathUriCodecTests.__imported_modules()`
	# @used-by :meth:`test_perf_improvement_skill_contract.PerfImprovementSkillContractTests.test_adapters_and_readme_document_skill_and_perf_cli_and_pass_lint()`
	# @used-by :meth:`test_perf_improvement_skill_contract.PerfImprovementSkillContractTests.test_perf_improvement_skill_discovered_and_references_pass_lint()`
	# @used-by :meth:`test_perf_profile_tests.PerfProfileTestsSuiteTests.test_cli_perf_profile_tests_help_json_output_and_text_format()`
	# @used-by :meth:`test_perf_sqlite_and_hook_telemetry.PerfSqliteAndHookTelemetryTests.test_05_journal_reconciler_records_delivery_timing_without_mutating_journal_markdown()`
	# @used-by :meth:`test_perf_timesheet.PerfTimesheetTests.test_antigravity_timesheet_computes_chronometry_switches_checkpoints_and_bg_waits()`
	# @used-by :meth:`test_plan_deliverable_pipeline.PlanDeliverablePipelineTests.test_06_emergency_capture_packages_turn_artifacts_with_raw_body_sha()`
	# @used-by :meth:`test_platform_review_storage_root.PlatformReviewStorageRootTests._seed_package()`
	# @used-by :meth:`test_policy_compiler_lifecycle.PolicyCompilerLifecycleTests.test_04_begin_live_pre_invocation_pointer_and_o1_gate_engine_short_circuit()`
	# @used-by :meth:`test_policy_timeout_and_pretool_retry.PolicyTimeoutAndPretoolRetryTests.test_04_r1_fixes_shared_ask_question_deadline_fail_closed_retry_cas_and_port_default()`
	# @used-by :meth:`test_polyglot_land.PolyglotLandTests.test_worktree_land_allows_whitelisted_live_runtime_data_on_main_only()`
	# @used-by :meth:`test_portability.CodexEvidenceTests.test_codex_workflow_reviews_current_kb_and_exports_exact_native_request_and_reply()`
	# @used-by :meth:`test_portability.CodexEvidenceTests.test_known_old_context_is_upgraded_with_a_preserved_original()`
	# @used-by :meth:`test_portability.CodexEvidenceTests.test_proposal_export_selects_each_language_final_or_existing_draft()`
	# @used-by :meth:`test_portability.CodexEvidenceTests.test_second_platform_keeps_original_date_root_manual_kb_and_saved_snapshot()`
	# @used-by :meth:`test_portability.ProjectionTests.test_extra_rule_sources_are_projected_and_unsupported_selectors_reported()`
	# @used-by :meth:`test_portability.ProjectionTests.test_first_install_preserves_an_unowned_antigravity_worker()`
	# @used-by :meth:`test_portability.ProjectionTests.test_generation_is_idempotent_detects_source_changes_and_preserves_manual_edits()`
	# @used-by :meth:`test_portability.ProjectionTests.test_global_instructions_are_read_safely_and_local_override_keeps_its_priority()`
	# @used-by :meth:`test_portability.ProjectionTests.test_native_toml_preserves_settings_and_resolves_models_from_one_config()`
	# @used-by :meth:`test_portability.ProjectionTests.test_project_rules_feed_both_systems_and_detect_stale_codex_projection()`
	# @used-by :meth:`test_portability.ProjectionTests.test_project_setup_merges_native_entries_and_preserves_custom_context()`
	# @used-by :meth:`test_portability.ProjectionTests.test_shared_generation_uses_one_owner_across_projects_and_profile_install()`
	# @used-by :meth:`test_portability.ProjectionTests.test_unowned_legacy_prevents_partial_migration()`
	# @used-by :meth:`test_portability.ProjectionTests.test_verified_legacy_migrates_but_manual_configuration_and_fallback_survive()`
	# @used-by :meth:`test_pretool_incremental_projection.PreToolIncrementalProjectionTests.test_02_tdd_checkpoint_delta_bg_task_safety_and_truncation_invalidation()`
	# @used-by :meth:`test_pretool_incremental_projection.PreToolIncrementalProjectionTests.test_07_tdd_partial_commit_preserves_write_classification_and_tail_receipts()`
	# @used-by :meth:`test_pretool_trace_o1_journal.PretoolTraceO1JournalTests.test_03_trace_step_journal_compacts_at_threshold_and_recovers_truncated_tail()`
	# @used-by :meth:`test_probe_error_observation_strategy.ProbeErrorObservationStrategyTests.test_03_strategy_protocol_and_probe_metadata_loading()`
	# @used-by :meth:`test_probe_error_observation_strategy.ProbeErrorObservationStrategyTests.test_05_saved_source_loader_and_quote_verifier_end_to_end()`
	# @used-by :meth:`test_project_domain_drift.ProjectDomainDriftTests.test_check_project_allows_unidentified_low_confidence_multi_target_and_exempt()`
	# @used-by :meth:`test_project_labels.ProjectLabelValidationTests.test_init_cli_domain_records_domain_label_kind()`
	# @used-by :meth:`test_project_labels.ProjectLabelValidationTests.test_init_cli_legacy_topic_via_domain_warns_and_marks_provisional()`
	# @used-by :meth:`test_project_labels.ProjectLabelValidationTests.test_init_cli_topic_records_provisional_topic_label_kind()`
	# @used-by :meth:`test_project_rename.ProjectRenameTests.test_rename_preserves_launcher_handoff_reg_hash_and_review_lineage()`
	# @used-by :meth:`test_project_rename.ProjectRenameTests.test_rename_project_cleanup_integration()`
	# @used-by :meth:`test_project_rename.ProjectRenameTests.test_rename_project_updates_folder_indexes_registrations_rules_and_journal()`
	# @used-by :meth:`test_project_rename_verification.ProjectRenameVerificationTests.test_auto_detects_sibling_init_launcher_without_flag()`
	# @used-by :meth:`test_project_rename_verification.ProjectRenameVerificationTests.test_promote_domain_updates_sibling_init_launcher()`
	# @used-by :meth:`test_publication_lifecycle.PublicationLifecycleTests.test_collect_receipt_preserves_plan_after_input_is_consumed()`
	# @used-by :meth:`test_publication_lifecycle.PublicationLifecycleTests.test_collector_retains_totals_and_only_32_recent_diagnostics()`
	# @used-by :meth:`test_publication_lifecycle.PublicationLifecycleTests.test_creation_publishes_supplied_site_and_reinit_keeps_the_card()`
	# @used-by :meth:`test_publication_lifecycle.PublicationLifecycleTests.test_explicit_website_is_published_and_reused_without_overwriting_card_or_metadata()`
	# @used-by :meth:`test_python315_lazy_imports_launchers.Python315LazyImportsLaunchersTests.test_canonical_hooks_manifest_git_wrapper_runner_and_pre_invocation_emit_lazy_imports()`
	# @used-by :meth:`test_python315_lazy_imports_launchers.Python315LazyImportsLaunchersTests.test_install_native_profiles_upgrades_pre_lazy_current_matcher_hooks_without_conflict()`
	# @used-by :meth:`test_python_integrity_gate.PythonIntegrityGateTests.test_legacy_oversized_edit_deferred_in_pre_tool_use_while_write_file_enforced()`
	# @used-by :meth:`test_python_xref.PythonXrefTests.test_cli_xref_check_and_sync_commands()`
	# @used-by :meth:`test_python_xref.PythonXrefTests.test_override_requires_typing_override_and_see()`
	# @used-by :meth:`test_python_xref.PythonXrefTests.test_reexport_through_package_init_and_all_resolves_callers()`
	# @used-by :meth:`test_python_xref.PythonXrefTests.test_sync_and_check_python_call_graph_and_uses_propagation()`
	# @used-by :meth:`test_r2_harness_docs_contract.R2HarnessDocsContractTests.__assert_clean_doc()`
	# @used-by :meth:`test_readable_links.ReadableProjectTests.test_website_card_uses_readable_iri_and_keeps_original_website_selection()`
	# @used-by :meth:`test_registration_portability.RegistrationTests.saved()`
	# @used-by :meth:`test_registration_portability.RegistrationTests.test_manual_native_name_conflict_preserves_name_and_records_expected_actual()`
	# @used-by :meth:`test_registration_portability.RegistrationTests.test_repeat_preserves_native_ids_and_manual_native_fields()`
	# @used-by :meth:`test_repo_owner_resolver.RepoOwnerResolverTests.test_04_registry_reverse_lookup_overrides_and_tempdir_isolation()`
	# @used-by :meth:`test_repo_tags_docs.RepoTagsDocsTests.test_rules_and_docs_codify_daily_tagging_and_link6_within_budgets()`
	# @used-by :meth:`test_repo_wait_and_retry.RepoWaitAndRetryTests.test_exec4_documents_wait_repo_wait_timeout_and_no_premature_user_escalation()`
	# @used-by :meth:`test_response_unit_digest_specification.ResponseUnitDigestSpecificationTests.test_legacy_flat_doc5_and_non_chimera_lazy_package_extraction()`
	# @used-by :meth:`test_response_unit_digest_specification.ResponseUnitDigestSpecificationTests.test_preamble_candidate_metadata_header_and_missing_legacy_package()`
	# @used-by :meth:`test_resume_exports.ResumeExportTests.test_public_example_passes_structure_evidence_and_project_checks()`
	# @used-by :meth:`test_review_package_state.ReviewPackageStateTests.test_full_lifecycle_frozen_dispatched_recorded_and_inspect_status()`
	# @used-by :meth:`test_review_package_state.ReviewPackageStateTests.test_reprepare_preserves_dispatched_and_recorded_unless_superseded_by_cached()`
	# @used-by :meth:`test_review_target_claim_and_wait_m5.ReviewTargetClaimAndWaitM5Tests.test_native_review_proof_retryable_flag_and_bounded_wait_for_final_response()`
	# @used-by :meth:`test_reviewer_prompt_builder.ReviewerPromptBuilderTests.test_03_package_preparer_emits_prompt_and_input_receipt_exposes_it()`
	# @used-by :meth:`test_rules_architecture_m2.RulesArchitectureM2Tests.test_codex_adapter_and_bootstrap_match_three_layer_rules()`
	# @used-by :meth:`test_rules_architecture_m2.RulesArchitectureM2Tests.test_rules_have_zero_html_comments_valid_links_and_legacy_reference()`
	# @used-by :meth:`test_rules_architecture_m2.RulesArchitectureM2Tests.test_skills_retain_migrated_init_pub_and_shadow_replay_clauses()`
	# @used-by :meth:`test_runtime_snapshot.RuntimeSnapshotTests.test_broken_head_rejected_by_validation_preserving_current()`
	# @used-by :meth:`test_runtime_snapshot.RuntimeSnapshotTests.test_lkg_fallback_runs_previous_release_when_current_crashes()`
	# @used-by :meth:`test_runtime_snapshot.RuntimeSnapshotTests.test_promote_exports_snapshot_surviving_live_tree_corruption_and_preserving_anchor()`
	# @used-by :meth:`test_runtime_snapshot.RuntimeSnapshotTests.test_worktree_land_promotes_runtime_snapshot_after_merge()`
	# @used-by :meth:`test_scatter_banner_gate.ScatterBannerGateTests.test_rules_and_skill_codify_file6_banner_and_pass_lint()`
	# @used-by :meth:`test_schema_help_and_analysis_merge_m10.SchemaHelpAndAnalysisMergeM10Tests.test_save_analysis_merge_supports_partial_draft_final_commit_and_patch()`
	# @used-by :meth:`test_schema_help_facade.SchemaHelpFacadeTests.test_03_review_topic_leaf_import_isolation_and_prompt_bias_zero()`
	# @used-by :meth:`test_secondary_profile_read.SecondaryProfileReadTests.test_capture_dom_identity_records_secondary_profile_context()`
	# @used-by :meth:`test_shadow_replay_command.ShadowReplayCommandTests.test_shadow_replay_exec_rename_domain_isolated_and_writes_receipt()`
	# @used-by :meth:`test_shadow_replay_command.ShadowReplayCommandTests.test_shadow_replay_generic_command_and_failure_receipt()`
	# @used-by :meth:`test_shadow_replay_m3.ShadowReplayM3Tests.test_exec2_rules_and_readme_document_shadow_replay_gate()`
	# @used-by :meth:`test_sidecar_gc_and_quota_client.SidecarGcAndQuotaClientTests.test_03_liveness_probe_abandoned_transition_cleans_sidecars_and_keeps_pointer_invariant()`
	# @used-by :meth:`test_sidecar_gc_and_quota_client.SidecarGcAndQuotaClientTests.test_06_hook_trace_cache_dedups_only_git_committed_blobs_and_retains_bounded_diff()`
	# @used-by :meth:`test_sidecar_gc_and_quota_client.SidecarGcAndQuotaClientTests.test_09_hook_trace_cache_cold_vs_warm_consumer_parity_timeout_fail_open_and_target_dedup()`
	# @used-by :meth:`test_single_codec_boundary.SingleCodecBoundaryTests.test_git_index_isolation_and_staged_gates()`
	# @used-by :meth:`test_snapshot_canary_promotion_rejections.SnapshotCanaryPromotionRejectionsTests.test_promote_rejects_chatty_pre_tool_use_snapshot_and_keeps_current()`
	# @used-by :meth:`test_snapshot_canary_promotion_rejections.SnapshotCanaryPromotionRejectionsTests.test_promote_rejects_slow_pre_tool_use_snapshot_and_keeps_current()`
	# @used-by :meth:`test_snapshot_latency_and_delegation_policy.SnapshotLatencyAndDelegationPolicyTests.test_delegation_rule_and_worktree_doc_codify_multi_track_policy_and_pass_audits()`
	# @used-by :meth:`test_snapshot_latency_and_delegation_policy.SnapshotLatencyAndDelegationPolicyTests.test_review_1_and_docs_require_step_by_step_sequential_child_issues()`
	# @used-by :meth:`test_snapshot_latency_canary_live.SnapshotLatencyCanaryLiveTests.test_fallback_spike_blocks_promotion_only_when_strict_and_ignores_historical_lines()`
	# @used-by :meth:`test_snapshot_latency_canary_promotion.SnapshotLatencyCanaryPromotionTests.test_promote_rejects_large_transcript_slow_snapshot_and_accepts_fast_snapshot()`
	# @used-by :meth:`test_source_admission.SourceAdmissionTests.test_full_native_review_fixture_requires_and_preserves_source_assessments()`
	# @used-by :meth:`test_source_admission.SourceAdmissionTests.test_m5_intake_job_snapshot_source_check_provenance_and_attempt_isolation()`
	# @used-by :meth:`test_source_admission.SourceAdmissionTests.test_real_http_failure_and_redirect_are_saved_once_per_base_url()`
	# @used-by :meth:`test_source_diagnostics_scanner.SourceDiagnosticsScannerTests.test_scanner_class_methods_and_wrapper_parity()`
	# @used-by :meth:`test_source_diagnostics_scanner.SourceDiagnosticsScannerTests.test_scanner_detects_missing_manifest_target_and_invalid_receipt()`
	# @used-by :meth:`test_source_grounding.SourceGroundingRefactorTests.test_tier0_source_index_schema_upgrade_and_single_read()`
	# @used-by :meth:`test_stall_circuit_breaker.StallCircuitBreakerTests.test_eight_consecutive_identical_denials_trip_stall_and_block_mutating_calls()`
	# @used-by :meth:`test_stall_circuit_breaker.StallCircuitBreakerTests.test_productive_overnight_run_and_progress_resets_denial_streak()`
	# @used-by :meth:`test_stall_circuit_breaker.StallCircuitBreakerTests.test_r1_failfast_markdown_slop_lock_balk_and_budget_counter_normalization()`
	# @used-by :meth:`test_stall_circuit_breaker.StallCircuitBreakerTests.test_r2_dual_hook_md_denial_contextvar_sharing_and_zero_lock_fast_path()`
	# @used-by :meth:`test_stall_circuit_breaker.StallCircuitBreakerTests.test_read_only_untracked_and_child_conversations_skip_with_zero_files()`
	# @used-by :meth:`test_stall_circuit_breaker.StallCircuitBreakerTests.test_recovery_operations_pass_through_when_tripped_without_resetting_stall()`
	# @used-by :meth:`test_stop_emergency_capture_and_foreign_sync.StopEmergencyCaptureAndForeignSyncTests.test_stop_gate_fail_open_persists_emergency_capture_and_sync_avoids_duplicate()`
	# @used-by :meth:`test_subagent_concurrency_pretool_gate.SubagentConcurrencyPreToolGateTests.test_05_registry_non_waivable_policy_and_runtime_json_config()`
	# @used-by :meth:`test_subprocess_hygiene_and_tree_kill.SubprocessHygieneAndTreeKillTests.test_parallel_runner_kills_grandchild_holding_stdout_on_timeout()`
	# @used-by :meth:`test_subprocess_hygiene_run_command_nul.SubprocessHygieneRunCommandNulTests.test_04_arch_protocol_enforces_scratch_temporary_directory()`
	# @used-by :meth:`test_suite_timeout_and_impact_guard.SuiteTimeoutAndImpactGuardTests.test_02_test_impact_recorder_avoids_global_restart_events_across_tests()`
	# @used-by :meth:`test_tdd_completion.TddTurnCompletionAndCliTests.test_sync_preserves_legacy_delivered_turn_bytes_without_tdd_check()`
	# @used-by :meth:`test_tdd_rules_contract.TddRulesAndDocumentationContractTests.test_failfast_defaults_and_schedule_prohibition_contract()`
	# @used-by :meth:`test_tdd_rules_contract.TddRulesAndDocumentationContractTests.test_rules_and_docs_codify_tdd_contract_and_pass_lint_checks()`
	# @used-by :meth:`test_tdd_same_step_and_retired_worktree.TddSameStepAndRetiredWorktreeTests.test_01_subsecond_red_watchdog_boundary_keeps_order_in_turn_scanner_events_and_pretool()`
	# @used-by :meth:`test_tdd_same_step_and_retired_worktree.TddSameStepAndRetiredWorktreeTests.test_02_parallel_same_step_test_write_and_run_command_rejected_in_pretool_and_evaluator()`
	# @used-by :meth:`test_tdd_same_step_and_retired_worktree.TddSameStepAndRetiredWorktreeTests.test_03_post_green_comment_edit_versus_multiline_string_hash_line_classification()`
	# @used-by :meth:`test_tdd_same_step_and_retired_worktree.TddSameStepAndRetiredWorktreeTests.test_05_unmerged_worktree_cleanup_retires_scope_and_replacement_worktree_lands_cleanly()`
	# @used-by :meth:`test_telemetry_backfill_cli.TelemetryBackfillCliTests.test_01_idempotent_backfill_with_overlap_usd_null_quota_and_hook_timings()`
	# @used-by :meth:`test_telemetry_backfill_cli.TelemetryBackfillCliTests.test_04_r1_fixes_central_hook_store_preserve_live_codex_ts_and_lazy_limit()`
	# @used-by :meth:`test_telemetry_digest_writer.TelemetryDigestWriterTests.test_02_concurrent_turns_overlap_detection_and_idempotent_bundle_write()`
	# @used-by :meth:`test_telemetry_digest_writer.TelemetryDigestWriterTests.test_03_turn_begin_captures_quota_start_once_with_fail_open_and_preserves_on_repeat()`
	# @used-by :meth:`test_telemetry_digest_writer.TelemetryDigestWriterTests.test_04_two_phase_answer_preparer_and_journal_reconciler_preserve_journal_sha_and_capture_final_planner()`
	# @used-by :meth:`test_test_impact_index_isolation_and_packing.TestImpactIndexIsolationAndPackingTests.test_01_dedicated_test_impact_dir_survives_phase1_cache_pruning_and_self_excludes()`
	# @used-by :meth:`test_text_browser.TextBrowserTests.test_dom_collector_requires_verified_profile_before_native_dom_evaluation()`
	# @used-by :meth:`test_text_browser.TextBrowserTests.test_m2a_extension_manifest_key_and_multi_profile_tab_broker_isolation()`
	# @used-by :meth:`test_text_browser.TextBrowserTests.test_read_only_cdp_expressions_registry_contract()`
	# @used-by :meth:`test_text_core.ArticleIntegrityTests.test_render_diff_never_writes_target_and_force_cannot_publish_invalid_links()`
	# @used-by :meth:`test_text_core.ReplayTests.test_missing_output_uncovered_selector_and_empty_document_are_not_success()`
	# @used-by :meth:`test_text_integration.TextBoundaryTests.test_matching_request_blocks_direct_write_but_unrelated_journal_is_allowed()`
	# @used-by :meth:`test_text_workflow.TextClaimRevisionTests.test_primary_revision_marks_all_transitive_dependents_stale_and_archives_old_bytes()`
	# @used-by :meth:`test_text_workflow.TextMapTests.test_standalone_proposal_map_needs_no_five_analysis_stages()`
	# @used-by :meth:`test_text_workflow.TextTransactionTests.test_changed_protected_file_is_reported_without_restore()`
	# @used-by :meth:`test_text_workflow.TextTransactionTests.test_successful_mechanical_apply_has_a_receipt_and_preserves_original()`
	# @used-by :meth:`test_tier0_code_budget_and_ast_manifest.Tier0CodeBudgetAndAstManifestTests.test_03_preprepare_specless_code_diff_lazy_ratchet_and_ast_manifest()`
	# @used-by :meth:`test_tier0_code_budget_and_ast_manifest.Tier0CodeBudgetAndAstManifestTests.test_04_arch_protocol_documents_ast_manifest_and_forbids_manual_code4()`
	# @used-by :meth:`test_tier0_symbol_contract_verifier.Tier0SymbolContractVerifierTests.test_04_impact_manifest_builder_derives_deterministic_allowed_cross_imports()`
	# @used-by :meth:`test_tier0_symbol_contract_verifier.Tier0SymbolContractVerifierTests.test_05_resolve_default_repo_acyclic_kind_scoping_and_convergence_key_roundtrip()`
	# @used-by :meth:`test_turn_budget_pretool_gate.TurnBudgetPreToolGateTests.test_pre_tool_gate_allows_long_code_runs_and_blocks_client_compaction_ceiling()`
	# @used-by :meth:`test_turn_budget_pretool_gate.TurnBudgetPreToolGateTests.test_pre_tool_gate_multi_job_launcher_with_lazy_proxy_binds_open_turn_not_stale_handoff()`
	# @used-by :meth:`test_turn_budget_pretool_gate.TurnBudgetPreToolGateTests.test_pre_tool_gate_registry_discovery_code_autonomy_and_client_blocking()`
	# @used-by :meth:`test_turn_budget_pretool_gate.TurnBudgetPreToolGateTests.test_pre_tool_gate_routes_launcher_handoff_and_enforces_client_project_ceilings()`
	# @used-by :meth:`test_turn_budget_pretool_gate.TurnBudgetPreToolGateTests.test_turn_budget_counter_o1_persistence_and_trace_event_cache_checkpoints()`
	# @used-by :meth:`test_turn_completion.AnswerPreparationRunnerTests.test_automatic_journal_only_upgrade_and_cli_subcommand()`
	# @used-by :meth:`test_turn_completion.AnswerPreparationRunnerTests.test_gate_id_auto_clearing_and_resolve_journal_dir()`
	# @used-by :meth:`test_turn_completion.AntigravityAddonsIntegrationTests.test_answer_check_detects_link5_doc4_verify1_and_exec5_without_disk_side_effects()`
	# @used-by :meth:`test_turn_completion.AntigravityAddonsIntegrationTests.test_antigravity_journal_conversation_auto_titling_and_comma_append()`
	# @used-by :meth:`test_turn_completion.AntigravityAddonsIntegrationTests.test_compaction_index_offload_stdout_bounds_delivery_cleanup_and_dry_run_non_bypass()`
	# @used-by :meth:`test_turn_completion.AntigravityAddonsIntegrationTests.test_doctor_and_turn_begin_exclude_addons_health()`
	# @used-by :meth:`test_turn_completion_ag_a.TurnCompletionAgATests.test_idle_and_native_terminal_status_are_both_required()`
	# @used-by :meth:`test_turn_completion_ag_b.TurnCompletionAgBTests.test_post_finalize_turn_with_adopted_request_skips_authorize_when_non_substantive()`
	# @used-by :meth:`test_turn_completion_ag_b.TurnCompletionAgBTests.test_universal_gates_m1_to_m6_for_external_writes_dict_issues_and_kb_mutations()`
	# @used-by :meth:`test_turn_completion_ag_c.TurnCompletionAgCTests.test_adopt_and_unadopt_requests_lifecycle()`
	# @used-by :meth:`test_turn_completion_ag_c.TurnCompletionAgCTests.test_issue51_post_finalize_deliverable_decoupling_journal_persistence_and_grounding_cache()`
	# @used-by :meth:`test_turn_completion_ag_c.TurnCompletionAgCTests.test_journal_sync_adopt_conflict_recovers_failed_turn()`
	# @used-by :meth:`test_turn_completion_codex_a.TurnCompletionCodexATests.test_complete_group_metadata_tamper_does_not_pass_historical_identity()`
	# @used-by :meth:`test_turn_completion_codex_a.TurnCompletionCodexATests.test_instruction_snapshot_inventories_sources_without_claiming_model_delivery()`
	# @used-by :meth:`test_turn_completion_codex_a.TurnCompletionCodexATests.test_legacy_complete_group_without_turn_state_exposes_proof_gap_without_readmission()`
	# @used-by :meth:`test_turn_completion_codex_a.TurnCompletionCodexATests.test_malformed_local_rule_registration_is_retained_as_an_inventory_error()`
	# @used-by :meth:`test_turn_completion_codex_a.TurnCompletionCodexATests.test_ordinary_analysis_needs_no_article_or_fabricated_intake()`
	# @used-by :meth:`test_turn_completion_codex_a.TurnCompletionCodexATests.test_recorded_receipt_identity_tampering_is_a_preserved_conflict()`
	# @used-by :meth:`test_turn_completion_codex_a.TurnCompletionCodexATests.test_snapshot_upgrade_is_not_misreported_as_capture_at_the_turn_start()`
	# @used-by :meth:`test_turn_routing_and_handoff_m6.TurnRoutingAndHandoffM6Tests.test_pre_invocation_routes_turn2_handed_off_to_daily_without_launcher_orphan()`
	# @used-by :meth:`test_turn_state_perimeter_and_policy_repo.TurnStatePerimeterAndPolicyRepoTests.test_04_concurrent_policy_commit_and_answer_prepare_preserve_both_fields()`
	# @used-by :meth:`test_turn_telemetry_and_stale_open_pruning.TurnTelemetryAndStaleOpenPruningTests.test_02_handoff_launcher_turn_and_begin_live_wire_telemetry_consolidation_and_pointers()`
	# @used-by :meth:`test_turn_telemetry_and_stale_open_pruning.TurnTelemetryAndStaleOpenPruningTests.test_04_prune_stale_open_reservations_handles_gt_max_existing_custom_folder_fn_and_codex_protection()`
	# @used-by :meth:`test_turn_telemetry_and_stale_open_pruning.TurnTelemetryAndStaleOpenPruningTests.test_05_foreign_sync_batch_skip_exclusions_and_open_turn_syncer_post_sync_pruning()`
	# @used-by :meth:`test_turn_telemetry_recorder.TurnTelemetryRecorderTests.test_02_rules_server_gate_records_telemetry_only_on_allow_never_on_deny()`
	# @used-by :meth:`test_turn_telemetry_recorder.TurnTelemetryRecorderTests.test_04_write_telemetry_skips_meta_paths_and_records_worktree_production_writes()`
	# @used-by :meth:`test_turn_telemetry_recorder.TurnTelemetryRecorderTests.test_05_child_write_telemetry_supports_dual_v2_uri_and_blocks_ancestor_hijack()`
	# @used-by :meth:`test_turn_telemetry_recorder.TurnTelemetryRecorderTests.test_08_child_transcript_only_ranking_and_handoff_write_telemetry()`
	# @used-by :meth:`test_turn_telemetry_recorder.TurnTelemetryRecorderTests.test_09_grandchild_multihop_and_pointerless_child_forwards_backend_to_cache_pointer()`
	# @used-by :meth:`test_upwork_card_and_red_flags.UpworkCardAndRedFlagsTests.test_bare_url_website_sync_and_legacy_migration()`
	# @used-by :meth:`test_upwork_card_and_red_flags.UpworkCardAndRedFlagsTests.test_broken_apex_evidence_keeps_www_in_root_card()`
	# @used-by :meth:`test_upwork_card_and_red_flags.UpworkCardAndRedFlagsTests.test_legacy_website_markers_migrate_and_reject_tampering()`
	# @used-by :meth:`test_upwork_card_and_red_flags.UpworkCardAndRedFlagsTests.test_markerless_red_flags_dual_surface_and_legacy_migration()`
	# @used-by :meth:`test_upwork_card_and_red_flags.UpworkCardAndRedFlagsTests.test_sync_initial_hypothesis_writes_bare_url_and_no_markers()`
	# @used-by :meth:`test_upwork_intake_and_blocked_report_e2e.UpworkIntakeAndBlockedReportE2ETests.test_02_intake_indexer_dual_mode_doc4_and_cli_recovery_roundtrip()`
	# @used-by :meth:`test_upwork_intake_and_blocked_report_e2e.UpworkIntakeAndBlockedReportE2ETests.test_05_progress_publisher_and_renderer_pass_doc4_hook_mode_across_all_blocks()`
	# @used-by :meth:`test_upwork_v2_root_card.UpworkV2RootCardTests.test_legacy_v2_readme_fallback_works_across_card_consumers()`
	# @used-by :meth:`test_upwork_v2_root_card.UpworkV2RootCardTests.test_new_v2_upwork_project_creates_dot_md_not_readme()`
	# @used-by :meth:`test_upwork_workflow_roundtrip_and_cold_budget.UpworkWorkflowRoundtripAndColdBudgetTests.test_01_producer_consumer_roundtrip_review_contracts_and_validator()`
	# @used-by :meth:`test_upwork_workflow_roundtrip_and_cold_budget.UpworkWorkflowRoundtripAndColdBudgetTests.test_02_recovery_exemptions_cygwin_pwsh_utf8_and_stall_circuit_denial_isolation()`
	# @used-by :meth:`test_upwork_workflow_roundtrip_and_cold_budget.UpworkWorkflowRoundtripAndColdBudgetTests.test_03_upwork_150_plus_calls_rework_round_and_probe_error_hydration_e2e()`
	# @used-by :meth:`test_w1a_narrow_flags_and_browser_slot.W1aNarrowFlagsAndBrowserSlotTests.test_03_worker_semaphore_browser_slot_is_reentrant_isolated_from_json_and_recovers_dead_pid()`
	# @used-by :meth:`test_w2_impact_recorder_and_index.W2ImpactRecorderAndIndexTests._touch_rel_configs_across_chdir()`
	# @used-by :meth:`test_w2_impact_recorder_and_index.W2ImpactRecorderAndIndexTests.test_03_test_impact_recorder_records_in_process_symbols_config_reads_and_free_tool_id()`
	# @used-by :meth:`test_w2_impact_recorder_and_index.W2ImpactRecorderAndIndexTests.test_04_test_impact_recorder_subprocess_sitecustomize_and_conftest_xdist_worker()`
	# @used-by :meth:`test_w2_impact_recorder_and_index.W2ImpactRecorderAndIndexTests.test_06_direct_callback_and_config_predicate_contracts()`
	# @used-by :meth:`test_w2_impact_recorder_and_index.W2ImpactRecorderAndIndexTests.test_08_stacked_overlays_execute_downstream_sitecustomize_once()`
	# @used-by :meth:`test_w2_impact_recorder_and_index.W2ImpactRecorderAndIndexTests.test_09_subprocess_sitecustomize_keeps_sys_modules_free_of_df_agent_tools_ast_and_pathlib()`
	# @used-by :meth:`test_w4_land_timeout_escalation.W4LandTimeoutEscalationTests.test_01_land_attempt_ledger_ring_buffer_and_timeout_signature_detection()`
	# @used-by :meth:`test_watchdog_and_timeout_gate.WatchdogAndTimeoutGateTests.test_watchdog_cli_kills_sleeping_test_and_grandchild_process_tree_on_timeout()`
	# @used-by :meth:`test_watchdog_event_typed_fail_closed.WatchdogEventTypedFailClosedTests.test_01_pretool_mutating_dispatch_and_malformed_json_fail_closed()`
	# @used-by :meth:`test_watchdog_worktree_self_repair_and_quota.WatchdogWorktreeSelfRepairAndQuotaTests.test_01_manifest_and_watchdog_defaults_raised_to_30s_and_25s()`
	# @used-by :meth:`test_watchdog_worktree_self_repair_and_quota.WatchdogWorktreeSelfRepairAndQuotaTests.test_05_stateless_install_upgrades_legacy_lazy_10s_hooks_to_30s_without_conflict()`
	# @used-by :meth:`test_wave1_worker_isolation.Wave1WorkerIsolationTests.test_02_worker_semaphore_fair_share_heartbeat_and_barrier()`
	# @used-by :meth:`test_wave2_pytest_xdist_and_single_pass_cov.Wave2PytestXdistAndSinglePassCovTests.test_02_pytest_runner_parses_durations_failed_module_and_persists_timings_file()`
	# @used-by :meth:`test_wave3_xref_and_worktree_guard.Wave3XrefAndWorktreeGuardTests.test_02_xref_stdlib_sphinx_diagnostic_in_check_and_no_silent_erasure_in_sync()`
	# @used-by :meth:`test_wave3_xref_and_worktree_guard.Wave3XrefAndWorktreeGuardTests.test_04_rules_and_docs_sync_within_rules_audit_budget()`
	# @used-by :meth:`test_wave4_tier0_arch_gates.Wave4Tier0ArchGatesTests.test_02_issue_spec_hydrator_auto_hydrates_child_and_parent_and_blocks_missing_worktree_spec()`
	# @used-by :meth:`test_worktree_flow.WorktreeFlowTests.test_exec5_documents_worktree_and_landing_only_host_mutations()`
	# @used-by :meth:`test_worktree_ignore.WorktreeIgnoreInvariantTests.test_ensure_worktree_dir_ignored_skips_exclude_edit_when_already_ignored()`
	# @used-by :meth:`test_worktree_ignore.WorktreeIgnoreInvariantTests.test_worktree_begin_adds_info_exclude_without_touching_gitignore_and_blocks_160000()`
	# @used-by :meth:`test_worktree_ignore.WorktreeIgnoreInvariantTests.test_worktree_commit_transaction_create_protects_enclosing_repo()`
	# @used-by :meth:`test_worktree_logical_budget.WorktreeLogicalBudgetTests.test_03_enforcement_passes_proposed_new_text_and_cites_consumer_first()`
	# @used-by :meth:`test_wt1_1_atomic_snapshot_and_watchdog.AtomicSnapshotAndWatchdogTests.test_01_worktree_merger_preserves_main_head_on_canary_failure()`
	# @used-by :meth:`test_wt1_1_atomic_snapshot_and_watchdog.AtomicSnapshotAndWatchdogTests.test_03_launcher_watchdog_single_10s_budget_no_lkg_spawn_on_timeout()`
	@classmethod
	def read_text(cls, repo: str | Path, args: Sequence[str], *, timeout: int=30) -> str | None:
		tup = tuple(map(str, args))
		ctx = cls.resolve_head_context(repo) if cls._ORIG_RUN is subprocess.run else None
		meta = cls.__classify_key(ctx, tup) if None is not ctx else (None, None, '', False)
		hit, cached = cls.__cache_get(meta[0]) if None is not meta[0] else (False, None)
		if hit:
			r = cached
		else:
			code, r = cls.__exec_git(repo, tup, timeout)
			cls.__store_miss(tup, meta, code, r)
		return r
	# @used-by :meth:`Df.Harness.Gate.XrefChecker.XrefChecker.has_worktree_xref_diff()`
	# @used-by :meth:`Df.Harness.Issue.ReadCache.ReadCache.__read_ref_oid()`
	# @used-by :meth:`ImmutableGitReadCache.read_head_oid()`
	# @used-by :meth:`ImmutableGitReadCache.resolve_head_context()`
	@staticmethod
	def resolve_common_dir(gdir: Path) -> Path:
		cfile = gdir / 'commondir'
		r = gdir
		if cfile.is_file():
			try:
				rel = cfile.read_text(encoding='utf-8', errors='replace').strip()
				if rel:
					cand = Path(rel)
					r = cand.resolve() if cand.is_absolute() else (gdir / cand).resolve()
			except OSError:
				r = gdir
		return r
	# @used-by :meth:`Df.Harness.Gate.XrefChecker.XrefChecker.has_worktree_xref_diff()`
	# @used-by :meth:`Df.Harness.Issue.ReadCache.ReadCache.__resolve_git_dir()`
	# @used-by :meth:`ImmutableGitReadCache.read_head_oid()`
	# @used-by :meth:`ImmutableGitReadCache.resolve_head_context()`
	@staticmethod
	def resolve_git_dir(repo: Path) -> Path | None:
		dot = repo / '.git'
		r: Path | None = None
		if dot.is_dir():
			r = dot
		elif dot.is_file():
			try:
				txt = dot.read_text(encoding='utf-8', errors='replace').strip()
				if txt.lower().startswith('gitdir:'):
					cand = Path(txt.split(':', 1)[1].strip())
					r = cand.resolve() if cand.is_absolute() else (repo / cand).resolve()
			except OSError:
				r = None
		return r
	# @used-by :meth:`ImmutableGitReadCache.read_text()`
	@classmethod
	def resolve_head_context(cls, repo: str | Path) -> tuple[Path, str, str] | None:
		resolved = Path(repo).resolve()
		gdir = cls.resolve_git_dir(resolved)
		r: tuple[Path, str, str] | None = None
		if None is not gdir:
			cdir = cls.resolve_common_dir(gdir)
			oid = cls.read_head_oid(resolved)
			shallow_sig = cls.__shallow_signature(cdir, gdir)
			if None is not shallow_sig and cls._HEX40_RE.match(oid) and (not cls.__has_history_overrides(cdir, gdir)):
				r = (cdir, oid, shallow_sig)
		return r