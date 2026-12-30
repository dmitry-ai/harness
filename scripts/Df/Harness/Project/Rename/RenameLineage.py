# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
import hashlib
import json
from pathlib import Path
# 2026-11-26 "Move analysis workflow classes into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/380
class RenameLineage:
	# 2026-12-29
	# "Allow Harness protocol doc reads in RenameLineage.find_sibling_project_path":
	# https://github.com/dmitry-ai/harness/issues/1252
	_HARNESS_DOC_DIRS = frozenset({'agents', 'references', 'rules', 'skills'})
	# 2026-12-29
	# "Allow Harness protocol doc reads in RenameLineage.find_sibling_project_path":
	# https://github.com/dmitry-ai/harness/issues/1252
	# @used-by :meth:`RenameLineage.__is_allowed_candidate()`
	@classmethod
	def __harness_doc_roots(cls) -> tuple[Path, ...]:
		code_root = Path(__file__).resolve().parents[5]
		# 2026-12-30
		# "Scope sibling isolation to daily projects and admit read-only cross-project journals":
		# https://github.com/dmitry-ai/harness/issues/1405
		roots, metas = ([code_root], [])
		if ('Ⰿ', '≻', '♕', '⛯') == code_root.parts[-4:]:
			metas.append(code_root.parents[3])
		elif 'worktrees' == code_root.parent.name and 'ꘖ' == code_root.parents[2].name:
			main_meta = code_root.parents[3]
			metas.append(main_meta)
			if (main_root := main_meta / 'Ⰿ/≻/♕/⛯').is_dir():
				roots.append(main_root)
		return tuple((root / d for root in roots for d in cls._HARNESS_DOC_DIRS)) + tuple((m / j for m in metas for j in ('ꙮ', '🕮/ꙮM')))
	# @used-by :meth:`RenameLineage.same_journal_identity_with_rename()`
	# @used-by :meth:`RenameLineage.same_project_root_check()`
	@classmethod
	def __has_rename_lineage(cls, existing_root: Path, missing_root: Path) -> bool:
		target_key = missing_root.as_posix().casefold()
		return any((cand.as_posix().casefold() == target_key for cand in cls.__rename_lineage_roots(existing_root)))
	# 2026-12-30
	# "Scope sibling isolation to daily projects and admit read-only cross-project journals":
	# https://github.com/dmitry-ai/harness/issues/1405
	# @used-by :meth:`RenameLineage.find_sibling_project_path_scoped()`
	@classmethod
	def __is_allowed_candidate(cls, candidate: Path, project_root: Path, extra_allowed_roots: tuple[Path, ...], allow_journal_reads: bool) -> bool:
		allowed = (project_root, *cls.__rename_lineage_roots(project_root))
		in_project = any((cls.__is_relative_ci(candidate, rp) or cls.__is_relative_ci(rp, candidate) for rp in allowed))
		in_extra = any((cls.__is_relative_ci(candidate, ep) for ep in extra_allowed_roots))
		in_harness = any((cls.__is_relative_ci(candidate, dp) for dp in cls.__harness_doc_roots()))
		return in_project or in_extra or in_harness or (allow_journal_reads and cls.__is_readonly_journal(candidate))
	# 2026-12-30
	# "Scope sibling isolation to daily projects and admit read-only cross-project journals":
	# https://github.com/dmitry-ai/harness/issues/1405
	# @used-by :meth:`RenameLineage.__is_allowed_candidate()`
	@staticmethod
	def __is_readonly_journal(candidate: Path) -> bool:
		from Df.Harness.Journal.JournalCoordinateResolver import JournalCoordinateResolver
		return JournalCoordinateResolver.is_readonly_journal_path(candidate)
	# 2026-12-30
	# "Scope sibling isolation to daily projects and admit read-only cross-project journals":
	# https://github.com/dmitry-ai/harness/issues/1405
	# @used-by :meth:`RenameLineage.__is_allowed_candidate()`
	# @used-by :meth:`RenameLineage.find_sibling_project_path_scoped()`
	@staticmethod
	def __is_relative_ci(cand: Path, base: Path) -> bool:
		c_p, b_p = (cand.as_posix().casefold().rstrip('/'), base.as_posix().casefold().rstrip('/'))
		return c_p == b_p or c_p.startswith(b_p + '/')
	# @used-by :meth:`RenameLineage.same_journal_identity_with_rename()`
	@staticmethod
	def __is_under_journal_root(path: Path) -> Path | None:
		r = None
		if '\ua66e' == path.name:
			r = path.parent
		elif '\ua66e' == path.parent.name and path.name in ('1 - Analysis', '1 - \u0410\u043d\u0430\u043b\u0438\u0437'):
			r = path.parent.parent
		return r
	# @used-by :meth:`RenameLineage.__has_rename_lineage()`
	# @used-by :meth:`RenameLineage.__is_allowed_candidate()`
	@staticmethod
	def __rename_lineage_roots(existing_root: Path) -> tuple[Path, ...]:
		pj_path = existing_root / '\ua616/project.json'
		r: list[Path] = []
		if pj_path.is_file():
			try:
				history = json.loads(pj_path.read_text(encoding='utf-8-sig')).get('renamed_from') or []
			except (OSError, ValueError):
				history = []
			for item in history:
				if isinstance(item, dict) and item.get('from'):
					cand = Path(str(item['from'])).resolve()
					if not cand.is_dir():
						r.append(cand)
		return tuple(r)
	# @used-by :func:`agent_tools.project_rename_state.capture_file_sha()`
	# @used-by :meth:`Df.Harness.Project.Rename.ProjectRenamer.ProjectRenamer.__sync_registrations()`
	# @used-by :meth:`Df.Harness.Project.Rename.StateRewriter.StateRewriter.refresh_workflow_file_hash()`
	@staticmethod
	def capture_file_sha(path: Path) -> str | None:
		return hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None
	# 2026-12-30
	# "Scope sibling isolation to daily projects and admit read-only cross-project journals":
	# https://github.com/dmitry-ai/harness/issues/1405
	# @used-by :func:`agent_tools.project_rename_state.daily_root_for()`
	# @used-by tests/181–200/190.py::T190::t4
	@staticmethod
	def daily_root_for(project_root: Path) -> Path | None:
		return next((p for p in project_root.parents if 'daily' == p.name.casefold()), None)
	# 2026-11-28 "Recognize cross-repo approved arch-auditor receipts in Enforcement.verify_staged": https://github.com/dmitry-ai/harness/issues/467
	# @used-by :func:`agent_tools.project_rename_state.find_sibling_project_path()`
	# @used-by tests/121–140/137.py::T137::t1
	# @used-by tests/181–200/190.py::T190::t1
	@classmethod
	def find_sibling_project_path(cls, raw_val: str, project_root: Path, daily_root: Path | None, *, extra_allowed_roots: tuple[Path, ...]=()) -> Path | None:
		# 2026-12-30
		# "Scope sibling isolation to daily projects and admit read-only cross-project journals":
		# https://github.com/dmitry-ai/harness/issues/1405
		return cls.find_sibling_project_path_scoped(raw_val, (project_root, daily_root), extra_allowed_roots=extra_allowed_roots)
	# 2026-12-30
	# "Scope sibling isolation to daily projects and admit read-only cross-project journals":
	# https://github.com/dmitry-ai/harness/issues/1405
	# @used-by :func:`agent_tools.project_rename_state.find_sibling_project_path_scoped()`
	# @used-by :meth:`RenameLineage.find_sibling_project_path()`
	# @used-by tests/181–200/190.py::T190::t1
	@classmethod
	def find_sibling_project_path_scoped(cls, raw_val: str, scope: tuple[Path, Path | None], *, extra_allowed_roots: tuple[Path, ...]=(), allow_journal_reads: bool=False) -> Path | None:
		project_root, daily_root = scope
		r: Path | None = None
		if None is not daily_root:
			try:
				candidate = Path(raw_val).resolve()
			except OSError:
				candidate = None
			if None is not candidate and cls.__is_relative_ci(candidate, daily_root) and (not cls.__is_allowed_candidate(candidate, project_root, extra_allowed_roots, allow_journal_reads)):
				r = candidate
		return r
	# @used-by :func:`agent_tools.project_rename_state._path_pairs()`
	# @used-by :meth:`Df.Harness.Project.Rename.PostRenameVerifier.PostRenameVerifier.__launcher_stale_files()`
	# @used-by :meth:`Df.Harness.Project.Rename.PostRenameVerifier.PostRenameVerifier.__verify_journal_regression()`
	# @used-by :meth:`Df.Harness.Project.Rename.StateRewriter.StateRewriter.migrate_journal_state()`
	# @used-by :meth:`Df.Harness.Project.Rename.StateRewriter.StateRewriter.rewrite()`
	# @used-by :meth:`Df.Harness.Project.Rename.StateRewriter.StateRewriter.rewrite_launcher_handoffs()`
	@staticmethod
	def path_pairs(old_root: Path, new_root: Path, old_state: Path | None, new_state: Path | None) -> list[tuple[str, str]]:
		raw: list[tuple[Path, Path]] = []
		if None is not old_state and None is not new_state:
			raw.append((old_state, new_state))
		raw.append((old_root, new_root))
		r: list[tuple[str, str]] = []
		for src, dst in raw:
			r.extend([(src.as_uri(), dst.as_uri()), (str(src), str(dst))])
			if src.as_posix() != str(src):
				r.append((src.as_posix(), dst.as_posix()))
		return r
	# @used-by :func:`agent_tools.project_rename_state.same_journal_identity_with_rename()`
	@classmethod
	def same_journal_identity_with_rename(cls, first: str | Path | None, second: str | Path | None, canon_fn) -> bool:
		r = False
		if isinstance(first, (str, Path)) and isinstance(second, (str, Path)) and str(first).strip() and str(second).strip():
			c1, c2 = (canon_fn(first), canon_fn(second))
			if c1 == c2:
				r = True
			else:
				r1, r2 = (cls.__is_under_journal_root(c1), cls.__is_under_journal_root(c2))
				if None is not r1 and None is not r2:
					r = (r1.is_dir() and (not r2.is_dir()) and cls.__has_rename_lineage(r1, r2)) or (r2.is_dir() and (not r1.is_dir()) and cls.__has_rename_lineage(r2, r1))
		return r
	# @used-by :func:`agent_tools.project_rename_state.same_project_root_check()`
	@classmethod
	def same_project_root_check(cls, first: str | Path | None, second: str | Path | None, canon_fn, key_fn) -> bool:
		r = False
		if None is not first and None is not second:
			s1, s2 = (str(first).strip(), str(second).strip())
			if s1 and s2 and (not (isinstance(first, str) and (not Path(s1).is_absolute()))) and (not (isinstance(second, str) and (not Path(s2).is_absolute()))):
				try:
					c1, c2 = (canon_fn(s1), canon_fn(s2))
					r = True if key_fn(c1) == key_fn(c2) else ((c1.is_dir() and (not c2.is_dir()) and cls.__has_rename_lineage(c1, c2)) or (c2.is_dir() and (not c1.is_dir()) and cls.__has_rename_lineage(c2, c1)))
				except (OSError, ValueError):
					r = False
		return r
