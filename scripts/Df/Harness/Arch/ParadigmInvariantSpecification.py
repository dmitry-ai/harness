# 2026-12-07 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-07 "Implement taxonomic paradigm invariants and executable contract locks": https://github.com/dmitry-ai/harness/issues/581
from __future__ import annotations
from collections.abc import Sequence
from pathlib import Path
from typing import Any
import re
import tempfile
from Df.Harness.Arch.SymbolContractVerifier import SymbolContractVerifier
from Df.Harness.Arch.TriggerClassifier import TriggerClassifier
class ParadigmInvariantSpecification:
	BOUNDARY_CLASSES = frozenset({
		'contract_boundary_encapsulation',
		'data_source_of_truth',
		'declarative_policy_spec',
		'event_receipt_ledger',
		'process_phase_isolation',
		'runtime_syntax_parser',
		'state_lifecycle_protocol',
		'static_compile_time_verifier',
	})
	CANONICAL_INVARIANTS = (
		'source_of_truth_boundary',
		'external_spec_conformance',
		'producer_consumer_roundtrip',
		'liveness_no_self_lock',
		'runtime_budget',
	)
	INVARIANT_STATUSES = frozenset({'not_applicable', 'satisfied', 'violated'})
	MIN_ALTERNATIVES = 3
	MIN_BOUNDARY_CLASSES = 3
	MIN_RATIONALE_CHARS = 20
	__ATX_RE = re.compile(r'^(#{1,6})\s+(.+?)\s*$')
	__BOUNDARY_PATTERNS = (
		('event_receipt_ledger', re.compile(r'(?i)\b(?:receipt|ledger|journal|event[\s-]+log|audit[\s-]+log|\u043a\u0432\u0438\u0442\u0430\u043d\u0446|\u0436\u0443\u0440\u043d\u0430\u043b)\b')),
		('static_compile_time_verifier', re.compile(r'(?i)\b(?:ast|static|compile|tier-0|preflight|xref|type[\s-]+check|\u0441\u0442\u0430\u0442\u0438\u0447\u0435\u0441\u043a|\u043a\u043e\u043c\u043f\u0438\u043b)\b')),
		('process_phase_isolation', re.compile(r'(?i)\b(?:worktree|subagent|clean-room|phase[\s-]+split|triage_only|sandbox|process[\s-]+isolation|\u0442\u0440\u0438\u0430\u0436|\u0447\u0438\u0441\u0442\u044b\u0439\s+\u043a\u043e\u043d\u0442\u0435\u043a\u0441\u0442|\u0438\u0437\u043e\u043b\u044f\u0446\u0438)\b')),
		('data_source_of_truth', re.compile(r'(?i)\b(?:source[\s-]+of[\s-]+truth|memento|snapshot|single[\s-]+source|database|repository|storage|\u0438\u0441\u0442\u043e\u0447\u043d\u0438\u043a\s+\u0438\u0441\u0442\u0438\u043d\u044b|\u0441\u043d\u0438\u043c\u043e\u043a)\b')),
		('contract_boundary_encapsulation', re.compile(r'(?i)\b(?:proxy|facade|adapter|gateway|encapsulat|contract[\s-]+boundary|wrapper|\u043f\u0440\u043e\u043a\u0441\u0438|\u0444\u0430\u0441\u0430\u0434|\u0438\u043d\u043a\u0430\u043f\u0441\u0443\u043b)\b')),
		('state_lifecycle_protocol', re.compile(r'(?i)\b(?:state[\s-]+machine|lifecycle|lease|lock|retry|circuit|handshake|\u0436\u0438\u0437\u043d\u0435\u043d\u043d\u044b\u0439\s+\u0446\u0438\u043a\u043b|\u0431\u043b\u043e\u043a\u0438\u0440\u043e\u0432\u043a)\b')),
		('declarative_policy_spec', re.compile(r'(?i)\b(?:policy|specification|predicate|declarative|catalog|schema|\u0441\u043f\u0435\u0446\u0438\u0444\u0438\u043a\u0430\u0446|\u043f\u0440\u0435\u0434\u0438\u043a\u0430\u0442|\u043f\u043e\u043b\u0438\u0442\u0438\u043a)\b')),
		('runtime_syntax_parser', re.compile(r'(?i)\b(?:regex|regexp|shlex|str\.split|split|lexer|parser|tokeniz|grammar|fsm|scraping|\u0440\u0435\u0433\u0443\u043b\u044f\u0440|\u043f\u0430\u0440\u0441\u0435\u0440|\u043b\u0435\u043a\u0441\u0435\u0440)\b')),
	)
	__EXPLICIT_TAG_RE = re.compile(r'(?i)(?:boundary(?:\s+class)?|\u043a\u043b\u0430\u0441\u0441\s+\u0433\u0440\u0430\u043d\u0438\u0446\u044b)\s*:\s*`?([A-Za-z0-9_]+)`?')
	__INVARIANTS_HEAD_RE = re.compile(r'(?i)^(?:five\s+)?system\s+invariants\b|^(?:\u043f\u044f\u0442\u044c\s+)?\u0441\u0438\u0441\u0442\u0435\u043c\u043d\u044b[\u0435\u0445]\s+\u0438\u043d\u0432\u0430\u0440\u0438\u0430\u043d\u0442')
	__LIST_ITEM_RE = re.compile(r'^ {0,2}(?:[-*+]|\d+[.)])\s+(.+)$')
	__MATRIX_HEAD_RE = re.compile(r'(?i)^(?:architectural\s+)?paradigm\s+matrix\b|^alternative\s+paradigms\b|^\u043c\u0430\u0442\u0440\u0438\u0446\u0430\s+(?:\u0430\u0440\u0445\u0438\u0442\u0435\u043a\u0442\u0443\u0440\u043d\u044b\u0445\s+)?\u043f\u0430\u0440\u0430\u0434\u0438\u0433\u043c|^\u0430\u043b\u044c\u0442\u0435\u0440\u043d\u0430\u0442\u0438\u0432\u043d\u044b\u0435\s+\u043f\u0430\u0440\u0430\u0434\u0438\u0433\u043c\u044b')
	__NA_MARKER_RE = re.compile(r'(?i)\b(?:not_applicable|not\s+applicable|n/a|\u043d\u0435\u043f\u0440\u0438\u043c\u0435\u043d\u0438\u043c\u043e)\b')
	# 2026-12-22 "Implement ReviewerIsolationPreToolGate and Tier-0 anti-strawman enforcement": https://github.com/dmitry-ai/harness/issues/816
	__SELECTED_RE = re.compile(r'(?i)^\s*(?:(?:[-*+]|\d+[.)])\s+)?(?:\*\*|__)?(?:(?:selected|\u0432\u044b\u0431\u0440\u0430\u043d\w*)(?:\*\*|__)?\s*[:\u2014\u2013(-]|[^:\n]{1,80}\((?!not\s+)(?:selected|\u0432\u044b\u0431\u0440\u0430\u043d\w*)\))')
	__STRAWMAN_RE = re.compile(r'(?i)\b(?:docs?-only|documentation[- ]only|prompt[- ]only|do[- ]nothing|no[- ]enforcement|manual[- ]discipline|rely\s+on\s+memory|already[- ]refuted|sparring[- ]card)\b|\u0442\u043e\u043b\u044c\u043a\u043e\s+\u0434\u043e\u043a\u0443\u043c\u0435\u043d\u0442|\u043d\u0438\u0447\u0435\u0433\u043e\s+\u043d\u0435\s+\u0434\u0435\u043b\u0430\u0442\u044c|\u043d\u0430\u0434\u0435\u044f\u0442\u044c\u0441\u044f\s+\u043d\u0430\s+\u043f\u0430\u043c\u044f\u0442\u044c')
	# 2026-12-07 "Implement HeadingNumberingSpecification with CommonMark parser fixes and consumer parity": https://github.com/dmitry-ai/harness/issues/585
	__SUB_HEAD_RE = re.compile(r'^#{2,6}\s+(.+?)\s*$')
	# @used-by :meth:`ParadigmInvariantSpecification.__validate_matrix()`
	# @used-by :meth:`ParadigmInvariantSpecification.extract_declared_alternatives()`
	@classmethod
	def __classify_alternative(cls, item: str) -> tuple[str | None, str | None]:
		m_tag = cls.__EXPLICIT_TAG_RE.search(item)
		if None is not m_tag:
			tok = m_tag.group(1).strip().lower()
			r: tuple[str | None, str | None] = (tok, None) if tok in cls.BOUNDARY_CLASSES else (None, f'UNKNOWN_BOUNDARY_CLASS: {tok!r} is not a canonical boundary class')
		else:
			low = item.lower()
			direct = next((cid for cid in sorted(cls.BOUNDARY_CLASSES) if re.search(rf'\b{re.escape(cid)}\b', low)), None)
			inferred = direct if None is not direct else next((cid for cid, pat in cls.__BOUNDARY_PATTERNS if pat.search(item)), None)
			r = (inferred, None)
		return r
	# @used-by :meth:`ParadigmInvariantSpecification.__evaluate_scope_signals()`
	@staticmethod
	def __collect_prod_modules(spec_text: str, target_rels: Sequence[str], declared_participants: Sequence[str]) -> list[str]:
		raw = (*target_rels, *declared_participants, *SymbolContractVerifier.extract_code_paths(spec_text))
		out: list[str] = []
		for item in raw:
			rel = str(item or '').strip().replace('\\', '/').lstrip('./')
			if rel.endswith('.py') and (not rel.startswith(('tests/', '\ua616/', '\ua66e/'))) and rel not in out:
				out.append(rel)
		return sorted(out)
	# @used-by :meth:`ParadigmInvariantSpecification.is_required()`
	@classmethod
	def __evaluate_scope_signals(cls, spec_text: str, target_rels: Sequence[str], declared_participants: Sequence[str], repo: Path | None, workspace_root: Path | None) -> tuple[bool, list[str]]:
		in_temp = (None is not workspace_root and cls.__is_in_tempdir(workspace_root)) or (None is workspace_root and None is not repo and cls.__is_in_tempdir(repo)) or (None is workspace_root and None is repo)
		if in_temp:
			r: tuple[bool, list[str]] = (False, [])
		else:
			mods = cls.__collect_prod_modules(spec_text, target_rels, declared_participants)
			reasons = ['multi_module_design'] if 3 <= len(mods) else []
			if any((cls.__is_registry_or_hook(m) for m in mods)):
				reasons.append('registry_or_hook_design')
			r = (bool(reasons), reasons)
		return r
	# @used-by :meth:`ParadigmInvariantSpecification.__validate_matrix()`
	# @used-by :meth:`ParadigmInvariantSpecification.extract_declared_alternatives()`
	@classmethod
	def __extract_alternatives(cls, section: str) -> list[str]:
		lines = section.splitlines()
		blocks = cls.__split_blocks(lines, cls.__SUB_HEAD_RE)
		if not blocks:
			blocks = cls.__split_blocks(lines, cls.__LIST_ITEM_RE)
		return blocks
	# 2026-12-07 "Implement HeadingNumberingSpecification with CommonMark parser fixes and consumer parity": https://github.com/dmitry-ai/harness/issues/585
	# @used-by :meth:`ParadigmInvariantSpecification.evaluate()`
	# @used-by :meth:`ParadigmInvariantSpecification.extract_declared_alternatives()`
	# @used-by :meth:`ParadigmInvariantSpecification.is_required()`
	@classmethod
	def __extract_section(cls, clean: str, head_re: re.Pattern[str]) -> str:
		from Df.Harness.Grounding.HeadingNumberingSpecification import HeadingNumberingSpecification
		lines = clean.splitlines()
		buf: list[str] = []
		cap_lvl: int | None = None
		for ln in lines:
			m = cls.__ATX_RE.match(ln.strip())
			if None is not m:
				lvl = len(m.group(1))
				if None is not cap_lvl and lvl <= cap_lvl:
					break
				if None is cap_lvl and head_re.search(HeadingNumberingSpecification.strip_heading_prefix(m.group(2).strip())[1]):
					cap_lvl = lvl
					continue
			if None is not cap_lvl:
				buf.append(ln)
		return '\n'.join(buf).strip()
	# @used-by :meth:`ParadigmInvariantSpecification.__evaluate_scope_signals()`
	@staticmethod
	def __is_in_tempdir(path: Path) -> bool:
		try:
			r = Path(path).resolve().is_relative_to(Path(tempfile.gettempdir()).resolve())
		except (OSError, ValueError):
			r = False
		return r
	# @used-by :meth:`ParadigmInvariantSpecification.__evaluate_scope_signals()`
	@staticmethod
	def __is_registry_or_hook(rel: str) -> bool:
		norm = rel.replace('\\', '/').lower()
		return any((norm.endswith(h) for h in TriggerClassifier.REGISTRY_PATH_HINTS)) or '/gates/' in f'/{norm}' or norm.endswith('hooks.json')
	# 2026-12-14 "Implement acyclic Arch proxy enforcement for read-only paradigm invariants and contrast replay": https://github.com/dmitry-ai/harness/issues/724
	# @used-by :meth:`ParadigmInvariantSpecification.is_required()`
	@staticmethod
	def __is_regression_escalated(spec_text: str, workspace_root: Path | None) -> bool:
		if (None is workspace_root) or (not spec_text):
			r = False
		else:
			from Df.Harness.Arch.RegressionGenealogySpecification import RegressionGenealogySpecification
			r = bool(RegressionGenealogySpecification.evaluate_markdown(spec_text, workspace_root=workspace_root)['escalated'])
		return r
	# @used-by :meth:`ParadigmInvariantSpecification.__extract_alternatives()`
	@staticmethod
	def __split_blocks(lines: list[str], start_re: re.Pattern[str]) -> list[str]:
		blocks: list[str] = []
		cur: list[str] = []
		for ln in lines:
			if start_re.match(ln):
				if cur:
					blocks.append('\n'.join(cur).strip())
				cur = [ln]
			elif cur and ln.strip():
				cur.append(ln)
		if cur:
			blocks.append('\n'.join(cur).strip())
		return [b for b in blocks if b]
	# 2026-12-14 "Implement acyclic Arch proxy enforcement for read-only paradigm invariants and contrast replay": https://github.com/dmitry-ai/harness/issues/724
	# @used-by :meth:`ParadigmInvariantSpecification.evaluate()`
	# @used-by :meth:`ParadigmInvariantSpecification.extract_declared_alternatives()`
	# @used-by :meth:`ParadigmInvariantSpecification.is_required()`
	@staticmethod
	def __strip_fenced(text: str | None) -> str:
		from Df.Harness.lib.grounding_md import dfh_mask_fenced_lines
		return '\n'.join(('' if fenced else raw for _, raw, fenced in dfh_mask_fenced_lines(text or '')))
	# @used-by :meth:`ParadigmInvariantSpecification.__validate_invariants()`
	@classmethod
	def __strip_invariant_rationale(cls, raw_tail: str) -> tuple[bool, str]:
		tail = raw_tail.lstrip('`*:\u2014\u2013- \t')
		is_na = bool(cls.__NA_MARKER_RE.search(tail))
		cleaned = cls.__NA_MARKER_RE.sub('', tail) if is_na else tail
		rationale = ' '.join(cleaned.lstrip('`*:\u2014\u2013- \t').split())
		return (is_na, rationale)
	# @used-by :meth:`ParadigmInvariantSpecification.evaluate()`
	@classmethod
	def __validate_invariants(cls, section: str) -> tuple[list[str], dict[str, dict[str, Any]]]:
		errs: list[str] = []
		parsed: dict[str, dict[str, Any]] = {}
		lines = section.splitlines()
		for inv in cls.CANONICAL_INVARIANTS:
			pat = re.compile(rf'\b{re.escape(inv)}\b')
			hit = next((ln for ln in lines if pat.search(ln)), None)
			if None is hit:
				errs.append(f'MISSING_SYSTEM_INVARIANT: {inv} must be documented under ## System Invariants')
			else:
				m = pat.search(hit)
				is_na, rat = cls.__strip_invariant_rationale(hit[m.end():] if None is not m else '')
				parsed[inv] = {'not_applicable': is_na, 'rationale_len': len(rat)}
				if cls.MIN_RATIONALE_CHARS > len(rat):
					errs.append(f'SHALLOW_SYSTEM_INVARIANT: {inv} rationale must be >= {cls.MIN_RATIONALE_CHARS} characters (got {len(rat)})')
		return (errs, parsed)
	# 2026-12-22 "Implement ReviewerIsolationPreToolGate and Tier-0 anti-strawman enforcement": https://github.com/dmitry-ai/harness/issues/816
	# @used-by :meth:`ParadigmInvariantSpecification.__validate_matrix()`
	@classmethod
	def __strawman_error(cls, item: str) -> str | None:
		r: str | None = None
		if not cls.__SELECTED_RE.search(item):
			m = cls.__STRAWMAN_RE.search(item)
			if None is not m:
				r = f'STRAWMAN_ALTERNATIVE: ## Paradigm Matrix alternative uses non-viable decoy token ({m.group(0)!r}); replace with a genuine orthogonal engineering paradigm'
		return r
	# @used-by :meth:`ParadigmInvariantSpecification.evaluate()`
	@classmethod
	def __validate_matrix(cls, section: str) -> tuple[list[str], list[str], int]:
		errs: list[str] = []
		alts = cls.__extract_alternatives(section)
		classes: list[str] = []
		for item in alts:
			cid, unk = cls.__classify_alternative(item)
			if None is not unk:
				errs.append(unk)
			elif None is not cid and cid not in classes:
				classes.append(cid)
			straw = cls.__strawman_error(item)
			if None is not straw:
				errs.append(straw)
		if cls.MIN_ALTERNATIVES > len(alts):
			errs.append(f'MISSING_PARADIGM_MATRIX: ## Paradigm Matrix requires >= {cls.MIN_ALTERNATIVES} alternatives (found {len(alts)})')
		elif cls.MIN_BOUNDARY_CLASSES > len(classes):
			errs.append(f'DEGENERATE_PARADIGM_MATRIX: ## Paradigm Matrix requires >= {cls.MIN_BOUNDARY_CLASSES} distinct taxonomic boundary classes (found {len(classes)}: {sorted(classes)})')
		return (errs, sorted(classes), len(alts))
	# 2026-12-08 "Implement worktree single-pass audit, factual claim verifier, and ADR precedent store": https://github.com/dmitry-ai/harness/issues/613
	# 2026-12-14 "Implement acyclic Arch proxy enforcement for read-only paradigm invariants and contrast replay": https://github.com/dmitry-ai/harness/issues/724
	# @used-by :meth:`Df.Harness.Arch.Evaluator.Evaluator.__evaluate_paradigm_invariants()`
	# @used-by :meth:`Df.Harness.Arch.PrePrepareStaticGate.PrePrepareStaticGate.check()`
	# @used-by :meth:`Df.Harness.Grounding.EpistemicRegimeSpecification.EpistemicRegimeSpecification.__validate_dominant_paradigm()`
	# @used-by :meth:`test_arch_m92_wt2_isolation_gate.ArchM92Wt2IsolationGateTests.test_03_paradigm_matrix_tier0_strawman_rejection_and_remediation_stagnation()`
	# @used-by :meth:`test_heading_numbering.HeadingNumberingTests.test_05_arch_grounding_cli_review_workflow_consumer_roundtrip()`
	# @used-by :meth:`test_paradigm_invariants_and_contract_locks.ParadigmInvariantsAndContractLocksTests.test_01_paradigm_matrix_taxonomic_orthogonality_invariants_and_scoped_activation()`
	@classmethod
	def evaluate(cls, kind: str, spec_text: str | None, *, target_rels: Sequence[str]=(), declared_participants: Sequence[str]=(), repo: Path | None=None, workspace_root: Path | None=None, strict: bool | None=None, unified_design: bool=False, scope_text: str | None=None) -> dict[str, Any]:
		req, reasons = cls.is_required(kind, spec_text, target_rels=target_rels, declared_participants=declared_participants, repo=repo, workspace_root=workspace_root, strict=strict, unified_design=unified_design, scope_text=scope_text)
		if not req:
			r: dict[str, Any] = {'required': False, 'valid': True, 'reasons': [], 'violations': [], 'alternative_count': 0, 'distinct_boundary_classes': [], 'invariants': {}}
		else:
			clean = cls.__strip_fenced(spec_text)
			mat_errs, classes, alt_cnt = cls.__validate_matrix(cls.__extract_section(clean, cls.__MATRIX_HEAD_RE))
			inv_errs, inv_map = cls.__validate_invariants(cls.__extract_section(clean, cls.__INVARIANTS_HEAD_RE))
			viols = [*mat_errs, *inv_errs]
			r = {'required': True, 'valid': not viols, 'reasons': reasons, 'violations': viols, 'alternative_count': alt_cnt, 'distinct_boundary_classes': classes, 'invariants': inv_map}
		return r
	# 2026-12-14 "Implement acyclic Arch proxy enforcement for read-only paradigm invariants and contrast replay": https://github.com/dmitry-ai/harness/issues/724
	# @used-by :meth:`Df.Harness.Arch.PivotDivergenceSpecification.PivotDivergenceSpecification.selected_boundary_class()`
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.__attach_optional_extras()`
	# @used-by :meth:`test_paradigm_proxy_and_contrast_corpus.ParadigmProxyAndContrastCorpusTests.test_03_strawman_contract_adr_precedent_declared_alternatives_and_acyclic_arch()`
	@classmethod
	def extract_declared_alternatives(cls, spec_text: str | None) -> list[dict[str, Any]]:
		out: list[dict[str, Any]] = []
		if spec_text:
			clean = cls.__strip_fenced(spec_text)
			mat_sec = cls.__extract_section(clean, cls.__MATRIX_HEAD_RE)
			for item in cls.__extract_alternatives(mat_sec):
				cid, _ = cls.__classify_alternative(item)
				title = item.splitlines()[0].strip()[:120]
				out.append({'title': title, 'boundary_class': cid, 'text': item})
		return out
	# 2026-12-08 "Implement worktree single-pass audit, factual claim verifier, and ADR precedent store": https://github.com/dmitry-ai/harness/issues/613
	# 2026-12-14 "Implement acyclic Arch proxy enforcement for read-only paradigm invariants and contrast replay": https://github.com/dmitry-ai/harness/issues/724
	# @used-by :meth:`Df.Harness.Grounding.EpistemicRegimeSpecification.EpistemicRegimeSpecification.__is_paradigm_scale()`
	# @used-by :meth:`ParadigmInvariantSpecification.evaluate()`
	@classmethod
	def is_required(cls, kind: str, spec_text: str | None, *, target_rels: Sequence[str]=(), declared_participants: Sequence[str]=(), repo: Path | None=None, workspace_root: Path | None=None, strict: bool | None=None, unified_design: bool=False, scope_text: str | None=None) -> tuple[bool, list[str]]:
		if ('design' != kind and (not unified_design)) or (not spec_text):
			r: tuple[bool, list[str]] = (False, [])
		else:
			clean = cls.__strip_fenced(spec_text)
			has_explicit = bool(cls.__extract_section(clean, cls.__MATRIX_HEAD_RE) or cls.__extract_section(clean, cls.__INVARIANTS_HEAD_RE))
			scope_src = spec_text if None is scope_text else scope_text
			if has_explicit:
				r = (True, ['explicit_paradigm_sections'])
			elif False is strict:
				r = (False, [])
			elif True is strict:
				r = (True, ['strict_mode'])
			elif cls.__is_regression_escalated(scope_src, workspace_root):
				r = (True, ['regression_genealogy_escalated'])
			else:
				r = cls.__evaluate_scope_signals(scope_src, target_rels, declared_participants, repo, workspace_root)
		return r
