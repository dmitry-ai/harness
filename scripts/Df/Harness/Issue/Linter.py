# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping
from pathlib import Path
from typing import Any
from Df.Core.lib.text.n.normalize import df_normalize
from Df.Harness.Arch.SpecValidator import SpecValidator
from Df.Harness.Arch.TriggerClassifier import TriggerClassifier
import re
REPO_RE = re.compile('^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$')
_CODE_SPAN_RE = re.compile('```.*?```|`[^`\\r\\n]+`', re.S)
_FENCED_RE = re.compile('```[\\s\\S]*?```')
# 2026-12-24 "Reject backticked URLs and commit SHAs in GitHub issue linter": https://github.com/dmitry-ai/harness/issues/887
_MD_LINK_SPAN_RE = re.compile('\\[[^\\]\\r\\n]+\\](?:\\([^\\)\\r\\n]+\\)|\\[[^\\]\\r\\n]*\\])')
_PARENT_ARG_URL_RE = re.compile('^https://github\\.com/([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)/issues/(\\d+)/?$')
_PARENT_DECL_RE = re.compile('(?im)^\\s*(?:[-*+]\\s+)?(?:\\*\\*|__)?(?:parent(?:\\s+issue)?|subtask\\s+of|child\\s+of|part\\s+of)(?:(?:\\*\\*|__)\\s*[:\\u2014-]|\\s*[:\\u2014-]\\s*(?:\\*\\*|__)?)\\s*(?:(?:\\[[^\\]]*\\]\\()?https://github\\.com/([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)/issues/(\\d+)\\)?|#(\\d+)\\b)')
# 2026-12-16 "Linter rejects verbatim Mage2.PRO log stack traces in bare fenced blocks": https://github.com/dmitry-ai/harness/issues/768
_PATTERN_RULES = (
	('no_log_fence', re.compile('[^\\r\\n\\t]\\t[A-Za-z_]'), 'INLINE_TAB_ESCAPE', 'Contains inline TAB character immediately before an identifier (caused by PowerShell `t expansion)'),
	('full', re.compile('\\b\\d+(?::\\d+)*\\?\\d+(?::\\d+)*\\b'), 'QUESTION_MARK_RANGE', 'Contains digit?digit range (caused by piping non-ASCII en-dash/em-dash through PowerShell without UTF-8 $OutputEncoding)'),
	('full', re.compile('(?<![/.])\\b[A-Za-z]{2,}\\?[a-z]{2,}\\b'), 'QUESTION_MARK_WORD_JOIN', 'Contains word?word (caused by piping em-dash \u2014 through PowerShell without UTF-8 $OutputEncoding)'),
	('no_code', re.compile('[A-Za-z0-9)\\]]\\s+\\?\\s+[A-Za-z0-9(\\[]'), 'QUESTION_MARK_SPACED', 'Contains spaced " ? " in prose outside code (caused by piping em-dash \u2014 without UTF-8 $OutputEncoding)'),
	('full', re.compile('(?<![A-Za-z0-9_/])\\?[A-Z][A-Za-z0-9_-]*\\?'), 'QUESTION_MARK_QUOTES', 'Contains ?Word? (caused by piping \u00abWord\u00bb or curly quotes without UTF-8 $OutputEncoding)'),
	('full', re.compile('(?:^|[\\s(])\\?\\d+(?:\\.\\d+)+\\b'), 'QUESTION_MARK_SECTION', 'Contains ?N.M (caused by piping section sign \u00a7N.M without UTF-8 $OutputEncoding)'),
	('full', re.compile('\\\\`'), 'ESCAPED_BACKTICK', 'Contains literal \\` (bash-style escaped backtick in Markdown)'),
	('full', re.compile('(?:^|[\\s(])\\\\[A-Za-z0-9_./:$^*\\[\\]()=-]+(?:\\s+[A-Za-z0-9_./:$^*\\[\\]()=-]+)*\\\\(?=[\\s).,;:!?\\)]|$)'), 'BACKSLASH_WRAPPED_CODE', 'Contains \\token\\ wrapped in backslashes (caused by bash-style \\`token\\` inside PowerShell double quotes)'),
	('full', re.compile('(?<![A-Za-z0-9_$\\)\\]\\}`"\\\'-])->[A-Za-z_][A-Za-z0-9_]*'), 'EATEN_VARIABLE_ARROW', 'Contains bare ->method without object receiver (caused by PowerShell expanding $this or $var to empty string)'),
	('no_log_fence', re.compile('\\(\\s*,\\s*\\)|\\(\\s*,\\s*[^)\\s]|(?<!,)\\bempty\\(\\s*\\)|\\?callable\\s+=\\s*null'), 'EATEN_VARIABLE_ARG', 'Contains empty function parameter/argument slot (caused by PowerShell expanding $var to empty string)'),
	('full', re.compile('<(?:type|argument|preference|plugin|virtualType|job|group)\\b[^>]*\\b(?:name|xsi:type|id|instance|method)=[^"\\\'\\s>]+'), 'UNQUOTED_XML_ATTR', 'Contains unquoted XML attribute (caused by PowerShell 5.1 stripping double quotes when passing --body $var)'),
	('strip', re.compile('(\\(\\s*\\\\?|\\b(?:version|from|to|in|at|with|by|for)\\s*`?)$'), 'TRUNCATED_END', 'Text ends abruptly with an unfinished token or open delimiter (caused by PowerShell `0 -> NUL byte truncation)'),
	# 2026-12-24 "Reject backticked URLs and commit SHAs in GitHub issue linter": https://github.com/dmitry-ai/harness/issues/887
	('no_fence_links', re.compile('(?i)`https?://[A-Za-z0-9][^`\\s<>]*`'), 'BACKTICKED_URL', 'Contains bare HTTP(S) URL wrapped in inline backticks (for example, `https://example.com`), which disables clickable links on GitHub; write a bare URL or a Markdown link instead'),
	('no_fence_links', re.compile('(?i)(?:\\bcommits?\\b|\\b\\u043a\\u043e\\u043c\\u043c\\u0438\\u0442\\w*)(?:\\s+(?:sha|hash|\\u0445\\u0435\\u0448))?[*_:\\s]{0,6}`[0-9a-f]{7,40}`'), 'BACKTICKED_COMMIT_SHA', 'Contains a commit SHA wrapped in inline backticks, which disables GitHub commit auto-linking; write a bare SHA or a clickable commit URL instead'),
)
_PSEUDO_FENCE_RE = re.compile('^``[a-zA-Z]*$')
_SLUG_PART_RE = re.compile('^[A-Za-z0-9_.-]+$')
_TECH_MARKERS = ('app/code/', 'vendor/', '::', '### Problem', '## 1. Root Cause', '## Summary')
# 2026-11-26 "Move repository and grounding subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/382
class Linter:
	__normalize_fn = None
	# 2026-12-02 "Scope TriggerClassifier and TurnAuditor to workspace repos and guard RepoLinkResolver OSError": https://github.com/dmitry-ai/harness/issues/443
	# 2026-12-07 "Implement triage split and zero-subprocess regression genealogy": https://github.com/dmitry-ai/harness/issues/579
	# @used-by :meth:`Linter.lint()`
	@staticmethod
	def __check_body_blocks(text: str, out: list[dict[str, Any]], *, check_structure_policy: bool, parent_number: int | None, repo: str | None, self_number: int | None, workspace_root: Path | None=None, allow_triage_only: bool=False, allow_design_draft: bool=False) -> None:
		in_fence = False
		for lno, line in enumerate(text.splitlines(), 1):
			stripped = line.strip()
			if _PSEUDO_FENCE_RE.match(stripped):
				out.append({'code': 'BROKEN_CODE_FENCE', 'line': lno, 'message': f'Line {lno} has 2-backtick pseudo-fence "{stripped}" instead of 3 backticks (caused by doubled backticks in PowerShell @"..."@)'})
			if stripped.startswith('```'):
				in_fence = not in_fence
			elif not in_fence and 0 != line.count('`') % 2:
				out.append({'code': 'UNBALANCED_INLINE_BACKTICKS', 'line': lno, 'message': f"Line {lno} has an odd number of inline backticks ({line.count('`')})"})
		if in_fence:
			out.append({'code': 'UNCLOSED_CODE_FENCE', 'message': 'Markdown has an unclosed ``` fenced code block'})
		from Df.Harness.lib.grounding_md import dfh_find_markdown_table_lines
		from agent_tools.repo_link_gate import chat_repo_link_issues
		for tbl_ln in dfh_find_markdown_table_lines(text):
			out.append({'code': 'MARKDOWN_TABLE_FORBIDDEN', 'line': tbl_ln, 'message': f'Line {tbl_ln} contains a Markdown table, which is forbidden by DOC-4; rewrite as structured prose or a list'})
		for repo_err in chat_repo_link_issues(text):
			out.append({'code': 'REPO_LINK_FORBIDDEN', 'message': repo_err})
		Linter.__check_body_policy(text, out, check_structure_policy=check_structure_policy, parent_number=parent_number, repo=repo, self_number=self_number, workspace_root=workspace_root, allow_triage_only=allow_triage_only, allow_design_draft=allow_design_draft)
	# 2026-12-02 "Scope TriggerClassifier and TurnAuditor to workspace repos and guard RepoLinkResolver OSError": https://github.com/dmitry-ai/harness/issues/443
	# 2026-12-07 "Implement triage split and zero-subprocess regression genealogy": https://github.com/dmitry-ai/harness/issues/579
	# 2026-12-08 "Implement ReadOnlyTurnSpecification and design_draft turn telemetry": https://github.com/dmitry-ai/harness/issues/610
	# @used-by :meth:`Linter.__check_body_blocks()`
	@staticmethod
	def __check_body_policy(text: str, out: list[dict[str, Any]], *, check_structure_policy: bool, parent_number: int | None, repo: str | None, self_number: int | None, workspace_root: Path | None=None, allow_triage_only: bool=False, allow_design_draft: bool=False) -> None:
		if 150 <= len(text) and '`' not in text and any((k in text for k in _TECH_MARKERS)):
			out.append({'code': 'STRIPPED_ALL_BACKTICKS', 'message': 'Technical issue body contains 0 backticks (caused by unescaped backticks in PowerShell double-quoted string)'})
		if None is not parent_number and (not Linter.body_references_parent(text, repo, parent_number)):
			repo_hint = repo or '<owner>/<repo>'
			out.append({'code': 'MISSING_PARENT_ISSUE_LINK', 'message': f'Child subtask issue body must explicitly link to parent issue #{parent_number} (e.g. "Parent: https://github.com/{repo_hint}/issues/{parent_number}")'})
		if check_structure_policy and None is parent_number:
			# 2026-12-26 "Fix TurnAuditor foreign commit attribution and cross-repo genealogy leakage": https://github.com/dmitry-ai/harness/issues/960
			# 2026-12-27 "Retire legacy issue regex heuristics and wire atomic scope enforcement": https://github.com/dmitry-ai/harness/issues/1054
			Linter.check_arch_policy(text, out, repo=repo, workspace_root=workspace_root, allow_triage_only=allow_triage_only, allow_design_draft=allow_design_draft)
	# 2026-12-24 "Reject backticked URLs and commit SHAs in GitHub issue linter": https://github.com/dmitry-ai/harness/issues/887
	# @used-by :meth:`Linter.__check_encoding_and_patterns()`
	@staticmethod
	def __strip_fences_and_md_links(text: str) -> str:
		from Df.Harness.lib.grounding_md import dfh_mask_fenced_lines
		return _MD_LINK_SPAN_RE.sub('', '\n'.join((raw for _, raw, fenced in dfh_mask_fenced_lines(text) if not fenced)))
	# @used-by :meth:`Linter.lint()`
	@staticmethod
	def __check_encoding_and_patterns(text: str, out: list[dict[str, Any]]) -> None:
		if '\ufeff' in text:
			out.append({'code': 'UTF8_BOM', 'message': 'Contains UTF-8 BOM (U+FEFF), which breaks ATX Markdown headings at the start of a file'})
		if '\ufffd' in text:
			out.append({'code': 'UNICODE_REPLACEMENT', 'message': 'Contains Unicode replacement character (U+FFFD)'})
		for idx, ch in enumerate(text):
			code = ord(ch)
			if 32 > code and ch not in ('\r', '\n', '\t') or 127 == code:
				out.append({'code': 'CONTROL_CHAR', 'offset': idx, 'char': f'U+{code:04X}', 'message': f'Contains ASCII control character U+{code:04X} at offset {idx} (caused by PowerShell backtick escapes such as `0, `a, `b, `f, `v inside "..." or @"..."@)'})
				break
		# 2026-12-24 "Reject backticked URLs and commit SHAs in GitHub issue linter": https://github.com/dmitry-ai/harness/issues/887
		views = {'full': text, 'no_code': _CODE_SPAN_RE.sub('', text), 'no_fence_links': Linter.__strip_fences_and_md_links(text), 'no_log_fence': _FENCED_RE.sub(lambda m: '' if m.group(0).startswith(('```\n', '```\r\n')) else m.group(0), text), 'strip': text.strip()}
		for view_key, pat, code_name, msg in _PATTERN_RULES:
			if pat.search(views[view_key]):
				out.append({'code': code_name, 'message': msg})
	# 2026-12-27 "Wire live CLI context into issue atomicity verification": https://github.com/dmitry-ai/harness/issues/1058
	# @used-by :meth:`Linter.lint_issue_scope()`
	@staticmethod
	def __enrich_scope_ctx(c: Mapping[str, Any]) -> dict[str, Any]:
		from Df.Harness.Issue.IssueScopeContextResolver import IssueScopeContextResolver
		b = IssueScopeContextResolver.resolve(c)
		out = dict(c)
		for key in ('backend', 'conversation_id', 'instance', 'platform', 'project_root', 'turn_key', 'turns_dir'):
			if (not out.get(key)) and b.get(key):
				out[key] = b[key]
		if None is not b['code_repo'] and (not isinstance(out.get('repo'), Path)):
			out['repo'] = b['code_repo']
		return out
	# @used-by :meth:`Linter.parse_parent_arg()`
	@staticmethod
	def __parse_parent_str(s: str, repo: str | None, raw_parent) -> int:
		m_num, m_url = (re.fullmatch('#?(\\d+)', s), _PARENT_ARG_URL_RE.fullmatch(s))
		if m_num:
			val = int(m_num.group(1))
		elif m_url:
			if repo and m_url.group(1).lower() != repo.lower():
				raise ValueError(f'Parent issue URL repository {m_url.group(1)} does not match --repo {repo}')
			val = int(m_url.group(2))
		else:
			raise ValueError(f'Invalid --parent value "{raw_parent}"; expected issue number (#N) or GitHub issue URL')
		if 0 >= val:
			raise ValueError(f'Invalid --parent issue number: {raw_parent}')
		return val
	# 2026-12-27 "Retire legacy issue regex heuristics and wire atomic scope enforcement": https://github.com/dmitry-ai/harness/issues/1054
	# @used-by :meth:`Linter.lint_issue_scope()`
	@staticmethod
	def __resolve_scope_inputs(title: str | None, body: str | None, c: Mapping[str, Any]) -> tuple[str, str] | None:
		mut = c.get('mutated')
		vals = mut if None is not mut else (title, body)
		if (not c.get('enabled', True)) or all((None is x for x in vals)):
			r: tuple[str, str] | None = None
		else:
			ct = c.get('container_text')
			first, _, rest = (ct if isinstance(ct, str) else '').partition('\n')
			r = (first.strip() if None is title else title, rest.strip() if None is body else body)
		return r
	# 2026-12-27 "Retire legacy issue regex heuristics and wire atomic scope enforcement": https://github.com/dmitry-ai/harness/issues/1054
	# @used-by :meth:`Linter.lint_issue_scope()`
	@staticmethod
	def __resolve_scope_policy(c: Mapping[str, Any]) -> Any:
		from Df.Harness.Aspect.StageAdapter import StageAdapter
		from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
		if None is not c.get('policy'):
			r = c['policy']
		# 2026-12-27 "Wire live CLI context into issue atomicity verification": https://github.com/dmitry-ai/harness/issues/1058
		elif None is not c.get('turns_dir') and c.get('turn_key'):
			r = StageAdapter.resolve_policy(turns_dir=c['turns_dir'], conversation_id=c.get('conversation_id'), turn_key=c['turn_key'])
		else:
			pr = c.get('project_root')
			r = StageAdapter.resolve_live_policy(Path(pr), conversation_id=c.get('conversation_id')) if pr and Path(pr).is_dir() else TurnAspectPolicy.empty()
		return r
	# @used-by :mod:`agent_tools.issues.linter`
	@classmethod
	def bind_normalize_fn(cls, fn) -> None:
		cls.__normalize_fn = fn
	# @used-by :func:`agent_tools.github_issue.body_references_parent_issue()`
	# @used-by :meth:`Linter.__check_body_policy()`
	@staticmethod
	def body_references_parent(body: str, repo: str | None, parent_number: int) -> bool:
		clean = Linter.strip_fenced_blocks(body)
		pnum = int(parent_number)
		url_hit = bool(repo and re.search(f'https://github\\.com/{re.escape(repo)}/issues/{pnum}(?![0-9])', clean, re.I))
		return url_hit or bool(re.search(f'(?<![A-Za-z0-9_/])#{pnum}\\b', clean))
	# 2026-12-02 "Scope TriggerClassifier and TurnAuditor to workspace repos and guard RepoLinkResolver OSError": https://github.com/dmitry-ai/harness/issues/443
	# 2026-12-07 "Implement triage split and zero-subprocess regression genealogy": https://github.com/dmitry-ai/harness/issues/579
	# 2026-12-08 "Implement ReadOnlyTurnSpecification and design_draft turn telemetry": https://github.com/dmitry-ai/harness/issues/610
	# 2026-12-26 "Fix TurnAuditor foreign commit attribution and cross-repo genealogy leakage": https://github.com/dmitry-ai/harness/issues/960
	# @used-by :func:`agent_tools.issues.linter._check_arch_policy()`
	# @used-by :meth:`Linter.__check_body_policy()`
	# @used-by tests/21–40/29.py::T29::t10
	@staticmethod
	def check_arch_policy(text: str, out: list[dict[str, Any]], *, repo: str | None=None, workspace_root: Path | None=None, allow_triage_only: bool=False, allow_design_draft: bool=False) -> None:
		from Df.Harness.Arch.TriageIssuePolicy import TriageIssuePolicy
		is_deferred, def_err = TriageIssuePolicy.deferred_design_lint_error(text, allow_triage_only=allow_triage_only, allow_design_draft=allow_design_draft)
		if is_deferred:
			if None is not def_err:
				out.append(def_err)
		else:
			trig = TriggerClassifier().classify_markdown(text, is_issue=True, is_parent_issue=True, repo=repo, workspace_root=workspace_root)
			if trig['triggered']:
				spec_res = SpecValidator().validate(text, require_full_fields=True)
				for err in spec_res['issues']:
					out.append({'code': err['code'], 'message': err['message']})
				if trig.get('regression_escalated') and spec_res.get('idiom_exceptions') and (not spec_res.get('patterns')):
					out.append({'code': 'REGRESSION_IDIOM_BYPASS_FORBIDDEN', 'message': 'ARCH-1 / RegressionGenealogySpecification: Module or sibling cluster has repeat defect regressions; idiom_exception alone is forbidden — declare a canonical Software Design Pattern and pass arch-auditor.'})
	# @used-by :func:`Df.Harness.lib.issue_turn.dfh_issue_parent_num()`
	# @used-by :func:`agent_tools.github_issue.extract_parent_issue_number()`
	# @used-by :meth:`Df.Harness.Arch.NotPlannedArchiver.NotPlannedArchiver.__resolve_parent_key()`
	# @used-by :meth:`Df.Harness.Arch.SiblingSupersessionSpecification.SiblingSupersessionSpecification.resolve_unlinked_parent_url()`
	# @used-by :meth:`Df.Harness.Completion.BlockedReportScopeSpecification.BlockedReportScopeSpecification.__load_evidence_state_parent()`
	# @used-by :meth:`Df.Harness.Git.IssueWorkflowVerifier.IssueWorkflowVerifier.__extract_parent()`
	# @used-by :meth:`Df.Harness.Issue.EvidenceWorkspace.EvidenceWorkspace.__build_issue_record()`
	# @used-by :meth:`Df.Harness.Issue.EvidenceWorkspace.EvidenceWorkspace.__parse_parent()`
	# @used-by :meth:`Df.Harness.Issue.IssueFirstEvaluator.IssueFirstEvaluator.__extract_evidence_parent()`
	# @used-by :meth:`Df.Harness.Issue.IssueFirstInheritor.IssueFirstInheritor.__evidence_parent_number()`
	# @used-by :meth:`Df.Harness.Issue.OrphanTurnIssueSpecification.OrphanTurnIssueSpecification.__resolve_parent()`
	# @used-by :meth:`Df.Harness.Issue.ParentRequirementSpecification.ParentRequirementSpecification.__extract_parent_from_evidence()`
	# @used-by :meth:`Df.Harness.Issue.Service.Service.__build_mutation_success_payload()`
	# @used-by :meth:`Df.Harness.Issue.Service.Service.cmd_create()`
	# @used-by :meth:`Df.Harness.Issue.Service.Service.cmd_edit()`
	# @used-by :meth:`Df.Harness.Issue.TurnAuditor.TurnAuditor.__extract_saved_parent()`
	@staticmethod
	def extract_parent_number(body: str, repo: str | None=None) -> int | None:
		clean = Linter.strip_fenced_blocks(body)
		m = _PARENT_DECL_RE.search(clean)
		if not m or (m.group(1) and repo and m.group(1).lower() != repo.lower()):
			r = None
		else:
			r = int(m.group(2) or m.group(3))
		return r
	# 2026-12-08 "Implement ReadOnlyTurnSpecification and design_draft turn telemetry": https://github.com/dmitry-ai/harness/issues/610
	# @used-by :func:`agent_tools.github_issue.lint_issue_markdown()`
	# @used-by :meth:`Df.Harness.Issue.IssueLintRunner.IssueLintRunner.run()`
	# @used-by :meth:`Df.Harness.Issue.RepoAuditor.RepoAuditor.__audit_comments()`
	# @used-by :meth:`Df.Harness.Issue.RepoAuditor.RepoAuditor.__audit_issues()`
	# @used-by :meth:`Df.Harness.Issue.Service.Service.__edit_parent_only()`
	# @used-by :meth:`Df.Harness.Issue.Service.Service.__lint_remote_body_for_parent()`
	# @used-by :meth:`Df.Harness.Issue.Service.Service.__mutation_readback_check()`
	# @used-by :meth:`Df.Harness.Issue.Service.Service.__post_close_comment()`
	# @used-by :meth:`Df.Harness.Issue.Service.Service.run_verified_mutation()`
	# @used-by :meth:`Df.Harness.Issue.TurnAuditor.TurnAuditor.__check_comments_evidence()`
	# @used-by :meth:`Df.Harness.Issue.TurnAuditor.TurnAuditor.__lint_saved_issue_obj()`
	# @used-by tests/101–120/114.py
	# @used-by tests/21–40/24.py::T24::t10
	# @used-by tests/21–40/25.py::T25::t4
	# @used-by tests/61–80/80.py::T80::t1
	# @used-by tests/81–100/82.py
	def lint(self, text: str, *, is_title: bool=False, target_locale: str='en-US', container_text: str | None=None, check_structure_policy: bool=True, parent_number: int | None=None, repo: str | None=None, self_number: int | None=None, workspace_root: Path | None=None, allow_triage_only: bool=False, allow_design_draft: bool=False) -> list[dict[str, Any]]:
		from Df.Harness.Grounding.LocaleVerifier import LocaleVerifier
		r: list[dict[str, Any]] = []
		if not isinstance(text, str) or not text.strip():
			r.append({'code': 'EMPTY_TEXT', 'message': 'Text is empty or whitespace-only'})
		else:
			# 2026-12-27 "Retire legacy issue regex heuristics and wire atomic scope enforcement": https://github.com/dmitry-ai/harness/issues/1054
			self.__check_encoding_and_patterns(text, r)
			if not is_title:
				self.__check_body_blocks(text, r, check_structure_policy=check_structure_policy, parent_number=parent_number, repo=repo, self_number=self_number, workspace_root=workspace_root, allow_triage_only=allow_triage_only, allow_design_draft=allow_design_draft)
			r.extend(LocaleVerifier(text, target_locale=target_locale, container_text=container_text, is_title=is_title).verify())
		return r
	# 2026-12-27 "Retire legacy issue regex heuristics and wire atomic scope enforcement": https://github.com/dmitry-ai/harness/issues/1054
	# @used-by :meth:`Df.Harness.Issue.IssueLintRunner.IssueLintRunner.run()`
	# @used-by :meth:`Df.Harness.Issue.Service.Service.__mutation_readback_check()`
	# @used-by :meth:`Df.Harness.Issue.Service.Service.run_verified_mutation()`
	# @used-by tests/101–120/114.py
	# @used-by tests/61–80/80.py::T80::t2
	# @used-by tests/81–100/82.py
	# @used-by tests/81–100/82.py::T82::t3
	# @uses :meth:`Df.Harness.Aspect.Checks.Exec5IssueAtomicScopeCheck.Exec5IssueAtomicScopeCheck.evaluate()`
	def lint_issue_scope(self, title: str | None, body: str | None, ctx: Mapping[str, Any] | None=None) -> list[dict[str, str]]:
		c = ctx if isinstance(ctx, Mapping) else {}
		pair = self.__resolve_scope_inputs(title, body, c)
		r: list[dict[str, str]] = []
		if None is not pair:
			from Df.Harness.Aspect.AspectCatalog import AspectCatalog
			from Df.Harness.Aspect.GateEngine import GateEngine
			from Df.Harness.Aspect.Stage import Stage
			from Df.Harness.Aspect.StageAdapter import StageAdapter
			# 2026-12-27 "Wire live CLI context into issue atomicity verification": https://github.com/dmitry-ai/harness/issues/1058
			ec = self.__enrich_scope_ctx(c)
			pol = self.__resolve_scope_policy(ec)
			tgt, s_ctx = StageAdapter.for_answer_prepare(pair[1], surface='markdown_file', extra={**ec, 'body': pair[1], 'policy': pol, 'title': pair[0]}, policy=pol)
			dec = GateEngine(AspectCatalog.sub_registry(AspectCatalog.ISSUE_SCOPE_ASPECT_IDS)).evaluate(Stage.ANSWER_PREPARE, tgt, s_ctx, policy=pol)
			r = [{'code': v.fingerprint or 'ISSUE_SCOPE_VIOLATION', 'message': v.message.partition(': ')[2] or v.message} for v in dec['violations']]
		return r
	# @used-by :func:`agent_tools.github_issue.normalize_newlines()`
	# @used-by :meth:`Df.Harness.Issue.Service.Service.__mutation_readback_check()`
	# @used-by :meth:`Df.Harness.Issue.Service.Service.__post_close_comment()`
	@classmethod
	def normalize_newlines(cls, text: str) -> str:
		return cls.__normalize_fn(text) if None is not cls.__normalize_fn else df_normalize(text)
	# @used-by :func:`agent_tools.github_issue.parse_parent_issue_arg()`
	# @used-by :meth:`Df.Harness.Issue.IssueLintRunner.IssueLintRunner.run()`
	# @used-by :meth:`Df.Harness.Issue.Service.Service.cmd_create()`
	# @used-by :meth:`Df.Harness.Issue.Service.Service.cmd_edit()`
	@staticmethod
	def parse_parent_arg(raw_parent: str | int | None, repo: str | None=None) -> int | None:
		if None is raw_parent or (isinstance(raw_parent, str) and not raw_parent.strip()):
			r = None
		elif isinstance(raw_parent, int) and (not isinstance(raw_parent, bool)):
			if 0 >= raw_parent:
				raise ValueError(f'Invalid --parent issue number: {raw_parent}')
			r = raw_parent
		else:
			r = Linter.__parse_parent_str(str(raw_parent).strip(), repo, raw_parent)
		return r
	# @used-by :func:`Df.Harness.lib.issue.dfh_resolve_title()`
	# @used-by :func:`agent_tools.github_issue.read_utf8_no_bom_file()`
	# @used-by :meth:`Df.Harness.Issue.IssueLintRunner.IssueLintRunner.__read_body()`
	# @used-by :meth:`Df.Harness.Issue.Service.Service.__parse_edit_inputs()`
	# @used-by :meth:`Df.Harness.Issue.Service.Service.cmd_comment()`
	# @used-by :meth:`Df.Harness.Issue.Service.Service.cmd_create()`
	@staticmethod
	def read_utf8_no_bom_file(path_str: str) -> tuple[Path, bytes, str]:
		path = Path(path_str).resolve()
		if not path.is_file():
			raise FileNotFoundError(f'Input file not found: {path}')
		raw = path.read_bytes()
		try:
			text = raw.decode('utf-8')
		except UnicodeDecodeError as exc:
			raise ValueError(f'File {path} is not valid UTF-8: {exc}') from exc
		return (path, raw, text)
	# @used-by :meth:`Df.Harness.Issue.ParentRequirementSpecification.ParentRequirementSpecification.__check_replacement_refs()`
	# @used-by :meth:`Linter.body_references_parent()`
	# @used-by :meth:`Linter.extract_parent_number()`
	@staticmethod
	def strip_fenced_blocks(text: str) -> str:
		return _FENCED_RE.sub('', text or '')
	# @used-by :func:`agent_tools.github_issue._validate_repo()`
	# @used-by :meth:`Df.Harness.Issue.IssueLintRunner.IssueLintRunner.run()`
	# @used-by :meth:`Df.Harness.Issue.RepoAuditor.RepoAuditor.audit()`
	# @used-by :meth:`Df.Harness.Issue.RepoTransferRunner.RepoTransferRunner.transfer()`
	# @used-by :meth:`Df.Harness.Issue.Service.Service.cmd_close()`
	# @used-by :meth:`Df.Harness.Issue.Service.Service.cmd_comment()`
	# @used-by :meth:`Df.Harness.Issue.Service.Service.cmd_create()`
	# @used-by :meth:`Df.Harness.Issue.Service.Service.cmd_edit()`
	@staticmethod
	def validate_repo(repo: str) -> str:
		if not REPO_RE.match(repo or ''):
			raise ValueError(f'Invalid GitHub repository "{repo}"; expected "owner/repo"')
		return repo
	# @used-by :meth:`Df.Harness.Issue.RepoTransferRunner.RepoTransferRunner.transfer()`
	@staticmethod
	def validate_slug_part(value: str, label: str) -> str:
		val = (value or '').strip()
		if not _SLUG_PART_RE.match(val):
			raise ValueError(f'Invalid {label} "{value}"')
		return val
