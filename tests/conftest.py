# 2026-11-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import MutableMapping
from pathlib import Path
import os
import sys
TESTS_DIR = Path(__file__).resolve().parent
SCRIPTS_DIR = TESTS_DIR.parent / 'scripts'
# 2026-11-24
# "Enable parallel pytest-xdist full-suite execution and outcome parsing":
# https://github.com/dmitry-ai/harness/issues/178
# @used-by :mod:`conftest`
def configure_test_environment(*, sys_path: list[str] | None=None, env: MutableMapping[str, str] | None=None) -> None:
	target_path = sys.path if None is sys_path else sys_path
	for entry in (str(TESTS_DIR), str(SCRIPTS_DIR)):
		if entry not in target_path:
			target_path.insert(0, entry)
	target_env = os.environ if None is env else env
	target_env.setdefault('GIT_OPTIONAL_LOCKS', '0')
	target_env.setdefault('HARNESS_TEST_NO_FSYNC', '1')
# 2026-12-07 "Add PytestReceiptPlugin, TDD/worktree receipts, and migrate remaining consumers to CommandParser": https://github.com/dmitry-ai/harness/issues/566
# 2026-12-23 "Implement PEP 669 dynamic test impact recording and atomic index persistence": https://github.com/dmitry-ai/harness/issues/864
# @used-by :meth:`test_w2_impact_recorder_and_index.W2ImpactRecorderAndIndexTests.test_04_test_impact_recorder_subprocess_sitecustomize_and_conftest_xdist_worker()`
# @used-by pytest
def pytest_configure(config) -> None:
	is_worker = hasattr(config, 'workerinput') or bool(os.environ.get('PYTEST_XDIST_WORKER')) or '1' == os.environ.get('HARNESS_TEST_IN_WORKER') or '1' == os.environ.get('HARNESS_RECEIPT_SUPPRESS')
	if is_worker:
		os.environ['HARNESS_RECEIPT_SUPPRESS'] = '1'
	else:
		from Df.Harness.Receipt.PytestReceiptPlugin import PytestReceiptPlugin
		config.pluginmanager.register(PytestReceiptPlugin(target_path=TESTS_DIR.parent), 'df_harness_receipt_plugin')
	impact_dir = str(os.environ.get('HARNESS_IMPACT_DIR') or '').strip()
	if '1' == os.environ.get('HARNESS_RECORD_IMPACT') and impact_dir and (not os.environ.get('HARNESS_IMPACT_NODEID')) and (not config.pluginmanager.hasplugin('df_harness_impact_plugin')):
		from Df.Harness.Tdd.TestImpactRecorder import TestImpactRecorder
		impact_repo = Path(os.environ.get('HARNESS_IMPACT_REPO') or str(TESTS_DIR.parent)).resolve()
		config.pluginmanager.register(TestImpactRecorder.pytest_plugin(repo_root=impact_repo, shards_dir=Path(impact_dir)), 'df_harness_impact_plugin')
configure_test_environment()
