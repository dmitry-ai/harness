# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Sequence
from pathlib import Path
from typing import Any
from Df.Apps.Magento.Common.ComposerModuleLocator import ComposerModuleLocator
from Df.Apps.Magento.Common.MagentoWorkspaceRouter import MagentoWorkspaceRouter
from Df.Harness.Idea.ProjectDetector import ProjectDetector
import re
_PHP_USE_RE = re.compile(r'(?m)^\s*use\s+[A-Za-z_\\]')
# 2026-12-30
# "Add Composer worktree bootstrap and import pre-warming to PhpUnitDurationGate":
# https://github.com/dmitry-ai/harness/issues/1421
class PhpUnitWorktreeBootstrap:
	# 2027-01-01
	# "Refactor phpunit_worktree_bootstrap.php into PhpUnitWorktreeBootstrap class":
	# https://github.com/dmitry-ai/harness/issues/1654
	__BOOTSTRAP_PHP = Path(__file__).resolve().parents[1] / 'Php/PhpUnitWorktreeBootstrap.php'
	# 2026-12-30
	# "Add Composer worktree bootstrap and import pre-warming to PhpUnitDurationGate":
	# https://github.com/dmitry-ai/harness/issues/1421
	# @used-by :meth:`PhpUnitWorktreeBootstrap.resolve_bootstrap()`
	# @used-by :meth:`PhpUnitWorktreeBootstrap.resolve_magento_root()`
	@staticmethod
	def __find_module(target: Path, stop_at: Path | None=None) -> tuple[Path, str] | None:
		base = target if target.is_dir() else target.parent
		stop = stop_at.resolve() if None is not stop_at else None
		r: tuple[Path, str] | None = None
		for cand in (base, *base.parents):
			resolved = cand.resolve()
			if None is not stop and resolved == stop:
				break
			mf = ComposerModuleLocator.read_manifest(resolved)
			pkg = str(mf.get('name') or '').strip().lower() if isinstance(mf, dict) else ''
			if '/' in pkg:
				r = (resolved, pkg)
				break
		return r
	# 2026-12-30
	# "Add Composer worktree bootstrap and import pre-warming to PhpUnitDurationGate":
	# https://github.com/dmitry-ai/harness/issues/1421
	# @used-by :meth:`PhpUnitWorktreeBootstrap.resolve_bootstrap()`
	@staticmethod
	def __has_php_imports(target: Path) -> bool:
		r = False
		if target.is_file() and '.php' == target.suffix.lower():
			try:
				r = None is not _PHP_USE_RE.search(target.read_text(encoding='utf-8', errors='replace'))
			except OSError:
				r = False
		return r
	# 2026-12-30
	# "Add Composer worktree bootstrap and import pre-warming to PhpUnitDurationGate":
	# https://github.com/dmitry-ai/harness/issues/1421
	# @used-by :meth:`PhpUnitWorktreeBootstrap.resolve_magento_root()`
	@staticmethod
	def __m_latest_magento_root(m_latest_root: Path | str | None, phpunit_candidates: Sequence[str]) -> Path | None:
		base = Path(MagentoWorkspaceRouter.DEFAULT_M_LATEST if None is m_latest_root else m_latest_root)
		r: Path | None = None
		if base.exists():
			pctx = ProjectDetector.detect_context(base)
			for cand in pctx.website_roots:
				if any(((cand / rel).is_file() for rel in phpunit_candidates)):
					r = cand.resolve()
					break
		return r
	# 2026-12-30
	# "Add Composer worktree bootstrap and import pre-warming to PhpUnitDurationGate":
	# https://github.com/dmitry-ai/harness/issues/1421
	# @used-by :meth:`Df.Apps.Magento.Verify.PhpUnitDurationGate.PhpUnitDurationGate.__build_command()`
	# @used-by tests/81–100/92.py::T92::t11
	@classmethod
	def resolve_bootstrap(cls, target: Path, magento_root: Path | None, opts: dict[str, Any]) -> tuple[Path | None, dict[str, str]]:
		explicit_boot, cfg = (opts.get('bootstrap'), opts.get('config_xml'))
		if None is not explicit_boot:
			r: tuple[Path | None, dict[str, str]] = (Path(explicit_boot).resolve(), {})
		elif None is not cfg or None is magento_root or (not (magento_root / 'vendor/autoload.php').is_file()):
			r = (None, {})
		else:
			mod = cls.__find_module(target, stop_at=magento_root)
			if None is not mod or cls.__has_php_imports(target):
				env = {'DF_PHPUNIT_MAGENTO_ROOT': str(magento_root.resolve()), 'DF_PHPUNIT_TARGET_FILE': str(target.resolve())}
				if None is not mod:
					env['DF_PHPUNIT_WORKTREE_ROOT'], env['DF_PHPUNIT_PACKAGE_NAME'] = (str(mod[0]), mod[1])
				r = (cls.__BOOTSTRAP_PHP.resolve(), env)
			else:
				r = ((magento_root / 'vendor/autoload.php').resolve(), {})
		return r
	# 2026-12-30
	# "Add Composer worktree bootstrap and import pre-warming to PhpUnitDurationGate":
	# https://github.com/dmitry-ai/harness/issues/1421
	# @used-by :meth:`Df.Apps.Magento.Verify.PhpUnitDurationGate.PhpUnitDurationGate.__build_command()`
	# @used-by tests/81–100/92.py::T92::t11
	@classmethod
	def resolve_magento_root(cls, target: Path, explicit: Path | str | None, phpunit_candidates: Sequence[str], *, m_latest_root: Path | str | None=None) -> Path | None:
		r: Path | None = Path(explicit).resolve() if None is not explicit else None
		if None is r:
			base = target if target.is_dir() else target.parent
			for cand in (base, *base.parents):
				if any(((cand / rel).is_file() for rel in phpunit_candidates)):
					r = cand.resolve()
					break
		if None is r and None is not cls.__find_module(target):
			r = cls.__m_latest_magento_root(m_latest_root, phpunit_candidates)
		return r