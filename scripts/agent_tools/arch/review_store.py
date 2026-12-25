# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# "Add arch-auditor subagent role and content-addressed review CLI":
# https://github.com/dmitry-ai/harness/issues/361
from __future__ import annotations
from pathlib import Path
from typing import Any
# 2026-11-27 "Reorganize Harness scripts into single-class Mage2Pro modules": https://github.com/dmitry-ai/harness/issues/338
from Df.Harness.Arch.ReviewStore import ReviewStore
# 2026-12-14 "Implement ReviewStorageRouter and route ReviewStore to owning storage_root": https://github.com/dmitry-ai/harness/issues/722
# 2026-12-22 "Implement round-sliced review proofs and expected_package_sha256 binding": https://github.com/dmitry-ai/harness/issues/817
# @used-by :func:`record_arch_review()`
def _authenticate_arch_report(root: Path, parent_id: str, reviewer_id: str, report_bytes: bytes, pkg_name: str, *, native_evidence: Path | None, wait_timeout: float, platform: str | None, instance: str | None, storage_root: Path | None=None, expected_package_sha256: str | None=None, round_start_step: int | None=None) -> dict[str, Any]:
	kw = {k: v for k, v in (('storage_root', storage_root), ('expected_package_sha256', expected_package_sha256), ('round_start_step', round_start_step)) if None is not v}
	return ReviewStore.authenticate_report(root, parent_id, reviewer_id, report_bytes, pkg_name, native_evidence=native_evidence, wait_timeout=wait_timeout, platform=platform, instance=instance, **kw)
# 2026-12-01 "Scope open arch-auditor findings to owning conversation and targets": https://github.com/dmitry-ai/harness/issues/419
# @used-by :mod:`agent_tools.arch.review_store`
def inspect_arch_status(root: Path, *, repo: Path | None=None, response_text: str | None=None, issue_url: str | None=None, parent_id: str | None=None) -> dict[str, Any]:
	return ReviewStore.inspect_status(root, repo=repo, response_text=response_text, issue_url=issue_url, parent_id=parent_id)
# @used-by :mod:`agent_tools.arch.review_store`
def prepare_arch_package(root: Path, parent_id: str, *, kind: str, response_text: str | None=None, spec_text: str | None=None, repo: Path | None=None, files: list[str] | None=None, issue_url: str | None=None) -> dict[str, Any]:
	return ReviewStore.prepare_package(root, parent_id, kind=kind, response_text=response_text, spec_text=spec_text, repo=repo, files=files, issue_url=issue_url)
# 2026-12-14 "Implement ReviewStorageRouter and route ReviewStore to owning storage_root": https://github.com/dmitry-ai/harness/issues/722
# @used-by :mod:`agent_tools.arch.review_store`
def read_arch_review_input(root: Path, package_rel: str, *, parent_id: str | None=None, reviewer_id: str | None=None, repo: Path | None=None) -> dict[str, Any]:
	r_kw = {'repo': repo} if None is not repo else {}
	return ReviewStore.read_review_input(root, package_rel, parent_id=parent_id, reviewer_id=reviewer_id, **r_kw)
# 2026-12-14 "Implement ReviewStorageRouter and route ReviewStore to owning storage_root": https://github.com/dmitry-ai/harness/issues/722
# 2026-12-22 "Implement round-sliced review proofs and expected_package_sha256 binding": https://github.com/dmitry-ai/harness/issues/817
# @used-by :mod:`agent_tools.arch.review_store`
def record_arch_review(root: Path, report_bytes: bytes, *, parent_id: str, reviewer_id: str, native_evidence: Path | None=None, wait_timeout: float=0.0, platform: str | None=None, instance: str | None=None, repo: Path | None=None, round_start_step: int | None=None) -> dict[str, Any]:
	r_kw = {k: v for k, v in (('repo', repo), ('round_start_step', round_start_step)) if None is not v}
	return ReviewStore(root, auth_fn=_authenticate_arch_report).record_review(report_bytes, parent_id=parent_id, reviewer_id=reviewer_id, native_evidence=native_evidence, wait_timeout=wait_timeout, platform=platform, instance=instance, **r_kw)
__all__ = ['inspect_arch_status', 'prepare_arch_package', 'read_arch_review_input', 'record_arch_review']
