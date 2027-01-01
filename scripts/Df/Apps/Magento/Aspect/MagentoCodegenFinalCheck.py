# 2027-01-01 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any
from Df.Apps.Magento.Common.ComposerModuleLocator import ComposerModuleLocator
from Df.Apps.Magento.Common.PhpLexer import PhpLexer
from Df.Harness.Aspect.Stage import Stage
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.Violation import Violation
import re
import tempfile
import xml.etree.ElementTree as ET
# 2027-01-01
# "Add MagentoCodegenFinalCheck PRE_TOOL and GIT_STAGED aspect":
# https://github.com/dmitry-ai/harness/issues/1640
class MagentoCodegenFinalCheck:
	ASPECT_ID = 'magento.codegen_final'
	CANONICAL_FINAL_DOC = '@final Unable to use the PHP «final» keyword here because of the M2 code generation.'
	MAX_XML_FILES = 25
	RULE_REF = 'MAGENTO-2'
	__CLASS_MODS = frozenset({'abstract', 'final', 'readonly'})
	__CTOR_MODS = frozenset({'final', 'private', 'protected', 'public', 'static'})
	__FINAL_TAG_RE = re.compile(r'@final\b([^\r\n*]*)')
	__INTERCEPT_EXACT = frozenset({
		'df\\framework\\action', 'df\\payment\\action', 'df\\payment\\block\\info', 'df\\payment\\customerreturn', 'df\\sso\\button', 'df\\sso\\button\\js',
		'magento\\backend\\app\\action', 'magento\\backend\\block\\abstractblock', 'magento\\backend\\block\\template', 'magento\\backend\\block\\widget',
		'magento\\framework\\app\\action\\abstractaction', 'magento\\framework\\app\\action\\action', 'magento\\framework\\app\\action\\httpdeleteactioninterface',
		'magento\\framework\\app\\action\\httpgetactioninterface', 'magento\\framework\\app\\action\\httppostactioninterface', 'magento\\framework\\app\\action\\httpputactioninterface',
		'magento\\framework\\app\\actioninterface', 'magento\\framework\\app\\routerinterface', 'magento\\framework\\controller\\abstractresult', 'magento\\framework\\controller\\resultinterface',
		'magento\\framework\\data\\collection\\abstractdb', 'magento\\framework\\mail\\transportinterface', 'magento\\framework\\model\\abstractmodel',
		'magento\\framework\\model\\resourcemodel\\db\\abstractdb', 'magento\\framework\\model\\resourcemodel\\db\\collection\\abstractcollection',
		'magento\\framework\\setup\\installdatainterface', 'magento\\framework\\setup\\installschemainterface', 'magento\\framework\\setup\\patch\\datapatchinterface',
		'magento\\framework\\setup\\patch\\patchinterface', 'magento\\framework\\setup\\patch\\schemapatchinterface', 'magento\\framework\\setup\\recurringdatainterface',
		'magento\\framework\\setup\\recurringinterface', 'magento\\framework\\setup\\upgradedatainterface', 'magento\\framework\\setup\\upgradeschemainterface',
		'magento\\framework\\view\\element\\abstractblock', 'magento\\framework\\view\\element\\blockinterface', 'magento\\framework\\view\\element\\template',
	})
	__INTERCEPT_PREFIXES = ('df\\framework\\form\\element\\', 'df\\framework\\upgrade\\', 'df\\framework\\w\\result', 'magento\\framework\\data\\form\\element\\')
	__INTERCEPT_SUFFIXES = ('\\customerreturn',)
	__MAX_CACHE = 64
	__NONINTERCEPT_TAILS = frozenset({'inoninterceptable', 'noninterceptableinterface'})
	__PAIRS = {'(': ')', '[': ']', '{': '}'}
	__PROXY_RE = re.compile(r'\\?([A-Za-z_][A-Za-z0-9_\\]+)\\Proxy(?:Deferred)?\b')
	__WRITE_TOOLS = frozenset({'apply_patch', 'edit', 'edit_file', 'multi_replace_file_content', 'patch', 'replace_file_content', 'write', 'write_file', 'write_to_file'})
	__XML_CACHE: dict[str, tuple[tuple[tuple[str, int, int], ...], tuple[frozenset[str], frozenset[str]]]] = {}
	# 2027-01-01
	# "Add MagentoCodegenFinalCheck PRE_TOOL and GIT_STAGED aspect":
	# https://github.com/dmitry-ai/harness/issues/1640
	# @used-by tests/241–260/250.py::T250::_eval
	def evaluate(self, ctx: StageContext) -> tuple[Violation, ...]:
		out: list[Violation] = []
		target, bound = self.__resolve_candidate(ctx)
		pkg_root = self.__locate_owned_module(target, bound) if None is not target else None
		if None is not target and None is not pkg_root:
			rel = target.relative_to(pkg_root).as_posix() if target.is_relative_to(pkg_root) else target.name
			parts = [p.lower() for p in rel.replace('\\', '/').split('/') if p]
			if 'test' not in parts and 'tests' not in parts and (not (parts and parts[-1].endswith('test.php'))):
				xml_refs = self.__module_xml_refs(pkg_root)
				toks, _ = PhpLexer.tokenize(ctx.raw_text() or '')
				for info in self.__parse_classes(toks):
					for key, msg in self.__evaluate_class(rel, info, xml_refs):
						out.append(Violation(aspect_id=self.ASPECT_ID, rule_ref=self.RULE_REF, message=msg, fingerprint=key))
		return tuple(out)
	# 2027-01-01
	# "Add MagentoCodegenFinalCheck PRE_TOOL and GIT_STAGED aspect":
	# https://github.com/dmitry-ai/harness/issues/1640
	# @used-by :meth:`MagentoCodegenFinalCheck.__parse_class_at()`
	@classmethod
	def __ctor_violation(cls, toks: Sequence[tuple[str, str]], body_start: int, body_end: int) -> str | None:
		i, mods, r = (body_start + 1, set(), None)
		while i < body_end:
			k, v = toks[i]
			if 'ATTR' == k or v in cls.__PAIRS:
				if '{' == v:
					mods.clear()
				i = PhpLexer.skip_balanced(toks, i + 1, '[' if 'ATTR' == k else v, ']' if 'ATTR' == k else cls.__PAIRS[v])
			elif 'ID' == k and 'function' == v.lower():
				if i + 1 < body_end and ('ID', '__construct') == (toks[i + 1][0], toks[i + 1][1].lower()):
					r = '/'.join(sorted(mods & {'final', 'private', 'protected'})) or None
					break
				mods.clear()
				i += 1
			else:
				cls.__track_ctor_mod(k, v, mods)
				i += 1
		return r
	# 2027-01-01
	# "Add MagentoCodegenFinalCheck PRE_TOOL and GIT_STAGED aspect":
	# https://github.com/dmitry-ai/harness/issues/1640
	# @used-by :meth:`MagentoCodegenFinalCheck.evaluate()`
	@classmethod
	def __evaluate_class(cls, rel: str, info: Mapping[str, object], xml_refs: tuple[frozenset[str], frozenset[str]]) -> list[tuple[str, str]]:
		out: list[tuple[str, str]] = []
		fqn, is_final, doc = (str(info['fqn']), bool(info['is_final']), str(info['doc']))
		m_final = cls.__FINAL_TAG_RE.search(doc)
		if is_final and None is not m_final:
			out.append((f'both:{rel}:{fqn}', f'MAGENTO-2 ({rel}): `{fqn}` cannot use `@final` PHPDoc and `final class` simultaneously; keep `final class` without `@final` or remove `final` when Magento 2 code generation applies.'))
		elif (not is_final) and None is not m_final and cls.CANONICAL_FINAL_DOC != f'@final{m_final.group(1)}'.strip():
			out.append((f'doc:{rel}:{fqn}', f'MAGENTO-2 ({rel}): `{fqn}` `@final` annotation must match exact canonical wording `{cls.CANONICAL_FINAL_DOC}`.'))
		bases = tuple(info['bases']) if isinstance(info['bases'], tuple) else ()
		non_int = any((b.rsplit('\\', 1)[-1] in cls.__NONINTERCEPT_TAILS for b in bases))
		hit = cls.__intercept_reason(fqn.lower(), bases, xml_refs) if (not non_int) and (not bool(info['is_abstract'])) else None
		if None is not hit:
			if is_final:
				out.append((f'final:{rel}:{fqn}', f'MAGENTO-2 ({rel}): `{fqn}` cannot be `final class` because {hit}; remove `final` and add `{cls.CANONICAL_FINAL_DOC}` (do not add NoninterceptableInterface to Magento framework components).'))
			if None is not info['bad_ctor']:
				out.append((f'ctor:{rel}:{fqn}', f"MAGENTO-2 ({rel}): `{fqn}::__construct()` cannot be `{info['bad_ctor']}` because {hit}; Magento 2 Interceptor requires a non-final public constructor."))
		return out
	# 2027-01-01
	# "Add MagentoCodegenFinalCheck PRE_TOOL and GIT_STAGED aspect":
	# https://github.com/dmitry-ai/harness/issues/1640
	# @used-by :meth:`MagentoCodegenFinalCheck.__evaluate_class()`
	@classmethod
	def __intercept_reason(cls, fqn_l: str, bases: tuple[str, ...], xml_refs: tuple[frozenset[str], frozenset[str]]) -> str | None:
		r: str | None = None
		for b in bases:
			if b in cls.__INTERCEPT_EXACT or b.startswith(cls.__INTERCEPT_PREFIXES) or b.endswith(cls.__INTERCEPT_SUFFIXES):
				r = f'it extends/implements Magento 2 codegen-interceptable type `{b}`'
				break
		if None is r:
			direct_refs, plugin_refs = xml_refs
			if fqn_l in direct_refs or fqn_l in plugin_refs or any((b in plugin_refs for b in bases)):
				r = 'module XML (`di.xml` or layout XML) references it for Magento 2 codegen/interception'
		return r
	# 2027-01-01
	# "Add MagentoCodegenFinalCheck PRE_TOOL and GIT_STAGED aspect":
	# https://github.com/dmitry-ai/harness/issues/1640
	# @used-by :meth:`MagentoCodegenFinalCheck.__xml_file_refs()`
	@staticmethod
	def __is_active_plugin(el: ET.Element) -> bool:
		return 'type' == el.tag.rsplit('}', 1)[-1] and any(('plugin' == c.tag.rsplit('}', 1)[-1] and str(c.attrib.get('disabled', '')).strip().lower() not in ('true', '1') for c in el))
	# 2027-01-01
	# "Add MagentoCodegenFinalCheck PRE_TOOL and GIT_STAGED aspect":
	# https://github.com/dmitry-ai/harness/issues/1640
	# @used-by :meth:`MagentoCodegenFinalCheck.evaluate()`
	@staticmethod
	def __locate_owned_module(target: Path, bound: Path | None) -> Path | None:
		tmp_root = Path(tempfile.gettempdir()).resolve()
		in_tmp, pkg_root = (target.is_relative_to(tmp_root), None)
		for anc in target.parents:
			if in_tmp and (anc == tmp_root or (not anc.is_relative_to(tmp_root))):
				break
			if ComposerModuleLocator.is_magento_composer_module(anc):
				mf = ComposerModuleLocator.read_manifest(anc) or {}
				name = str(mf.get('name') or '').strip().lower()
				reqs = {str(k).strip().lower() for k in (mf.get('require') or {})} if isinstance(mf.get('require'), dict) else set()
				pkg_root = anc if name.startswith('mage2pro/') or 'mage2pro/core' in reqs else None
				break
			if None is not bound and anc == bound:
				break
		return pkg_root
	# 2027-01-01
	# "Add MagentoCodegenFinalCheck PRE_TOOL and GIT_STAGED aspect":
	# https://github.com/dmitry-ai/harness/issues/1640
	# @used-by :meth:`MagentoCodegenFinalCheck.evaluate()`
	@classmethod
	def __module_xml_refs(cls, pkg_root: Path) -> tuple[frozenset[str], frozenset[str]]:
		files, sig = cls.__scan_module_xmls(pkg_root)
		key = pkg_root.resolve().as_posix().lower()
		cached = cls.__XML_CACHE.get(key) if files else None
		if not files:
			r: tuple[frozenset[str], frozenset[str]] = (frozenset(), frozenset())
		elif None is not cached and sig == cached[0]:
			r = cached[1]
		else:
			direct, plugins = (set(), set())
			for xf in files:
				cls.__xml_file_refs(xf, direct, plugins)
			r = (frozenset(direct), frozenset(plugins))
			if cls.__MAX_CACHE <= len(cls.__XML_CACHE) and key not in cls.__XML_CACHE:
				cls.__XML_CACHE.clear()
			cls.__XML_CACHE[key] = (sig, r)
		return r
	# 2027-01-01
	# "Add MagentoCodegenFinalCheck PRE_TOOL and GIT_STAGED aspect":
	# https://github.com/dmitry-ai/harness/issues/1640
	# @used-by :meth:`MagentoCodegenFinalCheck.__step_ident()`
	@classmethod
	def __parse_class_at(cls, toks: Sequence[tuple[str, str]], idx: int, ctx: tuple[str, dict[str, str], str]) -> tuple[dict[str, object] | None, int]:
		ns, uses, doc = ctx
		n, is_final, is_abs, k = (len(toks), False, False, idx - 1)
		while 0 <= k and 'ID' == toks[k][0] and toks[k][1].lower() in cls.__CLASS_MODS:
			is_final, is_abs, k = (is_final or 'final' == toks[k][1].lower(), is_abs or 'abstract' == toks[k][1].lower(), k - 1)
		is_new = 0 <= k and 'ID' == toks[k][0] and 'new' == toks[k][1].lower()
		if is_new or idx + 1 >= n or 'ID' != toks[idx + 1][0] or toks[idx + 1][1].lower() in ('extends', 'implements'):
			r: tuple[dict[str, object] | None, int] = (None, idx + 1)
		else:
			name = toks[idx + 1][1]
			fqn = f'{ns}\\{name}' if ns else name
			bases, body_s = cls.__parse_class_bases(toks, idx + 2, ns, uses)
			body_e = PhpLexer.skip_balanced(toks, body_s + 1, '{', '}') - 1 if body_s < n and '{' == toks[body_s][1] else body_s
			bad_ctor = cls.__ctor_violation(toks, body_s, body_e) if body_s < body_e else None
			r = ({'bad_ctor': bad_ctor, 'bases': bases, 'doc': doc, 'fqn': fqn, 'is_abstract': is_abs, 'is_final': is_final}, body_e + 1)
		return r
	# 2027-01-01
	# "Add MagentoCodegenFinalCheck PRE_TOOL and GIT_STAGED aspect":
	# https://github.com/dmitry-ai/harness/issues/1640
	# @used-by :meth:`MagentoCodegenFinalCheck.__parse_class_at()`
	@classmethod
	def __parse_class_bases(cls, toks: Sequence[tuple[str, str]], start: int, ns: str, uses: Mapping[str, str]) -> tuple[tuple[str, ...], int]:
		out: list[str] = []
		i, n, collecting = (start, len(toks), False)
		while i < n and '{' != toks[i][1]:
			kind, val = toks[i]
			if 'ID' == kind and val.lower() in ('extends', 'implements'):
				collecting, i = (True, i + 1)
			elif collecting and kind in ('ID', 'NS'):
				raw_name, i = cls.__read_qualified(toks, i)
				out.append(cls.__resolve_type(raw_name, ns, uses))
			else:
				i += 1
		return (tuple(out), i)
	# 2027-01-01
	# "Add MagentoCodegenFinalCheck PRE_TOOL and GIT_STAGED aspect":
	# https://github.com/dmitry-ai/harness/issues/1640
	# @used-by :meth:`MagentoCodegenFinalCheck.evaluate()`
	@classmethod
	def __parse_classes(cls, toks: Sequence[tuple[str, str]]) -> list[dict[str, object]]:
		out: list[dict[str, object]] = []
		st: dict[str, Any] = {'doc': '', 'ns': '', 'uses': {}}
		i, n = (0, len(toks))
		while i < n:
			k = toks[i][0]
			if 'DOC' == k:
				st['doc'], i = (toks[i][1], i + 1)
			elif 'ATTR' == k:
				i = PhpLexer.skip_balanced(toks, i + 1, '[', ']')
			elif 'ID' == k:
				i = cls.__step_ident(toks, i, st, out)
			else:
				st['doc'], i = ('', i + 1)
		return out
	# 2027-01-01
	# "Add MagentoCodegenFinalCheck PRE_TOOL and GIT_STAGED aspect":
	# https://github.com/dmitry-ai/harness/issues/1640
	# @used-by :meth:`MagentoCodegenFinalCheck.__parse_use()`
	@classmethod
	def __parse_group_use(cls, toks: Sequence[tuple[str, str]], start: int, pfx: str, uses: dict[str, str]) -> int:
		end = PhpLexer.skip_balanced(toks, start + 1, '{', '}')
		for grp in PhpLexer.split_comma_groups(toks[start + 1:min(len(toks), end - 1)]):
			if grp and (not ('ID' == grp[0][0] and grp[0][1].lower() in ('const', 'function'))):
				sub, j = cls.__read_qualified(grp, 0)
				alias = grp[j + 1][1] if j + 1 < len(grp) and 'ID' == grp[j][0] and 'as' == grp[j][1].lower() and 'ID' == grp[j + 1][0] else sub.rsplit('\\', 1)[-1]
				sub_l = sub.lstrip('\\').lower()
				if sub_l and alias:
					uses[alias.lower()] = f'{pfx}\\{sub_l}' if pfx else sub_l
		return end
	# 2027-01-01
	# "Add MagentoCodegenFinalCheck PRE_TOOL and GIT_STAGED aspect":
	# https://github.com/dmitry-ai/harness/issues/1640
	# @used-by :meth:`MagentoCodegenFinalCheck.__step_ident()`
	@classmethod
	def __parse_use(cls, toks: Sequence[tuple[str, str]], start: int, uses: dict[str, str]) -> int:
		i, n = (start, len(toks))
		skip = i < n and 'ID' == toks[i][0] and toks[i][1].lower() in ('const', 'function')
		while (not skip) and i < n and ';' != toks[i][1]:
			fqn, i = cls.__read_qualified(toks, i)
			if i < n and '{' == toks[i][1]:
				i = cls.__parse_group_use(toks, i, fqn.strip('\\').lower(), uses)
				break
			alias, i = (toks[i + 1][1], i + 2) if i + 1 < n and 'ID' == toks[i][0] and 'as' == toks[i][1].lower() and 'ID' == toks[i + 1][0] else (fqn.rsplit('\\', 1)[-1], i)
			if fqn and alias:
				uses[alias.lower()] = fqn.lstrip('\\').lower()
			if i >= n or ',' != toks[i][1]:
				break
			i += 1
		while i < n and ';' != toks[i][1]:
			i += 1
		return i + 1
	# 2027-01-01
	# "Add MagentoCodegenFinalCheck PRE_TOOL and GIT_STAGED aspect":
	# https://github.com/dmitry-ai/harness/issues/1640
	# @used-by :meth:`MagentoCodegenFinalCheck.__parse_class_bases()`
	# @used-by :meth:`MagentoCodegenFinalCheck.__parse_group_use()`
	# @used-by :meth:`MagentoCodegenFinalCheck.__parse_use()`
	# @used-by :meth:`MagentoCodegenFinalCheck.__step_ident()`
	@staticmethod
	def __read_qualified(toks: Sequence[tuple[str, str]], start: int) -> tuple[str, int]:
		parts, i, n = ([], start, len(toks))
		while i < n and toks[i][0] in ('ID', 'NS') and (not (parts and 'ID' == toks[i][0] and 'ID' == toks[i - 1][0])):
			parts.append(toks[i][1])
			i += 1
		return (''.join(parts), i)
	# 2027-01-01
	# "Add MagentoCodegenFinalCheck PRE_TOOL and GIT_STAGED aspect":
	# https://github.com/dmitry-ai/harness/issues/1640
	# @used-by :meth:`MagentoCodegenFinalCheck.evaluate()`
	@classmethod
	def __resolve_candidate(cls, ctx: StageContext) -> tuple[Path | None, Path | None]:
		raw_p = str(ctx.target.path or '').strip()
		is_pre = Stage.PRE_TOOL == ctx.stage and str(ctx.target.tool_name or '').strip().lower() in cls.__WRITE_TOOLS
		if (not (is_pre or Stage.GIT_STAGED == ctx.stage)) or (not raw_p.lower().endswith('.php')) or (not ctx.raw_text()):
			r: tuple[Path | None, Path | None] = (None, None)
		else:
			rr = Path(ctx.target.repo_root).resolve() if ctx.target.repo_root else None
			p = Path(raw_p)
			r = (p.resolve() if p.is_absolute() else ((rr / p).resolve() if None is not rr else p.resolve()), rr)
		return r
	# 2027-01-01
	# "Add MagentoCodegenFinalCheck PRE_TOOL and GIT_STAGED aspect":
	# https://github.com/dmitry-ai/harness/issues/1640
	# @used-by :meth:`MagentoCodegenFinalCheck.__parse_class_bases()`
	@staticmethod
	def __resolve_type(raw_name: str, ns: str, uses: Mapping[str, str]) -> str:
		if raw_name.startswith('\\'):
			r = raw_name.lstrip('\\').lower()
		else:
			head, sep, tail = raw_name.partition('\\')
			r = (f'{uses[head.lower()]}\\{tail.lower()}' if sep else uses[head.lower()]) if head.lower() in uses else (f'{ns.lower()}\\{raw_name.lower()}' if ns else raw_name.lower())
		return r
	# 2027-01-01
	# "Add MagentoCodegenFinalCheck PRE_TOOL and GIT_STAGED aspect":
	# https://github.com/dmitry-ai/harness/issues/1640
	# @used-by :meth:`MagentoCodegenFinalCheck.__module_xml_refs()`
	@classmethod
	def __scan_module_xmls(cls, pkg_root: Path) -> tuple[list[Path], tuple[tuple[str, int, int], ...]]:
		cands: list[Path] = []
		for pat in ('etc/di.xml', 'etc/*/di.xml', 'view/*/layout/*.xml'):
			try:
				cands.extend(sorted(pkg_root.glob(pat)))
			except OSError:
				continue
			if cls.MAX_XML_FILES < len(cands):
				break
		files, sig = ([], [])
		for f in cands if cands and cls.MAX_XML_FILES >= len(cands) else ():
			try:
				st = f.stat()
			except OSError:
				continue
			if f.is_file():
				files.append(f)
				sig.append((f.relative_to(pkg_root).as_posix().lower(), st.st_mtime_ns, st.st_size))
		return (files, tuple(sig))
	# 2027-01-01
	# "Add MagentoCodegenFinalCheck PRE_TOOL and GIT_STAGED aspect":
	# https://github.com/dmitry-ai/harness/issues/1640
	# @used-by :meth:`MagentoCodegenFinalCheck.__parse_classes()`
	@classmethod
	def __step_ident(cls, toks: Sequence[tuple[str, str]], i: int, st: dict[str, Any], out: list[dict[str, object]]) -> int:
		low = toks[i][1].lower()
		if 'namespace' == low:
			if i + 1 < len(toks) and 'NS' == toks[i + 1][0]:
				r = i + 1
			else:
				st['ns'], r = cls.__read_qualified(toks, i + 1)
				st['doc'], st['uses'] = ('', {})
		elif 'use' == low:
			r, st['doc'] = (cls.__parse_use(toks, i + 1, st['uses']), '')
		elif 'class' == low and (0 == i or '::' != toks[i - 1][1]):
			info, r = cls.__parse_class_at(toks, i, (st['ns'], st['uses'], st['doc']))
			if None is not info:
				out.append(info)
			st['doc'] = ''
		else:
			if low not in cls.__CLASS_MODS:
				st['doc'] = ''
			r = i + 1
		return r
	# 2027-01-01
	# "Add MagentoCodegenFinalCheck PRE_TOOL and GIT_STAGED aspect":
	# https://github.com/dmitry-ai/harness/issues/1640
	# @used-by :meth:`MagentoCodegenFinalCheck.__ctor_violation()`
	@classmethod
	def __track_ctor_mod(cls, k: str, v: str, mods: set[str]) -> None:
		low = v.lower() if 'ID' == k else ''
		if low in cls.__CTOR_MODS:
			mods.add(low)
		elif ';' == v:
			mods.clear()
	# 2027-01-01
	# "Add MagentoCodegenFinalCheck PRE_TOOL and GIT_STAGED aspect":
	# https://github.com/dmitry-ai/harness/issues/1640
	# @used-by :meth:`MagentoCodegenFinalCheck.__module_xml_refs()`
	@classmethod
	def __xml_file_refs(cls, xf: Path, direct: set[str], plugins: set[str]) -> None:
		try:
			raw = xf.read_text(encoding='utf-8', errors='replace')
		except OSError:
			raw = ''
		direct.update((m.group(1).lstrip('\\').lower() for m in cls.__PROXY_RE.finditer(raw)))
		try:
			root = ET.fromstring(raw)
		except ET.ParseError:
			root = None
		attrs = {'block': 'class', 'virtualType': 'type'}
		for el in root.iter() if None is not root else ():
			tag = el.tag.rsplit('}', 1)[-1]
			if tag in attrs:
				direct.add((el.attrib.get(attrs[tag]) or '').strip().lstrip('\\').lower())
			elif cls.__is_active_plugin(el):
				plugins.add((el.attrib.get('name') or '').strip().lstrip('\\').lower())
		direct.discard('')
		plugins.discard('')