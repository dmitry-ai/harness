# 2027-01-01 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from Df.Harness.Tdd.TestMeaningfulnessSpecification import TestMeaningfulnessSpecification
import unittest
# 2027-01-01
# "Reject PHP private SUT mangling in TestMeaningfulnessSpecification":
# https://github.com/dmitry-ai/harness/issues/1620
class T246(unittest.TestCase):
	# 2027-01-01
	# "Reject PHP private SUT mangling in TestMeaningfulnessSpecification":
	# https://github.com/dmitry-ai/harness/issues/1620
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		src = self._php(
			'use Df\\Sentry\\Client as S;\n'
			'$fn = \\Closure::bind(function() {return $this->priv();}, $sut, S::class);\n'
		)
		errs = TestMeaningfulnessSpecification.check_content('Sentry/Test/Client.php', src)
		self.assertEqual(1, len(errs))
		self.assertIn('PRIVATE_SUT_MANGLING_TEST', errs[0])
	# 2027-01-01
	# "Reject PHP private SUT mangling in TestMeaningfulnessSpecification":
	# https://github.com/dmitry-ai/harness/issues/1620
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		src_alias = self._php(
			'use Closure as Cl;\n'
			'use Df\\Sentry\\Client as S;\n'
			'$fn = Cl::bind(function() {return $this->priv();}, $sut, S::class);\n'
		)
		errs_alias = TestMeaningfulnessSpecification.check_content('Client.php', src_alias)
		self.assertTrue(any(('PRIVATE_SUT_MANGLING_TEST' in e for e in errs_alias)))
		src_bind_to = self._php(
			'use Df\\Sentry\\Client as S;\n'
			'$fn = (function() {return $this->priv();})->bindTo($sut, S::class);\n'
		)
		errs_bind_to = TestMeaningfulnessSpecification.check_content('Client.php', src_bind_to)
		self.assertTrue(any(('PRIVATE_SUT_MANGLING_TEST' in e for e in errs_bind_to)))
	# 2027-01-01
	# "Reject PHP private SUT mangling in TestMeaningfulnessSpecification":
	# https://github.com/dmitry-ai/harness/issues/1620
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		src_rm = self._php(
			'use ReflectionMethod as RM;\n'
			'$m = new RM($sut, \'priv\');\n'
			'$m->setAccessible(true);\n'
		)
		errs_rm = TestMeaningfulnessSpecification.check_content('Client.php', src_rm)
		self.assertTrue(any(('PRIVATE_SUT_MANGLING_TEST' in e for e in errs_rm)))
		src_rc = self._php(
			'$rc = new \\ReflectionClass($sut);\n'
			'$m = $rc->getMethod(\'priv\');\n'
			'$m->invoke($sut);\n'
		)
		errs_rc = TestMeaningfulnessSpecification.check_content('Client.php', src_rc)
		self.assertTrue(any(('PRIVATE_SUT_MANGLING_TEST' in e for e in errs_rc)))
		src_inv = self._php(
			'$m = new \\ReflectionMethod($sut, \'priv\');\n'
			'$m->invokeArgs($sut, []);\n'
		)
		self.assertTrue(any(('PRIVATE_SUT_MANGLING_TEST' in e for e in TestMeaningfulnessSpecification.check_content('Client.php', src_inv))))
	# 2027-01-01
	# "Reject PHP private SUT mangling in TestMeaningfulnessSpecification":
	# https://github.com/dmitry-ai/harness/issues/1620
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		src_om = self._php('use Closure as Cl;\nuse Magento\\Framework\\App\\ObjectManager as OM;\nCl::bind(static function() {self::$_instance = null;}, null, OM::class)();\n')
		self.assertEqual([], TestMeaningfulnessSpecification.check_content('Reset.php', src_om))
		src_fqn = self._php('\\Closure::bind(static function() {self::$_instance = null;}, null, \\Magento\\Framework\\App\\ObjectManager::class)();\n')
		self.assertEqual([], TestMeaningfulnessSpecification.check_content('Reset.php', src_fqn))
		src_same = self._php('$fn = (function() {return $this->ok();})->bindTo($sut);\n// Closure::bind($fn, $sut, S::class);\n# \\Closure::bind(function() {return $this->priv();}, $sut, S::class);\n$s = \'Closure::bind($fn, $sut, S::class)\';\n')
		self.assertEqual([], TestMeaningfulnessSpecification.check_content('Ok.php', src_same))
		src_qom = self._php('\\Closure::bind(static function() {self::$_instance = null;}, null, \'Magento\\\\Framework\\\\App\\\\ObjectManager\')();\n')
		self.assertEqual([], TestMeaningfulnessSpecification.check_content('Reset.php', src_qom))
	# 2027-01-01
	# "Reject PHP private SUT mangling in TestMeaningfulnessSpecification":
	# https://github.com/dmitry-ai/harness/issues/1620
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		src = self._php(
			'use Closure as Cl;\n'
			'use Df\\Sentry\\Client as S;\n'
			'$fn = Cl::bind(function() {return $this->priv();}, $sut, S::class);\n'
			'$ok = 1;\n'
		)
		self.assertEqual([], TestMeaningfulnessSpecification.check_content('Legacy.php', src, added_line_numbers={5}))
		errs = TestMeaningfulnessSpecification.check_content('Legacy.php', src, added_line_numbers={4})
		self.assertTrue(any(('PRIVATE_SUT_MANGLING_TEST' in e for e in errs)))
	# 2027-01-01
	# "Reject PHP private SUT mangling in TestMeaningfulnessSpecification":
	# https://github.com/dmitry-ai/harness/issues/1620
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		src_hash = self._php(
			'use Closure as Cl, Df\\Sentry\\Client as S;\n'
			'$fn = Cl::bind(function() {\n'
			'\t# don\'t break\n'
			'\treturn $this->priv();\n'
			'}, $sut, S::class);\n'
		)
		self.assertTrue(any(('PRIVATE_SUT_MANGLING_TEST' in e for e in TestMeaningfulnessSpecification.check_content('Client.php', src_hash))))
		src_grp = self._php(
			'use Magento\\Framework\\App\\{ObjectManager as OM};\n'
			'\\Closure::bind(static function() {self::$_instance = null;}, null, OM::class)();\n'
		)
		self.assertEqual([], TestMeaningfulnessSpecification.check_content('Reset.php', src_grp))
	# 2027-01-01
	# "Reject PHP private SUT mangling in TestMeaningfulnessSpecification":
	# https://github.com/dmitry-ai/harness/issues/1620
	# @used-by :meth:`T246.t1()`
	# @used-by :meth:`T246.t2()`
	# @used-by :meth:`T246.t3()`
	# @used-by :meth:`T246.t4()`
	# @used-by :meth:`T246.t5()`
	# @used-by :meth:`T246.t6()`
	@staticmethod
	def _php(body: str) -> str:
		return '<' + '?php\n' + body