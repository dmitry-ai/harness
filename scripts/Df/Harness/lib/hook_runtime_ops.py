# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Core.lib.array.first import df_last
# 2026-12-27
# "Introduce RFC 8259 LF-only JsonlLineCodec across core trace readers":
# https://github.com/dmitry-ai/harness/issues/1102
from Df.Harness.Codec.JsonlLineCodec import JsonlLineCodec
import json
import re
# 2026-11-26 "Move turn lifecycle subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/383
ABBREVIATIONS = '\\b(?:\\u0433|\\u0433\\u0433|\\u0442\\.\\u0434|\\u0442\\.\\u043f|\\u0441\\u043c|\\u0438\\u043c|\\u0434\\u0440|\\u043f\\u0440|\\u0443\\u043b|\\u0434|\\u043a\\u0432|\\u0440\\u0438\\u0441|\\u0442\\u0430\\u0431\\u043b|\\u0441\\u0442|\\u043f|\\u0447|\\u0440\\u0443\\u0431|\\u0442\\u044b\\u0441|\\u043c\\u043b\\u043d|\\u043c\\u043b\\u0440\\u0434|\\u0430\\u043d\\u0433\\u043b|\\u0440\\u0443\\u0441|\\u043d\\u0430\\u043f\\u0440|\\u043e\\u043a|vs|Mr|Mrs|Ms|Dr|St|Inc|Ltd|Co|Jr|Sr|e\\.g|i\\.e)\\.'
ABBR_RE = re.compile(ABBREVIATIONS, re.IGNORECASE)
# 2026-12-02 "Implement TurnBudgetPreToolGate with TurnBudgetCounter and code-workspace ceilings": https://github.com/dmitry-ai/harness/issues/521
# 2026-12-02 "Implement one-shot lite lease store and user-authorized CLI commands": https://github.com/dmitry-ai/harness/issues/524
# 2026-12-02 "Implement StallCircuitState and StallCircuitGate zero-progress loop detector": https://github.com/dmitry-ai/harness/issues/537
# 2026-12-08 "Implement stdlib ActiveTurnPointer and hook sidecar lifecycle": https://github.com/dmitry-ai/harness/issues/631
# 2026-12-24 "Memoize WorktreeScope extraction and scope caches in PreToolUse TDD path": https://github.com/dmitry-ai/harness/issues/877
# 2026-12-27 "Scope WorktreeIsolationGate concurrency per repository and allow disjoint dirty files in DirtyMainChecker": https://github.com/dmitry-ai/harness/issues/1010
# 2026-12-27 "Implement unfinished-work refusal ledger and semantic completion classifier core": https://github.com/dmitry-ai/harness/issues/1024
# 2026-12-27
# "Implement core Emergency Mode store and PreToolUse filter bypass":
# https://github.com/dmitry-ai/harness/issues/1134
# 2026-12-29
# "Implement FreestyleOverrideStore policy preset and CLI":
# https://github.com/dmitry-ai/harness/issues/1283
AUX_TURN_SUFFIXES = ('-recovery.json', '-checkpoint-recovery.json', '-violation-recovery.json', '-similar-exemptions.json', '-ratchet-ok.json', '-mechanical-exempt.json', 'pending-sync.json', '-trace-index.json', '-budget.json', '-lite-override.json', '-emergency.json', '-freestyle.json', '-stall.json', '-active-context.json', '-tdd-checkpoint.json', '-issue-first-checkpoint.json', '-repo-touches.json', '-unresolved-actions.json')
MULTI_SENT_RE = re.compile('(?:[\\u0410-\\u044f\\u0401\\u0451A-Za-z0-9\\u00ab\\u00bb"(),:-]+\\s+){2,}[\\u0410-\\u044f\\u0401\\u0451A-Za-z0-9]+[.!?]\\s+[\\u0410-\\u042f\\u0401A-Z][a-z\\u0430-\\u044f\\u0451A-Za-z0-9]')
# 2026-11-29 "Enforce one-way legacy ratchet on edits to existing Markdown files in MarkdownSlopGate and ResponseAuditor": https://github.com/dmitry-ai/harness/issues/470
_ANCHOR_LINE_RE = re.compile("^<a\\s+name=['\"][^'\"]+['\"]>\\s*</a>$")
_FENCE_RE = re.compile('^(`{3,}|~{3,})')
_WF_BOLD_BULLET_RE = re.compile('^[-*]\\s+\\*\\*[^*]+\\*\\*')
_WF_BOLD_SENT_RE = re.compile('[A-Za-z\\u0410-\\u042f\\u0430-\\u044f\\u0401\\u0451]{3,}[.!?]\\s+[A-Z\\u0410-\\u042f\\u0401][a-z\\u0430-\\u044f\\u0451]{2,}\\s+\\S+.*[.!?]\\s*$')
_WF_PROSE_SENT_RE = re.compile('(?:[\\u0410-\\u042f\\u0430-\\u044f\\u0401\\u0451A-Za-z0-9\\u00ab\\u00bb"(),:-]+\\s+){3,}[\\u0410-\\u042f\\u0430-\\u044f\\u0401\\u0451A-Za-z]{3,}[.!?]\\s+[A-Z\\u0410-\\u042f\\u0401][a-z\\u0430-\\u044f\\u0451]{2,}\\s+[\\u0410-\\u042f\\u0430-\\u044f\\u0401\\u0451A-Za-z0-9]+\\s+[\\u0410-\\u042f\\u0430-\\u044f\\u0401\\u0451A-Za-z0-9]+')
# @used-by :func:`_scan_hook_line()`
# @used-by :func:`_scan_workflow_line()`
def _clean_doc4_line(text: str, *, ignore_case: bool) -> str:
	cleaned = re.sub('`[^`]*`', 'code', text)
	cleaned = re.sub('\\[([^\\]]+)\\]\\([^)]+\\)', '\\1', cleaned)
	cleaned = re.sub('\\u00ab[^\\u00bb]*\\u00bb', '\u00abquote\u00bb', cleaned)
	return re.sub(ABBREVIATIONS, 'abbr', cleaned, flags=re.IGNORECASE if ignore_case else 0)
# @used-by :func:`dfh_scan_doc4_sentence_issues()`
def _dispatch_doc4_line(mode: str, idx: int, line: str, stripped: str, lines: list[str], issues: list[str]) -> None:
	# 2026-11-29 "Enforce one-way legacy ratchet on edits to existing Markdown files in MarkdownSlopGate and ResponseAuditor": https://github.com/dmitry-ai/harness/issues/470
	if 'hook' == mode and (not stripped.startswith(('#', '|', '---', '===', '>'))) and (not _ANCHOR_LINE_RE.fullmatch(stripped)):
		_scan_hook_line(idx, line, stripped, lines, issues)
	elif 'workflow' == mode and (not stripped.startswith(('#', '>', '|'))):
		_scan_workflow_line(idx + 1, stripped, issues)
# 2026-12-27
# "Enforce fail-closed StopGate with corrupt-transcript blocked-report fallback":
# https://github.com/dmitry-ai/harness/issues/1109
# @used-by :func:`dfh_find_open_turn_state_for_session()`
def _is_matching_session_turn(data: dict, cid: str, allowed: tuple[str, ...]) -> bool:
	same_cid = cid == str(data.get('conversation_id') or '').strip().lower()
	is_primary = 'child' != str(data.get('role') or 'primary').strip().lower()
	return same_cid and is_primary and str(data.get('status') or '').strip().lower() in allowed
# @used-by :func:`_dispatch_doc4_line()`
def _scan_hook_line(idx: int, line: str, stripped: str, lines: list[str], issues: list[str]) -> None:
	cleaned = _clean_doc4_line(line, ignore_case=True)
	if MULTI_SENT_RE.search(cleaned):
		issues.append(f'DOC-4 Line {idx + 1}: multiple sentences detected on a single line (rule DOC-4). Every sentence must start on a new physical line.\nFragment: {stripped[:80]}')
	if idx + 1 < len(lines):
		next_s = lines[idx + 1].strip()
		if next_s and (not next_s.startswith(('#', '```', '~~~', '---', '===', '>', '|'))) and (not re.match('^(?:[-*+]|\\d+\\.)\\s+', next_s)) and (not (line.endswith('  ') or line.endswith('\\'))):
			issues.append(f"DOC-4 Line {idx + 1}: run-on text without a CommonMark hard line break detected. The line continues to the next without a blank line or two trailing spaces ('  \\n').\nLine: {stripped[:70]}")
# @used-by :func:`_dispatch_doc4_line()`
def _scan_workflow_line(lineno: int, stripped: str, issues: list[str]) -> None:
	cleaned = _clean_doc4_line(stripped, ignore_case=False)
	if _WF_BOLD_BULLET_RE.match(stripped) and _WF_BOLD_SENT_RE.search(cleaned):
		issues.append(f'DOC-4 violation on line {lineno}: multiple sentences on a single bullet line (place each sentence on its own line or use sub-bullets)')
	elif _WF_PROSE_SENT_RE.search(cleaned):
		issues.append(f'DOC-4 violation on line {lineno}: multiple sentences on a single line (place each sentence on its own line)')
# 2026-12-27
# "Enforce fail-closed StopGate with corrupt-transcript blocked-report fallback":
# https://github.com/dmitry-ai/harness/issues/1109
# @used-by :func:`dfh_find_open_turn_state_for_session()`
def _turn_state_rank(tfile: Path, data: dict) -> tuple[int, str, str]:
	step = data.get('native_start_step')
	ts = data.get('updated_at') if data.get('updated_at') else data.get('created_at')
	return (step if int is type(step) else -1, str(ts) if ts else '', tfile.name)
# @used-by :func:`dfh_scan_doc4_sentence_issues()`
def _update_fence(stripped: str, in_fence: bool, marker: str) -> tuple[bool, str, bool]:
	m_fence = _FENCE_RE.match(stripped)
	if not m_fence:
		r = (in_fence, marker, False)
	elif not in_fence:
		r = (True, m_fence.group(1)[0], True)
	elif stripped.startswith(marker * 3):
		r = (False, '', True)
	else:
		r = (in_fence, marker, True)
	return r
# 2026-12-27
# "Enforce fail-closed StopGate with corrupt-transcript blocked-report fallback":
# https://github.com/dmitry-ai/harness/issues/1109
# @used-by :meth:`Df.Harness.Completion.CorruptTranscriptFallbackState.CorruptTranscriptFallbackState.__find_matching_state()`
# @used-by :meth:`Df.Harness.Gate.FreestyleOverrideCli.FreestyleOverrideCli.__is_active_open_turn()`
# @used-by :meth:`Df.Harness.Hook.StopGate.StopGate.__load_corrupt_ag_state_context()`
# @used-by tests/81–100/97.py::T97::t1
def dfh_find_open_turn_state_for_session(turns_dir: Path, session_id: str, *, include_prepared: bool=False) -> tuple[Path, dict] | None:
	cid = session_id.strip().lower() if isinstance(session_id, str) else ''
	r: tuple[Path, dict] | None = None
	if cid:
		allowed = ('open', 'preparation_unverified', 'prepared') if include_prepared else ('open', 'preparation_unverified')
		cands = [(_turn_state_rank(tf, data), tf, data) for tf, data in dfh_iter_turn_state_files(turns_dir, exclude_hyphen=True) if _is_matching_session_turn(data, cid, allowed)]
		if cands:
			best = max(cands, key=lambda item: item[0])
			r = (best[1], best[2])
	return r
# @used-by :func:`Df.Harness.lib.lite_lease.dfh_latest_conversation_turn()`
# @used-by :func:`Df.Harness.lib.turn_routing_ops._collect_turn_candidates()`
# @used-by :func:`dfh_find_open_turn_state_for_session()`
# @used-by :meth:`Df.Harness.Gate.ExternalWriteGate.ExternalWriteGate.__matching_open_turns()`
# @used-by :meth:`Df.Harness.Git.TransientWaitRunner.TransientWaitRunner.__active_turn_paths()`
# @used-by :meth:`Df.Harness.Issue.IssueFirstInheritor.IssueFirstInheritor.__iter_candidate_issue_nums()`
# @used-by :mod:`agent_tools.hook_runtime`
# @used-by tests/101–120/103.py::T103::t1
# @used-by tests/141–160/145.py::T145::t1
# @used-by tests/21–40/26.py::T26::t3
# @used-by tests/61–80/63.py::T63::t3
def dfh_iter_turn_state_files(turns_dir: Path, *, exclude_hyphen: bool=False) -> list[tuple[Path, dict]]:
	items: list[tuple[Path, dict]] = []
	if turns_dir.is_dir():
		for tfile in turns_dir.glob('*.json'):
			if (exclude_hyphen and '-' in tfile.stem) or tfile.name.endswith(AUX_TURN_SUFFIXES):
				continue
			try:
				data = json.loads(tfile.read_text(encoding='utf-8'))
			except (OSError, ValueError):
				continue
			if isinstance(data, dict):
				items.append((tfile, data))
	return items
# @used-by :func:`Df.Harness.lib.turn_routing_ops.dfh_read_optional_transcript_rows()`
# @used-by :func:`dfh_read_last_user_segment()`
# @used-by :meth:`Df.Harness.Completion.CorruptTranscriptFallbackState.CorruptTranscriptFallbackState.__probe_saved_transcript_error()`
# @used-by :mod:`agent_tools.hook_runtime`
# @used-by tests/81–100/97.py::T97::t1
# @used-by tests/81–100/99.py::T99::t3
def dfh_read_jsonl_dicts(path: Path, *, strict: bool=False) -> list[dict]:
	# 2026-12-27
	# "Enforce fail-closed StopGate with corrupt-transcript blocked-report fallback":
	# https://github.com/dmitry-ai/harness/issues/1109
	# 2026-12-27
	# "Introduce RFC 8259 LF-only JsonlLineCodec across core trace readers":
	# https://github.com/dmitry-ai/harness/issues/1102
	return JsonlLineCodec.read_jsonl_dicts(path, strict=strict)
# @used-by :meth:`Df.Harness.Gate.BulkSourceReadGate.BulkSourceReadGate.recent_segment_rows()`
# @used-by :meth:`Df.Harness.Gate.GateEnforcementPolicy.GateEnforcementPolicy.__resolve_routed_binding()`
# @used-by :meth:`Df.Harness.Hook.StopGate.StopGate.__load_ag_state_context()`
# @used-by :mod:`agent_tools.hook_runtime`
# @used-by tests/21–40/26.py::T26::t4
# @used-by tests/81–100/97.py::T97::t1
def dfh_read_last_user_segment(t_path: Path, *, prefer_full: bool=False, by_step_index: bool=False, strict: bool=False) -> tuple[list[dict], int | None, list[dict]]:
	full_cand = t_path.parent / 'transcript_full.jsonl'
	eff_path = full_cand if prefer_full and 'transcript.jsonl' == t_path.name and full_cand.is_file() else t_path
	# 2026-12-27
	# "Enforce fail-closed StopGate with corrupt-transcript blocked-report fallback":
	# https://github.com/dmitry-ai/harness/issues/1109
	rows = dfh_read_jsonl_dicts(eff_path, strict=strict)
	last_ref, seg = dfh_slice_after_last_user(rows, by_step_index)
	return (rows, last_ref, seg)
# @used-by :meth:`Df.Harness.Aspect.StageContext.StageContext.doc4_sentence_issues()`
# @used-by :meth:`Df.Harness.Workflow.KbAuditor.KbAuditor.doc4_sentence_issues()`
# @used-by :meth:`Df.Harness.Workflow.QuestionRefresher.QuestionRefresher.__is_doc4_clean()`
# @used-by :mod:`agent_tools.hook_runtime`
# @used-by tests/21–40/26.py::T26::t3
def dfh_scan_doc4_sentence_issues(text: str, *, mode: str='hook') -> list[str]:
	from agent_tools.statements import markdown_table_issues
	issues: list[str] = []
	if text and isinstance(text, str):
		lines = text.split('\n') if 'hook' == mode else text.splitlines()
		in_fence, marker, in_fm = (False, '', False)
		for idx, line in enumerate(lines):
			stripped = line.strip()
			if 'hook' == mode and (in_fm or (0 == idx and '---' == stripped)):
				in_fm = not (in_fm and '---' == stripped)
				continue
			in_fence, marker, toggled = _update_fence(stripped, in_fence, marker)
			if not (toggled or in_fence or (not stripped)):
				_dispatch_doc4_line(mode, idx, line, stripped, lines, issues)
		issues.extend(markdown_table_issues(text))
	return issues
# @used-by :func:`dfh_read_last_user_segment()`
# @used-by :mod:`agent_tools.hook_runtime`
def dfh_slice_after_last_user(rows: list[dict], by_step_index: bool) -> tuple[int | None, list[dict]]:
	if by_step_index:
		steps = [row['step_index'] for row in rows if 'USER_INPUT' == row.get('type') and isinstance(row.get('step_index'), int)]
		last_ref: int | None = df_last(steps)
		seg = [row for row in rows if isinstance(row.get('step_index'), int) and row['step_index'] > last_ref] if None is not last_ref else []
	else:
		last_idx = max((idx for idx, row in enumerate(rows) if 'USER_INPUT' == row.get('type')), default=-1)
		last_ref = last_idx if 0 <= last_idx else None
		seg = rows[last_idx + 1:]
	return (last_ref, seg)