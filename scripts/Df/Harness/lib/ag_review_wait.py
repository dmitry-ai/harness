# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import Any
from Df.Harness.Arch.RoundProofSliceSpecification import RoundProofSliceSpecification
# 2026-12-22 "Implement StrategistTracePolicy and cross-platform arch-pivot-input provenance": https://github.com/dmitry-ai/harness/issues/824
from Df.Harness.Arch.StrategistTracePolicy import StrategistTracePolicy
from Df.Harness.Platform.Antigravity.RetryableProofError import RetryableProofError
from Df.Harness.lib.ag_wire import dfh_decode_planner_step_text
from Df.Harness.lib.path_resolve import dfh_load_registry, dfh_same_project_root
from Df.Harness.lib.path_schema import dfh_canonicalize_root_dir
from Df.Harness.lib.storage import dfh_iter_embedded_json_objects
from Df.Harness.lib.trace_common import dfh_open_readonly_sqlite, dfh_parse_tool_args, dfh_read_jsonl_objects
from agent_tools.research import inside
import hashlib
import re
import sqlite3
import time
# 2026-11-26 "Move turn lifecycle subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/383
MAX_REVIEW_WAIT_SECONDS = 300.0
_EXIT_ZERO_RE = re.compile(r'(?m)^Command exited with code 0\.\s*$')
_TERMINAL_SUMMARY_STATES = frozenset({'CASCADE_RUN_STATUS_IDLE', 'IDLE', 'COMPLETED', 'FAILED', 'ERROR', 'CANCELED', 'CANCELLED', 'KILLED'})
# 2026-12-22 "Implement round-sliced platform ReviewProver and ProofVerifier contracts": https://github.com/dmitry-ai/harness/issues/818
# 2026-12-22 "Implement StrategistTracePolicy and cross-platform arch-pivot-input provenance": https://github.com/dmitry-ai/harness/issues/824
# @used-by :func:`dfh_ag_review_inputs()`
def _ag_review_input_cmds(row: dict[str, Any], *, role: str='ARCH') -> list[str]:
	r: list[str] = []
	if 'PLANNER_RESPONSE' == row.get('type') and isinstance(row.get('tool_calls'), list):
		for call in row['tool_calls']:
			if not isinstance(call, dict):
				continue
			name = str(call.get('name') or '')
			if name in ('exec', 'shell') or name.endswith(('run_command', 'exec_command')):
				args = dfh_parse_tool_args(call.get('args', {}))
				cmd = str(args.get('CommandLine') or args.get('cmd') or args.get('command') or '')
				if StrategistTracePolicy.is_input_command(cmd, role):
					r.append(cmd)
	return r
# 2026-12-08 "Implement TurnCompactionAdapter and DispatchAborter trace-defect duality": https://github.com/dmitry-ai/harness/issues/609
# @used-by :func:`dfh_reviewer_incoming_prompts()`
def _extend_unique_prompts(out: list[str], texts) -> None:
	for raw in texts:
		txt = str(raw or '').strip()
		if txt and txt not in out:
			out.append(txt)
# @used-by :func:`dfh_wait_for_reviewer_final_step()`
# @used-by :meth:`Df.Harness.Arch.DispatchAborter.DispatchAborter.__verify_crashed_antigravity()`
# @used-by :meth:`test_df_harness_s11_wave2d_platform_cov.DfHarnessS11Wave2dPlatformCovTests.test_trace_effects_review_and_clarifications()`
def _is_reviewer_in_flight(conversations_db: Path, reviewer_id: str) -> bool:
	r = False
	if conversations_db.is_file():
		try:
			with dfh_open_readonly_sqlite(conversations_db) as conn:
				cols = {row[1] for row in conn.execute('PRAGMA table_info(conversation_summaries)')}
				sel_st = 'status' if 'status' in cols else "''"
				sel_nfi = 'not_fully_idle' if 'not_fully_idle' in cols else '0'
				row = conn.execute(f'SELECT {sel_st},{sel_nfi} FROM conversation_summaries WHERE conversation_id=?', (reviewer_id,)).fetchone()
				if row:
					st = str(row[0] or '').strip().upper()
					r = (0 != int(row[1] or 0)) or (bool(st) and st not in _TERMINAL_SUMMARY_STATES)
		except sqlite3.Error:
			r = False
	return r
# 2026-12-22 "Implement round-sliced platform ReviewProver and ProofVerifier contracts": https://github.com/dmitry-ai/harness/issues/818
# @used-by :func:`_match_ag_output()`
def _match_ag_receipt(obj: dict[str, Any], cmd: str, root_p: Path, parent_id: str, reviewer_id: str, role: str, step: int) -> dict[str, Any] | None:
	r: dict[str, Any] | None = None
	key = StrategistTracePolicy.receipt_key(role)
	if 1 == obj.get(key) and True is obj.get('verified') and obj.get('reviewer_id') in (None, reviewer_id) and obj.get('parent_id') == parent_id and dfh_same_project_root(obj.get('project_root'), root_p):
		try:
			pkg = inside(root_p, obj.get('package', ''))
		except ValueError:
			pkg = None
		if None is not pkg and pkg.is_file() and pkg.name in cmd and hashlib.sha256(pkg.read_bytes()).hexdigest() == obj.get('package_sha256'):
			r = {'output_step': step, 'package': obj['package'], 'package_sha256': obj['package_sha256']}
	return r
# 2026-12-22 "Implement round-sliced platform ReviewProver and ProofVerifier contracts": https://github.com/dmitry-ai/harness/issues/818
# @used-by :func:`dfh_ag_review_inputs()`
def _match_ag_output(text: str, cmds: list[str], root_p: Path, parent_id: str, reviewer_id: str, role: str, step: int) -> list[dict[str, Any]]:
	if None is _EXIT_ZERO_RE.search(text):
		r: list[dict[str, Any]] = []
	else:
		r = [matched for obj in dfh_iter_embedded_json_objects(text, parse_root=False) for cmd in cmds for matched in (_match_ag_receipt(obj, cmd, root_p, parent_id, reviewer_id, role, step),) if None is not matched]
		if not r:
			for cand in StrategistTracePolicy.extract_anchored_receipt_headers(text, role):
				r.extend((matched for obj in dfh_iter_embedded_json_objects(cand, parse_root=False) for cmd in cmds for matched in (_match_ag_receipt(obj, cmd, root_p, parent_id, reviewer_id, role, step),) if None is not matched))
	return r
# 2026-12-22 "Implement round-sliced platform ReviewProver and ProofVerifier contracts": https://github.com/dmitry-ai/harness/issues/818
# @used-by :func:`_probe_reviewer_final()`
def _probe_expected_final(log: Path, raw: bytes, rows: list, backend: Path, reviewer_id: str, paths: dict, expected_final_step: int, *, db_path_fn, completed_statuses) -> tuple[tuple | None, str, bool]:
	rows_up_to = [row for row in rows if isinstance(row, dict) and isinstance(row.get('step_index'), int) and row['step_index'] <= expected_final_step]
	target = next((row for row in rows_up_to if row['step_index'] == expected_final_step), None)
	tx_ok = isinstance(target, dict) and 'PLANNER_RESPONSE' == target.get('type') and (not target.get('tool_calls')) and bool(str(target.get('content') or '').strip())
	with dfh_open_readonly_sqlite(db_path_fn(backend, reviewer_id, paths=paths)) as conn:
		final = conn.execute('SELECT idx,step_type,status FROM steps WHERE idx=?', (expected_final_step,)).fetchone()
		db_ok = bool(final and 15 == final[1] and final[2] in completed_statuses)
		if tx_ok and db_ok:
			r: tuple[tuple | None, str, bool] = ((log, raw, rows_up_to, target), '', False)
		elif db_ok and None is target:
			synth = _sqlite_planner_final(conn, expected_final_step, rows_up_to)
			r = ((log, raw, rows_up_to, synth), '', False) if synth else (None, 'Reviewer has no successful final response at expected_final_step', False)
		else:
			r = (None, 'Reviewer has no completed final response at expected_final_step', False)
	return r
# 2026-12-22 "Implement round-sliced platform ReviewProver and ProofVerifier contracts": https://github.com/dmitry-ai/harness/issues/818
# @used-by :func:`_probe_reviewer_final()`
def _probe_latest_final(log: Path, raw: bytes, rows: list, backend: Path, reviewer_id: str, paths: dict, *, db_path_fn, completed_statuses) -> tuple[tuple | None, str, bool]:
	last = rows[-1] if rows else {}
	tx_ok = 'PLANNER_RESPONSE' == last.get('type') and (not last.get('tool_calls')) and bool(str(last.get('content') or '').strip())
	with dfh_open_readonly_sqlite(db_path_fn(backend, reviewer_id, paths=paths)) as conn:
		final = conn.execute('SELECT idx,step_type,status FROM steps ORDER BY idx DESC LIMIT 1').fetchone()
		db_ok = bool(final and 15 == final[1] and final[2] in completed_statuses)
		last_idx = last.get('step_index') if isinstance(last.get('step_index'), int) else -1
		if tx_ok and db_ok and final[0] == last_idx:
			r: tuple[tuple | None, str, bool] = ((log, raw, rows, last), '', False)
		elif db_ok and final[0] > last_idx:
			synth = _sqlite_planner_final(conn, final[0], rows)
			r = ((log, raw, rows, synth), '', False) if synth else (None, 'Reviewer has no successful final response in the native trace', True)
		else:
			err = 'Native database reports an unfinished/failed later reviewer step' if tx_ok else 'Reviewer has no successful final response in the native trace'
			r = (None, err, True)
	return r
# 2026-12-16 "Implement SQLite PLANNER_RESPONSE fallback for Antigravity review proof": https://github.com/dmitry-ai/harness/issues/753
# 2026-12-22 "Implement round-sliced platform ReviewProver and ProofVerifier contracts": https://github.com/dmitry-ai/harness/issues/818
# @used-by :func:`dfh_wait_for_reviewer_final_step()`
def _probe_reviewer_final(paths: dict, backend: Path, reviewer_id: str, *, transcript_path_fn, db_path_fn, completed_statuses, expected_final_step: int | None=None) -> tuple[tuple | None, str, bool]:
	log = transcript_path_fn(paths['brain_dir'], reviewer_id)
	raw = log.read_bytes()
	rows = dfh_read_jsonl_objects(raw)
	if None is not expected_final_step:
		r = _probe_expected_final(log, raw, rows, backend, reviewer_id, paths, expected_final_step, db_path_fn=db_path_fn, completed_statuses=completed_statuses)
	else:
		r = _probe_latest_final(log, raw, rows, backend, reviewer_id, paths, db_path_fn=db_path_fn, completed_statuses=completed_statuses)
	return r
# 2026-12-16 "Implement SQLite PLANNER_RESPONSE fallback for Antigravity review proof": https://github.com/dmitry-ai/harness/issues/753
# @used-by :func:`_probe_expected_final()`
# @used-by :func:`_probe_latest_final()`
def _sqlite_planner_final(conn: sqlite3.Connection, idx: int, rows: list) -> dict | None:
	r: dict | None = None
	cols = {row[1] for row in conn.execute('PRAGMA table_info(steps)')}
	if {'step_format', 'step_payload'}.issubset(cols):
		payload_row = conn.execute('SELECT step_format,step_payload FROM steps WHERE idx=?', (idx,)).fetchone()
		if payload_row and 0 == (payload_row[0] or 0):
			text = dfh_decode_planner_step_text(payload_row[1])
			if None is not text:
				r = {'step_index': idx, 'type': 'PLANNER_RESPONSE', 'status': 'DONE', 'content': text}
				rows.append(r)
	return r
# 2026-12-22 "Implement round-sliced platform ReviewProver and ProofVerifier contracts": https://github.com/dmitry-ai/harness/issues/818
# @used-by :meth:`Df.Harness.Arch.DispatchAborter.DispatchAborter.__ag_has_review_input()`
# @used-by :meth:`Df.Harness.Platform.Antigravity.ReviewProver.ReviewProver.__slice_round()`
# @used-by :meth:`test_arch_strategist_provenance.ArchStrategistProvenanceTests.test_03_antigravity_codex_and_opencode_extract_arch_pivot_input_receipts_and_truncated_headers()`
def dfh_ag_review_inputs(root: Any, rows: list[dict[str, Any]], parent_id: str, reviewer_id: str, *, role: str='ARCH', expected_package_sha256: str | None=None) -> list[dict[str, Any]]:
	root_p = dfh_canonicalize_root_dir(root, dfh_load_registry())
	found: list[dict[str, Any]] = []
	for pos, row in enumerate(rows):
		cmds = _ag_review_input_cmds(row, role=role)
		if not cmds:
			continue
		for nxt in rows[pos + 1:]:
			if 'GENERIC' != nxt.get('type'):
				break
			found.extend(_match_ag_output(str(nxt.get('content') or ''), cmds, root_p, parent_id, reviewer_id, role, int(nxt.get('step_index') or 0)))
	return RoundProofSliceSpecification.filter_expected_package(found, expected_package_sha256, 'Native Antigravity reviewer has no successful review-input execution for this immutable package')
# 2026-12-05 "Allow child subagent parent binding in Antigravity ReviewProver": https://github.com/dmitry-ai/harness/issues/549
# @used-by :func:`dfh_reviewer_assigned_package()`
# @used-by :func:`dfh_reviewer_incoming_prompts()`
# @used-by :meth:`Df.Harness.Platform.Antigravity.ParentBindingSpecification.ParentBindingSpecification.__first_assignment_input()`
# @used-by :meth:`Df.Harness.Platform.Antigravity.ReviewProver.ReviewProver.__round_prompts()`
# @used-by :mod:`Df.Harness.lib.ag_review_wait`
def dfh_is_incoming_assignment_row(idx: int, row: dict, parent_id: str | None) -> bool:
	rtype = row.get('type')
	content = str(row.get('content') or '')
	if 0 == idx and rtype in ('USER_INPUT', 'SYSTEM_MESSAGE', None):
		r = True
	elif 'USER_INPUT' == rtype:
		r = True
	elif 'SYSTEM_MESSAGE' == rtype:
		r = (not parent_id) or (f'sender={parent_id}' in content)
	else:
		r = False
	return r
_is_incoming_assignment_row = dfh_is_incoming_assignment_row
# @used-by :meth:`Df.Harness.Platform.Antigravity.ParentBindingSpecification.ParentBindingSpecification.__ancestor_inputs()`
# @used-by :meth:`Df.Harness.Platform.Antigravity.ParentBindingSpecification.ParentBindingSpecification.resolve_inputs()`
def dfh_resolve_parent_binding_inputs(backend, parent_id: str, parent_inputs: list, *, paths, native_inputs_fn, extract_transcript_fn) -> list:
	try:
		loaded = native_inputs_fn(backend, parent_id, paths=paths, include_meta=True)
	except (OSError, sqlite3.Error, ValueError):
		loaded = None
	if loaded:
		r = loaded
	else:
		r = [(item.get('step_index', idx), extract_transcript_fn(item)) for idx, item in enumerate(parent_inputs) if 'USER_INPUT' == item.get('type') and isinstance(item.get('content'), str)]
	return r
# 2026-12-22 "Implement round-sliced platform ReviewProver and ProofVerifier contracts": https://github.com/dmitry-ai/harness/issues/818
# @used-by :meth:`Df.Harness.Arch.DispatchAborter.DispatchAborter.__verify_proof_assignment()`
# @used-by :meth:`Df.Harness.Platform.Antigravity.ProofVerifier.ProofVerifier.run()`
# @used-by :meth:`test_arch_m92_wt3a_platform_round_slice.ArchM92Wt3aPlatformRoundSliceTests.test_01_antigravity_nested_json_truncated_receipt_and_model_ids_slice()`
# @used-by :meth:`test_df_harness_s11_wave2d_platform_cov.DfHarnessS11Wave2dPlatformCovTests.test_trace_effects_review_and_clarifications()`
def dfh_reviewer_assigned_package(native_log: str | Path, package: str, *, parent_id: str | None=None, final_step: int | None=None, round_start_step: int | None=None) -> bool:
	rows = dfh_read_jsonl_objects(Path(native_log))
	r = False
	for idx, row in enumerate(rows):
		if not isinstance(row, dict):
			continue
		step_idx = row.get('step_index')
		if None is not round_start_step and isinstance(step_idx, int) and step_idx <= round_start_step:
			continue
		if None is not final_step and isinstance(step_idx, int) and step_idx >= final_step:
			continue
		if dfh_is_incoming_assignment_row(idx, row, parent_id) and package in str(row.get('content') or ''):
			r = True
			break
	return r
# 2026-12-08 "Implement TurnCompactionAdapter and DispatchAborter trace-defect duality": https://github.com/dmitry-ai/harness/issues/609
# @used-by :meth:`Df.Harness.Arch.DispatchAborter.DispatchAborter.__verify_crashed_antigravity()`
def dfh_reviewer_incoming_prompts(rows: list, *, parent_id: str | None=None, parent_log: Path | None=None, reviewer_id: str | None=None, agent_name: str='arch-auditor') -> list[str]:
	out: list[str] = []
	_extend_unique_prompts(out, (row.get('content') for idx, row in enumerate(rows or ()) if isinstance(row, dict) and dfh_is_incoming_assignment_row(idx, row, parent_id)))
	if None is not parent_log and Path(parent_log).is_file() and reviewer_id:
		from Df.Harness.lib.ag_inputs import dfh_find_subagent_invocations
		p_rows = [r for r in dfh_read_jsonl_objects(Path(parent_log)) if isinstance(r, dict)]
		matches, extra = dfh_find_subagent_invocations(p_rows, reviewer_id, agent_name, out[0] if out else '')
		_extend_unique_prompts(out, (*(m[1].get('Prompt') for m in matches if isinstance(m[1], dict)), *extra))
	return out
# 2026-12-22 "Implement round-sliced platform ReviewProver and ProofVerifier contracts": https://github.com/dmitry-ai/harness/issues/818
# @used-by :meth:`Df.Harness.Platform.Antigravity.ReviewProver.ReviewProver.run()`
# @used-by :meth:`test_ag_review_sqlite_fallback.AgReviewSqliteFallbackTests.test_01_sqlite_planner_fallback_recovers_lagging_transcript()`
# @used-by :meth:`test_ag_review_sqlite_fallback.AgReviewSqliteFallbackTests.test_02_sqlite_planner_ignores_step_with_tool_calls()`
# @used-by :meth:`test_ag_review_sqlite_fallback.AgReviewSqliteFallbackTests.test_03_sqlite_planner_rejects_later_non_planner_step()`
def dfh_wait_for_reviewer_final_step(paths: dict, backend: Path, reviewer_id: str, *, wait_timeout: float=0.0, poll_interval: float=0.2, transcript_path_fn, db_path_fn, completed_statuses, expected_final_step: int | None=None) -> tuple:
	budget = min(max(0.0, float(wait_timeout or 0.0)), MAX_REVIEW_WAIT_SECONDS)
	deadline = time.monotonic() + budget
	conv_db = Path(paths['conversations_db'])
	while True:
		result, err_msg, maybe_pending = _probe_reviewer_final(paths, backend, reviewer_id, transcript_path_fn=transcript_path_fn, db_path_fn=db_path_fn, completed_statuses=completed_statuses, expected_final_step=expected_final_step)
		if None is not result:
			break
		in_flight = maybe_pending and _is_reviewer_in_flight(conv_db, reviewer_id)
		rem = deadline - time.monotonic()
		if 0.0 >= rem:
			if in_flight:
				raise RetryableProofError(f'{err_msg} (reviewer still streaming; retry or pass --wait-timeout <S>)')
			raise ValueError(err_msg)
		time.sleep(min(max(0.05, float(poll_interval)), rem))
	return result
