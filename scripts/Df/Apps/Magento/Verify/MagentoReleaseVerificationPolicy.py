# 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any
from Df.Apps.Magento.Common.ComposerModuleLocator import ComposerModuleLocator
from Df.Apps.Magento.Common.MagentoWorkspaceRouter import MagentoWorkspaceRouter
from Df.Apps.Magento.Verify.IdeaInspectionReportParser import IdeaInspectionReportParser
from Df.Apps.Magento.Verify.MagentoWorktreeAnalysisSandbox import MagentoWorktreeAnalysisSandbox
import json
import os
import sys
# 2026-12-31
# "Enforce Magento PHPStan and IDEA receipts across release and close gates":
# https://github.com/dmitry-ai/harness/issues/1453
class MagentoReleaseVerificationPolicy:
	ASPECT_ID = 'magento.release_verification_receipts'
	MIN_IDEA_SEVERITY = 'WARNING'
	MIN_PHPSTAN_LEVEL = 5
	__PHP_EXTS = frozenset({'.php', '.phtml'})
	__SKIP_DIRS = frozenset({'.git', 'generated', 'node_modules', 'var', 'vendor', 'ꘖ', 'ꙮ'})
	# 2026-12-31
	# "Enforce Magento PHPStan and IDEA receipts across release and close gates":
	# https://github.com/dmitry-ai/harness/issues/1453
	# @used-by :meth:`MagentoReleaseVerificationPolicy.missing_receipt_errors()`
	@staticmethod
	def __candidate_workspaces(repo_p: Path, project_root: Path | str | None, m_latest_root: Path | str | None) -> tuple[Path, ...]:
		eff_ml = MagentoWorkspaceRouter.DEFAULT_M_LATEST if None is m_latest_root else m_latest_root
		cands: list[Path] = []
		pr_opts: tuple[Path | str | None, ...] = (None,) if None is project_root else (None, project_root)
		for pr in pr_opts:
			ctx, _ = MagentoWorkspaceRouter.resolve_targets((repo_p,), project_root=pr, m_latest_root=eff_ml, require_idea=False)
			if None is not ctx:
				cands.extend((Path(v).resolve() for k in ('workspace_root', 'magento_root') if None is not (v := ctx.get(k))))
		cands.extend((Path(raw).resolve() for raw in (project_root, eff_ml) if None is not raw and str(raw).strip()))
		return tuple(dict.fromkeys(cands))
	# 2026-12-31
	# "Enforce Magento PHPStan and IDEA receipts across release and close gates":
	# https://github.com/dmitry-ai/harness/issues/1453
	# @used-by :meth:`MagentoReleaseVerificationPolicy.missing_receipt_errors()`
	@classmethod
	def __has_matching_receipt(cls, wss: Sequence[Path], tool: str, want_sha: str, pred: Callable[[Mapping[str, Any]], bool]) -> bool:
		r = False
		for ws in wss:
			rdir = ws / 'ꘖ/data/magento-verify-receipts'
			if not rdir.is_dir():
				continue
			for fp in sorted(rdir.glob(f'{tool}-*.json'), key=lambda p: p.name.lower()):
				doc = cls.__read_json_dict(fp)
				if None is not doc and True is doc.get('valid') and tool == doc.get('tool') and want_sha == doc.get('tree_sha256') and pred(doc):
					r = True
					break
			if r:
				break
		return r
	# 2026-12-31
	# "Enforce Magento PHPStan and IDEA receipts across release and close gates":
	# https://github.com/dmitry-ai/harness/issues/1453
	# @used-by :meth:`MagentoReleaseVerificationPolicy.auto_verification_spec()`
	# @used-by :meth:`MagentoReleaseVerificationPolicy.missing_receipt_errors()`
	@classmethod
	def __has_php_files(cls, root: Path) -> bool:
		r = False
		if root.is_dir():
			for _, dirs, files in os.walk(root):
				dirs[:] = [d for d in dirs if d not in cls.__SKIP_DIRS]
				if any((Path(fn).suffix.lower() in cls.__PHP_EXTS for fn in files)):
					r = True
					break
		return r
	# 2026-12-31
	# "Enforce Magento PHPStan and IDEA receipts across release and close gates":
	# https://github.com/dmitry-ai/harness/issues/1453
	# @used-by :meth:`MagentoReleaseVerificationPolicy.missing_receipt_errors()`
	@classmethod
	def __idea_severity_ok(cls, doc: Mapping[str, Any]) -> bool:
		ranks = IdeaInspectionReportParser.SEVERITY_RANK
		req = ranks.get(cls.MIN_IDEA_SEVERITY)
		pay = doc.get('payload') if isinstance(doc.get('payload'), Mapping) else {}
		got = ranks.get(str(pay.get('min_severity') or '').strip().upper().replace('_', ' '))
		return None is not req and None is not got and got <= req
	# 2026-12-31
	# "Enforce Magento PHPStan and IDEA receipts across release and close gates":
	# https://github.com/dmitry-ai/harness/issues/1453
	# @used-by :meth:`MagentoReleaseVerificationPolicy.__phpstan_level_ok()`
	@staticmethod
	def __parse_level(raw: Any) -> int:
		s = str(raw or '').strip().lower()
		if 'max' == s:
			r = 99
		else:
			r = int(s) if s.isdigit() else -1
		return r
	# 2026-12-31
	# "Enforce Magento PHPStan and IDEA receipts across release and close gates":
	# https://github.com/dmitry-ai/harness/issues/1453
	# @used-by :meth:`MagentoReleaseVerificationPolicy.missing_receipt_errors()`
	@classmethod
	def __phpstan_level_ok(cls, doc: Mapping[str, Any]) -> bool:
		pay = doc.get('payload') if isinstance(doc.get('payload'), Mapping) else {}
		return cls.MIN_PHPSTAN_LEVEL <= cls.__parse_level(pay.get('level'))
	# 2026-12-31
	# "Enforce Magento PHPStan and IDEA receipts across release and close gates":
	# https://github.com/dmitry-ai/harness/issues/1453
	# @used-by :meth:`MagentoReleaseVerificationPolicy.__has_matching_receipt()`
	@staticmethod
	def __read_json_dict(fp: Path) -> Mapping[str, Any] | None:
		try:
			raw = json.loads(fp.read_text(encoding='utf-8'))
			r: Mapping[str, Any] | None = raw if isinstance(raw, Mapping) else None
		except (OSError, ValueError):
			r = None
		return r
	# 2026-12-31
	# "Enforce Magento PHPStan and IDEA receipts across release and close gates":
	# https://github.com/dmitry-ai/harness/issues/1453
	# @used-by :meth:`Df.Apps.Magento.ModuleRelease.ModuleReleaseSpecification.ModuleReleaseSpecification.validate_github_release()`
	# @used-by :meth:`Df.Harness.Git.IssueCloseVerifier.IssueCloseVerifier.__run_magento_release_checks()`
	@classmethod
	def audit_verification_receipts(cls, repo: Path | str, *, project_root: Path | str | None=None) -> str | None:
		errs = cls.missing_receipt_errors(repo, project_root=project_root)
		return '; '.join(errs) if errs else None
	# 2026-12-31
	# "Enforce Magento PHPStan and IDEA receipts across release and close gates":
	# https://github.com/dmitry-ai/harness/issues/1453
	# @used-by :meth:`Df.Harness.Git.VerificationSpecResolver.VerificationSpecResolver.__auto_magento_spec()`
	# @used-by tests/201–220/201.py::T201::t2
	@classmethod
	def auto_verification_spec(cls, wt_path: Path | str, *, harness_py: Path | str | None=None, python_exe: str | None=None) -> dict[str, Any] | None:
		wt_p = Path(wt_path).resolve()
		if (not ComposerModuleLocator.is_magento_composer_module(wt_p)) or (not cls.__has_php_files(wt_p)):
			r: dict[str, Any] | None = None
		else:
			hpy = Path(harness_py).resolve() if None is not harness_py else (Path(__file__).resolve().parents[4] / 'harness.py')
			py = str(python_exe or '').strip() or sys.executable or 'python'
			r = {'test_command': [py, str(hpy), 'magento-phpstan-check', str(wt_p), '--format', 'text'], 'test_cwd': '.', 'timeout_seconds': 180, 'watch_host_files': []}
		return r
	# 2026-12-31
	# "Enforce Magento PHPStan and IDEA receipts across release and close gates":
	# https://github.com/dmitry-ai/harness/issues/1453
	# @used-by :meth:`MagentoReleaseVerificationPolicy.audit_verification_receipts()`
	# @used-by tests/201–220/201.py::T201::t1
	# @used-by tests/201–220/201.py::T201::t5
	@classmethod
	def missing_receipt_errors(cls, repo: Path | str, *, project_root: Path | str | None=None, m_latest_root: Path | str | None=None) -> list[str]:
		repo_p, errs = (Path(repo).resolve(), [])
		if ComposerModuleLocator.is_magento_composer_module(repo_p) and cls.__has_php_files(repo_p):
			wss, want_sha = (cls.__candidate_workspaces(repo_p, project_root, m_latest_root), MagentoWorktreeAnalysisSandbox.tree_sha256(repo_p))
			if not cls.__has_matching_receipt(wss, 'magento_phpstan', want_sha, cls.__phpstan_level_ok):
				errs.append(f'Missing or stale magento_phpstan receipt (level >= {cls.MIN_PHPSTAN_LEVEL}) for {repo_p.as_posix()}; run harness.py magento-phpstan-check "{repo_p.as_posix()}"')
			if not cls.__has_matching_receipt(wss, 'magento_idea_inspect', want_sha, cls.__idea_severity_ok):
				errs.append(f'Missing or stale magento_idea_inspect receipt (min_severity <= {cls.MIN_IDEA_SEVERITY}) for {repo_p.as_posix()}; run harness.py magento-idea-inspect "{repo_p.as_posix()}"')
		return errs
	# 2026-12-31
	# "Enforce Magento PHPStan and IDEA receipts across release and close gates":
	# https://github.com/dmitry-ai/harness/issues/1453
	# @used-by :meth:`Df.Apps.Magento.ModuleRelease.ModuleReleaseSpecification.ModuleReleaseSpecification.validate_github_release()`
	@classmethod
	def should_check_receipts(cls, resolved: Path | None, proj_root: Any) -> bool:
		from Df.Harness.Aspect.StageAdapter import StageAdapter
		pol_root = Path(proj_root).resolve() if None is not proj_root else resolved
		pol = StageAdapter.resolve_live_policy(pol_root) if None is not pol_root else None
		return not StageAdapter.allows_aspect_for_turn(cls.ASPECT_ID, 'any', policy=pol)