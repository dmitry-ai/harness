# 2026-12-28 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
from Df.Apps.Magento.Aspect.ForeignVendorPatchCheck import ForeignVendorPatchCheck
from Df.Apps.Magento.Aspect.GitignoreHygieneSpecification import GitignoreHygieneSpecification
from Df.Apps.Magento.Aspect.MagentoCommentDiffSpecification import MagentoCommentDiffSpecification
from Df.Apps.Magento.Common.CleanCoreReferenceProvider import CleanCoreReferenceProvider
from Df.Apps.Magento.Common.MagentoProjectConfig import MagentoProjectConfig
from Df.Apps.Magento.Common.VendorPathClassifier import VendorPathClassifier
from Df.Apps.Magento.Deploy.PayloadProvenanceValidator import PayloadProvenanceValidator
from Df.Harness.Aspect.StageAdapter import StageAdapter
from Df.Harness.Deploy.PayloadWorkspace import PayloadWorkspace
from Df.Harness.Deploy.ProvenanceValidationOptions import ProvenanceValidationOptions
import atexit
import json
import tempfile
import unittest
# 2026-12-28
# "Permit verified Magento clean-core restoration across boundary guards":
# https://github.com/dmitry-ai/harness/issues/1147
class T125(unittest.TestCase):
	_FX: tuple[Path, Path, Path, MagentoProjectConfig] | None = None
	_td: tempfile.TemporaryDirectory[str] | None = None
	# 2026-12-28
	# "Permit verified Magento clean-core restoration across boundary guards":
	# https://github.com/dmitry-ai/harness/issues/1147
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		proj, store, m2v, cfg = self._fixtures()
		self._write_clean(store, m2v, 'app/bootstrap.php', b"<?php\nreturn 1;\n")
		self._write_clean(store, m2v, 'pub/errors/processor.php', b"<?php\nclass P {}\n")
		self._write_clean(store, m2v, 'pub/errors/local.xml', b'<config/>\n')
		self._write_clean(store, m2v, 'README.md', b'# Magento\n')
		clf = VendorPathClassifier.for_store(cfg, store, project_root=proj, local_versions_root=m2v)
		self.assertEqual(VendorPathClassifier.CLEAN_CORE_RESTORE, clf.classify('app/bootstrap.php', candidate_text='<?php\r\nreturn 1;\r\n')['classification'])
		self.assertEqual(VendorPathClassifier.CORE_OR_VENDOR_MODIFICATION, clf.classify('app/bootstrap.php', candidate_text='<?php\nreturn 2;\n')['classification'])
		self.assertEqual(VendorPathClassifier.CLEAN_CORE_RESTORE, clf.classify('pub/errors/processor.php', candidate_text='<?php\nclass P {}\n')['classification'])
		self.assertEqual(VendorPathClassifier.STORE_CUSTOM, clf.classify('pub/errors/local.xml', candidate_text='<config/>\n')['classification'])
		self.assertFalse(GitignoreHygieneSpecification.is_governed_path('pub/errors/local.xml', VendorPathClassifier.STORE_CUSTOM))
		self.assertTrue(GitignoreHygieneSpecification.is_governed_path('pub/errors/processor.php', VendorPathClassifier.STORE_CUSTOM))
		self.assertEqual(VendorPathClassifier.STORE_CUSTOM, clf.classify('README.md', candidate_text='# Magento\n')['classification'])
	# 2026-12-28
	# "Permit verified Magento clean-core restoration across boundary guards":
	# https://github.com/dmitry-ai/harness/issues/1147
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		proj, store, m2v, cfg = self._fixtures()
		bin_b, bad_utf8 = (b'\x89PNG\r\n\x1a\n\x00\x01', b'\xff\xfe\xfd')
		self._write_clean(store, m2v, 'vendor/magento/mod/a.png', bin_b)
		self._write_clean(store, m2v, 'vendor/magento/mod/b.dat', bad_utf8)
		clf = VendorPathClassifier.for_store(cfg, store, project_root=proj, local_versions_root=m2v)
		self.assertEqual(VendorPathClassifier.CLEAN_CORE_RESTORE, clf.classify_bytes('vendor/magento/mod/a.png', bin_b)['classification'])
		self.assertEqual(VendorPathClassifier.CORE_OR_VENDOR_MODIFICATION, clf.classify_bytes('vendor/magento/mod/a.png', bin_b + b'x')['classification'])
		self.assertEqual(VendorPathClassifier.CORE_OR_VENDOR_MODIFICATION, clf.classify('vendor/magento/mod/b.dat', candidate_text='\ufffd\ufffd\ufffd')['classification'])
		self.assertEqual(VendorPathClassifier.CLEAN_CORE_RESTORE, clf.classify_bytes('vendor/magento/mod/b.dat', bad_utf8)['classification'])
	# 2026-12-28
	# "Permit verified Magento clean-core restoration across boundary guards":
	# https://github.com/dmitry-ai/harness/issues/1147
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		proj, store, m2v, cfg = self._mk_store('t3')
		c1 = VendorPathClassifier.for_store(cfg, store, project_root=proj, local_versions_root=m2v)
		c2 = VendorPathClassifier.for_store(cfg, store, project_root=proj, local_versions_root=m2v)
		self.assertIs(c1._VendorPathClassifier__ref, c2._VendorPathClassifier__ref)
		with patch.object(CleanCoreReferenceProvider, 'for_project', side_effect=AssertionError('eager')) as mock_ref:
			_, ctx = StageAdapter.for_pre_tool({'cwd': str(store), 'toolCall': {'name': 'write_file', 'args': {'Path': str(store / 'app/code/Custom/Mod/A.php')}}}, raw_text='<?php\n', surface='code_file')
			self.assertEqual((), ForeignVendorPatchCheck().evaluate(ctx))
			self.assertFalse(mock_ref.called)
	# 2026-12-28
	# "Permit verified Magento clean-core restoration across boundary guards":
	# https://github.com/dmitry-ai/harness/issues/1147
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		proj, store, m2v, _ = self._fixtures()
		self._write_clean(store, m2v, 'app/bootstrap.php', b"<?php\nreturn 1;\n")
		self._write_clean(store, m2v, 'vendor/magento/mod/empty.php', b'')
		chk = ForeignVendorPatchCheck()
		_, ok_ctx = StageAdapter.for_pre_tool({'cwd': str(store), 'toolCall': {'name': 'write_file', 'args': {'Path': str(store / 'app/bootstrap.php')}}}, raw_text='<?php\nreturn 1;\n', surface='code_file')
		_, bad_ctx = StageAdapter.for_pre_tool({'cwd': str(store), 'toolCall': {'name': 'write_file', 'args': {'Path': str(store / 'app/bootstrap.php')}}}, raw_text='<?php\nreturn 9;\n', surface='code_file')
		self.assertEqual((), chk.evaluate(ok_ctx))
		self.assertEqual(1, len(chk.evaluate(bad_ctx)))
		_, rm_ok = StageAdapter.for_pre_tool({'cwd': str(store), 'toolCall': {'name': 'run_command', 'args': {'CommandLine': 'git rm --cached vendor/magento/mod/A.php'}}}, raw_text='', surface='shell_command')
		_, rm_bad = StageAdapter.for_pre_tool({'cwd': str(store), 'toolCall': {'name': 'run_command', 'args': {'CommandLine': 'git rm --cached --no-cached vendor/magento/mod/A.php'}}}, raw_text='', surface='shell_command')
		_, rm_zero = StageAdapter.for_pre_tool({'cwd': str(store), 'toolCall': {'name': 'run_command', 'args': {'CommandLine': 'rm vendor/magento/mod/empty.php'}}}, raw_text='', surface='shell_command')
		self.assertEqual((), chk.evaluate(rm_ok))
		self.assertEqual(1, len(chk.evaluate(rm_bad)))
		self.assertEqual(1, len(chk.evaluate(rm_zero)))
	# 2026-12-28
	# "Permit verified Magento clean-core restoration across boundary guards":
	# https://github.com/dmitry-ai/harness/issues/1147
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		proj, store, m2v, _ = self._fixtures()
		pdf_b = b'%PDF-1.4\n1 0 obj\n'
		self._write_clean(store, m2v, 'vendor/magento/mod/doc.pdf', pdf_b)
		chk = ForeignVendorPatchCheck()
		_, ctx_ok = StageAdapter.for_git_staged('vendor/magento/mod/doc.pdf', '', repo_root=str(store), surface='code_file')
		ctx_ok.extra['raw_bytes'] = pdf_b
		_, ctx_bad = StageAdapter.for_git_staged('vendor/magento/mod/doc.pdf', '', repo_root=str(store), surface='code_file')
		ctx_bad.extra['raw_bytes'] = pdf_b + b'evil'
		self.assertEqual((), chk.evaluate(ctx_ok))
		self.assertEqual(1, len(chk.evaluate(ctx_bad)))
	# 2026-12-28
	# "Permit verified Magento clean-core restoration across boundary guards":
	# https://github.com/dmitry-ai/harness/issues/1147
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		proj, store, m2v, cfg = self._fixtures()
		clean_b = b"<?php\nclass Clean {}\n"
		self._write_clean(store, m2v, 'vendor/magento/mod/Clean.php', clean_b)
		self._write_clean(store, m2v, 'README.md', b'# M2\n')
		self._write_clean(store, m2v, '.htaccess', b'RewriteEngine on\n')
		pay = self._tmp('t6-pay')
		f_clean, f_rm, f_ht = (pay / 'Clean.php', pay / 'README.md', pay / '.htaccess')
		f_clean.write_bytes(clean_b)
		f_rm.write_bytes(b'# M2\n')
		f_ht.write_bytes(b'RewriteEngine on\n')
		val = PayloadProvenanceValidator(store, cfg, project_root=proj, git_blob_fn=lambda _r, _p: None)
		ws_ok = PayloadWorkspace(proj, pay, {'vendor/magento/mod/Clean.php': f_clean}, ())
		self.assertEqual([], val.validate_safety(ws_ok, ProvenanceValidationOptions(target_kind='remote')))
		self.assertTrue(val.validate_workspace(ws_ok)['valid'])
		self.assertFalse(val.validate_workspace(PayloadWorkspace(proj, pay, {'README.md': f_rm}, ()))['valid'])
		self.assertTrue(any(('ENV_SENSITIVE_FILE_BLOCKED' in e for e in val.validate_safety(PayloadWorkspace(proj, pay, {'.htaccess': f_ht}, ()), ProvenanceValidationOptions(target_kind='remote')))))
	# 2026-12-28
	# "Permit verified Magento clean-core restoration across boundary guards":
	# https://github.com/dmitry-ai/harness/issues/1147
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		base_xml = '<?xml version="1.0"?>\n<config>\n\t<item a="1"/>\n</config>\n'
		cmt_xml = '<?xml version="1.0"?>\n<config>\n\t<!-- 2026-12-28 note -->\n\t<item a="1"/>\n</config>\n'
		self.assertTrue(MagentoCommentDiffSpecification.is_comment_only('app/etc/di.xml', base_xml, cmt_xml))
		bad_cases = (
			('a.xml', '<r><![CDATA[x]]></r>\n', '<r><![CDATA[<!-- c -->x]]></r>\n'),
			('a.xml', '<r a="x"/>\n', '<r a="<!-- c -->x"/>\n'),
			('a.xml', '<!DOCTYPE r [<!ELEMENT r EMPTY>]><r/>\n', '<!DOCTYPE r [<!-- c --><!ELEMENT r EMPTY>]><r/>\n'),
			('a.xml', '<r/>\n', '<r/><!-- broken -- -->\n'),
			('a.xml', '<r>\n\t<a/>\n</r>\n', '<r>\n  <a/>\n</r>\n'),
			('a.xml', '<arg>foo bar</arg>\n', '<arg>foo<!-- c -->bar</arg>\n'),
			('a.xml', '<arg>hello\nworld</arg>\n', '<arg>hello <!-- c -->\nworld</arg>\n'),
			('a.xml', '<arg>hello\nworld</arg>\n', '<arg>hello\n<!-- c -->\nworld</arg>\n'),
			('di.xml', '<arg>\n</arg>\n', '<arg>   <!-- c -->\n</arg>\n'),
			('di.xml', '<arg>\n</arg>\n', '<arg>\n<!-- c -->\n</arg>\n'),
			('di.xml', '<expr>a >\n<x/></expr>\n', '<expr>a >   <!-- c -->\n<x/></expr>\n'),
		)
		for rel, b, r in bad_cases:
			self.assertFalse(MagentoCommentDiffSpecification.is_comment_only(rel, b, r), (rel, r))
	# 2026-12-28
	# "Permit verified Magento clean-core restoration across boundary guards":
	# https://github.com/dmitry-ai/harness/issues/1147
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		self.assertTrue(MagentoCommentDiffSpecification.is_comment_only('a.html', '<div>ok</div>\n', '<!-- 2026-12-28 ok -->\n<div>ok</div>\n'))
		bad_html = (
			'<!--><script>alert(1)</script><!-- --><div>ok</div>\n',
			'<!---><script>alert(1)</script><!-- --><div>ok</div>\n',
			'<!-- x --!><script>alert(1)</script><!-- --><div>ok</div>\n',
			'<!-- ko if: x --><div>ok</div><!-- /ko -->\n',
			'<!--[if IE]><div>ok</div><![endif]-->\n',
			'<!-- unclosed <div>ok</div>\n',
		)
		for cand in bad_html:
			self.assertFalse(MagentoCommentDiffSpecification.is_comment_only('a.html', '<div>ok</div>\n', cand), cand)
		for tag in ('script', 'style', 'textarea', 'noscript', 'title'):
			self.assertFalse(MagentoCommentDiffSpecification.is_comment_only('a.html', f'<{tag}>x</{tag}>\n', f'<{tag}><!-- c -->x</{tag}>\n'), tag)
			self.assertFalse(MagentoCommentDiffSpecification.is_comment_only('a.html', f'<{tag}/>x</{tag}>\n', f'<{tag}/><!-- c -->x</{tag}>\n'), tag)
		self.assertFalse(MagentoCommentDiffSpecification.is_comment_only('a.html', '<p>foo bar</p>\n', '<p>foo<!-- c -->bar</p>\n'))
		self.assertFalse(MagentoCommentDiffSpecification.is_comment_only('a.html', '<script><!-- <script></script> -->\nx</script>\n', '<script><!-- <script></script> -->\n<!-- evil -->x</script>\n'))
	# 2026-12-28
	# "Permit verified Magento clean-core restoration across boundary guards":
	# https://github.com/dmitry-ai/harness/issues/1147
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		self.assertTrue(MagentoCommentDiffSpecification.is_comment_only('a.php', '<?php\n$x', '<?php\n// note\n$x', php_runner=self._fake_php))
		self.assertFalse(MagentoCommentDiffSpecification.is_comment_only('a.php', '<?php\n$x', '<?php\n// note\n$x', php_runner=lambda _p: None))
		doc_runner = lambda _p: [[('T_OPEN_TAG', 0, 6), ('T_VARIABLE', 6, 2)], [('T_OPEN_TAG', 0, 6), ('T_DOC_COMMENT', 6, 10), ('T_VARIABLE', 16, 2)]]
		self.assertFalse(MagentoCommentDiffSpecification.is_comment_only('a.php', '<?php\n$x', '<?php\n/** doc */$x', php_runner=doc_runner))
		fake_proc = type('P', (), {'returncode': 0, 'stdout': json.dumps(self._fake_php(('<?php\n$x', '<?php\n// note\n$x'))).encode('utf-8')})()
		with patch('Df.Apps.Magento.Aspect.MagentoCommentDiffSpecification.subprocess.run', return_value=fake_proc):
			self.assertTrue(MagentoCommentDiffSpecification.is_comment_only('a.php', '<?php\n$x', '<?php\n// note\n$x'))
	# 2026-12-28
	# "Permit verified Magento clean-core restoration across boundary guards":
	# https://github.com/dmitry-ai/harness/issues/1147
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		b_str, r_str = ('<div>ok</div>\n', '<?php // c ?>\n<div>ok</div>\n')
		phtml_ok = lambda _p: [[('T_INLINE_HTML', 0, len(b_str.encode()))], [('T_OPEN_TAG', 0, 6), ('T_COMMENT', 6, 5), ('T_CLOSE_TAG', 11, 3), ('T_INLINE_HTML', 14, len(b_str.encode()))]]
		self.assertTrue(MagentoCommentDiffSpecification.is_comment_only('a.phtml', b_str, r_str, php_runner=phtml_ok))
		bare_cand = '<? /* > <script>alert(1)</script> */ ?><div>ok</div>\n'
		bare_run = lambda _p: [[('T_INLINE_HTML', 0, len(b_str.encode()))], [('T_INLINE_HTML', 0, len(bare_cand.encode()))]]
		self.assertFalse(MagentoCommentDiffSpecification.is_comment_only('a.phtml', b_str, bare_cand, php_runner=bare_run))
		tag_b, tag_r = ('<div <?= $a ?>>ok</div>\n', '<div <?= $a ?>><!-- c -->ok</div>\n')
		tag_run = lambda _p: [[('T_INLINE_HTML', 0, 5), ('T_OPEN_TAG_WITH_ECHO', 5, 3), ('T_VARIABLE', 9, 2), ('T_CLOSE_TAG', 12, 2), ('T_INLINE_HTML', 14, 10)], [('T_INLINE_HTML', 0, 5), ('T_OPEN_TAG_WITH_ECHO', 5, 3), ('T_VARIABLE', 9, 2), ('T_CLOSE_TAG', 12, 2), ('T_INLINE_HTML', 14, 20)]]
		self.assertFalse(MagentoCommentDiffSpecification.is_comment_only('a.phtml', tag_b, tag_r, php_runner=tag_run))
	# 2026-12-28
	# "Permit verified Magento clean-core restoration across boundary guards":
	# https://github.com/dmitry-ai/harness/issues/1147
	# @used-by :mod:`unittest`
	def t11(self) -> None:
		self.assertTrue(MagentoCommentDiffSpecification.is_comment_only('a.yml', 'a: 1\nb: 2\n', 'a: 1\n# 2026-12-28 ok\nb: 2\n'))
		self.assertTrue(MagentoCommentDiffSpecification.is_comment_only('.htaccess', 'RewriteEngine on\n', '# 2026-12-28 ok\nRewriteEngine on\n'))
		self.assertTrue(MagentoCommentDiffSpecification.is_comment_only('pub/.user.ini', 'a = 1\n', '; 2026-12-28 ok\na = 1\n'))
		bad = (
			('a.yml', '|\nhello\n', '|\n# EVIL\nhello\n'),
			('a.yml', 'a: |\n  hello\n', 'a: |\n  # EVIL\n  hello\n'),
			('a.yml', 'msg: hello\n  world\n', 'msg: hello\n# split\n  world\n'),
			('a.yml', 'a: "x\ny"\n', 'a: "x\n# inquote\ny"\n'),
			('.htaccess', 'Header set X \\\n  "val"\n', 'Header set X \\\n# cont\n  "val"\n'),
			('pub/.user.ini', 'a = "line1\nline2"\n', 'a = "line1\n; inquote\nline2"\n'),
			('a.yml', 'a: 1\n', '  a: 1\n'),
		)
		for rel, b, r in bad:
			self.assertFalse(MagentoCommentDiffSpecification.is_comment_only(rel, b, r), (rel, r))
	# 2026-12-28
	# "Permit verified Magento clean-core restoration across boundary guards":
	# https://github.com/dmitry-ai/harness/issues/1147
	# @used-by :mod:`unittest`
	def t12(self) -> None:
		self.assertFalse(MagentoCommentDiffSpecification.is_comment_only('bin/tool', 'echo ok\n', '#!/usr/bin/env python3\necho ok\n'))
		self.assertTrue(MagentoCommentDiffSpecification.is_comment_only('a.js', 'var x = 1;\n', '// 2026-12-28 note\nvar x = 1;\n'))
		self.assertFalse(MagentoCommentDiffSpecification.is_comment_only('a.js', 'var x = 1;\n', 'var x = 2;\n'))
	# 2026-12-28
	# "Permit verified Magento clean-core restoration across boundary guards":
	# https://github.com/dmitry-ai/harness/issues/1147
	# @used-by :mod:`unittest`
	def t13(self) -> None:
		proj, store, m2v, _ = self._mk_store('t13')
		(store / '.gitignore').write_text('*\n!/vendor/magento/mod/a.xml\n', encoding='utf-8')
		base = '<config><a/></config>\n'
		self._write_clean(store, m2v, 'vendor/magento/mod/a.xml', base.encode('utf-8'))
		chk = ForeignVendorPatchCheck()
		_, ok_ctx = StageAdapter.for_pre_tool({'cwd': str(store), 'toolCall': {'name': 'write_file', 'args': {'Path': str(store / 'vendor/magento/mod/a.xml')}}}, raw_text='<!-- 2026-12-28 note -->\n' + base, baseline_text=base, surface='code_file')
		_, bad_ctx = StageAdapter.for_pre_tool({'cwd': str(store), 'toolCall': {'name': 'write_file', 'args': {'Path': str(store / 'vendor/magento/mod/a.xml')}}}, raw_text='<config><b/></config>\n', baseline_text=base, surface='code_file')
		self.assertEqual((), chk.evaluate(ok_ctx))
		self.assertEqual(1, len(chk.evaluate(bad_ctx)))
	# 2026-12-28
	# "Permit verified Magento clean-core restoration across boundary guards":
	# https://github.com/dmitry-ai/harness/issues/1147
	# @used-by :mod:`unittest`
	def t14(self) -> None:
		inc_run = lambda _p: [[('T_OPEN_TAG', 0, 6), ('T_INC', 6, 2), ('T_VARIABLE', 8, 2)], [('T_OPEN_TAG', 0, 6), ('+', 6, 1), ('T_COMMENT', 7, 7), ('+', 14, 1), ('T_VARIABLE', 15, 2)]]
		self.assertFalse(MagentoCommentDiffSpecification.is_comment_only('a.php', '<?php\n++$x', '<?php\n+/* c */+$x', php_runner=inc_run))
		self.assertFalse(MagentoCommentDiffSpecification.is_comment_only('bin/magento', '#!/usr/bin/env php\n<?php\n++$x', '#!/usr/bin/env php\n<?php\n+/* c */+$x', php_runner=inc_run))
		dec_b, dec_r = ('<?php\ndeclare(strict_types=1);', '<?php // c ?>\n<?php\ndeclare(strict_types=1);')
		dec_run = lambda _p: [[('T_OPEN_TAG', 0, 6), ('T_DECLARE', 6, 7)], [('T_OPEN_TAG', 0, 6), ('T_COMMENT', 6, 5), ('T_CLOSE_TAG', 11, 3), ('T_OPEN_TAG', 14, 6), ('T_DECLARE', 20, 7)]]
		self.assertFalse(MagentoCommentDiffSpecification.is_comment_only('a.php', dec_b, dec_r, php_runner=dec_run))
		js_b, js_r = ('const a = 1\nconst b = 2', 'const a = 1<?php // c ?>\nconst b = 2')
		js_run = lambda _p: [[('T_INLINE_HTML', 0, len(js_b))], [('T_INLINE_HTML', 0, 11), ('T_OPEN_TAG', 11, 6), ('T_COMMENT', 17, 5), ('T_CLOSE_TAG', 22, 3), ('T_INLINE_HTML', 25, 11)]]
		self.assertFalse(MagentoCommentDiffSpecification.is_comment_only('a.phtml', js_b, js_r, php_runner=js_run))
		p_b, p_r = ('<p>foo bar</p>', '<p>foo<?php // c ?>bar</p>')
		p_run = lambda _p: [[('T_INLINE_HTML', 0, len(p_b))], [('T_INLINE_HTML', 0, 6), ('T_OPEN_TAG', 6, 6), ('T_COMMENT', 12, 5), ('T_CLOSE_TAG', 17, 2), ('T_INLINE_HTML', 19, 7)]]
		self.assertFalse(MagentoCommentDiffSpecification.is_comment_only('a.phtml', p_b, p_r, php_runner=p_run))
		pre_b, pre_r = ('<?php\ndeclare(strict_types=1);', '<!-- e --><?php\ndeclare(strict_types=1);')
		pre_run = lambda _p: [[('T_OPEN_TAG', 0, 6), ('T_DECLARE', 6, 7)], [('T_INLINE_HTML', 0, 10), ('T_OPEN_TAG', 10, 6), ('T_DECLARE', 16, 7)]]
		self.assertFalse(MagentoCommentDiffSpecification.is_comment_only('app/bootstrap.php', pre_b, pre_r, php_runner=pre_run))
		self.assertFalse(MagentoCommentDiffSpecification.is_comment_only('a.phtml', pre_b, pre_r, php_runner=pre_run))
		pt_b, pt_r = ('<sc<?= "r" ?>>x</script>', '<sc<?= "r" ?>><!-- e -->x</script>')
		pt_run = lambda _p: [[('T_INLINE_HTML', 0, 3), ('T_OPEN_TAG_WITH_ECHO', 3, 3), ('T_CONSTANT_ENCAPSED_STRING', 7, 3), ('T_CLOSE_TAG', 11, 2), ('T_INLINE_HTML', 13, 11)], [('T_INLINE_HTML', 0, 3), ('T_OPEN_TAG_WITH_ECHO', 3, 3), ('T_CONSTANT_ENCAPSED_STRING', 7, 3), ('T_CLOSE_TAG', 11, 2), ('T_INLINE_HTML', 13, 21)]]
		self.assertFalse(MagentoCommentDiffSpecification.is_comment_only('a.phtml', pt_b, pt_r, php_runner=pt_run))
	# 2026-12-28
	# "Permit verified Magento clean-core restoration across boundary guards":
	# https://github.com/dmitry-ai/harness/issues/1147
	# @used-by :mod:`unittest`
	def t15(self) -> None:
		self.assertFalse(MagentoCommentDiffSpecification.is_comment_only('.htaccess', 'Require all denied\n', '# 2026-12-28 note \\\nRequire all denied\n'))
		self.assertTrue(MagentoCommentDiffSpecification.is_comment_only('a.yml', "a: don't\nb: 1\n", "a: don't\n# 2026-12-28 ok\nb: 1\n"))
		self.assertFalse(MagentoCommentDiffSpecification.is_comment_only('a.yml', "a: don't\nb: | # isn't\n  hello\nc: 1\n", "a: don't\nb: | # isn't\n  # EVIL\n  hello\nc: 1\n"))
		self.assertFalse(MagentoCommentDiffSpecification.is_comment_only('pub/.user.ini', "x = don't\ny = \"l1\nz = isn't\nl2\"\n", "x = don't\ny = \"l1\nz = isn't\n; EVIL\nl2\"\n"))
		self.assertFalse(MagentoCommentDiffSpecification.is_comment_only('a.yml', 'note: hello\n  ...world\n', 'note: hello\n# c\n  ...world\n'))
		self.assertFalse(MagentoCommentDiffSpecification.is_comment_only('a.yml', 'note: hello\n  }world\n', 'note: hello\n# c\n  }world\n'))
		attr_b, attr_r = ('<div class="<?= $c ?>">\n<p>ok</p>\n</div>\n', '<div class="<?= $c ?>">\n<!-- 2026-12-28 ok -->\n<p>ok</p>\n</div>\n')
		attr_run = lambda _p: [[('T_INLINE_HTML', 0, 12), ('T_OPEN_TAG_WITH_ECHO', 12, 3), ('T_VARIABLE', 16, 2), ('T_CLOSE_TAG', 19, 2), ('T_INLINE_HTML', 21, 20)], [('T_INLINE_HTML', 0, 12), ('T_OPEN_TAG_WITH_ECHO', 12, 3), ('T_VARIABLE', 16, 2), ('T_CLOSE_TAG', 19, 2), ('T_INLINE_HTML', 21, 43)]]
		self.assertTrue(MagentoCommentDiffSpecification.is_comment_only('a.phtml', attr_b, attr_r, php_runner=attr_run))
		scr_b, scr_r = ('<?php echo "<script>"; ?>\nvar y = 1;\n', '<?php echo "<script>"; ?>\n<!-- c -->var y = 1;\n')
		scr_run = lambda _p: [[('T_OPEN_TAG', 0, 6), ('T_ECHO', 6, 4), ('T_CONSTANT_ENCAPSED_STRING', 11, 10), (';', 21, 1), ('T_CLOSE_TAG', 23, 3), ('T_INLINE_HTML', 26, 11)], [('T_OPEN_TAG', 0, 6), ('T_ECHO', 6, 4), ('T_CONSTANT_ENCAPSED_STRING', 11, 10), (';', 21, 1), ('T_CLOSE_TAG', 23, 3), ('T_INLINE_HTML', 26, 21)]]
		self.assertFalse(MagentoCommentDiffSpecification.is_comment_only('a.phtml', scr_b, scr_r, php_runner=scr_run))
		self.assertFalse(MagentoCommentDiffSpecification.is_comment_only('.htaccess', '# disabled \\\nDeny from all\n', '# disabled \\\n# 2026-12-28 note\nDeny from all\n'))
		unq_b, unq_r = ('<div id = <?= $x ?>>ok</div>\n', '<div id = <?= $x ?>><!-- c -->ok</div>\n')
		unq_run = lambda _p: [[('T_INLINE_HTML', 0, 10), ('T_OPEN_TAG_WITH_ECHO', 10, 3), ('T_VARIABLE', 14, 2), ('T_CLOSE_TAG', 17, 2), ('T_INLINE_HTML', 19, 10)], [('T_INLINE_HTML', 0, 10), ('T_OPEN_TAG_WITH_ECHO', 10, 3), ('T_VARIABLE', 14, 2), ('T_CLOSE_TAG', 17, 2), ('T_INLINE_HTML', 19, 20)]]
		self.assertFalse(MagentoCommentDiffSpecification.is_comment_only('a.phtml', unq_b, unq_r, php_runner=unq_run))
	# 2026-12-28
	# "Permit verified Magento clean-core restoration across boundary guards":
	# https://github.com/dmitry-ai/harness/issues/1147
	# @used-by :mod:`unittest`
	def t16(self) -> None:
		bad_f6 = (
			('a.yml', 'a: !!str "hello\nb: world"\n', 'a: !!str "hello\n# EVIL\nb: world"\n'),
			('a.yml', 'a: &anc "hello\nb: world"\n', 'a: &anc "hello\n# EVIL\nb: world"\n'),
			('a.yml', 'note:\n  see item,\n  and more\n', 'note:\n  see item,\n# split\n  and more\n'),
			('a.yml', 'note:\n  what?\n  yes\n', 'note:\n  what?\n# split\n  yes\n'),
			('a.yml', 'a: |+\n  line1\n\n', 'a: |+\n  line1\n# cut\n\n'),
			('pub/.user.ini', 'a = FOO "line1\nline2"\n', 'a = FOO "line1\n; EVIL\nline2"\n'),
		)
		for rel, b, r in bad_f6:
			self.assertFalse(MagentoCommentDiffSpecification.is_comment_only(rel, b, r), (rel, r))
		ph_b, ph_r = ('<?php\n$x = 1;\n?>\n<div>ok</div>\n', '<?php\n$x = 1;\n?>\n<!-- 2026-12-28 note -->\n<div>ok</div>\n')
		ph_run = lambda _p: [[('T_OPEN_TAG', 0, 6), ('T_VARIABLE', 6, 2), ('=', 9, 1), ('T_LNUMBER', 11, 1), (';', 12, 1), ('T_CLOSE_TAG', 14, 3), ('T_INLINE_HTML', 17, 14)], [('T_OPEN_TAG', 0, 6), ('T_VARIABLE', 6, 2), ('=', 9, 1), ('T_LNUMBER', 11, 1), (';', 12, 1), ('T_CLOSE_TAG', 14, 3), ('T_INLINE_HTML', 17, 41)]]
		self.assertTrue(MagentoCommentDiffSpecification.is_comment_only('a.phtml', ph_b, ph_r, php_runner=ph_run))
	# 2026-12-29
	# "Permit verified Magento clean-core restoration across boundary guards":
	# https://github.com/dmitry-ai/harness/issues/1147
	# @used-by :mod:`unittest`
	def t17(self) -> None:
		bad = (
			('a.yml', '{"a":"hello\nb: 1"}\n', '{"a":"hello\n# EVIL\nb: 1"}\n'),
			('a.yml', "{'a':'hello\nb: 1'}\n", "{'a':'hello\n# EVIL\nb: 1'}\n"),
			('a.yml', 'note: hello\n  ]\n', 'note: hello\n# EVIL\n  ]\n'),
			('a.yml', 'note: hello\n  } # still plain\n', 'note: hello\n# EVIL\n  } # still plain\n'),
			('a.yml', 'a: |\n  line1\n   \n', 'a: |\n  line1\n# EVIL\n   \n'),
			('a.yml', 'a: |\n  line1\n  \t\n', 'a: |\n  line1\n# EVIL\n  \t\n'),
			('pub/.user.ini', 'a = "hello \\"line1\nline2"\n', 'a = "hello \\"line1\n; EVIL\nline2"\n'),
		)
		for rel, b, r in bad:
			self.assertFalse(MagentoCommentDiffSpecification.is_comment_only(rel, b, r), (rel, r))
		u1_b, u1_r = ('<div a=x" <?= $x ?> b="y" c="z">ok</div>', '<div a=x" <?= $x ?> b="y" c="z"><!-- EVIL -->ok</div>')
		u1_run = lambda _p: [[('T_INLINE_HTML', 0, 10), ('T_OPEN_TAG_WITH_ECHO', 10, 3), ('T_VARIABLE', 14, 2), ('T_CLOSE_TAG', 17, 2), ('T_INLINE_HTML', 19, 21)], [('T_INLINE_HTML', 0, 10), ('T_OPEN_TAG_WITH_ECHO', 10, 3), ('T_VARIABLE', 14, 2), ('T_CLOSE_TAG', 17, 2), ('T_INLINE_HTML', 19, 34)]]
		self.assertFalse(MagentoCommentDiffSpecification.is_comment_only('a.phtml', u1_b, u1_r, php_runner=u1_run))
		u2_b, u2_r = ('<div a=x"<?= $x ?>"y>ok</div>', '<div a=x"<?= $x ?>"y><!-- EVIL -->ok</div>')
		u2_run = lambda _p: [[('T_INLINE_HTML', 0, 9), ('T_OPEN_TAG_WITH_ECHO', 9, 3), ('T_VARIABLE', 13, 2), ('T_CLOSE_TAG', 16, 2), ('T_INLINE_HTML', 18, 11)], [('T_INLINE_HTML', 0, 9), ('T_OPEN_TAG_WITH_ECHO', 9, 3), ('T_VARIABLE', 13, 2), ('T_CLOSE_TAG', 16, 2), ('T_INLINE_HTML', 18, 24)]]
		self.assertFalse(MagentoCommentDiffSpecification.is_comment_only('a.phtml', u2_b, u2_r, php_runner=u2_run))
		self.assertTrue(MagentoCommentDiffSpecification.is_comment_only('a.html', '<div>\n<input type="text">\n</div>\n', '<div>\n<input type="text">\n<!-- 2026-12-29 ok -->\n</div>\n'))
		self.assertTrue(MagentoCommentDiffSpecification.is_comment_only('a.html', '<div>\n<input type="text">\n</div>\n', '<div>\n<!-- 2026-12-29 ok -->\n<input type="text">\n</div>\n'))
		self.assertTrue(MagentoCommentDiffSpecification.is_comment_only('a.html', '<div>\n<input type="text"/>\n</div>\n', '<div>\n<!-- 2026-12-29 ok -->\n<input type="text"/>\n</div>\n'))
		for rel, b, r in (
			('a.yml', '--- "hello\nb: 1"\n', '--- "hello\n# EVIL\nb: 1"\n'),
			('a.yml', '{"a":!!str "hello\nb: 1"}\n', '{"a":!!str "hello\n# EVIL\nb: 1"}\n'),
			('a.yml', '{"a":&x "hello\nb: 1"}\n', '{"a":&x "hello\n# EVIL\nb: 1"}\n'),
			('a.yml', 'note: a,[b\n  ]\n', 'note: a,[b\n# EVIL\n  ]\n'),
			('a.yml', 'note: hello\n- world\n', 'note: hello\n# EVIL\n- world\n'),
			('pub/.user.ini', 'a = foo#bar "line1\nline2"\n', 'a = foo#bar "line1\n; EVIL\nline2"\n'),
			('pub/.user.ini', 'a = 1\n', '# EVIL\na = 1\n'),
		):
			self.assertFalse(MagentoCommentDiffSpecification.is_comment_only(rel, b, r), (rel, r))
	# 2026-12-28
	# "Permit verified Magento clean-core restoration across boundary guards":
	# https://github.com/dmitry-ai/harness/issues/1147
	# @used-by :meth:`T125.t9()`
	@staticmethod
	def _fake_php(pair: tuple[str, str]) -> list[list[tuple[str, int, int]]]:
		out: list[list[tuple[str, int, int]]] = []
		for s in pair:
			b = s.encode('utf-8')
			if b'// note' in b:
				i = b.index(b'// note')
				out.append([('T_OPEN_TAG', 0, 6), ('T_COMMENT', i, 8), ('T_VARIABLE', i + 8, 2)])
			else:
				out.append([('T_OPEN_TAG', 0, 6), ('T_VARIABLE', 6, 2)])
		return out
	# 2026-12-28
	# "Permit verified Magento clean-core restoration across boundary guards":
	# https://github.com/dmitry-ai/harness/issues/1147
	# @used-by :meth:`T125.t1()`
	# @used-by :meth:`T125.t2()`
	# @used-by :meth:`T125.t4()`
	# @used-by :meth:`T125.t5()`
	# @used-by :meth:`T125.t6()`
	@classmethod
	def _fixtures(cls) -> tuple[Path, Path, Path, MagentoProjectConfig]:
		if None is cls._FX:
			cls._FX = cls._mk_store('shared')
		return cls._FX
	# 2026-12-28
	# "Permit verified Magento clean-core restoration across boundary guards":
	# https://github.com/dmitry-ai/harness/issues/1147
	# @used-by :meth:`T125._fixtures()`
	# @used-by :meth:`T125.t13()`
	# @used-by :meth:`T125.t3()`
	@classmethod
	def _mk_store(cls, name: str, ver: str='2.4.7-p4') -> tuple[Path, Path, Path, MagentoProjectConfig]:
		root = cls._tmp(name)
		proj, store, m2v = (root / 'proj', root / 'proj/store', root / 'm2v')
		(proj / '\ua616/apps/magento').mkdir(parents=True, exist_ok=True)
		(store / 'app/etc').mkdir(parents=True, exist_ok=True)
		(m2v / ver / 'app/etc').mkdir(parents=True, exist_ok=True)
		(proj / '\ua616/apps/magento/config.json').write_text(json.dumps({'owned_modules': {'mage2pro/core': {'scope': 'shared'}}, 'reference_policy': {'local_versions_root_var': 'M2_VERSIONS_ROOT'}}), encoding='utf-8')
		(proj / '\ua616/paths.json').write_text(json.dumps({'paths': {'client_code_dir': store.as_posix()}, 'variables': {'M2_VERSIONS_ROOT': m2v.as_posix()}}), encoding='utf-8')
		(store / 'composer.lock').write_text(json.dumps({'packages': [{'name': 'magento/product-community-edition', 'version': ver}]}), encoding='utf-8')
		return (proj, store, m2v, MagentoProjectConfig.load(proj))
	# 2026-12-28
	# "Permit verified Magento clean-core restoration across boundary guards":
	# https://github.com/dmitry-ai/harness/issues/1147
	# @used-by :meth:`T125._mk_store()`
	# @used-by :meth:`T125.t6()`
	@classmethod
	def _tmp(cls, name: str) -> Path:
		if None is cls._td:
			cls._td = tempfile.TemporaryDirectory()
			atexit.register(cls._td.cleanup)
		p = Path(cls._td.name).resolve() / name
		p.mkdir(parents=True, exist_ok=True)
		return p
	# 2026-12-28
	# "Permit verified Magento clean-core restoration across boundary guards":
	# https://github.com/dmitry-ai/harness/issues/1147
	# @used-by :meth:`T125.t1()`
	# @used-by :meth:`T125.t13()`
	# @used-by :meth:`T125.t2()`
	# @used-by :meth:`T125.t4()`
	# @used-by :meth:`T125.t5()`
	# @used-by :meth:`T125.t6()`
	@staticmethod
	def _write_clean(store: Path, m2v: Path, rel: str, data: bytes) -> None:
		for base in (store, m2v / '2.4.7-p4'):
			p = base / rel
			p.parent.mkdir(parents=True, exist_ok=True)
			p.write_bytes(data)
if '__main__' == __name__:
	unittest.main()
