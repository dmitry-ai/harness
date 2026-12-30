# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Apps.Magento.Common.ComposerModuleLocator import ComposerModuleLocator
from Df.Harness.Aspect.Stage import Stage
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.Violation import Violation
import re
import tempfile
# 2026-12-30
# "Enforce inline 130-column PHPDoc @var placement and Interface|Implementation unions":
# https://github.com/dmitry-ai/harness/issues/1386
class MagentoPhpDocStyleCheck:
	ASPECT_ID = 'magento.php_doc_style'
	RIGHT_MARGIN = 130
	RULE_REF = 'CODE-2'
	TAB_WIDTH = 4
	__ASSIGN_RE = re.compile(r'^[ \t]*(\$[A-Za-z_]\w*)[ \t]*=[^=]')
	__DI_IFACE_REGISTRY: dict[str, tuple[str, str]] = {
		'magento\\catalog\\api\\data\\productinterface': ('Magento\\Catalog\\Model\\Product', ''),
		'magento\\framework\\app\\cacheinterface': ('Magento\\Framework\\App\\Cache', 'df_cache()'),
		'magento\\framework\\app\\requestinterface': ('Magento\\Framework\\App\\Request\\Http', 'df_request_o()'),
		'magento\\framework\\db\\adapter\\adapterinterface': ('Magento\\Framework\\DB\\Adapter\\Pdo\\Mysql', 'df_conn()'),
		'magento\\framework\\entitymanager\\entitymetadatainterface': ('Magento\\Framework\\EntityManager\\EntityMetadata', 'df_entity_metadata()'),
		'magento\\quote\\api\\data\\cartinterface': ('Magento\\Quote\\Model\\Quote', 'df_quote()'),
		'magento\\sales\\api\\data\\orderinterface': ('Magento\\Sales\\Model\\Order', ''),
		'magento\\store\\api\\data\\storeinterface': ('Magento\\Store\\Model\\Store', 'df_store()'),
	}
	__USE_IFACE_RE = re.compile(r'^[ \t]*use[ \t]+\\?(Magento\\[A-Za-z0-9_\\]*Interface)(?:[ \t]+as[ \t]+([A-Za-z_]\w*))?[ \t]*;', re.M)
	__VAR_ANY_RE = re.compile(r'/\*\*[ \t]*@var[ \t]+([^\s*]+)[ \t]+(\$[A-Za-z_]\w*)[ \t]*\*/')
	__VAR_DUP_RE = re.compile(r'/\*\*[ \t]*@var[ \t]+[^\s*]+[ \t]+(\$[A-Za-z_]\w*)[ \t]+\1(?=[ \t]*\*/|[ \t])')
	__VAR_LINE_RE = re.compile(r'^[ \t]*/\*\*[ \t]*@var[ \t]+([^\s*]+)[ \t]+(\$[A-Za-z_]\w*)[ \t]*\*/[ \t]*$')
	__WRITE_TOOLS = frozenset({'apply_patch', 'edit', 'edit_file', 'multi_replace_file_content', 'patch', 'replace_file_content', 'write', 'write_file', 'write_to_file'})
	# 2026-12-30
	# "Enforce inline 130-column PHPDoc @var placement and Interface|Implementation unions":
	# https://github.com/dmitry-ai/harness/issues/1386
	# @used-by tests/181–200/185.py::T185::_eval
	# @used-by tests/181–200/185.py::T185::t4
	def evaluate(self, ctx: StageContext) -> tuple[Violation, ...]:
		out: list[Violation] = []
		if self.__is_candidate(ctx):
			target, bound = self.__resolve_target(ctx)
			if None is not target:
				pkg_root = self.__locate_owned_module(target, bound)
				if None is not pkg_root:
					rel = target.relative_to(pkg_root).as_posix() if target.is_relative_to(pkg_root) else target.name
					for key, msg in self.__collect_issues(rel, ctx.raw_text() or ''):
						out.append(Violation(aspect_id=self.ASPECT_ID, rule_ref=self.RULE_REF, message=msg, fingerprint=key))
		return tuple(out)
	# 2026-12-30
	# "Enforce inline 130-column PHPDoc @var placement and Interface|Implementation unions":
	# https://github.com/dmitry-ai/harness/issues/1386
	# @used-by :meth:`MagentoPhpDocStyleCheck.__collect_issues()`
	@classmethod
	def __check_dup_var(cls, rel: str, raw: str) -> list[tuple[str, str]]:
		return [(f'dup_var:{m.group(1).lower()}', f'CODE-2 ({rel}): Duplicate variable name {m.group(1)} {m.group(1)} in @var PHPDoc') for m in cls.__VAR_DUP_RE.finditer(raw)]
	# 2026-12-30
	# "Enforce inline 130-column PHPDoc @var placement and Interface|Implementation unions":
	# https://github.com/dmitry-ai/harness/issues/1386
	# @used-by :meth:`MagentoPhpDocStyleCheck.__collect_issues()`
	@classmethod
	def __check_iface_unions(cls, rel: str, raw: str) -> list[tuple[str, str]]:
		out: list[tuple[str, str]] = []
		aliases = cls.__extract_di_iface_aliases(raw)
		if aliases and (not cls.__is_test_path(rel)):
			for m in cls.__VAR_ANY_RE.finditer(raw):
				t_expr, v_name = (m.group(1), m.group(2))
				if '&' not in t_expr:
					non_null = [p.strip().lstrip('?\\') for p in t_expr.split('|') if p.strip() and 'null' != p.strip().lower()]
					if 1 == len(non_null) and non_null[0] in aliases:
						al = non_null[0]
						impl, facade = aliases[al]
						hint = f" or reuse {facade}" if facade else ''
						out.append((f'iface_var:{al.lower()}:{v_name.lower()}', f"CODE-2 ({rel}): Pair Magento DI interface '{al}' in @var for {v_name} with concrete '{impl}' (/** @var {al}|<Impl> {v_name} */{hint} per mage2pro/Programming/PHP.md#II/A.5.3)"))
		return out
	# 2026-12-30
	# "Enforce inline 130-column PHPDoc @var placement and Interface|Implementation unions":
	# https://github.com/dmitry-ai/harness/issues/1386
	# @used-by :meth:`MagentoPhpDocStyleCheck.__collect_issues()`
	@classmethod
	def __check_inline_var(cls, rel: str, raw: str) -> list[tuple[str, str]]:
		lines = raw.replace('\r\n', '\n').replace('\r', '\n').splitlines()
		out: list[tuple[str, str]] = []
		for idx in range(len(lines) - 1):
			m_doc = cls.__VAR_LINE_RE.match(lines[idx])
			if None is not m_doc and cls.__is_single_line_stmt(lines[idx + 1]):
				m_asg = cls.__ASSIGN_RE.match(lines[idx + 1])
				if None is not m_asg and m_asg.group(1) == m_doc.group(2):
					doc_s = lines[idx].strip()
					combined = f'{lines[idx + 1].rstrip()} {doc_s}'
					if cls.RIGHT_MARGIN >= len(combined.expandtabs(cls.TAB_WIDTH)):
						out.append((f'inline_var:{m_doc.group(2).lower()}', f'CODE-2 ({rel}:{idx + 1}): Place {doc_s} trailing on the assignment line (combined width <= {cls.RIGHT_MARGIN} cols per mage2pro/Programming/PHP.md#II/A.5.3)'))
		return out
	# 2026-12-30
	# "Enforce inline 130-column PHPDoc @var placement and Interface|Implementation unions":
	# https://github.com/dmitry-ai/harness/issues/1386
	# @used-by :meth:`MagentoPhpDocStyleCheck.evaluate()`
	@classmethod
	def __collect_issues(cls, rel: str, raw: str) -> list[tuple[str, str]]:
		return [*cls.__check_inline_var(rel, raw), *cls.__check_dup_var(rel, raw), *cls.__check_iface_unions(rel, raw)]
	# 2026-12-30
	# "Enforce inline 130-column PHPDoc @var placement and Interface|Implementation unions":
	# https://github.com/dmitry-ai/harness/issues/1386
	# @used-by :meth:`MagentoPhpDocStyleCheck.__check_iface_unions()`
	@classmethod
	def __extract_di_iface_aliases(cls, raw: str) -> dict[str, tuple[str, str]]:
		r: dict[str, tuple[str, str]] = {}
		for m in cls.__USE_IFACE_RE.finditer(raw):
			fqcn = m.group(1)
			spec = cls.__DI_IFACE_REGISTRY.get(fqcn.lower())
			if None is not spec:
				alias = m.group(2) or fqcn.rsplit('\\', 1)[-1]
				r[alias] = spec
		return r
	# 2026-12-30
	# "Enforce inline 130-column PHPDoc @var placement and Interface|Implementation unions":
	# https://github.com/dmitry-ai/harness/issues/1386
	# @used-by :meth:`MagentoPhpDocStyleCheck.evaluate()`
	@classmethod
	def __is_candidate(cls, ctx: StageContext) -> bool:
		r = False
		if Stage.GIT_STAGED == ctx.stage or str(ctx.target.tool_name or '') in cls.__WRITE_TOOLS:
			low_p = str(ctx.target.path or '').strip().replace('\\', '/').lower()
			if low_p.endswith(('.php', '.phtml')):
				r = '@var' in (ctx.raw_text() or '')
		return r
	# 2026-12-30
	# "Enforce inline 130-column PHPDoc @var placement and Interface|Implementation unions":
	# https://github.com/dmitry-ai/harness/issues/1386
	# @used-by :meth:`MagentoPhpDocStyleCheck.__check_inline_var()`
	@staticmethod
	def __is_single_line_stmt(line: str) -> bool:
		s = line.rstrip()
		r, q = (s.endswith(';'), '')
		if r:
			esc, i, n = (False, 0, len(s))
			while i < n:
				c = s[i]
				if q:
					q, esc = (q, False) if esc else (('', False) if c == q else (q, '\\' == c))
				elif c in {'"', "'"}:
					q = c
				elif c in {'#', '/'} and ('#' == c or (i + 1 < n and s[i + 1] in {'/', '*'})) or s.startswith('?>', i):
					r = False
					break
				i += 1
		return r and (not q)
	# 2026-12-30
	# "Enforce inline 130-column PHPDoc @var placement and Interface|Implementation unions":
	# https://github.com/dmitry-ai/harness/issues/1386
	# @used-by :meth:`MagentoPhpDocStyleCheck.__check_iface_unions()`
	@staticmethod
	def __is_test_path(rel: str) -> bool:
		low = rel.replace('\\', '/').lower()
		parts = [p for p in low.split('/') if p]
		return 'test' in parts or 'tests' in parts or low.endswith('test.php')
	# 2026-12-30
	# "Enforce inline 130-column PHPDoc @var placement and Interface|Implementation unions":
	# https://github.com/dmitry-ai/harness/issues/1386
	# @used-by :meth:`MagentoPhpDocStyleCheck.evaluate()`
	@staticmethod
	def __locate_owned_module(target: Path, bound: Path | None) -> Path | None:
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
			if None is not bound and anc == bound:
				break
		return pkg_root
	# 2026-12-30
	# "Enforce inline 130-column PHPDoc @var placement and Interface|Implementation unions":
	# https://github.com/dmitry-ai/harness/issues/1386
	# @used-by :meth:`MagentoPhpDocStyleCheck.evaluate()`
	@staticmethod
	def __resolve_target(ctx: StageContext) -> tuple[Path | None, Path | None]:
		rr = Path(ctx.target.repo_root).resolve() if ctx.target.repo_root else None
		raw_p = str(ctx.target.path or '').strip()
		if raw_p:
			p = Path(raw_p)
			full: Path | None = p.resolve() if p.is_absolute() else ((rr / p).resolve() if None is not rr else p.resolve())
		else:
			full = None
		return (full, rr)