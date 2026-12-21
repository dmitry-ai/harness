# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
import re
# 2026-12-21 "Support dual-model Orchestrator in ag_wire and move model tiers to runtime.json": https://github.com/dmitry-ai/harness/issues/807
_EFFORT_PATTERN = 'minimal|low|medium|high|xhigh|max|ultra'
_EFFORT_SET = frozenset(_EFFORT_PATTERN.split('|'))
_GEMINI_DISPLAY_RE = re.compile(f'^Gemini\\s+(.+?)\\s*\\(({_EFFORT_PATTERN})\\)$', re.IGNORECASE)
_ORCHESTRATOR_EXECUTORS = {'carbon': frozenset({'carbon', 'neon', 'helium', 'hydrogen', 'flash', 'flash-lite'}), 'neon': frozenset({'neon', 'helium', 'hydrogen', 'flash', 'flash-lite'})}
_ORCHESTRATOR_PAREN_RE = re.compile('^Orchestrator\\s*\\((.+)\\)$', re.IGNORECASE)
_ORCHESTRATOR_SLUG_RE = re.compile('^orchestrator[-:/\\s]+(.+)$', re.IGNORECASE)
# 2026-11-26 "Move turn lifecycle subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/383
# @used-by :func:`_decode_message_payload()`
# @used-by :meth:`test_df_harness_s11_wave2d_tail_cov.DfHarnessS11Wave2dTailCovTests.test_platform_turn_scanner_and_ag_tail()`
def _decode_media_lines(msg_fields: list) -> str | None:
	medias: list[str] = []
	for field, kind, val in msg_fields:
		if 9 == field and 2 == kind:
			m_fields = {mf: mv.decode('utf-8', 'replace') for mf, mk, mv in dfh_wire_fields(val) if 2 == mk and mf in (1, 4, 5)}
			uri = m_fields.get(5) or m_fields.get(4) or m_fields.get(1)
			if uri:
				medias.append(f'[Image: {uri}]')
	return '\n'.join(medias) if medias else None
# @used-by :func:`dfh_decode_user_step_entry()`
def _decode_message_payload(payload: bytes | None, status: int) -> tuple[str | None, dict]:
	r, meta = (None, {})
	messages = [val for field, kind, val in dfh_wire_fields(payload or b'') if 19 == field and 2 == kind]
	if messages:
		msg_fields = list(dfh_wire_fields(messages[0]))
		meta = dfh_extract_user_step_meta(msg_fields)
		texts = [val.decode('utf-8') for field, kind, val in msg_fields if 2 == field and 2 == kind and val.decode('utf-8').strip()]
		if not texts and 5 == status:
			texts = dfh_wire_path(messages[0], (3, 1))
		r = texts[0] if texts else _decode_media_lines(msg_fields)
	return (r, meta)
# @used-by :func:`_decode_wire_value()`
# @used-by :func:`dfh_wire_fields()`
def _decode_varint(data: bytes, offset: int) -> tuple[int, int]:
	value, shift = (0, 0)
	while True:
		byte = data[offset]
		offset += 1
		value |= (byte & 127) << shift
		if 128 > byte:
			break
		shift += 7
		if 70 < shift:
			raise ValueError('Unsupported native protobuf varint')
	return (value, offset)
# @used-by :func:`dfh_wire_fields()`
def _decode_wire_value(data: bytes, offset: int, kind: int):
	if 0 == kind:
		r = _decode_varint(data, offset)
	elif 2 == kind:
		size, offset = _decode_varint(data, offset)
		value = data[offset:offset + size]
		if len(value) != size:
			raise ValueError('Native protobuf field is truncated')
		r = (value, offset + size)
	elif kind in (1, 5):
		size = 8 if 1 == kind else 4
		r = (data[offset:offset + size], offset + size)
	else:
		raise ValueError('Unsupported native protobuf encoding')
	return r
# @used-by :func:`_extract_item_slash_cmds()`
def _extract_cmd_names(blob: bytes) -> list[str]:
	r: list[str] = []
	for a, b, c in dfh_wire_fields(blob):
		if 1 == a and 2 == b:
			for x, y, z in dfh_wire_fields(c):
				if 1 == x and 2 == y:
					name = z.decode('utf-8', 'replace').strip()
					if name:
						r.append(name)
	return r
# @used-by :func:`_parse_structured_item()`
def _extract_item_slash_cmds(sv: bytes, seen_non_ws: bool) -> list[dict]:
	r: list[dict] = []
	try:
		for ssf, ssk, ssv in dfh_wire_fields(sv):
			if 27 == ssf and 2 == ssk:
				for name in _extract_cmd_names(ssv):
					r.append({'name': name, 'leading': not seen_non_ws})
	except (ValueError, IndexError, TypeError):
		pass
	return r
# 2026-12-16 "Implement SQLite PLANNER_RESPONSE fallback for Antigravity review proof": https://github.com/dmitry-ai/harness/issues/753
# @used-by :func:`dfh_decode_planner_step_text()`
def _first_planner_text(fields: list[tuple]) -> str | None:
	r: str | None = None
	for target in (8, 1):
		vals = [bytes.decode(val, 'utf-8', 'replace') for field, kind, val in fields if target == field and 2 == kind]
		non_empty = [txt for txt in vals if txt.strip()]
		if non_empty:
			r = non_empty[0]
			break
	return r
# 2026-12-21 "Support dual-model Orchestrator in ag_wire and move model tiers to runtime.json": https://github.com/dmitry-ai/harness/issues/807
# @used-by :func:`dfh_generation_matches_executor()`
def _gemini_family(value: str) -> str | None:
	r: str | None = None
	match = re.match('^gemini-(?:\\d+(?:\\.\\d+)?-)?([a-z0-9-]+)$', value.strip().lower())
	if match:
		tokens = match.group(1).split('-')
		while 1 < len(tokens) and (tokens[-1] in _EFFORT_SET or 'tiered' == tokens[-1] or 1 == len(tokens[-1])):
			tokens.pop()
		r = '-'.join(tokens) if tokens else None
	return r
# 2026-12-21 "Support dual-model Orchestrator in ag_wire and move model tiers to runtime.json": https://github.com/dmitry-ai/harness/issues/807
# @used-by :func:`dfh_generation_matches_executor()`
def _orchestrator_allowed_families(families: list[str]) -> frozenset[str]:
	primary = families[0]
	return frozenset(families) if 1 < len(families) else _ORCHESTRATOR_EXECUTORS.get(primary, frozenset({primary, 'helium', 'hydrogen', 'flash', 'flash-lite'}))
# 2026-12-21 "Support dual-model Orchestrator in ag_wire and move model tiers to runtime.json": https://github.com/dmitry-ai/harness/issues/807
# @used-by :func:`_parse_orchestrator_config()`
def _orchestrator_raw_spec(text: str) -> str:
	match = _ORCHESTRATOR_PAREN_RE.fullmatch(text) or _ORCHESTRATOR_SLUG_RE.fullmatch(text)
	return match.group(1).strip() if match else ''
# 2026-12-21 "Support dual-model Orchestrator in ag_wire and move model tiers to runtime.json": https://github.com/dmitry-ai/harness/issues/807
# @used-by :func:`dfh_configuration()`
def _parse_gemini_display(text: str) -> dict | None:
	match = _GEMINI_DISPLAY_RE.fullmatch(text)
	r: dict | None = None
	if match:
		slug = _slug_keep_versions(match.group(1))
		if slug:
			r = {'model': f'gemini-{slug}', 'effort': match.group(2).lower()}
	return r
# 2026-12-21 "Support dual-model Orchestrator in ag_wire and move model tiers to runtime.json": https://github.com/dmitry-ai/harness/issues/807
# @used-by :func:`dfh_configuration()`
def _parse_orchestrator_config(text: str) -> dict | None:
	raw_spec = _orchestrator_raw_spec(text)
	r: dict | None = None
	if raw_spec:
		families, effort = ([], None)
		for chunk in re.split('[/+]', raw_spec):
			fam, eff = _parse_orchestrator_part(chunk)
			if fam and fam not in families:
				families.append(fam)
			if None is effort and eff:
				effort = eff
		if families:
			r = {'model': 'orchestrator-' + '+'.join(families), 'effort': effort, 'dual_model': True, 'orchestrator_family': families[0], 'orchestrator_families': families}
	return r
# 2026-12-21 "Support dual-model Orchestrator in ag_wire and move model tiers to runtime.json": https://github.com/dmitry-ai/harness/issues/807
# @used-by :func:`_parse_orchestrator_config()`
def _parse_orchestrator_part(part: str) -> tuple[str | None, str | None]:
	slug = _slug_keep_versions(part)
	slug = re.sub('^gemini-(?:\\d+(?:\\.\\d+)?-)?', '', slug)
	match = re.fullmatch(f'(.+)-({_EFFORT_PATTERN})', slug)
	return (match.group(1), match.group(2)) if match else (slug or None, None)
# @used-by :func:`dfh_extract_user_step_meta()`
def _parse_structured_item(val: bytes, seen_non_ws: bool, slash_commands: list[dict]) -> bool:
	try:
		sub_fields = list(dfh_wire_fields(val))
	except (ValueError, IndexError, TypeError):
		sub_fields = []
	for sf, sk, sv in sub_fields:
		if 1 == sf and 2 == sk and sv.decode('utf-8', 'replace').strip():
			seen_non_ws = True
		elif 2 == sf and 2 == sk:
			found = _extract_item_slash_cmds(sv, seen_non_ws)
			slash_commands.extend(found)
			seen_non_ws = True
			if found:
				break
	return seen_non_ws
# 2026-12-21 "Support dual-model Orchestrator in ag_wire and move model tiers to runtime.json": https://github.com/dmitry-ai/harness/issues/807
# @used-by :func:`_parse_gemini_display()`
# @used-by :func:`_parse_orchestrator_part()`
def _slug_keep_versions(text: str) -> str:
	return re.sub('[^a-z0-9.]+|(?<!\\d)\\.|\\.(?!\\d)', '-', text.strip().lower()).strip('-')
# @used-by :func:`dfh_wire_path()`
def _wire_step_values(values: list, field: int) -> list:
	found: list = []
	for value in values:
		try:
			found.extend((part for number, kind, part in dfh_wire_fields(value or b'') if number == field and 2 == kind))
		except (ValueError, IndexError, TypeError):
			continue
	return found
# 2026-12-21 "Support dual-model Orchestrator in ag_wire and move model tiers to runtime.json": https://github.com/dmitry-ai/harness/issues/807
# @used-by :func:`Df.Harness.lib.ag_metadata.dfh_apply_requested_config()`
# @used-by :func:`Df.Harness.lib.ag_metadata.dfh_model_metadata()`
# @used-by :func:`dfh_generation_matches_executor()`
# @used-by :meth:`Df.Harness.Meta.TimestampFormatter.TimestampFormatter.split_model_and_effort()`
# @used-by :meth:`Df.Harness.Platform.Antigravity.ExecutorMetadataReader.ExecutorMetadataReader.__has_mismatch()`
# @used-by :meth:`Df.Harness.Platform.Antigravity.TurnScanner.TurnScanner.__finalize_segment()`
# @used-by :meth:`test_ag_orchestrator_executor_metadata.AgOrchestratorExecutorMetadataTests.test_02_ag_wire_parses_standard_gemini_display_and_dual_model_orchestrator()`
# @used-by :meth:`test_ag_orchestrator_executor_metadata.AgOrchestratorExecutorMetadataTests.test_07_review_prover_orchestrator_inherit_dotted_gemini_versions_and_rogue_step_without_executor_meta()`
def dfh_configuration(value) -> dict:
	if not isinstance(value, str) or (not value.strip()):
		r: dict = {'model': None, 'effort': None}
	else:
		text = value.strip()
		parsed = _parse_orchestrator_config(text) or _parse_gemini_display(text)
		if None is not parsed:
			r = parsed
		else:
			match = re.fullmatch(f'(.+)-({_EFFORT_PATTERN})', text)
			r = {'model': match[1], 'effort': match[2]} if match else {'model': text, 'effort': None}
	return r
# 2026-12-16 "Implement SQLite PLANNER_RESPONSE fallback for Antigravity review proof": https://github.com/dmitry-ai/harness/issues/753
# @used-by :func:`Df.Harness.lib.ag_review_wait._sqlite_planner_final()`
def dfh_decode_planner_step_text(payload: bytes | None) -> str | None:
	r: str | None = None
	try:
		p20 = [val for field, kind, val in dfh_wire_fields(payload or b'') if 20 == field and 2 == kind]
		fields = list(dfh_wire_fields(p20[0])) if p20 else []
	except (ValueError, IndexError, TypeError):
		fields = []
	if fields and (not any((7 == field and 2 == kind for field, kind, _ in fields))):
		r = _first_planner_text(fields)
	return r
# @used-by :func:`Df.Harness.lib.ag_inputs.dfh_native_inputs()`
# @used-by :func:`agent_tools.platforms.antigravity._decode_user_step()`
# @used-by :func:`dfh_extract_step_text()`
def dfh_decode_user_step_entry(payload, status: int, index: int, load_transcript) -> tuple[str, dict]:
	r, meta = (None, {})
	try:
		r, meta = _decode_message_payload(payload, status)
	except (IndexError, UnicodeError):
		if 5 != status:
			raise ValueError('Exact native user text is unavailable; do not reconstruct it from summaries')
	if None is r and 5 == status:
		r = dfh_extract_transcript_user_input(load_transcript().get(index))
	if None is r:
		raise ValueError('Exact native user text is unavailable; do not reconstruct it from summaries')
	return (r, meta)
# @used-by :func:`Df.Harness.lib.turn_routing_ops._extract_step_text_from_db()`
# @used-by :meth:`test_df_harness_s11_wave2d_platform_cov.DfHarnessS11Wave2dPlatformCovTests.test_trace_effects_review_and_clarifications()`
def dfh_extract_step_text(payload) -> str | None:
	r: str | None = None
	try:
		r, _ = dfh_decode_user_step_entry(payload, 3, 0, lambda: {})
	except ValueError:
		r = None
	return r
# @used-by :func:`dfh_decode_user_step_entry()`
# @used-by :meth:`Df.Harness.Platform.Antigravity.ParentBindingSpecification.ParentBindingSpecification.resolve_inputs()`
def dfh_extract_transcript_user_input(t_row) -> str | None:
	r: str | None = None
	if isinstance(t_row, dict):
		raw = t_row.get('content')
		if isinstance(raw, str):
			m = re.search('<USER_REQUEST>\\r?\\n([\\s\\S]*?)\\r?\\n</USER_REQUEST>', raw)
			if m and m.group(1).strip():
				r = m.group(1)
			elif raw.strip() and '<USER_REQUEST>' not in raw:
				r = raw
		if None is r and isinstance(t_row.get('media'), list):
			uris = [f"[Image: {item['uri']}]" for item in t_row['media'] if isinstance(item, dict) and item.get('uri')]
			if uris:
				r = '\n'.join(uris)
	return r
# @used-by :func:`_decode_message_payload()`
def dfh_extract_user_step_meta(msg_fields: list) -> dict:
	has_items, seen_non_ws, slash_commands = (False, False, [])
	for field, kind, val in msg_fields:
		if 3 == field and 2 == kind:
			has_items = True
			seen_non_ws = _parse_structured_item(val, seen_non_ws, slash_commands)
	return {'has_structured_items': True, 'slash_commands': slash_commands} if has_items else {}
# 2026-12-21 "Support dual-model Orchestrator in ag_wire and move model tiers to runtime.json": https://github.com/dmitry-ai/harness/issues/807
# @used-by :func:`Df.Harness.lib.ag_metadata.dfh_observed_matches_executor()`
# @used-by :meth:`test_ag_orchestrator_executor_metadata.AgOrchestratorExecutorMetadataTests.test_03_generation_matches_executor_supports_gemini_templates_and_orchestrator_rejects_foreign()`
# @used-by :meth:`test_ag_orchestrator_executor_metadata.AgOrchestratorExecutorMetadataTests.test_07_review_prover_orchestrator_inherit_dotted_gemini_versions_and_rogue_step_without_executor_meta()`
# @used-by :meth:`test_df_harness_s11_wave2d_platform_cov.DfHarnessS11Wave2dPlatformCovTests.test_trace_effects_review_and_clarifications()`
def dfh_generation_matches_executor(generation_model, executor_model) -> bool:
	r = False
	if isinstance(generation_model, str) and generation_model.strip() and isinstance(executor_model, str) and executor_model.strip():
		g_val, e_val = (generation_model.strip(), executor_model.strip())
		if g_val == e_val or g_val.startswith(e_val + '-'):
			r = True
		else:
			cfg = dfh_configuration(e_val)
			g_fam = _gemini_family(g_val)
			if cfg.get('dual_model'):
				r = None is not g_fam and g_fam in _orchestrator_allowed_families(cfg['orchestrator_families'])
			elif None is not g_fam:
				r = g_fam == _gemini_family(str(cfg.get('model') or ''))
	return r
# @used-by :func:`Df.Harness.lib.ag_metadata._read_step_model_history()`
# @used-by :func:`Df.Harness.lib.ag_metadata.dfh_query_step_model_ids()`
# @used-by :func:`_decode_media_lines()`
# @used-by :func:`_decode_message_payload()`
# @used-by :func:`_extract_cmd_names()`
# @used-by :func:`_extract_item_slash_cmds()`
# @used-by :func:`_parse_structured_item()`
# @used-by :func:`_wire_step_values()`
# @used-by :func:`dfh_decode_planner_step_text()`
# @used-by :meth:`Df.Harness.Meta.MetricsSummarizer.MetricsSummarizer.wire_fields()`
# @used-by :meth:`Df.Harness.Perf.AntigravitySqliteTimelineAdapter.AntigravitySqliteTimelineAdapter.__decode_hook_decision()`
# @used-by :meth:`Df.Harness.Perf.AntigravitySqliteTimelineAdapter.AntigravitySqliteTimelineAdapter.__decode_metadata()`
# @used-by :meth:`Df.Harness.Perf.AntigravitySqliteTimelineAdapter.AntigravitySqliteTimelineAdapter.__decode_status_done()`
# @used-by :meth:`Df.Harness.Perf.AntigravitySqliteTimelineAdapter.AntigravitySqliteTimelineAdapter.__decode_status_item()`
# @used-by :meth:`Df.Harness.Perf.AntigravitySqliteTimelineAdapter.AntigravitySqliteTimelineAdapter.__decode_timestamp()`
def dfh_wire_fields(data: bytes) -> list[tuple]:
	offset, r = (0, [])
	while offset < len(data):
		tag, offset = _decode_varint(data, offset)
		field, kind = (tag >> 3, tag & 7)
		if not field:
			raise ValueError('Unsupported native protobuf field')
		value, offset = _decode_wire_value(data, offset, kind)
		r.append((field, kind, value))
	return r
# @used-by :func:`Df.Harness.lib.ag_metadata._read_model_table_rows()`
# @used-by :func:`_decode_message_payload()`
def dfh_wire_path(blob, path) -> list[str]:
	values = [blob]
	for field in path:
		values = _wire_step_values(values, field)
	r: list[str] = []
	for value in values:
		try:
			text = value.decode('utf-8')
			if text.strip():
				r.append(text)
		except UnicodeError:
			pass
	return r
