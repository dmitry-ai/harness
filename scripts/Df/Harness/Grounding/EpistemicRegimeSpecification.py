# 2026-12-14 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any
from Df.Harness.lib.grounding_md import dfh_extract_aux_subsections, dfh_mask_fenced_lines, dfh_strip_aux_subsections
import re
# 2026-12-14 "Implement typed epistemic and Pareto candidate admissibility core": https://github.com/dmitry-ai/harness/issues/720
class EpistemicRegimeSpecification:
	__MIN_PROOF_LEN = 25
	__MIN_SWITCH_LEN = 25
	__MIN_WHY_LEN = 25
	__MIN_WINNING_LEN = 10
	__OPTIONS_REQ_RE = re.compile(r'(?i)(?:\b(?:\u0441\u0440\u0430\u0432\u043d\w*|\u043f\u0440\u0435\u0434\u043b\u043e\u0436\w*|\u0440\u0430\u0441\u0441\u043c\u043e\u0442\u0440\w*|\u043e\u0446\u0435\u043d\w*|\u043f\u043e\u043a\u0430\u0436\w*)\s+(?:\u043d\u0435\u0441\u043a\u043e\u043b\u044c\u043a\u043e\s+)?(?:\u0432\u0430\u0440\u0438\u0430\u043d\u0442\w*|\u0441\u043f\u043e\u0441\u043e\u0431\w*|\u0430\u043b\u044c\u0442\u0435\u0440\u043d\u0430\u0442\u0438\u0432\w*|\u043f\u043e\u0434\u0445\u043e\u0434\w*)|\b\u043a\u0430\u043a\u0438\u0435\s+\u0435\u0441\u0442\u044c\s+(?:\u0432\u0430\u0440\u0438\u0430\u043d\u0442\w*|\u0441\u043f\u043e\u0441\u043e\u0431\w*|\u0430\u043b\u044c\u0442\u0435\u0440\u043d\u0430\u0442\u0438\u0432\w*)|\b(?:compare|evaluate|propose|list|weigh)\s+(?:the\s+|multiple\s+|different\s+)?(?:options?|alternatives?|approaches?|trade-?offs?)\b|\bpros\s+and\s+cons\b)')
	__VIOLATED_INV_RE = re.compile(r'(?i)(?:violated\s+invariant|\u043d\u0430\u0440\u0443\u0448\u0435\u043d\u043d\u044b\u0439\s+\u0438\u043d\u0432\u0430\u0440\u0438\u0430\u043d\u0442|(?:violates?|\u043d\u0430\u0440\u0443\u0448\u0430\u0435\u0442)\s+`?(?:source_of_truth_boundary|external_spec_conformance|producer_consumer_roundtrip|liveness_no_self_lock|runtime_budget))')
	# @used-by :meth:`EpistemicRegimeSpecification.__evaluate_method_groups()`
	@staticmethod
	def __extract_paradigm_blocks(section_body: str) -> tuple[str, str]:
		sec_aux = dfh_extract_aux_subsections(section_body)
		mat = '\n'.join((txt for k, txt in sec_aux if 'paradigm_matrix' == k))
		inv = '\n'.join((txt for k, txt in sec_aux if 'system_invariants' == k))
		return (mat, inv)
	# @used-by :meth:`EpistemicRegimeSpecification.evaluate_methods()`
	@classmethod
	def __evaluate_method_groups(cls, items: list[dict[str, Any]], directives: dict[str, str], section_body: str, requests: Sequence[Any], turn_context: dict[str, Any] | None, context: str) -> tuple[list[str], list[str]]:
		errs, regimes = ([], [])
		mat, inv = cls.__extract_paradigm_blocks(section_body)
		is_scale, ask_opts = (cls.__is_paradigm_scale(items, turn_context), cls.__requests_ask_options(requests))
		groups = cls.__group_by_target_cause(items)
		ws_root = cls.__workspace_root(turn_context)
		for grp in groups:
			if 1 == len(grp):
				g_errs, reg = cls.__validate_single_method(grp[0], directives, mat, inv, is_scale=is_scale, ask_opts=ask_opts, ws_root=ws_root, context=context)
			else:
				g_errs, reg = (cls.__validate_pareto_group(grp, context), 'pareto_tradeoff')
			errs.extend(g_errs)
			regimes.append(reg)
		if 1 < len(groups):
			regimes = ['orthogonal_remediation_set', *regimes]
		return (errs, regimes)
	# @used-by :meth:`EpistemicRegimeSpecification.__evaluate_method_groups()`
	@staticmethod
	def __group_by_target_cause(items: list[dict[str, Any]]) -> list[list[dict[str, Any]]]:
		groups: dict[tuple[str, ...], list[dict[str, Any]]] = {}
		for it in items:
			groups.setdefault(tuple(sorted(it['target_causes'])), []).append(it)
		return list(groups.values())
	# @used-by :meth:`EpistemicRegimeSpecification.__evaluate_method_groups()`
	@classmethod
	def __is_paradigm_scale(cls, items: list[dict[str, Any]], turn_context: dict[str, Any] | None) -> bool:
		from Df.Harness.Arch.ParadigmInvariantSpecification import ParadigmInvariantSpecification
		from Df.Harness.Arch.SpecValidator import SpecValidator
		ws_root = cls.__workspace_root(turn_context)
		active_md = '\n\n'.join((dfh_strip_aux_subsections(it['body']) for it in items))
		sel_md = SpecValidator.selected_spec_markdown(active_md)
		return bool(ParadigmInvariantSpecification.is_required('design', sel_md, workspace_root=ws_root, strict=None)[0])
	# @used-by :meth:`EpistemicRegimeSpecification.__validate_dominant_paradigm()`
	@staticmethod
	def __normalize_h2_block(block: str, heading: str) -> str:
		lines = (block or '').strip().splitlines()
		if not lines:
			r = ''
		else:
			body = lines[1:] if lines[0].lstrip().startswith('#') else lines
			r = '\n'.join((f'## {heading}', *body))
		return r
	# @used-by :meth:`EpistemicRegimeSpecification.__evaluate_method_groups()`
	@classmethod
	def __requests_ask_options(cls, requests: Sequence[Any]) -> bool:
		r = False
		for req in requests or ():
			raw = str(req.get('text') or req.get('content') or '') if isinstance(req, dict) else str(req or '')
			plain = '\n'.join((ln for _, ln, fenced in dfh_mask_fenced_lines(raw) if not fenced))
			if cls.__OPTIONS_REQ_RE.search(plain):
				r = True
				break
		return r
	# @used-by :meth:`EpistemicRegimeSpecification.__validate_single_method()`
	@classmethod
	def __validate_dominant_paradigm(cls, item: dict[str, Any], mat: str, inv: str, context: str) -> list[str]:
		from Df.Harness.Arch.ParadigmInvariantSpecification import ParadigmInvariantSpecification
		from Df.Harness.Arch.SpecValidator import SpecValidator
		errs: list[str] = []
		if 'selected' != item['status']:
			errs.append(f"DOC-3 (DOMINANT_PARADIGM_NOT_SELECTED): {context} dominant_paradigm method \"{item['label']}\" must have Status: selected")
		if not mat.strip():
			errs.append(f'DOC-3 (DOMINANT_PARADIGM_MISSING_MATRIX): {context} dominant_paradigm requires a Paradigm Matrix section with >= 3 orthogonal boundary classes')
		if not inv.strip():
			errs.append(f'DOC-3 (DOMINANT_PARADIGM_MISSING_INVARIANTS): {context} dominant_paradigm requires a System Invariants section covering all 5 canonical invariants')
		combined = '\n\n'.join((p for p in (cls.__normalize_h2_block(mat, 'Paradigm Matrix'), cls.__normalize_h2_block(inv, 'System Invariants')) if p))
		if combined:
			pinv = ParadigmInvariantSpecification.evaluate('design', combined, strict=True)
			errs.extend((f'DOC-3 (DOMINANT_PARADIGM): {v}' for v in pinv['violations']))
		if 2 > len(cls.__VIOLATED_INV_RE.findall(mat)):
			errs.append(f'DOC-3 (DOMINANT_PARADIGM_MISSING_FALSIFICATION): {context} Paradigm Matrix must falsify >= 2 alternatives with Violated Invariant')
		if not SpecValidator().validate(item['body'], require_full_fields=True)['valid']:
			errs.append(f"DOC-3 (DOMINANT_PARADIGM_MISSING_GOF): {context} method \"{item['label']}\" must carry full six-field ARCH-1 pattern or idiom_exception specification")
		return errs
	# @used-by :meth:`EpistemicRegimeSpecification.evaluate_hypotheses()`
	@staticmethod
	def __validate_open_uncertainty(items: list[dict[str, Any]], context: str) -> list[str]:
		errs: list[str] = []
		for it in items:
			if it['status'] not in ('hypothesis', 'unverified_check'):
				errs.append(f"DOC-2 (OPEN_UNCERTAINTY_STATUS_CONFLICT): {context} hypothesis \"{it['label']}\" mixes Status \"{it['status']}\" with open hypotheses")
			if not it['discriminating_check'].strip():
				errs.append(f"DOC-2 (OPEN_UNCERTAINTY_MISSING_DISCRIMINATING_CHECK): {context} hypothesis \"{it['label']}\" must state a Discriminating Check")
		return errs
	# @used-by :meth:`EpistemicRegimeSpecification.__evaluate_method_groups()`
	@classmethod
	def __validate_pareto_group(cls, grp: list[dict[str, Any]], context: str) -> list[str]:
		errs: list[str] = []
		seen_sw: set[str] = set()
		for it in grp:
			if None is not it['score_pct'] and 50.0 > it['score_pct']:
				errs.append(f"DOC-3 (PARETO_METHOD_SCORE_BELOW_50): {context} method \"{it['label']}\" scored {it['score_pct']:g}% (< 50% Pareto threshold)")
			if cls.__MIN_WINNING_LEN > len(it['winning_axis'].strip()):
				errs.append(f"DOC-3 (PARETO_METHOD_MISSING_WINNING_AXIS): {context} method \"{it['label']}\" must state a systemic Winning Axis (>= {cls.__MIN_WINNING_LEN} chars)")
			sw = ' '.join(it['switch_condition'].strip().split())
			if cls.__MIN_SWITCH_LEN > len(sw):
				errs.append(f"DOC-3 (PARETO_METHOD_MISSING_SWITCH_CONDITION): {context} method \"{it['label']}\" must state a Switch Condition (>= {cls.__MIN_SWITCH_LEN} chars)")
			elif sw.casefold() in seen_sw:
				errs.append(f"DOC-3 (PARETO_DUPLICATE_SWITCH_CONDITION): {context} method \"{it['label']}\" duplicates another method's Switch Condition")
			else:
				seen_sw.add(sw.casefold())
		return errs
	# @used-by :meth:`EpistemicRegimeSpecification.__validate_single_method()`
	@classmethod
	def __validate_single_canonical(cls, item: dict[str, Any], directives: dict[str, str], ws_root: Path | None, context: str) -> list[str]:
		errs: list[str] = []
		eff_mode = item['mode'] or directives.get('mode', '')
		why = (item['why_no_fork'] or directives.get('why_no_fork', '')).strip()
		if 'single_canonical_fix' != eff_mode:
			errs.append(f"DOC-3 (SINGLE_METHOD_MISSING_MODE): {context} single method \"{item['label']}\" must declare Mode: single_canonical_fix (or dominant_paradigm with Paradigm Matrix)")
		if 'selected' != item['status']:
			errs.append(f"DOC-3 (SINGLE_CANONICAL_FIX_NOT_SELECTED): {context} single method \"{item['label']}\" must have Status: selected")
		if cls.__MIN_WHY_LEN > len(why):
			errs.append(f"DOC-3 (SINGLE_CANONICAL_FIX_MISSING_WHY_NO_FORK): {context} single method \"{item['label']}\" must state Why No Fork (>= {cls.__MIN_WHY_LEN} chars)")
		from Df.Harness.Arch.SpecValidator import SpecValidator
		from Df.Harness.Arch.TriggerClassifier import TriggerClassifier
		trig = TriggerClassifier.classify_markdown(f"### {item['label']}\n{item['body']}", workspace_root=ws_root)
		if trig['significant'] and (not SpecValidator().validate(item['body'], require_full_fields=True)['valid']):
			errs.append(f"DOC-3 (SINGLE_CANONICAL_FIX_MISSING_GOF): {context} structural single_canonical_fix method \"{item['label']}\" must carry full six-field ARCH-1 pattern or idiom_exception specification")
		return errs
	# @used-by :meth:`EpistemicRegimeSpecification.__evaluate_method_groups()`
	@classmethod
	def __validate_single_method(cls, item: dict[str, Any], directives: dict[str, str], mat: str, inv: str, *, is_scale: bool, ask_opts: bool, ws_root: Path | None, context: str) -> tuple[list[str], str]:
		eff_mode = item['mode'] or directives.get('mode', '')
		handlers: dict[str, Callable[[], tuple[list[str], str]]] = {
			'dominant_paradigm': lambda: (cls.__validate_dominant_paradigm(item, mat, inv, context), 'dominant_paradigm'),
			'options_required': lambda: ([f'DOC-3 (OPTIONS_COMPARISON_REQUIRED): {context} user requested comparing options; evaluate >= 2 Pareto-viable methods'], 'pareto_tradeoff'),
			'single_canonical_fix': lambda: (cls.__validate_single_canonical(item, directives, ws_root, context), 'single_canonical_fix'),
		}
		is_dom = 'dominant_paradigm' == eff_mode or is_scale or ((not eff_mode) and bool(mat))
		key = 'dominant_paradigm' if is_dom else ('options_required' if ask_opts else 'single_canonical_fix')
		return handlers[key]()
	# @used-by :meth:`EpistemicRegimeSpecification.evaluate_hypotheses()`
	@classmethod
	def __validate_verified_cause(cls, items: list[dict[str, Any]], turn: dict[str, Any] | None, context: str) -> list[str]:
		errs: list[str] = []
		deleg = turn.get('delegation') if isinstance(turn, dict) else None
		if isinstance(deleg, dict) and 'primary_inspection_step_count' in deleg and 1 > int(deleg['primary_inspection_step_count'] or 0):
			errs.append(f'DOC-2 (VERIFIED_CAUSE_WITHOUT_PRIMARY_INSPECTION): {context} VERIFIED_CAUSE requires primary_inspection_step_count >= 1 in turn trace (got 0)')
		for it in items:
			if 'verified' != it['status']:
				errs.append(f"DOC-2 (SINGLE_HYPOTHESIS_MUST_BE_VERIFIED): {context} single hypothesis \"{it['label']}\" requires Status: verified (or at least 2 competing hypotheses)")
			if None is not it['score_pct'] and 85.0 > it['score_pct']:
				errs.append(f"DOC-2 (VERIFIED_CAUSE_SCORE_BELOW_85): {context} verified hypothesis \"{it['label']}\" requires >= 85% (got {it['score_pct']:g}%)")
			if not it['has_verbatim']:
				errs.append(f"DOC-2 (VERIFIED_CAUSE_MISSING_VERBATIM): {context} verified hypothesis \"{it['label']}\" must cite verbatim diagnostic evidence")
			if cls.__MIN_PROOF_LEN > len(it['proof'].strip()):
				errs.append(f"DOC-2 (VERIFIED_CAUSE_MISSING_PROOF): {context} verified hypothesis \"{it['label']}\" must provide Proof (>= {cls.__MIN_PROOF_LEN} chars)")
		return errs
	# @used-by :meth:`EpistemicRegimeSpecification.__evaluate_method_groups()`
	# @used-by :meth:`EpistemicRegimeSpecification.__is_paradigm_scale()`
	@staticmethod
	def __workspace_root(turn_context: dict[str, Any] | None) -> Path | None:
		tc = turn_context if isinstance(turn_context, dict) else {}
		raw_root = tc.get('root')
		return Path(raw_root).resolve() if None is not raw_root and str(raw_root).strip() else None
	# @used-by :meth:`Df.Harness.Aspect.Providers.HeadingTreeProvider.HeadingTreeProvider.block_hyp_regime()`
	# @used-by :meth:`Df.Harness.Aspect.Providers.HeadingTreeProvider.HeadingTreeProvider.eval_causes()`
	# @used-by :meth:`Df.Harness.Grounding.DfAnalysisValidator.DfAnalysisValidator.__check_causes()`
	@classmethod
	def evaluate_hypotheses(cls, items: list[dict[str, Any]], *, directives: dict[str, str], issue: Any, allow_clean: bool, turn: dict[str, Any] | None, context: str) -> tuple[list[str], str]:
		is_clean = 'verified_clean' == directives.get('status')
		handlers: dict[str, Callable[[], tuple[list[str], str]]] = {
			'clean_nonnull': lambda: ([f'DOC-2 (VERIFIED_CLEAN_REQUIRES_NULL_ISSUE): {context} Status: verified_clean is permitted only on DOC-5 tracks with "Issue": null'], 'verified_clean'),
			'clean_with_hyps': lambda: ([f'DOC-2 (VERIFIED_CLEAN_FORBIDS_ACTIVE_HYPOTHESES): {context} Status: verified_clean requires 0 active H-* hypotheses (found {len(items)})'], 'verified_clean'),
			'empty': lambda: ([f'DOC-2 / df-analysis: {context} must evaluate at least one verified cause or >= 2 open hypotheses (found 0)'], 'empty'),
			'open_uncertainty': lambda: (cls.__validate_open_uncertainty(items, context), 'open_uncertainty'),
			'verified_cause': lambda: (cls.__validate_verified_cause(items, turn, context), 'verified_cause'),
			'verified_clean': lambda: ([], 'verified_clean'),
		}
		if is_clean:
			key = 'clean_nonnull' if (not allow_clean) or None is not issue else ('clean_with_hyps' if items else 'verified_clean')
		elif not items:
			key = 'empty'
		else:
			key = 'verified_cause' if 1 == len(items) or all(('verified' == it['status'] for it in items)) else 'open_uncertainty'
		return handlers[key]()
	# @used-by :meth:`Df.Harness.Aspect.Checks.Doc3MethodsCheck.Doc3MethodsCheck.__eval_methods()`
	# @used-by :meth:`Df.Harness.Grounding.DfAnalysisValidator.DfAnalysisValidator.__check_methods()`
	@classmethod
	def evaluate_methods(cls, items: list[dict[str, Any]], *, directives: dict[str, str], issue: Any, allow_clean: bool, hyp_clean: bool, has_active_hyps: bool, section_body: str, requests: Sequence[Any], turn_context: dict[str, Any] | None, context: str) -> tuple[list[str], list[str]]:
		is_clean = 'no_remediation_required' == directives.get('mode')
		if is_clean and ((not allow_clean) or None is not issue):
			r: tuple[list[str], list[str]] = ([f'DOC-3 (NO_REMEDIATION_REQUIRES_NULL_ISSUE): {context} Mode: no_remediation_required is permitted only on DOC-5 tracks with "Issue": null'], ['verified_clean'])
		elif is_clean and (has_active_hyps or (not hyp_clean)):
			r = ([f'DOC-3 (NO_REMEDIATION_REQUIRES_VERIFIED_CLEAN): {context} Mode: no_remediation_required requires Root Cause Analysis to be verified_clean with 0 active H-* causes'], ['verified_clean'])
		elif is_clean and 1 < len(items):
			r = ([f'DOC-3 (NO_REMEDIATION_TOO_MANY_METHODS): {context} Mode: no_remediation_required permits at most 1 optional Status: preventive method (found {len(items)})'], ['verified_clean'])
		elif is_clean:
			r = ([], ['verified_clean'])
		elif not items:
			r = ([f'DOC-3 / df-analysis: {context} must evaluate at least one admissible solution method (found 0)'], ['empty'])
		else:
			r = cls.__evaluate_method_groups(items, directives, section_body, requests, turn_context, context)
		return r