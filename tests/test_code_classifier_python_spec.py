# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# "Prevent CodeClassifier from misclassifying production Specification modules as test files":
# https://github.com/dmitry-ai/harness/issues/493
from __future__ import annotations
from pathlib import Path
import sys
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
class CodeClassifierPythonSpecTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_python_production_camel_spec_modules_classify_as_production(self) -> None:
		from Df.Harness.Tdd.CodeClassifier import CodeClassifier
		for rel in (
			'scripts/Df/Harness/Arch/FindingScopeSpec.py',
			'scripts/Df/Harness/Aspect/AspectSpec.py',
			'src/pkg/DomainSpecs.py',
		):
			self.assertEqual('production', CodeClassifier(rel).classify(), rel)
			self.assertFalse(CodeClassifier.is_test_file(rel), rel)
	# @used-by :mod:`unittest`
	def test_02_actual_test_files_across_languages_remain_test(self) -> None:
		from Df.Harness.Tdd.CodeClassifier import CodeClassifier
		for rel in (
			'tests/FindingScopeSpec.py',
			'spec/AspectSpec.py',
			'scripts/foo_spec.py',
			'src/foo.spec.ts',
			'tests/test_foo.py',
			'FooTest.java',
			'FooSpec.scala',
			'scripts/FooTest.py',
		):
			self.assertEqual('test', CodeClassifier(rel).classify(), rel)
			self.assertTrue(CodeClassifier.is_test_file(rel), rel)
if '__main__' == __name__:
	unittest.main()