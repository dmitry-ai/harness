# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
from Df.Harness.Aspect.AspectCatalog import AspectCatalog
from Df.Harness.Aspect.Checks.StagedIssueCommentCheck import StagedIssueCommentCheck
from Df.Harness.Aspect.GateEngine import GateEngine
from Df.Harness.Aspect.Stage import Stage
from Df.Harness.Aspect.StageAdapter import StageAdapter
from Df.Harness.Gate.CodeSizeChecker import CodeSizeChecker
from Df.Harness.Gate.IssueCommentChecker import IssueCommentChecker
from Df.Harness.Gate.IssueCommentPreToolGate import IssueCommentPreToolGate
from Df.Harness.Gate.IssueCommentStagedGate import IssueCommentStagedGate
from Df.Harness.Git.RepoGate import RepoGate
from Df.Harness.lib.code_size_ops import PROD_FUNC_SLOC_LIMIT, PROD_MCCABE_LIMIT, TEST_FUNC_SLOC_LIMIT, TEST_MCCABE_LIMIT
import tempfile
import unittest
# 2026-12-26 "Enforce strict method issue-comment placement and 20-SLOC test limit": https://github.com/dmitry-ai/harness/issues/945
class T3(unittest.TestCase):
	# 2026-12-26 "Enforce strict method issue-comment placement and 20-SLOC test limit": https://github.com/dmitry-ai/harness/issues/945
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		base = '# 2026-11-10 Dmitrii Fediuk https://github.com/dmitrii-fediuk\ndef a():\n\treturn 1\ndef b(x):\n\ty = x + 1\n\treturn y\n'
		bad_hdr = '# 2026-11-10 Dmitrii Fediuk https://github.com/dmitrii-fediuk\ndef a():\n\treturn 1\n# 2026-12-26 "Fix": https://github.com/o/r/issues/2\ndef b(x):\n\ty = x + 2\n\treturn y\n'
		errs = IssueCommentChecker('scripts/m.py', bad_hdr, baseline_source=base).check()
		self.assertTrue(any(('MISPLACED_ISSUE_COMMENT' in e for e in errs)), errs)
		good_inline = '# 2026-11-10 Dmitrii Fediuk https://github.com/dmitrii-fediuk\ndef a():\n\treturn 1\ndef b(x):\n\t# 2026-12-26 "Fix": https://github.com/o/r/issues/2\n\ty = x + 2\n\treturn y\n'
		self.assertEqual([], IssueCommentChecker('scripts/m.py', good_inline, baseline_source=base).check())
		good_sig = '# 2026-11-10 Dmitrii Fediuk https://github.com/dmitrii-fediuk\ndef a():\n\treturn 1\n# 2026-12-26 "Sig": https://github.com/o/r/issues/2\ndef b(x, k=1):\n\ty = x + k\n\treturn y\n'
		self.assertEqual([], IssueCommentChecker('scripts/m.py', good_sig, baseline_source=base).check())
	# 2026-12-26 "Enforce strict method issue-comment placement and 20-SLOC test limit": https://github.com/dmitry-ai/harness/issues/945
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		base = '# 2026-11-10 Dmitrii Fediuk https://github.com/dmitrii-fediuk\nclass Box:\n\tdef old(self):\n\t\treturn 1\n'
		missing_meth = base + '\tdef added(self):\n\t\treturn 2\n'
		errs = IssueCommentChecker('scripts/b.py', missing_meth, baseline_source=base, require_new_symbol_comment=True).check()
		self.assertTrue(any(('MISSING_NEW_SYMBOL_ISSUE_COMMENT' in e and 'Box.added' in e for e in errs)), errs)
		no_date = base + '\t# https://github.com/o/r/issues/9\n\tdef added(self):\n\t\treturn 2\n'
		errs_nd = IssueCommentChecker('scripts/b.py', no_date, baseline_source=base, require_new_symbol_comment=True).check()
		self.assertTrue(any(('MISSING_NEW_SYMBOL_ISSUE_COMMENT' in e for e in errs_nd)), errs_nd)
		good_new = base + '\t# 2026-12-26 "Add": https://github.com/o/r/issues/9\n\t# @used-by :mod:`unittest`\n\tdef added(self):\n\t\treturn 2\n'
		self.assertEqual([], IssueCommentChecker('scripts/b.py', good_new, baseline_source=base, require_new_symbol_comment=True).check())
		self.assertEqual([], IssueCommentChecker('scripts/b.py', missing_meth, baseline_source=base, require_new_symbol_comment=False).check())
		new_file_bad = '# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk\nclass Fresh:\n\tdef run(self):\n\t\treturn 1\n'
		errs_nf = IssueCommentChecker('scripts/f.py', new_file_bad, baseline_source=None, require_new_symbol_comment=True).check()
		self.assertTrue(any(('MISSING_NEW_SYMBOL_ISSUE_COMMENT' in e and 'Fresh' in e for e in errs_nf)), errs_nf)
	# 2026-12-26 "Enforce strict method issue-comment placement and 20-SLOC test limit": https://github.com/dmitry-ai/harness/issues/945
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		base_cls = '# 2026-11-10 Dmitrii Fediuk https://github.com/dmitrii-fediuk\nclass One:\n\tdef a(self):\n\t\treturn 1\n'
		bad_cls = '# 2026-11-10 Dmitrii Fediuk https://github.com/dmitrii-fediuk\n# 2026-12-26 "Fix": https://github.com/o/r/issues/5\nclass One:\n\tdef a(self):\n\t\treturn 2\n'
		errs = IssueCommentChecker('scripts/o.py', bad_cls, baseline_source=base_cls).check()
		self.assertTrue(any(('MISPLACED_ISSUE_COMMENT' in e for e in errs)), errs)
		base_hdr = '# 2026-11-10 Dmitrii Fediuk https://github.com/dmitrii-fediuk\nimport os\ndef a():\n\treturn 1\n'
		dumped = '# 2026-11-10 Dmitrii Fediuk https://github.com/dmitrii-fediuk\n# 2026-12-26 "Fix": https://github.com/o/r/issues/5\nimport os\ndef a():\n\treturn 2\n'
		self.assertTrue(any(('HEADER_DUMPED_ISSUE_COMMENT' in e for e in IssueCommentChecker('scripts/o.py', dumped, baseline_source=base_hdr).check())))
		dup_auth = '# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk\n# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk\nx = 1\n'
		self.assertTrue(any(('DUPLICATE_AUTHOR_HEADER' in e for e in IssueCommentChecker('scripts/o.py', dup_auth, baseline_source=None).check())))
		good_xml = "<?xml version='1.0'?>\n<!-- 2026-11-10 Dmitrii Fediuk https://github.com/dmitrii-fediuk -->\n<root>\n<!-- 2026-12-26 https://github.com/o/r/issues/4 -->\n\t<b x='1'/>\n</root>\n"
		base_xml = "<?xml version='1.0'?>\n<!-- 2026-11-10 Dmitrii Fediuk https://github.com/dmitrii-fediuk -->\n<root>\n\t<b/>\n</root>\n"
		self.assertEqual([], IssueCommentChecker('etc/cfg.xml', good_xml, baseline_source=base_xml).check())
	# 2026-12-26 "Enforce strict method issue-comment placement and 20-SLOC test limit": https://github.com/dmitry-ai/harness/issues/945
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		self.assertEqual(20, PROD_FUNC_SLOC_LIMIT)
		self.assertEqual(8, PROD_MCCABE_LIMIT)
		self.assertEqual(20, TEST_FUNC_SLOC_LIMIT)
		self.assertEqual(8, TEST_MCCABE_LIMIT)
		body = ''.join((f'\t\tx{i} = {i}\n' for i in range(20)))
		long_test = f'import unittest\nclass T9(unittest.TestCase):\n\tdef t1(self) -> None:\n{body}'
		errs = CodeSizeChecker('tests/1\u201320/9.py', long_test).check()
		self.assertTrue(any(('exceeding limit (20)' in e for e in errs)), errs)
		branches = ''.join((f'\t\tif x == {i}:\n\t\t\tpass\n' for i in range(8)))
		complex_test = f'import unittest\nclass T9(unittest.TestCase):\n\tdef t1(self, x: int) -> None:\n{branches}'
		errs_mc = CodeSizeChecker('tests/1\u201320/9.py', complex_test).check()
		self.assertTrue(any(('McCabe complexity' in e and '(8)' in e for e in errs_mc)), errs_mc)
		semi = 'def f():\n\ta = 1; b = 2\n\treturn a + b\n'
		self.assertTrue(any(('semicolon' in e for e in CodeSizeChecker('scripts/x.py', semi).check())))
	# 2026-12-26 "Enforce strict method issue-comment placement and 20-SLOC test limit": https://github.com/dmitry-ai/harness/issues/945
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		eng = GateEngine(AspectCatalog.sub_registry(AspectCatalog.PYTHON_CODE_STYLE_ASPECT_IDS))
		bad_py = 'def f(x):\n\n\tif x == 1:\n\t\treturn "a"\n\treturn "b"\n'
		tgt, ctx = StageAdapter.for_git_staged('scripts/m.py', bad_py, surface='code_file')
		ids = {v.aspect_id for v in eng.evaluate(Stage.GIT_STAGED, tgt, ctx)['violations']}
		self.assertTrue({'code1.no_blank_lines', 'code1.single_quotes', 'code1.single_return', 'code1.yoda'}.issubset(ids), ids)
		good_py = "def f(x: int) -> str:\n\treturn 'a' if 1 == x else 'b'\n"
		tgt_ok, ctx_ok = StageAdapter.for_git_staged('scripts/m.py', good_py, surface='code_file')
		self.assertEqual((), eng.evaluate(Stage.GIT_STAGED, tgt_ok, ctx_ok)['violations'])
	# 2026-12-26 "Enforce strict method issue-comment placement and 20-SLOC test limit": https://github.com/dmitry-ai/harness/issues/945
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		new_bad = '# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk\ndef added() -> int:\n\treturn 1\n'
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			_, ctx = StageAdapter.for_git_staged('scripts/a.py', new_bad, repo_root=root, surface='code_file')
			with patch.object(RepoGate, 'is_issue_tracked', return_value=True):
				viols = StagedIssueCommentCheck().evaluate(ctx)
			self.assertTrue(any(('MISSING_NEW_SYMBOL_ISSUE_COMMENT' in v.message for v in viols)), viols)
			with patch.object(RepoGate, 'is_issue_tracked', return_value=False):
				self.assertEqual((), StagedIssueCommentCheck().evaluate(ctx))
			with patch('Df.Harness.Gate.IssueCommentScanner.IssueCommentScanner.resolve_target', return_value=(root, root / 'scripts/a.py', 'scripts/a.py')):
				with patch.object(RepoGate, 'is_issue_tracked', return_value=True):
					err = IssueCommentPreToolGate().check('write_file', {'Path': str(root / 'scripts/a.py'), 'Content': new_bad}, {'cwd': str(root)})
				self.assertIn('MISSING_NEW_SYMBOL_ISSUE_COMMENT', str(err or ''))
	# 2026-12-26 "Enforce strict method issue-comment placement and 20-SLOC test limit": https://github.com/dmitry-ai/harness/issues/945
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		new_bad = '# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk\ndef added() -> int:\n\treturn 1\n'
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			(root / 'scripts').mkdir(parents=True, exist_ok=True)
			(root / 'scripts/a.py').write_text(new_bad, encoding='utf-8')
			with patch('Df.Harness.Tdd.Enforcement.Enforcement.git_head_text', return_value=None):
				with patch.object(RepoGate, 'is_issue_tracked', return_value=True):
					self.assertTrue(any(('MISSING_NEW_SYMBOL_ISSUE_COMMENT' in m for m in IssueCommentStagedGate(root, ['scripts/a.py'], use_index=False).verify())))
				with patch.object(RepoGate, 'is_issue_tracked', return_value=False):
					self.assertEqual([], IssueCommentStagedGate(root, ['scripts/a.py'], use_index=False).verify())
	# 2026-12-26 "Enforce strict method issue-comment placement and 20-SLOC test limit": https://github.com/dmitry-ai/harness/issues/945
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		b_cmt = '# 2026-11-10 Dmitrii Fediuk https://github.com/dmitrii-fediuk\ndef f():\n\t# note\n\tx = 1\n\treturn 2\n'
		c_cmt = '# 2026-11-10 Dmitrii Fediuk https://github.com/dmitrii-fediuk\n# 2026-12-26 "Del": https://github.com/o/r/issues/3\ndef f():\n\t# note\n\treturn 2\n'
		self.assertTrue(any(('MISPLACED_ISSUE_COMMENT' in e for e in IssueCommentChecker('scripts/a.py', c_cmt, baseline_source=b_cmt).check())))
		b_dec = '# 2026-11-10 Dmitrii Fediuk https://github.com/dmitrii-fediuk\nclass C:\n\t@staticmethod\n\tdef m():\n\t\tx = 1\n\t\treturn 2\n'
		c_dec = '# 2026-11-10 Dmitrii Fediuk https://github.com/dmitrii-fediuk\n# 2026-12-26 "Dec": https://github.com/o/r/issues/3\nclass C:\n\t@classmethod\n\tdef m():\n\t\tx = 1\n\t\treturn 2\n'
		self.assertTrue(any(('MISPLACED_ISSUE_COMMENT' in e for e in IssueCommentChecker('scripts/a.py', c_dec, baseline_source=b_dec).check())))
		c_del = '# 2026-11-10 Dmitrii Fediuk https://github.com/dmitrii-fediuk\n# 2026-12-26 "Del": https://github.com/o/r/issues/3\nclass C:\n\t@staticmethod\n\tdef m():\n\t\treturn 2\n'
		self.assertTrue(any(('MISPLACED_ISSUE_COMMENT' in e for e in IssueCommentChecker('scripts/a.py', c_del, baseline_source=b_dec).check())))
		b_prop = '# 2026-11-10 Dmitrii Fediuk https://github.com/dmitrii-fediuk\nclass P:\n\t@property\n\tdef x(self):\n\t\treturn 1\n'
		c_prop = b_prop + '\t@x.setter\n\tdef x(self, v):\n\t\tself._v = v\n'
		self.assertTrue(any(('MISSING_NEW_SYMBOL_ISSUE_COMMENT' in e and 'P.x' in e for e in IssueCommentChecker('scripts/a.py', c_prop, baseline_source=b_prop).check())))
		# 2026-12-27 "Comment wrap and continuity": https://github.com/dmitry-ai/harness/issues/1059
		# RATCHET-OK: #1059 enables multiline wrapped date+URL symbol headers per c58ee59b while keeping undated URL rejection
		split_hdr = b_prop + '\t# 2026-12-26 note\n\t# https://github.com/o/r/issues/3\n\tdef y(self):\n\t\treturn 2\n'
		self.assertEqual([], IssueCommentChecker('scripts/a.py', split_hdr, baseline_source=b_prop).check())
		undated_hdr = b_prop + '\t# https://github.com/o/r/issues/3\n\tdef z(self):\n\t\treturn 3\n'
		self.assertTrue(any(('MISSING_NEW_SYMBOL_ISSUE_COMMENT' in e and 'P.z' in e for e in IssueCommentChecker('scripts/a.py', undated_hdr, baseline_source=b_prop).check())))
		_, ctx_empty = StageAdapter.for_git_staged('scripts/a.py', '# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk\ndef added():\n\treturn 1\n', surface='code_file')
		self.assertEqual((), StagedIssueCommentCheck().evaluate(ctx_empty))
	# 2026-12-26 "Enforce polyglot issue comments and worktree-land gate contracts": https://github.com/dmitry-ai/harness/issues/968
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		base_py = '# 2026-11-10 Dmitrii Fediuk https://github.com/dmitrii-fediuk\ndef f(x):\n\ta = x + 1\n\tb = a + 2\n\tc = b + 3\n\treturn c\n'
		bad_full = '# 2026-11-10 Dmitrii Fediuk https://github.com/dmitrii-fediuk\n# 2026-12-26 "Fix": https://github.com/o/r/issues/9\ndef f(x):\n\ta = x + 10\n\tb = a + 20\n\tc = b + 30\n\treturn c + 1\n'
		self.assertTrue(any(('MISPLACED_ISSUE_COMMENT' in e for e in IssueCommentChecker('scripts/m.py', bad_full, baseline_source=base_py).check())))
		base_js = '// 2026-11-10 Dmitrii Fediuk https://github.com/dmitrii-fediuk\nexport class Box {\n\told() {\n\t\treturn 1;\n\t}\n}\n'
		miss_js = base_js + 'export function added(x) {\n\treturn x + 1;\n}\n'
		errs_js = IssueCommentChecker('web/app.js', miss_js, baseline_source=base_js).check()
		self.assertTrue(any(('MISSING_NEW_SYMBOL_ISSUE_COMMENT' in e and 'added' in e for e in errs_js)), errs_js)
		ok_js = base_js + '// 2026-12-26 "Add": https://github.com/o/r/issues/9\nexport function added(x) {\n\treturn x + 1;\n}\n'
		self.assertEqual([], IssueCommentChecker('web/app.js', ok_js, baseline_source=base_js).check())
		bad_js_hdr = '// 2026-11-10 Dmitrii Fediuk https://github.com/dmitrii-fediuk\nexport class Box {\n\t// 2026-12-26 "Fix": https://github.com/o/r/issues/9\n\told() {\n\t\treturn 2;\n\t}\n}\n'
		self.assertTrue(any(('MISPLACED_ISSUE_COMMENT' in e for e in IssueCommentChecker('web/app.ts', bad_js_hdr, baseline_source=base_js).check())))
		bad_js_cls = '// 2026-11-10 Dmitrii Fediuk https://github.com/dmitrii-fediuk\n// 2026-12-26 "Fix": https://github.com/o/r/issues/9\nexport class Box {\n\told() {\n\t\treturn 2;\n\t}\n}\n'
		self.assertTrue(any(('MISPLACED_ISSUE_COMMENT' in e for e in IssueCommentChecker('web/app.js', bad_js_cls, baseline_source=base_js).check())))
	# 2026-12-26 "Enforce polyglot issue comments and worktree-land gate contracts": https://github.com/dmitry-ai/harness/issues/968
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		base_java = '// 2026-11-10 Dmitrii Fediuk https://github.com/dmitrii-fediuk\n@p.Ann\npublic class Box {\n\t@Override\n\tpublic int run() {\n\t\treturn 1;\n\t}\n}\n'
		miss_java = base_java[:-2] + '\tpublic int added() {\n\t\treturn 2;\n\t}\n}\n'
		errs_j = IssueCommentChecker('src/Box.java', miss_java, baseline_source=base_java).check()
		self.assertTrue(any(('MISSING_NEW_SYMBOL_ISSUE_COMMENT' in e and 'added' in e for e in errs_j)), errs_j)
		bad_j_hdr = '// 2026-11-10 Dmitrii Fediuk https://github.com/dmitrii-fediuk\n@p.Ann\npublic class Box {\n\t// 2026-12-26 "Fix": https://github.com/o/r/issues/9\n\t@Override\n\tpublic int run() {\n\t\treturn 2;\n\t}\n}\n'
		self.assertTrue(any(('MISPLACED_ISSUE_COMMENT' in e for e in IssueCommentChecker('src/Box.java', bad_j_hdr, baseline_source=base_java).check())))
		base_php = "<?php\n// 2026-11-10 Dmitrii Fediuk https://github.com/dmitrii-fediuk\nclass Box {\n\t#[Attr]\n\tpublic function old(): int {\n\t\t$c = Foo::class;\n\t\t$s = <<<EOT\nfunction fake() {}\nEOT;\n\t\treturn 1;\n\t}\n}\n"
		miss_php = base_php[:-2] + "\tpublic function added(): int {\n\t\treturn 2;\n\t}\n}\n"
		errs_p = IssueCommentChecker('app/Box.php', miss_php, baseline_source=base_php).check()
		self.assertTrue(any(('MISSING_NEW_SYMBOL_ISSUE_COMMENT' in e and 'Box.added' in e for e in errs_p)), errs_p)
		ok_php = base_php[:-2] + "\t// 2026-12-26 \"Add\": https://github.com/o/r/issues/9\n\t#[Attr]\n\tpublic function added(): int {\n\t\treturn 2;\n\t}\n}\n"
		self.assertEqual([], IssueCommentChecker('app/Box.php', ok_php, baseline_source=base_php).check())
		bad_php_hdr = "<?php\n// 2026-11-10 Dmitrii Fediuk https://github.com/dmitrii-fediuk\nclass Box {\n\t// 2026-12-26 \"Fix\": https://github.com/o/r/issues/9\n\t#[Attr]\n\tpublic function old(): int {\n\t\t$c = Foo::class;\n\t\t$s = <<<EOT\nfunction fake() {}\nEOT;\n\t\treturn 2;\n\t}\n}\n"
		self.assertTrue(any(('MISPLACED_ISSUE_COMMENT' in e for e in IssueCommentChecker('app/Box.php', bad_php_hdr, baseline_source=base_php).check())))
	# 2026-12-26 "Enforce polyglot issue comments and worktree-land gate contracts": https://github.com/dmitry-ai/harness/issues/968
	# @used-by :mod:`unittest`
	def t11(self) -> None:
		base_php = "<?php\n// 2026-11-10 Dmitrii Fediuk https://github.com/dmitrii-fediuk\nclass Box {\n\tpublic const Enum DEFAULT_MODE = 1;\n\tpublic function old(): int {\n\t\t$a = new readonly class extends Base {};\n\t\t$b = new #[Attr] class implements Foo {};\n\t\treturn $a instanceof Enum and $b ? 1 : 0;\n\t}\n}\n"
		with_use = base_php.replace('class Box {', 'use MyCLabs\\Enum\\Enum as BaseEnum;\nclass Box {')
		self.assertEqual([], IssueCommentChecker('app/Box.php', with_use, baseline_source=base_php).check())
		bad_cls = with_use.replace('class Box {', '// 2026-12-26 "Fix": https://github.com/o/r/issues/9\nclass Box {').replace('? 1 : 0', '? 2 : 0')
		self.assertTrue(any(('MISPLACED_ISSUE_COMMENT' in e for e in IssueCommentChecker('app/Box.php', bad_cls, baseline_source=with_use).check())))
		ts_dec = '// 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk\n// 2026-12-26 "Add": https://github.com/o/r/issues/9\n@Injectable()\nexport class Added {}\n'
		self.assertEqual([], IssueCommentChecker('web/svc.ts', ts_dec, baseline_source=None).check())
		ns_php = "<?php\n// 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk\nnamespace App;\n// 2026-12-26 \"Add\": https://github.com/o/r/issues/9\nfunction helper(): string {\n\treturn 'ok';\n}\n"
		self.assertEqual([], IssueCommentChecker('app/h.php', ns_php, baseline_source=None).check())