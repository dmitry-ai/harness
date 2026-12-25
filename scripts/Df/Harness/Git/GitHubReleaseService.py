# 2026-12-17 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# "Encapsulate GitHub release publishing and block unsafe PowerShell 5.1 release calls":
# https://github.com/dmitry-ai/harness/issues/777
from __future__ import annotations
from collections.abc import Callable
from pathlib import Path
from typing import Any
from urllib.parse import quote
from Df.Harness.Git.MagentoModuleReleaseSpecification import MagentoModuleReleaseSpecification
from Df.Harness.Issue.EvidenceWorkspace import EvidenceWorkspace
from Df.Harness.Issue.SessionDetector import SessionDetector
from Df.Harness.lib.cli_input import dfh_consume_unchanged_files, dfh_verify_scratch_input_path
from Df.Harness.lib.worktree import dfh_git_config_file
from agent_tools.storage import replace_bytes
import configparser
import json
import os
import re
import shutil
import subprocess
_NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
_SAFE_TAG_RE = re.compile(r'[^A-Za-z0-9._-]+')
_SLUG_RE = re.compile(r'^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$')
class GitHubReleaseService:
	# @used-by :meth:`GitHubReleaseService.execute_cli()`
	# @used-by :meth:`test_github_release_service.GitHubReleaseServiceTests.test_01_create_verifies_tag_sends_utf8_json_and_persists_evidence()`
	# @used-by :meth:`test_github_release_service.GitHubReleaseServiceTests.test_02_create_rejects_dirty_tree_or_remote_tag_sha_mismatch()`
	# @used-by :meth:`test_github_release_service.GitHubReleaseServiceTests.test_03_edit_and_readback_mismatch_failure()`
	# @used-by :meth:`test_github_release_service.GitHubReleaseServiceTests.test_08_non_magento_override_draft_encoding_and_evidence_raw()`
	# @used-by :meth:`test_github_release_service.GitHubReleaseServiceTests.test_11_allowlist_upwork_entrypoint_var_path_and_intent_precision()`
	def __init__(self, *, gh_runner: Callable[..., Any] | None=None) -> None:
		self.__gh_runner = gh_runner
	# @used-by :meth:`GitHubReleaseService.__fetch_release_by_id()`
	# @used-by :meth:`GitHubReleaseService.__find_release_for_edit()`
	# @used-by :meth:`GitHubReleaseService.__find_release_paginated()`
	def __fetch_json(self, endpoint: str, label: str) -> tuple[int, Any, str]:
		proc = self.__run_gh(['api', endpoint])
		if 0 != proc.returncode:
			detail = (proc.stderr or proc.stdout or '').strip()
			r: tuple[int, Any, str] = (int(proc.returncode), None, detail)
		else:
			try:
				r = (0, json.loads(proc.stdout), '')
			except ValueError as exc:
				raise RuntimeError(f'GitHub release read returned invalid JSON for {label}') from exc
		return r
	# @used-by :meth:`GitHubReleaseService.create()`
	# @used-by :meth:`GitHubReleaseService.edit()`
	def __fetch_release_by_id(self, slug: str, rid: int) -> dict[str, Any]:
		rc, data, detail = self.__fetch_json(f'repos/{slug}/releases/{rid}', f'{slug} release {rid}')
		if 0 != rc:
			raise RuntimeError(f'GitHub release read failed for {slug} release {rid}: {detail}')
		if not isinstance(data, dict):
			raise RuntimeError(f'GitHub release read returned invalid payload for {slug} release {rid}')
		return data
	# @used-by :meth:`GitHubReleaseService.edit()`
	def __find_release_for_edit(self, slug: str, tag: str) -> dict[str, Any]:
		q_tag = quote(tag, safe='')
		rc, data, detail = self.__fetch_json(f'repos/{slug}/releases/tags/{q_tag}', f'{slug} tag {tag}')
		if 0 == rc and isinstance(data, dict):
			r: dict[str, Any] = data
		elif '404' in detail or 'not found' in detail.lower():
			r = self.__find_release_paginated(slug, tag, detail)
		else:
			raise RuntimeError(f'GitHub release read failed for {slug} tag {tag}: {detail}')
		return r
	# @used-by :meth:`GitHubReleaseService.__find_release_for_edit()`
	def __find_release_paginated(self, slug: str, tag: str, detail: str) -> dict[str, Any]:
		found: dict[str, Any] | None = None
		last_err = detail
		for page in range(1, 21):
			l_rc, items, l_det = self.__fetch_json(f'repos/{slug}/releases?per_page=100&page={page}', f'{slug} releases page {page}')
			if 0 != l_rc or (not isinstance(items, list)):
				last_err = l_det or last_err
				break
			found = next((it for it in items if isinstance(it, dict) and tag == it.get('tag_name')), None)
			if None is not found or 100 > len(items):
				break
		if None is found:
			raise RuntimeError(f'GitHub release {slug} tag {tag} not found ({last_err})')
		return found
	# @used-by :meth:`GitHubReleaseService.__verify_repo_tag()`
	@staticmethod
	def __git_read(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
		env = {**os.environ, 'GIT_OPTIONAL_LOCKS': '0', 'GIT_TERMINAL_PROMPT': '0'}
		return subprocess.run(['git', '--no-optional-locks', '-C', str(repo), *args], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', errors='replace', env=env, check=False, timeout=20, creationflags=_NO_WINDOW)
	# @used-by :meth:`GitHubReleaseService.__resolve_target()`
	@staticmethod
	def __inspect_repo(resolved: Path, slug: str, eff_tag: str) -> tuple[str, str, bool]:
		origin_slug = str(EvidenceWorkspace.origin_repo_slug(resolved) or '').strip()
		if not slug:
			slug = origin_slug
		elif origin_slug and origin_slug.lower() != slug.lower():
			raise RuntimeError(f'Repository --repo {slug!r} does not match origin slug {origin_slug!r} in {resolved}')
		is_magento = MagentoModuleReleaseSpecification.is_magento_composer_module(resolved)
		if not eff_tag and is_magento:
			manifest = MagentoModuleReleaseSpecification.read_composer_manifest(resolved) or {}
			eff_tag = str(manifest.get('version') or '').strip()
		return (slug, eff_tag, is_magento)
	# @used-by :meth:`GitHubReleaseService.__verify_repo_tag()`
	@staticmethod
	def __parse_refs(raw: str, *, local: bool) -> dict[str, str]:
		direct, peeled = ({}, {})
		for line in (raw or '').splitlines():
			parts = line.split('\t') if local else line.strip().split('\t', 1)
			if local and 3 == len(parts) and parts[2].strip():
				direct[parts[2].strip()] = parts[1].strip() or parts[0].strip()
			elif (not local) and 2 == len(parts) and parts[1].startswith('refs/tags/'):
				ref = parts[1][len('refs/tags/'):]
				if ref.endswith('^{}'):
					peeled[ref[:-3]] = parts[0].strip()
				else:
					direct[ref] = parts[0].strip()
		return {name: peeled.get(name, sha) for name, sha in direct.items() if peeled.get(name, sha)}
	# @used-by :meth:`GitHubReleaseService.create()`
	# @used-by :meth:`GitHubReleaseService.edit()`
	@staticmethod
	def __persist_evidence(slug: str, tag: str, action: str, fetched: dict[str, Any], *, project_root: Path | None, repo_root: Path | None) -> str | None:
		_, cid = SessionDetector().detect()
		safe_repo = slug.replace('/', '__')
		safe_tag = _SAFE_TAG_RE.sub('_', tag).strip('_') or 'unknown'
		record = {'action': action, 'api_url': fetched.get('url'), 'body': fetched.get('body'), 'conversation_id': cid or None, 'draft': fetched.get('draft'), 'html_url': fetched.get('html_url'), 'id': fetched.get('id'), 'kind': 'release', 'name': fetched.get('name'), 'prerelease': fetched.get('prerelease'), 'published_at': fetched.get('published_at'), 'raw': fetched, 'repo': slug, 'tag_name': fetched.get('tag_name'), 'target_commitish': fetched.get('target_commitish'), 'turn_key': os.environ.get('HARNESS_TURN_KEY') or None, 'url': fetched.get('html_url')}
		payload_bytes = (json.dumps(record, ensure_ascii=False, indent=2) + '\n').encode('utf-8')
		primary: str | None = None
		for gh_root, _ in EvidenceWorkspace().resolve_issue_targets([], slug, project_root=project_root, code_repo=repo_root):
			target = gh_root / safe_repo / f'release-{safe_tag}.json'
			replace_bytes(target, payload_bytes)
			if None is primary:
				primary = str(target)
		return primary
	# @used-by :meth:`GitHubReleaseService.__verify_repo_tag()`
	@staticmethod
	def __read_origin_target(repo: Path) -> str:
		cfg_file = dfh_git_config_file(repo)
		r = ''
		if None is not cfg_file and cfg_file.is_file():
			parser = configparser.RawConfigParser(strict=False)
			try:
				parser.read_string(cfg_file.read_text(encoding='utf-8', errors='replace'))
				sec = 'remote "origin"'
				if parser.has_section(sec):
					r = (parser.get(sec, 'pushurl', fallback='') or parser.get(sec, 'url', fallback='')).strip()
			except (OSError, configparser.Error):
				pass
		return r
	# @used-by :meth:`GitHubReleaseService.execute_cli()`
	@staticmethod
	def __read_text_arg(flag_name: str, inline: str | None, file_path: Path | None, *, consume_input: bool, scratch_root: Path | None) -> tuple[str, tuple[Path, bytes] | None]:
		if None is not inline and None is not file_path:
			raise ValueError(f'--{flag_name} and --{flag_name}-file are mutually exclusive')
		if None is not file_path:
			if consume_input and None is scratch_root:
				raise ValueError('--consume-input requires --project-root or --repo-root to verify scratch containment')
			target = dfh_verify_scratch_input_path(scratch_root, file_path) if consume_input else Path(file_path).resolve()
			raw = target.read_bytes()
			r: tuple[str, tuple[Path, bytes] | None] = (raw.decode('utf-8-sig'), (target, raw) if consume_input else None)
		else:
			r = (str(inline or ''), None)
		return r
	# @used-by :meth:`GitHubReleaseService.create()`
	# @used-by :meth:`GitHubReleaseService.edit()`
	@staticmethod
	def __resolve_target(repo_root: Path | None, repo: str | None, tag: str | None, *, verify_git: bool) -> tuple[str, str, str | None, Path | None, bool]:
		resolved = Path(repo_root).resolve() if None is not repo_root else None
		slug, eff_tag, is_magento = (str(repo or '').strip(), str(tag or '').strip(), False)
		if None is not resolved:
			slug, eff_tag, is_magento = GitHubReleaseService.__inspect_repo(resolved, slug, eff_tag)
		if not slug or not eff_tag:
			raise RuntimeError('Both repository slug (--repo or --repo-root) and release tag (--tag or composer.json version) are required')
		if not _SLUG_RE.match(slug) or any((seg in ('.', '..') for seg in slug.split('/'))):
			raise ValueError(f'Invalid GitHub repository slug {slug!r}; expected owner/repo')
		head_sha = GitHubReleaseService.__verify_repo_tag(resolved, eff_tag) if None is not resolved and verify_git else None
		return (slug, eff_tag, head_sha, resolved, is_magento)
	# @used-by :meth:`GitHubReleaseService.__fetch_json()`
	# @used-by :meth:`GitHubReleaseService.__send_mutation()`
	def __run_gh(self, argv: list[str], *, input_text: str | None=None) -> Any:
		if None is not self.__gh_runner:
			r: Any = self.__gh_runner(argv, input_text=input_text)
		else:
			gh_exe = shutil.which('gh') or 'gh'
			env = {**os.environ, 'GIT_TERMINAL_PROMPT': '0'}
			kw: dict[str, Any] = {'capture_output': True, 'check': False, 'creationflags': _NO_WINDOW, 'encoding': 'utf-8', 'env': env, 'errors': 'replace', 'text': True, 'timeout': 30}
			if None is not input_text:
				kw['input'] = input_text
			else:
				kw['stdin'] = subprocess.DEVNULL
			r = subprocess.run([gh_exe, *argv], **kw)
		return r
	# @used-by :meth:`GitHubReleaseService.create()`
	# @used-by :meth:`GitHubReleaseService.edit()`
	def __send_mutation(self, method: str, endpoint: str, payload: dict[str, Any]) -> dict[str, Any]:
		encoded = json.dumps(payload, ensure_ascii=False)
		proc = self.__run_gh(['api', '--method', method, endpoint, '--input', '-'], input_text=encoded)
		if 0 != proc.returncode:
			detail = (proc.stderr or proc.stdout or '').strip()
			raise RuntimeError(f'GitHub release {method} {endpoint} failed: {detail}')
		try:
			data = json.loads(proc.stdout)
		except ValueError as exc:
			raise RuntimeError(f'GitHub release {method} {endpoint} returned invalid JSON') from exc
		if not isinstance(data, dict):
			raise RuntimeError(f'GitHub release {method} {endpoint} returned non-object payload')
		return data
	# @used-by :meth:`GitHubReleaseService.create()`
	# @used-by :meth:`GitHubReleaseService.edit()`
	@staticmethod
	def __validate_magento_policy(is_magento: bool, resolved: Path | None, eff_tag: str, payload: dict[str, Any], *, require_bump: bool) -> None:
		if is_magento:
			meta_err = MagentoModuleReleaseSpecification.release_metadata_error(payload, eff_tag)
			if None is not meta_err:
				raise ValueError(meta_err)
			if require_bump and None is not resolved:
				st = MagentoModuleReleaseSpecification().evaluate_repo(resolved, offline=True)
				if not st['version_valid'] or (not st['version_bumped']) or (not st['branch_pushed']):
					detail = '; '.join(st['errors'])
					raise RuntimeError(f'Magento module {resolved} failed release policy: {detail}')
	# @used-by :meth:`GitHubReleaseService.create()`
	# @used-by :meth:`GitHubReleaseService.edit()`
	@staticmethod
	def __verify_readback(fetched: dict[str, Any], payload: dict[str, Any]) -> None:
		mismatches: list[str] = []
		for key in ('tag_name', 'name', 'body', 'draft', 'prerelease'):
			exp, act = (payload[key], fetched.get(key))
			same = (exp is act) if isinstance(exp, bool) else (exp == act)
			if not same:
				mismatches.append(f'{key}: expected {exp!r}, got {act!r}')
		if mismatches:
			detail = ', '.join(mismatches)
			raise RuntimeError(f'GitHub release read-back mismatch ({detail})')
	# @used-by :meth:`GitHubReleaseService.__resolve_target()`
	@classmethod
	def __verify_repo_tag(cls, resolved: Path, eff_tag: str) -> str:
		st_p = cls.__git_read(resolved, '-c', 'core.quotePath=false', 'status', '--porcelain')
		dirty = [ln[3:].strip() for ln in st_p.stdout.splitlines() if 3 <= len(ln) and not ln[3:].strip().startswith(('\ua616/', '\ua66e/', '\ua616', '\ua66e'))]
		if 0 != st_p.returncode or dirty:
			raise RuntimeError(f'Working tree in {resolved} has uncommitted changes')
		head_sha = cls.__git_read(resolved, 'rev-parse', 'HEAD').stdout.strip()
		local_p = cls.__git_read(resolved, 'for-each-ref', '--format=%(objectname)\t%(*objectname)\t%(refname:short)', 'refs/tags')
		if not head_sha or 0 != local_p.returncode or head_sha != cls.__parse_refs(local_p.stdout, local=True).get(eff_tag):
			raise RuntimeError(f'HEAD in {resolved} is not tagged with {eff_tag!r}')
		origin = cls.__read_origin_target(resolved)
		if not origin:
			raise RuntimeError(f'Repository {resolved} has no origin remote configured')
		is_bare = Path(origin).is_dir()
		rem_p = cls.__git_read(Path(origin), 'for-each-ref', '--format=%(objectname)\t%(*objectname)\t%(refname:short)', 'refs/tags') if is_bare else cls.__git_read(resolved, 'ls-remote', '--tags', 'origin')
		if 0 != rem_p.returncode or head_sha != cls.__parse_refs(rem_p.stdout, local=is_bare).get(eff_tag):
			raise RuntimeError(f'Release tag {eff_tag!r} in {resolved} is not pushed to origin matching HEAD')
		return head_sha
	# @used-by :meth:`GitHubReleaseService.execute_cli()`
	# @used-by :meth:`test_github_release_service.GitHubReleaseServiceTests.test_01_create_verifies_tag_sends_utf8_json_and_persists_evidence()`
	# @used-by :meth:`test_github_release_service.GitHubReleaseServiceTests.test_02_create_rejects_dirty_tree_or_remote_tag_sha_mismatch()`
	# @used-by :meth:`test_github_release_service.GitHubReleaseServiceTests.test_08_non_magento_override_draft_encoding_and_evidence_raw()`
	# @used-by :meth:`test_github_release_service.GitHubReleaseServiceTests.test_11_allowlist_upwork_entrypoint_var_path_and_intent_precision()`
	def create(self, *, repo_root: Path | None=None, repo: str | None=None, tag: str | None=None, title: str='', body: str='', draft: bool=False, prerelease: bool=False, project_root: Path | None=None) -> dict[str, Any]:
		slug, eff_tag, head_sha, resolved, is_magento = self.__resolve_target(repo_root, repo, tag, verify_git=None is not repo_root)
		payload: dict[str, Any] = {'body': body, 'draft': bool(draft), 'name': title, 'prerelease': bool(prerelease), 'tag_name': eff_tag}
		raw_tag = str(tag or '').strip()
		default_ver = str((MagentoModuleReleaseSpecification.read_composer_manifest(resolved) or {}).get('version') or '').strip() if is_magento and None is not resolved else ''
		self.__validate_magento_policy(is_magento, resolved, eff_tag, payload, require_bump=(not raw_tag) or raw_tag == default_ver)
		if head_sha:
			payload['target_commitish'] = head_sha
		created = self.__send_mutation('POST', f'repos/{slug}/releases', payload)
		rid = created.get('id')
		if not isinstance(rid, int) or isinstance(rid, bool):
			raise RuntimeError(f'GitHub release POST {slug} response lacks numeric id')
		fetched = self.__fetch_release_by_id(slug, rid)
		self.__verify_readback(fetched, payload)
		ev_path = self.__persist_evidence(slug, eff_tag, 'create', fetched, project_root=project_root, repo_root=resolved)
		return {'action': 'create', 'body': fetched.get('body'), 'draft': fetched.get('draft'), 'evidence': ev_path, 'html_url': fetched.get('html_url'), 'id': rid, 'name': fetched.get('name'), 'ok': True, 'prerelease': fetched.get('prerelease'), 'repo': slug, 'tag_name': fetched.get('tag_name'), 'verified': True}
	# @used-by :meth:`GitHubReleaseService.execute_cli()`
	# @used-by :meth:`test_github_release_service.GitHubReleaseServiceTests.test_03_edit_and_readback_mismatch_failure()`
	# @used-by :meth:`test_github_release_service.GitHubReleaseServiceTests.test_08_non_magento_override_draft_encoding_and_evidence_raw()`
	def edit(self, *, repo: str | None=None, repo_root: Path | None=None, tag: str | None=None, title: str='', body: str='', draft: bool=False, prerelease: bool=False, project_root: Path | None=None) -> dict[str, Any]:
		slug, eff_tag, _, resolved, is_magento = self.__resolve_target(repo_root, repo, tag, verify_git=False)
		payload: dict[str, Any] = {'body': body, 'draft': bool(draft), 'name': title, 'prerelease': bool(prerelease), 'tag_name': eff_tag}
		self.__validate_magento_policy(is_magento, resolved, eff_tag, payload, require_bump=False)
		existing = self.__find_release_for_edit(slug, eff_tag)
		rid = existing.get('id')
		if not isinstance(rid, int) or isinstance(rid, bool):
			raise RuntimeError(f'GitHub release {slug} tag {eff_tag} lacks numeric id')
		self.__send_mutation('PATCH', f'repos/{slug}/releases/{rid}', payload)
		fetched = self.__fetch_release_by_id(slug, rid)
		self.__verify_readback(fetched, payload)
		ev_path = self.__persist_evidence(slug, eff_tag, 'edit', fetched, project_root=project_root, repo_root=resolved)
		return {'action': 'edit', 'body': fetched.get('body'), 'draft': fetched.get('draft'), 'evidence': ev_path, 'html_url': fetched.get('html_url'), 'id': rid, 'name': fetched.get('name'), 'ok': True, 'prerelease': fetched.get('prerelease'), 'repo': slug, 'tag_name': fetched.get('tag_name'), 'verified': True}
	# @used-by :func:`Df.Harness.lib.cli_registry_handlers.dfh_exec_github_release()`
	# @used-by :meth:`test_github_release_service.GitHubReleaseServiceTests.test_10_strict_spec_identity_edit_hint_consume_and_mutual_exclusion()`
	@classmethod
	def execute_cli(cls, args: Any) -> dict[str, Any]:
		consume = bool(getattr(args, 'consume_input', False))
		proj_root = getattr(args, 'project_root', None)
		repo_root = getattr(args, 'repo_root', None)
		scratch_root = proj_root if None is not proj_root else repo_root
		title, t_item = cls.__read_text_arg('title', getattr(args, 'title', None), getattr(args, 'title_file', None), consume_input=consume, scratch_root=scratch_root)
		body, n_item = cls.__read_text_arg('notes', getattr(args, 'notes', None), getattr(args, 'notes_file', None), consume_input=consume, scratch_root=scratch_root)
		svc = cls()
		common = {'body': body, 'draft': bool(getattr(args, 'draft', False)), 'prerelease': bool(getattr(args, 'prerelease', False)), 'project_root': proj_root, 'repo': getattr(args, 'repo', None), 'repo_root': repo_root, 'tag': getattr(args, 'tag', None), 'title': title}
		res = svc.create(**common) if 'create' == args.action else svc.edit(**common)
		pending = [item for item in (t_item, n_item) if None is not item]
		if pending:
			res['consumed_files'] = dfh_consume_unchanged_files(pending)
		return res
