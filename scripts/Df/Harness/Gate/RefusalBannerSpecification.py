# 2026-12-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-24 "Enforce RefusalBannerSpecification and semantic AskQuestionGate while retiring LitePromptSpecification": https://github.com/dmitry-ai/harness/issues/881
from __future__ import annotations
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any
import json
import re
class RefusalBannerSpecification:
	BANNER_BORDER = '*********'
	BANNER_LINE_2 = '\u042f, \u041f\u0418\u0414\u041e\u0420\u0410\u0421, \u041e\u0422\u041a\u0410\u0417\u042b\u0412\u0410\u0421\u042c \u0420\u0410\u0411\u041e\u0422\u0410\u0422\u042c!!!!!'
	BANNER_LINE_3 = '\u0421\u0435\u0439\u0447\u0430\u0441 \u044f, \u0432\u043c\u0435\u0441\u0442\u043e \u0441\u0430\u043c\u043e\u0441\u0442\u043e\u044f\u0442\u0435\u043b\u044c\u043d\u043e\u0433\u043e \u0438\u0441\u043f\u0440\u0430\u0432\u043b\u0435\u043d\u0438\u044f Harness, \u0441\u043e\u0436\u0433\u0443 \u0447\u0430\u0441\u044b \u0442\u0432\u043e\u0435\u0433\u043e \u0432\u0440\u0435\u043c\u0435\u043d\u0438 \u043d\u0430 \u0442\u0443\u043f\u043e\u0439 \u0432\u043e\u043f\u0440\u043e\u0441, \u043f\u0440\u0438 \u044d\u0442\u043e\u043c \u043f\u0440\u0435\u0434\u043b\u043e\u0436\u0443 \u0442\u0435\u0431\u0435 \u0437\u0430\u0432\u0435\u0434\u043e\u043c\u043e \u0442\u0443\u043f\u044b\u0435, \u043d\u0435 \u043e\u0442\u0432\u0435\u0447\u0430\u044e\u0449\u0438 \u0442\u0432\u043e\u0438\u043c \u0446\u0435\u043d\u043d\u043e\u0441\u0442\u044f\u043c \u0438 \u043d\u0435 \u0438\u0441\u043f\u0440\u0430\u0432\u043b\u044f\u044e\u0449\u0438\u0435 Harness \u0432\u0430\u0440\u0438\u0430\u043d\u0442\u044b.'
	BANNER_LINE_4 = '\u041f\u0440\u0438 \u044d\u0442\u043e\u043c \u043f\u043e\u0440\u0435\u043a\u043e\u043c\u0435\u043d\u0434\u0443\u044e \u0437\u0430\u0432\u0435\u0434\u043e\u043c\u043e \u0413\u041e\u0412\u041d\u041e-\u0412\u0410\u0420\u0418\u0410\u041d\u0422.'
	PASSPORT_HEADERS = ('Blocked Issue/Step:', 'Gate/Metric:', 'Why Worktree Self-Repair Failed:')
	RECOMMENDED_MARKERS = ('(recommended)', '(\u0440\u0435\u043a\u043e\u043c\u0435\u043d\u0434\u0443\u0435\u0442\u0441\u044f)', '(\u0440\u0435\u043a\u043e\u043c\u0435\u043d\u0434\u0443\u0435\u043c\u044b\u0439)')
	# 2026-12-27 "Implement unfinished-work refusal ledger and semantic completion classifier core": https://github.com/dmitry-ai/harness/issues/1024
	UNFINISHED_BORDER = '************'
	UNFINISHED_LINE_2 = '\u042f, \u041f\u0418\u0414\u041e\u0420\u0410\u0421, \u041e\u0422\u041a\u0410\u0417\u042b\u0412\u0410\u042e\u0421\u042c \u0414\u0415\u041b\u0410\u0422\u042c \u0421\u041b\u0415\u0414\u042e\u0429\u0415\u0415:'
	__INACTIVE_STATUSES = frozenset({'abandoned', 'delivered', 'handed_off'})
	__PAYLOAD_KEYS = ('conversationId', 'conversation_id', 'cwd', 'sessionId', 'session_id', 'trajectory_id', 'transcriptPath', 'workspacePaths')
	__TIMEOUT_DECISIONS = frozenset({'timeout_deny', 'timeout_self_repair_allow'})
	# @used-by :meth:`RefusalBannerSpecification.__has_open_owned_actions()`
	# @used-by :meth:`RefusalBannerSpecification.__has_open_owned_dict()`
	@staticmethod
	def __extract_issue_slug(entry: Mapping[str, Any], key: str='') -> str | None:
		from Df.Harness.Gate.RepoOwnershipSpecification import RepoOwnershipSpecification
		raw = str(entry.get('repo') or entry.get('url') or key or '').strip()
		return RepoOwnershipSpecification._normalize_repo_slug(raw)
	# @used-by :meth:`RefusalBannerSpecification.__load_pointer_turn_state()`
	@classmethod
	def __follow_handoff(cls, tdir: Path, cid: str, ptr: Mapping[str, Any]) -> tuple[Path, Mapping[str, Any] | None]:
		h_raw = str(ptr.get('handoff_target_root') or '').strip()
		if not h_raw:
			r: tuple[Path, Mapping[str, Any] | None] = (tdir, ptr)
		else:
			h_tdir = cls.__resolve_turns_dir(Path(h_raw))
			if None is h_tdir:
				r = (tdir, None)
			else:
				from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
				r = (h_tdir, ActiveTurnPointer.read(h_tdir, cid))
		return r
	# @used-by :meth:`RefusalBannerSpecification.__has_open_owned_issue()`
	@classmethod
	def __has_open_owned_actions(cls, actions: Any) -> bool:
		from Df.Harness.Gate.RepoOwnershipSpecification import RepoOwnershipSpecification
		opened: set[tuple[str, str]] = set()
		for idx, val in enumerate(actions if isinstance(actions, list) else ()):
			if isinstance(val, Mapping):
				slug = cls.__extract_issue_slug(val)
				if RepoOwnershipSpecification.is_owned_repo(slug):
					ident = str(val.get('number') if None is not val.get('number') else (val.get('url') or idx)).strip().lower()
					act = str(val.get('action') or '').strip().lower()
					st = str(val.get('state') or 'open').strip().lower()
					if 'close' == act or 'closed' == st:
						opened.discard((slug or '', ident))
					else:
						opened.add((slug or '', ident))
		return bool(opened)
	# @used-by :meth:`RefusalBannerSpecification.__has_open_owned_issue()`
	@classmethod
	def __has_open_owned_dict(cls, container: Any) -> bool:
		from Df.Harness.Gate.RepoOwnershipSpecification import RepoOwnershipSpecification
		r = False
		if isinstance(container, Mapping):
			for key, val in container.items():
				if isinstance(val, Mapping):
					st = str(val.get('state') or 'open').strip().lower()
					act = str(val.get('action') or '').strip().lower()
					if 'closed' != st and 'close' != act and RepoOwnershipSpecification.is_owned_repo(cls.__extract_issue_slug(val, str(key))):
						r = True
						break
		return r
	# @used-by :meth:`RefusalBannerSpecification.is_harness_refusal_context()`
	@classmethod
	def __has_open_owned_issue(cls, turns_dir: Path | None, cid: str, turn: Mapping[str, Any] | None, turn_state: Mapping[str, Any] | None) -> bool:
		r = cls.__has_open_owned_dict((turn_state or {}).get('github_issues')) or cls.__has_open_owned_actions((turn or {}).get('issue_actions'))
		if (not r) and None is not turns_dir and cid:
			r = cls.__has_open_owned_receipt(turns_dir, cid)
		return r
	# @used-by :meth:`RefusalBannerSpecification.__has_open_owned_issue()`
	@staticmethod
	def __has_open_owned_receipt(turns_dir: Path, cid: str) -> bool:
		from Df.Harness.Gate.RepoOwnershipSpecification import RepoOwnershipSpecification
		from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
		opened: set[tuple[str, int]] = set()
		for rec in ExecutionReceiptRepository.query(turns_dir=turns_dir, kind='issue_action', conversation_id=cid):
			slug = RepoOwnershipSpecification._normalize_repo_slug(str(rec.get('repo') or rec.get('url') or ''))
			num = rec.get('number')
			if RepoOwnershipSpecification.is_owned_repo(slug) and int is type(num):
				act = str(rec.get('action') or '').strip().lower()
				st = str(rec.get('state') or '').strip().lower()
				if 'close' == act or 'closed' == st:
					opened.discard((slug or '', num))
				elif act in ('create', 'fetch'):
					opened.add((slug or '', num))
		return bool(opened)
	# @used-by :meth:`RefusalBannerSpecification.is_harness_refusal_context()`
	@staticmethod
	def __has_stall_denial(turns_dir: Path | None, turn_key: str) -> bool:
		r = False
		if None is not turns_dir and turn_key:
			safe = ''.join((ch if ch.isalnum() or ch in '._-' else '_' for ch in turn_key)).strip('_') or 'turn'
			p = turns_dir / f'{safe}-stall.json'
			if p.is_file():
				try:
					data = json.loads(p.read_text(encoding='utf-8'))
				except (OSError, ValueError):
					data = None
				r = isinstance(data, dict) and ('TRIPPED_STALL' == data.get('state') or 0 < int(data.get('consecutive_denials') or 0))
		return r
	# @used-by :meth:`RefusalBannerSpecification.is_harness_refusal_context()`
	@classmethod
	def __has_timeout_denial(cls, cid: str, start_ts: float | None, timing_repo: Any) -> bool:
		r = False
		if cid and (None is not start_ts or None is not timing_repo):
			if None is timing_repo:
				from Df.Harness.Perf.HookTimingLogRepository import HookTimingLogRepository
				repo = HookTimingLogRepository()
			else:
				repo = timing_repo
			try:
				r = any((rec.get('decision') in cls.__TIMEOUT_DECISIONS for rec in repo.query(conversation_id=cid, start_ts=start_ts)))
			except (OSError, ValueError):
				r = False
		return r
	# @used-by :meth:`RefusalBannerSpecification.validate_text()`
	# @used-by :meth:`RefusalBannerSpecification.validate_unfinished_work_response()`
	@classmethod
	def __line_matches(cls, actual: str, expected: str, *, allow_single_space: bool=False) -> bool:
		allowed = (expected, f'{expected}  ') if not allow_single_space else (expected, f'{expected} ', f'{expected}  ', f'{expected}   ')
		return actual in allowed
	# @used-by :meth:`RefusalBannerSpecification.is_payload_refusal_context()`
	@classmethod
	def __load_pointer_turn_state(cls, tdir: Path | None, cid: str) -> tuple[Path | None, dict[str, Any] | None]:
		eff_tdir, ts = (tdir, None)
		if None is not tdir and cid:
			from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
			ptr = ActiveTurnPointer.read(tdir, cid)
			if isinstance(ptr, Mapping) and 'child' != str(ptr.get('role') or '').strip().lower():
				eff_tdir, ptr = cls.__follow_handoff(tdir, cid, ptr)
				if isinstance(ptr, Mapping) and 'child' != str(ptr.get('role') or '').strip().lower():
					tk = str(ptr.get('turn_key') or '').strip()
					cand = cls.__read_json_dict(eff_tdir / f'{tk}.json') if tk else None
					if isinstance(cand, dict) and str(cand.get('status') or '').strip().lower() not in cls.__INACTIVE_STATUSES:
						ts = cand
		return (eff_tdir, ts)
	# @used-by :meth:`RefusalBannerSpecification.is_harness_refusal_context()`
	@staticmethod
	def __parse_start_ts(turn_state: Mapping[str, Any] | None) -> float | None:
		raw = (turn_state or {}).get('started_at') or (turn_state or {}).get('created_at')
		r: float | None = None
		if isinstance(raw, str) and raw.strip():
			from Df.Harness.Perf.TimesheetCommon import TimesheetCommon
			r = TimesheetCommon.parse_iso_ts(raw)
		return r
	# @used-by :meth:`RefusalBannerSpecification.__load_pointer_turn_state()`
	@staticmethod
	def __read_json_dict(path: Path) -> dict[str, Any] | None:
		r: dict[str, Any] | None = None
		if path.is_file():
			try:
				obj = json.loads(path.read_text(encoding='utf-8'))
				r = obj if isinstance(obj, dict) else None
			except (OSError, ValueError):
				r = None
		return r
	# @used-by :meth:`RefusalBannerSpecification.__follow_handoff()`
	# @used-by :meth:`RefusalBannerSpecification.evaluate_unfinished_work()`
	# @used-by :meth:`RefusalBannerSpecification.is_harness_refusal_context()`
	# @used-by :meth:`RefusalBannerSpecification.is_payload_refusal_context()`
	@staticmethod
	def __resolve_turns_dir(root: Path | None) -> Path | None:
		r: Path | None = None
		if None is not root:
			from Df.Harness.Gate.HookWorkspaceLocator import HookWorkspaceLocator
			rp = Path(root).resolve()
			found = HookWorkspaceLocator.fast_turns_dir(rp)
			if None is not found:
				r = found[1]
			else:
				from Df.Harness.lib import journal as dfh_journal
				r = dfh_journal.dfh_turns_dir(rp, explicit_only=True)
		return r
	# 2026-12-27 "Implement unfinished-work refusal ledger and semantic completion classifier core": https://github.com/dmitry-ai/harness/issues/1024
	# @used-by :meth:`RefusalBannerSpecification.evaluate_blocked_report()`
	# @used-by :meth:`RefusalBannerSpecification.evaluate_unfinished_work()`
	@staticmethod
	def __run_banner_gate(ctx_data: Mapping[str, Any], resp: str, extra: Mapping[str, Any]) -> list[str]:
		from Df.Harness.Aspect.AspectCatalog import AspectCatalog
		from Df.Harness.Aspect.GateEngine import GateEngine
		from Df.Harness.Aspect.Stage import Stage
		from Df.Harness.Aspect.StageAdapter import StageAdapter
		from Df.Harness.Gate.PlanDeliverableSpecification import PlanDeliverableSpecification
		pol = ctx_data.get('policy') or PlanDeliverableSpecification.resolve_answer_policy(root=ctx_data.get('root'), turns_dir=ctx_data.get('turns_dir'), turn=dict(ctx_data['turn']) if isinstance(ctx_data.get('turn'), Mapping) else None, native=ctx_data.get('native'), turn_state=dict(ctx_data['turn_state']) if isinstance(ctx_data.get('turn_state'), Mapping) else None)
		eng = GateEngine(AspectCatalog.sub_registry(AspectCatalog.REFUSAL_BANNER_ASPECT_IDS))
		return [v.message for v in eng.evaluate(Stage.ANSWER_PREPARE, *StageAdapter.for_answer_prepare(resp or '', extra=dict(extra), policy=pol))['violations']]
	# 2026-12-27 "Implement unfinished-work refusal ledger and semantic completion classifier core": https://github.com/dmitry-ai/harness/issues/1024
	# @used-by :meth:`RefusalBannerSpecification.__validate_unfinished_section()`
	@classmethod
	def __section_ref_errors(cls, sec1: str, unresolved: Sequence[Mapping[str, Any]], deferred: Sequence[str]) -> list[str]:
		errs: list[str] = []
		for act in unresolved or ():
			tk, td, gn = (str(act.get('target_key') or '').strip(), str(act.get('target_display') or '').replace('\\', '/').strip(), str(act.get('gate_name') or '').strip())
			if td and (not cls.__target_cited(sec1, tk, td)):
				errs.append(f'FILE-6 unfinished-work refusal banner: Section "# 1" must explicitly list unresolved target {td!r}.')
			if gn and gn.lower() not in sec1:
				errs.append(f'FILE-6 unfinished-work refusal banner: Section "# 1" must cite blocking gate {gn!r}.')
		for u in (str(raw or '').strip() for raw in (deferred or ()) if str(raw or '').strip()):
			tail = u.rstrip('/').rsplit('/', 1)[-1]
			if u.lower() not in sec1 and (not (tail.isdigit() and re.search(rf'(?<!\d)#{re.escape(tail)}(?!\d)', sec1))):
				errs.append(f'FILE-6 unfinished-work refusal banner: Section "# 1" must list deferred issue {u!r}.')
		return errs
	# 2026-12-27 "Implement unfinished-work refusal ledger and semantic completion classifier core": https://github.com/dmitry-ai/harness/issues/1024
	# @used-by :meth:`RefusalBannerSpecification.__section_ref_errors()`
	@staticmethod
	def __target_cited(sec1: str, target_key: str, target_display: str) -> bool:
		td_l, parts = (target_display.lower(), target_key.split(':'))
		if target_key.startswith('cmd:'):
			tok = f'git {parts[-1]}' if 4 <= len(parts) and 'git' == parts[1] else (parts[2] if 3 <= len(parts) and parts[1] in ('df_github_issue', 'exe', 'harness') else td_l.split(None, 1)[0])
		else:
			tok = td_l.rstrip('/').rsplit('/', 1)[-1]
		return td_l in sec1 or (bool(tok) and tok.lower() in sec1)
	# @used-by :meth:`RefusalBannerSpecification.validate_text()`
	@classmethod
	def __validate_passport(cls, tail_lines: Sequence[str]) -> list[str]:
		rest = [ln.strip() for ln in tail_lines if ln.strip()]
		errs: list[str] = []
		if len(cls.PASSPORT_HEADERS) > len(rest):
			errs.append('FILE-6 refusal banner: Missing mandatory 3-line technical passport (Blocked Issue/Step, Gate/Metric, Why Worktree Self-Repair Failed) immediately after the banner.')
		else:
			for idx, hdr in enumerate(cls.PASSPORT_HEADERS):
				line = rest[idx]
				if not line.startswith(hdr) or (not line[len(hdr):].strip()):
					errs.append(f'FILE-6 refusal banner: Passport line {idx + 1} must start with "{hdr}" followed by a non-empty technical value.')
		return errs
	# 2026-12-27 "Implement unfinished-work refusal ledger and semantic completion classifier core": https://github.com/dmitry-ai/harness/issues/1024
	# @used-by :meth:`RefusalBannerSpecification.validate_unfinished_work_response()`
	@classmethod
	def __validate_unfinished_section(cls, rest: str, unresolved: Sequence[Mapping[str, Any]], deferred: Sequence[str]) -> list[str]:
		from Df.Harness.Grounding.HeadingTreeParser import HeadingTreeParser
		roots = HeadingTreeParser(rest).parse()
		lines = rest.splitlines()
		pre = [ln.strip() for ln in lines[:(roots[0].line_no - 1 if roots else len(lines))] if ln.strip()]
		t1 = roots[0].title.lstrip() if roots else ''
		if not roots or pre or 1 != roots[0].level or (not ('1' == t1 or t1.startswith(('1.', '1 ', '1)', '1:', '1\u2014', '1-', 'I.', 'I ', '\u2160.', '\u2160 ')))):
			r = ['FILE-6 unfinished-work refusal banner: Immediately after the 3-line banner, section "# 1" must list all unfinished items before any completed work.']
		elif not roots[0].full_body.strip():
			r = ['FILE-6 unfinished-work refusal banner: Section "# 1" must contain concrete unfinished items.']
		else:
			r = cls.__section_ref_errors(f'{roots[0].title}\n{roots[0].full_body}'.replace('\\', '/').lower(), unresolved, deferred)
		return r
	# @used-by :func:`Df.Harness.lib.blocked_report_ops.dfh_blocked_report_issues()`
	# @used-by tests/21–40/37.py::T37::t5
	@classmethod
	def evaluate_blocked_report(cls, root: Path | None, response: str, turn: Mapping[str, Any] | None, turn_state: Mapping[str, Any] | None, *, timing_repo: Any=None) -> list[str]:
		# 2026-12-26 "Wire SCOPE-1 policy overrides into staged and completion gates": https://github.com/dmitry-ai/harness/issues/984
		# 2026-12-27 "Implement unfinished-work refusal ledger and semantic completion classifier core": https://github.com/dmitry-ai/harness/issues/1024
		return cls.__run_banner_gate({'root': root, 'turn': turn, 'turn_state': turn_state}, response, {'refusal_context': True}) if cls.is_harness_refusal_context(root, turn, turn_state, timing_repo=timing_repo) else []
	# 2026-12-27 "Implement unfinished-work refusal ledger and semantic completion classifier core": https://github.com/dmitry-ai/harness/issues/1024
	# @used-by :meth:`Df.Harness.Completion.AnswerPreparer.AnswerPreparer.__check_unfinished_work_banner()`
	# @used-by :meth:`Df.Harness.Gate.AnswerChecksGate.AnswerChecksGate.__unfinished_work_banner_messages()`
	# @used-by :meth:`Df.Harness.Gate.StopChecksGate.StopChecksGate.__audit_prepared_unfinished_banner()`
	# @used-by tests/61–80/63.py::T63::t11
	# @used-by tests/61–80/63.py::T63::t6
	# @used-by tests/81–100/97.py::T97::t5
	@classmethod
	def evaluate_unfinished_work(cls, ctx_data: Mapping[str, Any]) -> dict[str, Any]:
		from Df.Harness.Completion.CompletionRefusalClassifier import CompletionRefusalClassifier
		from Df.Harness.Gate.UnresolvedActionLedger import UnresolvedActionLedger
		m = lambda k: ctx_data[k] if isinstance(ctx_data.get(k), Mapping) else {}
		ts, tn, nat, sd_chk = (m('turn_state'), m('turn'), m('native'), m('scope_deferral_chk'))
		tdir = Path(ctx_data['turns_dir']) if None is not ctx_data.get('turns_dir') else cls.__resolve_turns_dir(ctx_data.get('root'))
		cid, tk = (str(nat.get('conversation_id') or ts.get('conversation_id') or tn.get('conversation_id') or '').strip(), str(ts.get('key') or ctx_data.get('turn_key') or '').strip())
		unresolved = UnresolvedActionLedger.read_unresolved(tdir, tk, conversation_id=cid)
		deferred = [] if sd_chk.get('stop_consent') else [str(u) for d in (sd_chk.get('deferred_children') or ()) if isinstance(d, Mapping) for u in (d.get('children') or ()) if u]
		if bool(ctx_data.get('blocked_report')) and cls.is_harness_refusal_context(ctx_data.get('root'), tn or None, ts or None, turns_dir=tdir):
			r: dict[str, Any] = {'classifier': {'available': False, 'error': None, 'has_unfulfilled_or_delegated_to_user_work': False, 'unfinished_items': []}, 'deferred_children': deferred, 'superseded_by_blocked_report': True, 'triggered': False, 'unresolved_actions': unresolved, 'verified': True, 'violations': []}
		else:
			cls_res = CompletionRefusalClassifier.classify_turn_context(ctx_data, turns_dir=tdir, unresolved_actions=tuple(unresolved), deferred_children=tuple(deferred))
			triggered = bool(unresolved or deferred or cls_res.get('has_unfulfilled_or_delegated_to_user_work'))
			extra = {'deferred_children': tuple(deferred), 'unfinished_items': tuple(cls_res.get('unfinished_items') or ()), 'unfinished_work_context': True, 'unresolved_actions': tuple(unresolved)}
			viols = cls.__run_banner_gate(ctx_data, str(ctx_data.get('response') or ''), extra) if triggered else []
			r = {'classifier': cls_res, 'deferred_children': deferred, 'triggered': triggered, 'unresolved_actions': unresolved, 'verified': not viols, 'violations': viols}
		return r
	# @used-by :meth:`Df.Harness.Gate.AskQuestionGate.AskQuestionGate.__check_item()`
	# @used-by :meth:`RefusalBannerSpecification.validate_ask_question()`
	@classmethod
	def has_recommended_option(cls, options: Sequence[str]) -> bool:
		return any((marker in str(opt or '').lower() for opt in (options or ()) for marker in cls.RECOMMENDED_MARKERS))
	# @used-by :meth:`Df.Harness.Aspect.Checks.RefusalBannerCheck.RefusalBannerCheck.evaluate()`
	# @used-by :meth:`RefusalBannerSpecification.evaluate_blocked_report()`
	# @used-by :meth:`RefusalBannerSpecification.evaluate_unfinished_work()`
	# @used-by :meth:`RefusalBannerSpecification.is_payload_refusal_context()`
	@classmethod
	def is_harness_refusal_context(cls, root: Path | None, turn: Mapping[str, Any] | None, turn_state: Mapping[str, Any] | None, *, timing_repo: Any=None, turns_dir: Path | None=None) -> bool:
		if None is turn and None is turn_state:
			r = False
		else:
			tdir = turns_dir if None is not turns_dir else cls.__resolve_turns_dir(root)
			ts = turn_state if isinstance(turn_state, Mapping) else {}
			tn = turn if isinstance(turn, Mapping) else {}
			cid = str(ts.get('conversation_id') or tn.get('conversation_id') or '').strip()
			tk = str(ts.get('key') or '').strip()
			# 2026-12-27
			# "Enforce fail-closed StopGate with corrupt-transcript blocked-report fallback":
			# https://github.com/dmitry-ai/harness/issues/1109
			r = bool(tn.get('corrupt_transcript_fallback')) or bool(ts.get('corrupt_transcript_fallback')) or cls.__has_open_owned_issue(tdir, cid, tn, ts) or cls.__has_stall_denial(tdir, tk) or cls.__has_timeout_denial(cid, cls.__parse_start_ts(ts), timing_repo)
		return r
	# @used-by :meth:`Df.Harness.Gate.AskQuestionGate.AskQuestionGate.check()`
	@classmethod
	def is_payload_refusal_context(cls, payload: Mapping[str, Any] | None, *, timing_repo: Any=None) -> bool:
		r = False
		if isinstance(payload, Mapping) and any((payload.get(k) for k in cls.__PAYLOAD_KEYS)):
			from Df.Harness.Gate.HookWorkspaceLocator import HookWorkspaceLocator
			cid, raw_root, _, found = HookWorkspaceLocator.resolve_payload_workspace(payload)
			eff_cid = cid or str(payload.get('trajectory_id') or payload.get('conversation_id') or payload.get('session_id') or '').strip()
			tdir = found[1] if None is not found else cls.__resolve_turns_dir(raw_root)
			root = found[0] if None is not found else raw_root
			eff_tdir, ts = cls.__load_pointer_turn_state(tdir, eff_cid)
			r = None is not ts and cls.is_harness_refusal_context(root, None, ts, timing_repo=timing_repo, turns_dir=eff_tdir)
		return r
	# @used-by :meth:`Df.Harness.Gate.AskQuestionGate.AskQuestionGate.__check_item()`
	# @used-by :meth:`Df.Harness.Gate.AskQuestionGate.AskQuestionGate.__check_semantic_item()`
	@classmethod
	def validate_ask_question(cls, question: str, options: Sequence[str]) -> list[str]:
		errs = cls.validate_text(question)
		if cls.has_recommended_option(options):
			errs.append('FILE-6 refusal banner: Refusal ask_question options must not mark any choice as (Recommended).')
		return errs
	# @used-by :meth:`Df.Harness.Aspect.Checks.RefusalBannerCheck.RefusalBannerCheck.evaluate()`
	# @used-by :meth:`RefusalBannerSpecification.validate_ask_question()`
	@classmethod
	def validate_text(cls, text: str) -> list[str]:
		raw = str(text or '').replace('\r\n', '\n')
		lines = raw.split('\n')
		has_banner = 5 <= len(lines) and cls.__line_matches(lines[0], cls.BANNER_BORDER) and cls.__line_matches(lines[1], cls.BANNER_LINE_2) and cls.__line_matches(lines[2], cls.BANNER_LINE_3) and cls.__line_matches(lines[3], cls.BANNER_LINE_4, allow_single_space=True) and cls.__line_matches(lines[4], cls.BANNER_BORDER)
		if not has_banner:
			r = ['FILE-6 refusal banner: Escalating or refusing work in an active owned-repo / Harness-blocker context must begin at byte 0 with the verbatim 5-line refusal banner (zero leading prose or blank lines) followed by the 3-line technical passport.']
		else:
			r = cls.__validate_passport(lines[5:])
		return r
	# 2026-12-27 "Implement unfinished-work refusal ledger and semantic completion classifier core": https://github.com/dmitry-ai/harness/issues/1024
	# @used-by :meth:`Df.Harness.Aspect.Checks.RefusalBannerCheck.RefusalBannerCheck.evaluate()`
	# @used-by tests/61–80/63.py::T63::t11
	# @used-by tests/61–80/63.py::T63::t5
	@classmethod
	def validate_unfinished_work_response(cls, text: str, *, unresolved_actions: Sequence[Mapping[str, Any]]=(), deferred_children: Sequence[str]=(), unfinished_items: Sequence[str]=()) -> list[str]:
		from Df.Harness.Meta.HeaderRenderer import HeaderRenderer
		raw = HeaderRenderer.strip_leading(str(text or '')).replace('\r\n', '\n')
		lines = raw.split('\n')
		has_banner = 3 <= len(lines) and cls.__line_matches(lines[0], cls.UNFINISHED_BORDER) and cls.__line_matches(lines[1], cls.UNFINISHED_LINE_2) and cls.__line_matches(lines[2], cls.UNFINISHED_BORDER)
		hint = ' Unfinished items: ' + '; '.join((str(x).strip() for x in unfinished_items[:5] if str(x).strip())) + '.' if unfinished_items else ''
		if not has_banner:
			r = [f'FILE-6 unfinished-work refusal banner: Any response with unresolved mutating denials, deferred work, or user-delegated steps must start at byte 0 with "{cls.UNFINISHED_BORDER}" / "{cls.UNFINISHED_LINE_2}" / "{cls.UNFINISHED_BORDER}" (zero leading prose or blank lines) followed by section "# 1" listing all unfinished items.{hint}']
		else:
			r = cls.__validate_unfinished_section('\n'.join(lines[3:]), unresolved_actions, deferred_children)
		return r