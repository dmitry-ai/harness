# 2026-12-22 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-22 "Honor explicit SCOPE-1 Markdown table permission across DOC-4 gates": https://github.com/dmitry-ai/harness/issues/831
from __future__ import annotations
from collections.abc import Mapping, Sequence
from contextlib import closing
from pathlib import Path
from typing import Any
from Df.Harness.lib.grounding_md import dfh_mask_fenced_lines
import json
import re
import sqlite3
class MarkdownTablePermissionSpecification:
	__ALLOW_RE = re.compile(r'(?:(?:разрешен[оыа]?|разреша[юе]\w*|допуска[юе]\w*|допустим[оыа]?|можно(?:\s+использовать)?)\b.{0,50}\bтаблиц\w*|\bтаблиц\w*.{0,40}\b(?:разрешен[оыа]?|допустим[оыа]?|можно)|(?:используй\w*|сделай\w*|оформи\w*|выведи\w*|покажи\w*|составь\w*|представь\w*|в\s+виде|в\s+формате)\b.{0,50}\b(?:(?:markdown|маркдаун|md)[\s-]+таблиц\w*|таблиц\w*[\s-]+(?:markdown|маркдаун|md))|(?:allow(?:ed|s|ing)?|permit(?:ted|s|ting)?|may\s+use|can\s+use|use|render|format|present|output|show|make|create)\b.{0,50}\bmarkdown\s+tables?\b|\bmarkdown\s+tables?\b.{0,40}\b(?:allowed|permitted|ok|okay)\b)', re.IGNORECASE)
	__ANSWER_NAME_RE = re.compile(r'^answer-([A-Za-z0-9_.-]+)\.md$')
	__BG_YIELD_RE = re.compile(r'(?:running\s+as\s+a\s+background\s+task|created\s+the\s+following\s+subagent)', re.IGNORECASE)
	__CLAUSE_SPLIT_RE = re.compile(r'(?:(?<=[.!?])\s+|\n+|;+|,\s*(?:но|однако|а\s+не|but|however|except)\b|\s+(?:но|однако|but|however)\s+)', re.IGNORECASE)
	__DB_TABLE_RE = re.compile(r'\b(?:бд|баз[аеуы]\s+данных|sql|mysql|postgres\w*|sqlite|oracle|database|маршрутизац\w*|routing)\b', re.IGNORECASE)
	__DENY_RE = re.compile(r'(?:(?:нельзя|запрещ\w*|не\s+(?:разреш\w*|допуска\w*|используй\w*|выводи\w*|показывай\w*|оформляй\w*|делай\w*|создавай\w*|составляй\w*|представляй\w*|пиши\w*|нужн\w*|надо)|(?:do\s+not|don\'t|never|cannot|can\'t|must\s+not|should\s+not|not)\s+(?:allow\w*|permit\w*|use|render\w*|format\w*|present\w*|output\w*|show\w*|make|create\w*)|forbid\w*|prohibit\w*|disallow\w*)\b[^,\n]{0,60}\b(?:(?:markdown\s+)?tables?|таблиц\w*)|(?:без|no|without)\s+(?:каких-либо\s+|any\s+)?(?:(?:markdown|маркдаун|md)[\s-]+)?(?:tables?|таблиц\w*)|\b(?:(?:markdown\s+)?tables?|таблиц\w*)[^,\n]{0,50}\b(?:нельзя|запрещ\w*|(?:are|is)\s+not\s+(?:allowed|permitted|ok|okay)|not\s+(?:allowed|permitted)|forbidden|prohibited|disallowed))', re.IGNORECASE)
	__INLINE_CODE_RE = re.compile(r'`[^`\n]+`')
	__MD_HINT_RE = re.compile(r'\b(?:markdown|маркдаун|md)\b', re.IGNORECASE)
	__QUESTION_RE = re.compile(r'(?:\?\s*$|\bли\b|^\s*(?:can\s+i|may\s+i|should\s+i|could\s+i|would\s+you|are\s+markdown|is\s+it\s+allowed)\b)', re.IGNORECASE)
	# @used-by :meth:`MarkdownTablePermissionSpecification.__load_requests_from_transcript()`
	@classmethod
	def __active_turn_user_rows(cls, rows: list[Mapping[str, Any]], start_step: int | None) -> list[dict[str, str]]:
		scoped = [row for idx, row in enumerate(rows) if (row['step_index'] if cls.__is_int(row.get('step_index')) else idx) >= start_step] if None is not start_step else rows
		cut = 0
		for idx, row in enumerate(scoped):
			if cls.__is_completed_turn_reply(scoped, idx, row) and any(('USER_INPUT' == nxt.get('type') for nxt in scoped[idx + 1:])):
				cut = idx + 1
		return [{'text': str(row.get('content') or row.get('text') or '')} for row in scoped[cut:] if 'USER_INPUT' == row.get('type')]
	# @used-by :meth:`MarkdownTablePermissionSpecification.requests_allow_markdown_tables()`
	@classmethod
	def __evaluate_text(cls, raw: str) -> bool | None:
		plain = '\n'.join((line for _, line, fenced in dfh_mask_fenced_lines(raw or '') if not fenced))
		plain = cls.__INLINE_CODE_RE.sub(' ', plain)
		verdict: bool | None = None
		for clause in cls.__CLAUSE_SPLIT_RE.split(plain):
			part = clause.strip()
			if not part:
				continue
			if cls.__DENY_RE.search(part):
				verdict = False
			elif cls.__is_allow_clause(part):
				verdict = True
		return verdict
	# @used-by :meth:`MarkdownTablePermissionSpecification.__load_turn_state()`
	@classmethod
	def __extract_start_step(cls, data: Mapping[str, Any]) -> int | None:
		nt = data.get('native_turn') if isinstance(data.get('native_turn'), Mapping) else {}
		cand = data.get('native_start_step') if cls.__is_int(data.get('native_start_step')) else (data.get('start_step') if cls.__is_int(data.get('start_step')) else nt.get('start_step'))
		return cand if cls.__is_int(cand) else None
	# @used-by :meth:`MarkdownTablePermissionSpecification.__load_turn_state()`
	@staticmethod
	def __find_turns_dir(target_path: str | Path | None, cwd: str) -> Path | None:
		seeds = [p for p in (Path(target_path).parent if target_path else None, Path(cwd) if cwd else None) if None is not p]
		cands = [cand for seed in seeds for cand in (*((seed.parent / 'turns',) if 'scratch' == seed.name.lower() else ()), *(anc / '\ua616' / 'data' / 'turns' for anc in (seed, *seed.parents)))]
		return next((c for c in cands if c.is_dir()), None)
	# @used-by :meth:`MarkdownTablePermissionSpecification.__evaluate_text()`
	@classmethod
	def __is_allow_clause(cls, part: str) -> bool:
		is_db_only = bool(cls.__DB_TABLE_RE.search(part)) and (not cls.__MD_HINT_RE.search(part))
		return (not is_db_only) and (not cls.__QUESTION_RE.search(part)) and bool(cls.__ALLOW_RE.search(part))
	# @used-by :meth:`MarkdownTablePermissionSpecification.__active_turn_user_rows()`
	@classmethod
	def __is_completed_turn_reply(cls, rows: list[Mapping[str, Any]], idx: int, row: Mapping[str, Any]) -> bool:
		is_reply = 'PLANNER_RESPONSE' == row.get('type') and (not row.get('tool_calls'))
		prev_c = str(rows[idx - 1].get('content') or '') if 0 < idx else ''
		nxt_type = rows[idx + 1].get('type') if idx + 1 < len(rows) else ''
		return is_reply and 'SYSTEM_MESSAGE' != nxt_type and (not cls.__BG_YIELD_RE.search(prev_c))
	# @used-by :meth:`MarkdownTablePermissionSpecification.__active_turn_user_rows()`
	# @used-by :meth:`MarkdownTablePermissionSpecification.__extract_start_step()`
	# @used-by :meth:`MarkdownTablePermissionSpecification.__load_requests_from_opencode()`
	@staticmethod
	def __is_int(val: Any) -> bool:
		return isinstance(val, int) and (not isinstance(val, bool))
	# @used-by :meth:`MarkdownTablePermissionSpecification.__load_turn_state()`
	@classmethod
	def __load_open_turn_by_cid(cls, turns_dir: Path, cid: str) -> Mapping[str, Any] | None:
		r: Mapping[str, Any] | None = None
		cid_low = cid.lower()
		for tf in sorted(turns_dir.glob('*.json'), key=lambda p: p.stat().st_mtime, reverse=True):
			if '-' in tf.stem:
				continue
			data = cls.__read_json_dict(tf)
			if None is not data and cid_low == str(data.get('conversation_id') or '').strip().lower() and data.get('status') in ('open', 'prepared'):
				r = data
				break
		return r
	# @used-by :meth:`MarkdownTablePermissionSpecification.payload_allows_markdown_tables()`
	@classmethod
	def __load_requests_from_opencode(cls, db_raw: Any, cid: str, start_step: int | None) -> list[dict[str, str]]:
		r: list[dict[str, str]] = []
		db_p = Path(str(db_raw)) if isinstance(db_raw, (str, Path)) and str(db_raw).strip() else None
		if None is not db_p and cid and db_p.is_file():
			try:
				with closing(sqlite3.connect(f'file:{db_p.as_posix()}?mode=ro', uri=True, timeout=0.5)) as conn:
					rows = conn.execute('SELECT type, seq, data FROM session_message WHERE session_id=? ORDER BY seq ASC, time_created ASC', (cid,)).fetchall()
			except (OSError, sqlite3.Error):
				rows = []
			scoped = [row for row in rows if None is start_step or (cls.__is_int(row[1]) and row[1] >= start_step)]
			cut = 0
			for idx, row in enumerate(scoped):
				if 'idle' == row[0] and any(('user' == nxt[0] for nxt in scoped[idx + 1:])):
					cut = idx + 1
			r = [{'text': txt} for mtype, _, raw_d in scoped[cut:] if 'user' == mtype and (txt := cls.__oc_user_text(raw_d))]
		return r
	# @used-by :meth:`MarkdownTablePermissionSpecification.payload_allows_markdown_tables()`
	@classmethod
	def __load_requests_from_transcript(cls, raw_path: Any, start_step: int | None) -> list[dict[str, str]]:
		r: list[dict[str, str]] = []
		tp = Path(str(raw_path)) if isinstance(raw_path, (str, Path)) and str(raw_path).strip() else None
		if None is not tp:
			full_cand = tp.parent / 'transcript_full.jsonl'
			eff = full_cand if 'transcript.jsonl' == tp.name and full_cand.is_file() else tp
			rows = cls.__read_jsonl_rows(eff)
			r = cls.__active_turn_user_rows(rows, start_step) if rows else []
		return r
	# @used-by :meth:`MarkdownTablePermissionSpecification.payload_allows_markdown_tables()`
	@classmethod
	def __load_turn_state(cls, target_path: str | Path | None, cid: str, cwd: str) -> tuple[int | None, list[Any]]:
		data: Mapping[str, Any] | None = None
		turns_dir = cls.__find_turns_dir(target_path, cwd)
		if None is not turns_dir:
			m = cls.__ANSWER_NAME_RE.match(Path(target_path).name) if target_path else None
			if None is not m:
				data = cls.__read_json_dict(turns_dir / f'{m.group(1)}.json')
			if None is data and cid:
				data = cls.__load_open_turn_by_cid(turns_dir, cid)
		start_step = cls.__extract_start_step(data) if None is not data else None
		reqs = list(data['requests']) if None is not data and isinstance(data.get('requests'), list) else []
		return (start_step, reqs)
	# @used-by :meth:`MarkdownTablePermissionSpecification.__load_requests_from_opencode()`
	@classmethod
	def __oc_user_text(cls, raw_data: Any) -> str:
		obj = cls.__parse_json_mapping(raw_data)
		txt = obj.get('text') if None is not obj else None
		meta = obj.get('metadata') if None is not obj and isinstance(obj.get('metadata'), Mapping) else {}
		cand = txt if isinstance(txt, str) and txt.strip() else meta.get('displayText')
		return cand if isinstance(cand, str) else ''
	# @used-by :meth:`MarkdownTablePermissionSpecification.__oc_user_text()`
	@staticmethod
	def __parse_json_mapping(raw: Any) -> Mapping[str, Any] | None:
		r: Mapping[str, Any] | None = raw if isinstance(raw, Mapping) else None
		if None is r and isinstance(raw, str) and raw.strip():
			try:
				parsed = json.loads(raw)
				r = parsed if isinstance(parsed, Mapping) else None
			except ValueError:
				r = None
		return r
	# @used-by :meth:`MarkdownTablePermissionSpecification.__load_open_turn_by_cid()`
	# @used-by :meth:`MarkdownTablePermissionSpecification.__load_turn_state()`
	@staticmethod
	def __read_json_dict(path: Path) -> Mapping[str, Any] | None:
		r: Mapping[str, Any] | None = None
		if path.is_file():
			try:
				obj = json.loads(path.read_text(encoding='utf-8'))
				if isinstance(obj, Mapping):
					r = obj
			except (OSError, ValueError):
				r = None
		return r
	# @used-by :meth:`MarkdownTablePermissionSpecification.__load_requests_from_transcript()`
	@staticmethod
	def __read_jsonl_rows(path: Path) -> list[Mapping[str, Any]]:
		rows: list[Mapping[str, Any]] = []
		if path.is_file():
			try:
				lines = path.read_text(encoding='utf-8', errors='replace').splitlines()
			except OSError:
				lines = []
			for line in lines:
				if not line.strip():
					continue
				try:
					obj = json.loads(line)
				except ValueError:
					continue
				if isinstance(obj, Mapping):
					rows.append(obj)
		return rows
	# @used-by :meth:`Df.Harness.Hook.MarkdownSlopGate.MarkdownSlopGate.run()`
	@classmethod
	def payload_allows_markdown_tables(cls, payload: Mapping[str, Any] | None, target_path: str | Path | None=None) -> bool:
		p_map = payload if isinstance(payload, Mapping) else {}
		cid = str(p_map.get('conversationId') or p_map.get('sessionId') or '').strip()
		cwd = str(p_map.get('cwd') or '').strip()
		start_step, state_reqs = cls.__load_turn_state(target_path, cid, cwd)
		tr_raw = p_map.get('transcriptPath') or p_map.get('transcript_path')
		db_raw = p_map.get('dbPath') or p_map.get('db_path')
		reqs = cls.__load_requests_from_transcript(tr_raw, start_step) or cls.__load_requests_from_opencode(db_raw, cid, start_step) or state_reqs
		return cls.requests_allow_markdown_tables(reqs)
	# @used-by :func:`Df.Harness.lib.completion_commands._collect_check_payload()`
	# @used-by :meth:`Df.Harness.Gate.PlanDeliverableSpecification.PlanDeliverableSpecification.check_runner()`
	# @used-by :meth:`Df.Harness.Grounding.CliCommandAuditor.CliCommandAuditor.response_turn_gate_issues()`
	# @used-by :meth:`Df.Harness.Grounding.DfAnalysisValidator.DfAnalysisValidator.analysis_gate_issues()`
	# @used-by :meth:`Df.Harness.Journal.ArtifactBackfillReconciler.ArtifactBackfillReconciler.__audit_composite()`
	# @used-by :meth:`MarkdownTablePermissionSpecification.payload_allows_markdown_tables()`
	# @used-by :meth:`test_scope1_markdown_table_permission.Scope1MarkdownTablePermissionTests.test_01_specification_grants_explicit_ru_and_en_permissions_and_rejects_negations_and_fences()`
	@classmethod
	def requests_allow_markdown_tables(cls, requests: Sequence[Any] | None) -> bool:
		allowed = False
		for req in requests or ():
			raw = str(req.get('text') or req.get('content') or '') if isinstance(req, Mapping) else str(req or '')
			verdict = cls.__evaluate_text(raw)
			if None is not verdict:
				allowed = verdict
		return allowed
