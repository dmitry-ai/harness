# 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping, Sequence
from pathlib import Path
from Df.Harness.Gate.RulesManifest import RulesManifest
from Df.Harness.Git.HostPathNormalizer import HostPathNormalizer
from Df.Harness.Git.RepoGate import RepoGate
from Df.Harness.lib.native_links import dfh_is_harness_code_repo, dfh_is_static_projection_rel
from Df.Harness.lib.path_template import dfh_is_linked
import os
# 2026-12-31
# "Resolve main-checkout generated-manifest deadlocks via safe restore specification":
# https://github.com/dmitry-ai/harness/issues/1490
class MainCheckoutCleanRestoreSpecification:
	__DISALLOWED_PATH_CHARS = frozenset('*?[:')
	__ENV_OVERRIDE_KEYS = ('GIT_DIR', 'GIT_WORK_TREE')
	__RESTORE_WORKTREE_FLAGS = frozenset({'-W', '--worktree'})
	# 2026-12-31
	# "Resolve main-checkout generated-manifest deadlocks via safe restore specification":
	# https://github.com/dmitry-ai/harness/issues/1490
	# @used-by :meth:`MainCheckoutCleanRestoreSpecification.__extract_restore_paths()`
	@classmethod
	def __consume_restore_opt(cls, rest: Sequence[str], idx: int) -> tuple[int, bool, bool]:
		tok = str(rest[idx])
		if '--source=HEAD' == tok:
			r = (idx + 1, True, True)
		elif tok in ('-s', '--source') and idx + 1 < len(rest) and 'HEAD' == str(rest[idx + 1]):
			r = (idx + 2, True, True)
		else:
			r = (idx + 1, False, tok in cls.__RESTORE_WORKTREE_FLAGS)
		return r
	# 2026-12-31
	# "Resolve main-checkout generated-manifest deadlocks via safe restore specification":
	# https://github.com/dmitry-ai/harness/issues/1490
	# @used-by :meth:`MainCheckoutCleanRestoreSpecification.is_safe_generated_restore()`
	@staticmethod
	def __extract_checkout_paths(rest: Sequence[str]) -> list[str] | None:
		return [str(x) for x in rest[2:]] if 3 <= len(rest) and 'HEAD' == str(rest[0]) and '--' == str(rest[1]) else None
	# 2026-12-31
	# "Resolve main-checkout generated-manifest deadlocks via safe restore specification":
	# https://github.com/dmitry-ai/harness/issues/1490
	# @used-by :meth:`MainCheckoutCleanRestoreSpecification.is_safe_generated_restore()`
	@classmethod
	def __extract_restore_paths(cls, rest: Sequence[str]) -> list[str] | None:
		idx, has_head, paths, ok = (0, False, [], True)
		while idx < len(rest) and ok:
			tok = str(rest[idx])
			if '--' == tok:
				paths.extend((str(x) for x in rest[idx + 1:]))
				idx = len(rest)
			elif tok.startswith('-'):
				idx, got_head, ok = cls.__consume_restore_opt(rest, idx)
				has_head = has_head or got_head
			else:
				paths.append(tok)
				idx += 1
		return paths if ok and has_head and paths else None
	# 2026-12-31
	# "Resolve main-checkout generated-manifest deadlocks via safe restore specification":
	# https://github.com/dmitry-ai/harness/issues/1490
	# @used-by :meth:`MainCheckoutCleanRestoreSpecification.is_safe_generated_restore()`
	@staticmethod
	def __has_clean_index(main_repo: Path, rels: Sequence[str]) -> bool:
		proc = RepoGate(main_repo).run_read(['diff', '--cached', '--name-only', '-z', '--', *rels], check=False)
		return 0 == proc.returncode and (not proc.stdout)
	# 2026-12-31
	# "Resolve main-checkout generated-manifest deadlocks via safe restore specification":
	# https://github.com/dmitry-ai/harness/issues/1490
	# @used-by :meth:`MainCheckoutCleanRestoreSpecification.is_safe_dir_restore()`
	@classmethod
	def __has_git_env_override(cls, env_map: Mapping[str, str] | None) -> bool:
		emap = env_map if None is not env_map else {}
		return any((bool(str(emap.get(k) or '').strip()) or bool(str(os.environ.get(k) or '').strip()) for k in cls.__ENV_OVERRIDE_KEYS))
	# 2026-12-31
	# "Resolve main-checkout generated-manifest deadlocks via safe restore specification":
	# https://github.com/dmitry-ai/harness/issues/1490
	# @used-by :meth:`MainCheckoutCleanRestoreSpecification.is_generated_manifest_rel()`
	@staticmethod
	def __is_generated_agents_head(main_repo: Path) -> bool:
		proc = RepoGate(main_repo).run_read(['show', 'HEAD:AGENTS.md'], check=False)
		text = proc.stdout.decode('utf-8', errors='replace') if 0 == proc.returncode else ''
		return 0 == proc.returncode and RulesManifest.is_generated_workspace_adapter('AGENTS.md', text)
	# 2026-12-31
	# "Resolve main-checkout generated-manifest deadlocks via safe restore specification":
	# https://github.com/dmitry-ai/harness/issues/1490
	# @used-by :meth:`MainCheckoutCleanRestoreSpecification.is_generated_manifest_rel()`
	# @used-by :meth:`MainCheckoutCleanRestoreSpecification.is_safe_generated_restore()`
	@classmethod
	def __normalize_safe_rel(cls, main_repo: Path, raw: str, cwd: Path | None) -> str | None:
		txt = str(raw or '').strip()
		bad = (not txt) or txt in ('.', '..') or txt.startswith('-') or any((ch in cls.__DISALLOWED_PATH_CHARS for ch in txt))
		r: str | None = None
		if not bad:
			repo_res = Path(main_repo).resolve()
			base = Path(cwd).resolve() if None is not cwd else repo_res
			if base.is_relative_to(repo_res):
				cand = Path(txt) if Path(txt).is_absolute() else (base / txt)
				if not dfh_is_linked(cand, stop_at=repo_res):
					res = cand.resolve()
					if res != repo_res and res.is_relative_to(repo_res):
						r = res.relative_to(repo_res).as_posix()
		return r
	# 2026-12-31
	# "Resolve main-checkout generated-manifest deadlocks via safe restore specification":
	# https://github.com/dmitry-ai/harness/issues/1490
	# @used-by :meth:`MainCheckoutCleanRestoreSpecification.is_safe_dir_restore()`
	@classmethod
	def __parse_safe_pre_opts(cls, pre_opts: Sequence[str], base_dir: Path) -> Path | None:
		cur: Path | None = Path(base_dir).resolve()
		idx = 0
		while idx < len(pre_opts) and None is not cur:
			tok = str(pre_opts[idx])
			if '--no-optional-locks' == tok:
				idx += 1
			elif '-C' == tok and idx + 1 < len(pre_opts):
				cur, idx = (cls.__step_dir(cur, str(pre_opts[idx + 1])), idx + 2)
			elif tok.startswith('-C') and 2 < len(tok):
				cur, idx = (cls.__step_dir(cur, tok[2:]), idx + 1)
			else:
				cur = None
		return cur
	# 2026-12-31
	# "Resolve main-checkout generated-manifest deadlocks via safe restore specification":
	# https://github.com/dmitry-ai/harness/issues/1490
	# @used-by :meth:`MainCheckoutCleanRestoreSpecification.__parse_safe_pre_opts()`
	@staticmethod
	def __step_dir(cur: Path, raw: str) -> Path | None:
		s = str(raw or '').strip()
		if not s:
			r: Path | None = None
		else:
			p = HostPathNormalizer(s).normalize()
			r = p.resolve() if p.is_absolute() else ((cur / p).resolve() if not p.drive else None)
		return r
	# 2026-12-31
	# "Resolve main-checkout generated-manifest deadlocks via safe restore specification":
	# https://github.com/dmitry-ai/harness/issues/1490
	# @used-by :meth:`Df.Harness.Git.MainGeneratedManifestCleaner.MainGeneratedManifestCleaner.__restorable_candidates()`
	# @used-by :meth:`MainCheckoutCleanRestoreSpecification.is_safe_generated_restore()`
	@classmethod
	def is_generated_manifest_rel(cls, main_repo: Path, rel: str) -> bool:
		norm = cls.__normalize_safe_rel(main_repo, rel, None)
		if None is norm:
			r = False
		elif dfh_is_harness_code_repo(main_repo) and dfh_is_static_projection_rel(norm):
			r = True
		else:
			r = 'agents.md' == norm.lower() and cls.__is_generated_agents_head(main_repo)
		return r
	# 2026-12-31
	# "Resolve main-checkout generated-manifest deadlocks via safe restore specification":
	# https://github.com/dmitry-ai/harness/issues/1490
	# @used-by :meth:`Df.Harness.Git.MainCheckoutMutationSpecification.MainCheckoutMutationSpecification.__is_safe_restore()`
	@classmethod
	def is_safe_dir_restore(cls, main_repo: Path, norm: Sequence[str], loc: tuple[int, Path], env_map: Mapping[str, str] | None=None) -> bool:
		sub_idx, base_dir = loc
		if cls.__has_git_env_override(env_map) or 0 > sub_idx or sub_idx >= len(norm):
			r = False
		else:
			eff_dir = cls.__parse_safe_pre_opts(norm[:sub_idx], base_dir)
			r = None is not eff_dir and cls.is_safe_generated_restore(main_repo, str(norm[sub_idx]).lower(), norm[sub_idx + 1:], cwd=eff_dir)
		return r
	# 2026-12-31
	# "Resolve main-checkout generated-manifest deadlocks via safe restore specification":
	# https://github.com/dmitry-ai/harness/issues/1490
	# @used-by :meth:`MainCheckoutCleanRestoreSpecification.is_safe_dir_restore()`
	# @used-by tests/201–220/208.py::T208::t1
	# @used-by tests/201–220/208.py::T208::t2
	@classmethod
	def is_safe_generated_restore(cls, main_repo: Path, sub: str, rest: Sequence[str], *, cwd: Path | None=None) -> bool:
		raw_paths = cls.__extract_restore_paths(rest) if 'restore' == sub else (cls.__extract_checkout_paths(rest) if 'checkout' == sub else None)
		if not raw_paths:
			r = False
		else:
			rels = [cls.__normalize_safe_rel(main_repo, raw, cwd) for raw in raw_paths]
			all_ok = all((None is not rel and cls.is_generated_manifest_rel(main_repo, rel) for rel in rels))
			r = all_ok and ('checkout' != sub or cls.__has_clean_index(main_repo, [rel for rel in rels if None is not rel]))
		return r
