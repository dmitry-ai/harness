# 2027-01-02 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from contextlib import suppress
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from Df.Harness.Git.GlobalIgnoreSyncer import GlobalIgnoreSyncer
from Df.Harness.Git.RepoGate import RepoGate
from Df.Harness.Migrate.V3ProjectAuditor import V3ProjectAuditor
from Df.Harness.lib.storage import dfh_replace_bytes
from Df.Harness.lib.worktree import dfh_git_exec
import json
import re
import shutil
# 2027-01-02
# "Implement V3ProjectMigrator and V3ProjectAuditor CLIs (Slice S7)":
# https://github.com/dmitry-ai/harness/issues/1691
class V3ProjectMigrator:
	__ACTIVE_SUFFIX = '-active-context.json'
	__KB_REF_RE = re.compile(r'(?:_/)?(?<!♕/)ꘖ/KB/')
	__LOCAL_NAMES = frozenset({'backups', 'caches', 'cleanup-logs', 'deploy', 'draft-snapshots', 'grounding-cache.json', 'http-index.json', 'land-attempts', 'land-cache', 'native-profiles', 'runtime-snapshots', 'test-impact', 'test-impact-index.json'})
	__LOCAL_RENAME = {'core-helper-catalog': 'catalogs/core-helper-catalog', 'idea-inspect': 'idea-inspect', 'magento-exemplar-cache': 'catalogs/magento-exemplar-cache', 'magento-exemplar-prime': 'catalogs/magento-exemplar-prime', 'magento-verify-receipts': 'verify-receipts', 'phpstan-cache': 'phpstan'}
	__MD_LINK_RE = re.compile(r'(\]\()((?:\.\./)+)([^)\s]+)(\))')
	__PATH_REWRITES = (('_/ꘖ/data/', 'ꘖ/data/'), ('ꘖ/data/scratch', 'ꘖ/♺/scratch'), ('ꘖ/data/worktrees', 'ꘖ/♺/worktrees'), ('ꘖ/data/repo-leases', 'ꘖ/♺/leases'), ('ꘖ/data/browser-locks', 'ꘖ/♺/locks/browser'), ('ꘖ/data/arch-reviews/packages', 'ꘖ/♺/arch-reviews/packages'), ('ꘖ/data/arch-reviews/blobs', 'ꘖ/♺/arch-reviews/blobs'), ('ꘖ/data/arch-reviews/backups', 'ꘖ/♺/arch-reviews/backups'), ('ꘖ/data/arch-reviews/worktree-edits', 'ꘖ/♺/arch-reviews/worktree-edits'), ('ꘖ/data/grounding-cache.json', 'ꘖ/Ⰿ/♙/grounding-cache.json'), ('ꘖ/data/http-index.json', 'ꘖ/Ⰿ/♙/http-index.json'), ('ꘖ/data/', 'ꘖ/Ⰿ/♕/'))
	__TEMP_ARCH = frozenset({'backups', 'blobs', 'packages', 'worktree-edits'})
	__TEMP_NAMES = frozenset({'atomic-tmp', 'locks', 'scratch', 'shadow-replay', 'test-worker-slots', 'worktrees'})
	__TEMP_RENAME = {'browser-locks': 'locks/browser', 'repo-leases': 'leases'}
	__TEMP_TURN_DIRS = frozenset({'posttool-snapshots', 'subagent-concurrency'})
	# 2027-01-02
	# "Implement V3ProjectMigrator and V3ProjectAuditor CLIs (Slice S7)":
	# https://github.com/dmitry-ai/harness/issues/1691
	# @used-by :meth:`V3ProjectMigrator.exec_cli()`
	# @used-by tests/241–260/260.py::T260::t1
	# @used-by tests/241–260/260.py::T260::t2
	# @used-by tests/241–260/260.py::T260::t3
	# @used-by tests/241–260/260.py::T260::t4
	# @used-by tests/241–260/260.py::T260::t5
	# @used-by tests/241–260/260.py::T260::t6
	# @used-by tests/241–260/260.py::T260::t8
	# @used-by tests/241–260/260.py::T260::t9
	def __init__(self, project_root: str | Path, *, git_exec_fn: Any=None, write_bytes_fn: Any=None) -> None:
		self.__root = Path(project_root).resolve()
		self.__git_exec = git_exec_fn if None is not git_exec_fn else dfh_git_exec
		self.__write_bytes = write_bytes_fn if None is not write_bytes_fn else dfh_replace_bytes
		self.__is_git = False
		self.__kb_from_v1 = False
		self.__undo: list[tuple[Path, Path, bool, bytes | None]] = []
		self.__untracked_git: list[str] = []
		self.__backups: list[tuple[Path, bytes | None]] = []
		self.__created_dirs: list[Path] = []
		self.__moved: list[str] = []
	# 2027-01-02
	# "Implement V3ProjectMigrator and V3ProjectAuditor CLIs (Slice S7)":
	# https://github.com/dmitry-ai/harness/issues/1691
	# @used-by :meth:`V3ProjectMigrator.__migrate_body()`
	def __detect_git_root(self) -> bool:
		r = False
		if (self.__root / '.git').exists():
			proc = RepoGate(self.__root).run_read(['rev-parse', '--show-toplevel'], check=False)
			raw = proc.stdout.decode('utf-8', errors='replace').strip() if 0 == proc.returncode else ''
			r = bool(raw) and Path(raw).resolve().as_posix().casefold() == self.__root.as_posix().casefold()
		return r
	# 2027-01-02
	# "Implement V3ProjectMigrator and V3ProjectAuditor CLIs (Slice S7)":
	# https://github.com/dmitry-ai/harness/issues/1691
	# @used-by :meth:`V3ProjectMigrator.__migrate_body()`
	# @used-by :meth:`V3ProjectMigrator.run()`
	def __ensure_contours(self) -> None:
		for rel in ('ꘖ', 'ꘖ/Ⰿ', 'ꘖ/Ⰿ/♕', 'ꘖ/Ⰿ/♙', 'ꘖ/♺'):
			d = self.__root / rel
			if not d.exists():
				d.mkdir(parents=True, exist_ok=True)
				self.__created_dirs.append(d)
		for rel in ('ꘖ/Ⰿ/♙/.gitignore', 'ꘖ/♺/.gitignore'):
			gi = self.__root / rel
			if (not gi.is_file()) or b'*\n' != gi.read_bytes():
				self.__write_backed_up(gi, b'*\n')
	# 2027-01-02
	# "Implement V3ProjectMigrator and V3ProjectAuditor CLIs (Slice S7)":
	# https://github.com/dmitry-ai/harness/issues/1691
	# @used-by :meth:`V3ProjectMigrator.__move_entry()`
	def __is_tracked(self, target: Path) -> bool:
		r = False
		if self.__is_git:
			rel = target.relative_to(self.__root).as_posix()
			proc = RepoGate(self.__root).run_read(['ls-files', '--', rel], check=False)
			r = 0 == proc.returncode and bool(proc.stdout.strip())
		return r
	# 2027-01-02
	# "Implement V3ProjectMigrator and V3ProjectAuditor CLIs (Slice S7)":
	# https://github.com/dmitry-ai/harness/issues/1691
	# @used-by :meth:`V3ProjectMigrator.__migrate_data_dir()`
	def __migrate_arch_reviews(self, src_dir: Path) -> None:
		for child in sorted(src_dir.iterdir(), key=lambda x: x.name.casefold()):
			if child.name in self.__TEMP_ARCH:
				self.__move_entry(child, self.__root / 'ꘖ/♺/arch-reviews' / child.name, untrack=True)
			else:
				self.__move_entry(child, self.__root / 'ꘖ/Ⰿ/♕/arch-reviews' / child.name, untrack=False)
	# 2027-01-02
	# "Implement V3ProjectMigrator and V3ProjectAuditor CLIs (Slice S7)":
	# https://github.com/dmitry-ai/harness/issues/1691
	# @used-by :meth:`V3ProjectMigrator.run()`
	def __migrate_body(self) -> None:
		self.__is_git = self.__detect_git_root()
		self.__kb_from_v1 = (self.__root / '_/ꘖ/KB').is_dir() and (not (self.__root / 'ꘖ/KB').is_dir())
		self.__ensure_contours()
		for legacy_root in (self.__root / '_/ꘖ', self.__root / 'ꘖ'):
			if legacy_root.is_dir():
				self.__migrate_legacy_root(legacy_root)
		self.__update_project_json()
		self.__rewrite_kb_links()
		self.__rewrite_open_turns()
		self.__prune_empty_legacy()
		self.__sync_gitignore_if_git()
		self.__write_sentinel()
	# 2027-01-02
	# "Implement V3ProjectMigrator and V3ProjectAuditor CLIs (Slice S7)":
	# https://github.com/dmitry-ai/harness/issues/1691
	# @used-by :meth:`V3ProjectMigrator.__migrate_legacy_root()`
	def __migrate_data_dir(self, data_dir: Path) -> None:
		for child in sorted(data_dir.iterdir(), key=lambda x: x.name.casefold()):
			nm = child.name
			if 'turns' == nm and child.is_dir():
				self.__migrate_turns(child)
			elif 'arch-reviews' == nm and child.is_dir():
				self.__migrate_arch_reviews(child)
			elif nm in self.__LOCAL_RENAME:
				self.__move_entry(child, self.__root / 'ꘖ/Ⰿ/♙' / self.__LOCAL_RENAME[nm], untrack=True)
			elif nm in self.__LOCAL_NAMES:
				self.__move_entry(child, self.__root / 'ꘖ/Ⰿ/♙' / nm, untrack=True)
			elif nm in self.__TEMP_RENAME:
				self.__move_entry(child, self.__root / 'ꘖ/♺' / self.__TEMP_RENAME[nm], untrack=True)
			elif self.__is_temp_data_entry(nm):
				self.__move_entry(child, self.__root / 'ꘖ/♺' / nm, untrack=True)
			else:
				self.__move_entry(child, self.__root / 'ꘖ/Ⰿ/♕' / nm, untrack=False)
	# 2027-01-02
	# "Implement V3ProjectMigrator and V3ProjectAuditor CLIs (Slice S7)":
	# https://github.com/dmitry-ai/harness/issues/1691
	# @used-by :meth:`V3ProjectMigrator.__migrate_body()`
	def __migrate_legacy_root(self, legacy_root: Path) -> None:
		for child in sorted(legacy_root.iterdir(), key=lambda x: x.name.casefold()):
			if child.name in ('Ⰿ', '♺'):
				continue
			if 'data' == child.name and child.is_dir():
				self.__migrate_data_dir(child)
			else:
				self.__move_entry(child, self.__root / 'ꘖ/Ⰿ/♕' / child.name, untrack=False)
	# 2027-01-02
	# "Implement V3ProjectMigrator and V3ProjectAuditor CLIs (Slice S7)":
	# https://github.com/dmitry-ai/harness/issues/1691
	# @used-by :meth:`V3ProjectMigrator.__migrate_data_dir()`
	def __migrate_turns(self, turns_dir: Path) -> None:
		for child in sorted(turns_dir.iterdir(), key=lambda x: x.name.casefold()):
			nm = child.name
			if nm.endswith(self.__ACTIVE_SUFFIX) and len(nm) > len(self.__ACTIVE_SUFFIX):
				self.__move_entry(child, self.__root / 'ꘖ/♺/active-turns' / f'{nm[:-len(self.__ACTIVE_SUFFIX)]}.json', untrack=True)
			elif self.__is_temp_turn_entry(nm):
				self.__move_entry(child, self.__root / 'ꘖ/♺/turns' / nm, untrack=True)
			else:
				self.__move_entry(child, self.__root / 'ꘖ/Ⰿ/♕/turns' / nm, untrack=False)
	# 2027-01-02
	# "Implement V3ProjectMigrator and V3ProjectAuditor CLIs (Slice S7)":
	# https://github.com/dmitry-ai/harness/issues/1691
	# @used-by :meth:`V3ProjectMigrator.__migrate_arch_reviews()`
	# @used-by :meth:`V3ProjectMigrator.__migrate_data_dir()`
	# @used-by :meth:`V3ProjectMigrator.__migrate_legacy_root()`
	# @used-by :meth:`V3ProjectMigrator.__migrate_turns()`
	def __move_entry(self, src: Path, dst: Path, *, untrack: bool) -> None:
		if src.is_dir() and dst.is_dir():
			for sub in sorted(src.iterdir(), key=lambda x: x.name.casefold()):
				self.__move_entry(sub, dst / sub.name, untrack=untrack)
		elif src.exists():
			tracked = self.__is_tracked(src)
			rel_s, rel_d = (src.relative_to(self.__root).as_posix(), dst.relative_to(self.__root).as_posix())
			if untrack and tracked:
				rm_p = self.__git_exec(self.__root, 'rm', '-r', '--cached', '--ignore-unmatch', '--', rel_s)
				if 0 != rm_p.returncode:
					raise RuntimeError((rm_p.stderr or rm_p.stdout or '').strip() or f'git rm --cached failed for {rel_s}')
				self.__untracked_git.append(rel_s)
			dst.parent.mkdir(parents=True, exist_ok=True)
			prev_dst = dst.read_bytes() if dst.is_file() else None
			if (not untrack) and tracked and (not dst.exists()) and 0 == self.__git_exec(self.__root, 'mv', rel_s, rel_d).returncode:
				self.__undo.append((src, dst, True, None))
			else:
				shutil.move(str(src), str(dst))
				self.__undo.append((src, dst, False, prev_dst))
			self.__moved.append(f'{rel_s} -> {rel_d}')
	# 2027-01-02
	# "Implement V3ProjectMigrator and V3ProjectAuditor CLIs (Slice S7)":
	# https://github.com/dmitry-ai/harness/issues/1691
	# @used-by :meth:`V3ProjectMigrator.__migrate_body()`
	def __prune_empty_legacy(self) -> None:
		for rel in ('ꘖ/data', '_/ꘖ', '_'):
			base = self.__root / rel
			if base.is_dir():
				for cur in sorted((d for d in (base, *base.rglob('*')) if d.is_dir()), key=lambda x: len(x.parts), reverse=True):
					if not any(cur.iterdir()):
						cur.rmdir()
	# 2027-01-02
	# "Implement V3ProjectMigrator and V3ProjectAuditor CLIs (Slice S7)":
	# https://github.com/dmitry-ai/harness/issues/1691
	# @used-by :meth:`V3ProjectMigrator.__rewrite_kb_links()`
	def __rewrite_kb_dir_links(self) -> None:
		kb_dir = self.__root / 'ꘖ/Ⰿ/♕/KB'
		if kb_dir.is_dir():
			old_depth = 3 if self.__kb_from_v1 else 2
			pfx = '../' * (4 - old_depth)
			for fp in sorted(kb_dir.rglob('*.md')):
				depth = len(fp.relative_to(kb_dir).parts) - 1
				txt = fp.read_text(encoding='utf-8')
				if (upd := self.__MD_LINK_RE.sub(lambda m: f'{m.group(1)}{pfx}{m.group(2)}{m.group(3)}{m.group(4)}' if depth + old_depth <= m.group(2).count('../') else m.group(0), txt)) != txt:
					self.__write_backed_up(fp, upd.encode('utf-8'))
	# 2027-01-02
	# "Implement V3ProjectMigrator and V3ProjectAuditor CLIs (Slice S7)":
	# https://github.com/dmitry-ai/harness/issues/1691
	# @used-by :meth:`V3ProjectMigrator.__migrate_body()`
	def __rewrite_kb_links(self) -> None:
		notes_dir = self.__root / '🕮'
		if notes_dir.is_dir():
			for fp in sorted(notes_dir.rglob('*.md')):
				txt = fp.read_text(encoding='utf-8')
				if (upd := self.__KB_REF_RE.sub('ꘖ/Ⰿ/♕/KB/', txt)) != txt:
					self.__write_backed_up(fp, upd.encode('utf-8'))
		self.__rewrite_kb_dir_links()
	# 2027-01-02
	# "Implement V3ProjectMigrator and V3ProjectAuditor CLIs (Slice S7)":
	# https://github.com/dmitry-ai/harness/issues/1691
	# @used-by :meth:`V3ProjectMigrator.__migrate_body()`
	def __rewrite_open_turns(self) -> None:
		tdir, adir = (self.__root / 'ꘖ/Ⰿ/♕/turns', self.__root / 'ꘖ/♺/active-turns')
		targets = [*(tdir.glob('*.json') if tdir.is_dir() else ()), *(adir.glob('*.json') if adir.is_dir() else ())]
		for fp in sorted(targets):
			try:
				doc = json.loads(fp.read_text(encoding='utf-8'))
			except (OSError, ValueError):
				continue
			if isinstance(doc, dict) and (adir == fp.parent or 'open' == doc.get('status')):
				upd = self.__rewrite_json_paths(doc)
				if upd != doc:
					self.__write_backed_up(fp, (json.dumps(upd, ensure_ascii=False, indent='\t', sort_keys=True) + '\n').encode('utf-8'))
	# 2027-01-02
	# "Implement V3ProjectMigrator and V3ProjectAuditor CLIs (Slice S7)":
	# https://github.com/dmitry-ai/harness/issues/1691
	# @used-by :meth:`V3ProjectMigrator.run()`
	def __rollback(self) -> None:
		self.__rollback_backups()
		self.__rollback_moves()
		for rel_s in reversed(self.__untracked_git):
			with suppress(Exception):
				self.__git_exec(self.__root, 'reset', 'HEAD', '--', rel_s)
		for d in reversed(self.__created_dirs):
			with suppress(Exception):
				if d.is_dir() and (not any(d.iterdir())):
					d.rmdir()
	# 2027-01-02
	# "Implement V3ProjectMigrator and V3ProjectAuditor CLIs (Slice S7)":
	# https://github.com/dmitry-ai/harness/issues/1691
	# @used-by :meth:`V3ProjectMigrator.__rollback()`
	def __rollback_backups(self) -> None:
		for path, prev in reversed(self.__backups):
			with suppress(Exception):
				if None is prev:
					path.unlink(missing_ok=True)
				else:
					path.parent.mkdir(parents=True, exist_ok=True)
					dfh_replace_bytes(path, prev)
	# 2027-01-02
	# "Implement V3ProjectMigrator and V3ProjectAuditor CLIs (Slice S7)":
	# https://github.com/dmitry-ai/harness/issues/1691
	# @used-by :meth:`V3ProjectMigrator.__rollback()`
	def __rollback_moves(self) -> None:
		for src, dst, used_gm, prev_dst in reversed(self.__undo):
			with suppress(Exception):
				if dst.exists():
					src.parent.mkdir(parents=True, exist_ok=True)
					if used_gm:
						self.__git_exec(self.__root, 'mv', dst.relative_to(self.__root).as_posix(), src.relative_to(self.__root).as_posix())
					else:
						shutil.move(str(dst), str(src))
				if None is not prev_dst:
					dfh_replace_bytes(dst, prev_dst)
	# 2027-01-02
	# "Implement V3ProjectMigrator and V3ProjectAuditor CLIs (Slice S7)":
	# https://github.com/dmitry-ai/harness/issues/1691
	# @used-by :meth:`V3ProjectMigrator.__migrate_body()`
	def __sync_gitignore_if_git(self) -> None:
		if self.__is_git:
			gi = self.__root / '.gitignore'
			self.__backups.append((gi, gi.read_bytes() if gi.is_file() else None))
			res = GlobalIgnoreSyncer.sync_project_gitignore(self.__root)
			if not res.get('valid'):
				raise RuntimeError(str(res.get('error') or 'sync_project_gitignore failed'))
	# 2027-01-02
	# "Implement V3ProjectMigrator and V3ProjectAuditor CLIs (Slice S7)":
	# https://github.com/dmitry-ai/harness/issues/1691
	# @used-by :meth:`V3ProjectMigrator.__migrate_body()`
	def __update_project_json(self) -> None:
		pj = self.__root / 'ꘖ/Ⰿ/♕/project.json'
		doc: dict[str, Any] = {}
		if pj.is_file():
			try:
				raw = json.loads(pj.read_text(encoding='utf-8'))
				doc = raw if isinstance(raw, dict) else {}
			except (OSError, ValueError):
				doc = {}
		if 3 != doc.get('fs_version'):
			doc['fs_version'] = 3
			self.__write_backed_up(pj, (json.dumps(doc, ensure_ascii=False, indent='\t', sort_keys=True) + '\n').encode('utf-8'))
	# 2027-01-02
	# "Implement V3ProjectMigrator and V3ProjectAuditor CLIs (Slice S7)":
	# https://github.com/dmitry-ai/harness/issues/1691
	# @used-by :meth:`V3ProjectMigrator.__ensure_contours()`
	# @used-by :meth:`V3ProjectMigrator.__rewrite_kb_dir_links()`
	# @used-by :meth:`V3ProjectMigrator.__rewrite_kb_links()`
	# @used-by :meth:`V3ProjectMigrator.__rewrite_open_turns()`
	# @used-by :meth:`V3ProjectMigrator.__update_project_json()`
	def __write_backed_up(self, path: Path, payload: bytes) -> None:
		prev = path.read_bytes() if path.is_file() else None
		self.__backups.append((path, prev))
		path.parent.mkdir(parents=True, exist_ok=True)
		self.__write_bytes(path, payload)
	# 2027-01-02
	# "Implement V3ProjectMigrator and V3ProjectAuditor CLIs (Slice S7)":
	# https://github.com/dmitry-ai/harness/issues/1691
	# @used-by :meth:`V3ProjectMigrator.__migrate_body()`
	def __write_sentinel(self) -> None:
		doc = {'migrated_at': datetime.now(timezone.utc).isoformat(), 'schema_version': 1, 'version': 3}
		self.__write_bytes(self.__root / 'ꘖ/Ⰿ/♕/.v3-layout.json', (json.dumps(doc, ensure_ascii=False, indent='\t', sort_keys=True) + '\n').encode('utf-8'))
	# 2027-01-02
	# "Implement V3ProjectMigrator and V3ProjectAuditor CLIs (Slice S7)":
	# https://github.com/dmitry-ai/harness/issues/1691
	# @used-by :meth:`V3ProjectMigrator.exec_cli()`
	# @used-by tests/241–260/260.py::T260::t1
	# @used-by tests/241–260/260.py::T260::t2
	# @used-by tests/241–260/260.py::T260::t3
	# @used-by tests/241–260/260.py::T260::t4
	# @used-by tests/241–260/260.py::T260::t5
	# @used-by tests/241–260/260.py::T260::t6
	# @used-by tests/241–260/260.py::T260::t8
	# @used-by tests/241–260/260.py::T260::t9
	def run(self) -> dict[str, Any]:
		if not V3ProjectAuditor.is_harness_dir(self.__root):
			r: dict[str, Any] = {'error': f'NON_HARNESS_DIR: refusing to migrate directory without Harness markers: {self.__root.as_posix()}', 'migrated': False, 'project': self.__root.as_posix(), 'valid': False}
		elif (self.__root / 'ꘖ/Ⰿ/♕/.v3-layout.json').is_file() and (not any(((self.__root / d).exists() for d in V3ProjectAuditor.LEGACY_DIRS))):
			self.__ensure_contours()
			r = {'already_v3': True, 'migrated': False, 'project': self.__root.as_posix(), 'valid': True}
		else:
			try:
				self.__migrate_body()
				r = {'migrated': True, 'moved': list(self.__moved), 'project': self.__root.as_posix(), 'valid': True}
			except BaseException as exc:
				self.__rollback()
				if not isinstance(exc, Exception):
					raise
				r = {'error': str(exc), 'migrated': False, 'project': self.__root.as_posix(), 'rolled_back': True, 'valid': False}
		return r
	# 2027-01-02
	# "Implement V3ProjectMigrator and V3ProjectAuditor CLIs (Slice S7)":
	# https://github.com/dmitry-ai/harness/issues/1691
	# @used-by :meth:`V3ProjectMigrator.__migrate_data_dir()`
	@classmethod
	def __is_temp_data_entry(cls, name: str) -> bool:
		return name in cls.__TEMP_NAMES or name.endswith(('.lock', '.tmp')) or (name.startswith('.test-impact-staged-') and name.endswith('.json'))
	# 2027-01-02
	# "Implement V3ProjectMigrator and V3ProjectAuditor CLIs (Slice S7)":
	# https://github.com/dmitry-ai/harness/issues/1691
	# @used-by :meth:`V3ProjectMigrator.__migrate_turns()`
	@classmethod
	def __is_temp_turn_entry(cls, name: str) -> bool:
		return name in cls.__TEMP_TURN_DIRS or name.endswith(('-recovery', '-trace-index.json', '-trace-index.journal.jsonl', '.tmp'))
	# 2027-01-02
	# "Implement V3ProjectMigrator and V3ProjectAuditor CLIs (Slice S7)":
	# https://github.com/dmitry-ai/harness/issues/1691
	# @used-by :meth:`V3ProjectMigrator.__rewrite_open_turns()`
	@classmethod
	def __rewrite_json_paths(cls, val: Any) -> Any:
		if isinstance(val, str):
			s = val
			for old_s, new_s in cls.__PATH_REWRITES:
				s = s.replace(old_s, new_s).replace(old_s.replace('/', '\\'), new_s.replace('/', '\\'))
			r: Any = s
		elif isinstance(val, list):
			r = [cls.__rewrite_json_paths(x) for x in val]
		elif isinstance(val, dict):
			r = {k: cls.__rewrite_json_paths(v) for k, v in val.items()}
		else:
			r = val
		return r
	# 2027-01-02
	# "Implement V3ProjectMigrator and V3ProjectAuditor CLIs (Slice S7)":
	# https://github.com/dmitry-ai/harness/issues/1691
	# @used-by :meth:`V3ProjectMigrator.register_commands()`
	# @used-by tests/241–260/260.py::T260::t10
	@classmethod
	def exec_cli(cls, args: Any) -> dict[str, Any]:
		return cls(args.project).run()
	# 2027-01-02
	# "Implement V3ProjectMigrator and V3ProjectAuditor CLIs (Slice S7)":
	# https://github.com/dmitry-ai/harness/issues/1691
	# @used-by :func:`Df.Harness.lib.cli_registry_defs._register_v3_group()`
	@classmethod
	def register_commands(cls, register_fn: Any) -> None:
		register_fn('migrate-v3', 'Transactionally migrate a Harness project to V3 three-contour layout', (('project', {'type': Path, 'help': 'Exact Harness project root'}),), cls.exec_cli, exit_code_fn=lambda res: 0 if res.get('valid') else 2)
		register_fn('audit-v3', 'Audit V3 three-contour layout compliance for one project or all discovered projects', (('project', {'nargs': '?', 'type': Path, 'default': Path('.'), 'help': 'Project root to audit'}), ('--all', {'action': 'store_true', 'help': 'Audit all discovered Harness projects'})), V3ProjectAuditor.exec_cli, exit_code_fn=lambda res: 0 if res.get('valid') else 2)
