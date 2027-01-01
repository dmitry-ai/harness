# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import Any
from Df.Harness.lib.completion_checks import dfh_delegation_status, dfh_exec5_status, dfh_http_fetch_status, dfh_is_client_deliverable_path
from Df.Harness.lib.completion_child_trace import dfh_scan_child_trace_turn
from Df.Harness.lib.completion_compaction import dfh_compaction_status
from Df.Harness.lib.completion_core import dfh_active_turn, dfh_env_conversation_id, dfh_is_default_native_ops, dfh_native_scan, dfh_native_stat_fingerprint, dfh_read_meta, dfh_turn_key, dfh_turns_folder
from Df.Harness.lib.completion_state import dfh_load_turn_state
from Df.Harness.lib.hook_runtime_ops import dfh_find_open_turn_state_for_session, dfh_read_jsonl_dicts
from Df.Harness.lib.runtime_context import dfh_platform_name
from Df.Harness.lib.runtime_instances import dfh_platform_adapter_name
import json
# 2026-12-27
# "Enforce fail-closed StopGate with corrupt-transcript blocked-report fallback":
# https://github.com/dmitry-ai/harness/issues/1109
class CorruptTranscriptFallbackState:
	# 2026-12-27
	# "Enforce fail-closed StopGate with corrupt-transcript blocked-report fallback":
	# https://github.com/dmitry-ai/harness/issues/1109
	# @used-by :meth:`CorruptTranscriptFallbackState.load_check_context()`
	@staticmethod
	def __child_check_value(root_p: Path, native: dict[str, Any], turn_pair: tuple[str, dict[str, Any]], ops: dict[str, Any]) -> dict[str, Any]:
		turn_key, turn_obj = turn_pair
		folder_fn, read_fn = (ops.get('folder') or dfh_turns_folder, ops.get('read') or dfh_read_meta)
		comp_fn = ops.get('compaction_status') or (lambda r, k, t: dfh_compaction_status(r, k, t, folder_fn=folder_fn, read_fn=read_fn, is_deliv_fn=dfh_is_client_deliverable_path))
		return {'compaction_check': comp_fn(root_p, turn_key, turn_obj), 'conversation_id': native['conversation_id'], 'delegation_check': dfh_delegation_status(root_p, turn_obj), 'exec5_check': dfh_exec5_status(turn_obj, root_p, turn_key, ops=ops), 'http_fetch_check': dfh_http_fetch_status(turn_obj, root_p, turn_key, ops=ops), 'key': turn_key, 'platform': native['platform']}
	# 2026-12-27
	# "Enforce fail-closed StopGate with corrupt-transcript blocked-report fallback":
	# https://github.com/dmitry-ai/harness/issues/1109
	# @used-by :meth:`CorruptTranscriptFallbackState.__probe_pre_scan_fallback()`
	# @used-by :meth:`CorruptTranscriptFallbackState.build_fallback()`
	@classmethod
	def __find_matching_state(cls, root_p: Path, req: dict[str, Any], ops: dict[str, Any]) -> tuple[Path, dict[str, Any]] | None:
		cid = cls.__resolve_fallback_cid(req, ops)
		r: tuple[Path, dict[str, Any]] | None = None
		if cid:
			turns_dir = (ops.get('folder') or dfh_turns_folder)(root_p)
			found = dfh_find_open_turn_state_for_session(turns_dir, cid, include_prepared=True)
			if None is not found and cls.__matches_requested_target(req, found[1], ops):
				r = found
		return r
	# 2026-12-27
	# "Enforce fail-closed StopGate with corrupt-transcript blocked-report fallback":
	# https://github.com/dmitry-ai/harness/issues/1109
	# @used-by :meth:`CorruptTranscriptFallbackState.build_fallback()`
	@staticmethod
	def __has_parse_cause(exc: BaseException | None) -> bool:
		cur, seen, r = (exc, set(), False)
		while None is not cur and id(cur) not in seen:
			seen.add(id(cur))
			if isinstance(cur, (json.JSONDecodeError, UnicodeDecodeError)):
				r = True
				break
			cur = cur.__cause__ if None is not cur.__cause__ else cur.__context__
		return r
	# 2026-12-27
	# "Enforce fail-closed StopGate with corrupt-transcript blocked-report fallback":
	# https://github.com/dmitry-ai/harness/issues/1109
	# @used-by :meth:`CorruptTranscriptFallbackState.__find_matching_state()`
	@staticmethod
	def __matches_requested_target(req: dict[str, Any], st: dict[str, Any], ops: dict[str, Any]) -> bool:
		req_plat, req_be = (req.get('platform'), req.get('backend'))
		settings_fn = ops.get('settings')
		plat_fn = ops.get('platform_name') or (lambda p: dfh_platform_name(p, settings_fn=settings_fn))
		plat_ok = (not req_plat) or plat_fn(req_plat).lower() == str(st.get('platform') or '').strip().lower()
		be_ok = True
		if req_be and st.get('native_backend'):
			try:
				be_ok = Path(req_be).resolve() == Path(st['native_backend']).resolve()
			except OSError:
				be_ok = str(req_be) == str(st['native_backend'])
		return plat_ok and be_ok
	# 2026-12-27
	# "Enforce fail-closed StopGate with corrupt-transcript blocked-report fallback":
	# https://github.com/dmitry-ai/harness/issues/1109
	# @used-by :meth:`CorruptTranscriptFallbackState.scan_or_fallback()`
	@classmethod
	def __probe_pre_scan_fallback(cls, root_p: Path, req: dict[str, Any], ops: dict[str, Any]) -> dict[str, Any] | None:
		found = cls.__find_matching_state(root_p, req, ops)
		detail = cls.__probe_saved_transcript_error(found[1], ops) if None is not found else None
		return cls.__synthesize_turn_payload(found[0], found[1], detail) if None is not found and None is not detail else None
	# 2026-12-27
	# "Enforce fail-closed StopGate with corrupt-transcript blocked-report fallback":
	# https://github.com/dmitry-ai/harness/issues/1109
	# @used-by :meth:`CorruptTranscriptFallbackState.__probe_pre_scan_fallback()`
	# @used-by :meth:`CorruptTranscriptFallbackState.build_fallback()`
	@staticmethod
	def __probe_saved_transcript_error(st: dict[str, Any], ops: dict[str, Any] | None=None) -> str | None:
		r: str | None = None
		plat = str(st.get('platform') or '').strip()
		adapter = dfh_platform_adapter_name(plat, settings_fn=(ops or {}).get('settings')).lower() if plat else ''
		be, cid = (str(st.get('native_backend') or '').strip(), str(st.get('conversation_id') or '').strip())
		if all(('antigravity' == adapter, be, cid)):
			logs = Path(be) / 'brain' / cid / '.system_generated/logs'
			full_t = logs / 'transcript_full.jsonl'
			tx = full_t if full_t.is_file() else (logs / 'transcript.jsonl')
			if tx.is_file():
				try:
					dfh_read_jsonl_dicts(tx, strict=True)
				except ValueError as exc:
					r = str(exc)
		return r
	# 2026-12-27
	# "Enforce fail-closed StopGate with corrupt-transcript blocked-report fallback":
	# https://github.com/dmitry-ai/harness/issues/1109
	# @used-by :meth:`CorruptTranscriptFallbackState.__find_matching_state()`
	@staticmethod
	def __resolve_fallback_cid(req: dict[str, Any], ops: dict[str, Any]) -> str | None:
		raw_conv = str(req.get('conversation') or '').strip()
		if raw_conv:
			r: str | None = raw_conv
		else:
			settings_fn = ops.get('settings')
			plat_fn = ops.get('platform_name') or (lambda p: dfh_platform_name(p, settings_fn=settings_fn))
			eff_plat = plat_fn(req.get('platform'))
			r = dfh_env_conversation_id(dfh_platform_adapter_name(eff_plat, settings_fn=settings_fn)) or None
		return r
	# 2026-12-27
	# "Enforce fail-closed StopGate with corrupt-transcript blocked-report fallback":
	# https://github.com/dmitry-ai/harness/issues/1109
	# @used-by :meth:`CorruptTranscriptFallbackState.__probe_pre_scan_fallback()`
	# @used-by :meth:`CorruptTranscriptFallbackState.build_fallback()`
	@staticmethod
	def __synthesize_turn_payload(state_path: Path, st: dict[str, Any], detail: str) -> dict[str, Any] | None:
		reqs = st.get('requests')
		req_ids = (st.get('platform'), st.get('native_backend'), st.get('conversation_id'), st.get('native_turn_id'))
		if not (isinstance(reqs, list) and reqs and all((isinstance(v, str) and v.strip() for v in req_ids))):
			r: dict[str, Any] | None = None
		else:
			step_raw = st.get('native_start_step')
			turn = {'aborted': False, 'compaction': {'occurred': False}, 'completed': False, 'conversation_id': st['conversation_id'], 'corrupt_transcript_error': detail, 'corrupt_transcript_fallback': True, 'delegation': {'aa_partial_read_violations': [], 'subagent_step_count': 0, 'tool_step_count': 0}, 'exec5_violations': [], 'final_step': None, 'http_fetch_violations': [], 'issue_actions': [], 'owned': True, 'requests': list(reqs), 'start_step': step_raw if int is type(step_raw) else 1, 'touched_files': [], 'turn_id': st['native_turn_id']}
			r = {'active_turn_id': st['native_turn_id'], 'conversation_id': st['conversation_id'], 'corrupt_transcript_error': detail, 'corrupt_transcript_fallback': True, 'native_backend': st['native_backend'], 'platform': st['platform'], 'primary': True, 'source_file': str(state_path), 'turns': [turn]}
		return r
	# 2026-12-27
	# "Enforce fail-closed StopGate with corrupt-transcript blocked-report fallback":
	# https://github.com/dmitry-ai/harness/issues/1109
	# @used-by :meth:`CorruptTranscriptFallbackState.scan_or_fallback()`
	@classmethod
	def build_fallback(cls, root_p: Path, req: dict[str, Any], exc: BaseException, ops: dict[str, Any]) -> dict[str, Any] | None:
		found = cls.__find_matching_state(root_p, req, ops)
		r: dict[str, Any] | None = None
		if None is not found:
			detail = str(exc) if cls.__has_parse_cause(exc) else cls.__probe_saved_transcript_error(found[1], ops)
			if None is not detail:
				r = cls.__synthesize_turn_payload(found[0], found[1], detail)
		return r
	# 2026-12-27
	# "Enforce fail-closed StopGate with corrupt-transcript blocked-report fallback":
	# https://github.com/dmitry-ai/harness/issues/1109
	# @used-by :func:`Df.Harness.lib.blocked_report_ops.dfh_blocked_report_issues()`
	# @used-by :func:`Df.Harness.lib.completion_commands._begin_live()`
	# @used-by :func:`Df.Harness.lib.completion_state.dfh_unchanged()`
	# @used-by :meth:`CorruptTranscriptFallbackState.resolve_prepare_native()`
	# @used-by :meth:`Df.Harness.Gate.BlockedEscalationBannerSpecification.BlockedEscalationBannerSpecification.classify_blocked_report()`
	# @used-by tests/81–100/97.py::T97::t6
	@staticmethod
	def is_fallback_turn(native: Any, turn: Any=None) -> bool:
		nat_ok = isinstance(native, dict) and bool(native.get('corrupt_transcript_fallback'))
		turn_ok = isinstance(turn, dict) and bool(turn.get('corrupt_transcript_fallback'))
		return nat_ok or turn_ok
	# 2026-12-27
	# "Enforce fail-closed StopGate with corrupt-transcript blocked-report fallback":
	# https://github.com/dmitry-ai/harness/issues/1109
	# @used-by :func:`Df.Harness.lib.completion_commands.dfh_check_answer()`
	@classmethod
	def load_check_context(cls, root_p: Path, req: dict[str, Any], ops: dict[str, Any]) -> tuple[str, str | None, dict | None, dict[str, Any], dict[str, Any]]:
		eff_conv = req.get('conversation')
		if not eff_conv:
			turn_obj: dict[str, Any] = {'compaction': {}, 'delegation': {}, 'exec5_violations': [], 'http_fetch_violations': [], 'issue_actions': [], 'requests': [], 'start_step': 0, 'touched_files': [], 'turn_id': 'standalone'}
			value_obj: dict[str, Any] = {'compaction_check': {'evicted_unreread_files': [], 'occurred': False, 'unreread_analysis_sources': [], 'verified': True}, 'delegation_check': {'aa_partial_read_violations': [], 'verified': True}, 'exec5_check': {'verified': True, 'violations': []}, 'http_fetch_check': {'verified': True, 'violations': []}, 'key': None}
			r = ('standalone', None, None, turn_obj, value_obj)
		else:
			native = cls.scan_or_fallback(root_p, req, ops)
			if native['primary']:
				turn_obj = dfh_active_turn(native)
				_, value_obj = (ops.get('state') or (lambda r_p, n, t, **kw: dfh_load_turn_state(r_p, n, t, ops=ops, **kw)))(root_p, native, turn_obj, journal_directory=req.get('journal_directory'), strict_journal=True)
				r = ('primary', value_obj['key'], native, turn_obj, value_obj)
			else:
				turn_obj = dfh_scan_child_trace_turn(root_p, eff_conv, native)
				turn_key = (ops.get('key') or dfh_turn_key)(native, turn_obj)
				r = ('child', turn_key, native, turn_obj, cls.__child_check_value(root_p, native, (turn_key, turn_obj), ops))
		return r
	# 2026-12-27
	# "Enforce fail-closed StopGate with corrupt-transcript blocked-report fallback":
	# https://github.com/dmitry-ai/harness/issues/1109
	# @used-by :func:`Df.Harness.lib.completion_commands._prepare_once_full()`
	@classmethod
	def resolve_prepare_native(cls, root_p: Path, req: dict[str, Any], capture: dict[str, Any], ops: dict[str, Any]) -> dict[str, Any]:
		cached, saved_fp = (capture.get('native'), capture.get('fingerprint'))
		if None is not cached and cls.is_fallback_turn(cached):
			r = cached
		elif None is not cached and None is not saved_fp and dfh_is_default_native_ops(ops) and dfh_native_stat_fingerprint(cached, ops=ops) == saved_fp:
			r = cached
		else:
			r = cls.scan_or_fallback(root_p, req, ops)
			fp = None if cls.is_fallback_turn(r) else (dfh_native_stat_fingerprint(r, ops=ops) if dfh_is_default_native_ops(ops) else None)
			capture.clear()
			if cls.is_fallback_turn(r) or None is not fp:
				capture.update({'fingerprint': fp, 'native': r})
		return r
	# 2026-12-27
	# "Enforce fail-closed StopGate with corrupt-transcript blocked-report fallback":
	# https://github.com/dmitry-ai/harness/issues/1109
	# @used-by :func:`Df.Harness.lib.completion_commands.dfh_begin()`
	# @used-by :meth:`CorruptTranscriptFallbackState.load_check_context()`
	# @used-by :meth:`CorruptTranscriptFallbackState.resolve_prepare_native()`
	# @used-by tests/81–100/97.py::T97::t7
	@classmethod
	def scan_or_fallback(cls, root_p: Path, req: dict[str, Any], ops: dict[str, Any]) -> dict[str, Any]:
		pre_fb = cls.__probe_pre_scan_fallback(root_p, req, ops) if req.get('blocked_report') else None
		if None is not pre_fb:
			r = pre_fb
		else:
			native_fn = ops.get('native') or (lambda r_p, c, **kw: dfh_native_scan(r_p, c, ops=ops, **kw))
			try:
				r = native_fn(root_p, req.get('conversation'), platform=req.get('platform'), backend=req.get('backend'))
			except (AttributeError, ValueError) as exc:
				fb = cls.build_fallback(root_p, req, exc, ops) if req.get('blocked_report') else None
				if None is fb:
					raise
				r = fb
		return r