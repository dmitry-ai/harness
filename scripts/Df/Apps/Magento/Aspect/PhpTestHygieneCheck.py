# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Sequence
from pathlib import Path
from typing import Any
from Df.Apps.Magento.Common.ComposerModuleLocator import ComposerModuleLocator
from Df.Apps.Magento.Common.PhpLexer import PhpLexer
from Df.Apps.Magento.Common.PhpTestAnalyzer import PhpTestAnalyzer
from Df.Harness.Aspect.Stage import Stage
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.Violation import Violation
import re
import tempfile
# 2026-12-27 "Implement PhpTestHygieneCheck Magento app aspect": https://github.com/dmitry-ai/harness/issues/1020
class PhpTestHygieneCheck:
	ASPECT_ID = 'magento.php_test_hygiene'
	RULE_REF = 'MAGENTO-2'
	__EXCLUDED_FILENAMES = frozenset({'testcase.php', 'testcasebase.php'})
	__GENERAL_ASSERTS = frozenset({'assertcontains', 'assertequals', 'assertfalse', 'assertgreaterthan', 'assertgreaterthanorequal', 'assertnotempty', 'assertnotfalse', 'assertnotsame', 'assertsame', 'asserttrue'})
	__OM_TARGETS = frozenset({'magento\\framework\\app\\objectmanager', 'objectmanager'})
	__PHP_STDLIB_VERSIONS: dict[str, tuple[int, int]] = {'array_all': (8, 4), 'array_any': (8, 4), 'array_find': (8, 4), 'array_find_key': (8, 4), 'array_is_list': (8, 1), 'array_key_first': (7, 3), 'array_key_last': (7, 3), 'enum_exists': (8, 1), 'fdatasync': (8, 1), 'fdiv': (8, 0), 'fsync': (8, 1), 'get_debug_type': (8, 0), 'get_resource_id': (8, 0), 'hrtime': (7, 3), 'is_countable': (7, 3), 'json_validate': (8, 3), 'mb_str_split': (7, 4), 'preg_last_error_msg': (8, 0), 'spl_object_id': (7, 2), 'str_contains': (8, 0), 'str_ends_with': (8, 0), 'str_starts_with': (8, 0), 'stream_isatty': (7, 2)}
	__PHPUNIT_75_ASSERTS = frozenset({'assertdirectorydoesnotexist', 'assertdoesnotmatchregularexpression', 'assertequalscanonicalizing', 'assertequalsignoringcase', 'assertequalswithdelta', 'assertfiledoesnotexist', 'assertisarray', 'assertisbool', 'assertiscallable', 'assertisfloat', 'assertisint', 'assertisiterable', 'assertisnotarray', 'assertisnotbool', 'assertisnotcallable', 'assertisnotfloat', 'assertisnotint', 'assertisnotiterable', 'assertisnotnumeric', 'assertisnotobject', 'assertisnotresource', 'assertisnotscalar', 'assertisnotstring', 'assertisnumeric', 'assertisobject', 'assertisresource', 'assertisscalar', 'assertisstring', 'assertmatchesregularexpression', 'assertstringcontainsstring', 'assertstringcontainsstringignoringcase', 'assertstringnotcontainsstring', 'assertstringnotcontainsstringignoringcase'})
	__PHPUNIT_BASES = frozenset({'phpunit\\framework\\testcase', 'phpunit_framework_testcase', 'testcase'})
	__SOURCE_GREP_ASSERTS = frozenset({'assertcontains', 'assertdoesnotmatchregularexpression', 'assertmatchesregularexpression', 'assertnotcontains', 'assertnotregexp', 'assertregexp', 'assertstringcontainsstring', 'assertstringcontainsstringignoringcase', 'assertstringmatchesformat', 'assertstringnotcontainsstring', 'assertstringnotcontainsstringignoringcase'})
	__SOURCE_GREP_MATCHERS = frozenset({'preg_match', 'preg_match_all', 'str_contains', 'str_ends_with', 'str_starts_with', 'stripos', 'strpos', 'substr_count'})
	__TEST_METHOD_RE = re.compile(r'^(?:test\w*|t\d+)$')
	__WRITE_TOOLS = frozenset({'apply_patch', 'edit', 'edit_file', 'multi_replace_file_content', 'patch', 'replace_file_content', 'write', 'write_file', 'write_to_file'})
	# 2026-12-27 "Implement PhpTestHygieneCheck Magento app aspect": https://github.com/dmitry-ai/harness/issues/1020
	# @used-by :meth:`PhpTestHygieneCheck.__collect_php_src_vars()`
	# @used-by :meth:`PhpTestHygieneCheck.__scope_has_source_grep()`
	@staticmethod
	def __arg_reads_php(arg_toks: Sequence[tuple[str, str]], php_vars: set[str]) -> bool:
		_, mcalls = PhpTestAnalyzer.collect_calls(arg_toks)
		has_str = any(('STR' == k and v.strip('\'"').lower().endswith('.php') for k, v in arg_toks))
		return 'getfilename' in mcalls or has_str or any(('VAR' == k and v in php_vars for k, v in arg_toks))
	# 2026-12-27 "Implement PhpTestHygieneCheck Magento app aspect": https://github.com/dmitry-ai/harness/issues/1020
	# @used-by :meth:`PhpTestHygieneCheck.evaluate()`
	@classmethod
	def __check_mage2pro_phpunit(cls, classes: list[dict[str, Any]], member_calls: set[str], pkg_name: str, rel: str) -> list[Violation]:
		out: list[Violation] = []
		if pkg_name.startswith('mage2pro/'):
			defined: set[str] = set()
			for info in classes:
				defined.update(info['methods'])
				if cls.__is_test_class(info):
					ext = info['extends']
					ok_base = 'df\\core\\testcase' == ext or (ext.startswith(('df\\', 'dfe\\')) and ext.endswith(('\\testcase', '\\caset')))
					if not ok_base:
						out.append(Violation(aspect_id=cls.ASPECT_ID, rule_ref=cls.RULE_REF, message=f"MAGENTO-2 ({rel}): mage2pro/* test class '{info['name']}' must extend \\Df\\Core\\TestCase instead of '{ext or '<none>'}' (Magento < 2.2 DI compatibility)"))
			bad_pu = sorted((member_calls & cls.__PHPUNIT_75_ASSERTS) - defined)
			if bad_pu:
				out.append(Violation(aspect_id=cls.ASPECT_ID, rule_ref=cls.RULE_REF, message=f"MAGENTO-2 ({rel}): PHPUnit 7.5+ assertion(s) {', '.join(bad_pu[:4])} prohibited in mage2pro/* tests without local polyfill"))
		return out
	# 2026-12-27 "Implement PhpTestHygieneCheck Magento app aspect": https://github.com/dmitry-ai/harness/issues/1020
	# @used-by :meth:`PhpTestHygieneCheck.evaluate()`
	@classmethod
	def __check_object_manager(cls, toks: Sequence[tuple[str, str]], classes: list[dict[str, Any]], aliases: dict[str, str], rel: str) -> list[Violation]:
		mut_cls = [c for c in classes if cls.__has_om_set_instance(toks[c['span'][0]:c['span'][1]], c['aliases'])]
		top_mut = (not mut_cls) and cls.__has_om_set_instance(toks, aliases)
		bad = top_mut or any((not cls.__class_restores_om(toks, c) for c in mut_cls))
		return [Violation(aspect_id=cls.ASPECT_ID, rule_ref=cls.RULE_REF, message=f'MAGENTO-2 ({rel}): ObjectManager::setInstance mutated without paired restoration in tearDown()/tearDownAfterClass()')] if bad else []
	# 2026-12-27 "Implement PhpTestHygieneCheck Magento app aspect": https://github.com/dmitry-ai/harness/issues/1020
	# @used-by :meth:`PhpTestHygieneCheck.evaluate()`
	@classmethod
	def __check_php_version(cls, toks: Sequence[tuple[str, str]], global_calls: set[str], min_php: tuple[int, int] | None, rel: str) -> list[Violation]:
		out: list[Violation] = []
		if None is not min_php:
			guarded = PhpTestAnalyzer.collect_guarded_functions(toks)
			for fn, req in sorted(cls.__PHP_STDLIB_VERSIONS.items()):
				if fn in global_calls and fn not in guarded and req > min_php:
					out.append(Violation(aspect_id=cls.ASPECT_ID, rule_ref=cls.RULE_REF, message=f"MAGENTO-2 ({rel}): PHP {req[0]}.{req[1]}+ function '{fn}()' exceeds package require.php baseline {min_php[0]}.{min_php[1]}"))
		return out
	# 2026-12-27 "Implement PhpTestHygieneCheck Magento app aspect": https://github.com/dmitry-ai/harness/issues/1020
	# @used-by :meth:`PhpTestHygieneCheck.evaluate()`
	@classmethod
	def __check_source_grep(cls, toks: Sequence[tuple[str, str]], classes: list[dict[str, Any]], rel: str) -> list[Violation]:
		scopes = [toks[s:e] for c in classes for s, e in c['methods'].values()] or [toks]
		hit = any((cls.__scope_has_source_grep(sub) for sub in scopes))
		return [Violation(aspect_id=cls.ASPECT_ID, rule_ref=cls.RULE_REF, message=f'MAGENTO-2 ({rel}): Source-grep test antipattern prohibited (reading PHP source files with string assertions); test runtime behavior instead')] if hit else []
	# 2026-12-27 "Implement PhpTestHygieneCheck Magento app aspect": https://github.com/dmitry-ai/harness/issues/1020
	# @used-by :meth:`PhpTestHygieneCheck.__check_object_manager()`
	@classmethod
	def __class_restores_om(cls, toks: Sequence[tuple[str, str]], c: dict[str, Any]) -> bool:
		cls_toks = toks[c['span'][0]:c['span'][1]]
		return any((cls.__has_om_restore(toks[s:e], cls_toks, c['aliases']) for nm, (s, e) in c['methods'].items() if nm in ('teardown', 'teardownafterclass')))
	# 2026-12-27 "Implement PhpTestHygieneCheck Magento app aspect": https://github.com/dmitry-ai/harness/issues/1020
	# @used-by :meth:`PhpTestHygieneCheck.__scope_has_source_grep()`
	@classmethod
	def __collect_php_src_vars(cls, sub: Sequence[tuple[str, str]]) -> set[str]:
		out, i, n = (set(), 0, len(sub))
		while i + 2 < n:
			if 'VAR' == sub[i][0] and 'OP' == sub[i + 1][0] and '=' == sub[i + 1][1]:
				j = i + 2
				while j < n and ';' != sub[j][1]:
					j += 1
				if cls.__arg_reads_php(sub[i + 2:j], out):
					out.add(sub[i][1])
				i = j + 1
			else:
				i += 1
		return out
	# 2026-12-27 "Implement PhpTestHygieneCheck Magento app aspect": https://github.com/dmitry-ai/harness/issues/1020
	# @used-by :meth:`PhpTestHygieneCheck.__class_restores_om()`
	@classmethod
	def __has_om_restore(cls, body: Sequence[tuple[str, str]], cls_toks: Sequence[tuple[str, str]], aliases: dict[str, str]) -> bool:
		if cls.__has_om_set_instance(body, aliases):
			r = True
		else:
			_, mcalls = PhpTestAnalyzer.collect_calls(body)
			has_inst = any(('STR' == k and '_instance' == v.strip('\'"') for k, v in cls_toks))
			has_rp = any(('ID' == k and 'reflectionproperty' == PhpTestAnalyzer.resolve_name(v, '', aliases) for k, v in cls_toks))
			r = 'setvalue' in mcalls and has_inst and has_rp
		return r
	# 2026-12-27 "Implement PhpTestHygieneCheck Magento app aspect": https://github.com/dmitry-ai/harness/issues/1020
	# @used-by :meth:`PhpTestHygieneCheck.__check_object_manager()`
	# @used-by :meth:`PhpTestHygieneCheck.__has_om_restore()`
	@classmethod
	def __has_om_set_instance(cls, toks: Sequence[tuple[str, str]], aliases: dict[str, str]) -> bool:
		r = False
		for i in range(1, len(toks) - 2):
			if 'OP' == toks[i][0] and '::' == toks[i][1] and 'ID' == toks[i + 1][0] and 'setinstance' == toks[i + 1][1].lower() and '(' == toks[i + 2][1]:
				j = i - 1
				while 0 <= j and toks[j][0] in ('ID', 'NS'):
					if j < i - 1 and toks[j][0] == toks[j + 1][0]:
						break
					j -= 1
				fqn = PhpTestAnalyzer.resolve_name(''.join((v for _, v in toks[j + 1:i])), '', aliases)
				if fqn in cls.__OM_TARGETS or fqn.endswith('\\objectmanager'):
					r = True
					break
		return r
	# 2026-12-27 "Implement PhpTestHygieneCheck Magento app aspect": https://github.com/dmitry-ai/harness/issues/1020
	# @used-by :meth:`PhpTestHygieneCheck.evaluate()`
	@classmethod
	def __is_php_test_path(cls, target: Path, base: Path) -> bool:
		name_low = target.name.lower()
		if '.php' != target.suffix.lower() or name_low in cls.__EXCLUDED_FILENAMES:
			r = False
		else:
			rel_parts = target.relative_to(base).parts if target.is_relative_to(base) else (target.parent.name, target.name)
			r = name_low.endswith('test.php') or any((seg.lower() in ('test', 'tests') for seg in rel_parts[:-1]))
		return r
	# 2026-12-27 "Implement PhpTestHygieneCheck Magento app aspect": https://github.com/dmitry-ai/harness/issues/1020
	# @used-by :meth:`PhpTestHygieneCheck.__check_mage2pro_phpunit()`
	@classmethod
	def __is_test_class(cls, info: dict[str, Any]) -> bool:
		ext = info['extends']
		is_pu = ext in cls.__PHPUNIT_BASES or ext.endswith('\\testcase')
		has_tm = any((bool(cls.__TEST_METHOD_RE.match(m)) for m in info['methods']))
		return is_pu or info['name'].lower().endswith('test') or has_tm
	# 2026-12-27 "Implement PhpTestHygieneCheck Magento app aspect": https://github.com/dmitry-ai/harness/issues/1020
	# @used-by :meth:`PhpTestHygieneCheck.evaluate()`
	@classmethod
	def __locate_package(cls, target: Path, bound: Path | None) -> tuple[Path, str, tuple[int, int] | None]:
		tmp_root = Path(tempfile.gettempdir()).resolve()
		in_tmp = target.is_relative_to(tmp_root)
		pkg_root, pkg_name, php_req = (bound if None is not bound else target.parent, '', '')
		for anc in target.parents:
			if in_tmp and (anc == tmp_root or (not anc.is_relative_to(tmp_root))):
				break
			manifest = ComposerModuleLocator.read_manifest(anc)
			if isinstance(manifest, dict):
				pkg_root = anc
				pkg_name = str(manifest.get('name') or '').strip().lower()
				req = manifest.get('require')
				php_req = str(req.get('php') or '').strip() if isinstance(req, dict) else ''
				break
			if None is not bound and anc == bound:
				break
		return (pkg_root, pkg_name, PhpTestAnalyzer.parse_min_php(php_req, pkg_name))
	# 2026-12-27 "Implement PhpTestHygieneCheck Magento app aspect": https://github.com/dmitry-ai/harness/issues/1020
	# @used-by :meth:`PhpTestHygieneCheck.evaluate()`
	@classmethod
	def __resolve_target(cls, ctx: StageContext) -> tuple[Path | None, Path | None]:
		tool = str(ctx.target.tool_name or '')
		rr = Path(ctx.target.repo_root).resolve() if ctx.target.repo_root else None
		if Stage.GIT_STAGED == ctx.stage and None is not rr and ctx.target.path:
			r: tuple[Path | None, Path | None] = ((rr / ctx.target.path).resolve(), rr)
		elif Stage.PRE_TOOL == ctx.stage and tool in cls.__WRITE_TOOLS and ctx.target.path:
			p = Path(ctx.target.path)
			r = ((rr / p).resolve() if None is not rr and (not p.is_absolute()) else p.resolve(), rr)
		else:
			r = (None, rr)
		return r
	# 2026-12-27 "Implement PhpTestHygieneCheck Magento app aspect": https://github.com/dmitry-ai/harness/issues/1020
	# @used-by :meth:`PhpTestHygieneCheck.__check_source_grep()`
	@classmethod
	def __scope_has_source_grep(cls, sub: Sequence[tuple[str, str]]) -> bool:
		g_calls, m_calls = PhpTestAnalyzer.collect_calls(sub)
		has_assert = bool(m_calls & cls.__SOURCE_GREP_ASSERTS) or (bool(g_calls & cls.__SOURCE_GREP_MATCHERS) and (bool(m_calls & cls.__GENERAL_ASSERTS) or bool(g_calls & {'assert', 'df_assert'})))
		r = False
		if has_assert and bool(g_calls & {'file', 'file_get_contents'}):
			php_vars = cls.__collect_php_src_vars(sub)
			for i, (k, v) in enumerate(sub):
				if 'ID' == k and v.lower() in ('file', 'file_get_contents') and i + 1 < len(sub) and '(' == sub[i + 1][1] and 'global' == PhpTestAnalyzer.classify_call(sub, i):
					end = PhpLexer.skip_balanced(sub, i + 2, '(', ')')
					if cls.__arg_reads_php(sub[i + 2:min(len(sub), end - 1)], php_vars):
						r = True
						break
		return r
	# 2026-12-27 "Implement PhpTestHygieneCheck Magento app aspect": https://github.com/dmitry-ai/harness/issues/1020
	# @used-by tests/41–60/57.py::T57::_eval
	def evaluate(self, ctx: StageContext) -> tuple[Violation, ...]:
		target, bound = self.__resolve_target(ctx)
		out: list[Violation] = []
		if None is not target:
			pkg_root, pkg_name, min_php = self.__locate_package(target, bound)
			if self.__is_php_test_path(target, pkg_root):
				toks, _ = PhpLexer.tokenize(ctx.raw_text() or '')
				if toks:
					rel = target.relative_to(pkg_root).as_posix() if target.is_relative_to(pkg_root) else target.name
					global_calls, member_calls = PhpTestAnalyzer.collect_calls(toks)
					classes, aliases = PhpTestAnalyzer.parse_structure(toks)
					out.extend(self.__check_source_grep(toks, classes, rel))
					out.extend(self.__check_mage2pro_phpunit(classes, member_calls, pkg_name, rel))
					out.extend(self.__check_object_manager(toks, classes, aliases, rel))
					out.extend(self.__check_php_version(toks, global_calls, min_php, rel))
		return tuple(out)