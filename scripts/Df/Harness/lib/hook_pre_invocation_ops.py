# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping
from contextlib import contextmanager
from pathlib import Path
from Df.Harness.lib import journal as dfh_journal
from Df.Harness.lib.path_resolve import dfh_project_paths, dfh_var_value
from Df.Harness.lib.runtime_context import dfh_default_user_locale
import hashlib
import json
import sqlite3
# 2026-11-26 "Move turn lifecycle subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/383
# 2026-12-12 "Support OpenCode sessions in Harness lifecycle and PreToolUse hooks": https://github.com/dmitry-ai/harness/issues/692
# @used-by :func:`dfh_binding_violation_message()`
def _diagnose_no_active_turn(msg: str, canon_root: Path, conversation_id: str, backend: Path, *, platform: str='antigravity') -> str | None:
	r: str | None = None
	try:
		from Df.Harness.lib.request_binding import dfh_format_binding_diagnostic
		if 'opencode' == platform:
			from Df.Harness.Platform.OpenCode.TurnScanner import TurnScanner as Scanner
		else:
			from Df.Harness.Platform.Antigravity.TurnScanner import TurnScanner as Scanner
		native = Scanner(canon_root, conversation_id, backend=backend).scan()
		if any((not t.get('completed') and (not t.get('aborted')) for t in native.get('turns') or [])):
			if '(binding=' not in msg:
				diag = native.get('binding_diagnostic') if isinstance(native.get('binding_diagnostic'), dict) else {}
				detail = dfh_format_binding_diagnostic(diag.get('expected_root') or str(canon_root), diag.get('binding'), expected_job_id=diag.get('expected_job_id'))
				r = f'{msg} ({detail})' if detail else msg
			else:
				r = msg
	except Exception:
		r = None
	return r
# 2026-12-21 "Implement SHA-256 COMPACT-1 verification and live active_worktrees diagnostics": https://github.com/dmitry-ai/harness/issues/806
# @used-by :func:`_format_turn_begin_tail()`
def _format_active_worktrees_part(canon_root: Path) -> str:
	from Df.Harness.Git.ActiveWorktreeLocator import ActiveWorktreeLocator
	wts = ActiveWorktreeLocator.list_active_worktrees(canon_root)
	items = [f"{wt['path']}@{wt['branch']}" if wt.get('branch') else wt['path'] for wt in wts]
	return f", active_worktrees={'; '.join(items)}" if items else ''
# 2026-12-06 "Inject answer-prepare command in PreInvocation and resolve conversation via TurnReceiptRepository": https://github.com/dmitry-ai/harness/issues/555
# 2026-12-06 "Enable Python 3.15 lazy_imports flag on hook and launcher boundaries": https://github.com/dmitry-ai/harness/issues/558
# 2026-12-07 "Encapsulate CLI lazy_imports and add CommandRegexBanSpecification": https://github.com/dmitry-ai/harness/issues/567
# @used-by :func:`_format_turn_begin_tail()`
def _format_answer_prepare_cmd(canon_root: Path, scratch_ans: str, turn_key: str, cid: str, *, platform: str='antigravity') -> str:
	try:
		cli_path = (Path(dfh_var_value('HARNESS_SCRIPTS_DIR')) / 'harness.py').as_posix()
	except Exception:
		cli_path = (Path(__file__).resolve().parents[3] / 'harness.py').as_posix()
	target_flag = f'--conversation {cid}' if cid else f'--turn-key {turn_key}'
	eff_plat = 'opencode' if 'opencode' == platform else 'antigravity'
	return f'python "{cli_path}" answer-prepare "{canon_root.as_posix()}" --response-file "{scratch_ans}" --consume-input {target_flag} --platform {eff_plat}'
# 2026-12-24 "Support lite preset in TurnAspectPolicy and project Aspect Policy metadata": https://github.com/dmitry-ai/harness/issues/873
# @used-by :func:`_format_turn_begin_tail()`
def _format_aspect_policy_part(res: Mapping) -> str:
	r = ''
	if isinstance(res.get('aspect_policy_digest'), Mapping):
		from Df.Harness.Aspect.AspectPolicyPresenter import AspectPolicyPresenter
		r = AspectPolicyPresenter.turn_begin_segment(res)
	return r
# 2026-12-30
# "Inject resolved_journals telemetry into PreInvocation turn-begin messages":
# https://github.com/dmitry-ai/harness/issues/1420
# @used-by :func:`_format_turn_begin_tail()`
def _format_resolved_journals_part(canon_root: Path, res: Mapping) -> str:
	r = ''
	joined, jdir = _load_turn_journal_scope(canon_root, res)
	if 'ꙮ' in joined:
		try:
			from Df.Harness.Journal.JournalCoordinate import JournalCoordinate
			from Df.Harness.Journal.JournalCoordinateResolver import JournalCoordinateResolver
			items: list[str] = []
			for coord in JournalCoordinate.extract_from_text(joined, require_step=True, max_items=8, local_only=True):
				hit = JournalCoordinateResolver.resolve(coord, canon_root, journal_dir=jdir)
				if hit.get('ok') and hit.get('path'):
					items.append(f"{coord.raw or coord.canonical_label}={hit['path']}")
			if items:
				r = f", resolved_journals={';'.join(items)}"
		except (OSError, ValueError):
			r = ''
	return r
# 2026-12-31
# "Add pure-stdlib LiveTurnTelemetryBuilder and PreInvocation Status Facts injection":
# https://github.com/dmitry-ai/harness/issues/1534
# @used-by :func:`_format_turn_begin_tail()`
def _format_status_facts_part(canon_root: Path, res: Mapping, ctx: tuple[str, str]) -> str:
	_ = res
	r = ''
	try:
		t_dir = dfh_project_paths(canon_root, exact_root=True).turns_dir
		if t_dir.is_dir():
			from Df.Harness.Hook.LiveTurnTelemetryBuilder import LiveTurnTelemetryBuilder
			turn_key, cid = ctx
			facts = LiveTurnTelemetryBuilder.format_status_facts(LiveTurnTelemetryBuilder.build(t_dir, turn_key, cid))
			if facts:
				r = f', {facts}'
	except Exception:
		r = ''
	return r
# 2026-12-30
# "Inject freestyle Expert Charter in PreInvocation turn-begin formatting":
# https://github.com/dmitry-ai/harness/issues/1303
# @used-by :func:`dfh_format_turn_begin_message()`
def _format_turn_begin_tail(canon_root: Path, res: Mapping, ctx: tuple[str, str, str]) -> str:
	from Df.Harness.Aspect.AspectPolicyPresenter import AspectPolicyPresenter
	def_loc = dfh_default_user_locale()
	loc_part = f', user_default_locale={def_loc}' if def_loc else ''
	# 2026-12-30
	# "Inject resolved_journals telemetry into PreInvocation turn-begin messages":
	# https://github.com/dmitry-ai/harness/issues/1420
	# 2026-12-31
	# "Add pure-stdlib LiveTurnTelemetryBuilder and PreInvocation Status Facts injection":
	# https://github.com/dmitry-ai/harness/issues/1534
	turn_key, cid, platform = ctx
	ap_part = _format_aspect_policy_part(res) + _format_resolved_journals_part(canon_root, res) + _format_status_facts_part(canon_root, res, (turn_key, cid))
	if AspectPolicyPresenter.is_freestyle_res(res):
		r = f'{loc_part}{ap_part}). {AspectPolicyPresenter.FREESTYLE_CHARTER}'
	# 2026-12-30
	# "Inject ANALYTICAL_CHARTER in PreInvocation turn-begin formatting":
	# https://github.com/dmitry-ai/harness/issues/1349
	elif AspectPolicyPresenter.is_analytical_res(res):
		r = f'{loc_part}{ap_part}). {AspectPolicyPresenter.ANALYTICAL_CHARTER}'
	else:
		from Df.Harness.lib.hook_addon_ops import dfh_format_pre_invocation_companion_warning
		sim_peers = [str(p) for p in (res.get('similar_project_repos') or res.get('similar_projects') or ()) if str(p).strip()]
		peer_part = f", similar_peers={','.join(sim_peers)}" if sim_peers else ''
		wt_part = _format_active_worktrees_part(canon_root) + ap_part
		comp_part = dfh_format_pre_invocation_companion_warning()
		scratch_ans = dfh_scratch_answer_path(canon_root, turn_key)
		prep_cmd = _format_answer_prepare_cmd(canon_root, scratch_ans, turn_key, cid, platform=platform)
		r = f'{peer_part}{loc_part}{wt_part}{comp_part}, scratch_answer={scratch_ans}, answer_prepare_cmd={prep_cmd}).'
	return r
# @used-by :func:`dfh_pre_flush_begin_context()`
def _has_planner_steps(conversations_dir: Path, conversation_id: str) -> bool:
	conv_db = conversations_dir / f'{conversation_id}.db'
	r = False
	if conv_db.is_file():
		conn = sqlite3.connect(conv_db.resolve().as_uri() + '?mode=ro', uri=True)
		try:
			r = None is not conn.execute('SELECT 1 FROM steps WHERE step_type=15 LIMIT 1').fetchone()
		except Exception:
			r = False
		finally:
			conn.close()
	return r
# 2026-12-30
# "Inject resolved_journals telemetry into PreInvocation turn-begin messages":
# https://github.com/dmitry-ai/harness/issues/1420
# @used-by :func:`_format_resolved_journals_part()`
def _load_turn_journal_scope(canon_root: Path, res: Mapping) -> tuple[str, str | None]:
	reqs = res.get('requests') if isinstance(res.get('requests'), list) else None
	jdir = str(res.get('journal') or '').strip() or None
	if None is reqs or None is jdir:
		data = _read_turn_state_json(canon_root, res)
		if None is reqs and isinstance(data.get('requests'), list):
			reqs = data['requests']
		if None is jdir and isinstance(data.get('journal'), str):
			jdir = data['journal'].strip() or None
	return ('\n'.join((str(it.get('text') or '') for it in (reqs or ()) if isinstance(it, Mapping) and it.get('text'))), jdir)
# 2026-12-30
# "Inject resolved_journals telemetry into PreInvocation turn-begin messages":
# https://github.com/dmitry-ai/harness/issues/1420
# @used-by :func:`_load_turn_journal_scope()`
def _read_turn_state_json(canon_root: Path, res: Mapping) -> dict:
	r: dict = {}
	tk = str(res.get('turn_key') or '').strip()
	if tk:
		st_rel = str(res.get('state') or '').strip()
		try:
			cand = (canon_root / st_rel) if st_rel else (dfh_project_paths(canon_root, exact_root=True).turns_dir / f'{tk}.json')
		except Exception:
			cand = canon_root / 'ꘖ/data/turns' / f'{tk}.json'
		try:
			if not (cand.is_symlink() or cand.is_junction()) and cand.is_file():
				data = json.loads(cand.read_text(encoding='utf-8'))
				if isinstance(data, dict):
					r = data
		except (OSError, ValueError):
			r = {}
	return r
# @used-by :func:`check_pre_invocation._binding_violation_message()`
# @used-by :meth:`Df.Harness.Hook.PreInvocationGate.PreInvocationGate.__run_begin()`
def dfh_binding_violation_message(exc: ValueError, canon_root: Path, conversation_id: str, backend: Path, *, platform: str='antigravity') -> str | None:
	msg = str(exc)
	if any((tok in msg for tok in ('partial record', 'primary/child identity is unavailable', 'Exact current native conversation UUID required', 'Exact native Antigravity conversation UUID required', 'Exact native OpenCode session ID'))):
		r: str | None = None
	elif any((tok in msg for tok in ('do not identify', 'bound to another project', 'already has a different journal', 'different native owner', 'exists in multiple Antigravity instances', 'exists in multiple OpenCode instances', 'A prepared answer does not cover'))):
		r = msg
	elif 'No active native user turn belonging entirely to this project' in msg:
		r = _diagnose_no_active_turn(msg, canon_root, conversation_id, backend, platform=platform)
	else:
		r = None
	return r
# @used-by :func:`Df.Harness.lib.hook_opencode_pretool_ops.dfh_oc_fallback_turn_binding()`
# @used-by :func:`Df.Harness.lib.hook_opencode_pretool_ops.dfh_oc_resolve_pre_tool_turn_binding()`
# @used-by :func:`check_pre_invocation._expected_turn_key()`
# @used-by :meth:`Df.Harness.Gate.ActiveTurnPointer.ActiveTurnPointer.__derive_turn_key()`
# @used-by :meth:`Df.Harness.Gate.GateEnforcementPolicy.GateEnforcementPolicy.__resolve_routed_binding()`
# @used-by :meth:`Df.Harness.Platform.Antigravity.TurnScanner.TurnScanner.__load_segment_turn_state()`
# @used-by tests/221–240/230.py::T230::_ensure_ag_e2e
# @used-by tests/41–60/51.py::T51::_write_turn_state
def dfh_expected_turn_key(backend: Path, conversation_id: str, start_step: int, *, platform: str='antigravity') -> str:
	eff_plat = 'opencode' if 'opencode' == platform else 'antigravity'
	prefix = 'oc' if 'opencode' == eff_plat else 'ag'
	identity = [eff_plat, str(backend.resolve()), conversation_id, f'{prefix}-{conversation_id}-{start_step}']
	raw = (json.dumps(identity, ensure_ascii=False, indent=2) + '\n').encode('utf-8')
	return hashlib.sha256(raw).hexdigest()[:40]
# 2026-12-06 "Inject answer-prepare command in PreInvocation and resolve conversation via TurnReceiptRepository": https://github.com/dmitry-ai/harness/issues/555
# @used-by :func:`check_pre_invocation._format_turn_begin_message()`
# @used-by :meth:`Df.Harness.Hook.PreInvocationGate.PreInvocationGate.__format_begin_response()`
# @used-by tests/201–220/210.py::T210::t6
# @used-by tests/21–40/22.py::T22::t10
# @used-by tests/21–40/22.py::T22::t11
# @used-by tests/21–40/22.py::T22::t12
# @used-by tests/21–40/22.py::T22::t13
# @used-by tests/21–40/22.py::T22::t7
# @used-by tests/21–40/22.py::T22::t9
# @used-by tests/221–240/222.py::T222::t4
# @used-by tests/221–240/222.py::T222::t5
def dfh_format_turn_begin_message(canon_root: Path, res: dict, *, conversation_id: str | None=None, platform: str='antigravity') -> dict:
	turn_key = str(res['turn_key'])
	cid = str(res.get('conversation_id') or conversation_id or '').strip()
	cid_part = f', conversation_id={cid}' if cid else ''
	title_info = res.get('conversation_title_sync') if isinstance(res.get('conversation_title_sync'), dict) else {}
	title_val = title_info.get('title')
	title_part = f', journal_title={title_val}' if title_val else ''
	# 2026-12-30
	# "Inject freestyle Expert Charter in PreInvocation turn-begin formatting":
	# https://github.com/dmitry-ai/harness/issues/1303
	tail = _format_turn_begin_tail(canon_root, res, (turn_key, cid, platform))
	# 2026-12-31
	# "Implement AdvisoryBus with covered PreInvocation drain":
	# https://github.com/dmitry-ai/harness/issues/1494
	advs = res.get('advisories') if isinstance(res.get('advisories'), list) else ()
	adv_tail = ''
	if advs:
		from Df.Harness.Hook.AdvisoryBus import AdvisoryBus
		adv_tail = AdvisoryBus.format_advisory_tail(advs)
	return {'injectSteps': [{'systemMessage': {'systemMessage': f'Harness PreInvocation: turn-begin initialized (turn_key={turn_key}{cid_part}{title_part}{tail}{adv_tail}'}}]}
# @used-by :func:`check_pre_invocation._latest_completed_user_step()`
# @used-by :meth:`Df.Harness.Hook.PreInvocationGate.PreInvocationGate.__resolve_step_and_target()`
def dfh_latest_completed_user_step(conversations_dir: Path, conversation_id: str) -> int | None:
	conv_db = conversations_dir / f'{conversation_id}.db'
	r: int | None = None
	if conv_db.is_file():
		conn = sqlite3.connect(conv_db.resolve().as_uri() + '?mode=ro', uri=True)
		try:
			row = conn.execute('SELECT MAX(idx) FROM steps WHERE step_type=14 AND status IN (3,5)').fetchone()
			r = int(row[0]) if row and None is not row[0] else None
		except Exception:
			r = None
		finally:
			conn.close()
	return r
# @used-by :func:`check_pre_invocation._pre_flush_begin_context()`
# @used-by :meth:`Df.Harness.Hook.PreInvocationGate.PreInvocationGate.__run_begin()`
@contextmanager
def dfh_pre_flush_begin_context(brain_dir: Path, conversations_dir: Path, conversation_id: str):
	logs_dir = brain_dir / conversation_id / '.system_generated/logs'
	full_t, comp_t = (logs_dir / 'transcript_full.jsonl', logs_dir / 'transcript.jsonl')
	if full_t.is_file() or comp_t.is_file() or _has_planner_steps(conversations_dir, conversation_id):
		yield
	else:
		from Df.Harness.lib.trace_common import PRE_FLUSH_READER_HOOK, dfh_read_jsonl_objects
		prev_hook = PRE_FLUSH_READER_HOOK[0]
		allowed = {full_t.resolve(), comp_t.resolve()}
		# @used-by :func:`dfh_pre_flush_begin_context()`
		def _empty_if_unflushed(source, *, partial_error=None):
			if not isinstance(source, (bytes, bytearray)) and (not Path(source).is_file()) and Path(source).resolve() in allowed:
				r: list = []
			else:
				PRE_FLUSH_READER_HOOK[0] = prev_hook
				try:
					r = dfh_read_jsonl_objects(source, partial_error=partial_error)
				finally:
					PRE_FLUSH_READER_HOOK[0] = _empty_if_unflushed
			return r
		PRE_FLUSH_READER_HOOK[0] = _empty_if_unflushed
		try:
			yield
		finally:
			PRE_FLUSH_READER_HOOK[0] = prev_hook
# @used-by :func:`check_pre_invocation._resolve_root()`
# @used-by :meth:`Df.Harness.Hook.WorkspaceContextFacade.WorkspaceContextFacade.resolve_hook_context()`
# @used-by :meth:`Df.Harness.Hook.WorkspaceContextFacade.WorkspaceContextFacade.resolve_pre_invocation()`
def dfh_resolve_hook_root(payload: dict) -> Path | None:
	from Df.Harness.lib.trace_common import dfh_local_uri_to_path
	cwd_raw = str(payload.get('cwd') or '').strip()
	r: Path | None = None
	if cwd_raw:
		cand = dfh_local_uri_to_path(cwd_raw) if cwd_raw.lower().startswith('file://') else Path(cwd_raw)
		r = Path(cand).resolve()
	else:
		ws = payload.get('workspacePaths')
		if isinstance(ws, list) and 1 == len(ws) and isinstance(ws[0], str) and ws[0].strip():
			raw = ws[0].strip()
			cand = dfh_local_uri_to_path(raw) if raw.lower().startswith('file://') else Path(raw)
			r = Path(cand).resolve()
	return r
# @used-by :func:`check_pre_invocation._resolve_pre_invocation_target()`
# @used-by :meth:`Df.Harness.Hook.PreInvocationGate.PreInvocationGate.__resolve_step_and_target()`
def dfh_resolve_pre_invocation_target(canon_root: Path, backend: Path, conversation_id: str, max_user_step: int, brain_dir: Path, conversations_dir: Path, t_path: Path | None) -> Path | None:
	from Df.Harness.lib.turn_routing_ops import dfh_resolve_active_turn_state
	orig_st = dfh_resolve_active_turn_state(dfh_journal.dfh_turns_dir(canon_root, explicit_only=True), conversation_id, max_user_step)
	if isinstance(orig_st, dict) and 'handed_off' == orig_st.get('status'):
		r: Path | None = None
	else:
		routed = dfh_routed_pre_invocation_root(canon_root, conversation_id, max_user_step, brain_dir, conversations_dir, t_path)
		r = None if dfh_turn_step_already_covered(dfh_journal.dfh_turns_dir(routed, explicit_only=True), backend, conversation_id, max_user_step) else routed
	return r
# 2026-12-12 "Support OpenCode sessions in Harness lifecycle and PreToolUse hooks": https://github.com/dmitry-ai/harness/issues/692
# @used-by :meth:`Df.Harness.Hook.PreInvocationGate.PreInvocationGate.__resolve_step_and_target()`
def dfh_resolve_opencode_pre_invocation_target(canon_root: Path, backend: Path, conversation_id: str, max_user_step: int, user_text: str | None) -> Path | None:
	from Df.Harness.lib.turn_routing_ops import dfh_resolve_active_turn_state, dfh_resolve_handoff_target_root
	orig_turns = dfh_journal.dfh_turns_dir(canon_root, explicit_only=True)
	orig_st = dfh_resolve_active_turn_state(orig_turns, conversation_id, max_user_step)
	if isinstance(orig_st, dict) and 'handed_off' == orig_st.get('status'):
		r: Path | None = None
	else:
		routed = dfh_resolve_handoff_target_root(orig_turns, conversation_id, max_user_step, user_text=user_text)
		eff_root = routed if None is not routed else canon_root
		r = None if dfh_turn_step_already_covered(dfh_journal.dfh_turns_dir(eff_root, explicit_only=True), backend, conversation_id, max_user_step) else eff_root
	return r
# @used-by :func:`check_pre_invocation._routed_pre_invocation_root()`
# @used-by :func:`dfh_resolve_pre_invocation_target()`
def dfh_routed_pre_invocation_root(canon_root: Path, conversation_id: str, max_user_step: int, brain_dir: Path, conversations_dir: Path, t_path: Path | None) -> Path:
	from Df.Harness.lib.turn_routing_ops import dfh_resolve_handoff_target_root
	routed = dfh_resolve_handoff_target_root(dfh_journal.dfh_turns_dir(canon_root, explicit_only=True), conversation_id, max_user_step, brain_dir=brain_dir, conversations_dir=conversations_dir, t_path=t_path)
	return routed if None is not routed else canon_root
# @used-by :func:`_format_turn_begin_tail()`
# @used-by :func:`check_pre_invocation._scratch_answer_path()`
def dfh_scratch_answer_path(canon_root: Path, turn_key: str) -> str:
	try:
		r = (dfh_project_paths(canon_root, exact_root=True).scratch_dir / f'answer-{turn_key}.md').as_posix()
	except Exception:
		r = (canon_root / 'ꘖ/data/scratch' / f'answer-{turn_key}.md').as_posix()
	return r
# @used-by :func:`check_pre_invocation._summary_primary_status()`
# @used-by :meth:`Df.Harness.Hook.WorkspaceContextFacade.WorkspaceContextFacade.__resolve_pre_invocation_tracked()`
def dfh_summary_primary_status(conversations_db: Path, conversation_id: str) -> str:
	r = 'unavailable'
	if conversations_db.is_file():
		conn = sqlite3.connect(conversations_db.resolve().as_uri() + '?mode=ro', uri=True)
		try:
			row = conn.execute('SELECT parent_conversation_id FROM conversation_summaries WHERE conversation_id=?', (conversation_id,)).fetchone()
			if None is not row:
				r = 'child' if bool(row[0]) else 'primary'
		except Exception:
			r = 'unavailable'
		finally:
			conn.close()
	return r
# @used-by :func:`check_pre_invocation._terminate_error()`
# @used-by :meth:`Df.Harness.Hook.PreInvocationGate.PreInvocationGate.__run_begin()`
# @used-by :meth:`Df.Harness.Hook.WorkspaceContextFacade.WorkspaceContextFacade.__resolve_ag_context()`
# @used-by tests/21–40/26.py::T26::t1
def dfh_terminate_error(message: str) -> dict:
	return {'injectSteps': [{'errorMessage': {'userMessage': f'Harness PreInvocation turn-begin blocked: {message}'}}], 'terminationBehavior': 'terminate'}
# @used-by :func:`check_pre_invocation._turn_step_already_covered()`
# @used-by :func:`dfh_resolve_opencode_pre_invocation_target()`
# @used-by :func:`dfh_resolve_pre_invocation_target()`
def dfh_turn_step_already_covered(t_dir: Path, backend: Path, conversation_id: str, max_user_step: int) -> bool:
	from Df.Harness.lib.turn_routing_ops import dfh_resolve_active_turn_state
	st = dfh_resolve_active_turn_state(t_dir, conversation_id, max_user_step)
	return isinstance(st, dict) and st.get('status') in ('open', 'prepared', 'delivered', 'conflict', 'handed_off')