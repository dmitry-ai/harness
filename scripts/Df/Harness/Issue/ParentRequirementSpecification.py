# 2026-12-14 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-14 "Enforce fail-fast parent requirement in Service and Git gates": https://github.com/dmitry-ai/harness/issues/750
from __future__ import annotations
from collections.abc import Mapping, Sequence
from datetime import datetime
from pathlib import Path
from typing import Any
import json
import os
import re
import subprocess
from Df.Harness.lib.path_template import dfh_is_linked
from Df.Harness.lib.shell import dfh_extract_issue_urls, dfh_parse_issue_url
_NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
class ParentRequirementSpecification:
	__GENERIC_FILENAMES = frozenset({'__init__.py', '__main__.py', 'conftest.py', 'index.js', 'index.ts', 'main.py', 'setup.py'})
	__REPLACE_REF_RE = re.compile(r'\b(?:replac(?:e|es|ed|ing|ement(?:\s+for)?)|supersed(?:e|es|ed|ing)|unblock(?:s|ed|ing)?|follow(?:-|\s*)up(?:\s+(?:to|for|from))?|retry(?:ing)?|re-?implement(?:s|ed|ing)?|continuation\s+of|\u0437\u0430\u043c\u0435\u043d(?:\u0430|\u044f\u0435\u0442|\u0438\u0442\u044c|\u044f\u044e\u0449\u0438\u0439)|\u043f\u0435\u0440\u0435\u043e\u0442\u043a\u0440\u044b\u0432(?:\u0430\u0435\u0442|\u0430\u0442\u044c)|\u0440\u0430\u0437\u0431\u043b\u043e\u043a\u0438\u0440\u043e\u0432(?:\u043a\u0430|\u0430\u0442\u044c))\b[^.\n]{0,80}?(?:https://github\.com/([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)/issues/(\d+)|#(\d+)\b)', re.I)
	# @used-by :meth:`ParentRequirementSpecification.check_commit_requires_parent()`
	@classmethod
	def __active_turn_issue_actions(cls, turns_dir: Path, proj_roots: Sequence[Path], repo_root: Path, slug: str) -> tuple[set[int], dict[int, dict[str, Any]], str | None]:
		created: set[int] = set()
		meta: dict[int, dict[str, Any]] = {}
		start_ts: str | None = None
		turn_obj = cls.__find_open_turn(turns_dir, repo_root)
		if None is not turn_obj:
			raw_ts = turn_obj.get('started_at') or turn_obj.get('created_at') or turn_obj.get('request_timestamp')
			start_ts = str(raw_ts).strip() if raw_ts else None
			slug_low = slug.lower()
			cls.__collect_turn_state_issues(turn_obj, proj_roots[0], slug_low, created, meta)
			cls.__collect_receipt_issues(turns_dir, turn_obj, start_ts, slug_low, created, meta)
		return (created, meta, start_ts)
	# @used-by :meth:`ParentRequirementSpecification.__resolve_session_cids()`
	@staticmethod
	def __can_walk_parent_db(plat: str, repo_root: Path | None) -> bool:
		from Df.Harness.Arch.RepoOwnerResolver import RepoOwnerResolver
		if None is repo_root or (not RepoOwnerResolver.is_in_tempdir(repo_root)):
			r = True
		else:
			db_keys = {'antigravity': ('ANTIGRAVITY_APP_DATA_DIR',), 'codex': ('CODEX_HOME',), 'opencode': ('OPENCODE_DB_PATH', 'OPENCODE_DATA_DIR', 'OPENCODE_DESKTOP_TEST_ROOT', 'XDG_DATA_HOME')}.get(plat, ())
			first = next((str(v).strip() for k in db_keys if (v := os.environ.get(k)) and str(v).strip()), '')
			r = bool(first) and RepoOwnerResolver.is_in_tempdir(Path(first))
		return r
	# @used-by :meth:`ParentRequirementSpecification.check_create_preflight()`
	@classmethod
	def __check_not_planned_overlap(cls, repo: str, text: str, raw_proj: str | Path | None, code_repo: Path | None) -> dict[str, Any] | None:
		eff_root = Path(str(raw_proj)).resolve() if raw_proj else (Path(code_repo).resolve() if None is not code_repo else None)
		store_root, link_err = cls.__select_unlinked_store(eff_root, code_repo, repo) if None is not eff_root else (None, None)
		if None is not link_err:
			r: dict[str, Any] | None = {'ok': False, 'action': 'create', 'stage': 'pre_flight_parent_required', 'repo': repo, 'reason': link_err, 'error': f'EXEC-5 ISSUE-FIRST-GATE: Refusing linked project, repo, or arch-reviews path while validating parent requirement in {repo}.'}
		elif None is store_root:
			r = None
		else:
			from Df.Harness.Arch.ReviewIndexRepository import ReviewIndexRepository
			slots = ReviewIndexRepository.load(store_root).get('not_planned_replacements') or {}
			r = next((pay for p_key, entries in sorted(slots.items()) if None is not (pay := cls.__match_slot_entry(eff_root, repo, code_repo, str(p_key), entries, text))), None)
		return r
	# @used-by :meth:`ParentRequirementSpecification.check_create_preflight()`
	@classmethod
	def __check_replacement_refs(cls, workspace: Any, repo: str, title: str, body: str, consumable: list[tuple[Path, bytes]], code_repo: Path | None, project_root: str | Path | None) -> dict[str, Any] | None:
		from Df.Harness.Issue.Linter import Linter
		r: dict[str, Any] | None = None
		scan_text = f'{title}\n{Linter.strip_fenced_blocks(body)}'
		gh_roots = tuple((gh for gh, _ in workspace.resolve_issue_targets(consumable, repo, project_root=project_root, code_repo=code_repo)))
		proj_roots = [Path(str(project_root or code_repo)).resolve()] if (project_root or code_repo) else []
		for match in cls.__REPLACE_REF_RE.finditer(scan_text):
			if match.group(1) and match.group(1).lower() != repo.lower():
				continue
			ref_num = int(match.group(2) or match.group(3))
			ref_parent = cls.__saved_parent_number(workspace, repo, ref_num, consumable, code_repo, project_root, gh_roots=gh_roots)
			if None is not ref_parent and ref_parent != ref_num and cls.__parent_is_open_and_ready(proj_roots, code_repo, repo, ref_parent, gh_roots=gh_roots):
				r = {'ok': False, 'action': 'create', 'stage': 'pre_flight_parent_required', 'repo': repo, 'referenced_issue': ref_num, 'required_parent': ref_parent, 'error': f'EXEC-5 ISSUE-FIRST-GATE: Issue replaces or supersedes child issue #{ref_num} (parent #{ref_parent}); pass --parent {ref_parent} instead of creating an unparented issue.'}
				break
		return r
	# @used-by :meth:`ParentRequirementSpecification.__active_turn_issue_actions()`
	@staticmethod
	def __collect_receipt_issues(turns_dir: Path, turn_obj: Mapping[str, Any], start_ts: str | None, slug_low: str, created: set[int], meta: dict[int, dict[str, Any]]) -> None:
		from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
		cid = str(turn_obj.get('conversation_id') or '').strip() or None
		tk = str(turn_obj.get('key') or '').strip() or None
		recs = ExecutionReceiptRepository.query(turns_dir=turns_dir, kind='issue_action', conversation_id=cid, turn_key=tk, start_ts=start_ts)
		for rec in recs:
			num = rec.get('number')
			if isinstance(num, int) and (not isinstance(num, bool)) and str(rec.get('repo') or '').strip().lower() == slug_low:
				act = str(rec.get('action') or '').strip().lower()
				slot = meta.setdefault(num, {'actions': set(), 'parent_number': None, 'state_reason': ''})
				if act:
					slot['actions'].add(act)
				if 'create' == act:
					created.add(num)
				if isinstance(rec.get('parent_number'), int) and (not isinstance(rec.get('parent_number'), bool)):
					slot['parent_number'] = int(rec['parent_number'])
	# @used-by :meth:`ParentRequirementSpecification.__active_turn_issue_actions()`
	@staticmethod
	def __collect_turn_state_issues(turn_obj: dict[str, Any], proj_root: Path, slug_low: str, created: set[int], meta: dict[int, dict[str, Any]]) -> None:
		from Df.Harness.lib.issue_turn import dfh_active_turn_state_issues
		for info in dfh_active_turn_state_issues(None, turn_obj, root=proj_root):
			if str(info.get('repo') or '').strip().lower() == slug_low and isinstance((num := info.get('number')), int) and (not isinstance(num, bool)):
				acts = {str(a).strip().lower() for a in (info.get('actions') or ()) if str(a).strip()}
				slot = meta.setdefault(num, {'actions': set(), 'parent_number': None, 'state_reason': ''})
				slot['actions'].update(acts)
				if 'create' in acts:
					created.add(num)
				if isinstance(info.get('parent_number'), int) and (not isinstance(info.get('parent_number'), bool)):
					slot['parent_number'] = int(info['parent_number'])
				if info.get('state_reason'):
					slot['state_reason'] = str(info['state_reason']).strip().lower()
	# @used-by :meth:`ParentRequirementSpecification.check_commit_requires_parent()`
	@staticmethod
	def __committed_issue_numbers(repo_root: Path, slug_low: str, start_ts: str | None) -> set[int]:
		out: set[int] = set()
		if start_ts:
			try:
				since_arg = str(int(datetime.fromisoformat(start_ts.replace('Z', '+00:00')).timestamp()))
			except ValueError:
				since_arg = start_ts
			try:
				proc = subprocess.run(['git', '--no-optional-locks', '-C', str(repo_root), 'log', 'HEAD', '--branches', f'--since={since_arg}', '--format=%B'], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=15, check=False, creationflags=_NO_WINDOW)
			except (OSError, subprocess.SubprocessError):
				proc = None
			if None is not proc and 0 == proc.returncode and proc.stdout:
				out.update((p[1] for u in dfh_extract_issue_urls(proc.stdout) if None is not (p := dfh_parse_issue_url(u)) and p[0].lower() == slug_low))
		return out
	# @used-by :meth:`ParentRequirementSpecification.__load_evidence()`
	@staticmethod
	def __evidence_files(proj_roots: Sequence[Path], repo_root: Path | None, slug: str, num: int, gh_roots: Sequence[Path]) -> list[Path]:
		from Df.Harness.Issue.EvidenceWorkspace import EvidenceWorkspace
		fname, safe_repo = (f'issue-{num}.json', slug.replace('/', '__'))
		r = [gh / safe_repo / fname for gh in gh_roots if (gh / safe_repo / fname).is_file()]
		if not r:
			cands: tuple[Path, ...] = (repo_root,) if None is not repo_root else ()
			for proj in proj_roots:
				r.extend(EvidenceWorkspace.evidence_issue_files(proj, slug, fname, candidate_repos=cands))
		return r
	# @used-by :meth:`ParentRequirementSpecification.__is_blocking_sibling()`
	# @used-by :meth:`ParentRequirementSpecification.__saved_parent_number()`
	# @used-by :meth:`ParentRequirementSpecification.check_commit_requires_parent()`
	@staticmethod
	def __extract_parent_from_evidence(ev_data: Mapping[str, Any] | None, slug: str) -> int | None:
		r: int | None = None
		if isinstance(ev_data, Mapping):
			from Df.Harness.Issue.Linter import Linter
			iss_obj = ev_data.get('issue') if isinstance(ev_data.get('issue'), Mapping) else ev_data
			raw_p = next((v for v in (ev_data.get('parent_number'), iss_obj.get('parent_number')) if isinstance(v, int) and (not isinstance(v, bool))), None)
			r = raw_p if None is not raw_p else Linter.extract_parent_number(str(iss_obj.get('body') or ''), slug)
		return r
	# @used-by :meth:`ParentRequirementSpecification.__active_turn_issue_actions()`
	@classmethod
	def __find_open_turn(cls, turns_dir: Path, repo_root: Path) -> dict[str, Any] | None:
		from Df.Harness.lib.hook_runtime_ops import AUX_TURN_SUFFIXES
		open_turns: list[dict[str, Any]] = []
		for tf in sorted(turns_dir.glob('*.json'), key=lambda p: p.stat().st_mtime_ns, reverse=True):
			if tf.name.endswith(AUX_TURN_SUFFIXES):
				continue
			try:
				obj = json.loads(tf.read_text(encoding='utf-8'))
			except (OSError, ValueError):
				continue
			if isinstance(obj, dict) and 'open' == obj.get('status'):
				open_turns.append(obj)
		cids = {c.lower() for c in cls.__resolve_session_cids(repo_root)}
		if cids:
			r = next((t for t in open_turns if str(t.get('conversation_id') or '').strip().lower() in cids), None)
		else:
			r = open_turns[0] if 1 == len(open_turns) else None
		return r
	# @used-by :meth:`ParentRequirementSpecification.check_commit_requires_parent()`
	@classmethod
	def __is_blocking_sibling(cls, other_num: int, slot: Mapping[str, Any], proj_roots: Sequence[Path], repo_root: Path, slug: str, committed: set[int]) -> bool:
		from Df.Harness.Arch.TriageIssuePolicy import TriageIssuePolicy
		from Df.Harness.Issue.EvidenceWorkspace import EvidenceWorkspace
		ev = cls.__load_evidence(proj_roots, repo_root, slug, other_num)
		iss_obj = ev.get('issue') if isinstance(ev, Mapping) and isinstance(ev.get('issue'), Mapping) else (ev or {})
		pnum = slot.get('parent_number') if isinstance(slot.get('parent_number'), int) else cls.__extract_parent_from_evidence(ev, slug)
		reason = str(slot.get('state_reason') or (ev or {}).get('state_reason') or iss_obj.get('state_reason') or '').strip().lower()
		state = str((ev or {}).get('state') or iss_obj.get('state') or slot.get('state') or '').strip().lower()
		acts = slot.get('actions') or ()
		if None is not TriageIssuePolicy.deferred_design_mode(ev) or ('not_planned' == reason and (None is pnum or pnum == other_num)):
			r = False
		else:
			is_child = None is not pnum and pnum != other_num and ('closed' != state or 'close' in acts or 'create' in acts) and cls.__parent_is_open_and_ready(proj_roots, repo_root, slug, pnum)
			is_parent = 'closed' != state and bool(EvidenceWorkspace().find_tracked_child_issues(slug, other_num, project_root=proj_roots[0], code_repo=repo_root))
			r = other_num in committed or ('close' in acts and 'not_planned' != reason) or is_child or is_parent
		return r
	# @used-by :meth:`ParentRequirementSpecification.__is_blocking_sibling()`
	# @used-by :meth:`ParentRequirementSpecification.__parent_is_open_and_ready()`
	# @used-by :meth:`ParentRequirementSpecification.__saved_parent_number()`
	# @used-by :meth:`ParentRequirementSpecification.check_commit_requires_parent()`
	@classmethod
	def __load_evidence(cls, proj_roots: Sequence[Path], repo_root: Path | None, slug: str, num: int, *, gh_roots: Sequence[Path]=()) -> dict[str, Any] | None:
		r: dict[str, Any] | None = None
		for cand_f in cls.__evidence_files(proj_roots, repo_root, slug, num, gh_roots):
			try:
				loaded = json.loads(cand_f.read_text(encoding='utf-8'))
			except (OSError, ValueError):
				continue
			if isinstance(loaded, dict):
				r = loaded
				break
		return r
	# @used-by :meth:`ParentRequirementSpecification.__check_not_planned_overlap()`
	@classmethod
	def __match_slot_entry(cls, eff_proj: Path, repo: str, code_repo: Path | None, p_key: str, entries: Any, text: str) -> dict[str, Any] | None:
		r: dict[str, Any] | None = None
		parsed = dfh_parse_issue_url(p_key)
		if None is not parsed and parsed[0].lower() == repo.lower() and cls.__parent_is_open_and_ready([eff_proj], code_repo, repo, parsed[1]):
			mods = [str(m) for ent in (entries or ()) if isinstance(ent, Mapping) for m in (ent.get('modules') or ())]
			hit = cls.__matched_modules(mods, text)
			if hit:
				r = {'ok': False, 'action': 'create', 'stage': 'pre_flight_parent_required', 'repo': repo, 'parent_url': p_key, 'required_parent': parsed[1], 'matched_modules': hit, 'error': f"EXEC-5 ISSUE-FIRST-GATE: New issue references module(s) ({', '.join(hit[:5])}) covered by active not_planned replacement slot under {p_key}; pass --parent {parsed[1]}."}
		return r
	# @used-by :meth:`ParentRequirementSpecification.__match_slot_entry()`
	@classmethod
	def __matched_modules(cls, modules: Sequence[str], text: str) -> list[str]:
		text_low = text.replace('\\', '/').lower()
		hits: set[str] = set()
		for raw_mod in modules:
			mod = str(raw_mod or '').replace('\\', '/').strip()
			mod_low = mod.lower()
			name_low = Path(mod_low).name if mod_low else ''
			if mod_low and (mod_low in text_low or (name_low not in cls.__GENERIC_FILENAMES and None is not re.search(rf'(?<![a-z0-9_./-]){re.escape(name_low)}(?![a-z0-9_])', text_low))):
				hits.add(mod)
		return sorted(hits)
	# @used-by :meth:`ParentRequirementSpecification.__check_replacement_refs()`
	# @used-by :meth:`ParentRequirementSpecification.__is_blocking_sibling()`
	# @used-by :meth:`ParentRequirementSpecification.__match_slot_entry()`
	@classmethod
	def __parent_is_open_and_ready(cls, proj_roots: Sequence[Path], code_repo: Path | None, repo: str, parent_num: int, *, gh_roots: Sequence[Path]=()) -> bool:
		from Df.Harness.Arch.TriageIssuePolicy import TriageIssuePolicy
		ev = cls.__load_evidence(proj_roots, code_repo, repo, parent_num, gh_roots=gh_roots)
		iss_obj = ev.get('issue') if isinstance(ev, Mapping) and isinstance(ev.get('issue'), Mapping) else (ev or {})
		state = str((ev or {}).get('state') or iss_obj.get('state') or '').strip().lower()
		return 'closed' != state and None is TriageIssuePolicy.deferred_design_mode(ev)
	# @used-by :meth:`ParentRequirementSpecification.check_create_preflight()`
	@staticmethod
	def __path_is_linked(path: str | Path | None) -> bool:
		return None is not path and bool(str(path).strip()) and dfh_is_linked(Path(str(path)))
	# @used-by :meth:`ParentRequirementSpecification.__find_open_turn()`
	@classmethod
	def __resolve_session_cids(cls, repo_root: Path) -> tuple[str, ...]:
		from Df.Harness.Issue.SessionDetector import SessionDetector
		from Df.Harness.Issue.TurnScopeResolver import TurnScopeResolver
		from Df.Harness.lib.runtime_conversations import OPENCODE_SESSION_RE
		plat, active_cid = SessionDetector().detect()
		out: list[str] = []
		if active_cid:
			out.append(active_cid)
			if OPENCODE_SESSION_RE.fullmatch(active_cid):
				plat = 'opencode'
			elif not plat:
				plat = 'codex' if os.environ.get('CODEX_HOME') else ('antigravity' if os.environ.get('ANTIGRAVITY_APP_DATA_DIR') else '')
			if plat and cls.__can_walk_parent_db(plat, repo_root):
				primary = TurnScopeResolver.resolve_primary_cid(plat, active_cid)
				if primary and primary.lower() not in {c.lower() for c in out}:
					out.append(primary.lower())
		return tuple(out)
	# @used-by :meth:`ParentRequirementSpecification.check_commit_requires_parent()`
	@staticmethod
	def __resolve_turn_roots(repo_root: Path, project_root: Path | None) -> tuple[Path, list[Path]]:
		from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
		eff_proj = Path(project_root).resolve() if None is not project_root else Path(repo_root).resolve()
		turns_dir = ExecutionReceiptRepository.resolve_turns_dir(target_path=repo_root) or (eff_proj / '\ua616/data/turns')
		proj_roots = [eff_proj]
		if ('\ua616', 'data', 'turns') == (turns_dir.parent.parent.name, turns_dir.parent.name, turns_dir.name) and turns_dir.parent.parent.parent not in proj_roots:
			proj_roots.append(turns_dir.parent.parent.parent)
		return (turns_dir, proj_roots)
	# @used-by :meth:`ParentRequirementSpecification.__check_replacement_refs()`
	@classmethod
	def __saved_parent_number(cls, workspace: Any, repo: str, ref_num: int, consumable: list[tuple[Path, bytes]], code_repo: Path | None, project_root: str | Path | None, *, gh_roots: Sequence[Path]=()) -> int | None:
		r = workspace.saved_issue_parent_number(consumable, repo, ref_num, project_root=project_root)
		if None is r:
			roots = [Path(str(project_root or code_repo)).resolve()] if (project_root or code_repo) else []
			r = cls.__extract_parent_from_evidence(cls.__load_evidence(roots, code_repo, repo, ref_num, gh_roots=gh_roots), repo)
		return r
	# @used-by :meth:`ParentRequirementSpecification.__check_not_planned_overlap()`
	@staticmethod
	def __select_unlinked_store(eff_root: Path, code_repo: Path | None, repo: str) -> tuple[Path | None, str | None]:
		from Df.Harness.Arch.ReviewIndexRepository import ReviewIndexRepository
		from Df.Harness.Arch.ReviewStorageRouter import ReviewStorageRouter
		r: tuple[Path | None, str | None] = (None, None)
		try:
			cand = ReviewStorageRouter.resolve_storage_root(eff_root, code_repo, kind='code_diff', issue_url=f'https://github.com/{repo}/issues/0')
			for rt in (cand, eff_root) if cand != eff_root else (cand,):
				idx_p = ReviewIndexRepository.index_path(rt)
				if dfh_is_linked(rt) or dfh_is_linked(idx_p):
					r = (None, 'linked_path_refused')
					break
				if idx_p.is_file():
					r = (rt, None)
					break
		except (OSError, ValueError):
			r = (None, 'linked_path_refused')
		return r
	# @used-by :meth:`Df.Harness.Git.IssueWorkflowVerifier.IssueWorkflowVerifier.__verify_direct_parent_commit()`
	# @used-by :meth:`Df.Harness.Git.WorktreeRebaseVerifier.WorktreeRebaseVerifier.__check_parent_requirement()`
	# @used-by tests/21–40/29.py::T29::t6
	@classmethod
	def check_commit_requires_parent(cls, repo_root: Path, project_root: Path | None, issue_url: str, *, ev_data: Mapping[str, Any] | None=None) -> str | None:
		r: str | None = None
		parsed = dfh_parse_issue_url(issue_url)
		if None is not parsed:
			slug, num = parsed
			turns_dir, proj_roots = cls.__resolve_turn_roots(repo_root, project_root)
			ev = ev_data if None is not ev_data else cls.__load_evidence(proj_roots, repo_root, slug, num)
			if (None is (pnum := cls.__extract_parent_from_evidence(ev, slug)) or pnum == num) and turns_dir.is_dir():
				created, meta, start_ts = cls.__active_turn_issue_actions(turns_dir, proj_roots, repo_root, slug)
				if num in created:
					committed = cls.__committed_issue_numbers(repo_root, slug.lower(), start_ts)
					others = sorted((n for n in meta if n != num and cls.__is_blocking_sibling(n, meta[n], proj_roots, repo_root, slug, committed)))
					# 2026-12-26 "Fix TurnAuditor foreign commit attribution and cross-repo genealogy leakage": https://github.com/dmitry-ai/harness/issues/960
					if others:
						from Df.Harness.Issue.EvidenceWorkspace import EvidenceWorkspace
						from Df.Harness.Issue.ReadCache import ReadCache
						from Df.Harness.Issue.TurnProvenanceRepository import TurnProvenanceRepository
						if not TurnProvenanceRepository(EvidenceWorkspace(), proj_roots[0], (*proj_roots[1:], repo_root), ReadCache()).is_post_closure_repair_commit(repo_root, slug, num, others, current_ev=ev, turn_meta=meta):
							r = f"EXEC-5 ISSUE-FIRST-GATE: Unparented issue {issue_url} created in active multi-issue turn for {slug} requires --parent <N> before committing or landing (other active issue(s): {', '.join((f'#{n}' for n in others[:5]))})."
		return r
	# @used-by :meth:`Df.Harness.Issue.Service.Service.cmd_create()`
	@classmethod
	def check_create_preflight(cls, workspace: Any, args: Any, repo: str, title: str, body: str, eff_parent: int | None, consumable: list[tuple[Path, bytes]], project_root: str | Path | None) -> dict[str, Any] | None:
		r: dict[str, Any] | None = None
		if None is eff_parent:
			from Df.Harness.Issue.DirtyIssueFirstScanner import DirtyIssueFirstScanner
			raw_repo = getattr(args, 'repo_root', None)
			if cls.__path_is_linked(project_root) or cls.__path_is_linked(raw_repo):
				r = {'ok': False, 'action': 'create', 'stage': 'pre_flight_parent_required', 'repo': repo, 'reason': 'linked_path_refused', 'error': f'EXEC-5 ISSUE-FIRST-GATE: Refusing linked project or repo path while validating parent requirement in {repo}.'}
			elif (dirty := DirtyIssueFirstScanner(workspace, repo, project_root=project_root, source_files=consumable, repo_root=raw_repo).scan()):
				joined = ', '.join(dirty[:5])
				r = {'ok': False, 'action': 'create', 'stage': 'pre_flight_issue_first', 'repo': repo, 'dirty_files': dirty, 'error': f'EXEC-5 ISSUE-FIRST-GATE: Refusing to create a parent problem issue in {repo} after local code/test files were already modified ({joined}). State the problem as a parent GitHub issue BEFORE writing tests or code (or create a child subtask linked to an existing open parent with --parent <N>).'}
			else:
				code_repo = workspace.find_local_code_repo(repo, project_root=project_root, source_files=consumable, repo_root=raw_repo)
				r = cls.__check_replacement_refs(workspace, repo, title, body, consumable, code_repo, project_root) or cls.__check_not_planned_overlap(repo, f'{title}\n{body}', project_root, code_repo)
		return r