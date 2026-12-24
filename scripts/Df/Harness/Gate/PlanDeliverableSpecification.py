# 2026-12-20 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-20 "Integrate composite deliverable assembly and plan artifact specifications into completion gates": https://github.com/dmitry-ai/harness/issues/791
from __future__ import annotations
from collections.abc import Collection
from typing import Any
from Df.Harness.Meta.HeaderRenderer import HeaderRenderer
from Df.Harness.lib.artifact_envelope_ops import ARTIFACT_BEGIN_PREFIX, ARTIFACT_END_MARKER, dfh_decode_begin_marker, dfh_extract_artifact_blocks, dfh_has_artifact_envelope
from Df.Harness.lib.grounding_md import dfh_mask_fenced_lines
import re
_ATX_HEADING_RE = re.compile(r'^\s*#{1,6}\s+\S')
_LINE_NUM_RE = re.compile(r'\b[Ll]ine\s+(\d+)\b')
_PLAN_REQ_RE = re.compile(r'^\s*/plan(?:\s|$)', re.IGNORECASE)
class PlanDeliverableSpecification:
	# @used-by :meth:`PlanDeliverableSpecification.annotate_artifact_violations()`
	# @used-by :meth:`PlanDeliverableSpecification.split_composite_segments()`
	@classmethod
	def __block_line_spans(cls, composite_text: str) -> list[tuple[str, int, int, int]]:
		spans: list[tuple[str, int, int, int]] = []
		lines = (composite_text or '').splitlines()
		cur: tuple[str, int, int] | None = None
		for ln_no, line, fenced in dfh_mask_fenced_lines(composite_text or ''):
			if fenced:
				continue
			st = line.strip()
			if None is cur and cls.__is_valid_begin_line(st):
				meta = dfh_decode_begin_marker(st[len(ARTIFACT_BEGIN_PREFIX):-4])
				art_id = str((meta or {}).get('artifact_id') or (meta or {}).get('id') or '').strip()
				if art_id:
					body_ln = ln_no + 1 + (1 if ln_no < len(lines) and lines[ln_no].lstrip().startswith('#') else 0)
					body_ln += 1 if body_ln - 1 < len(lines) and (not lines[body_ln - 1].strip()) else 0
					cur = (art_id, ln_no, body_ln)
			elif None is not cur and ARTIFACT_END_MARKER == st:
				spans.append((cur[0], cur[1], ln_no, cur[2]))
				cur = None
		return spans
	# 2026-12-23 "Migrate DOC-4 consumers to TurnAspectPolicy and retire MarkdownTablePermissionSpecification": https://github.com/dmitry-ai/harness/issues/855
	# 2026-12-23 "Switch completion and grounding consumers atomically to composite GateEngine": https://github.com/dmitry-ai/harness/issues/869
	# @used-by :meth:`PlanDeliverableSpecification.check_runner()`
	@classmethod
	def __check_answer_doc4(cls, runner: Any) -> None:
		from Df.Harness.Aspect.AspectCatalog import AspectCatalog
		pol = cls.resolve_answer_policy(root=getattr(runner, 'root', None), turn=getattr(runner, 'turn', None), native=getattr(runner, 'native', None), turn_state=getattr(runner, 'value', None))
		errs = cls.evaluate_answer_aspects(str(getattr(runner, 'response', '') or ''), AspectCatalog.ANSWER_DOC4_ASPECT_IDS, policy=pol)
		if errs:
			runner._fail_gate('doc4', '; '.join(errs))
	# 2026-12-23 "Unify composite answer envelopes and completion checks on GateEngine": https://github.com/dmitry-ai/harness/issues/860
	# @used-by :meth:`PlanDeliverableSpecification.evaluate_answer_aspects()`
	@staticmethod
	def __format_segment_violation(surface: str, seg_id: str | None, msg: str) -> str:
		if 'plan_artifact' != surface or (not seg_id) or msg.startswith('[artifact '):
			r = msg
		else:
			m = _LINE_NUM_RE.search(msg)
			r = f'[artifact {seg_id} line {m.group(1)}] {msg}' if None is not m else f'[artifact {seg_id}] {msg}'
		return r
	# @used-by :meth:`PlanDeliverableSpecification.evaluate()`
	@staticmethod
	def __has_structured_inline_plan(response_text: str) -> bool:
		body = HeaderRenderer.strip_leading(response_text or '').strip()
		has_heading = any(((not fenced) and bool(_ATX_HEADING_RE.match(line)) for _, line, fenced in dfh_mask_fenced_lines(body)))
		return 200 <= len(body) and has_heading
	# @used-by :meth:`PlanDeliverableSpecification.assemble_for_turn()`
	# @used-by :meth:`PlanDeliverableSpecification.evaluate()`
	@staticmethod
	def __is_inline_in(content: str, chat_body: str) -> bool:
		norm_art = re.sub(r'\s+', ' ', (content or '').strip())
		norm_chat = re.sub(r'\s+', ' ', (chat_body or '').strip())
		return bool(norm_art) and bool(norm_chat) and norm_art in norm_chat
	# @used-by :meth:`PlanDeliverableSpecification.evaluate()`
	@staticmethod
	def __is_plan_turn(turn: dict[str, Any] | None) -> bool:
		reqs = turn.get('requests') or () if isinstance(turn, dict) else ()
		return any((isinstance(req, dict) and bool(_PLAN_REQ_RE.match(str(req.get('text') or ''))) for req in reqs))
	# @used-by :meth:`PlanDeliverableSpecification.__block_line_spans()`
	# @used-by :meth:`PlanDeliverableSpecification.markdown_slop_issues()`
	@staticmethod
	def __is_valid_begin_line(stripped: str) -> bool:
		return stripped.startswith(ARTIFACT_BEGIN_PREFIX) and stripped.endswith(' -->') and None is not dfh_decode_begin_marker(stripped[len(ARTIFACT_BEGIN_PREFIX):-4])
	# @used-by :meth:`PlanDeliverableSpecification.annotate_artifact_violations()`
	@staticmethod
	def __locate_line_artifact(msg: str, spans: list[tuple[str, int, int, int]]) -> tuple[bool, str | None]:
		m = _LINE_NUM_RE.search(msg)
		has_ln, located = (None is not m, None)
		if None is not m:
			ln = int(m.group(1))
			for art_id, start_ln, end_ln, body_ln in spans:
				if start_ln <= ln <= end_ln:
					located = f'[artifact {art_id} line {max(1, ln - body_ln + 1)}] {msg}'
					break
		return (has_ln, located)
	# @used-by :meth:`Df.Harness.Gate.AnswerChecksGate.AnswerChecksGate.run()`
	# @used-by :meth:`PlanDeliverableSpecification.annotate_detail()`
	@classmethod
	def annotate_artifact_violations(cls, composite_text: str, violations: list[str], embedded_artifacts: list[dict[str, Any]] | None=None, *, raw_chat_violations: set[str] | None=None) -> list[str]:
		spans = cls.__block_line_spans(composite_text) if embedded_artifacts else []
		fallback_ids = ', '.join((str(a.get('artifact_id') or a.get('id') or '') for a in (embedded_artifacts or ()) if a.get('artifact_id') or a.get('id')))
		r: list[str] = []
		for msg in violations:
			if msg.startswith('[artifact '):
				r.append(msg)
				continue
			has_ln, located = cls.__locate_line_artifact(msg, spans) if spans else (False, None)
			if None is not located:
				r.append(located)
			elif (not has_ln) and fallback_ids and None is not raw_chat_violations and msg not in raw_chat_violations:
				r.append(f'[artifact {fallback_ids}] {msg}')
			else:
				r.append(msg)
		return r
	# @used-by :meth:`Df.Harness.Completion.AnswerPreparer.AnswerPreparer._fail_gate()`
	# @used-by :meth:`test_plan_deliverable_pipeline.PlanDeliverablePipelineTests.test_11_diagnostic_attribution_chat_body_non_misattribution_multi_detail_and_ephemeral_bypasses()`
	@classmethod
	def annotate_detail(cls, composite_text: str, detail: str, embedded_artifacts: list[dict[str, Any]] | None=None) -> str:
		parts = detail.split('; ') if detail else ['']
		return '; '.join(cls.annotate_artifact_violations(composite_text, parts, embedded_artifacts))
	# @used-by :func:`Df.Harness.lib.hook_stop_ops._build_emergency_response()`
	# @used-by :meth:`Df.Harness.Completion.AnswerPreparer.AnswerPreparer.__init_composite()`
	# @used-by :meth:`Df.Harness.Completion.JournalReconciler.JournalReconciler.__resolve_unprepared_response()`
	# @used-by :meth:`PlanDeliverableSpecification.collect_check_payload()`
	# @used-by :meth:`test_composite_answer_consumer_parity.CompositeAnswerConsumerParityTests.test_01_answer_check_prepare_and_grounding_parity_on_doc4_surface_grants()`
	# @used-by :meth:`test_plan_deliverable_pipeline.PlanDeliverablePipelineTests.test_10_assemble_filters_private_dedups_active_inline_and_is_idempotent()`
	# @used-by :meth:`test_plan_deliverable_pipeline.PlanDeliverablePipelineTests.test_11_diagnostic_attribution_chat_body_non_misattribution_multi_detail_and_ephemeral_bypasses()`
	@classmethod
	def assemble_for_turn(cls, response_text: str, turn: dict[str, Any] | None) -> tuple[str, list[dict[str, Any]]]:
		raw = response_text or ''
		if dfh_has_artifact_envelope(raw):
			r = (raw, dfh_extract_artifact_blocks(raw))
		else:
			raw_arts = [a for a in (turn.get('turn_artifacts') or ()) if isinstance(a, dict)] if isinstance(turn, dict) else []
			eligible = [a for a in raw_arts if a.get('user_facing', True) and (not a.get('already_inline', False)) and (not cls.__is_inline_in(str(a.get('content') or ''), raw))]
			if eligible:
				from Df.Harness.Artifact.DeliverableEnvelopeCodec import DeliverableEnvelopeCodec
				built = DeliverableEnvelopeCodec.build(raw, eligible)
				r = (built['composite_text'], list(built['artifacts_meta']))
			else:
				r = (raw, [])
		return r
	# 2026-12-23 "Switch completion and grounding consumers atomically to composite GateEngine": https://github.com/dmitry-ai/harness/issues/869
	# @used-by :meth:`Df.Harness.Completion.AnswerPreparer.AnswerPreparer.__check_turn_hygiene()`
	# @used-by :meth:`test_scope1_markdown_table_permission.Scope1MarkdownTablePermissionTests.test_04_plan_deliverable_backfill_and_hook_transitive_budgets_use_aspect_policy()`
	# @used-by :meth:`test_scope1_markdown_table_permission.Scope1MarkdownTablePermissionTests.test_05_multi_turn_aspect_policy_propagates_across_all_six_consumers_without_cross_chat_leak()`
	# @used-by :meth:`test_table_permission_o1_lazy_consumers.TablePermissionO1LazyConsumersTests.test_03_all_five_completion_and_grounding_consumers_skip_policy_lookup_on_table_free_text()`
	@classmethod
	def check_runner(cls, runner: Any) -> None:
		if not getattr(runner, 'blocked_report', False):
			embedded = list(getattr(runner, 'embedded_artifacts', None) or ())
			chk = cls.evaluate(runner.turn, runner.response, embedded_artifacts=embedded)
			runner.value['plan_deliverable_check'] = chk
			if not chk['verified']:
				runner._fail_gate('plan_deliverable', '; '.join(chk['violations']))
		cls.__check_answer_doc4(runner)
	# @used-by :func:`Df.Harness.lib.completion_commands.dfh_check_answer()`
	@classmethod
	def collect_check_payload(cls, collector, response: str, turn_obj: dict[str, Any] | None) -> dict[str, Any]:
		eff_resp, emb_arts = cls.assemble_for_turn(response, turn_obj)
		payload = collector(eff_resp)
		if emb_arts:
			payload.update({'embedded_artifacts': emb_arts, 'raw_chat_response': response})
		return payload
	# 2026-12-23 "Unify composite answer envelopes and completion checks on GateEngine": https://github.com/dmitry-ai/harness/issues/860
	# @used-by :meth:`PlanDeliverableSpecification.evaluate_answer_aspects()`
	# @used-by :meth:`test_composite_answer_gate_engine.CompositeAnswerGateEngineTests.test_01_composite_segments_split_chat_reply_and_plan_artifact_preserving_line_numbers()`
	@classmethod
	def composite_targets(cls, composite_text: str, *, extra: dict[str, Any] | None=None, policy: Any=None) -> list[tuple[Any, Any]]:
		from Df.Harness.Aspect.StageAdapter import StageAdapter
		return [StageAdapter.for_answer_prepare(seg['text'], surface=seg['surface'], segment_id=seg['segment_id'], extra=extra, policy=policy) for seg in cls.split_composite_segments(composite_text)]
	# @used-by :meth:`Df.Harness.Gate.AnswerChecksGate.AnswerChecksGate.__plan_deliverable_messages()`
	# @used-by :meth:`Df.Harness.Journal.ArtifactBackfillReconciler.ArtifactBackfillReconciler.__step_matches_all()`
	# @used-by :meth:`PlanDeliverableSpecification.check_runner()`
	# @used-by :meth:`test_plan_deliverable_pipeline.PlanDeliverablePipelineTests.test_02_plan_deliverable_spec_blocks_missing_artifact_and_empty_plan_turn()`
	# @used-by :meth:`test_plan_deliverable_pipeline.PlanDeliverablePipelineTests.test_10_assemble_filters_private_dedups_active_inline_and_is_idempotent()`
	@classmethod
	def evaluate(cls, turn: dict[str, Any] | None, response_text: str, *, embedded_artifacts: list[dict[str, Any]] | None=None) -> dict[str, Any]:
		raw = response_text or ''
		turn_arts = [a for a in (turn.get('turn_artifacts') or ()) if isinstance(a, dict)] if isinstance(turn, dict) else []
		present = {str(a.get('artifact_id') or a.get('id') or '').strip().lower() for a in (embedded_artifacts or ()) if a.get('artifact_id') or a.get('id')}
		present.update((str(meta.get('artifact_id') or meta.get('id') or '').strip().lower() for meta in dfh_extract_artifact_blocks(raw) if meta.get('artifact_id') or meta.get('id')))
		is_inline = lambda a: bool(a.get('already_inline', False)) or cls.__is_inline_in(str(a.get('content') or ''), raw)
		violations = [f"PLAN-DELIVERABLE: Modified user-facing turn artifact '{a['artifact_id']}' is missing from the composite deliverable envelope" for a in turn_arts if a.get('user_facing', True) and (not is_inline(a)) and str(a.get('artifact_id') or '').strip().lower() not in present]
		has_inline_art = any((is_inline(a) for a in turn_arts if a.get('user_facing', True)))
		if cls.__is_plan_turn(turn) and (not present) and (not has_inline_art) and (not cls.__has_structured_inline_plan(raw)):
			violations.append('PLAN-DELIVERABLE: /plan turn has neither an embedded user-facing plan artifact nor a structured inline plan')
		return {'verified': not violations, 'violations': violations}
	# 2026-12-23 "Unify composite answer envelopes and completion checks on GateEngine": https://github.com/dmitry-ai/harness/issues/860
	# @used-by :func:`Df.Harness.lib.completion_commands._collect_check_payload()`
	# @used-by :meth:`Df.Harness.Gate.AnswerChecksGate.AnswerChecksGate.__doc4_messages()`
	# @used-by :meth:`Df.Harness.Grounding.CliCommandAuditor.CliCommandAuditor.response_turn_gate_issues()`
	# @used-by :meth:`Df.Harness.Grounding.DfAnalysisValidator.DfAnalysisValidator.analysis_gate_issues()`
	# @used-by :meth:`Df.Harness.Research.LinkAuditor.LinkAuditor.chat_reply_link_issues()`
	# @used-by :meth:`PlanDeliverableSpecification.__check_answer_doc4()`
	# @used-by :meth:`test_composite_answer_consumer_parity.CompositeAnswerConsumerParityTests.test_03_blocked_report_doc4_parity_and_lazy_answer_checks_gate()`
	# @used-by :meth:`test_composite_answer_gate_engine.CompositeAnswerGateEngineTests.test_02_independent_chat_reply_and_plan_artifact_waivers_in_doc4_and_link6()`
	@classmethod
	def evaluate_answer_aspects(cls, composite_text: str, aspect_ids: Collection[str], *, policy: Any=None, extra: dict[str, Any] | None=None) -> list[str]:
		from Df.Harness.Aspect.AspectCatalog import AspectCatalog
		from Df.Harness.Aspect.GateEngine import GateEngine
		from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
		eff_pol = policy if None is not policy else TurnAspectPolicy.empty()
		engine = GateEngine(AspectCatalog.sub_registry(aspect_ids))
		out: list[str] = []
		for tgt, ctx in cls.composite_targets(composite_text, extra=extra, policy=eff_pol):
			res = engine.evaluate(ctx.stage, tgt, ctx, eff_pol)
			for v in res['violations']:
				out.append(cls.__format_segment_violation(tgt.surface, tgt.segment_id, v.message))
		return out
	# 2026-12-22 "Honor explicit SCOPE-1 Markdown table permission across DOC-4 gates": https://github.com/dmitry-ai/harness/issues/831
	# @used-by :meth:`Df.Harness.Journal.ArtifactBackfillReconciler.ArtifactBackfillReconciler.__audit_composite()`
	# @used-by :meth:`test_plan_deliverable_pipeline.PlanDeliverablePipelineTests.test_11_diagnostic_attribution_chat_body_non_misattribution_multi_detail_and_ephemeral_bypasses()`
	# @used-by :meth:`test_scope1_markdown_table_permission.Scope1MarkdownTablePermissionTests.test_04_plan_deliverable_backfill_and_hook_transitive_budgets_use_aspect_policy()`
	@classmethod
	def markdown_slop_issues(cls, content: str, *, allow_markdown_tables: bool=False) -> list[str]:
		from Df.Harness.lib.hook_markdown_ops import dfh_markdown_slop_issues
		raw = content or ''
		if ARTIFACT_BEGIN_PREFIX not in raw and ARTIFACT_END_MARKER not in raw:
			r = dfh_markdown_slop_issues(raw, allow_markdown_tables=allow_markdown_tables)
		else:
			out: list[str] = []
			for _, line, fenced in dfh_mask_fenced_lines(raw):
				st = line.strip()
				out.append('' if (not fenced) and (ARTIFACT_END_MARKER == st or cls.__is_valid_begin_line(st)) else line)
			r = dfh_markdown_slop_issues('\n'.join(out), allow_markdown_tables=allow_markdown_tables)
		return r
	# 2026-12-23 "Unify composite answer envelopes and completion checks on GateEngine": https://github.com/dmitry-ai/harness/issues/860
	# 2026-12-23 "Switch completion and grounding consumers atomically to composite GateEngine": https://github.com/dmitry-ai/harness/issues/869
	# @used-by :func:`Df.Harness.lib.completion_commands._resolve_answer_policy()`
	# @used-by :meth:`Df.Harness.Gate.AnswerChecksGate.AnswerChecksGate.__doc4_messages()`
	# @used-by :meth:`Df.Harness.Grounding.CliCommandAuditor.CliCommandAuditor.response_turn_gate_issues()`
	# @used-by :meth:`Df.Harness.Grounding.DfAnalysisValidator.DfAnalysisValidator.__resolve_policy()`
	# @used-by :meth:`Df.Harness.Grounding.DfAnalysisValidator.DfAnalysisValidator.analysis_gate_issues()`
	# @used-by :meth:`Df.Harness.Grounding.ResponseAuditor.ResponseAuditor.__init__()`
	# @used-by :meth:`PlanDeliverableSpecification.__check_answer_doc4()`
	# @used-by :meth:`test_composite_answer_gate_engine.CompositeAnswerGateEngineTests.test_03_resolve_answer_policy_and_o1_lazy_markdown_slop_without_substring_filter()`
	@staticmethod
	def resolve_answer_policy(*, root: Any=None, turns_dir: Any=None, conversation_id: str | None=None, turn_key: str | None=None, turn_state: dict[str, Any] | None=None, turn: dict[str, Any] | None=None, native: dict[str, Any] | None=None) -> Any:
		from pathlib import Path
		from Df.Harness.Aspect.StageAdapter import StageAdapter
		from Df.Harness.lib.completion_core import dfh_turns_folder
		tdir = Path(turns_dir) if None is not turns_dir else dfh_turns_folder(root) if None is not root else None
		nat = native if isinstance(native, dict) else {}
		trn = turn if isinstance(turn, dict) else {}
		val = turn_state if isinstance(turn_state, dict) else {}
		cid = conversation_id or nat.get('conversation_id') or trn.get('conversation_id') or val.get('conversation_id')
		tk = turn_key or val.get('key') or trn.get('key')
		pol_doc = val.get('aspect_policy') if isinstance(val.get('aspect_policy'), dict) else None
		return StageAdapter.resolve_policy(turns_dir=tdir, conversation_id=cid, turn_key=tk, policy_doc=pol_doc)
	# 2026-12-23 "Unify composite answer envelopes and completion checks on GateEngine": https://github.com/dmitry-ai/harness/issues/860
	# 2026-12-23 "Switch completion and grounding consumers atomically to composite GateEngine": https://github.com/dmitry-ai/harness/issues/869
	# @used-by :meth:`Df.Harness.Grounding.ResponseAuditor.ResponseAuditor.validate()`
	# @used-by :meth:`PlanDeliverableSpecification.composite_targets()`
	# @used-by :meth:`test_composite_answer_gate_engine.CompositeAnswerGateEngineTests.test_01_composite_segments_split_chat_reply_and_plan_artifact_preserving_line_numbers()`
	@classmethod
	def split_composite_segments(cls, composite_text: str) -> list[dict[str, Any]]:
		raw = (composite_text or '').replace('\r\n', '\n')
		spans = cls.__block_line_spans(raw)
		if not spans:
			r = [{'segment_id': None, 'start_line': 1, 'surface': 'chat_reply', 'text': raw}]
		else:
			lines = raw.splitlines()
			masked = list(lines)
			for _, start_ln, end_ln, _ in spans:
				for idx in range(start_ln - 1, min(end_ln, len(masked))):
					masked[idx] = ''
			segs: list[dict[str, Any]] = [{'segment_id': None, 'start_line': 1, 'surface': 'chat_reply', 'text': '\n'.join(masked).rstrip()}]
			for art_id, _, end_ln, body_ln in spans:
				segs.append({'segment_id': art_id, 'start_line': body_ln, 'surface': 'plan_artifact', 'text': '\n'.join(lines[body_ln - 1:max(body_ln - 1, end_ln - 1)])})
			r = segs
		return r