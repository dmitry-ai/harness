# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Sequence
from typing import Any
from Df.Apps.Magento.Common.PhpLexer import PhpLexer
from Df.Apps.Magento.Common.PhpTestAnalyzer import PhpTestAnalyzer
import re
# 2026-12-30
# "Extract PhpTestStrictRules and ban manual autoloaders, require/eval, and setUpBeforeClass class_exists in PHP tests":
# https://github.com/dmitry-ai/harness/issues/1426
class PhpTestStrictRules:
	__BANNED_AUTOLOADERS = frozenset({'spl_autoload_register', 'spl_autoload_unregister'})
	__BANNED_INCLUDES = frozenset({'eval', 'include', 'include_once', 'require', 'require_once'})
	__BANNED_PRELOAD = frozenset({'class_exists', 'interface_exists'})
	__OM_TARGETS = frozenset({'magento\\framework\\app\\objectmanager', 'objectmanager'})
	__PHPUNIT_BASES = frozenset({'phpunit\\framework\\testcase', 'phpunit_framework_testcase', 'testcase'})
	__PHPUNIT_STATIC_EXACT = frozenset({'any', 'atleastonce', 'createconfiguredstub', 'createstub', 'exactly', 'fail', 'marktestincomplete', 'marktestskipped', 'never', 'once'})
	__RUNTIME_GLOBALS = frozenset({'df_app', 'df_cfg', 'df_conn', 'df_customer', 'df_db', 'df_module_dir', 'df_om', 'df_order', 'df_product', 'df_quote', 'df_store'})
	__STRICT_T_RE = re.compile(r'^t\d{2,}$')
	__STUB_CREATORS = frozenset({'createconfiguredstub', 'createmock', 'createstub', 'getmockbuilder'})
	__TEST_METHOD_RE = re.compile(r'^(?:test\w*|t\d+)$')
	__VERBOSE_TEST_RE = re.compile(r'^(?:test\w*|t\d)$', re.I)
	# 2026-12-30
	# "Extract PhpTestStrictRules and ban manual autoloaders, require/eval, and setUpBeforeClass class_exists in PHP tests":
	# https://github.com/dmitry-ai/harness/issues/1426
	# @used-by :meth:`PhpTestStrictRules.__strict_method_body()`
	@classmethod
	def __collect_preload_items(cls, mtoks: Sequence[tuple[str, str]], meta: tuple[str, str, str], out: list[tuple[tuple[str, str], str]]) -> None:
		cname, mname, rel = meta
		for i, (k, v) in enumerate(mtoks):
			if 'ID' == k and v.lower() in cls.__BANNED_PRELOAD and i + 1 < len(mtoks) and '(' == mtoks[i + 1][1] and 'global' == PhpTestAnalyzer.classify_call(mtoks, i):
				fn = v.lower()
				out.append((('setup_preload', f'{cname}.{mname}:{fn}'), f"MAGENTO-2 ({rel}): '{fn}()' preloading wall in setUpBeforeClass() prohibited; rely on magento-phpunit-check worktree bootstrap"))
	# 2026-12-30
	# "Extract PhpTestStrictRules and ban manual autoloaders, require/eval, and setUpBeforeClass class_exists in PHP tests":
	# https://github.com/dmitry-ai/harness/issues/1426
	# @used-by :meth:`PhpTestStrictRules.__strict_methods_and_setup()`
	@classmethod
	def __has_runtime_ref(cls, c_toks: Sequence[tuple[str, str]], info: dict[str, Any]) -> bool:
		c_glob, _ = PhpTestAnalyzer.collect_calls(c_toks)
		if bool(c_glob & cls.__RUNTIME_GLOBALS):
			r = True
		else:
			ns, aliases = (info['ns'], info['aliases'])
			r = any(('ID' == k and ('objectmanager' == v.lower() or PhpTestAnalyzer.resolve_name(v, ns, aliases) in cls.__OM_TARGETS or PhpTestAnalyzer.resolve_name(v, ns, aliases).endswith('\\objectmanager')) for k, v in c_toks))
		return r
	# 2026-12-30
	# "Extract PhpTestStrictRules and ban manual autoloaders, require/eval, and setUpBeforeClass class_exists in PHP tests":
	# https://github.com/dmitry-ai/harness/issues/1426
	# @used-by :meth:`PhpTestStrictRules.collect_strict_parsed()`
	@classmethod
	def __strict_bootstrap_items(cls, toks: Sequence[tuple[str, str]], rel: str) -> list[tuple[tuple[str, str], str]]:
		out, n = ([], len(toks))
		for i, (k, v) in enumerate(toks):
			if 'ID' != k:
				continue
			low = v.lower()
			if low in cls.__BANNED_AUTOLOADERS and i + 1 < n and '(' == toks[i + 1][1] and 'global' == PhpTestAnalyzer.classify_call(toks, i):
				out.append((('banned_autoloader', low), f"MAGENTO-2 ({rel}): manual autoloader '{low}()' prohibited in PHPUnit tests; use magento-phpunit-check"))
			elif low in cls.__BANNED_INCLUDES and cls.__is_bare_include(toks, i, low):
				out.append((('banned_include', low), f"MAGENTO-2 ({rel}): '{low}' loader prohibited in PHPUnit tests; use magento-phpunit-check"))
		return out
	# 2026-12-30
	# "Extract PhpTestStrictRules and ban manual autoloaders, require/eval, and setUpBeforeClass class_exists in PHP tests":
	# https://github.com/dmitry-ai/harness/issues/1426
	# @used-by :meth:`PhpTestStrictRules.__strict_bootstrap_items()`
	@staticmethod
	def __is_bare_include(toks: Sequence[tuple[str, str]], i: int, low: str) -> bool:
		prev = toks[i - 1] if 0 < i else ('', '')
		nxt = toks[i + 1] if i + 1 < len(toks) else ('', '')
		bad_prev = 'NS' == prev[0] or ('OP' == prev[0] and prev[1] in ('->', '::')) or ('ID' == prev[0] and prev[1].lower() in ('class', 'const', 'function', 'use'))
		bad_nxt = 'OP' == nxt[0] and nxt[1] in (':', '=')
		if bad_prev or bad_nxt:
			r = False
		elif 'eval' == low:
			r = '(' == nxt[1]
		else:
			r = True
		return r
	# 2026-12-30
	# "Extract PhpTestStrictRules and ban manual autoloaders, require/eval, and setUpBeforeClass class_exists in PHP tests":
	# https://github.com/dmitry-ai/harness/issues/1426
	# @used-by :meth:`PhpTestStrictRules.collect_strict_parsed()`
	@classmethod
	def __strict_call_items(cls, toks: Sequence[tuple[str, str]], classes: list[dict[str, Any]], rel: str) -> list[tuple[tuple[str, str], str]]:
		out: list[tuple[tuple[str, str], str]] = []
		for c in classes:
			if cls.is_test_class(c):
				cls.__strict_method_calls(toks, c, rel, out)
		return out
	# 2026-12-30
	# "Extract PhpTestStrictRules and ban manual autoloaders, require/eval, and setUpBeforeClass class_exists in PHP tests":
	# https://github.com/dmitry-ai/harness/issues/1426
	# @used-by :meth:`PhpTestStrictRules.collect_strict_parsed()`
	@classmethod
	def __strict_class_items(cls, toks: Sequence[tuple[str, str]], classes: list[dict[str, Any]], rel: str) -> list[tuple[tuple[str, str], str]]:
		out: list[tuple[tuple[str, str], str]] = []
		for info in classes:
			if not cls.is_test_class(info):
				continue
			cname = info['name']
			if cname.lower().endswith('test'):
				out.append((('class_suffix', cname), f"MAGENTO-2 ({rel}): mage2pro/* test class '{cname}' must omit redundant 'Test' suffix"))
			cls.__strict_methods_and_setup(toks, info, rel, out)
		return out
	# 2026-12-30
	# "Extract PhpTestStrictRules and ban manual autoloaders, require/eval, and setUpBeforeClass class_exists in PHP tests":
	# https://github.com/dmitry-ai/harness/issues/1426
	# @used-by :meth:`PhpTestStrictRules.__strict_call_items()`
	@classmethod
	def __strict_method_calls(cls, toks: Sequence[tuple[str, str]], info: dict[str, Any], rel: str, out: list[tuple[tuple[str, str], str]]) -> None:
		cname, defined = (info['name'], set(info['methods']))
		for mname, (ms, me) in sorted(info['methods'].items()):
			mtoks = PhpTestAnalyzer.strip_anon_classes(toks[ms:me])
			cls.__strict_method_body(mtoks, (cname, mname, rel), (defined, info['ns'], info['aliases']), out)
	# 2026-12-30
	# "Extract PhpTestStrictRules and ban manual autoloaders, require/eval, and setUpBeforeClass class_exists in PHP tests":
	# https://github.com/dmitry-ai/harness/issues/1426
	# @used-by :meth:`PhpTestStrictRules.__strict_method_calls()`
	@classmethod
	def __strict_method_body(cls, mtoks: Sequence[tuple[str, str]], meta: tuple[str, str, str], ctx: tuple[set[str], str, dict[str, str]], out: list[tuple[tuple[str, str], str]]) -> None:
		cname, mname, rel = meta
		defined, ns, aliases = ctx
		for fn in PhpTestAnalyzer.collect_this_calls(mtoks):
			if fn not in defined and (fn in cls.__PHPUNIT_STATIC_EXACT or fn.startswith('assert')):
				out.append((('dynamic_static_call', f'{cname}.{mname}:{fn}'), f"MAGENTO-2 ({rel}): call PHPUnit static method '{fn}()' via self:: instead of $this->"))
		for _ in range(PhpTestAnalyzer.count_set_accessible_calls(mtoks)):
			out.append((('deprecated_set_accessible', f'{cname}.{mname}'), f'MAGENTO-2 ({rel}): deprecated ReflectionProperty::setAccessible() prohibited in mage2pro/* tests'))
		for var_name, need in PhpTestAnalyzer.find_stub_var_overwrites(mtoks, ns, aliases):
			iface = '&MockObject' if 'mockobject' == need else '&Stub'
			out.append((('stub_var_overwrite', f'{cname}.{mname}:{var_name}:{need}'), f"MAGENTO-2 ({rel}): @var on {var_name} must use intersection type '{iface}' to preserve PHPUnit mock/stub methods"))
		if 'setupbeforeclass' == mname:
			cls.__collect_preload_items(mtoks, meta, out)
	# 2026-12-30
	# "Extract PhpTestStrictRules and ban manual autoloaders, require/eval, and setUpBeforeClass class_exists in PHP tests":
	# https://github.com/dmitry-ai/harness/issues/1426
	# @used-by :meth:`PhpTestStrictRules.__strict_class_items()`
	@classmethod
	def __strict_methods_and_setup(cls, toks: Sequence[tuple[str, str]], info: dict[str, Any], rel: str, out: list[tuple[tuple[str, str], str]]) -> None:
		cname = info['name']
		for m in info.get('method_meta') or ():
			mn = m['name']
			if 'public' != m['visibility'] or mn.startswith('__'):
				continue
			if cls.__VERBOSE_TEST_RE.match(mn) or (m['has_test_tag'] and (not cls.__STRICT_T_RE.match(mn))):
				out.append((('method_name', f'{cname}.{mn}'), f"MAGENTO-2 ({rel}): mage2pro/* test method '{mn}' must use short zero-padded t00/t01.. naming"))
			elif cls.__STRICT_T_RE.match(mn) and (not m['has_test_tag']):
				out.append((('missing_test_tag', f'{cname}.{mn}'), f"MAGENTO-2 ({rel}): mage2pro/* test method '{mn}' requires @test PHPDoc tag"))
		c_toks = toks[info['span'][0]:info['span'][1]]
		_, c_mem = PhpTestAnalyzer.collect_calls(c_toks)
		if info['extends'] not in cls.__PHPUNIT_BASES and bool(c_mem & cls.__STUB_CREATORS) and (not cls.__has_runtime_ref(c_toks, info)) and 'setup' not in info['methods']:
			out.append((('missing_empty_setup', cname), f"MAGENTO-2 ({rel}): stub/mock mage2pro/* test '{cname}' must override protected function setUp():void {{}} to skip Magento HTTP bootstrap"))
	# 2026-12-30
	# "Extract PhpTestStrictRules and ban manual autoloaders, require/eval, and setUpBeforeClass class_exists in PHP tests":
	# https://github.com/dmitry-ai/harness/issues/1426
	# @used-by :meth:`PhpTestStrictRules.collect_strict_parsed()`
	@classmethod
	def __strict_spacing_items(cls, raw: str, classes: list[dict[str, Any]], rel: str) -> list[tuple[tuple[str, str], str]]:
		t_names = {c['name'].lower() for c in classes if cls.is_test_class(c)}
		out: list[tuple[tuple[str, str], str]] = []
		if t_names:
			for cname, pair_id, ln, gap in PhpTestAnalyzer.find_member_spacing_issues(raw, t_names):
				kind = 'missing' if 0 == gap else f'{gap}'
				out.append((('member_spacing', f'{cname}:{pair_id}'), f"MAGENTO-2 ({rel}:{ln}): class '{cname}' has {kind} blank line(s) between members (II/A.1.3 requires exactly 1)"))
		return out
	# 2026-12-30
	# "Extract PhpTestStrictRules and ban manual autoloaders, require/eval, and setUpBeforeClass class_exists in PHP tests":
	# https://github.com/dmitry-ai/harness/issues/1426
	# @used-by :meth:`Df.Apps.Magento.Aspect.PhpTestHygieneCheck.PhpTestHygieneCheck.__check_mage2pro_strict()`
	# @used-by :meth:`PhpTestStrictRules.collect_strict_raw()`
	@classmethod
	def collect_strict_parsed(cls, raw: str, toks: Sequence[tuple[str, str]], classes: list[dict[str, Any]], rel: str) -> list[tuple[tuple[str, str], str]]:
		r: list[tuple[tuple[str, str], str]] = []
		r.extend(cls.__strict_bootstrap_items(toks, rel))
		r.extend(cls.__strict_class_items(toks, classes, rel))
		r.extend(cls.__strict_call_items(toks, classes, rel))
		r.extend(cls.__strict_spacing_items(raw, classes, rel))
		return r
	# 2026-12-30
	# "Extract PhpTestStrictRules and ban manual autoloaders, require/eval, and setUpBeforeClass class_exists in PHP tests":
	# https://github.com/dmitry-ai/harness/issues/1426
	# @used-by :meth:`Df.Apps.Magento.Aspect.PhpTestHygieneCheck.PhpTestHygieneCheck.__check_mage2pro_strict()`
	@classmethod
	def collect_strict_raw(cls, raw: str, rel: str) -> list[tuple[tuple[str, str], str]]:
		toks, _ = PhpLexer.tokenize(raw or '')
		return cls.collect_strict_parsed(raw, toks, PhpTestAnalyzer.parse_structure(toks)[0], rel) if toks else []
	# 2026-12-30
	# "Extract PhpTestStrictRules and ban manual autoloaders, require/eval, and setUpBeforeClass class_exists in PHP tests":
	# https://github.com/dmitry-ai/harness/issues/1426
	# @used-by :meth:`Df.Apps.Magento.Aspect.PhpTestHygieneCheck.PhpTestHygieneCheck.__check_mage2pro_phpunit()`
	# @used-by :meth:`PhpTestStrictRules.__strict_call_items()`
	# @used-by :meth:`PhpTestStrictRules.__strict_class_items()`
	# @used-by :meth:`PhpTestStrictRules.__strict_spacing_items()`
	@classmethod
	def is_test_class(cls, info: dict[str, Any]) -> bool:
		ext = info['extends']
		is_pu = ext in cls.__PHPUNIT_BASES or ext.endswith(('\\testcase', '\\caset'))
		has_tm = any((bool(cls.__TEST_METHOD_RE.match(m)) for m in info['methods']))
		return is_pu or info['name'].lower().endswith('test') or has_tm