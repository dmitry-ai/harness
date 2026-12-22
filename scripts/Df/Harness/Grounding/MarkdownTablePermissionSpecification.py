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
	__CLAUSE_SPLIT_RE = re.compile(r'(?:(?<=[.!?])\s+|\n+|;+|,\s*(?:но|однако|а\s+не|but|however|except)\b|\s+(?:но|однако|but|however)\s+)', re.IGNORECASE)
	__DB_TABLE_RE = re.compile(r'\b(?:бд|баз[аеуы]\s+данных|sql|mysql|postgres\w*|sqlite|oracle|database|маршрутизац\w*|routing)\b', re.IGNORECASE)
	__DENY_RE = re.compile(r'(?:(?:нельзя|запрещ\w*|не\s+(?:разреш\w*|допуска\w*|используй\w*|выводи\w*|показывай\w*|оформляй\w*|делай\w*|создавай\w*|составляй\w*|представляй\w*|пиши\w*|нужн\w*|надо)|(?:do\s+not|don\'t|never|cannot|can\'t|must\s+not|should\s+not|not)\s+(?:allow\w*|permit\w*|use|render\w*|format\w*|present\w*|output\w*|show\w*|make|create\w*)|forbid\w*|prohibit\w*|disallow\w*)\b[^,\n]{0,60}\b(?:(?:markdown\s+)?tables?|таблиц\w*)|(?:без|no|without)\s+(?:каких-либо\s+|any\s+)?(?:(?:markdown|маркдаун|md)[\s-]+)?(?:tables?|таблиц\w*)|\b(?:(?:markdown\s+)?tables?|таблиц\w*)[^,\n]{0,50}\b(?:нельзя|запрещ\w*|(?:are|is)\s+not\s+(?:allowed|permitted|ok|okay)|not\s+(?:allowed|permitted)|forbidden|prohibited|disallowed))', re.IGNORECASE)
	__INLINE_CODE_RE = re.compile(r'`[^`\n]+`')
	__MD_HINT_RE = re.compile(r'\b(?:markdown|маркдаун|md)\b', re.IGNORECASE)
	__QUESTION_RE = re.compile(r'(?:\?\s*$|\bли\b|^\s*(?:can\s+i|may\s+i|should\s+i|could\s+i|would\s+you|are\s+markdown|is\s+it\s+allowed)\b)', re.IGNORECASE)
	# @used-by :meth:`MarkdownTablePermissionSpecification.conversation_allows_markdown_tables()`
	# @used-by :meth:`MarkdownTablePermissionSpecification.payload_allows_markdown_tables()`
	@classmethod
	def __collect_turns_dir_requests(cls, turns_dir: Path | None, cid: str, cur_key: str='', max_step: int | None=None, cur_created: str='', cur_turn: tuple[tuple[int, str, str], list[Any]] | None=None) -> list[Any]:
		items: list[tuple[tuple[int, str, str], list[Any]]] = [cur_turn] if None is not cur_turn and cur_turn[1] else []
		if None is not turns_dir and cid and turns_dir.is_dir():
			cid_low = cid.lower()
			for tf in turns_dir.glob('*.json'):
				if '-' in tf.stem or (cur_key and tf.stem == cur_key):
					continue
				data = cls.__read_json_dict(tf)
				if None is data or cid_low != str(data.get('conversation_id') or '').strip().lower() or (not cls.__turn_within_bound(data, max_step, cur_created)):
					continue
				if isinstance((reqs := data.get('requests')), list) and reqs:
					items.append((cls.__turn_sort_key(data, tf.name), reqs))
		items.sort(key=lambda pair: pair[0])
		return [req for _, reqs in items for req in reqs]
	# @used-by :meth:`MarkdownTablePermissionSpecification.requests_allow_markdown_tables()`
	@classmethod
	def __evaluate_text(cls, raw: str) -> bool | None:
		plain = cls.__INLINE_CODE_RE.sub(' ', '\n'.join((line for _, line, fenced in dfh_mask_fenced_lines(raw or '') if not fenced)))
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
	# @used-by :meth:`MarkdownTablePermissionSpecification.__step_bound()`
	# @used-by :meth:`MarkdownTablePermissionSpecification.__turn_sort_key()`
	# @used-by :meth:`MarkdownTablePermissionSpecification.__turn_within_bound()`
	@classmethod
	def __extract_start_step(cls, data: Mapping[str, Any]) -> int | None:
		nt = data.get('native_turn') if isinstance(data.get('native_turn'), Mapping) else {}
		cand = data.get('native_start_step') if cls.__is_int(data.get('native_start_step')) else (data.get('start_step') if cls.__is_int(data.get('start_step')) else nt.get('start_step'))
		return cand if cls.__is_int(cand) else None
	# 2026-12-23 "Use O(U) indexed TraceEventCache and lazy table-permission checks across DOC-4 consumers": https://github.com/dmitry-ai/harness/issues/839
	# @used-by :meth:`MarkdownTablePermissionSpecification.__load_requests_from_transcript()`
	@classmethod
	def __extract_user_requests_indexed(cls, eff: Path, max_step: int | None, *, cwd: str | Path | None=None) -> list[dict[str, str]]:
		from Df.Harness.Hook.TraceEventCache import TraceEventCache
		from Df.Harness.Hook.TranscriptSpanReader import TranscriptSpanReader
		cwd_p = Path(cwd) if cwd else None
		rows = TraceEventCache(eff, cwd=cwd_p).run()
		if rows:
			with TranscriptSpanReader.session():
				r = [{'text': str(row.get('content') or row.get('text') or '')} for idx, row in enumerate(rows) if 'USER_INPUT' == row.get('type') and (None is max_step or (row['step_index'] if cls.__is_int(row.get('step_index')) else idx) <= max_step)]
		else:
			raw_rows = cls.__read_jsonl_rows(eff)
			r = [{'text': str(row.get('content') or row.get('text') or '')} for idx, row in enumerate(raw_rows) if 'USER_INPUT' == row.get('type') and (None is max_step or (row['step_index'] if cls.__is_int(row.get('step_index')) else idx) <= max_step)]
		return r
	# @used-by :meth:`MarkdownTablePermissionSpecification.payload_allows_markdown_tables()`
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
	# @used-by :meth:`MarkdownTablePermissionSpecification.__extract_start_step()`
	# @used-by :meth:`MarkdownTablePermissionSpecification.__extract_user_requests_indexed()`
	# @used-by :meth:`MarkdownTablePermissionSpecification.__load_requests_from_opencode()`
	# @used-by :meth:`MarkdownTablePermissionSpecification.__native_turns_requests()`
	# @used-by :meth:`MarkdownTablePermissionSpecification.__step_bound()`
	@staticmethod
	def __is_int(val: Any) -> bool:
		return isinstance(val, int) and (not isinstance(val, bool))
	# @used-by :meth:`MarkdownTablePermissionSpecification.__native_conv_requests()`
	# @used-by :meth:`MarkdownTablePermissionSpecification.payload_allows_markdown_tables()`
	@classmethod
	def __load_requests_from_opencode(cls, db_raw: Any, cid: str, max_step: int | None=None) -> list[dict[str, str]]:
		r: list[dict[str, str]] = []
		db_p = Path(str(db_raw)) if isinstance(db_raw, (str, Path)) and str(db_raw).strip() else None
		if None is not db_p and cid and db_p.is_file():
			try:
				with closing(sqlite3.connect(f'file:{db_p.as_posix()}?mode=ro', uri=True, timeout=0.5)) as conn:
					rows = conn.execute("SELECT seq, data FROM session_message WHERE session_id=? AND type='user' ORDER BY seq ASC, time_created ASC", (cid,)).fetchall()
			except (OSError, sqlite3.Error):
				rows = []
			r = [{'text': txt} for seq, raw_d in rows if (None is max_step or (cls.__is_int(seq) and seq <= max_step)) and (txt := cls.__oc_user_text(raw_d))]
		return r
	# 2026-12-23 "Use O(U) indexed TraceEventCache and lazy table-permission checks across DOC-4 consumers": https://github.com/dmitry-ai/harness/issues/839
	# @used-by :meth:`MarkdownTablePermissionSpecification.__native_conv_requests()`
	# @used-by :meth:`MarkdownTablePermissionSpecification.payload_allows_markdown_tables()`
	@classmethod
	def __load_requests_from_transcript(cls, raw_path: Any, max_step: int | None=None, *, cwd: str | Path | None=None) -> list[dict[str, str]]:
		r: list[dict[str, str]] = []
		tp = Path(str(raw_path)) if isinstance(raw_path, (str, Path)) and str(raw_path).strip() else None
		if None is not tp:
			full_cand = tp.parent / 'transcript_full.jsonl'
			eff = full_cand if 'transcript.jsonl' == tp.name and full_cand.is_file() else tp
			if eff.is_file():
				r = cls.__extract_user_requests_indexed(eff, max_step, cwd=cwd)
		return r
	# @used-by :meth:`MarkdownTablePermissionSpecification.payload_allows_markdown_tables()`
	@classmethod
	def __load_target_turn_file(cls, turns_dir: Path | None, target_path: str | Path | None) -> tuple[str, Mapping[str, Any]]:
		data: Mapping[str, Any] = {}
		key = ''
		if None is not turns_dir and target_path:
			m = cls.__ANSWER_NAME_RE.match(Path(target_path).name)
			if None is not m:
				key = m.group(1)
				data = cls.__read_json_dict(turns_dir / f'{key}.json') or {}
		return (key, data)
	# @used-by :meth:`MarkdownTablePermissionSpecification.conversation_allows_markdown_tables()`
	@classmethod
	def __native_conv_requests(cls, n_map: Mapping[str, Any], s_map: Mapping[str, Any], cid: str, max_step: int | None, *, cwd: str | Path | None=None) -> list[Any]:
		sf = str(n_map.get('source_file') or '').strip()
		tr_reqs = cls.__load_requests_from_transcript(sf, max_step, cwd=cwd) if sf and Path(sf).name in ('transcript.jsonl', 'transcript_full.jsonl') else []
		db_cand = cls.__resolve_opencode_db(sf, str(n_map.get('native_backend') or s_map.get('native_backend') or '').strip())
		oc_reqs = [] if tr_reqs or not db_cand else cls.__load_requests_from_opencode(db_cand, cid, max_step)
		return tr_reqs or oc_reqs or cls.__native_turns_requests(n_map, max_step)
	# @used-by :meth:`MarkdownTablePermissionSpecification.__native_conv_requests()`
	@classmethod
	def __native_turns_requests(cls, n_map: Mapping[str, Any], max_step: int | None) -> list[Any]:
		raw_turns = n_map.get('turns')
		items: list[tuple[int, int, list[Any]]] = []
		if isinstance(raw_turns, Sequence) and (not isinstance(raw_turns, (str, bytes))):
			for idx, item in enumerate(raw_turns):
				if not isinstance(item, Mapping):
					continue
				step = item.get('start_step') if cls.__is_int(item.get('start_step')) else idx
				if None is not max_step and step > max_step:
					continue
				reqs = [req for req in (item.get('requests') or ()) if None is max_step or (not isinstance(req, Mapping)) or (not cls.__is_int(req.get('native_step'))) or req['native_step'] <= max_step]
				if reqs:
					items.append((step, idx, reqs))
		items.sort(key=lambda triple: (triple[0], triple[1]))
		return [req for _, _, reqs in items for req in reqs]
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
	# @used-by :meth:`MarkdownTablePermissionSpecification.__collect_turns_dir_requests()`
	# @used-by :meth:`MarkdownTablePermissionSpecification.__load_target_turn_file()`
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
	# @used-by :meth:`MarkdownTablePermissionSpecification.__extract_user_requests_indexed()`
	@staticmethod
	def __read_jsonl_rows(path: Path) -> list[Mapping[str, Any]]:
		rows: list[Mapping[str, Any]] = []
		if path.is_file():
			try:
				lines = path.read_text(encoding='utf-8', errors='replace').splitlines()
			except OSError:
				lines = []
			for line in lines:
				if line.strip():
					try:
						obj = json.loads(line)
						if isinstance(obj, Mapping):
							rows.append(obj)
					except ValueError:
						pass
		return rows
	# @used-by :meth:`MarkdownTablePermissionSpecification.__native_conv_requests()`
	@staticmethod
	def __resolve_opencode_db(sf: str, nb: str) -> str:
		r = sf if sf.lower().endswith('.db') else (nb if nb.lower().endswith('.db') else '')
		if not r and nb:
			cand = Path(nb) / 'opencode.db'
			r = str(cand) if cand.is_file() else ''
		return r
	# @used-by :meth:`MarkdownTablePermissionSpecification.conversation_allows_markdown_tables()`
	# @used-by :meth:`MarkdownTablePermissionSpecification.payload_allows_markdown_tables()`
	@classmethod
	def __step_bound(cls, turn: Mapping[str, Any], state: Mapping[str, Any], reqs: Sequence[Any]) -> int | None:
		status = str(state.get('status') or turn.get('status') or '').strip().lower()
		r: int | None = None
		if (status and 'open' != status) or True is turn.get('completed'):
			steps = [s for req in reqs if isinstance(req, Mapping) and cls.__is_int(s := req.get('native_step'))]
			base = cls.__extract_start_step(state)
			r = max(steps) if steps else (base if None is not base else cls.__extract_start_step(turn))
		return r
	# @used-by :meth:`MarkdownTablePermissionSpecification.__collect_turns_dir_requests()`
	# @used-by :meth:`MarkdownTablePermissionSpecification.conversation_allows_markdown_tables()`
	# @used-by :meth:`MarkdownTablePermissionSpecification.payload_allows_markdown_tables()`
	@classmethod
	def __turn_sort_key(cls, data: Mapping[str, Any], name: str) -> tuple[int, str, str]:
		step = cls.__extract_start_step(data)
		return (step if None is not step else 10**9, str(data.get('created_at') or ''), name)
	# @used-by :meth:`MarkdownTablePermissionSpecification.__collect_turns_dir_requests()`
	@classmethod
	def __turn_within_bound(cls, data: Mapping[str, Any], max_step: int | None, cur_created: str) -> bool:
		r = True
		if None is not max_step:
			step = cls.__extract_start_step(data)
			if None is not step:
				r = step < max_step or (step == max_step and (not cur_created or str(data.get('created_at') or '') <= cur_created))
			elif cur_created:
				r = str(data.get('created_at') or '') <= cur_created
		return r
	# 2026-12-22 "Preserve SCOPE-1 Markdown table permission across multi-turn follow-ups in the same conversation": https://github.com/dmitry-ai/harness/issues/832
	# @used-by :func:`Df.Harness.lib.completion_commands._allows_markdown_tables()`
	# @used-by :meth:`Df.Harness.Gate.PlanDeliverableSpecification.PlanDeliverableSpecification.check_runner()`
	# @used-by :meth:`Df.Harness.Grounding.CliCommandAuditor.CliCommandAuditor.response_turn_gate_issues()`
	# @used-by :meth:`Df.Harness.Grounding.DfAnalysisValidator.DfAnalysisValidator.analysis_gate_issues()`
	# @used-by :meth:`Df.Harness.Journal.ArtifactBackfillReconciler.ArtifactBackfillReconciler.__audit_composite()`
	# @used-by :meth:`test_scope1_markdown_table_permission.Scope1MarkdownTablePermissionTests.__assert_opencode_codex_prepared_and_legacy_backfill()`
	# @used-by :meth:`test_scope1_markdown_table_permission.Scope1MarkdownTablePermissionTests.test_05_multi_turn_conversation_permission_propagates_across_consumers_without_future_or_cross_chat_leak()`
	@classmethod
	def conversation_allows_markdown_tables(cls, requests: Sequence[Any] | None=(), *, root: str | Path | None=None, turn: Mapping[str, Any] | None=None, native: Mapping[str, Any] | None=None, turn_state: Mapping[str, Any] | None=None) -> bool:
		t_map, n_map, s_map = (turn if isinstance(turn, Mapping) else {}, native if isinstance(native, Mapping) else {}, turn_state if isinstance(turn_state, Mapping) else {})
		cid = str(n_map.get('conversation_id') or s_map.get('conversation_id') or t_map.get('conversation_id') or '').strip()
		cur_reqs = list(requests) if requests else list(t_map.get('requests') or s_map.get('requests') or ())
		max_step = cls.__step_bound(t_map, s_map, cur_reqs)
		eff_reqs = cls.__native_conv_requests(n_map, s_map, cid, max_step, cwd=root)
		if not eff_reqs:
			tdir = Path(root) / '\ua616' / 'data' / 'turns' if root else None
			cur_key = str(s_map.get('key') or t_map.get('key') or '').strip()
			cur_meta = s_map or t_map
			cur_turn = (cls.__turn_sort_key(cur_meta, f'{cur_key}.json' if cur_key else '~'), cur_reqs)
			eff_reqs = cls.__collect_turns_dir_requests(tdir, cid, cur_key, max_step, str(cur_meta.get('created_at') or ''), cur_turn)
		return cls.requests_allow_markdown_tables(eff_reqs)
	# @used-by :meth:`Df.Harness.Hook.MarkdownSlopGate.MarkdownSlopGate.__allow_markdown_tables()`
	@classmethod
	def payload_allows_markdown_tables(cls, payload: Mapping[str, Any] | None, target_path: str | Path | None=None) -> bool:
		p_map = payload if isinstance(payload, Mapping) else {}
		cid, cwd = (str(p_map.get('conversationId') or p_map.get('sessionId') or '').strip(), str(p_map.get('cwd') or '').strip())
		eff_cwd: str | Path | None = cwd or (Path(target_path).parent if target_path else None)
		reqs: list[Any] = cls.__load_requests_from_transcript(p_map.get('transcriptPath') or p_map.get('transcript_path'), cwd=eff_cwd) or cls.__load_requests_from_opencode(p_map.get('dbPath') or p_map.get('db_path'), cid)
		if not reqs:
			turns_dir = cls.__find_turns_dir(target_path, cwd)
			cur_key, cur_data = cls.__load_target_turn_file(turns_dir, target_path)
			cur_reqs = list(cur_data['requests']) if isinstance(cur_data.get('requests'), list) else []
			max_step = cls.__step_bound(cur_data, cur_data, cur_reqs)
			cur_turn = (cls.__turn_sort_key(cur_data, f'{cur_key}.json' if cur_key else '~'), cur_reqs) if cur_reqs else None
			reqs = cls.__collect_turns_dir_requests(turns_dir, cid or str(cur_data.get('conversation_id') or '').strip(), cur_key, max_step, str(cur_data.get('created_at') or ''), cur_turn)
		return cls.requests_allow_markdown_tables(reqs)
	# @used-by :meth:`MarkdownTablePermissionSpecification.conversation_allows_markdown_tables()`
	# @used-by :meth:`MarkdownTablePermissionSpecification.payload_allows_markdown_tables()`
	# @used-by :meth:`test_scope1_markdown_table_permission.Scope1MarkdownTablePermissionTests.test_01_specification_grants_explicit_ru_and_en_permissions_and_rejects_negations_and_fences()`
	@classmethod
	def requests_allow_markdown_tables(cls, requests: Sequence[Any] | None) -> bool:
		allowed = False
		for req in requests or ():
			verdict = cls.__evaluate_text(str(req.get('text') or req.get('content') or '') if isinstance(req, Mapping) else str(req or ''))
			if None is not verdict:
				allowed = verdict
		return allowed
