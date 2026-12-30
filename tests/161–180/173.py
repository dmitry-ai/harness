# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from Df.Harness.Aspect.AspectCatalog import AspectCatalog
from Df.Harness.Aspect.Checks.Code1StringifiedCodeBlobCheck import Code1StringifiedCodeBlobCheck
from Df.Harness.Aspect.GateEngine import GateEngine
from Df.Harness.Aspect.Stage import Stage
from Df.Harness.Aspect.StageAdapter import StageAdapter
from Df.Harness.Gate.NonPyCodeStyleSpecification import NonPyCodeStyleSpecification
from Df.Harness.Tdd.Enforcement import Enforcement
from pathlib import Path
from unittest.mock import patch
import tempfile
import unittest
# 2026-12-30
# "Enforce universal polyglot Stringified Code Blob ban": https://github.com/dmitry-ai/harness/issues/1347
class T173(unittest.TestCase):
	# 2026-12-30
	# "Enforce universal polyglot Stringified Code Blob ban":
	# https://github.com/dmitry-ai/harness/issues/1347
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		bad_js = "const ps = '$sh = New-Object -ComObject WScript.Shell; $sc = $sh.CreateShortcut($p); Write-Output $sc.TargetPath;';\nexecFileSync('pwsh', ['-Command', ps]);\n"
		bad_py = "subprocess.run(['php', '-r', '$a = 1; echo $a;'])\n"
		bad_py2 = "subprocess.run(['node', '-e', 'const x = 1; console.log(x);'])\n"
		bad_php = "<?php\n$s = \"<?php\\nrequire 'app/bootstrap.php';\\n\\$x = 1;\\necho \\$x;\";\n"
		bad_eval = "const fn = new Function('a', 'return a + 1;');\n"
		self.assertTrue(Code1StringifiedCodeBlobCheck.violations('Multi-Account/launcher.js', bad_js))
		self.assertTrue(Code1StringifiedCodeBlobCheck.violations('scripts/tool.py', bad_py))
		self.assertTrue(Code1StringifiedCodeBlobCheck.violations('scripts/tool.py', bad_py2))
		self.assertTrue(Code1StringifiedCodeBlobCheck.violations('scripts/run.php', bad_php))
		self.assertTrue(Code1StringifiedCodeBlobCheck.violations('web/app.js', bad_eval))
	# 2026-12-30
	# "Enforce universal polyglot Stringified Code Blob ban":
	# https://github.com/dmitry-ai/harness/issues/1347
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		good_js = "execFileSync('pwsh', ['-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', psPath, lnkPath]);\n"
		good_py = "subprocess.run(['php', str(helper_php), str(arg)])\n"
		good_py2 = "subprocess.run(['node', str(helper_mjs), str(arg)])\n"
		good_msg = "MSG = 'Use python script.py or node script.mjs instead of inline scripts.'\n"
		self.assertEqual([], Code1StringifiedCodeBlobCheck.violations('Multi-Account/launcher.js', good_js))
		self.assertEqual([], Code1StringifiedCodeBlobCheck.violations('scripts/tool.py', good_py))
		self.assertEqual([], Code1StringifiedCodeBlobCheck.violations('scripts/tool.py', good_py2))
		self.assertEqual([], Code1StringifiedCodeBlobCheck.violations('scripts/tool.py', good_msg))
	# 2026-12-30
	# "Enforce universal polyglot Stringified Code Blob ban":
	# https://github.com/dmitry-ai/harness/issues/1347
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		one = "subprocess.run(['php', '-r', 'echo 1;'])\n"
		two = "subprocess.run(['php', '-r', 'echo 1;'])\nsubprocess.run(['node', '-e', 'console.log(2)'])\n"
		_, ctx1 = StageAdapter.for_git_staged('scripts/a.py', one, baseline_text=one, surface='code_file')
		self.assertEqual((), Code1StringifiedCodeBlobCheck().evaluate(ctx1))
		_, ctx2 = StageAdapter.for_git_staged('scripts/a.py', two, baseline_text=one, surface='code_file')
		res = Code1StringifiedCodeBlobCheck().evaluate(ctx2)
		self.assertEqual(1, len(res))
		self.assertIn('node -e', res[0].message)
	# 2026-12-30
	# "Enforce universal polyglot Stringified Code Blob ban":
	# https://github.com/dmitry-ai/harness/issues/1347
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		aid = Code1StringifiedCodeBlobCheck.ASPECT_ID
		for ids in (AspectCatalog.PYTHON_CODE_STYLE_ASPECT_IDS, AspectCatalog.NON_PY_CODE_STYLE_ASPECT_IDS, AspectCatalog.GIT_STAGED_ASPECT_IDS):
			self.assertIn(aid, ids)
		eng = GateEngine(AspectCatalog.sub_registry(frozenset({aid})))
		tgt, ctx = StageAdapter.for_git_staged('scripts/a.ts', "eval('1 + 1');\n", surface='code_file')
		out = eng.evaluate(Stage.GIT_STAGED, tgt, ctx)
		self.assertTrue(any(('code1.stringified_code_blob' == v.aspect_id for v in out['violations'])))
	# 2026-12-30
	# "Enforce universal polyglot Stringified Code Blob ban":
	# https://github.com/dmitry-ai/harness/issues/1347
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		chk = Code1StringifiedCodeBlobCheck()
		cases = (
			('tools/a.py', "subprocess.run([str(sys.executable), '-Ic', 'print(1)'])\n"),
			('tools/b.py', 'cmd = f"cd /app\\nphp -r \'echo 1;\'"\n'),
			('tools/c.py', "PHP = \"require 'app/bootstrap.php';\\n$x = 1;\"\n"),
			('web/a.js', "execFileSync('pwsh', ['-NoProfile', '-ExecutionPolicy', 'Bypass', '-Command', ps]);\n"),
			('web/b.js', "const f = Function('return 1;');\n"),
			('app/a.php', "<?php\n$s = <<<'PHP'\n<?php\necho $a;\nPHP;\nEVAL($x);\n"),
		)
		for rel, src in cases:
			_, ctx = StageAdapter.for_git_staged(rel, src, surface='code_file')
			self.assertTrue(chk.evaluate(ctx), rel)
	# 2026-12-30
	# "Enforce universal polyglot Stringified Code Blob ban":
	# https://github.com/dmitry-ai/harness/issues/1347
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		chk = Code1StringifiedCodeBlobCheck()
		_, c1 = StageAdapter.for_git_staged('web/ok.js', "class Foo { eval(x) { return x; } }\nconst lang = 'python';\nconst opt = '-c';\n", surface='code_file')
		self.assertEqual((), chk.evaluate(c1))
		old_js = "const f = Function('return 1;');\n"
		new_js = old_js + "eval('2 + 2');\n"
		with tempfile.TemporaryDirectory() as td:
			repo = Path(td).resolve()
			(repo / '.git').mkdir()
			with patch.object(Enforcement, 'git_head_text', return_value=old_js):
				self.assertEqual([], NonPyCodeStyleSpecification(repo, 'web/a.js', old_js).violations())
				errs = NonPyCodeStyleSpecification(repo, 'web/a.js', new_js).violations()
				self.assertTrue(any(('eval()' in e for e in errs)), errs)
	# 2026-12-30
	# "Enforce universal polyglot Stringified Code Blob ban":
	# https://github.com/dmitry-ai/harness/issues/1347
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		chk = Code1StringifiedCodeBlobCheck()
		bad_cases = (
			('scripts/a.py', "subprocess.run(\"python -c 'print(1)'\", shell=True)\n"),
			('scripts/b.py', "subprocess.run(['env', 'pythonw', '-I', '-c', 'print(1)'])\n"),
			('scripts/c.py', "subprocess.run([py_bin, '-c', 'print(1)'])\n"),
			('tools/d.py', "cmd = \"pwsh -NoProfile -ExecutionPolicy Bypass -Command 'Write-Output 1'\"\n"),
			('tools/e.py', "PHP = \"include_once 'app/bootstrap.php';\\n$x = 1;\"\n"),
			('web/a.js', "execFileSync('python', ['-Ic', 'print(1)']);\n"),
		)
		for rel, src in bad_cases:
			_, ctx = StageAdapter.for_git_staged(rel, src, surface='code_file')
			self.assertTrue(chk.evaluate(ctx), rel)
		_, c_fstr = StageAdapter.for_git_staged('tools/f.py', 'cmd = f"cd /app\\nphp -d display_errors=1 -r \'echo {x};\'"\n', surface='code_file')
		self.assertEqual(1, len(chk.evaluate(c_fstr)))
		ts_ok = "class Foo { eval(x: string): string { return x; } }\ninterface Bar { eval(x: string): void; }\nconst lang = 'python'\nconst opt = '-c'\n"
		java_ok = "class A { void eval(String x) throws Exception { } }\n"
		big_py = 'S = """\n' + ('import foo\n' * 400) + '"""\n'
		for rel, src in (('web/ok.ts', ts_ok), ('src/A.java', java_ok), ('scripts/big.py', big_py)):
			_, ctx = StageAdapter.for_git_staged(rel, src, surface='code_file')
			self.assertEqual((), chk.evaluate(ctx), rel)
	# 2026-12-30
	# "Enforce universal polyglot Stringified Code Blob ban":
	# https://github.com/dmitry-ai/harness/issues/1347
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		chk = Code1StringifiedCodeBlobCheck()
		bad = (
			('tools/a.py', 'JS = "async function run() { await go(); console.log(1); }; run();"\n'),
			('tools/b.py', 'S = "x = 1\\nimport os\\ndef f(): pass"\n'),
			('tools/c.py', 'CMD = "cd /app\\npy -c \'print(1)\'"\n'),
			('web/d.js', "execFileSync(\n\t'pwsh',\n\t['-NoProfile', '-Command', ps]\n);\n"),
			('web/e.ts', "const res = cond ? eval(x) : { fallback: 1 };\n"),
		)
		for rel, src in bad:
			_, ctx = StageAdapter.for_git_staged(rel, src, surface='code_file')
			self.assertTrue(chk.evaluate(ctx), rel)
		for ok in ("CMD = 'python -m pytest -c pytest.ini'\n", "CMD = 'pwsh -NoProfile -File helper.ps1 -Command build'\n"):
			_, ctx = StageAdapter.for_git_staged('tools/ok.py', ok, surface='code_file')
			self.assertEqual((), chk.evaluate(ctx), ok)
if '__main__' == __name__:
	unittest.main()