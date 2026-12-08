# 2026-12-07 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-07 "Implement triage split and zero-subprocess regression genealogy": https://github.com/dmitry-ai/harness/issues/579
from __future__ import annotations
from collections.abc import Mapping
from pathlib import Path
from typing import Any
from Df.Harness.Grounding.HeadingNumberingSpecification import HeadingNumberingSpecification
from Df.Harness.lib.hook_runtime_ops import AUX_TURN_SUFFIXES
from Df.Harness.lib.path_resolve import dfh_project_paths
import json
import os
import re
class TriageIssuePolicy:
	FATIGUE_TOOL_STEP_THRESHOLD = 80
	__ARCH_SPEC_HEAD_RE = re.compile(r'(?im)^#{1,4}\s+[^\n]*\barchitecture\s*\(\s*software\s+design\s+patterns\s*\)')
	__ATX_RE = re.compile(r'^(#{1,6})\s+(.*)$')
	__FENCE_RE = re.compile(r'```[\s\S]*?```')
	__JSON_FENCE_RE = re.compile(r'```json[ \t]*\r?\n([\s\S]*?)\r?\n```')
	__SAFE_KEY_RE = re.compile(r'[^A-Za-z0-9_.-]+')
	# 2026-12-07 "Implement HeadingNumberingSpecification with CommonMark parser fixes and consumer parity": https://github.com/dmitry-ai/harness/issues/585
	__SOL_TITLE_RE = re.compile(r'(?i)(?:\u0441\u043f\u043e\u0441\u043e\u0431|\u043c\u0435\u0442\u043e\u0434|\u0443\u0441\u0442\u0440\u0430\u043d\u0435\u043d|solution|remediation|\u043f\u043b\u0430\u043d|\bplan\b|\bM-\d+\b|architecture|\u0430\u0440\u0445\u0438\u0442\u0435\u043a\u0442\u0443\u0440)')
	__STATUS_DESIGN_DRAFT_RE = re.compile(r'(?im)^(?:\s*(?:[-*+]\s+)?)?(?:\*\*|__)?status(?:\*\*|__)?\s*:\s*(?:\*\*|__|`)?design_draft(?:\*\*|__|`)?(?:\s|$)')
	__STATUS_TRIAGE_RE = re.compile(r'(?im)^(?:\s*(?:[-*+]\s+)?)?(?:\*\*|__)?status(?:\*\*|__)?\s*:\s*(?:\*\*|__|`)?triage_only(?:\*\*|__|`)?(?:\s|$)')
	# @used-by :meth:`TriageIssuePolicy.__strip_lines()`
	@classmethod
	def __find_h2_block_end(cls, lines: list[str], start: int) -> int:
		in_fence, pos = (False, start)
		while len(lines) > pos:
			st = lines[pos].strip()
			if st.startswith('```'):
				in_fence = not in_fence
			elif not in_fence:
				m = cls.__ATX_RE.match(st)
				if None is not m and 2 >= len(m.group(1)):
					break
			pos += 1
		return pos
	# 2026-12-08 "Implement ReadOnlyTurnSpecification and design_draft turn telemetry": https://github.com/dmitry-ai/harness/issues/610
	# @used-by :meth:`TriageIssuePolicy.is_design_draft_text()`
	# @used-by :meth:`TriageIssuePolicy.is_triage_only_text()`
	@classmethod
	def __has_fenced_mode(cls, text: str, expected: str) -> bool:
		r = False
		for m in cls.__JSON_FENCE_RE.finditer(text or ''):
			try:
				obj = json.loads(m.group(1))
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
	# 2026-12-07 "Implement HeadingNumberingSpecification with CommonMark parser fixes and consumer parity": https://github.com/dmitry-ai/harness/issues/585
	# @used-by :meth:`TriageIssuePolicy.__is_pure_triage_h2_block()`
	@classmethod
	def __is_sol_or_plan_heading(cls, title: str) -> bool:
		tok = HeadingNumberingSpecification.parse_heading_token(title)
		is_slot = None is not tok and 'arabic' == tok['family'] and len(tok['nums']) in (2, 3) and tok['nums'][-1] in (5, 6)
		rest = tok['rest'] if None is not tok else title
		return is_slot or bool(cls.__SOL_TITLE_RE.search(rest))
	# @used-by :meth:`TriageIssuePolicy.__strip_lines()`
	@classmethod
	def __is_pure_triage_h2_block(cls, lines: list[str]) -> bool:
		block = '\n'.join(lines)
		if not cls.is_triage_only_text(block):
			r = False
		else:
			in_fence, has_sol = (False, False)
			for ln in lines[1:]:
				if ln.strip().startswith('```'):
					in_fence = not in_fence
				elif not in_fence:
					m = cls.__ATX_RE.match(ln.strip())
					if None is not m and 3 <= len(m.group(1)) and cls.__is_sol_or_plan_heading(m.group(2).strip()):
						has_sol = True
						break
			r = not has_sol
		return r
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
	# @used-by :meth:`TriageIssuePolicy.strip_triage_only_problem_blocks()`
	@classmethod
	def __strip_lines(cls, lines: list[str]) -> list[str]:
		keep, in_p2, in_fence, idx = ([], False, False, 0)
		while len(lines) > idx:
			ln = lines[idx]
			if ln.strip().startswith('```'):
				in_fence = not in_fence
			m = None if in_fence else cls.__ATX_RE.match(ln.strip())
			if None is not m and 1 == len(m.group(1)):
				in_p2 = 2 == HeadingNumberingSpecification.classify_part_heading(m.group(2).strip())
			if in_p2 and None is not m and 2 == len(m.group(1)):
				end = cls.__find_h2_block_end(lines, idx + 1)
				if not cls.__is_pure_triage_h2_block(lines[idx:end]):
					keep.extend(lines[idx:end])
				idx = end
			else:
				keep.append(ln)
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
	# @used-by :meth:`Df.Harness.Grounding.ProblemIssueSpecification.ProblemIssueSpecification.__check_evidence()`
	# @used-by :meth:`Df.Harness.Issue.IssueFirstEvaluator.IssueFirstEvaluator.__parse_evidence_file()`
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
	# @used-by :meth:`TriageIssuePolicy.is_design_draft_record()`
	# @used-by :meth:`TriageIssuePolicy.is_design_draft_text()`
	# @used-by :meth:`TriageIssuePolicy.is_triage_only_record()`
	# @used-by :meth:`TriageIssuePolicy.is_triage_only_text()`
	@classmethod
	def has_architecture_section(cls, text: str | None) -> bool:
		clean = cls.__FENCE_RE.sub('', text or '')
		return bool(cls.__ARCH_SPEC_HEAD_RE.search(clean))
	# 2026-12-08 "Implement ReadOnlyTurnSpecification and design_draft turn telemetry": https://github.com/dmitry-ai/harness/issues/610
	# @used-by :meth:`Df.Harness.Issue.IssueFirstInheritor.IssueFirstInheritor.__is_verified_open_parent()`
	@classmethod
	def is_deferred_design_record(cls, record: Mapping[str, Any] | None) -> bool:
		return None is not cls.deferred_design_mode(record)
	# 2026-12-08 "Implement ReadOnlyTurnSpecification and design_draft turn telemetry": https://github.com/dmitry-ai/harness/issues/610
	# @used-by :meth:`TriageIssuePolicy.deferred_design_mode()`
	@classmethod
	def is_design_draft_record(cls, record: Mapping[str, Any] | None) -> bool:
		if not isinstance(record, Mapping):
			r = False
		else:
			iss = record.get('issue') if isinstance(record.get('issue'), Mapping) else record
			body = str(iss.get('body') or '')
			if cls.has_architecture_section(body):
				r = False
			else:
				mode_val = str(iss.get('mode') or iss.get('Mode') or record.get('mode') or record.get('Mode') or '').strip().lower()
				r = 'design_draft' == mode_val or cls.is_design_draft_text(body)
		return r
	# 2026-12-08 "Implement ReadOnlyTurnSpecification and design_draft turn telemetry": https://github.com/dmitry-ai/harness/issues/610
	# @used-by :meth:`Df.Harness.Issue.Linter.Linter.__skip_m_subtask_bundle()`
	# @used-by :meth:`TriageIssuePolicy.deferred_design_lint_error()`
	# @used-by :meth:`TriageIssuePolicy.is_design_draft_record()`
	# @used-by :meth:`test_arch_readonly_and_design_draft.ArchReadOnlyAndDesignDraftTests.test_04_design_draft_linter_proxy_evidence_and_issue_locks()`
	@classmethod
	def is_design_draft_text(cls, text: str | None) -> bool:
		raw = text or ''
		if 'design_draft' not in raw.lower() or cls.has_architecture_section(raw):
			r = False
		else:
			clean = cls.__FENCE_RE.sub('', raw)
			r = bool(cls.__STATUS_DESIGN_DRAFT_RE.search(clean)) or cls.__has_fenced_mode(raw, 'design_draft')
		return r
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
	# @used-by :meth:`Df.Harness.Grounding.DfAnalysisValidator.DfAnalysisValidator.__allow_triage_only()`
	# @used-by :meth:`TriageIssuePolicy.is_fatigued_for_workspace()`
	# @used-by :meth:`TriageIssuePolicy.validate_problem_mode()`
	# @used-by :meth:`test_triage_split_and_regression_genealogy.TriageSplitAndRegressionGenealogyTests.test_01_triage_policy_canonical_markers_upgrade_and_live_sidecar_fatigue()`
	@classmethod
	def is_fatigued_turn(cls, root: Path | str | None, turn_state: Mapping[str, Any] | None=None, *, turn_key: str | None=None, turn: Mapping[str, Any] | None=None) -> bool:
		eff_key = str(turn_key or (turn_state.get('key') if isinstance(turn_state, Mapping) else '') or '').strip()
		return cls.__is_fatigued_state_dict(turn_state, turn) or cls.__is_fatigued_sidecars(root, eff_key)
	# @used-by :meth:`Df.Harness.Arch.RegressionGenealogySpecification.RegressionGenealogySpecification.__parse_open_defect_file()`
	# @used-by :meth:`TriageIssuePolicy.deferred_design_mode()`
	# @used-by :meth:`test_paradigm_invariants_and_contract_locks.ParadigmInvariantsAndContractLocksTests.test_04_executable_contract_locks_roundtrip_subtasks_1_to_4()`
	# @used-by :meth:`test_triage_split_and_regression_genealogy.TriageSplitAndRegressionGenealogyTests.test_01_triage_policy_canonical_markers_upgrade_and_live_sidecar_fatigue()`
	@classmethod
	def is_triage_only_record(cls, record: Mapping[str, Any] | None) -> bool:
		if not isinstance(record, Mapping):
			r = False
		else:
			iss = record.get('issue') if isinstance(record.get('issue'), Mapping) else record
			body = str(iss.get('body') or '')
			if cls.has_architecture_section(body):
				r = False
			else:
				mode_val = str(iss.get('mode') or iss.get('Mode') or record.get('mode') or record.get('Mode') or '').strip().lower()
				r = 'triage_only' == mode_val or cls.is_triage_only_text(body)
		return r
	# @used-by :meth:`Df.Harness.Grounding.MixedTurnProblemSchema.MixedTurnProblemSchema.__required_slots()`
	# @used-by :meth:`TriageIssuePolicy.__is_pure_triage_h2_block()`
	# @used-by :meth:`TriageIssuePolicy.deferred_design_lint_error()`
	# @used-by :meth:`TriageIssuePolicy.is_triage_only_record()`
	# @used-by :meth:`test_triage_split_and_regression_genealogy.TriageSplitAndRegressionGenealogyTests.test_01_triage_policy_canonical_markers_upgrade_and_live_sidecar_fatigue()`
	@classmethod
	def is_triage_only_text(cls, text: str | None) -> bool:
		raw = text or ''
		if 'triage_only' not in raw.lower() or cls.has_architecture_section(raw):
			r = False
		else:
			clean = cls.__FENCE_RE.sub('', raw)
			r = bool(cls.__STATUS_TRIAGE_RE.search(clean)) or cls.__has_fenced_mode(raw, 'triage_only')
		return r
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
	# @used-by :meth:`Df.Harness.Arch.TriggerClassifier.TriggerClassifier.classify_markdown()`
	# @used-by :meth:`test_heading_numbering.HeadingNumberingTests.test_05_arch_grounding_cli_review_workflow_consumer_roundtrip()`
	@classmethod
	def strip_triage_only_problem_blocks(cls, text: str | None) -> str:
		raw = text or ''
		return '\n'.join(cls.__strip_lines(raw.splitlines())) if 'triage_only' in raw.lower() else raw
	# 2026-12-08 "Implement ReadOnlyTurnSpecification and design_draft turn telemetry": https://github.com/dmitry-ai/harness/issues/610
	# @used-by :meth:`Df.Harness.Meta.Builders.Builders.__validate_problem_issue()`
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
