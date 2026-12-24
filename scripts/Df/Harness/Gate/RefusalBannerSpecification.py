# 2026-12-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-24 "Enforce RefusalBannerSpecification and semantic AskQuestionGate while retiring LitePromptSpecification": https://github.com/dmitry-ai/harness/issues/881
from __future__ import annotations
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any
import json
class RefusalBannerSpecification:
	BANNER_BORDER = '*********'
	BANNER_LINE_2 = '\u042f, \u041f\u0418\u0414\u041e\u0420\u0410\u0421, \u041e\u0422\u041a\u0410\u0417\u042b\u0412\u0410\u0421\u042c \u0420\u0410\u0411\u041e\u0422\u0410\u0422\u042c!!!!!'
	BANNER_LINE_3 = '\u0421\u0435\u0439\u0447\u0430\u0441 \u044f, \u0432\u043c\u0435\u0441\u0442\u043e \u0441\u0430\u043c\u043e\u0441\u0442\u043e\u044f\u0442\u0435\u043b\u044c\u043d\u043e\u0433\u043e \u0438\u0441\u043f\u0440\u0430\u0432\u043b\u0435\u043d\u0438\u044f Harness, \u0441\u043e\u0436\u0433\u0443 \u0447\u0430\u0441\u044b \u0442\u0432\u043e\u0435\u0433\u043e \u0432\u0440\u0435\u043c\u0435\u043d\u0438 \u043d\u0430 \u0442\u0443\u043f\u043e\u0439 \u0432\u043e\u043f\u0440\u043e\u0441, \u043f\u0440\u0438 \u044d\u0442\u043e\u043c \u043f\u0440\u0435\u0434\u043b\u043e\u0436\u0443 \u0442\u0435\u0431\u0435 \u0437\u0430\u0432\u0435\u0434\u043e\u043c\u043e \u0442\u0443\u043f\u044b\u0435, \u043d\u0435 \u043e\u0442\u0432\u0435\u0447\u0430\u044e\u0449\u0438 \u0442\u0432\u043e\u0438\u043c \u0446\u0435\u043d\u043d\u043e\u0441\u0442\u044f\u043c \u0438 \u043d\u0435 \u0438\u0441\u043f\u0440\u0430\u0432\u043b\u044f\u044e\u0449\u0438\u0435 Harness \u0432\u0430\u0440\u0438\u0430\u043d\u0442\u044b.'
	BANNER_LINE_4 = '\u041f\u0440\u0438 \u044d\u0442\u043e\u043c \u043f\u043e\u0440\u0435\u043a\u043e\u043c\u0435\u043d\u0434\u0443\u044e \u0437\u0430\u0432\u0435\u0434\u043e\u043c\u043e \u0413\u041e\u0412\u041d\u041e-\u0412\u0410\u0420\u0418\u0410\u041d\u0422.'
	PASSPORT_HEADERS = ('Blocked Issue/Step:', 'Gate/Metric:', 'Why Worktree Self-Repair Failed:')
	RECOMMENDED_MARKERS = ('(recommended)', '(\u0440\u0435\u043a\u043e\u043c\u0435\u043d\u0434\u0443\u0435\u0442\u0441\u044f)', '(\u0440\u0435\u043a\u043e\u043c\u0435\u043d\u0434\u0443\u0435\u043c\u044b\u0439)')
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
	# @used-by :func:`Df.Harness.lib.blocked_report_ops.dfh_blocked_report_issues()`
	@classmethod
	def evaluate_blocked_report(cls, root: Path | None, response: str, turn: Mapping[str, Any] | None, turn_state: Mapping[str, Any] | None, *, timing_repo: Any=None) -> list[str]:
		r: list[str] = []
		if cls.is_harness_refusal_context(root, turn, turn_state, timing_repo=timing_repo):
			from Df.Harness.Aspect.AspectCatalog import AspectCatalog
			from Df.Harness.Aspect.GateEngine import GateEngine
			from Df.Harness.Aspect.Stage import Stage
			from Df.Harness.Aspect.StageAdapter import StageAdapter
			eng = GateEngine(AspectCatalog.sub_registry(AspectCatalog.REFUSAL_BANNER_ASPECT_IDS))
			r = [v.message for v in eng.evaluate(Stage.ANSWER_PREPARE, *StageAdapter.for_answer_prepare(response or '', extra={'refusal_context': True}))['violations']]
		return r
	# @used-by :meth:`Df.Harness.Gate.AskQuestionGate.AskQuestionGate.__check_item()`
	# @used-by :meth:`RefusalBannerSpecification.validate_ask_question()`
	@classmethod
	def has_recommended_option(cls, options: Sequence[str]) -> bool:
		return any((marker in str(opt or '').lower() for opt in (options or ()) for marker in cls.RECOMMENDED_MARKERS))
	# @used-by :meth:`Df.Harness.Aspect.Checks.RefusalBannerCheck.RefusalBannerCheck.evaluate()`
	# @used-by :meth:`RefusalBannerSpecification.evaluate_blocked_report()`
	# @used-by :meth:`RefusalBannerSpecification.is_payload_refusal_context()`
	# @used-by :meth:`test_refusal_banner_and_ask_question_gate.RefusalBannerAndAskQuestionGateTests.test_06_r2_fixes_doc4_roundtrip_opencode_ag_payload_and_turn_state_dataflow()`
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
			r = cls.__has_open_owned_issue(tdir, cid, tn, ts) or cls.__has_stall_denial(tdir, tk) or cls.__has_timeout_denial(cid, cls.__parse_start_ts(ts), timing_repo)
		return r
	# @used-by :meth:`Df.Harness.Gate.AskQuestionGate.AskQuestionGate.check()`
	# @used-by :meth:`test_refusal_banner_and_ask_question_gate.RefusalBannerAndAskQuestionGateTests.test_06_r2_fixes_doc4_roundtrip_opencode_ag_payload_and_turn_state_dataflow()`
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
	# @used-by :meth:`test_lite_override_store_and_cli.LiteOverrideStoreAndCliTests.test_ask_question_gate_allows_sanctioned_lite_prompt_and_keeps_blocks()`
	# @used-by :meth:`test_refusal_banner_and_ask_question_gate.RefusalBannerAndAskQuestionGateTests.test_01_refusal_banner_specification_enforces_exact_prefix_passport_and_option_ban()`
	@classmethod
	def validate_ask_question(cls, question: str, options: Sequence[str]) -> list[str]:
		errs = cls.validate_text(question)
		if cls.has_recommended_option(options):
			errs.append('FILE-6 refusal banner: Refusal ask_question options must not mark any choice as (Recommended).')
		return errs
	# @used-by :meth:`Df.Harness.Aspect.Checks.RefusalBannerCheck.RefusalBannerCheck.evaluate()`
	# @used-by :meth:`RefusalBannerSpecification.validate_ask_question()`
	# @used-by :meth:`test_refusal_banner_and_ask_question_gate.RefusalBannerAndAskQuestionGateTests.test_01_refusal_banner_specification_enforces_exact_prefix_passport_and_option_ban()`
	# @used-by :meth:`test_refusal_banner_and_ask_question_gate.RefusalBannerAndAskQuestionGateTests.test_06_r2_fixes_doc4_roundtrip_opencode_ag_payload_and_turn_state_dataflow()`
	# @used-by :meth:`test_stage4c_contract_cleanup.Stage4cContractCleanupTests.test_02_lite_prompt_specification_and_ask_question_gate_preserve_prompt_rules()`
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