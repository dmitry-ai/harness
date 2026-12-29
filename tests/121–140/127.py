# 2026-12-29 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
from Df.Apps.Magento.Aspect.CorePatchAnnotationSpecification import CorePatchAnnotationSpecification
from Df.Apps.Magento.Aspect.LayeredCommentProjector import LayeredCommentProjector
from Df.Apps.Magento.Aspect.MagentoCommentDiffSpecification import MagentoCommentDiffSpecification
from Df.Apps.Magento.Common.MagentoProjectConfig import MagentoProjectConfig
import atexit
import json
import tempfile
import unittest
# 2026-12-29
# "Align LayeredCommentProjector and CorePatchAnnotationSpecification precision with MagentoCommentDiffSpecification":
# https://github.com/dmitry-ai/harness/issues/1227
class T127(unittest.TestCase):
	_td: tempfile.TemporaryDirectory[str] | None = None
	# 2026-12-29
	# "Align LayeredCommentProjector and CorePatchAnnotationSpecification precision with MagentoCommentDiffSpecification":
	# https://github.com/dmitry-ai/harness/issues/1227
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		code_bare, cmt_bare = LayeredCommentProjector.build_line_maps('a.phtml', '<? /* not php */ ?>\n<div>ok</div>\n')
		self.assertEqual(['<? /* not php */ ?>', '<div>ok</div>'], code_bare)
		self.assertEqual(['', ''], cmt_bare)
		code_raw, cmt_raw = LayeredCommentProjector.build_line_maps('a.html', '<textarea><!-- not cmt --></textarea>\n<!-- real -->\n<div>x</div>\n')
		self.assertEqual(['<textarea><!-- not cmt --></textarea>', '', '<div>x</div>'], code_raw)
		self.assertEqual(['', '<!-- real -->', ''], cmt_raw)
	# 2026-12-29
	# "Align LayeredCommentProjector and CorePatchAnnotationSpecification precision with MagentoCommentDiffSpecification":
	# https://github.com/dmitry-ai/harness/issues/1227
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		spec = CorePatchAnnotationSpecification()
		base = '<config>\n\t<item name="a"/>\n</config>\n'
		bad_cmt = '<config>\n\t<!-- broken -- -->\n\t<item name="a"/>\n</config>\n'
		ok_cmt = '<config>\n\t<!-- 2026-12-29 Dmitrii Fediuk https://github.com/o/r/issues/1 -->\n\t<item name="a"/>\n</config>\n'
		self.assertEqual((), spec.validate_staged('app/etc/di.xml', ok_cmt.encode('utf-8'), head_bytes=base.encode('utf-8'), status='M'))
		with patch.object(MagentoCommentDiffSpecification, 'is_comment_only', return_value=False):
			errs = spec.validate_staged('app/etc/di.xml', bad_cmt.encode('utf-8'), head_bytes=base.encode('utf-8'), status='M')
			self.assertEqual(1, len(errs))
	# 2026-12-29
	# "Align LayeredCommentProjector and CorePatchAnnotationSpecification precision with MagentoCommentDiffSpecification":
	# https://github.com/dmitry-ai/harness/issues/1227
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		spec = CorePatchAnnotationSpecification()
		base_xml = '<config>\n\t<item name="a">\n\t\t<v>1</v>\n\t</item>\n</config>\n'
		ins_xml = '<config>\n\t<item name="a">\n\t\t<v>1</v>\n\t</item>\n\t<!-- 2026-12-29 Dmitrii Fediuk https://github.com/o/r/issues/2 -->\n\t<item name="b">\n\t\t<v>2</v>\n\t</item>\n</config>\n'
		self.assertEqual((), spec.validate_staged('app/etc/di.xml', ins_xml.encode('utf-8'), head_bytes=base_xml.encode('utf-8'), status='M'))
		base_php = "<?php\n$a = foo(\n\t1,\n\t2\n);\n"
		cur_php = "<?php\n# 2026-12-29 Dmitrii Fediuk https://github.com/o/r/issues/2\n$a = foo(\n\t1,\n\t3\n);\n"
		self.assertEqual((), spec.validate_staged('vendor/magento/a/B.php', cur_php.encode('utf-8'), head_bytes=base_php.encode('utf-8'), status='M'))
		br_base = "<?php\nif ($a) {\n\treturn 1;\n}\n"
		br_cur = "<?php\n# 2026-12-29 Dmitrii Fediuk https://github.com/o/r/issues/2\nif ($a && $b) {\n\t$x = 1;\n\treturn 2;\n}\n"
		self.assertEqual((), spec.validate_staged('vendor/magento/a/C.php', br_cur.encode('utf-8'), head_bytes=br_base.encode('utf-8'), status='M'))
	# 2026-12-29
	# "Align LayeredCommentProjector and CorePatchAnnotationSpecification precision with MagentoCommentDiffSpecification":
	# https://github.com/dmitry-ai/harness/issues/1227
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		if None is self._td:
			T127._td = tempfile.TemporaryDirectory()
			atexit.register(T127._td.cleanup)
		proj = Path(self._td.name).resolve() / 'p4'
		store = proj / 'store'
		(proj / 'ꘖ/apps/magento').mkdir(parents=True, exist_ok=True)
		(store / 'vendor/amasty/x').mkdir(parents=True, exist_ok=True)
		(store / 'vendor/magento/m').mkdir(parents=True, exist_ok=True)
		(proj / 'ꘖ/apps/magento/config.json').write_text(json.dumps({'owned_modules': {}}), encoding='utf-8')
		(store / '.gitignore').write_text("*\n!*/\n# 2026-12-29 Dmitrii Fediuk https://github.com/o/r/issues/3\n!/vendor/amasty/x/A.php\n# 2026-12-29 Dmitrii Fediuk https://github.com/o/r/issues/3\n!/vendor/magento/m/W.php\n", encoding='utf-8')
		(store / 'vendor/amasty/x/A.php').write_text("<?php\n/** Vendor copyright */\nclass A {\n\t# 2026-12-29 Dmitrii Fediuk https://github.com/o/r/issues/3\n\tpublic function f() { return 1; }\n}\n", encoding='utf-8')
		(store / 'vendor/magento/m/W.php').write_text("<?php\nnamespace M;\nuse Foo\\Bar;\n# 2026-12-29 Dmitrii Fediuk https://github.com/o/r/issues/3\nclass W {}\n", encoding='utf-8')
		ref = type('R', (), {'core_version': '2.4.7-p4', 'has_reference_source': lambda _s: True, 'is_package_version_matched': lambda _s, p: 'magento/m' == p, 'resolve': lambda _s, _r: {'bytes': None, 'found': False}})()
		res = CorePatchAnnotationSpecification(ref).audit_repository(store, MagentoProjectConfig.load(proj))
		self.assertTrue(res['valid'], res['violations'])
if '__main__' == __name__:
	unittest.main()