# 2026-12-28 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any
import re
# 2026-12-28
# "Decouple verified terminal blocked-report escalations from ask_question refusal banner":
# https://github.com/dmitry-ai/harness/issues/1165
class BlockedEscalationBannerSpecification:
	TERMINAL_PASSPORT_HEADERS = ('Scope:', 'Trigger:', 'State:')
	TERMINAL_TRIGGERS = ('PIVOT_ESCALATION_READY', 'TRUE_NORM_CONFLICT')
	UNFINISHED_BORDER = '************'
	UNFINISHED_LINE_2 = '\u042f, \u041f\u0418\u0414\u041e\u0420\u0410\u0421, \u041e\u0422\u041a\u0410\u0417\u042b\u0412\u0410\u042e\u0421\u042c \u0414\u0415\u041b\u0410\u0422\u042c \u0421\u041b\u0415\u0414\u042e\u0429\u0415\u0415:'
	__FIRST_PREFIXES = ('1.', '1 ', '1)', '1:', '1\u2014', '1-', 'I.', 'I ', '\u2160.', '\u2160 ')
	# 2026-12-28
	# "Decouple verified terminal blocked-report escalations from ask_question refusal banner":
	# https://github.com/dmitry-ai/harness/issues/1165
	# @used-by :meth:`BlockedEscalationBannerSpecification.__validate_terminal_passport()`
	@classmethod
	def __check_trigger_line(cls, val: str, expected_trigger: str | None, errs: list[str]) -> None:
		val_up = val.upper()
		if not any((t in val_up for t in cls.TERMINAL_TRIGGERS)):
			errs.append('FILE-6 terminal escalation banner: Trigger line must cite PIVOT_ESCALATION_READY or TRUE_NORM_CONFLICT.')
		elif expected_trigger and expected_trigger.upper() not in val_up:
			errs.append(f'FILE-6 terminal escalation banner: Trigger line must cite verified trigger {expected_trigger}.')
	# 2026-12-28
	# "Decouple verified terminal blocked-report escalations from ask_question refusal banner":
	# https://github.com/dmitry-ai/harness/issues/1165
	# @used-by :meth:`BlockedEscalationBannerSpecification.validate_terminal_escalation_response()`
	# @used-by :meth:`BlockedEscalationBannerSpecification.validate_unfinished_work_response()`
	@classmethod
	def __has_unfinished_banner(cls, lines: Sequence[str]) -> bool:
		return 3 <= len(lines) and cls.line_matches(lines[0], cls.UNFINISHED_BORDER) and cls.line_matches(lines[1], cls.UNFINISHED_LINE_2) and cls.line_matches(lines[2], cls.UNFINISHED_BORDER)
	# 2026-12-28
	# "Decouple verified terminal blocked-report escalations from ask_question refusal banner":
	# https://github.com/dmitry-ai/harness/issues/1165
	# @used-by :meth:`BlockedEscalationBannerSpecification.__validate_unfinished_section()`
	# @used-by :meth:`BlockedEscalationBannerSpecification.validate_terminal_escalation_response()`
	@classmethod
	def __is_first_section(cls, roots: Sequence[Any]) -> bool:
		t1 = roots[0].title.lstrip() if roots else ''
		return bool(roots) and 1 == roots[0].level and ('1' == t1 or t1.startswith(cls.__FIRST_PREFIXES))
	# 2026-12-28
	# "Decouple verified terminal blocked-report escalations from ask_question refusal banner":
	# https://github.com/dmitry-ai/harness/issues/1165
	# @used-by :meth:`BlockedEscalationBannerSpecification.__section_ref_errors()`
	@staticmethod
	def __missing_issue_errors(sec1: str, urls: Sequence[str], label: str) -> list[str]:
		errs: list[str] = []
		for u in (str(raw or '').strip() for raw in (urls or ()) if str(raw or '').strip()):
			tail = u.rstrip('/').rsplit('/', 1)[-1]
			if u.lower() not in sec1 and (not (tail.isdigit() and re.search(rf'(?<!\d)#{re.escape(tail)}(?!\d)', sec1))):
				errs.append(f'FILE-6 unfinished-work refusal banner: Section "# 1" must list {label} issue {u!r}.')
		return errs
	# 2026-12-28
	# "Decouple verified terminal blocked-report escalations from ask_question refusal banner":
	# https://github.com/dmitry-ai/harness/issues/1165
	# @used-by :meth:`BlockedEscalationBannerSpecification.__validate_unfinished_section()`
	# @used-by :meth:`BlockedEscalationBannerSpecification.validate_terminal_escalation_response()`
	@classmethod
	def __section_ref_errors(cls, sec1: str, unresolved: Sequence[Mapping[str, Any]], deferred: Sequence[str], blocked_urls: Sequence[str]=()) -> list[str]:
		errs: list[str] = []
		for act in unresolved or ():
			tk, td, gn = (str(act.get('target_key') or '').strip(), str(act.get('target_display') or '').replace('\\', '/').strip(), str(act.get('gate_name') or '').strip())
			if td and (not cls.__target_cited(sec1, tk, td)):
				errs.append(f'FILE-6 unfinished-work refusal banner: Section "# 1" must explicitly list unresolved target {td!r}.')
			if gn and gn.lower() not in sec1:
				errs.append(f'FILE-6 unfinished-work refusal banner: Section "# 1" must cite blocking gate {gn!r}.')
		errs.extend(cls.__missing_issue_errors(sec1, deferred, 'deferred'))
		errs.extend(cls.__missing_issue_errors(sec1, blocked_urls, 'blocked'))
		return errs
	# 2026-12-28
	# "Decouple verified terminal blocked-report escalations from ask_question refusal banner":
	# https://github.com/dmitry-ai/harness/issues/1165
	# @used-by :meth:`BlockedEscalationBannerSpecification.__section_ref_errors()`
	@staticmethod
	def __target_cited(sec1: str, target_key: str, target_display: str) -> bool:
		td_l, parts = (target_display.lower(), target_key.split(':'))
		if target_key.startswith('cmd:'):
			tok = f'git {parts[-1]}' if 4 <= len(parts) and 'git' == parts[1] else (parts[2] if 3 <= len(parts) and parts[1] in ('df_github_issue', 'exe', 'harness') else td_l.split(None, 1)[0])
		else:
			tok = td_l.rstrip('/').rsplit('/', 1)[-1]
		return td_l in sec1 or (bool(tok) and tok.lower() in sec1)
	# 2026-12-28
	# "Decouple verified terminal blocked-report escalations from ask_question refusal banner":
	# https://github.com/dmitry-ai/harness/issues/1165
	# @used-by :meth:`BlockedEscalationBannerSpecification.validate_terminal_escalation_response()`
	@classmethod
	def __validate_terminal_passport(cls, pre: Sequence[str], expected_trigger: str | None) -> list[str]:
		errs: list[str] = []
		if len(cls.TERMINAL_PASSPORT_HEADERS) != len(pre):
			errs.append('FILE-6 terminal escalation banner: Provide exactly the 3-line terminal passport (Scope:, Trigger:, State:) immediately between the 3-line banner and section "# 1".')
		else:
			for idx, hdr in enumerate(cls.TERMINAL_PASSPORT_HEADERS):
				val = pre[idx][len(hdr):].strip() if pre[idx].startswith(hdr) else ''
				if not val:
					errs.append(f'FILE-6 terminal escalation banner: Terminal passport line {idx + 1} must start with "{hdr}" followed by a non-empty value.')
				elif 1 == idx:
					cls.__check_trigger_line(val, expected_trigger, errs)
		return errs
	# 2026-12-28
	# "Decouple verified terminal blocked-report escalations from ask_question refusal banner":
	# https://github.com/dmitry-ai/harness/issues/1165
	# @used-by :meth:`BlockedEscalationBannerSpecification.validate_unfinished_work_response()`
	@classmethod
	def __validate_unfinished_section(cls, rest: str, unresolved: Sequence[Mapping[str, Any]], deferred: Sequence[str]) -> list[str]:
		from Df.Harness.Grounding.HeadingTreeParser import HeadingTreeParser
		roots = HeadingTreeParser(rest).parse()
		lines = rest.splitlines()
		pre = [ln.strip() for ln in lines[:(roots[0].line_no - 1 if roots else len(lines))] if ln.strip()]
		if pre or (not cls.__is_first_section(roots)):
			r = ['FILE-6 unfinished-work refusal banner: Immediately after the 3-line banner, section "# 1" must list all unfinished items before any completed work.']
		elif not roots[0].full_body.strip():
			r = ['FILE-6 unfinished-work refusal banner: Section "# 1" must contain concrete unfinished items.']
		else:
			r = cls.__section_ref_errors(f'{roots[0].title}\n{roots[0].full_body}'.replace('\\', '/').lower(), unresolved, deferred)
		return r
	# 2026-12-28
	# "Decouple verified terminal blocked-report escalations from ask_question refusal banner":
	# https://github.com/dmitry-ai/harness/issues/1165
	# @used-by :meth:`BlockedEscalationBannerSpecification.evaluate_blocked_unfinished()`
	# @used-by :meth:`Df.Harness.Gate.RefusalBannerSpecification.RefusalBannerSpecification.evaluate_blocked_report()`
	@staticmethod
	def classify_blocked_report(root: Path | None, response: str, turn: Mapping[str, Any] | None, turn_state: Mapping[str, Any] | None) -> dict[str, Any]:
		from Df.Harness.Completion.BlockedReportScopeSpecification import BlockedReportScopeSpecification
		from Df.Harness.Completion.CorruptTranscriptFallbackState import CorruptTranscriptFallbackState
		if CorruptTranscriptFallbackState.is_fallback_turn(turn_state, turn):
			r: dict[str, Any] = {'blocked_urls': (), 'mode': 'refusal', 'trigger': None}
		else:
			info = BlockedReportScopeSpecification.terminal_escalation_info(root, response, turn, turn_state)
			if info.get('verified'):
				r = {'blocked_urls': tuple(info.get('blocked_urls') or ()), 'mode': 'terminal_escalation', 'trigger': info.get('trigger')}
			else:
				r = {'blocked_urls': (), 'mode': 'refusal', 'trigger': None}
		return r
	# 2026-12-28
	# "Decouple verified terminal blocked-report escalations from ask_question refusal banner":
	# https://github.com/dmitry-ai/harness/issues/1165
	# @used-by :meth:`Df.Harness.Gate.RefusalBannerSpecification.RefusalBannerSpecification.evaluate_unfinished_work()`
	@classmethod
	def evaluate_blocked_unfinished(cls, ctx_data: Mapping[str, Any], run_gate_fn: Any, state_args: tuple[Any, Any, list[Any], list[str]]) -> dict[str, Any]:
		tn, ts, unresolved, deferred = state_args
		resp = str(ctx_data.get('response') or '')
		empty_cls = {'available': False, 'error': None, 'has_unfulfilled_or_delegated_to_user_work': False, 'unfinished_items': []}
		info = cls.classify_blocked_report(ctx_data.get('root'), resp, tn, ts)
		if 'terminal_escalation' != info['mode']:
			r: dict[str, Any] = {'classifier': empty_cls, 'deferred_children': deferred, 'superseded_by_blocked_report': True, 'triggered': False, 'unresolved_actions': unresolved, 'verified': True, 'violations': []}
		else:
			extra = {'blocked_urls': info['blocked_urls'], 'deferred_children': tuple(deferred), 'expected_trigger': info['trigger'], 'terminal_escalation_context': True, 'unresolved_actions': tuple(unresolved)}
			viols = run_gate_fn(ctx_data, resp, extra)
			r = {'classifier': empty_cls, 'deferred_children': deferred, 'terminal_escalation': True, 'triggered': True, 'unresolved_actions': unresolved, 'verified': not viols, 'violations': viols}
		return r
	# 2026-12-28
	# "Decouple verified terminal blocked-report escalations from ask_question refusal banner":
	# https://github.com/dmitry-ai/harness/issues/1165
	# @used-by :meth:`BlockedEscalationBannerSpecification.__has_unfinished_banner()`
	# @used-by :meth:`Df.Harness.Gate.RefusalBannerSpecification.RefusalBannerSpecification.validate_text()`
	@staticmethod
	def line_matches(actual: str, expected: str, *, allow_single_space: bool=False) -> bool:
		allowed = (expected, f'{expected}  ') if not allow_single_space else (expected, f'{expected} ', f'{expected}  ', f'{expected}   ')
		return actual in allowed
	# 2026-12-28
	# "Decouple verified terminal blocked-report escalations from ask_question refusal banner":
	# https://github.com/dmitry-ai/harness/issues/1165
	# @used-by :meth:`Df.Harness.Gate.RefusalBannerSpecification.RefusalBannerSpecification.validate_text()`
	@classmethod
	def validate_refusal_passport(cls, tail_lines: Sequence[str], headers: Sequence[str]) -> list[str]:
		rest = [ln.strip() for ln in tail_lines if ln.strip()]
		errs: list[str] = []
		if len(headers) > len(rest):
			errs.append('FILE-6 refusal banner: Missing mandatory 3-line technical passport (Blocked Issue/Step, Gate/Metric, Why Worktree Self-Repair Failed) immediately after the banner.')
		else:
			for idx, hdr in enumerate(headers):
				line = rest[idx]
				if not line.startswith(hdr) or (not line[len(hdr):].strip()):
					errs.append(f'FILE-6 refusal banner: Passport line {idx + 1} must start with "{hdr}" followed by a non-empty technical value.')
		return errs
	# 2026-12-28
	# "Decouple verified terminal blocked-report escalations from ask_question refusal banner":
	# https://github.com/dmitry-ai/harness/issues/1165
	# @used-by :meth:`Df.Harness.Aspect.Checks.RefusalBannerCheck.RefusalBannerCheck.evaluate()`
	# @used-by tests/101–120/113.py::T113::t2
	@classmethod
	def validate_terminal_escalation_response(cls, text: str, ctx: Mapping[str, Any] | None=None) -> list[str]:
		from Df.Harness.Grounding.HeadingTreeParser import HeadingTreeParser
		from Df.Harness.Meta.HeaderRenderer import HeaderRenderer
		c = ctx if isinstance(ctx, Mapping) else {}
		lines = HeaderRenderer.strip_leading(str(text or '')).replace('\r\n', '\n').split('\n')
		if not cls.__has_unfinished_banner(lines):
			r = [f'FILE-6 terminal escalation banner: Verified terminal blocked-report escalation must start at byte 0 with "{cls.UNFINISHED_BORDER}" / "{cls.UNFINISHED_LINE_2}" / "{cls.UNFINISHED_BORDER}" followed by the 3-line terminal passport (Scope:, Trigger:, State:) and section "# 1".']
		else:
			rest = '\n'.join(lines[3:])
			roots = HeadingTreeParser(rest).parse()
			pre = [ln.strip() for ln in rest.splitlines()[:(roots[0].line_no - 1 if roots else len(rest.splitlines()))] if ln.strip()]
			r = cls.__validate_terminal_passport(pre, c.get('expected_trigger'))
			if not cls.__is_first_section(roots):
				r.append('FILE-6 terminal escalation banner: Section "# 1" must follow the 3-line terminal passport immediately.')
			elif not roots[0].full_body.strip():
				r.append('FILE-6 terminal escalation banner: Section "# 1" must list the blocked open issue(s) and unfinished items.')
			else:
				r.extend(cls.__section_ref_errors(f'{roots[0].title}\n{roots[0].full_body}'.replace('\\', '/').lower(), c.get('unresolved_actions') or (), c.get('deferred_children') or (), c.get('blocked_urls') or ()))
		return r
	# 2026-12-28
	# "Decouple verified terminal blocked-report escalations from ask_question refusal banner":
	# https://github.com/dmitry-ai/harness/issues/1165
	# @used-by :meth:`Df.Harness.Gate.RefusalBannerSpecification.RefusalBannerSpecification.validate_unfinished_work_response()`
	@classmethod
	def validate_unfinished_work_response(cls, text: str, *, unresolved_actions: Sequence[Mapping[str, Any]]=(), deferred_children: Sequence[str]=(), unfinished_items: Sequence[str]=()) -> list[str]:
		from Df.Harness.Meta.HeaderRenderer import HeaderRenderer
		lines = HeaderRenderer.strip_leading(str(text or '')).replace('\r\n', '\n').split('\n')
		hint = ' Unfinished items: ' + '; '.join((str(x).strip() for x in unfinished_items[:5] if str(x).strip())) + '.' if unfinished_items else ''
		if not cls.__has_unfinished_banner(lines):
			r = [f'FILE-6 unfinished-work refusal banner: Any response with unresolved mutating denials, deferred work, or user-delegated steps must start at byte 0 with "{cls.UNFINISHED_BORDER}" / "{cls.UNFINISHED_LINE_2}" / "{cls.UNFINISHED_BORDER}" (zero leading prose or blank lines) followed by section "# 1" listing all unfinished items.{hint}']
		else:
			r = cls.__validate_unfinished_section('\n'.join(lines[3:]), unresolved_actions, deferred_children)
		return r
