# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
from Df.Apps.Magento.Aspect.CorePatchAnnotationSpecification import CorePatchAnnotationSpecification
from Df.Apps.Magento.Aspect.GitignoreHygieneSpecification import GitignoreHygieneSpecification
from Df.Apps.Magento.Aspect.LayeredCommentProjector import LayeredCommentProjector
from Df.Apps.Magento.Aspect.MagentoCommentDiffSpecification import MagentoCommentDiffSpecification
from Df.Apps.Magento.Aspect.VendorPatchHygieneCheck import VendorPatchHygieneCheck
from Df.Apps.Magento.Common.CleanCoreReferenceProvider import CleanCoreReferenceProvider
from Df.Apps.Magento.Common.MagentoProjectConfig import MagentoProjectConfig
from Df.Apps.Magento.Common.VendorPathClassifier import VendorPathClassifier
from Df.Apps.Magento.Common.WinAdaptationCatalog import WinAdaptationCatalog
from Df.Core.Git.GitBatchBlobReader import GitBatchBlobReader
from Df.Harness.Aspect.Stage import Stage
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.TargetDescriptor import TargetDescriptor
from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
from Df.Harness.Gate.NlParserBanSpecification import NlParserBanSpecification
from Df.Harness.Gate.StagedGates import StagedGates
from Df.Harness.Tdd.Enforcement import Enforcement
from agent_tools.path_registry import project_paths
import atexit
import json
import tempfile
import unittest
# 2026-12-27 "Enforce Magento core patch hygiene": https://github.com/dmitry-ai/harness/issues/1111
class T100(unittest.TestCase):
	_CACHE: dict[bool, tuple[Path, Path, MagentoProjectConfig, CleanCoreReferenceProvider]] = {}
	_WARM = (project_paths(Path(__file__).resolve().parents[2]), NlParserBanSpecification.evaluate_source('', rel_path='scripts/x.py'))
	_WT = Path(__file__).resolve().parents[2]
	_td: tempfile.TemporaryDirectory[str] | None = None
	# 2026-12-27 "Enforce Magento core patch hygiene": https://github.com/dmitry-ai/harness/issues/1111
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		_, _, cfg, _ = self._seed_store('t1')
		clf = VendorPathClassifier(cfg)
		self.assertTrue(GitignoreHygieneSpecification.validate('*\n!*/\n!/vendor/magento/a.php\n', clf))
		self.assertTrue(GitignoreHygieneSpecification.validate('*\n!*/\n# 2026-12-27 https://x.test/1\n!/vendor/magento/a.php\n', clf))
		self.assertTrue(GitignoreHygieneSpecification.validate('*\n!*/\n# 2026-12-27 Dmitrii Fediuk\n!/vendor/magento/a.php\n', clf))
		self.assertTrue(GitignoreHygieneSpecification.validate('*\n!*/\n# 2026-12-14 Dmitrii Fediuk https://github.com/dmitrii-fediuk\n# "Add `pub/.htaccess`": https://x.test/54\n!/pub/.user.ini\n', clf))
		self.assertTrue(GitignoreHygieneSpecification.validate('*\n!*/\n# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk\n# Apply APSB25-94: https://helpx.adobe.com/apsb25-94.html\n!/vendor/magento/a.php\n', clf))
		self.assertTrue(GitignoreHygieneSpecification.validate('*\n!*/\n!/app/bootstrap.php\n', clf))
		self.assertTrue(GitignoreHygieneSpecification.validate('*\n!*/\n!/pub/errors/default/page.phtml\n', clf))
	# 2026-12-27 "Enforce Magento core patch hygiene": https://github.com/dmitry-ai/harness/issues/1111
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		root, store, cfg, prov = self._seed_store('t10')
		good_gi = '*\n!*/\n# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk\n# https://x.test/1\n!/vendor/magento/module-email/Model/A.php\n'
		(store / '.gitignore').write_text(good_gi, encoding='utf-8', newline='\n')
		(store / 'vendor/magento/module-email/Model/A.php').write_text('<?php\n$a = 2;\n', encoding='utf-8', newline='\n')
		rep_bad = VendorPatchHygieneCheck.audit_repository(store, config=cfg, project_root=root, reference_provider=prov)
		self.assertFalse(rep_bad['valid'])
		self.assertTrue(rep_bad['patch_violations'])
		(store / 'vendor/magento/module-email/Model/A.php').write_text('<?php\n// 2026-12-27 Dmitrii Fediuk https://x.test/1\n$a = 2;\n', encoding='utf-8', newline='\n')
		rep_ok = VendorPatchHygieneCheck.audit_repository(store, config=cfg, project_root=root, reference_provider=prov)
		self.assertTrue(rep_ok['valid'])
		self.assertEqual((), rep_ok['violations'])
	# 2026-12-27 "Enforce Magento core patch hygiene": https://github.com/dmitry-ai/harness/issues/1111
	# @used-by :mod:`unittest`
	def t11(self) -> None:
		for rel in ('scripts/Df/Apps/Magento/Aspect/LayeredCommentProjector.py',):
			self.assertEqual([], NlParserBanSpecification.evaluate_source((self._WT / rel).read_text(encoding='utf-8'), rel_path=rel), rel)
	# 2026-12-27 "Enforce Magento core patch hygiene": https://github.com/dmitry-ai/harness/issues/1111
	# @used-by :mod:`unittest`
	def t12(self) -> None:
		for rel in ('scripts/Df/Apps/Magento/Aspect/GitignoreHygieneSpecification.py',):
			self.assertEqual([], NlParserBanSpecification.evaluate_source((self._WT / rel).read_text(encoding='utf-8'), rel_path=rel), rel)
	# 2026-12-27 "Enforce Magento core patch hygiene": https://github.com/dmitry-ai/harness/issues/1111
	# @used-by :mod:`unittest`
	def t13(self) -> None:
		for rel in ('scripts/Df/Apps/Magento/Aspect/CorePatchAnnotationSpecification.py',):
			self.assertEqual([], NlParserBanSpecification.evaluate_source((self._WT / rel).read_text(encoding='utf-8'), rel_path=rel), rel)
	# 2026-12-27 "Enforce Magento core patch hygiene": https://github.com/dmitry-ai/harness/issues/1111
	# @used-by :mod:`unittest`
	def t14(self) -> None:
		for rel in ('scripts/Df/Apps/Magento/Aspect/VendorPatchHygieneCheck.py',):
			self.assertEqual([], NlParserBanSpecification.evaluate_source((self._WT / rel).read_text(encoding='utf-8'), rel_path=rel), rel)
	# 2026-12-27 "Enforce Magento core patch hygiene": https://github.com/dmitry-ai/harness/issues/1111
	# @used-by :mod:`unittest`
	def t15(self) -> None:
		_, store, _, _ = self._seed_store('t15')
		hyg = VendorPatchHygieneCheck()
		mk = lambda rel, raw, base=None: StageContext(stage=Stage.GIT_STAGED, target=TargetDescriptor(surface='code_file', path=rel, repo_root=store.as_posix()), raw_text=raw, baseline_text=base)
		hyg.evaluate(mk('vendor/magento/module-email/Model/A.php', '<?php\n$a = 1;\n'))
		with patch.object(CleanCoreReferenceProvider, 'for_project', wraps=CleanCoreReferenceProvider.for_project) as sp:
			hyg.evaluate(mk('vendor/magento/module-email/Model/A.php', '<?php\n$a = 1;\n'))
			hyg.evaluate(mk('vendor/magento/module-email/Model/A.php', '<?php\n$a = 1;\n'))
			self.assertEqual(0, sp.call_count)
	# 2026-12-27 "Enforce Magento core patch hygiene": https://github.com/dmitry-ai/harness/issues/1111
	# @used-by :mod:`unittest`
	def t16(self) -> None:
		_, _, _, prov = self._seed_store('t16')
		spec = CorePatchAnnotationSpecification(prov)
		self.assertEqual((), spec.validate_staged('vendor/magento/module-email/Model/latin.txt', b'caf\xe9\r\n', status='A'))
		self.assertEqual((), spec.validate_staged('vendor/m/A.php', b'<?php\n// 2026-12-27 A Custom tax patch https://x.test/hotfix/1\n$a = 2;\n', head_bytes=b'<?php\n$a = 1;\n', status='M'))
		c1, m1 = LayeredCommentProjector.build_line_maps('t.phtml', '<script data-type="widget">\n// 2026-12-27 A https://x.test/1\nvar x = 2;\n</script>\n')
		self.assertEqual(('// 2026-12-27 A https://x.test/1', 'var x = 2;'), (m1[1], c1[2]))
		c2, m2 = LayeredCommentProjector.build_line_maps('t.phtml', '<script data-content-type="html">\n// 2026-12-27 A https://x.test/1\nvar y = 2;\n</script>\n')
		self.assertEqual(('// 2026-12-27 A https://x.test/1', 'var y = 2;'), (m2[1], c2[2]))
	# 2026-12-27 "Enforce Magento core patch hygiene": https://github.com/dmitry-ai/harness/issues/1111
	# @used-by :mod:`unittest`
	def t17(self) -> None:
		_, store, _, _ = self._seed_store('t17')
		gdir = store / '.git'
		gdir.mkdir(exist_ok=True)
		rel = 'vendor/magento/module-email/Model/A.php'
		mk = lambda raw, base: StageContext(stage=Stage.GIT_STAGED, target=TargetDescriptor(surface='code_file', path=rel, repo_root=store.as_posix()), raw_text=raw, baseline_text=base)
		calls: list[tuple[str, ...]] = []
		# 2026-12-27 "Enforce Magento core patch hygiene": https://github.com/dmitry-ai/harness/issues/1111
		# @used-by :meth:`T100.t17()`
		def _fake_batch(_r: Path, specs: list[str] | tuple[str, ...]) -> dict[str, bytes | None]:
			calls.append(tuple(specs))
			return {f':{rel}': b'<?php\n$a = 99;\n', f'HEAD:{rel}': b'<?php\n$s = "caf\xe9";\n'}
		try:
			with patch.object(GitBatchBlobReader, 'read_batch_bytes', side_effect=_fake_batch):
				sb1, hb1 = VendorPatchHygieneCheck._VendorPatchHygieneCheck__read_staged_blobs(store, rel, mk('<?php\n$a = 2;\n', '<?php\n$a = 1;\n'))
				self.assertEqual(([], b'<?php\n$a = 2;\n', b'<?php\n$a = 1;\n'), (calls, sb1, hb1))
				sb2, hb2 = VendorPatchHygieneCheck._VendorPatchHygieneCheck__read_staged_blobs(store, rel, mk('<?php\n$s = "caf\u00e9";\n', '<?php\n$s = "caf\ufffd";\n'))
				self.assertEqual(([(f'HEAD:{rel}',)], b'<?php\n$s = "caf\xc3\xa9";\n', b'<?php\n$s = "caf\xe9";\n'), (calls, sb2, hb2))
		finally:
			gdir.rmdir()
	# 2026-12-27 "Enforce Magento core patch hygiene": https://github.com/dmitry-ai/harness/issues/1111
	# @used-by :mod:`unittest`
	def t18(self) -> None:
		spec = CorePatchAnnotationSpecification()
		self.assertTrue(LayeredCommentProjector.supports_comments('bin/magento', '#!/usr/bin/env php\n<?php\n$a = 1;\n'))
		self.assertFalse(LayeredCommentProjector.supports_comments('vendor/m/note.txt', 'plain text\n'))
		self.assertTrue(spec.validate_staged('bin/magento', b'#!/usr/bin/env php\n<?php\n$a = 2;\n', head_bytes=b'#!/usr/bin/env php\n<?php\n$a = 1;\n', status='M'))
		self.assertEqual((), spec.validate_staged('bin/magento', b'#!/usr/bin/env php\n<?php\n// 2026-12-27 A https://x.test/1\n$a = 2;\n', head_bytes=b'#!/usr/bin/env php\n<?php\n$a = 1;\n', status='M'))
		self.assertEqual((), spec.validate_staged('vendor/m/schema.graphqls', b'# 2026-12-27 A https://x.test/1\ntype Q { x: Int }\n', head_bytes=b'type Q { x: String }\n', status='M'))
		self.assertEqual((), spec.validate_staged('vendor/m/varnish6.vcl', b'// 2026-12-27 A https://x.test/1\nsub vcl_recv { return (pass); }\n', head_bytes=b'sub vcl_recv { return (hash); }\n', status='M'))
		self.assertEqual((), spec.validate_staged('vendor/m/q.sql', b'-- 2026-12-27 A https://x.test/1\nSELECT 2;\n', head_bytes=b'SELECT 1;\n', status='M'))
		self.assertEqual((), spec.validate_staged('vendor/m/note.txt', b'updated text\n', head_bytes=b'old text\n', status='M'))
		pt = [[('T_INLINE_HTML', 0, 7)], [('T_OPEN_TAG', 0, 6), ('T_COMMENT', 6, 13), ('T_CLOSE_TAG', 19, 3), ('T_INLINE_HTML', 22, 7)]]
		with patch.object(MagentoCommentDiffSpecification, '_MagentoCommentDiffSpecification__run_php_tokenize', return_value=pt):
			self.assertEqual((), spec.validate_staged('vendor/m/t.phtml', b'<?php // note only ?>\n<div/>\n', head_bytes=b'<div/>\n', status='M'))
		self.assertEqual((), spec.validate_staged('vendor/m/t.phtml', b'<?php\n// 2026-12-27 A https://x.test/1\n?>\n<span>b</span>\n', head_bytes=b'<span>a</span>\n', status='M'))
		self.assertEqual((), spec.validate_staged('vendor/m/t.phtml', b'<?php\n// 2026-12-27 A https://x.test/1\necho 2;\n?>\n', head_bytes=b'<?php\necho 1;\n?>\n', status='M'))
		self.assertTrue(spec.validate_staged('vendor/m/t.phtml', b'<?php\necho 2;\n?>\n', head_bytes=b'<?php\necho 1;\n?>\n', status='M'))
	# 2026-12-27 "Enforce Magento core patch hygiene": https://github.com/dmitry-ai/harness/issues/1111
	# @used-by :mod:`unittest`
	def t19(self) -> None:
		_, store, cfg, _ = self._seed_store('t19')
		clf = VendorPathClassifier(cfg)
		self.assertEqual((), GitignoreHygieneSpecification.validate('*\n!*/\n# 2020-12-01, 2025-09-21 Dmitrii Fediuk https://github.com/dmitrii-fediuk\n!/vendor/m/a.php\n', clf))
		c_re, m_re = LayeredCommentProjector.build_line_maps('t.phtml', '<script>\n<?php if ($ok): ?>\n/a /* b/.test(s);\n<?php endif; ?>\nvar z = 2;\n</script>\n')
		self.assertEqual(('var z = 2;', ''), (c_re[4], m_re[4]))
		gdir, rel = (store / '.git', 'vendor/m/payload.bin')
		gdir.mkdir(exist_ok=True)
		calls: list[tuple[str, ...]] = []
		ctx = StageContext(stage=Stage.GIT_STAGED, target=TargetDescriptor(surface='code_file', path=rel, repo_root=store.as_posix()), raw_text='ok', baseline_text=None)
		try:
			with patch('Df.Harness.Tdd.Enforcement.Enforcement.git_head_text', return_value=None), patch.object(GitBatchBlobReader, 'read_batch_bytes', side_effect=lambda _r, sp: (calls.append(tuple(sp)) or {f'HEAD:{rel}': b'\x00\x01'})):
				sb, hb = VendorPatchHygieneCheck._VendorPatchHygieneCheck__read_staged_blobs(store, rel, ctx)
				self.assertEqual(([(f'HEAD:{rel}',)], b'ok', b'\x00\x01'), (calls, sb, hb))
		finally:
			gdir.rmdir()
	# 2026-12-27 "Enforce Magento core patch hygiene": https://github.com/dmitry-ai/harness/issues/1111
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		_, _, cfg, _ = self._seed_store('t2')
		clf = VendorPathClassifier(cfg)
		ok_gi = '*\n!*/\n!/.editorconfig\n# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk\n# Add `.user.ini` custom patch: https://x.test/hotfix/1\n!/pub/.user.ini\n# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk\n# Apply `VULN-39341-composer-patches.zip` (remove in Magento >= 2.4.8-p3)\n# https://helpx.adobe.com/security/products/magento/apsb25-94.html\n!/vendor/magento/a.php\n!/vendor/magento/b.php\n'
		self.assertEqual((), GitignoreHygieneSpecification.validate(ok_gi, clf))
		self.assertTrue(GitignoreHygieneSpecification.validate('*\n!*/\n# 2026-12-27 A https://x.test/1\n# Add `.htaccess`\n!/pub/.user.ini\n', clf))
		self.assertTrue(GitignoreHygieneSpecification.validate('*\n!*/\n# 2026-12-27 A https://x.test/2\n!/vendor/z.php\n# 2026-12-27 A https://x.test/1\n!/vendor/a.php\n', clf))
		raw = '*\n!*/\n/vendor/ngp\n# 2026-12-27 A https://x.test/2\n!/vendor/z.php\n# 2026-12-27 A https://x.test/1\n!/vendor/b.php\n!/vendor/a.php\n\n# detached tail\n'
		exp = '*\n!*/\n/vendor/ngp\n# 2026-12-27 A https://x.test/1\n!/vendor/a.php\n!/vendor/b.php\n# 2026-12-27 A https://x.test/2\n!/vendor/z.php\n\n# detached tail\n'
		self.assertEqual(exp, GitignoreHygieneSpecification.sort_text(raw))
	# 2026-12-27 "Enforce Magento core patch hygiene": https://github.com/dmitry-ai/harness/issues/1111
	# @used-by :mod:`unittest`
	def t20(self) -> None:
		_, store, _, _ = self._seed_store('t20')
		rel, gdir = ('vendor/magento/module-email/Model/font.woff2', store / '.git')
		gi = f'*\n!*/\n# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk\n# https://x.test/1\n!/{rel}\n'
		pol = TurnAspectPolicy(grants={'magento.foreign_vendor_patch': frozenset({'code_file'})}, policy_sha256='m1')
		gdir.mkdir(exist_ok=True)
		try:
			with patch.object(Enforcement, 'git_index_text', side_effect=lambda _r, p: gi if '.gitignore' == p else None), patch.object(Enforcement, 'git_head_text', return_value=None):
				with patch.object(GitBatchBlobReader, 'read_batch_bytes', return_value={f':{rel}': b'\x00\x01WOF2\r\n', f'HEAD:{rel}': None}):
					self.assertEqual([], StagedGates(store, [rel], use_index=True, policy=pol).verify_per_file())
				with patch.object(GitBatchBlobReader, 'read_batch_bytes', return_value={f':{rel}': b'\x00\x01WOF2\n', f'HEAD:{rel}': None}):
					errs = StagedGates(store, [rel], use_index=True, policy=pol).verify_per_file()
					self.assertTrue(any(('MAGENTO-2' in e for e in errs)), errs)
		finally:
			gdir.rmdir()
	# 2026-12-27 "Enforce Magento core patch hygiene": https://github.com/dmitry-ai/harness/issues/1111
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		_, _, _, prov = self._seed_store('t3')
		_, _, _, no_ref = self._seed_store('t3_noref', with_ref=False)
		rel = 'vendor/magento/module-email/Model/A.php'
		spec, no_spec = (CorePatchAnnotationSpecification(prov), CorePatchAnnotationSpecification(no_ref))
		self.assertEqual((), spec.validate_staged(rel, b'<?php\r\n$a = 1;\r\n', status='A'))
		self.assertTrue(spec.validate_staged(rel, b'<?php\n$a = 2;\n', status='A'))
		errs_missing = no_spec.validate_staged(rel, b'<?php\n$a = 1;\n', status='A')
		self.assertTrue(any(('CLEAN_REFERENCE_MISSING' in e for e in errs_missing)))
	# 2026-12-27 "Enforce Magento core patch hygiene": https://github.com/dmitry-ai/harness/issues/1111
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		_, _, _, prov = self._seed_store('t4')
		spec = CorePatchAnnotationSpecification(prov)
		new_rel = 'vendor/magento/framework/Filter/Template/DeferredDirectiveRegistry.php'
		self.assertTrue(spec.validate_staged(new_rel, b'<?php\nclass DeferredDirectiveRegistry {}\n', status='A'))
		ok_new = b'<?php\n/**\n * 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk\n * APSB25-94 (Magento >= 2.4.8-p3) https://helpx.adobe.com/apsb25-94.html\n */\nclass DeferredDirectiveRegistry {}\n'
		self.assertEqual((), spec.validate_staged(new_rel, ok_new, status='A'))
		clean_get = "<?php\n$fileAbsolutePath = __DIR__ . '/' . $relativePath;\n"
		win_get = WinAdaptationCatalog.apply_to_text('pub/get.php', clean_get)
		self.assertTrue(spec.validate_staged('pub/get.php', win_get.encode('utf-8'), status='A'))
		win_ann = win_get.replace('<?php\n', '<?php\n// 2026-12-27 Dmitrii Fediuk https://mage2.pro/t/6415\n', 1)
		self.assertEqual((), spec.validate_staged('pub/get.php', win_ann.encode('utf-8'), status='A'))
		self.assertEqual((), spec.validate_staged('vendor/magento/module-email/Model/font.woff2', b'\x00\x01WOF2\r\n', status='A'))
		self.assertTrue(spec.validate_staged('vendor/magento/module-email/Model/font.woff2', b'\x00\x01WOF2\n', status='A'))
		self.assertEqual((), spec.validate_staged('vendor/magento/module-email/Model/latin.txt', b'caf\xe9\n', status='A'))
		self.assertTrue(spec.validate_staged('vendor/magento/module-email/Model/latin.txt', b'caf\xe8\n', status='A'))
	# 2026-12-27 "Enforce Magento core patch hygiene": https://github.com/dmitry-ai/harness/issues/1111
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		spec = CorePatchAnnotationSpecification()
		self.assertTrue(spec.validate_staged('vendor/m/A.php', b'<?php\n$a = 2;\n', head_bytes=b'<?php\n$a = 1;\n', status='M'))
		self.assertEqual((), spec.validate_staged('vendor/m/A.php', b'<?php\n// 2026-12-27 A https://x.test/1\n$a = 2;\n', head_bytes=b'<?php\n$a = 1;\n', status='M'))
		self.assertTrue(spec.validate_staged('vendor/m/A.php', b'<?php\n// 2026-12-27 A CVE-2025-1234 https://x.test/1\n$a = 2;\n', head_bytes=b'<?php\n$a = 1;\n', status='M'))
		self.assertEqual((), spec.validate_staged('vendor/m/a.js', b'// 2026-12-27 A https://x.test/1\nvar x = 2;\n', head_bytes=b'var x = 1;\n', status='M'))
		self.assertEqual((), spec.validate_staged('vendor/m/a.css', b'/* 2026-12-27 A https://x.test/1 */\n.a { background: url(https://x.test/i.png); color: red; }\n', head_bytes=b'.a { color: blue; }\n', status='M'))
		self.assertEqual((), spec.validate_staged('vendor/m/a.less', b'// 2026-12-27 A https://x.test/1\n@c: red;\n', head_bytes=b'@c: blue;\n', status='M'))
		self.assertTrue(spec.validate_staged('vendor/m/a.scss', b'$c: red;\n', head_bytes=b'$c: blue;\n', status='M'))
	# 2026-12-27 "Enforce Magento core patch hygiene": https://github.com/dmitry-ai/harness/issues/1111
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		_, _, _, prov = self._seed_store('t6')
		spec = CorePatchAnnotationSpecification(prov)
		self.assertEqual((), spec.validate_staged('vendor/m/a.xml', b'<c><!-- 2026-12-27 A https://x.test/1 -->\n<n v="2"/></c>\n', head_bytes=b'<c><n v="1"/></c>\n', status='M'))
		self.assertEqual((), spec.validate_staged('vendor/m/a.yml', b'# 2026-12-27 A https://x.test/1\nk: 2\n', head_bytes=b'k: 1\n', status='M'))
		self.assertEqual((), spec.validate_staged('pub/.htaccess', b'# 2026-12-27 A https://x.test/1\nRewriteEngine On\n', head_bytes=b'RewriteEngine Off\n', status='M'))
		toks = [[('T_OPEN_TAG', 0, 6), ('T_VARIABLE', 6, 2), ('=', 9, 1), ('T_LNUMBER', 11, 1), (';', 12, 1)], [('T_OPEN_TAG', 0, 6), ('T_COMMENT', 6, 13), ('T_VARIABLE', 19, 2), ('=', 22, 1), ('T_LNUMBER', 24, 1), (';', 25, 1)]]
		with patch.object(MagentoCommentDiffSpecification, '_MagentoCommentDiffSpecification__run_php_tokenize', return_value=toks):
			self.assertEqual((), spec.validate_staged('vendor/m/A.php', b'<?php\n// note only\n$a = 1;\n', head_bytes=b'<?php\n$a = 1;\n', status='M'))
		self.assertEqual((), spec.validate_staged('vendor/magento/module-email/Model/A.php', b'<?php\n$a = 1;\n', head_bytes=b'<?php\n$a = 2;\n', status='M'))
		self.assertEqual((), spec.validate_staged('vendor/m/a.json', b'{"a":2}\n', head_bytes=b'{"a":1}\n', status='M'))
		self.assertEqual((), spec.validate_staged('vendor/m/a.png', b'\x89PNG\x00\x02', head_bytes=b'\x89PNG\x00\x01', status='M'))
		self.assertTrue(spec.validate_staged('vendor/m/A.php', b'<?php\n', head_bytes=b'<?php\n$guard = true;\n', status='M'))
	# 2026-12-27 "Enforce Magento core patch hygiene": https://github.com/dmitry-ai/harness/issues/1111
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		c1, m1 = LayeredCommentProjector.build_line_maps('a.js', 'a\n// return\n / 2;\n// 2026-12-27 A https://x.test\nvar b = 1;\n')
		self.assertEqual(('// return', '// 2026-12-27 A https://x.test', 'var b = 1;'), (m1[1], m1[3], c1[4]))
		c2, m2 = LayeredCommentProjector.build_line_maps('a.js', 'a\n/* ( */\n / 2;\n// 2026-12-27 A https://x.test\nvar b = 1;\n')
		self.assertEqual(('/* ( */', '// 2026-12-27 A https://x.test', '/ 2;'), (m2[1], m2[3], c2[2]))
		c3, m3 = LayeredCommentProjector.build_line_maps('a.js', 'obj.return / 2;\n// 2026-12-27 A https://x.test\nvar b = 1;\n')
		self.assertEqual(('obj.return / 2;', '// 2026-12-27 A https://x.test'), (c3[0], m3[1]))
		c4, m4 = LayeredCommentProjector.build_line_maps('a.js', 'if (ok) /[\'"<>]/.test(s);\n// 2026-12-27 A https://x.test\nvar b = 1;\n')
		self.assertEqual(('// 2026-12-27 A https://x.test', 'var b = 1;'), (m4[1], c4[2]))
		c5, m5 = LayeredCommentProjector.build_line_maps('a.js', 'const s = `${ /* c */ a / 2 }`;\n// 2026-12-27 A https://x.test\n')
		self.assertTrue('/* c */' == m5[0] and '// 2026-12-27 A https://x.test' == m5[1] and 'a / 2' in c5[0] and '/* c */' not in c5[0])
	# 2026-12-27 "Enforce Magento core patch hygiene": https://github.com/dmitry-ai/harness/issues/1111
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		spec = CorePatchAnnotationSpecification()
		base_p = "<script>\n// Debug <?= $id ?> don't break\nvar a = 1;\n</script>\n"
		good_p = "<script>\n// Debug <?= $id ?> don't break\n// 2026-12-27 A https://x.test\nvar a = 2;\n</script>\n"
		self.assertEqual((), spec.validate_staged('vendor/m/t.phtml', good_p.encode('utf-8'), head_bytes=base_p.encode('utf-8'), status='M'))
		ml_p = "<script>\n// Debug <?php\n$evil = 1;\n?> don't break\n// 2026-12-27 A https://x.test\nvar a = 2;\n</script>\n"
		self.assertTrue(spec.validate_staged('vendor/m/t.phtml', ml_p.encode('utf-8'), head_bytes=base_p.encode('utf-8'), status='M'))
		self.assertTrue(spec.validate_staged('vendor/m/t.phtml', b'<!-- <?php $evil = 1; ?> -->\n<div/>\n', head_bytes=b'<!-- ok -->\n<div/>\n', status='M'))
		self.assertTrue(spec.validate_staged('vendor/m/t.phtml', b'<script>\n// <?php $evil = 1; ?>\n</script>\n', head_bytes=b'<script>\n// ok\n</script>\n', status='M'))
		hd = '<?php\n$a = [\n\t<<<SQL\n// not cmt\n\tSQL,\n\t// 2026-12-27 A https://x.test\n\t2,\n];\n'
		self.assertEqual((), spec.validate_staged('vendor/m/h.php', hd.encode('utf-8'), head_bytes=hd.replace('\t2,\n', '\t1,\n').encode('utf-8'), status='M'))
		c_h, m_h = LayeredCommentProjector.build_line_maps('t.phtml', "<?xml version='1.0'?><p>Don't</p><!-- ok -->\n")
		self.assertTrue('<!-- ok -->' == m_h[0] and '<?xml' in c_h[0])
	# 2026-12-27 "Enforce Magento core patch hygiene": https://github.com/dmitry-ai/harness/issues/1111
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		_, store, _, _ = self._seed_store('t9')
		gi_ok = (store / '.gitignore').read_text(encoding='utf-8')
		hyg = VendorPatchHygieneCheck()
		mk = lambda rel, raw, base=None: StageContext(stage=Stage.GIT_STAGED, target=TargetDescriptor(surface='code_file', path=rel, repo_root=store.as_posix()), raw_text=raw, baseline_text=base)
		self.assertEqual((), hyg.evaluate(mk('.gitignore', gi_ok)))
		self.assertTrue(hyg.evaluate(mk('.gitignore', '*\n!*/\n!/vendor/magento/module-email/Model/A.php\n')))
		self.assertEqual((), hyg.evaluate(mk('vendor/magento/module-email/Model/A.php', '<?php\n$a = 1;\n')))
		self.assertTrue(hyg.evaluate(mk('vendor/magento/module-email/Model/A.php', '<?php\n$a = 2;\n')))
		self.assertEqual((), hyg.evaluate(mk('vendor/magento/module-email/Model/A.php', '<?php\n// 2026-12-27 A https://x.test/1\n$a = 2;\n', '<?php\n$a = 1;\n')))
	# 2026-12-27 "Enforce Magento core patch hygiene": https://github.com/dmitry-ai/harness/issues/1111
	# @used-by :meth:`T100._seed_store()`
	@classmethod
	def _build_store(cls, with_ref: bool) -> tuple[Path, Path, MagentoProjectConfig, CleanCoreReferenceProvider]:
		if None is cls._td:
			cls._td = tempfile.TemporaryDirectory()
			atexit.register(cls._td.cleanup)
		root = Path(cls._td.name).resolve() / f'ref_{int(with_ref)}'
		store, m2v = (root / 'store', root / 'm2v')
		for d in (root / '\ua616/apps/magento', store / 'app/etc', store / 'pub', store / 'vendor/ngp/core', store / 'vendor/magento/module-email/Model'):
			d.mkdir(parents=True, exist_ok=True)
		for fn, doc in (('\ua616/project.json', {'apps': ['magento']}), ('\ua616/apps/magento/config.json', {'default_branch': 'main', 'owned_modules': {'ngp/core': {'scope': 'dedicated'}}, 'reference_policy': {'local_versions_root_var': 'M2_VERSIONS_ROOT'}, 'schema_version': 1}), ('\ua616/paths.json', {'paths': {'client_code_dir': store.as_posix()}, 'variables': {'M2_VERSIONS_ROOT': m2v.as_posix()} if with_ref else {}, 'version': 1}), ('store/composer.lock', {'packages': [{'name': 'magento/product-community-edition', 'version': '2.4.7-p4'}]})):
			(root / fn).write_text(json.dumps(doc), encoding='utf-8')
		if with_ref:
			(store / '.gitignore').write_text('*\n!*/\n# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk\n# https://x.test/1\n!/vendor/magento/module-email/Model/A.php\n', encoding='utf-8', newline='\n')
			for rel, body in (('pub/get.php', b"<?php\n$fileAbsolutePath = __DIR__ . '/' . $relativePath;\n"), ('vendor/magento/module-email/Model/A.php', b'<?php\n$a = 1;\n'), ('vendor/magento/module-email/Model/font.woff2', b'\x00\x01WOF2\r\n'), ('vendor/magento/module-email/Model/latin.txt', b'caf\xe9\n')):
				fp = m2v / '2.4.7-p4' / rel
				fp.parent.mkdir(parents=True, exist_ok=True)
				fp.write_bytes(body)
		cfg = MagentoProjectConfig.load(root)
		project_paths(root)
		return (root, store, cfg, CleanCoreReferenceProvider(store, config=cfg, local_versions_root=m2v if with_ref else None))
	# 2026-12-27 "Enforce Magento core patch hygiene": https://github.com/dmitry-ai/harness/issues/1111
	# @used-by :meth:`T100.t1()`
	# @used-by :meth:`T100.t10()`
	# @used-by :meth:`T100.t15()`
	# @used-by :meth:`T100.t16()`
	# @used-by :meth:`T100.t17()`
	# @used-by :meth:`T100.t19()`
	# @used-by :meth:`T100.t2()`
	# @used-by :meth:`T100.t20()`
	# @used-by :meth:`T100.t3()`
	# @used-by :meth:`T100.t4()`
	# @used-by :meth:`T100.t6()`
	# @used-by :meth:`T100.t9()`
	# @used-by tests/81–100/100.py
	@classmethod
	def _seed_store(cls, name: str, *, with_ref: bool=True) -> tuple[Path, Path, MagentoProjectConfig, CleanCoreReferenceProvider]:
		if with_ref not in cls._CACHE:
			cls._CACHE[with_ref] = cls._build_store(with_ref)
		return cls._CACHE[with_ref]
T100._seed_store('w1', with_ref=True)
T100._seed_store('w0', with_ref=False)