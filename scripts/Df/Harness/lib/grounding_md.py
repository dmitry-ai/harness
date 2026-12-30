# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from urllib.parse import unquote, urlsplit
import re
# 2026-11-26 "Move repository and grounding subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/382
_DOC_HOST_PREFIXES = ('docs.', 'developer.', 'developers.', 'learn.', 'help.', 'support.', 'manual.', 'wiki.', 'devdocs.')
_DOC_HOST_SUFFIXES = ('.readthedocs.io', '.readthedocs.org')
_DOC_PATH_MARKERS = ('/docs/', '/documentation/', '/reference/', '/guide/', '/guides/', '/manual/', '/api/', '/wiki/', '/kb/', '/help/')
# 2026-12-07 "Implement HeadingNumberingSpecification with CommonMark parser fixes and consumer parity": https://github.com/dmitry-ai/harness/issues/585
_ATX_HEAD_RE = re.compile(r'^ {0,3}(#{1,6})(?:[ \t]+(.*?))?[ \t]*$')
# 2026-12-14 "Implement typed epistemic and Pareto candidate admissibility core": https://github.com/dmitry-ai/harness/issues/720
_AUX_HEAD_PATTERNS = (
	('excluded_checks', re.compile(r'(?i)^(?:excluded\s+checks|\u0438\u0441\u043a\u043b\u044e\u0447[\u0451\u0435]\u043d\u043d\u044b\u0435\s+\u043f\u0440\u043e\u0432\u0435\u0440\u043a\u0438)\b')),
	('excluded_options', re.compile(r'(?i)^(?:excluded\s+options|rejected\s+(?:options|alternatives)|\u043e\u0442\u043a\u043b\u043e\u043d[\u0451\u0435]\u043d\u043d\u044b\u0435\s+\u0432\u0430\u0440\u0438\u0430\u043d\u0442\u044b|\u0438\u0441\u043a\u043b\u044e\u0447[\u0451\u0435]\u043d\u043d\u044b\u0435\s+\u0432\u0430\u0440\u0438\u0430\u043d\u0442\u044b)\b')),
	('paradigm_matrix', re.compile(r'(?i)^(?:(?:architectural\s+)?paradigm\s+matrix|alternative\s+paradigms|\u043c\u0430\u0442\u0440\u0438\u0446\u0430\s+(?:\u0430\u0440\u0445\u0438\u0442\u0435\u043a\u0442\u0443\u0440\u043d\u044b\u0445\s+)?\u043f\u0430\u0440\u0430\u0434\u0438\u0433\u043c|\u0430\u043b\u044c\u0442\u0435\u0440\u043d\u0430\u0442\u0438\u0432\u043d\u044b\u0435\s+\u043f\u0430\u0440\u0430\u0434\u0438\u0433\u043c\u044b)\b')),
	('system_invariants', re.compile(r'(?i)^(?:(?:five\s+)?system\s+invariants|(?:\u043f\u044f\u0442\u044c\s+)?\u0441\u0438\u0441\u0442\u0435\u043c\u043d\u044b[\u0435\u0445]\s+\u0438\u043d\u0432\u0430\u0440\u0438\u0430\u043d\u0442)')),
)
_AUX_INLINE_PATTERNS = (
	('excluded_checks', re.compile(r'(?i)^(?:[-*+]\s+)?(?:\*\*|__)?(?:excluded\s+checks|\u0438\u0441\u043a\u043b\u044e\u0447[\u0451\u0435]\u043d\u043d\u044b\u0435\s+\u043f\u0440\u043e\u0432\u0435\u0440\u043a\u0438)(?:\*\*|__)?\s*:')),
	('excluded_options', re.compile(r'(?i)^(?:[-*+]\s+)?(?:\*\*|__)?(?:excluded\s+options|\u043e\u0442\u043a\u043b\u043e\u043d[\u0451\u0435]\u043d\u043d\u044b\u0435\s+\u0432\u0430\u0440\u0438\u0430\u043d\u0442\u044b|\u0438\u0441\u043a\u043b\u044e\u0447[\u0451\u0435]\u043d\u043d\u044b\u0435\s+\u0432\u0430\u0440\u0438\u0430\u043d\u0442\u044b)(?:\*\*|__)?\s*:')),
)
_BULLET_START_RE = re.compile(r'^\s*(?:[-*+]|\d+[.)])\s+')
_CLOSING_HASH_RE = re.compile(r'[ \t]+#+[ \t]*$')
_FENCE_OPEN_RE = re.compile(r'^ {0,3}(`{3,}|~{3,})(.*)$')
_HYP_TITLE_RE = re.compile(r'(?i)^(?:(?:H|\u0413)(?:-[A-Za-z0-9]+)*-\d+|(?:\u0433\u0438\u043f\u043e\u0442\u0435\u0437\u0430|hypothesis)\s*\d+)\b')
_ITEM_LINE_RE = re.compile(r'(?i)^(?:[-*+]|\d+[.)])\s+(?:\*\*|__|`)*(?:(?:H|M|\u0413|\u041c)(?:-[A-Za-z0-9]+)*-\d+|(?:\u0433\u0438\u043f\u043e\u0442\u0435\u0437\u0430|hypothesis|\u0441\u043f\u043e\u0441\u043e\u0431|\u043c\u0435\u0442\u043e\u0434|method|solution|\u0432\u0430\u0440\u0438\u0430\u043d\u0442)\s*\d+)\b')
_MET_TITLE_RE = re.compile(r'(?i)^(?:(?:M|\u041c)(?:-[A-Za-z0-9]+)*-\d+|(?:\u0441\u043f\u043e\u0441\u043e\u0431|\u043c\u0435\u0442\u043e\u0434|method|solution|\u0432\u0430\u0440\u0438\u0430\u043d\u0442)\s*\d+)\b')
_SUBHEAD_RE = re.compile(r'^ {0,3}(#{2,6})[ \t]+(.+?)[ \t]*$')
_TABLE_SEP_RE = re.compile(r'^\s*\|?\s*:?-{3,}:?\s*(?:\|\s*:?-{3,}:?\s*)+\|?\s*$|^\s*\|\s*:?-{3,}:?\s*\|\s*$')
_TOP_HEAD_RE = re.compile(r'^#\s+(\d+)\.?(?:\s+(.*))?$')
_YAML_KEY_RE = re.compile(r'^[A-Za-z_][A-Za-z0-9_-]*[ \t]*:')
_YAML_LINE_RE = re.compile(r'^(?:[ \t]*|[ \t]+.*|[ \t]*-[ \t]+.*|[A-Za-z_][A-Za-z0-9_-]*[ \t]*:.*)$')
# 2026-12-14 "Implement typed epistemic and Pareto candidate admissibility core": https://github.com/dmitry-ai/harness/issues/720
# @used-by :func:`_step_aux_heading()`
def _aux_heading_kind(title: str) -> str | None:
	from Df.Harness.Grounding.HeadingNumberingSpecification import HeadingNumberingSpecification
	body = HeadingNumberingSpecification.strip_heading_prefix(title)[1]
	return next((kind for kind, pat in _AUX_HEAD_PATTERNS if pat.search(body)), None)
# @used-by :func:`_open_inline_aux()`
def _aux_inline_kind(stripped: str) -> str | None:
	return next((kind for kind, pat in _AUX_INLINE_PATTERNS if pat.search(stripped)), None)
# 2026-12-07 "Implement HeadingNumberingSpecification with CommonMark parser fixes and consumer parity": https://github.com/dmitry-ai/harness/issues/585
# 2026-12-07 "Wire heading_numbering gate across Harness completion pipelines with fixture migration": https://github.com/dmitry-ai/harness/issues/586
# @used-by :func:`dfh_parse_explicit_items()`
def _classify_explicit_heading(raw: str) -> tuple[str | None, str]:
	from Df.Harness.Grounding.HeadingNumberingSpecification import HeadingNumberingSpecification
	m_atx = _ATX_HEAD_RE.match(raw)
	if None is m_atx:
		r: tuple[str | None, str] = (None, '')
	else:
		title = _CLOSING_HASH_RE.sub('', (m_atx.group(2) or '').strip()).strip()
		body = HeadingNumberingSpecification.strip_heading_prefix(title)[1]
		kind = 'hyp' if _HYP_TITLE_RE.match(body) else ('met' if _MET_TITLE_RE.match(body) else 'other')
		r = (kind, title)
	return r
# @used-by :func:`dfh_mask_fenced_lines()`
def _frontmatter_end_index(lines: list[str]) -> int:
	r = 0
	if 2 <= len(lines) and '---' == lines[0].strip():
		has_key = False
		for idx in range(1, len(lines)):
			st = lines[idx].strip()
			if st in ('---', '...'):
				r = idx + 1 if has_key else 0
				break
			if _ATX_HEAD_RE.match(lines[idx]) or (not _YAML_LINE_RE.match(lines[idx])):
				break
			has_key = has_key or bool(_YAML_KEY_RE.match(lines[idx]))
	return r
# 2026-12-14 "Implement typed epistemic and Pareto candidate admissibility core": https://github.com/dmitry-ai/harness/issues/720
# @used-by :func:`_step_aux_body()`
def _inline_continues(raw: str, inline_state: tuple[str, int, bool]) -> bool:
	st = raw.strip()
	indent = len(raw) - len(raw.lstrip(' \t'))
	_, base_indent, allow_bullets = inline_state
	return bool(st) and (indent > base_indent or (allow_bullets and bool(_BULLET_START_RE.match(raw))))
# @used-by :func:`dfh_mask_fenced_lines()`
def _is_closing_fence(raw: str, marker: str, width: int) -> bool:
	return bool(re.match(rf'^ {{0,3}}{re.escape(marker)}{{{width},}}[ \t]*$', raw))
# @used-by :func:`dfh_find_markdown_table_lines()`
def _is_table_header_pair(lines: list[tuple[int, str, bool]], idx: int) -> bool:
	_, raw, fenced = lines[idx]
	_, nxt, nxt_fenced = lines[idx + 1]
	stripped = raw.strip()
	return (not fenced) and (not nxt_fenced) and ('|' in stripped) and (not stripped.startswith('>')) and bool(_TABLE_SEP_RE.match(nxt))
# @used-by :func:`dfh_mask_fenced_lines()`
def _open_fence_info(raw: str) -> tuple[str, int] | None:
	m = _FENCE_OPEN_RE.match(raw)
	r: tuple[str, int] | None = None
	if None is not m:
		ch, info = (m.group(1)[0], m.group(2))
		if '~' == ch or '`' not in info:
			r = (ch, len(m.group(1)))
	return r
# 2026-12-14 "Implement typed epistemic and Pareto candidate admissibility core": https://github.com/dmitry-ai/harness/issues/720
# @used-by :func:`_step_aux_body()`
def _open_inline_aux(raw: str) -> tuple[str, int, bool] | None:
	st = raw.strip()
	hit = _aux_inline_kind(st)
	if None is hit:
		r: tuple[str, int, bool] | None = None
	else:
		indent = len(raw) - len(raw.lstrip(' \t'))
		after = st.split(':', 1)[1].strip('*_ \t') if ':' in st else ''
		r = (hit, indent, (not _BULLET_START_RE.match(raw)) and (not after))
	return r
# @used-by :func:`dfh_parse_section_items()`
def _parse_list_items(masked: list[tuple[int, str, bool]]) -> list[tuple[str, str]]:
	items: list[tuple[str, list[str]]] = []
	for _, raw, fenced in masked:
		if not fenced and _ITEM_LINE_RE.match(raw.strip()):
			items.append((raw.strip()[:60], [raw]))
		elif items:
			items[-1][1].append(raw)
	return [(k, '\n'.join(v)) for k, v in items]
# 2026-12-14 "Implement typed epistemic and Pareto candidate admissibility core": https://github.com/dmitry-ai/harness/issues/720
# @used-by :func:`_strip_aux_subsections()`
def _step_aux_body(ln: int, raw: str, kept: list[tuple[int, str, bool]], aux: list[tuple[str, list[str]]], skip_lvl: int | None, inline_state: tuple[str, int, bool] | None) -> tuple[str, int, bool] | None:
	r = inline_state
	if None is not skip_lvl:
		aux[-1][1].append(raw)
	elif None is not (opened := _open_inline_aux(raw)):
		r = opened
		aux.append((opened[0], [raw]))
	elif None is not inline_state and _inline_continues(raw, inline_state):
		aux[-1][1].append(raw)
	else:
		r = None
		kept.append((ln, raw, False))
	return r
# @used-by :func:`_strip_aux_subsections()`
def _step_aux_heading(ln: int, raw: str, m_atx: re.Match[str], kept: list[tuple[int, str, bool]], aux: list[tuple[str, list[str]]], skip_lvl: int | None) -> int | None:
	lvl = len(m_atx.group(1))
	title = _CLOSING_HASH_RE.sub('', (m_atx.group(2) or '').strip()).strip()
	eff_skip = None if None is not skip_lvl and lvl <= skip_lvl else skip_lvl
	if None is not eff_skip:
		aux[-1][1].append(raw)
		r: int | None = eff_skip
	elif None is not (kind := _aux_heading_kind(title)):
		aux.append((kind, [raw]))
		r = lvl
	else:
		kept.append((ln, raw, False))
		r = None
	return r
# @used-by :func:`dfh_extract_aux_subsections()`
# @used-by :func:`dfh_parse_explicit_items()`
# @used-by :func:`dfh_parse_section_items()`
# @used-by :func:`dfh_strip_aux_subsections()`
def _strip_aux_subsections(masked: list[tuple[int, str, bool]]) -> tuple[list[tuple[int, str, bool]], list[tuple[str, str]]]:
	kept: list[tuple[int, str, bool]] = []
	aux: list[tuple[str, list[str]]] = []
	skip_lvl: int | None = None
	inline_state: tuple[str, int, bool] | None = None
	for ln, raw, fenced in masked:
		if fenced:
			inline_state = None
			if None is not skip_lvl:
				aux[-1][1].append(raw)
			else:
				kept.append((ln, raw, True))
		elif None is not (m_atx := _ATX_HEAD_RE.match(raw)):
			inline_state = None
			skip_lvl = _step_aux_heading(ln, raw, m_atx, kept, aux, skip_lvl)
		else:
			inline_state = _step_aux_body(ln, raw, kept, aux, skip_lvl, inline_state)
	return (kept, [(k, '\n'.join(v)) for k, v in aux])
# @used-by :func:`agent_tools.statements.external_anchor_issues()`
# @used-by :meth:`Df.Harness.Aspect.Checks.Verify1EvidencePresenceCheck.Verify1EvidencePresenceCheck.__check_link()`
def dfh_external_anchor_issues(label: str, href: str, norm_url: str, observed_anchors: dict[str, set[str]], response: str) -> list[str]:
	errs: list[str] = []
	frag = urlsplit(href).fragment
	anchors = observed_anchors.get(norm_url)
	if frag and (not re.fullmatch(r'L\d+(?:-L?\d+)?', frag)) and (None is not anchors):
		if frag not in anchors and unquote(frag) not in anchors and ('anchor_exception' not in response):
			errs.append(f'VERIFY-1 / LINK-2: External link [{label}]({href}) references anchor "#{frag}" which is absent from the saved observation in \ua616/KB/Evidence')
	elif (not frag) and dfh_is_documentation_url(href) and anchors and ('anchor_exception' not in response):
		errs.append(f'VERIFY-1 / LINK-2: Documentation link [{label}]({href}) omits a section #anchor despite {len(anchors)} available anchor(s) in the saved observation (cite an exact #anchor or record anchor_exception)')
	return errs
# 2026-12-14 "Implement typed epistemic and Pareto candidate admissibility core": https://github.com/dmitry-ai/harness/issues/720
# @used-by :meth:`Df.Harness.Grounding.CandidateAdmissibilitySpecification.CandidateAdmissibilitySpecification.evaluate_aux_sections()`
# @used-by :meth:`Df.Harness.Grounding.EpistemicRegimeSpecification.EpistemicRegimeSpecification.__extract_paradigm_blocks()`
def dfh_extract_aux_subsections(body: str) -> list[tuple[str, str]]:
	return _strip_aux_subsections(dfh_mask_fenced_lines(body or ''))[1]
# @used-by :func:`agent_tools.statements._extract_top_sections()`
def dfh_extract_top_sections(text: str) -> dict[int, tuple[str, str]]:
	sections: dict[int, tuple[str, list[str]]] = {}
	cur: int | None = None
	for _, raw, fenced in dfh_mask_fenced_lines(text):
		m = _TOP_HEAD_RE.match(raw.strip()) if not fenced else None
		if None is not m:
			cur = int(m.group(1))
			sections[cur] = ((m.group(2) or '').strip(), [])
		elif None is not cur:
			sections[cur][1].append(raw)
	return {k: (title, '\n'.join(lines)) for k, (title, lines) in sections.items()}
# @used-by :func:`agent_tools.statements.find_markdown_table_lines()`
# @used-by :func:`dfh_markdown_table_issues()`
# @used-by :meth:`Df.Harness.Aspect.Checks.Doc4MarkdownTableCheck.Doc4MarkdownTableCheck.evaluate()`
# @used-by :meth:`Df.Harness.Issue.Linter.Linter.__check_body_blocks()`
def dfh_find_markdown_table_lines(text: str) -> list[int]:
	masked = dfh_mask_fenced_lines(text)
	hits: list[int] = []
	idx = 0
	while idx + 1 < len(masked):
		if _is_table_header_pair(masked, idx):
			hits.append(masked[idx][0])
			idx += 2
			while idx < len(masked) and (not masked[idx][2]) and ('|' in masked[idx][1]):
				idx += 1
		else:
			idx += 1
	return hits
# @used-by :func:`agent_tools.statements.is_documentation_url()`
# @used-by :func:`dfh_external_anchor_issues()`
def dfh_is_documentation_url(url: str) -> bool:
	parsed = urlsplit((url or '').strip())
	host = (parsed.hostname or '').lower()
	path = (parsed.path or '').lower()
	return host.startswith(_DOC_HOST_PREFIXES) or host.endswith(_DOC_HOST_SUFFIXES) or any((m in path for m in _DOC_PATH_MARKERS)) or (host in ('github.com', 'raw.githubusercontent.com') and path.endswith('.md'))
# @used-by :func:`Df.Harness.lib.cli_registry_handlers.dfh_exec_analysis_check()`
# @used-by :func:`agent_tools.statements.markdown_table_issues()`
# @used-by :meth:`Df.Harness.Grounding.CliCommandAuditor.CliCommandAuditor.audit_turn_gates()`
# @used-by :meth:`Df.Harness.Grounding.DfAnalysisValidator.DfAnalysisValidator.analysis_gate_issues()`
def dfh_markdown_table_issues(text: str) -> list[str]:
	return [f'DOC-4 Line {ln}: Markdown table detected; Markdown tables are forbidden by rule DOC-4 (rewrite as structured prose or a list).' for ln in dfh_find_markdown_table_lines(text)]
# 2026-12-07 "Implement HeadingNumberingSpecification with CommonMark parser fixes and consumer parity": https://github.com/dmitry-ai/harness/issues/585
# @used-by :func:`agent_tools.statements._mask_fenced_lines()`
# @used-by :func:`dfh_extract_aux_subsections()`
# @used-by :func:`dfh_extract_top_sections()`
# @used-by :func:`dfh_find_markdown_table_lines()`
# @used-by :func:`dfh_parse_explicit_items()`
# @used-by :func:`dfh_parse_section_items()`
# @used-by :func:`dfh_strip_aux_subsections()`
# @used-by :meth:`Df.Harness.Arch.AuditReportReceiptLedger.AuditReportReceiptLedger.__has_proposal_prose()`
# @used-by :meth:`Df.Harness.Arch.ParadigmInvariantSpecification.ParadigmInvariantSpecification.__strip_fenced()`
# @used-by :meth:`Df.Harness.Arch.ResponseUnitDigestSpecification.ResponseUnitDigestSpecification.__has_affirmative_m_line()`
# @used-by :meth:`Df.Harness.Arch.ResponseUnitDigestSpecification.ResponseUnitDigestSpecification.__has_proposal_markers()`
# @used-by :meth:`Df.Harness.Arch.SubtaskSliceSpecification.SubtaskSliceSpecification.__extract_slice_lines()`
# @used-by :meth:`Df.Harness.Arch.SubtaskSliceSpecification.SubtaskSliceSpecification.extract_child_slice_binding()`
# @used-by :meth:`Df.Harness.Arch.TriageIssuePolicy.TriageIssuePolicy.__extract_json_fences()`
# @used-by :meth:`Df.Harness.Arch.TriageIssuePolicy.TriageIssuePolicy.__strip_fenced()`
# @used-by :meth:`Df.Harness.Arch.TriageIssuePolicy.TriageIssuePolicy.__strip_lines()`
# @used-by :meth:`Df.Harness.Arch.TriageIssuePolicy.TriageIssuePolicy.has_solution_or_plan_body()`
# @used-by :meth:`Df.Harness.Arch.TriggerClassifier.TriggerClassifier.normalize_markdown_prose()`
# @used-by :meth:`Df.Harness.Artifact.CompositeDeliverableBuilder.CompositeDeliverableBuilder.__rewrite_chat_links()`
# @used-by :meth:`Df.Harness.Artifact.CompositeDeliverableBuilder.CompositeDeliverableBuilder.__rewrite_internal_anchors()`
# @used-by :meth:`Df.Harness.Artifact.CompositeDeliverableBuilder.CompositeDeliverableBuilder.__shift_artifact_body()`
# @used-by :meth:`Df.Harness.Aspect.Providers.HeadingTreeProvider.HeadingTreeProvider.requests_invoke_df_analysis()`
# @used-by :meth:`Df.Harness.Completion.BlockedReportPolicySpecification.BlockedReportPolicySpecification.__strip_fenced()`
# @used-by :meth:`Df.Harness.Gate.EphemeralArtifactLinkSpecification.EphemeralArtifactLinkSpecification.__iter_unmasked_uris()`
# @used-by :meth:`Df.Harness.Gate.PlanDeliverableSpecification.PlanDeliverableSpecification.__block_line_spans()`
# @used-by :meth:`Df.Harness.Gate.PlanDeliverableSpecification.PlanDeliverableSpecification.__has_structured_inline_plan()`
# @used-by :meth:`Df.Harness.Gate.RuleRatchetAnchorExtractor.RuleRatchetAnchorExtractor.extract_target_section()`
# @used-by :meth:`Df.Harness.Gate.RuleRatchetAnchorExtractor.RuleRatchetAnchorExtractor.split_prose_and_fences()`
# @used-by :meth:`Df.Harness.Gate.RuleRatchetAnchorExtractor.RuleRatchetAnchorExtractor.split_sections()`
# @used-by :meth:`Df.Harness.Git.DiffContractTokenExtractor.DiffContractTokenExtractor.strip_doc_noise()`
# @used-by :meth:`Df.Harness.Grounding.CandidateAdmissibilitySpecification.CandidateAdmissibilitySpecification.__extract_prohibitions()`
# @used-by :meth:`Df.Harness.Grounding.CandidateAdmissibilitySpecification.CandidateAdmissibilitySpecification.evaluate_aux_sections()`
# @used-by :meth:`Df.Harness.Grounding.CandidateItemParser.CandidateItemParser.__plain_text()`
# @used-by :meth:`Df.Harness.Grounding.CandidateItemParser.CandidateItemParser.parse_section_directives()`
# @used-by :meth:`Df.Harness.Grounding.ContinuationBlockerSpecification.ContinuationBlockerSpecification.active_blocker_text()`
# @used-by :meth:`Df.Harness.Grounding.EpistemicRegimeSpecification.EpistemicRegimeSpecification.__requests_ask_options()`
# @used-by :meth:`Df.Harness.Grounding.HeadingTreeParser.HeadingTreeParser.parse()`
# @used-by :meth:`Df.Harness.Issue.AtomicIssueContractSpecification.AtomicIssueContractSpecification.__extract_json_fences()`
# @used-by :meth:`Df.Harness.Issue.AtomicIssueContractSpecification.AtomicIssueContractSpecification.is_decomposition_required_text()`
# @used-by :meth:`Df.Harness.Issue.AtomicIssueContractSpecification.AtomicIssueContractSpecification.parse_leaf_passport()`
# @used-by :meth:`Df.Harness.Issue.CrossRepoIssueLinkageSpecification.CrossRepoIssueLinkageSpecification.__find_related_header_line()`
# @used-by :meth:`Df.Harness.Issue.CrossRepoIssueLinkageSpecification.CrossRepoIssueLinkageSpecification.extract_related_urls()`
# @used-by :meth:`Df.Harness.Issue.DiagnosticRepoScopeSpecification.DiagnosticRepoScopeSpecification.__strip_fenced()`
# @used-by :meth:`Df.Harness.Issue.Linter.Linter.__strip_fences_and_md_links()`
# @used-by :meth:`Df.Harness.Issue.OrphanTurnIssueSpecification.OrphanTurnIssueSpecification.__extract_json_fences()`
# @used-by :meth:`Df.Harness.Platform.Codex.TurnArtifactAdapter.TurnArtifactAdapter.__mask_code_preserving_offsets()`
def dfh_mask_fenced_lines(text: str) -> list[tuple[int, str, bool]]:
	raw_lines = (text or '').splitlines()
	fm_end = _frontmatter_end_index(raw_lines)
	out: list[tuple[int, str, bool]] = []
	marker, width = ('', 0)
	for idx, raw in enumerate(raw_lines, 1):
		if idx <= fm_end:
			out.append((idx, raw, True))
		elif marker:
			out.append((idx, raw, True))
			if _is_closing_fence(raw, marker, width):
				marker, width = ('', 0)
		else:
			opened = _open_fence_info(raw)
			if None is not opened:
				marker, width = opened
				out.append((idx, raw, True))
			else:
				out.append((idx, raw, False))
	return out
# 2026-12-07 "Implement HeadingNumberingSpecification with CommonMark parser fixes and consumer parity": https://github.com/dmitry-ai/harness/issues/585
# 2026-12-14 "Implement typed epistemic and Pareto candidate admissibility core": https://github.com/dmitry-ai/harness/issues/720
# @used-by :func:`agent_tools.statements._parse_explicit_items()`
# @used-by :meth:`Df.Harness.Aspect.Providers.HeadingTreeProvider.HeadingTreeProvider.__init__()`
# @used-by :meth:`Df.Harness.Aspect.Providers.HeadingTreeProvider.HeadingTreeProvider.general_items()`
# @used-by :meth:`Df.Harness.Grounding.ScatterBannerAuditor.ScatterBannerAuditor.__collect_candidates()`
def dfh_parse_explicit_items(text: str) -> tuple[list[tuple[str, str]], list[tuple[str, str]]]:
	hyps: list[tuple[str, list[str]]] = []
	mets: list[tuple[str, list[str]]] = []
	cur: list[str] | None = None
	filtered, _ = _strip_aux_subsections(dfh_mask_fenced_lines(text))
	for _, raw, fenced in filtered:
		kind, title = (None, '') if fenced else _classify_explicit_heading(raw)
		if 'hyp' == kind:
			hyps.append((title, [raw]))
			cur = hyps[-1][1]
		elif 'met' == kind:
			mets.append((title, [raw]))
			cur = mets[-1][1]
		elif 'other' == kind:
			cur = None
		elif None is not cur:
			cur.append(raw)
	return ([(k, '\n'.join(v)) for k, v in hyps], [(k, '\n'.join(v)) for k, v in mets])
# 2026-12-14 "Implement typed epistemic and Pareto candidate admissibility core": https://github.com/dmitry-ai/harness/issues/720
# @used-by :func:`agent_tools.statements._parse_section_items()`
# @used-by :meth:`Df.Harness.Aspect.Checks.Doc3MethodsCheck.Doc3MethodsCheck.__evaluate_problem_blocks()`
# @used-by :meth:`Df.Harness.Aspect.Providers.HeadingTreeProvider.HeadingTreeProvider.block_entries()`
# @used-by :meth:`Df.Harness.Grounding.ScatterBannerAuditor.ScatterBannerAuditor.__collect_candidates()`
def dfh_parse_section_items(body: str) -> list[tuple[str, str]]:
	masked, _ = _strip_aux_subsections(dfh_mask_fenced_lines(body))
	levels = [len(m.group(1)) for _, raw, fenced in masked if (not fenced) and (m := _SUBHEAD_RE.match(raw.strip()))]
	if not levels:
		r = _parse_list_items(masked)
	else:
		top_lvl = min(levels)
		items: list[tuple[str, list[str]]] = []
		for _, raw, fenced in masked:
			m = _SUBHEAD_RE.match(raw.strip()) if not fenced else None
			if None is not m and len(m.group(1)) == top_lvl:
				items.append((m.group(2).strip(), [raw]))
			elif items:
				items[-1][1].append(raw)
		r = [(k, '\n'.join(v)) for k, v in items]
	return r
# 2026-12-14 "Implement typed epistemic and Pareto candidate admissibility core": https://github.com/dmitry-ai/harness/issues/720
# @used-by :meth:`Df.Harness.Arch.Evaluator.Evaluator.__scope_slice()`
# @used-by :meth:`Df.Harness.Grounding.EpistemicRegimeSpecification.EpistemicRegimeSpecification.__is_paradigm_scale()`
# @used-by :meth:`Df.Harness.Grounding.ScatterBannerAuditor.ScatterBannerAuditor.__parse_standalone()`
def dfh_strip_aux_subsections(body: str) -> str:
	kept, _ = _strip_aux_subsections(dfh_mask_fenced_lines(body or ''))
	return '\n'.join((raw for _, raw, _ in kept))