# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
from Df.Core.Git.GitBatchBlobReader import GitBatchBlobReader
from Df.Harness.App.AppRegistry import AppRegistry
from Df.Harness.Aspect.AspectCatalog import AspectCatalog
from Df.Harness.Aspect.AspectRegistry import AspectRegistry
from Df.Harness.Aspect.AspectSpec import AspectSpec
from Df.Harness.Aspect.Checks.Code3BlockCommentContinuityCheck import Code3BlockCommentContinuityCheck
from Df.Harness.Aspect.Checks.Code3IssueCommentWrapCheck import Code3IssueCommentWrapCheck
# 2026-12-29 "Xref-removal no-comment": https://github.com/dmitry-ai/harness/issues/1211
from Df.Harness.Aspect.Checks.Code3XrefRemovalNoCommentCheck import Code3XrefRemovalNoCommentCheck
from Df.Harness.Aspect.Checks.TestStructureHeaderCheck import TestStructureHeaderCheck
from Df.Harness.Aspect.GateEngine import GateEngine
from Df.Harness.Aspect.Polarity import Polarity
from Df.Harness.Aspect.Stage import Stage
from Df.Harness.Aspect.StageAdapter import StageAdapter
from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
from Df.Harness.Aspect.Violation import Violation
from Df.Harness.Gate.IssueCommentChecker import IssueCommentChecker
from Df.Harness.Gate.IssueCommentPreToolGate import IssueCommentPreToolGate
from Df.Harness.Gate.StagedGates import StagedGates
from Df.Harness.Git.RepoGate import RepoGate
from Df.Harness.Tdd.Enforcement import Enforcement
import tempfile
import unittest
# 2026-12-29 "Xref-removal no-comment": https://github.com/dmitry-ai/harness/issues/1211
[AspectCatalog.default_registry().load_check(s) for s in AspectCatalog.sub_registry(AspectCatalog.GIT_STAGED_ASPECT_IDS).all_specs()]
# 2026-12-27 "Comment wrap and continuity": https://github.com/dmitry-ai/harness/issues/1059
class T83(unittest.TestCase):
	# 2026-12-27 "Comment wrap and continuity": https://github.com/dmitry-ai/harness/issues/1059
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		php_ok = "<?php\n/**\n * 2026-12-27\n * \"Guard null quote and order in Method::setInfoInstance()\":\n * https://github.com/mage2pro/core/issues/490\n */\nclass Method {\n\t/**\n\t * 2026-12-27\n\t * \"Add helper\":\n\t * https://github.com/mage2pro/core/issues/490\n\t */\n\tpublic function t01():void {}\n}\n"
		self.assertEqual([], IssueCommentChecker('Payment/Method.php', php_ok, require_new_symbol_comment=True).check())
		py_ok = '# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk\n# 2026-12-27\n# "Add wrapped helper":\n# https://github.com/o/r/issues/9\ndef helper() -> int:\n\treturn 1\n'
		self.assertEqual([], IssueCommentChecker('scripts/h.py', py_ok, require_new_symbol_comment=True).check())
		js_ok = '// 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk\n// 2026-12-27\n// "Add JS helper":\n// https://github.com/o/r/issues/9\nexport function run() {\n\treturn 1;\n}\n'
		self.assertEqual([], IssueCommentChecker('web/h.js', js_ok, require_new_symbol_comment=True).check())
		py_no_date = '# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk\n# https://github.com/o/r/issues/9\ndef helper() -> int:\n\treturn 1\n'
		errs = IssueCommentChecker('scripts/h.py', py_no_date, require_new_symbol_comment=True).check()
		self.assertTrue(any(('MISSING_NEW_SYMBOL_ISSUE_COMMENT' in e for e in errs)), errs)
	# 2026-12-27 "Comment wrap and continuity": https://github.com/dmitry-ai/harness/issues/1059
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		chk = TestStructureHeaderCheck()
		ok = '# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk\nimport unittest\n# 2026-12-27\n# "Long test class header wrapped cleanly":\n# https://github.com/dmitry-ai/harness/issues/1059\nclass T9(unittest.TestCase):\n\t# 2026-12-27\n\t# "Long test method header wrapped cleanly":\n\t# https://github.com/dmitry-ai/harness/issues/1059\n\tdef t1(self) -> None:\n\t\tself.assertEqual(1, len("a"))\n'
		self.assertEqual((), chk.evaluate(StageAdapter.for_git_staged('tests/1\u201320/9.py', ok, surface='code_file')[1]))
		bad = '# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk\n# https://github.com/dmitry-ai/harness/issues/1059\nclass T9(unittest.TestCase):\n\t# 2026-12-27 "Ok": https://github.com/dmitry-ai/harness/issues/1059\n\tdef t1(self) -> None:\n\t\tself.assertEqual(1, len("a"))\n'
		viols = chk.evaluate(StageAdapter.for_git_staged('tests/1\u201320/9.py', bad, surface='code_file')[1])
		self.assertTrue(any(('cls_hdr:T9' == v.fingerprint for v in viols)), viols)
	# 2026-12-27 "Comment wrap and continuity": https://github.com/dmitry-ai/harness/issues/1059
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		chk = Code3IssueCommentWrapCheck()
		php_long = '<?php\n\t/** 2026-12-27 "Guard null quote and order in Df\\Payment\\Method::setInfoInstance()": https://github.com/mage2pro/core/issues/490 */\n\t$x = 1;\n'
		self.assertTrue(any(('code3.issue_comment_wrap' == v.aspect_id for v in chk.evaluate(StageAdapter.for_git_staged('Payment/Method.php', php_long, surface='code_file')[1]))))
		py_long = '# 2026-12-27 "This single-line Python issue comment intentionally exceeds one hundred body chars": https://github.com/o/r/issues/9\nx = 1\n'
		self.assertTrue(bool(chk.evaluate(StageAdapter.for_git_staged('scripts/a.py', py_long, surface='code_file')[1])))
		py_str = 's = \'# 2026-12-27 "String literal must not be flagged as long comment even over 115 chars": https://github.com/o/r/issues/9\'\n'
		self.assertEqual((), chk.evaluate(StageAdapter.for_git_staged('scripts/a.py', py_str, surface='code_file')[1]))
		py_wrap = '# 2026-12-27\n# "Long title cleanly wrapped across three lines":\n# https://github.com/some-very-long-organization-name/some-very-long-repository-name-for-tests/issues/999999\nx = 1\n'
		self.assertEqual((), chk.evaluate(StageAdapter.for_git_staged('scripts/a.py', py_wrap, surface='code_file')[1]))
		eng = GateEngine(AspectCatalog.sub_registry({'code3.issue_comment_wrap'}))
		tgt, ctx = StageAdapter.for_git_staged('scripts/a.py', 'y = 0\n' + py_long, baseline_text=py_long, surface='code_file')
		self.assertEqual((), eng.evaluate(Stage.GIT_STAGED, tgt, ctx)['violations'])
	# 2026-12-27 "Comment wrap and continuity": https://github.com/dmitry-ai/harness/issues/1059
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		chk = Code3BlockCommentContinuityCheck()
		php_after = "<?php\n/**\n * 2017-03-14 Note.\n */\n# 2026-12-27 \"Fix\": https://github.com/mage2pro/core/issues/490\nif ($a) {}\n"
		self.assertTrue(any(('code3.block_comment_continuity' == v.aspect_id for v in chk.evaluate(StageAdapter.for_git_staged('Payment/Method.php', php_after, surface='code_file')[1]))))
		js_before = '// 2026-12-27 "Fix": https://github.com/o/r/issues/2\n/**\n * 2018-01-01 Legacy.\n * @used-by foo\n */\nfunction run() {}\n'
		self.assertTrue(bool(chk.evaluate(StageAdapter.for_git_staged('web/a.js', js_before, surface='code_file')[1])))
		php_ok = "<?php\n// 2026-11-10 Dmitrii Fediuk https://github.com/dmitrii-fediuk\n/**\n * 2017-03-14 Note.\n */\n#[Attr]\nfunction f() {\n\t$q = self::createStub(Q::class); /** @var Q $q */\n\t# 2026-12-27 \"Ok\": https://github.com/o/r/issues/1\n\treturn $q;\n}\n"
		self.assertEqual((), chk.evaluate(StageAdapter.for_git_staged('Payment/Method.php', php_ok, surface='code_file')[1]))
		eng = GateEngine(AspectCatalog.sub_registry({'code3.block_comment_continuity'}))
		tgt, ctx = StageAdapter.for_git_staged('Payment/Method.php', '<?php\n$z = 1;\n' + php_after[6:], baseline_text=php_after, surface='code_file')
		self.assertEqual((), eng.evaluate(Stage.GIT_STAGED, tgt, ctx)['violations'])
	# 2026-12-27 "Comment wrap and continuity": https://github.com/dmitry-ai/harness/issues/1059
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		reg = AspectCatalog.build_registry()
		# 2026-12-29 "Xref-removal no-comment": https://github.com/dmitry-ai/harness/issues/1211
		# RATCHET-OK: #1211 registers code3.xref_removal_no_comment (ratchet_legacy=False diff check) in ISSUE_COMMENT_STYLE_ASPECT_IDS
		self.assertEqual(frozenset({'code3.block_comment_continuity', 'code3.issue_comment_wrap', 'code3.xref_removal_no_comment'}), AspectCatalog.ISSUE_COMMENT_STYLE_ASPECT_IDS)
		for aid in AspectCatalog.ISSUE_COMMENT_STYLE_ASPECT_IDS:
			self.assertIn(aid, AspectCatalog.GIT_STAGED_ASPECT_IDS)
			spec = reg.get(aid)
			self.assertIsNotNone(spec)
			self.assertEqual(('CODE-3', True, 'code3.xref_removal_no_comment' != aid), (spec.rule_ref, spec.waivable, spec.ratchet_legacy))
			self.assertEqual(frozenset({Stage.PRE_TOOL, Stage.GIT_STAGED}), spec.stages)
			self.assertEqual(frozenset({'any', 'code_file'}), spec.allowed_surfaces)
	# 2026-12-27 "Comment wrap and continuity": https://github.com/dmitry-ai/harness/issues/1059
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		bad_php = "<?php\n/**\n * 2017-03-14 Note.\n */\n# 2026-12-27 \"Guard null quote and order in Df\\Payment\\Method::setInfoInstance()\": https://github.com/mage2pro/core/issues/490\nif ($a) {}\n"
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			fp = root / 'Payment/Method.php'
			fp.parent.mkdir(parents=True, exist_ok=True)
			fp.write_text(bad_php, encoding='utf-8')
			with patch('Df.Harness.Gate.IssueCommentScanner.IssueCommentScanner.resolve_target', return_value=(root, fp, 'Payment/Method.php')), patch.object(Enforcement, 'git_head_text', return_value=None), patch.object(RepoGate, 'is_issue_tracked', return_value=False):
				err = IssueCommentPreToolGate().check('write_file', {'Path': str(fp), 'Content': bad_php}, {'cwd': str(root)})
				self.assertIn('code3.', str(err or '').lower() + ' ' + ('code3.' if 'wrap' in str(err or '').lower() else ''))
				self.assertTrue('wrap' in str(err or '').lower() or 'block' in str(err or '').lower(), err)
			with patch.object(Enforcement, 'git_head_text', return_value=None), patch.object(RepoGate, 'is_issue_tracked', return_value=False):
				style_only = TurnAspectPolicy(grants={'gate.code_style': frozenset({'any', 'code_file'})}, policy_sha256='cs-1')
				errs_cs = StagedGates(root, ['Payment/Method.php'], use_index=False, policy=style_only).verify_per_file()
				self.assertTrue(any(('wrap' in e.lower() or 'block' in e.lower() for e in errs_cs)), errs_cs)
				ic_grant = TurnAspectPolicy(grants={'gate.issue_comment': frozenset({'any', 'code_file'})}, policy_sha256='ic-1')
				self.assertEqual([], StagedGates(root, ['Payment/Method.php'], use_index=False, policy=ic_grant).verify_per_file())
	# 2026-12-27 "Comment wrap and continuity": https://github.com/dmitry-ai/harness/issues/1059
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		chk = Code3BlockCommentContinuityCheck()
		js_xref = '// 2026-12-27 "Add": https://github.com/o/r/issues/9\n/**\n * @used-by foo\n */\nexport function f() {}\n'
		java_xref = '// 2026-12-27 "Add": https://github.com/o/r/issues/9\n/**\n * - @used-by foo\n */\nvoid f() {}\n'
		inline_doc = '/** @type {number} */ const x = 1;\n// next statement\nconst y = 2;\n'
		php_hd = "<?php\n$s = <<<EOT\n/**\n * 2017-01-01 Note.\n */\n# 2026-12-27 \"Fix\": https://github.com/o/r/issues/1\nEOT;\n"
		js_tpl = 'const s = `/**\n * 2017-01-01 Note.\n */\n// 2026-12-27 "Fix": https://github.com/o/r/issues/1\n`;\n'
		for rel, src in (('web/a.js', js_xref), ('src/A.java', java_xref), ('web/b.js', inline_doc), ('app/A.php', php_hd), ('web/c.js', js_tpl)):
			self.assertEqual((), chk.evaluate(StageAdapter.for_git_staged(rel, src, surface='code_file')[1]), rel)
	# 2026-12-27 "Comment wrap and continuity": https://github.com/dmitry-ai/harness/issues/1059
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		wchk, bchk = (Code3IssueCommentWrapCheck(), Code3BlockCommentContinuityCheck())
		py_tqs = 's = """\n/* unclosed glob\n# 2026-12-27 "Inside triple-quoted string over 100 chars must never trigger wrap check": https://github.com/o/r/issues/9\n"""\nx = "https://github.com/o/r/issues/9 " + "a" * 120\n'
		sh_glob = 'echo /*\nurl="2026-12-27 long non-comment shell line over 115 chars https://github.com/o/r/issues/9 aaaaaaaaaaaaaaaaaaaaaaaaaa"\n'
		ratchet = '# RATCHET-OK: long audited justification exceeding one hundred chars referencing https://github.com/o/r/issues/9 for test\nx = 1\n'
		see_tag = '<?php\n/**\n * @see https://github.com/o/r/issues/9 long reference exceeding one hundred body characters for explanation\n */\n'
		for rel, src in (('scripts/a.py', py_tqs), ('bin/a.sh', sh_glob), ('tests/1\u201320/9.py', ratchet), ('app/A.php', see_tag)):
			self.assertEqual((), wchk.evaluate(StageAdapter.for_git_staged(rel, src, surface='code_file')[1]), rel)
		long_py = '# 2026-12-27 "Long single-line comment exceeding 100 body chars for PRE_TOOL path normalization test": https://github.com/o/r/issues/9\nx = 1\n'
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			_, ctx_int = StageAdapter.for_pre_tool({'cwd': str(root), 'toolCall': {'name': 'write_file', 'args': {'Path': str(root / '\ua616/data/scratch/tmp.py')}}}, raw_text=long_py, surface='code_file', allow_disk_baseline=False)
			self.assertEqual((), wchk.evaluate(ctx_int))
			self.assertEqual((), bchk.evaluate(ctx_int))
			_, ctx_rel = StageAdapter.for_pre_tool({'cwd': str(root), 'toolCall': {'name': 'write_file', 'args': {'Path': str(root / 'scripts/a.py')}}}, raw_text=long_py, surface='code_file', allow_disk_baseline=False)
			viols = wchk.evaluate(ctx_rel)
			self.assertTrue(viols and '(scripts/a.py:1)' in viols[0].message, viols)
	# 2026-12-27 "Comment wrap and continuity": https://github.com/dmitry-ai/harness/issues/1059
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		bchk = Code3BlockCommentContinuityCheck()
		phtml_bad = "<p>Don't break</p>\n<?php\n/**\n * 2017-01-01 Note.\n */\n# 2026-12-27 \"Fix\": https://github.com/o/r/issues/1\necho $a;\n?>\n<?= $b ?>\n"
		viols = bchk.evaluate(StageAdapter.for_git_staged('view/a.phtml', phtml_bad, surface='code_file')[1])
		self.assertTrue(any(('after_docblock:' in v.fingerprint for v in viols)), viols)
		phtml_ok = "<p>Don't break</p>\n<?= $b ?>\n<?php\n/**\n * 2017-01-01 Note.\n * 2026-12-27 \"Fix\": https://github.com/o/r/issues/1\n */\necho $a;\n?>\n"
		self.assertEqual((), bchk.evaluate(StageAdapter.for_git_staged('view/a.phtml', phtml_ok, surface='code_file')[1]))
	# 2026-12-27
	# "Dispatch staged binary blobs to app GIT_STAGED aspects in StagedGates":
	# https://github.com/dmitry-ai/harness/issues/1131
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		seen: list[tuple[str, bytes | None, bytes | None]] = []
		spec = AspectSpec(id='app.bin_check', rule_ref='APP-1', stages=frozenset({Stage.GIT_STAGED}), allowed_surfaces=frozenset({'any', 'code_file'}), polarity=Polarity.DEFAULT_ENFORCED, waivable=True, ratchet_legacy=False, module_path='app.bin', class_name='BinCheck')
		fake_chk = type('BinCheck', (), {'evaluate': lambda _s, ctx: (seen.append((ctx.target.path, ctx.extra.get('raw_bytes'), ctx.extra.get('baseline_bytes'))) or (Violation(aspect_id='app.bin_check', rule_ref='APP-1', message=f'BIN:{ctx.target.path}'),))})()
		blobs = {':vendor/m/font.woff2': b'\x00\x01WOF2', 'HEAD:vendor/m/font.woff2': b'\x00\x01OLD', ':vendor/m/del.bin': None, 'HEAD:vendor/m/del.bin': b'\x00\x02'}
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			with patch.object(AppRegistry, 'active_app_ids_for_repo', return_value=('test_app',)), patch.object(AppRegistry, 'aspect_specs_for_apps', return_value=(spec,)), patch.object(AspectRegistry, 'load_check', return_value=fake_chk), patch.object(Enforcement, 'git_index_text', return_value=None), patch.object(GitBatchBlobReader, 'read_batch_bytes', return_value=blobs) as mb:
				viols = StagedGates(root, ['vendor/m/font.woff2', 'vendor/m/del.bin'], use_index=True, policy=TurnAspectPolicy()).verify_per_file()
				self.assertEqual(['BIN:vendor/m/font.woff2'], viols)
				self.assertEqual([('vendor/m/font.woff2', b'\x00\x01WOF2', b'\x00\x01OLD')], seen)
				self.assertEqual(1, mb.call_count)
				waived = TurnAspectPolicy(grants={'gate.app_aspects': frozenset({'any', 'code_file'})}, policy_sha256='wa-1')
				self.assertEqual([], StagedGates(root, ['vendor/m/font.woff2'], use_index=True, policy=waived).verify_per_file())
	# 2026-12-28
	# "Verify 106-column 1/2/3-line wrap cascade": https://github.com/dmitry-ai/harness/issues/1197
	# @used-by :mod:`unittest`
	def t11(self) -> None:
		chk = Code3IssueCommentWrapCheck()
		ok_1 = '# 2026-12-28 "Test": https://github.com/dmitry-ai/harness/issues/1193\nx = 1\n'
		ok_2 = '# 2026-12-28\n# "Extract git_init repo root from Git stdout": https://github.com/dmitry-ai/harness/issues/1193\nx = 1\n'
		bad_3_to_2 = '# 2026-12-28\n# "Extract git_init repo root from Git stdout":\n# https://github.com/dmitry-ai/harness/issues/1193\nx = 1\n'
		bad_2_to_1 = '# 2026-12-28\n# "Test": https://github.com/dmitry-ai/harness/issues/1193\nx = 1\n'
		bad_3_to_1 = '# 2026-12-28\n# "Test":\n# https://github.com/dmitry-ai/harness/issues/1193\nx = 1\n'
		bad_tab_2 = '\t\t\t\t# 2026-12-28\n\t\t\t\t# "Extract git_init repo root from Git stdout": https://github.com/dmitry-ai/harness/issues/1193\n\t\t\t\tx = 1\n'
		ok_tab_3 = '\t\t\t\t# 2026-12-28\n\t\t\t\t# "Extract git_init repo root from Git stdout":\n\t\t\t\t# https://github.com/dmitry-ai/harness/issues/1193\n\t\t\t\tx = 1\n'
		for src in (ok_1, ok_2, ok_tab_3):
			self.assertEqual((), chk.evaluate(StageAdapter.for_git_staged('scripts/a.py', src, surface='code_file')[1]), src)
		self.assertIn('2-line form', chk.evaluate(StageAdapter.for_git_staged('scripts/a.py', bad_3_to_2, surface='code_file')[1])[0].message)
		self.assertIn('1 line', chk.evaluate(StageAdapter.for_git_staged('scripts/a.py', bad_2_to_1, surface='code_file')[1])[0].message)
		self.assertIn('1 line', chk.evaluate(StageAdapter.for_git_staged('scripts/a.py', bad_3_to_1, surface='code_file')[1])[0].message)
		self.assertIn('3-line form', chk.evaluate(StageAdapter.for_git_staged('scripts/a.py', bad_tab_2, surface='code_file')[1])[0].message)
	# 2026-12-29 "Xref-removal no-comment": https://github.com/dmitry-ai/harness/issues/1211
	# @used-by :mod:`unittest`
	def t12(self) -> None:
		chk = Code3XrefRemovalNoCommentCheck()
		cases = (
			('Core/lib/reflection/text/check.php', '<?php\n/**\n * Note.\n * @used-by df_con()\n * @used-by Df\\Framework\\Log\\Record::__construct()\n */\nfunction df_class_exists() {}\n', '<?php\n/**\n * Note.\n * 2026-12-29\n * "Use native instanceof":\n * https://github.com/mage2pro/core/issues/500\n * @used-by df_con()\n */\nfunction df_class_exists() {}\n'),
			('scripts/a.py', '# @used-by :func:`a()`\n# @used-by :func:`b()`\ndef f():\n\treturn 1\n', '# 2026-12-29 "Fix": https://github.com/o/r/issues/1\n# @used-by :func:`a()`\ndef f():\n\treturn 1\n'),
			('web/a.js', '/**\n * @used-by {@link a}\n * @used-by {@link b}\n */\nexport function f() {}\n', '/**\n * 2026-12-29 "Fix": https://github.com/o/r/issues/1\n * @used-by {@link a}\n */\nexport function f() {}\n'),
			('src/A.java', 'class A {\n\t/**\n\t * - @used-by {@link B#x()}\n\t * - @used-by {@link C#y()}\n\t */\n\tvoid f() {}\n}\n', 'class A {\n\t/**\n\t * 2026-12-29 removed caller\n\t * - @used-by {@link B#x()}\n\t */\n\tvoid f() {}\n}\n'),
			('bin/a.sh', '# @used-by run.sh\necho hi\n', '# 2026-12-29\necho hi\n'),
			('db/a.sql', '-- @used-by job.sql\nSELECT 1;\n', '-- removed ref\nSELECT 1;\n'),
			('etc/a.xml', '<root>\n<!-- @used-by a.php -->\n<a/>\n</root>\n', '<root>\n<!-- 2026-12-29 https://github.com/o/r/issues/1 -->\n<a/>\n</root>\n'),
			('pkg/a.go', '// @used-by main.go\npackage p\n', '// 2026-12-29 https://github.com/o/r/issues/1\npackage p\n'),
			('src/a.rs', '/// @used-by main.rs\nfn f() {}\n', '/// removed\nfn f() {}\n'),
			('web/doc.js', '/**\n * @used-by {@link a}\n */\nexport function f() {}\n', '// 2026-12-29 "Fix": https://github.com/o/r/issues/1\nexport function f() {}\n'),
			('etc/b.xml', '<root>\n<!--\n@used-by a.php\n-->\n<a/>\n</root>\n', '<root>\n<!-- 2026-12-29 https://github.com/o/r/issues/1 -->\n<a/>\n</root>\n'),
		)
		for rel, base, cur in cases:
			viols = chk.evaluate(StageAdapter.for_git_staged(rel, cur, baseline_text=base, surface='code_file')[1])
			self.assertTrue(any(('code3.xref_removal_no_comment' == v.aspect_id for v in viols)), (rel, viols))
	# 2026-12-29 "Xref-removal no-comment": https://github.com/dmitry-ai/harness/issues/1211
	# @used-by :mod:`unittest`
	def t13(self) -> None:
		chk = Code3XrefRemovalNoCommentCheck()
		ok_cases = (
			('Core/check.php', '<?php\n/**\n * @used-by a()\n * @used-by b()\n */\nfunction f() {}\n', '<?php\n/**\n * @used-by a()\n */\nfunction f() {}\n'),
			('scripts/a.py', '# @used-by :func:`old()`\ndef f():\n\treturn 1\n', '# @used-by unused\ndef f():\n\treturn 1\n'),
			('scripts/b.py', '# @used-by :func:`old()`\ndef f():\n\treturn 1\n', '# @used-by :func:`new()`\ndef f():\n\treturn 1\n'),
			('web/a.ts', '/**\n * @used-by {@link old}\n */\nexport function f() {}\n', 'export function f() {}\n'),
			('Core/refmt.php', '<?php\n/** @used-by a() */\nfunction f() {}\n', '<?php\n/**\n * @used-by unused\n */\nfunction f() {}\n'),
			('etc/refmt.xml', '<root>\n<!-- @used-by a.php -->\n<a/>\n</root>\n', '<root>\n<!--\n@used-by b.php\n-->\n<a/>\n</root>\n'),
			('Core/doc.php', '<?php\n/**\n * @used-by a()\n */\nfunction f() {}\n', '<?php\n/**\n * 2026-12-29 Forensic proof.\n * @used-by a()\n */\nfunction f() {}\n'),
			('Core/exec.php', '<?php\n/**\n * @used-by a()\n */\nfunction f() {return 1;}\n', '<?php\n/**\n * 2026-12-29 "Fix": https://github.com/o/r/issues/1\n */\nfunction f() {return 2;}\n'),
			('scripts/new.py', None, '# 2026-12-29 "New": https://github.com/o/r/issues/1\ndef f():\n\treturn 1\n'),
		)
		for rel, base, cur in ok_cases:
			self.assertEqual((), chk.evaluate(StageAdapter.for_git_staged(rel, cur, baseline_text=base, surface='code_file')[1]), rel)
	# 2026-12-29 "Xref-removal no-comment": https://github.com/dmitry-ai/harness/issues/1211
	# @used-by :mod:`unittest`
	def t14(self) -> None:
		base_php = '<?php\n/**\n * @used-by a()\n * @used-by b()\n */\nfunction f() {}\n'
		bad_php = '<?php\n/**\n * 2026-12-29 "Fix": https://github.com/o/r/issues/1\n * @used-by a()\n */\nfunction f() {}\n'
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			fp = root / 'Core/check.php'
			fp.parent.mkdir(parents=True, exist_ok=True)
			fp.write_text(bad_php, encoding='utf-8')
			with patch('Df.Harness.Gate.IssueCommentScanner.IssueCommentScanner.resolve_target', return_value=(root, fp, 'Core/check.php')), patch.object(Enforcement, 'git_head_text', return_value=base_php), patch.object(RepoGate, 'is_issue_tracked', return_value=True):
				err = IssueCommentPreToolGate().check('write_file', {'Path': str(fp), 'Content': bad_php}, {'cwd': str(root)})
				self.assertIn('cross-reference', str(err or '').lower())
			with patch.object(Enforcement, 'git_head_text', return_value=base_php), patch.object(RepoGate, 'is_issue_tracked', return_value=True):
				cs_pol = TurnAspectPolicy(grants={'gate.code_style': frozenset({'any', 'code_file'})}, policy_sha256='cs-2')
				self.assertTrue(any(('cross-reference' in e.lower() for e in StagedGates(root, ['Core/check.php'], use_index=False, policy=cs_pol).verify_per_file())))
				ic_pol = TurnAspectPolicy(grants={'gate.issue_comment': frozenset({'any', 'code_file'})}, policy_sha256='ic-2')
				self.assertEqual([], StagedGates(root, ['Core/check.php'], use_index=False, policy=ic_pol).verify_per_file())
				ax_pol = TurnAspectPolicy(grants={'code3.xref_removal_no_comment': frozenset({'any', 'code_file'})}, policy_sha256='ax-1')
				self.assertEqual([], StagedGates(root, ['Core/check.php'], use_index=False, policy=ax_pol).verify_per_file())
	# 2026-12-29 "Xref-removal no-comment": https://github.com/dmitry-ai/harness/issues/1211
	# @used-by :mod:`unittest`
	def t15(self) -> None:
		go_raw = 'package p\nconst s = `/**\n * 2017-01-01 Note.\n */\n// 2026-12-29 "Very long raw string exceeding one hundred visual characters in Go backtick literal": https://github.com/o/r/issues/1\n`\n'
		rs_base = "/// @used-by main.rs\nfn f<'a>(s: &'a str) -> &'a str { s }\n"
		rs_bad = "/// 2026-12-29 removed\nfn f<'a>(s: &'a str) -> &'a str { s }\n"
		self.assertEqual((), Code3BlockCommentContinuityCheck().evaluate(StageAdapter.for_git_staged('pkg/a.go', go_raw, surface='code_file')[1]))
		self.assertEqual((), Code3IssueCommentWrapCheck().evaluate(StageAdapter.for_git_staged('pkg/a.go', go_raw, surface='code_file')[1]))
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			fp = root / 'src/a.rs'
			fp.parent.mkdir(parents=True, exist_ok=True)
			fp.write_text(rs_bad, encoding='utf-8')
			with patch('Df.Core.lib.git.df_git_root', return_value=root), patch.object(Enforcement, 'git_head_text', return_value=rs_base):
				err = IssueCommentPreToolGate().check('write_file', {'Path': str(fp), 'Content': rs_bad}, {'cwd': str(root)})
				self.assertIn('cross-reference', str(err or '').lower())
				errs_st = StagedGates(root, ['src/a.rs'], use_index=False, policy=TurnAspectPolicy()).verify_per_file()
				self.assertTrue(any(('cross-reference' in e.lower() for e in errs_st)), errs_st)
