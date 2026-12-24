# 2026-12-14 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Callable, Sequence
from typing import Any
from Df.Harness.lib.grounding_md import dfh_extract_aux_subsections, dfh_mask_fenced_lines
import re
# 2026-12-14 "Implement typed epistemic and Pareto candidate admissibility core": https://github.com/dmitry-ai/harness/issues/720
class CandidateAdmissibilitySpecification:
	__ALLOWED_HYP_STATUSES = frozenset({'hypothesis', 'unverified_check', 'verified'})
	__ALLOWED_MET_STATUSES = frozenset({'selected', 'viable'})
	__CONFESSION_RE = re.compile(r'(?i)(?:\u043f\u0440\u043e\u0442\u0438\u0432\u043e\u0440\u0435\u0447\u0438\u0442[^\n.]{0,40}(?:\u0442\u0440\u0435\u0431\u043e\u0432\u0430\u043d|\u043e\u0433\u0440\u0430\u043d\u0438\u0447\u0435\u043d|\u0437\u0430\u043f\u0440\u0435\u0442|\u0437\u0430\u043f\u0440\u043e\u0441)|\u0432\u043e\u043f\u0440\u0435\u043a\u0438\s+(?:\u0437\u0430\u043f\u0440\u043e\u0441|\u0437\u0430\u043f\u0440\u0435\u0442|\u0442\u0440\u0435\u0431\u043e\u0432\u0430\u043d|\u043e\u0433\u0440\u0430\u043d\u0438\u0447\u0435\u043d)|violates?\s+(?:user\s+)?(?:constraint|requirement|prohibition)|contradicts?\s+(?:user\s+)?(?:constraint|requirement|request))')
	__DECOY_PATTERNS = (
		('manual_workaround', re.compile(r'(?i)(?:\u0440\u0443\u0447\u043d\w+\s+(?:\u043a\u043e\u043d\u0442\u0440\u043e\u043b|\u043e\u0431\u0445\u043e\u0434|\u043f\u0440\u043e\u0432\u0435\u0440\u043a|\u0441\u043d\u044f\u0442\u0438\u0435)|\u043f\u0440\u043e\u0432\u0435\u0440\u044f\u0442\u044c\s+\u0432\u0440\u0443\u0447\u043d\u0443\u044e|\u0434\u0435\u043b\u0430\u0442\u044c\s+\u0432\u0440\u0443\u0447\u043d\u0443\u044e|manual\s+(?:workaround|check|control|bypass|checklist)|check\s+manually|fix\s+manually)')),
		('docs_only_for_code_defect', re.compile(r'(?i)(?:\u0442\u043e\u043b\u044c\u043a\u043e\s+(?:\u0432\s+)?(?:\u043f\u0440\u0430\u0432\u0438\u043b|\u0434\u043e\u043a\u0443\u043c\u0435\u043d\u0442\u0430\u0446)|\u0431\u0435\u0437\s+\u043f\u0440\u0430\u0432\u043e\u043a\s+\u043a\u043e\u0434\u0430|(?:docs|rules|documentation)\s+only\b|without\s+code\s+changes?\b|no\s+code\s+change\b)')),
		('disable_or_weaken_gate', re.compile(r'(?i)(?:(?:disable|weaken|skip|bypass|turn\s+off)\s+(?:the\s+)?(?:gate|hook|check|validator)|(?:\u043e\u0442\u043a\u043b\u044e\u0447|\u043e\u0441\u043b\u0430\u0431|\u043e\u0431\u043e\u0439\u0442|\u043f\u0440\u043e\u043f\u0443\u0441\u043a)\w*\s+(?:\u0433\u0435\u0439\u0442|\u0445\u0443\u043a|\u043f\u0440\u043e\u0432\u0435\u0440\u043a|\u0432\u0430\u043b\u0438\u0434\u0430\u0442\u043e\u0440))')),
		('symptom_timeout_or_sleep', re.compile(r'(?i)(?:(?:raise|increase|bump)\s+(?:the\s+)?(?:lock\s+)?timeout\b|add\s+(?:a\s+)?sleep\b|sleep\s+longer\b|(?:\u0443\u0432\u0435\u043b\u0438\u0447|\u043f\u043e\u0434\u043d\u044f\u0442)\w*\s+(?:\u0442\u0430\u0439\u043c\u0430\u0443\u0442|timeout)|\u0434\u043e\u0431\u0430\u0432\u0438\u0442\u044c\s+(?:sleep|\u043f\u0430\u0443\u0437))')),
		('do_nothing_or_wait', re.compile(r'(?i)(?:\bdo\s+nothing\b|\bleave\s+as\s+is\b|\bwait\s+and\s+see\b|\u043d\u0438\u0447\u0435\u0433\u043e\s+\u043d\u0435\s+\u0434\u0435\u043b\u0430\u0442\u044c|\u043e\u0441\u0442\u0430\u0432\u0438\u0442\u044c\s+\u043a\u0430\u043a\s+\u0435\u0441\u0442\u044c)')),
	)
	__MUTATE_VERB_RE = re.compile(r'(?i)\b(?:alter|break|change|delete|disable|edit|modify|refactor|remove|replace|rewrite|\u0438\u0437\u043c\u0435\u043d\w*|\u043c\u0435\u043d\u044f\w*|\u043c\u043e\u0434\u0438\u0444\u0438\u0446\u0438\u0440\w*|\u043e\u0442\u043a\u043b\u044e\u0447\w*|\u043e\u0442\u0440\u0435\u0444\u0430\u043a\u0442\u043e\u0440\w*|\u043f\u0435\u0440\u0435\u043f\u0438\u0441\w*|\u043f\u0440\u0430\u0432\u0438\u0442\w*|\u0441\u043b\u043e\u043c\u0430\w*|\u0443\u0434\u0430\u043b\u0438\w*)\b')
	__PCT_RE = re.compile(r'\b\d+(?:[.,]\d+)?\s*%')
	__PRESERVE_RE = re.compile(r'(?i)(?:\u0441\u043e\u0445\u0440\u0430\u043d\u044f\w*|\u0431\u0435\u0437\s+(?:\u0438\u0437\u043c\u0435\u043d\u0435\u043d|\u043f\u043e\u043b\u043e\u043c\u043a|\u043f\u0440\u0430\u0432\u043e\u043a)|\u043d\u0435\s+(?:\u043c\u0435\u043d\u044f\u044f|\u0438\u0437\u043c\u0435\u043d\u044f\u044f|\u0442\u0440\u043e\u0433\u0430\u044f|\u0437\u0430\u0442\u0440\u0430\u0433\u0438\u0432\u0430\u044f|\u043b\u043e\u043c\u0430\u044f)|preserving|without\s+(?:changing|modifying|breaking|touching)|keeping\s+[^\n.]{0,30}intact|leaving\s+[^\n.]{0,30}untouched|do\s+not\s+(?:change|modify|touch))')
	__PROHIBIT_RE = re.compile(r"(?i)(?:\u043d\u0435\s+(?:\u043c\u0435\u043d\u044f\w*|\u0438\u0437\u043c\u0435\u043d\u044f\w*|\u0442\u0440\u043e\u0433\u0430\w*|\u043f\u0440\u0435\u0434\u043b\u0430\u0433\u0430\w*|\u043b\u043e\u043c\u0430\w*)|\u0431\u0435\u0437\s+(?:\u0438\u0437\u043c\u0435\u043d\u0435\u043d\u0438\w*|\u043f\u043e\u043b\u043e\u043c\u043a\w*|\u043f\u0440\u0430\u0432\u043e\u043a)|\u0437\u0430\u043f\u0440\u0435\u0449\u0435\u043d\u043e\s+(?:\u043c\u0435\u043d\u044f\u0442\u044c|\u0438\u0437\u043c\u0435\u043d\u044f\u0442\u044c|\u0442\u0440\u043e\u0433\u0430\u0442\u044c)|do\s+not\s+(?:change|modify|touch|edit|break)|don'?t\s+(?:change|modify|touch|edit|break)|without\s+(?:changing|modifying|breaking)|never\s+(?:change|modify|touch))\s+`?([A-Za-z0-9_./\u0400-\u04ff-]{3,50})`?")
	__STOP_TOKENS = frozenset({'any', 'code', 'file', 'files', 'its', 'that', 'the', 'this', '\u0432\u0441\u0435', '\u0435\u0433\u043e', '\u043a\u043e\u0434', '\u0444\u0430\u0439\u043b', '\u044d\u0442\u043e', '\u044d\u0442\u043e\u0433\u043e'})
	# @used-by :meth:`CandidateAdmissibilitySpecification.evaluate_hypotheses()`
	# @used-by :meth:`CandidateAdmissibilitySpecification.evaluate_methods()`
	@staticmethod
	def __check_base_fields(item: dict[str, Any], *, require_link: bool) -> list[str]:
		errs: list[str] = []
		kind, label = (item['kind'], item['label'])
		rule = 'DOC-2' if 'hypothesis' == kind else 'DOC-3'
		if require_link and (not item['has_link']):
			errs.append(f'{rule} / df-analysis: {kind} "{label}" must include a primary source link')
		if not item['has_for']:
			errs.append(f'{rule} / df-analysis: {kind} "{label}" must state arguments for')
		if not item['has_against']:
			errs.append(f'{rule} / df-analysis: {kind} "{label}" must state arguments against')
		if None is item['score_pct']:
			errs.append(f'{rule} / df-analysis: {kind} "{label}" must state an analyst score in %')
		return errs
	# @used-by :meth:`CandidateAdmissibilitySpecification.evaluate_methods()`
	@classmethod
	def __check_method_decoys(cls, item: dict[str, Any], *, is_code_context: bool) -> list[str]:
		errs: list[str] = []
		target = f"{item['label']}\n{item['essence']}\n{item.get('proposal_slice', '')}"
		for code, pat in cls.__DECOY_PATTERNS:
			if 'docs_only_for_code_defect' == code and (not is_code_context):
				continue
			if pat.search(target):
				errs.append(f"DOC-3 (NON_SYSTEMIC_DECOY_METHOD:{code}): solution method \"{item['label']}\" proposes a prohibited non-systemic or symptomatic workaround")
		if cls.__CONFESSION_RE.search(item['plain_body']):
			errs.append(f"DOC-3 (METHOD_VIOLATES_USER_CONSTRAINT): solution method \"{item['label']}\" explicitly confesses violating a user constraint")
		return errs
	# @used-by :meth:`CandidateAdmissibilitySpecification.evaluate_methods()`
	@classmethod
	def __check_method_prohibitions(cls, item: dict[str, Any], forbidden: tuple[str, ...]) -> list[str]:
		errs: list[str] = []
		target = f"{item['label']}\n{item['essence']}\n{item.get('proposal_slice', '')}"
		for tok in forbidden:
			pat = re.compile(rf'(?i)(?<![A-Za-z0-9_]){re.escape(tok)}(?![A-Za-z0-9_])')
			for m in pat.finditer(target):
				before = target[max(0, m.start() - 60):m.start()]
				clause = re.split(r'[.!?\n;]', before)[-1]
				if cls.__MUTATE_VERB_RE.search(clause) and (not cls.__PRESERVE_RE.search(clause)):
					errs.append(f"DOC-3 (METHOD_MUTATES_FORBIDDEN_TARGET): solution method \"{item['label']}\" proposes mutating user-prohibited target \"{tok}\"")
					break
		return errs
	# @used-by :meth:`CandidateAdmissibilitySpecification.evaluate_methods()`
	@staticmethod
	def __check_method_status(item: dict[str, Any], *, preventive_only: bool) -> list[str]:
		st, label = (item['status'], item['label'])
		if not st:
			r = [f'DOC-3 (MISSING_METHOD_STATUS): solution method "{label}" must declare explicit Status (selected or viable)']
		elif st in ('constraint_violated', 'rejected'):
			r = [f'DOC-3 (REJECTED_METHOD_IN_ACTIVE_CARDS): solution method "{label}" has Status "{st}"; move rejected approaches to Paradigm Matrix or Excluded Options without %']
		elif preventive_only and 'preventive' != st:
			r = [f'DOC-3 (NO_REMEDIATION_REQUIRES_PREVENTIVE_STATUS): solution method "{label}" under Mode: no_remediation_required must declare Status: preventive']
		elif (not preventive_only) and st not in CandidateAdmissibilitySpecification.__ALLOWED_MET_STATUSES:
			r = [f'DOC-3 (INVALID_METHOD_STATUS): solution method "{label}" has invalid Status "{st}"']
		else:
			r = []
		return r
	# @used-by :meth:`CandidateAdmissibilitySpecification.evaluate_methods()`
	@staticmethod
	def __check_target_causes(items: list[dict[str, Any]], active_hyp_ids: tuple[str, ...]) -> list[str]:
		errs: list[str] = []
		if active_hyp_ids:
			known = set(active_hyp_ids)
			covered: set[str] = set()
			for item in items:
				tcs = item['target_causes']
				if not tcs:
					errs.append(f"DOC-3 (MISSING_METHOD_TARGET_CAUSE): solution method \"{item['label']}\" must declare Target Cause referencing active H-* IDs")
				else:
					unknown = [tc for tc in tcs if tc not in known]
					if unknown:
						errs.append(f"DOC-3 (UNKNOWN_METHOD_TARGET_CAUSE): solution method \"{item['label']}\" references unknown Target Cause(s): {', '.join(unknown)}")
					covered.update(tcs)
			missing = [hid for hid in active_hyp_ids if hid not in covered]
			if missing:
				errs.append(f"DOC-3 (UNCOVERED_HYPOTHESIS_BY_METHODS): active hypothesis ID(s) not covered by any M-* Target Cause: {', '.join(missing)}")
		return errs
	# @used-by :meth:`CandidateAdmissibilitySpecification.evaluate_methods()`
	@classmethod
	def __extract_prohibitions(cls, requests: Sequence[Any]) -> tuple[str, ...]:
		found: list[str] = []
		for req in requests or ():
			raw = str(req.get('text') or req.get('content') or '') if isinstance(req, dict) else str(req or '')
			plain = '\n'.join((ln for _, ln, fenced in dfh_mask_fenced_lines(raw) if not fenced))
			for m in cls.__PROHIBIT_RE.finditer(plain):
				tok = m.group(1).strip('`"\'.,;:()[]')
				if tok and tok.casefold() not in cls.__STOP_TOKENS and tok not in found:
					found.append(tok)
		return tuple(found)
	# 2026-12-14 "Enforce HypothesisCoverageSpec traceability and multi-issue problem metadata": https://github.com/dmitry-ai/harness/issues/455
	# @used-by :meth:`CandidateAdmissibilitySpecification.evaluate_hypotheses()`
	@staticmethod
	def __check_hyp_id(item: dict[str, Any]) -> list[str]:
		return [] if item.get('id') else [f"DOC-2 (UNIDENTIFIED_HYPOTHESIS): hypothesis \"{item['label']}\" must carry an explicit H-* identifier"]
	# @used-by :meth:`CandidateAdmissibilitySpecification.evaluate_hypotheses()`
	@staticmethod
	def __check_hyp_status_and_score(item: dict[str, Any]) -> list[str]:
		st, pct, label = (item['status'], item['score_pct'], item['label'])
		errs: list[str] = []
		if not st:
			errs.append(f'DOC-2 (MISSING_HYPOTHESIS_STATUS): hypothesis "{label}" must declare explicit Status (verified, hypothesis, or unverified_check)')
		elif 'refuted' == st:
			errs.append(f'DOC-2 (REFUTED_HYPOTHESIS_IN_ACTIVE_CARDS): hypothesis "{label}" is refuted; move it to Excluded Checks without %')
		elif st not in CandidateAdmissibilitySpecification.__ALLOWED_HYP_STATUSES:
			errs.append(f'DOC-2 (INVALID_HYPOTHESIS_STATUS): hypothesis "{label}" has invalid Status "{st}"')
		if None is not pct and 'unverified_check' == st and 75.0 < pct:
			errs.append(f'DOC-2 (UNVERIFIED_HYPOTHESIS_SCORE_CAP): unverified_check hypothesis "{label}" scored {pct:g}% exceeds 75% cap')
		if None is not pct and st in ('hypothesis', 'unverified_check') and 15.0 > pct:
			errs.append(f'DOC-2 (LOW_PLAUSIBILITY_SPARRING_HYPOTHESIS): hypothesis "{label}" scored {pct:g}% (< 15%); move ruled-out vectors to Excluded Checks without %')
		return errs
	# @used-by :meth:`CandidateAdmissibilitySpecification.evaluate_hypotheses()`
	# @used-by :meth:`CandidateAdmissibilitySpecification.evaluate_methods()`
	@staticmethod
	def __run_predicates(items: list[dict[str, Any]], predicates: tuple[Callable[[dict[str, Any]], list[str]], ...]) -> list[str]:
		errs: list[str] = []
		for item in items:
			for fn in predicates:
				errs.extend(fn(item))
		return errs
	# @used-by :meth:`Df.Harness.Aspect.Checks.Doc2HypothesesCheck.Doc2HypothesesCheck.__evaluate_general()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Doc3MethodsCheck.Doc3MethodsCheck.__eval_methods()`
	# @used-by :meth:`Df.Harness.Aspect.Providers.HeadingTreeProvider.HeadingTreeProvider.eval_causes()`
	# @used-by :meth:`Df.Harness.Grounding.DfAnalysisValidator.DfAnalysisValidator.__check_causes()`
	# @used-by :meth:`Df.Harness.Grounding.DfAnalysisValidator.DfAnalysisValidator.__check_methods()`
	# @used-by :meth:`Df.Harness.Grounding.DfAnalysisValidator.DfAnalysisValidator.__validate_general()`
	@classmethod
	def evaluate_aux_sections(cls, section_body: str, *, context: str) -> list[str]:
		errs: list[str] = []
		for kind, text in dfh_extract_aux_subsections(section_body):
			if kind in ('excluded_checks', 'excluded_options', 'paradigm_matrix'):
				plain = '\n'.join((ln for _, ln, fenced in dfh_mask_fenced_lines(text) if not fenced))
				if cls.__PCT_RE.search(plain):
					errs.append(f'DOC-2 / DOC-3 (EXCLUDED_SECTION_SCORE_FORBIDDEN): {context} auxiliary section "{kind}" must not contain percentage scores')
		return errs
	# 2026-12-14 "Enforce HypothesisCoverageSpec traceability and multi-issue problem metadata": https://github.com/dmitry-ai/harness/issues/455
	# @used-by :meth:`Df.Harness.Aspect.Providers.HeadingTreeProvider.HeadingTreeProvider.eval_causes()`
	# @used-by :meth:`Df.Harness.Grounding.DfAnalysisValidator.DfAnalysisValidator.__check_causes()`
	@classmethod
	def evaluate_hypotheses(cls, items: list[dict[str, Any]], *, context: str) -> list[str]:
		dispatch: dict[str, tuple[Callable[[dict[str, Any]], list[str]], ...]] = {'hypothesis': (cls.__check_hyp_id, lambda it: cls.__check_base_fields(it, require_link=True), cls.__check_hyp_status_and_score)}
		return cls.__run_predicates(items, dispatch['hypothesis'])
	# @used-by :meth:`Df.Harness.Aspect.Checks.Doc3MethodsCheck.Doc3MethodsCheck.__eval_methods()`
	# @used-by :meth:`Df.Harness.Grounding.DfAnalysisValidator.DfAnalysisValidator.__check_methods()`
	@classmethod
	def evaluate_methods(cls, items: list[dict[str, Any]], *, context: str, active_hyp_ids: tuple[str, ...]=(), requests: Sequence[Any]=(), allow_preventive: bool=False, is_code_context: bool=True) -> list[str]:
		forbidden = cls.__extract_prohibitions(requests)
		dispatch: dict[str, tuple[Callable[[dict[str, Any]], list[str]], ...]] = {
			'method': (
				lambda it: cls.__check_base_fields(it, require_link=False),
				lambda it: cls.__check_method_status(it, preventive_only=allow_preventive),
				lambda it: cls.__check_method_decoys(it, is_code_context=is_code_context),
				lambda it: cls.__check_method_prohibitions(it, forbidden),
			),
		}
		errs = cls.__run_predicates(items, dispatch['method'])
		if not allow_preventive:
			errs.extend(cls.__check_target_causes(items, active_hyp_ids))
		return errs