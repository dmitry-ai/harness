# 2026-12-07 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-07 "Implement triage split and zero-subprocess regression genealogy": https://github.com/dmitry-ai/harness/issues/579
from __future__ import annotations
from collections.abc import Mapping
from pathlib import Path
from typing import Any
from Df.Harness.Grounding.HeadingNumberingSpecification import HeadingNumberingSpecification
# 2026-12-10 "Fix pure-triage boundary regressions F-5 and F-6 blocking #657 at HARD_MAX_ROUNDS": https://github.com/dmitry-ai/harness/issues/659
from Df.Harness.lib.grounding_md import dfh_mask_fenced_lines
from Df.Harness.lib.hook_runtime_ops import AUX_TURN_SUFFIXES
from Df.Harness.lib.path_resolve import dfh_project_paths
import json
import os
import re
class TriageIssuePolicy:
	FATIGUE_TOOL_STEP_THRESHOLD = 80
	__ARCH_SPEC_HEAD_RE = re.compile(r'(?im)^#{1,4}\s+[^\n]*\barchitecture\s*\(\s*software\s+design\s+patterns\s*\)')
	# 2026-12-10 "Fix pure-triage boundary regressions F-5 and F-6 blocking #657 at HARD_MAX_ROUNDS": https://github.com/dmitry-ai/harness/issues/659
	__ARCH_TITLE_RE = re.compile(r'(?i)(?:\barchitecture\b|\btarget\s+architecture\b|\bsystem\s+design\b|\u0430\u0440\u0445\u0438\u0442\u0435\u043a\u0442\u0443\u0440|\u0446\u0435\u043b\u0435\u0432\u0430\u044f\s+\u0441\u0445\u0435\u043c\u0430)')
	__ATX_RE = re.compile(r'^ {0,3}(#{1,6})[ \t]+(.+?)[ \t]*$')
	__FENCE_OPEN_RE = re.compile(r'^ {0,3}(`{3,}|~{3,})(.*)$')
	__HYP_TITLE_RE = re.compile(r'(?i)^(?:\*\*|__)?(?:(?:\u0433\u0438\u043f\u043e\u0442\u0435\u0437\u0430|hypothesis)\s+)?H-(?:[A-Za-z0-9]+-)*\d+[A-Za-z]?(?![A-Za-z0-9-])')
	__SAFE_KEY_RE = re.compile(r'[^A-Za-z0-9_.-]+')
	# 2026-12-07 "Implement HeadingNumberingSpecification with CommonMark parser fixes and consumer parity": https://github.com/dmitry-ai/harness/issues/585
	# 2026-12-10 "Fix pure-triage boundary regressions F-5 and F-6 blocking #657 at HARD_MAX_ROUNDS": https://github.com/dmitry-ai/harness/issues/659
	__SOL_TITLE_RE = re.compile(r'(?i)(?:(?<![\w-])(?:\u0441\u043f\u043e\u0441\u043e\u0431\w*|\u043c\u0435\u0442\u043e\u0434\w*)\s+(?:\u0443\u0441\u0442\u0440\u0430\u043d\u0435\u043d|\u0440\u0435\u0448\u0435\u043d|\u0438\u0441\u043f\u0440\u0430\u0432\u043b\u0435\u043d)|(?<![\w-])(?:\u0441\u043f\u043e\u0441\u043e\u0431\u044b|\u0443\u0441\u0442\u0440\u0430\u043d\u0435\u043d\w*|\u0440\u0435\u0448\u0435\u043d\u0438[\u044f\u0435\u0439]|\u043f\u043b\u0430\u043d\u044b?)(?![\w-])|\b(?:solutions?|remediations?|mitigations?|workarounds?|plans?)\b)')
	__STATUS_DESIGN_DRAFT_RE = re.compile(r'(?im)^(?:\s*(?:[-*+]\s+)?)?(?:\*\*|__)?status(?:\*\*|__)?\s*:\s*(?:\*\*|__|`)?design_draft(?:\*\*|__|`)?(?:\s|$)')
	__STATUS_TRIAGE_RE = re.compile(r'(?im)^(?:\s*(?:[-*+]\s+)?)?(?:\*\*|__)?status(?:\*\*|__)?\s*:\s*(?:\*\*|__|`)?triage_only(?:\*\*|__|`)?(?:\s|$)')
	# 2026-12-10 "Fix pure-triage boundary regressions F-5 and F-6 blocking #657 at HARD_MAX_ROUNDS": https://github.com/dmitry-ai/harness/issues/659
	# @used-by :meth:`TriageIssuePolicy.__has_fenced_mode()`
	@classmethod
	def __extract_json_fences(cls, text: str) -> list[str]:
		blocks, buf, marker, width, is_json = ([], [], '', 0, False)
		for _, raw, fenced in dfh_mask_fenced_lines(text):
			if not fenced:
				continue
			if not marker:
				m = cls.__FENCE_OPEN_RE.match(raw)
				if None is not m:
					marker, width, is_json = (m.group(1)[0], len(m.group(1)), 'json' == m.group(2).strip().lower())
			elif re.match(rf'^ {{0,3}}{re.escape(marker)}{{{width},}}[ \t]*$', raw):
				if is_json:
					blocks.append('\n'.join(buf))
				buf, marker, width, is_json = ([], '', 0, False)
			elif is_json:
				buf.append(raw)
		return blocks
	# 2026-12-10 "Fix pure-triage boundary regressions F-5 and F-6 blocking #657 at HARD_MAX_ROUNDS": https://github.com/dmitry-ai/harness/issues/659
	# @used-by :meth:`TriageIssuePolicy.__strip_lines()`
	@classmethod
	def __find_h2_block_end(cls, masked: list[str], start: int) -> int:
		return next((p for p in range(start, len(masked)) if (m := cls.__ATX_RE.match(masked[p])) and 2 >= len(m.group(1))), len(masked))
	# 2026-12-08 "Implement ReadOnlyTurnSpecification and design_draft turn telemetry": https://github.com/dmitry-ai/harness/issues/610
	# 2026-12-10 "Fix pure-triage boundary regressions F-5 and F-6 blocking #657 at HARD_MAX_ROUNDS": https://github.com/dmitry-ai/harness/issues/659
	# @used-by :meth:`TriageIssuePolicy.__is_mode_text()`
	@classmethod
	def __has_fenced_mode(cls, text: str, expected: str) -> bool:
		r = False
		for body in cls.__extract_json_fences(text or ''):
			try:
				obj = json.loads(body)
			except ValueError:
				obj = None
			if isinstance(obj, dict) and expected == str(obj.get('Mode') or obj.get('mode') or '').strip().lower():
				r = True
				break
		return r
	# @used-by :meth:`TriageIssuePolicy.is_fatigued_turn()`
	@classmethod
	def __is_fatigued_sidecars(cls, root: Path | str | None, turn_key: str | None) -> bool:
		tdir = cls.__turns_dir_for_root(root)
		key = str(turn_key or '').strip()
		r = False
		if None is not tdir and key:
			safe = cls.__SAFE_KEY_RE.sub('_', key).strip('_') or 'turn'
			bud = cls.__read_json_dict(tdir / f'{safe}-budget.json')
			rec = cls.__read_json_dict(tdir / f'{safe}-checkpoint-recovery.json')
			bud_steps = int((bud or {}).get('tool_step_count') or 0) if isinstance((bud or {}).get('tool_step_count'), int) else 0
			rec_cp = bool((rec or {}).get('checkpoint_steps') or ((rec or {}).get('compaction_check') or {}).get('occurred') or None is not (rec or {}).get('covered_checkpoint_step'))
			r = cls.FATIGUE_TOOL_STEP_THRESHOLD <= bud_steps or rec_cp
		return r
	# @used-by :meth:`TriageIssuePolicy.is_fatigued_turn()`
	@classmethod
	def __is_fatigued_state_dict(cls, state: Mapping[str, Any] | None, turn: Mapping[str, Any] | None) -> bool:
		st = state if isinstance(state, Mapping) else {}
		tn = turn if isinstance(turn, Mapping) else {}
		cp_st = st.get('compaction_check') if isinstance(st.get('compaction_check'), Mapping) else {}
		del_st = st.get('delegation_check') if isinstance(st.get('delegation_check'), Mapping) else {}
		bud_st = st.get('budget_check') if isinstance(st.get('budget_check'), Mapping) else {}
		cp_tn = tn.get('compaction') if isinstance(tn.get('compaction'), Mapping) else {}
		del_tn = tn.get('delegation') if isinstance(tn.get('delegation'), Mapping) else {}
		steps = max(int(del_st.get('tool_step_count') or 0), int(bud_st.get('tool_step_count') or 0), int(del_tn.get('tool_step_count') or 0))
		compacted = bool(cp_st.get('occurred') or cp_st.get('checkpoint_steps') or int(bud_st.get('checkpoint_count') or 0) or cp_tn.get('checkpoint_steps'))
		return compacted or cls.FATIGUE_TOOL_STEP_THRESHOLD <= steps
	# 2026-12-10 "Fix pure-triage boundary regressions F-5 and F-6 blocking #657 at HARD_MAX_ROUNDS": https://github.com/dmitry-ai/harness/issues/659
	# @used-by :meth:`TriageIssuePolicy.is_design_draft_record()`
	# @used-by :meth:`TriageIssuePolicy.is_triage_only_record()`
	@classmethod
	def __is_mode_record(cls, record: Mapping[str, Any] | None, mode: str, status_re: re.Pattern[str]) -> bool:
		if not isinstance(record, Mapping):
			r = False
		else:
			iss = record.get('issue') if isinstance(record.get('issue'), Mapping) else record
			body = str(iss.get('body') or '')
			if cls.has_architecture_section(body):
				r = False
			else:
				mode_val = str(iss.get('mode') or iss.get('Mode') or record.get('mode') or record.get('Mode') or '').strip().lower()
				r = mode == mode_val or cls.__is_mode_text(body, mode, status_re)
		return r
	# 2026-12-10 "Fix pure-triage boundary regressions F-5 and F-6 blocking #657 at HARD_MAX_ROUNDS": https://github.com/dmitry-ai/harness/issues/659
	# @used-by :meth:`TriageIssuePolicy.__is_mode_record()`
	# @used-by :meth:`TriageIssuePolicy.is_design_draft_text()`
	# @used-by :meth:`TriageIssuePolicy.is_triage_only_text()`
	@classmethod
	def __is_mode_text(cls, text: str | None, mode: str, status_re: re.Pattern[str]) -> bool:
		raw = text or ''
		if mode not in raw.lower() or cls.has_architecture_section(raw):
			r = False
		else:
			r = bool(status_re.search(cls.__strip_fenced(raw))) or cls.__has_fenced_mode(raw, mode)
		return r
	# 2026-12-10 "Fix pure-triage boundary regressions F-5 and F-6 blocking #657 at HARD_MAX_ROUNDS": https://github.com/dmitry-ai/harness/issues/659
	# @used-by :meth:`TriageIssuePolicy.__strip_lines()`
	@classmethod
	def __is_pure_triage_h2_block(cls, lines: list[str]) -> bool:
		return cls.is_triage_only_text('\n'.join(lines)) and (not cls.has_solution_or_plan_body('\n'.join(lines[1:])))
	# 2026-12-10 "Fix pure-triage boundary regressions F-5 and F-6 blocking #657 at HARD_MAX_ROUNDS": https://github.com/dmitry-ai/harness/issues/659
	# @used-by :meth:`TriageIssuePolicy.is_solution_or_plan_heading()`
	@staticmethod
	def __is_slot_token(tok: dict[str, Any] | None) -> bool:
		return None is not tok and 'arabic' == tok['family'] and len(tok['nums']) in (2, 3) and tok['nums'][-1] in (5, 6)
	# @used-by :meth:`TriageIssuePolicy.is_fatigued_for_workspace()`
	@classmethod
	def __open_turn_files(cls, turns_dir: Path) -> list[tuple[Path, str, str]]:
		out: list[tuple[Path, str, str]] = []
		for tf in sorted(turns_dir.glob('*.json')):
			if tf.name.endswith(AUX_TURN_SUFFIXES):
				continue
			data = cls.__read_json_dict(tf)
			if None is not data and 'open' == data.get('status'):
				out.append((tf, str(data.get('platform') or '').strip().lower(), str(data.get('conversation_id') or '').strip()))
		return out
	# @used-by :meth:`TriageIssuePolicy.__is_fatigued_sidecars()`
	# @used-by :meth:`TriageIssuePolicy.__open_turn_files()`
	# @used-by :meth:`TriageIssuePolicy.is_fatigued_for_workspace()`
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
	# 2026-12-10 "Fix pure-triage boundary regressions F-5 and F-6 blocking #657 at HARD_MAX_ROUNDS": https://github.com/dmitry-ai/harness/issues/659
	# @used-by :meth:`TriageIssuePolicy.__is_mode_text()`
	# @used-by :meth:`TriageIssuePolicy.has_architecture_section()`
	@staticmethod
	def __strip_fenced(text: str | None) -> str:
		return '\n'.join(('' if fenced else raw for _, raw, fenced in dfh_mask_fenced_lines(text or '')))
	# 2026-12-10 "Fix pure-triage boundary regressions F-5 and F-6 blocking #657 at HARD_MAX_ROUNDS": https://github.com/dmitry-ai/harness/issues/659
	# @used-by :meth:`TriageIssuePolicy.strip_triage_only_problem_blocks()`
	@classmethod
	def __strip_lines(cls, text: str) -> list[str]:
		rows = dfh_mask_fenced_lines(text)
		lines = [raw for _, raw, _ in rows]
		masked = ['' if fenced else raw for _, raw, fenced in rows]
		keep, in_p2, idx = ([], False, 0)
		while len(lines) > idx:
			m = cls.__ATX_RE.match(masked[idx])
			if None is not m and 1 == len(m.group(1)):
				in_p2 = 2 == HeadingNumberingSpecification.classify_part_heading(m.group(2).strip())
			if in_p2 and None is not m and 2 == len(m.group(1)):
				end = cls.__find_h2_block_end(masked, idx + 1)
				if not cls.__is_pure_triage_h2_block(lines[idx:end]):
					keep.extend(lines[idx:end])
				idx = end
			else:
				keep.append(lines[idx])
				idx += 1
		return keep
	# @used-by :meth:`TriageIssuePolicy.__is_fatigued_sidecars()`
	# @used-by :meth:`TriageIssuePolicy.is_fatigued_for_workspace()`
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
	# 2026-12-08 "Implement ReadOnlyTurnSpecification and design_draft turn telemetry": https://github.com/dmitry-ai/harness/issues/610
	# @used-by :meth:`Df.Harness.Issue.Service.Service.verify_and_persist_parent_issue()`
	# @used-by :meth:`test_arch_readonly_and_design_draft.ArchReadOnlyAndDesignDraftTests.test_04_design_draft_linter_proxy_evidence_and_issue_locks()`
	@classmethod
	def assert_design_ready(cls, issue_record: Mapping[str, Any] | None, *, repo: str='', number: int | None=None, require_design_ready: bool=False) -> None:
		mode = cls.deferred_design_mode(issue_record) if require_design_ready else None
		if None is not mode:
			num_s = f'#{number}' if None is not number else '#?'
			repo_s = f' in {repo}' if repo else ''
			code = 'TRIAGE_ONLY_LOCK' if 'triage_only' == mode else 'DESIGN_DRAFT_LOCK'
			raise ValueError(f'EXEC-5 / {code}: Parent issue {num_s}{repo_s} is marked {mode}; upgrade it with an approved ## Architecture (Software Design Patterns) design before creating child subtasks or writing code.')
	# 2026-12-08 "Implement ReadOnlyTurnSpecification and design_draft turn telemetry": https://github.com/dmitry-ai/harness/issues/610
	# @used-by :meth:`Df.Harness.Git.IssueWorkflowVerifier.IssueWorkflowVerifier.__verify_parent_and_children()`
	# @used-by :meth:`Df.Harness.Git.IssueWorkflowVerifier.IssueWorkflowVerifier.__verify_parent_evidence()`
	# @used-by :meth:`Df.Harness.Grounding.ProblemIssueSpecification.ProblemIssueSpecification.__check_evidence()`
	# @used-by :meth:`Df.Harness.Issue.IssueFirstEvaluator.IssueFirstEvaluator.__parse_evidence_file()`
	# @used-by :meth:`Df.Harness.Issue.ParentRequirementSpecification.ParentRequirementSpecification.__is_blocking_sibling()`
	# @used-by :meth:`Df.Harness.Issue.ParentRequirementSpecification.ParentRequirementSpecification.__parent_is_open_and_ready()`
	# @used-by :meth:`Df.Harness.Meta.Builders.Builders.__intrinsic_issue_mode()`
	# @used-by :meth:`TriageIssuePolicy.assert_design_ready()`
	# @used-by :meth:`TriageIssuePolicy.is_deferred_design_record()`
	# @used-by :meth:`TriageIssuePolicy.resolve_turn_issue_mode()`
	# @used-by :meth:`TriageIssuePolicy.validate_problem_mode()`
	# @used-by :meth:`test_arch_readonly_and_design_draft.ArchReadOnlyAndDesignDraftTests.test_04_design_draft_linter_proxy_evidence_and_issue_locks()`
	@classmethod
	def deferred_design_mode(cls, record: Mapping[str, Any] | None) -> str | None:
		if cls.is_triage_only_record(record):
			r: str | None = 'triage_only'
		elif cls.is_design_draft_record(record):
			r = 'design_draft'
		else:
			r = None
		return r
	# 2026-12-08 "Implement ReadOnlyTurnSpecification and design_draft turn telemetry": https://github.com/dmitry-ai/harness/issues/610
	# @used-by :meth:`Df.Harness.Grounding.ProblemIssueSpecification.ProblemIssueSpecification.__check_evidence()`
	# @used-by :meth:`TriageIssuePolicy.validate_problem_mode()`
	@staticmethod
	def deferred_design_evidence_error(mode: str | None, url: str, *, allow_triage_only: bool=False, allow_design_draft: bool=False) -> str | None:
		norm = str(mode or '').strip().lower()
		if 'triage_only' == norm and (not allow_triage_only):
			r: str | None = f'DOC-5 / TRIAGE_ONLY_NOT_FATIGUED: GitHub issue {url} is marked triage_only, which is permitted only on fatigued or compacted turns (compaction occurred or tool_step_count >= 80)'
		elif 'design_draft' == norm and (not allow_design_draft):
			r = f'DOC-5 / DESIGN_DRAFT_NOT_READONLY: GitHub issue {url} is marked design_draft, which is permitted only on verified zero-code-write turns'
		else:
			r = None
		return r
	# 2026-12-08 "Implement ReadOnlyTurnSpecification and design_draft turn telemetry": https://github.com/dmitry-ai/harness/issues/610
	# @used-by :meth:`Df.Harness.Issue.Linter.Linter.check_arch_policy()`
	@classmethod
	def deferred_design_lint_error(cls, text: str, *, allow_triage_only: bool=False, allow_design_draft: bool=False) -> tuple[bool, dict[str, Any] | None]:
		if cls.is_triage_only_text(text):
			r: tuple[bool, dict[str, Any] | None] = (True, None if allow_triage_only else {'code': 'TRIAGE_ONLY_NOT_FATIGUED', 'message': 'Status: triage_only is permitted only on fatigued or compacted turns (compaction occurred or tool_step_count >= 80)'})
		elif cls.is_design_draft_text(text):
			r = (True, None if allow_design_draft else {'code': 'DESIGN_DRAFT_NOT_READONLY', 'message': 'Status: design_draft is permitted only on verified zero-code-write turns'})
		else:
			r = (False, None)
		return r
	# 2026-12-10 "Fix pure-triage boundary regressions F-5 and F-6 blocking #657 at HARD_MAX_ROUNDS": https://github.com/dmitry-ai/harness/issues/659
	# @used-by :meth:`TriageIssuePolicy.__is_mode_record()`
	# @used-by :meth:`TriageIssuePolicy.__is_mode_text()`
	# @used-by :meth:`test_readonly_triage_and_blocked_tier0_arch.ReadOnlyTriageAndBlockedTier0ArchTests.test_08_trailing_blank_lines_and_commonmark_tilde_four_backtick_fences()`
	@classmethod
	def has_architecture_section(cls, text: str | None) -> bool:
		return bool(cls.__ARCH_SPEC_HEAD_RE.search(cls.__strip_fenced(text)))
	# 2026-12-10 "Fix pure-triage boundary regressions F-5 and F-6 blocking #657 at HARD_MAX_ROUNDS": https://github.com/dmitry-ai/harness/issues/659
	# @used-by :meth:`Df.Harness.Grounding.MixedTurnProblemSchema.MixedTurnProblemSchema.__has_solution_descendant()`
	# @used-by :meth:`TriageIssuePolicy.__is_pure_triage_h2_block()`
	@classmethod
	def has_solution_or_plan_body(cls, text: str) -> bool:
		from Df.Harness.Arch.TriggerClassifier import TriggerClassifier
		r = False
		for _, ln, fenced in dfh_mask_fenced_lines(text or ''):
			if fenced:
				continue
			m = cls.__ATX_RE.match(ln)
			is_hit = 3 <= len(m.group(1)) and cls.is_solution_or_plan_heading(m.group(2).strip(), level=len(m.group(1))) if None is not m else bool(TriggerClassifier.M_LINE_RE.match(ln))
			if is_hit:
				r = True
				break
		return r
	# 2026-12-08 "Implement ReadOnlyTurnSpecification and design_draft turn telemetry": https://github.com/dmitry-ai/harness/issues/610
	# @used-by :meth:`Df.Harness.Issue.IssueFirstInheritor.IssueFirstInheritor.__is_verified_open_parent()`
	@classmethod
	def is_deferred_design_record(cls, record: Mapping[str, Any] | None) -> bool:
		return None is not cls.deferred_design_mode(record)
	# 2026-12-08 "Implement ReadOnlyTurnSpecification and design_draft turn telemetry": https://github.com/dmitry-ai/harness/issues/610
	# @used-by :meth:`TriageIssuePolicy.deferred_design_mode()`
	@classmethod
	def is_design_draft_record(cls, record: Mapping[str, Any] | None) -> bool:
		return cls.__is_mode_record(record, 'design_draft', cls.__STATUS_DESIGN_DRAFT_RE)
	# 2026-12-08 "Implement ReadOnlyTurnSpecification and design_draft turn telemetry": https://github.com/dmitry-ai/harness/issues/610
	# @used-by :meth:`Df.Harness.Issue.Linter.Linter.__skip_m_subtask_bundle()`
	# @used-by :meth:`TriageIssuePolicy.deferred_design_lint_error()`
	# @used-by :meth:`test_arch_readonly_and_design_draft.ArchReadOnlyAndDesignDraftTests.test_04_design_draft_linter_proxy_evidence_and_issue_locks()`
	@classmethod
	def is_design_draft_text(cls, text: str | None) -> bool:
		return cls.__is_mode_text(text, 'design_draft', cls.__STATUS_DESIGN_DRAFT_RE)
	# @used-by :meth:`Df.Harness.Arch.ReadOnlyTurnSpecification.ReadOnlyTurnSpecification.workspace_issue_allowances()`
	# @used-by :meth:`test_triage_split_and_regression_genealogy.TriageSplitAndRegressionGenealogyTests.test_01_triage_policy_canonical_markers_upgrade_and_live_sidecar_fatigue()`
	@classmethod
	def is_fatigued_for_workspace(cls, root: Path | str | None, *, conversation_id: str | None=None, env: Mapping[str, str] | None=None) -> bool:
		tdir = cls.__turns_dir_for_root(root)
		r = False
		if None is not tdir:
			open_files = cls.__open_turn_files(tdir)
			if open_files:
				from Df.Harness.Issue.TurnScopeResolver import TurnScopeResolver
				from Df.Harness.Meta.Builders import Builders
				eff_env = dict(os.environ) if None is env else dict(env)
				plat, env_cid, _ = Builders.detect_env_platform(eff_env)
				cid = str(conversation_id or env_cid or '').strip()
				targets, _, _ = TurnScopeResolver(open_files, plat or '', cid, env=eff_env).select()
				for tf in targets:
					tdata = cls.__read_json_dict(tf)
					if cls.is_fatigued_turn(root, tdata, turn_key=str((tdata or {}).get('key') or tf.stem)):
						r = True
						break
		return r
	# @used-by :meth:`Df.Harness.Arch.ReadOnlyTurnSpecification.ReadOnlyTurnSpecification.turn_lint_kwargs()`
	# @used-by :meth:`Df.Harness.Aspect.Providers.HeadingTreeProvider.HeadingTreeProvider.allow_triage_only()`
	# @used-by :meth:`Df.Harness.Grounding.DfAnalysisValidator.DfAnalysisValidator.__allow_triage_only()`
	# @used-by :meth:`TriageIssuePolicy.is_fatigued_for_workspace()`
	# @used-by :meth:`TriageIssuePolicy.validate_problem_mode()`
	# @used-by :meth:`test_triage_split_and_regression_genealogy.TriageSplitAndRegressionGenealogyTests.test_01_triage_policy_canonical_markers_upgrade_and_live_sidecar_fatigue()`
	@classmethod
	def is_fatigued_turn(cls, root: Path | str | None, turn_state: Mapping[str, Any] | None=None, *, turn_key: str | None=None, turn: Mapping[str, Any] | None=None) -> bool:
		eff_key = str(turn_key or (turn_state.get('key') if isinstance(turn_state, Mapping) else '') or '').strip()
		return cls.__is_fatigued_state_dict(turn_state, turn) or cls.__is_fatigued_sidecars(root, eff_key)
	# 2026-12-10 "Fix pure-triage boundary regressions F-5 and F-6 blocking #657 at HARD_MAX_ROUNDS": https://github.com/dmitry-ai/harness/issues/659
	# @used-by :meth:`TriageIssuePolicy.has_solution_or_plan_body()`
	@classmethod
	def is_solution_or_plan_heading(cls, title: str, *, level: int=3) -> bool:
		from Df.Harness.Arch.TriggerClassifier import TriggerClassifier
		tok = HeadingNumberingSpecification.parse_heading_token(title)
		rest = (tok or {}).get('rest', title)
		if TriggerClassifier.M_TITLE_RE.match(rest) or cls.__ARCH_TITLE_RE.search(rest) or (3 == level and cls.__is_slot_token(tok)):
			r = True
		elif cls.__HYP_TITLE_RE.match(rest):
			r = False
		else:
			r = bool(cls.__SOL_TITLE_RE.search(rest))
		return r
	# @used-by :meth:`Df.Harness.Arch.RegressionGenealogySpecification.RegressionGenealogySpecification.__parse_open_defect_file()`
	# @used-by :meth:`TriageIssuePolicy.deferred_design_mode()`
	# @used-by :meth:`test_paradigm_invariants_and_contract_locks.ParadigmInvariantsAndContractLocksTests.test_04_executable_contract_locks_roundtrip_subtasks_1_to_4()`
	# @used-by :meth:`test_triage_split_and_regression_genealogy.TriageSplitAndRegressionGenealogyTests.test_01_triage_policy_canonical_markers_upgrade_and_live_sidecar_fatigue()`
	@classmethod
	def is_triage_only_record(cls, record: Mapping[str, Any] | None) -> bool:
		return cls.__is_mode_record(record, 'triage_only', cls.__STATUS_TRIAGE_RE)
	# @used-by :meth:`Df.Harness.Grounding.MixedTurnProblemSchema.MixedTurnProblemSchema.__is_triage_declared()`
	# @used-by :meth:`TriageIssuePolicy.__is_pure_triage_h2_block()`
	# @used-by :meth:`TriageIssuePolicy.deferred_design_lint_error()`
	# @used-by :meth:`test_readonly_triage_and_blocked_tier0_arch.ReadOnlyTriageAndBlockedTier0ArchTests.test_08_trailing_blank_lines_and_commonmark_tilde_four_backtick_fences()`
	# @used-by :meth:`test_triage_split_and_regression_genealogy.TriageSplitAndRegressionGenealogyTests.test_01_triage_policy_canonical_markers_upgrade_and_live_sidecar_fatigue()`
	@classmethod
	def is_triage_only_text(cls, text: str | None) -> bool:
		return cls.__is_mode_text(text, 'triage_only', cls.__STATUS_TRIAGE_RE)
	# 2026-12-08 "Implement ReadOnlyTurnSpecification and design_draft turn telemetry": https://github.com/dmitry-ai/harness/issues/610
	# @used-by :meth:`Df.Harness.Issue.EvidenceWorkspace.EvidenceWorkspace.__update_turn_entry()`
	@classmethod
	def resolve_turn_issue_mode(cls, record: Mapping[str, Any] | None, prev: Mapping[str, Any] | None=None) -> str | None:
		if isinstance(record, Mapping) and 'issue' == record.get('kind'):
			r = cls.deferred_design_mode(record)
		else:
			raw = prev.get('mode') if isinstance(prev, Mapping) else None
			r = str(raw).strip().lower() if isinstance(raw, str) and raw.strip() else None
		return r
	# @used-by :meth:`Df.Harness.Arch.Evaluator.Evaluator.__active_proposal_text()`
	# @used-by :meth:`Df.Harness.Arch.TriggerClassifier.TriggerClassifier.classify_markdown()`
	# @used-by :meth:`test_heading_numbering.HeadingNumberingTests.test_05_arch_grounding_cli_review_workflow_consumer_roundtrip()`
	# @used-by :meth:`test_readonly_triage_and_blocked_tier0_arch.ReadOnlyTriageAndBlockedTier0ArchTests.test_05_localized_m_and_h4_solution_headings_preserve_triage_boundary()`
	# @used-by :meth:`test_readonly_triage_and_blocked_tier0_arch.ReadOnlyTriageAndBlockedTier0ArchTests.test_06_triage_h3_domain_titles_and_h4_hypotheses_avoid_false_positive_conflicts()`
	# @used-by :meth:`test_readonly_triage_and_blocked_tier0_arch.ReadOnlyTriageAndBlockedTier0ArchTests.test_07_compound_h3_list_m_proposals_and_tilde_fence_roundtrip_parity()`
	# @used-by :meth:`test_readonly_triage_and_blocked_tier0_arch.ReadOnlyTriageAndBlockedTier0ArchTests.test_08_trailing_blank_lines_and_commonmark_tilde_four_backtick_fences()`
	@classmethod
	def strip_triage_only_problem_blocks(cls, text: str | None) -> str:
		raw = text or ''
		return '\n'.join(cls.__strip_lines(raw)) if 'triage_only' in raw.lower() else raw
	# 2026-12-08 "Implement ReadOnlyTurnSpecification and design_draft turn telemetry": https://github.com/dmitry-ai/harness/issues/610
	# @used-by :meth:`Df.Harness.Meta.Builders.Builders.__resolve_multi_issue_mode()`
	@classmethod
	def validate_problem_mode(cls, clean_url: str | None, canon_root: Path | None, state_obj: Mapping[str, Any] | None, *, mode: str | None=None, conversation_id: str | None=None, env: Mapping[str, str] | None=None) -> dict[str, Any]:
		from Df.Harness.Arch.ReadOnlyTurnSpecification import ReadOnlyTurnSpecification
		from Df.Harness.lib.issue_turn import dfh_issue_evidence_files, dfh_load_issue_record
		from Df.Harness.lib.shell import dfh_parse_issue_url
		allow_triage = cls.is_fatigued_turn(canon_root, state_obj)
		allow_draft = ReadOnlyTurnSpecification.is_zero_code_writes_turn(canon_root, None, state_obj, conversation_id=conversation_id, env=env)
		req_mode = str(mode or '').strip().lower() or None
		parsed = dfh_parse_issue_url(clean_url) if clean_url else None
		iss_mode = cls.deferred_design_mode(dfh_load_issue_record(dfh_issue_evidence_files(canon_root, parsed[0], parsed[1]))) if None is not parsed else None
		eff_mode = req_mode if req_mode in ('triage_only', 'design_draft') else iss_mode
		err = cls.deferred_design_evidence_error(eff_mode, clean_url or '', allow_triage_only=allow_triage, allow_design_draft=allow_draft)
		if None is not err:
			raise ValueError(err)
		return {'allow_triage_only': allow_triage, 'allow_design_draft': allow_draft, 'mode': eff_mode}
