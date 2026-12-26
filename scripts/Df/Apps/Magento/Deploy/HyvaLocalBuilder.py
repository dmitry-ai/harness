# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any
from Df.Apps.Magento.Deploy.AffectedThemeSelector import AffectedThemeSelector
import hashlib
import shutil
import subprocess
# 2026-12-26 "Implement local Hyva Tailwind build and opt-in Magento deploy bypass flags": https://github.com/dmitry-ai/harness/issues/988
class HyvaLocalBuilder:
	# 2026-12-26 "Implement local Hyva Tailwind build and opt-in Magento deploy bypass flags": https://github.com/dmitry-ai/harness/issues/988
	# @used-by :meth:`HyvaLocalBuilder.build_changed_themes()`
	@classmethod
	def __build_one_theme(cls, store_root: Path, code: str, builder_fn: Callable[[Path, str], Mapping[str, bytes]] | None, remote_files: Mapping[str, Any]) -> tuple[tuple[str, str] | None, dict[str, bytes]]:
		css_rel = f'app/design/frontend/{code}/web/css/styles.css'
		cls.__safe_theme_path(store_root, css_rel)
		rem_raw = remote_files.get(css_rel)
		old_sha = cls.__sha256(cls.__normalize_lf(rem_raw)) if None is not rem_raw else ''
		built = dict(builder_fn(store_root, code) or {}) if None is not builder_fn else cls.run_local_tailwind(store_root, code)
		norm_built = {str(k): cls.__normalize_lf(v) for k, v in sorted(built.items())}
		new_bytes = norm_built.get(css_rel) or next((b for k, b in sorted(norm_built.items()) if k.lower().endswith('.css')), b'')
		new_sha = cls.__sha256(new_bytes)
		pair = (old_sha, new_sha) if (old_sha or new_sha) else None
		changed = norm_built if norm_built and ((not old_sha) or old_sha != new_sha) else {}
		return (pair, changed)
	# 2026-12-26 "Implement local Hyva Tailwind build and opt-in Magento deploy bypass flags": https://github.com/dmitry-ai/harness/issues/988
	# @used-by :meth:`HyvaLocalBuilder.build_changed_themes()`
	# @used-by :meth:`HyvaLocalBuilder.needs_static_topology()`
	@staticmethod
	def __is_test_path(low: str) -> bool:
		return any((seg in ('test', 'tests') for seg in low.split('/')))
	# 2026-12-26 "Implement local Hyva Tailwind build and opt-in Magento deploy bypass flags": https://github.com/dmitry-ai/harness/issues/988
	# @used-by :meth:`HyvaLocalBuilder.__build_one_theme()`
	# @used-by :meth:`HyvaLocalBuilder.run_local_tailwind()`
	@staticmethod
	def __normalize_lf(raw: Any) -> bytes:
		b = raw if isinstance(raw, bytes) else str(raw or '').encode('utf-8')
		return b.replace(b'\r\n', b'\n').replace(b'\r', b'\n')
	# 2026-12-26 "Implement local Hyva Tailwind build and opt-in Magento deploy bypass flags": https://github.com/dmitry-ai/harness/issues/988
	# @used-by :meth:`HyvaLocalBuilder.__build_one_theme()`
	# @used-by :meth:`HyvaLocalBuilder.run_local_tailwind()`
	@staticmethod
	def __safe_theme_path(store_root: Path, rel: str) -> Path:
		base = store_root.resolve()
		target = (base / rel).resolve()
		if not target.is_relative_to(base):
			raise ValueError(f'Unsafe Hyva theme path outside store root: {rel!r}')
		return target
	# 2026-12-26 "Implement local Hyva Tailwind build and opt-in Magento deploy bypass flags": https://github.com/dmitry-ai/harness/issues/988
	# @used-by :meth:`HyvaLocalBuilder.__build_one_theme()`
	@staticmethod
	def __sha256(data: bytes) -> str:
		return hashlib.sha256(data).hexdigest() if data else ''
	# 2026-12-26 "Implement local Hyva Tailwind build and opt-in Magento deploy bypass flags": https://github.com/dmitry-ai/harness/issues/988
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator._build_execution_plan()`
	# @used-by tests/21–40/40.py::T40::t1
	@classmethod
	def build_changed_themes(cls, store_root: Path, topology: Mapping[str, Any], uploads: Mapping[str, bytes], deletes: Sequence[str], *, builder_fn: Callable[[Path, str], Mapping[str, bytes]] | None=None, dry_run: bool=False, remote_files: Mapping[str, Any] | None=None) -> tuple[dict[str, tuple[str, str]], dict[str, bytes]]:
		paths = [p for p in sorted(set(uploads).union(deletes)) if not cls.__is_test_path(str(p).replace('\\', '/').lstrip('/').lower())]
		sel = AffectedThemeSelector.select(topology, paths)
		hashes, extra, rem = ({}, {}, remote_files or {})
		if sel['hyva_build_themes'] and (None is not builder_fn or (not dry_run)):
			for code in sel['hyva_build_themes']:
				pair, changed = cls.__build_one_theme(store_root, code, builder_fn, rem)
				if None is not pair:
					hashes[code] = pair
				extra.update(changed)
		return (hashes, extra)
	# 2026-12-26 "Implement local Hyva Tailwind build and opt-in Magento deploy bypass flags": https://github.com/dmitry-ai/harness/issues/988
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator._capture_preflight()`
	# @used-by tests/21–40/40.py::T40::t2
	@classmethod
	def needs_static_topology(cls, paths: Sequence[str]) -> bool:
		r = False
		for raw in paths:
			low = str(raw or '').replace('\\', '/').lstrip('/').lower()
			if (not low) or cls.__is_test_path(low):
				continue
			if low.startswith('lib/web/') or ('/i18n/' in f'/{low}' and low.endswith('.csv')) or low.endswith(('.css', '.js', '.less', '.phtml')) or ('/web/' in f'/{low}' and (low.startswith('app/design/') or '/view/' in f'/{low}')):
				r = True
				break
		return r
	# 2026-12-26 "Implement local Hyva Tailwind build and opt-in Magento deploy bypass flags": https://github.com/dmitry-ai/harness/issues/988
	# @used-by :meth:`HyvaLocalBuilder.__build_one_theme()`
	# @used-by tests/21–40/40.py::T40::t7
	@classmethod
	def run_local_tailwind(cls, store_root: Path, code: str, *, runner_fn: Callable[..., Any] | None=None) -> dict[str, bytes]:
		tw_dir = cls.__safe_theme_path(store_root, f'app/design/frontend/{code}/web/tailwind')
		css_rel = f'app/design/frontend/{code}/web/css/styles.css'
		css_p = cls.__safe_theme_path(store_root, css_rel)
		if not tw_dir.is_dir():
			r: dict[str, bytes] = {}
		else:
			npm_exe = shutil.which('npm') or ('npm' if None is not runner_fn else '')
			if not npm_exe:
				raise RuntimeError('HYVA_NPM_NOT_FOUND: npm executable not found on PATH')
			proc = (runner_fn or subprocess.run)([npm_exe, 'run', 'build-prod'], capture_output=True, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0), cwd=str(tw_dir), encoding='utf-8', stdin=subprocess.DEVNULL, text=True, timeout=300)
			if 0 != int(getattr(proc, 'returncode', 1)):
				raise RuntimeError(f"HYVA_TAILWIND_BUILD_FAILED ({code}): {getattr(proc, 'stderr', '') or getattr(proc, 'stdout', '')}")
			r = {css_rel: cls.__normalize_lf(css_p.read_bytes())} if css_p.is_file() else {}
		return r
