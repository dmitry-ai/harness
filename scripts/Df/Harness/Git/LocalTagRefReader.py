# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
import zlib
# 2026-12-27 "Detect orphan open turn issues and support commitless GitHub releases": https://github.com/dmitry-ai/harness/issues/1040
class LocalTagRefReader:
	# 2026-12-27 "Detect orphan open turn issues and support commitless GitHub releases": https://github.com/dmitry-ai/harness/issues/1040
	# @used-by :meth:`LocalTagRefReader.__is_valid_tag_name()`
	@staticmethod
	def __has_bad_tag_segment(tag_name: str) -> bool:
		return any((not s or s.startswith('.') or s.endswith(('.', '.lock')) for s in tag_name.split('/')))
	# 2026-12-27 "Detect orphan open turn issues and support commitless GitHub releases": https://github.com/dmitry-ai/harness/issues/1040
	# @used-by :meth:`LocalTagRefReader.resolve_tag_oid()`
	@staticmethod
	def __has_loose_object(gdir: Path, cdir: Path, oid: str) -> bool:
		bases = (cdir, gdir) if cdir != gdir else (cdir,)
		return any(((base / 'objects' / oid[:2] / oid[2:]).is_file() for base in bases))
	# 2026-12-27 "Detect orphan open turn issues and support commitless GitHub releases": https://github.com/dmitry-ai/harness/issues/1040
	# @used-by :meth:`LocalTagRefReader.resolve_tag_oid()`
	@staticmethod
	def __has_packfiles(gdir: Path, cdir: Path) -> bool:
		bases = (cdir, gdir) if cdir != gdir else (cdir,)
		return any((any((base / 'objects/pack').glob('*.pack')) for base in bases if (base / 'objects/pack').is_dir()))
	# 2026-12-27 "Detect orphan open turn issues and support commitless GitHub releases": https://github.com/dmitry-ai/harness/issues/1040
	# @used-by :meth:`LocalTagRefReader.__match_packed_line()`
	# @used-by :meth:`LocalTagRefReader.__parse_tag_object()`
	# @used-by :meth:`LocalTagRefReader.__peel_loose_tag_oid()`
	# @used-by :meth:`LocalTagRefReader.resolve_tag_oid()`
	@staticmethod
	def __is_hex40(value: str) -> bool:
		return 40 == len(value) and all((ch in '0123456789abcdef' for ch in value))
	# 2026-12-27 "Detect orphan open turn issues and support commitless GitHub releases": https://github.com/dmitry-ai/harness/issues/1040
	# @used-by :meth:`LocalTagRefReader.resolve_tag_oid()`
	@classmethod
	def __is_valid_tag_name(cls, tag_name: str) -> bool:
		bad_sub = any((tok in tag_name for tok in ('\\', '//', '..', '@{')))
		bad_ch = any((ch in ' ~^:?*[' or not (32 <= ord(ch) < 127) for ch in tag_name))
		return bool(tag_name) and (not bad_sub) and (not bad_ch) and (not cls.__has_bad_tag_segment(tag_name))
	# 2026-12-27 "Detect orphan open turn issues and support commitless GitHub releases": https://github.com/dmitry-ai/harness/issues/1040
	# @used-by :meth:`LocalTagRefReader.__read_packed_tag_oid()`
	@classmethod
	def __match_packed_line(cls, lines: list[str], idx: int, ref_name: str) -> tuple[str, bool] | None:
		line = lines[idx]
		r: tuple[str, bool] | None = None
		if line and (not line.startswith(('#', '^'))):
			parts = line.split(' ', 1)
			if 2 == len(parts) and ref_name == parts[1].strip():
				nxt = lines[idx + 1].strip().lower() if idx + 1 < len(lines) else ''
				is_peeled = nxt.startswith('^') and cls.__is_hex40(nxt[1:])
				r = (nxt[1:] if is_peeled else parts[0].strip().lower(), is_peeled)
		return r
	# 2026-12-27 "Detect orphan open turn issues and support commitless GitHub releases": https://github.com/dmitry-ai/harness/issues/1040
	# @used-by :meth:`LocalTagRefReader.__peel_one_tag_object()`
	@classmethod
	def __parse_tag_object(cls, raw: bytes) -> str | None:
		hdr, sep, body = raw.partition(b'\x00')
		r: str | None = None
		if sep and hdr.startswith(b'tag ') and body.startswith(b'object '):
			cand = body[7:47].decode('ascii', errors='ignore').lower()
			r = cand if cls.__is_hex40(cand) else None
		return r
	# 2026-12-27 "Detect orphan open turn issues and support commitless GitHub releases": https://github.com/dmitry-ai/harness/issues/1040
	# @used-by :meth:`LocalTagRefReader.resolve_tag_oid()`
	@classmethod
	def __peel_loose_tag_oid(cls, gdir: Path, cdir: Path, oid: str) -> str:
		cur = oid.strip().lower()
		for _ in range(4):
			nxt = cls.__peel_one_tag_object(gdir, cdir, cur) if cls.__is_hex40(cur) else None
			if None is nxt:
				break
			cur = nxt
		return cur
	# 2026-12-27 "Detect orphan open turn issues and support commitless GitHub releases": https://github.com/dmitry-ai/harness/issues/1040
	# @used-by :meth:`LocalTagRefReader.__peel_loose_tag_oid()`
	@classmethod
	def __peel_one_tag_object(cls, gdir: Path, cdir: Path, oid: str) -> str | None:
		r: str | None = None
		for base in (cdir, gdir) if cdir != gdir else (cdir,):
			obj_p = base / 'objects' / oid[:2] / oid[2:]
			if not obj_p.is_file():
				continue
			try:
				r = cls.__parse_tag_object(zlib.decompress(obj_p.read_bytes()))
			except (OSError, zlib.error):
				r = None
			break
		return r
	# 2026-12-27 "Detect orphan open turn issues and support commitless GitHub releases": https://github.com/dmitry-ai/harness/issues/1040
	# @used-by :meth:`LocalTagRefReader.resolve_tag_oid()`
	@staticmethod
	def __read_loose_ref(gdir: Path, cdir: Path, ref_name: str) -> str:
		r = ''
		for base in (gdir, cdir) if cdir != gdir else (gdir,):
			tags_root = (base / 'refs/tags').resolve()
			fp = (base / ref_name).resolve()
			if fp.is_relative_to(tags_root) and fp.is_file():
				try:
					r = fp.read_text(encoding='utf-8', errors='replace').strip()
				except OSError:
					r = ''
				break
		return r
	# 2026-12-27 "Detect orphan open turn issues and support commitless GitHub releases": https://github.com/dmitry-ai/harness/issues/1040
	# @used-by :meth:`LocalTagRefReader.resolve_tag_oid()`
	@classmethod
	def __read_packed_ref_any(cls, gdir: Path, cdir: Path, ref_name: str) -> tuple[str, bool]:
		first = cls.__read_packed_tag_oid(cdir, ref_name)
		return first if first[0] else (cls.__read_packed_tag_oid(gdir, ref_name) if cdir != gdir else ('', False))
	# 2026-12-27 "Detect orphan open turn issues and support commitless GitHub releases": https://github.com/dmitry-ai/harness/issues/1040
	# @used-by :meth:`LocalTagRefReader.__read_packed_ref_any()`
	@classmethod
	def __read_packed_tag_oid(cls, base: Path, ref_name: str) -> tuple[str, bool]:
		packed = base / 'packed-refs'
		r: tuple[str, bool] = ('', False)
		if packed.is_file():
			try:
				lines = packed.read_text(encoding='utf-8', errors='replace').splitlines()
			except OSError:
				lines = []
			for idx in range(len(lines)):
				hit = cls.__match_packed_line(lines, idx, ref_name)
				if None is not hit:
					r = hit
					break
		return r
	# 2026-12-27 "Detect orphan open turn issues and support commitless GitHub releases": https://github.com/dmitry-ai/harness/issues/1040
	# @used-by :meth:`LocalTagRefReader.resolve_tag_oid()`
	@staticmethod
	def __resolve_any_git_dir(repo_dir: Path) -> Path | None:
		from Df.Core.Git.ImmutableGitReadCache import ImmutableGitReadCache
		gdir = ImmutableGitReadCache.resolve_git_dir(repo_dir)
		if None is gdir and (repo_dir / 'HEAD').is_file() and (repo_dir / 'refs').is_dir():
			gdir = repo_dir
		return gdir
	# 2026-12-27 "Detect orphan open turn issues and support commitless GitHub releases": https://github.com/dmitry-ai/harness/issues/1040
	# @used-by :meth:`Df.Harness.Gate.RepoOwnershipSpecification.RepoOwnershipSpecification.__is_commitless_tagged_release()`
	# @used-by tests/61–80/73.py::T73::t11
	@classmethod
	def read_peeled_tag_oid(cls, repo_dir: Path, tag_name: str) -> str | None:
		return cls.resolve_tag_oid(repo_dir, tag_name)[0]
	# 2026-12-27 "Detect orphan open turn issues and support commitless GitHub releases": https://github.com/dmitry-ai/harness/issues/1040
	# @used-by :meth:`Df.Harness.Git.GitHubReleaseService.GitHubReleaseService.resolve_pushed_tag_sha()`
	# @used-by :meth:`Df.Harness.Git.TagImmutabilitySpecification.TagImmutabilitySpecification.__read_remote_tags()`
	@staticmethod
	def resolve_local_origin_dir(repo_dir: Path, origin: str) -> Path | None:
		r: Path | None = None
		if origin and '://' not in origin:
			try:
				p = Path(origin)
				cand = (p if p.is_absolute() else (Path(repo_dir).resolve() / p)).resolve()
				r = cand if cand.is_dir() else None
			except OSError:
				r = None
		return r
	# 2026-12-27 "Detect orphan open turn issues and support commitless GitHub releases": https://github.com/dmitry-ai/harness/issues/1040
	# @used-by :meth:`Df.Harness.Git.GitHubReleaseService.GitHubReleaseService.resolve_pushed_tag_sha()`
	# @used-by :meth:`Df.Harness.Git.TagImmutabilitySpecification.TagImmutabilitySpecification.__resolve_src_sha()`
	# @used-by :meth:`LocalTagRefReader.read_peeled_tag_oid()`
	# @used-by tests/61–80/73.py::T73::t12
	@classmethod
	def resolve_tag_oid(cls, repo_dir: Path, tag_name: str) -> tuple[str | None, bool]:
		r: tuple[str | None, bool] = (None, False)
		if cls.__is_valid_tag_name(tag_name):
			gdir = cls.__resolve_any_git_dir(Path(repo_dir).resolve())
			if None is not gdir:
				from Df.Core.Git.ImmutableGitReadCache import ImmutableGitReadCache
				cdir = ImmutableGitReadCache.resolve_common_dir(gdir)
				ref_name = f'refs/tags/{tag_name}'
				loose = cls.__read_loose_ref(gdir, cdir, ref_name)
				raw, peeled_ref = (loose, False) if loose else cls.__read_packed_ref_any(gdir, cdir, ref_name)
				peeled = cls.__peel_loose_tag_oid(gdir, cdir, raw) if raw else ''
				oid = peeled if cls.__is_hex40(peeled) else None
				needs_pack = None is not oid and (not peeled_ref) and (not cls.__has_loose_object(gdir, cdir, oid)) and cls.__has_packfiles(gdir, cdir)
				r = (oid, needs_pack)
		return r