# 2026-11-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import Any
from Df.Harness.Arch.Enforcement import Enforcement
# 2026-12-02 "Implement ResponseUnitDigestSpecification for granular response receipt caching": https://github.com/dmitry-ai/harness/issues/514
from Df.Harness.Arch.ResponseUnitDigestSpecification import ResponseUnitDigestSpecification
from Df.Harness.Arch.SpecValidator import SpecValidator
from Df.Harness.Arch.TriggerClassifier import TriggerClassifier
# 2026-11-27 "Reorganize Harness scripts into single-class Mage2Pro modules": https://github.com/dmitry-ai/harness/issues/338
class Evaluator:
	# 2026-12-28
	# "Implement AuditReportReceiptLedger proxy for informational audit reports":
	# https://github.com/dmitry-ai/harness/issues/1159
	__NON_AUDIT_REASONS = frozenset({'explicit_architecture_change_flag', 'method_proposal_with_software_components', 'structural_parent_issue_proposal'})
	# 2026-12-01 "Scope open arch-auditor findings to owning conversation and targets": https://github.com/dmitry-ai/harness/issues/419
	# 2026-12-08 "Implement ReadOnlyTurnSpecification and design_draft turn telemetry": https://github.com/dmitry-ai/harness/issues/610
	# @used-by :func:`agent_tools.arch.evaluator.evaluate_response_architecture()`
	# @used-by :meth:`Df.Harness.Grounding.Doc5ReplayAuditor.Doc5ReplayAuditor.__run_contrast_checks()`
	# @used-by :meth:`Evaluator.check_runner()`
	# @used-by tests/101–120/110.py
	# @used-by tests/101–120/110.py::T110::t1
	# @used-by tests/101–120/110.py::T110::t2
	# @used-by tests/101–120/110.py::T110::t3
	# @used-by tests/101–120/110.py::T110::t4
	# @used-by tests/101–120/110.py::T110::t5
	# @used-by tests/101–120/110.py::T110::t7
	# @used-by tests/101–120/110.py::T110::t8
	def evaluate_response(self, root: Path | None, turn: dict[str, Any] | None, response: str | None, *, blocked_report: bool=False, conversation_id: str | None=None, turn_state: dict[str, Any] | None=None) -> dict[str, Any]:
		text = response or ''
		# 2026-12-02 "Scope TriggerClassifier and TurnAuditor to workspace repos and guard RepoLinkResolver OSError": https://github.com/dmitry-ai/harness/issues/443
		ws_root = Path(root).resolve() if None is not root else None
		trig = TriggerClassifier.classify_markdown(text, is_issue=False, is_parent_issue=False, workspace_root=ws_root)
		# 2026-12-10 "Fix pure-triage boundary regressions F-5 and F-6 blocking #657 at HARD_MAX_ROUNDS": https://github.com/dmitry-ai/harness/issues/659
		patterns, violations = Evaluator.__evaluate_active_response(root, ws_root, turn, turn_state, text, trig, conversation_id, blocked_report=blocked_report)
		return {'verified': not violations, 'triggered': bool(trig['triggered']), 'significant': False if blocked_report else bool(trig['significant']), 'reasons': list(trig['reasons']), 'patterns': patterns, 'violations': violations}
	# 2026-12-14 "Implement acyclic Arch proxy enforcement for read-only paradigm invariants and contrast replay": https://github.com/dmitry-ai/harness/issues/724
	# @used-by :meth:`Evaluator.__evaluate_paradigm_invariants()`
	@staticmethod
	def __active_proposal_text(text: str) -> tuple[str, list[Any]]:
		from Df.Harness.Arch.TriageIssuePolicy import TriageIssuePolicy
		from Df.Harness.Grounding.HeadingNumberingSpecification import HeadingNumberingSpecification
		from Df.Harness.Grounding.HeadingTreeParser import HeadingTreeParser
		from Df.Harness.Meta.HeaderRenderer import HeaderRenderer
		clean = TriageIssuePolicy.strip_triage_only_problem_blocks(HeaderRenderer.strip_leading(text or ''))
		roots = HeadingTreeParser(clean).parse()
		lines = clean.splitlines()
		preamble = '\n'.join(lines[:roots[0].line_no - 1]).strip() if roots else clean.strip()
		kept = [n for n in roots if not (1 == n.level and 1 == HeadingNumberingSpecification.classify_part_heading(n.title))]
		chunks = ([preamble] if preamble else []) + [f'{n.raw_line}\n{n.full_body}' for n in kept]
		return ('\n\n'.join(chunks), kept)
	# 2026-12-14 "Complete cross-repo arch Evaluator scoping and retire BoundWorkspaceResolver": https://github.com/dmitry-ai/harness/issues/725
	# @used-by :meth:`Evaluator.__turn_state_touched_paths()`
	# @used-by :meth:`Evaluator.__turn_touched_paths()`
	@staticmethod
	def __append_path_keys(out: list[str], raw: Any) -> None:
		items = raw.keys() if isinstance(raw, dict) else raw if isinstance(raw, (list, set, tuple)) else ()
		for it in items:
			Evaluator.__append_scope_path(out, it)
	# 2026-12-14 "Complete cross-repo arch Evaluator scoping and retire BoundWorkspaceResolver": https://github.com/dmitry-ai/harness/issues/725
	# @used-by :meth:`Evaluator.__append_path_keys()`
	# @used-by :meth:`Evaluator.__turn_state_touched_paths()`
	@staticmethod
	def __append_scope_path(out: list[str], raw: Any) -> None:
		s = str(raw or '').strip()
		if s:
			base = s.rsplit('::wt:', 1)[0].strip() if '::wt:' in s else s
			if base and base not in out:
				out.append(base)
	# 2026-12-14 "Implement acyclic Arch proxy enforcement for read-only paradigm invariants and contrast replay": https://github.com/dmitry-ai/harness/issues/724
	# @used-by :meth:`Evaluator.__evaluate_paradigm_invariants()`
	@staticmethod
	def __build_readonly_units(active_text: str, active_roots: list[Any], ws_root: Path | None) -> list[tuple[str, str]]:
		doc5_sols = Evaluator.__doc5_solution_blocks(active_roots)
		if None is not doc5_sols:
			r = [(sol, Evaluator.__scope_slice(sol)) for sol in doc5_sols]
		else:
			details = ResponseUnitDigestSpecification.extract_units(active_text, workspace_root=ws_root)['unit_details']
			chunks = [str(d.get('text') or '').removeprefix('ancestor_slice:') for d in details if 'completed_work' != d.get('section_origin')]
			r = [(active_text, Evaluator.__scope_slice('\n\n'.join(chunks)))]
		return r
	# 2026-12-28
	# "Implement AuditReportReceiptLedger proxy for informational audit reports":
	# https://github.com/dmitry-ai/harness/issues/1159
	# @used-by :meth:`Evaluator.__response_receipt_violations()`
	@staticmethod
	def __check_response_proxy(root_p: Path, response: str, trig: dict[str, Any], ctx: dict[str, Any]) -> tuple[bool, bool]:
		reasons = set(trig.get('reasons') or ())
		has_flag = 'explicit_architecture_change_flag' in reasons
		has_non_audit = bool(reasons & Evaluator.__NON_AUDIT_REASONS)
		spec = ResponseUnitDigestSpecification(response, roots=ctx['roots'], workspace_root=root_p)
		sat = spec.is_satisfied_by(ctx['index'], ctx['cid'], allow_design_proxy=not has_flag)
		if sat and has_non_audit and (not spec.last_has_proposal):
			sat = spec.is_satisfied_by(ctx['index'], ctx['cid'], allow_design_proxy=False)
		# 2026-12-31
		# "Exempt completed audited worktree summaries in Arch Evaluator":
		# https://github.com/dmitry-ai/harness/issues/1593
		return (sat, sat and (spec.last_audit_only or ((not has_non_audit) and (not spec.last_has_proposal))))
	# 2026-12-14 "Complete cross-repo arch Evaluator scoping and retire BoundWorkspaceResolver": https://github.com/dmitry-ai/harness/issues/725
	# @used-by :meth:`Evaluator.__response_receipt_violations()`
	@staticmethod
	def __collect_turn_index_paths(root_p: Path, turn: dict[str, Any] | None, turn_state: dict[str, Any] | None) -> list[Path]:
		from Df.Harness.Arch.RepoOwnerResolver import RepoOwnerResolver
		from Df.Harness.Arch.ReviewStorageRouter import ReviewStorageRouter
		in_tmp = RepoOwnerResolver.is_in_tempdir(root_p)
		extra_roots: list[Path] = []
		for raw_p in Evaluator.__turn_touched_paths(turn, turn_state):
			owner = Evaluator.__resolve_touched_owner(root_p, raw_p, in_tmp=in_tmp)
			if None is not owner and owner != root_p and owner not in extra_roots:
				extra_roots.append(owner)
		for url in Evaluator.__turn_mutated_issue_urls(root_p, turn, turn_state):
			try:
				store = ReviewStorageRouter.resolve_storage_root(root_p, None, kind='design', issue_url=url)
			except (OSError, ValueError):
				continue
			if store != root_p and store not in extra_roots:
				extra_roots.append(store)
		return Evaluator.__dedupe_index_paths((root_p, *extra_roots))
	# 2026-12-14 "Complete cross-repo arch Evaluator scoping and retire BoundWorkspaceResolver": https://github.com/dmitry-ai/harness/issues/725
	# @used-by :meth:`Evaluator.__collect_turn_index_paths()`
	@staticmethod
	def __dedupe_index_paths(roots: tuple[Path, ...]) -> list[Path]:
		from Df.Harness.lib.path_template import dfh_is_linked
		seen: set[str] = set()
		out: list[Path] = []
		for rt in roots:
			for idx_p in Enforcement.arch_index_paths(rt, None):
				if dfh_is_linked(idx_p):
					continue
				key = str(idx_p.resolve()).lower()
				if key not in seen:
					seen.add(key)
					out.append(idx_p)
		return out
	# 2026-12-14 "Implement acyclic Arch proxy enforcement for read-only paradigm invariants and contrast replay": https://github.com/dmitry-ai/harness/issues/724
	# @used-by :meth:`Evaluator.__build_readonly_units()`
	@staticmethod
	def __doc5_solution_blocks(active_roots: list[Any]) -> list[str] | None:
		from Df.Harness.Grounding.MixedTurnProblemSchema import MixedTurnProblemSchema
		from Df.Harness.Grounding.StandaloneProblemSchema import StandaloneProblemSchema
		if MixedTurnProblemSchema.has_mixed_sections(active_roots):
			blks = MixedTurnProblemSchema(active_roots).extract()['blocks']
			r: list[str] | None = [blk['slots'][5][1] for blk in blks if (not blk.get('is_triage_only')) and 5 in blk['slots']]
		elif StandaloneProblemSchema.has_any_problem_block(active_roots):
			blks = StandaloneProblemSchema(active_roots).extract()['blocks']
			r = [blk['sections'][4][1] for blk in blks if 4 in blk['sections']]
		else:
			r = None
		return r
	# 2026-12-08 "Implement ReadOnlyTurnSpecification and design_draft turn telemetry": https://github.com/dmitry-ai/harness/issues/610
	# 2026-12-10 "Fix pure-triage boundary regressions F-5 and F-6 blocking #657 at HARD_MAX_ROUNDS": https://github.com/dmitry-ai/harness/issues/659
	# 2026-12-14 "Implement acyclic Arch proxy enforcement for read-only paradigm invariants and contrast replay": https://github.com/dmitry-ai/harness/issues/724
	# @used-by :meth:`Evaluator.evaluate_response()`
	@staticmethod
	def __evaluate_active_response(root: Path | None, ws_root: Path | None, turn: dict[str, Any] | None, turn_state: dict[str, Any] | None, text: str, trig: dict[str, Any], conversation_id: str | None, *, blocked_report: bool=False) -> tuple[list[str], list[str]]:
		from Df.Harness.Arch.ReadOnlyTurnSpecification import ReadOnlyTurnSpecification
		is_ro = blocked_report or ReadOnlyTurnSpecification.is_readonly_turn(ws_root, turn, turn_state)
		# 2026-12-28
		# "Implement AuditReportReceiptLedger proxy for informational audit reports":
		# https://github.com/dmitry-ai/harness/issues/1159
		receipt_viols, audit_only = ([], False) if blocked_report else Evaluator.__response_receipt_violations(root, text, trig, conversation_id or Evaluator.context_conversation_id(turn, turn_state), skip_llm_receipt=is_ro, turn=turn, turn_state=turn_state)
		patterns, violations = Evaluator.__evaluate_tier0(text, trig, suppress_missing_spec=audit_only)
		if is_ro and (not blocked_report):
			violations.extend(Evaluator.__evaluate_paradigm_invariants(text, ws_root, trig))
		violations.extend(receipt_viols)
		return (patterns, violations)
	# 2026-12-14 "Implement acyclic Arch proxy enforcement for read-only paradigm invariants and contrast replay": https://github.com/dmitry-ai/harness/issues/724
	# @used-by :meth:`Evaluator.__evaluate_active_response()`
	@staticmethod
	def __evaluate_paradigm_invariants(text: str, ws_root: Path | None, trig: dict[str, Any]) -> list[str]:
		from Df.Harness.Arch.ParadigmInvariantSpecification import ParadigmInvariantSpecification
		active_text, active_roots = Evaluator.__active_proposal_text(text)
		viols: list[str] = []
		if active_text.strip():
			for unit_text, scope_text in Evaluator.__build_readonly_units(active_text, active_roots, ws_root):
				if trig['triggered'] or scope_text:
					parts = SpecValidator.extract_declared_participants(SpecValidator.extract_specs(scope_text)) if scope_text else []
					pinv = ParadigmInvariantSpecification.evaluate('design', unit_text, declared_participants=parts, workspace_root=ws_root, strict=None, scope_text=scope_text)
				else:
					pinv = ParadigmInvariantSpecification.evaluate('design', unit_text, workspace_root=ws_root, strict=False)
				viols.extend((f'ARCH-1 ({v})' for v in pinv['violations']))
		return viols
	# 2026-12-10 "Fix pure-triage boundary regressions F-5 and F-6 blocking #657 at HARD_MAX_ROUNDS": https://github.com/dmitry-ai/harness/issues/659
	# @used-by :meth:`Evaluator.__evaluate_active_response()`
	@staticmethod
	def __evaluate_tier0(text: str, trig: dict[str, Any], *, suppress_missing_spec: bool=False) -> tuple[list[str], list[str]]:
		violations, patterns = ([], [])
		if trig['triggered']:
			spec_res = SpecValidator().validate(text, require_full_fields=False)
			patterns = list(spec_res['patterns'])
			# 2026-12-28
			# "Implement AuditReportReceiptLedger proxy for informational audit reports":
			# https://github.com/dmitry-ai/harness/issues/1159
			violations.extend((f"ARCH-1 ({it['code']}): {it['message']}" for it in spec_res['issues'] if not (suppress_missing_spec and 'MISSING_ARCH_PATTERN_SPEC' == it['code'])))
			# 2026-12-07 "Implement triage split and zero-subprocess regression genealogy": https://github.com/dmitry-ai/harness/issues/579
			if trig.get('regression_escalated') and spec_res.get('idiom_exceptions') and (not patterns):
				violations.append('ARCH-1 (REGRESSION_IDIOM_BYPASS_FORBIDDEN): Module or sibling cluster has repeat defect regressions; idiom_exception alone is forbidden.')
		return (patterns, violations)
	# 2026-12-14 "Complete cross-repo arch Evaluator scoping and retire BoundWorkspaceResolver": https://github.com/dmitry-ai/harness/issues/725
	# @used-by :meth:`Evaluator.__collect_turn_index_paths()`
	@staticmethod
	def __resolve_touched_owner(root_p: Path, raw_p: str, *, in_tmp: bool) -> Path | None:
		from Df.Harness.Arch.RepoOwnerResolver import RepoOwnerResolver
		from Df.Harness.lib.path_template import dfh_is_linked
		r: Path | None = None
		try:
			cand = Path(raw_p) if Path(raw_p).is_absolute() else (root_p / raw_p)
			if (not dfh_is_linked(cand)) and ((not in_tmp) or RepoOwnerResolver.is_in_tempdir(cand)):
				owner = RepoOwnerResolver.resolve_repo_owner(cand, allow_registry_scan=False, standalone_fallback=False)
				if None is owner and (not cand.resolve().is_relative_to(root_p)):
					owner = RepoOwnerResolver.resolve_repo_owner(cand, allow_registry_scan=True, standalone_fallback=False)
				if None is not owner and ((not in_tmp) or RepoOwnerResolver.is_in_tempdir(owner)):
					r = owner
		except (OSError, ValueError):
			r = None
		return r
	# 2026-12-01 "Implement FindingScopeSpec and conversation-scoped open_findings enforcement": https://github.com/dmitry-ai/harness/issues/459
	# 2026-12-01 "Scope open arch-auditor findings to owning conversation and targets": https://github.com/dmitry-ai/harness/issues/419
	# 2026-12-02 "Implement ResponseUnitDigestSpecification for granular response receipt caching": https://github.com/dmitry-ai/harness/issues/514
	# 2026-12-08 "Implement ReadOnlyTurnSpecification and design_draft turn telemetry": https://github.com/dmitry-ai/harness/issues/610
	# 2026-12-14 "Complete cross-repo arch Evaluator scoping and retire BoundWorkspaceResolver": https://github.com/dmitry-ai/harness/issues/725
	# @used-by :meth:`Evaluator.__evaluate_active_response()`
	@staticmethod
	def __response_receipt_violations(root: Path | None, response: str, trig: dict[str, Any], conversation_id: str | None, *, skip_llm_receipt: bool=False, turn: dict[str, Any] | None=None, turn_state: dict[str, Any] | None=None) -> tuple[list[str], bool]:
		r: list[str] = []
		audit_only = False
		if None is not root:
			root_p = Path(root).resolve()
			idx_paths = Evaluator.__collect_turn_index_paths(root_p, turn, turn_state)
			index, roots = Enforcement.load_merged_index(idx_paths)
			for item in Enforcement.blocking_findings(index, conversation_id=conversation_id):
				fid, sev, desc = (item.get('id'), item.get('severity'), item.get('description'))
				r.append(f'ARCH-2 (OPEN_ARCH_FINDING): Open arch-auditor finding {fid} ({sev}): {desc}')
			# 2026-12-28
			# "Implement AuditReportReceiptLedger proxy for informational audit reports":
			# https://github.com/dmitry-ai/harness/issues/1159
			if (bool(trig['significant']) or bool(trig['triggered'])) and (not skip_llm_receipt) and Enforcement.is_arch_governed(root_p, None, {}, idx_paths):
				sat, only_aud = Evaluator.__check_response_proxy(root_p, response, trig, {'cid': conversation_id, 'index': index, 'roots': roots})
				audit_only = only_aud and (not r)
				if bool(trig['significant']) and (not sat):
					r.append('ARCH-2 (MISSING_ARCH_AUDIT_RECEIPT): Significant architectural response requires an approved arch-auditor receipt matching response_sha256; run arch-prepare --kind response, invoke arch-auditor, and record with arch-record-review.')
		return (r, audit_only)
	# 2026-12-14 "Implement acyclic Arch proxy enforcement for read-only paradigm invariants and contrast replay": https://github.com/dmitry-ai/harness/issues/724
	# @used-by :meth:`Evaluator.__build_readonly_units()`
	@staticmethod
	def __scope_slice(raw_text: str) -> str:
		from Df.Harness.lib.grounding_md import dfh_strip_aux_subsections
		stripped = dfh_strip_aux_subsections(raw_text) if raw_text else ''
		return SpecValidator.selected_spec_markdown(stripped) if stripped else ''
	# 2026-12-14 "Complete cross-repo arch Evaluator scoping and retire BoundWorkspaceResolver": https://github.com/dmitry-ai/harness/issues/725
	# @used-by :meth:`Evaluator.__collect_turn_index_paths()`
	@staticmethod
	def __turn_mutated_issue_urls(root_p: Path, turn: dict[str, Any] | None, turn_state: dict[str, Any] | None) -> list[str]:
		t_obj = turn if isinstance(turn, dict) else {}
		ts_obj = turn_state if isinstance(turn_state, dict) else None
		has_gh = bool((ts_obj or {}).get('github_issues'))
		has_act = bool(t_obj.get('issue_actions'))
		out: list[str] = []
		if has_gh or has_act:
			from Df.Harness.Issue.CompetingTurnChecker import CompetingTurnChecker
			from Df.Harness.Issue.TurnAuditor import TurnAuditor
			ts_cid = str((ts_obj or {}).get('conversation_id') or '').strip()
			merged = TurnAuditor.collect_turn_issues(t_obj, ts_obj, has_competing_open_turns=CompetingTurnChecker(root_p, ts_cid).has_competing() if has_gh else False)
			out = [u for u, info in merged.items() if {'create', 'edit'} & {str(a).strip().lower() for a in (info.get('actions') or ())}]
		return out
	# 2026-12-14 "Complete cross-repo arch Evaluator scoping and retire BoundWorkspaceResolver": https://github.com/dmitry-ai/harness/issues/725
	# @used-by :meth:`Evaluator.__turn_touched_paths()`
	@staticmethod
	def __turn_state_touched_paths(out: list[str], turn_state: dict[str, Any]) -> None:
		lc = turn_state.get('code_lifecycle_check')
		if isinstance(lc, dict):
			Evaluator.__append_path_keys(out, lc.get('touched_repos'))
		ifc = turn_state.get('issue_first_check')
		if isinstance(ifc, dict) and isinstance(ifc.get('repos'), dict):
			for entry in ifc['repos'].values():
				if isinstance(entry, dict):
					Evaluator.__append_scope_path(out, entry.get('repo_root'))
		tdd = turn_state.get('tdd_check')
		if isinstance(tdd, dict):
			Evaluator.__append_path_keys(out, tdd.get('scopes'))
	# 2026-12-14 "Complete cross-repo arch Evaluator scoping and retire BoundWorkspaceResolver": https://github.com/dmitry-ai/harness/issues/725
	# @used-by :meth:`Evaluator.__collect_turn_index_paths()`
	@staticmethod
	def __turn_touched_paths(turn: dict[str, Any] | None, turn_state: dict[str, Any] | None) -> list[str]:
		out: list[str] = []
		if isinstance(turn_state, dict):
			Evaluator.__turn_state_touched_paths(out, turn_state)
		if isinstance(turn, dict):
			Evaluator.__append_path_keys(out, turn.get('touched_files'))
			for ev in (turn.get('issue_first_events') or ()):
				if isinstance(ev, dict):
					Evaluator.__append_path_keys(out, (ev.get('repo_root'), ev.get('path')))
			for ev in (turn.get('tdd_events') or ()):
				if isinstance(ev, dict):
					Evaluator.__append_path_keys(out, (ev.get('scope'), ev.get('path'), ev.get('commit_scope'), ev.get('rebase_scope'), ev.get('cwd')))
		return out
	# 2026-12-01 "Scope open arch-auditor findings to owning conversation and targets": https://github.com/dmitry-ai/harness/issues/419
	# 2026-12-08 "Implement ReadOnlyTurnSpecification and design_draft turn telemetry": https://github.com/dmitry-ai/harness/issues/610
	# @used-by :func:`agent_tools.arch.evaluator.check_runner_architecture()`
	@staticmethod
	def check_runner(runner) -> None:
		chk = Evaluator().evaluate_response(runner.root, runner.turn, runner.response, blocked_report=bool(getattr(runner, 'blocked_report', False)), conversation_id=Evaluator.context_conversation_id(getattr(runner, 'native', None), getattr(runner, 'value', None)), turn_state=getattr(runner, 'value', None))
		runner.value['arch_audit_check'] = chk
		if not chk['verified']:
			runner._fail_gate('architecture', '; '.join(chk['violations']))
	# 2026-12-01 "Scope open arch-auditor findings to owning conversation and targets": https://github.com/dmitry-ai/harness/issues/419
	# @used-by :meth:`Df.Harness.Gate.AnswerChecksGate.AnswerChecksGate.__architecture_messages()`
	# @used-by :meth:`Evaluator.__evaluate_active_response()`
	# @used-by :meth:`Evaluator.check_runner()`
	@staticmethod
	def context_conversation_id(*sources: Any) -> str | None:
		return next((str(src['conversation_id']) for src in sources if isinstance(src, dict) and src.get('conversation_id')), None)
