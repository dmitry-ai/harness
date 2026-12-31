# 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping, Sequence
from contextlib import closing
from pathlib import Path
from typing import Any
from Df.Harness.Gate.WaitYieldStatusSpecification import WaitYieldStatusSpecification
from Df.Harness.Hook.LiveTurnTelemetryBuilder import LiveTurnTelemetryBuilder
from Df.Harness.lib.hook_subagent_ops import dfh_collect_generic_outputs, dfh_parse_tool_call_args
from Df.Harness.lib.storage import dfh_replace_bytes
import hashlib
import json
import re
import sqlite3
# 2026-12-31
# "Add WaitYieldStatusSpecification and external-event ActiveWaitStopGuard in StopGate":
# https://github.com/dmitry-ai/harness/issues/1550
class ActiveWaitStopGuard:
	HARNESS_INJECTED_MARKERS = ('Context Meter:', 'Harness PreInvocation:', 'Stop Gate:', 'Stop hook blocked termination:', '[HARNESS ADVISORY]', '[HARNESS HINT]')
	MAX_REJECTIONS_PER_WINDOW = 2
	__DUP_REASON = 'EXEC-4 / WAIT-YIELD Stop Gate: duplicate wait status emitted in the same wait window without a new external event. Wait silently without emitting interim prose until a new external task or subagent event arrives.'
	__INVOKE_ID_RE = re.compile(r'"(?:conversationId|agent_id|subagent_id)"\s*:\s*"([a-f0-9-]{36})"', re.I)
	__SAFE_KEY_RE = re.compile(r'[^A-Za-z0-9_.-]+')
	# 2026-12-31
	# "Add WaitYieldStatusSpecification and external-event ActiveWaitStopGuard in StopGate":
	# https://github.com/dmitry-ai/harness/issues/1550
	# @used-by :meth:`ActiveWaitStopGuard.__collect_entry_labels()`
	# @used-by :meth:`ActiveWaitStopGuard.__oc_record_tool_part()`
	@staticmethod
	def __append_entry_labels(entry: Mapping[str, Any], labels: list[str]) -> None:
		for key in ('TypeName', 'Role', 'type', 'role'):
			val = str(entry.get(key) or '').strip()
			if val and val not in labels:
				labels.append(val)
	# 2026-12-31
	# "Remove wait-line filler prefixes and internal task or UUID identifiers":
	# https://github.com/dmitry-ai/harness/issues/1583
	# @used-by :meth:`ActiveWaitStopGuard.__collect_bg_row_labels()`
	# @used-by :meth:`ActiveWaitStopGuard.__oc_record_tool_part()`
	@classmethod
	def __bg_command_label(cls, cargs: Mapping[str, Any]) -> str:
		from Df.Harness.Command.CommandParser import CommandParser
		cmd = str(cargs.get('CommandLine') or cargs.get('command') or '').strip()
		summary = str(cargs.get('toolSummary') or cargs.get('description') or '').strip()
		ivs = CommandParser.parse_all(cmd) if cmd else []
		return cls.__invocation_label(ivs[-1], summary) if ivs else summary[:40]
	# 2026-12-31
	# "Remove wait-line filler prefixes and internal task or UUID identifiers":
	# https://github.com/dmitry-ai/harness/issues/1583
	# @used-by :meth:`ActiveWaitStopGuard.extract_active_bg_labels()`
	@classmethod
	def __collect_bg_row_labels(cls, calls: Sequence[Mapping[str, Any]], outs: Sequence[str], want: set[str], labels: list[str]) -> None:
		from Df.Harness.Tdd.OutcomeParser import OutcomeParser
		for pos, call in enumerate(calls):
			if 'run_command' != call.get('name'):
				continue
			matched = [outs[pos]] if pos < len(outs) else (list(outs) if 1 == len(calls) else [])
			tids = {tid for out_s in matched for tid in OutcomeParser.extract_bg_task_ids(out_s)}
			if tids & want:
				lbl = cls.__bg_command_label(dfh_parse_tool_call_args(call.get('args', {})))
				if lbl and lbl not in labels:
					labels.append(lbl)
	# 2026-12-31
	# "Add WaitYieldStatusSpecification and external-event ActiveWaitStopGuard in StopGate":
	# https://github.com/dmitry-ai/harness/issues/1550
	# @used-by :meth:`ActiveWaitStopGuard.extract_active_subagent_labels()`
	@classmethod
	def __collect_call_labels(cls, calls: Sequence[Mapping[str, Any]], outs: Sequence[str], filters: tuple[set[str], set[str]], labels: list[str]) -> None:
		for pos, call in enumerate(calls):
			if 'invoke_subagent' != call.get('name'):
				continue
			matched = [outs[pos]] if pos < len(outs) else (list(outs) if 1 == len(calls) else [])
			uuids = [u.lower() for txt in matched for u in cls.__INVOKE_ID_RE.findall(txt)]
			args = dfh_parse_tool_call_args(call.get('args'))
			cls.__collect_entry_labels(args, uuids, filters, labels)
	# 2026-12-31
	# "Add WaitYieldStatusSpecification and external-event ActiveWaitStopGuard in StopGate":
	# https://github.com/dmitry-ai/harness/issues/1550
	# @used-by :meth:`ActiveWaitStopGuard.__collect_call_labels()`
	@classmethod
	def __collect_entry_labels(cls, args: Mapping[str, Any], uuids: Sequence[str], filters: tuple[set[str], set[str]], labels: list[str]) -> None:
		pending, killed = filters
		raw_batch = args.get('Subagents')
		entries = [e for e in raw_batch if isinstance(e, Mapping)] if isinstance(raw_batch, list) and raw_batch else [args]
		for idx, entry in enumerate(entries):
			cid = uuids[idx] if idx < len(uuids) else ''
			if not (cid and (cid in killed or (pending and cid not in pending))):
				cls.__append_entry_labels(entry, labels)
	# 2026-12-31
	# "Add WaitYieldStatusSpecification and external-event ActiveWaitStopGuard in StopGate":
	# https://github.com/dmitry-ai/harness/issues/1550
	# @used-by :meth:`ActiveWaitStopGuard.evaluate()`
	@classmethod
	def __evaluate_structural_reject(cls, gfile: Path, window_key: str, st: Mapping[str, Any], payload: tuple[list[str], Mapping[str, Any]]) -> dict[str, Any]:
		issues, snapshot = payload
		next_cnt = int(st['reject_count']) + 1
		if cls.MAX_REJECTIONS_PER_WINDOW < next_cnt:
			cls.__save_state(gfile, {'allowed': True, 'reject_count': next_cnt, 'window_key': window_key})
			r: dict[str, Any] = {'decision': 'allow'}
		else:
			cls.__save_state(gfile, {'allowed': bool(st['allowed']), 'reject_count': next_cnt, 'window_key': window_key})
			r = {'decision': 'continue', 'reason': cls.__reject_reason(issues, snapshot)}
		return r
	# 2026-12-31
	# "Remove wait-line filler prefixes and internal task or UUID identifiers":
	# https://github.com/dmitry-ai/harness/issues/1583
	# @used-by :meth:`ActiveWaitStopGuard.__invocation_label()`
	@classmethod
	def __gh_command_label(cls, sub: str, args: Sequence[str]) -> str:
		repo, num = (cls.__opt_val(args, '--repo'), cls.__opt_val(args, '--issue'))
		if repo and num.isdigit():
			r = f'https://github.com/{repo}/issues/{num}'
		elif repo:
			r = f'df_github_issue {sub} https://github.com/{repo}/issues'
		else:
			r = f'df_github_issue {sub}'
		return r
	# 2026-12-31
	# "Remove wait-line filler prefixes and internal task or UUID identifiers":
	# https://github.com/dmitry-ai/harness/issues/1583
	# @used-by :meth:`ActiveWaitStopGuard.__bg_command_label()`
	@classmethod
	def __invocation_label(cls, iv: Any, summary: str) -> str:
		from Df.Harness.Command.CommandParser import CommandParser
		hit = CommandParser.classify_invocation(iv)
		url = next((a for a in iv.args if a.startswith(('https://', 'http://'))), '')
		if None is not hit and 'df_github_issue' == hit[0]:
			r = cls.__gh_command_label(hit[1], iv.args)
		elif None is not hit and 'harness' == hit[0]:
			r = f'{hit[1]} {url}' if url else hit[1]
		elif 'pytest' == iv.executable or (iv.is_python and 'pytest' == iv.python_target):
			r = 'pytest'
		else:
			r = url or summary[:40] or str(iv.executable or '')
		return r
	# 2026-12-31
	# "Add WaitYieldStatusSpecification and external-event ActiveWaitStopGuard in StopGate":
	# https://github.com/dmitry-ai/harness/issues/1550
	# @used-by :meth:`ActiveWaitStopGuard.__load_state()`
	# @used-by :meth:`ActiveWaitStopGuard.__save_state()`
	@staticmethod
	def __is_link(path: Path) -> bool:
		return path.is_symlink() or (hasattr(path, 'is_junction') and path.is_junction())
	# 2026-12-31
	# "Add WaitYieldStatusSpecification and external-event ActiveWaitStopGuard in StopGate":
	# https://github.com/dmitry-ai/harness/issues/1550
	# @used-by :meth:`ActiveWaitStopGuard.evaluate()`
	@classmethod
	def __load_state(cls, path: Path, window_key: str) -> dict[str, Any]:
		fresh = {'allowed': False, 'reject_count': 0, 'window_key': window_key}
		r = fresh
		if path.is_file() and (not cls.__is_link(path)):
			try:
				raw = json.loads(path.read_bytes().decode('utf-8'))
				if isinstance(raw, dict) and str(raw.get('window_key') or '') == window_key:
					r = {'allowed': bool(raw.get('allowed')), 'reject_count': max(0, int(raw.get('reject_count') or 0)), 'window_key': window_key}
			except (OSError, UnicodeDecodeError, ValueError):
				r = fresh
		return r
	# 2026-12-31
	# "Add WaitYieldStatusSpecification and external-event ActiveWaitStopGuard in StopGate":
	# https://github.com/dmitry-ai/harness/issues/1550
	# @used-by :meth:`ActiveWaitStopGuard.__oc_scan_parts()`
	@classmethod
	def __oc_record_tool_part(cls, raw_p: Any, targets: tuple[list[str], list[str], list[str]]) -> None:
		# 2026-12-31
		# "Remove wait-line filler prefixes and internal task or UUID identifiers":
		# https://github.com/dmitry-ai/harness/issues/1583
		bg, subs, bg_labels = targets
		pdata = cls.__parse_json(raw_p)
		tname = str(pdata.get('name') or '')
		state = pdata.get('state') if isinstance(pdata.get('state'), dict) else {}
		if 'subagent' == tname and isinstance(state.get('input'), Mapping):
			cls.__append_entry_labels(state['input'], subs)
		elif 'shell' == tname and isinstance((meta := state.get('metadata')), Mapping) and None is meta.get('exit'):
			jid = str(meta.get('jobID') or meta.get('shellID') or '').strip()
			if jid and jid not in bg:
				bg.append(jid)
			if isinstance(state.get('input'), Mapping) and (lbl := cls.__bg_command_label(state['input'])) and lbl not in bg_labels:
				bg_labels.append(lbl)
	# 2026-12-31
	# "Add WaitYieldStatusSpecification and external-event ActiveWaitStopGuard in StopGate":
	# https://github.com/dmitry-ai/harness/issues/1550
	# @used-by :meth:`ActiveWaitStopGuard.enrich_opencode_wait_context()`
	@staticmethod
	def __oc_running_targets(conn: sqlite3.Connection, sid: str) -> tuple[list[str], list[str]]:
		subs_sql = 'WITH RECURSIVE tree(id) AS (SELECT id FROM session_v2 WHERE parent_id=? UNION SELECT s.id FROM session_v2 s JOIN tree t ON s.parent_id=t.id) SELECT id FROM session_v2 WHERE id IN (SELECT id FROM tree) AND time_busy IS NOT NULL AND (time_idle IS NULL OR time_busy > time_idle)'
		subs = [str(row[0]).strip() for row in conn.execute(subs_sql, (sid,)).fetchall() if row and row[0]]
		jobs: list[str] = []
		try:
			job_sql = "WITH RECURSIVE tree(id) AS (SELECT id FROM session_v2 WHERE parent_id=? UNION SELECT s.id FROM session_v2 s JOIN tree t ON s.parent_id=t.id) SELECT id FROM job WHERE session_id IN (SELECT id FROM tree UNION SELECT ?) AND status='running'"
			jobs = [str(row[0]).strip() for row in conn.execute(job_sql, (sid, sid)).fetchall() if row and row[0]]
		except sqlite3.OperationalError:
			jobs = []
		return (jobs, subs)
	# 2026-12-31
	# "Add WaitYieldStatusSpecification and external-event ActiveWaitStopGuard in StopGate":
	# https://github.com/dmitry-ai/harness/issues/1550
	# @used-by :meth:`ActiveWaitStopGuard.enrich_opencode_wait_context()`
	@classmethod
	def __oc_scan_messages(cls, conn: sqlite3.Connection, sid: str, last_user_step: int) -> tuple[list[dict[str, Any]], list[str], list[str], list[str]]:
		# 2026-12-31
		# "Remove wait-line filler prefixes and internal task or UUID identifiers":
		# https://github.com/dmitry-ai/harness/issues/1583
		events, bg, subs, bg_labels = ([], [], [], [])
		m_rows = conn.execute('SELECT id, type, seq, data FROM session_message WHERE session_id=? AND seq>=? ORDER BY seq ASC, time_created ASC', (sid, int(last_user_step))).fetchall()
		for mid, mtype, seq, raw_d in m_rows:
			s_int, mt = (int(seq or 0), str(mtype or ''))
			if 'system' == mt:
				mdata = cls.__parse_json(raw_d)
				txt = str(mdata.get('text') or (mdata.get('metadata') or {}).get('displayText') or '')
				events.append({'content': txt, 'step_index': s_int, 'type': 'system'})
			elif 'assistant' == mt:
				cls.__oc_scan_parts(conn, (str(mid), s_int), events, (bg, subs, bg_labels))
			else:
				events.append({'step_index': s_int, 'type': mt})
		return (events, bg, subs, bg_labels)
	# 2026-12-31
	# "Add WaitYieldStatusSpecification and external-event ActiveWaitStopGuard in StopGate":
	# https://github.com/dmitry-ai/harness/issues/1550
	# @used-by :meth:`ActiveWaitStopGuard.__oc_scan_messages()`
	@classmethod
	def __oc_scan_parts(cls, conn: sqlite3.Connection, msg_ref: tuple[str, int], events: list[dict[str, Any]], targets: tuple[list[str], list[str], list[str]]) -> None:
		mid, s_int = msg_ref
		for ptype, raw_p in conn.execute('SELECT type, data FROM session_part WHERE message_id=? ORDER BY ordinal ASC', (mid,)).fetchall():
			if 'tool' == ptype:
				events.append({'step_index': s_int, 'type': 'tool'})
				cls.__oc_record_tool_part(raw_p, targets)
	# 2026-12-31
	# "Remove wait-line filler prefixes and internal task or UUID identifiers":
	# https://github.com/dmitry-ai/harness/issues/1583
	# @used-by :meth:`ActiveWaitStopGuard.__gh_command_label()`
	@staticmethod
	def __opt_val(args: Sequence[str], flag: str) -> str:
		r = ''
		for idx, arg in enumerate(args):
			if flag == arg and idx + 1 < len(args):
				r = str(args[idx + 1]).strip()
				break
			if arg.startswith(f'{flag}='):
				r = arg.split('=', 1)[1].strip()
				break
		return r
	# 2026-12-31
	# "Add WaitYieldStatusSpecification and external-event ActiveWaitStopGuard in StopGate":
	# https://github.com/dmitry-ai/harness/issues/1550
	# @used-by :meth:`ActiveWaitStopGuard.__oc_record_tool_part()`
	# @used-by :meth:`ActiveWaitStopGuard.__oc_scan_messages()`
	@staticmethod
	def __parse_json(raw: Any) -> dict[str, Any]:
		r: dict[str, Any] = {}
		if isinstance(raw, str) and raw.strip():
			try:
				obj = json.loads(raw)
				if isinstance(obj, dict):
					r = obj
			except ValueError:
				r = {}
		return r
	# 2026-12-31
	# "Add WaitYieldStatusSpecification and external-event ActiveWaitStopGuard in StopGate":
	# https://github.com/dmitry-ai/harness/issues/1550
	# @used-by :meth:`ActiveWaitStopGuard.evaluate()`
	@staticmethod
	def __publish_advisory(turns_dir: Path, safe_key: str, rule_id: str, hint: str) -> None:
		from Df.Harness.Hook.AdvisoryBus import AdvisoryBus
		AdvisoryBus.publish(turns_dir, safe_key, rule_id, hint)
	# 2026-12-31
	# "Add WaitYieldStatusSpecification and external-event ActiveWaitStopGuard in StopGate":
	# https://github.com/dmitry-ai/harness/issues/1550
	# @used-by :meth:`ActiveWaitStopGuard.__evaluate_structural_reject()`
	@classmethod
	def __reject_reason(cls, issues: Sequence[str], snapshot: Mapping[str, Any]) -> str:
		if not issues:
			r = cls.__DUP_REASON
		else:
			canon = LiveTurnTelemetryBuilder.render_canonical_wait_line(snapshot)
			# 2026-12-31
			# "Remove wait-line filler prefixes and internal task or UUID identifiers":
			# https://github.com/dmitry-ai/harness/issues/1583
			r = f"EXEC-4 / WAIT-YIELD Stop Gate: {'; '.join(issues)}. Emit one concise external target line without filler words or internal IDs: {canon}"
		return r
	# 2026-12-31
	# "Add WaitYieldStatusSpecification and external-event ActiveWaitStopGuard in StopGate":
	# https://github.com/dmitry-ai/harness/issues/1550
	# @used-by :meth:`ActiveWaitStopGuard.compute_window_key()`
	@staticmethod
	def __row_step(row: Mapping[str, Any], default_step: int) -> int:
		s_raw = row.get('step') if 'step' in row else row.get('step_index')
		return int(s_raw) if isinstance(s_raw, int) and (not isinstance(s_raw, bool)) else default_step
	# 2026-12-31
	# "Add WaitYieldStatusSpecification and external-event ActiveWaitStopGuard in StopGate":
	# https://github.com/dmitry-ai/harness/issues/1550
	# @used-by :meth:`ActiveWaitStopGuard.guard_file_path()`
	@classmethod
	def __safe_key(cls, raw: str) -> str:
		return cls.__SAFE_KEY_RE.sub('_', str(raw or '').strip()).strip('_') or 'turn'
	# 2026-12-31
	# "Add WaitYieldStatusSpecification and external-event ActiveWaitStopGuard in StopGate":
	# https://github.com/dmitry-ai/harness/issues/1550
	# @used-by :meth:`ActiveWaitStopGuard.__evaluate_structural_reject()`
	# @used-by :meth:`ActiveWaitStopGuard.evaluate()`
	@classmethod
	def __save_state(cls, path: Path, state: Mapping[str, Any]) -> None:
		try:
			path.parent.mkdir(parents=True, exist_ok=True)
			if (not cls.__is_link(path.parent)) and (not cls.__is_link(path)):
				dfh_replace_bytes(path, json.dumps(dict(state), ensure_ascii=False, sort_keys=True).encode('utf-8'))
		except OSError:
			pass
	# 2026-12-31
	# "Add WaitYieldStatusSpecification and external-event ActiveWaitStopGuard in StopGate":
	# https://github.com/dmitry-ai/harness/issues/1550
	# @used-by :meth:`ActiveWaitStopGuard.evaluate_stop_context()`
	# @used-by tests/221–240/230.py::T230::t2
	@classmethod
	def compute_window_key(cls, last_user_step: int, segment: Sequence[Mapping[str, Any]], active_targets: Sequence[str]) -> str:
		last_ext = int(last_user_step)
		for pos, row in enumerate(segment or ()):
			if isinstance(row, Mapping) and cls.is_external_event_row(row):
				last_ext = max(last_ext, cls.__row_step(row, int(last_user_step) + pos + 1))
		norm = sorted({str(t).strip().lower() for t in (active_targets or ()) if str(t).strip()})
		t_hash = hashlib.sha256('\n'.join(norm).encode('utf-8')).hexdigest()[:16]
		return f'{int(last_user_step)}:{last_ext}:{t_hash}'
	# 2026-12-31
	# "Add WaitYieldStatusSpecification and external-event ActiveWaitStopGuard in StopGate":
	# https://github.com/dmitry-ai/harness/issues/1550
	# @used-by :meth:`Df.Harness.Hook.StopGate.StopGate.__load_opencode_state_context()`
	@classmethod
	def enrich_opencode_wait_context(cls, db_path: Path | None, session_id: str, last_user_step: int) -> tuple[list[dict[str, Any]], tuple[str, ...], tuple[str, ...], tuple[str, ...]]:
		# 2026-12-31
		# "Remove wait-line filler prefixes and internal task or UUID identifiers":
		# https://github.com/dmitry-ai/harness/issues/1583
		events, bg, subs, bg_labels = ([], [], [], [])
		sid = str(session_id or '').strip()
		if None is not db_path and Path(db_path).is_file() and sid:
			try:
				with closing(sqlite3.connect(Path(db_path).resolve().as_uri() + '?mode=ro', uri=True, timeout=5)) as conn:
					row = conn.execute('SELECT id FROM session_v2 WHERE id=? OR LOWER(id)=LOWER(?) LIMIT 1', (sid, sid)).fetchone()
					if None is not row and row[0]:
						real_id = str(row[0])
						events, m_bg, m_subs, bg_labels = cls.__oc_scan_messages(conn, real_id, last_user_step)
						r_bg, r_subs = cls.__oc_running_targets(conn, real_id)
						bg = list(dict.fromkeys((*r_bg, *m_bg)))
						subs = list(dict.fromkeys((*r_subs, *m_subs)))
			except (OSError, sqlite3.Error):
				events, bg, subs, bg_labels = ([], [], [], [])
		return (events, tuple(bg), tuple(subs), tuple(bg_labels))
	# 2026-12-31
	# "Add WaitYieldStatusSpecification and external-event ActiveWaitStopGuard in StopGate":
	# https://github.com/dmitry-ai/harness/issues/1550
	# @used-by :meth:`ActiveWaitStopGuard.evaluate_stop_context()`
	# @used-by tests/221–240/230.py::T230::t2
	# @used-by tests/221–240/230.py::T230::t7
	@classmethod
	def evaluate(cls, turns_dir: Path, window_scope: tuple[str, str], text: str, snapshot: Mapping[str, Any]) -> dict[str, Any]:
		safe_key, window_key = window_scope
		gfile = cls.guard_file_path(turns_dir, safe_key)
		st = cls.__load_state(gfile, window_key)
		struct_issues = WaitYieldStatusSpecification.structural_violations(text, snapshot)
		if struct_issues:
			r = cls.__evaluate_structural_reject(gfile, window_key, st, (struct_issues, snapshot))
		elif st['allowed']:
			cls.__publish_advisory(turns_dir, safe_key, 'WAIT-YIELD-DUPLICATE', cls.__DUP_REASON)
			r = {'decision': 'allow'}
		else:
			cls.__save_state(gfile, {'allowed': True, 'reject_count': 0, 'window_key': window_key})
			if (fric := WaitYieldStatusSpecification.friction_violations(text, snapshot)):
				canon = LiveTurnTelemetryBuilder.render_canonical_wait_line(snapshot)
				# 2026-12-31
				# "Remove wait-line filler prefixes and internal task or UUID identifiers":
				# https://github.com/dmitry-ai/harness/issues/1583
				cls.__publish_advisory(turns_dir, safe_key, 'WAIT-YIELD-TRUTHFULNESS', f"Wait status issue ({'; '.join(fric)}). Next wait line: {canon}")
			r = {'decision': 'allow'}
		return r
	# 2026-12-31
	# "Add WaitYieldStatusSpecification and external-event ActiveWaitStopGuard in StopGate":
	# https://github.com/dmitry-ai/harness/issues/1550
	# @used-by :meth:`Df.Harness.Hook.StopGate.StopGate.__evaluate_matched_state()`
	@classmethod
	def evaluate_stop_context(cls, ctx: Mapping[str, Any], state_ctx: Mapping[str, Any]) -> dict[str, Any]:
		t_dir = Path(state_ctx['t_dir'])
		matched = state_ctx.get('matched_state')
		tk = str(matched.get('key') or '').strip() if isinstance(matched, Mapping) else ''
		cid = str(ctx.get('session_id') or '').strip()
		safe_key = tk or f"{cid}-{int(state_ctx['last_user_step'])}"
		bg = tuple(state_ctx.get('active_bg_tasks') or ())
		# 2026-12-31
		# "Remove wait-line filler prefixes and internal task or UUID identifiers":
		# https://github.com/dmitry-ai/harness/issues/1583
		bg_labels = tuple(state_ctx.get('active_bg_labels') or ())
		subs = tuple(state_ctx.get('active_subagents') or ())
		snap = LiveTurnTelemetryBuilder.build(t_dir, tk, cid, runtime={'active_bg_labels': bg_labels, 'active_bg_tasks': bg, 'active_subagents': subs})
		wkey = cls.compute_window_key(int(state_ctx['last_user_step']), state_ctx.get('segment') or (), (*bg, *subs))
		return cls.evaluate(t_dir, (safe_key, wkey), str(state_ctx.get('last_planner_text') or ''), snap)
	# 2026-12-31
	# "Remove wait-line filler prefixes and internal task or UUID identifiers":
	# https://github.com/dmitry-ai/harness/issues/1583
	# @used-by :meth:`Df.Harness.Hook.StopGate.StopGate.__build_ag_state_context()`
	# @used-by tests/221–240/230.py::T230::t9
	@classmethod
	def extract_active_bg_labels(cls, seg_rows: Sequence[Mapping[str, Any]], active_bg: set[str] | Sequence[str]) -> tuple[str, ...]:
		want = {str(t).strip() for t in (active_bg or ()) if str(t).strip()}
		labels: list[str] = []
		if want:
			for pos, row in enumerate(seg_rows or ()):
				calls = [c for c in (row.get('tool_calls') or ()) if isinstance(c, Mapping)] if isinstance(row, Mapping) else []
				if any(('run_command' == c.get('name') for c in calls)):
					cls.__collect_bg_row_labels(calls, dfh_collect_generic_outputs(seg_rows[pos + 1:]), want, labels)
		return tuple(labels)
	# 2026-12-31
	# "Add WaitYieldStatusSpecification and external-event ActiveWaitStopGuard in StopGate":
	# https://github.com/dmitry-ai/harness/issues/1550
	# @used-by :meth:`Df.Harness.Hook.SubagentChecker.SubagentChecker.extract_active_subagent_labels()`
	# @used-by tests/221–240/230.py::T230::t7
	@classmethod
	def extract_active_subagent_labels(cls, seg_rows: Sequence[Mapping[str, Any]], sub_state: Mapping[str, Any]) -> tuple[str, ...]:
		labels: list[str] = []
		pending = {str(u).strip().lower() for u in (sub_state.get('pending_uuids') or ()) if str(u).strip()}
		killed = {str(u).strip().lower() for u in (sub_state.get('killed_uuids') or ()) if str(u).strip()}
		if (not sub_state.get('killed_all')) and (pending or 0 < int(sub_state.get('anon_pending') or 0)):
			for pos, row in enumerate(seg_rows or ()):
				all_calls = [c for c in (row.get('tool_calls') or ()) if isinstance(c, Mapping)] if isinstance(row, Mapping) else []
				if any(('invoke_subagent' == c.get('name') for c in all_calls)):
					cls.__collect_call_labels(all_calls, dfh_collect_generic_outputs(seg_rows[pos + 1:]), (pending, killed), labels)
		return tuple(labels)
	# 2026-12-31
	# "Add WaitYieldStatusSpecification and external-event ActiveWaitStopGuard in StopGate":
	# https://github.com/dmitry-ai/harness/issues/1550
	# @used-by :meth:`ActiveWaitStopGuard.evaluate()`
	@classmethod
	def guard_file_path(cls, turns_dir: Path, safe_key: str) -> Path:
		return Path(turns_dir) / 'stop-guards' / f'wait-{cls.__safe_key(safe_key)}.json'
	# 2026-12-31
	# "Add WaitYieldStatusSpecification and external-event ActiveWaitStopGuard in StopGate":
	# https://github.com/dmitry-ai/harness/issues/1550
	# @used-by :meth:`ActiveWaitStopGuard.compute_window_key()`
	# @used-by :meth:`Df.Harness.Gate.AsyncPollingPreToolGate.AsyncPollingPreToolGate.__update_state_for_row()`
	# @used-by tests/221–240/230.py::T230::t7
	@classmethod
	def is_external_event_row(cls, row: Mapping[str, Any]) -> bool:
		rtype = str(row.get('type') or '')
		if rtype in ('GENERIC', 'tool'):
			r = True
		elif rtype in ('EPHEMERAL_MESSAGE', 'SYSTEM_MESSAGE', 'system'):
			content = str(row.get('content') or '')
			r = not any((marker in content for marker in cls.HARNESS_INJECTED_MARKERS))
		else:
			r = False
		return r