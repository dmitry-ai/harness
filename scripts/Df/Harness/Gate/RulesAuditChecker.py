# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
# 2026-12-27 "Implement trigger-aware RulesBudgetPolicy for always_on and model_decision rules": https://github.com/dmitry-ai/harness/issues/1002
from Df.Harness.Gate.RulesBudgetPolicy import RulesBudgetPolicy
# 2026-12-28
# "Project Codex-free OpenCode workspace AGENTS.md adapter in NativeBuilder":
# https://github.com/dmitry-ai/harness/issues/1157
from Df.Harness.Gate.RulesManifest import RulesManifest
from agent_tools import links
import re
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
class RulesAuditChecker:
	# 2026-12-27 "Implement trigger-aware RulesBudgetPolicy for always_on and model_decision rules": https://github.com/dmitry-ai/harness/issues/1002
	DEFAULT_POLICY = RulesBudgetPolicy()
	FENCE_RE = re.compile(r'```[\s\S]*?```')
	HTML_COMMENT_RE = re.compile(r'<!--[\s\S]*?-->')
	MAX_ALWAYS_ON_BYTES = DEFAULT_POLICY.max_always_on_bytes
	MAX_ALWAYS_ON_FILE_BYTES = DEFAULT_POLICY.max_always_on_file_bytes
	MAX_ALWAYS_ON_TOKENS = DEFAULT_POLICY.max_always_on_tokens
	MAX_MODEL_DECISION_FILE_BYTES = DEFAULT_POLICY.max_model_decision_file_bytes
	MAX_RULE_FILE_BYTES = MAX_ALWAYS_ON_FILE_BYTES
	WORKSPACE_AUTO_FILES = ('AGENTS.md', 'GEMINI.md')
	__BACKTICK_DOC_RE = re.compile(r'`((?:scripts|references|skills|platforms)/[^`\s]+|runtime\.json|paths\.json|validate_links\.py)`')
	__BARE_LEAD_RE = re.compile(r'^(?:see|read|check|refer\s+to|consult|also\s+see)\s+', re.I)
	__CONTEXT_HINT_RE = re.compile(r'\b(?:when|before|after|only|for\s+(?:the|a|any|all|turning|creating|editing|handling|resolving|validating|checking|running)|unless|whenever|during|per|via|defined\s+in|documented\s+in|configured\s+in)\b', re.I)
	__FENCE_BLOCK_RE = re.compile(r'```[^\n]*\n([\s\S]*?)```')
	__MD_DOC_LINK_RE = re.compile(r'\[[^\]]+\]\(\s*<?\.\./[^)>\s]+>?\s*\)')
	# 2026-12-17 "Codify PowerShell 5.1 prohibition in shared rules and enforce addon parity": https://github.com/dmitry-ai/harness/issues/778
	__PROHIBITIVE_PROSE_RE = re.compile(r"\b(?:avoid|ban(?:ned)?|disallow(?:ed)?|do\s+not|don't|forbid(?:den)?|instead\s+of|never|not\s+use|prohibit(?:ed)?|reject(?:s|ed)?)\b", re.I)
	__STALE_ALL_ALWAYS_RE = re.compile(r'all\s+shared\s+rules\s+remain\s+`?always_on`?', re.I)
	__STALE_ANSWER_MD_RE = re.compile(r'scratch/answer\.md\b')
	# 2026-12-17 "Codify PowerShell 5.1 prohibition in shared rules and enforce addon parity": https://github.com/dmitry-ai/harness/issues/778
	__UNSAFE_GH_RELEASE_RE = re.compile(r'gh\s+release\s+(?:create|edit)[^\n]*--title\s+""', re.I)
	__VAGUE_TAIL_RE = re.compile(r'\bfor\s+(?:details|more\s+info(?:rmation)?|reference)\b', re.I)
	# 2026-12-27 "Implement trigger-aware RulesBudgetPolicy for always_on and model_decision rules": https://github.com/dmitry-ai/harness/issues/1002
	# @used-by :meth:`Df.Harness.Gate.RulesAuditor.RulesAuditor.audit()`
	def __init__(self, entries: list[dict], workspace_files: list[dict], primary: Path, *, max_file_bytes: int | None=None, max_always_on_bytes: int=MAX_ALWAYS_ON_BYTES, max_always_on_tokens: int=MAX_ALWAYS_ON_TOKENS) -> None:
		self.__entries = entries
		self.__workspace_files = workspace_files
		self.__primary = primary
		self.__policy = RulesBudgetPolicy.from_overrides(max_file_bytes=max_file_bytes, max_always_on_bytes=max_always_on_bytes, max_always_on_tokens=max_always_on_tokens)
	# @used-by :meth:`RulesAuditChecker.check_skill_leakage_duplicates()`
	@staticmethod
	def __collect_skill_fingerprints(primary: Path) -> tuple[dict[str, str], dict[str, str]]:
		blocks: dict[str, str] = {}
		long_lines: dict[str, str] = {}
		for sp in sorted((Path(primary) / 'skills').glob('*/SKILL.md')):
			rel = f'skills/{sp.parent.name}/SKILL.md'
			txt = sp.read_text(encoding='utf-8-sig', errors='replace')
			for blk in RulesAuditChecker.__extract_fenced_blocks(txt):
				blocks.setdefault(blk, rel)
			for ln in RulesAuditChecker.__extract_long_proc_lines(txt):
				long_lines.setdefault(ln, rel)
		return (blocks, long_lines)
	# 2026-12-26 "Harden cross-platform AppAspectPreToolGate and workspace rules-audit": https://github.com/dmitry-ai/harness/issues/989
	# @used-by :meth:`RulesAuditChecker.check_budget_smells()`
	# @used-by :meth:`RulesAuditChecker.check_cross_platform_leaks()`
	# @used-by :meth:`RulesAuditChecker.check_html_comments()`
	# @used-by :meth:`RulesAuditChecker.check_instruction_drift()`
	# @used-by :meth:`RulesAuditChecker.check_links_and_blind_references()`
	# @used-by :meth:`RulesAuditChecker.check_skill_leakage_duplicates()`
	@staticmethod
	def __entry_label(entry: dict) -> str:
		return str(entry.get('label') or f"rules/{entry['name']}")
	# @used-by :meth:`RulesAuditChecker.__collect_skill_fingerprints()`
	# @used-by :meth:`RulesAuditChecker.check_skill_leakage_duplicates()`
	@staticmethod
	def __extract_fenced_blocks(text: str) -> list[str]:
		r: list[str] = []
		for m in RulesAuditChecker.__FENCE_BLOCK_RE.finditer(text or ''):
			lines = [' '.join(ln.strip().split()) for ln in m.group(1).splitlines() if ln.strip()]
			joined = '\n'.join(lines)
			if 3 <= len(lines) and 60 <= len(joined):
				r.append(joined)
		return r
	# @used-by :meth:`RulesAuditChecker.__collect_skill_fingerprints()`
	# @used-by :meth:`RulesAuditChecker.check_skill_leakage_duplicates()`
	@staticmethod
	def __extract_long_proc_lines(text: str) -> list[str]:
		body = RulesAuditChecker.FENCE_RE.sub('', text or '')
		r: list[str] = []
		for raw in body.splitlines():
			norm = ' '.join(raw.strip().split())
			if 90 <= len(norm) and (not norm.startswith(('#', '---', 'trigger:', 'description:', 'name:'))):
				r.append(norm)
		return r
	# @used-by :meth:`RulesAuditChecker.check_links_and_blind_references()`
	# @used-by :meth:`RulesAuditChecker.is_blind_reference_line()`
	@staticmethod
	def __is_blind_reference_line(raw_line: str) -> bool:
		r = False
		if raw_line.strip() and (not re.match(r'^\s+[-*]\s+', raw_line)):
			has_doc = bool(RulesAuditChecker.__BACKTICK_DOC_RE.search(raw_line) or RulesAuditChecker.__MD_DOC_LINK_RE.search(raw_line))
			if has_doc:
				stripped = RulesAuditChecker.__MD_DOC_LINK_RE.sub('', RulesAuditChecker.__BACKTICK_DOC_RE.sub('', raw_line))
				words = [w for w in re.findall(r'[A-Za-z0-9_]+', stripped) if 1 < len(w)]
				is_vague_lead = bool(RulesAuditChecker.__BARE_LEAD_RE.match(raw_line.strip())) and (not RulesAuditChecker.__CONTEXT_HINT_RE.search(stripped) or bool(RulesAuditChecker.__VAGUE_TAIL_RE.search(stripped)))
				r = 6 > len(words) or is_vague_lead
		return r
	# @used-by :meth:`RulesAuditChecker.check_budget_smells()`
	# @used-by :meth:`RulesAuditChecker.check_cross_platform_leaks()`
	# @used-by :meth:`RulesAuditChecker.check_html_comments()`
	# @used-by :meth:`RulesAuditChecker.check_instruction_drift()`
	# @used-by :meth:`RulesAuditChecker.check_links_and_blind_references()`
	# @used-by :meth:`RulesAuditChecker.check_skill_leakage_duplicates()`
	@staticmethod
	def __issue(code: str, file_label: str, detail: str) -> dict[str, str]:
		return {'code': code, 'file': file_label, 'detail': detail}
	# @used-by :meth:`RulesAuditChecker.check_links_and_blind_references()`
	@staticmethod
	def __strip_frontmatter(text: str) -> str:
		m = re.match(r'^---\r?\n.*?\r?\n---\r?\n?', text or '', re.S)
		return text[m.end():] if m else (text or '')
	# 2026-12-27 "Implement trigger-aware RulesBudgetPolicy for always_on and model_decision rules": https://github.com/dmitry-ai/harness/issues/1002
	# @used-by :func:`agent_tools.rules_audit_checks.check_budget_smells()`
	# @used-by :meth:`RulesAuditChecker.check()`
	# @used-by tests/41–60/47.py::T47::t2
	# @used-by tests/61–80/61.py::T61::t4
	@staticmethod
	def check_budget_smells(entries: list[dict], workspace_files: list[dict], *, max_file_bytes: int | None=None, max_always_on_bytes: int=MAX_ALWAYS_ON_BYTES, max_always_on_tokens: int=MAX_ALWAYS_ON_TOKENS) -> list[dict]:
		pol = RulesBudgetPolicy.from_overrides(max_file_bytes=max_file_bytes, max_always_on_bytes=max_always_on_bytes, max_always_on_tokens=max_always_on_tokens)
		r: list[dict] = []
		# 2026-12-26 "Harden cross-platform AppAspectPreToolGate and workspace rules-audit": https://github.com/dmitry-ai/harness/issues/989
		for entry in entries:
			limit = pol.limit_for_trigger(entry.get('trigger'))
			if limit < entry['bytes']:
				trig = str(entry.get('trigger') or 'always_on')
				r.append(RulesAuditChecker.__issue('PER_FILE_BUDGET', RulesAuditChecker.__entry_label(entry), f"Rule file is {entry['bytes']:,} bytes (limit {limit:,} bytes for trigger {trig})"))
		always = [e for e in entries if 'always_on' == e['trigger']]
		ag_ws = [w for w in workspace_files if not RulesAuditChecker.is_generated_codex_adapter(Path(str(w.get('label') or '')).name, str(w.get('text') or ''))]
		total_bytes = sum((e['bytes'] for e in always)) + sum((w['bytes'] for w in ag_ws))
		total_tokens = sum((e['estimated_tokens'] for e in always)) + sum((w['estimated_tokens'] for w in ag_ws))
		if pol.max_always_on_bytes < total_bytes:
			r.append(RulesAuditChecker.__issue('AGGREGATE_ALWAYS_ON_BYTES', 'rules/*', f'Aggregate always_on plus workspace auto-loaded rules is {total_bytes:,} bytes (limit {pol.max_always_on_bytes:,} bytes)'))
		if pol.max_always_on_tokens < total_tokens:
			r.append(RulesAuditChecker.__issue('AGGREGATE_ALWAYS_ON_TOKENS', 'rules/*', f'Aggregate always_on plus workspace auto-loaded rules is {total_tokens:,} estimated tokens (limit {pol.max_always_on_tokens:,} tokens)'))
		return r
	# @used-by :func:`agent_tools.rules_audit_checks.check_cross_platform_leaks()`
	# @used-by :meth:`RulesAuditChecker.check()`
	# @used-by tests/41–60/58.py::T58::t7
	@staticmethod
	def check_cross_platform_leaks(entries: list[dict], workspace_files: list[dict]) -> list[dict]:
		r: list[dict] = []
		# 2026-12-26 "Harden cross-platform AppAspectPreToolGate and workspace rules-audit": https://github.com/dmitry-ai/harness/issues/989
		ag_ws = [(w['label'], w['text']) for w in workspace_files if not RulesAuditChecker.is_generated_codex_adapter(Path(str(w.get('label') or '')).name, str(w.get('text') or ''))]
		targets = [(RulesAuditChecker.__entry_label(e), e['text']) for e in entries] + ag_ws
		for label, text in targets:
			# 2026-12-28
			# "Project Codex-free OpenCode workspace AGENTS.md adapter in NativeBuilder":
			# https://github.com/dmitry-ai/harness/issues/1157
			m = RulesManifest.CODEX_LEAK_RE.search(RulesAuditChecker.FENCE_RE.sub('', text))
			if m:
				r.append(RulesAuditChecker.__issue('CROSS_PLATFORM_CODEX_LEAK', label, f'Antigravity-loaded file contains Codex-only directive {m.group(0)!r}'))
		return r
	# @used-by :func:`agent_tools.rules_audit_checks.check_html_comments()`
	# @used-by :meth:`RulesAuditChecker.check()`
	@staticmethod
	def check_html_comments(entries: list[dict]) -> list[dict]:
		r: list[dict] = []
		# 2026-12-26 "Harden cross-platform AppAspectPreToolGate and workspace rules-audit": https://github.com/dmitry-ai/harness/issues/989
		for entry in entries:
			stripped = RulesAuditChecker.FENCE_RE.sub('', entry['text'])
			found = RulesAuditChecker.HTML_COMMENT_RE.findall(stripped)
			if found:
				r.append(RulesAuditChecker.__issue('NON_STRIPPED_HTML_COMMENT', RulesAuditChecker.__entry_label(entry), f'Found {len(found)} HTML comment(s) outside code fences in rule file'))
		return r
	# @used-by :func:`agent_tools.rules_audit_checks.check_instruction_drift()`
	# @used-by :meth:`RulesAuditChecker.check()`
	@staticmethod
	def check_instruction_drift(entries: list[dict], primary: Path) -> list[dict]:
		r: list[dict] = []
		has_model_decision = any(('model_decision' == e['trigger'] for e in entries))
		# 2026-12-26 "Harden cross-platform AppAspectPreToolGate and workspace rules-audit": https://github.com/dmitry-ai/harness/issues/989
		for entry in entries:
			label = RulesAuditChecker.__entry_label(entry)
			if has_model_decision and RulesAuditChecker.__STALE_ALL_ALWAYS_RE.search(entry['text']):
				r.append(RulesAuditChecker.__issue('INSTRUCTION_DRIFT', label, 'Rule still claims all shared rules remain always_on while model_decision rules exist'))
			if RulesAuditChecker.__STALE_ANSWER_MD_RE.search(entry['text']):
				r.append(RulesAuditChecker.__issue('INSTRUCTION_DRIFT', label, 'Stale scratch/answer.md reference; use answer-<turn_key>.md'))
			# 2026-12-17 "Codify PowerShell 5.1 prohibition in shared rules and enforce addon parity": https://github.com/dmitry-ai/harness/issues/778
			for detail in RulesAuditChecker.find_unsafe_templates(entry['text']):
				r.append(RulesAuditChecker.__issue('UNSAFE_RULE_TEMPLATE', label, detail))
		codex_md = Path(primary) / 'platforms/codex.md'
		if codex_md.is_file() and RulesAuditChecker.__STALE_ANSWER_MD_RE.search(codex_md.read_text(encoding='utf-8-sig', errors='replace')):
			r.append(RulesAuditChecker.__issue('INSTRUCTION_DRIFT', 'platforms/codex.md', 'Stale scratch/answer.md reference in Codex adapter; use answer-<turn_key>.md'))
		return r
	# 2026-12-17 "Codify PowerShell 5.1 prohibition in shared rules and enforce addon parity": https://github.com/dmitry-ai/harness/issues/778
	# @used-by :meth:`RulesAuditChecker.find_unsafe_templates()`
	@staticmethod
	def __check_code_snippet(snippet: str, out: list[str]) -> None:
		low = snippet.lower()
		if RulesAuditChecker.__UNSAFE_GH_RELEASE_RE.search(snippet):
			out.append('Unsafe raw gh release create/edit template with empty --title/--notes; use harness.py github-release instead.')
		elif 'powershell' in low or 'windowspowershell' in low:
			from Df.Harness.Gate.LegacyPowerShellGate import LegacyPowerShellGate
			if None is not LegacyPowerShellGate.check_command(snippet):
				out.append('Legacy WindowsPowerShell\\v1.0 / powershell.exe command inside rule code template; use Cygwin bash.exe or PowerShell 7 (pwsh.exe).')
	# 2026-12-17 "Codify PowerShell 5.1 prohibition in shared rules and enforce addon parity": https://github.com/dmitry-ai/harness/issues/778
	# @used-by :meth:`RulesAuditChecker.find_unsafe_templates()`
	@staticmethod
	def __split_paired_inline_spans(line: str) -> tuple[list[str], str]:
		spans, prose, idx, n = ([], [], 0, len(line))
		while idx < n:
			if '`' != line[idx]:
				prose.append(line[idx])
				idx += 1
			else:
				end_open = idx
				while end_open < n and '`' == line[end_open]:
					end_open += 1
				ticks = line[idx:end_open]
				close = line.find(ticks, end_open)
				if 0 <= close:
					spans.append(line[end_open:close])
					prose.append(' ')
					idx = close + len(ticks)
				else:
					prose.append(line[idx:])
					break
		return (spans, ''.join(prose))
	# 2026-12-17 "Codify PowerShell 5.1 prohibition in shared rules and enforce addon parity": https://github.com/dmitry-ai/harness/issues/778
	# @used-by :meth:`Df.Harness.Gate.RulesAuditor.RulesAuditor.__check_shared_rule_content()`
	# @used-by :meth:`RulesAuditChecker.check_instruction_drift()`
	@staticmethod
	def find_unsafe_templates(text: str) -> list[str]:
		r: list[str] = []
		body = text or ''
		for blk in RulesAuditChecker.__FENCE_BLOCK_RE.findall(body):
			for ln in blk.splitlines():
				RulesAuditChecker.__check_code_snippet(ln.strip(), r)
		outside = RulesAuditChecker.FENCE_RE.sub('', body)
		for ln in outside.splitlines():
			# 2026-12-27 "Implement trigger-aware RulesBudgetPolicy for always_on and model_decision rules": https://github.com/dmitry-ai/harness/issues/1002
			if '`' not in ln:
				continue
			spans, prose = RulesAuditChecker.__split_paired_inline_spans(ln)
			if spans and (not RulesAuditChecker.__PROHIBITIVE_PROSE_RE.search(prose)):
				for span in spans:
					RulesAuditChecker.__check_code_snippet(span.strip(), r)
		return r
	# @used-by :func:`agent_tools.rules_audit_checks.check_links_and_blind_references()`
	# @used-by :meth:`RulesAuditChecker.check()`
	@staticmethod
	def check_links_and_blind_references(entries: list[dict]) -> list[dict]:
		r: list[dict] = []
		# 2026-12-26 "Harden cross-platform AppAspectPreToolGate and workspace rules-audit": https://github.com/dmitry-ai/harness/issues/989
		for entry in entries:
			label = RulesAuditChecker.__entry_label(entry)
			for err in (links.validate_file(entry['path'], local_anchors=True, readable_links=True) if Path(entry['path']).is_file() else ()):
				r.append(RulesAuditChecker.__issue('BROKEN_LINK', label, err))
			body = RulesAuditChecker.FENCE_RE.sub('', RulesAuditChecker.__strip_frontmatter(entry['text']))
			for idx, raw_line in enumerate(body.splitlines(), 1):
				if RulesAuditChecker.__is_blind_reference_line(raw_line):
					r.append(RulesAuditChecker.__issue('BLIND_REFERENCE', label, f'Line {idx} references a document without purpose or activation context: {raw_line.strip()[:100]}'))
		return r
	# @used-by :func:`agent_tools.rules_audit_checks.check_skill_leakage_duplicates()`
	# @used-by :meth:`RulesAuditChecker.check()`
	@staticmethod
	def check_skill_leakage_duplicates(entries: list[dict], primary: Path) -> list[dict]:
		r: list[dict] = []
		skill_blocks, skill_lines = RulesAuditChecker.__collect_skill_fingerprints(primary)
		# 2026-12-26 "Harden cross-platform AppAspectPreToolGate and workspace rules-audit": https://github.com/dmitry-ai/harness/issues/989
		for entry in entries:
			if 'always_on' != entry['trigger']:
				continue
			label = RulesAuditChecker.__entry_label(entry)
			for blk in RulesAuditChecker.__extract_fenced_blocks(entry['text']):
				if blk in skill_blocks:
					r.append(RulesAuditChecker.__issue('SKILL_LEAKAGE_DUPLICATE', label, f'Duplicated fenced CLI/procedure block also defined in {skill_blocks[blk]}'))
			for ln in RulesAuditChecker.__extract_long_proc_lines(entry['text']):
				if ln in skill_lines:
					r.append(RulesAuditChecker.__issue('SKILL_LEAKAGE_DUPLICATE', label, f'Duplicated procedure line also defined in {skill_lines[ln]}: {ln[:80]}'))
		return r
	# 2026-12-27 "Implement RuleSemanticRatchet against silent rule compression": https://github.com/dmitry-ai/harness/issues/1007
	# @used-by :meth:`Df.Harness.Gate.RuleRatchetAnchorExtractor.RuleRatchetAnchorExtractor.__line_is_blind()`
	# @used-by tests/41–60/50.py::T50::t1
	@staticmethod
	def is_blind_reference_line(raw_line: str) -> bool:
		return RulesAuditChecker.__is_blind_reference_line(raw_line)
	# 2026-12-26 "Harden cross-platform AppAspectPreToolGate and workspace rules-audit": https://github.com/dmitry-ai/harness/issues/989
	# @used-by :meth:`Df.Harness.Gate.RulesAuditor.RulesAuditor.__inspect_workspace_auto_files()`
	# @used-by :meth:`RulesAuditChecker.check_budget_smells()`
	# @used-by :meth:`RulesAuditChecker.check_cross_platform_leaks()`
	# @used-by tests/41–60/41.py::T41::t7
	# @used-by tests/41–60/58.py::T58::t7
	@staticmethod
	def is_generated_codex_adapter(filename: str, text: str) -> bool:
		# 2026-12-28
		# "Project Codex-free OpenCode workspace AGENTS.md adapter in NativeBuilder":
		# https://github.com/dmitry-ai/harness/issues/1157
		return RulesManifest.is_generated_workspace_adapter(filename, text)
	# @used-by :meth:`Df.Harness.Gate.RulesAuditor.RulesAuditor.audit()`
	def check(self) -> list[dict]:
		return [
			# 2026-12-27 "Implement trigger-aware RulesBudgetPolicy for always_on and model_decision rules": https://github.com/dmitry-ai/harness/issues/1002
			*RulesAuditChecker.check_budget_smells(self.__entries, self.__workspace_files, max_file_bytes=self.__policy.file_bytes_override, max_always_on_bytes=self.__policy.max_always_on_bytes, max_always_on_tokens=self.__policy.max_always_on_tokens),
			*RulesAuditChecker.check_html_comments(self.__entries),
			*RulesAuditChecker.check_cross_platform_leaks(self.__entries, self.__workspace_files),
			*RulesAuditChecker.check_links_and_blind_references(self.__entries),
			*RulesAuditChecker.check_instruction_drift(self.__entries, self.__primary),
			*RulesAuditChecker.check_skill_leakage_duplicates(self.__entries, self.__primary),
		]
