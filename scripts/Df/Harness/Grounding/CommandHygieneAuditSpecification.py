# 2026-12-21 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-21 "Implement conditional one-line clean companion tracks and Command-Line Hygiene audit": https://github.com/dmitry-ai/harness/issues/808
from __future__ import annotations
from pathlib import Path
from typing import Any
from Df.Harness.Grounding.HeadingNode import HeadingNode
from Df.Harness.Grounding.HeadingNumberingSpecification import HeadingNumberingSpecification
import json
import re
_CLEAN_TEXT_RE = re.compile(r'(?i)(?:\bverified_clean\b|\bчисто\b|\bclean\b|(?:0|zero|ноль|нуль|без|нет|отсутствуют)\s+(?:нарушени\w*|обход\w*|сбо[еяй]\w*|ошиб\w*|отказ\w*|проблем\w*|инцидент\w*|таймаут\w*|violations?|bypasses?|failures?|errors?|denials?|timeouts?|issues?|incidents?)|(?:нарушени\w*|обход\w*|сбо[еяй]\w*|ошиб\w*|отказ\w*|проблем\w*|инцидент\w*|таймаут\w*)\s+(?:не\s+(?:зафиксирован\w*|выявлен\w*|обнаружен\w*|было)|нет|отсутствуют)|\bno\s+(?:violations?|bypasses?|failures?|errors?|denials?|timeouts?|issues?|incidents?)\b)')
_CMD_HYGIENE_RE = re.compile(r'(?i)(?:работа\s+с\s+(?:командной\s+строкой|консолью|терминалом)|гигиена\s+(?:командной\s+строки|консоли|cli)|аудит\s+(?:командной\s+строки|консоли|cli)|ошибки\s+(?:командной\s+строки|консоли)|command[- ]line\s+(?:hygiene|audit|errors?|failures?|usage)|(?:cli|shell|console)\s+(?:hygiene|audit))')
_JOURNAL_TRACK_RE = re.compile(r'(?i)(?:целостност\w*\s+журнал\w*|журнал\w*\s+ꙮ|аудит\s+журнал\w*|обход\w*\s+журнал\w*|journal\s*(?:&|and)?\s*reporting\s+integrity|journal\s+integrity|\bfile-3\b)')
_KEYS = {
	'edit_tools': ('apply_patch', 'edit_file', 'multi_replace_file_content', 'replace_file_content', 'write_file', 'write_to_file'),
	'file3': ('file3_violations', 'journal_bypass', 'journal_violations', 'orphan_reservations', 'unprepared_delivery'),
	'harness_clis': ('df_github_issue.py', 'harness.py', 'upwork_project.py', 'validate_step.py'),
	'incidents': ('cli_failures', 'command_hygiene_failures', 'hook_crashes', 'incidents', 'pretool_denials', 'timeout_fallbacks'),
}
_POINT_SPECS = (('where and what errors occurred', re.compile(r'(?i)(?:где\s+и\s+какие|какие\s+ошибки|where\s+and\s+what|what\s+errors?|exit\s*(?:code|status)\s*[=:]?\s*[1-9]|\brc\s*=\s*[1-9]|pretooluse|timeout_fallback|timeout_deny|snapshot_promote|шаг\w*\s*\d+|step\s*\d+|`[^`\n]{3,}`|«[^»]{4,}»)')), ('why they occurred', re.compile(r'(?i)(?:почему|причин\w*|из-за|потому\s+что|вызван\w*|обусловлен\w*|root\s+cause|\bwhy\b|\bcause[ds]?\b|\breason\b|because\b|due\s+to\b)')), ('how to eliminate them systemically', re.compile(r'(?i)(?:как\s+системно|системн\w*\s+(?:устран\w*|исправ\w*|решени\w*|мер\w*|защит\w*)|устран\w*\s+системно|предотврат\w*|systemic\w*\s+(?:fix|eliminat\w*|prevent\w*|remediat\w*|guard\w*|solution)|how\s+to\s+(?:eliminate|prevent|fix)|eliminate\s+[^\n]{0,40}systemic|guardrail|pre-?tool\s+gate|code-outline|active_worktrees)')))
_PRETOOL_DENY_RE = re.compile(r'(?im)(?:tool\s+call\s+denied\s+by\s+pre-?tool\s+hook|pre-?tool(?:\s+use)?\s+hook[^\n]{0,60}(?:denied|rejected|blocked)|(?:denied|rejected|blocked)\s+by\s+pre-?tool(?:\s*use)?(?:\s+hook)?|\bpretooluse\b[^\n]{0,60}(?:denied|rejected|blocked)|^REJECTED\s*[:(\[]|decision["\']?\s*[:=]\s*["\']?deny\b)')
_TIMEOUT_RE = re.compile(r'(?i)(?:\btimeout_fallback\b|watchdog\s+timeout|(?:command|process|step|tool|execution)\s+timed\s+out|\btimed\s+out\s+after\s+\d+)')
_TOOL_ERR_HEAD_RE = re.compile(r'(?i)^\s*(?:encountered\s+error|error\s*:|tool\s+call\s+denied|pre-?tool(?:\s+use)?\s+hook|rejected\s*[:(\[]|hook\s+(?:denied|rejected|blocked)|timeout_fallback|watchdog\s+timeout|(?:command|process|step|tool|execution)\s+timed\s+out|\{[^\n]{0,300}"decision"\s*:\s*"deny")')
class CommandHygieneAuditSpecification:
	# @used-by :meth:`CommandHygieneAuditSpecification.audit_blocks()`
	@classmethod
	def __check_hygiene_block(cls, blk: dict[str, Any], actionable: list[dict[str, Any]], errs: list[str]) -> None:
		if blk.get('is_oneline_clean') and actionable:
			det = actionable[0]['detail']
			errs.append(f'DOC-5 / COMMAND_HYGIENE_ONELINE_CLEAN_REJECTED: One-line verified_clean closure for Command-Line Hygiene is forbidden when {len(actionable)} real CLI/hook failure(s) occurred in this turn ({det}); provide a 3-point analysis (where/what errors, why they occurred, how to eliminate systemically)')
		elif (not blk.get('is_oneline_clean')) and (actionable or blk.get('is_command_hygiene_report')):
			body = str(blk.get('clean_body') or '') or '\n'.join((f'{v[0]}\n{v[1]}' for v in (blk.get('sections') or {}).values()))
			missing = cls.missing_three_point_items(body)
			if missing:
				miss_s = ', '.join(missing)
				errs.append(f'DOC-5 / COMMAND_HYGIENE_MISSING_POINTS: Command-Line Hygiene analysis must substantively cover all 3 points (missing: {miss_s})')
	# 2026-12-23 "Add observability for snapshot_promote failures and timeout_fallback/timeout_deny spikes (WT-6)": https://github.com/dmitry-ai/harness/issues/842
	# @used-by :meth:`CommandHygieneAuditSpecification.__inspect_cmd()`
	# @used-by :meth:`CommandHygieneAuditSpecification.__record_bg_hit()`
	@staticmethod
	def __classify_infra_failure(cmd: str, out_txt: str, exit_code: int | None) -> dict[str, Any] | None:
		from Df.Harness.Perf.CommandIncidentClassifier import CommandIncidentClassifier
		return CommandIncidentClassifier.classify_command_output(cmd, out_txt, exit_code)
	# 2026-12-23 "Add observability for snapshot_promote failures and timeout_fallback/timeout_deny spikes (WT-6)": https://github.com/dmitry-ai/harness/issues/842
	# @used-by :meth:`CommandHygieneAuditSpecification.detect_cli_failures()`
	@staticmethod
	def __collect_hook_timeout_incidents(tc: dict[str, Any], rows: list[dict[str, Any]] | None=None) -> list[dict[str, Any]]:
		from Df.Harness.Perf.CommandIncidentClassifier import CommandIncidentClassifier
		return CommandIncidentClassifier.collect_turn_timeout_incidents(tc, rows=rows)
	# @used-by :meth:`CommandHygieneAuditSpecification.detect_cli_failures()`
	@classmethod
	def __collect_trace_failures(cls, turn: dict[str, Any] | None, native: dict[str, Any] | None) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
		from Df.Harness.lib.hook_crash_ops import dfh_load_turn_rows
		from Df.Harness.lib.trace import dfh_row_outputs
		rows, hits, bg_map, last_edit = (dfh_load_turn_rows(native, turn), [], {}, '')
		for pos, row in enumerate(rows):
			calls = [c for c in (row.get('tool_calls') or ()) if isinstance(c, dict)]
			outs = dfh_row_outputs(rows, pos) if calls else []
			for idx, call in enumerate(calls):
				last_edit = cls.__update_edit_kind(call, last_edit)
				cls.__inspect_call(call, outs[idx] if idx < len(outs) else '\n'.join(outs), last_edit, bg_map, hits)
		cls.__record_bg_failures(rows, bg_map, hits)
		return (hits, rows)
	# @used-by :meth:`CommandHygieneAuditSpecification.extract_companion_block()`
	@staticmethod
	def __has_doc5_meta_child(node: HeadingNode, is_mixed: bool) -> bool:
		return any(((3 == ch.level and bool(nums) and 1 == nums[-1] and ('метадан' in ch.title.lower() or 'metadata' in ch.title.lower() or ('```json' in ch.full_body and any((k in ch.full_body for k in ('"Issue"', '"Project"', '"Time"')))))) if is_mixed else (2 == ch.level and bool(nums) and 0 == nums[-1]) for ch in node.children for tok in (HeadingNumberingSpecification.parse_heading_token(ch.title),) for nums in (tok['nums'] if None is not tok and 'arabic' == tok['family'] else (),)))
	# @used-by :meth:`CommandHygieneAuditSpecification.__collect_trace_failures()`
	@classmethod
	def __inspect_call(cls, call: dict[str, Any], out_txt: str, last_edit: str, bg_map: dict[str, tuple[str, str]], hits: list[dict[str, Any]]) -> None:
		from Df.Harness.lib.trace import dfh_cmd_from_call
		cmd = dfh_cmd_from_call(call)
		if cmd:
			cls.__inspect_cmd(cmd, out_txt, last_edit, bg_map, hits)
		elif _TOOL_ERR_HEAD_RE.search(out_txt):
			cname = call.get('name') or 'tool'
			if _PRETOOL_DENY_RE.search(out_txt):
				hits.append({'detail': f'PreToolUse denial on {cname}', 'harness_cli_only': False, 'kind': 'pretool_denial'})
			elif _TIMEOUT_RE.search(out_txt):
				hits.append({'detail': f'timeout_fallback on {cname}', 'harness_cli_only': False, 'kind': 'timeout_fallback'})
	# @used-by :meth:`CommandHygieneAuditSpecification.__inspect_call()`
	@classmethod
	def __inspect_cmd(cls, cmd: str, out_txt: str, last_edit: str, bg_map: dict[str, tuple[str, str]], hits: list[dict[str, Any]]) -> None:
		from Df.Harness.Tdd.OutcomeParser import OutcomeParser
		out = OutcomeParser(out_txt).parse()
		rc = out.get('exit_code')
		if out.get('background_task_id'):
			bg_map[str(out['background_task_id'])] = (cmd, last_edit)
		elif None is rc and _PRETOOL_DENY_RE.search(out_txt):
			hits.append({'detail': 'PreToolUse denial on run_command', 'harness_cli_only': False, 'kind': 'pretool_denial'})
		elif rc in (None, 124) and _TIMEOUT_RE.search(out_txt):
			hits.append({'detail': 'timeout_fallback on run_command', 'harness_cli_only': False, 'kind': 'timeout_fallback'})
		elif None is not (promo := cls.__classify_infra_failure(cmd, out_txt, rc)):
			hits.append(promo)
		elif cls.__is_real_cmd_failure(cmd, out, last_edit):
			is_to = bool(_TIMEOUT_RE.search(out_txt))
			hits.append({'detail': f"{'timeout_fallback on ' + cmd[:90] if is_to else cmd[:100] + f' (exit {rc})'}", 'harness_cli_only': (not is_to) and cls.__is_harness_cli(cmd), 'kind': 'timeout_fallback' if is_to else 'exit_nonzero'})
	# @used-by :meth:`CommandHygieneAuditSpecification.__inspect_cmd()`
	# @used-by :meth:`CommandHygieneAuditSpecification.__record_bg_hit()`
	@staticmethod
	def __is_harness_cli(cmd: str) -> bool:
		from Df.Harness.Command.CommandParser import CommandParser
		return any((Path(str((inv.python_target if inv.is_python and 'script' == inv.python_target_kind else inv.raw_executable) or '').replace('\\', '/')).name.lower() in _KEYS['harness_clis'] for inv in CommandParser.parse_all(cmd)))
	# @used-by :meth:`CommandHygieneAuditSpecification.__inspect_cmd()`
	# @used-by :meth:`CommandHygieneAuditSpecification.__record_bg_hit()`
	@staticmethod
	def __is_real_cmd_failure(cmd: str, out: dict[str, Any], last_edit: str) -> bool:
		from Df.Harness.Grounding.Doc5RequirementChecker import Doc5RequirementChecker
		from Df.Harness.Tdd.CommandInspector import CommandInspector
		rc = out.get('exit_code')
		excl = Doc5RequirementChecker.match_excluded_cli(cmd)
		is_diag = None is not excl and excl not in ('pytest', 'unittest')
		is_red = bool(CommandInspector(cmd).classify_test_command().get('has_ordinary_test')) and (not out.get('is_invocation_error')) and 'prod' != last_edit
		return None is not rc and 0 != rc and (not is_diag) and (not is_red)
	# @used-by :meth:`CommandHygieneAuditSpecification.detect_cli_failures()`
	# @used-by :meth:`CommandHygieneAuditSpecification.has_file3_violations()`
	@staticmethod
	def __load_jsonl_incidents(tc: dict[str, Any]) -> list[dict[str, Any]]:
		raw_rt, tstate = (tc.get('root'), tc.get('turn_state'))
		tkey = str(tstate.get('key') or '').strip() if isinstance(tstate, dict) else ''
		fp = Path(raw_rt).resolve() / '\ua616/data/telemetry/turn-incidents.jsonl' if tkey and raw_rt and str(raw_rt).strip() else None
		r: list[dict[str, Any]] = []
		for ln in (fp.read_text(encoding='utf-8', errors='replace').splitlines() if None is not fp and fp.is_file() else ()):
			if ln.strip():
				try:
					obj = json.loads(ln)
				except ValueError:
					continue
				if isinstance(obj, dict) and tkey == str(obj.get('turn_key') or '').strip():
					r.append(obj)
		return r
	# @used-by :meth:`CommandHygieneAuditSpecification.detect_cli_failures()`
	@staticmethod
	def __normalize_incident(it: Any) -> dict[str, Any] | None:
		kind = str(it.get('kind') or 'incident').strip().lower() if isinstance(it, dict) else ('incident' if isinstance(it, str) and it.strip() else '')
		skip = (not kind) or (isinstance(it, dict) and ('tdd_red' == kind or bool(it.get('expected_red')) or kind in ('file3_violation', 'journal_bypass', 'journal_integrity')))
		det = (str(it.get('detail') or it.get('error') or it.get('command') or kind) if isinstance(it, dict) else str(it).strip())[:120]
		return None if skip else {'detail': det, 'harness_cli_only': False, 'kind': kind}
	# @used-by :meth:`CommandHygieneAuditSpecification.__update_edit_kind()`
	@staticmethod
	def __parse_edit_args(raw_a: Any) -> dict[str, Any]:
		r: dict[str, Any] = {}
		if isinstance(raw_a, dict):
			r = raw_a
		elif isinstance(raw_a, str) and raw_a.strip().startswith('{'):
			try:
				parsed = json.loads(raw_a)
				r = parsed if isinstance(parsed, dict) else {}
			except ValueError:
				r = {}
		return r
	# @used-by :meth:`CommandHygieneAuditSpecification.__collect_trace_failures()`
	@classmethod
	def __record_bg_failures(cls, rows: list[dict[str, Any]], bg_map: dict[str, tuple[str, str]], hits: list[dict[str, Any]]) -> None:
		from Df.Harness.Tdd.OutcomeParser import OutcomeParser
		for row in rows:
			m_fin = OutcomeParser.BG_TASK_FINISHED_RE.search(str(row.get('content') or '')) if row.get('type') in ('EPHEMERAL_MESSAGE', 'SYSTEM_MESSAGE', 'GENERIC') else None
			if None is not m_fin and m_fin.group(1).strip() in bg_map:
				cmd, edit_k = bg_map[m_fin.group(1).strip()]
				cls.__record_bg_hit(cmd, edit_k, m_fin.group(2), hits)
	# 2026-12-23 "Add observability for snapshot_promote failures and timeout_fallback/timeout_deny spikes (WT-6)": https://github.com/dmitry-ai/harness/issues/842
	# @used-by :meth:`CommandHygieneAuditSpecification.__record_bg_failures()`
	@classmethod
	def __record_bg_hit(cls, cmd: str, edit_k: str, res_txt: str, hits: list[dict[str, Any]]) -> None:
		from Df.Harness.Tdd.OutcomeParser import OutcomeParser
		out = OutcomeParser(res_txt).parse()
		if out.get('exit_code') in (None, 124) and _TIMEOUT_RE.search(res_txt):
			hits.append({'detail': f'timeout_fallback on {cmd[:90]}', 'harness_cli_only': False, 'kind': 'timeout_fallback'})
		elif None is not (promo := cls.__classify_infra_failure(cmd, res_txt, out.get('exit_code'))):
			hits.append(promo)
		elif cls.__is_real_cmd_failure(cmd, out, edit_k):
			is_to = bool(_TIMEOUT_RE.search(res_txt))
			hits.append({'detail': f'timeout_fallback on {cmd[:90]}' if is_to else f'{cmd[:100]} (bg exit nonzero)', 'harness_cli_only': (not is_to) and cls.__is_harness_cli(cmd), 'kind': 'timeout_fallback' if is_to else 'exit_nonzero'})
	# @used-by :meth:`CommandHygieneAuditSpecification.__collect_trace_failures()`
	@classmethod
	def __update_edit_kind(cls, call: dict[str, Any], last_edit: str) -> str:
		from agent_tools.tdd.classifier import classify_code_path
		raw_a = call.get('args', call.get('arguments', {})) if str(call.get('name') or '').split('.')[-1] in _KEYS['edit_tools'] else {}
		args = cls.__parse_edit_args(raw_a)
		raw_p = str(args.get('Path') or args.get('TargetFile') or args.get('path') or args.get('file_path') or '').strip()
		kind = classify_code_path(raw_p) if raw_p else ''
		return 'test' if 'test' == kind else ('prod' if 'production' == kind else last_edit)
	# @used-by :meth:`Df.Harness.Grounding.DfAnalysisValidator.DfAnalysisValidator.__check_mixed_blocks()`
	# @used-by :meth:`Df.Harness.Grounding.DfAnalysisValidator.DfAnalysisValidator.__check_problem_blocks()`
	# @used-by :meth:`Df.Harness.Grounding.DfAnalysisValidator.DfAnalysisValidator.__dispatch_mode()`
	# @used-by :meth:`test_snapshot_promote_incident_observability.SnapshotPromoteIncidentObservabilityTests.test_01_snapshot_promote_and_phase2_failures_classified_actionable_without_receipts()`
	@classmethod
	def audit_blocks(cls, blocks: list[dict[str, Any]], turn_context: dict[str, Any] | None, *, mode: str='problem') -> list[str]:
		errs, cli_fails, has_f3, has_hygiene = ([], cls.detect_cli_failures(turn_context), cls.has_file3_violations(turn_context), False)
		actionable = [f for f in cli_fails if not f['harness_cli_only']]
		for blk in blocks:
			track = blk.get('companion_track') or cls.classify_companion_track(str(blk.get('header') or ''))
			if 'journal_reporting' == track and blk.get('is_oneline_clean') and has_f3:
				errs.append('DOC-5 / JOURNAL_ONELINE_CLEAN_REJECTED: One-line verified_clean closure for Journal & Reporting Integrity is forbidden when FILE-3 / Journal violations exist in turn_context; provide full ## 0..## 4 analysis')
			elif 'command_hygiene' == track:
				has_hygiene = True
				cls.__check_hygiene_block(blk, actionable, errs)
		if mode in ('problem', 'mixed_problem') and (not has_hygiene) and actionable:
			det = actionable[0]['detail']
			errs.append(f'DOC-5 / COMMAND_HYGIENE_REQUIRED: Turn recorded {len(actionable)} real CLI/hook failure(s) ({det}); include a Command-Line Hygiene ("Работа с командной строкой") 3-point analysis covering (1) where/what errors occurred, (2) why they occurred, and (3) how to eliminate them systemically')
		return errs
	# @used-by :meth:`CommandHygieneAuditSpecification.audit_blocks()`
	# @used-by :meth:`CommandHygieneAuditSpecification.extract_companion_block()`
	# @used-by :meth:`Df.Harness.Grounding.MixedTurnProblemSchema.MixedTurnProblemSchema.__append_top_companions()`
	# @used-by :meth:`Df.Harness.Grounding.MixedTurnProblemSchema.MixedTurnProblemSchema.__check_top_h1()`
	# @used-by :meth:`Df.Harness.Grounding.ProblemTrackAuditor.ProblemTrackAuditor.__block_track_matches()`
	# @used-by :meth:`Df.Harness.Grounding.ProblemTrackAuditor.ProblemTrackAuditor.audit()`
	@staticmethod
	def classify_companion_track(title: str) -> str | None:
		_, body = HeadingNumberingSpecification.strip_heading_prefix(title or '')
		return 'command_hygiene' if _CMD_HYGIENE_RE.search(body) else ('journal_reporting' if _JOURNAL_TRACK_RE.search(body) else None)
	# @used-by :meth:`CommandHygieneAuditSpecification.audit_blocks()`
	# @used-by :meth:`test_command_hygiene_and_oneline_clean_tracks.CommandHygieneAndOnelineCleanTracksTests.test_06_r1_consumer_roundtrip_evaluator_blocked_report_resolver_replay_and_fenced_json_hygiene()`
	# @used-by :meth:`test_command_hygiene_and_oneline_clean_tracks.CommandHygieneAndOnelineCleanTracksTests.test_07_r2_no_false_positive_on_read_file_or_exit0_stdout_and_stateless_jsonl_isolation()`
	# @used-by :meth:`test_command_hygiene_and_oneline_clean_tracks.CommandHygieneAndOnelineCleanTracksTests.test_08_r3_red_tdd_and_diag_cli_mentioning_timeout_exempt_and_malformed_json_or_write_to_file_safe()`
	# @used-by :meth:`test_snapshot_promote_incident_observability.SnapshotPromoteIncidentObservabilityTests.test_01_snapshot_promote_and_phase2_failures_classified_actionable_without_receipts()`
	# @used-by :meth:`test_snapshot_promote_incident_observability.SnapshotPromoteIncidentObservabilityTests.test_02_fallback_spike_surfaces_warning_without_blocking_merge_and_turn_timeouts_surface()`
	# @used-by :meth:`test_snapshot_promote_incident_observability.SnapshotPromoteIncidentObservabilityTests.test_04_worktree_merger_e2e_fallback_spike_warns_without_blocking_and_row_window_works()`
	# @used-by :meth:`test_snapshot_promote_incident_observability.SnapshotPromoteIncidentObservabilityTests.test_05_turn_scanner_window_priority_stage_disclosure_recovery_parity_truncation_and_ps_vars()`
	@classmethod
	def detect_cli_failures(cls, turn_context: dict[str, Any] | None) -> list[dict[str, Any]]:
		tc = turn_context if isinstance(turn_context, dict) else {}
		raw = [*cls.__load_jsonl_incidents(tc), *(it for src in (tc, tc.get('turn'), tc.get('turn_state')) if isinstance(src, dict) for k in _KEYS['incidents'] if isinstance(src.get(k), list) for it in src[k])] if tc else []
		turn, native = (tc.get('turn'), tc.get('native'))
		trace, rows = cls.__collect_trace_failures(turn, native) if isinstance(turn, dict) and 'standalone' != turn.get('turn_id') and isinstance(native, dict) else ([], [])
		timeouts = cls.__collect_hook_timeout_incidents(tc, rows=rows) if tc else []
		return [*[n for it in raw if None is not (n := cls.__normalize_incident(it))], *trace, *timeouts]
	# @used-by :meth:`Df.Harness.Grounding.MixedTurnProblemSchema.MixedTurnProblemSchema.__append_top_companions()`
	# @used-by :meth:`Df.Harness.Grounding.MixedTurnProblemSchema.MixedTurnProblemSchema.__extract_problem()`
	# @used-by :meth:`Df.Harness.Grounding.StandaloneProblemSchema.StandaloneProblemSchema.__process_h1()`
	@classmethod
	def extract_companion_block(cls, node: HeadingNode, *, is_mixed: bool=False, index: int=0) -> dict[str, Any] | None:
		track = cls.classify_companion_track(node.title)
		body = node.full_body.strip() if None is not track and (not cls.__has_doc5_meta_child(node, is_mixed)) else ''
		non_empty = [ln for ln in body.splitlines() if ln.strip()]
		is_clean = bool(body) and (not node.children) and 1 <= len(non_empty) <= 2 and 400 >= len(body) and bool(_CLEAN_TEXT_RE.search(body))
		return {'clean_body': body, 'companion_track': track, 'desc_node': None, 'header': node.title, 'index': index, 'is_command_hygiene_report': (not is_clean) and 'command_hygiene' == track, 'is_mixed': is_mixed, 'is_nested': True, 'is_oneline_clean': is_clean, 'is_triage_only': False, 'sec1_node': None, 'sections': {}, 'slots': {}} if is_clean or ('command_hygiene' == track and bool(body)) else None
	# @used-by :meth:`CommandHygieneAuditSpecification.audit_blocks()`
	# @used-by :meth:`test_command_hygiene_and_oneline_clean_tracks.CommandHygieneAndOnelineCleanTracksTests.test_07_r2_no_false_positive_on_read_file_or_exit0_stdout_and_stateless_jsonl_isolation()`
	@classmethod
	def has_file3_violations(cls, turn_context: dict[str, Any] | None) -> bool:
		tc = turn_context if isinstance(turn_context, dict) else {}
		srcs = [s for s in (tc, tc.get('turn'), tc.get('turn_state')) if isinstance(s, dict)]
		return bool(tc) and (any((isinstance(s.get(k), dict) and False is s[k].get('verified') for s in srcs for k in ('file3_check', 'journal_integrity_check'))) or any((bool(s.get(k)) for s in srcs for k in _KEYS['file3'])) or any((str(it.get('kind') or '').strip().lower() in ('file3_violation', 'journal_bypass', 'journal_integrity') for it in cls.__load_jsonl_incidents(tc))))
	# @used-by :func:`Df.Harness.lib.blocked_report_ops._extract_doc5_issue_urls()`
	# @used-by :meth:`Df.Harness.Aspect.Providers.HeadingTreeProvider.HeadingTreeProvider.block_entries()`
	# @used-by :meth:`Df.Harness.Grounding.DfAnalysisValidator.DfAnalysisValidator.__check_mixed_blocks()`
	# @used-by :meth:`Df.Harness.Grounding.DfAnalysisValidator.DfAnalysisValidator.__check_problem_blocks()`
	@staticmethod
	def is_companion_shorthand(block: dict[str, Any]) -> bool:
		return bool(block.get('is_oneline_clean') or block.get('is_command_hygiene_report'))
	# @used-by :meth:`CommandHygieneAuditSpecification.__check_hygiene_block()`
	@staticmethod
	def missing_three_point_items(text: str) -> list[str]:
		body = (text or '').strip()
		return [label for label, _ in _POINT_SPECS] if 60 > len(body) else [label for label, pat in _POINT_SPECS if not pat.search(body)]