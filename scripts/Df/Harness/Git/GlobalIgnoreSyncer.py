# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Sequence
from pathlib import Path
from Df.Harness.Git.HostPathNormalizer import HostPathNormalizer
from agent_tools.storage import replace_bytes
import glob
import os
import subprocess
GIT_IGNORE_END = '# <<< harness:ephemeral-ignore:end <<<'
GIT_IGNORE_START = '# >>> harness:ephemeral-ignore:start >>>'
# 2026-12-24 "Isolate TestImpactIndex in dedicated test-impact cache with module-level interning": https://github.com/dmitry-ai/harness/issues/904
# 2026-12-26 "Synchronize Harness ephemeral ignore patterns into meta-project .gitignore files": https://github.com/dmitry-ai/harness/issues/950
# 2026-12-27
# "Add ephemeral deploy staging and rollback directories to GlobalIgnoreSyncer":
# https://github.com/dmitry-ai/harness/issues/1096
# 2026-12-29
# "Replace legacy deploy staging ignore pattern in GlobalIgnoreSyncer":
# https://github.com/dmitry-ai/harness/issues/1298
# 2027-01-02
# "Implement V3 three-contour path resolution, atomic-tmp/locks routing, and ignore rules (Slice S1)":
# https://github.com/dmitry-ai/harness/issues/1664
HARNESS_GLOBAL_IGNORE_PATTERNS = ('**/*.lock', 'ꘖ/data/.test-impact-staged-*.json', 'ꘖ/data/arch-reviews/backups/', 'ꘖ/data/arch-reviews/blobs/', 'ꘖ/data/arch-reviews/packages/', 'ꘖ/data/arch-reviews/worktree-edits/', 'ꘖ/data/browser-locks/', 'ꘖ/data/deploy/dry-run-stage/', 'ꘖ/data/deploy/rollback-blobs/', 'ꘖ/data/deploy/rollback-stage/', 'ꘖ/data/deploy/staged/', 'ꘖ/data/land-attempts/', 'ꘖ/data/land-cache/', 'ꘖ/data/repo-leases/', 'ꘖ/data/runtime-snapshots/', 'ꘖ/data/scratch/', 'ꘖ/data/test-impact/', 'ꘖ/data/test-impact-index.json', 'ꘖ/data/test-worker-slots/', 'ꘖ/data/turns/*-recovery/', 'ꘖ/data/turns/*-trace-index.journal.jsonl', 'ꘖ/data/turns/*-trace-index.json', 'ꘖ/data/turns/*.tmp', 'ꘖ/data/turns/.*', 'ꘖ/data/turns/subagent-concurrency/', 'ꘖ/data/worktrees/', 'ꘖ/♺/', 'ꘖ/Ⰿ/♙/')
_NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
# 2026-11-26 "Move repository and grounding subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/382
class GlobalIgnoreSyncer:
	# @used-by :func:`agent_tools.git_ignore.sync_global_git_ignore()`
	# @used-by :meth:`GlobalIgnoreSyncer.sync_project_gitignore()`
	def __init__(self, *, check: bool=False, ignore_path: Path | str | None=None, env: dict[str, str] | None=None, patterns: tuple[str, ...]=HARNESS_GLOBAL_IGNORE_PATTERNS, strip_raw_duplicates: bool=False) -> None:
		self.__check = check
		self.__ignore_path = ignore_path
		self.__env = env
		self.__patterns = patterns
		# 2026-12-26 "Synchronize Harness ephemeral ignore patterns into meta-project .gitignore files": https://github.com/dmitry-ai/harness/issues/950
		self.__strip_raw_duplicates = strip_raw_duplicates
	# @used-by :meth:`GlobalIgnoreSyncer.__resolve_path()`
	def __configured_excludes_file(self) -> Path | None:
		proc = subprocess.run(['git', 'config', '--global', '--path', '--get', 'core.excludesFile'], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', errors='replace', env=self.__env, check=False, creationflags=_NO_WINDOW)
		raw = (proc.stdout or '').strip() if 0 == proc.returncode else ''
		# 2026-12-26 "Synchronize Harness ephemeral ignore patterns into meta-project .gitignore files": https://github.com/dmitry-ai/harness/issues/950
		return self.__normalize_no_deref(raw) if raw else None
	# @used-by :meth:`GlobalIgnoreSyncer.__plan()`
	def __merge_block(self, existing: str) -> str:
		nl = '\r\n' if '\r\n' in existing else '\n'
		block = nl.join((GIT_IGNORE_START, *self.__patterns, GIT_IGNORE_END))
		has_start, has_end = (GIT_IGNORE_START in existing, GIT_IGNORE_END in existing)
		if (not has_start) and (not has_end):
			# 2026-12-26 "Synchronize Harness ephemeral ignore patterns into meta-project .gitignore files": https://github.com/dmitry-ai/harness/issues/950
			base = self.__strip_legacy_lines(existing, nl) if self.__strip_raw_duplicates else existing
			sep = '' if (not base) or base.endswith(('\n', '\r')) else nl
			r = f'{base}{sep}{block}{nl}'
		elif 1 != existing.count(GIT_IGNORE_START) or 1 != existing.count(GIT_IGNORE_END) or existing.index(GIT_IGNORE_START) > existing.index(GIT_IGNORE_END):
			raise ValueError('Malformed Harness global Git ignore block; user file preserved')
		else:
			head = existing[:existing.index(GIT_IGNORE_START)]
			tail = existing[existing.index(GIT_IGNORE_END) + len(GIT_IGNORE_END):]
			if self.__strip_raw_duplicates:
				head, tail = (self.__strip_legacy_lines(head, nl), self.__strip_legacy_lines(tail, nl))
			r = head + block + tail
		return r
	# @used-by :meth:`GlobalIgnoreSyncer.sync()`
	def __plan(self, target: Path) -> tuple[str | None, str | None, str | None]:
		# 2026-12-26 "Synchronize Harness ephemeral ignore patterns into meta-project .gitignore files": https://github.com/dmitry-ai/harness/issues/950
		is_junc = hasattr(target, 'is_junction') and target.is_junction()
		try:
			bad = target.is_symlink() or is_junc or (target.exists() and (not target.is_file()))
		except (OSError, RuntimeError):
			bad = True
		if bad:
			r: tuple[str | None, str | None, str | None] = (None, None, 'Git ignore target is a symlink or not a regular file; preserved')
		else:
			try:
				existing = target.read_bytes().decode('utf-8') if target.exists() else ''
				r = (existing, self.__merge_block(existing), None)
			except (OSError, RuntimeError, UnicodeDecodeError, ValueError) as exc:
				r = (None, None, str(exc))
		return r
	# 2026-12-26 "Synchronize Harness ephemeral ignore patterns into meta-project .gitignore files": https://github.com/dmitry-ai/harness/issues/950
	# @used-by :meth:`GlobalIgnoreSyncer.__merge_block()`
	def __strip_legacy_lines(self, text: str, nl: str) -> str:
		dup = {p for pat in self.__patterns for p in (pat, f'/{pat}')}
		lines = text.splitlines()
		kept = [ln for ln in lines if ln.strip() not in dup]
		if not kept:
			r = ''
		else:
			trail = nl if text.endswith(('\n', '\r')) else ''
			r = nl.join(kept) + trail
		return r
	# @used-by :meth:`GlobalIgnoreSyncer.sync()`
	def __resolve_path(self) -> Path:
		# 2026-12-26 "Synchronize Harness ephemeral ignore patterns into meta-project .gitignore files": https://github.com/dmitry-ai/harness/issues/950
		if None is not self.__ignore_path:
			r = self.__normalize_no_deref(self.__ignore_path)
		else:
			configured = self.__configured_excludes_file()
			if None is not configured:
				r = configured
			else:
				eff_env = os.environ if None is self.__env else self.__env
				xdg = (eff_env.get('XDG_CONFIG_HOME') or '').strip()
				home = (eff_env.get('HOME') or '').strip()
				r = self.__normalize_no_deref(HostPathNormalizer(xdg).normalize() / 'git/ignore') if xdg else (self.__normalize_no_deref(HostPathNormalizer(home).normalize() / '.config/git/ignore') if home else self.__normalize_no_deref(Path.home() / '.config/git/ignore'))
		return r
	# @used-by :func:`agent_tools.git_ignore.sync_global_git_ignore()`
	# @used-by :meth:`GlobalIgnoreSyncer.sync_project_gitignore()`
	def sync(self) -> dict:
		target = self.__resolve_path()
		existing, desired, plan_err = self.__plan(target)
		pats = list(self.__patterns)
		if None is not plan_err:
			r = {'valid': False, 'path': target.as_posix(), 'changed': False, 'patterns': pats, 'issues': [{'file': str(target), 'message': plan_err}]}
		elif target.exists() and existing == desired:
			r = {'valid': True, 'path': target.as_posix(), 'changed': False, 'patterns': pats, 'issues': []}
		elif self.__check:
			# 2026-12-26 "Synchronize Harness ephemeral ignore patterns into meta-project .gitignore files": https://github.com/dmitry-ai/harness/issues/950
			msg = 'Project .gitignore is missing or stale Harness ephemeral block; run harness.py configure or install-global' if self.__strip_raw_duplicates else 'Global Git ignore file is missing or stale Harness ephemeral block; run harness.py install-global'
			r = {'valid': False, 'path': target.as_posix(), 'changed': False, 'patterns': pats, 'issues': [{'file': str(target), 'message': msg}]}
		else:
			write_err = self.__write_verified(target, desired or '')
			issues = [] if None is write_err else [{'file': str(target), 'message': write_err}]
			r = {'valid': None is write_err, 'path': target.as_posix(), 'changed': None is write_err, 'patterns': pats, 'issues': issues}
		return r
	# 2026-12-26 "Synchronize Harness ephemeral ignore patterns into meta-project .gitignore files": https://github.com/dmitry-ai/harness/issues/950
	# @used-by :meth:`GlobalIgnoreSyncer.sync_meta_projects()`
	# @used-by tests/1–20/8.py::T8::t7
	@classmethod
	def __discover_meta_roots(cls, primary: Path | None) -> list[Path]:
		from Df.Harness.lib.path_resolve import dfh_load_registry
		from Df.Harness.lib.path_schema import dfh_discover_overlay_file
		from Df.Harness.lib.path_template import dfh_path_key
		reg = dfh_load_registry(primary=primary) if None is not primary else dfh_load_registry()
		cands = [Path(r) for r in reg.overlay_discovery_roots] + [Path(m) for pat in reg.overlay_discovery_globs for m in sorted(glob.glob(pat))]
		out, seen = ([], set())
		for cand in cands:
			try:
				if not cand.is_dir():
					continue
				rp = cand.resolve()
				key = dfh_path_key(rp)
				if key not in seen and None is not dfh_discover_overlay_file(rp, reg) and None is not cls.__resolve_project_git_root(rp):
					seen.add(key)
					out.append(rp)
			except (OSError, ValueError):
				continue
		return out
	# 2026-12-26 "Implement TurnSanitizer retirement and QuotaCachePolicy pivot-breach TTL": https://github.com/dmitry-ai/harness/issues/974
	# @used-by :meth:`GlobalIgnoreSyncer.untrack_ignored_ephemeral()`
	@staticmethod
	def __has_real_git_repo(git_root: Path) -> bool:
		dot_git = git_root / '.git'
		return dot_git.is_file() or (dot_git / 'HEAD').is_file()
	# 2026-12-26 "Implement TurnSanitizer retirement and QuotaCachePolicy pivot-breach TTL": https://github.com/dmitry-ai/harness/issues/974
	# @used-by :meth:`GlobalIgnoreSyncer.untrack_ignored_ephemeral()`
	@staticmethod
	def __list_tracked_ignored(git_bin: str, git_root: Path, rel_sub: str | None) -> list[str]:
		cmd = [git_bin, '--no-optional-locks', '-C', str(git_root), 'ls-files', '-z', '-i', '-c', '--exclude-standard']
		if rel_sub:
			cmd.extend(['--', f':(literal){rel_sub}'])
		env = {**os.environ, 'GIT_OPTIONAL_LOCKS': '0'}
		try:
			proc = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, env=env, timeout=15, check=False, creationflags=_NO_WINDOW)
		except (OSError, subprocess.SubprocessError):
			r: list[str] = []
		else:
			r = sorted({p for p in proc.stdout.decode('utf-8', errors='replace').split('\x00') if p}) if 0 == proc.returncode else []
		return r
	# 2026-12-26 "Synchronize Harness ephemeral ignore patterns into meta-project .gitignore files": https://github.com/dmitry-ai/harness/issues/950
	# @used-by :meth:`GlobalIgnoreSyncer.__configured_excludes_file()`
	# @used-by :meth:`GlobalIgnoreSyncer.__resolve_path()`
	@staticmethod
	def __normalize_no_deref(raw: Path | str) -> Path:
		return Path(os.path.abspath(str(HostPathNormalizer(str(raw)).normalize())))
	# 2026-12-26 "Synchronize Harness ephemeral ignore patterns into meta-project .gitignore files": https://github.com/dmitry-ai/harness/issues/950
	# @used-by :meth:`GlobalIgnoreSyncer.__discover_meta_roots()`
	# @used-by :meth:`GlobalIgnoreSyncer.sync_project_gitignore()`
	# @used-by :meth:`GlobalIgnoreSyncer.untrack_ignored_ephemeral()`
	@staticmethod
	def __resolve_project_git_root(project_root: Path) -> tuple[Path, str] | None:
		meta = project_root / '_'
		if (meta / '.git').exists() and (meta / 'ꘖ').exists():
			r: tuple[Path, str] | None = (meta, '')
		elif (project_root / '.git').exists():
			pfx = '_/' if (meta / 'ꘖ').is_dir() and (not (project_root / 'ꘖ').is_dir()) else ''
			r = (project_root, pfx)
		else:
			r = None
		return r
	# 2026-12-26 "Implement TurnSanitizer retirement and QuotaCachePolicy pivot-breach TTL": https://github.com/dmitry-ai/harness/issues/974
	# @used-by :meth:`GlobalIgnoreSyncer.untrack_ignored_ephemeral()`
	@staticmethod
	def __resolve_subpath(git_root: Path, subdir: Path | str | None) -> tuple[bool, str | None]:
		if None is subdir:
			r: tuple[bool, str | None] = (True, None)
		else:
			sub_raw = Path(subdir)
			is_junc = hasattr(sub_raw, 'is_junction') and sub_raw.is_junction()
			if sub_raw.is_symlink() or is_junc:
				r = (False, None)
			else:
				try:
					rel = sub_raw.resolve().relative_to(git_root.resolve()).as_posix()
					r = (True, None if '.' == rel else rel)
				except (OSError, ValueError):
					r = (False, None)
		return r
	# 2026-12-26 "Implement TurnSanitizer retirement and QuotaCachePolicy pivot-breach TTL": https://github.com/dmitry-ai/harness/issues/974
	# @used-by :meth:`GlobalIgnoreSyncer.untrack_ignored_ephemeral()`
	@staticmethod
	def __rm_cached_paths(git_bin: str, git_root: Path, paths: list[str]) -> bool:
		try:
			proc = subprocess.run([git_bin, '-C', str(git_root), 'rm', '--cached', '-f', '--ignore-unmatch', '--', *[f':(literal){p}' for p in paths]], stdin=subprocess.DEVNULL, capture_output=True, timeout=30, check=False, creationflags=_NO_WINDOW)
			r = 0 == proc.returncode
		except (OSError, subprocess.SubprocessError):
			r = False
		return r
	# @used-by :meth:`GlobalIgnoreSyncer.sync()`
	@staticmethod
	def __write_verified(target: Path, desired: str) -> str | None:
		payload = desired.encode('utf-8')
		try:
			replace_bytes(target, payload)
			err = None if target.read_bytes() == payload else 'Global Git ignore read-back verification failed'
		except OSError as exc:
			err = str(exc)
		return err
	# 2026-12-26 "Synchronize Harness ephemeral ignore patterns into meta-project .gitignore files": https://github.com/dmitry-ai/harness/issues/950
	# @used-by :func:`agent_tools.git_ignore.sync_meta_project_git_ignores()`
	# @used-by tests/1–20/8.py::T8::t3
	@classmethod
	def sync_meta_projects(cls, *, primary: Path | str | None=None, check: bool=False, roots: Sequence[Path | str] | None=None, patterns: tuple[str, ...]=HARNESS_GLOBAL_IGNORE_PATTERNS) -> dict:
		prim_p = Path(primary).resolve() if None is not primary else None
		targets = [Path(rt).resolve() for rt in roots] if None is not roots else cls.__discover_meta_roots(prim_p)
		projects, written, issues, changed = ([], [], [], 0)
		for rt in targets:
			res = cls.sync_project_gitignore(rt, check=check, patterns=patterns)
			projects.append({'changed': bool(res.get('changed')), 'path': res.get('path'), 'root': rt.as_posix(), 'skipped': bool(res.get('skipped')), 'valid': bool(res.get('valid'))})
			if res.get('changed') and res.get('path'):
				changed += 1
				written.append(res['path'])
			if not res.get('valid'):
				issues.extend(res.get('issues') or [])
		return {'valid': not issues, 'checked_count': len(targets), 'changed_count': changed, 'projects': projects, 'written': written, 'issues': issues}
	# 2026-12-26 "Synchronize Harness ephemeral ignore patterns into meta-project .gitignore files": https://github.com/dmitry-ai/harness/issues/950
	# @used-by :meth:`Df.Harness.Migrate.V3ProjectMigrator.V3ProjectMigrator.__sync_gitignore_if_git()`
	# @used-by :meth:`Df.Harness.Upwork.ConfigurationChecker.ConfigurationChecker.check()`
	# @used-by :meth:`Df.Harness.Upwork.ProjectConfigurator.ProjectConfigurator.configure()`
	# @used-by :meth:`GlobalIgnoreSyncer.sync_meta_projects()`
	# @used-by tests/1–20/8.py::T8::t1
	# @used-by tests/1–20/8.py::T8::t2
	# @used-by tests/1–20/8.py::T8::t6
	# @used-by tests/1–20/8.py::T8::t9
	# @used-by tests/241–260/254.py::T254::t4
	@classmethod
	def sync_project_gitignore(cls, project_root: Path | str, *, check: bool=False, patterns: tuple[str, ...]=HARNESS_GLOBAL_IGNORE_PATTERNS) -> dict:
		found = cls.__resolve_project_git_root(Path(project_root).resolve())
		if None is found:
			r = {'valid': True, 'skipped': True, 'reason': 'not_git_repo', 'path': None, 'changed': False, 'patterns': list(patterns), 'issues': []}
		else:
			git_root, pfx = found
			eff = tuple((f'{pfx}{p}' if pfx and p.startswith('ꘖ/') else p for p in patterns))
			r = cls(check=check, ignore_path=git_root / '.gitignore', patterns=eff, strip_raw_duplicates=True).sync()
		return r
	# 2026-12-26 "Implement TurnSanitizer retirement and QuotaCachePolicy pivot-breach TTL": https://github.com/dmitry-ai/harness/issues/974
	# @used-by :meth:`Df.Harness.Journal.TurnSanitizer.TurnSanitizer.run()`
	# @used-by tests/1–20/8.py::T8::t8
	@classmethod
	def untrack_ignored_ephemeral(cls, project_root: Path | str, *, subdir: Path | str | None=None, apply: bool=False) -> list[str]:
		found = cls.__resolve_project_git_root(Path(project_root).resolve())
		r: list[str] = []
		if None is not found and cls.__has_real_git_repo(found[0]):
			git_root = found[0]
			ok_sub, rel_sub = cls.__resolve_subpath(git_root, subdir)
			if ok_sub:
				from Df.Core.Git.SystemGitResolver import SystemGitResolver
				git_bin = SystemGitResolver.resolve() or 'git'
				paths = cls.__list_tracked_ignored(git_bin, git_root, rel_sub)
				r = paths if (not apply) or (not paths) or cls.__rm_cached_paths(git_bin, git_root, paths) else []
		return r
