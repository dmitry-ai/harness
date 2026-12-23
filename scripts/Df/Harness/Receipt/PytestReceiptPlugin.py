# 2026-12-07 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import Any
from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
# 2026-12-23 "Harden pytest narrowing guards and host browser slot scheduling": https://github.com/dmitry-ai/harness/issues/862
from Df.Harness.Tdd.NarrowPytestFlagSpecification import NarrowPytestFlagSpecification
import os
import time
# 2026-12-07 "Add PytestReceiptPlugin, TDD/worktree receipts, and migrate remaining consumers to CommandParser": https://github.com/dmitry-ai/harness/issues/566
class PytestReceiptPlugin:
	# @used-by :func:`conftest.pytest_configure()`
	# @used-by :meth:`test_tdd_receipts_and_command_consumers.TestTddReceiptsAndCommandConsumers.test_pytest_receipt_plugin_emits_receipt_and_suppresses_in_test_items()`
	# @used-by :meth:`test_w1a_narrow_flags_and_browser_slot.W1aNarrowFlagsAndBrowserSlotTests.test_01_narrow_pytest_flag_specification_and_command_inspector_reject_filters_and_subdirs()`
	def __init__(self, *, target_path: Path | str | None=None, turns_dir: Path | str | None=None, conversation_id: str | None=None) -> None:
		self.__target_path = Path(target_path).resolve() if None is not target_path else Path.cwd().resolve()
		self.__turns_dir = Path(turns_dir).resolve() if None is not turns_dir else None
		self.__conversation_id = conversation_id
		self.__passed = 0
		self.__failed = 0
		self.__skipped = 0
		self.__targets: list[str] = []
		self.__item_ctx: Any = None
		self.__prev_suppress: str | None = None
		self.__had_suppress = False
		self.__started = time.monotonic()
	# 2026-12-23 "Harden pytest narrowing guards and host browser slot scheduling": https://github.com/dmitry-ai/harness/issues/862
	# @used-by :meth:`PytestReceiptPlugin.pytest_sessionfinish()`
	# @uses :meth:`Df.Harness.Tdd.NarrowPytestFlagSpecification.NarrowPytestFlagSpecification.has_narrowing_pytest_option()`
	# @uses :meth:`Df.Harness.Tdd.NarrowPytestFlagSpecification.NarrowPytestFlagSpecification.is_full_suite_args()`
	@staticmethod
	def __is_full_suite_config(cfg: Any) -> bool:
		inv_args = getattr(getattr(cfg, 'invocation_params', None), 'args', None)
		raw_args = [str(a) for a in (inv_args if None is not inv_args else (getattr(cfg, 'args', None) or ()))]
		opt = getattr(cfg, 'option', None)
		return NarrowPytestFlagSpecification.is_full_suite_args(raw_args) and (not NarrowPytestFlagSpecification.has_narrowing_pytest_option(opt))
	# @used-by :meth:`PytestReceiptPlugin.pytest_runtest_logreport()`
	def __record_node_target(self, nodeid: str) -> None:
		raw_file = str(nodeid or '').split('::', 1)[0].strip()
		if raw_file and raw_file not in self.__targets:
			self.__targets.append(raw_file)
	# @used-by :meth:`test_tdd_receipts_and_command_consumers.TestTddReceiptsAndCommandConsumers.test_pytest_receipt_plugin_emits_receipt_and_suppresses_in_test_items()`
	# @used-by pytest
	def pytest_runtest_logreport(self, report: Any) -> None:
		when = getattr(report, 'when', '')
		if 'call' == when:
			self.__record_node_target(str(getattr(report, 'nodeid', '') or ''))
			if getattr(report, 'passed', False):
				self.__passed += 1
			elif getattr(report, 'failed', False):
				self.__failed += 1
			elif getattr(report, 'skipped', False):
				self.__skipped += 1
		elif 'setup' == when and (getattr(report, 'failed', False) or getattr(report, 'skipped', False)):
			self.__record_node_target(str(getattr(report, 'nodeid', '') or ''))
			if getattr(report, 'failed', False):
				self.__failed += 1
			else:
				self.__skipped += 1
	# @used-by :meth:`test_tdd_receipts_and_command_consumers.TestTddReceiptsAndCommandConsumers.test_pytest_receipt_plugin_emits_receipt_and_suppresses_in_test_items()`
	# @used-by :meth:`test_w2_impact_recorder_and_index.W2ImpactRecorderAndIndexTests.test_04_test_impact_recorder_subprocess_sitecustomize_and_conftest_xdist_worker()`
	# @used-by pytest
	def pytest_runtest_setup(self, item: Any) -> None:
		self.__had_suppress = 'HARNESS_RECEIPT_SUPPRESS' in os.environ
		self.__prev_suppress = os.environ.get('HARNESS_RECEIPT_SUPPRESS')
		os.environ['HARNESS_RECEIPT_SUPPRESS'] = '1'
		self.__item_ctx = ExecutionReceiptRepository.suppress_context()
		self.__item_ctx.__enter__()
	# @used-by :meth:`test_tdd_receipts_and_command_consumers.TestTddReceiptsAndCommandConsumers.test_pytest_receipt_plugin_emits_receipt_and_suppresses_in_test_items()`
	# @used-by :meth:`test_w2_impact_recorder_and_index.W2ImpactRecorderAndIndexTests.test_04_test_impact_recorder_subprocess_sitecustomize_and_conftest_xdist_worker()`
	# @used-by pytest
	def pytest_runtest_teardown(self, item: Any, nextitem: Any) -> None:
		if None is not self.__item_ctx:
			try:
				self.__item_ctx.__exit__(None, None, None)
			finally:
				self.__item_ctx = None
		if self.__had_suppress and None is not self.__prev_suppress:
			os.environ['HARNESS_RECEIPT_SUPPRESS'] = self.__prev_suppress
		else:
			os.environ.pop('HARNESS_RECEIPT_SUPPRESS', None)
	# @used-by :meth:`test_tdd_receipts_and_command_consumers.TestTddReceiptsAndCommandConsumers.test_pytest_receipt_plugin_emits_receipt_and_suppresses_in_test_items()`
	# @used-by :meth:`test_w1a_narrow_flags_and_browser_slot.W1aNarrowFlagsAndBrowserSlotTests.test_01_narrow_pytest_flag_specification_and_command_inspector_reject_filters_and_subdirs()`
	# @used-by :meth:`test_w2_impact_recorder_and_index.W2ImpactRecorderAndIndexTests.test_04_test_impact_recorder_subprocess_sitecustomize_and_conftest_xdist_worker()`
	# @used-by pytest
	def pytest_sessionfinish(self, session: Any, exitstatus: int) -> None:
		cfg = getattr(session, 'config', None)
		raw_args = [str(a) for a in (getattr(cfg, 'args', None) or ())]
		targets = self.__targets or [a for a in raw_args if a and (not a.startswith('-'))]
		data: dict[str, Any] = {'runner': 'pytest', 'scope_root': str(self.__target_path), 'is_full_suite': PytestReceiptPlugin.__is_full_suite_config(cfg), 'exit_code': int(exitstatus), 'passed': self.__passed, 'failed': self.__failed, 'skipped': self.__skipped, 'targets': targets, 'elapsed': round(time.monotonic() - self.__started, 3)}
		run_id = str(os.environ.get('HARNESS_RECEIPT_RUN_ID') or '').strip()
		if run_id:
			data['run_id'] = run_id
		ExecutionReceiptRepository.record('test_run', data, target_path=self.__target_path, turns_dir=self.__turns_dir, conversation_id=self.__conversation_id, from_runner=True)
