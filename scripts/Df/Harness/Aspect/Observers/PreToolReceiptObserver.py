# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import Any
from Df.Harness.Aspect.Stage import Stage
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.TargetDescriptor import TargetDescriptor
# 2026-12-23 "Implement PostDecisionObserver layer and FailfastMutator stage adapters": https://github.com/dmitry-ai/harness/issues/846
class PreToolReceiptObserver:
	__FAST_NON_CODE_EXTS = frozenset({'.csv', '.ini', '.json', '.jsonl', '.log', '.md', '.rst', '.toml', '.txt', '.xml', '.yaml', '.yml'})
	__TELEMETRY_TOOLS = frozenset({'edit_file', 'invoke_subagent', 'run_command', 'write_file'})
	__WRITE_CLASS_TOOLS = frozenset({'edit', 'edit_file', 'multi_replace_file_content', 'replace_file_content', 'write', 'write_file', 'write_to_file'})
	# @used-by :meth:`PreToolReceiptObserver.on_decision()`
	@staticmethod
	def __record_read_digest(name: str, target: TargetDescriptor, ctx: StageContext) -> None:
		if 'read_file' == name and target.path and any((ctx.payload.get(k) for k in ('conversationId', 'conversation_id', 'sessionId', 'session_id'))):
			from Df.Harness.Completion.CompactionHashVerifier import CompactionHashVerifier
			CompactionHashVerifier.record_pre_read_digest(target.path, ctx.payload)
	# @used-by :meth:`PreToolReceiptObserver.on_decision()`
	@staticmethod
	def __record_telemetry(name: str, ctx: StageContext) -> None:
		if name in PreToolReceiptObserver.__TELEMETRY_TOOLS:
			from Df.Harness.Gate.TurnTelemetryRecorder import TurnTelemetryRecorder
			TurnTelemetryRecorder.record_allowed_telemetry(name, ctx.tool_args, ctx.payload)
	# @used-by :meth:`PreToolReceiptObserver.on_decision()`
	@staticmethod
	def __record_worktree_edit(name: str, target: TargetDescriptor, ctx: StageContext) -> None:
		if name in ('write_file', 'edit_file') and target.path:
			cwd_raw = str(ctx.payload.get('cwd') or '').strip()
			cand = Path(target.path)
			full = cand.resolve() if cand.is_absolute() else ((Path(cwd_raw).resolve() / cand).resolve() if cwd_raw else cand.resolve())
			start = full if full.is_dir() else full.parent
			wt = next((anc for anc in (start, *start.parents) if (anc / '.git').exists()), None)
			if None is not wt and (wt / '.git').is_file() and full.is_relative_to(wt):
				from Df.Harness.Arch.WorktreeAuditPolicy import WorktreeAuditPolicy
				from Df.Harness.Tdd.Enforcement import Enforcement as TddEnforcement
				_, new_text, _, _ = TddEnforcement.compute_edited_content(name, ctx.tool_args, full)
				WorktreeAuditPolicy.record_allowed_worktree_edit(wt, full.relative_to(wt).as_posix(), new_text=new_text)
	# @used-by :meth:`PreToolReceiptObserver.on_decision()`
	@staticmethod
	def __record_write_classification(name: str, target: TargetDescriptor, ctx: StageContext, decision: dict[str, Any]) -> None:
		if name in PreToolReceiptObserver.__WRITE_CLASS_TOOLS and target.path:
			p_obj = Path(target.path)
			if p_obj.suffix.lower() not in PreToolReceiptObserver.__FAST_NON_CODE_EXTS or 'cmakelists.txt' == p_obj.name.lower():
				from Df.Harness.Tdd.WriteClassificationReceipt import WriteClassificationReceipt
				WriteClassificationReceipt.record_allowed_write(name, ctx.tool_args, ctx.payload, decision)
	# @used-by :meth:`test_aspect_observers_and_mutators.AspectObserversAndMutatorsTests.test_03_read_digest_and_deny_stall_observers_and_all_stage_adapters()`
	def on_decision(self, stage: Stage, target: TargetDescriptor, ctx: StageContext, decision: dict[str, Any], applied_events: tuple[dict[str, Any], ...]) -> None:
		if Stage.PRE_TOOL == stage and 'allow' == decision.get('decision'):
			name = str(target.tool_name or '')
			PreToolReceiptObserver.__record_worktree_edit(name, target, ctx)
			PreToolReceiptObserver.__record_write_classification(name, target, ctx, decision)
			PreToolReceiptObserver.__record_read_digest(name, target, ctx)
			PreToolReceiptObserver.__record_telemetry(name, ctx)