# 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
# 2026-12-31 "Parallelize StagedGates.verify_per_file for large commits":
# https://github.com/dmitry-ai/harness/issues/1579
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch
from Df.Core.Git.ImmutableGitReadCache import ImmutableGitReadCache
from Df.Harness.Aspect.AspectCatalog import AspectCatalog
from Df.Harness.Aspect.Checks.Code1LiteralUnicodeCheck import Code1LiteralUnicodeCheck
from Df.Harness.Aspect.StageAdapter import StageAdapter
# 2026-12-31 "Parallelize StagedGates.verify_per_file for large commits":
# https://github.com/dmitry-ai/harness/issues/1579
from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
from Df.Harness.Gate.CodeStyleChecker import CodeStyleChecker
from Df.Harness.Gate.CodeStylePreToolGate import CodeStylePreToolGate
from Df.Harness.Gate.NonPyCodeStyleSpecification import NonPyCodeStyleSpecification
from Df.Harness.Gate.PolyglotLiteralUnicodeAnalyzer import PolyglotLiteralUnicodeAnalyzer
from Df.Harness.Gate.StagedGates import StagedGates
# 2026-12-31
# "Add StagedGateReceiptCache for deterministic per-file pre-commit checks":
# https://github.com/dmitry-ai/harness/issues/1578
from Df.Harness.Git.RepoGate import RepoGate
from Df.Harness.Git.StagedGateReceiptCache import StagedGateReceiptCache
from Df.Harness.Tdd.Enforcement import Enforcement
# 2026-12-31 "Pre-warm cold style gate imports in T213": https://github.com/dmitry-ai/harness/issues/1530
from agent_tools import path_registry
import tempfile
import unittest
# 2026-12-31
# "Enforce literal UTF-8 Unicode via code1.literal_unicode gate":
# https://github.com/dmitry-ai/harness/issues/1499
class T213(unittest.TestCase):
	# 2026-12-31
	# "Pre-warm cold style gate imports in T213": https://github.com/dmitry-ai/harness/issues/1530
	_WARM = (AspectCatalog.build_registry(), (lambda reg: tuple((reg.load_check(s) for s in reg.all_specs())))(AspectCatalog.sub_registry(AspectCatalog.GIT_STAGED_ASPECT_IDS)), CodeStylePreToolGate().check('write_file', {'Content': 'x\n', 'Path': str(Path('.').resolve() / 'a.ps1')}, {'cwd': str(Path('.').resolve())}), NonPyCodeStyleSpecification(Path('.').resolve(), 'a.ps1', 'x\n').violations(), StageAdapter.resolve_live_policy(Path('.').resolve()), StagedGates(Path('.').resolve(), [], use_index=False).verify_per_file(), path_registry.load_registry())
	# 2026-12-31
	# "Enforce literal UTF-8 Unicode via code1.literal_unicode gate":
	# https://github.com/dmitry-ai/harness/issues/1499
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		for ids in (AspectCatalog.PYTHON_CODE_STYLE_ASPECT_IDS, AspectCatalog.NON_PY_CODE_STYLE_ASPECT_IDS, AspectCatalog.GIT_STAGED_ASPECT_IDS):
			self.assertIn('code1.literal_unicode', ids)
		for ext in ('.c', '.cpp', '.h', '.kt', '.ps1'):
			self.assertIn(ext, NonPyCodeStyleSpecification.EXTS)
		bad_py = "X = '\\ua616'\n"
		self.assertTrue(any(('code1.literal_unicode' in e for e in CodeStyleChecker('scripts/x.py', bad_py).check())))
		self.assertEqual([], CodeStyleChecker('scripts/x.py', bad_py, baseline_source=bad_py).check())
		worse_py = bad_py + "Y = '\\u2c0f'\n"
		errs = CodeStyleChecker('scripts/x.py', worse_py, baseline_source=bad_py).check()
		self.assertEqual(1, len([e for e in errs if 'code1.literal_unicode' in e]))
	# 2026-12-31
	# "Enforce literal UTF-8 Unicode via code1.literal_unicode gate":
	# https://github.com/dmitry-ai/harness/issues/1499
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		bad_py = "A = '\\ua616'\nB = f'x\\U0001f56e{1}'\nC = re.compile(r'^\\ua616/data')\nD = re.search('[\\u0430-\\u044f]+', A)\nE = re.search('[\\\\u0430-\\\\u044f]+', A)\n"
		found = PolyglotLiteralUnicodeAnalyzer.analyze_source('scripts/demo.py', bad_py)
		self.assertEqual(['ꘖ', '🕮', 'ꘖ', 'а', 'я', 'а', 'я'], [f['char'] for f in found])
		ok_py = "# \\ua616 comment\nA = '\\\\ua616'\nB = b'\\ua616'\nC = r'\\ua616'\nD = '\\ufeff\\u00a0\\u200b\\u2028\\u2029\\u0085\\ufffd\\u001b\\u0301'\n"
		self.assertEqual([], PolyglotLiteralUnicodeAnalyzer.analyze_source('scripts/ok.py', ok_py))
	# 2026-12-31
	# "Enforce literal UTF-8 Unicode via code1.literal_unicode gate":
	# https://github.com/dmitry-ai/harness/issues/1499
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		bad_js = "const a = '\\u2c0f';\nconst b = `\\u{1f56e}${a}`;\nconst c = /\\ua616/;\nconst d = /\\u{2c0f}/u;\nconst e = /\\u{2c0f}/v;\n"
		found = PolyglotLiteralUnicodeAnalyzer.analyze_source('web/app.js', bad_js)
		self.assertEqual(['Ⰿ', '🕮', 'ꘖ', 'Ⰿ', 'Ⰿ'], [f['char'] for f in found])
		ok_js = "// \\u2c0f\nconst a = String.raw`\\u2c0f`;\nconst b = tag`\\u2c0f`;\nconst c = /\\u{2c0f}/;\nconst d = '\\uFEFF\\u0000\\u00a0';\n"
		self.assertEqual([], PolyglotLiteralUnicodeAnalyzer.analyze_source('web/ok.mjs', ok_js))
	# 2026-12-31
	# "Enforce literal UTF-8 Unicode via code1.literal_unicode gate":
	# https://github.com/dmitry-ai/harness/issues/1499
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		bad_php = '<?php\nreturn ["\\u{00BF}", <<<EOT\n\\u{2c0f}\nEOT];\n'
		found = PolyglotLiteralUnicodeAnalyzer.analyze_source('app/Demo.php', bad_php)
		self.assertEqual(['¿', 'Ⰿ'], [f['char'] for f in found])
		ok_php = "<?php\n// \\u{00BF}\nreturn ['\\u{00BF}', '{\"v\":\"\\u003C\"}', <<<'NOW'\n\\u{2c0f}\nNOW, \"\\u{FFFD}\\u{00A0}\"];\n"
		self.assertEqual([], PolyglotLiteralUnicodeAnalyzer.analyze_source('app/Ok.php', ok_php))
	# 2026-12-31
	# "Enforce literal UTF-8 Unicode via code1.literal_unicode gate":
	# https://github.com/dmitry-ai/harness/issues/1499
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		bad_jv = 'class A { String s = "\\u2c0f"; char c = \'\\u00a3\'; String tb = """\n\\u227b\n"""; }\n'
		self.assertEqual(['Ⰿ', '£', '≻'], [f['char'] for f in PolyglotLiteralUnicodeAnalyzer.analyze_source('src/A.java', bad_jv)])
		bad_kt = 'val s = "\\u2c0f"\nval c = \'\\u00a3\'\nval raw = """\\u227b"""\n'
		self.assertEqual(['Ⰿ', '£'], [f['char'] for f in PolyglotLiteralUnicodeAnalyzer.analyze_source('src/A.kt', bad_kt)])
		bad_cpp = 'const char* s = "\\u2c0f\\U0001f56e";\nconst char* r = R"(\\u227b)";\nchar c = \'\\u00a3\';\n'
		self.assertEqual(['Ⰿ', '🕮'], [f['char'] for f in PolyglotLiteralUnicodeAnalyzer.analyze_source('src/a.cpp', bad_cpp)])
		bad_ps = 'Write-Output "`u{2c0f}"\nWrite-Output @"\n`u{1f56e}\n"@\nWrite-Output \'`u{227b}\'\nWrite-Output @\'\n`u{2655}\n\'@\n# `u{26ef}\n'
		self.assertEqual(['Ⰿ', '🕮'], [f['char'] for f in PolyglotLiteralUnicodeAnalyzer.analyze_source('tools/a.ps1', bad_ps)])
	# 2026-12-31
	# "Enforce literal UTF-8 Unicode via code1.literal_unicode gate":
	# https://github.com/dmitry-ai/harness/issues/1499
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		bad_ps = 'Write-Output "`u{2c0f}"\n'
		bad_kt = 'val x = "\\u2c0f"\n'
		with tempfile.TemporaryDirectory() as td, patch.object(Enforcement, 'git_head_text', return_value=None):
			repo = Path(td).resolve()
			(repo / '.git').mkdir()
			for rel, body in (('tools/run.ps1', bad_ps), ('src/App.kt', bad_kt)):
				fp = repo / rel
				fp.parent.mkdir(parents=True, exist_ok=True)
				self.assertTrue(NonPyCodeStyleSpecification(repo, rel, body).violations(), rel)
				self.assertIsNotNone(CodeStylePreToolGate().check('write_file', {'Path': str(fp), 'Content': body}, {'cwd': str(repo)}), rel)
				fp.write_text(body, encoding='utf-8')
				errs = StagedGates(repo, [rel], use_index=False).verify_per_file()
				self.assertTrue(any(('code1.literal_unicode' in e for e in errs)), (rel, errs))
	# 2026-12-31
	# "Enforce literal UTF-8 Unicode via code1.literal_unicode gate":
	# https://github.com/dmitry-ai/harness/issues/1499
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		bad_php = '<?php\nreturn "\\u{00BF}";\n'
		with tempfile.TemporaryDirectory() as td:
			store = Path(td).resolve()
			(store / 'bin').mkdir()
			(store / 'bin/magento').write_text('#!/usr/bin/env php\n', encoding='utf-8')
			_, up_ctx = StageAdapter.for_git_staged('vendor/magento/framework/A.php', bad_php, repo_root=str(store), surface='code_file')
			_, own_ctx = StageAdapter.for_git_staged('vendor/mage2pro/core/A.php', bad_php, repo_root=str(store), surface='code_file')
			self.assertEqual((), Code1LiteralUnicodeCheck().evaluate(up_ctx))
			self.assertEqual(1, len(Code1LiteralUnicodeCheck().evaluate(own_ctx)))
	# 2026-12-31
	# "Enforce literal UTF-8 Unicode via code1.literal_unicode gate":
	# https://github.com/dmitry-ai/harness/issues/1499
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		self.assertEqual('Ⰿ', PolyglotLiteralUnicodeAnalyzer.decode_literal_escapes('.py', "'\\u2c0f'")[1:-1])
		self.assertEqual('Ⰿ', PolyglotLiteralUnicodeAnalyzer.decode_literal_escapes('.js', "'\\u{2c0f}'")[1:-1])
		self.assertEqual('<?php "¿"', PolyglotLiteralUnicodeAnalyzer.decode_literal_escapes('a.php', '<?php "\\u{00BF}"'))
		self.assertEqual('<span>\\u{00BF}</span>', PolyglotLiteralUnicodeAnalyzer.decode_literal_escapes('a.phtml', '<span>\\u{00BF}</span>'))
		self.assertEqual('Ⰿ', PolyglotLiteralUnicodeAnalyzer.decode_literal_escapes('.ps1', '"`u{2c0f}"')[1:-1])
		self.assertEqual('String.raw`\\u2c0f`', PolyglotLiteralUnicodeAnalyzer.decode_literal_escapes('.js', 'String.raw`\\u2c0f`'))
		self.assertEqual('/\\u{2c0f}/', PolyglotLiteralUnicodeAnalyzer.decode_literal_escapes('.js', '/\\u{2c0f}/'))
		self.assertEqual('/Ⰿ/u', PolyglotLiteralUnicodeAnalyzer.decode_literal_escapes('.js', '/\\u{2c0f}/u'))
	# 2026-12-31
	# "Enforce literal UTF-8 Unicode via code1.literal_unicode gate":
	# https://github.com/dmitry-ai/harness/issues/1499
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		chars = lambda p, s: [f['char'] for f in PolyglotLiteralUnicodeAnalyzer.analyze_source(p, s)]
		self.assertEqual(['Ⰿ'], chars('a.py', "A = ('ꘖ', re.compile(r'\\u2c0f'))\n"))
		self.assertEqual([], chars('a.py', "A = (re.compile(r'ꘖꘖꘖꘖꘖꘖ'), r'\\u2c0f')\n"))
		self.assertEqual(['а', 'я'], chars('a.py', "re.compile(r'[\\u0430-' r'\\u044f]+')\n"))
		php_json = '<?php\n// \\u{00BF}\nreturn "{\\"k\\":\\"\\u00bf\\"}";\n'
		self.assertEqual([], chars('a.php', php_json))
		self.assertEqual(php_json, PolyglotLiteralUnicodeAnalyzer.decode_literal_escapes('a.php', php_json))
		self.assertEqual(['Ⰿ'], chars('a.cpp', 'int x = 1\'000;\nconst char* s = "\\u2c0f";\n'))
		self.assertEqual(['Ⰿ'], chars('a.cpp', 'const char* a = DIR"foo";\nconst char* b = "\\u2c0f";\n'))
		self.assertEqual(['Ⰿ'], chars('a.kt', 'val a = """trailing\\"""\nval b = "\\u2c0f"\n'))
		self.assertEqual(['Ⰿ'], chars('a.js', 'const a = "hi\\\r\nworld";\r\nconst b = "\\u2c0f";\r\n'))
		self.assertEqual(['Ⰿ'], chars('a.js', 'if (x) { f(); }\n`\\u2c0f`\n'))
	# 2026-12-31
	# "Add StagedGateReceiptCache for deterministic per-file pre-commit checks":
	# https://github.com/dmitry-ai/harness/issues/1578
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			repo = Path(td).resolve()
			with patch.object(StagedGateReceiptCache, 'read_index_sig', return_value='idx1'), patch.object(ImmutableGitReadCache, 'read_head_oid', return_value='h1'):
				fp1 = StagedGateReceiptCache.compute_fingerprint(repo, 'staged_per_file', ['a.py'], 'pol1')
				fp_pol = StagedGateReceiptCache.compute_fingerprint(repo, 'staged_per_file', ['a.py'], 'pol2')
			with patch.object(StagedGateReceiptCache, 'read_index_sig', return_value='idx2'), patch.object(ImmutableGitReadCache, 'read_head_oid', return_value='h1'):
				fp_idx = StagedGateReceiptCache.compute_fingerprint(repo, 'staged_per_file', ['a.py'], 'pol1')
			self.assertTrue(bool(fp1) and fp1 != fp_pol and fp1 != fp_idx)
			self.assertFalse(StagedGateReceiptCache.has_valid_receipt(repo, fp1))
			StagedGateReceiptCache.record_pass(repo, fp1)
			self.assertTrue(StagedGateReceiptCache.has_valid_receipt(repo, fp1))
			self.assertFalse(StagedGateReceiptCache.has_valid_receipt(repo, fp_pol))
			self.assertFalse(StagedGateReceiptCache.has_valid_receipt(repo, fp_idx))
			StagedGateReceiptCache.cache_path(repo).write_text('{corrupt', encoding='utf-8')
			self.assertFalse(StagedGateReceiptCache.has_valid_receipt(repo, fp1))
	# 2026-12-31
	# "Add StagedGateReceiptCache for deterministic per-file pre-commit checks":
	# https://github.com/dmitry-ai/harness/issues/1578
	# @used-by :mod:`unittest`
	def t11(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			repo = Path(td).resolve()
			with patch.object(StagedGateReceiptCache, 'compute_fingerprint', side_effect=lambda _r, sc, _p, _ps: f'{sc}:fp1'), patch.object(StagedGates, 'verify_per_file', return_value=[]) as pf, patch('Df.Harness.Gate.StagedGates.XrefStagedGate.verify', return_value=[]) as xref, patch('Df.Harness.Gate.StagedGates.verify_staged_arch_audit', return_value=[]) as arch, patch('Df.Harness.Gate.StagedGates.DiffPlanePuritySpecification.verify_staged', return_value=[]):
				self.assertEqual([], StagedGates(repo, ['a.py'], use_index=True).verify())
				self.assertEqual([], StagedGates(repo, ['a.py'], use_index=True).verify())
				self.assertEqual((1, 2, 2), (pf.call_count, xref.call_count, arch.call_count))
	# 2026-12-31
	# "Add StagedGateReceiptCache for deterministic per-file pre-commit checks":
	# https://github.com/dmitry-ai/harness/issues/1578
	# @used-by :mod:`unittest`
	def t12(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			repo = Path(td).resolve()
			rg = RepoGate(repo)
			with patch.object(StagedGateReceiptCache, 'compute_fingerprint', side_effect=lambda _r, sc, _p, _ps: f'{sc}:fp1'), patch.object(rg, 'verify_issue_workflow') as iw, patch.object(rg, 'verify_tdd_commit') as tdd, patch('agent_tools.subprocess_hygiene_gate.run_staged_gate') as rsg:
				rg.verify_agent_staged(['a.py'], use_index=True)
				rg.verify_agent_staged(['a.py'], use_index=True)
				cs_calls = [c for c in rsg.call_args_list if 'code_size_gate' == c.args[0]]
				self.assertEqual((2, 2, 1), (iw.call_count, tdd.call_count, len(cs_calls)))
	# 2026-12-31 "Parallelize StagedGates.verify_per_file for large commits":
	# https://github.com/dmitry-ai/harness/issues/1579
	# @used-by :mod:`unittest`
	def t13(self) -> None:
		self.assertEqual(32, StagedGates.PARALLEL_THRESHOLD)
		with tempfile.TemporaryDirectory() as td:
			repo = Path(td).resolve()
			rels = [f'tools/f{i:02d}.ps1' for i in range(32)]
			(repo / 'tools').mkdir()
			for i, rel in enumerate(rels):
				(repo / rel).write_text('Write-Output "`u{2c0f}"\n' if i in (0, 15, 31) else 'Write-Output "ok"\n', encoding='utf-8')
			bases, pol = (dict.fromkeys(rels, None), TurnAspectPolicy.empty())
			with patch('Df.Harness.Gate.StagedGates.ThreadPoolExecutor', wraps=ThreadPoolExecutor) as spy:
				ser = StagedGates(repo, rels[:16], use_index=False, policy=pol).verify_per_file(policy=pol, baseline_texts=bases)
				self.assertEqual(0, spy.call_count)
				par = StagedGates(repo, rels, use_index=False, policy=pol).verify_per_file(policy=pol, baseline_texts=bases)
				self.assertEqual(1, spy.call_count)
				self.assertLessEqual(spy.call_args.kwargs['max_workers'], 4)
			self.assertEqual(['tools/f00.ps1', 'tools/f15.ps1', 'tools/f31.ps1'], [next((r for r in rels if r in e), '') for e in par])
			self.assertEqual(ser, par[:2])
if '__main__' == __name__:
	unittest.main()
