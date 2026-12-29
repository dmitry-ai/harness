# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Sequence
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from agent_tools.storage import locked, replace_bytes
import hashlib
import json
# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
class PayloadWorkspace:
	__BINARY_SUFFIXES = frozenset({'.avif', '.bmp', '.eot', '.gif', '.gz', '.ico', '.jpeg', '.jpg', '.otf', '.pdf', '.png', '.tar', '.ttf', '.webp', '.woff', '.woff2', '.zip'})
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`PayloadWorkspace.load()`
	# @used-by tests/121–140/125.py::T125::t6
	def __init__(self, project_root: Path, payload_dir: Path, uploads: dict[str, Path], delete_paths: tuple[str, ...]) -> None:
		self.__project_root = project_root
		self.__payload_dir = payload_dir
		self.__uploads = uploads
		self.__delete_paths = delete_paths
		self.__rollback_root = project_root / '\ua616/data/deploy/rollback-blobs'
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`PayloadWorkspace.read_upload_bytes()`
	@classmethod
	def __is_binary_bytes(cls, rel_path: str, raw: bytes) -> bool:
		return Path(rel_path).suffix.lower() in cls.__BINARY_SUFFIXES or b'\x00' in raw[:8192]
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`PayloadWorkspace.load()`
	@classmethod
	def __load_delete_paths(cls, payload_dir: Path) -> tuple[str, ...]:
		del_file = payload_dir / 'delete.json'
		r: tuple[str, ...] = ()
		if del_file.is_file():
			raw = json.loads(del_file.read_text(encoding='utf-8-sig'))
			items = raw.get('delete') if isinstance(raw, dict) else raw
			if not isinstance(items, list):
				raise ValueError(f'delete.json must be a JSON list or {{"delete": [...]}}: {del_file}')
			r = tuple(sorted(dict.fromkeys((cls.normalize_rel_path(str(x)) for x in items if str(x or '').strip()))))
		return r
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`PayloadWorkspace.build_rollback_payload()`
	# @used-by :meth:`PayloadWorkspace.load_rollback_manifest()`
	# @used-by :meth:`PayloadWorkspace.save_rollback_blob()`
	def __rollback_run_dir(self, run_id: str) -> Path:
		clean = str(run_id or '').strip()
		if not clean or any((ch in clean for ch in ('/', '\\', '..', '\x00'))):
			raise ValueError(f'Unsafe run_id: {run_id!r}')
		return self.__rollback_root / clean
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`PayloadWorkspace.load()`
	@classmethod
	def __scan_uploads(cls, files_dir: Path) -> dict[str, Path]:
		out: dict[str, Path] = {}
		if files_dir.is_dir():
			base = files_dir.resolve()
			for entry in sorted(base.rglob('*'), key=lambda p: p.as_posix()):
				if entry.is_symlink():
					raise ValueError(f'Symlink prohibited inside staging files/: {entry}')
				if entry.is_file():
					resolved = entry.resolve()
					if not resolved.is_relative_to(base):
						raise ValueError(f'Staged file escapes files/ root: {entry}')
					rel = cls.normalize_rel_path(resolved.relative_to(base).as_posix())
					out[rel] = resolved
		return out
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator._rollback()`
	# @used-by tests/121–140/129.py::T129::t4
	# @used-by tests/1–20/7.py::T7::t4
	def build_rollback_payload(self, run_id: str, target_dir: Path | str) -> Path:
		manifest = self.load_rollback_manifest(run_id)
		out_dir = Path(target_dir).resolve()
		files_dir = out_dir / 'files'
		files_dir.mkdir(parents=True, exist_ok=True)
		deletes: list[str] = []
		run_dir = self.__rollback_run_dir(run_id)
		for rel, meta in sorted((manifest.get('blobs') or {}).items()):
			if meta.get('existed'):
				blob = run_dir / 'blobs' / str(meta['blob_file'])
				dest = files_dir / rel
				dest.parent.mkdir(parents=True, exist_ok=True)
				# 2026-12-29
				# "Enforce try..finally RAII cleanup in SshPosixTransport and atomic writes in PayloadWorkspace":
				# https://github.com/dmitry-ai/harness/issues/1231
				replace_bytes(dest, blob.read_bytes())
			else:
				deletes.append(rel)
		replace_bytes(out_dir / 'delete.json', (json.dumps(sorted(deletes), ensure_ascii=False, indent='\t') + '\n').encode('utf-8'))
		return out_dir
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`Df.Apps.Magento.Cli.MagentoCliAdapter.MagentoCliAdapter.__exec_deploy_stage()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDbPrivilegePreflight.MagentoDbPrivilegePreflight.capture()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDbPrivilegePreflight.MagentoDbPrivilegePreflight.save_preflight_rollback()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDbPrivilegePreflight.MagentoDbPrivilegePreflight.should_skip_db()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator.__build_owned_touches()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator.__build_remote_plan()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator._build_execution_plan()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator._rollback()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.PayloadProvenanceValidator.PayloadProvenanceValidator.compute_non_git_digests()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.PayloadProvenanceValidator.PayloadProvenanceValidator.validate_safety()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.PayloadProvenanceValidator.PayloadProvenanceValidator.validate_workspace()`
	# @used-by tests/1–20/7.py::T7::t4
	@property
	def delete_paths(self) -> tuple[str, ...]:
		return self.__delete_paths
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`Df.Apps.Magento.Cli.MagentoCliAdapter.MagentoCliAdapter.__exec_deploy_stage()`
	# @used-by :meth:`Df.Apps.Magento.Cli.MagentoCliAdapter.MagentoCliAdapter.collect_non_git_digests()`
	# @used-by :meth:`Df.Apps.Magento.Cli.MagentoCliAdapter.MagentoCliAdapter.exec_verify_local()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator._rollback()`
	# @used-by :meth:`Df.Harness.Deploy.AbstractDeployOrchestrator.AbstractDeployOrchestrator.deploy()`
	# @used-by tests/101–120/118.py::T118::t3
	# @used-by tests/101–120/118.py::T118::t5
	# @used-by tests/101–120/118.py::T118::t7
	# @used-by tests/121–140/129.py::T129::t4
	# @used-by tests/1–20/15.py::T15::t10
	# @used-by tests/1–20/15.py::T15::t11
	# @used-by tests/1–20/15.py::T15::t12
	# @used-by tests/1–20/15.py::T15::t14
	# @used-by tests/1–20/15.py::T15::t15
	# @used-by tests/1–20/15.py::T15::t16
	# @used-by tests/1–20/15.py::T15::t2
	# @used-by tests/1–20/15.py::T15::t3
	# @used-by tests/1–20/15.py::T15::t9
	# @used-by tests/1–20/7.py::T7::t10
	# @used-by tests/1–20/7.py::T7::t13
	# @used-by tests/1–20/7.py::T7::t14
	# @used-by tests/1–20/7.py::T7::t16
	# @used-by tests/1–20/7.py::T7::t4
	# @used-by tests/1–20/7.py::T7::t7
	# @used-by tests/1–20/7.py::T7::t8
	# @used-by tests/1–20/7.py::T7::t9
	# @used-by tests/21–40/30.py::T30::t10
	# @used-by tests/21–40/30.py::T30::t11
	# @used-by tests/21–40/30.py::T30::t12
	# @used-by tests/21–40/30.py::T30::t13
	# @used-by tests/21–40/30.py::T30::t14
	# @used-by tests/21–40/30.py::T30::t15
	# @used-by tests/21–40/30.py::T30::t2
	# @used-by tests/21–40/30.py::T30::t3
	# @used-by tests/21–40/30.py::T30::t5
	# @used-by tests/21–40/30.py::T30::t6
	# @used-by tests/21–40/30.py::T30::t7
	# @used-by tests/21–40/30.py::T30::t8
	# @used-by tests/21–40/30.py::T30::t9
	# @used-by tests/21–40/32.py::T32::t11
	# @used-by tests/21–40/32.py::T32::t5
	# @used-by tests/21–40/32.py::T32::t7
	# @used-by tests/21–40/39.py::T39::t11
	# @used-by tests/21–40/40.py::T40::t1
	# @used-by tests/21–40/40.py::T40::t10
	# @used-by tests/21–40/40.py::T40::t13
	# @used-by tests/21–40/40.py::T40::t14
	# @used-by tests/21–40/40.py::T40::t15
	# @used-by tests/21–40/40.py::T40::t2
	# @used-by tests/21–40/40.py::T40::t7
	# @used-by tests/21–40/40.py::T40::t8
	# @used-by tests/81–100/95.py::T95::t5
	@classmethod
	def load(cls, project_root: Path | str, payload_dir: Path | str) -> PayloadWorkspace:
		root = Path(project_root).resolve()
		pdir = Path(payload_dir).resolve()
		if not pdir.is_dir():
			raise FileNotFoundError(f'Missing payload workspace directory: {pdir}')
		uploads = cls.__scan_uploads(pdir / 'files')
		deletes = cls.__load_delete_paths(pdir)
		overlap = sorted(set(uploads).intersection(deletes))
		if overlap:
			raise ValueError(f'Paths appear in both F+ uploads and F- deletes: {overlap[:5]}')
		return cls(root, pdir, uploads, deletes)
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`PayloadWorkspace.build_rollback_payload()`
	# @used-by :meth:`PayloadWorkspace.save_rollback_blob()`
	# @used-by tests/21–40/40.py::T40::t7
	def load_rollback_manifest(self, run_id: str) -> dict[str, Any]:
		mfile = self.__rollback_run_dir(run_id) / 'manifest.json'
		r: dict[str, Any] = {'blobs': {}, 'run_id': run_id, 'schema_version': 1}
		if mfile.is_file():
			try:
				doc = json.loads(mfile.read_text(encoding='utf-8'))
				if isinstance(doc, dict):
					r = doc
			except (OSError, ValueError):
				pass
		return r
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`Df.Apps.Magento.Cli.MagentoCliAdapter.MagentoCliAdapter.__read_staged_files()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.ComposerBypassEvaluator.ComposerBypassEvaluator.__has_complete_release_fileset()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.ComposerBypassEvaluator.ComposerBypassEvaluator.__normalize_release_paths()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.VendorOverlayRestorer.VendorOverlayRestorer.__overlay_package()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.VendorOverlayRestorer.VendorOverlayRestorer.__parse_gitignore_inversions()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.VendorOverlayRestorer.VendorOverlayRestorer.list_whitelisted_overlays()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.VendorOverlayRestorer.VendorOverlayRestorer.load_overlay_bytes()`
	# @used-by :meth:`Df.Harness.Deploy.ProvenanceValidationOptions.ProvenanceValidationOptions.normalize_env_path()`
	# @used-by :meth:`Df.Harness.Deploy.SshPosixTransport.SshPosixTransport.assert_relative_target()`
	# @used-by :meth:`PayloadWorkspace.__load_delete_paths()`
	# @used-by :meth:`PayloadWorkspace.__scan_uploads()`
	# @used-by :meth:`PayloadWorkspace.read_upload_bytes()`
	# @used-by :meth:`PayloadWorkspace.save_rollback_blob()`
	# @used-by :meth:`PayloadWorkspace.stage_files()`
	# @used-by tests/1–20/7.py::T7::t12
	@staticmethod
	def normalize_rel_path(raw: str) -> str:
		norm = str(raw or '').strip().replace('\\', '/')
		while norm.startswith('./'):
			norm = norm[2:]
		parts = norm.split('/') if norm else []
		if not norm or norm.startswith('/') or '\x00' in norm or '' in parts or '..' in parts or '.' in parts or (2 <= len(norm) and ':' == norm[1]):
			raise ValueError(f'Unsafe relative payload path: {raw!r}')
		return norm
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by tests/1–20/7.py::T7::t14
	@property
	def payload_dir(self) -> Path:
		return self.__payload_dir
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`Df.Apps.Magento.Cli.MagentoCliAdapter.MagentoCliAdapter.__exec_deploy_stage()`
	# @used-by :meth:`Df.Apps.Magento.Cli.MagentoCliAdapter.MagentoCliAdapter.exec_verify_local()`
	# @used-by :meth:`Df.Harness.Deploy.AbstractDeployOrchestrator.AbstractDeployOrchestrator.deploy()`
	# @used-by tests/101–120/118.py::T118::t3
	# @used-by tests/101–120/118.py::T118::t7
	# @used-by tests/1–20/15.py::T15::t10
	# @used-by tests/1–20/15.py::T15::t12
	# @used-by tests/1–20/15.py::T15::t14
	# @used-by tests/1–20/15.py::T15::t15
	# @used-by tests/1–20/15.py::T15::t16
	# @used-by tests/1–20/15.py::T15::t9
	# @used-by tests/1–20/7.py::T7::t10
	# @used-by tests/1–20/7.py::T7::t13
	# @used-by tests/1–20/7.py::T7::t16
	# @used-by tests/1–20/7.py::T7::t7
	# @used-by tests/1–20/7.py::T7::t8
	# @used-by tests/1–20/7.py::T7::t9
	# @used-by tests/21–40/30.py::T30::t10
	# @used-by tests/21–40/30.py::T30::t11
	# @used-by tests/21–40/30.py::T30::t12
	# @used-by tests/21–40/30.py::T30::t13
	# @used-by tests/21–40/30.py::T30::t14
	# @used-by tests/21–40/30.py::T30::t15
	# @used-by tests/21–40/30.py::T30::t2
	# @used-by tests/21–40/30.py::T30::t3
	# @used-by tests/21–40/30.py::T30::t5
	# @used-by tests/21–40/30.py::T30::t6
	# @used-by tests/21–40/30.py::T30::t7
	# @used-by tests/21–40/30.py::T30::t8
	# @used-by tests/21–40/30.py::T30::t9
	# @used-by tests/21–40/32.py::T32::t7
	def payload_sha256(self) -> str:
		entries = {rel: hashlib.sha256(self.read_upload_bytes(rel)).hexdigest() for rel in self.upload_paths}
		raw = json.dumps({'delete': list(self.__delete_paths), 'upload': entries}, ensure_ascii=False, separators=(',', ':'), sort_keys=True)
		return hashlib.sha256(raw.encode('utf-8')).hexdigest()
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`PayloadWorkspace.payload_sha256()`
	# @used-by :meth:`PayloadWorkspace.upload_map()`
	# @used-by tests/1–20/7.py::T7::t4
	def read_upload_bytes(self, rel_path: str) -> bytes:
		rel = self.normalize_rel_path(rel_path)
		raw = self.__uploads[rel].read_bytes()
		return raw if self.__is_binary_bytes(rel, raw) else raw.replace(b'\r\n', b'\n').replace(b'\r', b'\n')
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDbPrivilegePreflight.MagentoDbPrivilegePreflight.save_preflight_rollback()`
	# @used-by tests/121–140/129.py::T129::t4
	# @used-by tests/1–20/7.py::T7::t4
	def save_rollback_blob(self, run_id: str, rel_path: str, content_bytes: bytes, *, existed: bool=True) -> dict[str, Any]:
		rel = self.normalize_rel_path(rel_path)
		rdir = self.__rollback_run_dir(run_id)
		bdir = rdir / 'blobs'
		bdir.mkdir(parents=True, exist_ok=True)
		digest = hashlib.sha256(content_bytes).hexdigest()
		rel_hash = hashlib.sha256(rel.encode('utf-8')).hexdigest()[:16]
		bname = f'{rel_hash}.bin'
		if existed:
			replace_bytes(bdir / bname, content_bytes)
		mfile = rdir / 'manifest.json'
		with locked(mfile.with_suffix('.lock')):
			manifest = self.load_rollback_manifest(run_id)
			blobs = dict(manifest.get('blobs') or {})
			blobs[rel] = {'blob_file': bname if existed else '', 'existed': bool(existed), 'saved_at': datetime.now(timezone.utc).isoformat(), 'sha256': digest if existed else ''}
			manifest['blobs'] = dict(sorted(blobs.items()))
			replace_bytes(mfile, (json.dumps(manifest, ensure_ascii=False, indent='\t', sort_keys=True) + '\n').encode('utf-8'))
		return manifest['blobs'][rel]
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`Df.Apps.Magento.Cli.MagentoCliAdapter.MagentoCliAdapter.__resolve_run_payload()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator.stage_payload()`
	# @used-by tests/101–120/117.py::T117::t4
	# @used-by tests/101–120/118.py::T118::t3
	# @used-by tests/101–120/118.py::T118::t5
	# @used-by tests/101–120/118.py::T118::t7
	# @used-by tests/121–140/129.py::T129::t4
	# @used-by tests/1–20/15.py::T15::t10
	# @used-by tests/1–20/15.py::T15::t11
	# @used-by tests/1–20/15.py::T15::t13
	# @used-by tests/1–20/15.py::T15::t14
	# @used-by tests/1–20/15.py::T15::t15
	# @used-by tests/1–20/15.py::T15::t16
	# @used-by tests/1–20/15.py::T15::t2
	# @used-by tests/1–20/15.py::T15::t3
	# @used-by tests/1–20/15.py::T15::t9
	# @used-by tests/1–20/7.py::T7::t14
	# @used-by tests/21–40/30.py::T30::_seed_magento
	# @used-by tests/21–40/30.py::T30::_seed_simple
	# @used-by tests/21–40/32.py::T32::t10
	# @used-by tests/21–40/32.py::T32::t11
	# @used-by tests/21–40/32.py::T32::t5
	# @used-by tests/21–40/32.py::T32::t7
	# @used-by tests/21–40/39.py::T39::t11
	# @used-by tests/21–40/40.py::T40::t1
	# @used-by tests/21–40/40.py::T40::t10
	# @used-by tests/21–40/40.py::T40::t13
	# @used-by tests/21–40/40.py::T40::t14
	# @used-by tests/21–40/40.py::T40::t15
	# @used-by tests/21–40/40.py::T40::t2
	# @used-by tests/21–40/40.py::T40::t4
	# @used-by tests/21–40/40.py::T40::t7
	# @used-by tests/21–40/40.py::T40::t8
	# @used-by tests/21–40/40.py::T40::t9
	# @used-by tests/81–100/95.py::T95::t5
	@staticmethod
	def stage_files(target_dir: Path | str, files: dict[str, bytes], delete_paths: Sequence[str]=()) -> Path:
		out = Path(target_dir).resolve()
		fdir = out / 'files'
		fdir.mkdir(parents=True, exist_ok=True)
		for raw_rel, data in sorted(files.items()):
			rel = PayloadWorkspace.normalize_rel_path(raw_rel)
			dest = fdir / rel
			dest.parent.mkdir(parents=True, exist_ok=True)
			# 2026-12-29
			# "Enforce try..finally RAII cleanup in SshPosixTransport and atomic writes in PayloadWorkspace":
			# https://github.com/dmitry-ai/harness/issues/1231
			replace_bytes(dest, data)
		norm_del = sorted(dict.fromkeys((PayloadWorkspace.normalize_rel_path(d) for d in delete_paths if str(d or '').strip())))
		replace_bytes(out / 'delete.json', (json.dumps(norm_del, ensure_ascii=False, indent='\t') + '\n').encode('utf-8'))
		return out
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator.__build_owned_touches()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator.__build_remote_plan()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator._build_execution_plan()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator._rollback()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.PayloadProvenanceValidator.PayloadProvenanceValidator.compute_non_git_digests()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.PayloadProvenanceValidator.PayloadProvenanceValidator.validate_safety()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.PayloadProvenanceValidator.PayloadProvenanceValidator.validate_workspace()`
	# @used-by tests/1–20/7.py::T7::t14
	def upload_map(self) -> dict[str, bytes]:
		return {rel: self.read_upload_bytes(rel) for rel in self.upload_paths}
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`Df.Apps.Magento.Cli.MagentoCliAdapter.MagentoCliAdapter.__exec_deploy_stage()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDbPrivilegePreflight.MagentoDbPrivilegePreflight.capture()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDbPrivilegePreflight.MagentoDbPrivilegePreflight.save_preflight_rollback()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDbPrivilegePreflight.MagentoDbPrivilegePreflight.should_skip_db()`
	# @used-by :meth:`PayloadWorkspace.payload_sha256()`
	# @used-by :meth:`PayloadWorkspace.upload_map()`
	# @used-by tests/1–20/7.py::T7::t4
	@property
	def upload_paths(self) -> tuple[str, ...]:
		return tuple(sorted(self.__uploads))