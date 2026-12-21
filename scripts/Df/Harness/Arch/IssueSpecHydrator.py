# 2026-12-20 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-20 "Filter comment-only diffs and harden Tier-0 architecture preflight": https://github.com/dmitry-ai/harness/issues/798
from __future__ import annotations
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any
import json
import re
import subprocess
from Df.Harness.Arch.SpecValidator import SpecValidator
from Df.Harness.Arch.TriggerClassifier import TriggerClassifier
from Df.Harness.Arch.WorktreeAuditPolicy import WorktreeAuditPolicy
from Df.Harness.Tdd.CodeClassifier import CodeClassifier
class IssueSpecHydrator:
	__ISSUE_URL_RE = re.compile(r'https://github\.com/([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)/issues/(\d+)\b', re.I)
	__LEADING_JSON_FENCE_RE = re.compile(r'^\s*```json[ \t]*\r?\n([\s\S]*?)\r?\n```[ \t]*(?:\r?\n\r?\n|\r?\n|$)')
	__MIN_SLOC_DELTA = 30
	__NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
	# @used-by :meth:`IssueSpecHydrator.requires_design_spec()`
	@staticmethod
	def __base_ref(repo_p: Path) -> str:
		head = IssueSpecHydrator.__git_text(repo_p, 'rev-parse', '--verify', '--quiet', 'HEAD')
		main = IssueSpecHydrator.__git_text(repo_p, 'rev-parse', '--verify', '--quiet', 'main')
		if None is not main and main.strip() and (None is head or head.strip() != main.strip()):
			mb = IssueSpecHydrator.__git_text(repo_p, 'merge-base', 'main', 'HEAD')
			r = mb.strip() if None is not mb and mb.strip() else 'main'
		else:
			r = 'HEAD'
		return r
	# @used-by :meth:`IssueSpecHydrator.__base_ref()`
	# @used-by :meth:`IssueSpecHydrator.__module_trigger()`
	@staticmethod
	def __git_text(repo_p: Path, *args: str) -> str | None:
		cp = subprocess.run(['git', '--no-optional-locks', '-C', str(repo_p), *args], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', errors='replace', check=False, timeout=30, creationflags=IssueSpecHydrator.__NO_WINDOW)
		return cp.stdout if 0 == cp.returncode else None
	# @used-by :meth:`IssueSpecHydrator.hydrate()`
	@staticmethod
	def __has_arch_spec(clean_body: str) -> bool:
		r = False
		if clean_body.strip():
			res = SpecValidator().validate(clean_body, require_full_fields=False)
			r = bool(res.get('specs') or res.get('idiom_exceptions'))
		return r
	# @used-by :meth:`IssueSpecHydrator.hydrate()`
	@staticmethod
	def __load_issue_json(roots: Sequence[Path], slug: str, num: int, cand_repos: list[Path]) -> dict[str, Any] | None:
		from Df.Harness.Issue.EvidenceWorkspace import EvidenceWorkspace
		r: dict[str, Any] | None = None
		seen: set[str] = set()
		for rt in roots:
			key = str(Path(rt).resolve()).lower()
			if key in seen:
				continue
			seen.add(key)
			ev_files = EvidenceWorkspace.evidence_issue_files(rt, slug, f'issue-{num}.json', candidate_repos=cand_repos)
			if not ev_files:
				continue
			try:
				data = json.loads(ev_files[0].read_text(encoding='utf-8'))
			except (OSError, ValueError):
				data = None
			if isinstance(data, dict):
				r = data
				break
		return r
	# @used-by :meth:`IssueSpecHydrator.requires_design_spec()`
	@staticmethod
	def __module_trigger(repo_p: Path, base_ref: str, rel: str, cur_txt: str, clf: TriggerClassifier) -> tuple[bool, int, bool]:
		old_txt = IssueSpecHydrator.__git_text(repo_p, 'show', f'{base_ref}:{rel}')
		if None is not old_txt and old_txt == cur_txt:
			r = (False, 0, False)
		else:
			trig = clf.classify_code_change(rel, old_txt, cur_txt, repo_root=repo_p)
			r = (bool(trig.get('triggered')), int(trig.get('added_sloc') or 0), True)
		return r
	# @used-by :meth:`IssueSpecHydrator.hydrate()`
	@staticmethod
	def __strip_leading_json_fence(body: str) -> str:
		return IssueSpecHydrator.__LEADING_JSON_FENCE_RE.sub('', body or '', count=1).lstrip()
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.__resolve_spec_context()`
	@staticmethod
	def hydrate(issue_url: str | None, roots: Sequence[Path], repo: Path | None) -> str | None:
		r: str | None = None
		m = IssueSpecHydrator.__ISSUE_URL_RE.search(str(issue_url or ''))
		if None is not m:
			slug, cur_num = (m.group(1), int(m.group(2)))
			cand_repos = [repo] if None is not repo else []
			for _ in range(2):
				data = IssueSpecHydrator.__load_issue_json(roots, slug, cur_num, cand_repos)
				if None is data:
					break
				clean = IssueSpecHydrator.__strip_leading_json_fence(str(data.get('body') or ''))
				if IssueSpecHydrator.__has_arch_spec(clean):
					r = clean
					break
				pnum = data.get('parent_number')
				if not (isinstance(pnum, int) and (not isinstance(pnum, bool)) and pnum != cur_num):
					break
				cur_num = pnum
		return r
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.__resolve_spec_context()`
	@staticmethod
	def requires_design_spec(repo: Path | None, modules: Mapping[str, dict[str, Any]]) -> bool:
		r = False
		if WorktreeAuditPolicy.is_linked_worktree(repo) and modules:
			repo_p = Path(repo).resolve()
			base_ref = IssueSpecHydrator.__base_ref(repo_p)
			clf, total_sloc, changed_prod = (TriggerClassifier(), 0, 0)
			for rel in sorted(modules):
				fp = repo_p / rel
				if 'production' != CodeClassifier(rel).classify() or (not fp.is_file()):
					continue
				cur_txt = fp.read_text(encoding='utf-8', errors='replace')
				trig, added, changed = IssueSpecHydrator.__module_trigger(repo_p, base_ref, rel, cur_txt, clf)
				total_sloc += added
				changed_prod += 1 if changed else 0
				if trig or 2 <= changed_prod or IssueSpecHydrator.__MIN_SLOC_DELTA <= total_sloc:
					r = True
					break
		return r