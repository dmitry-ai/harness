# 2026-12-02 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-02 "Scope TriggerClassifier and TurnAuditor to workspace repos and guard RepoLinkResolver OSError": https://github.com/dmitry-ai/harness/issues/443
from __future__ import annotations
from collections.abc import Collection
from Df.Harness.Issue.RepoLocator import V2_CODE_RELS
from Df.Harness.lib.grounding_md import dfh_mask_fenced_lines
from Df.Harness.lib.markdown import FILE_URI_RE, dfh_decode_file_uri, dfh_extract_markdown_sections
from pathlib import Path
import os
import re
class DiagnosticRepoScopeSpecification:
	__ABS_PATH_RE = re.compile('(?i)(?:[A-Za-z]:[/\\\\]|/usr/|/etc/|/var/|/opt/|/home/|/tmp/)[^\\s`\'")<>]+')
	__BARE_PY_RE = re.compile(r'(?<![A-Za-z0-9_./\\:-])([A-Za-z0-9_-]+\.py)\b')
	__CH_MARKER_RE = re.compile(r'(?m)(?:^|\s|`|\*\*)(?:C|H)-[1-9]\d*\b')
	__CLI_PY_CMD_RE = re.compile(r'(?i)\b(?:harness|df_github_issue)\.py\s+[a-z][a-z0-9-]+')
	__DIAG_MARKER_RE = re.compile(r'(?m)(?:^|\s|`|\*\*)(?:C|H|M)-[1-9]\d*\b')
	__M_MARKER_RE = re.compile(r'(?m)(?:^|\s|`|\*\*)M-[1-9]\d*\b')
	__REL_PY_RE = re.compile(r'(?<![A-Za-z0-9_./\\:\u2c0f\u227b\u2655\u26ef+-])([A-Za-z0-9_.\u2c0f\u227b\u2655\u26ef-]+(?:[/\\][A-Za-z0-9_.\u2c0f\u227b\u2655\u26ef-]+)+\.py)\b')
	__SKIP_WALK_DIRS = frozenset({'.git', '.venv', '__pycache__', 'build', 'dist', 'node_modules', 'venv', '\ua616', '\ua66e'})
	# @used-by :meth:`Df.Harness.Issue.ProblemBlockTargetResolver.ProblemBlockTargetResolver.__match_unstructured_repos()`
	# @used-by :meth:`test_noncode_audit_false_positives.NonCodeAuditFalsePositivesTests.test_diagnostic_repo_scope_handles_plain_abs_and_backslash_paths()`
	# @used-by :meth:`test_noncode_audit_false_positives.NonCodeAuditFalsePositivesTests.test_diagnostic_repo_scope_handles_workspace_relative_and_v2_prefixes()`
	def __init__(self, ws_repo: Path, ws_slug: str, *, ws_root: Path | None=None) -> None:
		self.__ws_repo = ws_repo
		self.__ws_slug = ws_slug
		self.__ws_root = Path(ws_root).resolve() if None is not ws_root else None
		self.__ws_prefixes = self.__build_ws_prefixes(ws_repo, ws_root)
	# @used-by :meth:`DiagnosticRepoScopeSpecification.__init__()`
	@staticmethod
	def __build_ws_prefixes(ws_repo: Path, ws_root: Path | None) -> tuple[str, ...]:
		ws_res = ws_repo.resolve()
		prefixes: list[str] = []
		root_res = Path(ws_root).resolve() if None is not ws_root else None
		if None is not root_res and ws_res.is_relative_to(root_res):
			rel_p = ws_res.relative_to(root_res).as_posix().strip('./')
			if rel_p:
				prefixes.append(f'{rel_p}/')
		ws_posix = ws_res.as_posix().rstrip('/').casefold()
		prefixes.extend((f'{c}/' for c in ('code', *V2_CODE_RELS) if ws_posix.endswith(f'/{c.casefold()}')))
		return tuple(dict.fromkeys(prefixes))
	# @used-by :meth:`DiagnosticRepoScopeSpecification.__extract_diagnostic_sections()`
	# @used-by :meth:`DiagnosticRepoScopeSpecification.is_satisfied_by()`
	@staticmethod
	def __strip_fenced(resp: str) -> str:
		return '\n'.join((ln for _, ln, fenced in dfh_mask_fenced_lines(resp or '') if not fenced))
	# @used-by :meth:`DiagnosticRepoScopeSpecification.is_satisfied_by()`
	@staticmethod
	def __extract_diagnostic_sections(resp: str) -> str:
		return dfh_extract_markdown_sections(DiagnosticRepoScopeSpecification.__strip_fenced(resp), DiagnosticRepoScopeSpecification.__DIAG_MARKER_RE)
	# @used-by :meth:`DiagnosticRepoScopeSpecification.is_satisfied_by()`
	def __has_repo_uri_or_slug(self, diag: str) -> bool:
		r = bool(self.__ws_slug and re.search(rf'https://github\.com/{re.escape(self.__ws_slug)}/(?:blob|tree)/', diag, re.I))
		if not r:
			ws_res = self.__ws_repo.resolve()
			cands = [dfh_decode_file_uri(u.strip('<>')) for u in FILE_URI_RE.findall(diag)]
			cands.extend(DiagnosticRepoScopeSpecification.__ABS_PATH_RE.findall(FILE_URI_RE.sub('', diag)))
			r = any((self.__path_targets_repo(cand, ws_res) for cand in cands))
		return r
	# @used-by :meth:`DiagnosticRepoScopeSpecification.is_satisfied_by()`
	def __matches_rel_py(self, raw_rel: str) -> bool:
		norm = raw_rel.replace('\\', '/')
		rel = norm[2:] if norm.startswith('./') else norm
		rel_cf = rel.casefold()
		for pfx in self.__ws_prefixes:
			if rel_cf.startswith(pfx.casefold()):
				rel = rel[len(pfx):]
				break
		return bool(rel) and (not rel.startswith('..')) and ((self.__ws_repo / rel).exists() or (self.__ws_repo / rel.split('/', 1)[0]).is_dir())
	# @used-by :meth:`DiagnosticRepoScopeSpecification.__has_repo_uri_or_slug()`
	def __path_targets_repo(self, raw_p: str, ws_res: Path) -> bool:
		from Df.Harness.Gate.RepoLinkResolver import RepoLinkResolver
		enc_repo, enc_slug = RepoLinkResolver.enclosing_github_repo(Path(raw_p.rstrip('.,;:')))
		return (None is not enc_repo and enc_repo == ws_res) or bool(enc_slug and self.__ws_slug and enc_slug.lower() == self.__ws_slug.lower())
	# 2026-12-14 "Implement single-pass ProblemBlockTargetResolver with section-scoped AST subtraction": https://github.com/dmitry-ai/harness/issues/721
	# @used-by :meth:`Df.Harness.Issue.ProblemBlockTargetResolver.ProblemBlockTargetResolver.__basename_context()`
	@staticmethod
	def has_bare_py_candidate(text: str) -> bool:
		return bool(DiagnosticRepoScopeSpecification.__BARE_PY_RE.search(text or ''))
	# 2026-12-14 "Implement single-pass ProblemBlockTargetResolver with section-scoped AST subtraction": https://github.com/dmitry-ai/harness/issues/721
	# @used-by :meth:`Df.Harness.Issue.ProblemBlockTargetResolver.ProblemBlockTargetResolver.__basename_context()`
	# @used-by :meth:`DiagnosticRepoScopeSpecification.is_satisfied_by()`
	@staticmethod
	def repo_py_basenames(ws_repo: Path) -> set[str]:
		names: set[str] = set()
		for _, dirs, files in os.walk(ws_repo):
			dirs[:] = [d for d in dirs if d not in DiagnosticRepoScopeSpecification.__SKIP_WALK_DIRS]
			for fn in files:
				if fn.endswith('.py'):
					names.add(fn)
		return names
	# @used-by :meth:`Df.Harness.Issue.ProblemBlockTargetResolver.ProblemBlockTargetResolver.audit_target_repos()`
	@staticmethod
	def has_unstructured_diag_markers(resp: str) -> bool:
		return bool(DiagnosticRepoScopeSpecification.__CH_MARKER_RE.search(resp)) and bool(DiagnosticRepoScopeSpecification.__M_MARKER_RE.search(resp))
	# 2026-12-14 "Implement single-pass ProblemBlockTargetResolver with section-scoped AST subtraction": https://github.com/dmitry-ai/harness/issues/721
	# @used-by :meth:`Df.Harness.Issue.ProblemBlockTargetResolver.ProblemBlockTargetResolver.__match_unstructured_repos()`
	# @used-by :meth:`test_noncode_audit_false_positives.NonCodeAuditFalsePositivesTests.test_diagnostic_repo_scope_handles_plain_abs_and_backslash_paths()`
	# @used-by :meth:`test_noncode_audit_false_positives.NonCodeAuditFalsePositivesTests.test_diagnostic_repo_scope_handles_workspace_relative_and_v2_prefixes()`
	def is_satisfied_by(self, resp: str, *, ambiguous_py_basenames: Collection[str]=frozenset(), py_basenames: Collection[str] | None=None, require_marker_sections: bool=True) -> bool:
		diag = DiagnosticRepoScopeSpecification.__extract_diagnostic_sections(resp) if require_marker_sections else DiagnosticRepoScopeSpecification.__strip_fenced(resp)
		if not diag:
			r = False
		elif self.__has_repo_uri_or_slug(diag):
			r = True
		else:
			clean = DiagnosticRepoScopeSpecification.__CLI_PY_CMD_RE.sub('', DiagnosticRepoScopeSpecification.__ABS_PATH_RE.sub('', FILE_URI_RE.sub('', diag)))
			rel_hits = DiagnosticRepoScopeSpecification.__REL_PY_RE.findall(clean)
			if any((self.__matches_rel_py(rel) for rel in rel_hits)):
				r = True
			else:
				bare_hits = DiagnosticRepoScopeSpecification.__BARE_PY_RE.findall(clean)
				if bare_hits:
					repo_names = set(py_basenames) if None is not py_basenames else DiagnosticRepoScopeSpecification.repo_py_basenames(self.__ws_repo)
					r = bool(set(bare_hits) & (repo_names - set(ambiguous_py_basenames)))
				else:
					r = False
		return r
