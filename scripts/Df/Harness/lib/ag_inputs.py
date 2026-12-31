# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Harness.Runtime.SettingsLoader import SettingsLoader
from Df.Harness.lib.ag_wire import dfh_decode_user_step_entry
from Df.Harness.lib.request_binding import dfh_canonical_path, dfh_format_binding_diagnostic, dfh_native_project_id, dfh_review_project_id, dfh_scoped_inputs
from Df.Harness.lib.runtime_resolve import dfh_resolve_antigravity_paths
from Df.Harness.lib.trace_common import UUID_PATTERN, dfh_extract_resource_uri, dfh_iter_antigravity_subagents, dfh_local_uri_to_path, dfh_open_readonly_sqlite, dfh_parse_tool_args, dfh_read_jsonl_objects
from Df.Harness.lib.trace_review import dfh_current_turn_requests, dfh_require_turn_binding
import json
import re
# 2026-11-26 "Move turn lifecycle subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/383
ANTIGRAVITY_MODEL_TIERS = ('flash_lite', 'flash', 'pro')
COMPLETED_STEP_STATUSES = (3, 5)
# 2026-12-21 "Support dual-model Orchestrator in ag_wire and move model tiers to runtime.json": https://github.com/dmitry-ai/harness/issues/807
DEFAULT_FAIL_CLOSED_TIER_ROLES = ('ARCH', 'STRATEGIST', 'AA', 'AF')
# 2026-12-21 "Support dual-model Orchestrator in ag_wire and move model tiers to runtime.json": https://github.com/dmitry-ai/harness/issues/807
# @used-by :func:`dfh_fail_closed_tier_roles()`
def _antigravity_platform_cfg(settings_fn=None) -> dict:
	# 2026-12-29
	# "Implement structural ModelFamilyClassifier across ag_wire, QuotaCachePolicy, and ag_inputs":
	# https://github.com/dmitry-ai/harness/issues/1289
	cfg = _load_runtime_cfg(settings_fn)
	plats = cfg.get('platforms') if isinstance(cfg, dict) else None
	ag = plats.get('antigravity') if isinstance(plats, dict) else None
	return ag if isinstance(ag, dict) else {}
# 2026-12-30
# "Allow DispatchAborter to abort crashed Antigravity reviewers with NUL-corrupted transcripts":
# https://github.com/dmitry-ai/harness/issues/1419
# @used-by :func:`_match_event_subagents()`
def _collect_extra_messages(calls: list[dict], child_id: str, extra_messages: list) -> None:
	for call in calls:
		if 'send_message' == call.get('name'):
			args = dfh_parse_tool_args(call.get('args', {}))
			if args.get('Recipient') == child_id and isinstance(args.get('Message'), str):
				extra_messages.append(args['Message'])
# @used-by :func:`dfh_extract_subagent_step_anchors()`
def _extract_event_direct_uuids(ev: dict, out: list[str]) -> bool:
	content = str(ev.get('content') or '')
	if ev.get('type') in ('EPHEMERAL_MESSAGE', 'SYSTEM_MESSAGE', 'GENERIC') and re.match('^\\s*(?:The following is a <SYSTEM_MESSAGE>[^\\n]*\\n+\\s*)?<SYSTEM_MESSAGE>', content):
		sys_header = re.split('\\bcontent=', content, maxsplit=1)[0]
		for m_u in re.findall(f'\\[Message\\]\\s+timestamp=[^\\n]*?\\bsender=({UUID_PATTERN})\\b', sys_header, flags=re.I) + re.findall(f'\\bSubagent\\b[^\\n]{{0,80}}?\\b({UUID_PATTERN})\\b', sys_header, flags=re.I):
			if m_u.lower() not in out:
				out.append(m_u.lower())
	calls = [c for c in ev.get('tool_calls') or () if isinstance(c, dict)]
	for call in calls:
		if 'send_message' == call.get('name'):
			recip = str(dfh_parse_tool_args(call.get('args', {})).get('Recipient') or '').strip().lower()
			if re.fullmatch(UUID_PATTERN, recip) and recip not in out:
				out.append(recip)
	return any(('invoke_subagent' == c.get('name') for c in calls))
# @used-by :func:`dfh_extract_subagent_step_anchors()`
def _extract_invoke_output_uuids(rows_list: list, pos: int, uuid_re, out: list[str]) -> None:
	for cand in rows_list[pos + 1:]:
		if not isinstance(cand, dict):
			continue
		if cand.get('type') in ('PLANNER_RESPONSE', 'USER_INPUT', 'CHECKPOINT'):
			break
		if 'GENERIC' == cand.get('type') and cand.get('content'):
			for m_u in _uuids_from_generic_text(str(cand.get('content')), uuid_re):
				if m_u.lower() not in out:
					out.append(m_u.lower())
# 2026-12-30
# "Allow DispatchAborter to abort crashed Antigravity reviewers with NUL-corrupted transcripts":
# https://github.com/dmitry-ai/harness/issues/1419
# @used-by :func:`_match_event_subagents()`
def _invocation_returns_child(parent_rows: list, pos: int, child_id: str) -> bool:
	target = child_id.lower()
	uuid_re = re.compile(f'\\b({UUID_PATTERN})\\b', re.I)
	r = False
	for cand in parent_rows[pos + 1:]:
		if not isinstance(cand, dict) or cand.get('type') in ('PLANNER_RESPONSE', 'USER_INPUT', 'CHECKPOINT'):
			break
		if 'GENERIC' == cand.get('type') and any((target == uid.lower() for uid in _uuids_from_generic_text(str(cand.get('content') or ''), uuid_re))):
			r = True
			break
	return r
# 2026-12-29
# "Implement structural ModelFamilyClassifier across ag_wire, QuotaCachePolicy, and ag_inputs":
# https://github.com/dmitry-ai/harness/issues/1289
# @used-by :func:`_antigravity_platform_cfg()`
# @used-by :func:`dfh_antigravity_model_tiers()`
def _load_runtime_cfg(settings_fn=None) -> dict:
	load_cfg = settings_fn if None is not settings_fn else (lambda: SettingsLoader().run())
	try:
		cfg = load_cfg()
	except (OSError, ValueError):
		cfg = None
	return cfg if isinstance(cfg, dict) else {}
# @used-by :func:`dfh_find_crashed_subagent_invocations()`
# @used-by :func:`dfh_find_subagent_invocations()`
def _match_event_subagents(parent_rows: list, i: int, spec: dict, acc: tuple[list, list]) -> None:
	event, matches, extra_messages = (parent_rows[i], acc[0], acc[1])
	calls = [c for c in event.get('tool_calls', []) if isinstance(c, dict)]
	_collect_extra_messages(calls, spec['child_id'], extra_messages)
	subs = [sub for call in calls for sub in dfh_iter_antigravity_subagents(call) if sub.get('TypeName') == spec['agent_name']]
	if subs:
		linked = _invocation_returns_child(parent_rows, i, spec['child_id'])
		single_ok = spec['allow_empty'] and 1 == len(subs) and linked
		for sub in subs:
			if _subagent_matches_target(sub, spec['initial_prompt'], single_ok):
				_record_matched_subagent(event.get('step_index'), sub, (spec['require_inherit_error'], linked), matches)
# 2026-12-26 "Anchor subagent trace events to per-child interaction steps across TurnScanners": https://github.com/dmitry-ai/harness/issues/981
# @used-by :func:`dfh_extract_subagent_step_anchors()`
def _merge_subagent_anchor(anchors: dict[str, int | None], found: list[str], raw_step) -> None:
	ev_step = raw_step if int is type(raw_step) else None
	for uid in found:
		prev = anchors.get(uid)
		if uid not in anchors or (None is not ev_step and (None is prev or ev_step > prev)):
			anchors[uid] = ev_step
# 2026-12-30
# "Allow DispatchAborter to abort crashed Antigravity reviewers with NUL-corrupted transcripts":
# https://github.com/dmitry-ai/harness/issues/1419
# @used-by :func:`_match_event_subagents()`
def _record_matched_subagent(step_idx, sub: dict, ctx: tuple[str | None, bool], matches: list) -> None:
	raw_model = sub.get('Model')
	eff = raw_model.strip().lower() if isinstance(raw_model, str) and raw_model.strip() else 'inherit'
	if None is not ctx[0] and 'inherit' != eff:
		raise ValueError(ctx[0])
	matches.append((step_idx, sub, ctx[1]))
# @used-by :func:`dfh_workspace_context()`
def _resolve_ws_context_entry(roots: list, p_roots: list[Path]) -> list:
	if not roots:
		r = [(-1, str(p_roots[0]), 'antigravity-project-id')] if 1 == len(p_roots) else []
	elif 1 < len(roots):
		r = [(-1, None, 'antigravity-workspace-uris')]
	else:
		w_path = dfh_canonical_path(dfh_local_uri_to_path(roots[0]))
		target = p_roots[0] if (not w_path.exists()) and 1 == len(p_roots) and p_roots[0].exists() else w_path
		r = [(-1, str(target), 'antigravity-project-id' if target != w_path else 'antigravity-workspace-uris')]
	return r
# 2026-12-30
# "Allow DispatchAborter to abort crashed Antigravity reviewers with NUL-corrupted transcripts":
# https://github.com/dmitry-ai/harness/issues/1419
# @used-by :func:`_match_event_subagents()`
def _subagent_matches_target(sub: dict, initial_prompt: str, single_empty_ok: bool) -> bool:
	prompt = sub.get('Prompt')
	return bool(prompt) and (prompt in initial_prompt if initial_prompt else single_empty_ok)
# @used-by :func:`_extract_invoke_output_uuids()`
# @used-by :func:`_invocation_returns_child()`
def _uuids_from_generic_text(cand_text: str, uuid_re) -> list[str]:
	r: list[str] = []
	if not re.search('(?:^|\\n)(?:File Path:\\s*`?file://|Showing lines \\d+-\\d+ of \\d+|Partial read \\(lines \\d+-\\d+ of \\d+\\)|Command exited with code \\d+\\.|Tool is running as a background task)', cand_text):
		r = re.findall(f'"(?:conversationId|agent_id|subagent_id)"\\s*:\\s*"({UUID_PATTERN})"', cand_text, flags=re.I) + re.findall(f'\\b(?:Subagents?|subagents?|workers?|coordinators?)\\b[^\\n]{{0,80}}?\\b({UUID_PATTERN})\\b', cand_text, flags=re.I)
		if not r and re.fullmatch(f'\\s*({UUID_PATTERN})\\s*', cand_text, flags=re.I):
			r = uuid_re.findall(cand_text)
	return r
# 2026-12-21 "Support dual-model Orchestrator in ag_wire and move model tiers to runtime.json": https://github.com/dmitry-ai/harness/issues/807
# @used-by :meth:`Df.Harness.Platform.Antigravity.ExecutorMetadataReader.ExecutorMetadataReader.__resolve_child_requested()`
# @used-by tests/141–160/147.py::T147::t4
def dfh_antigravity_model_tiers(settings_fn=None) -> tuple[str, ...]:
	# 2026-12-29
	# "Implement structural ModelFamilyClassifier across ag_wire, QuotaCachePolicy, and ag_inputs":
	# https://github.com/dmitry-ai/harness/issues/1289
	cfg = _load_runtime_cfg(settings_fn)
	plats = cfg.get('platforms') if isinstance(cfg.get('platforms'), dict) else {}
	ag = plats.get('antigravity') if isinstance(plats.get('antigravity'), dict) else {}
	raw = ag.get('model_tiers')
	if isinstance(raw, (list, tuple)):
		r = tuple(dict.fromkeys((item.strip().lower() for item in raw if isinstance(item, str) and item.strip())))
	else:
		cp = cfg.get('control_plane')
		profs = cp.get('profiles') if isinstance(cp, dict) and isinstance(cp.get('profiles'), dict) else {}
		derived = tuple(sorted({str(v.get('preferred_tier') or '').strip().lower() for v in profs.values() if isinstance(v, dict) and str(v.get('preferred_tier') or '').strip()}))
		r = tuple(dict.fromkeys((*ANTIGRAVITY_MODEL_TIERS, *derived)))
	return r
# @used-by :func:`Df.Harness.lib.ag_daemon.dfh_discover_live_daemon()`
# @used-by :func:`Df.Harness.lib.ag_metadata._match_log_path_to_instance()`
# @used-by :func:`Df.Harness.lib.ag_metadata.dfh_native_invocation()`
# @used-by :func:`Df.Harness.lib.ag_metadata.dfh_proof_paths()`
# @used-by :func:`Df.Harness.lib.completion_core._native_companion_dbs()`
# @used-by :func:`agent_tools.platforms.antigravity._antigravity_paths()`
# @used-by :func:`dfh_native_requests()`
# @used-by :func:`dfh_request_scope()`
# @used-by :func:`dfh_require_current_binding()`
# @used-by :func:`dfh_workspace_context()`
# @used-by :meth:`Df.Harness.Arch.DeadDispatchReaper.DeadDispatchReaper.__find_ag_reviewer_id()`
# @used-by :meth:`Df.Harness.Arch.DispatchAborter.DispatchAborter.__verify_crashed_antigravity()`
# @used-by :meth:`Df.Harness.Arch.ReviewStorageRouter.ReviewStorageRouter.__discover_active_session_root()`
# @used-by :meth:`Df.Harness.Platform.Antigravity.ExecutorMetadataReader.ExecutorMetadataReader.run()`
# @used-by :meth:`Df.Harness.Platform.Antigravity.ParentBindingSpecification.ParentBindingSpecification.validate_if_present()`
# @used-by :meth:`Df.Harness.Platform.Antigravity.ReviewProver.ReviewProver.run()`
# @used-by :meth:`Df.Harness.Platform.Antigravity.TitleSyncer.TitleSyncer.run()`
# @used-by :meth:`Df.Harness.Platform.Antigravity.ToolTraceReader.ToolTraceReader.__resolve_paths()`
# @used-by :meth:`Df.Harness.Platform.Antigravity.TurnScanner.TurnScanner.__init__()`
def dfh_antigravity_paths(backend=None, *, instance=None, conversation_id=None, settings_fn=None) -> dict:
	load_cfg = settings_fn if None is not settings_fn else (lambda: SettingsLoader().run())
	try:
		cfg = load_cfg()
	except (OSError, ValueError):
		cfg = None
	return dfh_resolve_antigravity_paths(backend=backend, instance=instance, conversation_id=conversation_id, config=cfg, settings_fn=load_cfg)
# @used-by :func:`Df.Harness.lib.ag_metadata.dfh_model_metadata()`
# @used-by :func:`Df.Harness.lib.ag_metadata.dfh_query_step_model_ids()`
# @used-by :func:`dfh_native_inputs()`
# @used-by :meth:`Df.Harness.Platform.Antigravity.ReviewProver.ReviewProver.run()`
# @used-by :meth:`Df.Harness.Platform.Antigravity.ToolTraceReader.ToolTraceReader.run()`
# @used-by :meth:`Df.Harness.Platform.Antigravity.TurnScanner.TurnScanner.__load_statuses_and_journal()`
def dfh_conversation_db_path(backend, conversation_id: str, *, error_msg: str='Exact native conversation UUID required', paths=None) -> Path:
	if not re.fullmatch('[a-f0-9-]{36}', conversation_id):
		raise ValueError(error_msg)
	conv_dir = Path(paths['conversations_dir']) if paths else Path(backend) / 'conversations'
	return conv_dir / (conversation_id + '.db')
# 2026-12-26 "Anchor subagent trace events to per-child interaction steps across TurnScanners": https://github.com/dmitry-ai/harness/issues/981
# @used-by :func:`dfh_extract_subagent_uuids()`
# @used-by :meth:`Df.Harness.Platform.SubagentAnchorResolver.SubagentAnchorResolver.antigravity_anchors()`
# @used-by tests/21–40/35.py::T35::t1
def dfh_extract_subagent_step_anchors(rows_slice: list) -> dict[str, int | None]:
	anchors: dict[str, int | None] = {}
	rows_list = rows_slice if isinstance(rows_slice, list) else []
	uuid_re = re.compile(f'\\b({UUID_PATTERN})\\b', re.I)
	for pos, ev in enumerate(rows_list):
		if isinstance(ev, dict):
			found: list[str] = []
			if _extract_event_direct_uuids(ev, found):
				_extract_invoke_output_uuids(rows_list, pos, uuid_re, found)
			_merge_subagent_anchor(anchors, found, ev.get('step_index'))
	return anchors
# @used-by :meth:`Df.Harness.Platform.Antigravity.TurnScanner.TurnScanner.__resolve_subagent_child()`
# @used-by tests/21–40/35.py::T35::t1
def dfh_extract_subagent_uuids(rows_slice: list) -> list[str]:
	# 2026-12-26 "Anchor subagent trace events to per-child interaction steps across TurnScanners": https://github.com/dmitry-ai/harness/issues/981
	return list(dfh_extract_subagent_step_anchors(rows_slice))
# 2026-12-21 "Support dual-model Orchestrator in ag_wire and move model tiers to runtime.json": https://github.com/dmitry-ai/harness/issues/807
# @used-by :meth:`Df.Harness.Platform.Antigravity.ExecutorMetadataReader.ExecutorMetadataReader.__resolve_child_requested()`
def dfh_fail_closed_tier_roles(settings_fn=None) -> tuple[str, ...]:
	raw = _antigravity_platform_cfg(settings_fn).get('fail_closed_tier_roles')
	return tuple(dict.fromkeys((item.strip().upper() for item in raw if isinstance(item, str) and item.strip()))) if isinstance(raw, (list, tuple)) else DEFAULT_FAIL_CLOSED_TIER_ROLES
# 2026-12-30
# "Allow DispatchAborter to abort crashed Antigravity reviewers with NUL-corrupted transcripts":
# https://github.com/dmitry-ai/harness/issues/1419
# @used-by :func:`Df.Harness.lib.ag_review_wait.dfh_reviewer_incoming_prompts()`
# @used-by tests/181–200/189.py::T189::t4
def dfh_find_crashed_subagent_invocations(parent_rows: list, child_id: str, agent_name: str) -> tuple[list, list]:
	matches, extra_messages = ([], [])
	spec = {'agent_name': agent_name, 'allow_empty': True, 'child_id': child_id, 'initial_prompt': '', 'require_inherit_error': None}
	for i in range(len(parent_rows)):
		_match_event_subagents(parent_rows, i, spec, (matches, extra_messages))
	return (matches, extra_messages)
# @used-by :func:`Df.Harness.lib.ag_metadata.dfh_native_invocation()`
# @used-by :func:`Df.Harness.lib.ag_review_wait.dfh_reviewer_incoming_prompts()`
# @used-by :meth:`Df.Harness.Platform.Antigravity.ReviewProver.ReviewProver.__select_invocation()`
# @used-by tests/181–200/189.py::T189::t4
def dfh_find_subagent_invocations(parent_rows: list, child_id: str, agent_name: str, initial_prompt: str, *, require_inherit_error: str | None=None) -> tuple[list, list]:
	matches, extra_messages = ([], [])
	spec = {'agent_name': agent_name, 'allow_empty': False, 'child_id': child_id, 'initial_prompt': initial_prompt, 'require_inherit_error': require_inherit_error}
	for i in range(len(parent_rows)):
		_match_event_subagents(parent_rows, i, spec, (matches, extra_messages))
	return (matches, extra_messages)
# @used-by :func:`dfh_native_inputs()`
def dfh_load_transcript_inputs(backend, conversation_id: str, *, paths=None) -> dict:
	brain_dir = Path(paths['brain_dir']) if paths else Path(backend) / 'brain'
	t_path = dfh_transcript_path(brain_dir, conversation_id)
	r: dict = {}
	if t_path.is_file():
		try:
			r = {obj.get('step_index'): obj for obj in dfh_read_jsonl_objects(t_path) if isinstance(obj, dict) and 'USER_INPUT' == obj.get('type')}
		except (OSError, ValueError):
			r = {}
	return r
# @used-by :func:`dfh_request_scope()`
# @used-by :meth:`Df.Harness.Platform.Antigravity.ParentBindingSpecification.ParentBindingSpecification.resolve_inputs()`
# @used-by :meth:`Df.Harness.Platform.Antigravity.TurnScanner.TurnScanner.__load_context()`
def dfh_native_inputs(backend, conversation_id: str, *, paths=None, include_meta: bool=False) -> list:
	db_path = dfh_conversation_db_path(backend, conversation_id, error_msg='Exact current native conversation UUID required', paths=paths)
	with dfh_open_readonly_sqlite(db_path) as conn:
		rows = conn.execute('SELECT idx,status,step_format,step_payload FROM steps WHERE step_type=14 AND status IN (3,5) ORDER BY idx').fetchall()
	cache: dict = {}
	r: list = []
	for index, status, format_id, payload in rows:
		if 0 != format_id:
			raise ValueError('Native request format is unsupported; save exact requests from the current chat, without reconstruction')
		text, meta = dfh_decode_user_step_entry(payload, status, index, lambda: cache.setdefault('rows', dfh_load_transcript_inputs(backend, conversation_id, paths=paths)))
		r.append((index, text, meta) if include_meta else (index, text))
	return r
# @used-by :func:`agent_tools.platforms.antigravity.native_requests()`
def dfh_native_requests(root, conversation_id: str, *, backend=None, instance=None, settings_fn=None) -> list[dict]:
	paths = dfh_antigravity_paths(backend=backend, instance=instance, conversation_id=conversation_id, settings_fn=settings_fn)
	selected, _, _ = dfh_request_scope(root, conversation_id, Path(paths['backend_dir']), paths=paths, settings_fn=settings_fn)
	return dfh_current_turn_requests(selected, conversation_id, 'antigravity-ui', 'Native Antigravity requests do not identify this project; open the chat in the exact project workspace or pass its /upwork-init URL')
# @used-by :func:`dfh_workspace_context()`
def dfh_project_roots(backend, project_id, *, paths=None) -> list[Path]:
	r: list[Path] = []
	if isinstance(project_id, str) and project_id.strip() and project_id not in ('outside-of-project', 'default-cli-project'):
		projects_dir = Path(paths['projects_dir']) if paths else Path(backend).resolve().parent / 'config/projects'
		candidate = projects_dir / f'{project_id}.json'
		if candidate.is_file():
			try:
				data = json.loads(candidate.read_text(encoding='utf-8-sig'))
				r = [dfh_canonical_path(dfh_local_uri_to_path(dfh_extract_resource_uri(res))) for res in (data.get('projectResources') or {}).get('resources') or () if dfh_extract_resource_uri(res)]
			except Exception:
				r = []
	return r
# @used-by :func:`agent_tools.platforms.antigravity._request_scope()`
# @used-by :func:`dfh_native_requests()`
# @used-by :func:`dfh_require_current_binding()`
# @used-by :meth:`Df.Harness.Platform.Antigravity.TurnScanner.TurnScanner.__load_context()`
def dfh_request_scope(root, conversation_id: str, backend, *, inputs=None, until=None, identifier=None, paths=None, contexts=None, settings_fn=None):
	job_id = identifier if None is not identifier else dfh_native_project_id(root)
	resolved = paths or dfh_antigravity_paths(backend=backend, conversation_id=conversation_id, settings_fn=settings_fn)
	eff_inputs = dfh_native_inputs(backend, conversation_id, paths=resolved, include_meta=True) if None is inputs else inputs
	eff_contexts = dfh_workspace_context(backend, conversation_id, paths=resolved, settings_fn=settings_fn) if None is contexts else contexts
	return dfh_scoped_inputs(root, job_id, eff_inputs, eff_contexts, until=until)
# @used-by :func:`agent_tools.platforms.antigravity.require_current_binding()`
# @used-by :meth:`Df.Harness.Platform.Antigravity.ParentBindingSpecification.ParentBindingSpecification.resolve_inputs()`
# @used-by :meth:`Df.Harness.Platform.Antigravity.ParentBindingSpecification.ParentBindingSpecification.verify_parent_binding()`
def dfh_require_current_binding(root, conversation_id: str, *, backend=None, instance=None, inputs=None, until=None, role: str='AA', settings_fn=None):
	paths = dfh_antigravity_paths(backend=backend, instance=instance, conversation_id=conversation_id, settings_fn=settings_fn)
	job_id = dfh_review_project_id(root, role=role)
	selected, active, binding = dfh_request_scope(root, conversation_id, Path(paths['backend_dir']), inputs=inputs, until=until, identifier=job_id, paths=paths, settings_fn=settings_fn)
	diag = dfh_format_binding_diagnostic(str(Path(root).resolve()), binding, expected_job_id=job_id)
	return dfh_require_turn_binding(selected, active, binding, f'Native Antigravity conversation is currently bound to another project or no exact project root ({diag})')
# @used-by :func:`Df.Harness.lib.ag_metadata.dfh_native_invocation()`
# @used-by :func:`dfh_load_transcript_inputs()`
# @used-by :meth:`Df.Harness.Arch.DeadDispatchReaper.DeadDispatchReaper.__find_ag_reviewer_id()`
# @used-by :meth:`Df.Harness.Arch.DispatchAborter.DispatchAborter.__verify_crashed_antigravity()`
# @used-by :meth:`Df.Harness.Platform.Antigravity.ParentBindingSpecification.ParentBindingSpecification.__ancestor_inputs()`
# @used-by :meth:`Df.Harness.Platform.Antigravity.ParentBindingSpecification.ParentBindingSpecification.validate_if_present()`
# @used-by :meth:`Df.Harness.Platform.Antigravity.ReviewProver.ReviewProver.run()`
# @used-by :meth:`Df.Harness.Platform.Antigravity.ToolTraceReader.ToolTraceReader.run()`
# @used-by :meth:`Df.Harness.Platform.Antigravity.TurnScanner.TurnScanner.__load_context()`
# @used-by :meth:`Df.Harness.Platform.Antigravity.TurnScanner.TurnScanner.__resolve_subagent_child()`
def dfh_transcript_path(brain_dir, conversation_id: str) -> Path:
	logs_dir = Path(brain_dir) / conversation_id / '.system_generated/logs'
	full_trace = logs_dir / 'transcript_full.jsonl'
	compact_trace = logs_dir / 'transcript.jsonl'
	return full_trace if full_trace.is_file() else (compact_trace if compact_trace.is_file() else full_trace)
# @used-by :func:`agent_tools.platforms.antigravity._workspace_context()`
# @used-by :func:`dfh_request_scope()`
# @used-by :meth:`Df.Harness.Arch.ReviewStorageRouter.ReviewStorageRouter.__discover_active_session_root()`
# @used-by :meth:`Df.Harness.Platform.Antigravity.ParentBindingSpecification.ParentBindingSpecification.__hop_workspace_matches()`
# @used-by :meth:`Df.Harness.Platform.Antigravity.TurnScanner.TurnScanner.__load_context()`
def dfh_workspace_context(backend, conversation_id: str, *, paths=None, settings_fn=None) -> list:
	resolved = paths or dfh_antigravity_paths(backend=backend, conversation_id=conversation_id, settings_fn=settings_fn)
	file = Path(resolved['conversations_db'])
	r: list = []
	if file.is_file():
		with dfh_open_readonly_sqlite(file) as conn:
			columns = {row[1] for row in conn.execute('PRAGMA table_info(conversation_summaries)')}
			has_ws = 'workspace_uris' in columns
			sql = 'SELECT workspace_uris, project_id FROM conversation_summaries WHERE conversation_id=?' if 'project_id' in columns else 'SELECT workspace_uris, NULL FROM conversation_summaries WHERE conversation_id=?'
			row = conn.execute(sql, (conversation_id,)).fetchone() if has_ws else None
		if has_ws:
			roots = json.loads(row[0]) if row and row[0] else []
			project_id = row[1] if row and 1 < len(row) else None
			if not isinstance(roots, list) or any((not isinstance(rt, str) or (not rt.startswith('file://')) for rt in roots)):
				raise ValueError('Native Antigravity workspace_uris format is unsupported')
			r = _resolve_ws_context_entry(roots, dfh_project_roots(backend, project_id, paths=resolved))
	return r
