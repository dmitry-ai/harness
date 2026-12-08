# 2026-12-09 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-09 "Retire turn_budget PreToolGate into post-allow TurnTelemetryRecorder facade": https://github.com/dmitry-ai/harness/issues/642
from __future__ import annotations
from collections.abc import Mapping
from pathlib import Path
from typing import Any
from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
# 2026-12-09 "Retire turn_budget PreToolGate into post-allow TurnTelemetryRecorder facade": https://github.com/dmitry-ai/harness/issues/642
from Df.Harness.Gate.HookWorkspaceLocator import HookWorkspaceLocator
from Df.Harness.Gate.RecoveryExemptionPolicy import RecoveryExemptionPolicy
from Df.Harness.Gate.TurnBudgetCounter import TurnBudgetCounter
class TurnTelemetryRecorder:
	STEP_TOOLS = frozenset({'edit_file', 'invoke_subagent', 'run_command', 'write_file'})
	WRITE_TOOLS = frozenset({'edit_file', 'run_command', 'write_file'})
	# @used-by :meth:`TurnTelemetryRecorder.__collect_write_targets()`
	# @used-by :meth:`TurnTelemetryRecorder.__shell_write_targets()`
	@staticmethod
	def __abs_target_path(raw: str, cwd: Path | None) -> Path:
		p = Path(raw)
		return p.resolve() if p.is_absolute() else ((cwd / p).resolve() if None is not cwd else p.resolve())
	# @used-by :meth:`TurnTelemetryRecorder.record_allowed_write_telemetry()`
	@staticmethod
	def __classify_write_target(abs_p: Path, content: str | None, cwd: Path | None=None) -> tuple[bool, bool, str]:
		from Df.Harness.Issue.IssueFirstPreToolEvaluator import IssueFirstPreToolEvaluator
		from agent_tools.tdd.classifier import classify_code_path
		info = IssueFirstPreToolEvaluator.resolve_target(abs_p, content=content)
		is_tracked = None is not info
		rel = str(info['rel_path']) if is_tracked else abs_p.as_posix()
		is_prod = 'production' == (info['classification'] if is_tracked else classify_code_path(abs_p, content=content))
		return (is_prod, is_tracked, rel)
	# @used-by :meth:`TurnTelemetryRecorder.record_allowed_write_telemetry()`
	@staticmethod
	def __collect_write_targets(name: str, args: Mapping[str, Any], cwd: Path | None) -> list[tuple[Path, str | None]]:
		if name in ('edit_file', 'write_file'):
			raw = str(args.get('Path') or args.get('path') or args.get('TargetFile') or '').strip()
			content = args.get('Content') if isinstance(args.get('Content'), str) else None
			cands = [(TurnTelemetryRecorder.__abs_target_path(raw, cwd), content)] if raw else []
		elif 'run_command' == name:
			cmd = str(args.get('CommandLine') or args.get('command') or '').strip()
			cands = TurnTelemetryRecorder.__shell_write_targets(cmd, cwd) if cmd else []
		else:
			cands = []
		return [(p, c) for p, c in cands if not TurnTelemetryRecorder.__is_meta_write_path(p)]
	# 2026-12-09 "Retire turn_budget PreToolGate into post-allow TurnTelemetryRecorder facade": https://github.com/dmitry-ai/harness/issues/642
	# @used-by :meth:`TurnTelemetryRecorder.__resolve_telemetry_binding()`
	@classmethod
	def __find_parent_open_binding(cls, payload: Mapping[str, Any], raw_cid: str, found_turns: tuple[Path, Path] | None) -> dict[str, Any] | None:
		r: dict[str, Any] | None = None
		if raw_cid and None is not found_turns:
			canon_root, tdir = found_turns
			from Df.Harness.lib.hook_runtime_ops import dfh_iter_turn_state_files
			open_turns = [(tf, td) for tf, td in dfh_iter_turn_state_files(tdir, exclude_hyphen=True) if 'open' == td.get('status')]
			hit = cls.__match_or_resolve_open_turn(payload, open_turns, raw_cid) if open_turns else None
			if None is not hit:
				tf, tdata, matched_cid = hit
				r = {'canon_root': canon_root, 'log_file': None, 'rows': [], 'session_id': matched_cid, 'turn_id': tdata.get('native_turn_id'), 'turn_key': str(tdata.get('key') or tf.stem), 'turns_dir': tdir}
		return r
	# @used-by :meth:`TurnTelemetryRecorder.__collect_write_targets()`
	@staticmethod
	def __is_meta_write_path(abs_p: Path) -> bool:
		parts = abs_p.parts
		if '.git' in parts or '\ua66e' in parts:
			r = True
		elif '\ua616' in parts:
			idx = next((i for i in range(len(parts) - 1, -1, -1) if '\ua616' == parts[i]), -1)
			tail = parts[idx + 1:]
			r = not (3 < len(tail) and ('data', 'worktrees') == tail[:2])
		else:
			r = False
		return r
	# @used-by :meth:`TurnTelemetryRecorder.__match_or_resolve_open_turn()`
	@staticmethod
	def __match_open_turn(open_turns: list[tuple[Path, dict[str, Any]]], cid: str) -> tuple[Path, dict[str, Any], str] | None:
		low = cid.lower()
		return next(((tf, td, cid) for tf, td in open_turns if low == str(td.get('conversation_id') or '').strip().lower()), None)
	# 2026-12-09 "Retire turn_budget PreToolGate into post-allow TurnTelemetryRecorder facade": https://github.com/dmitry-ai/harness/issues/642
	# @used-by :meth:`TurnTelemetryRecorder.__find_parent_open_binding()`
	@classmethod
	def __match_or_resolve_open_turn(cls, payload: Mapping[str, Any], open_turns: list[tuple[Path, dict[str, Any]]], raw_cid: str) -> tuple[Path, dict[str, Any], str] | None:
		hit = cls.__match_open_turn(open_turns, raw_cid)
		if None is hit:
			from Df.Harness.Issue.TurnScopeResolver import TurnScopeResolver
			plat = 'antigravity' if payload.get('conversationId') else ('codex' if payload.get('sessionId') else '')
			prim_cid = TurnScopeResolver.resolve_primary_cid(plat, raw_cid)
			if prim_cid and prim_cid.lower() != raw_cid.lower():
				hit = cls.__match_open_turn(open_turns, prim_cid)
		return hit
	# @used-by :meth:`TurnTelemetryRecorder.record_allowed_write_telemetry()`
	@classmethod
	def __resolve_telemetry_binding(cls, payload: Mapping[str, Any], raw_cid: str, found_turns: tuple[Path, Path] | None, *, backend_override: Path | None=None, settings_fn: Any=None) -> dict[str, Any] | None:
		binding = ActiveTurnPointer.resolve_turn_context(payload, backend_override=backend_override, settings_fn=settings_fn)
		return binding if None is not binding else cls.__find_parent_open_binding(payload, raw_cid, found_turns)
	# @used-by :meth:`TurnTelemetryRecorder.__collect_write_targets()`
	@staticmethod
	def __shell_write_targets(cmd: str, cwd: Path | None) -> list[tuple[Path, str | None]]:
		from Df.Harness.Tdd.CommandInspector import CommandInspector
		return [(TurnTelemetryRecorder.__abs_target_path(s, cwd), None) for s in (str(t).strip() for t in CommandInspector.shell_write_targets(cmd)) if s]
	# @used-by :meth:`TurnTelemetryRecorder.record_allowed_telemetry()`
	# @used-by :meth:`test_turn_budget_pretool_gate.TurnBudgetPreToolGateTests.test_pre_tool_gate_allows_long_code_runs_and_blocks_client_compaction_ceiling()`
	# @used-by :meth:`test_turn_budget_pretool_gate.TurnBudgetPreToolGateTests.test_pre_tool_gate_latency_stays_fast_on_multi_megabyte_transcript()`
	# @used-by :meth:`test_turn_budget_pretool_gate.TurnBudgetPreToolGateTests.test_pre_tool_gate_multi_job_launcher_with_lazy_proxy_binds_open_turn_not_stale_handoff()`
	# @used-by :meth:`test_turn_budget_pretool_gate.TurnBudgetPreToolGateTests.test_pre_tool_gate_recovery_exemptions_pass_through_when_tripped_and_reject_chaining()`
	# @used-by :meth:`test_turn_budget_pretool_gate.TurnBudgetPreToolGateTests.test_pre_tool_gate_recovery_exemptions_reject_attached_flags_glued_quotes_substitution_and_redirection()`
	# @used-by :meth:`test_turn_budget_pretool_gate.TurnBudgetPreToolGateTests.test_pre_tool_gate_registry_discovery_code_autonomy_and_client_blocking()`
	# @used-by :meth:`test_turn_budget_pretool_gate.TurnBudgetPreToolGateTests.test_pre_tool_gate_routes_launcher_handoff_and_enforces_client_project_ceilings()`
	# @used-by :meth:`test_turn_budget_pretool_gate.TurnBudgetPreToolGateTests.test_pre_tool_gate_skips_untracked_missing_context_and_child_conversations()`
	@classmethod
	def record_allowed_step_telemetry(cls, name: str, args: Mapping[str, Any] | None, payload: Mapping[str, Any] | None, *, backend_override: Path | None=None, settings_fn: Any=None) -> dict[str, Any] | None:
		r: dict[str, Any] | None = None
		if name in cls.STEP_TOOLS and isinstance(payload, Mapping) and payload and (not RecoveryExemptionPolicy.is_recovery_exempt(name, dict(args or {}))):
			binding = ActiveTurnPointer.resolve_turn_context(payload, backend_override=backend_override, settings_fn=settings_fn)
			if None is not binding:
				ctr = TurnBudgetCounter(binding['canon_root'], binding['turns_dir'], binding['turn_key'], binding['session_id'], transcript_path=binding['log_file'], turn_id=binding['turn_id'])
				r = ctr.increment(rows=())
		return r
	# @used-by :meth:`Df.Harness.Hook.RulesServerGate.RulesServerGate.__flush_telemetry()`
	@classmethod
	def record_allowed_telemetry(cls, name: str, args: Mapping[str, Any] | None, payload: Mapping[str, Any] | None, *, backend_override: Path | None=None, settings_fn: Any=None) -> dict[str, Any] | None:
		step_info = cls.record_allowed_step_telemetry(name, args, payload, backend_override=backend_override, settings_fn=settings_fn)
		cls.record_allowed_write_telemetry(name, args, payload, backend_override=backend_override, settings_fn=settings_fn)
		return step_info
	# @used-by :meth:`TurnTelemetryRecorder.record_allowed_telemetry()`
	# @used-by :meth:`test_turn_telemetry_recorder.TurnTelemetryRecorderTests.test_04_write_telemetry_skips_meta_paths_and_records_worktree_production_writes()`
	# @used-by :meth:`test_turn_telemetry_recorder.TurnTelemetryRecorderTests.test_05_child_write_telemetry_supports_dual_repo_v2_software_subdirs_and_workspace_paths()`
	@classmethod
	def record_allowed_write_telemetry(cls, name: str, args: Mapping[str, Any] | None, payload: Mapping[str, Any] | None, *, backend_override: Path | None=None, settings_fn: Any=None) -> None:
		if name in cls.WRITE_TOOLS and isinstance(payload, Mapping) and payload:
			raw_cid, cwd, found_turns = HookWorkspaceLocator.resolve_payload_workspace(payload)
			targets = cls.__collect_write_targets(name, args or {}, cwd)
			if targets:
				binding = cls.__resolve_telemetry_binding(payload, raw_cid, found_turns, backend_override=backend_override, settings_fn=settings_fn)
				if None is not binding:
					ctr = TurnBudgetCounter(binding['canon_root'], binding['turns_dir'], binding['turn_key'], binding['session_id'], transcript_path=binding['log_file'], turn_id=binding['turn_id'])
					for abs_p, content in targets:
						is_prod, is_tracked, rel = cls.__classify_write_target(abs_p, content, cwd)
						if is_prod or is_tracked:
							ctr.record_write_telemetry(rel, is_production=is_prod, is_tracked=is_tracked)
