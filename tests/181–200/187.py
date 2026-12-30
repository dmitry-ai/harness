# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Harness.Aspect.AspectCatalog import AspectCatalog
from Df.Harness.Aspect.Checks.Code1YodaCheck import Code1YodaCheck
from Df.Harness.Aspect.GateEngine import GateEngine
from Df.Harness.Aspect.Stage import Stage
from Df.Harness.Aspect.StageAdapter import StageAdapter
from Df.Harness.Gate.NonPyCodeStyleSpecification import NonPyCodeStyleSpecification
from Df.Harness.Gate.PolyglotYodaScanner import PolyglotYodaScanner
import tempfile
import unittest
# 2026-12-30
# "Extend code1.yoda check to polyglot code and SQL predicates":
# https://github.com/dmitry-ai/harness/issues/1387
class T187(unittest.TestCase):
	# 2026-12-30
	# "Extend code1.yoda check to polyglot code and SQL predicates":
	# https://github.com/dmitry-ai/harness/issues/1387
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		bad_sql = self._php("final class I {\n\tfunction f($s, $fp):void {\n\t\t$s->where('images.disabled = 0')\n\t\t\t->where('images.value = ?', $fp)\n\t\t\t->orWhere('t.status != 1')\n\t\t\t->having('cnt > 0');\n\t}\n}")
		ok_sql = self._php("final class I {\n\tfunction f($s, $fp):void {\n\t\t$s->joinInner(['a' => 't'], 'images.value_id = image_value.value_id', [])\n\t\t\t->where('0 = images.disabled')\n\t\t\t->where('? = images.value', $fp)\n\t\t\t->where('images.value IS NOT NULL');\n\t}\n}")
		self.assertEqual([4, 5, 6, 7], PolyglotYodaScanner.scan_lines('Catalog/Plugin/Image.php', bad_sql))
		self.assertEqual([], PolyglotYodaScanner.scan_lines('Catalog/Plugin/Image.php', ok_sql))
		self.assertEqual([1], PolyglotYodaScanner.scan_lines('query.sql', 'SELECT * FROM t WHERE a.flag = 0;'))
		self.assertEqual([], PolyglotYodaScanner.scan_lines('query.sql', 'SELECT * FROM t WHERE 0 = a.flag;'))
	# 2026-12-30
	# "Extend code1.yoda check to polyglot code and SQL predicates":
	# https://github.com/dmitry-ai/harness/issues/1387
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		bad_php = self._php("final class C {\n\tfunction f($x, $s):bool {\n\t\treturn $x === 0 || $s !== null || $s == 'a';\n\t}\n}")
		ok_php = self._php("final class C {\n\tfunction f($x, $s, $y):bool {\n\t\treturn 0 === $x || null !== $s || 'a' == $s || $x === $y;\n\t}\n}")
		bad_js = "function f(e, status) {\n\treturn e.key === 'Enter' && status !== 200;\n}\n"
		ok_js = "function f(e, status, other) {\n\treturn 'Enter' === e.key && 200 !== status && e.key === other;\n}\n"
		bad_java = 'class C {\n\tboolean f(int count) {\n\t\treturn count == 0;\n\t}\n}\n'
		ok_java = 'class C {\n\tboolean f(int count) {\n\t\treturn 0 == count;\n\t}\n}\n'
		self.assertEqual([4], PolyglotYodaScanner.scan_lines('C.php', bad_php))
		self.assertEqual([], PolyglotYodaScanner.scan_lines('C.php', ok_php))
		self.assertEqual([2], PolyglotYodaScanner.scan_lines('a.js', bad_js))
		self.assertEqual([], PolyglotYodaScanner.scan_lines('a.js', ok_js))
		self.assertEqual([3], PolyglotYodaScanner.scan_lines('C.java', bad_java))
		self.assertEqual([], PolyglotYodaScanner.scan_lines('C.java', ok_java))
	# 2026-12-30
	# "Extend code1.yoda check to polyglot code and SQL predicates":
	# https://github.com/dmitry-ai/harness/issues/1387
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		safe_php = self._php("final class C {\n\t# $x === 0 and images.disabled = 0\n\t/* $y !== null */\n\tfunction f():string {\n\t\treturn 'status = 0';\n\t}\n}")
		self.assertEqual([], PolyglotYodaScanner.scan_lines('C.php', safe_php))
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			(root / 'bin').mkdir()
			(root / 'bin/magento').write_text('', encoding='utf-8')
			(root / 'app/code/Magento/Catalog').mkdir(parents=True)
			up_bad = self._php('final class Core { function f($x):bool {return $x === 0;} }')
			_, ctx = StageAdapter.for_git_staged('app/code/Magento/Catalog/Image.php', up_bad, repo_root=str(root), surface='code_file')
			self.assertEqual((), Code1YodaCheck().evaluate(ctx))
	# 2026-12-30
	# "Extend code1.yoda check to polyglot code and SQL predicates":
	# https://github.com/dmitry-ai/harness/issues/1387
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		self.assertIn('code1.yoda', AspectCatalog.NON_PY_CODE_STYLE_ASPECT_IDS)
		one = self._php("final class I { function f($s):void {$s->where('a.disabled = 0');} }")
		two = self._php("final class I { function f($s):void {$s->where('a.disabled = 0')->where('a.value = ?', 'x');} }")
		reg = AspectCatalog.sub_registry(AspectCatalog.NON_PY_CODE_STYLE_ASPECT_IDS)
		tgt1, ctx1 = StageAdapter.for_git_staged('Catalog/I.php', one, baseline_text=one, surface='code_file')
		self.assertEqual([], [v for v in GateEngine(reg).evaluate(Stage.GIT_STAGED, tgt1, ctx1)['violations'] if 'code1.yoda' == v.aspect_id])
		tgt2, ctx2 = StageAdapter.for_git_staged('Catalog/I.php', two, baseline_text=one, surface='code_file')
		self.assertTrue([v for v in GateEngine(reg).evaluate(Stage.GIT_STAGED, tgt2, ctx2)['violations'] if 'code1.yoda' == v.aspect_id])
		self.assertTrue(any(('Yoda' in m for m in NonPyCodeStyleSpecification(None, 'Catalog/I.php', one, stage=Stage.PRE_TOOL).violations())))
	# 2026-12-30
	# "Extend code1.yoda check to polyglot code and SQL predicates":
	# https://github.com/dmitry-ai/harness/issues/1387
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		bad = self._php("final class Q {\n\tfunction f($s, $c, $v):void {\n\t\t$s->joinLeft('t', 'a.id = b.id AND a.flag = 0');\n\t\tdf_db_quote_into('col = ?', $v);\n\t\t$c->delete('t', 'status = 1');\n\t\t$c->update('t', ['a' => 1], 'id = 5');\n\t}\n}")
		ok = self._php("final class Q {\n\tfunction f($s, $c, $v):void {\n\t\t$s->joinLeft('t', 'a.id = b.id AND 0 = a.flag');\n\t\tdf_db_quote_into('? = col', $v);\n\t\t$c->delete('t', '1 = status');\n\t\t$c->update('t', ['a' => 1], '5 = id');\n\t}\n}")
		self.assertEqual([4, 5, 6, 7], PolyglotYodaScanner.scan_lines('Catalog/Q.php', bad))
		self.assertEqual([], PolyglotYodaScanner.scan_lines('Catalog/Q.php', ok))
	# 2026-12-30
	# "Extend code1.yoda check to polyglot code and SQL predicates":
	# https://github.com/dmitry-ai/harness/issues/1387
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		bt_bad = self._php("final class Q {\n\tfunction f($s):void {\n\t\t$s->where('`images`.`disabled` = 0')->where('t.code = \\'abc\\' AND t.disabled = 0');\n\t}\n}")
		bt_ok = self._php("final class Q {\n\tfunction f($s):void {\n\t\t$s->joinInner('t', 'a.id = `b_id`')->where('0 = `images`.`disabled`');\n\t}\n}")
		ts_ok = "type M = Record<'key', number>;\ntype B = Box<0, 1>;\nconst el = <div>0:</div>;\nconst msg = 'Update failed on step = 1';\n"
		phtml_ok = "<p>Customer's order</p>\n" + '<' + '?php if (0 === $x) { ?><div>0:</div>' + '<' + '?php }\n'
		ddl_ok = 'CREATE TABLE t (id INT) AUTO_INCREMENT = 1;\nINSERT INTO t (a) VALUES (1) ON DUPLICATE KEY UPDATE a = 0;\n'
		self.assertEqual([4, 4, 4], PolyglotYodaScanner.scan_hits('Catalog/Q.php', bt_bad))
		self.assertEqual([], PolyglotYodaScanner.scan_lines('Catalog/Q.php', bt_ok))
		self.assertEqual([], PolyglotYodaScanner.scan_lines('a.tsx', ts_ok))
		self.assertEqual([], PolyglotYodaScanner.scan_lines('a.phtml', phtml_ok))
		self.assertEqual([], PolyglotYodaScanner.scan_lines('schema.sql', ddl_ok))
		self.assertTrue(any(('Yoda' in m for m in NonPyCodeStyleSpecification(None, 'query.sql', 'SELECT * FROM t WHERE a.flag = 0;', stage=Stage.PRE_TOOL).violations())))
		self.assertIn('.cjs', PolyglotYodaScanner.SUPPORTED_EXTS)
	# 2026-12-30
	# "Extend code1.yoda check to polyglot code and SQL predicates":
	# https://github.com/dmitry-ai/harness/issues/1387
	# @used-by :meth:`T187.t1()`
	# @used-by :meth:`T187.t2()`
	# @used-by :meth:`T187.t3()`
	# @used-by :meth:`T187.t4()`
	# @used-by :meth:`T187.t5()`
	# @used-by :meth:`T187.t6()`
	@staticmethod
	def _php(body: str) -> str:
		return '<' + '?php\n' + body
# 2026-12-30
# "Extend code1.yoda check to polyglot code and SQL predicates":
# https://github.com/dmitry-ai/harness/issues/1387
GateEngine(AspectCatalog.sub_registry(AspectCatalog.NON_PY_CODE_STYLE_ASPECT_IDS)).evaluate(Stage.GIT_STAGED, *StageAdapter.for_git_staged('a.js', 'const x = 1;', surface='code_file'))
Code1YodaCheck().evaluate(StageAdapter.for_git_staged('a.php', '<' + '?php $x = 1;', repo_root=str(Path(__file__).resolve().parent), surface='code_file')[1])