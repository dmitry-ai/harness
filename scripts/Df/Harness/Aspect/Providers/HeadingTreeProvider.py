# 2026-12-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-24 "Implement HeadingTreeProvider and five atomic DfAnalysis aspect checks": https://github.com/dmitry-ai/harness/issues/883
from __future__ import annotations
from typing import Any
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Grounding.CandidateAdmissibilitySpecification import CandidateAdmissibilitySpecification
from Df.Harness.Grounding.CandidateItemParser import CandidateItemParser
from Df.Harness.Grounding.CommandHygieneAuditSpecification import CommandHygieneAuditSpecification
from Df.Harness.Grounding.Doc5ContextDetector import Doc5ContextDetector
from Df.Harness.Grounding.EpistemicRegimeSpecification import EpistemicRegimeSpecification
from Df.Harness.Grounding.HeadingTreeParser import HeadingTreeParser
from Df.Harness.Grounding.MixedTurnProblemSchema import MixedTurnProblemSchema
from Df.Harness.Grounding.StandaloneProblemSchema import StandaloneProblemSchema
from Df.Harness.lib.grounding_md import dfh_mask_fenced_lines, dfh_parse_explicit_items, dfh_parse_section_items
import json
import re
class HeadingTreeProvider:
	__CMD_RE = re.compile(r'(?i)(?:^|[\s(\[])(?:/df-analysis|\$df-analysis|\[df-analysis\]\(slashCommand;df-analysis\))(?=$|[\s.,;:!?)\]])')
	__CODE_CTX_RE = re.compile(r'(?i)(?:\.(?:py|js|ts|jsx|tsx|php|java|go|rs|cpp|c|h|ps1|sh)\b|scripts/|tests/|traceback|assertionerror|exit\s+code|pretooluse|posttooluse|stopchecksgate|pytest|unittest|\b(?:validator|parser|hook|gate|class\s+[A-Z]\w*|def\s+\w+)\b)')
	__JSON_FENCE_RE = re.compile(r'```json[ \t]*\r?\n([\s\S]*?)\r?\n```')
	__META_KEYS = frozenset({'evidence_index', 'heading_tree', 'mode', 'requests', 'turn_context'})
	__PROB_HEAD_RE = re.compile(r'(?i)(?:\u043f\u0440\u043e\u0431\u043b\u0435\u043c|problem|defect|\u0441\u0431\u043e|\u043e\u0448\u0438\u0431\u043a|bug|failure|\u043c\u0435\u0442\u0430-?\u0434\u0430\u043d\u043d|metadata)')
	# @used-by :meth:`HeadingTreeProvider.build_from_context()`
	def __init__(self, response: str, *, requests: list | tuple=(), mode: str='auto', turn_context: dict[str, Any] | None=None) -> None:
		from agent_tools.metadata import strip_leading_metadata_header
		self.requests = requests
		self.mode = mode
		self.turn_context: dict[str, Any] = dict(turn_context) if isinstance(turn_context, dict) else {}
		self.body = strip_leading_metadata_header(response or '')
		self.roots = HeadingTreeParser(self.body).parse()
		st_res = StandaloneProblemSchema(self.roots).extract()
		self.eff_mode = Doc5ContextDetector(self.body, st_res['blocks'], requests, mode, turn_context=self.turn_context, prob_head_re=self.__PROB_HEAD_RE, req_cmd_fn=self.requests_invoke_df_analysis, explicit_fn=dfh_parse_explicit_items, roots=self.roots).detect()
		self.blocks, self.method_bodies, self.schema_errors = self.__extract_mode_blocks(st_res)
		self.__tel: dict[str, Any] = {'adm_count': 0, 'h_count': 0, 'h_regimes': [], 'h_scores': [], 'm_count': 0, 'm_regimes': [], 'm_scores': []}
		self.__recorded_keys: set[str] = set()
		self.__block_infos: tuple[dict[str, Any], ...] | None = None
		self.__cause_cache: dict[str, tuple[list[str], str]] = {}
		self.__general_cache: tuple[list[dict[str, Any]], list[dict[str, Any]]] | None = None
	# @used-by :meth:`HeadingTreeProvider.__init__()`
	def __extract_mode_blocks(self, st_res: dict[str, Any]) -> tuple[list[dict[str, Any]], list[str], list[str]]:
		if 'mixed_problem' == self.eff_mode:
			mx_res = MixedTurnProblemSchema(self.roots, allow_triage_only=self.allow_triage_only()).extract()
			r = (mx_res['blocks'], mx_res['method_bodies'], list(mx_res['errors']))
		elif 'problem' == self.eff_mode:
			r = (st_res['blocks'], st_res['method_bodies'], list(st_res['errors']))
		else:
			r = (st_res['blocks'], [], [])
		return r
	# @used-by :meth:`HeadingTreeProvider.block_entries()`
	@classmethod
	def __parse_problem_metadata(cls, body: str) -> tuple[list[str], dict[str, Any] | None]:
		m = cls.__JSON_FENCE_RE.search(body or '')
		if None is m:
			r: tuple[list[str], dict[str, Any] | None] = (['DOC-5 / df-analysis: Metadata section must contain a fenced ```json metadata block'], None)
		else:
			try:
				obj = json.loads(m.group(1))
			except ValueError as exc:
				r = ([f'DOC-5 / df-analysis: JSON metadata block is invalid: {exc}'], None)
			else:
				r = (cls.__validate_metadata_obj(obj), obj if isinstance(obj, dict) else None)
		return r
	# @used-by :meth:`HeadingTreeProvider.__parse_problem_metadata()`
	@staticmethod
	def __validate_metadata_obj(obj: object) -> list[str]:
		errs: list[str] = []
		if not isinstance(obj, dict):
			errs.append('DOC-5 / df-analysis: JSON metadata must be a JSON object')
		else:
			if 'Issue' not in obj:
				errs.append('DOC-5 / df-analysis: Metadata is missing mandatory "Issue" key')
			for req_key in ('Time', 'Project'):
				if req_key not in obj:
					errs.append(f'DOC-5 / df-analysis: Metadata is missing required "{req_key}" key')
		return errs
	# @used-by :meth:`Df.Harness.Aspect.Checks.Exec5ProblemIssueCheck.Exec5ProblemIssueCheck.evaluate()`
	def allow_design_draft(self) -> bool:
		if 'allow_design_draft' in self.turn_context:
			r = bool(self.turn_context['allow_design_draft'])
		else:
			from Df.Harness.Arch.ReadOnlyTurnSpecification import ReadOnlyTurnSpecification
			r = ReadOnlyTurnSpecification.is_zero_code_writes_turn(self.turn_context.get('root'), self.turn_context.get('turn'), self.turn_context.get('turn_state'))
		return r
	# @used-by :meth:`Df.Harness.Aspect.Checks.Exec5ProblemIssueCheck.Exec5ProblemIssueCheck.evaluate()`
	# @used-by :meth:`HeadingTreeProvider.__extract_mode_blocks()`
	def allow_triage_only(self) -> bool:
		if 'allow_triage_only' in self.turn_context:
			r = bool(self.turn_context['allow_triage_only'])
		else:
			from Df.Harness.Arch.TriageIssuePolicy import TriageIssuePolicy
			r = TriageIssuePolicy.is_fatigued_turn(self.turn_context.get('root'), self.turn_context.get('turn_state'), turn=self.turn_context.get('turn'))
		return r
	# @used-by :meth:`Df.Harness.Aspect.Checks.Doc2HypothesesCheck.Doc2HypothesesCheck.__evaluate_problem_blocks()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Doc3MethodsCheck.Doc3MethodsCheck.__evaluate_problem_blocks()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Doc5SchemaCheck.Doc5SchemaCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Doc5VerbatimDescCheck.Doc5VerbatimDescCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Exec5ProblemIssueCheck.Exec5ProblemIssueCheck.evaluate()`
	def block_entries(self) -> tuple[dict[str, Any], ...]:
		if None is self.__block_infos:
			out: list[dict[str, Any]] = []
			is_mixed = 'mixed_problem' == self.eff_mode
			multi = 1 < len(self.blocks)
			for idx, blk in enumerate(self.blocks, 1):
				if CommandHygieneAuditSpecification.is_companion_shorthand(blk):
					continue
				secs = blk['sections']
				m_errs, meta_obj = self.__parse_problem_metadata(secs[0][1]) if 0 in secs else ([], None)
				urls, issue_val = self.effective_problem_issue_urls(meta_obj)
				hyps = CandidateItemParser.parse_items(dfh_parse_section_items(secs[2][1]), kind='hypothesis') if 2 in secs else []
				prefix = f'[Problem #{idx}] ' if is_mixed else (f'[Analysis #{idx}] ' if multi else '')
				out.append({'hyps': hyps, 'idx': idx, 'issue_urls': urls, 'issue_val': issue_val, 'meta_errs': m_errs, 'meta_obj': meta_obj, 'prefix': prefix, 'sections': secs})
			self.__block_infos = tuple(out)
		return self.__block_infos
	# @used-by :meth:`Df.Harness.Aspect.Checks.Doc3MethodsCheck.Doc3MethodsCheck.__evaluate_problem_blocks()`
	def block_hyp_regime(self, entry: dict[str, Any]) -> str:
		key = f"block:{entry['idx']}"
		if key in self.__cause_cache:
			r = self.__cause_cache[key][1]
		elif 2 not in entry['sections']:
			r = ''
		else:
			directives = CandidateItemParser.parse_section_directives(entry['sections'][2][1])
			_, r = EpistemicRegimeSpecification.evaluate_hypotheses(entry['hyps'], directives=directives, issue=entry['issue_val'], allow_clean=True, turn=self.turn_context.get('turn'), context='Root Cause Analysis')
		return r
	# @used-by :meth:`HeadingTreeProvider.for_context()`
	@classmethod
	def build_from_context(cls, ctx: StageContext) -> HeadingTreeProvider:
		ex = ctx.extra
		tc: dict[str, Any] = {k: v for k, v in ex.items() if k not in cls.__META_KEYS}
		if isinstance(ex.get('turn_context'), dict):
			tc.update(ex['turn_context'])
		raw_root = tc.get('root') or tc.get('project_root') or ex.get('project_root') or ctx.target.repo_root
		if raw_root and (not tc.get('root')):
			tc['root'] = raw_root
		return cls(ctx.raw_text(), requests=ex.get('requests') or (), mode=str(ex.get('mode') or 'auto'), turn_context=tc)
	# @used-by :meth:`HeadingTreeProvider.block_entries()`
	@staticmethod
	def effective_problem_issue_urls(meta_obj: dict | None) -> tuple[list[str], Any]:
		from Df.Harness.lib.problem_issue_urls import dfh_extract_metadata_issue_urls
		urls = dfh_extract_metadata_issue_urls(meta_obj)
		raw_issue = meta_obj.get('Issue') if isinstance(meta_obj, dict) else None
		return (urls, raw_issue if None is not raw_issue else (urls[0] if urls else None))
	# @used-by :meth:`Df.Harness.Aspect.Checks.Doc2HypothesesCheck.Doc2HypothesesCheck.__evaluate_general()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Doc2HypothesesCheck.Doc2HypothesesCheck.__evaluate_problem_blocks()`
	def eval_causes(self, hyps: list[dict[str, Any]], sec_body: str, *, issue_val: Any, allow_clean: bool, context: str, cache_key: str, check_aux: bool=True) -> tuple[list[str], str]:
		if cache_key not in self.__cause_cache:
			directives = CandidateItemParser.parse_section_directives(sec_body)
			aux_errs = CandidateAdmissibilitySpecification.evaluate_aux_sections(sec_body, context=context) if check_aux else []
			adm_errs = CandidateAdmissibilitySpecification.evaluate_hypotheses(hyps, context=context)
			reg_errs, reg = EpistemicRegimeSpecification.evaluate_hypotheses(hyps, directives=directives, issue=issue_val, allow_clean=allow_clean, turn=self.turn_context.get('turn'), context=context)
			self.record_telemetry(f'causes:{cache_key}', hyps=hyps, hyp_regime=reg, adm_count=len(aux_errs) + len(adm_errs))
			self.__cause_cache[cache_key] = ([*aux_errs, *adm_errs, *reg_errs], reg)
		return self.__cause_cache[cache_key]
	# @used-by :meth:`Df.Harness.Aspect.Checks.Doc2HypothesesCheck.Doc2HypothesesCheck.__evaluate_general()`
	def explicit_general_cmd(self) -> bool:
		return self.requests_invoke_df_analysis(self.requests) or 'general' == self.mode
	# @used-by :meth:`Df.Harness.Grounding.DfAnalysisValidator.DfAnalysisValidator.validate_with_telemetry()`
	# @used-by :meth:`test_df_analysis_aspect_checks.DfAnalysisAspectChecksTests.test_03_doc2_hypotheses_and_doc3_methods_checks_share_telemetry_and_regimes()`
	# @used-by :meth:`test_df_analysis_aspect_checks.DfAnalysisAspectChecksTests.test_05_parity_with_legacy_df_analysis_validator_across_modes()`
	def finalize_telemetry(self) -> dict[str, Any]:
		turn = self.turn_context.get('turn')
		deleg = turn.get('delegation') if isinstance(turn, dict) else None
		insp = int(deleg['primary_inspection_step_count']) if isinstance(deleg, dict) and 'primary_inspection_step_count' in deleg else None
		return {'admissibility_violation_count': self.__tel['adm_count'], 'hypothesis_count': self.__tel['h_count'], 'hypothesis_regimes': list(self.__tel['h_regimes']), 'method_count': self.__tel['m_count'], 'method_regimes': list(self.__tel['m_regimes']), 'min_hypothesis_score_pct': min(self.__tel['h_scores']) if self.__tel['h_scores'] else None, 'min_method_score_pct': min(self.__tel['m_scores']) if self.__tel['m_scores'] else None, 'mode': self.eff_mode, 'primary_inspection_step_count': insp}
	# @used-by :meth:`Df.Harness.Aspect.StageContext.StageContext.heading_tree()`
	# @used-by :meth:`test_df_analysis_aspect_checks.DfAnalysisAspectChecksTests.test_03_doc2_hypotheses_and_doc3_methods_checks_share_telemetry_and_regimes()`
	@classmethod
	def for_context(cls, ctx: StageContext) -> HeadingTreeProvider:
		pre = ctx.extra.get('heading_tree')
		return pre if isinstance(pre, cls) else ctx.get_or_compute('heading_tree', lambda: cls.build_from_context(ctx))
	# @used-by :meth:`Df.Harness.Aspect.Checks.Doc2HypothesesCheck.Doc2HypothesesCheck.__evaluate_general()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Doc3MethodsCheck.Doc3MethodsCheck.evaluate()`
	def general_items(self) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
		if None is self.__general_cache:
			raw_hyps, raw_mets = dfh_parse_explicit_items(self.body)
			self.__general_cache = (CandidateItemParser.parse_items(raw_hyps, kind='hypothesis'), CandidateItemParser.parse_items(raw_mets, kind='method'))
		return self.__general_cache
	# @used-by :meth:`Df.Harness.Aspect.Checks.Doc3MethodsCheck.Doc3MethodsCheck.__evaluate_problem_blocks()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Doc3MethodsCheck.Doc3MethodsCheck.evaluate()`
	@classmethod
	def is_code_context(cls, texts: tuple[str, ...]) -> bool:
		return any((bool(cls.__CODE_CTX_RE.search(t or '')) for t in texts))
	# @used-by :meth:`Df.Harness.Aspect.Checks.Doc2HypothesesCheck.Doc2HypothesesCheck.__evaluate_general()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Doc2HypothesesCheck.Doc2HypothesesCheck.__evaluate_problem_blocks()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Doc3MethodsCheck.Doc3MethodsCheck.__eval_methods()`
	# @used-by :meth:`HeadingTreeProvider.eval_causes()`
	def record_telemetry(self, key: str, *, hyps: list[dict[str, Any]]=(), mets: list[dict[str, Any]]=(), hyp_regime: str='', met_regimes: list[str]=(), adm_count: int=0) -> None:
		if key not in self.__recorded_keys:
			self.__recorded_keys.add(key)
			self.__tel['adm_count'] += adm_count
			self.__tel['h_count'] += len(hyps)
			self.__tel['m_count'] += len(mets)
			if hyp_regime:
				self.__tel['h_regimes'].append(hyp_regime)
			self.__tel['m_regimes'].extend(met_regimes)
			self.__tel['h_scores'].extend((it['score_pct'] for it in hyps if None is not it['score_pct']))
			self.__tel['m_scores'].extend((it['score_pct'] for it in mets if None is not it['score_pct']))
	# @used-by :meth:`HeadingTreeProvider.__init__()`
	# @used-by :meth:`HeadingTreeProvider.explicit_general_cmd()`
	@classmethod
	def requests_invoke_df_analysis(cls, requests: list | tuple) -> bool:
		r = False
		for req in requests or ():
			raw = str(req.get('text') or req.get('content') or '') if isinstance(req, dict) else str(req or '')
			plain = '\n'.join((line for _, line, fenced in dfh_mask_fenced_lines(raw) if not fenced))
			if cls.__CMD_RE.search(plain):
				r = True
				break
		return r