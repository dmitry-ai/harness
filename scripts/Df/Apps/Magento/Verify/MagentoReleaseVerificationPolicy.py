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
# 2026-12-31
# "Support per-file Magento verification receipts in release and close gates":
# https://github.com/dmitry-ai/harness/issues/1472
import subprocess
import sys
# 2026-12-31
# "Enforce Magento PHPStan and IDEA receipts across release and close gates":
# https://github.com/dmitry-ai/harness/issues/1453
class MagentoReleaseVerificationPolicy:
	ASPECT_ID = 'magento.release_verification_receipts'
	# 2026-12-31
	# "Support per-file Magento verification receipts in release and close gates":
	# https://github.com/dmitry-ai/harness/issues/1472
	DEFAULT_GIT_RUNNER = staticmethod(subprocess.run)
	MIN_IDEA_SEVERITY = 'WARNING'
	MIN_PHPSTAN_LEVEL = 5
	# 2026-12-31
	# "Support per-file Magento verification receipts in release and close gates":
	# https://github.com/dmitry-ai/harness/issues/1472
	__NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
	__PHP_EXTS = frozenset({'.php', '.phtml'})
	__SKIP_DIRS = frozenset({'.git', 'generated', 'node_modules', 'var', 'vendor', 'ꘖ', 'ꙮ'})
	# 2026-12-31
	# "Enforce Magento PHPStan and IDEA receipts across release and close gates":
	# https://github.com/dmitry-ai/harness/issues/1453
	# @used-by :meth:`MagentoReleaseVerificationPolicy.missing_receipt_errors()`
	# @used-by :meth:`MagentoReleaseVerificationPolicy.verify_release_receipts()`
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
	# 2027-01-01
	# "Enforce PHPStan release verification across Strict, Freestyle, and Emergency modes":
	# https://github.com/dmitry-ai/harness/issues/1656
	# @used-by :meth:`MagentoReleaseVerificationPolicy.verify_release_receipts()`
	@classmethod
	def __ensure_idea_verified(cls, repo_p: Path, wss: Sequence[Path]) -> None:
		if not cls.__has_matching_receipt(wss, 'magento_idea_inspect', MagentoWorktreeAnalysisSandbox.tree_sha256(repo_p), cls.__idea_severity_ok):
			idea_sp = ('magento_idea_inspect', cls.__idea_severity_ok, f'min_severity <= {cls.MIN_IDEA_SEVERITY}', 'magento-idea-inspect')
			if None is not (i_err := cls.__scoped_receipt_error(wss, repo_p, idea_sp, cls.__scoped_php_files(repo_p, None))):
				raise RuntimeError(f'Magento module {repo_p} failed verification receipt policy: {i_err}')
	# 2027-01-01
	# "Enforce PHPStan release verification across Strict, Freestyle, and Emergency modes":
	# https://github.com/dmitry-ai/harness/issues/1656
	# @used-by :meth:`MagentoReleaseVerificationPolicy.verify_release_receipts()`
	@classmethod
	def __ensure_phpstan_verified(cls, repo_p: Path, wss: Sequence[Path], ctx: tuple[Path | str | None, Path | str | None, Callable[..., Mapping[str, Any]] | None]) -> bool:
		ran = False
		if not cls.__has_matching_receipt(wss, 'magento_phpstan', MagentoWorktreeAnalysisSandbox.tree_sha256(repo_p), cls.__phpstan_level_ok):
			targets = cls.__missing_phpstan_targets(repo_p, wss)
			if targets:
				cls.__run_phpstan_autorun(repo_p, targets, ctx)
				ran = True
		return ran
	# 2026-12-31
	# "Support per-file Magento verification receipts in release and close gates":
	# https://github.com/dmitry-ai/harness/issues/1472
	# @used-by :meth:`MagentoReleaseVerificationPolicy.__scoped_php_files()`
	@classmethod
	def __filter_existing_php(cls, repo_p: Path, stdout: str) -> list[Path]:
		found: dict[str, Path] = {}
		for raw in stdout.splitlines():
			clean = raw.strip().replace('\\', '/').lstrip('./')
			if clean and not cls.__SKIP_DIRS.intersection(Path(clean).parts):
				fp = (repo_p / clean).resolve()
				if fp.is_file() and fp.suffix.lower() in cls.__PHP_EXTS and fp.is_relative_to(repo_p):
					found[fp.as_posix().lower()] = fp
		return sorted(found.values(), key=lambda p: p.as_posix().lower())
	# 2026-12-31
	# "Support per-file Magento verification receipts in release and close gates":
	# https://github.com/dmitry-ai/harness/issues/1472
	# @used-by :meth:`MagentoReleaseVerificationPolicy.__scoped_receipt_error()`
	@staticmethod
	def __format_scoped_error(repo_p: Path, spec: tuple[str, Callable[[Mapping[str, Any]], bool], str, str], missing: Sequence[Path]) -> str:
		tool, _, req_label, cli_cmd = spec
		rels = ', '.join((fp.relative_to(repo_p).as_posix() for fp in missing))
		if 'magento_phpstan' == tool:
			hint = ' '.join((f'"{fp.as_posix()}"' for fp in missing))
		else:
			hint = f'"{repo_p.as_posix()}" ' + ' '.join((f'--file "{fp.relative_to(repo_p).as_posix()}"' for fp in missing))
		return f'Missing or stale {tool} receipt ({req_label}) for {repo_p.as_posix()} [{rels}]; run harness.py {cli_cmd} {hint}'
	# 2026-12-31
	# "Support per-file Magento verification receipts in release and close gates":
	# https://github.com/dmitry-ai/harness/issues/1472
	# @used-by :meth:`MagentoReleaseVerificationPolicy.__prev_ancestor_semver_tag()`
	# @used-by :meth:`MagentoReleaseVerificationPolicy.__read_local_tag_shas()`
	# @used-by :meth:`MagentoReleaseVerificationPolicy.__scoped_php_files()`
	@classmethod
	def __git_read(cls, repo_p: Path, *args: str) -> Any:
		env = {**os.environ, 'GIT_OPTIONAL_LOCKS': '0', 'GIT_TERMINAL_PROMPT': '0'}
		return cls.DEFAULT_GIT_RUNNER(['git', '--no-optional-locks', '-C', str(repo_p), *args], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', errors='replace', env=env, check=False, timeout=20, creationflags=cls.__NO_WINDOW)
	# 2026-12-31
	# "Enforce Magento PHPStan and IDEA receipts across release and close gates":
	# https://github.com/dmitry-ai/harness/issues/1453
	# @used-by :meth:`MagentoReleaseVerificationPolicy.__ensure_idea_verified()`
	# @used-by :meth:`MagentoReleaseVerificationPolicy.__ensure_phpstan_verified()`
	# @used-by :meth:`MagentoReleaseVerificationPolicy.missing_receipt_errors()`
	@classmethod
	def __has_matching_receipt(cls, wss: Sequence[Path], tool: str, want_sha: str, pred: Callable[[Mapping[str, Any]], bool]) -> bool:
		r = False
		for ws in wss:
			rdir = ws / 'ꘖ/data/magento-verify-receipts'
			if not rdir.is_dir():
				continue
			for fp in sorted(rdir.glob(f'{tool}-*.json'), key=lambda p: p.name.lower()):
				# 2026-12-31
				# "Support per-file Magento verification receipts in release and close gates":
				# https://github.com/dmitry-ai/harness/issues/1472
				if fp.name.lower().startswith(f'{tool}-file-'):
					continue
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
	# @used-by :meth:`MagentoReleaseVerificationPolicy.verify_release_receipts()`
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
	# @used-by :meth:`MagentoReleaseVerificationPolicy.__ensure_idea_verified()`
	# @used-by :meth:`MagentoReleaseVerificationPolicy.missing_receipt_errors()`
	@classmethod
	def __idea_severity_ok(cls, doc: Mapping[str, Any]) -> bool:
		ranks = IdeaInspectionReportParser.SEVERITY_RANK
		req = ranks.get(cls.MIN_IDEA_SEVERITY)
		pay = doc.get('payload') if isinstance(doc.get('payload'), Mapping) else {}
		got = ranks.get(str(pay.get('min_severity') or '').strip().upper().replace('_', ' '))
		return None is not req and None is not got and got <= req
	# 2026-12-31
	# "Support per-file Magento verification receipts in release and close gates":
	# https://github.com/dmitry-ai/harness/issues/1472
	# @used-by :meth:`MagentoReleaseVerificationPolicy.__prev_ancestor_semver_tag()`
	@staticmethod
	def __max_ancestor_semver(tag_shas: Mapping[str, str], ancs: set[str], head_sha: str) -> str | None:
		cands = [(parsed, tag) for tag, sha in tag_shas.items() if sha != head_sha and sha in ancs and None is not (parsed := ComposerModuleLocator.parse_semver(tag, allow_v=True))]
		return max(cands, key=lambda it: it[0])[1] if cands else None
	# 2027-01-01
	# "Enforce PHPStan release verification across Strict, Freestyle, and Emergency modes":
	# https://github.com/dmitry-ai/harness/issues/1656
	# @used-by :meth:`MagentoReleaseVerificationPolicy.__ensure_phpstan_verified()`
	@classmethod
	def __missing_phpstan_targets(cls, repo_p: Path, wss: Sequence[Path]) -> tuple[Path, ...]:
		scoped = cls.__scoped_php_files(repo_p, None)
		if None is scoped:
			r: tuple[Path, ...] = (repo_p,)
		elif not scoped:
			r = ()
		else:
			shas = cls.__verified_file_shas(wss, 'magento_phpstan', cls.__phpstan_level_ok)
			r = tuple((fp for fp in scoped if MagentoWorktreeAnalysisSandbox.file_sha256(fp) not in shas))
		return r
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
	# @used-by :meth:`MagentoReleaseVerificationPolicy.__ensure_phpstan_verified()`
	# @used-by :meth:`MagentoReleaseVerificationPolicy.__missing_phpstan_targets()`
	# @used-by :meth:`MagentoReleaseVerificationPolicy.missing_receipt_errors()`
	@classmethod
	def __phpstan_level_ok(cls, doc: Mapping[str, Any]) -> bool:
		pay = doc.get('payload') if isinstance(doc.get('payload'), Mapping) else {}
		return cls.MIN_PHPSTAN_LEVEL <= cls.__parse_level(pay.get('level'))
	# 2026-12-31
	# "Support per-file Magento verification receipts in release and close gates":
	# https://github.com/dmitry-ai/harness/issues/1472
	# @used-by :meth:`MagentoReleaseVerificationPolicy.__scoped_php_files()`
	@classmethod
	def __prev_ancestor_semver_tag(cls, repo_p: Path) -> str | None:
		head_p = cls.__git_read(repo_p, 'rev-parse', 'HEAD')
		head_sha = head_p.stdout.strip() if 0 == head_p.returncode else ''
		tag_shas = cls.__read_local_tag_shas(repo_p) if head_sha else {}
		r: str | None = None
		if tag_shas:
			anc_p = cls.__git_read(repo_p, 'rev-list', 'HEAD')
			if 0 == anc_p.returncode:
				ancs = {ln.strip() for ln in anc_p.stdout.splitlines() if ln.strip()}
				r = cls.__max_ancestor_semver(tag_shas, ancs, head_sha)
		return r
	# 2026-12-31
	# "Enforce Magento PHPStan and IDEA receipts across release and close gates":
	# https://github.com/dmitry-ai/harness/issues/1453
	# @used-by :meth:`MagentoReleaseVerificationPolicy.__has_matching_receipt()`
	# @used-by :meth:`MagentoReleaseVerificationPolicy.__verified_file_shas()`
	@staticmethod
	def __read_json_dict(fp: Path) -> Mapping[str, Any] | None:
		try:
			raw = json.loads(fp.read_text(encoding='utf-8'))
			r: Mapping[str, Any] | None = raw if isinstance(raw, Mapping) else None
		except (OSError, ValueError):
			r = None
		return r
	# 2026-12-31
	# "Support per-file Magento verification receipts in release and close gates":
	# https://github.com/dmitry-ai/harness/issues/1472
	# @used-by :meth:`MagentoReleaseVerificationPolicy.__prev_ancestor_semver_tag()`
	@classmethod
	def __read_local_tag_shas(cls, repo_p: Path) -> dict[str, str]:
		proc = cls.__git_read(repo_p, 'for-each-ref', '--format=%(objectname)\t%(*objectname)\t%(refname:short)', 'refs/tags')
		out: dict[str, str] = {}
		if 0 == proc.returncode:
			for line in proc.stdout.splitlines():
				parts = line.split('\t')
				if 3 == len(parts) and parts[2].strip():
					target_sha = parts[1].strip() or parts[0].strip()
					if target_sha:
						out[parts[2].strip()] = target_sha
		return out
	# 2027-01-01
	# "Enforce PHPStan release verification across Strict, Freestyle, and Emergency modes":
	# https://github.com/dmitry-ai/harness/issues/1656
	# @used-by :meth:`MagentoReleaseVerificationPolicy.verify_release_receipts()`
	@classmethod
	def __resolve_release_mode(cls, repo_p: Path, project_root: Path | str | None, skip_cfg: tuple[bool, str]) -> tuple[str, bool]:
		from Df.Harness.Aspect.StageAdapter import StageAdapter
		skip_em, reason = skip_cfg
		pol_root = Path(project_root).resolve() if None is not project_root else repo_p
		pol = StageAdapter.resolve_live_policy(pol_root)
		is_em = None is not pol and pol.is_emergency()
		if is_em and skip_em:
			if not reason:
				raise ValueError('--skip-verify-emergency requires a non-empty --reason audit rationale')
			r = ('emergency_bypass', False)
		elif skip_em:
			raise RuntimeError('--skip-verify-emergency requires active Emergency Mode (TurnAspectPolicy.is_emergency())')
		elif is_em:
			r = ('emergency', False)
		elif None is not pol and ((pol.is_freestyle() and (not pol.is_intrinsic_freestyle())) or pol.grants_aspect(cls.ASPECT_ID, 'any')):
			r = ('freestyle_or_waived', False)
		else:
			r = ('strict', True)
		return r
	# 2027-01-01
	# "Enforce PHPStan release verification across Strict, Freestyle, and Emergency modes":
	# https://github.com/dmitry-ai/harness/issues/1656
	# @used-by :meth:`MagentoReleaseVerificationPolicy.__ensure_phpstan_verified()`
	@staticmethod
	def __run_phpstan_autorun(repo_p: Path, targets: tuple[Path, ...], route_cfg: tuple[Path | str | None, Path | str | None, Callable[..., Mapping[str, Any]] | None]) -> None:
		project_root, m_latest_root, runner_fn = route_cfg
		eff_ml = MagentoWorkspaceRouter.DEFAULT_M_LATEST if None is m_latest_root else m_latest_root
		m_ctx, _ = MagentoWorkspaceRouter.resolve_targets((repo_p,), project_root=None, m_latest_root=eff_ml, require_idea=False)
		eff_proj = None if None is not m_ctx else project_root
		if None is not runner_fn:
			res = runner_fn(targets, project_root=eff_proj, m_latest_root=eff_ml)
		else:
			from Df.Apps.Magento.Verify.PhpStanRunner import PhpStanRunner
			res = PhpStanRunner(opts={'m_latest_root': eff_ml, 'project_root': eff_proj}).run_targets(targets)
		if not isinstance(res, Mapping) or True is not res.get('valid'):
			errs = list(res.get('errors') or ()) if isinstance(res, Mapping) else []
			probs = list(res.get('problems') or ()) if isinstance(res, Mapping) else []
			detail = '; '.join((str(e) for e in errs[:3])) or (f'{len(probs)} PHPStan problem(s)' if probs else 'invalid PHPStan result')
			raise RuntimeError(f'Magento module {repo_p} failed automatic PHPStan release verification: {detail}')
	# 2026-12-31
	# "Support per-file Magento verification receipts in release and close gates":
	# https://github.com/dmitry-ai/harness/issues/1472
	# @used-by :meth:`MagentoReleaseVerificationPolicy.__ensure_idea_verified()`
	# @used-by :meth:`MagentoReleaseVerificationPolicy.__missing_phpstan_targets()`
	# @used-by :meth:`MagentoReleaseVerificationPolicy.missing_receipt_errors()`
	@classmethod
	def __scoped_php_files(cls, repo_p: Path, commit_sha: str | None) -> list[Path] | None:
		r: list[Path] | None = None
		if (repo_p / '.git').exists():
			if None is not commit_sha and str(commit_sha).strip():
				proc = cls.__git_read(repo_p, '-c', 'core.quotePath=false', 'diff-tree', '--root', '--no-commit-id', '--name-only', '--diff-filter=ACMR', '-r', str(commit_sha).strip())
				r = cls.__filter_existing_php(repo_p, proc.stdout) if 0 == proc.returncode else None
			elif None is not (prev_tag := cls.__prev_ancestor_semver_tag(repo_p)):
				proc = cls.__git_read(repo_p, '-c', 'core.quotePath=false', 'diff', '--name-only', '--diff-filter=ACMR', f'{prev_tag}..HEAD')
				r = cls.__filter_existing_php(repo_p, proc.stdout) if 0 == proc.returncode else None
		return r
	# 2026-12-31
	# "Support per-file Magento verification receipts in release and close gates":
	# https://github.com/dmitry-ai/harness/issues/1472
	# @used-by :meth:`MagentoReleaseVerificationPolicy.__ensure_idea_verified()`
	# @used-by :meth:`MagentoReleaseVerificationPolicy.missing_receipt_errors()`
	@classmethod
	def __scoped_receipt_error(cls, wss: Sequence[Path], repo_p: Path, spec: tuple[str, Callable[[Mapping[str, Any]], bool], str, str], scoped: list[Path] | None) -> str | None:
		tool, pred, req_label, cli_cmd = spec
		if None is scoped:
			r: str | None = f'Missing or stale {tool} receipt ({req_label}) for {repo_p.as_posix()}; run harness.py {cli_cmd} "{repo_p.as_posix()}"'
		elif not scoped:
			r = None
		else:
			shas = cls.__verified_file_shas(wss, tool, pred)
			missing = [fp for fp in scoped if MagentoWorktreeAnalysisSandbox.file_sha256(fp) not in shas]
			r = cls.__format_scoped_error(repo_p, spec, missing) if missing else None
		return r
	# 2026-12-31
	# "Support per-file Magento verification receipts in release and close gates":
	# https://github.com/dmitry-ai/harness/issues/1472
	# @used-by :meth:`MagentoReleaseVerificationPolicy.__verified_file_shas()`
	@staticmethod
	def __valid_file_sha(doc: Mapping[str, Any] | None, tool: str, pred: Callable[[Mapping[str, Any]], bool]) -> str | None:
		fsha = doc.get('file_sha256') if isinstance(doc, Mapping) else None
		ok = isinstance(fsha, str) and bool(fsha) and True is doc.get('valid') and tool == doc.get('tool') and pred(doc)
		return fsha if ok else None
	# 2026-12-31
	# "Support per-file Magento verification receipts in release and close gates":
	# https://github.com/dmitry-ai/harness/issues/1472
	# @used-by :meth:`MagentoReleaseVerificationPolicy.__missing_phpstan_targets()`
	# @used-by :meth:`MagentoReleaseVerificationPolicy.__scoped_receipt_error()`
	@classmethod
	def __verified_file_shas(cls, wss: Sequence[Path], tool: str, pred: Callable[[Mapping[str, Any]], bool]) -> set[str]:
		shas: set[str] = set()
		for ws in wss:
			rdir = ws / 'ꘖ/data/magento-verify-receipts'
			if rdir.is_dir():
				for fp in sorted(rdir.glob(f'{tool}-file-*.json'), key=lambda p: p.name.lower()):
					if None is not (fsha := cls.__valid_file_sha(cls.__read_json_dict(fp), tool, pred)):
						shas.add(fsha)
		return shas
	# 2026-12-31
	# "Enforce Magento PHPStan and IDEA receipts across release and close gates":
	# https://github.com/dmitry-ai/harness/issues/1453
	# 2026-12-31
	# "Support per-file Magento verification receipts in release and close gates":
	# https://github.com/dmitry-ai/harness/issues/1472
	# @used-by :meth:`Df.Harness.Git.IssueCloseVerifier.IssueCloseVerifier.__run_magento_release_checks()`
	@classmethod
	def audit_verification_receipts(cls, repo: Path | str, *, project_root: Path | str | None=None, commit_sha: str | None=None) -> str | None:
		errs = cls.missing_receipt_errors(repo, project_root=project_root, commit_sha=commit_sha)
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
	# 2026-12-31
	# "Support per-file Magento verification receipts in release and close gates":
	# https://github.com/dmitry-ai/harness/issues/1472
	# @used-by :meth:`MagentoReleaseVerificationPolicy.audit_verification_receipts()`
	# @used-by tests/201–220/201.py::T201::t1
	# @used-by tests/201–220/201.py::T201::t5
	# @used-by tests/201–220/201.py::T201::t6
	# @used-by tests/201–220/201.py::T201::t7
	@classmethod
	def missing_receipt_errors(cls, repo: Path | str, *, project_root: Path | str | None=None, m_latest_root: Path | str | None=None, commit_sha: str | None=None) -> list[str]:
		repo_p, errs = (Path(repo).resolve(), [])
		if ComposerModuleLocator.is_magento_composer_module(repo_p) and cls.__has_php_files(repo_p):
			wss, want_sha = (cls.__candidate_workspaces(repo_p, project_root, m_latest_root), MagentoWorktreeAnalysisSandbox.tree_sha256(repo_p))
			specs = (('magento_phpstan', cls.__phpstan_level_ok, f'level >= {cls.MIN_PHPSTAN_LEVEL}', 'magento-phpstan-check'), ('magento_idea_inspect', cls.__idea_severity_ok, f'min_severity <= {cls.MIN_IDEA_SEVERITY}', 'magento-idea-inspect'))
			need = [sp for sp in specs if not cls.__has_matching_receipt(wss, sp[0], want_sha, sp[1])]
			scoped = cls.__scoped_php_files(repo_p, commit_sha) if need else None
			errs.extend((err for sp in need if None is not (err := cls.__scoped_receipt_error(wss, repo_p, sp, scoped))))
		return errs
	# 2027-01-01
	# "Enforce PHPStan release verification across Strict, Freestyle, and Emergency modes":
	# https://github.com/dmitry-ai/harness/issues/1656
	# @used-by :meth:`Df.Apps.Magento.ModuleRelease.ModuleReleaseSpecification.ModuleReleaseSpecification.validate_github_release()`
	# @used-by tests/201–220/201.py::T201::t10
	# @used-by tests/201–220/201.py::T201::t9
	@classmethod
	def verify_release_receipts(cls, repo: Path | str, *, project_root: Path | str | None=None, m_latest_root: Path | str | None=None, **opts: Any) -> dict[str, Any]:
		bad = sorted(set(opts) - {'phpstan_runner_fn', 'skip_verify_emergency', 'skip_verify_reason'})
		if bad:
			raise TypeError(f"Unexpected verify_release_receipts() keyword(s): {', '.join(bad)}")
		repo_p = Path(repo).resolve()
		skip_em, reason = (bool(opts.get('skip_verify_emergency', False)), str(opts.get('skip_verify_reason') or '').strip())
		if (not ComposerModuleLocator.is_magento_composer_module(repo_p)) or (not cls.__has_php_files(repo_p)):
			r: dict[str, Any] = {'mode': 'skipped_non_php', 'phpstan_autorun': False, 'skip_verify_emergency': False}
		else:
			mode, req_idea = cls.__resolve_release_mode(repo_p, project_root, (skip_em, reason))
			if 'emergency_bypass' == mode:
				r = {'mode': mode, 'phpstan_autorun': False, 'skip_verify_emergency': True, 'skip_verify_reason': reason}
			else:
				wss = cls.__candidate_workspaces(repo_p, project_root, m_latest_root)
				ran = cls.__ensure_phpstan_verified(repo_p, wss, (project_root, m_latest_root, opts.get('phpstan_runner_fn')))
				if req_idea:
					cls.__ensure_idea_verified(repo_p, wss)
				r = {'mode': mode, 'phpstan_autorun': ran, 'skip_verify_emergency': False}
		return r