# 2026-12-12 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-12 "Exempt initial empty-repository scaffold writes in IssueFirstEvaluator": https://github.com/dmitry-ai/harness/issues/681
from __future__ import annotations
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any
from Df.Harness.Git.HostPathNormalizer import HostPathNormalizer
class InitialScaffoldSpecification:
	INITIAL_SCAFFOLD_FILES = frozenset({'.editorconfig', '.gitignore', 'readme.md'})
	# @used-by :meth:`InitialScaffoldSpecification.repo_has_no_head_commit()`
	@staticmethod
	def __head_ref_target(dot_git: Path) -> str | None:
		r: str | None = None
		head_file = dot_git / 'HEAD'
		if head_file.is_file():
			try:
				raw = head_file.read_text(encoding='utf-8', errors='replace').strip()
				if raw.lower().startswith('ref:'):
					r = raw[4:].strip()
			except OSError:
				r = None
		return r
	# @used-by :meth:`InitialScaffoldSpecification.matches_repo_init()`
	@staticmethod
	def __norm_root(raw: Any) -> str:
		txt = str(raw or '').strip()
		if not txt:
			r = ''
		else:
			try:
				r = HostPathNormalizer(txt).normalize().resolve().as_posix().casefold()
			except OSError:
				r = txt.replace('\\', '/').rstrip('/').casefold()
		return r
	# @used-by :meth:`InitialScaffoldSpecification.repo_has_no_head_commit()`
	@staticmethod
	def __packed_has_ref(dot_git: Path, ref_rel: str) -> bool:
		packed = dot_git / 'packed-refs'
		r = False
		if packed.is_file():
			try:
				r = any((ln.strip().endswith(' ' + ref_rel) for ln in packed.read_text(encoding='utf-8', errors='replace').splitlines() if ln.strip() and (not ln.lstrip().startswith('#')) and (not ln.lstrip().startswith('^'))))
			except OSError:
				r = False
		return r
	# @used-by :meth:`InitialScaffoldSpecification.is_exempt()`
	@classmethod
	def __resolve_rel_path(cls, ev: Mapping[str, Any]) -> str:
		rel = str(ev.get('rel_path') or '').strip()
		if rel:
			r = rel
		else:
			raw_path, raw_root = (str(ev.get('path') or '').strip(), str(ev.get('repo_root') or '').strip())
			if raw_path and raw_root:
				try:
					r = HostPathNormalizer(raw_path).normalize().resolve().relative_to(HostPathNormalizer(raw_root).normalize().resolve()).as_posix()
				except (OSError, ValueError):
					r = ''
			else:
				r = ''
		return r
	# @used-by :meth:`Df.Harness.Issue.IssueFirstEvaluator.IssueFirstEvaluator.__handle_code_write()`
	@classmethod
	def is_exempt(cls, ev: Mapping[str, Any], repo_state: Mapping[str, Any], repo_inits: Sequence[Mapping[str, Any]]) -> bool:
		rel_path = cls.__resolve_rel_path(ev)
		cls_name = str(ev.get('classification') or 'production')
		if not cls.is_scaffold_path(rel_path, cls_name):
			r = False
		elif repo_state.get('established_parents') or repo_state.get('closed_parents') or repo_state.get('non_scaffold_write_seen'):
			r = False
		else:
			slug = str(repo_state.get('repo_slug') or ev.get('repo_slug') or '').strip()
			repo_root = str(repo_state.get('repo_root') or ev.get('repo_root') or '').strip()
			r = cls.repo_has_no_head_commit(repo_root) or cls.matches_repo_init(slug, repo_root, repo_inits)
		return r
	# @used-by :meth:`Df.Harness.Issue.DirtyIssueFirstScanner.DirtyIssueFirstScanner.__parse_dirty_porcelain()`
	# @used-by :meth:`Df.Harness.Issue.IssueFirstEvaluator.IssueFirstEvaluator.__handle_code_write()`
	# @used-by :meth:`InitialScaffoldSpecification.is_exempt()`
	@classmethod
	def is_scaffold_path(cls, rel_path: str, classification: str='non_code') -> bool:
		norm = str(rel_path or '').replace('\\', '/').strip()
		while norm.startswith('./'):
			norm = norm[2:]
		norm = norm.lstrip('/')
		return 'non_code' == str(classification or '').strip().lower() and bool(norm) and ('/' not in norm) and norm.lower() in cls.INITIAL_SCAFFOLD_FILES
	# @used-by :meth:`InitialScaffoldSpecification.is_exempt()`
	# @used-by tests/101–120/111.py::T111::t8
	@classmethod
	def matches_repo_init(cls, slug: str, repo_root: str | Path | None, repo_inits: Sequence[Mapping[str, Any]]) -> bool:
		slug_low = str(slug or '').strip().lower()
		root_norm = cls.__norm_root(repo_root)
		r = False
		for ev in repo_inits:
			if ev.get('action') not in ('gh_repo_create', 'git_init'):
				continue
			ev_slug = str(ev.get('repo_slug') or '').strip().lower()
			ev_root = cls.__norm_root(ev.get('repo_root'))
			if (slug_low and ev_slug and slug_low == ev_slug) or (root_norm and ev_root and root_norm == ev_root):
				r = True
				break
		return r
	# @used-by :meth:`Df.Harness.Issue.DirtyIssueFirstScanner.DirtyIssueFirstScanner.__parse_dirty_porcelain()`
	# @used-by :meth:`InitialScaffoldSpecification.is_exempt()`
	@classmethod
	def repo_has_no_head_commit(cls, repo_root: str | Path | None) -> bool:
		r = False
		if repo_root and str(repo_root).strip():
			dot_git = Path(str(repo_root)) / '.git'
			if dot_git.is_dir():
				ref_rel = cls.__head_ref_target(dot_git)
				if None is ref_rel:
					r = not (dot_git / 'HEAD').is_file()
				else:
					r = (not (dot_git / ref_rel).is_file()) and (not cls.__packed_has_ref(dot_git, ref_rel))
		return r
