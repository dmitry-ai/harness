# 2026-12-08 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-08 "Decompose DesignProxyEvaluator and ConvergenceLedger for CODE-4 headroom": https://github.com/dmitry-ai/harness/issues/615
from __future__ import annotations
from collections import Counter
from collections.abc import Sequence
from pathlib import Path
from typing import Any
import json
import re
class DesignIssueScopeResolver:
	__ISSUE_URL_RE = re.compile(r'https://github\.com/([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)/issues/(\d+)\b', re.I)
	# @used-by :meth:`DesignIssueScopeResolver.active_turn_issue_urls()`
	@staticmethod
	def __collect_turn_urls_in_root(root: Path, cand_cids: Sequence[str], out: list[str]) -> None:
		tdir = root / '\ua616/data/turns'
		if tdir.is_dir():
			for tf in sorted(tdir.glob('*.json')):
				if '-' in tf.stem:
					continue
				DesignIssueScopeResolver.scan_turn_file(tf, cand_cids, out)
	# @used-by :meth:`DesignIssueScopeResolver.active_turn_issue_urls()`
	@staticmethod
	def __extend_parent_cids(cand_cids: list[str], roots: Sequence[Path], cid: str) -> None:
		try:
			from Df.Harness.Issue.TurnScopeResolver import TurnScopeResolver
			p_cid = TurnScopeResolver.resolve_primary_cid('', cid)
			if p_cid and p_cid.lower() not in cand_cids:
				cand_cids.append(p_cid.lower())
		except Exception:
			pass
	# 2026-12-14 "Isolate unified worktree design proxy scoping across sibling subtasks": https://github.com/dmitry-ai/harness/issues/738
	# @used-by :meth:`DesignIssueScopeResolver.scan_turn_file()`
	@staticmethod
	def __extract_active_gh_urls(raw_gh: Any) -> list[str]:
		items = raw_gh.values() if isinstance(raw_gh, dict) else raw_gh if isinstance(raw_gh, list) else ()
		urls: list[str] = []
		for item in items:
			if isinstance(item, dict):
				raw_u = str(item.get('url') or item.get('html_url') or '').strip()
				if raw_u and 'closed' != str(item.get('state') or '').strip().lower() and str(item.get('mode') or '').strip().lower() not in ('triage_only', 'design_draft'):
					urls.append(raw_u)
			elif isinstance(item, str) and item.strip():
				urls.append(item.strip())
		return urls
	# @used-by :meth:`DesignIssueScopeResolver.resolve_parent_issue_url()`
	@staticmethod
	def __lookup_parent_num(roots: Sequence[Path], slug: str, num: int, cand_repos: list[Path], ew_cls: Any) -> int | None:
		r: int | None = None
		for rt in roots:
			ev_files = ew_cls.evidence_issue_files(rt, slug, f'issue-{num}.json', candidate_repos=cand_repos)
			if not ev_files:
				continue
			try:
				data = json.loads(ev_files[0].read_text(encoding='utf-8'))
				pnum = data.get('parent_number') if isinstance(data, dict) else None
				if isinstance(pnum, int) and (not isinstance(pnum, bool)):
					r = pnum
					break
			except (OSError, ValueError):
				pass
		return r
	# @used-by :meth:`Df.Harness.Arch.DesignProxyEvaluator.DesignProxyEvaluator.evaluate_pre_tool_write()`
	# @used-by :meth:`test_arch_evaluator_and_ledger_decomposition.ArchEvaluatorAndLedgerDecompositionTests.test_01_design_issue_scope_resolver_extracts_resolves_and_filters_turns()`
	# @used-by :meth:`test_design_proxy_worktree_sibling_isolation.DesignProxyWorktreeSiblingIsolationTests.test_01_active_turn_issue_urls_excludes_closed_issues()`
	@staticmethod
	def active_turn_issue_urls(roots: Sequence[Path], repo: Path | None, conversation_id: str | None) -> list[str]:
		cid = str(conversation_id or '').strip().lower()
		out: list[str] = []
		if cid:
			cand_cids = [cid]
			DesignIssueScopeResolver.__extend_parent_cids(cand_cids, roots, cid)
			for rt in roots:
				DesignIssueScopeResolver.__collect_turn_urls_in_root(rt, cand_cids, out)
		return out
	# @used-by :meth:`Df.Harness.Arch.DesignProxyEvaluator.DesignProxyEvaluator.evaluate_pre_tool_write()`
	# @used-by :meth:`Df.Harness.Arch.DesignProxyEvaluator.DesignProxyEvaluator.extract_added_issue_urls()`
	# @used-by :meth:`test_arch_evaluator_and_ledger_decomposition.ArchEvaluatorAndLedgerDecompositionTests.test_01_design_issue_scope_resolver_extracts_resolves_and_filters_turns()`
	@staticmethod
	def extract_added_issue_urls(base_text: str | None, new_text: str | None) -> list[str]:
		found: list[str] = []
		if 'github.com/' in (new_text or ''):
			base_counts = Counter((ln.strip() for ln in (base_text or '').splitlines())) if None is not base_text else Counter()
			for raw_ln in (new_text or '').splitlines():
				ln = raw_ln.strip()
				if 0 < base_counts[ln]:
					base_counts[ln] -= 1
					continue
				for slug, num in DesignIssueScopeResolver.__ISSUE_URL_RE.findall(ln):
					url = f'https://github.com/{slug}/issues/{num}'
					if url not in found:
						found.append(url)
		return found
	# @used-by :meth:`DesignIssueScopeResolver.scoped_urls()`
	# @used-by :meth:`Df.Harness.Arch.DesignProxyEvaluator.DesignProxyEvaluator.resolve_parent_issue_url()`
	# @used-by :meth:`test_arch_evaluator_and_ledger_decomposition.ArchEvaluatorAndLedgerDecompositionTests.test_01_design_issue_scope_resolver_extracts_resolves_and_filters_turns()`
	@staticmethod
	def resolve_parent_issue_url(issue_url: str, roots: Sequence[Path], repo: Path | None) -> str:
		m = DesignIssueScopeResolver.__ISSUE_URL_RE.search(str(issue_url or ''))
		r = str(issue_url or '').strip()
		if None is not m:
			from Df.Harness.Issue.EvidenceWorkspace import EvidenceWorkspace
			slug, cur_num = (m.group(1), int(m.group(2)))
			cand_repos = [repo] if None is not repo else []
			for _ in range(2):
				nxt = DesignIssueScopeResolver.__lookup_parent_num(roots, slug, cur_num, cand_repos, EvidenceWorkspace)
				if None is nxt or nxt == cur_num:
					break
				cur_num = nxt
			r = f'https://github.com/{slug}/issues/{cur_num}'
		return r
	# @used-by :meth:`DesignIssueScopeResolver.__collect_turn_urls_in_root()`
	# @used-by :meth:`Df.Harness.Arch.DesignProxyEvaluator.DesignProxyEvaluator.__scan_turn_file()`
	@staticmethod
	def scan_turn_file(tf: Path, cand_cids: Sequence[str], out: list[str]) -> None:
		try:
			data = json.loads(tf.read_text(encoding='utf-8'))
		except (OSError, ValueError):
			data = None
		if isinstance(data, dict) and 'open' == data.get('status') and str(data.get('conversation_id') or '').strip().lower() in cand_cids:
			for raw_u in DesignIssueScopeResolver.__extract_active_gh_urls(data.get('github_issues')):
				if raw_u not in out:
					out.append(raw_u)
	# @used-by :meth:`Df.Harness.Arch.DesignProxyEvaluator.DesignProxyEvaluator.__select_designs()`
	# @used-by :meth:`Df.Harness.Arch.DesignProxyEvaluator.DesignProxyEvaluator.response_unit_satisfied_by_design()`
	# @used-by :meth:`test_arch_evaluator_and_ledger_decomposition.ArchEvaluatorAndLedgerDecompositionTests.test_01_design_issue_scope_resolver_extracts_resolves_and_filters_turns()`
	@staticmethod
	def scoped_urls(raw_urls: Sequence[str], roots: Sequence[Path], repo: Path | None) -> set[str]:
		out: set[str] = set()
		for u in raw_urls:
			norm = u.strip().lower()
			if norm:
				out.add(norm)
				out.add(DesignIssueScopeResolver.resolve_parent_issue_url(u, roots, repo).lower())
		return out
