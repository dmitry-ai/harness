# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Sequence
from pathlib import Path
from xml.etree import ElementTree as ET
from Df.Apps.Magento.Common.ComposerModuleLocator import ComposerModuleLocator
from Df.Apps.Magento.Common.PhpLexer import PhpLexer
# 2026-12-30
# "Require typed Sb plugin parameters and constructor-only optional-module guards":
# https://github.com/dmitry-ai/harness/issues/1385
from Df.Apps.Magento.Common.PluginSignaturePolicy import PluginSignaturePolicy
from Df.Harness.Aspect.Stage import Stage
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.Violation import Violation
import tempfile
# 2026-12-30
# "Enforce Magento module mirroring and optional-module compatibility":
# https://github.com/dmitry-ai/harness/issues/1333
class MagentoModuleMirrorCompatCheck:
	ASPECT_ID = 'magento.module_mirror_compat'
	RULE_REF = 'MAGENTO-4'
	__CORE_MIRROR_SUBDIRS = {'graphql': 'Df_GraphQL (GraphQL/)'}
	__OPTIONAL_MODULES = frozenset({'Magento_AdobeStockImageAdminUi', 'Magento_DirectoryGraphQl', 'Magento_GraphQl', 'Magento_GraphQlCache', 'Magento_Inventory', 'Magento_InventoryApi', 'Magento_InventoryCatalog', 'Magento_InventoryIndexer', 'Magento_InventorySales', 'Magento_StoreGraphQl'})
	__OPTIONAL_NS_PREFIXES = ('graphql\\', 'magento\\adobestockimageadminui\\', 'magento\\directorygraphql\\', 'magento\\graphql\\', 'magento\\graphqlcache\\', 'magento\\inventory', 'magento\\storegraphql\\')
	__PROMO_MODS = frozenset({'private', 'protected', 'public', 'readonly'})
	__WRITE_TOOLS = frozenset({'apply_patch', 'edit', 'edit_file', 'multi_replace_file_content', 'patch', 'replace_file_content', 'write', 'write_file', 'write_to_file'})
	# 2026-12-30
	# "Enforce Magento module mirroring and optional-module compatibility":
	# https://github.com/dmitry-ai/harness/issues/1333
	# @used-by tests/161–180/169.py::T169::_eval
	# @used-by tests/161–180/169.py::T169::t8
	def evaluate(self, ctx: StageContext) -> tuple[Violation, ...]:
		out: list[Violation] = []
		if self.__is_candidate(ctx):
			target, bound = self.__resolve_target(ctx)
			if None is not target:
				pkg_root, pkg_name = self.__locate_package(target, bound)
				if pkg_name.startswith('mage2pro/'):
					rel = target.relative_to(pkg_root).as_posix() if target.is_relative_to(pkg_root) else target.name
					for key, msg in self.__collect_issues(pkg_name, rel, ctx.raw_text() or ''):
						out.append(Violation(aspect_id=self.ASPECT_ID, rule_ref=self.RULE_REF, message=msg, fingerprint=key))
		return tuple(out)
	# 2026-12-30
	# "Enforce Magento module mirroring and optional-module compatibility":
	# https://github.com/dmitry-ai/harness/issues/1333
	# @used-by :meth:`MagentoModuleMirrorCompatCheck.__parse_group_use()`
	# @used-by :meth:`MagentoModuleMirrorCompatCheck.__parse_use()`
	@staticmethod
	def __bind_use_alias(toks: Sequence[tuple[str, str]], i: int, fqn: str, aliases: dict[str, str]) -> int:
		alias = fqn.rsplit('\\', 1)[-1]
		if i + 1 < len(toks) and 'ID' == toks[i][0] and 'as' == toks[i][1].lower():
			alias, i = (toks[i + 1][1], i + 2)
		if fqn and alias:
			aliases[alias.lower()] = fqn.lstrip('\\')
		return i
	# 2026-12-30
	# "Enforce Magento module mirroring and optional-module compatibility":
	# https://github.com/dmitry-ai/harness/issues/1333
	# @used-by :meth:`MagentoModuleMirrorCompatCheck.__collect_issues()`
	@classmethod
	def __check_framework_mirror(cls, rel: str, low: str) -> list[tuple[str, str]]:
		out: list[tuple[str, str]] = []
		if low.startswith('framework/'):
			parts = [p.removesuffix('.php') for p in low.split('/')[1:]]
			for token, mirror in cls.__CORE_MIRROR_SUBDIRS.items():
				if token in parts:
					out.append((f'mirror:{token}:{low}', f"MAGENTO-4 ({rel}): Magento core module '{token}' must live in mirrored {mirror}, not under Df_Framework"))
		return out
	# 2026-12-30
	# "Enforce Magento module mirroring and optional-module compatibility":
	# https://github.com/dmitry-ai/harness/issues/1333
	# @used-by :meth:`MagentoModuleMirrorCompatCheck.__collect_issues()`
	@classmethod
	def __check_module_xml(cls, rel: str, raw: str) -> list[tuple[str, str]]:
		out: list[tuple[str, str]] = []
		try:
			root = ET.fromstring(raw.strip()) if raw.strip() else None
		except ET.ParseError:
			root = None
		if None is not root:
			for node in root.findall('.//sequence/module'):
				name = str(node.attrib.get('name') or '').strip()
				if name in cls.__OPTIONAL_MODULES:
					out.append((f'seq:{name}', f"MAGENTO-4 ({rel}): omit optional Magento module '{name}' from <sequence> to preserve older Magento 2.x compatibility"))
		return out
	# 2026-12-30
	# "Enforce Magento module mirroring and optional-module compatibility":
	# https://github.com/dmitry-ai/harness/issues/1333
	# @used-by :meth:`MagentoModuleMirrorCompatCheck.__scan_func_params()`
	@classmethod
	def __check_param_tokens(cls, rel: str, param_toks: Sequence[tuple[str, str]], ns_ctx: tuple[str, dict[str, str]]) -> list[tuple[str, str]]:
		out: list[tuple[str, str]] = []
		for grp in PhpLexer.split_comma_groups(param_toks):
			var_idx = next((idx for idx, tk in enumerate(grp) if 'VAR' == tk[0]), -1)
			if -1 != var_idx:
				pre = [tk for tk in PhpLexer.strip_attrs(grp[:var_idx]) if not ('ID' == tk[0] and tk[1].lower() in cls.__PROMO_MODS)]
				raw_type, _, _ = PhpLexer.peel_param_prefix(pre)
				hit = cls.__optional_type_hit(raw_type, ns_ctx)
				if None is not hit:
					# 2026-12-30
					# "Require typed Sb plugin parameters and constructor-only optional-module guards":
					# https://github.com/dmitry-ai/harness/issues/1385
					out.append((f'type:{hit.lower()}', f"MAGENTO-4 ({rel}): hard __construct() parameter typehint '{hit}' breaks setup:di:compile on older Magento lacking optional modules; keep constructor parameter untyped and guard via class_exists(::class)"))
		return out
	# 2026-12-30
	# "Enforce Magento module mirroring and optional-module compatibility":
	# https://github.com/dmitry-ai/harness/issues/1333
	# @used-by :meth:`MagentoModuleMirrorCompatCheck.__collect_issues()`
	@classmethod
	def __check_php_optional_types(cls, rel: str, raw: str) -> list[tuple[str, str]]:
		out: list[tuple[str, str]] = []
		toks, _ = PhpLexer.tokenize(raw)
		if toks:
			ns_ctx = cls.__extract_ns_and_uses(toks)
			for idx, (kind, val) in enumerate(toks):
				if 'ID' == kind and cls.__is_func_keyword(toks, idx, val.lower()):
					out.extend(cls.__scan_func_params(rel, toks, idx, ns_ctx))
		return out
	# 2026-12-30
	# "Enforce Magento module mirroring and optional-module compatibility":
	# https://github.com/dmitry-ai/harness/issues/1333
	# @used-by :meth:`MagentoModuleMirrorCompatCheck.evaluate()`
	@classmethod
	def __collect_issues(cls, pkg_name: str, rel: str, raw: str) -> list[tuple[str, str]]:
		issues: list[tuple[str, str]] = []
		low = rel.replace('\\', '/').lower()
		if 'mage2pro/core' == pkg_name:
			issues.extend(cls.__check_framework_mirror(rel, low))
		if low.endswith('/etc/module.xml') or 'etc/module.xml' == low:
			issues.extend(cls.__check_module_xml(rel, raw))
		if low.endswith('.php') and '/test/' not in f'/{low}':
			issues.extend(cls.__check_php_optional_types(rel, raw))
		return issues
	# 2026-12-30
	# "Enforce Magento module mirroring and optional-module compatibility":
	# https://github.com/dmitry-ai/harness/issues/1333
	# @used-by :meth:`MagentoModuleMirrorCompatCheck.__check_php_optional_types()`
	@classmethod
	def __extract_ns_and_uses(cls, toks: Sequence[tuple[str, str]]) -> tuple[str, dict[str, str]]:
		ns, aliases, i, depth, ns_depth = ('', {}, 0, 0, 0)
		while i < len(toks):
			v = toks[i][1]
			if '{' == v or '}' == v:
				depth = depth + 1 if '{' == v else max(0, depth - 1)
				ns_depth = 0 if 0 == depth else ns_depth
				i += 1
			elif cls.__is_ns_decl(toks, i, depth):
				ns, i = cls.__read_qualified(toks, i + 1)
				ns_depth = 1 if i < len(toks) and '{' == toks[i][1] else 0
			elif cls.__is_top_use(toks, i, depth == ns_depth):
				i = cls.__parse_use(toks, i + 1, aliases)
			else:
				i += 1
		return (ns, aliases)
	# 2026-12-30
	# "Enforce Magento module mirroring and optional-module compatibility":
	# https://github.com/dmitry-ai/harness/issues/1333
	# @used-by :meth:`MagentoModuleMirrorCompatCheck.__check_php_optional_types()`
	@staticmethod
	def __is_func_keyword(toks: Sequence[tuple[str, str]], idx: int, low: str) -> bool:
		prev_op = toks[idx - 1][1] if 0 < idx else ''
		nxt_op = toks[idx + 1][1] if idx + 1 < len(toks) else ''
		if low not in ('fn', 'function') or prev_op in ('->', '::') or ':' == nxt_op:
			r = False
		elif 'fn' == low:
			r = nxt_op in ('(', '&')
		else:
			r = True
		return r
	# 2026-12-30
	# "Enforce Magento module mirroring and optional-module compatibility":
	# https://github.com/dmitry-ai/harness/issues/1333
	# @used-by :meth:`MagentoModuleMirrorCompatCheck.__extract_ns_and_uses()`
	@staticmethod
	def __is_ns_decl(toks: Sequence[tuple[str, str]], i: int, depth: int) -> bool:
		k, v = toks[i]
		prev_op = toks[i - 1][1] if 0 < i else ''
		return 0 == depth and 'ID' == k and 'namespace' == v.lower() and prev_op not in ('->', '::') and (i + 1 >= len(toks) or 'NS' != toks[i + 1][0])
	# 2026-12-30
	# "Enforce Magento module mirroring and optional-module compatibility":
	# https://github.com/dmitry-ai/harness/issues/1333
	# @used-by :meth:`MagentoModuleMirrorCompatCheck.__extract_ns_and_uses()`
	@staticmethod
	def __is_top_use(toks: Sequence[tuple[str, str]], i: int, at_top: bool) -> bool:
		k, v = toks[i]
		prev_op = toks[i - 1][1] if 0 < i else ''
		return at_top and 'ID' == k and 'use' == v.lower() and prev_op not in (')', '->', '::')
	# 2026-12-30
	# "Enforce Magento module mirroring and optional-module compatibility":
	# https://github.com/dmitry-ai/harness/issues/1333
	# @used-by :meth:`MagentoModuleMirrorCompatCheck.evaluate()`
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
	# 2026-12-30
	# "Enforce Magento module mirroring and optional-module compatibility":
	# https://github.com/dmitry-ai/harness/issues/1333
	# @used-by :meth:`MagentoModuleMirrorCompatCheck.evaluate()`
	@classmethod
	def __is_candidate(cls, ctx: StageContext) -> bool:
		r = False
		if Stage.GIT_STAGED == ctx.stage or str(ctx.target.tool_name or '') in cls.__WRITE_TOOLS:
			low_p = str(ctx.target.path or '').strip().replace('\\', '/').lower()
			if low_p:
				if ('/framework/' in f'/{low_p}' and any((tok in low_p for tok in cls.__CORE_MIRROR_SUBDIRS))) or low_p.endswith('/etc/module.xml') or 'etc/module.xml' == low_p:
					r = True
				elif low_p.endswith('.php'):
					low_r = (ctx.raw_text() or '').lower()
					r = 'function' in low_r or 'fn' in low_r
		return r
	# 2026-12-30
	# "Enforce Magento module mirroring and optional-module compatibility":
	# https://github.com/dmitry-ai/harness/issues/1333
	# @used-by :meth:`MagentoModuleMirrorCompatCheck.__check_param_tokens()`
	@classmethod
	def __optional_type_hit(cls, raw_type: str, ns_ctx: tuple[str, dict[str, str]]) -> str | None:
		r: str | None = None
		flat = raw_type.replace('?', '').replace('(', '').replace(')', '')
		for part in flat.split('|'):
			for seg in part.split('&'):
				clean = seg.strip()
				if clean:
					fqcn = cls.__resolve_fqcn(clean, ns_ctx[0], ns_ctx[1])
					if fqcn.lower().startswith(cls.__OPTIONAL_NS_PREFIXES):
						r = fqcn
						break
			if None is not r:
				break
		return r
	# 2026-12-30
	# "Enforce Magento module mirroring and optional-module compatibility":
	# https://github.com/dmitry-ai/harness/issues/1333
	# @used-by :meth:`MagentoModuleMirrorCompatCheck.__parse_use()`
	@classmethod
	def __parse_group_use(cls, toks: Sequence[tuple[str, str]], i: int, prefix: str, aliases: dict[str, str]) -> int:
		end = PhpLexer.skip_balanced(toks, i, '{', '}')
		pfx = prefix.strip('\\')
		for grp in PhpLexer.split_comma_groups(toks[i:max(i, end - 1)]):
			if grp and not ('ID' == grp[0][0] and grp[0][1].lower() in ('const', 'function')):
				sub, j = cls.__read_qualified(grp, 0)
				if sub:
					cls.__bind_use_alias(grp, j, f"{pfx}\\{sub.lstrip('\\')}", aliases)
		return end
	# 2026-12-30
	# "Enforce Magento module mirroring and optional-module compatibility":
	# https://github.com/dmitry-ai/harness/issues/1333
	# @used-by :meth:`MagentoModuleMirrorCompatCheck.__extract_ns_and_uses()`
	@classmethod
	def __parse_use(cls, toks: Sequence[tuple[str, str]], i: int, aliases: dict[str, str]) -> int:
		n = len(toks)
		if i < n and 'ID' == toks[i][0] and toks[i][1].lower() in ('const', 'function'):
			while i < n and ';' != toks[i][1]:
				i += 1
		else:
			while i < n and ';' != toks[i][1]:
				fqn, i = cls.__read_qualified(toks, i)
				if i < n and '{' == toks[i][1]:
					i = cls.__parse_group_use(toks, i + 1, fqn, aliases)
				else:
					i = cls.__bind_use_alias(toks, i, fqn, aliases)
				if i < n and ',' == toks[i][1]:
					i += 1
				else:
					break
		return i
	# 2026-12-30
	# "Enforce Magento module mirroring and optional-module compatibility":
	# https://github.com/dmitry-ai/harness/issues/1333
	# @used-by :meth:`MagentoModuleMirrorCompatCheck.__extract_ns_and_uses()`
	# @used-by :meth:`MagentoModuleMirrorCompatCheck.__parse_group_use()`
	# @used-by :meth:`MagentoModuleMirrorCompatCheck.__parse_use()`
	@staticmethod
	def __read_qualified(toks: Sequence[tuple[str, str]], i: int) -> tuple[str, int]:
		parts: list[str] = []
		while i < len(toks) and toks[i][0] in ('ID', 'NS'):
			if parts and toks[i][0] == toks[i - 1][0]:
				break
			parts.append(toks[i][1])
			i += 1
		return (''.join(parts), i)
	# 2026-12-30
	# "Enforce Magento module mirroring and optional-module compatibility":
	# https://github.com/dmitry-ai/harness/issues/1333
	# @used-by :meth:`MagentoModuleMirrorCompatCheck.__optional_type_hit()`
	@staticmethod
	def __resolve_fqcn(raw: str, ns: str, aliases: dict[str, str]) -> str:
		if raw.startswith('\\'):
			r = raw.lstrip('\\')
		else:
			head, *tail = raw.split('\\', 1)
			mapped = aliases.get(head.lower())
			r = (f'{mapped}\\{tail[0]}' if tail else mapped) if None is not mapped else (f"{ns.strip('\\')}\\{raw}" if ns else raw)
		return r
	# 2026-12-30
	# "Enforce Magento module mirroring and optional-module compatibility":
	# https://github.com/dmitry-ai/harness/issues/1333
	# @used-by :meth:`MagentoModuleMirrorCompatCheck.evaluate()`
	@classmethod
	def __resolve_target(cls, ctx: StageContext) -> tuple[Path | None, Path | None]:
		tool = str(ctx.target.tool_name or '')
		rr = Path(ctx.target.repo_root).resolve() if ctx.target.repo_root else None
		r: tuple[Path | None, Path | None] = (None, rr)
		if Stage.GIT_STAGED == ctx.stage or tool in cls.__WRITE_TOOLS:
			raw_p = str(ctx.target.path or '').strip()
			if raw_p:
				p = Path(raw_p)
				full = p.resolve() if p.is_absolute() else ((rr / p).resolve() if None is not rr else p.resolve())
				r = (full, rr)
		return r
	# 2026-12-30
	# "Enforce Magento module mirroring and optional-module compatibility":
	# https://github.com/dmitry-ai/harness/issues/1333
	# @used-by :meth:`MagentoModuleMirrorCompatCheck.__check_php_optional_types()`
	@classmethod
	def __scan_func_params(cls, rel: str, toks: Sequence[tuple[str, str]], fn_idx: int, ns_ctx: tuple[str, dict[str, str]]) -> list[tuple[str, str]]:
		out: list[tuple[str, str]] = []
		i = fn_idx + 1
		# 2026-12-30
		# "Require typed Sb plugin parameters and constructor-only optional-module guards":
		# https://github.com/dmitry-ai/harness/issues/1385
		if i < len(toks) and '&' == toks[i][1]:
			i += 1
		m_name = toks[i][1] if i < len(toks) and 'ID' == toks[i][0] else ''
		while i < len(toks) and '(' != toks[i][1] and '{' != toks[i][1] and ';' != toks[i][1]:
			i += 1
		if i < len(toks) and '(' == toks[i][1]:
			end = PhpLexer.skip_balanced(toks, i + 1, '(', ')')
			ptoks = toks[i + 1:max(i + 1, end - 1)]
			if '__construct' == m_name.lower():
				out.extend(cls.__check_param_tokens(rel, ptoks, ns_ctx))
			elif PluginSignaturePolicy.is_plugin_hook(rel, m_name, toks, fn_idx):
				out.extend(PluginSignaturePolicy.check_method(rel, m_name, ptoks, ns_ctx))
		return out