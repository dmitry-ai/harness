# 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping, Sequence
from contextlib import suppress
from pathlib import Path
from typing import Any
from Df.Apps.Magento.Common.ComposerModuleLocator import ComposerModuleLocator
from Df.Apps.Magento.Common.CoreHelperCatalog import CoreHelperCatalog
from Df.Apps.Magento.Common.MagentoWorkspaceRouter import MagentoWorkspaceRouter
from Df.Core.Git.GitBatchBlobReader import GitBatchBlobReader
from Df.Core.Git.SystemGitResolver import SystemGitResolver
from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
from Df.Harness.lib.storage import dfh_locked, dfh_replace_bytes
import hashlib
import json
import os
import subprocess
import tempfile
# 2026-12-31
# "Add Magento author exemplar catalog and PRE_TOOL grounding gate":
# https://github.com/dmitry-ai/harness/issues/1456
class AuthorExemplarCatalog:
	ARCHETYPES = ('block', 'di_xml', 'helper_lib', 'layout_xml', 'model', 'observer', 'plugin', 'resource_model', 'setup', 'unit_test')
	DEFAULT_GOLD_TAG = '11.6.6'
	MAX_BYTES = 6144
	MAX_EXEMPLARS = 3
	MIN_BYTES = 100
	PRIME_SUBDIR = 'magento-exemplar-prime'
	SCHEMA_VERSION = 1
	__APP_JSON = Path(__file__).resolve().parents[5] / 'apps/magento/app.json'
	__ARCH_HINTS = {'block': 'block', 'di_xml': 'di', 'helper_lib': 'array', 'layout_xml': 'layout', 'model': 'model', 'observer': 'event', 'plugin': 'db', 'resource_model': 'db', 'setup': 'db', 'unit_test': 'test'}
	__CONV_ENV_VARS = ('ANTIGRAVITY_CONVERSATION_ID', 'ANTIGRAVITY_TRAJECTORY_ID', 'CODEX_THREAD_ID', 'OPENCODE_SESSION_ID')
	__NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
	# 2026-12-31
	# "Add Magento author exemplar catalog and PRE_TOOL grounding gate":
	# https://github.com/dmitry-ai/harness/issues/1456
	# @used-by :meth:`AuthorExemplarCatalog.classify_archetype()`
	@staticmethod
	def __classify_php(low: str, parts: Sequence[str]) -> str | None:
		dirs = parts[:-1]
		is_test = any((p in ('test', 'tests') for p in dirs)) or (low.endswith('test.php') and 'lib' not in dirs)
		rules = (('unit_test', is_test), ('helper_lib', 'lib' in dirs), ('plugin', 'plugin' in dirs), ('observer', 'observer' in dirs), ('setup', 'setup' in dirs), ('resource_model', 'resourcemodel' in dirs or low.endswith('resourcemodel.php')), ('block', any((p in ('block', 'b', 'viewmodel') for p in dirs))), ('model', 'model' in dirs))
		return next((name for name, hit in rules if hit), None)
	# 2026-12-31
	# "Add Magento author exemplar catalog and PRE_TOOL grounding gate":
	# https://github.com/dmitry-ai/harness/issues/1456
	# @used-by :meth:`AuthorExemplarCatalog.__find_data_dir()`
	# @used-by :meth:`AuthorExemplarCatalog.__follow_handoff()`
	@staticmethod
	def __data_dir_for_ancestor(anc: Path) -> Path | None:
		return next((cand for cand in (anc / 'ꘖ/data', anc / '_/ꘖ/data') if cand.is_dir()), None)
	# 2026-12-31
	# "Add Magento author exemplar catalog and PRE_TOOL grounding gate":
	# https://github.com/dmitry-ai/harness/issues/1456
	# @used-by :meth:`AuthorExemplarCatalog.__load_tree_index()`
	@staticmethod
	def __disk_cache_path(cache_dir: Path | str | None, core_root: Path, tag: str) -> Path | None:
		r: Path | None = None
		if None is not cache_dir:
			slug = hashlib.sha256(f'{core_root.as_posix().lower()}|{tag}'.encode('utf-8')).hexdigest()[:12]
			r = Path(cache_dir).resolve() / f'exemplar-tree-{slug}.json'
		return r
	# 2026-12-31
	# "Add Magento author exemplar catalog and PRE_TOOL grounding gate":
	# https://github.com/dmitry-ai/harness/issues/1456
	# @used-by :meth:`AuthorExemplarCatalog.__prime_ready()`
	# @used-by :meth:`AuthorExemplarCatalog.__select_candidates()`
	@staticmethod
	def __domain_of(rel: str) -> str:
		parts = [p for p in rel.replace('\\', '/').split('/') if p]
		return parts[0] if 1 < len(parts) else ''
	# 2026-12-31
	# "Add Magento author exemplar catalog and PRE_TOOL grounding gate":
	# https://github.com/dmitry-ai/harness/issues/1456
	# @used-by :meth:`AuthorExemplarCatalog.exemplars_for()`
	@classmethod
	def __extract_helpers(cls, core_root: Path, archetype: str, domain: str) -> list[dict[str, Any]]:
		r: list[dict[str, Any]] = []
		if (core_root / 'Core/lib').is_dir():
			cat = CoreHelperCatalog.load(core_root, cache_dir=CoreHelperCatalog.cache_dir_for(core_root))
			q = domain.strip() or cls.__ARCH_HINTS.get(archetype, '')
			r = CoreHelperCatalog.search(cat, q, limit=6) or CoreHelperCatalog.search(cat, cls.__ARCH_HINTS.get(archetype, ''), limit=6)
		return r
	# 2026-12-31
	# "Add Magento author exemplar catalog and PRE_TOOL grounding gate":
	# https://github.com/dmitry-ai/harness/issues/1456
	# @used-by :meth:`AuthorExemplarCatalog.__routed_data_dirs()`
	# @used-by :meth:`AuthorExemplarCatalog.candidate_receipt_roots()`
	@classmethod
	def __find_data_dir(cls, seed: Path, tmp_root: Path, in_tmp: bool) -> Path | None:
		r: Path | None = None
		for anc in (seed, *seed.parents):
			if in_tmp and (anc == tmp_root or (not anc.is_relative_to(tmp_root))):
				break
			if None is not (dd := cls.__data_dir_for_ancestor(anc)):
				r = dd
				break
		return r
	# 2026-12-31
	# "Add Magento author exemplar catalog and PRE_TOOL grounding gate":
	# https://github.com/dmitry-ai/harness/issues/1456
	# @used-by :meth:`AuthorExemplarCatalog.__pointer_turn_key()`
	@classmethod
	def __follow_handoff(cls, tdir: Path, ptr: Mapping[str, Any], cid: str) -> tuple[Path, str]:
		eff_dir, tk = (tdir, str(ptr.get('turn_key') or '').strip())
		if (h_raw := str(ptr.get('handoff_target_root') or '').strip()):
			h_dd = cls.__data_dir_for_ancestor(Path(h_raw).resolve())
			h_tdir = (h_dd / 'turns') if None is not h_dd else None
			h_ptr = ActiveTurnPointer.read(h_tdir, cid) if None is not h_tdir else None
			if None is not h_tdir and isinstance(h_ptr, dict) and 'primary' == h_ptr.get('role') and (htk := str(h_ptr.get('turn_key') or '').strip()):
				eff_dir, tk = (h_tdir, htk)
		return (eff_dir, tk)
	# 2026-12-31
	# "Add Magento author exemplar catalog and PRE_TOOL grounding gate":
	# https://github.com/dmitry-ai/harness/issues/1456
	# @used-by :meth:`AuthorExemplarCatalog.resolve_git_core_root()`
	@classmethod
	def __is_git_core_with_tag(cls, cand: Path, tag: str) -> bool:
		return (cand / '.git').exists() and (cand / 'Core/lib').is_dir() and (cand / 'composer.json').is_file() and bool(cls.list_tag_tree(cand, tag))
	# 2026-12-31
	# "Add Magento author exemplar catalog and PRE_TOOL grounding gate":
	# https://github.com/dmitry-ai/harness/issues/1456
	# @used-by :meth:`AuthorExemplarCatalog.exemplars_for()`
	@classmethod
	def __load_tree_index(cls, core_root: Path, tag: str, cache_dir: Path | str | None) -> list[tuple[str, int]]:
		cpath = cls.__disk_cache_path(cache_dir, core_root, tag)
		doc = cls.__read_json(cpath) if None is not cpath else None
		if None is not doc and cls.SCHEMA_VERSION == doc.get('schema_version') and tag == doc.get('tag') and isinstance(doc.get('entries'), list):
			r = [(str(it[0]), int(it[1])) for it in doc['entries'] if isinstance(it, list) and 2 == len(it)]
		else:
			r = cls.list_tag_tree(core_root, tag)
			if r and None is not cpath:
				cpath.parent.mkdir(parents=True, exist_ok=True)
				dfh_replace_bytes(cpath, json.dumps({'entries': [[p, sz] for p, sz in r], 'schema_version': cls.SCHEMA_VERSION, 'tag': tag}, ensure_ascii=False, sort_keys=True).encode('utf-8'))
		return r
	# 2026-12-31
	# "Add Magento author exemplar catalog and PRE_TOOL grounding gate":
	# https://github.com/dmitry-ai/harness/issues/1456
	# @used-by :meth:`AuthorExemplarCatalog.resolve_turn_key()`
	@classmethod
	def __pointer_turn_key(cls, tdir: Path, ptr: Mapping[str, Any], cid: str) -> str:
		r = ''
		if 'primary' == ptr.get('role'):
			eff_tdir, tk = cls.__follow_handoff(tdir, ptr, cid)
			if tk:
				st = cls.__read_json(eff_tdir / f'{tk}.json')
				if None is st or st.get('status') not in ('abandoned', 'delivered'):
					r = tk
		return r
	# 2026-12-31
	# "Add Magento author exemplar catalog and PRE_TOOL grounding gate":
	# https://github.com/dmitry-ai/harness/issues/1456
	# @used-by :meth:`AuthorExemplarCatalog.__prime_ready()`
	# @used-by :meth:`AuthorExemplarCatalog.prime()`
	@classmethod
	def __prime_err(cls, arch: str | None, msg: str) -> dict[str, Any]:
		return {'archetype': arch, 'author_gold_tag': cls.author_gold_tag(), 'errors': [msg], 'exemplars': [], 'exit_code': 2, 'helpers': [], 'receipts': [], 'valid': False}
	# 2026-12-31
	# "Add Magento author exemplar catalog and PRE_TOOL grounding gate":
	# https://github.com/dmitry-ai/harness/issues/1456
	# @used-by :meth:`AuthorExemplarCatalog.prime()`
	@classmethod
	def __prime_ready(cls, tp: Path, rel: str, croot: Path, opts: tuple[str, Path | None, str | None]) -> dict[str, Any]:
		arch, proj, turn_key = opts
		data_dirs = cls.candidate_receipt_roots(tp, project_root=proj)
		if not data_dirs:
			r = cls.__prime_err(arch, 'No Harness data directory (ꘖ/data or _/ꘖ/data) found for priming receipt')
		else:
			eff_tk = str(turn_key or '').strip() or cls.resolve_turn_key(data_dirs)
			data = cls.exemplars_for(arch, croot, domain=cls.__domain_of(rel), cache_dir=data_dirs[0] / 'magento-exemplar-cache')
			ok = bool(data['exemplars'])
			recs = cls.record_prime(data_dirs, eff_tk, arch, data['author_gold_tag']) if ok else []
			errs = [] if ok else [f"No author exemplars found at tag {data['author_gold_tag']} for archetype '{arch}'"]
			r = {**data, 'errors': errs, 'exit_code': 0 if ok else 2, 'receipts': recs, 'turn_key': eff_tk, 'valid': ok}
		return r
	# 2026-12-31
	# "Add Magento author exemplar catalog and PRE_TOOL grounding gate":
	# https://github.com/dmitry-ai/harness/issues/1456
	# @used-by :meth:`AuthorExemplarCatalog.__load_tree_index()`
	# @used-by :meth:`AuthorExemplarCatalog.__pointer_turn_key()`
	# @used-by :meth:`AuthorExemplarCatalog.author_gold_tag()`
	# @used-by :meth:`AuthorExemplarCatalog.is_primed()`
	# @used-by :meth:`AuthorExemplarCatalog.record_prime()`
	@staticmethod
	def __read_json(path: Path) -> dict[str, Any] | None:
		r: dict[str, Any] | None = None
		if path.is_file():
			with suppress(OSError, ValueError):
				doc = json.loads(path.read_text(encoding='utf-8'))
				if isinstance(doc, dict):
					r = doc
		return r
	# 2026-12-31
	# "Add Magento author exemplar catalog and PRE_TOOL grounding gate":
	# https://github.com/dmitry-ai/harness/issues/1456
	# @used-by :meth:`AuthorExemplarCatalog.is_primed()`
	# @used-by :meth:`AuthorExemplarCatalog.record_prime()`
	@classmethod
	def __receipt_path(cls, data_dir: Path, turn_key: str) -> Path:
		slug = hashlib.sha256(str(turn_key or 'default').strip().encode('utf-8')).hexdigest()[:16]
		return data_dir / cls.PRIME_SUBDIR / f'{slug}.json'
	# 2026-12-31
	# "Add Magento author exemplar catalog and PRE_TOOL grounding gate":
	# https://github.com/dmitry-ai/harness/issues/1456
	# @used-by :meth:`AuthorExemplarCatalog.candidate_receipt_roots()`
	@classmethod
	def __routed_data_dirs(cls, tp: Path, project_root: Path | None, tmp_root: Path) -> list[Path]:
		probe = next((p for p in (tp, *tp.parents) if p.exists()), None)
		r: list[Path] = []
		if None is not probe:
			ctx_r, _ = MagentoWorkspaceRouter.resolve_targets([probe], project_root=project_root, require_idea=False)
			ws = ctx_r.get('workspace_root') if isinstance(ctx_r, dict) else None
			if isinstance(ws, (Path, str)) and str(ws).strip():
				dd = cls.__find_data_dir(Path(ws).resolve(), tmp_root, False)
				r = [dd] if None is not dd else []
		return r
	# 2026-12-31
	# "Add Magento author exemplar catalog and PRE_TOOL grounding gate":
	# https://github.com/dmitry-ai/harness/issues/1456
	# @used-by :meth:`AuthorExemplarCatalog.exemplars_for()`
	@classmethod
	def __select_candidates(cls, entries: Sequence[tuple[str, int]], archetype: str, domain: str, limit: int) -> list[str]:
		matched = [(p, sz) for p, sz in entries if archetype == cls.classify_archetype(p)]
		in_win = [(p, sz) for p, sz in matched if cls.MIN_BYTES <= sz <= cls.MAX_BYTES] or [(p, sz) for p, sz in matched if 0 < sz]
		d_low = domain.strip().lower()
		in_win.sort(key=lambda it: (0 if d_low and cls.__domain_of(it[0]).lower() == d_low else 1, it[1], it[0].lower()))
		return [p for p, _ in in_win[:max(1, min(limit, cls.MAX_EXEMPLARS))]]
	# 2026-12-31
	# "Add Magento author exemplar catalog and PRE_TOOL grounding gate":
	# https://github.com/dmitry-ai/harness/issues/1456
	# @used-by :meth:`AuthorExemplarCatalog.__prime_err()`
	# @used-by :meth:`AuthorExemplarCatalog.exemplars_for()`
	# @used-by :meth:`AuthorExemplarCatalog.prime()`
	# @used-by :meth:`AuthorExemplarCatalog.resolve_git_core_root()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.AuthorExemplarGroundingCheck.AuthorExemplarGroundingCheck.evaluate()`
	# @used-by tests/201–220/203.py::T203::t1
	@classmethod
	def author_gold_tag(cls) -> str:
		doc = cls.__read_json(cls.__APP_JSON)
		return str((doc or {}).get('author_gold_tag') or '').strip() or cls.DEFAULT_GOLD_TAG
	# 2026-12-31
	# "Add Magento author exemplar catalog and PRE_TOOL grounding gate":
	# https://github.com/dmitry-ai/harness/issues/1456
	# @used-by :meth:`AuthorExemplarCatalog.__prime_ready()`
	# @used-by :meth:`AuthorExemplarCatalog.exec_cli()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.AuthorExemplarGroundingCheck.AuthorExemplarGroundingCheck.evaluate()`
	# @used-by tests/201–220/203.py::T203::t7
	@classmethod
	def candidate_receipt_roots(cls, target: Path, project_root: Path | None=None) -> list[Path]:
		tmp_root, tp = (Path(tempfile.gettempdir()).resolve(), Path(target).resolve())
		in_tmp = tp.is_relative_to(tmp_root)
		seeds = ([Path(project_root).resolve()] if None is not project_root else []) + [tp if tp.is_dir() else tp.parent]
		if not in_tmp:
			seeds.append(Path.cwd().resolve())
		found = [dd for s in seeds if None is not (dd := cls.__find_data_dir(s, tmp_root, in_tmp))]
		if not (found or in_tmp):
			found = cls.__routed_data_dirs(tp, project_root, tmp_root)
		return list({dd.as_posix().lower(): dd for dd in found}.values())
	# 2026-12-31
	# "Add Magento author exemplar catalog and PRE_TOOL grounding gate":
	# https://github.com/dmitry-ai/harness/issues/1456
	# @used-by :meth:`AuthorExemplarCatalog.__select_candidates()`
	# @used-by :meth:`AuthorExemplarCatalog.prime()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.AuthorExemplarGroundingCheck.AuthorExemplarGroundingCheck.__is_candidate_write()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.AuthorExemplarGroundingCheck.AuthorExemplarGroundingCheck.evaluate()`
	# @used-by tests/201–220/203.py::T203::t1
	# @used-by tests/201–220/203.py::T203::t6
	@classmethod
	def classify_archetype(cls, rel: str | Path) -> str | None:
		low = str(rel).strip().replace('\\', '/').lstrip('./').lower()
		parts = [p for p in low.split('/') if p]
		if low.endswith('/di.xml') or ('di.xml' == low and 'etc' in parts):
			r: str | None = 'di_xml' if 'etc' in parts else None
		elif low.endswith('.xml') and 'layout' in parts and 'view' in parts:
			r = 'layout_xml'
		elif low.endswith('.php'):
			r = cls.__classify_php(low, parts)
		else:
			r = None
		return r
	# 2026-12-31
	# "Add Magento author exemplar catalog and PRE_TOOL grounding gate":
	# https://github.com/dmitry-ai/harness/issues/1456
	# @used-by :func:`Df.Harness.lib.cli_registry_defs._register_magento_builtins()`
	@classmethod
	def exec_cli(cls, args: Any) -> dict[str, Any]:
		tp = Path(args.target).resolve()
		proj = Path(args.project_root).resolve() if getattr(args, 'project_root', None) else None
		data_dirs = cls.candidate_receipt_roots(tp, project_root=proj)
		cid = str(getattr(args, 'conversation', None) or '').strip() or next((v for k in cls.__CONV_ENV_VARS if (v := str(os.environ.get(k) or '').strip())), '')
		tk = str(getattr(args, 'turn_key', None) or '').strip() or cls.resolve_turn_key(data_dirs, conversation=cid or None)
		croot = getattr(args, 'core_root', None) or cls.resolve_git_core_root(tp, m_latest_root=getattr(args, 'm_latest', None))
		return cls.prime(tp, core_root=croot, project_root=proj, turn_key=tk)
	# 2026-12-31
	# "Add Magento author exemplar catalog and PRE_TOOL grounding gate":
	# https://github.com/dmitry-ai/harness/issues/1456
	# @used-by :meth:`AuthorExemplarCatalog.__prime_ready()`
	# @used-by tests/201–220/203.py::T203::t2
	@classmethod
	def exemplars_for(cls, archetype: str, core_root: Path | str, *, domain: str='', cache_dir: Path | str | None=None) -> dict[str, Any]:
		root, tag = (Path(core_root).resolve(), cls.author_gold_tag())
		entries = cls.__load_tree_index(root, tag, cache_dir)
		picked = cls.__select_candidates(entries, archetype, domain, cls.MAX_EXEMPLARS)
		blobs = GitBatchBlobReader.read_batch_text(root, [f'{tag}:{rel}' for rel in picked]) if picked else {}
		items = [{'content': txt, 'path': rel} for rel in picked if isinstance(txt := blobs.get(f'{tag}:{rel}'), str) and txt]
		return {'archetype': archetype, 'author_gold_tag': tag, 'core_root': root.as_posix(), 'exemplars': items, 'helpers': cls.__extract_helpers(root, archetype, domain)}
	# 2026-12-31
	# "Add Magento author exemplar catalog and PRE_TOOL grounding gate":
	# https://github.com/dmitry-ai/harness/issues/1456
	# @used-by :func:`Df.Harness.lib.cli_registry_defs._register_magento_builtins()`
	@staticmethod
	def format_text(res: Mapping[str, Any], _args: Any=None) -> str:
		hdr = f"magento-context-prime archetype={res.get('archetype')!r} tag={res.get('author_gold_tag')!r} exemplars={len(res.get('exemplars') or ())} helpers={len(res.get('helpers') or ())}"
		lines = [hdr, *(f"=== {it['path']} ===\n{it['content']}" for it in res.get('exemplars') or ()), *(f"- helper: {h['signature']} ({h['file']})" for h in res.get('helpers') or ()), *(f'- ERROR: {e}' for e in res.get('errors') or ())]
		return '\n'.join(lines) + '\n'
	# 2026-12-31
	# "Add Magento author exemplar catalog and PRE_TOOL grounding gate":
	# https://github.com/dmitry-ai/harness/issues/1456
	# @used-by :meth:`Df.Apps.Magento.Aspect.AuthorExemplarGroundingCheck.AuthorExemplarGroundingCheck.evaluate()`
	@classmethod
	def is_primed(cls, data_dirs: Sequence[Path], turn_key: str, archetype: str) -> bool:
		r = False
		for dd in data_dirs:
			doc = cls.__read_json(cls.__receipt_path(dd, turn_key))
			if None is not doc and turn_key == doc.get('turn_key') and archetype in (doc.get('archetypes') or ()):
				r = True
				break
		return r
	# 2026-12-31
	# "Add Magento author exemplar catalog and PRE_TOOL grounding gate":
	# https://github.com/dmitry-ai/harness/issues/1456
	# @used-by :meth:`AuthorExemplarCatalog.__is_git_core_with_tag()`
	# @used-by :meth:`AuthorExemplarCatalog.__load_tree_index()`
	# @used-by tests/201–220/203.py::T203::t8
	@classmethod
	def list_tag_tree(cls, core_root: Path, tag: str) -> list[tuple[str, int]]:
		out: list[tuple[str, int]] = []
		if (core_root / '.git').exists():
			git_bin = SystemGitResolver.resolve() or 'git'
			cp = subprocess.run([git_bin, '--no-optional-locks', '-C', str(core_root), 'ls-tree', '-r', '-l', tag], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', errors='replace', env={**os.environ, 'GIT_OPTIONAL_LOCKS': '0'}, timeout=30, check=False, creationflags=cls.__NO_WINDOW)
			if 0 == cp.returncode:
				for ln in cp.stdout.splitlines():
					if '\t' in ln:
						meta, path = ln.split('\t', 1)
						cols = meta.split()
						if 4 <= len(cols) and 'blob' == cols[1] and cols[3].isdigit():
							out.append((path.strip(), int(cols[3])))
		return out
	# 2026-12-31
	# "Add Magento author exemplar catalog and PRE_TOOL grounding gate":
	# https://github.com/dmitry-ai/harness/issues/1456
	# @used-by :meth:`AuthorExemplarCatalog.module_rel()`
	@staticmethod
	def locate_owned_module(target: Path, bound: Path | None=None) -> Path | None:
		tmp_root = Path(tempfile.gettempdir()).resolve()
		in_tmp = target.is_relative_to(tmp_root)
		pkg_root: Path | None = None
		for anc in target.parents:
			if in_tmp and (anc == tmp_root or (not anc.is_relative_to(tmp_root))):
				break
			if ComposerModuleLocator.is_magento_composer_module(anc):
				mf = ComposerModuleLocator.read_manifest(anc) or {}
				name = str(mf.get('name') or '').strip().lower()
				reqs = {str(k).strip().lower() for k in (mf.get('require') or {})} if isinstance(mf.get('require'), dict) else set()
				if name.startswith('mage2pro/') or 'mage2pro/core' in reqs:
					pkg_root = anc
				break
			if None is not bound and anc == bound and ((bound / 'ꘖ').is_dir() or (bound / '_/ꘖ').is_dir() or (bound / '.git').exists()):
				break
		return pkg_root
	# 2026-12-31
	# "Add Magento author exemplar catalog and PRE_TOOL grounding gate":
	# https://github.com/dmitry-ai/harness/issues/1456
	# @used-by :meth:`AuthorExemplarCatalog.prime()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.AuthorExemplarGroundingCheck.AuthorExemplarGroundingCheck.evaluate()`
	@classmethod
	def module_rel(cls, target: Path, bound: Path | None=None) -> tuple[Path | None, str]:
		pkg_root = cls.locate_owned_module(target, bound)
		rel = target.relative_to(pkg_root).as_posix() if None is not pkg_root and target.is_relative_to(pkg_root) else target.name
		return (pkg_root, rel)
	# 2026-12-31
	# "Add Magento author exemplar catalog and PRE_TOOL grounding gate":
	# https://github.com/dmitry-ai/harness/issues/1456
	# @used-by :meth:`AuthorExemplarCatalog.exec_cli()`
	# @used-by tests/201–220/203.py::T203::t3
	# @used-by tests/201–220/203.py::T203::t6
	@classmethod
	def prime(cls, target: Path | str, *, core_root: Path | str | None=None, project_root: Path | str | None=None, turn_key: str | None=None) -> dict[str, Any]:
		tp = Path(target).resolve()
		proj = Path(project_root).resolve() if None is not project_root else None
		_, rel = cls.module_rel(tp, proj)
		arch = cls.classify_archetype(rel)
		croot = Path(core_root).resolve() if None is not core_root else cls.resolve_git_core_root(tp)
		if None is arch:
			r = cls.__prime_err(None, f'Unsupported Magento exemplar archetype for {rel}')
		elif None is croot:
			r = cls.__prime_err(arch, f'Git-backed mage2pro/core root with tag {cls.author_gold_tag()} not found')
		else:
			r = cls.__prime_ready(tp, rel, croot, (arch, proj, turn_key))
		return r
	# 2026-12-31
	# "Add Magento author exemplar catalog and PRE_TOOL grounding gate":
	# https://github.com/dmitry-ai/harness/issues/1456
	# @used-by :meth:`AuthorExemplarCatalog.__prime_ready()`
	@classmethod
	def record_prime(cls, data_dirs: Sequence[Path], turn_key: str, archetype: str, tag: str) -> list[str]:
		written: list[str] = []
		for dd in data_dirs:
			rp = cls.__receipt_path(dd, turn_key)
			with dfh_locked(rp.with_suffix('.lock')):
				doc = cls.__read_json(rp)
				cur = {str(a) for a in doc.get('archetypes') or ()} if None is not doc and turn_key == doc.get('turn_key') else set()
				cur.add(archetype)
				dfh_replace_bytes(rp, json.dumps({'archetypes': sorted(cur), 'author_gold_tag': tag, 'schema_version': cls.SCHEMA_VERSION, 'turn_key': turn_key}, ensure_ascii=False, sort_keys=True).encode('utf-8'))
			written.append(rp.as_posix())
		return written
	# 2026-12-31
	# "Add Magento author exemplar catalog and PRE_TOOL grounding gate":
	# https://github.com/dmitry-ai/harness/issues/1456
	# @used-by :meth:`AuthorExemplarCatalog.exec_cli()`
	# @used-by :meth:`AuthorExemplarCatalog.prime()`
	# @used-by tests/201–220/203.py::T203::t6
	@classmethod
	def resolve_git_core_root(cls, target: Path | str | None=None, *, m_latest_root: Path | str | None=None) -> Path | None:
		tp = Path(target).resolve() if None is not target else None
		ancs = (tp if tp.is_dir() else tp.parent, *(tp if tp.is_dir() else tp.parent).parents) if None is not tp else ()
		ml = Path(CoreHelperCatalog.DEFAULT_M_LATEST if None is m_latest_root else m_latest_root).resolve()
		raw = [p.resolve() for a in ancs for p in (a, a / 'vendor/mage2pro/core')] + [(ml / 'Ⰿ/≻/♕/⛯/𝐖/2/latest/⛯/vendor/mage2pro/core').resolve()]
		uniq = list({p.as_posix().lower(): p for p in raw}.values())
		tag = cls.author_gold_tag()
		return next((c for c in uniq if cls.__is_git_core_with_tag(c, tag)), None)
	# 2026-12-31
	# "Add Magento author exemplar catalog and PRE_TOOL grounding gate":
	# https://github.com/dmitry-ai/harness/issues/1456
	# @used-by :meth:`AuthorExemplarCatalog.__prime_ready()`
	# @used-by :meth:`AuthorExemplarCatalog.exec_cli()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.AuthorExemplarGroundingCheck.AuthorExemplarGroundingCheck.__resolve_turn_key()`
	# @used-by tests/201–220/203.py::T203::t8
	@classmethod
	def resolve_turn_key(cls, data_dirs: Sequence[Path], *, conversation: str | None=None) -> str:
		cid = str(conversation or '').strip()
		best_tk, best_mt = ('', -1)
		for dd in data_dirs:
			tdir = dd / 'turns'
			if not tdir.is_dir():
				continue
			if cid:
				if isinstance(ptr := ActiveTurnPointer.read(tdir, cid), dict) and (tk := cls.__pointer_turn_key(tdir, ptr, cid)):
					best_tk = tk
					break
			else:
				for pf in tdir.glob(f'*{ActiveTurnPointer.SUFFIX}'):
					with suppress(OSError, ValueError):
						mt, doc = (pf.stat().st_mtime_ns, json.loads(pf.read_text(encoding='utf-8')))
						if isinstance(doc, dict) and mt > best_mt and (tk := cls.__pointer_turn_key(tdir, doc, str(doc.get('conversation_id') or ''))):
							best_tk, best_mt = (tk, mt)
		return best_tk or 'default'