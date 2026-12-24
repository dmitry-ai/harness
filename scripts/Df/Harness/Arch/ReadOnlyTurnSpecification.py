# 2026-12-08 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-08 "Implement ReadOnlyTurnSpecification and design_draft turn telemetry": https://github.com/dmitry-ai/harness/issues/610
from __future__ import annotations
from collections.abc import Mapping
from pathlib import Path
from typing import Any
from Df.Harness.lib.hook_runtime_ops import AUX_TURN_SUFFIXES
from Df.Harness.lib.path_resolve import dfh_project_paths
import json
import os
import re
class ReadOnlyTurnSpecification:
	__SAFE_KEY_RE = re.compile(r'[^A-Za-z0-9_.-]+')
	__TRACE_KEYS = frozenset({'issue_first_events', 'requests', 'start_step', 'steps', 'tdd_events', 'touched_files', 'turn_index'})
	# @used-by :meth:`ReadOnlyTurnSpecification.__codex_live_has_tracked_edit()`
	@staticmethod
	def __codex_active_turn(root: Path, cid: str, env: Mapping[str, str]) -> dict[str, Any] | None:
		from Df.Harness.Platform.Codex.TurnScanner import TurnScanner
		r: dict[str, Any] | None = None
		try:
			scanned = TurnScanner(root, cid, backend=env.get('CODEX_HOME') or None).run()
			turns = scanned.get('turns') if isinstance(scanned, dict) else None
			if isinstance(turns, list) and turns and isinstance(turns[-1], dict):
				r = turns[-1]
		except Exception:
			r = None
		return r
	# @used-by :meth:`ReadOnlyTurnSpecification.is_zero_code_writes_turn()`
	@classmethod
	def __codex_live_has_tracked_edit(cls, root: Path | str | None, state: Mapping[str, Any] | None, *, conversation_id: str | None, env: Mapping[str, str] | None) -> bool:
		eff_env = dict(os.environ) if None is env else dict(env)
		cid = str(conversation_id or (state.get('conversation_id') if isinstance(state, Mapping) else '') or eff_env.get('CODEX_THREAD_ID') or '').strip()
		if not cid or None is root:
			r = True
		else:
			live_turn = cls.__codex_active_turn(Path(root).resolve(), cid, eff_env)
			r = True if None is live_turn else cls.__turn_has_tracked_edit(live_turn) or cls.__turn_has_production_edit(live_turn)
		return r
	# @used-by :meth:`ReadOnlyTurnSpecification.is_zero_code_writes_turn()`
	@staticmethod
	def __is_codex_context(state: Mapping[str, Any] | None, env: Mapping[str, str] | None) -> bool:
		plat = str(state.get('platform') or '').strip().lower() if isinstance(state, Mapping) else ''
		eff_env = os.environ if None is env else env
		return 'codex' == plat or ((not plat) and bool(str(eff_env.get('CODEX_THREAD_ID') or '').strip()))
	# @used-by :meth:`ReadOnlyTurnSpecification.__turn_has_production_edit()`
	@staticmethod
	def __is_production_path(raw: Any) -> bool:
		from agent_tools.tdd.classifier import classify_code_path
		text = str(raw or '').strip()
		return bool(text) and 'production' == classify_code_path(Path(text))
	# @used-by :meth:`ReadOnlyTurnSpecification.is_zero_code_writes_for_workspace()`
	@classmethod
	def __open_turn_files(cls, turns_dir: Path) -> list[tuple[Path, str, str]]:
		out: list[tuple[Path, str, str]] = []
		for tf in sorted(turns_dir.glob('*.json')):
			if not tf.name.endswith(AUX_TURN_SUFFIXES):
				data = cls.__read_json_dict(tf)
				if None is not data and 'open' == data.get('status'):
					out.append((tf, str(data.get('platform') or '').strip().lower(), str(data.get('conversation_id') or '').strip()))
		return out
	# @used-by :meth:`ReadOnlyTurnSpecification.has_production_code_edit()`
	# @used-by :meth:`ReadOnlyTurnSpecification.has_tracked_code_edit()`
	@classmethod
	def __read_budget_sidecar(cls, root: Path | str | None, turn_state: Mapping[str, Any] | None, turn_key: str | None) -> dict[str, Any] | None:
		tdir = cls.__turns_dir_for_root(root)
		key = str(turn_key or (turn_state.get('key') if isinstance(turn_state, Mapping) else '') or '').strip()
		r: dict[str, Any] | None = None
		if None is not tdir and key:
			safe = cls.__SAFE_KEY_RE.sub('_', key).strip('_') or 'turn'
			r = cls.__read_json_dict(tdir / f'{safe}-budget.json')
		return r
	# @used-by :meth:`ReadOnlyTurnSpecification.__open_turn_files()`
	# @used-by :meth:`ReadOnlyTurnSpecification.__read_budget_sidecar()`
	# @used-by :meth:`ReadOnlyTurnSpecification.is_zero_code_writes_for_workspace()`
	@staticmethod
	def __read_json_dict(path: Path) -> dict[str, Any] | None:
		r: dict[str, Any] | None = None
		if path.is_file():
			try:
				loaded = json.loads(path.read_text(encoding='utf-8'))
				r = loaded if isinstance(loaded, dict) else None
			except (OSError, ValueError):
				r = None
		return r
	# @used-by :meth:`ReadOnlyTurnSpecification.has_production_code_edit()`
	# @used-by :meth:`ReadOnlyTurnSpecification.has_tracked_code_edit()`
	@staticmethod
	def __state_repo_count(turn_state: Mapping[str, Any] | None, field: str) -> int:
		ifc = turn_state.get('issue_first_check') if isinstance(turn_state, Mapping) else None
		repos = ifc.get('repos') if isinstance(ifc, Mapping) else None
		r = 0
		if isinstance(repos, Mapping):
			for st in repos.values():
				if isinstance(st, Mapping):
					val = st.get(field)
					if isinstance(val, int) and (not isinstance(val, bool)) and 0 < val:
						r += val
		return r
	# @used-by :meth:`ReadOnlyTurnSpecification.__codex_live_has_tracked_edit()`
	# @used-by :meth:`ReadOnlyTurnSpecification.has_production_code_edit()`
	@classmethod
	def __turn_has_production_edit(cls, turn: Mapping[str, Any] | None) -> bool:
		r = False
		if isinstance(turn, Mapping):
			if any((cls.__is_production_path(p) for p in (turn.get('touched_files') or ()))):
				r = True
			elif any((isinstance(ev, Mapping) and 'code_write' == ev.get('kind') and 'production' == str(ev.get('classification') or '').strip().lower() for ev in (*(turn.get('issue_first_events') or ()), *(turn.get('tdd_events') or ())))):
				r = True
		return r
	# @used-by :meth:`ReadOnlyTurnSpecification.__codex_live_has_tracked_edit()`
	# @used-by :meth:`ReadOnlyTurnSpecification.has_tracked_code_edit()`
	@staticmethod
	def __turn_has_tracked_edit(turn: Mapping[str, Any] | None) -> bool:
		r = False
		if isinstance(turn, Mapping):
			r = any((isinstance(ev, Mapping) and 'code_write' == ev.get('kind') for ev in (turn.get('issue_first_events') or ())))
		return r
	# @used-by :meth:`ReadOnlyTurnSpecification.__read_budget_sidecar()`
	# @used-by :meth:`ReadOnlyTurnSpecification.is_zero_code_writes_for_workspace()`
	@staticmethod
	def __turns_dir_for_root(root: Path | str | None) -> Path | None:
		r: Path | None = None
		if None is not root and str(root).strip():
			rp = Path(root).resolve()
			cands: list[Path] = []
			try:
				cands.append(dfh_project_paths(rp, exact_root=True).turns_dir)
			except (OSError, ValueError):
				pass
			cands.extend((rp / '\ua616/data/turns', rp / '_/\ua616/data/turns'))
			if 4 <= len(rp.parts) and ('\u2c0f', '\u227b', '\u2655', '\u26ef') == rp.parts[-4:]:
				cands.append(rp.parents[3] / '\ua616/data/turns')
			r = next((p for p in cands if p.is_dir()), None)
		return r
	# @used-by :meth:`ReadOnlyTurnSpecification.has_tracked_code_edit()`
	# @used-by :meth:`ReadOnlyTurnSpecification.is_readonly_turn()`
	@classmethod
	def has_production_code_edit(cls, root: Path | str | None, turn: Mapping[str, Any] | None=None, turn_state: Mapping[str, Any] | None=None, *, turn_key: str | None=None) -> bool:
		bud = cls.__read_budget_sidecar(root, turn_state, turn_key)
		bud_prod = bool(isinstance(bud, Mapping) and (0 < int(bud.get('production_write_count') or 0) or bool(bud.get('production_touched_files'))))
		return cls.__turn_has_production_edit(turn) or 0 < cls.__state_repo_count(turn_state, 'production_write_count') or bud_prod
	# @used-by :meth:`Df.Harness.Magento.DeployGuard.DeployGuard.__codex_rollout_has_edit()`
	# @used-by :meth:`Df.Harness.Magento.DeployGuard.DeployGuard.__turn_has_code_writes()`
	# @used-by :meth:`ReadOnlyTurnSpecification.is_zero_code_writes_turn()`
	@classmethod
	def has_tracked_code_edit(cls, root: Path | str | None, turn: Mapping[str, Any] | None=None, turn_state: Mapping[str, Any] | None=None, *, turn_key: str | None=None) -> bool:
		bud = cls.__read_budget_sidecar(root, turn_state, turn_key)
		bud_tr = bool(isinstance(bud, Mapping) and 0 < int(bud.get('tracked_code_write_count') or 0))
		return cls.has_production_code_edit(root, turn, turn_state, turn_key=turn_key) or cls.__turn_has_tracked_edit(turn) or 0 < cls.__state_repo_count(turn_state, 'code_write_count') or bud_tr
	# @used-by :meth:`ReadOnlyTurnSpecification.is_readonly_turn()`
	# @used-by :meth:`ReadOnlyTurnSpecification.is_zero_code_writes_turn()`
	@classmethod
	def has_verified_turn_provenance(cls, turn: Mapping[str, Any] | None=None, turn_state: Mapping[str, Any] | None=None, *, turn_key: str | None=None) -> bool:
		tid = str(turn.get('turn_id') or '').strip() if isinstance(turn, Mapping) else ''
		if 'standalone' == tid.lower():
			r = False
		else:
			real_turn = bool(tid) and any((k in turn for k in cls.__TRACE_KEYS)) if isinstance(turn, Mapping) else False
			state_key = str(turn_key or (turn_state.get('key') if isinstance(turn_state, Mapping) else '') or '').strip()
			r = real_turn or bool(state_key)
		return r
	# @used-by :meth:`Df.Harness.Arch.Evaluator.Evaluator.__evaluate_active_response()`
	# @used-by :meth:`test_arch_readonly_and_design_draft.ArchReadOnlyAndDesignDraftTests.test_01_readonly_spec_provenance_production_and_tracked_writes()`
	@classmethod
	def is_readonly_turn(cls, root: Path | str | None, turn: Mapping[str, Any] | None=None, turn_state: Mapping[str, Any] | None=None, *, turn_key: str | None=None) -> bool:
		return cls.has_verified_turn_provenance(turn, turn_state, turn_key=turn_key) and (not cls.has_production_code_edit(root, turn, turn_state, turn_key=turn_key))
	# @used-by :meth:`ReadOnlyTurnSpecification.workspace_issue_allowances()`
	# @used-by :meth:`test_readonly_triage_and_blocked_tier0_arch.ReadOnlyTriageAndBlockedTier0ArchTests.test_01_readonly_workspace_with_nonempty_cid_and_multiple_open_turns()`
	# @used-by :meth:`test_upwork_intake_and_blocked_report_e2e.UpworkIntakeAndBlockedReportE2ETests.test_03_adversarial_monorepo_null_issue_readonly_cid_and_triage_conflicts()`
	@classmethod
	def is_zero_code_writes_for_workspace(cls, root: Path | str | None, *, conversation_id: str | None=None, env: Mapping[str, str] | None=None) -> bool:
		tdir = cls.__turns_dir_for_root(root)
		r = False
		if None is not tdir:
			open_files = cls.__open_turn_files(tdir)
			if open_files:
				from Df.Harness.Issue.TurnScopeResolver import TurnScopeResolver
				from Df.Harness.Meta.Builders import Builders
				eff_env = dict(os.environ) if None is env else dict(env)
				plat, env_cid, _ = Builders.detect_env_platform(eff_env)
				raw_cid = str(conversation_id or env_cid or '').strip()
				# 2026-12-10 "Fix pure-triage boundary regressions F-5 and F-6 blocking #657 at HARD_MAX_ROUNDS": https://github.com/dmitry-ai/harness/issues/659
				cid = TurnScopeResolver.resolve_primary_cid(plat or '', raw_cid, env=eff_env) if raw_cid else ''
				targets, _, _ = TurnScopeResolver(open_files, plat or '', cid or raw_cid, env=eff_env).select()
				if 1 == len(targets):
					tdata = cls.__read_json_dict(targets[0])
					if None is not tdata:
						tkey = str(tdata.get('key') or targets[0].stem).strip()
						r = cls.is_zero_code_writes_turn(root, None, tdata, turn_key=tkey, conversation_id=cid or raw_cid, env=eff_env)
		return r
	# @used-by :meth:`Df.Harness.Arch.TriageIssuePolicy.TriageIssuePolicy.validate_problem_mode()`
	# @used-by :meth:`Df.Harness.Aspect.Providers.HeadingTreeProvider.HeadingTreeProvider.allow_design_draft()`
	# @used-by :meth:`Df.Harness.Grounding.DfAnalysisValidator.DfAnalysisValidator.__allow_design_draft()`
	# @used-by :meth:`ReadOnlyTurnSpecification.is_zero_code_writes_for_workspace()`
	# @used-by :meth:`ReadOnlyTurnSpecification.turn_lint_kwargs()`
	# @used-by :meth:`test_arch_readonly_and_design_draft.ArchReadOnlyAndDesignDraftTests.test_01_readonly_spec_provenance_production_and_tracked_writes()`
	@classmethod
	def is_zero_code_writes_turn(cls, root: Path | str | None, turn: Mapping[str, Any] | None=None, turn_state: Mapping[str, Any] | None=None, *, turn_key: str | None=None, conversation_id: str | None=None, env: Mapping[str, str] | None=None) -> bool:
		if not cls.has_verified_turn_provenance(turn, turn_state, turn_key=turn_key):
			r = False
		elif cls.has_tracked_code_edit(root, turn, turn_state, turn_key=turn_key):
			r = False
		elif None is turn and cls.__is_codex_context(turn_state, env):
			r = not cls.__codex_live_has_tracked_edit(root, turn_state, conversation_id=conversation_id, env=env)
		else:
			r = True
		return r
	# @used-by :meth:`Df.Harness.Issue.TurnAuditor.TurnAuditor.__lint_saved_issue_obj()`
	@classmethod
	def turn_lint_kwargs(cls, root: Path | str | None, *, turn: Mapping[str, Any] | None=None, turn_state: Mapping[str, Any] | None=None, turn_key: str | None=None) -> dict[str, bool]:
		from Df.Harness.Arch.TriageIssuePolicy import TriageIssuePolicy
		return {'allow_triage_only': TriageIssuePolicy.is_fatigued_turn(root, turn_state, turn_key=turn_key, turn=turn), 'allow_design_draft': cls.is_zero_code_writes_turn(root, turn, turn_state, turn_key=turn_key)}
	# @used-by :meth:`Df.Harness.Issue.IssueLintRunner.IssueLintRunner.run()`
	# @used-by :meth:`Df.Harness.Issue.Service.Service.run_verified_mutation()`
	@classmethod
	def workspace_issue_allowances(cls, root: Path | str | None, *, conversation_id: str | None=None, env: Mapping[str, str] | None=None) -> dict[str, bool]:
		from Df.Harness.Arch.TriageIssuePolicy import TriageIssuePolicy
		return {'allow_triage_only': TriageIssuePolicy.is_fatigued_for_workspace(root, conversation_id=conversation_id, env=env), 'allow_design_draft': cls.is_zero_code_writes_for_workspace(root, conversation_id=conversation_id, env=env)}
