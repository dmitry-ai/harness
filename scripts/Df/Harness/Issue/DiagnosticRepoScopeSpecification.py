# 2026-12-02 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-02 "Scope TriggerClassifier and TurnAuditor to workspace repos and guard RepoLinkResolver OSError": https://github.com/dmitry-ai/harness/issues/443
from __future__ import annotations
from Df.Harness.Issue.RepoLocator import V2_CODE_RELS
from Df.Harness.lib.markdown import FILE_URI_RE, dfh_decode_file_uri, dfh_extract_markdown_sections
from pathlib import Path
import json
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
	# @used-by :meth:`DiagnosticRepoScopeSpecification.is_audit_target()`
	# @used-by :meth:`test_noncode_audit_false_positives.NonCodeAuditFalsePositivesTests.test_diagnostic_repo_scope_handles_plain_abs_and_backslash_paths()`
	# @used-by :meth:`test_noncode_audit_false_positives.NonCodeAuditFalsePositivesTests.test_diagnostic_repo_scope_handles_workspace_relative_and_v2_prefixes()`
	# @used-by :meth:`test_noncode_audit_false_positives.NonCodeAuditFalsePositivesTests.test_diagnostic_repo_scope_isolates_shared_leaf_names_and_non_meta_json()`
	# @used-by :meth:`test_noncode_audit_false_positives.NonCodeAuditFalsePositivesTests.test_diagnostic_repo_scope_matches_subdir_worktree_and_v2_root_source_paths()`
	# @used-by :meth:`test_noncode_audit_false_positives.NonCodeAuditFalsePositivesTests.test_diagnostic_repo_scope_reuses_canonical_doc5_ast_and_fences()`
	def __init__(self, ws_repo: Path, ws_slug: str, *, ws_root: Path | None=None) -> None:
		self.__ws_repo = ws_repo
		self.__ws_slug = ws_slug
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
	# @used-by :meth:`DiagnosticRepoScopeSpecification.is_satisfied_by()`
	@staticmethod
	def __extract_diagnostic_sections(resp: str) -> str:
		return dfh_extract_markdown_sections(re.sub(r'```[\s\S]*?```', '', resp or ''), DiagnosticRepoScopeSpecification.__DIAG_MARKER_RE)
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
	# @used-by :meth:`DiagnosticRepoScopeSpecification.__source_path_targets_repo()`
	def __path_targets_repo(self, raw_p: str, ws_res: Path) -> bool:
		from Df.Harness.Gate.RepoLinkResolver import RepoLinkResolver
		enc_repo, enc_slug = RepoLinkResolver.enclosing_github_repo(Path(raw_p.rstrip('.,;:')))
		return (None is not enc_repo and enc_repo == ws_res) or bool(enc_slug and self.__ws_slug and enc_slug.lower() == self.__ws_slug.lower())
	# @used-by :meth:`DiagnosticRepoScopeSpecification.is_satisfied_by()`
	@staticmethod
	def __repo_py_basenames(ws_repo: Path) -> set[str]:
		names: set[str] = set()
		for _, dirs, files in os.walk(ws_repo):
			dirs[:] = [d for d in dirs if d not in DiagnosticRepoScopeSpecification.__SKIP_WALK_DIRS]
			for fn in files:
				if fn.endswith('.py'):
					names.add(fn)
		return names
	# @used-by :meth:`Df.Harness.Issue.TurnAuditor.TurnAuditor.__check_diagnostic_audit_filing()`
	@staticmethod
	def has_unstructured_diag_markers(resp: str) -> bool:
		return bool(DiagnosticRepoScopeSpecification.__CH_MARKER_RE.search(resp)) and bool(DiagnosticRepoScopeSpecification.__M_MARKER_RE.search(resp))
	# 2026-12-13 "Scope TurnAuditor DOC-5 diagnostic filing to implicated workspace repositories": https://github.com/dmitry-ai/harness/issues/704
	# @used-by :meth:`DiagnosticRepoScopeSpecification.__structured_meta_targets()`
	@staticmethod
	def __add_meta_source_project(sp: object, names: set[str], raw_paths: list[str]) -> None:
		if isinstance(sp, dict):
			sp_path = str(sp.get('Path') or '').strip()
			if sp_path:
				raw_paths.append(sp_path)
			else:
				sp_name = str(sp.get('Name') or '').strip().lower()
				if sp_name:
					names.add(sp_name)
	# @used-by :meth:`DiagnosticRepoScopeSpecification.__structured_meta_targets()`
	@staticmethod
	def __extract_json_fences(body: str) -> list[str]:
		out: list[str] = []
		ch, width, buf = ('', 0, [])
		for line in (body or '').splitlines():
			if not ch:
				m = re.match(r'^ {0,3}(`{3,}|~{3,})[ \t]*json\b(.*)$', line, re.I)
				if None is not m and ('~' == m.group(1)[0] or '`' not in m.group(2)):
					ch, width, buf = (m.group(1)[0], len(m.group(1)), [])
			elif re.match(rf'^ {{0,3}}{re.escape(ch)}{{{width},}}[ \t]*$', line):
				out.append('\n'.join(buf))
				ch, width, buf = ('', 0, [])
			else:
				buf.append(line)
		return out
	# @used-by :meth:`DiagnosticRepoScopeSpecification.__structured_meta_targets()`
	@staticmethod
	def __extract_meta_bodies(resp: str) -> list[str]:
		from Df.Harness.Grounding.HeadingTreeParser import HeadingTreeParser
		from Df.Harness.Grounding.MixedTurnProblemSchema import MixedTurnProblemSchema
		from Df.Harness.Grounding.StandaloneProblemSchema import StandaloneProblemSchema
		roots = HeadingTreeParser(resp or '').parse()
		blocks = MixedTurnProblemSchema(roots).extract()['blocks'] if MixedTurnProblemSchema.has_mixed_sections(roots) else StandaloneProblemSchema(roots).extract()['blocks']
		return [blk['sections'][0][1] for blk in blocks if 0 in (blk.get('sections') or {})]
	# @used-by :meth:`DiagnosticRepoScopeSpecification.matches_structured_metadata()`
	def __source_path_targets_repo(self, raw_p: str, ws_res: Path) -> bool:
		r = self.__path_targets_repo(raw_p, ws_res)
		if not r:
			try:
				sp_res = Path(raw_p).resolve()
				r = sp_res == ws_res or any(((sp_res / rel).resolve() == ws_res for rel in ('code', *V2_CODE_RELS)))
			except OSError:
				r = False
		return r
	# 2026-12-13 "Scope TurnAuditor DOC-5 diagnostic filing to implicated workspace repositories": https://github.com/dmitry-ai/harness/issues/704
	# @used-by :meth:`DiagnosticRepoScopeSpecification.matches_structured_metadata()`
	@classmethod
	def __structured_meta_targets(cls, resp: str) -> tuple[set[str], set[str], list[str]]:
		from Df.Harness.lib.shell import dfh_parse_issue_url
		issue_slugs: set[str] = set()
		names: set[str] = set()
		raw_paths: list[str] = []
		for body in cls.__extract_meta_bodies(resp):
			for raw_json in cls.__extract_json_fences(body):
				try:
					obj = json.loads(raw_json)
				except ValueError:
					continue
				if isinstance(obj, dict):
					parsed = dfh_parse_issue_url(str(obj.get('Issue') or '').strip())
					if None is not parsed:
						issue_slugs.add(parsed[0].lower())
					cls.__add_meta_source_project(obj.get('Source Project'), names, raw_paths)
		return (issue_slugs, names, raw_paths)
	# @used-by :meth:`test_noncode_audit_false_positives.NonCodeAuditFalsePositivesTests.test_diagnostic_repo_scope_handles_plain_abs_and_backslash_paths()`
	# @used-by :meth:`test_noncode_audit_false_positives.NonCodeAuditFalsePositivesTests.test_diagnostic_repo_scope_handles_workspace_relative_and_v2_prefixes()`
	def is_satisfied_by(self, resp: str) -> bool:
		diag = DiagnosticRepoScopeSpecification.__extract_diagnostic_sections(resp)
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
				r = bool(bare_hits and (set(bare_hits) & DiagnosticRepoScopeSpecification.__repo_py_basenames(self.__ws_repo)))
		return r
	# 2026-12-13 "Scope TurnAuditor DOC-5 diagnostic filing to implicated workspace repositories": https://github.com/dmitry-ai/harness/issues/704
	# @used-by :meth:`Df.Harness.Issue.TurnAuditor.TurnAuditor.__check_diagnostic_audit_filing()`
	@classmethod
	def is_audit_target(cls, ws_repo: Path, ws_slug: str, resp: str, *, ws_root: Path | None=None, has_struct: bool=False, single_repo: bool=False) -> bool:
		spec = cls(ws_repo, ws_slug, ws_root=ws_root)
		return (has_struct and (single_repo or spec.matches_structured_metadata(resp))) or spec.is_satisfied_by(resp)
	# 2026-12-13 "Scope TurnAuditor DOC-5 diagnostic filing to implicated workspace repositories": https://github.com/dmitry-ai/harness/issues/704
	# @used-by :meth:`DiagnosticRepoScopeSpecification.is_audit_target()`
	# @used-by :meth:`test_noncode_audit_false_positives.NonCodeAuditFalsePositivesTests.test_diagnostic_repo_scope_isolates_shared_leaf_names_and_non_meta_json()`
	# @used-by :meth:`test_noncode_audit_false_positives.NonCodeAuditFalsePositivesTests.test_diagnostic_repo_scope_matches_subdir_worktree_and_v2_root_source_paths()`
	# @used-by :meth:`test_noncode_audit_false_positives.NonCodeAuditFalsePositivesTests.test_diagnostic_repo_scope_reuses_canonical_doc5_ast_and_fences()`
	def matches_structured_metadata(self, resp: str) -> bool:
		issue_slugs, names, raw_paths = self.__structured_meta_targets(resp)
		ws_low = self.__ws_slug.lower()
		ws_res = self.__ws_repo.resolve()
		return ws_low in issue_slugs or ws_low in names or ws_low.rsplit('/', 1)[-1] in names or self.__ws_repo.name.lower() in names or any((self.__source_path_targets_repo(sp, ws_res) for sp in raw_paths))
