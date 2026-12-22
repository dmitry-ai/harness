# 2026-12-20 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-20 "Filter comment-only diffs and harden Tier-0 architecture preflight": https://github.com/dmitry-ai/harness/issues/798
from __future__ import annotations
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any
import json
import re
import subprocess
from Df.Harness.Arch.RepoOwnerResolver import RepoOwnerResolver
from Df.Harness.Arch.SpecValidator import SpecValidator
from Df.Harness.Arch.TriggerClassifier import TriggerClassifier
from Df.Harness.Arch.WorktreeAuditPolicy import WorktreeAuditPolicy
from Df.Harness.Tdd.CodeClassifier import CodeClassifier
from Df.Harness.lib.issue_turn import dfh_is_temp_path
from Df.Harness.lib.path_template import dfh_is_linked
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
	# @used-by :meth:`IssueSpecHydrator.__load_issue_json()`
	@staticmethod
	def __evidence_candidates(roots: Sequence[Path], slug: str, num: int, repo: Path | None) -> list[Path] | None:
		eff_roots = [Path(rt) for rt in (*roots, *((repo,) if None is not repo else ())) if None is not rt]
		if any((dfh_is_linked(rt) for rt in eff_roots)):
			r: list[Path] | None = None
		else:
			from agent_tools.path_registry import store_path
			safe_repo, fname = (slug.replace('/', '__'), f'issue-{int(num)}.json')
			in_temp = any((dfh_is_temp_path(rt) or RepoOwnerResolver.is_in_tempdir(rt) for rt in eff_roots))
			cands = [base / safe_repo / fname for rt in eff_roots for base in IssueSpecHydrator.__root_evidence_dirs(rt, in_temp)]
			if not in_temp:
				cands.append(store_path('github_evidence_dir') / safe_repo / fname)
			r = cands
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
			res = SpecValidator().validate(clean_body, require_full_fields=True)
			r = bool(res.get('valid') and res.get('participants'))
		return r
	# @used-by :meth:`IssueSpecHydrator.__read_candidate()`
	# @used-by :meth:`IssueSpecHydrator.__root_evidence_dirs()`
	@staticmethod
	def __has_linked_segment(cand: Path, stop: Path | None=None) -> bool:
		cur, linked = (cand, False)
		for _ in range(8):
			if dfh_is_linked(cur):
				linked = True
				break
			if (None is not stop and cur == stop) or cur.parent == cur:
				break
			cur = cur.parent
		return linked
	# @used-by :meth:`IssueSpecHydrator.hydrate()`
	@staticmethod
	def __load_issue_json(roots: Sequence[Path], slug: str, num: int, repo: Path | None) -> dict[str, Any] | None:
		r: dict[str, Any] | None = None
		cands = IssueSpecHydrator.__evidence_candidates(roots, slug, num, repo)
		if None is not cands:
			for cand in cands:
				linked, data = IssueSpecHydrator.__read_candidate(cand)
				if linked:
					r = None
					break
				if None is not data:
					r = data
					break
		return r
	# @used-by :meth:`IssueSpecHydrator.requires_design_spec()`
	@staticmethod
	def __module_trigger(repo_p: Path, base_ref: str, rel: str, cur_txt: str, clf: TriggerClassifier, prod_targets: Sequence[str]) -> tuple[bool, int, bool]:
		old_txt = IssueSpecHydrator.__git_text(repo_p, 'show', f'{base_ref}:{rel}')
		if None is not old_txt and old_txt == cur_txt:
			r = (False, 0, False)
		else:
			trig = clf.classify_code_change(rel, old_txt, cur_txt, changed_prod_files=prod_targets, repo_root=repo_p)
			r = (bool(trig.get('triggered')), int(trig.get('added_sloc') or 0), True)
		return r
	# @used-by :meth:`IssueSpecHydrator.__load_issue_json()`
	@staticmethod
	def __read_candidate(cand: Path) -> tuple[bool, dict[str, Any] | None]:
		if IssueSpecHydrator.__has_linked_segment(cand):
			r: tuple[bool, dict[str, Any] | None] = (True, None)
		elif cand.is_file():
			try:
				raw = json.loads(cand.read_text(encoding='utf-8'))
			except (OSError, ValueError):
				raw = None
			if isinstance(raw, dict):
				nested = raw.get('issue') if isinstance(raw.get('issue'), dict) else {}
				r = (False, {**raw, **nested})
			else:
				r = (False, None)
		else:
			r = (False, None)
		return r
	# @used-by :meth:`IssueSpecHydrator.__evidence_candidates()`
	@staticmethod
	def __root_evidence_dirs(rt: Path, in_temp: bool) -> list[Path]:
		from agent_tools.path_registry import project_paths
		bases = [rt / '_/\ua616/KB/Evidence/GitHub', rt / '\ua616/KB/Evidence/GitHub', rt / '.agents/KB/Evidence/GitHub']
		try:
			ev_dir = project_paths(rt, exact_root=True).evidence_dir / 'GitHub'
			if (not IssueSpecHydrator.__has_linked_segment(ev_dir, rt)) and ((not in_temp) or dfh_is_temp_path(ev_dir) or RepoOwnerResolver.is_in_tempdir(ev_dir)):
				bases.append(ev_dir)
		except (OSError, ValueError):
			pass
		return bases
	# @used-by :meth:`IssueSpecHydrator.hydrate()`
	@staticmethod
	def __strip_leading_json_fence(body: str) -> str:
		return IssueSpecHydrator.__LEADING_JSON_FENCE_RE.sub('', body or '', count=1).lstrip()
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.__resolve_spec_context()`
	# @used-by :meth:`Df.Harness.Arch.StrategicPivotPackager.StrategicPivotPackager.__load_issue_body()`
	@staticmethod
	def hydrate(issue_url: str | None, roots: Sequence[Path], repo: Path | None) -> str | None:
		r: str | None = None
		m = IssueSpecHydrator.__ISSUE_URL_RE.search(str(issue_url or ''))
		if None is not m:
			slug, cur_num = (m.group(1), int(m.group(2)))
			for _ in range(2):
				data = IssueSpecHydrator.__load_issue_json(roots, slug, cur_num, repo)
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
			prod_targets = [rel for rel in sorted(modules) if 'production' == CodeClassifier(rel).classify() and (repo_p / rel).is_file()]
			clf, total_sloc, changed_prod = (TriggerClassifier(), 0, 0)
			for rel in prod_targets:
				cur_txt = (repo_p / rel).read_text(encoding='utf-8', errors='replace')
				trig, added, changed = IssueSpecHydrator.__module_trigger(repo_p, base_ref, rel, cur_txt, clf, prod_targets)
				total_sloc += added
				changed_prod += 1 if changed else 0
				if trig or 2 <= changed_prod or IssueSpecHydrator.__MIN_SLOC_DELTA <= total_sloc:
					r = True
					break
		return r
