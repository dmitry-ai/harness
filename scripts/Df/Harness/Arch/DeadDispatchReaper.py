# 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping
from pathlib import Path
from typing import Any
from Df.Harness.Arch.ReviewIndexRepository import ReviewIndexRepository
from Df.Harness.Arch.ReviewPackageState import ReviewPackageState
from Df.Harness.Platform.Antigravity.RetryableProofError import RetryableProofError
from Df.Harness.lib.ag_review_wait import dfh_reviewer_incoming_prompts
from Df.Harness.lib.codex_trace import dfh_extract_codex_spawn_output_uuids, dfh_extract_codex_target_subagents
from Df.Harness.lib.runtime_context import dfh_platform_settings
from Df.Harness.lib.trace_common import dfh_open_readonly_sqlite, dfh_parse_tool_args, dfh_read_crashed_jsonl_objects
import json
import re
import sqlite3
# 2026-12-31
# "Enforce pending dispatched review checks with dead-reviewer auto-abort":
# https://github.com/dmitry-ai/harness/issues/1576
class DeadDispatchReaper:
	__UUID_RE = re.compile(r'(?:[a-f0-9-]{36}|ses_[A-Za-z0-9_-]+)')
	# 2026-12-31
	# "Enforce pending dispatched review checks with dead-reviewer auto-abort":
	# https://github.com/dmitry-ai/harness/issues/1576
	# @used-by :meth:`DeadDispatchReaper.__codex_item_reviewer_id()`
	@staticmethod
	def __codex_call_output_ids(p_rows: list, call_id: str, parent_low: str) -> list[str]:
		r: list[str] = []
		if call_id:
			for _, row in p_rows:
				pay = row.get('payload') if isinstance(row, dict) else None
				if isinstance(pay, dict) and call_id == pay.get('call_id') and pay.get('type') in ('custom_tool_call_output', 'function_call_output'):
					raw_out = pay.get('output')
					out_txt = json.dumps(raw_out) if isinstance(raw_out, dict) else str(raw_out or '')
					r.extend((u for u in dfh_extract_codex_spawn_output_uuids(out_txt) if u != parent_low))
		return r
	# 2026-12-31
	# "Enforce pending dispatched review checks with dead-reviewer auto-abort":
	# https://github.com/dmitry-ai/harness/issues/1576
	# @used-by :meth:`DeadDispatchReaper.__find_codex_reviewer_id()`
	@classmethod
	def __codex_item_reviewer_id(cls, pay: Mapping[str, Any], p_rows: list, target: tuple[str, str, str, str]) -> str:
		pkg_name, pkg_sha, par_low, exp = target
		name, raw_args = (str(pay.get('name') or ''), pay.get('arguments') or pay.get('input'))
		r = ''
		if name.endswith(('send_input', 'send_message', 'spawn_agent')):
			ag = str(dfh_parse_tool_args(raw_args).get('agent_type') or '').strip() if name.endswith('spawn_agent') else exp
			txt = json.dumps(raw_args) if isinstance(raw_args, dict) else str(raw_args or '')
			if (ag == exp or ag.endswith('/' + exp)) and (pkg_name in txt or (pkg_sha and pkg_sha in txt)):
				cands = [u for u in dfh_extract_codex_target_subagents(raw_args) if u != par_low] or cls.__codex_call_output_ids(p_rows, str(pay.get('call_id') or ''), par_low)
				r = cands[0] if cands else ''
		return r
	# 2026-12-31
	# "Enforce pending dispatched review checks with dead-reviewer auto-abort":
	# https://github.com/dmitry-ai/harness/issues/1576
	# @used-by :meth:`DeadDispatchReaper.discover_reviewer_id()`
	@staticmethod
	def __find_ag_reviewer_id(parent_id: str, pkg_pair: tuple[str, str], backend: Any, instance: str | None) -> str:
		from Df.Harness.lib.ag_inputs import dfh_antigravity_paths, dfh_transcript_path
		exp = str(dfh_platform_settings('antigravity').get('roles', {}).get('ARCH', {}).get('agent') or 'arch-auditor')
		paths = dfh_antigravity_paths(backend=backend, instance=instance, conversation_id=parent_id)
		conv_db, p_log, pkg_name, pkg_sha, r = (Path(paths['conversations_db']), dfh_transcript_path(paths['brain_dir'], parent_id), Path(pkg_pair[0]).name, pkg_pair[1], '')
		if conv_db.is_file():
			with dfh_open_readonly_sqlite(conv_db) as conn:
				cids = [str(row[0]) for row in conn.execute('SELECT conversation_id FROM conversation_summaries WHERE LOWER(parent_conversation_id)=LOWER(?) AND agent_name=? ORDER BY rowid DESC', (parent_id, exp)).fetchall() if row and row[0]]
			for cid in cids:
				c_rows, _ = dfh_read_crashed_jsonl_objects(dfh_transcript_path(paths['brain_dir'], cid))
				prompts = dfh_reviewer_incoming_prompts(c_rows, parent_id=parent_id, parent_log=p_log, reviewer_id=cid, agent_name=exp)
				if any((pkg_name in txt or (pkg_sha and pkg_sha in txt) for txt in prompts)):
					r = cid
					break
		return r
	# 2026-12-31
	# "Enforce pending dispatched review checks with dead-reviewer auto-abort":
	# https://github.com/dmitry-ai/harness/issues/1576
	# @used-by :meth:`DeadDispatchReaper.discover_reviewer_id()`
	@classmethod
	def __find_codex_reviewer_id(cls, parent_id: str, pkg_pair: tuple[str, str], backend: Any, instance: str | None) -> str:
		from Df.Harness.lib.codex_trace import dfh_codex_paths, dfh_codex_trace
		exp = str(dfh_platform_settings('codex').get('roles', {}).get('ARCH', {}).get('agent') or 'arch-auditor')
		paths = dfh_codex_paths(backend, profile=instance, conversation_id=parent_id)
		_, _, _, p_rows = dfh_codex_trace(paths['home'], parent_id, paths=paths)
		target, r = ((Path(pkg_pair[0]).name, pkg_pair[1], parent_id.lower(), exp), '')
		for _, item in reversed(p_rows):
			pay = item.get('payload') if isinstance(item, dict) else None
			if isinstance(pay, dict) and (hit := cls.__codex_item_reviewer_id(pay, p_rows, target)):
				r = hit
				break
		return r
	# 2026-12-31
	# "Enforce pending dispatched review checks with dead-reviewer auto-abort":
	# https://github.com/dmitry-ai/harness/issues/1576
	# @used-by :meth:`DeadDispatchReaper.discover_reviewer_id()`
	@classmethod
	def __find_oc_reviewer_id(cls, parent_id: str, pkg_pair: tuple[str, str], backend: Any, instance: str | None) -> str:
		from Df.Harness.lib.oc_db import dfh_oc_paths, dfh_oc_session_exists_ci, dfh_oc_session_messages_and_parts
		exp = str(dfh_platform_settings('opencode').get('roles', {}).get('ARCH', {}).get('agent') or 'arch-auditor')
		db_p = Path(dfh_oc_paths(backend, instance=instance, conversation_id=parent_id)['db_path'])
		canon = dfh_oc_session_exists_ci(db_p, parent_id) if db_p.is_file() else None
		r = ''
		if None is not canon:
			_, p_msgs, p_parts = dfh_oc_session_messages_and_parts(db_p, canon)
			target = (Path(pkg_pair[0]).name, pkg_pair[1], canon.lower(), exp)
			for msg in reversed(p_msgs):
				for part in reversed(p_parts.get(str(msg['id']), ())):
					hit = cls.__oc_part_reviewer_id(part, target)
					if hit:
						r = hit
						break
				if r:
					break
		return r
	# 2026-12-31
	# "Enforce pending dispatched review checks with dead-reviewer auto-abort":
	# https://github.com/dmitry-ai/harness/issues/1576
	# @used-by :meth:`DeadDispatchReaper.__find_oc_reviewer_id()`
	@staticmethod
	def __oc_part_reviewer_id(part: Mapping[str, Any], target: tuple[str, str, str, str]) -> str:
		from Df.Harness.lib.oc_db import dfh_oc_extract_subagent_session_ids, dfh_oc_part_output_text
		pkg_name, pkg_sha, par_low, exp = target
		pdata = part.get('data') if 'tool' == part.get('type') else None
		st = pdata.get('state') if isinstance(pdata, dict) and 'subagent' == pdata.get('name') else None
		ok_st = isinstance(st, dict) and 'error' != st.get('status')
		inp = st.get('input') if ok_st and isinstance(st.get('input'), dict) else {}
		prompt, ag, r = (str(inp.get('prompt') or ''), str(inp.get('agent') or '').strip(), '')
		if ag == exp and prompt and (pkg_name in prompt or (pkg_sha and pkg_sha in prompt)):
			meta = st.get('metadata') if isinstance(st.get('metadata'), dict) else {}
			blob = '\n'.join((str(meta.get('sessionID') or ''), str(inp.get('sessionID') or ''), dfh_oc_part_output_text(pdata)))
			cands = [u for u in dfh_oc_extract_subagent_session_ids(blob) if u.lower() != par_low]
			r = cands[0] if cands else ''
		return r
	# 2026-12-31
	# "Enforce pending dispatched review checks with dead-reviewer auto-abort":
	# https://github.com/dmitry-ai/harness/issues/1576
	# @used-by :meth:`DeadDispatchReaper.try_auto_abort_dead()`
	# @used-by tests/221–240/234.py::T234::t6
	# @used-by tests/221–240/234.py::T234::t7
	# @used-by tests/221–240/234.py::T234::t8
	@classmethod
	def discover_reviewer_id(cls, parent_id: str, pkg_pair: tuple[str, str], platform: str | None=None, instance: str | None=None) -> str:
		r = ''
		if cls.__UUID_RE.fullmatch(parent_id.lower()):
			try:
				from Df.Harness.Meta.MetricsSummarizer import MetricsSummarizer
				from agent_tools.runtime import platform_adapter_name, platform_name
				res_plat, res_be, res_inst = MetricsSummarizer.resolve_target(platform, None, instance, conversation_id=parent_id)
				plat = platform_adapter_name(platform_name('opencode' if None is res_plat and parent_id.lower().startswith('ses_') else res_plat))
				if 'antigravity' == plat:
					r = cls.__find_ag_reviewer_id(parent_id, pkg_pair, res_be, res_inst)
				elif 'opencode' == plat:
					r = cls.__find_oc_reviewer_id(parent_id, pkg_pair, res_be, res_inst)
				elif 'codex' == plat:
					r = cls.__find_codex_reviewer_id(parent_id, pkg_pair, res_be, res_inst)
			except (KeyError, OSError, ValueError, sqlite3.Error):
				r = ''
		return r
	# 2026-12-31
	# "Enforce pending dispatched review checks with dead-reviewer auto-abort":
	# https://github.com/dmitry-ai/harness/issues/1576
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.prepare_package()`
	@classmethod
	def enforce_pending_dispatched(cls, store_root: Path, parent_id: str, scope: Mapping[str, Any], ctx: Mapping[str, Any] | None=None) -> list[dict[str, Any]]:
		from Df.Harness.Arch.DispatchAborter import DispatchAborter
		index = ReviewIndexRepository.load(store_root)
		pending = ReviewPackageState.pending_dispatched(index, parent_id=parent_id, issue_url=scope.get('issue_url'), subject_kind=scope.get('kind'))
		aborted, remaining, c = ([], [], ctx or {})
		ab = DispatchAborter(c.get('sess_root') or store_root, repo=c.get('repo')) if pending else None
		for entry in pending:
			hit = cls.try_auto_abort_dead(ab, entry, parent_id=parent_id, ctx=c) if None is not ab else None
			aborted.append(hit) if None is not hit else remaining.append(entry)
		if remaining:
			raise ValueError(f"An arch-auditor package ({remaining[0].get('package')}) is already DISPATCHED in this scope; record its verdict with arch-record-review or abort it with arch-abort-dispatch before running arch-prepare.")
		return aborted
	# 2026-12-31
	# "Enforce pending dispatched review checks with dead-reviewer auto-abort":
	# https://github.com/dmitry-ai/harness/issues/1576
	# @used-by :meth:`DeadDispatchReaper.enforce_pending_dispatched()`
	# @used-by tests/221–240/234.py::T234::t1
	# @used-by tests/221–240/234.py::T234::t2
	# @used-by tests/221–240/234.py::T234::t3
	@classmethod
	def try_auto_abort_dead(cls, aborter: Any, entry: Mapping[str, Any], *, parent_id: str, ctx: Mapping[str, Any] | None=None) -> dict[str, Any] | None:
		c = ctx or {}
		plat, inst = (c.get('platform'), c.get('instance'))
		pkg_rel, pkg_sha = (str(entry.get('package') or '').strip(), str(entry.get('package_sha256') or '').strip())
		rev_id = str(entry.get('warm_reviewer_id') or '').strip() or cls.discover_reviewer_id(parent_id, (pkg_rel, pkg_sha), plat, inst)
		r: dict[str, Any] | None = None
		if pkg_rel and rev_id:
			try:
				r = aborter.abort(pkg_rel, parent_id=parent_id, reviewer_id=rev_id, reason='Auto-aborted dead/crashed dispatched arch-auditor', wait_timeout=0.0, platform=plat, instance=inst)
			except (OSError, RetryableProofError, ValueError, sqlite3.Error):
				r = None
		return r