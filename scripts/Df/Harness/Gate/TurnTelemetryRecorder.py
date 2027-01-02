# 2026-12-09 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-09 "Retire turn_budget PreToolGate into post-allow TurnTelemetryRecorder facade": https://github.com/dmitry-ai/harness/issues/642
from __future__ import annotations
from collections.abc import Mapping
from contextlib import suppress
from pathlib import Path
from typing import Any
# 2026-12-31
# "Normalize cross-platform shell PreToolUse composition pipeline":
# https://github.com/dmitry-ai/harness/issues/1491
from Df.Harness.Command.ShellCallNormalizer import ShellCallNormalizer
from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
from Df.Harness.Gate.HookWorkspaceLocator import HookWorkspaceLocator
from Df.Harness.Gate.RecoveryExemptionPolicy import RecoveryExemptionPolicy
from Df.Harness.Gate.TurnBudgetCounter import TurnBudgetCounter
import json
class TurnTelemetryRecorder:
	# 2026-12-31
	# "Normalize cross-platform shell PreToolUse composition pipeline":
	# https://github.com/dmitry-ai/harness/issues/1491
	STEP_TOOLS = frozenset({'edit_file', 'invoke_subagent', 'write_file'}) | ShellCallNormalizer.SHELL_TOOLS
	WRITE_TOOLS = frozenset({'edit_file', 'write_file'}) | ShellCallNormalizer.SHELL_TOOLS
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
	# @used-by :meth:`TurnTelemetryRecorder.__scan_parent_open_turn()`
	@staticmethod
	def __collect_cid_turns(tdir: Path, cid: str) -> list[tuple[tuple[int, str, int, str], Path, dict[str, Any]]]:
		from Df.Harness.lib.hook_runtime_ops import AUX_TURN_SUFFIXES
		cid_low = cid.lower()
		cid_b = cid_low.encode('ascii')
		rows: list[tuple[tuple[int, str, int, str], Path, dict[str, Any]]] = []
		if tdir.is_dir():
			for sf in sorted(tdir.glob('*.json')):
				if sf.name.endswith(AUX_TURN_SUFFIXES) or HookWorkspaceLocator.is_link(sf):
					continue
				with suppress(OSError, UnicodeDecodeError, ValueError):
					raw = sf.read_bytes()
					if cid_b in raw.lower():
						st = json.loads(raw.decode('utf-8'))
						if isinstance(st, dict) and cid_low == str(st.get('conversation_id') or '').strip().lower():
							step = st.get('native_start_step')
							rank = (step if isinstance(step, int) and (not isinstance(step, bool)) else -1, str(st.get('updated_at') or ''), sf.stat().st_mtime_ns, str(st.get('key') or sf.stem))
							rows.append((rank, sf, st))
		return sorted(rows, key=lambda item: item[0], reverse=True)
	# @used-by :meth:`TurnTelemetryRecorder.record_allowed_write_telemetry()`
	@staticmethod
	def __collect_write_targets(name: str, args: Mapping[str, Any], cwd: Path | None) -> list[tuple[Path, str | None]]:
		if name in ('edit_file', 'write_file'):
			raw = str(args.get('Path') or args.get('path') or args.get('TargetFile') or '').strip()
			content = args.get('Content') if isinstance(args.get('Content'), str) else None
			cands = [(TurnTelemetryRecorder.__abs_target_path(raw, cwd), content)] if raw else []
		elif ShellCallNormalizer.is_shell_tool(name):
			# 2026-12-31
			# "Normalize cross-platform shell PreToolUse composition pipeline":
			# https://github.com/dmitry-ai/harness/issues/1491
			cmd = ShellCallNormalizer.extract_command(args).strip()
			cands = TurnTelemetryRecorder.__shell_write_targets(cmd, cwd) if cmd else []
		else:
			cands = []
		return [(p, c) for p, c in cands if not TurnTelemetryRecorder.__is_meta_write_path(p)]
	# 2026-12-09 "Retire turn_budget PreToolGate into post-allow TurnTelemetryRecorder facade": https://github.com/dmitry-ai/harness/issues/642
	# @used-by :meth:`TurnTelemetryRecorder.__resolve_telemetry_binding()`
	@classmethod
	def __find_parent_open_binding(cls, payload: Mapping[str, Any], raw_cid: str, t_path: Path | None, found_turns: tuple[Path, Path] | None, *, backend_override: Path | None=None, settings_fn: Any=None) -> dict[str, Any] | None:
		r: dict[str, Any] | None = None
		if raw_cid and None is not found_turns:
			prim_cid = cls.__resolve_child_parent_cid(payload, raw_cid, t_path, backend_override, settings_fn=settings_fn)
			if None is not prim_cid:
				key_field = 'sessionId' if payload.get('sessionId') and (not payload.get('conversationId')) and None is t_path else 'conversationId'
				parent_pay = {**{k: v for k, v in payload.items() if k not in ('conversationId', 'conversation_id', 'sessionId', 'session_id', 'transcriptPath')}, key_field: prim_cid}
				eff_be = HookWorkspaceLocator.active_backend(t_path, backend_override)
				ptr_hit = ActiveTurnPointer.resolve_turn_context(parent_pay, backend_override=eff_be, settings_fn=settings_fn)
				r = ptr_hit if None is not ptr_hit else cls.__scan_parent_open_turn(found_turns[0], found_turns[1], prim_cid)
		return r
	# @used-by :meth:`TurnTelemetryRecorder.__collect_write_targets()`
	@staticmethod
	def __is_meta_write_path(abs_p: Path) -> bool:
		parts = abs_p.parts
		if '.git' in parts or 'ꙮ' in parts:
			r = True
		elif 'ꘖ' in parts:
			idx = next((i for i in range(len(parts) - 1, -1, -1) if 'ꘖ' == parts[i]), -1)
			tail = parts[idx + 1:]
			# 2027-01-02
			# "Recognize V3 recyclable worktrees in TurnTelemetryRecorder.__is_meta_write_path":
			# https://github.com/dmitry-ai/harness/issues/1695
			r = not (3 < len(tail) and tail[:2] in (('data', 'worktrees'), ('♺', 'worktrees')))
		else:
			r = False
		return r
	# @used-by :meth:`TurnTelemetryRecorder.__resolve_child_parent_cid()`
	@staticmethod
	def __fallback_scope_parent(payload: Mapping[str, Any], raw_cid: str, t_path: Path | None, is_oc: bool) -> str | None:
		from Df.Harness.Issue.TurnScopeResolver import TurnScopeResolver
		plat = 'opencode' if is_oc else ('antigravity' if payload.get('conversationId') or None is not t_path else ('codex' if payload.get('sessionId') else ''))
		cand = TurnScopeResolver.resolve_primary_cid(plat, raw_cid)
		return cand if cand and cand.lower() != raw_cid.lower() else None
	# 2026-12-12 "Support OpenCode sessions in Harness lifecycle and PreToolUse hooks": https://github.com/dmitry-ai/harness/issues/692
	# @used-by :meth:`TurnTelemetryRecorder.__find_parent_open_binding()`
	@classmethod
	def __resolve_child_parent_cid(cls, payload: Mapping[str, Any], raw_cid: str, t_path: Path | None, backend_override: Path | None, *, settings_fn: Any=None) -> str | None:
		is_oc = 'opencode' == str(payload.get('platform') or '').strip().lower() or (raw_cid.startswith('ses_') and None is t_path)
		if is_oc:
			from Df.Harness.lib.hook_opencode_pretool_ops import dfh_oc_root_parent_cid
			prim = dfh_oc_root_parent_cid(payload, raw_cid, backend_override=backend_override, settings_fn=settings_fn)
		else:
			be = HookWorkspaceLocator.active_backend(t_path, backend_override)
			prim = HookWorkspaceLocator.summary_parent_cid(be, raw_cid.lower()) if None is not be else None
		if None is prim:
			prim = cls.__fallback_scope_parent(payload, raw_cid, t_path, is_oc)
		elif prim.lower() == raw_cid.lower():
			prim = None
		return prim
	# @used-by :meth:`TurnTelemetryRecorder.record_allowed_write_telemetry()`
	@classmethod
	def __resolve_telemetry_binding(cls, payload: Mapping[str, Any], raw_cid: str, t_path: Path | None, found_turns: tuple[Path, Path] | None, *, backend_override: Path | None=None, settings_fn: Any=None) -> dict[str, Any] | None:
		binding = ActiveTurnPointer.resolve_turn_context(payload, backend_override=backend_override, settings_fn=settings_fn)
		return binding if None is not binding else cls.__find_parent_open_binding(payload, raw_cid, t_path, found_turns, backend_override=backend_override, settings_fn=settings_fn)
	# @used-by :meth:`TurnTelemetryRecorder.__find_parent_open_binding()`
	@classmethod
	def __scan_parent_open_turn(cls, canon_root: Path, tdir: Path, prim_cid: str) -> dict[str, Any] | None:
		rows = cls.__collect_cid_turns(tdir, prim_cid)
		if rows and 'handed_off' == rows[0][2].get('status') and isinstance(rows[0][2].get('handed_off_to'), dict):
			h_raw = str(rows[0][2]['handed_off_to'].get('project_root') or '').strip()
			next_found = HookWorkspaceLocator.fast_turns_dir(Path(h_raw)) if h_raw else None
			if None is not next_found and next_found[1].resolve() != tdir.resolve():
				canon_root, tdir = next_found
				rows = cls.__collect_cid_turns(tdir, prim_cid)
		hit = next(((sf, st) for _, sf, st in rows if 'open' == st.get('status')), None)
		return {'canon_root': canon_root, 'log_file': None, 'rows': [], 'session_id': prim_cid, 'turn_id': hit[1].get('native_turn_id'), 'turn_key': str(hit[1].get('key') or hit[0].stem), 'turns_dir': tdir} if None is not hit else None
	# @used-by :meth:`TurnTelemetryRecorder.__collect_write_targets()`
	@staticmethod
	def __shell_write_targets(cmd: str, cwd: Path | None) -> list[tuple[Path, str | None]]:
		from Df.Harness.Tdd.CommandInspector import CommandInspector
		return [(TurnTelemetryRecorder.__abs_target_path(s, cwd), None) for s in (str(t).strip() for t in CommandInspector.shell_write_targets(cmd)) if s]
	# @used-by :meth:`TurnTelemetryRecorder.record_allowed_telemetry()`
	# @used-by tests/201–220/209.py::T209::t5
	@classmethod
	def record_allowed_step_telemetry(cls, name: str, args: Mapping[str, Any] | None, payload: Mapping[str, Any] | None, *, backend_override: Path | None=None, settings_fn: Any=None) -> dict[str, Any] | None:
		r: dict[str, Any] | None = None
		# 2026-12-31
		# "Normalize cross-platform shell PreToolUse composition pipeline":
		# https://github.com/dmitry-ai/harness/issues/1491
		eff_name = ShellCallNormalizer.canonical_tool_name(name)
		eff_args = ShellCallNormalizer.normalize_args(name, args)
		if name in cls.STEP_TOOLS and isinstance(payload, Mapping) and payload and (not RecoveryExemptionPolicy.is_recovery_exempt(eff_name, eff_args)):
			binding = ActiveTurnPointer.resolve_turn_context(payload, backend_override=backend_override, settings_fn=settings_fn)
			if None is not binding:
				ctr = TurnBudgetCounter(binding['canon_root'], binding['turns_dir'], binding['turn_key'], binding['session_id'], transcript_path=binding['log_file'], turn_id=binding['turn_id'])
				r = ctr.increment(rows=())
		return r
	# @used-by :meth:`Df.Harness.Aspect.Observers.PreToolReceiptObserver.PreToolReceiptObserver.__record_telemetry()`
	# @used-by :meth:`Df.Harness.Hook.RulesServerGate.RulesServerGate.__flush_telemetry()`
	@classmethod
	def record_allowed_telemetry(cls, name: str, args: Mapping[str, Any] | None, payload: Mapping[str, Any] | None, *, backend_override: Path | None=None, settings_fn: Any=None) -> dict[str, Any] | None:
		step_info = cls.record_allowed_step_telemetry(name, args, payload, backend_override=backend_override, settings_fn=settings_fn)
		cls.record_allowed_write_telemetry(name, args, payload, backend_override=backend_override, settings_fn=settings_fn)
		return step_info
	# @used-by :meth:`TurnTelemetryRecorder.record_allowed_telemetry()`
	# @used-by tests/201–220/209.py::T209::t5
	# @used-by tests/201–220/209.py::T209::t9
	@classmethod
	def record_allowed_write_telemetry(cls, name: str, args: Mapping[str, Any] | None, payload: Mapping[str, Any] | None, *, backend_override: Path | None=None, settings_fn: Any=None) -> None:
		if name in cls.WRITE_TOOLS and isinstance(payload, Mapping) and payload:
			raw_cid, cwd, t_path, found_turns = HookWorkspaceLocator.resolve_payload_workspace(payload)
			targets = cls.__collect_write_targets(name, args or {}, cwd)
			if targets:
				binding = cls.__resolve_telemetry_binding(payload, raw_cid, t_path, found_turns, backend_override=backend_override, settings_fn=settings_fn)
				if None is not binding:
					ctr = TurnBudgetCounter(binding['canon_root'], binding['turns_dir'], binding['turn_key'], binding['session_id'], transcript_path=binding['log_file'], turn_id=binding['turn_id'])
					for abs_p, content in targets:
						is_prod, is_tracked, rel = cls.__classify_write_target(abs_p, content, cwd)
						if is_prod or is_tracked:
							ctr.record_write_telemetry(rel, is_production=is_prod, is_tracked=is_tracked)
