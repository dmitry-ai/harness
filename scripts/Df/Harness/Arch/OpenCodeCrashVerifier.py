# 2026-12-12 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Callable
from pathlib import Path
from typing import Any
from Df.Harness.Journal.LivenessProbe import LivenessProbe
from Df.Harness.Platform.Antigravity.RetryableProofError import RetryableProofError
from Df.Harness.Platform.OpenCode.ReviewProver import ReviewProver
from Df.Harness.lib.oc_db import dfh_oc_extract_subagent_session_ids, dfh_oc_part_output_text, dfh_oc_paths, dfh_oc_session_messages_and_parts
from Df.Harness.lib.runtime_context import dfh_platform_settings
from Df.Harness.lib.trace_common import dfh_open_readonly_sqlite
from Df.Harness.lib.trace_review import dfh_review_trace_defects
import json
import sqlite3
# 2026-12-12 "Integrate OpenCode into Harness metadata and agent context resolution": https://github.com/dmitry-ai/harness/issues/691
class OpenCodeCrashVerifier:
	__RETRYABLE_LIVENESS = frozenset({LivenessProbe.STATE_NOT_IDLE, LivenessProbe.STATE_RUNNING_LIVE, LivenessProbe.STATE_SUMMARY_DB_UNAVAILABLE})
	# @used-by :meth:`OpenCodeCrashVerifier.verify_crashed()`
	@staticmethod
	def __assistant_texts(c_msgs: list[dict[str, Any]], c_parts: dict[str, list[dict[str, Any]]]) -> list[str]:
		texts: list[str] = []
		for msg in c_msgs:
			if 'assistant' != msg.get('type'):
				continue
			joined = ''.join((str((p.get('data') or {}).get('text') or '') for p in c_parts.get(str(msg['id']), ()) if 'text' == p.get('type') and isinstance(p.get('data'), dict)))
			if joined.strip():
				texts.append(joined)
		return texts
	# @used-by :meth:`OpenCodeCrashVerifier.verify_crashed()`
	@staticmethod
	def __collect_parent_spawns(p_msgs: list[dict[str, Any]], p_parts: dict[str, list[dict[str, Any]]], reviewer_id: str) -> tuple[list[str], list[str]]:
		agents: list[str] = []
		prompts: list[str] = []
		rev_low = reviewer_id.lower()
		for msg in p_msgs:
			for part in p_parts.get(str(msg['id']), ()):
				hit = OpenCodeCrashVerifier.__match_spawn_part(part, rev_low)
				if None is not hit:
					if hit[0]:
						agents.append(hit[0])
					if hit[1]:
						prompts.append(hit[1])
		return (agents, prompts)
	# @used-by :meth:`OpenCodeCrashVerifier.__collect_parent_spawns()`
	@staticmethod
	def __match_spawn_part(part: dict[str, Any], rev_low: str) -> tuple[str, str] | None:
		pdata = part.get('data') if 'tool' == part.get('type') else None
		st = pdata.get('state') if isinstance(pdata, dict) and 'subagent' == pdata.get('name') else None
		r: tuple[str, str] | None = None
		if isinstance(st, dict) and 'error' != st.get('status'):
			inp = st.get('input') if isinstance(st.get('input'), dict) else {}
			meta = st.get('metadata') if isinstance(st.get('metadata'), dict) else {}
			blob = '\n'.join((str(meta.get('sessionID') or ''), str(inp.get('sessionID') or ''), dfh_oc_part_output_text(pdata)))
			if any((sid.lower() == rev_low for sid in dfh_oc_extract_subagent_session_ids(blob))):
				r = (str(inp.get('agent') or '').strip(), str(inp.get('prompt') or '').strip())
		return r
	# @used-by :meth:`OpenCodeCrashVerifier.extract_response_texts()`
	@staticmethod
	def __parse_text_part(raw: Any) -> str:
		r = ''
		if isinstance(raw, str) and raw.strip():
			try:
				obj = json.loads(raw)
			except ValueError:
				obj = None
			if isinstance(obj, dict) and isinstance(obj.get('text'), str):
				r = obj['text']
		return r
	# @used-by :meth:`OpenCodeCrashVerifier.verify_crashed()`
	@staticmethod
	def __resolve_canonical_sid(db_path: Path, sid: str) -> str:
		r = sid
		try:
			with dfh_open_readonly_sqlite(db_path) as conn:
				row = conn.execute('SELECT id FROM session_v2 WHERE id=?', (sid,)).fetchone() or conn.execute('SELECT id FROM session_v2 WHERE LOWER(id)=LOWER(?) LIMIT 1', (sid,)).fetchone()
				if None is not row and row[0]:
					r = str(row[0])
		except (OSError, sqlite3.Error):
			r = sid
		return r
	# @used-by :meth:`OpenCodeCrashVerifier.verify_crashed()`
	@staticmethod
	def __validate_arch_role(c_sess: dict[str, Any], spawn_agents: list[str]) -> None:
		exp_agent = str(dfh_platform_settings('opencode').get('roles', {}).get('ARCH', {}).get('agent') or 'arch-auditor')
		sess_agent = str(c_sess.get('agent') or '').strip()
		ok_sess = bool(sess_agent) and exp_agent == sess_agent
		bad_sess = bool(sess_agent) and exp_agent != sess_agent
		ok_spawn = any((exp_agent == ag for ag in spawn_agents))
		bad_spawn = any((exp_agent != ag for ag in spawn_agents))
		if bad_sess or bad_spawn or (not ok_sess and (not ok_spawn)):
			raise ValueError('Crashed OpenCode subagent is not an ARCH role reviewer')
	# @used-by :meth:`Df.Harness.Arch.DispatchAborter.DispatchAborter.__trace_response_texts()`
	# @used-by :meth:`test_opencode_dispatch_and_git_context.OpenCodeDispatchAndGitContextTests.test_04_r2_remediations_deadlock_duality_role_spoof_and_hardening()`
	@staticmethod
	def extract_response_texts(db_path: Path, reviewer_id: str | None) -> list[str]:
		r: list[str] = []
		sid = str(reviewer_id or '').strip()
		if db_path.is_file() and sid:
			try:
				with dfh_open_readonly_sqlite(db_path, row_factory=sqlite3.Row) as conn:
					row = conn.execute('SELECT id FROM session_v2 WHERE id=?', (sid,)).fetchone() or conn.execute('SELECT id FROM session_v2 WHERE LOWER(id)=LOWER(?) LIMIT 1', (sid,)).fetchone()
					if None is not row:
						by_msg: dict[str, list[str]] = {}
						for prow in conn.execute("SELECT sp.message_id, sp.data FROM session_part sp JOIN session_message sm ON sm.id=sp.message_id WHERE sm.session_id=? AND sm.type='assistant' AND sp.type='text' ORDER BY sm.seq ASC, sp.ordinal ASC", (str(row['id']),)).fetchall():
							by_msg.setdefault(str(prow['message_id']), []).append(OpenCodeCrashVerifier.__parse_text_part(prow['data']))
						r = [joined for chunks in by_msg.values() if (joined := ''.join(chunks)).strip()]
			except (OSError, sqlite3.Error):
				r = []
		return r
	# 2026-12-14 "Propagate storage_root across platform review provers and verifiers": https://github.com/dmitry-ai/harness/issues/717
	# @used-by :meth:`Df.Harness.Arch.DispatchAborter.DispatchAborter.__verify_crashed_fallback()`
	# @used-by :meth:`test_platform_review_storage_root.PlatformReviewStorageRootTests.test_03_opencode_prover_verifier_and_crash_verifier_split_session_and_storage_root()`
	@classmethod
	def verify_crashed(cls, root: Path, parent_id: str, reviewer_id: str, pkg: dict[str, Any], pkg_rel: str, pkg_sha: str, backend: Any, instance: str | None, *, reject_verdict_fn: Callable, storage_root: Path | None=None) -> None:
		paths = dfh_oc_paths(backend, instance=instance, conversation_id=reviewer_id)
		db_p = Path(paths['db_path']).resolve()
		rev_id, par_id = (cls.__resolve_canonical_sid(db_p, reviewer_id), cls.__resolve_canonical_sid(db_p, parent_id))
		c_sess, c_msgs, c_parts = dfh_oc_session_messages_and_parts(db_p, rev_id)
		if str(c_sess.get('parent_id') or '').strip().lower() != par_id.lower():
			raise ValueError('OpenCode trace does not establish an independent ARCH child of this parent')
		if LivenessProbe.classify_opencode_liveness({'native_backend': str(db_p)}, rev_id) in cls.__RETRYABLE_LIVENESS:
			raise RetryableProofError('OpenCode arch-auditor is still running or DB unavailable; wait before aborting')
		_, p_msgs, p_parts = dfh_oc_session_messages_and_parts(db_p, par_id)
		spawn_agents, prompts = cls.__collect_parent_spawns(p_msgs, p_parts, rev_id)
		cls.__validate_arch_role(c_sess, spawn_agents)
		pkg_name, eff_store = (Path(pkg_rel).name, Path(storage_root or root).resolve())
		rev_inputs = ReviewProver.collect_verified_inputs(eff_store, par_id, rev_id, c_msgs, c_parts, db_p, role='ARCH')
		has_in = any((Path(str(it.get('package') or '')).name == pkg_name or it.get('package_sha256') == pkg_sha for it in rev_inputs))
		if not has_in and (not any((pkg_name in txt or pkg_sha in txt for txt in prompts))):
			raise ValueError('Crashed OpenCode reviewer was not assigned this frozen package')
		eff_prompts = list(dict.fromkeys([*prompts, *(str(it['package']) for it in rev_inputs if it.get('package')), pkg_rel]))
		if has_in and (not any(dfh_review_trace_defects(root, eff_prompts, ReviewProver.normalize_rows(c_msgs, c_parts), role='ARCH', storage_root=eff_store))):
			reject_verdict_fn(cls.__assistant_texts(c_msgs, c_parts), pkg, pkg_rel, pkg_sha)
