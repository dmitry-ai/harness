# 2026-12-14 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-14 "Implement single-pass ProblemBlockTargetResolver with section-scoped AST subtraction": https://github.com/dmitry-ai/harness/issues/721
from __future__ import annotations
from collections import Counter
from collections.abc import Collection, Mapping
from pathlib import Path
from typing import Any
from Df.Harness.Git.RepoGate import RepoGate
from Df.Harness.Grounding.HeadingNode import HeadingNode
from Df.Harness.Grounding.HeadingNumberingSpecification import HeadingNumberingSpecification
from Df.Harness.Grounding.HeadingTreeParser import HeadingTreeParser
from Df.Harness.Grounding.MixedTurnProblemSchema import MixedTurnProblemSchema
from Df.Harness.Grounding.StandaloneProblemSchema import StandaloneProblemSchema
from Df.Harness.Issue.DiagnosticRepoScopeSpecification import DiagnosticRepoScopeSpecification
from Df.Harness.Issue.RepoLocator import V2_CODE_RELS
# 2026-12-14 "Enforce HypothesisCoverageSpec traceability and multi-issue problem metadata": https://github.com/dmitry-ai/harness/issues/455
from Df.Harness.lib.problem_issue_urls import dfh_extract_metadata_issue_urls, dfh_parse_github_issue_url
import json
import re
class ProblemBlockTargetResolver:
	EXTERNAL_OR_HOST = 'EXTERNAL_OR_HOST'
	UNRESOLVED_LEGACY = 'UNRESOLVED_LEGACY'
	WORKSPACE_REPO = 'WORKSPACE_REPO'
	__ABS_PATH_PREFIX_RE = re.compile(r'^(?:[A-Za-z]:[/\\]|/)')
	__EXACT_SLUG_RE = re.compile(r'^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$')
	# @used-by :meth:`Df.Harness.Issue.TurnAuditor.TurnAuditor.__check_diagnostic_audit_filing()`
	# @used-by :meth:`test_command_hygiene_and_oneline_clean_tracks.CommandHygieneAndOnelineCleanTracksTests.test_06_r1_consumer_roundtrip_evaluator_blocked_report_resolver_replay_and_fenced_json_hygiene()`
	# @used-by :meth:`test_hypothesis_coverage_and_multi_issue.HypothesisCoverageAndMultiIssueTests.test_07_r2_mode_consistency_numeric_tier2_multirepo_and_null_guard()`
	# @used-by :meth:`test_hypothesis_coverage_and_multi_issue.HypothesisCoverageAndMultiIssueTests.test_08_code_r1_f1_to_f4_bold_cyrillic_url_norm_unverified_pair_and_acyclic_lib()`
	# @used-by :meth:`test_noncode_audit_false_positives.NonCodeAuditFalsePositivesTests.test_diagnostic_repo_scope_isolates_shared_leaf_names_and_non_meta_json()`
	# @used-by :meth:`test_noncode_audit_false_positives.NonCodeAuditFalsePositivesTests.test_diagnostic_repo_scope_matches_subdir_worktree_and_v2_root_source_paths()`
	# @used-by :meth:`test_noncode_audit_false_positives.NonCodeAuditFalsePositivesTests.test_diagnostic_repo_scope_reuses_canonical_doc5_ast_and_fences()`
	# @used-by :meth:`test_problem_block_target_resolver.ProblemBlockTargetResolverTests.test_01_case_a_single_repo_external_and_host_os_doc5_blocks()`
	# @used-by :meth:`test_problem_block_target_resolver.ProblemBlockTargetResolverTests.test_02_case_b_multirepo_bare_py_subtraction_and_hidden_part1_catch()`
	# @used-by :meth:`test_problem_block_target_resolver.ProblemBlockTargetResolverTests.test_04_unresolved_legacy_retention_exact_owner_repo_and_single_ast_parse()`
	# @used-by :meth:`test_problem_block_target_resolver.ProblemBlockTargetResolverTests.test_05_standalone_nested_and_flat_doc5_ast_subtraction()`
	# @used-by :meth:`test_problem_block_target_resolver.ProblemBlockTargetResolverTests.test_06_r1_f1_multirepo_code_container_anti_hijack_and_path_to_name_fallthrough()`
	# @used-by :meth:`test_problem_block_target_resolver.ProblemBlockTargetResolverTests.test_07_r1_f2_f3_f4_worktree_touched_normalization_legacy_description_and_acyclic_spec()`
	def __init__(self, response: str, workspace_repos: Mapping[Path, str], *, ws_root: Path | None=None) -> None:
		self.__resp = response or ''
		self.__ws_repos = {Path(k).resolve(): str(v or '').strip() for k, v in workspace_repos.items()}
		self.__slug_to_repo = {v.lower(): k for k, v in self.__ws_repos.items() if v}
		self.__ws_root = Path(ws_root).resolve() if None is not ws_root else None
	# 2026-12-14 "Enforce HypothesisCoverageSpec traceability and multi-issue problem metadata": https://github.com/dmitry-ai/harness/issues/455
	# @used-by :meth:`ProblemBlockTargetResolver.__record_block()`
	def __classify_block(self, blk: Mapping[str, Any]) -> tuple[str, tuple[Path, ...]]:
		meta = self.__first_meta_dict(blk)
		if None is meta:
			r: tuple[str, tuple[Path, ...]] = (self.UNRESOLVED_LEGACY, ())
		else:
			issue_res = self.__classify_issue_urls(dfh_extract_metadata_issue_urls(meta))
			if None is not issue_res:
				r = issue_res
			else:
				st, hit = self.__classify_source_project(meta.get('Source Project'))
				r = (st, (hit,) if None is not hit else ())
		return r
	# 2026-12-14 "Enforce HypothesisCoverageSpec traceability and multi-issue problem metadata": https://github.com/dmitry-ai/harness/issues/455
	# @used-by :meth:`ProblemBlockTargetResolver.__classify_block()`
	def __classify_issue_urls(self, urls: list[str]) -> tuple[str, tuple[Path, ...]] | None:
		ws_hits: list[Path] = []
		any_parsed = False
		for raw_url in urls:
			parsed = dfh_parse_github_issue_url(raw_url)
			if None is not parsed:
				any_parsed = True
				hit = self.__slug_to_repo.get(parsed[0].lower())
				if None is not hit and hit not in ws_hits:
					ws_hits.append(hit)
		if ws_hits:
			r: tuple[str, tuple[Path, ...]] | None = (self.WORKSPACE_REPO, tuple(ws_hits))
		elif any_parsed:
			r = (self.EXTERNAL_OR_HOST, ())
		else:
			r = None
		return r
	# 2026-12-14 "Implement single-pass ProblemBlockTargetResolver with section-scoped AST subtraction": https://github.com/dmitry-ai/harness/issues/721
	# @used-by :meth:`ProblemBlockTargetResolver.__classify_block()`
	def __classify_source_project(self, sp: Any) -> tuple[str, Path | None]:
		r: tuple[str, Path | None] = (self.UNRESOLVED_LEGACY, None)
		if isinstance(sp, Mapping):
			sp_path = str(sp.get('Path') or '').strip()
			resolved_by_path = False
			if sp_path:
				hit, is_explicit = self.__match_source_path(sp_path)
				if None is not hit:
					r, resolved_by_path = ((self.WORKSPACE_REPO, hit), True)
				elif is_explicit:
					r, resolved_by_path = ((self.EXTERNAL_OR_HOST, None), True)
			if not resolved_by_path:
				sp_name = str(sp.get('Name') or '').strip()
				if sp_name and None is not self.__EXACT_SLUG_RE.fullmatch(sp_name):
					hit_n = self.__slug_to_repo.get(sp_name.lower())
					r = (self.WORKSPACE_REPO, hit_n) if None is not hit_n else (self.EXTERNAL_OR_HOST, None)
		return r
	# @used-by :meth:`ProblemBlockTargetResolver.resolve()`
	@classmethod
	def __extract_blocks(cls, roots: list[HeadingNode]) -> list[tuple[dict[str, Any], tuple[HeadingNode, ...]]]:
		return cls.__extract_mixed_blocks(roots) if MixedTurnProblemSchema.has_mixed_sections(roots) else cls.__extract_standalone_blocks(roots)
	# 2026-12-14 "Implement single-pass ProblemBlockTargetResolver with section-scoped AST subtraction": https://github.com/dmitry-ai/harness/issues/721
	# @used-by :meth:`ProblemBlockTargetResolver.__first_meta_dict()`
	@staticmethod
	def __extract_json_fences(body: str) -> list[str]:
		out: list[str] = []
		ch, width, buf = ('', 0, [])
		for line in (body or '').splitlines():
			if not ch:
				m = re.match(r'^ {0,3}(`{3,}|~{3,})[ \t]*json\b(.*)$', line, re.I)
				if None is not m and ('~' == m.group(1)[0] or '`' not in m.group(2)):
					ch, width, buf = (m.group(1)[0], len(m.group(1)), [])
			elif re.match(rf'^ {{0,3}}{re.escape(ch)}{{{width},}}[ \t]*$', line):
				out.append('\n'.join(buf))
				ch, width, buf = ('', 0, [])
			else:
				buf.append(line)
		return out
	# 2026-12-21 "Implement conditional one-line clean companion tracks and Command-Line Hygiene audit": https://github.com/dmitry-ai/harness/issues/808
	# @used-by :meth:`ProblemBlockTargetResolver.__extract_blocks()`
	@staticmethod
	def __extract_mixed_blocks(roots: list[HeadingNode]) -> list[tuple[dict[str, Any], tuple[HeadingNode, ...]]]:
		nm = MixedTurnProblemSchema(roots).extract_node_map()
		p2 = next((n for n in roots if 1 == n.level and 2 == HeadingNumberingSpecification.classify_part_heading(n.title)), None)
		children = p2.children if None is not p2 else ()
		return [(blk, (ch,)) for ch in children if 2 == ch.level and None is not (blk := nm['block_by_node'].get(id(ch))) and 0 in (blk.get('sections') or {})]
	# @used-by :meth:`ProblemBlockTargetResolver.__extract_blocks()`
	@staticmethod
	def __extract_standalone_blocks(roots: list[HeadingNode]) -> list[tuple[dict[str, Any], tuple[HeadingNode, ...]]]:
		nm = StandaloneProblemSchema(roots).extract_node_map()
		grouped: dict[int, tuple[dict[str, Any], list[HeadingNode]]] = {}
		for n in roots:
			blk = nm['block_by_node'].get(id(n)) if 1 == n.level else None
			if None is not blk and 0 in (blk.get('sections') or {}):
				grouped.setdefault(id(blk), (blk, []))[1].append(n)
		return [(blk, tuple(nodes)) for blk, nodes in grouped.values()]
	# @used-by :meth:`ProblemBlockTargetResolver.__classify_block()`
	@classmethod
	def __first_meta_dict(cls, blk: Mapping[str, Any]) -> dict[str, Any] | None:
		r: dict[str, Any] | None = None
		sec0 = (blk.get('sections') or {}).get(0)
		if None is not sec0:
			for raw_json in cls.__extract_json_fences(sec0[1]):
				try:
					obj = json.loads(raw_json)
				except ValueError:
					continue
				if isinstance(obj, dict) and ('Issue' in obj or 'Source Project' in obj):
					r = obj
					break
		return r
	# @used-by :meth:`ProblemBlockTargetResolver.__match_source_path()`
	def __is_workspace_ancestor(self, cand: Path) -> bool:
		try:
			sp_res = cand.resolve()
			r = (None is not self.__ws_root and self.__ws_root.is_relative_to(sp_res)) or any((repo.is_relative_to(sp_res) for repo in self.__ws_repos))
		except OSError:
			r = False
		return r
	# 2026-12-14 "Implement single-pass ProblemBlockTargetResolver with section-scoped AST subtraction": https://github.com/dmitry-ai/harness/issues/721
	# @used-by :meth:`ProblemBlockTargetResolver.__match_source_path()`
	def __match_direct_or_v2(self, cand: Path) -> Path | None:
		r: Path | None = None
		try:
			sp_res = cand.resolve()
			if sp_res in self.__ws_repos:
				r = sp_res
			else:
				enclosed = [repo for repo in self.__ws_repos if repo.is_relative_to(sp_res)]
				if 1 == len(enclosed) and any(((sp_res / rel).resolve() == enclosed[0] for rel in ('code', *V2_CODE_RELS))):
					r = enclosed[0]
		except OSError:
			r = None
		return r
	# @used-by :meth:`ProblemBlockTargetResolver.__classify_source_project()`
	def __match_source_path(self, raw_p: str) -> tuple[Path | None, bool]:
		from Df.Harness.Gate.RepoLinkResolver import RepoLinkResolver
		cleaned = raw_p.rstrip('.,;:')
		is_abs = None is not self.__ABS_PATH_PREFIX_RE.match(cleaned)
		cand = Path(cleaned) if is_abs or None is self.__ws_root else (self.__ws_root / cleaned)
		enc_repo, enc_slug = RepoLinkResolver.enclosing_github_repo(cand)
		hit: Path | None = None
		if None is not enc_repo and enc_repo in self.__ws_repos:
			hit = enc_repo
		elif enc_slug and enc_slug.lower() in self.__slug_to_repo:
			hit = self.__slug_to_repo[enc_slug.lower()]
		elif is_abs or cand.exists():
			hit = self.__match_direct_or_v2(cand)
		is_explicit = (is_abs or None is not enc_repo) and (not self.__is_workspace_ancestor(cand))
		return (hit, is_explicit)
	# @used-by :meth:`ProblemBlockTargetResolver.__match_unstructured_repos()`
	def __basename_context(self, pairs: list[tuple[list[Path], str, bool]]) -> tuple[dict[Path, set[str]], frozenset[str] | set[str]]:
		need = any((bool(cands) and DiagnosticRepoScopeSpecification.has_bare_py_candidate(txt) for cands, txt, _ in pairs))
		base_map = {r: DiagnosticRepoScopeSpecification.repo_py_basenames(r) for r in self.__ws_repos} if need else {}
		ambig = {fn for fn, cnt in Counter((fn for names in base_map.values() for fn in names)).items() if 2 <= cnt} if need and 2 <= len(self.__ws_repos) else frozenset()
		return (base_map, ambig)
	# 2026-12-14 "Implement single-pass ProblemBlockTargetResolver with section-scoped AST subtraction": https://github.com/dmitry-ai/harness/issues/721
	# @used-by :meth:`ProblemBlockTargetResolver.audit_target_repos()`
	def __match_unstructured_repos(self, pairs: list[tuple[list[Path], str, bool]]) -> set[Path]:
		base_map, ambig = self.__basename_context(pairs)
		hits: set[Path] = set()
		for cands, txt, req_markers in pairs:
			for r in cands:
				if r not in hits and DiagnosticRepoScopeSpecification(r, self.__ws_repos[r], ws_root=self.__ws_root).is_satisfied_by(txt, ambiguous_py_basenames=ambig, py_basenames=base_map.get(r), require_marker_sections=req_markers):
					hits.add(r)
		return hits
	# @used-by :meth:`ProblemBlockTargetResolver.resolve()`
	@staticmethod
	def __node_line_span(node: HeadingNode, all_nodes: list[HeadingNode], idx_map: dict[int, int], total_lines: int) -> tuple[int, int]:
		start = max(0, node.line_no - 1)
		end = total_lines
		pos = idx_map.get(id(node), -1)
		if 0 <= pos:
			for nxt in all_nodes[pos + 1:]:
				if nxt.level <= node.level:
					end = max(start, nxt.line_no - 1)
					break
		return (start, end)
	# 2026-12-14 "Implement single-pass ProblemBlockTargetResolver with section-scoped AST subtraction": https://github.com/dmitry-ai/harness/issues/721
	# @used-by :meth:`ProblemBlockTargetResolver.audit_target_repos()`
	def __normalize_touched_repos(self, touched_repos: Collection[Path]) -> set[Path]:
		from Df.Harness.Gate.RepoLinkResolver import RepoLinkResolver
		out: set[Path] = set()
		for raw in touched_repos:
			p = Path(raw).resolve()
			out.add(p)
			m_repo = RepoGate(p).main_repo()
			if None is not m_repo:
				out.add(m_repo.resolve())
			_, slug = RepoLinkResolver.enclosing_github_repo(p)
			if slug and slug.lower() in self.__slug_to_repo:
				out.add(self.__slug_to_repo[slug.lower()])
		return out
	# 2026-12-14 "Enforce HypothesisCoverageSpec traceability and multi-issue problem metadata": https://github.com/dmitry-ai/harness/issues/455
	# @used-by :meth:`ProblemBlockTargetResolver.resolve()`
	def __record_block(self, blk: Mapping[str, Any], spans: list[tuple[int, int]], lines: list[str], acc: dict[str, Any]) -> None:
		status, repos = self.__classify_block(blk)
		acc['blocks'].append({'header': str(blk.get('header') or ''), 'repo': repos[0] if repos else None, 'repos': list(repos), 'spans': spans, 'status': status})
		for st, en in spans:
			acc['all_lines'].update(range(st, en))
			if self.UNRESOLVED_LEGACY != status:
				acc['resolved_lines'].update(range(st, en))
		if self.WORKSPACE_REPO == status and repos:
			acc['explicit'].update(repos)
		elif self.UNRESOLVED_LEGACY == status:
			acc['legacy'].append('\n'.join((ln for st, en in spans for ln in lines[st:en])))
	# 2026-12-14 "Implement single-pass ProblemBlockTargetResolver with section-scoped AST subtraction": https://github.com/dmitry-ai/harness/issues/721
	# @used-by :meth:`Df.Harness.Issue.TurnAuditor.TurnAuditor.__check_diagnostic_audit_filing()`
	# @used-by :meth:`test_problem_block_target_resolver.ProblemBlockTargetResolverTests.test_01_case_a_single_repo_external_and_host_os_doc5_blocks()`
	# @used-by :meth:`test_problem_block_target_resolver.ProblemBlockTargetResolverTests.test_02_case_b_multirepo_bare_py_subtraction_and_hidden_part1_catch()`
	# @used-by :meth:`test_problem_block_target_resolver.ProblemBlockTargetResolverTests.test_06_r1_f1_multirepo_code_container_anti_hijack_and_path_to_name_fallthrough()`
	# @used-by :meth:`test_problem_block_target_resolver.ProblemBlockTargetResolverTests.test_07_r1_f2_f3_f4_worktree_touched_normalization_legacy_description_and_acyclic_spec()`
	def audit_target_repos(self, *, touched_repos: Collection[Path]=()) -> list[Path]:
		res = self.resolve()
		implicated = set(res['explicit_workspace_repos'])
		non_doc5 = res['non_doc5_remainder'] if DiagnosticRepoScopeSpecification.has_unstructured_diag_markers(res['non_doc5_remainder']) else ''
		legacy_txt = '\n\n'.join(res['unresolved_legacy_blocks'])
		pairs: list[tuple[list[Path], str, bool]] = []
		if non_doc5:
			touched_norm = self.__normalize_touched_repos(touched_repos) if touched_repos else set()
			pairs.append(([r for r in sorted(self.__ws_repos, key=str) if r not in implicated and r not in touched_norm], non_doc5, True))
		if legacy_txt:
			pairs.append(([r for r in sorted(self.__ws_repos, key=str) if r not in implicated], legacy_txt, False))
		if pairs:
			implicated.update(self.__match_unstructured_repos(pairs))
		return sorted(implicated, key=str)
	# 2026-12-14 "Implement single-pass ProblemBlockTargetResolver with section-scoped AST subtraction": https://github.com/dmitry-ai/harness/issues/721
	# @used-by :meth:`test_noncode_audit_false_positives.NonCodeAuditFalsePositivesTests.test_diagnostic_repo_scope_isolates_shared_leaf_names_and_non_meta_json()`
	# @used-by :meth:`test_noncode_audit_false_positives.NonCodeAuditFalsePositivesTests.test_diagnostic_repo_scope_matches_subdir_worktree_and_v2_root_source_paths()`
	# @used-by :meth:`test_noncode_audit_false_positives.NonCodeAuditFalsePositivesTests.test_diagnostic_repo_scope_reuses_canonical_doc5_ast_and_fences()`
	def matches_structured_metadata(self, ws_repo: Path) -> bool:
		return Path(ws_repo).resolve() in self.resolve()['explicit_workspace_repos']
	# 2026-12-14 "Implement single-pass ProblemBlockTargetResolver with section-scoped AST subtraction": https://github.com/dmitry-ai/harness/issues/721
	# @used-by :meth:`ProblemBlockTargetResolver.audit_target_repos()`
	# @used-by :meth:`ProblemBlockTargetResolver.matches_structured_metadata()`
	# @used-by :meth:`test_command_hygiene_and_oneline_clean_tracks.CommandHygieneAndOnelineCleanTracksTests.test_06_r1_consumer_roundtrip_evaluator_blocked_report_resolver_replay_and_fenced_json_hygiene()`
	# @used-by :meth:`test_hypothesis_coverage_and_multi_issue.HypothesisCoverageAndMultiIssueTests.test_07_r2_mode_consistency_numeric_tier2_multirepo_and_null_guard()`
	# @used-by :meth:`test_hypothesis_coverage_and_multi_issue.HypothesisCoverageAndMultiIssueTests.test_08_code_r1_f1_to_f4_bold_cyrillic_url_norm_unverified_pair_and_acyclic_lib()`
	# @used-by :meth:`test_problem_block_target_resolver.ProblemBlockTargetResolverTests.test_01_case_a_single_repo_external_and_host_os_doc5_blocks()`
	# @used-by :meth:`test_problem_block_target_resolver.ProblemBlockTargetResolverTests.test_04_unresolved_legacy_retention_exact_owner_repo_and_single_ast_parse()`
	# @used-by :meth:`test_problem_block_target_resolver.ProblemBlockTargetResolverTests.test_05_standalone_nested_and_flat_doc5_ast_subtraction()`
	# @used-by :meth:`test_problem_block_target_resolver.ProblemBlockTargetResolverTests.test_06_r1_f1_multirepo_code_container_anti_hijack_and_path_to_name_fallthrough()`
	def resolve(self) -> dict[str, Any]:
		roots = HeadingTreeParser(self.__resp).parse()
		lines = self.__resp.splitlines()
		all_nodes = HeadingTreeParser.iter_all(roots)
		idx_map = {id(n): i for i, n in enumerate(all_nodes)}
		acc: dict[str, Any] = {'all_lines': set(), 'blocks': [], 'explicit': set(), 'legacy': [], 'resolved_lines': set()}
		for blk, rnodes in self.__extract_blocks(roots):
			spans = [self.__node_line_span(n, all_nodes, idx_map, len(lines)) for n in rnodes]
			self.__record_block(blk, spans, lines, acc)
		non_doc5 = '\n'.join((ln for i, ln in enumerate(lines) if i not in acc['all_lines']))
		unstructured = '\n'.join((ln for i, ln in enumerate(lines) if i not in acc['resolved_lines']))
		return {'blocks': acc['blocks'], 'explicit_workspace_repos': acc['explicit'], 'has_problem_blocks': bool(acc['blocks']), 'non_doc5_remainder': non_doc5, 'unresolved_legacy_blocks': acc['legacy'], 'unstructured_remainder': unstructured}
