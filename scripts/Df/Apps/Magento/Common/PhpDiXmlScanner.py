# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Sequence
from pathlib import Path
import xml.etree.ElementTree as ET
# 2026-12-27 "Magento DI/ABI compatibility": https://github.com/dmitry-ai/harness/issues/1084
class PhpDiXmlScanner:
	# 2026-12-28
	# "Update PhpDiXmlScanner DEFAULT_MAGE2PRO_ROOT to C:/work/m":
	# https://github.com/dmitry-ai/harness/issues/1189
	DEFAULT_MAGE2PRO_ROOT = Path('C:/work/m/\u2c0f/\u227b/\u2655/\u26ef/\U0001d416/\u26ef/2/latest/vendor/mage2pro')
	__FILE_CACHE: dict[tuple[str, int, int], tuple[dict[str, str], list[tuple[str, str]]]] = {}
	__MAX_CACHE = 2048
	__SKIP_DIRS = frozenset({'.git', 'generated', 'node_modules', 'pub', 'test', 'tests', 'var', 'vendor'})
	# 2026-12-27 "Magento DI/ABI compatibility": https://github.com/dmitry-ai/harness/issues/1084
	# @used-by :meth:`PhpDiXmlScanner.__read_xml_entries()`
	@classmethod
	def __collect_arguments(cls, elem: ET.Element, owner: str, out: list[tuple[str, str]]) -> None:
		for child in elem:
			if 'arguments' == cls.__local_tag(child.tag):
				for arg in child:
					if 'argument' == cls.__local_tag(arg.tag):
						aname = str(arg.attrib.get('name') or '').strip()
						if aname:
							out.append((owner, aname))
	# 2026-12-27 "Magento DI/ABI compatibility": https://github.com/dmitry-ai/harness/issues/1084
	# @used-by :meth:`PhpDiXmlScanner.__discover_di_xmls()`
	@classmethod
	def __collect_etc_dirs(cls, root: Path) -> list[Path]:
		out: list[Path] = []
		if (root / 'etc').is_dir():
			out.append(root / 'etc')
		for child in cls.__safe_subdirs(root):
			if (child / 'etc').is_dir():
				out.append(child / 'etc')
			if (child / 'composer.json').is_file():
				for sub in cls.__safe_subdirs(child):
					if (sub / 'etc').is_dir():
						out.append(sub / 'etc')
		return out
	# 2026-12-27 "Magento DI/ABI compatibility": https://github.com/dmitry-ai/harness/issues/1084
	# @used-by :meth:`PhpDiXmlScanner.find_argument_refs()`
	@classmethod
	def __discover_di_xmls(cls, roots: Sequence[Path]) -> list[Path]:
		seen: dict[str, Path] = {}
		for raw in roots:
			try:
				root = Path(raw).resolve()
			except OSError:
				continue
			if not root.is_dir():
				continue
			for ed in cls.__collect_etc_dirs(root):
				for cand in cls.__etc_di_files(ed):
					seen[cand.as_posix()] = cand
		return [seen[k] for k in sorted(seen)]
	# 2026-12-27 "Magento DI/ABI compatibility": https://github.com/dmitry-ai/harness/issues/1084
	# @used-by :meth:`PhpDiXmlScanner.__discover_di_xmls()`
	@staticmethod
	def __etc_di_files(ed: Path) -> list[Path]:
		out: list[Path] = []
		try:
			cands = [ed / 'di.xml', *sorted(ed.glob('*/di.xml'))]
		except OSError:
			cands = []
		for cand in cands:
			if cand.is_file():
				out.append(cand)
		return out
	# 2026-12-27 "Magento DI/ABI compatibility": https://github.com/dmitry-ai/harness/issues/1084
	# @used-by :meth:`PhpDiXmlScanner.__collect_arguments()`
	# @used-by :meth:`PhpDiXmlScanner.__read_xml_entries()`
	@staticmethod
	def __local_tag(tag: str) -> str:
		return tag.rsplit('}', 1)[-1] if '}' in tag else tag
	# 2026-12-27 "Magento DI/ABI compatibility": https://github.com/dmitry-ai/harness/issues/1084
	# @used-by :meth:`PhpDiXmlScanner.__read_xml_entries()`
	# @used-by :meth:`PhpDiXmlScanner.find_argument_refs()`
	@staticmethod
	def __norm_fqcn(raw: str) -> str:
		return str(raw or '').strip().lstrip('\\').lower()
	# 2026-12-27 "Magento DI/ABI compatibility": https://github.com/dmitry-ai/harness/issues/1084
	# @used-by :meth:`PhpDiXmlScanner.find_argument_refs()`
	@classmethod
	def __parse_xml_file(cls, fp: Path) -> tuple[dict[str, str], list[tuple[str, str]]]:
		try:
			st = fp.stat()
			key = (fp.as_posix(), st.st_mtime_ns, st.st_size)
		except OSError:
			key = ('', 0, 0)
		if key in cls.__FILE_CACHE:
			r = cls.__FILE_CACHE[key]
		else:
			r = cls.__read_xml_entries(fp)
			if key[0]:
				if cls.__MAX_CACHE <= len(cls.__FILE_CACHE):
					cls.__FILE_CACHE.clear()
				cls.__FILE_CACHE[key] = r
		return r
	# 2026-12-27 "Magento DI/ABI compatibility": https://github.com/dmitry-ai/harness/issues/1084
	# @used-by :meth:`PhpDiXmlScanner.__parse_xml_file()`
	@classmethod
	def __read_xml_entries(cls, fp: Path) -> tuple[dict[str, str], list[tuple[str, str]]]:
		vtypes: dict[str, str] = {}
		args: list[tuple[str, str]] = []
		try:
			root = ET.fromstring(fp.read_text(encoding='utf-8', errors='replace'))
		except (ET.ParseError, OSError):
			root = None
		if None is not root:
			for elem in root:
				tag = cls.__local_tag(elem.tag)
				owner = cls.__norm_fqcn(elem.attrib.get('name', ''))
				if 'virtualType' == tag and owner:
					parent = cls.__norm_fqcn(elem.attrib.get('type', ''))
					if parent:
						vtypes[owner] = parent
					cls.__collect_arguments(elem, owner, args)
				elif 'type' == tag and owner:
					cls.__collect_arguments(elem, owner, args)
		return (vtypes, args)
	# 2026-12-27 "Magento DI/ABI compatibility": https://github.com/dmitry-ai/harness/issues/1084
	# @used-by :meth:`PhpDiXmlScanner.find_argument_refs()`
	@staticmethod
	def __resolve_chain(owner: str, vtypes: dict[str, str]) -> set[str]:
		seen: set[str] = set()
		cur: str | None = owner
		while cur and cur not in seen and 16 > len(seen):
			seen.add(cur)
			cur = vtypes.get(cur)
		return seen
	# 2026-12-27 "Magento DI/ABI compatibility": https://github.com/dmitry-ai/harness/issues/1084
	# @used-by :meth:`PhpDiXmlScanner.__collect_etc_dirs()`
	@classmethod
	def __safe_subdirs(cls, base: Path) -> list[Path]:
		try:
			items = sorted(base.iterdir())
		except OSError:
			items = []
		return [p for p in items if p.is_dir() and p.name.lower() not in cls.__SKIP_DIRS]
	# 2026-12-27 "Magento DI/ABI compatibility": https://github.com/dmitry-ai/harness/issues/1084
	# @used-by tests/81–100/91.py::T91::t6
	# @used-by tests/81–100/91.py::T91::t8
	@classmethod
	def clear_cache(cls) -> None:
		cls.__FILE_CACHE.clear()
	# 2026-12-27 "Magento DI/ABI compatibility": https://github.com/dmitry-ai/harness/issues/1084
	# @used-by :meth:`Df.Apps.Magento.Aspect.PhpDiAbiCompatibilityCheck.PhpDiAbiCompatibilityCheck.__check_ctor_refs()`
	# @used-by tests/81–100/91.py::T91::t6
	@classmethod
	def find_argument_refs(cls, roots: Sequence[Path], fqcn: str, param_names: Sequence[str]) -> dict[str, list[str]]:
		target, wanted = (cls.__norm_fqcn(fqcn), {str(p).strip() for p in param_names if str(p).strip()})
		r: dict[str, list[str]] = {}
		if target and wanted:
			vtypes: dict[str, str] = {}
			entries: list[tuple[str, str, str]] = []
			for fp in cls.__discover_di_xmls(roots):
				vt, args = cls.__parse_xml_file(fp)
				vtypes.update(vt)
				entries.extend(((o, a, fp.as_posix()) for o, a in args))
			refs: dict[str, set[str]] = {}
			for owner, aname, xml_p in entries:
				if aname in wanted and target in cls.__resolve_chain(owner, vtypes):
					refs.setdefault(aname, set()).add(xml_p)
			r = {k: sorted(v) for k, v in sorted(refs.items())}
		return r