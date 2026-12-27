# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
# 2026-12-27
# "Preserve leading JSON metadata header during df_github_issue edit":
# https://github.com/dmitry-ai/harness/issues/1068
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from Df.Harness.Issue.EvidenceWorkspace import EvidenceWorkspace
# 2026-12-27
# "Preserve leading JSON metadata header during df_github_issue edit":
# https://github.com/dmitry-ai/harness/issues/1068
import json
# 2026-11-26 "Move repository and grounding subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/382
class IssueMetadataPrepender:
	# 2026-12-27
	# "Preserve leading JSON metadata header during df_github_issue edit":
	# https://github.com/dmitry-ai/harness/issues/1068
	@dataclass(frozen=True)
	class EditMetadataRequest:
		body: str
		consumable: tuple[tuple[Path, bytes], ...]
		no_metadata: bool
		number: int
		project_root: str | Path | None
		repo: str
	# @used-by :meth:`Df.Harness.Issue.Service.Service.__write_created_issue()`
	# @used-by :meth:`Df.Harness.Issue.Service.Service.__write_edited_issue()`
	def __init__(self, workspace: EvidenceWorkspace, api_fn) -> None:
		self.__workspace = workspace
		self.__api = api_fn
	# 2026-12-27
	# "Preserve leading JSON metadata header during df_github_issue edit":
	# https://github.com/dmitry-ai/harness/issues/1068
	# @used-by :meth:`IssueMetadataPrepender.decorate_edit_body()`
	def __remote_or_built_meta(self, req: IssueMetadataPrepender.EditMetadataRequest) -> dict[str, Any]:
		from agent_tools.metadata import build_github_issue_metadata, extract_leading_metadata_header
		fetched = self.__api(f'repos/{req.repo}/issues/{int(req.number)}', method='GET')
		remote = fetched if isinstance(fetched, dict) else {}
		meta, _ = extract_leading_metadata_header(str(remote.get('body') or ''))
		if None is not meta:
			r = meta
		else:
			issue_url = str(remote.get('html_url') or f'https://github.com/{req.repo}/issues/{int(req.number)}')
			r = build_github_issue_metadata(issue_url=issue_url, project_root=self.resolve_project_root(self.__workspace, req.repo, req.project_root, list(req.consumable)))
		return r
	# 2026-12-27
	# "Preserve leading JSON metadata header during df_github_issue edit":
	# https://github.com/dmitry-ai/harness/issues/1068
	# @used-by :meth:`IssueMetadataPrepender.decorate_edit_body()`
	def __saved_issue_meta(self, req: IssueMetadataPrepender.EditMetadataRequest) -> dict[str, Any] | None:
		from agent_tools.metadata import extract_leading_metadata_header
		r, safe_repo = (None, req.repo.replace('/', '__'))
		for gh_root, _ in self.__workspace.resolve_issue_targets(list(req.consumable), req.repo, project_root=req.project_root):
			cand = gh_root / safe_repo / f'issue-{int(req.number)}.json'
			if cand.is_file():
				try:
					raw = json.loads(cand.read_text(encoding='utf-8'))
				except (OSError, ValueError):
					continue
				iss = raw.get('issue') if isinstance(raw, dict) and isinstance(raw.get('issue'), dict) else (raw if isinstance(raw, dict) else {})
				meta, _ = extract_leading_metadata_header(str(iss.get('body') or ''))
				if None is not meta:
					r = meta
					break
		return r
	# 2026-12-27
	# "Preserve leading JSON metadata header during df_github_issue edit":
	# https://github.com/dmitry-ai/harness/issues/1068
	# @used-by :meth:`IssueMetadataPrepender.prepare_edit_payload()`
	def decorate_edit_body(self, req: IssueMetadataPrepender.EditMetadataRequest) -> str:
		if req.no_metadata:
			r = req.body
		else:
			from agent_tools.metadata import extract_leading_metadata_header, prepend_metadata_header
			existing_meta, _ = extract_leading_metadata_header(req.body)
			if None is not existing_meta:
				r = req.body
			else:
				saved = self.__saved_issue_meta(req)
				meta = saved if None is not saved else self.__remote_or_built_meta(req)
				r = prepend_metadata_header(req.body, meta)
		return r
	# @used-by :meth:`Df.Harness.Issue.Service.Service.__write_created_issue()`
	def prepend(self, repo: str, num: int, created: dict[str, Any], body: str, project_root: str | Path | None, consumable: list[tuple[Path, bytes]], state: dict[str, Any]) -> None:
		from agent_tools.metadata import build_github_issue_metadata, extract_leading_metadata_header, prepend_metadata_header
		existing_meta, _ = extract_leading_metadata_header(body)
		if None is existing_meta:
			issue_url = str(created.get('html_url') or f'https://github.com/{repo}/issues/{num}')
			meta_obj = build_github_issue_metadata(issue_url=issue_url, project_root=self.resolve_project_root(self.__workspace, repo, project_root, consumable))
			prefixed = prepend_metadata_header(body, meta_obj)
			self.__api(f'repos/{repo}/issues/{num}', method='PATCH', payload={'body': prefixed})
			state['body'], state['prepended'] = (prefixed, True)
	# 2026-12-27
	# "Preserve leading JSON metadata header during df_github_issue edit":
	# https://github.com/dmitry-ai/harness/issues/1068
	# @used-by :meth:`Df.Harness.Issue.Service.Service.__write_edited_issue()`
	def prepare_edit_payload(self, req: IssueMetadataPrepender.EditMetadataRequest, payload: dict[str, Any]) -> tuple[dict[str, Any], str]:
		decorated = self.decorate_edit_body(req)
		return ({**payload, 'body': decorated}, decorated)
	# @used-by :func:`agent_tools.issues.service_helpers.resolve_metadata_project_root()`
	# @used-by :meth:`IssueMetadataPrepender.__remote_or_built_meta()`
	# @used-by :meth:`IssueMetadataPrepender.prepend()`
	@staticmethod
	def resolve_project_root(workspace: EvidenceWorkspace, repo: str, project_root: str | Path | None, consumable: list[tuple[Path, bytes]]) -> Path | None:
		if None is not project_root and str(project_root).strip():
			r: Path | None = Path(project_root).resolve()
		else:
			code_repo = workspace.find_local_code_repo(repo, project_root=project_root, source_files=consumable)
			if None is not code_repo:
				try:
					from agent_tools.path_registry import project_paths
					r = project_paths(code_repo).root
				except (OSError, ValueError):
					r = code_repo
			else:
				try:
					from agent_tools.path_registry import resolve_project_root
					r = resolve_project_root(Path.cwd().resolve())
				except (OSError, ValueError):
					r = Path.cwd().resolve()
		return r
