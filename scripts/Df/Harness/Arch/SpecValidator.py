# 2026-11-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
import re
from Df.Harness.Arch.Catalog import Catalog
# 2026-11-27 "Reorganize Harness scripts into single-class Mage2Pro modules": https://github.com/dmitry-ai/harness/issues/338
class SpecValidator:
	# 2026-12-07 "Implement taxonomic paradigm invariants and executable contract locks": https://github.com/dmitry-ai/harness/issues/581
	__ATX_RE = re.compile(r'^(#{1,6})\s+(.+?)\s*$')
	__BACKTICK_RE = re.compile(r'`([^`\r\n]+)`')
	# 2026-12-08 "Extract acyclic code_size_ops and hook_budget_ops with Tier-0 AST manifest": https://github.com/dmitry-ai/harness/issues/612
	__FENCE_LINE_RE = re.compile(r'^\s*(`{3,}|~{3,})')
	__FIELD_LINE_RE = re.compile(r'^\s*(?:[-*+]|\d+[.)])?\s*(?:\*\*|__)?([A-Za-z_ \u0400-\u04ff]+?)(?:\*\*|__)?\s*[:\u2014]\s*(?:\*\*|__)?\s*(.+?)\s*$')
	__IDENT_RE = re.compile(r'\b[A-Za-z_][A-Za-z0-9_./-]*\b')
	__INLINE_CAT_RE = re.compile(r'\(\s*`?(Creational|Structural|Behavioral|Concurrency|Architectural)`?\s*\)', re.I)
	# 2026-12-07 "Implement Tier-0 static symbol contract compiler for arch-prepare": https://github.com/dmitry-ai/harness/issues/575
	__LINK6_BLOB_RE = re.compile(r'\[[^\]\r\n]+\]\(<?https://github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+/blob/[^/\s#)]+/([^#\s)>]+)(?:#[^)\s>]*)?>?\)', re.I)
	__KEY_MAP = {
		'category': 'category',
		'collaboration': 'collaboration',
		'consequences': 'consequences',
		'design pattern': 'pattern',
		'idiom exception': 'idiom_exception',
		'idiom_exception': 'idiom_exception',
		'intent': 'intent',
		'native construct': 'native_construct',
		'participants': 'participants',
		'pattern': 'pattern',
		'rationale': 'rationale',
		'status': 'status',
		'\u0432\u0437\u0430\u0438\u043c\u043e\u0434\u0435\u0439\u0441\u0442\u0432\u0438\u0435': 'collaboration',
		'\u0438\u0441\u043a\u043b\u044e\u0447\u0435\u043d\u0438\u0435 \u0438\u0434\u0438\u043e\u043c\u044b': 'idiom_exception',
		'\u043a\u0430\u0442\u0435\u0433\u043e\u0440\u0438\u044f': 'category',
		'\u043d\u0430\u0437\u043d\u0430\u0447\u0435\u043d\u0438\u0435': 'intent',
		'\u043d\u0430\u0442\u0438\u0432\u043d\u044b\u0439 \u043c\u0435\u0445\u0430\u043d\u0438\u0437\u043c': 'native_construct',
		'\u043e\u0431\u043e\u0441\u043d\u043e\u0432\u0430\u043d\u0438\u0435': 'rationale',
		'\u043f\u0430\u0442\u0442\u0435\u0440\u043d': 'pattern',
		'\u043f\u0430\u0442\u0442\u0435\u0440\u043d \u043f\u0440\u043e\u0435\u043a\u0442\u0438\u0440\u043e\u0432\u0430\u043d\u0438\u044f': 'pattern',
		'\u043f\u043e\u0441\u043b\u0435\u0434\u0441\u0442\u0432\u0438\u044f': 'consequences',
		'\u0441\u0442\u0430\u0442\u0443\u0441': 'status',
		'\u0441\u0443\u0442\u044c': 'intent',
		'\u0443\u0447\u0430\u0441\u0442\u043d\u0438\u043a\u0438': 'participants',
		'\u044f\u0437\u044b\u043a\u043e\u0432\u043e\u0439 \u043c\u0435\u0445\u0430\u043d\u0438\u0437\u043c': 'native_construct',
	}
	__MIN_RATIONALE_CHARS = 20
	# 2026-12-07 "Implement taxonomic paradigm invariants and executable contract locks": https://github.com/dmitry-ai/harness/issues/581
	# 2026-12-14 "Implement acyclic Arch proxy enforcement for read-only paradigm invariants and contrast replay": https://github.com/dmitry-ai/harness/issues/724
	__REJECTED_HEAD_RE = re.compile(r'(?i)(?:\brejected(?:\s+alternatives?)?\b|\bexcluded\s+(?:options?|checks?)\b|\bcounter-?options?\b|\b(?:(?:architectural\s+)?paradigm\s+matrix|alternative\s+paradigms?)\b|\u043e\u0442\u043a\u043b\u043e\u043d[\u0451\u0435]\u043d|\u043e\u0442\u0432\u0435\u0440\u0433\u043d\u0443\u0442|\u0438\u0441\u043a\u043b\u044e\u0447[\u0451\u0435]\u043d\u043d(?:\u044b\u0435|\u044b\u0445)\s+(?:\u0432\u0430\u0440\u0438\u0430\u043d\u0442|\u043f\u0440\u043e\u0432\u0435\u0440\u043a)|\u043c\u0430\u0442\u0440\u0438\u0446\u0430\s+(?:\u0430\u0440\u0445\u0438\u0442\u0435\u043a\u0442\u0443\u0440\u043d\u044b\u0445\s+)?\u043f\u0430\u0440\u0430\u0434\u0438\u0433\u043c|\u0430\u043b\u044c\u0442\u0435\u0440\u043d\u0430\u0442\u0438\u0432\u043d\u044b\u0435\s+\u043f\u0430\u0440\u0430\u0434\u0438\u0433\u043c)')
	__REQUIRED_PATTERN_FIELDS = ('pattern', 'category', 'intent', 'participants', 'collaboration', 'consequences')
	__SELECTED_HEAD_RE = re.compile(r'(?i)(?:\(\s*(?:selected|winner|recommended|target)\s*\)|\[\s*(?:selected|winner|recommended|target)\s*\]|\b(?:selected|target)\s+architecture\b|\u0446\u0435\u043b\u0435\u0432\u0430\u044f\s+\u0430\u0440\u0445\u0438\u0442\u0435\u043a\u0442\u0443\u0440\u0430|\u0432\u044b\u0431\u0440\u0430\u043d\u043d\u0430\u044f\s+\u0430\u0440\u0445\u0438\u0442\u0435\u043a\u0442\u0443\u0440\u0430|\(\s*(?:\u0432\u044b\u0431\u0440\u0430\u043d(?:\u043d\u044b\u0439)?|\u043f\u043e\u0431\u0435\u0434\u0438\u0442\u0435\u043b\u044c|\u0440\u0435\u043a\u043e\u043c\u0435\u043d\u0434\u0443\u0435\u043c\u044b\u0439)\s*\))')
	__STATUS_REJ_RE = re.compile(r'(?i)^(?:rejected|\u043e\u0442\u043a\u043b\u043e\u043d|\u043e\u0442\u0432\u0435\u0440\u0433)')
	__STATUS_SEL_RE = re.compile(r'(?i)^(?:selected|winner|recommended|\u0432\u044b\u0431\u0440\u0430\u043d|\u043f\u043e\u0431\u0435\u0434\u0438\u0442\u0435\u043b|\u0440\u0435\u043a\u043e\u043c\u0435\u043d\u0434)')
	# @used-by :func:`agent_tools.arch.spec.validate_arch_spec_markdown()`
	# @used-by :meth:`Df.Harness.Arch.DesignProxyEvaluator.DesignProxyEvaluator.response_unit_satisfied_by_design()`
	# @used-by :meth:`Df.Harness.Arch.Evaluator.Evaluator.__evaluate_tier0()`
	# @used-by :meth:`Df.Harness.Arch.IssueSpecHydrator.IssueSpecHydrator.__has_arch_spec()`
	# @used-by :meth:`Df.Harness.Arch.PrePrepareStaticGate.PrePrepareStaticGate.__filter_spec()`
	# @used-by :meth:`Df.Harness.Arch.PrePrepareStaticGate.PrePrepareStaticGate.check()`
	# @used-by :meth:`Df.Harness.Arch.PrePrepareStaticGate.PrePrepareStaticGate.prepare_artifacts()`
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.__build_package_payload()`
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.inspect_status()`
	# @used-by :meth:`Df.Harness.Arch.StrategicPivotValidator.StrategicPivotValidator.__check_spec_and_caps()`
	# @used-by :meth:`Df.Harness.Grounding.EpistemicRegimeSpecification.EpistemicRegimeSpecification.__validate_dominant_paradigm()`
	# @used-by :meth:`Df.Harness.Grounding.EpistemicRegimeSpecification.EpistemicRegimeSpecification.__validate_single_canonical()`
	# @used-by :meth:`Df.Harness.Issue.Linter.Linter.check_arch_policy()`
	# @used-by :meth:`test_df_harness_s11_wave2e_arch.DfHarnessArchWave2eTests.test_catalog_and_spec_validator_resolve_patterns_and_idiom_exceptions()`
	# @used-by :meth:`test_paradigm_invariants_and_contract_locks.ParadigmInvariantsAndContractLocksTests.test_03_spec_validator_bilingual_winner_only_gof_and_selected_participants()`
	# @used-by :meth:`test_paradigm_proxy_and_contrast_corpus.ParadigmProxyAndContrastCorpusTests.test_01_spec_validator_strips_en_and_ru_excluded_sections()`
	# @used-by :meth:`test_paradigm_proxy_and_contrast_corpus.ParadigmProxyAndContrastCorpusTests.test_05_cli_delta_audit_docs_and_spec_validator_heading_precision()`
	# @used-by :meth:`test_tier0_symbol_contract_verifier.Tier0SymbolContractVerifierTests.test_01_spec_validator_and_preprepare_extract_link6_blob_paths()`
	# @used-by :meth:`test_tier0_symbol_contract_verifier.Tier0SymbolContractVerifierTests.test_04_impact_manifest_builder_derives_deterministic_allowed_cross_imports()`
	def __init__(self, *, catalog: dict | None=None) -> None:
		self.__catalog = catalog
	# 2026-12-07 "Implement taxonomic paradigm invariants and executable contract locks": https://github.com/dmitry-ai/harness/issues/581
	# @used-by :meth:`SpecValidator.validate()`
	@staticmethod
	def __collect_active_validation(active: list[dict], cat: dict, *, require_full_fields: bool, issues: list[dict]) -> tuple[list[str], list[dict]]:
		patterns: list[str] = []
		idioms: list[dict] = []
		for spec in active:
			if 'idiom_exception' == spec['kind']:
				ok_id = SpecValidator.__validate_idiom_spec(spec, cat, issues)
				if None is not ok_id:
					idioms.append(ok_id)
			else:
				pname = SpecValidator.__validate_pattern_spec(spec, cat, require_full_fields=require_full_fields, issues=issues)
				if None is not pname and pname not in patterns:
					patterns.append(pname)
		return (patterns, idioms)
	# 2026-12-08 "Extract acyclic code_size_ops and hook_budget_ops with Tier-0 AST manifest": https://github.com/dmitry-ai/harness/issues/612
	# @used-by :meth:`SpecValidator.selected_spec_markdown()`
	@staticmethod
	def __collect_md_units(markdown_text: str) -> list[dict]:
		units: list[dict] = []
		stack: list[tuple[int, str]] = []
		sec_state, in_fence, f_mark, sec_id = ('neutral', False, '', 0)
		cur: dict | None = None
		for line in (markdown_text or '').splitlines():
			in_fence, f_mark, is_f = SpecValidator.__update_fence(line.strip(), in_fence, f_mark)
			if is_f or in_fence:
				cur = SpecValidator.__append_unit_line(units, cur, line, sec_state, 'framing', sec_id)
			else:
				cur, sec_state, sec_id = SpecValidator.__step_md_unit(units, cur, line, stack, sec_state, sec_id)
		return units
	# 2026-12-08 "Extract acyclic code_size_ops and hook_budget_ops with Tier-0 AST manifest": https://github.com/dmitry-ai/harness/issues/612
	# @used-by :meth:`SpecValidator.__collect_md_units()`
	# @used-by :meth:`SpecValidator.__step_md_unit()`
	@staticmethod
	def __append_unit_line(units: list[dict], cur: dict | None, line: str, sec_state: str, kind: str, sec_id: int) -> dict:
		if None is cur or cur['kind'] != kind or cur['sec_state'] != sec_state or cur['sec_id'] != sec_id:
			cur = {'kind': kind, 'sec_state': sec_state, 'block_state': sec_state, 'sec_id': sec_id, 'lines': [line]}
			units.append(cur)
		else:
			cur['lines'].append(line)
		return cur
	# 2026-12-08 "Extract acyclic code_size_ops and hook_budget_ops with Tier-0 AST manifest": https://github.com/dmitry-ai/harness/issues/612
	# @used-by :meth:`SpecValidator.__collect_md_units()`
	@staticmethod
	def __step_md_unit(units: list[dict], cur: dict | None, line: str, stack: list[tuple[int, str]], sec_state: str, sec_id: int) -> tuple[dict | None, str, int]:
		if line.strip().startswith('#'):
			sec_state = SpecValidator.__update_heading_stack(stack, line)
			sec_id += 1
			units.append({'kind': 'heading', 'sec_state': sec_state, 'block_state': sec_state, 'sec_id': sec_id, 'lines': [line]})
			r: tuple[dict | None, str, int] = (None, sec_state, sec_id)
		else:
			key, val = SpecValidator.__parse_field_line(line)
			if key in ('pattern', 'idiom_exception'):
				cur = {'kind': 'spec', 'sec_state': sec_state, 'block_state': sec_state, 'sec_id': sec_id, 'lines': [line]}
				units.append(cur)
			elif None is not cur and 'spec' == cur['kind']:
				cur['lines'].append(line)
				st = str(val or '').strip().strip('`*') if 'status' == key else ''
				cur['block_state'] = 'selected' if st and SpecValidator.__STATUS_SEL_RE.match(st) else ('rejected' if st and SpecValidator.__STATUS_REJ_RE.match(st) else cur['block_state'])
			else:
				cur = SpecValidator.__append_unit_line(units, cur, line, sec_state, 'framing', sec_id)
			r = (cur, sec_state, sec_id)
		return r
	# 2026-12-08 "Extract acyclic code_size_ops and hook_budget_ops with Tier-0 AST manifest": https://github.com/dmitry-ai/harness/issues/612
	# @used-by :meth:`SpecValidator.__collect_md_units()`
	# @used-by :meth:`SpecValidator.extract_specs()`
	@staticmethod
	def __update_fence(stripped: str, in_fence: bool, marker: str) -> tuple[bool, str, bool]:
		m = SpecValidator.__FENCE_LINE_RE.match(stripped)
		if None is m:
			r = (in_fence, marker, False)
		elif not in_fence:
			r = (True, m.group(1)[0], True)
		elif stripped.startswith(marker * 3):
			r = (False, '', True)
		else:
			r = (in_fence, marker, True)
		return r
	# 2026-12-07 "Implement taxonomic paradigm invariants and executable contract locks": https://github.com/dmitry-ai/harness/issues/581
	# @used-by :meth:`SpecValidator.extract_specs()`
	@staticmethod
	def __finalize_selection(specs: list[dict]) -> list[dict]:
		for spec in specs:
			st_val = str(spec.get('status') or '').strip().strip('`*')
			if SpecValidator.__STATUS_SEL_RE.match(st_val):
				spec['_section_state'] = 'selected'
			elif SpecValidator.__STATUS_REJ_RE.match(st_val):
				spec['_section_state'] = 'rejected'
		has_sel = any(('selected' == s.get('_section_state') for s in specs))
		has_non_rej = any(('rejected' != s.get('_section_state') for s in specs))
		for spec in specs:
			state = spec.pop('_section_state', 'neutral')
			if has_sel:
				spec['selected'] = 'selected' == state
			elif has_non_rej:
				spec['selected'] = 'rejected' != state
			else:
				spec['selected'] = False
		return specs
	# @used-by :meth:`SpecValidator.__step_extract_line()`
	# @used-by :meth:`SpecValidator.__step_md_unit()`
	@staticmethod
	def __parse_field_line(line: str) -> tuple[str | None, str]:
		m = SpecValidator.__FIELD_LINE_RE.match(line)
		if None is m:
			r = (None, '')
		else:
			raw_key = ' '.join(m.group(1).strip().casefold().split())
			r = (SpecValidator.__KEY_MAP.get(raw_key), m.group(2).strip())
		return r
	# 2026-12-07 "Implement taxonomic paradigm invariants and executable contract locks": https://github.com/dmitry-ai/harness/issues/581
	# @used-by :meth:`SpecValidator.__step_extract_line()`
	@staticmethod
	def __start_spec_block(key: str, val: str, section_state: str='neutral') -> dict:
		kind = 'idiom_exception' if 'idiom_exception' == key else 'pattern'
		spec: dict = {'kind': kind, 'pattern': val, '_section_state': section_state}
		if 'pattern' == kind:
			m_cat = SpecValidator.__INLINE_CAT_RE.search(val)
			if None is not m_cat:
				spec['category'] = m_cat.group(1).capitalize()
		return spec
	# 2026-12-07 "Implement taxonomic paradigm invariants and executable contract locks": https://github.com/dmitry-ai/harness/issues/581
	# @used-by :meth:`SpecValidator.extract_specs()`
	@staticmethod
	def __step_extract_line(line: str, cur: dict | None, specs: list[dict], stack: list[tuple[int, str]], section_state: str) -> tuple[dict | None, str]:
		if line.strip().startswith('#'):
			if None is not cur:
				specs.append(cur)
			r = (None, SpecValidator.__update_heading_stack(stack, line))
		else:
			key, val = SpecValidator.__parse_field_line(line)
			if key in ('pattern', 'idiom_exception'):
				if None is not cur:
					specs.append(cur)
				cur = SpecValidator.__start_spec_block(key, val, section_state)
			elif None is not key and None is not cur:
				cur[key] = val
			r = (cur, section_state)
		return r
	# 2026-12-07 "Implement taxonomic paradigm invariants and executable contract locks": https://github.com/dmitry-ai/harness/issues/581
	# @used-by :meth:`SpecValidator.__step_extract_line()`
	# @used-by :meth:`SpecValidator.__step_md_unit()`
	@staticmethod
	def __update_heading_stack(stack: list[tuple[int, str]], line: str) -> str:
		m = SpecValidator.__ATX_RE.match(line.strip())
		if None is m:
			r = stack[-1][1] if stack else 'neutral'
		else:
			lvl, title = (len(m.group(1)), m.group(2).strip())
			while stack and lvl <= stack[-1][0]:
				stack.pop()
			if SpecValidator.__SELECTED_HEAD_RE.search(title):
				state = 'selected'
			elif SpecValidator.__REJECTED_HEAD_RE.search(title):
				state = 'rejected'
			else:
				state = stack[-1][1] if stack else 'neutral'
			stack.append((lvl, state))
			r = state
		return r
	# @used-by :meth:`SpecValidator.__collect_active_validation()`
	@staticmethod
	def __validate_idiom_spec(spec: dict, cat: dict, issues: list[dict]) -> dict | None:
		raw_pat = str(spec.get('pattern') or '').strip()
		hit = Catalog(catalog=cat).lookup(raw_pat)
		native_c = str(spec.get('native_construct') or '').strip()
		rationale = str(spec.get('rationale') or '').strip()
		parts = str(spec.get('participants') or '').strip()
		missing = [k for k, v in (('Native Construct', native_c), ('Rationale', rationale), ('Participants', parts)) if not v]
		if None is hit:
			issues.append({'code': 'INVALID_IDIOM_EXCEPTION', 'message': f'idiom_exception must reference a canonical displaced pattern from patterns-catalog.json, got {raw_pat!r}'})
			r = None
		elif missing or SpecValidator.__MIN_RATIONALE_CHARS > len(rationale):
			joined = ', '.join(missing)
			detail = f'missing {joined}' if missing else f'Rationale must be >= {SpecValidator.__MIN_RATIONALE_CHARS} characters'
			pname = hit['name']
			issues.append({'code': 'INVALID_IDIOM_EXCEPTION', 'message': f'Invalid idiom_exception for {pname}: {detail}'})
			r = None
		else:
			r = {'pattern': hit['name'], 'native_construct': native_c, 'rationale': rationale, 'participants': parts}
		return r
	# @used-by :meth:`SpecValidator.__collect_active_validation()`
	@staticmethod
	def __validate_pattern_spec(spec: dict, cat: dict, *, require_full_fields: bool, issues: list[dict]) -> str | None:
		raw_pat = str(spec.get('pattern') or '').strip()
		hit = Catalog(catalog=cat).lookup(raw_pat)
		r: str | None = None
		if None is hit:
			issues.append({'code': 'UNRECOGNIZED_ARCH_PATTERN', 'message': f'Unrecognized Software design pattern {raw_pat!r}; use a canonical name or alias from references/architecture/patterns-catalog.json'})
		else:
			r = str(hit['name'])
			raw_cat = str(spec.get('category') or '').strip().strip('`*').rstrip('.')
			hit_cat = str(hit['category'])
			if raw_cat and raw_cat.casefold() != hit_cat.casefold():
				issues.append({'code': 'MISMATCHED_ARCH_CATEGORY', 'message': f'Pattern {r} belongs to category {hit_cat}, not {raw_cat}'})
			if require_full_fields:
				missing = [f for f in SpecValidator.__REQUIRED_PATTERN_FIELDS if not str(spec.get(f) or '').strip()]
				if missing:
					joined = ', '.join(missing)
					issues.append({'code': 'INCOMPLETE_ARCH_SPEC_FIELDS', 'message': f'Pattern specification for {r} is missing required GoF field(s): {joined}'})
		return r
	# 2026-12-07 "Implement Tier-0 static symbol contract compiler for arch-prepare": https://github.com/dmitry-ai/harness/issues/575
	# 2026-12-07 "Implement taxonomic paradigm invariants and executable contract locks": https://github.com/dmitry-ai/harness/issues/581
	# @used-by :func:`agent_tools.arch.spec.extract_declared_participants()`
	# @used-by :meth:`Df.Harness.Arch.DeltaPinnedAudit.DeltaPinnedAudit.design_coparticipants()`
	# @used-by :meth:`Df.Harness.Arch.Evaluator.Evaluator.__evaluate_paradigm_invariants()`
	# @used-by :meth:`SpecValidator.validate()`
	# @used-by :meth:`test_df_harness_s11_wave2e_arch.DfHarnessArchWave2eTests.test_catalog_and_spec_validator_resolve_patterns_and_idiom_exceptions()`
	@staticmethod
	def extract_declared_participants(specs: list[dict]) -> list[str]:
		found: list[str] = []
		for spec in specs or ():
			if False is spec.get('selected', True):
				continue
			raw = str(spec.get('participants') or '')
			links = SpecValidator.extract_link_paths(raw)
			bt = SpecValidator.__BACKTICK_RE.findall(raw)
			tokens = [*links, *bt] if links or bt else SpecValidator.__IDENT_RE.findall(raw)
			for tok in tokens:
				cand = tok.strip().strip('.,;:')
				if cand and cand not in found:
					found.append(cand)
		return found
	# 2026-12-07 "Implement Tier-0 static symbol contract compiler for arch-prepare": https://github.com/dmitry-ai/harness/issues/575
	# @used-by :meth:`Df.Harness.Arch.SymbolContractVerifier.SymbolContractVerifier.extract_code_paths()`
	# @used-by :meth:`SpecValidator.extract_declared_participants()`
	@staticmethod
	def extract_link_paths(text: str) -> list[str]:
		found: list[str] = []
		for raw in SpecValidator.__LINK6_BLOB_RE.findall(text or ''):
			rel = raw.strip().replace('\\', '/').lstrip('./')
			if rel and rel not in found:
				found.append(rel)
		return found
	# 2026-12-07 "Implement taxonomic paradigm invariants and executable contract locks": https://github.com/dmitry-ai/harness/issues/581
	# 2026-12-08 "Extract acyclic code_size_ops and hook_budget_ops with Tier-0 AST manifest": https://github.com/dmitry-ai/harness/issues/612
	# @used-by :func:`agent_tools.arch.spec.extract_arch_specs()`
	# @used-by :meth:`Df.Harness.Arch.Evaluator.Evaluator.__evaluate_paradigm_invariants()`
	# @used-by :meth:`Df.Harness.Arch.ResponseUnitDigestSpecification.ResponseUnitDigestSpecification.__ancestor_slice_triggers()`
	# @used-by :meth:`Df.Harness.Arch.ResponseUnitDigestSpecification.ResponseUnitDigestSpecification.__is_candidate()`
	# @used-by :meth:`Df.Harness.Arch.SymbolContractVerifier.SymbolContractVerifier.verify()`
	# @used-by :meth:`SpecValidator.validate()`
	# @used-by :meth:`test_df_harness_s11_wave2e_arch.DfHarnessArchWave2eTests.test_catalog_and_spec_validator_resolve_patterns_and_idiom_exceptions()`
	@staticmethod
	def extract_specs(markdown_text: str) -> list[dict]:
		specs: list[dict] = []
		stack: list[tuple[int, str]] = []
		cur, section_state, in_fence, f_mark = (None, 'neutral', False, '')
		for line in (markdown_text or '').splitlines():
			in_fence, f_mark, is_f = SpecValidator.__update_fence(line.strip(), in_fence, f_mark)
			if not (is_f or in_fence):
				cur, section_state = SpecValidator.__step_extract_line(line, cur, specs, stack, section_state)
		if None is not cur:
			specs.append(cur)
		return SpecValidator.__finalize_selection(specs)
	# 2026-12-08 "Extract acyclic code_size_ops and hook_budget_ops with Tier-0 AST manifest": https://github.com/dmitry-ai/harness/issues/612
	# @used-by :meth:`Df.Harness.Arch.Evaluator.Evaluator.__scope_slice()`
	# @used-by :meth:`Df.Harness.Arch.PrePrepareStaticGate.PrePrepareStaticGate.check()`
	# @used-by :meth:`Df.Harness.Arch.PrePrepareStaticGate.PrePrepareStaticGate.prepare_artifacts()`
	# @used-by :meth:`Df.Harness.Grounding.EpistemicRegimeSpecification.EpistemicRegimeSpecification.__is_paradigm_scale()`
	# @used-by :meth:`test_paradigm_proxy_and_contrast_corpus.ParadigmProxyAndContrastCorpusTests.test_01_spec_validator_strips_en_and_ru_excluded_sections()`
	# @used-by :meth:`test_paradigm_proxy_and_contrast_corpus.ParadigmProxyAndContrastCorpusTests.test_05_cli_delta_audit_docs_and_spec_validator_heading_precision()`
	# @used-by :meth:`test_tier0_code_budget_and_ast_manifest.Tier0CodeBudgetAndAstManifestTests.test_02_selected_spec_markdown_and_symbol_contract_active_filtering()`
	@staticmethod
	def selected_spec_markdown(markdown_text: str) -> str:
		units = SpecValidator.__collect_md_units(markdown_text)
		sel_secs = {u['sec_id'] for u in units if 'spec' == u['kind'] and 'selected' == u['block_state']}
		non_sel_secs = {u['sec_id'] for u in units if 'spec' == u['kind'] and 'selected' != u['block_state']}
		drop_neutral = non_sel_secs - sel_secs if sel_secs else set()
		out: list[str] = []
		for u in units:
			if 'rejected' == u['sec_state'] or 'rejected' == u['block_state'] or (u['sec_id'] in drop_neutral and 'neutral' == u['sec_state']):
				continue
			if sel_secs and 'spec' == u['kind'] and 'selected' != u['block_state']:
				continue
			out.extend(u['lines'])
		return '\n'.join(out)
	# 2026-12-07 "Implement taxonomic paradigm invariants and executable contract locks": https://github.com/dmitry-ai/harness/issues/581
	# @used-by :func:`agent_tools.arch.spec.validate_arch_spec_markdown()`
	# @used-by :meth:`Df.Harness.Arch.DesignProxyEvaluator.DesignProxyEvaluator.response_unit_satisfied_by_design()`
	# @used-by :meth:`Df.Harness.Arch.Evaluator.Evaluator.__evaluate_tier0()`
	# @used-by :meth:`Df.Harness.Arch.IssueSpecHydrator.IssueSpecHydrator.__has_arch_spec()`
	# @used-by :meth:`Df.Harness.Arch.PrePrepareStaticGate.PrePrepareStaticGate.__filter_spec()`
	# @used-by :meth:`Df.Harness.Arch.PrePrepareStaticGate.PrePrepareStaticGate.check()`
	# @used-by :meth:`Df.Harness.Arch.PrePrepareStaticGate.PrePrepareStaticGate.prepare_artifacts()`
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.__build_package_payload()`
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.inspect_status()`
	# @used-by :meth:`Df.Harness.Arch.StrategicPivotValidator.StrategicPivotValidator.__check_spec_and_caps()`
	# @used-by :meth:`Df.Harness.Grounding.EpistemicRegimeSpecification.EpistemicRegimeSpecification.__validate_dominant_paradigm()`
	# @used-by :meth:`Df.Harness.Grounding.EpistemicRegimeSpecification.EpistemicRegimeSpecification.__validate_single_canonical()`
	# @used-by :meth:`Df.Harness.Issue.Linter.Linter.check_arch_policy()`
	# @used-by :meth:`test_df_harness_s11_wave2e_arch.DfHarnessArchWave2eTests.test_catalog_and_spec_validator_resolve_patterns_and_idiom_exceptions()`
	# @used-by :meth:`test_paradigm_invariants_and_contract_locks.ParadigmInvariantsAndContractLocksTests.test_03_spec_validator_bilingual_winner_only_gof_and_selected_participants()`
	# @used-by :meth:`test_paradigm_proxy_and_contrast_corpus.ParadigmProxyAndContrastCorpusTests.test_01_spec_validator_strips_en_and_ru_excluded_sections()`
	# @used-by :meth:`test_paradigm_proxy_and_contrast_corpus.ParadigmProxyAndContrastCorpusTests.test_05_cli_delta_audit_docs_and_spec_validator_heading_precision()`
	# @used-by :meth:`test_tier0_symbol_contract_verifier.Tier0SymbolContractVerifierTests.test_01_spec_validator_and_preprepare_extract_link6_blob_paths()`
	# @used-by :meth:`test_tier0_symbol_contract_verifier.Tier0SymbolContractVerifierTests.test_04_impact_manifest_builder_derives_deterministic_allowed_cross_imports()`
	def validate(self, text: str, *, require_full_fields: bool=True) -> dict:
		cat = Catalog.load() if None is self.__catalog else self.__catalog
		specs = SpecValidator.extract_specs(text)
		active = [s for s in specs if False is not s.get('selected', True)]
		issues: list[dict] = []
		patterns, idioms = SpecValidator.__collect_active_validation(active, cat, require_full_fields=require_full_fields, issues=issues)
		if not specs:
			issues.append({'code': 'MISSING_ARCH_PATTERN_SPEC', 'message': 'Architectural proposal lacks Software design pattern specification (Pattern, Category, Intent, Participants, Collaboration, Consequences, or idiom_exception per ARCH-1)'})
		elif not active:
			issues.append({'code': 'MISSING_SELECTED_ARCH_SPEC', 'message': 'All extracted pattern specifications are marked rejected; select one winning architecture with full ARCH-1 fields'})
		return {'valid': not issues and bool(patterns or idioms), 'specs': specs, 'patterns': patterns, 'participants': SpecValidator.extract_declared_participants(active), 'idiom_exceptions': idioms, 'issues': issues}
