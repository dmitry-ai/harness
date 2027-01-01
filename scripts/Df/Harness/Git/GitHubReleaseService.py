# 2026-12-17 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# "Encapsulate GitHub release publishing and block unsafe PowerShell 5.1 release calls":
# https://github.com/dmitry-ai/harness/issues/777
from __future__ import annotations
from collections.abc import Callable
from pathlib import Path
from typing import Any
from urllib.parse import quote
# 2026-12-31
# "Add transactional verify-before-tag release publishing and Packagist parity":
# https://github.com/dmitry-ai/harness/issues/1547
from Df.Harness.Git.ReleaseTagPublisher import ReleaseTagPublisher
from Df.Harness.Issue.EvidenceWorkspace import EvidenceWorkspace
from Df.Harness.Issue.SessionDetector import SessionDetector
from Df.Harness.lib.cli_input import dfh_consume_unchanged_files, dfh_verify_scratch_input_path
from agent_tools.storage import replace_bytes
# 2026-12-27 "Detect orphan open turn issues and support commitless GitHub releases": https://github.com/dmitry-ai/harness/issues/1040
from contextlib import redirect_stdout
import argparse
import io
import json
import os
import re
import shutil
import subprocess
_NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
_SAFE_TAG_RE = re.compile(r'[^A-Za-z0-9._-]+')
_SLUG_RE = re.compile(r'^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$')
class GitHubReleaseService:
	# 2026-12-27 "Detect orphan open turn issues and support commitless GitHub releases": https://github.com/dmitry-ai/harness/issues/1040
	# @used-by :meth:`GitHubReleaseService.execute_cli()`
	# @used-by tests/161–180/166.py::T166::t6
	# @used-by tests/161–180/166.py::T166::t8
	# @used-by tests/161–180/166.py::T166::t9
	# @used-by tests/1–20/17.py::T17::t7
	# @used-by tests/221–240/227.py::T227::t10
	# @used-by tests/221–240/227.py::T227::t11
	# @used-by tests/221–240/227.py::T227::t12
	# @used-by tests/221–240/227.py::T227::t13
	# @used-by tests/221–240/227.py::T227::t6
	# @used-by tests/221–240/227.py::T227::t7
	# @used-by tests/221–240/227.py::T227::t8
	# @used-by tests/61–80/73.py::T73::t6
	# @used-by tests/61–80/73.py::T73::t7
	def __init__(self, *, gh_runner: Callable[..., Any] | None=None, issue_number: int | None=None, close_issue: bool=False, close_fn: Callable[..., int] | None=None) -> None:
		if None is not issue_number and (int is not type(issue_number) or 0 >= issue_number):
			raise ValueError('--issue must be a positive integer')
		if close_issue and None is issue_number:
			raise ValueError('--close-issue requires --issue <number>')
		self.__gh_runner, self.__issue_number, self.__close_issue, self.__close_fn = (gh_runner, issue_number, bool(close_issue), close_fn)
		# 2026-12-31
		# "Add transactional verify-before-tag release publishing and Packagist parity":
		# https://github.com/dmitry-ai/harness/issues/1547
		self.__create_tag, self.__offline, self.__publisher, self.__target_commitish = (True, False, None, None)
		# 2027-01-01
		# "Enforce PHPStan release verification across Strict, Freestyle, and Emergency modes":
		# https://github.com/dmitry-ai/harness/issues/1656
		self.__phpstan_runner_fn: Callable[..., dict[str, Any]] | None = None
		self.__skip_verify_emergency, self.__skip_verify_reason = (False, '')
	# 2026-12-27 "Detect orphan open turn issues and support commitless GitHub releases": https://github.com/dmitry-ai/harness/issues/1040
	# @used-by :meth:`GitHubReleaseService.__finalize_result()`
	def __close_bound_issue(self, slug: str, project_root: Path | None, resolved: Path | None) -> dict[str, Any]:
		close_args = argparse.Namespace(comment_file=None, consume_input=False, issue=self.__issue_number, no_verify=False, project_root=project_root, reason='completed', repo=slug, repo_root=resolved, target_locale='en-US')
		raw_out = ''
		if None is not self.__close_fn:
			rc = int(self.__close_fn(close_args))
		else:
			from Df.Harness.Issue.Service import Service
			buf = io.StringIO()
			with redirect_stdout(buf):
				rc = int(Service().cmd_close(close_args))
			raw_out = buf.getvalue().strip()
		if 0 != rc:
			raise RuntimeError(f"Failed to close bound issue {slug}#{self.__issue_number}: {raw_out or f'exit {rc}'}")
		return {'issue_closed': True}
	# 2026-12-31 "Harden idempotent release retries in GitHubReleaseService":
	# https://github.com/dmitry-ai/harness/issues/1569
	# @used-by :meth:`GitHubReleaseService.create()`
	def __create_or_recover_release(self, slug: str, eff_tag: str, payload: dict[str, Any]) -> dict[str, Any]:
		try:
			created = self.__send_mutation('POST', f'repos/{slug}/releases', payload)
			rid = created.get('id')
			if not isinstance(rid, int) or isinstance(rid, bool):
				raise RuntimeError(f'GitHub release POST {slug} response lacks numeric id')
			fetched = self.__fetch_release_by_id(slug, rid)
		except RuntimeError as exc:
			low = str(exc).lower()
			if 'already_exists' not in low and (not ('422' in low and 'already exists' in low)):
				raise
			fetched = self.__reconcile_existing_release(slug, eff_tag, payload)
		self.__verify_readback(fetched, payload)
		return fetched
	# 2026-12-27 "Detect orphan open turn issues and support commitless GitHub releases": https://github.com/dmitry-ai/harness/issues/1040
	# @used-by :meth:`GitHubReleaseService.create()`
	# @used-by :meth:`GitHubReleaseService.edit()`
	def __finalize_result(self, action: str, slug: str, fetched: dict[str, Any], ctx: tuple[str, Path | None, Path | None]) -> dict[str, Any]:
		eff_tag, project_root, resolved = ctx
		ev_path = self.__persist_evidence(slug, eff_tag, action, fetched, project_root=project_root, repo_root=resolved)
		extra: dict[str, Any] = {'issue_number': self.__issue_number, 'issue_url': f'https://github.com/{slug}/issues/{self.__issue_number}'} if None is not self.__issue_number else {}
		if self.__close_issue:
			extra.update(self.__close_bound_issue(slug, project_root, resolved))
		return {'action': action, 'body': fetched.get('body'), 'draft': fetched.get('draft'), 'evidence': ev_path, 'html_url': fetched.get('html_url'), 'id': fetched.get('id'), 'name': fetched.get('name'), 'ok': True, 'prerelease': fetched.get('prerelease'), 'repo': slug, 'tag_name': fetched.get('tag_name'), 'verified': True, **extra}
	# @used-by :meth:`GitHubReleaseService.__fetch_release_by_id()`
	# @used-by :meth:`GitHubReleaseService.__find_release_for_edit()`
	# @used-by :meth:`GitHubReleaseService.__find_release_paginated()`
	def __fetch_json(self, endpoint: str, label: str) -> tuple[int, Any, str]:
		proc = self.__run_gh(['api', endpoint])
		if 0 != proc.returncode:
			r: tuple[int, Any, str] = (int(proc.returncode), None, (proc.stderr or proc.stdout or '').strip())
		else:
			try:
				r = (0, json.loads(proc.stdout), '')
			except ValueError as exc:
				raise RuntimeError(f'GitHub release read returned invalid JSON for {label}') from exc
		return r
	# @used-by :meth:`GitHubReleaseService.__create_or_recover_release()`
	# @used-by :meth:`GitHubReleaseService.__reconcile_existing_release()`
	# @used-by :meth:`GitHubReleaseService.edit()`
	def __fetch_release_by_id(self, slug: str, rid: int) -> dict[str, Any]:
		rc, data, detail = self.__fetch_json(f'repos/{slug}/releases/{rid}', f'{slug} release {rid}')
		if 0 != rc or (not isinstance(data, dict)):
			raise RuntimeError(f"GitHub release read failed for {slug} release {rid}: {detail or 'invalid payload'}")
		return data
	# @used-by :meth:`GitHubReleaseService.__reconcile_existing_release()`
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
	# @used-by :meth:`GitHubReleaseService.__finalize_result()`
	def __persist_evidence(self, slug: str, tag: str, action: str, fetched: dict[str, Any], *, project_root: Path | None, repo_root: Path | None) -> str | None:
		_, cid = SessionDetector().detect()
		safe_repo = slug.replace('/', '__')
		safe_tag = _SAFE_TAG_RE.sub('_', tag).strip('_') or 'unknown'
		# 2026-12-27 "Detect orphan open turn issues and support commitless GitHub releases": https://github.com/dmitry-ai/harness/issues/1040
		iss_extra = {'issue_number': self.__issue_number, 'issue_url': f'https://github.com/{slug}/issues/{self.__issue_number}'} if None is not self.__issue_number else {}
		# 2027-01-01
		# "Enforce PHPStan release verification across Strict, Freestyle, and Emergency modes":
		# https://github.com/dmitry-ai/harness/issues/1656
		record = {'action': action, 'api_url': fetched.get('url'), 'body': fetched.get('body'), 'conversation_id': cid or None, 'draft': fetched.get('draft'), 'html_url': fetched.get('html_url'), 'id': fetched.get('id'), 'kind': 'release', 'name': fetched.get('name'), 'prerelease': fetched.get('prerelease'), 'published_at': fetched.get('published_at'), 'raw': fetched, 'repo': slug, 'skip_verify_emergency': self.__skip_verify_emergency, 'skip_verify_reason': self.__skip_verify_reason, 'tag_name': fetched.get('tag_name'), 'target_commitish': fetched.get('target_commitish'), 'turn_key': os.environ.get('HARNESS_TURN_KEY') or None, 'url': fetched.get('html_url'), 'verified': True, **iss_extra}
		payload_bytes = (json.dumps(record, ensure_ascii=False, indent=2) + '\n').encode('utf-8')
		primary: str | None = None
		for gh_root, _ in EvidenceWorkspace().resolve_issue_targets([], slug, project_root=project_root, code_repo=repo_root):
			target = gh_root / safe_repo / f'release-{safe_tag}.json'
			replace_bytes(target, payload_bytes)
			if None is primary:
				primary = str(target)
		return primary
	# 2026-12-31 "Harden idempotent release retries in GitHubReleaseService":
	# https://github.com/dmitry-ai/harness/issues/1569
	# @used-by :meth:`GitHubReleaseService.__create_or_recover_release()`
	def __reconcile_existing_release(self, slug: str, eff_tag: str, payload: dict[str, Any]) -> dict[str, Any]:
		existing = self.__find_release_for_edit(slug, eff_tag)
		rid = existing.get('id')
		if not isinstance(rid, int) or isinstance(rid, bool):
			raise RuntimeError(f'GitHub release {slug} tag {eff_tag} lacks numeric id')
		try:
			self.__verify_readback(existing, payload)
			r = existing
		except RuntimeError:
			self.__send_mutation('PATCH', f'repos/{slug}/releases/{rid}', payload)
			r = self.__fetch_release_by_id(slug, rid)
		return r
	# 2026-12-31
	# "Add transactional verify-before-tag release publishing and Packagist parity":
	# https://github.com/dmitry-ai/harness/issues/1547
	# @used-by :meth:`GitHubReleaseService.create()`
	def __resolve_create_head(self, pub: Any, resolved: Path | None, eff_tag: str) -> str | None:
		# 2026-12-31 "Harden idempotent release retries in GitHubReleaseService":
		# https://github.com/dmitry-ai/harness/issues/1569
		exp_sha = self.__target_commitish if (not self.__create_tag) and self.__target_commitish else None
		st = (pub.inspect_tag_state(resolved, eff_tag, expected_sha=exp_sha) if None is not exp_sha else pub.inspect_tag_state(resolved, eff_tag)) if None is not resolved else None
		head_sha = st['head_sha'] if None is not st else None
		if self.__create_tag and None is not resolved and None is not head_sha and self.__target_commitish and self.__target_commitish.lower() != head_sha.lower():
			raise ValueError(f'--target-commitish {self.__target_commitish!r} does not match HEAD {head_sha[:12]} in {resolved}')
		return (st.get('target_sha') or exp_sha or head_sha) if None is not st else None
	# @used-by :meth:`GitHubReleaseService.__fetch_json()`
	# @used-by :meth:`GitHubReleaseService.__send_mutation()`
	def __run_gh(self, argv: list[str], *, input_text: str | None=None) -> Any:
		if None is not self.__gh_runner:
			r: Any = self.__gh_runner(argv, input_text=input_text)
		else:
			io_kw: dict[str, Any] = {'input': input_text} if None is not input_text else {'stdin': subprocess.DEVNULL}
			r = subprocess.run([shutil.which('gh') or 'gh', *argv], capture_output=True, check=False, creationflags=_NO_WINDOW, encoding='utf-8', env={**os.environ, 'GIT_TERMINAL_PROMPT': '0'}, errors='replace', text=True, timeout=30, **io_kw)
		return r
	# @used-by :meth:`GitHubReleaseService.__create_or_recover_release()`
	# @used-by :meth:`GitHubReleaseService.__reconcile_existing_release()`
	# @used-by :meth:`GitHubReleaseService.edit()`
	def __send_mutation(self, method: str, endpoint: str, payload: dict[str, Any]) -> dict[str, Any]:
		proc = self.__run_gh(['api', '--method', method, endpoint, '--input', '-'], input_text=json.dumps(payload, ensure_ascii=False))
		if 0 != proc.returncode:
			# 2026-12-31 "Harden idempotent release retries in GitHubReleaseService":
			# https://github.com/dmitry-ai/harness/issues/1569
			detail = ' | '.join((p for p in ((proc.stderr or '').strip(), (proc.stdout or '').strip()) if p))
			raise RuntimeError(f'GitHub release {method} {endpoint} failed: {detail}')
		try:
			data = json.loads(proc.stdout)
		except ValueError as exc:
			raise RuntimeError(f'GitHub release {method} {endpoint} returned invalid JSON') from exc
		if not isinstance(data, dict):
			raise RuntimeError(f'GitHub release {method} {endpoint} returned non-object payload')
		return data
	# 2027-01-01
	# "Enforce PHPStan release verification across Strict, Freestyle, and Emergency modes":
	# https://github.com/dmitry-ai/harness/issues/1656
	# @used-by :meth:`GitHubReleaseService.create()`
	# @used-by :meth:`GitHubReleaseService.edit()`
	def __validate_emergency_skip(self, action: str, is_magento: bool, resolved: Path | None, project_root: Path | None) -> None:
		if self.__skip_verify_emergency:
			if 'create' != action:
				raise ValueError('--skip-verify-emergency is only allowed on github-release create, not edit')
			if not is_magento:
				raise ValueError('--skip-verify-emergency is only allowed for Magento Composer module repositories')
			if not self.__skip_verify_reason:
				raise ValueError('--skip-verify-emergency requires a non-empty --reason audit rationale')
			from Df.Harness.Aspect.StageAdapter import StageAdapter
			pol_root = Path(project_root).resolve() if None is not project_root else resolved
			pol = StageAdapter.resolve_live_policy(pol_root) if None is not pol_root else None
			if None is pol or (not pol.is_emergency()):
				raise RuntimeError('--skip-verify-emergency requires active Emergency Mode (TurnAspectPolicy.is_emergency())')
	# @used-by :meth:`GitHubReleaseService.execute_cli()`
	# @used-by tests/161–180/166.py::T166::t6
	# @used-by tests/161–180/166.py::T166::t8
	# @used-by tests/161–180/166.py::T166::t9
	# @used-by tests/221–240/227.py::T227::t10
	# @used-by tests/221–240/227.py::T227::t11
	# @used-by tests/221–240/227.py::T227::t12
	# @used-by tests/221–240/227.py::T227::t13
	# @used-by tests/221–240/227.py::T227::t6
	# @used-by tests/221–240/227.py::T227::t8
	# @used-by tests/61–80/73.py::T73::t6
	# @used-by tests/61–80/73.py::T73::t7
	def create(self, *, repo_root: Path | None=None, repo: str | None=None, tag: str | None=None, title: str='', body: str='', draft: bool=False, prerelease: bool=False, project_root: Path | None=None) -> dict[str, Any]:
		# 2026-12-31
		# "Add transactional verify-before-tag release publishing and Packagist parity":
		# https://github.com/dmitry-ai/harness/issues/1547
		slug, eff_tag, resolved, is_magento = self.__resolve_target(repo_root, repo, tag)
		# 2027-01-01
		# "Enforce PHPStan release verification across Strict, Freestyle, and Emergency modes":
		# https://github.com/dmitry-ai/harness/issues/1656
		self.__validate_emergency_skip('create', is_magento, resolved, project_root)
		pub = self.__publisher if None is not self.__publisher else ReleaseTagPublisher()
		head_sha = self.__resolve_create_head(pub, resolved, eff_tag)
		payload: dict[str, Any] = {'body': body, 'draft': bool(draft), 'name': title, 'prerelease': bool(prerelease), 'tag_name': eff_tag}
		raw_tag = str(tag or '').strip()
		# 2026-12-26 "Dispatch Magento CLI and release verifiers via AppRegistry": https://github.com/dmitry-ai/harness/issues/965
		# 2026-12-30 "Enforce single-digit minor and patch Composer release versions by default":
		# https://github.com/dmitry-ai/harness/issues/1316
		default_ver = str((self.__magento_spec().read_composer_manifest(resolved) or {}).get('version') or '').strip() if None is not resolved and (resolved / 'composer.json').is_file() else ''
		self.__validate_magento_policy((resolved, eff_tag), payload, {'create_tag': self.__create_tag, 'default_version': default_ver, 'is_create': True, 'is_magento': is_magento, 'offline': self.__offline, 'phpstan_runner_fn': self.__phpstan_runner_fn, 'project_root': project_root, 'require_bump': is_magento or (not raw_tag) or raw_tag == default_ver, 'skip_verify_emergency': self.__skip_verify_emergency, 'skip_verify_reason': self.__skip_verify_reason})
		if None is not resolved and None is not head_sha:
			pub.publish(resolved, eff_tag, head_sha=head_sha, create_tag=self.__create_tag)
		if eff_commitish := (head_sha or self.__target_commitish):
			payload['target_commitish'] = eff_commitish
		# 2026-12-31 "Harden idempotent release retries in GitHubReleaseService":
		# https://github.com/dmitry-ai/harness/issues/1569
		fetched = self.__create_or_recover_release(slug, eff_tag, payload)
		# 2026-12-27 "Detect orphan open turn issues and support commitless GitHub releases": https://github.com/dmitry-ai/harness/issues/1040
		return self.__finalize_result('create', slug, fetched, (eff_tag, project_root, resolved))
	# @used-by :meth:`GitHubReleaseService.execute_cli()`
	# @used-by tests/161–180/166.py::T166::t6
	# @used-by tests/1–20/17.py::T17::t7
	# @used-by tests/221–240/227.py::T227::t13
	# @used-by tests/221–240/227.py::T227::t7
	def edit(self, *, repo: str | None=None, repo_root: Path | None=None, tag: str | None=None, title: str='', body: str='', draft: bool=False, prerelease: bool=False, project_root: Path | None=None) -> dict[str, Any]:
		slug, eff_tag, resolved, is_magento = self.__resolve_target(repo_root, repo, tag)
		# 2027-01-01
		# "Enforce PHPStan release verification across Strict, Freestyle, and Emergency modes":
		# https://github.com/dmitry-ai/harness/issues/1656
		self.__validate_emergency_skip('edit', is_magento, resolved, project_root)
		payload: dict[str, Any] = {'body': body, 'draft': bool(draft), 'name': title, 'prerelease': bool(prerelease), 'tag_name': eff_tag}
		# 2026-12-31
		# "Add transactional verify-before-tag release publishing and Packagist parity":
		# https://github.com/dmitry-ai/harness/issues/1547
		if self.__target_commitish:
			payload['target_commitish'] = self.__target_commitish
		# 2026-12-30 "Enforce single-digit minor and patch Composer release versions by default":
		# https://github.com/dmitry-ai/harness/issues/1316
		self.__validate_magento_policy((resolved, eff_tag), payload, {'is_create': False, 'is_magento': is_magento, 'project_root': project_root, 'require_bump': False})
		existing = self.__find_release_for_edit(slug, eff_tag)
		rid = existing.get('id')
		if not isinstance(rid, int) or isinstance(rid, bool):
			raise RuntimeError(f'GitHub release {slug} tag {eff_tag} lacks numeric id')
		self.__send_mutation('PATCH', f'repos/{slug}/releases/{rid}', payload)
		fetched = self.__fetch_release_by_id(slug, rid)
		self.__verify_readback(fetched, payload)
		# 2026-12-27 "Detect orphan open turn issues and support commitless GitHub releases": https://github.com/dmitry-ai/harness/issues/1040
		return self.__finalize_result('edit', slug, fetched, (eff_tag, project_root, resolved))
	# 2026-12-31
	# "Add transactional verify-before-tag release publishing and Packagist parity":
	# https://github.com/dmitry-ai/harness/issues/1547
	# @used-by :meth:`GitHubReleaseService.execute_cli()`
	# @used-by tests/221–240/227.py::T227::t10
	# @used-by tests/221–240/227.py::T227::t11
	# @used-by tests/221–240/227.py::T227::t12
	# @used-by tests/221–240/227.py::T227::t13
	# @used-by tests/221–240/227.py::T227::t6
	# @used-by tests/221–240/227.py::T227::t7
	# @used-by tests/221–240/227.py::T227::t8
	def with_options(self, *, create_tag: bool=True, target_commitish: str | None=None, offline: bool=False, **extra: Any) -> GitHubReleaseService:
		# 2027-01-01
		# "Enforce PHPStan release verification across Strict, Freestyle, and Emergency modes":
		# https://github.com/dmitry-ai/harness/issues/1656
		bad = sorted(set(extra) - {'phpstan_runner_fn', 'publisher', 'reason', 'skip_verify_emergency'})
		if bad:
			raise TypeError(f"Unexpected with_options() keyword(s): {', '.join(bad)}")
		self.__create_tag, self.__offline = (bool(create_tag), bool(offline))
		self.__target_commitish = str(target_commitish).strip() or None if None is not target_commitish else None
		self.__publisher, self.__phpstan_runner_fn = (extra.get('publisher'), extra.get('phpstan_runner_fn'))
		self.__skip_verify_emergency = bool(extra.get('skip_verify_emergency', False))
		self.__skip_verify_reason = str(extra.get('reason') or '').strip()
		return self
	# 2026-12-27 "Detect orphan open turn issues and support commitless GitHub releases": https://github.com/dmitry-ai/harness/issues/1040
	# @used-by :meth:`GitHubReleaseService.execute_cli()`
	@staticmethod
	def __cwd_matching_repo_root(req_repo: str | None) -> Path | None:
		cwd = Path.cwd().resolve()
		git_root = next((anc for anc in (cwd, *cwd.parents) if (anc / '.git').exists()), None)
		slug = str(EvidenceWorkspace.origin_repo_slug(git_root) or '').strip() if None is not git_root else ''
		want = str(req_repo or '').strip()
		return git_root if slug and ((not want) or slug.lower() == want.lower()) else None
	# @used-by :meth:`GitHubReleaseService.resolve_pushed_tag_sha()`
	@staticmethod
	def __git_read(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
		env = {**os.environ, 'GIT_OPTIONAL_LOCKS': '0', 'GIT_TERMINAL_PROMPT': '0'}
		return subprocess.run(['git', '--no-optional-locks', '-C', str(repo), *args], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', errors='replace', env=env, check=False, timeout=20, creationflags=_NO_WINDOW)
	# @used-by :meth:`GitHubReleaseService.__resolve_target()`
	@classmethod
	def __inspect_repo(cls, resolved: Path, slug: str, eff_tag: str) -> tuple[str, str, bool]:
		origin_slug = str(EvidenceWorkspace.origin_repo_slug(resolved) or '').strip()
		if not slug:
			slug = origin_slug
		elif origin_slug and origin_slug.lower() != slug.lower():
			raise RuntimeError(f'Repository --repo {slug!r} does not match origin slug {origin_slug!r} in {resolved}')
		# 2026-12-26 "Dispatch Magento CLI and release verifiers via AppRegistry": https://github.com/dmitry-ai/harness/issues/965
		is_magento = (resolved / 'composer.json').is_file() and cls.__magento_spec().is_magento_composer_module(resolved)
		if not eff_tag and is_magento:
			manifest = cls.__magento_spec().read_composer_manifest(resolved) or {}
			eff_tag = str(manifest.get('version') or '').strip()
		return (slug, eff_tag, is_magento)
	# 2026-12-26 "Dispatch Magento CLI and release verifiers via AppRegistry": https://github.com/dmitry-ai/harness/issues/965
	# @used-by :meth:`GitHubReleaseService.__inspect_repo()`
	# @used-by :meth:`GitHubReleaseService.__validate_magento_policy()`
	# @used-by :meth:`GitHubReleaseService.create()`
	@staticmethod
	def __magento_spec() -> Any:
		from Df.Harness.App.AppRegistry import AppRegistry
		return AppRegistry.load_symbol('magento', 'module_release_spec')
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
	def __resolve_target(repo_root: Path | None, repo: str | None, tag: str | None) -> tuple[str, str, Path | None, bool]:
		resolved = Path(repo_root).resolve() if None is not repo_root else None
		slug, eff_tag, is_magento = (str(repo or '').strip(), str(tag or '').strip(), False)
		if None is not resolved:
			slug, eff_tag, is_magento = GitHubReleaseService.__inspect_repo(resolved, slug, eff_tag)
		if not slug or not eff_tag:
			raise RuntimeError('Both repository slug (--repo or --repo-root) and release tag (--tag or composer.json version) are required')
		if not _SLUG_RE.match(slug) or any((seg in ('.', '..') for seg in slug.split('/'))):
			raise ValueError(f'Invalid GitHub repository slug {slug!r}; expected owner/repo')
		return (slug, eff_tag, resolved, is_magento)
	# @used-by :meth:`GitHubReleaseService.create()`
	# @used-by :meth:`GitHubReleaseService.edit()`
	# @uses :meth:`Df.Apps.Magento.ModuleRelease.ModuleReleaseSpecification.ModuleReleaseSpecification.validate_github_release()`
	@classmethod
	def __validate_magento_policy(cls, target_ctx: tuple[Path | None, str], payload: dict[str, Any], opts: dict[str, Any]) -> None:
		# 2026-12-26 "Dispatch Magento CLI and release verifiers via AppRegistry": https://github.com/dmitry-ai/harness/issues/965
		# 2026-12-30 "Enforce single-digit minor and patch Composer release versions by default":
		# https://github.com/dmitry-ai/harness/issues/1316
		resolved, eff_tag = target_ctx
		if opts.get('is_magento') or (opts.get('is_create') and None is not resolved and (resolved / 'composer.json').is_file()):
			cls.__magento_spec().validate_github_release(resolved, eff_tag, payload, opts=opts)
	# @used-by :meth:`GitHubReleaseService.__create_or_recover_release()`
	# @used-by :meth:`GitHubReleaseService.__reconcile_existing_release()`
	# @used-by :meth:`GitHubReleaseService.edit()`
	@staticmethod
	def __verify_readback(fetched: dict[str, Any], payload: dict[str, Any]) -> None:
		# 2026-12-31
		# "Add transactional verify-before-tag release publishing and Packagist parity":
		# https://github.com/dmitry-ai/harness/issues/1547
		keys = ('tag_name', 'name', 'body', 'draft', 'prerelease', *(['target_commitish'] if 'target_commitish' in payload else ()))
		bad = [f'{k}: expected {payload[k]!r}, got {fetched.get(k)!r}' for k in keys if not ((payload[k] is fetched.get(k)) if isinstance(payload[k], bool) else (payload[k] == fetched.get(k)))]
		if bad:
			raise RuntimeError(f"GitHub release read-back mismatch ({', '.join(bad)})")
	# @used-by :func:`Df.Harness.lib.cli_registry_handlers.dfh_exec_github_release()`
	# @used-by tests/221–240/227.py::T227::t7
	# @used-by tests/61–80/73.py::T73::t11
	# @used-by tests/61–80/73.py::T73::t8
	@classmethod
	def execute_cli(cls, args: Any) -> dict[str, Any]:
		consume = bool(getattr(args, 'consume_input', False))
		proj_root = getattr(args, 'project_root', None)
		repo_arg = getattr(args, 'repo', None)
		# 2026-12-27 "Detect orphan open turn issues and support commitless GitHub releases": https://github.com/dmitry-ai/harness/issues/1040
		repo_root = getattr(args, 'repo_root', None) or cls.__cwd_matching_repo_root(repo_arg)
		scratch_root = proj_root if None is not proj_root else repo_root
		title, t_item = cls.__read_text_arg('title', getattr(args, 'title', None), getattr(args, 'title_file', None), consume_input=consume, scratch_root=scratch_root)
		body, n_item = cls.__read_text_arg('notes', getattr(args, 'notes', None), getattr(args, 'notes_file', None), consume_input=consume, scratch_root=scratch_root)
		# 2026-12-27 "Detect orphan open turn issues and support commitless GitHub releases": https://github.com/dmitry-ai/harness/issues/1040
		# 2026-12-31
		# "Add transactional verify-before-tag release publishing and Packagist parity":
		# https://github.com/dmitry-ai/harness/issues/1547
		# 2027-01-01
		# "Enforce PHPStan release verification across Strict, Freestyle, and Emergency modes":
		# https://github.com/dmitry-ai/harness/issues/1656
		svc = cls(issue_number=getattr(args, 'issue', None), close_issue=bool(getattr(args, 'close_issue', False))).with_options(create_tag=bool(getattr(args, 'create_tag', True)), target_commitish=getattr(args, 'target_commitish', None), offline=bool(getattr(args, 'offline', False)), reason=str(getattr(args, 'reason', '') or ''), skip_verify_emergency=bool(getattr(args, 'skip_verify_emergency', False)))
		common = {'body': body, 'draft': bool(getattr(args, 'draft', False)), 'prerelease': bool(getattr(args, 'prerelease', False)), 'project_root': proj_root, 'repo': repo_arg, 'repo_root': repo_root, 'tag': getattr(args, 'tag', None), 'title': title}
		res = svc.create(**common) if 'create' == args.action else svc.edit(**common)
		pending = [item for item in (t_item, n_item) if None is not item]
		if pending:
			res['consumed_files'] = dfh_consume_unchanged_files(pending)
		return res
	# 2026-12-27 "Detect orphan open turn issues and support commitless GitHub releases": https://github.com/dmitry-ai/harness/issues/1040
	# @used-by :meth:`Df.Harness.Git.IssueCloseVerifier.IssueCloseVerifier.__verify_release_or_raise()`
	# @used-by tests/61–80/73.py::T73::t10
	# @used-by tests/61–80/73.py::T73::t12
	@classmethod
	def resolve_pushed_tag_sha(cls, repo: Path, tag_name: str) -> str | None:
		# 2026-12-31
		# "Add transactional verify-before-tag release publishing and Packagist parity":
		# https://github.com/dmitry-ai/harness/issues/1547
		return ReleaseTagPublisher.resolve_pushed_tag_sha(repo, tag_name, git_read_fn=cls.__git_read)
