# 2026-12-20 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-20 "Implement composite deliverable envelope codec and journal artifact header metadata": https://github.com/dmitry-ai/harness/issues/788
from __future__ import annotations
from collections.abc import Sequence
from typing import Any
import json
import re
ARTIFACT_BEGIN_PREFIX = '<!-- df-artifact:begin '
ARTIFACT_END_MARKER = '<!-- df-artifact:end -->'
_BEGIN_LINE_RE = re.compile(r'^<!-- df-artifact:begin (\{[^\r\n]*\}) -->$')
_FENCE_OPEN_RE = re.compile(r'^ {0,3}(`{3,}|~{3,})(.*)$')
_JSON_SEPS = (',', ':')
# @used-by :func:`_apply_group_rewrites()`
def _apply_masked_replace(body: str, pairs: list[tuple[str, str]]) -> str:
	out: list[str] = []
	fence: tuple[str, int] | None = None
	for line in body.splitlines(keepends=True):
		fence, in_fence = _step_fence(line.rstrip('\r\n'), fence)
		out.append(line if in_fence else _replace_outside_code(line, pairs))
	return ''.join(out)
# @used-by :func:`dfh_extract_comparable_chat_body()`
def _apply_group_rewrites(body: str, raw_list: Sequence[Any]) -> str:
	spanned, fallback = _split_rewrite_entries(raw_list)
	r = body
	for start, end, tgt, src in sorted(spanned, key=lambda x: x[0], reverse=True):
		if 0 <= start <= end <= len(r) and r[start:end] == tgt:
			r = r[:start] + src + r[end:]
	if fallback:
		fallback.sort(key=lambda item: len(item[0]), reverse=True)
		r = _apply_masked_replace(r, fallback)
	return r
# @used-by :func:`_scan_envelope_blocks()`
def _close_or_open_block(stripped: str, pos: int, line_len: int, cur: dict[str, Any] | None, blocks: list[dict[str, Any]]) -> dict[str, Any] | None:
	r = cur
	if None is cur:
		m = _BEGIN_LINE_RE.fullmatch(stripped)
		decoded = dfh_decode_begin_marker(m.group(1)) if None is not m else None
		if None is not decoded:
			r = {'begin_end': pos + line_len, 'meta': decoded, 'start': pos}
	elif ARTIFACT_END_MARKER == stripped:
		blocks.append({**cur, 'end': pos + line_len, 'end_start': pos})
		r = None
	return r
# @used-by :func:`dfh_extract_comparable_chat_body()`
def _first_chat_tail(blocks: Sequence[dict[str, Any]]) -> str:
	meta = blocks[0]['meta'] if blocks else {}
	raw_tail = meta.get('chat_tail')
	if isinstance(raw_tail, str):
		r = raw_tail
	else:
		nl = meta.get('chat_tail_nl')
		r = '\n' * nl if int is type(nl) and 0 <= nl <= 8 else ''
	return r
# @used-by :func:`dfh_split_inline_code()`
def _next_code_span(line: str, start: int) -> tuple[int, tuple[int, int] | None]:
	n = len(line)
	j = start
	while j < n and '`' == line[j]:
		j += 1
	width, pos, span = (j - start, j, None)
	while pos < n:
		nxt = line.find('`', pos)
		if -1 == nxt:
			break
		end = nxt
		while end < n and '`' == line[end]:
			end += 1
		if end - nxt == width:
			span = (start, end)
			break
		pos = end
	return (j, span)
# @used-by :func:`_apply_masked_replace()`
def _replace_outside_code(line: str, pairs: list[tuple[str, str]]) -> str:
	out: list[str] = []
	for seg, is_code in dfh_split_inline_code(line):
		cur = seg
		if not is_code:
			for tgt, src in pairs:
				cur = cur.replace(tgt, src)
		out.append(cur)
	return ''.join(out)
# @used-by :func:`dfh_extract_artifact_blocks()`
# @used-by :func:`dfh_extract_comparable_chat_body()`
# @used-by :func:`dfh_has_artifact_envelope()`
# @used-by :func:`dfh_strip_artifact_blocks()`
# @used-by :func:`dfh_strip_markers_only()`
def _scan_envelope_blocks(text: str) -> list[dict[str, Any]]:
	raw = text or ''
	blocks: list[dict[str, Any]] = []
	if ARTIFACT_BEGIN_PREFIX in raw and ARTIFACT_END_MARKER in raw:
		fence, cur, pos = (None, None, 0)
		for line in raw.splitlines(keepends=True):
			stripped = line.rstrip('\r\n')
			fence, in_fence = _step_fence(stripped, fence)
			if not in_fence:
				cur = _close_or_open_block(stripped, pos, len(line), cur, blocks)
			pos += len(line)
	return blocks
# @used-by :func:`_apply_group_rewrites()`
def _split_rewrite_entries(raw_list: Sequence[Any]) -> tuple[list[tuple[int, int, str, str]], list[tuple[str, str]]]:
	spanned: list[tuple[int, int, str, str]] = []
	fallback: list[tuple[str, str]] = []
	for rw in raw_list:
		if not isinstance(rw, dict):
			continue
		anc, src_u = (rw.get('anchor') or rw.get('Anchor'), rw.get('source_uri') or rw.get('Source'))
		tgt = str(rw.get('target_raw') or rw.get('Target Raw') or (f'({anc})' if anc else '')).strip()
		src = str(rw.get('source_raw') or rw.get('Source Raw') or (f'({src_u})' if src_u else '')).strip()
		span = rw.get('span') or rw.get('Span')
		if tgt and src and isinstance(span, (list, tuple)) and 2 == len(span) and all((int is type(v) for v in span)):
			spanned.append((span[0], span[1], tgt, src))
		elif tgt and src and (tgt, src) not in fallback:
			fallback.append((tgt, src))
	return (spanned, fallback)
# @used-by :func:`_apply_masked_replace()`
# @used-by :func:`_scan_envelope_blocks()`
def _step_fence(stripped: str, fence: tuple[str, int] | None) -> tuple[tuple[str, int] | None, bool]:
	if None is not fence:
		closing = bool(re.match(rf'^ {{0,3}}{re.escape(fence[0])}{{{fence[1]},}}[ \t]*$', stripped))
		r: tuple[tuple[str, int] | None, bool] = (None if closing else fence, True)
	else:
		m = _FENCE_OPEN_RE.match(stripped)
		opened = (m.group(1)[0], len(m.group(1))) if None is not m and ('~' == m.group(1)[0] or '`' not in m.group(2)) else None
		r = (opened, None is not opened)
	return r
# 2026-12-20 "Wire composite deliverable envelope parity across delivery reconcilers": https://github.com/dmitry-ai/harness/issues/789
# @used-by :func:`Df.Harness.lib.completion_record.dfh_matches_recorded_response()`
# @used-by :func:`Df.Harness.lib.completion_record.dfh_record()`
# @used-by :func:`Df.Harness.lib.journal_core.dfh_norm_journal_response_text()`
def dfh_comparable_journal_body(text: str, *, header_extractor: Any=None) -> str:
	raw = text or ''
	if None is header_extractor:
		hdr, body = (None, raw)
	else:
		try:
			hdr, body = header_extractor(raw)
		except Exception:
			hdr, body = (None, raw)
	hdr_arts = hdr.get('Artifacts') if isinstance(hdr, dict) else None
	return dfh_extract_comparable_chat_body(body, header_artifacts=hdr_arts)
# @used-by :func:`_close_or_open_block()`
# @used-by :meth:`Df.Harness.Gate.EphemeralArtifactLinkSpecification.EphemeralArtifactLinkSpecification.__is_envelope_marker_line()`
# @used-by :meth:`Df.Harness.Gate.PlanDeliverableSpecification.PlanDeliverableSpecification.__block_line_spans()`
# @used-by :meth:`Df.Harness.Gate.PlanDeliverableSpecification.PlanDeliverableSpecification.__is_valid_begin_line()`
def dfh_decode_begin_marker(raw_json: str) -> dict[str, Any] | None:
	r: dict[str, Any] | None = None
	try:
		parsed = json.loads(raw_json)
	except ValueError:
		parsed = None
	if isinstance(parsed, dict):
		r = parsed
	return r
# @used-by :meth:`Df.Harness.Artifact.CompositeDeliverableBuilder.CompositeDeliverableBuilder.__render_block()`
def dfh_encode_begin_marker(meta: dict[str, Any]) -> str:
	payload = json.dumps(meta, ensure_ascii=False, separators=_JSON_SEPS, sort_keys=True)
	return f'{ARTIFACT_BEGIN_PREFIX}{payload} -->'
# @used-by :meth:`Df.Harness.Artifact.DeliverableEnvelopeCodec.DeliverableEnvelopeCodec.parse_descriptors()`
# @used-by :meth:`Df.Harness.Gate.PlanDeliverableSpecification.PlanDeliverableSpecification.assemble_for_turn()`
# @used-by :meth:`Df.Harness.Gate.PlanDeliverableSpecification.PlanDeliverableSpecification.evaluate()`
def dfh_extract_artifact_blocks(text: str) -> list[dict[str, Any]]:
	return [b['meta'] for b in _scan_envelope_blocks(text)]
# @used-by :func:`dfh_comparable_journal_body()`
# @used-by :func:`dfh_response_bodies_match()`
# @used-by :meth:`Df.Harness.Artifact.DeliverableEnvelopeCodec.DeliverableEnvelopeCodec.extract_comparable_chat_body()`
# @used-by :meth:`test_deliverable_envelope_codec.DeliverableEnvelopeCodecTests.test_03_inline_dedup_header_artifacts_block_and_stdlib_ops_isolation()`
# @used-by :meth:`test_deliverable_envelope_codec.DeliverableEnvelopeCodecTests.test_05_fenced_markers_and_prose_marker_mentions_preserve_roundtrip()`
def dfh_extract_comparable_chat_body(text: str, *, header_artifacts: Sequence[dict[str, Any]] | None=None) -> str:
	raw = text or ''
	blocks = _scan_envelope_blocks(raw)
	if not blocks and (not header_artifacts):
		r = raw
	else:
		body = (raw[:blocks[0]['start']].rstrip('\r\n') + _first_chat_tail(blocks)) if blocks else raw
		groups = [b['meta'] for b in blocks] if blocks else [g for g in (header_artifacts or ()) if isinstance(g, dict)]
		for item in reversed(groups):
			rw_list = item.get('rewritten_uris') or item.get('Rewritten URIs') or ()
			if rw_list:
				body = _apply_group_rewrites(body, rw_list)
		r = body
	return r
# @used-by :meth:`Df.Harness.Meta.Blocks.Blocks.build_artifacts()`
def dfh_format_artifact_header_entry(item: dict[str, Any]) -> dict[str, Any]:
	rewrites = []
	for rw in (item.get('rewritten_uris') or item.get('Rewritten URIs') or ()):
		if isinstance(rw, dict):
			entry: dict[str, Any] = {'Anchor': str(rw.get('anchor') or rw.get('Anchor') or ''), 'Source': str(rw.get('source_uri') or rw.get('Source') or ''), 'Source Raw': str(rw.get('source_raw') or rw.get('Source Raw') or ''), 'Target Raw': str(rw.get('target_raw') or rw.get('Target Raw') or '')}
			span = rw.get('span') or rw.get('Span')
			if isinstance(span, (list, tuple)) and 2 == len(span):
				entry['Span'] = list(span)
			rewrites.append(entry)
	pairs = (('ID', str(item.get('artifact_id') or item.get('id') or item.get('ID') or '').strip() or None), ('Title', str(item.get('title') or item.get('Title') or '').strip() or None), ('Anchor', str(item.get('anchor') or item.get('Anchor') or '').strip() or None), ('SHA-256', str(item.get('sha256') or item.get('SHA-256') or '').strip() or None), ('Source URI', str(item.get('source_uri') or item.get('Source URI') or '').strip() or None), ('Rewritten URIs', rewrites or None), ('Backfilled', True if item.get('backfilled') or item.get('Backfilled') else None))
	return {k: v for k, v in pairs if None is not v}
# @used-by :func:`dfh_response_bodies_match()`
# @used-by :meth:`Df.Harness.Artifact.DeliverableEnvelopeCodec.DeliverableEnvelopeCodec.has_envelope()`
# @used-by :meth:`Df.Harness.Gate.PlanDeliverableSpecification.PlanDeliverableSpecification.assemble_for_turn()`
# @used-by :meth:`Df.Harness.Journal.ArtifactBackfillReconciler.ArtifactBackfillReconciler.__resolve_step_context()`
# @used-by :meth:`Df.Harness.Journal.ArtifactBackfillReconciler.ArtifactBackfillReconciler.__step_matches_all()`
# @used-by :meth:`test_deliverable_envelope_codec.DeliverableEnvelopeCodecTests.test_03_inline_dedup_header_artifacts_block_and_stdlib_ops_isolation()`
# @used-by :meth:`test_deliverable_envelope_codec.DeliverableEnvelopeCodecTests.test_05_fenced_markers_and_prose_marker_mentions_preserve_roundtrip()`
def dfh_has_artifact_envelope(text: str) -> bool:
	return bool(_scan_envelope_blocks(text))
# 2026-12-20 "Wire composite deliverable envelope parity across delivery reconcilers": https://github.com/dmitry-ai/harness/issues/789
# @used-by :func:`Df.Harness.lib.completion_record._group_payload_matches()`
# @used-by :func:`Df.Harness.lib.completion_record._resolve_existing_group_payload()`
# @used-by :func:`Df.Harness.lib.hook_stop_ops.dfh_evaluate_prepared_match()`
def dfh_response_bodies_match(disk_text: str, incoming_text: str, *, header_extractor: Any=None, norm_fn: Any=None) -> bool:
	ext = header_extractor if None is not header_extractor else (lambda s: (None, s))
	norm = norm_fn if None is not norm_fn else (lambda s: s)
	hdr_d, body_d = ext(disk_text or '')
	_, body_i = ext(incoming_text or '')
	if dfh_has_artifact_envelope(body_i):
		r = norm(body_d) == norm(body_i)
	else:
		hdr_arts = hdr_d.get('Artifacts') if isinstance(hdr_d, dict) else None
		r = norm(dfh_extract_comparable_chat_body(body_d, header_artifacts=hdr_arts)) == norm(body_i)
	return r
# @used-by :func:`_replace_outside_code()`
# @used-by :meth:`Df.Harness.Artifact.CompositeDeliverableBuilder.CompositeDeliverableBuilder.__rewrite_internal_anchors()`
# @used-by :meth:`Df.Harness.Artifact.CompositeDeliverableBuilder.CompositeDeliverableBuilder.__rewrite_line_segments()`
# @used-by :meth:`Df.Harness.Gate.EphemeralArtifactLinkSpecification.EphemeralArtifactLinkSpecification.__iter_unmasked_uris()`
# @used-by :meth:`Df.Harness.Platform.Codex.TurnArtifactAdapter.TurnArtifactAdapter.__mask_code_preserving_offsets()`
def dfh_split_inline_code(line: str) -> list[tuple[str, bool]]:
	segs, i, n, last = ([], 0, len(line), 0)
	while i < n:
		tick = line.find('`', i)
		if -1 == tick:
			break
		run_end, span = _next_code_span(line, tick)
		if None is span:
			i = run_end
		else:
			if last < span[0]:
				segs.append((line[last:span[0]], False))
			segs.append((line[span[0]:span[1]], True))
			last = i = span[1]
	if last < n:
		segs.append((line[last:], False))
	return segs
# @used-by :meth:`test_deliverable_envelope_codec.DeliverableEnvelopeCodecTests.test_05_fenced_markers_and_prose_marker_mentions_preserve_roundtrip()`
def dfh_strip_artifact_blocks(text: str) -> str:
	raw = text or ''
	blocks = _scan_envelope_blocks(raw)
	if not blocks:
		r = raw
	else:
		parts = [raw[:blocks[0]['start']].rstrip('\r\n')]
		for idx, blk in enumerate(blocks):
			nxt_start = blocks[idx + 1]['start'] if idx + 1 < len(blocks) else len(raw)
			tail = raw[blk['end']:nxt_start].strip('\r\n')
			if tail:
				parts.append(tail)
		r = '\n'.join(parts)
	return r
# @used-by :meth:`Df.Harness.Artifact.DeliverableEnvelopeCodec.DeliverableEnvelopeCodec.strip_markers_only()`
def dfh_strip_markers_only(text: str) -> str:
	raw = text or ''
	blocks = _scan_envelope_blocks(raw)
	if not blocks:
		r = raw
	else:
		out, pos = ([], 0)
		for blk in blocks:
			out.append(raw[pos:blk['start']])
			out.append(raw[blk['begin_end']:blk['end_start']])
			pos = blk['end']
		out.append(raw[pos:])
		r = ''.join(out)
	return r
