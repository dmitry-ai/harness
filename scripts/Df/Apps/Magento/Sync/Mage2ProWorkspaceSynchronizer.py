# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any
from Df.Apps.Magento.Common.ComposerModuleLocator import ComposerModuleLocator
from Df.Apps.Magento.Common.PhpTestAnalyzer import PhpTestAnalyzer
from Df.Harness.Idea.IdeaModels import IdeaModels
from Df.Harness.Idea.ProjectDetector import ProjectDetector
from Df.Harness.Idea.PropertiesResolver import PropertiesResolver
import json
import os
import re
import subprocess
import xml.etree.ElementTree as ET
# 2026-12-27
# "Implement Mage2ProWorkspaceSynchronizer CLI facade":
# https://github.com/dmitry-ai/harness/issues/1101
class Mage2ProWorkspaceSynchronizer:
	# 2026-12-28
	# "Update paths.json and Mage2ProWorkspaceSynchronizer default root":
	# https://github.com/dmitry-ai/harness/issues/1190
	DEFAULT_M_LATEST = Path('C:/work/m')
	DEFAULT_RUNNER = staticmethod(subprocess.run)
	DEFAULT_TIMEOUT = 120.0
	__PHP_LT_RE = re.compile(r'<\s*(?!=)[78]\.\d+(?:\.\d+)?')
	__PHP_VER_RE = re.compile(r'\b([78])\.(\d+)\b')
	# 2026-12-27
	# "Implement Mage2ProWorkspaceSynchronizer CLI facade":
	# https://github.com/dmitry-ai/harness/issues/1101
	# @used-by :meth:`Mage2ProWorkspaceSynchronizer.exec_cli()`
	# @used-by tests/101–120/101.py::T101::t10
	# @used-by tests/101–120/101.py::T101::t2
	# @used-by tests/101–120/101.py::T101::t3
	# @used-by tests/101–120/101.py::T101::t4
	# @used-by tests/101–120/101.py::T101::t5
	# @used-by tests/101–120/101.py::T101::t6
	# @used-by tests/101–120/101.py::T101::t7
	# @used-by tests/101–120/101.py::T101::t8
	# @used-by tests/101–120/101.py::T101::t9
	def __init__(self, *, opts: dict[str, Any] | None=None, runner_fn: Callable[..., Any] | None=None) -> None:
		self.__opts = dict(opts or {})
		self.__runner = self.DEFAULT_RUNNER if None is runner_fn else runner_fn
	# 2026-12-27
	# "Implement Mage2ProWorkspaceSynchronizer CLI facade":
	# https://github.com/dmitry-ai/harness/issues/1101
	# @used-by :meth:`Mage2ProWorkspaceSynchronizer.__finalize_package()`
	def __apply_repo(self, plan: dict[str, Any], timeout: float) -> str | None:
		r: str | None = None
		if 'planned_update' == plan['action']:
			repo, tag_sha = (plan['repo'], plan['tag_sha'])
			upd_args = ('merge', '--ff-only', tag_sha) if 0 == self.__git(repo, ('symbolic-ref', '-q', 'HEAD'), timeout, ro=True).returncode else ('checkout', '--detach', tag_sha)
			res = self.__git(repo, upd_args, timeout, ro=False)
			after = self.__git(repo, ('rev-parse', 'HEAD'), timeout, ro=True) if 0 == res.returncode else None
			if 0 != res.returncode:
				r = f"Git {upd_args[0]} failed in {repo.as_posix()}: {(res.stderr or res.stdout).strip()[:200]}"
			elif None is after or 0 != after.returncode or tag_sha != after.stdout.strip():
				r = f'Post-sync HEAD mismatch in {repo.as_posix()} (expected {tag_sha})'
			plan['action'] = 'updated' if None is r else 'error'
		return r
	# 2026-12-27
	# "Implement Mage2ProWorkspaceSynchronizer CLI facade":
	# https://github.com/dmitry-ai/harness/issues/1101
	# @used-by :meth:`Mage2ProWorkspaceSynchronizer.__preflight_all()`
	def __check_pair_plans(self, pkg: str, tag: str, plans: list[dict[str, Any]], extra: tuple[list[str], float]) -> None:
		errs, timeout = extra
		tag_shas = sorted({pl['tag_sha'] for pl in plans if pl['tag_sha']})
		if 1 < len(tag_shas):
			errs.append(f'Tag {tag} resolves to divergent commits across repositories: {tag_shas}')
		donor = next((pl['repo'] for pl in plans if pl['tag_sha']), None)
		if (not errs) and None is not donor:
			for pl in plans:
				if 'needs_fetch' == pl['action'] and None is not (cerr := self.__check_php_compat(donor, pkg, tag, (pl['store_php'], timeout))):
					pl['action'] = 'error'
					errs.append(cerr)
	# 2026-12-27
	# "Implement Mage2ProWorkspaceSynchronizer CLI facade":
	# https://github.com/dmitry-ai/harness/issues/1101
	# @used-by :meth:`Mage2ProWorkspaceSynchronizer.__check_pair_plans()`
	# @used-by :meth:`Mage2ProWorkspaceSynchronizer.__verify_fast_forward()`
	def __check_php_compat(self, repo: Path, pkg: str, tag: str, extra: tuple[tuple[int, int] | None, float]) -> str | None:
		store_php, timeout = extra
		r: str | None = None
		if None is not store_php:
			shown = self.__git(repo, ('show', f'{tag}:composer.json'), timeout, ro=True)
			if 0 != shown.returncode:
				r = f'Cannot read {tag}:composer.json in {repo.as_posix()}'
			else:
				try:
					data = json.loads(shown.stdout or '{}')
				except ValueError as exc:
					r = f'Invalid {tag}:composer.json in {repo.as_posix()}: {exc}'
				else:
					req_php = str(((data.get('require') if isinstance(data, dict) else None) or {}).get('php') or '')
					min_php = PhpTestAnalyzer.parse_min_php(req_php, pkg)
					if None is not min_php and min_php > store_php:
						r = f'Package {pkg}@{tag} requires PHP >= {min_php[0]}.{min_php[1]}, incompatible with store PHP {store_php[0]}.{store_php[1]}'
		return r
	# 2026-12-27
	# "Implement Mage2ProWorkspaceSynchronizer CLI facade":
	# https://github.com/dmitry-ai/harness/issues/1101
	# @used-by :meth:`Mage2ProWorkspaceSynchronizer.__sync_package()`
	def __fetch_tags(self, repos: Sequence[tuple[Path, tuple[int, int] | None]], timeout: float) -> list[str]:
		return [f'git fetch --tags failed in {rp.as_posix()}' for rp, _p in repos if 0 != self.__git(rp, ('fetch', '--tags', '--quiet'), timeout, ro=False).returncode]
	# 2026-12-27
	# "Implement Mage2ProWorkspaceSynchronizer CLI facade":
	# https://github.com/dmitry-ai/harness/issues/1101
	# @used-by :meth:`Mage2ProWorkspaceSynchronizer.__sync_package()`
	def __finalize_package(self, plans: list[dict[str, Any]], errs: list[str], dry_run: bool, timeout: float) -> None:
		if errs:
			for pl in plans:
				if 'planned_update' == pl['action']:
					pl['action'] = 'aborted'
		elif not dry_run:
			errs.extend((e for pl in plans if None is not (e := self.__apply_repo(pl, timeout))))
	# 2026-12-27
	# "Implement Mage2ProWorkspaceSynchronizer CLI facade":
	# https://github.com/dmitry-ai/harness/issues/1101
	# @used-by :meth:`Mage2ProWorkspaceSynchronizer.__apply_repo()`
	# @used-by :meth:`Mage2ProWorkspaceSynchronizer.__check_php_compat()`
	# @used-by :meth:`Mage2ProWorkspaceSynchronizer.__fetch_tags()`
	# @used-by :meth:`Mage2ProWorkspaceSynchronizer.__highest_semver_tag()`
	# @used-by :meth:`Mage2ProWorkspaceSynchronizer.__preflight_dirty()`
	# @used-by :meth:`Mage2ProWorkspaceSynchronizer.__preflight_repo()`
	# @used-by :meth:`Mage2ProWorkspaceSynchronizer.__verify_fast_forward()`
	def __git(self, repo: Path, args: Sequence[str], timeout: float, *, ro: bool) -> Any:
		prefix = ['git', '--no-optional-locks', '-C', str(repo)] if ro else ['git', '-C', str(repo)]
		env = {**os.environ, 'GCM_INTERACTIVE': 'never', 'GIT_TERMINAL_PROMPT': '0', **({'GIT_OPTIONAL_LOCKS': '0'} if ro else {})}
		return self.__runner([*prefix, *args], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', errors='replace', env=env, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0), timeout=timeout, check=False)
	# 2026-12-27
	# "Implement Mage2ProWorkspaceSynchronizer CLI facade":
	# https://github.com/dmitry-ai/harness/issues/1101
	# @used-by :meth:`Mage2ProWorkspaceSynchronizer.__sync_package()`
	def __highest_semver_tag(self, repos: Sequence[tuple[Path, tuple[int, int] | None]], timeout: float) -> tuple[str | None, str | None]:
		best: tuple[tuple[int, int, int, int, str], str] | None = None
		err: str | None = None
		for repo, _php in repos:
			res = self.__git(repo, ('tag', '--list'), timeout, ro=True)
			if 0 != res.returncode:
				err = f'git tag --list failed in {repo.as_posix()}'
				break
			for ln in (res.stdout or '').splitlines():
				sv = ComposerModuleLocator.parse_semver(tag := ln.strip(), allow_v=True) if ln.strip() else None
				if None is not sv and 1 == sv[3] and (None is best or sv > best[0]):
					best = (sv, tag)
		return (best[1], None) if None is err and None is not best else (None, err or 'No verified stable semver release tags found')
	# 2026-12-27
	# "Implement Mage2ProWorkspaceSynchronizer CLI facade":
	# https://github.com/dmitry-ai/harness/issues/1101
	# @used-by :meth:`Mage2ProWorkspaceSynchronizer.sync()`
	def __plan_targets(self, project: Path, packages: Sequence[str]) -> tuple[dict[str, Any] | None, list[str]]:
		ml_root = Path(self.__opts.get('m_latest_root') or self.DEFAULT_M_LATEST).resolve()
		ml_store = self.__resolve_store_dir(ml_root)
		return (None, [f'm/latest Magento store not found under {ml_root.as_posix()}']) if None is ml_store else self.__route_project(project, (ml_root, ml_store), [c if '/' in c else f'mage2pro/{c}' for tok in packages if (c := str(tok or '').strip().lower())])
	# 2026-12-27
	# "Implement Mage2ProWorkspaceSynchronizer CLI facade":
	# https://github.com/dmitry-ai/harness/issues/1101
	# @used-by :meth:`Mage2ProWorkspaceSynchronizer.__sync_package()`
	def __preflight_all(self, pkg: str, tag: str, repos: Sequence[tuple[Path, tuple[int, int] | None]], cfg: tuple[bool, bool, float]) -> tuple[list[dict[str, Any]], list[str]]:
		dry_run, fetch, timeout = cfg
		plans, errs = ([], [])
		for rp, sphp in repos:
			pl, perr = self.__preflight_repo(rp, pkg, tag, (sphp, timeout, dry_run, fetch))
			plans.append(pl)
			if None is not perr:
				errs.append(perr)
		self.__check_pair_plans(pkg, tag, plans, (errs, timeout))
		return (plans, errs)
	# 2026-12-27
	# "Implement Mage2ProWorkspaceSynchronizer CLI facade":
	# https://github.com/dmitry-ai/harness/issues/1101
	# @used-by :meth:`Mage2ProWorkspaceSynchronizer.__sync_package()`
	def __preflight_dirty(self, repos: Sequence[tuple[Path, tuple[int, int] | None]], timeout: float) -> list[str]:
		errs: list[str] = []
		for repo, _php in repos:
			st = self.__git(repo, ('status', '--porcelain'), timeout, ro=True)
			if 0 != st.returncode:
				errs.append(f'git status failed in {repo.as_posix()}')
			elif (st.stdout or '').strip():
				errs.append(f'Dirty Git working tree in {repo.as_posix()}')
		return errs
	# 2026-12-27
	# "Implement Mage2ProWorkspaceSynchronizer CLI facade":
	# https://github.com/dmitry-ai/harness/issues/1101
	# @used-by :meth:`Mage2ProWorkspaceSynchronizer.__preflight_all()`
	def __preflight_repo(self, repo: Path, pkg: str, tag: str, extra: tuple[tuple[int, int] | None, float, bool, bool]) -> tuple[dict[str, Any], str | None]:
		store_php, timeout, dry_run, fetch = extra
		hd, tg = (self.__git(repo, ('rev-parse', 'HEAD'), timeout, ro=True), self.__git(repo, ('rev-parse', f'{tag}^{{commit}}'), timeout, ro=True))
		head_sha, tag_sha = (hd.stdout.strip() if 0 == hd.returncode else '', tg.stdout.strip() if 0 == tg.returncode else '')
		if not head_sha:
			act, err = ('error', f'Cannot resolve HEAD in {repo.as_posix()}')
		elif not tag_sha:
			act, err = ('needs_fetch', None) if dry_run and fetch else ('error', f'Tag {tag} not found in {repo.as_posix()}')
		elif head_sha == tag_sha:
			act, err = ('up_to_date', None)
		else:
			err = self.__verify_fast_forward(repo, pkg, tag, (head_sha, tag_sha, store_php, timeout))
			act = 'planned_update' if None is err else 'error'
		return ({'action': act, 'head_before': head_sha, 'repo': repo, 'store_php': store_php, 'tag': tag, 'tag_sha': tag_sha}, err)
	# 2026-12-27
	# "Implement Mage2ProWorkspaceSynchronizer CLI facade":
	# https://github.com/dmitry-ai/harness/issues/1101
	# @used-by :meth:`Mage2ProWorkspaceSynchronizer.__route_project()`
	# @used-by :meth:`Mage2ProWorkspaceSynchronizer.__route_vendored_pkg()`
	def __route_client(self, project: Path, ml_pkgs: dict[str, Path], ml_php: tuple[int, int] | None, req_pkgs: list[str]) -> tuple[dict[str, Any] | None, list[str]]:
		cl_store = self.__resolve_store_dir(project)
		cl_php, perr = self.__detect_store_php(cl_store, project, self.__opts.get('store_php')) if None is not cl_store else (None, f'No Magento vendor/mage2pro store found under {project.as_posix()}')
		if None is not perr or None is cl_store:
			r: tuple[dict[str, Any] | None, list[str]] = (None, [perr or ''])
		else:
			cl_pkgs = self.__scan_mage2pro(cl_store)
			common = {k: ((ml_pkgs[k], ml_php),) if ml_pkgs[k] == cl_pkgs[k] else ((ml_pkgs[k], ml_php), (cl_pkgs[k], cl_php)) for k in sorted(set(cl_pkgs) & set(ml_pkgs))}
			skipped = [{'package': k, 'reason': 'not_in_m_latest'} for k in sorted(set(cl_pkgs) - set(ml_pkgs))]
			r = self.__select_entries('client_intersection', common, skipped, req_pkgs)
		return r
	# 2026-12-27
	# "Implement Mage2ProWorkspaceSynchronizer CLI facade":
	# https://github.com/dmitry-ai/harness/issues/1101
	# @used-by :meth:`Mage2ProWorkspaceSynchronizer.__route_project()`
	def __route_ml_or_standalone(self, project: Path, sa_name: str, ml_ctx: tuple[Path, Path, dict[str, Path]], req_pkgs: list[str]) -> tuple[dict[str, Any] | None, list[str]]:
		ml_root, ml_store, ml_pkgs = ml_ctx
		ml_php, err = self.__detect_store_php(ml_store, ml_root, self.__opts.get('store_php'))
		if None is not err:
			r: tuple[dict[str, Any] | None, list[str]] = (None, [err])
		elif project.is_relative_to(ml_root) or project == ml_store:
			r = self.__select_entries('m_latest', {k: ((p, ml_php),) for k, p in ml_pkgs.items()}, (), req_pkgs)
		else:
			pair = ((project, ml_php),) if sa_name not in ml_pkgs or ml_pkgs[sa_name] == project else ((project, ml_php), (ml_pkgs[sa_name], ml_php))
			r = self.__select_entries('standalone', {sa_name: pair}, (), req_pkgs)
		return r
	# 2026-12-27
	# "Implement Mage2ProWorkspaceSynchronizer CLI facade":
	# https://github.com/dmitry-ai/harness/issues/1101
	# @used-by :meth:`Mage2ProWorkspaceSynchronizer.__plan_targets()`
	def __route_project(self, project: Path, ml_pair: tuple[Path, Path], req_pkgs: list[str]) -> tuple[dict[str, Any] | None, list[str]]:
		ml_root, ml_store = ml_pair
		ml_pkgs, enc_store = (self.__scan_mage2pro(ml_store), self.__find_enclosing_store(project))
		sa_name = str((ComposerModuleLocator.read_manifest(project) or {}).get('name') or '').strip().lower() if (project / '.git').exists() else ''
		if sa_name.startswith('mage2pro/') and None is not enc_store:
			r = self.__route_vendored_pkg(project, sa_name, (enc_store, ml_root, ml_store, ml_pkgs), req_pkgs)
		elif project.is_relative_to(ml_root) or project == ml_store or sa_name.startswith('mage2pro/'):
			r = self.__route_ml_or_standalone(project, sa_name, (ml_root, ml_store, ml_pkgs), req_pkgs)
		else:
			ml_php, err = self.__detect_store_php(ml_store, ml_root, None)
			r = (None, [err]) if None is not err else self.__route_client(project, ml_pkgs, ml_php, req_pkgs)
		return r
	# 2026-12-27
	# "Implement Mage2ProWorkspaceSynchronizer CLI facade":
	# https://github.com/dmitry-ai/harness/issues/1101
	# @used-by :meth:`Mage2ProWorkspaceSynchronizer.__route_project()`
	def __route_vendored_pkg(self, project: Path, pkg: str, ctx: tuple[Path, Path, Path, dict[str, Path]], req_pkgs: list[str]) -> tuple[dict[str, Any] | None, list[str]]:
		enc_store, ml_root, ml_store, ml_pkgs = ctx
		scoped = req_pkgs or [pkg]
		if enc_store == ml_store:
			ml_php, err = self.__detect_store_php(ml_store, ml_root, self.__opts.get('store_php'))
			r = (None, [err]) if None is not err else self.__select_entries('m_latest', {pkg: ((project, ml_php),)}, (), scoped)
		else:
			ml_php, err = self.__detect_store_php(ml_store, ml_root, None)
			r = (None, [err]) if None is not err else self.__route_client(enc_store, ml_pkgs, ml_php, scoped)
		return r
	# 2026-12-27
	# "Implement Mage2ProWorkspaceSynchronizer CLI facade":
	# https://github.com/dmitry-ai/harness/issues/1101
	# @used-by :meth:`Mage2ProWorkspaceSynchronizer.sync()`
	def __run_entries(self, plan: dict[str, Any], cfg: tuple[bool, bool, float]) -> dict[str, Any]:
		dry_run, _fetch, timeout = cfg
		pkg_rows, all_errs, code = ([], [], 0)
		try:
			for pkg, repos in plan['entries']:
				row, perrs = self.__sync_package(pkg, repos, cfg)
				pkg_rows.append(row)
				all_errs.extend(perrs)
		except (subprocess.TimeoutExpired, TimeoutError) as exc:
			all_errs.append(f'Git synchronization timed out after {timeout:.1f}s: {exc}')
			code = 124
		except OSError as exc:
			all_errs.append(f'Failed to run git: {exc}')
			code = 2
		updated = sum((1 for row in pkg_rows for rp in row['repos'] if 'updated' == rp['action']))
		valid = not all_errs
		return {'dry_run': dry_run, 'errors': all_errs, 'exit_code': code if 0 != code else (0 if valid else 2), 'mode': plan['mode'], 'packages': pkg_rows, 'skipped': plan['skipped'], 'updated_count': updated, 'valid': valid}
	# 2026-12-27
	# "Implement Mage2ProWorkspaceSynchronizer CLI facade":
	# https://github.com/dmitry-ai/harness/issues/1101
	# @used-by :meth:`Mage2ProWorkspaceSynchronizer.__run_entries()`
	def __sync_package(self, pkg: str, repos: Sequence[tuple[Path, tuple[int, int] | None]], cfg: tuple[bool, bool, float]) -> tuple[dict[str, Any], list[str]]:
		dry_run, fetch, timeout = cfg
		errs = self.__preflight_dirty(repos, timeout)
		if (not errs) and (not dry_run) and fetch:
			errs.extend(self.__fetch_tags(repos, timeout))
		tag, terr = (None, None) if errs else self.__highest_semver_tag(repos, timeout)
		if None is not terr:
			errs.append(terr)
		plans, perrs = self.__preflight_all(pkg, tag, repos, cfg) if (not errs) and None is not tag else ([], [])
		errs.extend(perrs)
		self.__finalize_package(plans, errs, dry_run, timeout)
		return ({'package': pkg, 'repos': [{'action': pl['action'], 'head_before': pl['head_before'], 'path': pl['repo'].as_posix(), 'tag_sha': pl['tag_sha']} for pl in plans], 'target_tag': tag or '', 'valid': not errs}, errs)
	# 2026-12-27
	# "Implement Mage2ProWorkspaceSynchronizer CLI facade":
	# https://github.com/dmitry-ai/harness/issues/1101
	# @used-by :meth:`Mage2ProWorkspaceSynchronizer.__preflight_repo()`
	def __verify_fast_forward(self, repo: Path, pkg: str, tag: str, info: tuple[str, str, tuple[int, int] | None, float]) -> str | None:
		head_sha, tag_sha, store_php, timeout = info
		anc = self.__git(repo, ('merge-base', '--is-ancestor', head_sha, tag_sha), timeout, ro=True)
		return f'Diverged or non-fast-forward history in {repo.as_posix()}: HEAD is not an ancestor of {tag}' if 0 != anc.returncode else self.__check_php_compat(repo, pkg, tag, (store_php, timeout))
	# 2026-12-27
	# "Implement Mage2ProWorkspaceSynchronizer CLI facade":
	# https://github.com/dmitry-ai/harness/issues/1101
	# @used-by :meth:`Mage2ProWorkspaceSynchronizer.exec_cli()`
	# @used-by tests/101–120/101.py::T101::t10
	# @used-by tests/101–120/101.py::T101::t2
	# @used-by tests/101–120/101.py::T101::t3
	# @used-by tests/101–120/101.py::T101::t4
	# @used-by tests/101–120/101.py::T101::t5
	# @used-by tests/101–120/101.py::T101::t6
	# @used-by tests/101–120/101.py::T101::t7
	# @used-by tests/101–120/101.py::T101::t8
	# @used-by tests/101–120/101.py::T101::t9
	def sync(self, project: Path | str, *, dry_run: bool=False, packages: Sequence[str]=(), timeout: float=DEFAULT_TIMEOUT) -> dict[str, Any]:
		proj = Path(project).resolve()
		plan, errs = self.__plan_targets(proj, packages) if proj.exists() else (None, [f'Project path not found: {proj.as_posix()}'])
		return self.__empty_result(errs, dry_run=dry_run) if errs or None is plan else self.__run_entries(plan, (dry_run, bool(self.__opts.get('fetch', True)), timeout))
	# 2026-12-27
	# "Implement Mage2ProWorkspaceSynchronizer CLI facade":
	# https://github.com/dmitry-ai/harness/issues/1101
	# @used-by :meth:`Mage2ProWorkspaceSynchronizer.__detect_store_php()`
	@staticmethod
	def __composer_php_parts(path: Path) -> tuple[str, str]:
		man = ComposerModuleLocator.read_manifest(path) or {}
		cfg = man.get('config') if isinstance(man.get('config'), dict) else {}
		plat = cfg.get('platform') if isinstance(cfg.get('platform'), dict) else {}
		req = man.get('require') if isinstance(man.get('require'), dict) else {}
		return (str(plat.get('php') or '').strip(), str(req.get('php') or '').strip())
	# 2026-12-27
	# "Implement Mage2ProWorkspaceSynchronizer CLI facade":
	# https://github.com/dmitry-ai/harness/issues/1101
	# @used-by :meth:`Mage2ProWorkspaceSynchronizer.__route_client()`
	# @used-by :meth:`Mage2ProWorkspaceSynchronizer.__route_ml_or_standalone()`
	# @used-by :meth:`Mage2ProWorkspaceSynchronizer.__route_project()`
	# @used-by :meth:`Mage2ProWorkspaceSynchronizer.__route_vendored_pkg()`
	@classmethod
	def __detect_store_php(cls, store_dir: Path, ws_root: Path, explicit: str | None) -> tuple[tuple[int, int] | None, str | None]:
		if None is not explicit and '' != str(explicit).strip():
			parsed = PhpTestAnalyzer.parse_min_php(str(explicit).strip(), '')
			r: tuple[tuple[int, int] | None, str | None] = (parsed, None) if None is not parsed else (None, f'Invalid --store-php baseline: {explicit!r}')
		else:
			plat, req = cls.__composer_php_parts(store_dir)
			idea = cls.__idea_php_level(store_dir if store_dir.is_relative_to(ws_root) else ws_root)
			if plat or idea:
				r = (PhpTestAnalyzer.parse_min_php(plat or idea, ''), None)
			else:
				raw_req = req or cls.__composer_php_parts(store_dir / 'vendor/magento/product-community-edition')[1]
				r = (cls.__max_php_branch(raw_req), None)
		return r
	# 2026-12-27
	# "Implement Mage2ProWorkspaceSynchronizer CLI facade":
	# https://github.com/dmitry-ai/harness/issues/1101
	# @used-by :meth:`Mage2ProWorkspaceSynchronizer.sync()`
	@staticmethod
	def __empty_result(errors: list[str], *, exit_code: int=2, mode: str='', dry_run: bool=False) -> dict[str, Any]:
		return {'dry_run': dry_run, 'errors': list(errors), 'exit_code': exit_code, 'mode': mode, 'packages': [], 'skipped': [], 'updated_count': 0, 'valid': False}
	# 2026-12-27
	# "Implement Mage2ProWorkspaceSynchronizer CLI facade":
	# https://github.com/dmitry-ai/harness/issues/1101
	# @used-by :meth:`Mage2ProWorkspaceSynchronizer.__route_project()`
	@staticmethod
	def __find_enclosing_store(path: Path) -> Path | None:
		return next((p.resolve() for p in path.parents if (p / 'vendor/mage2pro').is_dir() and path.is_relative_to(p / 'vendor/mage2pro')), None)
	# 2026-12-27
	# "Implement Mage2ProWorkspaceSynchronizer CLI facade":
	# https://github.com/dmitry-ai/harness/issues/1101
	# @used-by :meth:`Mage2ProWorkspaceSynchronizer.__detect_store_php()`
	@staticmethod
	def __idea_php_level(start: Path) -> str:
		pctx = next((c for d in (start, *start.parents) if (d / '.idea').is_dir() and any((d / '.idea').glob('*--*/.idea/php.xml')) and (c := ProjectDetector.detect_context(d)).existing_instances), None)
		php_xml = (pctx.existing_instances[0] / '.idea/php.xml') if None is not pctx else None
		try:
			root = ET.parse(php_xml).getroot() if None is not php_xml and php_xml.is_file() else None
		except (ET.ParseError, OSError):
			root = None
		return '' if None is root else next((str(el.attrib.get('php_language_level') or '').strip() for el in root.findall('.//component') if 'PhpProjectSharedConfiguration' == el.attrib.get('name') and el.attrib.get('php_language_level')), '')
	# 2026-12-27
	# "Implement Mage2ProWorkspaceSynchronizer CLI facade":
	# https://github.com/dmitry-ai/harness/issues/1101
	# @used-by :meth:`Mage2ProWorkspaceSynchronizer.__detect_store_php()`
	@classmethod
	def __max_php_branch(cls, raw_req: str) -> tuple[int, int] | None:
		hits = [(int(m.group(1)), int(m.group(2))) for m in cls.__PHP_VER_RE.finditer(cls.__PHP_LT_RE.sub('', raw_req or ''))]
		return max(hits) if hits else None
	# 2026-12-27
	# "Implement Mage2ProWorkspaceSynchronizer CLI facade":
	# https://github.com/dmitry-ai/harness/issues/1101
	# @used-by :meth:`Mage2ProWorkspaceSynchronizer.__plan_targets()`
	# @used-by :meth:`Mage2ProWorkspaceSynchronizer.__route_client()`
	@staticmethod
	def __resolve_store_dir(root: Path) -> Path | None:
		r: Path | None = root if (root / 'vendor/mage2pro').is_dir() else None
		if None is r:
			pctx = ProjectDetector.detect_context(root)
			inst = pctx.existing_instances[0] if pctx.existing_instances else None
			try:
				cand = PropertiesResolver.expand_url('file://$df.m$', IdeaModels.MacroDirs(base_dir=pctx.root, project_dir=inst, props_dir=pctx.root / '.idea'), pctx.idea_macros) if None is not inst and 'df.m' in pctx.idea_macros else (pctx.website_roots[0] if pctx.website_roots else None)
			except (OSError, ValueError):
				cand = None
			r = cand.resolve() if None is not cand and (cand / 'vendor/mage2pro').is_dir() else None
		return r
	# 2026-12-27
	# "Implement Mage2ProWorkspaceSynchronizer CLI facade":
	# https://github.com/dmitry-ai/harness/issues/1101
	# @used-by :meth:`Mage2ProWorkspaceSynchronizer.__route_client()`
	# @used-by :meth:`Mage2ProWorkspaceSynchronizer.__route_project()`
	@staticmethod
	def __scan_mage2pro(store_dir: Path) -> dict[str, Path]:
		base = store_dir / 'vendor/mage2pro'
		out: dict[str, Path] = {}
		for child in sorted(base.iterdir(), key=lambda p: p.name.lower()) if base.is_dir() else ():
			if child.is_dir() and (child / '.git').exists():
				pkg = str((ComposerModuleLocator.read_manifest(child) or {}).get('name') or f'mage2pro/{child.name}').strip().lower()
				out[pkg] = child.resolve()
		return out
	# 2026-12-27
	# "Implement Mage2ProWorkspaceSynchronizer CLI facade":
	# https://github.com/dmitry-ai/harness/issues/1101
	# @used-by :meth:`Mage2ProWorkspaceSynchronizer.__route_client()`
	# @used-by :meth:`Mage2ProWorkspaceSynchronizer.__route_ml_or_standalone()`
	# @used-by :meth:`Mage2ProWorkspaceSynchronizer.__route_vendored_pkg()`
	@staticmethod
	def __select_entries(mode: str, available: dict[str, tuple[tuple[Path, tuple[int, int] | None], ...]], skipped: Sequence[dict[str, str]], req_pkgs: list[str]) -> tuple[dict[str, Any] | None, list[str]]:
		missing = [p for p in req_pkgs if p not in available]
		return (None, [f"Requested package not in active intersection ({mode}): {', '.join(missing)}"]) if missing else ({'entries': [(k, available[k]) for k in (list(req_pkgs) if req_pkgs else sorted(available))], 'mode': mode, 'skipped': list(skipped)}, [])
	# 2026-12-27
	# "Implement Mage2ProWorkspaceSynchronizer CLI facade":
	# https://github.com/dmitry-ai/harness/issues/1101
	# @used-by :func:`Df.Harness.lib.cli_registry_handlers.dfh_exec_magento_sync_mage2pro()`
	@classmethod
	def exec_cli(cls, args: Any) -> dict[str, Any]:
		opts = {'fetch': not bool(getattr(args, 'no_fetch', False)), 'm_latest_root': getattr(args, 'm_latest', None), 'store_php': getattr(args, 'store_php', None)}
		return cls(opts=opts).sync(args.project, dry_run=bool(getattr(args, 'dry_run', False)), packages=tuple(getattr(args, 'package', None) or ()), timeout=float(getattr(args, 'timeout', cls.DEFAULT_TIMEOUT)))
	# 2026-12-27
	# "Implement Mage2ProWorkspaceSynchronizer CLI facade":
	# https://github.com/dmitry-ai/harness/issues/1101
	# @used-by :func:`Df.Harness.lib.cli_registry_handlers.dfh_format_magento_sync_mage2pro()`
	# @used-by tests/101–120/101.py::T101::t8
	@staticmethod
	def format_text(res: dict[str, Any], _args: Any=None) -> str:
		lines = [f"magento-sync-mage2pro: {'PASS' if res.get('valid') else 'FAIL'} (mode={res.get('mode') or 'unknown'}, packages={len(res.get('packages') or ())}, updated={res.get('updated_count', 0)}, dry_run={bool(res.get('dry_run'))})"]
		lines.extend((f"  {p['package']} -> {p['target_tag']} ({'OK' if p['valid'] else 'ERR'})" for p in res.get('packages') or ()))
		lines.extend((f'  ERROR: {e}' for e in res.get('errors') or ()))
		return '\n'.join(lines) + '\n'