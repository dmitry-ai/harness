# 2026-11-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import Any
import hashlib
import json
import os
import re
from Df.Harness.Arch.FindingScopeSpecification import FindingScopeSpecification
# 2026-12-14 "Implement RepoOwnerResolver for arbitrary-depth repository owner resolution": https://github.com/dmitry-ai/harness/issues/715
from Df.Harness.Arch.RepoOwnerResolver import RepoOwnerResolver
from Df.Harness.Arch.RepoReceiptSpecification import RepoReceiptSpecification
from Df.Harness.Arch.TriggerClassifier import TriggerClassifier
# 2026-12-07 "Exclude comment-only staged diffs from target finding matches in Enforcement": https://github.com/dmitry-ai/harness/issues/570
from Df.Harness.Tdd.CommentDiff import CommentDiff
from agent_tools.shell_audit import normalize_host_path
from agent_tools.tdd.classifier import classify_code_path
from agent_tools.tdd.enforcement import _compute_edited_content, _git_head_text, _git_index_text
# 2026-11-27 "Reorganize Harness scripts into single-class Mage2Pro modules": https://github.com/dmitry-ai/harness/issues/338
class Enforcement:
	__AGG_PROD_FILES = 2
	__AGG_SLOC_DELTA = 30
	__SKIP_PARTS = frozenset({'.agents', '.git', '.venv', '__pycache__', 'build', 'dist', 'node_modules', 'out', 'target', 'venv', '\ua616', '\ua66e'})
	# 2026-11-28 "Match any approved design in Enforcement.__check_uncached_staged": https://github.com/dmitry-ai/harness/issues/449
	# 2026-12-07 "Implement parent-child DesignProxyEvaluator for commits and completion reports": https://github.com/dmitry-ai/harness/issues/576
	# @used-by :meth:`Enforcement.verify_staged()`
	@staticmethod
	def __check_uncached_staged(uncached: list[dict[str, Any]], index: dict[str, Any], roots: list[Path], repo: Path, diff_urls: list[str]) -> list[str]:
		from Df.Harness.Arch.DesignProxyEvaluator import DesignProxyEvaluator
		return DesignProxyEvaluator.verify_code_entries(uncached, index, roots, repo=repo, diff_urls=diff_urls)
	# 2026-12-01 "Scope open arch-auditor findings to owning conversation and targets": https://github.com/dmitry-ai/harness/issues/419
	# 2026-12-02 "Fix FindingScopeSpecification code_diff scoping and supersession": https://github.com/dmitry-ai/harness/issues/529
	# 2026-12-07 "Exclude comment-only staged diffs from target finding matches in Enforcement": https://github.com/dmitry-ai/harness/issues/570
	# 2026-12-14 "Complete cross-repo arch Evaluator scoping and retire BoundWorkspaceResolver": https://github.com/dmitry-ai/harness/issues/725
	# @used-by :meth:`Enforcement.verify_staged()`
	@staticmethod
	def __commit_finding_messages(index: dict[str, Any], staged_paths: list[str], conversation_id: str | None, *, repo_root: Path | None=None, use_index: bool=True) -> list[str]:
		blocking = Enforcement.blocking_findings(index)
		if not blocking:
			r: list[str] = []
		else:
			cids = Enforcement.__resolve_commit_cids(conversation_id, repo_root=repo_root)
			staged_rels = {rel for rel in (Path(raw).as_posix() for raw in staged_paths or ()) if None is repo_root or (not Enforcement.__is_comment_only_staged(repo_root, rel, use_index))}
			owners = Enforcement.__index_owners(index)
			applicable = [f for f in blocking if (any((FindingScopeSpecification.applies_to_commit(f, c, staged_rels, owners, repo_root=repo_root) for c in cids)) if cids else FindingScopeSpecification.applies_to_commit(f, None, staged_rels, owners, repo_root=repo_root))]
			r = [f"ARCH-AUDIT-GATE: Open arch-auditor finding {f.get('id')} ({f.get('severity')}) blocks commit: {f.get('description')}" for f in applicable]
		return r
	# 2026-12-14 "Complete cross-repo arch Evaluator scoping and retire BoundWorkspaceResolver": https://github.com/dmitry-ai/harness/issues/725
	# @used-by :meth:`Enforcement.__resolve_commit_cids()`
	@staticmethod
	def __can_walk_parent_db(plat: str, repo_root: Path | None) -> bool:
		if None is repo_root or (not RepoOwnerResolver.is_in_tempdir(repo_root)):
			r = True
		else:
			db_keys = {'antigravity': ('ANTIGRAVITY_APP_DATA_DIR',), 'codex': ('CODEX_HOME',), 'opencode': ('OPENCODE_DB_PATH', 'OPENCODE_DATA_DIR', 'OPENCODE_DESKTOP_TEST_ROOT', 'XDG_DATA_HOME')}.get(plat, ())
			first = next((str(v).strip() for k in db_keys if (v := os.environ.get(k)) and str(v).strip()), '')
			r = bool(first) and RepoOwnerResolver.is_in_tempdir(Path(first))
		return r
	# 2026-12-14 "Complete cross-repo arch Evaluator scoping and retire BoundWorkspaceResolver": https://github.com/dmitry-ai/harness/issues/725
	# @used-by :meth:`Enforcement.__commit_finding_messages()`
	# @used-by :meth:`test_arch_evaluator_cross_repo_and_retire_bound_resolver.ArchEvaluatorCrossRepoAndRetireBoundResolverTests.test_05b_r1_f3_f4_f5_tempdir_db_isolation_opencode_multi_ide_and_overlay_cold_roundtrip()`
	# @used-by :meth:`test_opencode_dispatch_and_git_context.OpenCodeDispatchAndGitContextTests.test_03_agent_context_detector_landing_lease_enforcement_and_review_input_env()`
	@staticmethod
	def __resolve_commit_cids(conversation_id: str | None, *, repo_root: Path | None=None) -> tuple[str, ...]:
		from Df.Harness.Issue.SessionDetector import SessionDetector
		from Df.Harness.Issue.TurnScopeResolver import TurnScopeResolver
		from Df.Harness.lib.runtime_conversations import OPENCODE_SESSION_RE
		plat, active_cid = SessionDetector(conversation_id=conversation_id).detect()
		out: list[str] = []
		if active_cid:
			out.append(active_cid)
			if OPENCODE_SESSION_RE.fullmatch(active_cid):
				plat = 'opencode'
			elif not plat:
				plat = 'codex' if os.environ.get('CODEX_HOME') else ('antigravity' if os.environ.get('ANTIGRAVITY_APP_DATA_DIR') else '')
			if plat and Enforcement.__can_walk_parent_db(plat, repo_root):
				primary = TurnScopeResolver.resolve_primary_cid(plat, active_cid)
				if primary and primary.lower() not in {c.lower() for c in out}:
					out.append(primary.lower())
		return tuple(out)
	# 2026-12-14 "Complete cross-repo arch Evaluator scoping and retire BoundWorkspaceResolver": https://github.com/dmitry-ai/harness/issues/725
	# @used-by :meth:`Enforcement.evaluate_pre_tool_use()`
	# @used-by :meth:`Enforcement.verify_staged()`
	@staticmethod
	def __with_overlay_owner_paths(repo: Path, idx_paths: list[Path]) -> list[Path]:
		r = list(idx_paths)
		if None is RepoOwnerResolver.resolve_repo_owner(repo, allow_registry_scan=False, standalone_fallback=False):
			owner = RepoOwnerResolver.resolve_repo_owner(repo, allow_registry_scan=True, standalone_fallback=False)
			if None is not owner:
				seen = {str(p).lower() for p in r}
				for idx in RepoOwnerResolver.index_paths_for_root(owner):
					if str(idx).lower() not in seen:
						seen.add(str(idx).lower())
						r.append(idx)
		return r
	# 2026-12-01 "Scope open arch-auditor findings to owning conversation and targets": https://github.com/dmitry-ai/harness/issues/419
	# 2026-12-02 "Fix FindingScopeSpecification code_diff scoping and supersession": https://github.com/dmitry-ai/harness/issues/529
	# 2026-12-05 "Allow cross-conversation code_diff remediation writes in FindingScopeSpecification": https://github.com/dmitry-ai/harness/issues/550
	# 2026-12-07 "Remove ARCH-THRASH-GATE and ThrashCircuitState circuit breaker": https://github.com/dmitry-ai/harness/issues/569
	# 2026-12-07 "Add artifact-scoped epistemic convergence ledger and non-locking remediation gate": https://github.com/dmitry-ai/harness/issues/573
	# 2026-12-07 "Implement parent-child DesignProxyEvaluator for commits and completion reports": https://github.com/dmitry-ai/harness/issues/576
	# @used-by :meth:`Enforcement.evaluate_pre_tool_use()`
	@staticmethod
	def __evaluate_write_against_index(rel: str, old_text: str | None, new_text: str, trig: dict[str, Any], index: dict[str, Any], roots: list[Path], conversation_id: str | None, *, repo_root: Path | None=None) -> str | None:
		owners = Enforcement.__index_owners(index)
		ledgers = index.get('convergence_ledgers') if isinstance(index.get('convergence_ledgers'), dict) else None
		open_f = sorted((f for f in Enforcement.blocking_findings(index) if FindingScopeSpecification.applies_to_write(f, conversation_id, rel, bool(trig['triggered']), owners, repo_root=repo_root, convergence_ledgers=ledgers)), key=lambda f: not FindingScopeSpecification.target_matches(f.get('target'), rel))
		if open_f:
			fid, desc = (open_f[0].get('id'), open_f[0].get('description'))
			r: str | None = f'ARCH-AUDIT-GATE: Open arch-auditor finding {fid} blocks editing "{rel}": {desc}. Resolve and record an approved arch-auditor verdict.'
		elif not trig['triggered']:
			r = None
		else:
			new_sha = hashlib.sha256(new_text.encode('utf-8')).hexdigest()
			mod_entry = (index.get('approved_modules') or {}).get(rel) or {}
			if mod_entry.get('sha256') == new_sha:
				r = None
			else:
				# 2026-12-08 "Implement worktree single-pass audit, factual claim verifier, and ADR precedent store": https://github.com/dmitry-ai/harness/issues/613
				r = Enforcement.__evaluate_write_with_design_or_worktree(rel, old_text, new_text, trig, index, roots, repo_root=repo_root, conversation_id=conversation_id)
		return r
	# 2026-12-08 "Implement worktree single-pass audit, factual claim verifier, and ADR precedent store": https://github.com/dmitry-ai/harness/issues/613
	# @used-by :meth:`Enforcement.__evaluate_write_against_index()`
	@staticmethod
	def __evaluate_write_with_design_or_worktree(rel: str, old_text: str | None, new_text: str, trig: dict[str, Any], index: dict[str, Any], roots: list[Path], *, repo_root: Path | None, conversation_id: str | None) -> str | None:
		from Df.Harness.Arch.DesignProxyEvaluator import DesignProxyEvaluator
		status, err = DesignProxyEvaluator.evaluate_pre_tool_write(rel, old_text, new_text, trig, index, roots, repo=repo_root, conversation_id=conversation_id)
		if 'no_governing_design' == status and None is not repo_root:
			from Df.Harness.Arch.WorktreeAuditPolicy import WorktreeAuditPolicy
			if WorktreeAuditPolicy.is_linked_worktree(repo_root):
				# 2026-12-14 "Count logical production units in WorktreeAuditPolicy and document Consumer-First": https://github.com/dmitry-ai/harness/issues/732
				ok, count = WorktreeAuditPolicy.allows_pre_tool_worktree_edit(repo_root, rel, new_text=new_text)
				r: str | None = None if ok else f'ARCH-AUDIT-GATE: Worktree single-pass edit budget exceeded ({count}/{WorktreeAuditPolicy.MAX_WORKTREE_PROD_FILES} logical production units) on "{rel}"; split into bounded child tasks following Consumer-First (Expand -> Contract): land backward-compatible consumers with default parameters before switching producers, or obtain an approved design arch-auditor receipt.'
			else:
				r = err
		else:
			r = err
		return r
	# @used-by :meth:`Enforcement.__resolve_pre_tool_target()`
	@staticmethod
	def __find_git_root(path: Path) -> Path | None:
		start = path if path.is_dir() else path.parent
		r = None
		for anc in (start, *start.parents):
			if (anc / '.git').exists():
				r = anc
				break
		return r
	# 2026-12-01 "Implement FindingScopeSpec and conversation-scoped open_findings enforcement": https://github.com/dmitry-ai/harness/issues/459
	# @used-by :meth:`Enforcement.__commit_finding_messages()`
	# @used-by :meth:`Enforcement.__evaluate_write_against_index()`
	# @used-by :meth:`Enforcement.blocking_findings()`
	@staticmethod
	def __index_owners(index: dict[str, Any]) -> dict[str, str]:
		return index.get('review_owners') or RepoReceiptSpecification.review_owners(index)
	# 2026-12-22 "Supersede deleted-worktree code_diff findings on same-issue approved receipts": https://github.com/dmitry-ai/harness/issues/829
	# @used-by :meth:`Enforcement.blocking_findings()`
	@staticmethod
	def __is_blocking_item(index: dict[str, Any], item: Any, owners: dict[str, str], waive_cls: Any) -> bool:
		from Df.Harness.Arch.SiblingSupersessionSpecification import SiblingSupersessionSpecification
		active = isinstance(item, dict) and 'open' == item.get('status') and item.get('severity') in ('significant', 'critical')
		return active and (None is waive_cls or (not waive_cls.is_waived(index, item))) and (not SiblingSupersessionSpecification.is_superseded_by_same_issue_approval(index, item, owners=owners))
	# 2026-12-07 "Exclude comment-only staged diffs from target finding matches in Enforcement": https://github.com/dmitry-ai/harness/issues/570
	# @used-by :meth:`Enforcement.__commit_finding_messages()`
	# @used-by :meth:`Enforcement.__staged_code_entries()`
	@staticmethod
	def __is_comment_only_staged(repo_root: Path, rel: str, use_index: bool) -> bool:
		head_txt = _git_head_text(repo_root, rel)
		new_txt = _git_index_text(repo_root, rel) if use_index else ((repo_root / rel).read_text(encoding='utf-8', errors='replace') if (repo_root / rel).is_file() else None)
		if None is head_txt or None is new_txt or head_txt == new_txt:
			r = False
		else:
			r = CommentDiff(rel, head_txt, new_txt).classify() in ('comment_only', 'whitespace_only')
		return r
	# @used-by :meth:`Enforcement.evaluate_pre_tool_use()`
	@staticmethod
	def __payload_conversation_id(payload: dict[str, Any]) -> str | None:
		cid = next((str(payload[key]) for key in ('conversationId', 'conversation_id', 'sessionId', 'session_id') if payload.get(key)), None)
		if None is cid and payload.get('transcriptPath'):
			m = re.search(r'(?:^|[\\/])brain[\\/]([0-9a-fA-F-]{36})[\\/]', str(payload['transcriptPath']))
			cid = m.group(1) if m else None
		return cid
	# @used-by :meth:`Enforcement.evaluate_pre_tool_use()`
	@staticmethod
	def __resolve_pre_tool_target(args: dict, payload: dict) -> tuple[Path | None, Path, str, Path | None] | None:
		raw_p = str(args.get('Path') or '').strip()
		r = None
		if raw_p:
			cwd_raw = str(payload.get('cwd') or '').strip()
			cwd = Path(cwd_raw).resolve() if cwd_raw else None
			cand = normalize_host_path(raw_p)
			target = cand.resolve() if cand.is_absolute() else ((cwd / cand).resolve() if None is not cwd else cand.resolve())
			repo = Enforcement.__find_git_root(target)
			rel = target.relative_to(repo).as_posix() if None is not repo and target.is_relative_to(repo) else target.name
			skipped = any((part in Enforcement.__SKIP_PARTS or part.lower() in Enforcement.__SKIP_PARTS for part in Path(rel).parts))
			if (not skipped) and 'production' == classify_code_path(Path(rel)):
				r = (repo, target, rel, cwd)
		return r
	# 2026-12-07 "Implement parent-child DesignProxyEvaluator for commits and completion reports": https://github.com/dmitry-ai/harness/issues/576
	# @used-by :meth:`Enforcement.__staged_code_entries()`
	@staticmethod
	def __build_staged_entry(repo: Path, rel: str, use_index: bool, clf: TriggerClassifier) -> tuple[dict[str, Any] | None, list[str]]:
		from Df.Harness.Arch.DesignProxyEvaluator import DesignProxyEvaluator
		head_txt = _git_head_text(repo, rel)
		new_txt = _git_index_text(repo, rel) if use_index else ((repo / rel).read_text(encoding='utf-8', errors='replace') if (repo / rel).is_file() else None)
		if None is new_txt:
			r: tuple[dict[str, Any] | None, list[str]] = (None, [])
		else:
			sym = TriggerClassifier.extract_symbols(new_txt, rel_path=rel)
			head_sym = TriggerClassifier.extract_symbols(head_txt, rel_path=rel) if head_txt else {'cross_imports': set()}
			# 2026-12-07 "Implement triage split and zero-subprocess regression genealogy": https://github.com/dmitry-ai/harness/issues/579
			trig = clf.classify_code_change(rel, head_txt, new_txt, repo_root=repo)
			entry = {'rel': rel, 'sha256': hashlib.sha256(new_txt.encode('utf-8')).hexdigest(), 'symbols': sym['classes'] | sym['functions'], 'head_cross_imports': head_sym['cross_imports'], 'new_cross_imports': sym['cross_imports'], 'trig': trig}
			r = (entry, DesignProxyEvaluator.extract_added_issue_urls(head_txt, new_txt))
		return r
	# 2026-12-07 "Implement parent-child DesignProxyEvaluator for commits and completion reports": https://github.com/dmitry-ai/harness/issues/576
	# 2026-12-07 "Skip comment-only staged files in Enforcement.__build_staged_entry": https://github.com/dmitry-ai/harness/issues/578
	# @used-by :meth:`Enforcement.verify_staged()`
	@staticmethod
	def __staged_code_entries(repo: Path, staged_paths: list[str], use_index: bool) -> tuple[list[dict[str, Any]], int, list[str]]:
		entries: list[dict[str, Any]] = []
		diff_urls: list[str] = []
		total_sloc = 0
		clf = TriggerClassifier()
		for raw in staged_paths or ():
			rel = Path(raw).as_posix()
			if any((part in Enforcement.__SKIP_PARTS or part.lower() in Enforcement.__SKIP_PARTS for part in Path(rel).parts)) or 'production' != classify_code_path(Path(rel)) or Enforcement.__is_comment_only_staged(repo, rel, use_index):
				continue
			entry, urls = Enforcement.__build_staged_entry(repo, rel, use_index, clf)
			if None is not entry:
				total_sloc += int(entry['trig']['added_sloc'])
				diff_urls.extend((u for u in urls if u not in diff_urls))
				entries.append(entry)
		return (entries, total_sloc, diff_urls)
	# 2026-12-14 "Implement RepoOwnerResolver for arbitrary-depth repository owner resolution": https://github.com/dmitry-ai/harness/issues/715
	# @used-by :meth:`Df.Harness.Arch.Evaluator.Evaluator.__dedupe_index_paths()`
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.__merged_index()`
	# @used-by :meth:`Df.Harness.Completion.BlockedReportScopeSpecification.BlockedReportScopeSpecification.__pivot_index_paths()`
	# @used-by :meth:`Enforcement.evaluate_pre_tool_use()`
	# @used-by :meth:`Enforcement.verify_staged()`
	# @used-by :meth:`test_cross_project_worktree_arch_index.CrossProjectWorktreeArchIndexTests.test_06_freshness_precedence_and_zero_sqlite_commit_verification()`
	# @used-by :meth:`test_cross_project_worktree_arch_index.CrossProjectWorktreeArchIndexTests.test_07_dual_repo_design_rejects_unlisted_participant_and_fresh_harness_beats_stale_client()`
	# @used-by :meth:`test_repo_owner_resolver.RepoOwnerResolverTests.test_05_enforcement_worktree_policy_fresh_dual_repo_and_hotpath_budget()`
	@staticmethod
	def arch_index_paths(repo: Path | None, cwd: Path | None) -> list[Path]:
		roots: list[Path] = []
		for base in (repo, cwd):
			if None is not base:
				res = Path(base).resolve()
				owner = RepoOwnerResolver.resolve_repo_owner(res)
				roots.extend((res, owner) if None is not owner else (res,))
		seen: set[str] = set()
		out: list[Path] = []
		for root in roots:
			for idx in RepoOwnerResolver.index_paths_for_root(root):
				key = str(idx).lower()
				if key not in seen:
					seen.add(key)
					out.append(idx)
		return out
	# 2026-12-01 "Implement FindingScopeSpec and conversation-scoped open_findings enforcement": https://github.com/dmitry-ai/harness/issues/459
	# 2026-12-08 "Implement worktree single-pass audit, factual claim verifier, and ADR precedent store": https://github.com/dmitry-ai/harness/issues/613
	# 2026-12-22 "Implement PivotSupersessionSpecification and ScopedBoundaryRulingSpecification with hash integration": https://github.com/dmitry-ai/harness/issues/822
	# @used-by :meth:`Df.Harness.Arch.DesignProxyEvaluator.DesignProxyEvaluator.__has_blocking_issue_finding()`
	# @used-by :meth:`Df.Harness.Arch.Evaluator.Evaluator.__response_receipt_violations()`
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.inspect_status()`
	# @used-by :meth:`Enforcement.__commit_finding_messages()`
	# @used-by :meth:`Enforcement.__evaluate_write_against_index()`
	# @used-by :meth:`test_arch_finding_scope.FindingScopeTests.test_blocking_findings_and_codex_session_scope()`
	# @used-by :meth:`test_arch_finding_scope.FindingScopeTests.test_blocking_findings_resolves_legacy_review_owners_from_raw_index()`
	# @used-by :meth:`test_arch_pivot_supersession_and_boundary_ruling.ArchPivotSupersessionAndBoundaryRulingTests.test_01_pivot_supersession_marks_deleted_and_reset_module_findings_non_blocking()`
	# @used-by :meth:`test_arch_pivot_supersession_and_boundary_ruling.ArchPivotSupersessionAndBoundaryRulingTests.test_04_ruling_downgrades_out_of_scope_vectors_on_r1_and_r2_but_never_waives_data_flow_or_violated_invariant()`
	# @used-by :meth:`test_arch_pivot_supersession_and_boundary_ruling.ArchPivotSupersessionAndBoundaryRulingTests.test_05_r1_isolation_pattern_gate_and_violated_persistence()`
	# @used-by :meth:`test_arch_same_issue_worktree_supersession.ArchSameIssueWorktreeSupersessionTests.test_01_deleted_worktree_code_diff_findings_superseded_by_later_same_issue_approval()`
	# @used-by :meth:`test_arch_same_issue_worktree_supersession.ArchSameIssueWorktreeSupersessionTests.test_02_live_worktree_earlier_approval_foreign_owner_and_other_issue_stay_blocking()`
	# @used-by :meth:`test_arch_worktree_claims_and_adr_precedents.ArchWorktreeClaimsAndAdrPrecedentsTests.test_04b_post_round2_normative_escalation_and_adr_unblock_lifecycle()`
	# @used-by :meth:`test_convergence_sibling_supersession_and_not_planned.ConvergenceSiblingAndNotPlannedTests.test_03_not_planned_preflight_blocks_worktree_and_enforces_cap()`
	@staticmethod
	def blocking_findings(index: dict[str, Any], *, target: str | None=None, conversation_id: str | None=None) -> list[dict[str, Any]]:
		owners = Enforcement.__index_owners(index)
		waive_cls = None
		if index.get('accepted_adr_precedents') or index.get('scoped_boundary_rulings'):
			from Df.Harness.Arch.ScopedBoundaryRulingSpecification import ScopedBoundaryRulingSpecification
			waive_cls = ScopedBoundaryRulingSpecification
		out: list[dict[str, Any]] = []
		for item in index.get('open_findings') or ():
			if not Enforcement.__is_blocking_item(index, item, owners, waive_cls):
				continue
			if (None is target or item.get('target') == target or (not item.get('target'))) and (None is conversation_id or FindingScopeSpecification.applies_to_response(item, conversation_id, owners)):
				out.append(item)
		return out
	# @used-by :func:`agent_tools.arch.enforcement.evaluate_pre_tool_use_arch_audit()`
	# @used-by :meth:`test_arch_design_proxy.ArchDesignProxyTests.test_02_pre_tool_strict_diff_precedence_and_zero_subprocess_guard()`
	# @used-by :meth:`test_arch_design_proxy.ArchDesignProxyTests.test_05_legacy_package_fallback_avoids_full_repo_manifest_build()`
	# @used-by :meth:`test_arch_design_proxy.ArchDesignProxyTests.test_06_declared_functional_lib_module_passes_while_class_pattern_washing_stays_blocked()`
	# @used-by :meth:`test_arch_epistemic_convergence.EpistemicConvergenceTests.test_05_code_diff_red_test_unblock_and_rotation_cap()`
	# @used-by :meth:`test_arch_finding_scope.FindingScopeTests.test_blocking_findings_and_codex_session_scope()`
	# @used-by :meth:`test_arch_finding_scope.FindingScopeTests.test_code_diff_owner_write_remediation_and_disjoint_worktree_commits()`
	# @used-by :meth:`test_arch_finding_scope.FindingScopeTests.test_pre_tool_use_scopes_findings_by_conversation_and_target()`
	# @used-by :meth:`test_arch_finding_supersession.FindingSupersessionTests.test_code_diff_ambiguous_basename_zero_files_and_suffixes()`
	# @used-by :meth:`test_arch_finding_supersession.FindingSupersessionTests.test_code_diff_case_insensitive_module_matching_and_basename_coverage()`
	# @used-by :meth:`test_arch_finding_supersession.FindingSupersessionTests.test_code_diff_dotfile_entrypoints_and_dockerfile_match_code_classifier()`
	# @used-by :meth:`test_arch_finding_supersession.FindingSupersessionTests.test_code_diff_full_lifecycle_through_pretool_commit_and_stop_gate()`
	# @used-by :meth:`test_arch_finding_supersession.FindingSupersessionTests.test_code_diff_null_issue_and_slash_target_supersession()`
	# @used-by :meth:`test_arch_finding_supersession.FindingSupersessionTests.test_code_diff_partial_subset_and_same_issue_worktree_isolation()`
	# @used-by :meth:`test_arch_worktree_claims_and_adr_precedents.ArchWorktreeClaimsAndAdrPrecedentsTests.test_02a_worktree_policy_cap_and_staged_commit_guard()`
	# @used-by :meth:`test_arch_worktree_claims_and_adr_precedents.ArchWorktreeClaimsAndAdrPrecedentsTests.test_02b_worktree_policy_never_shadows_design_and_tracks_post_allow()`
	# @used-by :meth:`test_cross_project_worktree_arch_index.CrossProjectWorktreeArchIndexTests.test_03_pre_tool_use_cwd_cross_repo_scoping_and_isolation()`
	# @used-by :meth:`test_cross_project_worktree_arch_index.CrossProjectWorktreeArchIndexTests.test_05_dual_repo_design_proxy_roundtrip_dedup_and_cwd_unwrap()`
	# @used-by :meth:`test_cross_repo_arch_audit.CrossRepoArchAuditTests.test_pre_tool_use_and_verify_staged_scope_receipts_and_findings_by_slug()`
	# @used-by :meth:`test_cross_repo_arch_audit.CrossRepoArchAuditTests.test_pre_tool_use_isolates_foreign_cwd_and_null_issue_receipts()`
	# @used-by :meth:`test_df_harness_s11_wave2e_arch.DfHarnessArchWave2eTests.test_enforcement_preserves_gates_and_395_participants()`
	# @used-by :meth:`test_triage_split_and_regression_genealogy.TriageSplitAndRegressionGenealogyTests.test_04_labels_defect_only_genealogy_and_zero_subprocess_sibling_clustering()`
	# @used-by :meth:`test_worktree_logical_budget.WorktreeLogicalBudgetTests.test_03_enforcement_passes_proposed_new_text_and_cites_consumer_first()`
	@staticmethod
	def evaluate_pre_tool_use(name: str, args: dict, payload: dict) -> str | None:
		r: str | None = None
		resolved = Enforcement.__resolve_pre_tool_target(args, payload) if name in ('write_file', 'edit_file') else None
		if None is not resolved:
			repo, target, rel, cwd = resolved
			# 2026-11-28 "Recognize cross-repo approved arch-auditor receipts in Enforcement.verify_staged": https://github.com/dmitry-ai/harness/issues/467
			# 2026-12-14 "Complete cross-repo arch Evaluator scoping and retire BoundWorkspaceResolver": https://github.com/dmitry-ai/harness/issues/725
			idx_paths = Enforcement.__with_overlay_owner_paths(repo, Enforcement.arch_index_paths(repo, None)) if None is not repo else Enforcement.arch_index_paths(None, cwd)
			if Enforcement.is_arch_governed(repo, cwd, payload, idx_paths):
				old_text, new_text, _, _ = _compute_edited_content(name, args, target)
				if None is not new_text:
					# 2026-12-07 "Implement triage split and zero-subprocess regression genealogy": https://github.com/dmitry-ai/harness/issues/579
					trig = TriggerClassifier().classify_code_change(rel, old_text, new_text, repo_root=repo, workspace_root=cwd)
					# 2026-12-13 "Resolve bound workspace arch-reviews index for cross-project commits": https://github.com/dmitry-ai/harness/issues/706
					index, roots = RepoReceiptSpecification().load_scoped_index(repo, idx_paths, extra_cross_roots=(cwd,) if None is not cwd and None is not repo else ())
					# 2026-12-01 "Scope open arch-auditor findings to owning conversation and targets": https://github.com/dmitry-ai/harness/issues/419
					# 2026-12-02 "Fix FindingScopeSpecification code_diff scoping and supersession": https://github.com/dmitry-ai/harness/issues/529
					# 2026-12-07 "Implement parent-child DesignProxyEvaluator for commits and completion reports": https://github.com/dmitry-ai/harness/issues/576
					r = Enforcement.__evaluate_write_against_index(rel, old_text, new_text, trig, index, roots, Enforcement.__payload_conversation_id(payload), repo_root=repo)
		return r
	# @used-by :meth:`Df.Harness.Arch.Evaluator.Evaluator.__response_receipt_violations()`
	# @used-by :meth:`Enforcement.evaluate_pre_tool_use()`
	# @used-by :meth:`Enforcement.verify_staged()`
	# @used-by :meth:`test_df_harness_s11_wave2e_arch.DfHarnessArchWave2eTests.test_enforcement_preserves_gates_and_395_participants()`
	@staticmethod
	def is_arch_governed(repo: Path | None, cwd: Path | None, payload: dict[str, Any], idx_paths: list[Path], *, strict: bool=False) -> bool:
		base = repo or cwd
		has_idx = any((p.is_file() for p in idx_paths))
		has_rule = False
		for cand in (repo, cwd):
			if None is not cand and ((cand / 'rules/12-architecture.md').is_file() or (cand / '\u2c0f/\u227b/\u2655/\u26ef/rules/12-architecture.md').is_file()):
				has_rule = True
				break
		return bool(strict or payload.get('enforce_arch_audit') or has_idx or has_rule or (None is not base and (not RepoOwnerResolver.is_in_tempdir(base))))
	# 2026-12-01 "Scope open arch-auditor findings to owning conversation and targets": https://github.com/dmitry-ai/harness/issues/419
	# @used-by :meth:`Df.Harness.Arch.Evaluator.Evaluator.__response_receipt_violations()`
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.__merged_index()`
	# @used-by :meth:`test_arch_worktree_claims_and_adr_precedents.ArchWorktreeClaimsAndAdrPrecedentsTests.test_03_unified_worktree_code_diff_with_spec_runs_full_design_invariants_and_satisfies_proxy()`
	# @used-by :meth:`test_repo_owner_resolver.RepoOwnerResolverTests.test_05_enforcement_worktree_policy_fresh_dual_repo_and_hotpath_budget()`
	@staticmethod
	def load_merged_index(idx_paths: list[Path]) -> tuple[dict[str, Any], list[Path]]:
		# 2026-12-08 "Implement worktree single-pass audit, factual claim verifier, and ADR precedent store": https://github.com/dmitry-ai/harness/issues/613
		# 2026-12-14 "Complete cross-repo arch Evaluator scoping and retire BoundWorkspaceResolver": https://github.com/dmitry-ai/harness/issues/725
		from Df.Harness.lib.path_template import dfh_is_linked
		# 2026-12-22 "Implement PivotSupersessionSpecification and ScopedBoundaryRulingSpecification with hash integration": https://github.com/dmitry-ai/harness/issues/822
		merged: dict[str, Any] = {'accepted_adr_precedents': {}, 'approved_modules': {}, 'approved_subjects': {}, 'open_findings': [], 'review_owners': {}, 'scoped_boundary_rulings': {}}
		roots: list[Path] = []
		for idx_p in idx_paths:
			if dfh_is_linked(idx_p) or (not idx_p.is_file()):
				continue
			try:
				data = json.loads(idx_p.read_text(encoding='utf-8'))
			except (OSError, ValueError):
				continue
			if not isinstance(data, dict):
				continue
			# 2026-12-14 "Implement RepoOwnerResolver for arbitrary-depth repository owner resolution": https://github.com/dmitry-ai/harness/issues/715
			roots.append(RepoOwnerResolver.root_from_index_path(idx_p))
			for key in ('accepted_adr_precedents', 'approved_modules', 'approved_subjects', 'scoped_boundary_rulings'):
				merged[key].update(data.get(key) or {})
			merged['open_findings'].extend(data.get('open_findings') or ())
			merged['review_owners'].update(RepoReceiptSpecification.review_owners(data))
		return (merged, roots)
	# 2026-12-01 "Scope open arch-auditor findings to owning conversation and targets": https://github.com/dmitry-ai/harness/issues/419
	# @used-by :func:`agent_tools.arch.enforcement.verify_staged_arch_audit()`
	# @used-by :meth:`test_arch_design_proxy.ArchDesignProxyTests.test_01_child_issue_proxy_approves_compliant_commit_and_blocks_undeclared_edges_and_cross_issue_leaks()`
	# @used-by :meth:`test_arch_design_proxy.ArchDesignProxyTests.test_04_comment_only_xref_updates_do_not_trigger_design_proxy_mismatch()`
	# @used-by :meth:`test_arch_evaluator_cross_repo_and_retire_bound_resolver.ArchEvaluatorCrossRepoAndRetireBoundResolverTests.test_03_enforcement_empty_env_zero_sqlite_source_metadata_and_child_parent_chain()`
	# @used-by :meth:`test_arch_evaluator_cross_repo_and_retire_bound_resolver.ArchEvaluatorCrossRepoAndRetireBoundResolverTests.test_05b_r1_f3_f4_f5_tempdir_db_isolation_opencode_multi_ide_and_overlay_cold_roundtrip()`
	# @used-by :meth:`test_arch_finding_scope.FindingScopeTests.test_blocking_findings_and_codex_session_scope()`
	# @used-by :meth:`test_arch_finding_scope.FindingScopeTests.test_code_diff_owner_write_remediation_and_disjoint_worktree_commits()`
	# @used-by :meth:`test_arch_finding_scope.FindingScopeTests.test_verify_staged_excludes_comment_only_diffs_from_foreign_design_findings()`
	# @used-by :meth:`test_arch_finding_scope.FindingScopeTests.test_verify_staged_scopes_findings_by_conversation_and_staged_target()`
	# @used-by :meth:`test_arch_finding_supersession.FindingSupersessionTests.test_code_diff_full_lifecycle_through_pretool_commit_and_stop_gate()`
	# @used-by :meth:`test_arch_worktree_claims_and_adr_precedents.ArchWorktreeClaimsAndAdrPrecedentsTests.test_02a_worktree_policy_cap_and_staged_commit_guard()`
	# @used-by :meth:`test_convergence_unlimited_rounds.ConvergenceUnlimitedRoundsTests.test_03_cross_layer_gates_fail_closed_through_round3_and_clear_on_round4()`
	# @used-by :meth:`test_cross_project_worktree_arch_index.CrossProjectWorktreeArchIndexTests.test_01_antigravity_cross_project_worktree_commit_uses_bound_workspace_receipt()`
	# @used-by :meth:`test_cross_project_worktree_arch_index.CrossProjectWorktreeArchIndexTests.test_02_codex_and_opencode_bound_workspace_resolution_and_handoff()`
	# @used-by :meth:`test_cross_project_worktree_arch_index.CrossProjectWorktreeArchIndexTests.test_04_tempdir_isolation_blocks_host_cross_root_leakage()`
	# @used-by :meth:`test_cross_project_worktree_arch_index.CrossProjectWorktreeArchIndexTests.test_05_dual_repo_design_proxy_roundtrip_dedup_and_cwd_unwrap()`
	# @used-by :meth:`test_cross_project_worktree_arch_index.CrossProjectWorktreeArchIndexTests.test_06_freshness_precedence_and_zero_sqlite_commit_verification()`
	# @used-by :meth:`test_cross_project_worktree_arch_index.CrossProjectWorktreeArchIndexTests.test_07_dual_repo_design_rejects_unlisted_participant_and_fresh_harness_beats_stale_client()`
	# @used-by :meth:`test_cross_repo_arch_audit.CrossRepoArchAuditTests.test_pre_tool_use_and_verify_staged_scope_receipts_and_findings_by_slug()`
	# @used-by :meth:`test_cross_repo_arch_audit.CrossRepoArchAuditTests.test_pre_tool_use_isolates_foreign_cwd_and_null_issue_receipts()`
	# @used-by :meth:`test_df_harness_s11_wave2e_arch.DfHarnessArchWave2eTests.test_enforcement_preserves_gates_and_395_participants()`
	def verify_staged(self, repo_root: Path, staged_paths: list[str], *, use_index: bool=True, strict: bool=False, conversation_id: str | None=None) -> list[str]:
		repo = Path(repo_root).resolve()
		# 2026-12-14 "Complete cross-repo arch Evaluator scoping and retire BoundWorkspaceResolver": https://github.com/dmitry-ai/harness/issues/725
		idx_paths = Enforcement.__with_overlay_owner_paths(repo, Enforcement.arch_index_paths(repo, None))
		r: list[str] = []
		if Enforcement.is_arch_governed(repo, None, {}, idx_paths, strict=strict):
			# 2026-11-28 "Recognize cross-repo approved arch-auditor receipts in Enforcement.verify_staged": https://github.com/dmitry-ai/harness/issues/467
			# 2026-12-02 "Fix FindingScopeSpecification code_diff scoping and supersession": https://github.com/dmitry-ai/harness/issues/529
			# 2026-12-13 "Resolve bound workspace arch-reviews index for cross-project commits": https://github.com/dmitry-ai/harness/issues/706
			# 2026-12-14 "Complete cross-repo arch Evaluator scoping and retire BoundWorkspaceResolver": https://github.com/dmitry-ai/harness/issues/725
			index, roots = RepoReceiptSpecification().load_scoped_index(repo, idx_paths)
			# 2026-12-07 "Exclude comment-only staged diffs from target finding matches in Enforcement": https://github.com/dmitry-ai/harness/issues/570
			# 2026-12-07 "Implement parent-child DesignProxyEvaluator for commits and completion reports": https://github.com/dmitry-ai/harness/issues/576
			r.extend(Enforcement.__commit_finding_messages(index, staged_paths, conversation_id, repo_root=repo, use_index=use_index))
			entries, total_sloc, diff_urls = Enforcement.__staged_code_entries(repo, staged_paths, use_index)
			agg_triggered = Enforcement.__AGG_PROD_FILES <= len(entries) or Enforcement.__AGG_SLOC_DELTA <= total_sloc
			triggered = [e for e in entries if e['trig']['triggered'] or agg_triggered]
			if triggered and (not r):
				approved_mods = index.get('approved_modules') or {}
				uncached = [e for e in triggered if (approved_mods.get(e['rel']) or {}).get('sha256') != e['sha256']]
				if uncached:
					r.extend(Enforcement.__check_uncached_staged(uncached, index, roots, repo, diff_urls))
		return r
