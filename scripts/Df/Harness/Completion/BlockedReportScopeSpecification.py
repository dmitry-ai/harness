# 2026-12-14 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-14 "Block escaped blocked-report exits and enforce scoped blocked hygiene": https://github.com/dmitry-ai/harness/issues/734
from __future__ import annotations
from collections.abc import Mapping
from pathlib import Path
from typing import Any
import json
import re
# 2026-12-26 "Seal closed primary deliverables during auxiliary EXEC-1 self-repair": https://github.com/dmitry-ai/harness/issues/978
from Df.Harness.Completion.PrimaryDeliverableCheckpoint import PrimaryDeliverableCheckpoint
from Df.Harness.lib.issue_turn import dfh_issue_evidence_files, dfh_workspace_repo_slugs
from Df.Harness.lib.shell import dfh_extract_issue_urls, dfh_parse_issue_url
class BlockedReportScopeSpecification:
	FORBIDDEN_CONVERGENCE_RE = re.compile(r'(?i)(?:\b(?:hard_blocked|hard_max_rounds|user_adr_required|recovery_subtask_required)\b|arch-auditor[^\n]{0,40}(?:round\s+(?:cap|limit|ceiling)|max\s+rounds|\u043b\u0438\u043c\u0438\u0442\w*\s+\u0440\u0430\u0443\u043d\u0434\w*|\u043f\u043e\u0442\u043e\u043b\u043e\u043a\w*\s+\u0440\u0430\u0443\u043d\u0434\w*)|(?:round\s+(?:cap|limit|ceiling)|max\s+rounds|\u043b\u0438\u043c\u0438\u0442\w*\s+\u0440\u0430\u0443\u043d\u0434\w*|\u043f\u043e\u0442\u043e\u043b\u043e\u043a\w*\s+\u0440\u0430\u0443\u043d\u0434\w*)[^\n]{0,40}arch-auditor)')
	# 2026-12-22 "Implement controlled pivot escalation policy and CEGAR Replay verification": https://github.com/dmitry-ai/harness/issues/828
	PIVOT_ESCALATION_RE = re.compile(r'(?i)\b(?:pivot_escalation_ready|true_norm_conflict)\b')
	PREMATURE_PIVOT_RE = re.compile(r'(?i)\b(?:strategic_pivot_required|pivot_builder_required)\b')
	__JSON_FENCE_RE = re.compile(r'```json[ \t]*\r?\n([\s\S]*?)\r?\n```')
	__LANDED_UNPUSHED_TOKENS = ('ahead of', 'daily tag', 'missing pushed', 'not been pushed', 'not pushed', 'pushed to upstream', 'repo-tag', 'unpushed')
	__WORKTREE_MARKER_RE = re.compile(r'(?i)(?:\ua616/data/worktrees/|::wt:)')
	# @used-by :meth:`BlockedReportScopeSpecification.unblocked_turn_issue_error()`
	@staticmethod
	def __candidate_turn_issues(root: Path, turn: Mapping[str, Any] | None, turn_state: Mapping[str, Any] | None) -> dict[str, dict[str, Any]]:
		from Df.Harness.Issue.CompetingTurnChecker import CompetingTurnChecker
		from Df.Harness.Issue.TurnAuditor import TurnAuditor
		ts_cid = str((turn_state or {}).get('conversation_id') or (turn or {}).get('conversation_id') or '').strip()
		competing = CompetingTurnChecker(root, ts_cid).has_competing()
		merged = TurnAuditor.collect_turn_issues(dict(turn or {}), dict(turn_state or {}), has_competing_open_turns=competing)
		seen_low = {k.strip().lower() for k in merged}
		# 2026-12-28
		# "Decouple verified terminal blocked-report escalations from ask_question refusal banner":
		# https://github.com/dmitry-ai/harness/issues/1165
		reqs = (turn or {}).get('requests') or ()
		ws_slugs = dfh_workspace_repo_slugs(root) if reqs else set()
		for req in reqs:
			txt = str(req.get('text') or '') if isinstance(req, Mapping) else str(req or '')
			for url in dfh_extract_issue_urls(txt):
				parsed = BlockedReportScopeSpecification.__match_local_request_issue(root, url, seen_low, ws_slugs)
				if None is not parsed:
					seen_low.add(url.strip().lower())
					merged[url] = {'url': url, 'repo': parsed[0], 'number': int(parsed[1]), 'state': '', 'from_request': True}
		return merged
	# @used-by :meth:`BlockedReportScopeSpecification.partition_hygiene_violations()`
	# @used-by :meth:`BlockedReportScopeSpecification.pivot_escalation_issue()`
	# @used-by :meth:`BlockedReportScopeSpecification.terminal_escalation_info()`
	# @used-by :meth:`BlockedReportScopeSpecification.unblocked_turn_issue_error()`
	@staticmethod
	def __documented_blocked_family(root: Path | None, response: str) -> set[str]:
		from Df.Harness.Grounding.ContinuationBlockerSpecification import ContinuationBlockerSpecification
		urls = BlockedReportScopeSpecification.__extract_json_fence_issue_urls(response)
		if None is not root:
			urls.update((u.strip().lower() for u in dfh_extract_issue_urls(ContinuationBlockerSpecification(root).active_blocker_prose())))
		family = set(urls)
		if None is not root:
			for u in list(urls):
				_, parent_url = BlockedReportScopeSpecification.__issue_state_and_parent(root, u, {})
				if parent_url:
					family.add(parent_url)
		return family
	# 2026-12-22 "Implement controlled pivot escalation policy and CEGAR Replay verification": https://github.com/dmitry-ai/harness/issues/828
	# @used-by :meth:`BlockedReportScopeSpecification.__scan_pivot_index()`
	@staticmethod
	def __entry_matches_doc_family(root: Path, entry: Mapping[str, Any], doc_family: set[str]) -> bool:
		e_url = str(entry.get('issue_url') or '').strip().lower()
		r = False
		if e_url and doc_family:
			if e_url in doc_family:
				r = True
			else:
				_, parent_url = BlockedReportScopeSpecification.__issue_state_and_parent(root, e_url, {})
				r = None is not parent_url and parent_url in doc_family
		return r
	# @used-by :meth:`BlockedReportScopeSpecification.__documented_blocked_family()`
	# @used-by :meth:`BlockedReportScopeSpecification.sealed_primary_summary()`
	@staticmethod
	def __extract_json_fence_issue_urls(response: str) -> set[str]:
		from Df.Harness.lib.problem_issue_urls import dfh_extract_metadata_issue_urls
		urls: set[str] = set()
		for m in BlockedReportScopeSpecification.__JSON_FENCE_RE.finditer(response or ''):
			try:
				obj = json.loads(m.group(1))
			except ValueError:
				obj = None
			if isinstance(obj, dict):
				urls.update((u.strip().lower() for u in dfh_extract_metadata_issue_urls(obj) if u))
		return urls
	# @used-by :meth:`BlockedReportScopeSpecification.__is_non_deferrable_lifecycle()`
	@staticmethod
	def __has_uncovered_open_issue(root: Path | None, msg: str, documented_family: set[str]) -> bool:
		r = False
		for url in dfh_extract_issue_urls(msg):
			u_low = url.strip().lower()
			_, parent_url = BlockedReportScopeSpecification.__issue_state_and_parent(root, url, {}) if None is not root else ('open', None)
			if u_low not in documented_family and (None is parent_url or parent_url not in documented_family):
				r = True
				break
		return r
	# @used-by :meth:`BlockedReportScopeSpecification.__escalation_trigger()`
	# @used-by :meth:`BlockedReportScopeSpecification.__issue_state_and_parent()`
	# @used-by :meth:`BlockedReportScopeSpecification.__load_evidence_state_parent()`
	@staticmethod
	def __int_or_none(val: Any) -> int | None:
		return int(val) if isinstance(val, int) and (not isinstance(val, bool)) else None
	# @used-by :meth:`BlockedReportScopeSpecification.__repo_entry_matches()`
	@staticmethod
	def __is_main_git_repo(raw_key: str) -> bool:
		r = False
		if raw_key and (not BlockedReportScopeSpecification.__WORKTREE_MARKER_RE.search(raw_key.replace('\\', '/'))):
			try:
				r = (Path(raw_key).resolve() / '.git').is_dir()
			except OSError:
				r = False
		return r
	# @used-by :meth:`BlockedReportScopeSpecification.__is_non_deferrable_lifecycle()`
	@staticmethod
	def __is_main_landed_or_dirty(low: str) -> bool:
		has_unpushed = any((tok in low for tok in BlockedReportScopeSpecification.__LANDED_UNPUSHED_TOKENS))
		has_missing_url = ('latest commit for ' in low or 'modified code file ' in low) and 'does not reference a github issue url' in low
		has_uncommitted = ('modified files in ' in low and 'are not committed' in low) or 'uncommitted file(s) in ' in low
		return has_unpushed or has_missing_url or has_uncommitted
	# @used-by :meth:`BlockedReportScopeSpecification.partition_hygiene_violations()`
	@staticmethod
	def __is_non_deferrable_lifecycle(root: Path | None, msg: str, documented_family: set[str]) -> bool:
		low = str(msg or '').lower()
		has_wt = bool(BlockedReportScopeSpecification.__WORKTREE_MARKER_RE.search(str(msg or '').replace('\\', '/')))
		if 'lacks a --parent link' in low or 'after all tracked child subtask issues are closed' in low:
			r = True
		elif (not has_wt) and BlockedReportScopeSpecification.__is_main_landed_or_dirty(low):
			r = True
		elif 'remains open; close it via df_github_issue.py close' in low and documented_family:
			r = BlockedReportScopeSpecification.__has_uncovered_open_issue(root, msg, documented_family)
		else:
			r = False
		return r
	# @used-by :meth:`BlockedReportScopeSpecification.partition_hygiene_violations()`
	@staticmethod
	def __is_non_deferrable_repo_violation(msg: str, meta_map: Any) -> bool:
		r = False
		norm_msg = str(msg or '').replace('\\', '/').lower()
		if isinstance(meta_map, Mapping) and (not BlockedReportScopeSpecification.__WORKTREE_MARKER_RE.search(norm_msg)):
			for key, val in meta_map.items():
				if BlockedReportScopeSpecification.__repo_entry_matches(norm_msg, key, val):
					r = True
					break
		return r
	# 2026-12-22 "Implement controlled pivot escalation policy and CEGAR Replay verification": https://github.com/dmitry-ai/harness/issues/828
	# 2026-12-28
	# "Decouple verified terminal blocked-report escalations from ask_question refusal banner":
	# https://github.com/dmitry-ai/harness/issues/1165
	# @used-by :meth:`BlockedReportScopeSpecification.__scan_pivot_index()`
	# @used-by tests/21–40/31.py::T31::t12
	@staticmethod
	def __escalation_trigger(entry: Any, pivs: Mapping[str, Any]) -> str | None:
		if not isinstance(entry, Mapping) or 'PIVOT_ESCALATION_READY' != entry.get('state'):
			r: str | None = None
		else:
			# 2026-12-29
			# "Guard r3_repeat_streak against strict blocker convergence in PivotDivergenceSpecification":
			# https://github.com/dmitry-ai/harness/issues/1214
			from Df.Harness.Arch.PivotDivergenceSpecification import PivotDivergenceSpecification
			piv, pc = (pivs.get(str(entry.get('active_pivot_id') or '')), BlockedReportScopeSpecification.__int_or_none(entry.get('pivot_count')) or 0)
			r = 'TRUE_NORM_CONFLICT' if isinstance(piv, Mapping) and 'TRUE_NORM_CONFLICT' == piv.get('pivot_kind') else ('PIVOT_ESCALATION_READY' if 1 <= pc and (not PivotDivergenceSpecification.is_strict_conv_repeat_only(entry, pivots=pivs)) else None)
		return r
	# @used-by :meth:`BlockedReportScopeSpecification.__documented_blocked_family()`
	# @used-by :meth:`BlockedReportScopeSpecification.__entry_matches_doc_family()`
	# @used-by :meth:`BlockedReportScopeSpecification.__has_uncovered_open_issue()`
	# @used-by :meth:`BlockedReportScopeSpecification.unblocked_turn_issue_error()`
	@staticmethod
	def __issue_state_and_parent(root: Path, url: str, info: Mapping[str, Any]) -> tuple[str, str | None]:
		parsed = dfh_parse_issue_url(url)
		state = str(info.get('state') or 'open').strip().lower()
		pnum = BlockedReportScopeSpecification.__int_or_none(info.get('parent_number'))
		if None is not parsed:
			slug, num = parsed
			state, pnum = BlockedReportScopeSpecification.__load_evidence_state_parent(root, slug, int(num), state, pnum)
			parent_url: str | None = f'https://github.com/{slug}/issues/{pnum}'.lower() if None is not pnum else None
		else:
			parent_url = None
		return (state, parent_url)
	# @used-by :meth:`BlockedReportScopeSpecification.__issue_state_and_parent()`
	@staticmethod
	def __load_evidence_state_parent(root: Path, slug: str, num: int, state: str, pnum: int | None) -> tuple[str, int | None]:
		from Df.Harness.Issue.Linter import Linter
		# 2026-12-28
		# "Decouple verified terminal blocked-report escalations from ask_question refusal banner":
		# https://github.com/dmitry-ai/harness/issues/1165
		rel = f"{slug.replace('/', '__')}/issue-{num}.json"
		ev_f = next((c for c in (root / '\ua616/KB/Evidence/GitHub' / rel, root / '_/\ua616/KB/Evidence/GitHub' / rel) if c.is_file()), None) or next(iter(dfh_issue_evidence_files(root, slug, num, include_global=False)), None)
		raw = BlockedReportScopeSpecification.__read_json_map(ev_f) if None is not ev_f else {}
		iss = raw.get('issue') if isinstance(raw.get('issue'), Mapping) else raw
		if iss:
			state = str(iss.get('state') or raw.get('state') or state).strip().lower()
			cand = BlockedReportScopeSpecification.__int_or_none(raw.get('parent_number')) or BlockedReportScopeSpecification.__int_or_none(iss.get('parent_number')) or Linter.extract_parent_number(str(iss.get('body') or ''), slug)
			if None is not cand and cand != num:
				pnum = cand
		return (state, pnum)
	# @used-by :meth:`BlockedReportScopeSpecification.__candidate_turn_issues()`
	@staticmethod
	def __match_local_request_issue(root: Path, url: str, seen_low: set[str], ws_slugs: set[str]) -> tuple[str, int] | None:
		u_low, parsed = (url.strip().lower(), dfh_parse_issue_url(url))
		r: tuple[str, int] | None = None
		if u_low not in seen_low and None is not parsed and parsed[0].lower() in ws_slugs and dfh_issue_evidence_files(root, parsed[0], int(parsed[1]), include_global=False):
			r = parsed
		return r
	# 2026-12-22 "Implement controlled pivot escalation policy and CEGAR Replay verification": https://github.com/dmitry-ai/harness/issues/828
	# @used-by :meth:`BlockedReportScopeSpecification.__scan_pivot_family()`
	@staticmethod
	def __pivot_index_paths(root: Path, doc_family: set[str]) -> list[Path]:
		from Df.Harness.Arch.Enforcement import Enforcement
		from Df.Harness.Arch.RepoOwnerResolver import RepoOwnerResolver
		from Df.Harness.Arch.ReviewStorageRouter import ReviewStorageRouter
		from Df.Harness.lib.path_template import dfh_is_linked
		# 2026-12-28
		# "Decouple verified terminal blocked-report escalations from ask_question refusal banner":
		# https://github.com/dmitry-ai/harness/issues/1165
		if RepoOwnerResolver.is_in_tempdir(root):
			cands = RepoOwnerResolver.index_paths_for_root(root)
		else:
			roots = [root]
			for url in sorted(doc_family):
				try:
					if (store := ReviewStorageRouter.resolve_storage_root(root, None, kind='code_diff', issue_url=url)) not in roots:
						roots.append(store)
				except (OSError, ValueError):
					pass
			cands = [p for rt in roots for p in Enforcement.arch_index_paths(rt, None)]
		return list(dict.fromkeys((idx_p.resolve() for idx_p in cands if (not dfh_is_linked(idx_p)) and idx_p.is_file())))
	# 2026-12-28
	# "Decouple verified terminal blocked-report escalations from ask_question refusal banner":
	# https://github.com/dmitry-ai/harness/issues/1165
	# @used-by :meth:`BlockedReportScopeSpecification.__load_evidence_state_parent()`
	# @used-by :meth:`BlockedReportScopeSpecification.__scan_pivot_index()`
	@staticmethod
	def __read_json_map(path: Path) -> Mapping[str, Any]:
		try:
			raw = json.loads(path.read_text(encoding='utf-8'))
		except (OSError, ValueError):
			raw = None
		return raw if isinstance(raw, Mapping) else {}
	# @used-by :meth:`BlockedReportScopeSpecification.__is_non_deferrable_repo_violation()`
	@staticmethod
	def __repo_entry_matches(norm_msg: str, key: Any, val: Any) -> bool:
		raw_repo = str(val.get('repo_root') or '').strip() if isinstance(val, Mapping) and val.get('repo_root') else str(key or '').strip()
		if not BlockedReportScopeSpecification.__is_main_git_repo(raw_repo):
			r = False
		else:
			slug = str(val.get('repo_slug') or '').strip().lower() if isinstance(val, Mapping) else ''
			if (not slug) and '/' in str(key or '') and (not Path(str(key)).is_absolute()):
				slug = str(key).strip().lower()
			r = Path(raw_repo).resolve().as_posix().lower() in norm_msg or (bool(slug) and slug in norm_msg)
		return r
	# 2026-12-28
	# "Decouple verified terminal blocked-report escalations from ask_question refusal banner":
	# https://github.com/dmitry-ai/harness/issues/1165
	# @used-by :meth:`BlockedReportScopeSpecification.pivot_escalation_issue()`
	# @used-by :meth:`BlockedReportScopeSpecification.terminal_escalation_info()`
	@staticmethod
	def __scan_pivot_family(root: Path | None, doc_family: set[str]) -> tuple[str | None, bool, set[str]]:
		trig, premature, urls = (None, False, set())
		for idx_p in (BlockedReportScopeSpecification.__pivot_index_paths(root, doc_family) if None is not root and doc_family else ()):
			i_trig, i_prem, i_urls = BlockedReportScopeSpecification.__scan_pivot_index(root, idx_p, doc_family)
			trig = 'TRUE_NORM_CONFLICT' if 'TRUE_NORM_CONFLICT' in (trig, i_trig) else (trig or i_trig)
			premature = premature or i_prem
			urls.update(i_urls)
		return (trig, premature, urls)
	# 2026-12-22 "Implement controlled pivot escalation policy and CEGAR Replay verification": https://github.com/dmitry-ai/harness/issues/828
	# @used-by :meth:`BlockedReportScopeSpecification.__scan_pivot_family()`
	# @used-by tests/21–40/31.py::T31::t13
	@staticmethod
	def __scan_pivot_index(root: Path, idx_p: Path, doc_family: set[str]) -> tuple[str | None, bool, set[str]]:
		# 2026-12-28
		# "Decouple verified terminal blocked-report escalations from ask_question refusal banner":
		# https://github.com/dmitry-ai/harness/issues/1165
		# 2026-12-29
		# "Guard r3_repeat_streak against strict blocker convergence in PivotDivergenceSpecification":
		# https://github.com/dmitry-ai/harness/issues/1214
		from Df.Harness.Arch.PivotDivergenceSpecification import PivotDivergenceSpecification
		trig, premature, urls = (None, False, set())
		idx = BlockedReportScopeSpecification.__read_json_map(idx_p)
		ledgers = idx.get('convergence_ledgers')
		pivs = idx.get('pivots') if isinstance(idx.get('pivots'), Mapping) else {}
		for entry in (ledgers.values() if isinstance(ledgers, Mapping) else ()):
			if isinstance(entry, Mapping) and BlockedReportScopeSpecification.__entry_matches_doc_family(root, entry, doc_family):
				cand = BlockedReportScopeSpecification.__escalation_trigger(entry, pivs)
				trig = 'TRUE_NORM_CONFLICT' if 'TRUE_NORM_CONFLICT' in (trig, cand) else (trig or cand)
				if None is not cand and (u := str(entry.get('issue_url') or '').strip()):
					urls.add(u)
				premature = premature or (entry.get('state') in ('STRATEGIC_PIVOT_REQUIRED', 'PIVOT_BUILDER_REQUIRED') and (not PivotDivergenceSpecification.is_strict_conv_repeat_only(entry, pivots=pivs)))
		return (trig, premature, urls)
	# @used-by :meth:`Df.Harness.Completion.BlockedReportPolicySpecification.BlockedReportPolicySpecification.forbidden_reason_issue()`
	@staticmethod
	def forbidden_convergence_reason_issue(resp_prose: str, cont_prose: str) -> str | None:
		hit = BlockedReportScopeSpecification.FORBIDDEN_CONVERGENCE_RE.search(resp_prose or '') or BlockedReportScopeSpecification.FORBIDDEN_CONVERGENCE_RE.search(cont_prose or '')
		return None if None is hit else 'FILE-3 / ARCH-2 blocked-report: --blocked-report is prohibited for HARD_BLOCKED, HARD_MAX_ROUNDS, USER_ADR_REQUIRED, RECOVERY_SUBTASK_REQUIRED, or arch-auditor round limits; continue autonomous CONVERGING remediation instead'
	# @used-by :func:`Df.Harness.lib.blocked_report_ops.dfh_evaluate_runner_code_hygiene()`
	# @used-by :meth:`Df.Harness.Gate.AnswerChecksGate.AnswerChecksGate.__blocked_hygiene_messages()`
	@staticmethod
	def partition_hygiene_violations(root: Path | None, response: str, if_chk: Mapping[str, Any] | None, lc_chk: Mapping[str, Any] | None, tdd_chk: Mapping[str, Any] | None) -> tuple[dict[str, list[str]], dict[str, list[str]]]:
		doc_family = BlockedReportScopeSpecification.__documented_blocked_family(root, response)
		blocking: dict[str, list[str]] = {'issue_first': [], 'code_lifecycle': [], 'tdd': []}
		deferred: dict[str, list[str]] = {'issue_first': [], 'code_lifecycle': [], 'tdd': []}
		for msg in (lc_chk or {}).get('violations') or ():
			(blocking if BlockedReportScopeSpecification.__is_non_deferrable_lifecycle(root, str(msg), doc_family) else deferred)['code_lifecycle'].append(str(msg))
		for gate_key, chk, map_key in (('issue_first', if_chk, 'repos'), ('tdd', tdd_chk, 'scopes')):
			meta = (chk or {}).get(map_key)
			for msg in (chk or {}).get('violations') or ():
				(blocking if BlockedReportScopeSpecification.__is_non_deferrable_repo_violation(str(msg), meta) else deferred)[gate_key].append(str(msg))
		return (blocking, deferred)
	# 2026-12-22 "Implement controlled pivot escalation policy and CEGAR Replay verification": https://github.com/dmitry-ai/harness/issues/828
	# @used-by :meth:`Df.Harness.Completion.BlockedReportPolicySpecification.BlockedReportPolicySpecification.forbidden_reason_issue()`
	# @used-by tests/21–40/33.py::T33::t5
	@staticmethod
	def pivot_escalation_issue(root: Path | None, resp_prose: str, cont_prose: str, *, response: str | None=None) -> str | None:
		blob = f"{resp_prose or ''}\n{cont_prose or ''}"
		doc_family = BlockedReportScopeSpecification.__documented_blocked_family(root, resp_prose if None is response else response)
		doc_family.update((u.strip().lower() for u in dfh_extract_issue_urls(cont_prose or '')))
		# 2026-12-28
		# "Decouple verified terminal blocked-report escalations from ask_question refusal banner":
		# https://github.com/dmitry-ai/harness/issues/1165
		trig, has_premature, _ = BlockedReportScopeSpecification.__scan_pivot_family(root, doc_family)
		if has_premature:
			r: str | None = 'FILE-3 / ARCH-2 blocked-report: --blocked-report is prohibited while the documented issue is in STRATEGIC_PIVOT_REQUIRED or PIVOT_BUILDER_REQUIRED; run the autonomous Clean-Slate CEGAR Pivot (arch-prepare-pivot -> arch-strategist -> arch-record-pivot -> --pivot-builder) instead'
		elif None is trig and BlockedReportScopeSpecification.PREMATURE_PIVOT_RE.search(blob):
			r = 'FILE-3 / ARCH-2 blocked-report: --blocked-report is prohibited in STRATEGIC_PIVOT_REQUIRED or PIVOT_BUILDER_REQUIRED; run the autonomous Clean-Slate CEGAR Pivot (arch-prepare-pivot -> arch-strategist -> arch-record-pivot -> --pivot-builder) instead'
		elif None is trig and BlockedReportScopeSpecification.PIVOT_ESCALATION_RE.search(blob):
			r = 'FILE-3 / ARCH-2 blocked-report: PIVOT_ESCALATION_READY / TRUE_NORM_CONFLICT escalation requires a verified PIVOT_ESCALATION_READY state (pivot_count >= 1 or recorded TRUE_NORM_CONFLICT) for the documented issue in \ua616/data/arch-reviews/index.json'
		else:
			r = None
		return r
	# 2026-12-26 "Seal closed primary deliverables during auxiliary EXEC-1 self-repair": https://github.com/dmitry-ai/harness/issues/978
	# @used-by :func:`Df.Harness.lib.completion_commands._build_check_result()`
	# @used-by :meth:`Df.Harness.Completion.AnswerPreparer.AnswerPreparer.__record_and_raise_gate_failure()`
	# @used-by tests/21–40/33.py::T33::t11
	# @used-by tests/21–40/33.py::T33::t5
	@staticmethod
	def sealed_primary_summary(turn_state: Mapping[str, Any] | None, turn: Mapping[str, Any] | None=None, *, response: str='', lifecycle_chk: Mapping[str, Any] | None=None) -> dict[str, Any]:
		# 2026-12-27
		# "Close orphan open issue blind spot in touched repositories":
		# https://github.com/dmitry-ai/harness/issues/1081
		eff_state = {**turn_state, 'code_lifecycle_check': lifecycle_chk} if isinstance(turn_state, Mapping) and isinstance(lifecycle_chk, Mapping) else turn_state
		ev = PrimaryDeliverableCheckpoint.evaluate(eff_state, turn, response=response)
		doc_urls = BlockedReportScopeSpecification.__extract_json_fence_issue_urls(response) if response else set()
		open_urls = ev['open_auxiliary_urls']
		doc_open = [u for u in open_urls if u.lower() in doc_urls]
		undoc_open = [u for u in open_urls if u.lower() not in doc_urls]
		return {**ev, 'documented_open_auxiliary_urls': doc_open, 'undocumented_open_auxiliary_urls': undoc_open}
	# 2026-12-28
	# "Decouple verified terminal blocked-report escalations from ask_question refusal banner":
	# https://github.com/dmitry-ai/harness/issues/1165
	# @used-by :meth:`Df.Harness.Gate.BlockedEscalationBannerSpecification.BlockedEscalationBannerSpecification.classify_blocked_report()`
	# @used-by tests/101–120/113.py::T113::t1
	@staticmethod
	def terminal_escalation_info(root: Path | None, response: str, turn: Mapping[str, Any] | None, turn_state: Mapping[str, Any] | None) -> dict[str, Any]:
		if None is root:
			r: dict[str, Any] = {'blocked_urls': (), 'trigger': None, 'unblocked_error': None, 'verified': False}
		else:
			from Df.Harness.Meta.HeaderRenderer import HeaderRenderer
			stripped = HeaderRenderer.strip_leading(response or '')
			doc_family = BlockedReportScopeSpecification.__documented_blocked_family(root, stripped)
			trig, prem, urls = BlockedReportScopeSpecification.__scan_pivot_family(root, doc_family)
			unb = BlockedReportScopeSpecification.unblocked_turn_issue_error(root, stripped, turn, turn_state) if None is not trig and (not prem) else None
			r = {'blocked_urls': tuple(sorted(urls)), 'trigger': trig, 'unblocked_error': unb, 'verified': None is not trig and (not prem) and None is unb}
		return r
	# @used-by :func:`Df.Harness.lib.blocked_report_ops.dfh_blocked_report_issues()`
	# @used-by :meth:`BlockedReportScopeSpecification.terminal_escalation_info()`
	@staticmethod
	def unblocked_turn_issue_error(root: Path, response: str, turn: Mapping[str, Any] | None, turn_state: Mapping[str, Any] | None) -> str | None:
		r: str | None = None
		if None is not turn or None is not turn_state:
			doc_family = BlockedReportScopeSpecification.__documented_blocked_family(root, response)
			if doc_family:
				candidates = BlockedReportScopeSpecification.__candidate_turn_issues(root, turn, turn_state)
				unblocked: list[str] = []
				for url, info in sorted(candidates.items()):
					u_low = url.strip().lower()
					state, parent_url = BlockedReportScopeSpecification.__issue_state_and_parent(root, url, info)
					if 'closed' != state and u_low not in doc_family and (None is parent_url or parent_url not in doc_family):
						unblocked.append(url)
				if unblocked:
					r = f"FILE-3 / SCOPE-2 blocked-report: independent open turn issue(s) remain unblocked and undocumented ({', '.join(unblocked)}); complete them or document their external blocker before calling --blocked-report"
		return r