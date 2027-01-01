# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Sequence
from pathlib import Path
from Df.Apps.Magento.Common.ComposerModuleLocator import ComposerModuleLocator
# 2027-01-01
# "Refine facade @var hints and guard authored @var deletion in MagentoPhpDocStyleCheck":
# https://github.com/dmitry-ai/harness/issues/1621
from Df.Apps.Magento.Common.PhpLexer import PhpLexer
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
	# 2027-01-01
	# "Refine facade @var hints and guard authored @var deletion in MagentoPhpDocStyleCheck":
	# https://github.com/dmitry-ai/harness/issues/1621
	__FACADE_NAMES: tuple[str, ...] = tuple(sorted({f[:-2].lower() for _, f in __DI_IFACE_REGISTRY.values() if f.endswith('()')}))
	__INTERP_VAR_RE = re.compile(r'(?<!\\)\$(?:\{)?([A-Za-z_]\w*)')
	__PROMO_MODS = frozenset({'final', 'private', 'protected', 'public', 'readonly'})
	__USE_IFACE_RE = re.compile(r'^[ \t]*use[ \t]+\\?(Magento\\[A-Za-z0-9_\\]*Interface)(?:[ \t]+as[ \t]+([A-Za-z_]\w*))?[ \t]*;', re.M)
	__VAR_ANY_RE = re.compile(r'/\*\*[ \t]*@var[ \t]+([^\s*]+)[ \t]+(\$[A-Za-z_]\w*)[ \t]*\*/')
	__VAR_DUP_RE = re.compile(r'/\*\*[ \t]*@var[ \t]+[^\s*]+[ \t]+(\$[A-Za-z_]\w*)[ \t]+\1(?=[ \t]*\*/|[ \t])')
	__VAR_LINE_RE = re.compile(r'^[ \t]*/\*\*[ \t]*@var[ \t]+([^\s*]+)[ \t]+(\$[A-Za-z_]\w*)[ \t]*\*/[ \t]*$')
	# 2027-01-01
	# "Refine facade @var hints and guard authored @var deletion in MagentoPhpDocStyleCheck":
	# https://github.com/dmitry-ai/harness/issues/1621
	__VAR_TAG_RE = re.compile(r'@var[ \t]+(?:[^$\r\n*]+?[ \t]+)?(\$[A-Za-z_]\w*)(?![A-Za-z0-9_])')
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
					# 2027-01-01
					# "Refine facade @var hints and guard authored @var deletion in MagentoPhpDocStyleCheck":
					# https://github.com/dmitry-ai/harness/issues/1621
					for key, msg in self.__collect_issues(rel, ctx.raw_text() or '', ctx.baseline_text()):
						out.append(Violation(aspect_id=self.ASPECT_ID, rule_ref=self.RULE_REF, message=msg, fingerprint=key))
		return tuple(out)
	# 2027-01-01
	# "Refine facade @var hints and guard authored @var deletion in MagentoPhpDocStyleCheck":
	# https://github.com/dmitry-ai/harness/issues/1621
	# @used-by :meth:`MagentoPhpDocStyleCheck.__check_iface_unions()`
	@classmethod
	def __assigns_facade(cls, lines: list[str], pos: tuple[int, int], v_name: str, facade: str) -> bool:
		idx, col = pos
		cur_toks = [t for t in PhpLexer.tokenize('<?php ' + lines[idx][:col])[0] if 'DOC' != t[0]]
		if cur_toks:
			toks = cur_toks
		else:
			toks = [t for t in PhpLexer.tokenize('<?php ' + lines[idx + 1])[0] if 'DOC' != t[0]] if idx + 1 < len(lines) else []
		return cls.__toks_assign_facade(toks, v_name, (facade[:-2].lower(),))
	# 2027-01-01
	# "Refine facade @var hints and guard authored @var deletion in MagentoPhpDocStyleCheck":
	# https://github.com/dmitry-ai/harness/issues/1621
	# @used-by :meth:`MagentoPhpDocStyleCheck.__collect_issues()`
	@classmethod
	def __check_deleted_vars(cls, rel: str, raw: str, base: str | None) -> list[tuple[str, str]]:
		out: list[tuple[str, str]] = []
		if None is not base and '@var' in base and base != raw:
			b_scopes, c_scopes = (cls.__extract_scopes(base), cls.__extract_scopes(raw))
			for key, (b_ptypes, b_toks) in b_scopes.items():
				if key in c_scopes:
					c_ptypes, c_toks = c_scopes[key]
					if gone := sorted(cls.__extract_var_tags(b_toks) - cls.__extract_var_tags(c_toks)):
						used, label = (cls.__used_vars(c_toks), key or '<file>')
						for v in gone:
							if not cls.__is_var_deletion_exempt(v, (b_ptypes, c_ptypes), used, c_toks):
								out.append((f'del_var:{key}:{v.lower()}', f'CODE-1/CODE-2 ({rel}): Do not delete existing authored @var annotation for {v} in {label}; fix the analyzer or type instead of removing author PHPDoc'))
		return out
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
			norm = raw.replace('\r\n', '\n').replace('\r', '\n')
			lines = norm.splitlines()
			for m in cls.__VAR_ANY_RE.finditer(norm):
				t_expr, v_name = (m.group(1), m.group(2))
				non_null = [p.strip().lstrip('?\\') for p in t_expr.split('|') if p.strip() and 'null' != p.strip().lower()] if '&' not in t_expr else []
				if 1 == len(non_null) and non_null[0] in aliases:
					al = non_null[0]
					impl, facade = aliases[al]
					# 2027-01-01
					# "Refine facade @var hints and guard authored @var deletion in MagentoPhpDocStyleCheck":
					# https://github.com/dmitry-ai/harness/issues/1621
					pos = (norm.count('\n', 0, m.start()), m.start() - (norm.rfind('\n', 0, m.start()) + 1))
					if facade and cls.__assigns_facade(lines, pos, v_name, facade):
						msg = f'CODE-2 ({rel}): Remove redundant @var for {v_name}; {facade} already returns the typed {al} facade'
					else:
						msg = f"CODE-2 ({rel}): Pair Magento DI interface '{al}' in @var for {v_name} with concrete '{impl}' (/** @var {al}|<Impl> {v_name} */{' or reuse ' + facade if facade else ''} per mage2pro/Programming/PHP.md#II/A.5.3)"
					out.append((f'iface_var:{al.lower()}:{v_name.lower()}', msg))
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
	def __collect_issues(cls, rel: str, raw: str, base: str | None=None) -> list[tuple[str, str]]:
		# 2027-01-01
		# "Refine facade @var hints and guard authored @var deletion in MagentoPhpDocStyleCheck":
		# https://github.com/dmitry-ai/harness/issues/1621
		return [*cls.__check_inline_var(rel, raw), *cls.__check_dup_var(rel, raw), *cls.__check_iface_unions(rel, raw), *cls.__check_deleted_vars(rel, raw, base)]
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
	# 2027-01-01
	# "Refine facade @var hints and guard authored @var deletion in MagentoPhpDocStyleCheck":
	# https://github.com/dmitry-ai/harness/issues/1621
	# @used-by :meth:`MagentoPhpDocStyleCheck.__check_deleted_vars()`
	@classmethod
	def __extract_scopes(cls, raw: str) -> dict[str, tuple[dict[str, str], list[tuple[str, str]]]]:
		toks, _ = PhpLexer.tokenize(raw)
		scopes: dict[str, tuple[dict[str, str], list[tuple[str, str]]]] = {}
		top_toks, seen, i, n = ([], {}, 0, len(toks))
		while i < n:
			parsed = cls.__try_parse_func(toks, i) if ('ID' == toks[i][0] and 'function' == toks[i][1].lower()) else None
			if None is not parsed:
				base_k, ptypes, body, nxt = parsed
				seen[base_k] = seen.get(base_k, 0) + 1
				key = base_k if 1 == seen[base_k] else f'{base_k}#{seen[base_k]}'
				scopes[key] = (ptypes, body)
				i = nxt
			else:
				top_toks.append(toks[i])
				i += 1
		scopes[''] = ({}, top_toks)
		return scopes
	# 2027-01-01
	# "Refine facade @var hints and guard authored @var deletion in MagentoPhpDocStyleCheck":
	# https://github.com/dmitry-ai/harness/issues/1621
	# @used-by :meth:`MagentoPhpDocStyleCheck.__check_deleted_vars()`
	@classmethod
	def __extract_var_tags(cls, toks: Sequence[tuple[str, str]]) -> set[str]:
		return {v for k, raw in toks if 'DOC' == k for v in cls.__VAR_TAG_RE.findall(raw)}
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
				# 2027-01-01
				# "Refine facade @var hints and guard authored @var deletion in MagentoPhpDocStyleCheck":
				# https://github.com/dmitry-ai/harness/issues/1621
				r = '@var' in (ctx.raw_text() or '') or '@var' in (ctx.baseline_text() or '')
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
	# 2027-01-01
	# "Refine facade @var hints and guard authored @var deletion in MagentoPhpDocStyleCheck":
	# https://github.com/dmitry-ai/harness/issues/1621
	# @used-by :meth:`MagentoPhpDocStyleCheck.__check_deleted_vars()`
	@classmethod
	def __is_var_deletion_exempt(cls, v_name: str, ptypes: tuple[dict[str, str], dict[str, str]], used: set[str], c_toks: Sequence[tuple[str, str]]) -> bool:
		b_ptypes, c_ptypes = ptypes
		c_t = c_ptypes.get(v_name, '')
		newly_typed = bool(c_t) and b_ptypes.get(v_name, '') != c_t
		return (v_name not in used) or newly_typed or cls.__toks_assign_facade(c_toks, v_name, cls.__FACADE_NAMES)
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
	# 2027-01-01
	# "Refine facade @var hints and guard authored @var deletion in MagentoPhpDocStyleCheck":
	# https://github.com/dmitry-ai/harness/issues/1621
	# @used-by :meth:`MagentoPhpDocStyleCheck.__try_parse_func()`
	@classmethod
	def __parse_param_types(cls, param_toks: Sequence[tuple[str, str]]) -> dict[str, str]:
		out: dict[str, str] = {}
		for grp in PhpLexer.split_comma_groups(param_toks):
			v_idx = next((idx for idx, tk in enumerate(grp) if 'VAR' == tk[0]), -1)
			if -1 != v_idx:
				pre = [tk for tk in PhpLexer.strip_attrs(grp[:v_idx]) if not ('ID' == tk[0] and tk[1].lower() in cls.__PROMO_MODS)]
				out[grp[v_idx][1]] = PhpLexer.peel_param_prefix(pre)[0]
		return out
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
	# 2027-01-01
	# "Refine facade @var hints and guard authored @var deletion in MagentoPhpDocStyleCheck":
	# https://github.com/dmitry-ai/harness/issues/1621
	# @used-by :meth:`MagentoPhpDocStyleCheck.__assigns_facade()`
	# @used-by :meth:`MagentoPhpDocStyleCheck.__is_var_deletion_exempt()`
	@staticmethod
	def __toks_assign_facade(toks: Sequence[tuple[str, str]], v_name: str, facades: Sequence[str]) -> bool:
		r, i, n = (False, 0, len(toks))
		while i + 3 < n:
			if 'VAR' == toks[i][0] and v_name == toks[i][1] and ('OP', '=') == toks[i + 1]:
				j = i + 3 if ('NS', '\\') == toks[i + 2] else i + 2
				if j + 1 < n and 'ID' == toks[j][0] and toks[j][1].lower() in facades and ('OP', '(') == toks[j + 1]:
					end = PhpLexer.skip_balanced(toks, j + 2, '(', ')')
					if end < n and ('OP', ';') == toks[end]:
						r = True
						break
			i += 1
		return r
	# 2027-01-01
	# "Refine facade @var hints and guard authored @var deletion in MagentoPhpDocStyleCheck":
	# https://github.com/dmitry-ai/harness/issues/1621
	# @used-by :meth:`MagentoPhpDocStyleCheck.__extract_scopes()`
	@classmethod
	def __try_parse_func(cls, toks: Sequence[tuple[str, str]], i: int) -> tuple[str, dict[str, str], list[tuple[str, str]], int] | None:
		r: tuple[str, dict[str, str], list[tuple[str, str]], int] | None = None
		n = len(toks)
		j = i + 2 if i + 1 < n and ('OP', '&') == toks[i + 1] else i + 1
		if j + 1 < n and 'ID' == toks[j][0] and ('OP', '(') == toks[j + 1]:
			p_end = PhpLexer.skip_balanced(toks, j + 2, '(', ')')
			k = p_end
			while k < n and toks[k][1] not in ('{', ';'):
				k += 1
			if k < n and '{' == toks[k][1]:
				b_end = PhpLexer.skip_balanced(toks, k + 1, '{', '}')
				r = (toks[j][1].lower(), cls.__parse_param_types(toks[j + 2:p_end - 1]), list(toks[k + 1:b_end - 1]), b_end)
		return r
	# 2027-01-01
	# "Refine facade @var hints and guard authored @var deletion in MagentoPhpDocStyleCheck":
	# https://github.com/dmitry-ai/harness/issues/1621
	# @used-by :meth:`MagentoPhpDocStyleCheck.__check_deleted_vars()`
	@classmethod
	def __used_vars(cls, toks: Sequence[tuple[str, str]]) -> set[str]:
		out: set[str] = set()
		for k, v in toks:
			if 'VAR' == k:
				out.add(v)
			elif 'STR' == k and (v.startswith('"') or (v.startswith('<<<') and (not v[3:].lstrip().startswith("'")))):
				out.update((f'${m}' for m in cls.__INTERP_VAR_RE.findall(v)))
		return out