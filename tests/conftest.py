# 2026-11-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import MutableMapping
from pathlib import Path
import fnmatch
import os
import sys
import unittest
TESTS_DIR = Path(__file__).resolve().parent
SCRIPTS_DIR = TESTS_DIR.parent / 'scripts'
# 2026-12-25 "Enforce Journal-mirrored numbered test layout across runners and verifiers": https://github.com/dmitry-ai/harness/issues/942
_ORIG_GET_TEST_CASE_NAMES = unittest.TestLoader.getTestCaseNames
# 2026-11-24
# "Enable parallel pytest-xdist full-suite execution and outcome parsing":
# https://github.com/dmitry-ai/harness/issues/178
# 2026-12-25 "Enforce Journal-mirrored numbered test layout across runners and verifiers": https://github.com/dmitry-ai/harness/issues/942
# @used-by :mod:`conftest`
# @used-by tests/1–20/5.py::T5::t9
def configure_test_environment(*, sys_path: list[str] | None=None, env: MutableMapping[str, str] | None=None) -> None:
	target_path = sys.path if None is sys_path else sys_path
	# 2026-12-26 "Enforce zero-pytest duration shards for unittest and fix conftest path order": https://github.com/dmitry-ai/harness/issues/957
	s_dir, t_dir = (str(SCRIPTS_DIR), str(TESTS_DIR))
	if s_dir not in target_path:
		target_path.insert(0, s_dir)
	while t_dir in target_path:
		target_path.remove(t_dir)
	target_path.insert(target_path.index(s_dir) + 1, t_dir)
	target_env = os.environ if None is env else env
	target_env.setdefault('GIT_OPTIONAL_LOCKS', '0')
	target_env.setdefault('HARNESS_TEST_NO_FSYNC', '1')
	install_numbered_test_loader()
	# 2026-12-26 "Implement reversible HermeticTestFirewall for pytest and unittest": https://github.com/dmitry-ai/harness/issues/962
	from Df.Harness.Receipt.HermeticTestFirewall import HermeticTestFirewall
	HermeticTestFirewall.install_unittest_hook(TESTS_DIR)
# 2026-12-25 "Enforce Journal-mirrored numbered test layout across runners and verifiers": https://github.com/dmitry-ai/harness/issues/942
# @used-by :func:`configure_test_environment()`
# @used-by :func:`pytest_configure()`
def install_numbered_test_loader() -> None:
	if not getattr(unittest.TestLoader.getTestCaseNames, '_df_numbered_patched', False):
		if str(SCRIPTS_DIR) not in sys.path:
			sys.path.insert(0, str(SCRIPTS_DIR))
		from Df.Harness.Tdd.TestLayoutSpecification import TestLayoutSpecification
		# @used-by :func:`install_numbered_test_loader()`
		def _get_test_case_names(self: unittest.TestLoader, testCaseClass: type[unittest.TestCase]) -> list[str]:
			cls_name = getattr(testCaseClass, '__name__', '')
			if isinstance(testCaseClass, type) and issubclass(testCaseClass, unittest.TestCase) and TestLayoutSpecification.is_test_class_name(cls_name):
				found = [n for n in dir(testCaseClass) if TestLayoutSpecification.is_test_method_name(n) and callable(getattr(testCaseClass, n, None))]
				pats = self.testNamePatterns
				if pats:
					found = [n for n in found if any((fnmatch.fnmatchcase(f'{testCaseClass.__module__}.{testCaseClass.__qualname__}.{n}', p) or fnmatch.fnmatchcase(n, p) for p in pats))]
				r = sorted(found, key=lambda n: int(n[1:]))
			else:
				r = list(_ORIG_GET_TEST_CASE_NAMES(self, testCaseClass))
			return r
		_get_test_case_names._df_numbered_patched = True
		unittest.TestLoader.getTestCaseNames = _get_test_case_names
# 2026-12-07 "Add PytestReceiptPlugin, TDD/worktree receipts, and migrate remaining consumers to CommandParser": https://github.com/dmitry-ai/harness/issues/566
# 2026-12-23 "Implement PEP 669 dynamic test impact recording and atomic index persistence": https://github.com/dmitry-ai/harness/issues/864
# 2026-12-25 "Enforce Journal-mirrored numbered test layout across runners and verifiers": https://github.com/dmitry-ai/harness/issues/942
# @used-by pytest
# @used-by tests/1–20/18.py::T18::t12
def pytest_configure(config) -> None:
	install_numbered_test_loader()
	is_worker = hasattr(config, 'workerinput') or bool(os.environ.get('PYTEST_XDIST_WORKER')) or '1' == os.environ.get('HARNESS_TEST_IN_WORKER') or '1' == os.environ.get('HARNESS_RECEIPT_SUPPRESS')
	if is_worker:
		os.environ['HARNESS_RECEIPT_SUPPRESS'] = '1'
	else:
		from Df.Harness.Receipt.PytestReceiptPlugin import PytestReceiptPlugin
		config.pluginmanager.register(PytestReceiptPlugin(target_path=TESTS_DIR.parent), 'df_harness_receipt_plugin')
	# 2026-12-26 "Enforce sub-100ms per-test duration gate and re-enable full suite": https://github.com/dmitry-ai/harness/issues/946
	# 2026-12-26 "Dismantle retired selective test caches and test-timings persistence": https://github.com/dmitry-ai/harness/issues/955
	if not config.pluginmanager.hasplugin('df_harness_duration_plugin'):
		from Df.Harness.Receipt.PerTestDurationPlugin import PerTestDurationPlugin
		config.pluginmanager.register(PerTestDurationPlugin.from_env(), 'df_harness_duration_plugin')
	# 2026-12-26 "Implement reversible HermeticTestFirewall for pytest and unittest": https://github.com/dmitry-ai/harness/issues/962
	if not config.pluginmanager.hasplugin('df_harness_hermetic_firewall'):
		from Df.Harness.Receipt.HermeticTestFirewall import HermeticTestFirewall
		config.pluginmanager.register(HermeticTestFirewall.create_pytest_plugin(TESTS_DIR), 'df_harness_hermetic_firewall')
configure_test_environment()