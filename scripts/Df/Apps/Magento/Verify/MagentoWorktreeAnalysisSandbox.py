# 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
# 2026-12-31
# "Support per-file Magento verification receipts in release and close gates":
# https://github.com/dmitry-ai/harness/issues/1472
from collections.abc import Mapping, Sequence
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from Df.Apps.Magento.Verify.IdeaInspectionReportParser import IdeaInspectionReportParser
from Df.Harness.lib.storage import dfh_replace_bytes
import hashlib
import json
import os
import xml.etree.ElementTree as ET
# 2026-12-31
# "Add MagentoWorktreeAnalysisSandbox for isolated IDEA worktree inspections":
# https://github.com/dmitry-ai/harness/issues/1442
class MagentoWorktreeAnalysisSandbox:
	__PHP_EXTS = frozenset({'.php', '.phtml'})
	__SKIP_DIRS = frozenset({'.git', 'generated', 'node_modules', 'var', 'vendor', 'ꘖ', 'ꙮ'})
	__SKIP_IDEA_FILES = frozenset({'workspace.xml'})
	# 2026-12-31
	# "Support per-file Magento verification receipts in release and close gates":
	# https://github.com/dmitry-ai/harness/issues/1472
	# @used-by :meth:`MagentoWorktreeAnalysisSandbox.write_file_receipts()`
	@classmethod
	def __collect_php_targets(cls, targets: Sequence[Path | str]) -> list[Path]:
		seen: set[str] = set()
		out: list[Path] = []
		for raw in targets:
			for _, fp in cls.__scan_php_files(Path(raw).resolve()):
				res = fp.resolve()
				key = res.as_posix().lower()
				if res.suffix.lower() in cls.__PHP_EXTS and key not in seen:
					seen.add(key)
					out.append(res)
		return out
	# 2026-12-31
	# "Add MagentoWorktreeAnalysisSandbox for isolated IDEA worktree inspections":
	# https://github.com/dmitry-ai/harness/issues/1442
	# @used-by :meth:`MagentoWorktreeAnalysisSandbox.prepare_idea_sandbox()`
	@classmethod
	def __copy_idea_metadata(cls, src_inst: Path, dst_inst: Path) -> None:
		src_meta, dst_meta = (src_inst / '.idea', dst_inst / '.idea')
		dst_meta.mkdir(parents=True, exist_ok=True)
		if src_meta.is_dir():
			for fp in sorted(src_meta.rglob('*'), key=lambda p: p.as_posix().lower()):
				if fp.is_file() and fp.name.lower() not in cls.__SKIP_IDEA_FILES:
					out = dst_meta / fp.relative_to(src_meta)
					out.parent.mkdir(parents=True, exist_ok=True)
					dfh_replace_bytes(out, fp.read_bytes())
	# 2026-12-31
	# "Add MagentoWorktreeAnalysisSandbox for isolated IDEA worktree inspections":
	# https://github.com/dmitry-ai/harness/issues/1442
	# @used-by :meth:`MagentoWorktreeAnalysisSandbox.is_receipt_fresh()`
	@staticmethod
	def __matches_severity(rec: Mapping[str, Any], min_severity: str | None) -> bool:
		if None is min_severity:
			r = True
		else:
			ranks = IdeaInspectionReportParser.SEVERITY_RANK
			req = ranks.get(str(min_severity).strip().upper().replace('_', ' '))
			got_raw = str(((rec.get('payload') if isinstance(rec.get('payload'), Mapping) else None) or {}).get('min_severity') or '').strip().upper().replace('_', ' ')
			got = ranks.get(got_raw)
			r = None is not req and None is not got and got <= req
		return r
	# 2026-12-31
	# "Add MagentoWorktreeAnalysisSandbox for isolated IDEA worktree inspections":
	# https://github.com/dmitry-ai/harness/issues/1442
	# @used-by :meth:`MagentoWorktreeAnalysisSandbox.prepare_idea_sandbox()`
	@classmethod
	def __patch_iml_bytes(cls, raw: bytes, wt_root: Path, pkg_name: str) -> bytes:
		try:
			root = ET.fromstring(raw.decode('utf-8-sig'))
		except (UnicodeDecodeError, ET.ParseError):
			r = raw
		else:
			nmr = root.find("./component[@name='NewModuleRootManager']")
			m_content = nmr.find("./content[@url='file://$df.m$']") if None is not nmr else None
			if None is not nmr and None is not m_content:
				ex_url = f'file://$df.m$/vendor/{pkg_name}'
				if not any((ex_url == el.attrib.get('url') for el in m_content.findall('excludeFolder'))):
					ET.SubElement(m_content, 'excludeFolder', {'url': ex_url})
				wt_url = f'file://{wt_root.resolve().as_posix()}'
				if not any((wt_url == el.attrib.get('url') for el in nmr.findall('content'))):
					ET.SubElement(nmr, 'content', {'url': wt_url})
				ET.indent(root, space='  ')
				r = ('<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(root, encoding='unicode') + '\n').encode('utf-8')
			else:
				r = raw
		return r
	# 2026-12-31
	# "Add MagentoWorktreeAnalysisSandbox for isolated IDEA worktree inspections":
	# https://github.com/dmitry-ai/harness/issues/1442
	# @used-by :meth:`MagentoWorktreeAnalysisSandbox.prepare_idea_sandbox()`
	@staticmethod
	def __render_sandbox_properties(ws: Path, sb_idea: Path, m_root: Path) -> bytes:
		src_p, macros = (ws / '.idea/.properties', {})
		if src_p.is_file():
			for raw_ln in src_p.read_text(encoding='utf-8-sig', errors='replace').splitlines():
				s = raw_ln.strip()
				if s and (not s.startswith(('#', '!'))) and '=' in s:
					k, v = (p.strip() for p in s.split('=', 1))
					if k and 'df.m' != k:
						vp = Path(v)
						macros[k] = v if vp.is_absolute() else os.path.relpath((ws / '.idea' / vp).resolve(), sb_idea).replace('\\', '/')
		macros['df.m'] = os.path.relpath(m_root, sb_idea).replace('\\', '/')
		return ('\n'.join((f'{k}={macros[k]}' for k in sorted(macros))) + '\n').encode('utf-8')
	# 2026-12-31
	# "Support per-file Magento verification receipts in release and close gates":
	# https://github.com/dmitry-ai/harness/issues/1472
	# @used-by :meth:`MagentoWorktreeAnalysisSandbox.file_receipt_path()`
	# @used-by :meth:`MagentoWorktreeAnalysisSandbox.write_file_receipts()`
	@staticmethod
	def __safe_tool(tool: str) -> str:
		return ''.join((ch if ch.isalnum() or ch in ('_', '-') else '_' for ch in str(tool).strip().lower()))
	# 2026-12-31
	# "Add MagentoWorktreeAnalysisSandbox for isolated IDEA worktree inspections":
	# https://github.com/dmitry-ai/harness/issues/1442
	# @used-by :meth:`MagentoWorktreeAnalysisSandbox.prepare_idea_sandbox()`
	@staticmethod
	def __sandbox_hash(inst_dir: Path, wt_root: Path, pkg_name: str) -> str:
		key = f'{inst_dir.resolve().as_posix()}|{wt_root.resolve().as_posix()}|{pkg_name}'.lower()
		return hashlib.sha256(key.encode('utf-8')).hexdigest()[:12]
	# 2026-12-31
	# "Add MagentoWorktreeAnalysisSandbox for isolated IDEA worktree inspections":
	# https://github.com/dmitry-ai/harness/issues/1442
	# @used-by :meth:`MagentoWorktreeAnalysisSandbox.__collect_php_targets()`
	# @used-by :meth:`MagentoWorktreeAnalysisSandbox.tree_sha256()`
	@classmethod
	def __scan_php_files(cls, root: Path) -> list[tuple[str, Path]]:
		out: list[tuple[str, Path]] = []
		if root.is_file():
			out.append((root.name, root))
		elif root.is_dir():
			for cur, dirs, files in os.walk(root):
				dirs[:] = sorted((d for d in dirs if d not in cls.__SKIP_DIRS))
				cur_p = Path(cur)
				for fn in sorted(files, key=str.lower):
					fp = cur_p / fn
					if fp.suffix.lower() in cls.__PHP_EXTS:
						out.append((fp.relative_to(root).as_posix(), fp))
		out.sort(key=lambda it: it[0].lower())
		return out
	# 2026-12-31
	# "Support per-file Magento verification receipts in release and close gates":
	# https://github.com/dmitry-ai/harness/issues/1472
	# @used-by :meth:`MagentoWorktreeAnalysisSandbox.write_file_receipts()`
	# @used-by tests/121–140/134.py::T134::t9
	# @used-by tests/181–200/200.py::T200::t8
	# @used-by tests/181–200/200.py::T200::t9
	@classmethod
	def file_receipt_path(cls, workspace_root: Path | str, tool: str, target_file: Path | str) -> Path:
		ws, tf = (Path(workspace_root).resolve(), Path(target_file).resolve())
		h = hashlib.sha256(tf.as_posix().lower().encode('utf-8')).hexdigest()[:12]
		return ws / 'ꘖ/data/magento-verify-receipts' / f'{cls.__safe_tool(tool)}-file-{h}.json'
	# 2026-12-31
	# "Support per-file Magento verification receipts in release and close gates":
	# https://github.com/dmitry-ai/harness/issues/1472
	# @used-by :meth:`Df.Apps.Magento.Verify.MagentoReleaseVerificationPolicy.MagentoReleaseVerificationPolicy.__missing_phpstan_targets()`
	# @used-by :meth:`Df.Apps.Magento.Verify.MagentoReleaseVerificationPolicy.MagentoReleaseVerificationPolicy.__scoped_receipt_error()`
	# @used-by :meth:`MagentoWorktreeAnalysisSandbox.write_file_receipts()`
	# @used-by tests/121–140/134.py::T134::t9
	# @used-by tests/181–200/200.py::T200::t8
	@staticmethod
	def file_sha256(target_file: Path | str) -> str:
		return hashlib.sha256(Path(target_file).resolve().read_bytes()).hexdigest()
	# 2026-12-31
	# "Add MagentoWorktreeAnalysisSandbox for isolated IDEA worktree inspections":
	# https://github.com/dmitry-ai/harness/issues/1442
	# @used-by tests/121–140/134.py::T134::t8
	# @used-by tests/121–140/134.py::T134::t9
	# @used-by tests/181–200/200.py::T200::t2
	# @used-by tests/181–200/200.py::T200::t4
	# @used-by tests/181–200/200.py::T200::t5
	# @used-by tests/181–200/200.py::T200::t8
	@classmethod
	def is_receipt_fresh(cls, workspace_root: Path | str, tool: str, target_root: Path | str, *, min_severity: str | None=None) -> bool:
		rec = cls.read_receipt(workspace_root, tool, target_root)
		return None is not rec and True is rec.get('valid') and rec.get('tree_sha256') == cls.tree_sha256(target_root) and cls.__matches_severity(rec, min_severity)
	# 2026-12-31
	# "Add MagentoWorktreeAnalysisSandbox for isolated IDEA worktree inspections":
	# https://github.com/dmitry-ai/harness/issues/1442
	# @used-by :meth:`Df.Apps.Magento.Verify.IdeaPhpInspectionRunner.IdeaPhpInspectionRunner.__apply_worktree_sandbox()`
	# @used-by tests/181–200/200.py::T200::t1
	@classmethod
	def prepare_idea_sandbox(cls, workspace_root: Path | str, instance_dir: Path | str, magento_root: Path | str, overlay: Mapping[str, Any]) -> dict[str, Any]:
		ws, inst, m_root = (Path(workspace_root).resolve(), Path(instance_dir).resolve(), Path(magento_root).resolve())
		wt_root, pkg = (Path(overlay['worktree_root']).resolve(), str(overlay['package_name']).strip().lower())
		sb_root = ws / 'ꘖ/data/idea-inspect-sandbox' / cls.__sandbox_hash(inst, wt_root, pkg)
		sb_idea = sb_root / '.idea'
		sb_inst = sb_idea / inst.name
		sb_inst.mkdir(parents=True, exist_ok=True)
		cls.__copy_idea_metadata(inst, sb_inst)
		dfh_replace_bytes(sb_idea / '.properties', cls.__render_sandbox_properties(ws, sb_idea, m_root))
		if (root_iml := ws / '.idea/_.iml').is_file():
			dfh_replace_bytes(sb_idea / '_.iml', root_iml.read_bytes())
		for iml in sorted(inst.glob('*.iml'), key=lambda p: p.name.lower()):
			dfh_replace_bytes(sb_inst / iml.name, cls.__patch_iml_bytes(iml.read_bytes(), wt_root, pkg))
		return {'sandbox_idea_dir': sb_idea, 'sandbox_instance_dir': sb_inst, 'sandbox_root': sb_root}
	# 2026-12-31
	# "Add MagentoWorktreeAnalysisSandbox for isolated IDEA worktree inspections":
	# https://github.com/dmitry-ai/harness/issues/1442
	# @used-by :meth:`MagentoWorktreeAnalysisSandbox.is_receipt_fresh()`
	# @used-by tests/181–200/200.py::T200::t2
	@classmethod
	def read_receipt(cls, workspace_root: Path | str, tool: str, target_root: Path | str) -> dict[str, Any] | None:
		rp = cls.receipt_path(workspace_root, tool, target_root)
		try:
			doc = json.loads(rp.read_text(encoding='utf-8')) if rp.is_file() else None
		except (OSError, ValueError):
			doc = None
		return doc if isinstance(doc, dict) else None
	# 2026-12-31
	# "Add MagentoWorktreeAnalysisSandbox for isolated IDEA worktree inspections":
	# https://github.com/dmitry-ai/harness/issues/1442
	# @used-by :meth:`MagentoWorktreeAnalysisSandbox.read_receipt()`
	# @used-by :meth:`MagentoWorktreeAnalysisSandbox.write_receipt()`
	@staticmethod
	def receipt_path(workspace_root: Path | str, tool: str, target_root: Path | str) -> Path:
		ws, tr = (Path(workspace_root).resolve(), Path(target_root).resolve())
		h = hashlib.sha256(tr.as_posix().lower().encode('utf-8')).hexdigest()[:12]
		safe_tool = ''.join((ch if ch.isalnum() or ch in ('_', '-') else '_' for ch in str(tool).strip().lower()))
		return ws / 'ꘖ/data/magento-verify-receipts' / f'{safe_tool}-{h}.json'
	# 2026-12-31
	# "Add MagentoWorktreeAnalysisSandbox for isolated IDEA worktree inspections":
	# https://github.com/dmitry-ai/harness/issues/1442
	# @used-by :meth:`Df.Apps.Magento.Verify.MagentoReleaseVerificationPolicy.MagentoReleaseVerificationPolicy.__ensure_idea_verified()`
	# @used-by :meth:`Df.Apps.Magento.Verify.MagentoReleaseVerificationPolicy.MagentoReleaseVerificationPolicy.__ensure_phpstan_verified()`
	# @used-by :meth:`Df.Apps.Magento.Verify.MagentoReleaseVerificationPolicy.MagentoReleaseVerificationPolicy.missing_receipt_errors()`
	# @used-by :meth:`MagentoWorktreeAnalysisSandbox.is_receipt_fresh()`
	# @used-by :meth:`MagentoWorktreeAnalysisSandbox.write_receipt()`
	# @used-by tests/181–200/200.py::T200::t2
	@classmethod
	def tree_sha256(cls, target: Path | str) -> str:
		h = hashlib.sha256()
		for rel, fp in cls.__scan_php_files(Path(target).resolve()):
			h.update(rel.encode('utf-8') + b'\0' + fp.read_bytes() + b'\0')
		return h.hexdigest()
	# 2026-12-31
	# "Support per-file Magento verification receipts in release and close gates":
	# https://github.com/dmitry-ai/harness/issues/1472
	# @used-by :meth:`Df.Apps.Magento.Verify.IdeaPhpInspectionRunner.IdeaPhpInspectionRunner.__record_receipt()`
	# @used-by :meth:`Df.Apps.Magento.Verify.PhpStanRunner.PhpStanRunner.__record_receipt()`
	# @used-by tests/181–200/200.py::T200::t8
	# @used-by tests/201–220/201.py::T201::t6
	# @used-by tests/201–220/201.py::T201::t7
	# @used-by tests/201–220/201.py::T201::t8
	@classmethod
	def write_file_receipts(cls, workspace_root: Path | str, tool: str, targets: Sequence[Path | str], payload: Mapping[str, Any]) -> list[Path]:
		safe_tool, now, valid, pay = (cls.__safe_tool(tool), datetime.now(timezone.utc).isoformat(), bool(payload.get('valid', False)), dict(payload))
		written: list[Path] = []
		for fp in cls.__collect_php_targets(targets):
			rp = cls.file_receipt_path(workspace_root, safe_tool, fp)
			rp.parent.mkdir(parents=True, exist_ok=True)
			doc = {'file_sha256': cls.file_sha256(fp), 'payload': pay, 'recorded_at': now, 'target_file': fp.as_posix(), 'tool': safe_tool, 'valid': valid}
			dfh_replace_bytes(rp, json.dumps(doc, ensure_ascii=False, indent='\t', sort_keys=True).encode('utf-8'))
			written.append(rp)
		return written
	# 2026-12-31
	# "Add MagentoWorktreeAnalysisSandbox for isolated IDEA worktree inspections":
	# https://github.com/dmitry-ai/harness/issues/1442
	# @used-by :meth:`Df.Apps.Magento.Verify.IdeaPhpInspectionRunner.IdeaPhpInspectionRunner.__record_receipt()`
	# @used-by :meth:`Df.Apps.Magento.Verify.PhpStanRunner.PhpStanRunner.__record_receipt()`
	# @used-by tests/181–200/200.py::T200::t2
	# @used-by tests/201–220/201.py::T201::t1
	# @used-by tests/201–220/201.py::T201::t3
	# @used-by tests/201–220/201.py::T201::t4
	# @used-by tests/201–220/201.py::T201::t5
	@classmethod
	def write_receipt(cls, workspace_root: Path | str, tool: str, target_root: Path | str, payload: Mapping[str, Any]) -> Path:
		rp = cls.receipt_path(workspace_root, tool, target_root)
		rp.parent.mkdir(parents=True, exist_ok=True)
		doc = {'payload': dict(payload), 'recorded_at': datetime.now(timezone.utc).isoformat(), 'target_root': Path(target_root).resolve().as_posix(), 'tool': str(tool).strip().lower(), 'tree_sha256': cls.tree_sha256(target_root), 'valid': bool(payload.get('valid', False))}
		dfh_replace_bytes(rp, json.dumps(doc, ensure_ascii=False, indent='\t', sort_keys=True).encode('utf-8'))
		return rp