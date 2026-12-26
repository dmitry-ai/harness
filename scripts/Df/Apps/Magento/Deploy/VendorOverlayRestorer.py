# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from Df.Apps.Magento.Common.MagentoProjectConfig import MagentoProjectConfig
from Df.Apps.Magento.Common.VendorPathClassifier import VendorPathClassifier
from Df.Core.Git.GitBatchBlobReader import GitBatchBlobReader
from Df.Harness.Deploy.PayloadWorkspace import PayloadWorkspace
from Df.Harness.Deploy.SshPosixTransport import SshPosixTransport
import hashlib
# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
class VendorOverlayRestorer:
	__BINARY_SUFFIXES = frozenset({'.avif', '.bmp', '.eot', '.gif', '.gz', '.ico', '.jpeg', '.jpg', '.otf', '.pdf', '.png', '.tar', '.ttf', '.webp', '.woff', '.woff2', '.zip'})
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :meth:`VendorOverlayRestorer.load_overlay_bytes()`
	@classmethod
	def __normalize_bytes(cls, rel: str, raw: bytes) -> bytes:
		is_bin = Path(rel).suffix.lower() in cls.__BINARY_SUFFIXES or b'\x00' in raw[:8192]
		return raw if is_bin else raw.replace(b'\r\n', b'\n').replace(b'\r', b'\n')
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :meth:`VendorOverlayRestorer.list_whitelisted_overlays()`
	@classmethod
	def __parse_gitignore_inversions(cls, store_root: Path, git_blob_fn: Callable[[Path, str], bytes | None] | None=None) -> list[str]:
		# 2026-12-26 "Harden streaming SSH transport and end-to-end deploy provenance verification": https://github.com/dmitry-ai/harness/issues/977
		raw_b = cls.__read_head_or_disk(store_root, '.gitignore', git_blob_fn)
		raw = raw_b.decode('utf-8', errors='replace') if None is not raw_b else ''
		out: list[str] = []
		for line in raw.splitlines():
			s = line.strip()
			if s.startswith('!/'):
				body = s[2:]
				if body and (not body.endswith('/')) and (not body.startswith((' ', '\t', '/'))):
					out.append(PayloadWorkspace.normalize_rel_path(body))
		return sorted(dict.fromkeys(out))
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :meth:`VendorOverlayRestorer.__parse_gitignore_inversions()`
	# @used-by :meth:`VendorOverlayRestorer.load_overlay_bytes()`
	@staticmethod
	def __read_head_or_disk(store: Path, rel: str, git_blob_fn: Callable[[Path, str], bytes | None] | None) -> bytes | None:
		if None is not git_blob_fn:
			r = git_blob_fn(store, rel)
		elif (store / '.git').exists():
			spec = f'HEAD:{rel}'
			r = GitBatchBlobReader.read_batch_bytes(store, (spec,)).get(spec)
		else:
			cand = store / rel
			r = cand.read_bytes() if cand.is_file() else None
		return r
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployPlanBuilder.MagentoDeployPlanBuilder.__composer_step_lines()`
	# @used-by tests/1–20/15.py::T15::t7
	@staticmethod
	def build_restore_script(root_dir: str, confinement_prefix: str, overlay_bytes: Mapping[str, bytes], *, run_id: str) -> str:
		if not overlay_bytes:
			r = ''
		else:
			verify_cmds: list[str] = []
			for rel, data in sorted(overlay_bytes.items()):
				target = SshPosixTransport.assert_relative_target(root_dir, rel, confinement_prefix)
				digest = hashlib.sha256(data).hexdigest()
				q_tgt = SshPosixTransport.posix_quote(target)
				verify_cmds.append(f"printf '%s  %s\\n' {SshPosixTransport.posix_quote(digest)} {q_tgt} | sha256sum -c - >/dev/null")
				if rel.lower().endswith('.php'):
					verify_cmds.append(f'php -l {q_tgt} >/dev/null')
			r = SshPosixTransport.build_atomic_switch_script(root_dir, confinement_prefix, overlay_bytes, (), run_id=f'{run_id}_ovr', post_switch_cmds=verify_cmds)
		return r
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator._build_execution_plan()`
	# @used-by tests/1–20/15.py::T15::t7
	# @used-by tests/21–40/32.py::T32::t6
	@classmethod
	def list_whitelisted_overlays(cls, store_root: Path | str, config: MagentoProjectConfig, *, extra_uploads: Sequence[str]=(), deletes: Sequence[str]=(), git_blob_fn: Callable[[Path, str], bytes | None] | None=None) -> tuple[str, ...]:
		store = Path(store_root).resolve()
		clf = VendorPathClassifier(config)
		del_set = {PayloadWorkspace.normalize_rel_path(d).lower() for d in deletes}
		up_set = {PayloadWorkspace.normalize_rel_path(u).lower() for u in extra_uploads}
		out: list[str] = []
		# 2026-12-26 "Harden streaming SSH transport and end-to-end deploy provenance verification": https://github.com/dmitry-ai/harness/issues/977
		for rel in cls.__parse_gitignore_inversions(store, git_blob_fn=git_blob_fn):
			low = rel.lower()
			if low in del_set:
				continue
			if (store / rel).is_file() or low in up_set:
				kind = clf.classify(rel)['classification']
				if kind in (VendorPathClassifier.WIN_ADAPTATION, VendorPathClassifier.CORE_OR_VENDOR_MODIFICATION):
					out.append(rel)
		return tuple(out)
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator._build_execution_plan()`
	# @used-by tests/1–20/15.py::T15::t11
	@classmethod
	def load_overlay_bytes(cls, store_root: Path | str, rel_paths: Sequence[str], *, staged_uploads: Mapping[str, bytes] | None=None, git_blob_fn: Callable[[Path, str], bytes | None] | None=None) -> dict[str, bytes]:
		store = Path(store_root).resolve()
		staged_low = {PayloadWorkspace.normalize_rel_path(k).lower(): v for k, v in (staged_uploads or {}).items()}
		out: dict[str, bytes] = {}
		for raw_rel in rel_paths:
			rel = PayloadWorkspace.normalize_rel_path(raw_rel)
			if rel.lower() in staged_low:
				out[rel] = cls.__normalize_bytes(rel, staged_low[rel.lower()])
			else:
				raw = cls.__read_head_or_disk(store, rel, git_blob_fn)
				if None is raw:
					raise ValueError(f"OVERLAY_NOT_IN_GIT_HEAD: Whitelisted overlay '{rel}' is missing from committed HEAD of {store}")
				out[rel] = cls.__normalize_bytes(rel, raw)
		return out