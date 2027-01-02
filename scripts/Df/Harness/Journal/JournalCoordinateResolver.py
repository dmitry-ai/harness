# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any
from Df.Harness.Gate.HookWorkspaceLocator import HookWorkspaceLocator
from Df.Harness.Journal.JournalCoordinate import JournalCoordinate
import re
# 2026-12-30
# "Implement JournalCoordinate value object, JournalCoordinateResolver, and manual journal provenance":
# https://github.com/dmitry-ai/harness/issues/1412
class JournalCoordinateResolver:
	MAX_READ_BYTES = 2097152
	__HEADING_NUM_RE = re.compile(r'^(\d+(?:\.\d+)*)(?:[.)\s]|$)')
	__LEGACY_SUBS = ('1 - Analysis', '1 - Анализ')
	__REQ_SIDES = frozenset({'req', '≻'})
	__RES_SIDES = frozenset({'res', '≺'})
	# 2026-12-30
	# "Implement JournalCoordinate value object, JournalCoordinateResolver, and manual journal provenance":
	# https://github.com/dmitry-ai/harness/issues/1412
	# @used-by :meth:`JournalCoordinateResolver.read_entry()`
	@classmethod
	def __attach_request(cls, coord: JournalCoordinate, project_root: Path | str | None, opts: Mapping[str, Any], out: dict[str, Any]) -> None:
		if opts.get('include_request') and '≺' == coord.side and None is not coord.step:
			req_c = JournalCoordinate(is_manual=coord.is_manual, project=coord.project, raw=coord.raw, side='≻', step=coord.step)
			req_res = cls.read_entry(req_c, project_root, options={**opts, 'include_request': False})
			out['request_path'] = req_res.get('path') if req_res.get('ok') else None
			out['request_text'] = req_res.get('text') if req_res.get('ok') else None
	# 2026-12-30
	# "Implement JournalCoordinate value object, JournalCoordinateResolver, and manual journal provenance":
	# https://github.com/dmitry-ai/harness/issues/1412
	# @used-by :meth:`JournalCoordinateResolver.__resolve_entry_file()`
	@classmethod
	def __bucket_names(cls, step: int) -> tuple[str, str]:
		b_size = int(cls.__var('JOURNAL_BUCKET_SIZE', '20'))
		lo = ((step - 1) // b_size) * b_size + 1
		hi = lo + b_size - 1
		return (f'{lo}–{hi}', f'{lo}-{hi}')
	# 2026-12-30
	# "Implement JournalCoordinate value object, JournalCoordinateResolver, and manual journal provenance":
	# https://github.com/dmitry-ai/harness/issues/1412
	# @used-by :meth:`JournalCoordinateResolver.resolve()`
	@classmethod
	def __cand_dirs(cls, root_res: Path | None, j_res: Path | None, coord: JournalCoordinate) -> list[tuple[Path, Path]]:
		sides = ('≻', 'req') if '≻' == coord.side else ('≺', 'res')
		out: list[tuple[Path, Path]] = []
		if (not coord.is_manual) and None is coord.project and None is not j_res:
			out.extend(((j_res, j_res / s) for s in sides))
		if None is not root_res:
			for base in cls.__journal_bases(root_res, coord.is_manual):
				out.extend(((root_res, base / s) for s in sides))
		return out
	# 2026-12-30
	# "Implement JournalCoordinate value object, JournalCoordinateResolver, and manual journal provenance":
	# https://github.com/dmitry-ai/harness/issues/1412
	# @used-by :meth:`JournalCoordinateResolver.__resolve_root_summary()`
	@classmethod
	def __collect_side_steps(cls, boundary: Path, j_dir: Path, sides: tuple[str, ...]) -> list[int]:
		nums: set[int] = set()
		for s in sides:
			sd = j_dir / s
			if cls.__is_confined_path(boundary, sd, want_dir=True):
				for child in cls.__iter_dir(sd):
					if cls.__is_step_md(boundary, child):
						nums.add(int(child.stem))
					elif cls.__is_confined_path(boundary, child, want_dir=True):
						nums.update((int(bf.stem) for bf in cls.__iter_dir(child) if cls.__is_step_md(boundary, bf)))
		return sorted(nums)
	# 2026-12-30
	# "Implement JournalCoordinate value object, JournalCoordinateResolver, and manual journal provenance":
	# https://github.com/dmitry-ai/harness/issues/1412
	# @used-by :meth:`JournalCoordinateResolver.__collect_side_steps()`
	# @used-by :meth:`JournalCoordinateResolver.__is_step_md()`
	# @used-by :meth:`JournalCoordinateResolver.__resolve_entry_file()`
	# @used-by :meth:`JournalCoordinateResolver.__resolve_root_summary()`
	@staticmethod
	def __is_confined_path(boundary: Path, cand: Path, *, want_dir: bool) -> bool:
		r = False
		ok_kind = cand.is_dir() if want_dir else cand.is_file()
		if ok_kind and (not HookWorkspaceLocator.is_link(cand)):
			try:
				if cand.is_relative_to(boundary) and cand.resolve().is_relative_to(boundary):
					cur, linked = (boundary, False)
					for part in cand.relative_to(boundary).parts:
						cur = cur / part
						if HookWorkspaceLocator.is_link(cur):
							linked = True
							break
					r = not linked
			except OSError:
				r = False
		return r
	# 2026-12-30
	# "Implement JournalCoordinate value object, JournalCoordinateResolver, and manual journal provenance":
	# https://github.com/dmitry-ai/harness/issues/1412
	# @used-by :meth:`JournalCoordinateResolver.__collect_side_steps()`
	@classmethod
	def __is_step_md(cls, boundary: Path, cand: Path) -> bool:
		return '.md' == cand.suffix.lower() and cand.stem.isascii() and cand.stem.isdigit() and cls.__is_confined_path(boundary, cand, want_dir=False)
	# 2026-12-30
	# "Implement JournalCoordinate value object, JournalCoordinateResolver, and manual journal provenance":
	# https://github.com/dmitry-ai/harness/issues/1412
	# @used-by :meth:`JournalCoordinateResolver.__collect_side_steps()`
	@staticmethod
	def __iter_dir(d: Path) -> list[Path]:
		try:
			r = list(d.iterdir())
		except OSError:
			r = []
		return r
	# 2026-12-30
	# "Implement JournalCoordinate value object, JournalCoordinateResolver, and manual journal provenance":
	# https://github.com/dmitry-ai/harness/issues/1412
	# @used-by :meth:`JournalCoordinateResolver.__cand_dirs()`
	# @used-by :meth:`JournalCoordinateResolver.__resolve_root_summary()`
	@classmethod
	def __journal_bases(cls, root_res: Path, is_manual: bool) -> tuple[Path, ...]:
		if is_manual:
			sub = f"{cls.__var('BOOK_DIR_NAME', '🕮')}/{cls.__var('MANUAL_JOURNAL_DIR_NAME', 'ꙮM')}"
			r = (root_res / sub, root_res / '_' / sub)
		else:
			jn = cls.__var('JOURNAL_DIR_NAME', 'ꙮ')
			r = (root_res / jn, root_res / '_' / jn, *(root_res / jn / leg for leg in cls.__LEGACY_SUBS))
		return r
	# 2026-12-30
	# "Implement JournalCoordinate value object, JournalCoordinateResolver, and manual journal provenance":
	# https://github.com/dmitry-ai/harness/issues/1412
	# @used-by :meth:`JournalCoordinateResolver.__resolve_target_root()`
	# @used-by :meth:`JournalCoordinateResolver.resolve()`
	@staticmethod
	def __norm_dir(raw: Path | str | None, base: Path | None = None) -> Path | None:
		r: Path | None = None
		if raw:
			cand = Path(raw)
			if None is not base and (not cand.is_absolute()):
				cand = base / cand
			if not HookWorkspaceLocator.is_link(cand):
				try:
					res = cand.resolve()
					if res.is_dir():
						r = res
				except OSError:
					r = None
		return r
	# 2026-12-30
	# "Implement JournalCoordinate value object, JournalCoordinateResolver, and manual journal provenance":
	# https://github.com/dmitry-ai/harness/issues/1412
	# @used-by :meth:`JournalCoordinateResolver.read_entry()`
	@classmethod
	def __read_file_text(cls, path: Path, max_bytes: int, raw_header: bool) -> tuple[str | None, str, dict[str, Any] | None, str]:
		from Df.Harness.Meta.HeaderRenderer import HeaderRenderer
		r: tuple[str | None, str, dict[str, Any] | None, str]
		try:
			size = path.stat().st_size
			if max_bytes < size:
				r = (None, '', None, 'file_too_large')
			else:
				raw_txt = path.read_bytes().decode('utf-8', errors='replace').lstrip('\ufeff')
				meta, stripped = HeaderRenderer.extract_leading(raw_txt)
				body = stripped.strip()
				r = (raw_txt if raw_header else body, body, meta, '')
		except OSError as exc:
			r = (None, '', None, f'read_error: {exc}')
		return r
	# 2026-12-30
	# "Implement JournalCoordinate value object, JournalCoordinateResolver, and manual journal provenance":
	# https://github.com/dmitry-ai/harness/issues/1412
	# @used-by :meth:`JournalCoordinateResolver.resolve()`
	@classmethod
	def __resolve_entry_file(cls, dirs: Sequence[tuple[Path, Path]], step: int) -> Path | None:
		b_en, b_hy = cls.__bucket_names(step)
		r: Path | None = None
		for boundary, base in dirs:
			for cand in (base / b_en / f'{step}.md', base / b_hy / f'{step}.md', base / f'{step}.md'):
				if cls.__is_confined_path(boundary, cand, want_dir=False):
					r = cand
					break
			if None is not r:
				break
		return r
	# 2026-12-30
	# "Implement JournalCoordinate value object, JournalCoordinateResolver, and manual journal provenance":
	# https://github.com/dmitry-ai/harness/issues/1412
	# @used-by :meth:`JournalCoordinateResolver.resolve()`
	@classmethod
	def __resolve_root_summary(cls, coord: JournalCoordinate, root_res: Path | None, j_res: Path | None) -> dict[str, Any]:
		cands: list[tuple[Path, Path]] = []
		if (not coord.is_manual) and None is coord.project and None is not j_res:
			cands.append((j_res, j_res))
		if None is not root_res:
			cands.extend(((root_res, b) for b in cls.__journal_bases(root_res, coord.is_manual)))
		hit = next(((b, d) for b, d in cands if cls.__is_confined_path(b, d, want_dir=True)), None)
		if None is hit:
			r: dict[str, Any] = {'coordinate': coord.canonical_label, 'error': 'journal_root_not_found', 'ok': False}
		else:
			boundary, j_dir = hit
			req_n = cls.__collect_side_steps(boundary, j_dir, ('≻', 'req'))
			res_n = cls.__collect_side_steps(boundary, j_dir, ('≺', 'res'))
			r = {'coordinate': coord.canonical_label, 'is_manual': coord.is_manual, 'journal_root': j_dir.as_posix(), 'kind': 'root', 'ok': True, 'project_root': boundary.as_posix(), 'req_steps': cls.__step_stats(req_n), 'res_steps': cls.__step_stats(res_n)}
		return r
	# 2026-12-30
	# "Implement JournalCoordinate value object, JournalCoordinateResolver, and manual journal provenance":
	# https://github.com/dmitry-ai/harness/issues/1412
	# @used-by :meth:`JournalCoordinateResolver.resolve()`
	@classmethod
	def __resolve_target_root(cls, coord: JournalCoordinate, project_root: Path | str | None, project_map: Mapping[str, Path | str] | None) -> tuple[Path | None, dict[str, Any] | None]:
		if None is coord.project:
			r: tuple[Path | None, dict[str, Any] | None] = (cls.__norm_dir(project_root), None)
		else:
			pmap = project_map or {}
			raw_val = pmap.get(coord.project) if coord.project in pmap else next((v for k, v in pmap.items() if k.casefold() == coord.project.casefold()), None)
			if None is raw_val:
				r = (None, {'coordinate': coord.raw or coord.canonical_label, 'error': 'unresolved_dynamic_project', 'hint': f'Pass --map {coord.project}=<path>', 'ok': False, 'project': coord.project})
			else:
				normed = cls.__norm_dir(raw_val)
				r = (normed, None) if None is not normed else (None, {'coordinate': coord.raw or coord.canonical_label, 'error': 'invalid_project_root', 'ok': False, 'path': str(raw_val), 'project': coord.project})
		return r
	# 2026-12-30
	# "Implement JournalCoordinate value object, JournalCoordinateResolver, and manual journal provenance":
	# https://github.com/dmitry-ai/harness/issues/1412
	# @used-by :meth:`JournalCoordinateResolver.__resolve_root_summary()`
	@staticmethod
	def __step_stats(nums: list[int]) -> dict[str, int | None]:
		return {'count': len(nums), 'max': nums[-1] if nums else None, 'min': nums[0] if nums else None}
	# 2026-12-30
	# "Implement JournalCoordinate value object, JournalCoordinateResolver, and manual journal provenance":
	# https://github.com/dmitry-ai/harness/issues/1412
	# @used-by :meth:`JournalCoordinateResolver.__bucket_names()`
	# @used-by :meth:`JournalCoordinateResolver.__journal_bases()`
	# @used-by :meth:`JournalCoordinateResolver.classify_journal_provenance()`
	@staticmethod
	def __var(name: str, default: str) -> str:
		try:
			from Df.Harness.lib.path_resolve import dfh_var_value
			val = str(dfh_var_value(name) or '').strip()
			r = val if val else default
		except Exception:
			r = default
		return r
	# 2026-12-30
	# "Implement JournalCoordinate value object, JournalCoordinateResolver, and manual journal provenance":
	# https://github.com/dmitry-ai/harness/issues/1412
	# @used-by :func:`Df.Harness.lib.grounding._journal_provenance_tier()`
	# @used-by :meth:`JournalCoordinateResolver.is_readonly_journal_path()`
	# @used-by tests/181–200/184.py::T184::t6
	@classmethod
	def classify_journal_provenance(cls, path: Path) -> str | None:
		dirs = [p for p in path.as_posix().lower().split('/') if p][:-1]
		man = cls.__var('MANUAL_JOURNAL_DIR_NAME', 'ꙮM').lower()
		r: str | None = None
		for i, seg in enumerate(dirs):
			is_j = 'ꙮ' == seg or (0 < i and '🕮' == dirs[i - 1] and seg == man)
			if is_j:
				window = dirs[i + 1:i + 3]
				if any((w in cls.__REQ_SIDES for w in window)):
					r = 'tier_0'
				elif any((w in cls.__RES_SIDES for w in window)):
					r = 'tier_2'
		return r
	# 2026-12-30
	# "Implement JournalCoordinate value object, JournalCoordinateResolver, and manual journal provenance":
	# https://github.com/dmitry-ai/harness/issues/1412
	# @used-by :meth:`JournalCoordinateResolver.read_entry()`
	@classmethod
	def extract_section(cls, body: str, section_path: str) -> str:
		from Df.Harness.Grounding.HeadingTreeParser import HeadingTreeParser
		r = ''
		for node in HeadingTreeParser.iter_all(HeadingTreeParser(body).parse()):
			m = cls.__HEADING_NUM_RE.match(node.title.strip())
			if None is not m and section_path == m.group(1):
				full = node.full_body
				r = f'{node.raw_line}\n{full}'.strip() if full else node.raw_line.strip()
				break
		return r
	# 2026-12-30
	# "Implement JournalCoordinate value object, JournalCoordinateResolver, and manual journal provenance":
	# https://github.com/dmitry-ai/harness/issues/1412
	# @used-by :meth:`Df.Harness.Project.Rename.RenameLineage.RenameLineage.__is_readonly_journal()`
	# @used-by tests/181–200/184.py::T184::t5
	@classmethod
	def is_readonly_journal_path(cls, path: Path) -> bool:
		parts = [p for p in path.as_posix().lower().split('/') if p]
		is_legacy = any(('🕮' == parts[i] and 'ꙮl' == parts[i + 1] for i in range(len(parts) - 1)))
		return '.md' == path.suffix.lower() and (is_legacy or None is not cls.classify_journal_provenance(path))
	# 2026-12-30
	# "Implement JournalCoordinate value object, JournalCoordinateResolver, and manual journal provenance":
	# https://github.com/dmitry-ai/harness/issues/1412
	# @used-by :meth:`Df.Harness.Journal.JournalCli.JournalCli.__eval_spec()`
	# @used-by :meth:`Df.Harness.Policy.JournalReferenceAttachmentReader.JournalReferenceAttachmentReader.__load_excerpt()`
	# @used-by :meth:`JournalCoordinateResolver.__attach_request()`
	# @used-by tests/181–200/184.py::T184::t3
	# @used-by tests/181–200/184.py::T184::t4
	# @used-by tests/181–200/194.py::T194::t3
	@classmethod
	def read_entry(cls, coord: JournalCoordinate, project_root: Path | str | None, *, options: Mapping[str, Any] | None = None) -> dict[str, Any]:
		opts = options or {}
		res = cls.resolve(coord, project_root, journal_dir=opts.get('journal_dir'), project_map=opts.get('project_map'))
		if (not res.get('ok')) or 'root' == res.get('kind'):
			r = res
		else:
			text, body, meta, err = cls.__read_file_text(Path(str(res['path'])), int(opts.get('max_bytes') or cls.MAX_READ_BYTES), bool(opts.get('raw_header')))
			if err or None is text:
				r = {**res, 'error': err or 'read_error', 'ok': False}
			else:
				out_text = cls.extract_section(body, coord.section) if coord.section else text
				r = {**res, 'error': 'section_not_found', 'ok': False} if coord.section and (not out_text) else {**res, 'metadata': meta, 'text': out_text}
				if r.get('ok'):
					cls.__attach_request(coord, project_root, opts, r)
		return r
	# 2026-12-30
	# "Implement JournalCoordinate value object, JournalCoordinateResolver, and manual journal provenance":
	# https://github.com/dmitry-ai/harness/issues/1412
	# @used-by :func:`Df.Harness.lib.hook_pre_invocation_ops._format_resolved_journals_part()`
	# @used-by :meth:`Df.Harness.Journal.JournalCli.JournalCli.__eval_spec()`
	# @used-by :meth:`JournalCoordinateResolver.read_entry()`
	# @used-by tests/181–200/184.py::T184::t3
	# @used-by tests/181–200/184.py::T184::t4
	# @used-by tests/181–200/184.py::T184::t6
	@classmethod
	def resolve(cls, coord: JournalCoordinate, project_root: Path | str | None, *, journal_dir: Path | str | None = None, project_map: Mapping[str, Path | str] | None = None) -> dict[str, Any]:
		root_res, root_err = cls.__resolve_target_root(coord, project_root, project_map)
		if None is not root_err:
			r = root_err
		else:
			j_res = cls.__norm_dir(journal_dir, root_res) if None is coord.project else None
			if None is coord.step:
				r = cls.__resolve_root_summary(coord, root_res, j_res)
			else:
				hit = cls.__resolve_entry_file(cls.__cand_dirs(root_res, j_res, coord), coord.step)
				if None is hit:
					r = {'coordinate': coord.raw or coord.canonical_label, 'error': 'entry_not_found', 'ok': False, 'project': coord.project}
				else:
					r = {'coordinate': coord.raw or coord.canonical_label, 'is_manual': coord.is_manual, 'kind': 'entry', 'ok': True, 'path': hit.as_posix(), 'project': coord.project, 'project_root': root_res.as_posix() if None is not root_res else '', 'section': coord.section, 'side': coord.side, 'step': coord.step}
		return r