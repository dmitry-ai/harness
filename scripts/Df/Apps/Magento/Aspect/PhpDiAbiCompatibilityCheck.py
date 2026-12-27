# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Sequence
from pathlib import Path
from typing import Any
from Df.Apps.Magento.Common.ComposerModuleLocator import ComposerModuleLocator
from Df.Apps.Magento.Common.PhpAstAbiExtractor import PhpAstAbiExtractor
from Df.Apps.Magento.Common.PhpDiXmlScanner import PhpDiXmlScanner
from Df.Harness.Aspect.Stage import Stage
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.Violation import Violation
import tempfile
# 2026-12-27 "Magento DI/ABI compatibility": https://github.com/dmitry-ai/harness/issues/1084
class PhpDiAbiCompatibilityCheck:
	ASPECT_ID = 'magento.php_di_abi_compatibility'
	RULE_REF = 'MAGENTO-2'
	__NON_OBJECT_BUILTINS = frozenset({'array', 'bool', 'callable', 'false', 'float', 'int', 'iterable', 'mixed', 'never', 'null', 'object', 'string', 'true', 'void'})
	__WRITE_TOOLS = frozenset({'apply_patch', 'edit', 'edit_file', 'multi_replace_file_content', 'patch', 'replace_file_content', 'write', 'write_file', 'write_to_file'})
	# 2026-12-27 "Magento DI/ABI compatibility": https://github.com/dmitry-ai/harness/issues/1084
	# @used-by tests/81–100/91.py::T91::_eval
	# @used-by tests/81–100/91.py::T91::t9
	def __init__(self, *, extra_roots: Sequence[Path] | None=None) -> None:
		self.__extra_roots = None if None is extra_roots else tuple((Path(p).resolve() for p in extra_roots))
	# 2026-12-27 "Magento DI/ABI compatibility": https://github.com/dmitry-ai/harness/issues/1084
	# @used-by :meth:`PhpDiAbiCompatibilityCheck.__is_type_narrowed()`
	@classmethod
	def __atom_covered(cls, atom: str, nset: set[str]) -> bool:
		if atom in nset or ('array' == atom and 'iterable' in nset) or (atom in ('false', 'true') and 'bool' in nset):
			r = True
		elif atom not in cls.__NON_OBJECT_BUILTINS:
			r = 'object' in nset or ((not atom.endswith('interface')) and any((n.endswith('interface') for n in nset)))
		else:
			r = False
		return r
	# 2026-12-27 "Magento DI/ABI compatibility": https://github.com/dmitry-ai/harness/issues/1084
	# @used-by :meth:`PhpDiAbiCompatibilityCheck.evaluate()`
	def __check_ctor_refs(self, ctor_changes: list[tuple[str, list[str]]], pkg_ctx: tuple[Path, str], target: Path, rel: str) -> list[Violation]:
		out: list[Violation] = []
		if ctor_changes:
			roots = self.__scan_roots(pkg_ctx[0], pkg_ctx[1], target)
			for fqcn, removed in ctor_changes:
				refs = PhpDiXmlScanner.find_argument_refs(roots, fqcn, removed)
				for pname, xmls in refs.items():
					sample = ', '.join(xmls[:3])
					out.append(Violation(aspect_id=self.ASPECT_ID, rule_ref=self.RULE_REF, message=f"MAGENTO-2 ({rel}): renaming/removing __construct parameter '${pname}' on {fqcn} breaks di.xml <argument name='{pname}'> ({sample})"))
		return out
	# 2026-12-27 "Magento DI/ABI compatibility": https://github.com/dmitry-ai/harness/issues/1084
	# @used-by :meth:`PhpDiAbiCompatibilityCheck.__diff_type_methods()`
	@classmethod
	def __check_method_params(cls, fqcn: str, old_m: dict[str, Any], new_m: dict[str, Any], out: list[str]) -> None:
		old_ps, new_ps, mname = (old_m['params'], new_m['params'], old_m['name'])
		for idx, op in enumerate(old_ps):
			if idx >= len(new_ps):
				continue
			np = new_ps[idx]
			ot, nt = (cls.__effective_param_type(op), cls.__effective_param_type(np))
			if cls.__is_type_narrowed(ot, nt):
				out.append(f"{fqcn}::{mname}() parameter #{idx + 1} tightened from '{ot or 'mixed'}' to '{nt}'")
			elif (op['has_default'] or op['variadic']) and (not np['has_default']) and (not np['variadic']):
				out.append(f"{fqcn}::{mname}() parameter #{idx + 1} changed from optional to required")
		for idx in range(len(old_ps), len(new_ps)):
			np = new_ps[idx]
			if (not np['has_default']) and (not np['variadic']):
				out.append(f"{fqcn}::{mname}() added required parameter #{idx + 1} '{np['name']}'")
	# 2026-12-27 "Magento DI/ABI compatibility": https://github.com/dmitry-ai/harness/issues/1084
	# @used-by :meth:`PhpDiAbiCompatibilityCheck.__diff_type_methods()`
	@staticmethod
	def __diff_ctor_params(fqcn: str, old_c: dict[str, Any] | None, new_c: dict[str, Any] | None, out: list[tuple[str, list[str]]]) -> None:
		if None is not old_c and None is not new_c:
			old_names = [p['name'].lstrip('$') for p in old_c['params'] if p['name']]
			new_names = {p['name'].lstrip('$') for p in new_c['params'] if p['name']}
			removed = [p for p in old_names if p not in new_names]
			if removed:
				out.append((fqcn, removed))
	# 2026-12-27 "Magento DI/ABI compatibility": https://github.com/dmitry-ai/harness/issues/1084
	# @used-by :meth:`PhpDiAbiCompatibilityCheck.__diff_types()`
	@classmethod
	def __diff_type_methods(cls, old_t: dict[str, Any], new_t: dict[str, Any], ctor_out: list[tuple[str, list[str]]], sig_out: list[str]) -> None:
		fqcn = old_t['fqcn']
		old_ms = {m['name'].lower(): m for m in old_t['methods']}
		new_ms = {m['name'].lower(): m for m in new_t['methods']}
		cls.__diff_ctor_params(fqcn, old_ms.get('__construct'), new_ms.get('__construct'), ctor_out)
		for mkey, om in old_ms.items():
			if '__construct' == mkey or mkey not in new_ms:
				continue
			nm = new_ms[mkey]
			if cls.__is_type_narrowed(om['return_type'], nm['return_type']):
				sig_out.append(f"{fqcn}::{om['name']}() return type narrowed from '{om['return_type'] or 'mixed'}' to '{nm['return_type']}'")
			cls.__check_method_params(fqcn, om, nm, sig_out)
	# 2026-12-27 "Magento DI/ABI compatibility": https://github.com/dmitry-ai/harness/issues/1084
	# @used-by :meth:`PhpDiAbiCompatibilityCheck.evaluate()`
	@classmethod
	def __diff_types(cls, old_types: Sequence[dict[str, Any]], new_types: Sequence[dict[str, Any]]) -> tuple[list[tuple[str, list[str]]], list[str]]:
		old_map = {t['fqcn'].lower(): t for t in old_types}
		new_map = {t['fqcn'].lower(): t for t in new_types}
		ctor_out: list[tuple[str, list[str]]] = []
		sig_out: list[str] = []
		for tkey, ot in old_map.items():
			if tkey in new_map:
				cls.__diff_type_methods(ot, new_map[tkey], ctor_out, sig_out)
		return (ctor_out, sig_out)
	# 2026-12-27 "Magento DI/ABI compatibility": https://github.com/dmitry-ai/harness/issues/1084
	# @used-by :meth:`PhpDiAbiCompatibilityCheck.__check_method_params()`
	@staticmethod
	def __effective_param_type(p: dict[str, Any]) -> str:
		raw = str(p.get('type') or '').strip()
		dflt = [str(t).strip().lower() for t in (p.get('default') or ())]
		if raw and p.get('has_default') and ['null'] == dflt and (not raw.startswith('?')) and 'null' not in raw.lower().split('|'):
			r = f'?{raw}'
		else:
			r = raw
		return r
	# 2026-12-27 "Magento DI/ABI compatibility": https://github.com/dmitry-ai/harness/issues/1084
	# @used-by :meth:`PhpDiAbiCompatibilityCheck.__check_method_params()`
	# @used-by :meth:`PhpDiAbiCompatibilityCheck.__diff_type_methods()`
	@classmethod
	def __is_type_narrowed(cls, old_t: str, new_t: str) -> bool:
		oset, nset = (cls.__parse_type_set(old_t), cls.__parse_type_set(new_t))
		if oset == nset or {'mixed'} == nset:
			r = False
		elif {'mixed'} == oset:
			r = True
		else:
			r = not all((cls.__atom_covered(o, nset) for o in oset))
		return r
	# 2026-12-27 "Magento DI/ABI compatibility": https://github.com/dmitry-ai/harness/issues/1084
	# @used-by :meth:`PhpDiAbiCompatibilityCheck.evaluate()`
	@staticmethod
	def __locate_package(target: Path, bound: Path | None) -> tuple[Path, str]:
		tmp_root = Path(tempfile.gettempdir()).resolve()
		in_tmp = target.is_relative_to(tmp_root)
		pkg_root, pkg_name = (bound if None is not bound else target.parent, '')
		for anc in target.parents:
			if in_tmp and (anc == tmp_root or (not anc.is_relative_to(tmp_root))):
				break
			manifest = ComposerModuleLocator.read_manifest(anc)
			if isinstance(manifest, dict):
				pkg_root, pkg_name = (anc, str(manifest.get('name') or '').strip().lower())
				break
			if None is not bound and anc == bound:
				break
		return (pkg_root, pkg_name)
	# 2026-12-27 "Magento DI/ABI compatibility": https://github.com/dmitry-ai/harness/issues/1084
	# @used-by :meth:`PhpDiAbiCompatibilityCheck.__is_type_narrowed()`
	@staticmethod
	def __parse_type_set(raw: str) -> set[str]:
		clean = str(raw or '').strip().lower()
		if not clean or 'mixed' == clean:
			r = {'mixed'}
		else:
			r = set()
			for part in clean.split('|'):
				p = part.strip()
				if p.startswith('?'):
					r.add('null')
					p = p[1:].strip()
				if p:
					r.add(p)
			if not r:
				r = {'mixed'}
		return r
	# 2026-12-27 "Magento DI/ABI compatibility": https://github.com/dmitry-ai/harness/issues/1084
	# @used-by :meth:`PhpDiAbiCompatibilityCheck.evaluate()`
	@classmethod
	def __resolve_target(cls, ctx: StageContext) -> tuple[Path | None, Path | None]:
		tool = str(ctx.target.tool_name or '')
		rr = Path(ctx.target.repo_root).resolve() if ctx.target.repo_root else None
		if Stage.GIT_STAGED == ctx.stage and None is not rr and ctx.target.path:
			cand: Path | None = (rr / ctx.target.path).resolve()
		elif Stage.PRE_TOOL == ctx.stage and tool in cls.__WRITE_TOOLS and ctx.target.path:
			p = Path(ctx.target.path)
			cand = (rr / p).resolve() if None is not rr and (not p.is_absolute()) else p.resolve()
		else:
			cand = None
		r = (cand, rr) if None is not cand and '.php' == cand.suffix.lower() else (None, rr)
		return r
	# 2026-12-27 "Magento DI/ABI compatibility": https://github.com/dmitry-ai/harness/issues/1084
	# @used-by :meth:`PhpDiAbiCompatibilityCheck.__check_ctor_refs()`
	def __scan_roots(self, pkg_root: Path, pkg_name: str, target: Path) -> tuple[Path, ...]:
		if None is not self.__extra_roots:
			cands = [*self.__extra_roots, pkg_root]
		else:
			cands = []
			tmp_root = Path(tempfile.gettempdir()).resolve()
			def_root = PhpDiXmlScanner.DEFAULT_MAGE2PRO_ROOT
			if (not target.is_relative_to(tmp_root)) and def_root.is_dir() and def_root.resolve() != pkg_root.parent.resolve():
				cands.extend(self.__sibling_pkg_dirs(def_root, pkg_root, pkg_name))
			if 'mage2pro' == pkg_root.parent.name.lower():
				cands.extend(self.__sibling_pkg_dirs(pkg_root.parent, pkg_root, pkg_name))
			cands.append(pkg_root)
		return tuple(dict.fromkeys((p.resolve() for p in cands)))
	# 2026-12-27 "Magento DI/ABI compatibility": https://github.com/dmitry-ai/harness/issues/1084
	# @used-by :meth:`PhpDiAbiCompatibilityCheck.__scan_roots()`
	@staticmethod
	def __sibling_pkg_dirs(vendor_dir: Path, pkg_root: Path, pkg_name: str) -> list[Path]:
		skip_slugs = {pkg_root.name.lower(), pkg_name.rsplit('/', 1)[-1].lower()}
		try:
			children = sorted(vendor_dir.iterdir())
		except OSError:
			children = []
		out: list[Path] = []
		for ch in children:
			if (not ch.is_dir()) or ch.resolve() == pkg_root.resolve() or ch.name.lower() in skip_slugs:
				continue
			mf = ComposerModuleLocator.read_manifest(ch)
			if isinstance(mf, dict) and str(mf.get('name') or '').strip().lower() == pkg_name:
				continue
			out.append(ch)
		return out
	# 2026-12-27 "Magento DI/ABI compatibility": https://github.com/dmitry-ai/harness/issues/1084
	# @used-by tests/81–100/91.py::T91::_eval
	# @used-by tests/81–100/91.py::T91::t9
	def evaluate(self, ctx: StageContext) -> tuple[Violation, ...]:
		target, bound = self.__resolve_target(ctx)
		out: list[Violation] = []
		if None is not target:
			base_raw, cur_raw = (ctx.baseline_text(), ctx.raw_text() or '')
			if None is not base_raw and base_raw != cur_raw:
				old_abi = PhpAstAbiExtractor.extract_abi(base_raw, rel_path=target.name)
				new_abi = PhpAstAbiExtractor.extract_abi(cur_raw, rel_path=target.name)
				if old_abi['abi_sha256'] != new_abi['abi_sha256'] and (not old_abi['parse_incomplete']) and (not new_abi['parse_incomplete']):
					ctor_ch, sig_errs = self.__diff_types(old_abi['types'], new_abi['types'])
					if ctor_ch or sig_errs:
						pkg_root, pkg_name = self.__locate_package(target, bound)
						if pkg_name.startswith('mage2pro/'):
							rel = target.relative_to(pkg_root).as_posix() if target.is_relative_to(pkg_root) else target.name
							out.extend(self.__check_ctor_refs(ctor_ch, (pkg_root, pkg_name), target, rel))
							out.extend((Violation(aspect_id=self.ASPECT_ID, rule_ref=self.RULE_REF, message=f'MAGENTO-2 ({rel}): {msg}') for msg in sig_errs))
		return tuple(out)