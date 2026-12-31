# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any
from urllib.parse import quote
from Df.Apps.Magento.Common.ComposerModuleLocator import ComposerModuleLocator
# 2026-12-30 "Enforce single-digit minor and patch Composer release versions by default":
# https://github.com/dmitry-ai/harness/issues/1316
from Df.Apps.Magento.Common.ComposerVersionPolicy import ComposerVersionPolicy
# 2026-12-31
# "Enforce Magento PHPStan and IDEA receipts across release and close gates":
# https://github.com/dmitry-ai/harness/issues/1453
from Df.Apps.Magento.Verify.MagentoReleaseVerificationPolicy import MagentoReleaseVerificationPolicy
from Df.Harness.Issue.EvidenceWorkspace import EvidenceWorkspace
from Df.Harness.lib.worktree import dfh_git_config_file
import configparser
import json
import os
import subprocess
_NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
class ModuleReleaseSpecification:
	__release_lookup_fn: Callable[[str, str], dict[str, Any] | None] | None = None
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`Df.Apps.Magento.Cli.MagentoCliAdapter.MagentoCliAdapter.exec_module_release_check()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.PayloadProvenanceValidator.PayloadProvenanceValidator.__init__()`
	# @used-by :meth:`ModuleReleaseSpecification.validate_github_release()`
	# @used-by tests/161–180/166.py::T166::_make_release_env
	# @used-by tests/1–20/12.py::T12::t10
	# @used-by tests/1–20/12.py::T12::t11
	# @used-by tests/1–20/12.py::T12::t7
	def __init__(self, *, release_lookup_fn: Callable[[str, str], dict[str, Any] | None] | None=None, remote_tags_fn: Callable[[Path], dict[str, str]] | None=None) -> None:
		self.__instance_release_lookup = release_lookup_fn
		self.__remote_tags_fn = remote_tags_fn
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`ModuleReleaseSpecification.evaluate_repo()`
	def __evaluate_git_state(self, resolved: Path, version: str, parsed: tuple[int, int, int, int, str] | None, errors: list[str]) -> dict[str, Any]:
		clean = self.__is_working_tree_clean(resolved)
		if not clean:
			errors.append(f'Working tree in {resolved} has uncommitted changes')
		head_sha = self.__read_head_sha(resolved)
		local_tags = self.__read_local_tag_shas(resolved)
		head_tags = sorted((t for t, sha in local_tags.items() if sha == head_sha))
		expected_tag, head_tagged = (version, bool(version and version in head_tags))
		if version and (not head_tagged):
			errors.append(f'HEAD {head_sha[:12]} in {resolved} lacks Git semver tag matching composer.json version {version}')
		prev = self.__max_ancestor_semver(local_tags, self.__read_ancestor_commits(resolved), head_sha)
		bumped = None is parsed or None is prev or parsed > prev[0]
		if not bumped and None is not prev:
			errors.append(f'composer.json version {version} in {resolved} is not bumped above prior release tag {prev[1]}')
		rem_cfg, branch_pushed, tag_pushed = self.__check_remote_state(resolved, head_sha, expected_tag, head_tagged, self.__remote_tags_fn, errors)
		return {'branch_pushed': branch_pushed, 'bumped': bumped, 'clean': clean, 'expected_tag': expected_tag, 'head_sha': head_sha, 'head_tagged': head_tagged, 'head_tags': head_tags, 'prev_tag': prev[1] if None is not prev else None, 'rem_cfg': rem_cfg, 'tag_pushed': tag_pushed}
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by tests/161–180/166.py::T166::t5
	# @used-by tests/1–20/12.py::T12::t10
	# @used-by tests/1–20/12.py::T12::t11
	def audit_turn_repo(self, repo: Path, rel_paths: Sequence[str], *, offline: bool=False, check_version_digits: bool=True) -> list[str]:
		if not self.is_magento_composer_module(repo) or not any((self.is_programming_path(p) for p in rel_paths)):
			r: list[str] = []
		else:
			# 2026-12-30 "Enforce single-digit minor and patch Composer release versions by default":
			# https://github.com/dmitry-ai/harness/issues/1316
			err = self.verify_release_error(repo, offline=offline, check_version_digits=check_version_digits)
			r = [err] if None is not err else []
		return r
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`ModuleReleaseSpecification.evaluate_target()`
	def discover_modules(self, target: Path, *, module_filters: Sequence[str]=()) -> list[Path]:
		return ComposerModuleLocator.discover(target, module_filters=module_filters)
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`Df.Apps.Magento.Deploy.PayloadProvenanceValidator.PayloadProvenanceValidator.validate_workspace()`
	# @used-by :meth:`ModuleReleaseSpecification.evaluate_target()`
	# @used-by :meth:`ModuleReleaseSpecification.validate_github_release()`
	# @used-by :meth:`ModuleReleaseSpecification.verify_release_error()`
	# @used-by tests/161–180/166.py::T166::_eval_mock_repo
	# @used-by tests/161–180/166.py::T166::t11
	# @used-by tests/1–20/12.py::T12::t7
	def evaluate_repo(self, repo: Path, *, offline: bool=False, check_version_digits: bool | None=None) -> dict[str, Any]:
		resolved, errors, warnings = (Path(repo).resolve(), [], [])
		pkg_name, version, parsed = self.__validate_descriptor(resolved, errors)
		git_st = self.__evaluate_git_state(resolved, version, parsed, errors)
		slug = EvidenceWorkspace.origin_repo_slug(resolved)
		lookup_fn = self.__instance_release_lookup if None is not self.__instance_release_lookup else type(self).__release_lookup_fn
		gh_ok, gh_err = self.__check_github_release(slug, git_st['expected_tag'], version, git_st['rem_cfg'], lookup_fn=lookup_fn, offline=offline)
		if False is gh_ok and None is not gh_err:
			errors.append(gh_err)
		# 2026-12-30 "Enforce single-digit minor and patch Composer release versions by default":
		# https://github.com/dmitry-ai/harness/issues/1316
		digits_err = ComposerVersionPolicy.violation_message(version, prev_version=git_st['prev_tag'], repo_label=pkg_name or resolved.as_posix()) if None is not parsed else None
		if None is not digits_err:
			(errors if True is check_version_digits or (None is check_version_digits and bool(errors)) else warnings).append(digits_err)
		return {'branch_pushed': git_st['branch_pushed'], 'errors': errors, 'expected_tag': git_st['expected_tag'], 'github_release_verified': gh_ok, 'head_sha': git_st['head_sha'], 'head_tagged': git_st['head_tagged'], 'head_tags': git_st['head_tags'], 'name': pkg_name, 'previous_release_tag': git_st['prev_tag'], 'released': not errors, 'repo': resolved.as_posix(), 'slug': slug, 'tag_pushed': git_st['tag_pushed'], 'version': version, 'version_bumped': git_st['bumped'], 'version_digits_valid': None is digits_err, 'version_valid': None is not parsed, 'warnings': warnings, 'working_tree_clean': git_st['clean']}
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`Df.Apps.Magento.Cli.MagentoCliAdapter.MagentoCliAdapter.exec_module_release_check()`
	# @used-by tests/1–20/12.py::T12::t10
	def evaluate_target(self, target: Path, *, module_filters: Sequence[str]=(), offline: bool=False) -> dict[str, Any]:
		t_res = Path(target).resolve()
		modules = self.discover_modules(t_res, module_filters=module_filters)
		results = [self.evaluate_repo(m, offline=offline) for m in modules]
		errors = [f"[{r['name'] or r['repo']}] {e}" for r in results for e in r['errors']]
		warnings: list[str] = []
		if module_filters and (not modules):
			errors.append(f'No Git-tracked Composer magento2-module repositories matched filters {list(module_filters)} under {t_res}')
		elif not modules:
			warnings.append(f'No Git-tracked Composer magento2-module repositories found under {t_res}')
		rel_cnt = sum((1 for r in results if r['released']))
		return {'errors': errors, 'module_count': len(results), 'modules': results, 'released_count': rel_cnt, 'target': t_res.as_posix(), 'unreleased_count': len(results) - rel_cnt, 'valid': not errors, 'warnings': warnings}
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`ModuleReleaseSpecification.audit_turn_repo()`
	def verify_release_error(self, repo: Path, *, offline: bool=False, check_version_digits: bool=True) -> str | None:
		# 2026-12-30 "Enforce single-digit minor and patch Composer release versions by default":
		# https://github.com/dmitry-ai/harness/issues/1316
		res = self.evaluate_repo(repo, offline=offline, check_version_digits=check_version_digits)
		if res['released']:
			r: str | None = None
		else:
			name, prev, errs, repo_str = (res['name'] or str(repo), res['previous_release_tag'] or '0.0.0', '; '.join(res['errors']), res['repo'])
			cli_path = (Path(__file__).resolve().parents[4] / 'harness.py').as_posix()
			is_edit = any((e.startswith('GitHub Release ') and 'does not exist' not in e and 'lookup failed' not in e for e in res['errors']))
			r = f'EXEC-5 violation: Composer Magento module {name} has invalid release metadata ({errs}). Run python "{cli_path}" github-release edit --repo-root "{repo_str}".' if is_edit else f'EXEC-5 violation: Composer Magento module {name} requires a new semantic release before completion ({errs}). Bump "version" in composer.json above {prev}, commit and push to origin, tag <X.Y.Z>, push refs/tags/<X.Y.Z>, and run python "{cli_path}" github-release create --repo-root "{repo_str}".'
		return r
	# 2026-12-30 "Enforce single-digit minor and patch Composer release versions by default":
	# https://github.com/dmitry-ai/harness/issues/1316
	# @used-by :meth:`ModuleReleaseSpecification.validate_github_release()`
	@staticmethod
	def __check_create_tag_digits(resolved: Path, eff_tag: str) -> None:
		manifest = ComposerModuleLocator.read_manifest(resolved)
		if ComposerVersionPolicy.is_governed_manifest(manifest, require_version=False):
			man_ver = str((manifest or {}).get('version') or '').strip()
			prev_hint = man_ver if man_ver and man_ver.lstrip('vV') != eff_tag.lstrip('vV') else None
			label = str((manifest or {}).get('name') or resolved.as_posix()).strip()
			if None is not (d_err := ComposerVersionPolicy.violation_message(eff_tag, prev_version=prev_hint, repo_label=label, allow_v=True)):
				raise RuntimeError(f'Composer package {resolved} failed release policy: {d_err}')
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`ModuleReleaseSpecification.evaluate_repo()`
	@classmethod
	def __check_github_release(cls, slug: str | None, tag: str, version: str, remote_cfg: dict[str, str], *, lookup_fn: Callable[[str, str], dict[str, Any] | None] | None, offline: bool) -> tuple[bool | None, str | None]:
		if not slug or offline or (None is lookup_fn and remote_cfg['local_bare']):
			r: tuple[bool | None, str | None] = (None, None)
		else:
			fn = lookup_fn if None is not lookup_fn else cls.__gh_release_lookup
			try:
				rel = fn(slug, tag)
			except RuntimeError as exc:
				r = (False, f'GitHub release lookup failed for {slug} tag {tag}: {exc}')
			else:
				meta_err = cls.release_metadata_error(rel, version)
				r = (True, None) if None is meta_err else (False, f'{meta_err} on https://github.com/{slug}/releases')
		return r
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`ModuleReleaseSpecification.__evaluate_git_state()`
	@classmethod
	def __check_remote_state(cls, resolved: Path, head_sha: str, expected_tag: str, head_tagged: bool, remote_tags_fn: Callable[[Path], dict[str, str]] | None, errors: list[str]) -> tuple[dict[str, str], bool, bool]:
		rem_cfg = cls.__read_origin_config(resolved)
		branch_pushed = cls.__has_upstream_pushed(resolved, head_sha, bool(rem_cfg['target']))
		if not branch_pushed:
			errors.append(f'Commit {head_sha[:12]} in {resolved} is not pushed to upstream branch')
		rem_tags, rem_ok = cls.__read_remote_tag_shas(resolved, rem_cfg, remote_tags_fn)
		tag_pushed = not rem_cfg['target'] or (rem_ok and head_tagged and rem_tags.get(expected_tag) == head_sha)
		if rem_cfg['target'] and (not tag_pushed):
			errors.append(f'Release tag {expected_tag} on {head_sha[:12]} is not pushed to origin')
		return (rem_cfg, branch_pushed, tag_pushed)
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`ModuleReleaseSpecification.__check_github_release()`
	@staticmethod
	def __gh_release_lookup(slug: str, tag: str) -> dict[str, Any] | None:
		env = {**os.environ, 'GIT_TERMINAL_PROMPT': '0'}
		proc = subprocess.run(['gh', 'api', f'repos/{slug}/releases/tags/' + quote(tag, safe='')], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', errors='replace', env=env, check=False, timeout=20, creationflags=_NO_WINDOW)
		if 0 == proc.returncode:
			try:
				data = json.loads(proc.stdout)
				r: dict[str, Any] | None = data if isinstance(data, dict) else None
			except ValueError:
				r = None
		else:
			detail = (proc.stderr or proc.stdout or '').strip()
			if '404' in detail or 'not found' in detail.lower():
				r = None
			else:
				raise RuntimeError(detail or f'gh api exited with status {proc.returncode}')
		return r
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`ModuleReleaseSpecification.__has_upstream_pushed()`
	# @used-by :meth:`ModuleReleaseSpecification.__is_working_tree_clean()`
	# @used-by :meth:`ModuleReleaseSpecification.__read_ancestor_commits()`
	# @used-by :meth:`ModuleReleaseSpecification.__read_head_sha()`
	# @used-by :meth:`ModuleReleaseSpecification.__read_local_tag_shas()`
	# @used-by :meth:`ModuleReleaseSpecification.__read_remote_tag_shas()`
	# @used-by :meth:`ModuleReleaseSpecification.commit_touches_programming()`
	@staticmethod
	def __git_read(repo: Path, *args: str, timeout: int=20) -> subprocess.CompletedProcess[str]:
		env = {**os.environ, 'GIT_OPTIONAL_LOCKS': '0', 'GIT_TERMINAL_PROMPT': '0'}
		return subprocess.run(['git', '--no-optional-locks', '-C', str(repo), *args], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', errors='replace', env=env, check=False, timeout=timeout, creationflags=_NO_WINDOW)
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`ModuleReleaseSpecification.__check_remote_state()`
	@classmethod
	def __has_upstream_pushed(cls, repo: Path, head_sha: str, has_origin: bool) -> bool:
		if not head_sha or (not has_origin):
			r = True
		elif 0 != cls.__git_read(repo, 'rev-parse', '--abbrev-ref', '--symbolic-full-name', '@{u}').returncode:
			r = True
		else:
			r = 0 == cls.__git_read(repo, 'merge-base', '--is-ancestor', head_sha, '@{u}').returncode
		return r
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`ModuleReleaseSpecification.__evaluate_git_state()`
	@classmethod
	def __is_working_tree_clean(cls, repo: Path) -> bool:
		proc = cls.__git_read(repo, '-c', 'core.quotePath=false', 'status', '--porcelain')
		dirty = [ln[3:].strip() for ln in proc.stdout.splitlines() if 3 <= len(ln) and not ln[3:].strip().startswith(('\ua616/', '\ua66e/', '\ua616', '\ua66e'))] if 0 == proc.returncode else ['error']
		return 0 == proc.returncode and (not dirty)
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`ModuleReleaseSpecification.__evaluate_git_state()`
	@staticmethod
	def __max_ancestor_semver(tag_shas: dict[str, str], ancestors: set[str], head_sha: str) -> tuple[tuple[int, int, int, int, str], str] | None:
		best: tuple[tuple[int, int, int, int, str], str] | None = None
		for tag, sha in tag_shas.items():
			if sha != head_sha and sha in ancestors and None is not (parsed := ComposerModuleLocator.parse_semver(tag, allow_v=True)):
				if None is best or parsed > best[0]:
					best = (parsed, tag)
		return best
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`ModuleReleaseSpecification.__read_remote_tag_shas()`
	@staticmethod
	def __parse_ls_remote_tag_shas(raw: str) -> dict[str, str]:
		direct, peeled = ({}, {})
		for line in (raw or '').splitlines():
			parts = line.strip().split('\t', 1)
			if 2 == len(parts) and parts[1].startswith('refs/tags/'):
				ref = parts[1][len('refs/tags/'):]
				if ref.endswith('^{}'):
					peeled[ref[:-3]] = parts[0].strip()
				else:
					direct[ref] = parts[0].strip()
		return {name: peeled.get(name, sha) for name, sha in direct.items()}
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`ModuleReleaseSpecification.__evaluate_git_state()`
	@classmethod
	def __read_ancestor_commits(cls, repo: Path) -> set[str]:
		proc = cls.__git_read(repo, 'rev-list', 'HEAD')
		return {ln.strip() for ln in proc.stdout.splitlines() if ln.strip()} if 0 == proc.returncode else set()
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`ModuleReleaseSpecification.__evaluate_git_state()`
	@classmethod
	def __read_head_sha(cls, repo: Path) -> str:
		proc = cls.__git_read(repo, 'rev-parse', 'HEAD')
		return proc.stdout.strip() if 0 == proc.returncode else ''
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`ModuleReleaseSpecification.__evaluate_git_state()`
	# @used-by :meth:`ModuleReleaseSpecification.__read_remote_tag_shas()`
	@classmethod
	def __read_local_tag_shas(cls, repo: Path) -> dict[str, str]:
		proc = cls.__git_read(repo, 'for-each-ref', '--format=%(objectname)\t%(*objectname)\t%(refname:short)', 'refs/tags')
		out: dict[str, str] = {}
		if 0 == proc.returncode:
			for line in proc.stdout.splitlines():
				parts = line.split('\t')
				if 3 == len(parts) and parts[2].strip():
					target_sha = parts[1].strip() or parts[0].strip()
					if target_sha:
						out[parts[2].strip()] = target_sha
		return out
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`ModuleReleaseSpecification.__check_remote_state()`
	@staticmethod
	def __read_origin_config(repo: Path) -> dict[str, str]:
		cfg_file = dfh_git_config_file(repo)
		url, pushurl = ('', '')
		if None is not cfg_file and cfg_file.is_file():
			parser = configparser.RawConfigParser(strict=False)
			try:
				parser.read_string(cfg_file.read_text(encoding='utf-8', errors='replace'))
				sec = 'remote "origin"'
				if parser.has_section(sec):
					url = parser.get(sec, 'url', fallback='').strip()
					pushurl = parser.get(sec, 'pushurl', fallback='').strip()
			except (OSError, configparser.Error):
				pass
		target = pushurl or url
		return {'local_bare': target if target and Path(target).is_dir() else '', 'pushurl': pushurl, 'target': target, 'url': url}
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`ModuleReleaseSpecification.__check_remote_state()`
	@classmethod
	def __read_remote_tag_shas(cls, repo: Path, remote_cfg: dict[str, str], remote_tags_fn: Callable[[Path], dict[str, str]] | None) -> tuple[dict[str, str], bool]:
		if None is not remote_tags_fn:
			r: tuple[dict[str, str], bool] = (remote_tags_fn(repo), True)
		elif remote_cfg['local_bare']:
			r = (cls.__read_local_tag_shas(Path(remote_cfg['local_bare'])), True)
		elif not remote_cfg['target']:
			r = ({}, True)
		else:
			proc = cls.__git_read(repo, 'ls-remote', '--tags', 'origin')
			r = (cls.__parse_ls_remote_tag_shas(proc.stdout), True) if 0 == proc.returncode else ({}, False)
		return r
	# 2026-12-30 "Enforce single-digit minor and patch Composer release versions by default":
	# https://github.com/dmitry-ai/harness/issues/1316
	# @used-by :meth:`ModuleReleaseSpecification.validate_github_release()`
	@staticmethod
	def __should_check_version_digits(resolved: Path | None, proj_root: Any) -> bool:
		from Df.Harness.Aspect.StageAdapter import StageAdapter
		pol_root = Path(proj_root).resolve() if None is not proj_root else resolved
		pol = StageAdapter.resolve_live_policy(pol_root) if None is not pol_root else None
		return not StageAdapter.allows_aspect_for_turn(ComposerVersionPolicy.ASPECT_ID, 'any', policy=pol)
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`ModuleReleaseSpecification.evaluate_repo()`
	@staticmethod
	def __validate_descriptor(resolved: Path, errors: list[str]) -> tuple[str, str, tuple[int, int, int, int, str] | None]:
		manifest = ComposerModuleLocator.read_manifest(resolved)
		pkg_name, version = (str((manifest or {}).get('name') or '').strip(), str((manifest or {}).get('version') or '').strip())
		parsed = ComposerModuleLocator.parse_semver(version, allow_v=False)
		if None is manifest or 'magento2-module' != str(manifest.get('type') or '').strip().lower():
			errors.append(f'{resolved} is not a Composer magento2-module repository (missing composer.json with "type": "magento2-module")')
		elif None is parsed:
			errors.append(f'composer.json in {resolved} has missing or non-semver "version" ({version!r}); set semver X.Y.Z')
		return (pkg_name, version, parsed)
	# 2026-12-30 "Enforce single-digit minor and patch Composer release versions by default":
	# https://github.com/dmitry-ai/harness/issues/1316
	# @used-by :meth:`Df.Harness.Git.IssueCloseVerifier.IssueCloseVerifier.__run_magento_release_checks()`
	# @used-by :meth:`Df.Harness.Issue.TurnAuditor.TurnAuditor.__audit_magento_module_release()`
	@staticmethod
	def audit_composer_version_digits(repo: Path, *, rel_paths: Sequence[str] | None=None, commit_sha: str | None=None) -> str | None:
		return ComposerVersionPolicy.audit_repo_version_bump(repo, rel_paths=rel_paths, commit_sha=commit_sha)
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by tests/1–20/12.py::T12::t11
	@classmethod
	def bind_runtime_hooks(cls, *, release_lookup_fn: Callable[[str, str], dict[str, Any] | None] | None=None) -> None:
		cls.__release_lookup_fn = release_lookup_fn
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by tests/1–20/12.py::T12::t10
	@classmethod
	def commit_touches_programming(cls, repo: Path, commit_sha: str) -> bool:
		proc = cls.__git_read(Path(repo).resolve(), 'diff-tree', '--root', '--no-commit-id', '--name-only', '-r', commit_sha)
		return 0 == proc.returncode and any((cls.is_programming_path(ln.strip()) for ln in proc.stdout.splitlines() if ln.strip()))
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`Df.Apps.Magento.Cli.MagentoCliAdapter.MagentoCliAdapter.format_module_release_text()`
	# @used-by tests/1–20/12.py::T12::t10
	@staticmethod
	def format_text(res: dict[str, Any]) -> str:
		lines = [f"Magento Composer module release check ({res['target']}): valid={res['valid']} modules={res['module_count']} released={res['released_count']} unreleased={res['unreleased_count']}"]
		for mod in res.get('modules') or ():
			status = 'OK' if mod['released'] else 'FAIL'
			lines.append(f"- [{status}] {mod['name'] or mod['repo']} v{mod['version'] or '?'} ({mod['repo']})")
			lines.extend((f'  * {err}' for err in mod.get('errors') or ()))
		lines.extend((f'WARNING: {warn}' for warn in res.get('warnings') or ()))
		return '\n'.join(lines) + '\n'
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`ModuleReleaseSpecification.audit_turn_repo()`
	@staticmethod
	def is_magento_composer_module(repo: Path) -> bool:
		return ComposerModuleLocator.is_magento_composer_module(repo)
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`ModuleReleaseSpecification.audit_turn_repo()`
	# @used-by :meth:`ModuleReleaseSpecification.commit_touches_programming()`
	@staticmethod
	def is_programming_path(rel_path: str) -> bool:
		return ComposerModuleLocator.is_programming_path(rel_path)
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by tests/1–20/12.py::T12::t11
	@staticmethod
	def read_composer_manifest(repo: Path) -> dict[str, Any] | None:
		return ComposerModuleLocator.read_manifest(repo)
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`ModuleReleaseSpecification.__check_github_release()`
	# @used-by :meth:`ModuleReleaseSpecification.validate_github_release()`
	# @used-by tests/1–20/12.py::T12::t7
	@classmethod
	def release_metadata_error(cls, rel: dict[str, Any] | None, version: str) -> str | None:
		if not isinstance(rel, dict):
			r: str | None = f'GitHub Release {version} does not exist'
		elif False is not rel.get('draft'):
			r = f'GitHub Release {version} has invalid draft flag'
		elif False is not rel.get('prerelease'):
			r = f'GitHub Release {version} has invalid prerelease flag'
		elif version != rel.get('tag_name'):
			r = f'GitHub Release tag_name does not match {version!r}'
		elif '' != rel.get('name'):
			r = f'GitHub Release {version} has invalid name (expected empty string)'
		elif '' != rel.get('body'):
			r = f'GitHub Release {version} has invalid body (expected empty string)'
		else:
			r = None
		return r
	# 2026-12-30 "Enforce single-digit minor and patch Composer release versions by default":
	# https://github.com/dmitry-ai/harness/issues/1316
	# @used-by :meth:`Df.Harness.Git.GitHubReleaseService.GitHubReleaseService.__validate_magento_policy()`
	# @used-by tests/201–220/201.py::T201::t3
	@classmethod
	def validate_github_release(cls, resolved: Path | None, eff_tag: str, payload: dict[str, Any], *, opts: dict[str, Any]) -> None:
		is_mag, req_bump = (bool(opts.get('is_magento')), bool(opts.get('require_bump')))
		is_create = bool(opts.get('is_create', req_bump))
		chk_digits = cls.__should_check_version_digits(resolved, opts.get('project_root'))
		if is_mag:
			if None is not (meta_err := cls.release_metadata_error(payload, eff_tag)):
				raise ValueError(meta_err)
			if req_bump and None is not resolved:
				st = cls().evaluate_repo(resolved, offline=True, check_version_digits=chk_digits)
				if (not st['version_valid']) or (not st['version_bumped']) or (not st['branch_pushed']) or (chk_digits and (not st['version_digits_valid'])):
					raise RuntimeError(f"Magento module {resolved} failed release policy: {'; '.join(st['errors'])}")
			# 2026-12-31
			# "Enforce Magento PHPStan and IDEA receipts across release and close gates":
			# https://github.com/dmitry-ai/harness/issues/1453
			if is_create and None is not resolved and MagentoReleaseVerificationPolicy.should_check_receipts(resolved, opts.get('project_root')) and None is not (r_err := MagentoReleaseVerificationPolicy.audit_verification_receipts(resolved, project_root=opts.get('project_root'))):
				raise RuntimeError(f'Magento module {resolved} failed verification receipt policy: {r_err}')
		if is_create and chk_digits and None is not resolved:
			cls.__check_create_tag_digits(resolved, eff_tag)