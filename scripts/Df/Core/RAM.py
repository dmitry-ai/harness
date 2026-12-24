# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from typing import Any
from Df.Core.ICached import ICached
# 2026-11-26 "Port Df/Core base classes and primitive libraries": https://github.com/dmitry-ai/harness/issues/322
# 2017-08-10
# https://github.com/mage2pro/core/blob/11.6.1/Core/RAM.php#L3-L90
class RAM:
	__s: RAM | None = None
	# 2017-08-10
	# https://github.com/mage2pro/core/blob/11.6.1/Core/RAM.php#L67-L83
	# @used-by :meth:`RAM.s()`
	def __init__(self) -> None:
		# «Cache Key => Cached Data»
		self.__data: dict[str, Any] = {}
		# «Tag ID => Cache Keys»
		self.__tags: dict[str, list[str]] = {}
	# 2017-08-10
	# https://github.com/mage2pro/core/blob/11.6.1/Core/RAM.php#L5-L17
	# @used-by :meth:`test_df_core_base.DfCoreBaseTests.test_cache_dfc_dfcf_and_ram()`
	def clean(self, tag: str) -> None:
		if tag in self.__tags:
			for k in self.__tags[tag]:
				self.__data.pop(k, None)
			self.__tags.pop(tag, None)
	# 2017-08-11
	# 2016-09-04 Distinguishes a stored `None` value from a missing key.
	# https://github.com/mage2pro/core/blob/11.6.1/Core/RAM.php#L19-L29
	# 2026-11-26 "Handle worktree-land gate timeouts cleanly and add cross-cutting boundary regressions": https://github.com/dmitry-ai/harness/issues/365
	# @used-by :func:`Df.Core.lib.cache.dfcf.dfcf()`
	# @used-by :meth:`RAM.get()`
	# @used-by :meth:`test_df_core_base.DfCoreBaseTests.test_cache_dfc_dfcf_and_ram()`
	def exists(self, k: str) -> bool:
		return k in self.__data
	# 2017-08-11
	# https://github.com/mage2pro/core/blob/11.6.1/Core/RAM.php#L31-L36
	# @used-by :func:`Df.Core.lib.cache.dfcf.dfcf()`
	# @used-by :meth:`test_df_core_base.DfCoreBaseTests.test_cache_dfc_dfcf_and_ram()`
	def get(self, k: str) -> Any:
		return self.__data[k] if self.exists(k) else None
	# 2017-08-11
	# https://github.com/mage2pro/core/blob/11.6.1/Core/RAM.php#L38-L42
	# @used-by :func:`Df.Harness.lib.cleanup_store_ops.dfh_codex_glob_scope()`
	# @used-by :func:`Df.Harness.lib.completion_core.dfh_prepare_native_scope()`
	# @used-by :func:`Df.Harness.lib.grounding.dfh_read_only_grounding()`
	# @used-by :func:`Df.Harness.lib.runtime_cache.dfh_skip_shell_violations()`
	# @used-by :func:`Df.Harness.lib.runtime_context.dfh_using()`
	# @used-by :meth:`Df.Harness.Gate.ActiveTurnPointer.ActiveTurnPointer.scoped_turn_context()`
	# @used-by :meth:`Df.Harness.Git.WorktreeCleaner.WorktreeCleaner.merged_cleanup_context()`
	# @used-by :meth:`Df.Harness.Hook.TranscriptSpanReader.TranscriptSpanReader.session()`
	# @used-by :meth:`Df.Harness.Platform.OpenCode.PreToolSnapshotCache.PreToolSnapshotCache.scoped_cache()`
	# @used-by :meth:`Df.Harness.Receipt.ExecutionReceiptRepository.ExecutionReceiptRepository.scoped_read_cache()`
	# @used-by :meth:`Df.Harness.Receipt.ExecutionReceiptRepository.ExecutionReceiptRepository.suppress_context()`
	# @used-by :meth:`Df.Harness.Tdd.CodeClassifier.CodeClassifier.scoped_scope_cache()`
	# @used-by :meth:`Df.Harness.Tdd.WorktreeScope.WorktreeScope.scoped_split_cache()`
	# @used-by :meth:`Df.Harness.TestRunner.WorkerSemaphore.WorkerSemaphore.browser_slot()`
	# @used-by :meth:`test_df_core_base.DfCoreBaseTests.test_cache_dfc_dfcf_and_ram()`
	def reset(self) -> None:
		self.__data = {}
		self.__tags = {}
	# 2017-08-10
	# https://github.com/mage2pro/core/blob/11.6.1/Core/RAM.php#L44-L65
	# @used-by :func:`Df.Core.lib.cache.dfcf.dfcf()`
	# @used-by :func:`Df.Harness.lib.cleanup_store_ops.dfh_codex_glob_scope()`
	# @used-by :func:`Df.Harness.lib.completion_core.dfh_prepare_native_scope()`
	# @used-by :func:`Df.Harness.lib.grounding.dfh_read_only_grounding()`
	# @used-by :func:`Df.Harness.lib.runtime_cache.dfh_skip_shell_violations()`
	# @used-by :func:`Df.Harness.lib.runtime_context.dfh_using()`
	# @used-by :meth:`Df.Harness.Gate.ActiveTurnPointer.ActiveTurnPointer.scoped_turn_context()`
	# @used-by :meth:`Df.Harness.Git.WorktreeCleaner.WorktreeCleaner.merged_cleanup_context()`
	# @used-by :meth:`Df.Harness.Hook.ActiveSegmentCache.ActiveSegmentCache.select_antigravity_segment()`
	# @used-by :meth:`Df.Harness.Hook.TranscriptSpanReader.TranscriptSpanReader.session()`
	# @used-by :meth:`Df.Harness.Platform.OpenCode.PreToolSnapshotCache.PreToolSnapshotCache.scoped_cache()`
	# @used-by :meth:`Df.Harness.Receipt.ExecutionReceiptRepository.ExecutionReceiptRepository.scoped_read_cache()`
	# @used-by :meth:`Df.Harness.Receipt.ExecutionReceiptRepository.ExecutionReceiptRepository.suppress_context()`
	# @used-by :meth:`Df.Harness.Tdd.CodeClassifier.CodeClassifier.scoped_scope_cache()`
	# @used-by :meth:`Df.Harness.Tdd.WorktreeScope.WorktreeScope.scoped_split_cache()`
	# @used-by :meth:`Df.Harness.TestRunner.ParallelRunner.ParallelRunner.__stop_siblings()`
	# @used-by :meth:`Df.Harness.TestRunner.SuiteRunner.SuiteRunner.__run_unittest_suite()`
	# @used-by :meth:`Df.Harness.TestRunner.WorkerSemaphore.WorkerSemaphore.browser_slot()`
	# @used-by :meth:`Df.Harness.TestRunner.WorkerSemaphore.WorkerSemaphore.slot_budget()`
	# @used-by :meth:`test_context_and_storage_determinism.ContextAndStorageDeterminismTests.test_locked_create_on_held_zero_byte_lock_waits_without_permission_error()`
	# @used-by :meth:`test_df_core_base.DfCoreBaseTests.test_cache_dfc_dfcf_and_ram()`
	# @used-by :meth:`test_registration_portability.RegistrationTests.test_slow_previous_success_does_not_erase_a_newer_failed_attempt()`
	# @used-by :meth:`test_wave1_worker_isolation.Wave1WorkerIsolationTests.test_02_worker_semaphore_fair_share_heartbeat_and_barrier()`
	def set(self, k: str, v: Any, tags: list[str] | None=None) -> Any:
		eff_tags = list(tags or ())
		if isinstance(v, ICached):
			eff_tags = eff_tags + [t for t in v.tags() if t not in eff_tags]
		self.__data[k] = v
		for tag in eff_tags:
			if tag not in self.__tags:
				self.__tags[tag] = [k]
			elif k not in self.__tags[tag]:
				self.__tags[tag].append(k)
		return v
	# 2017-08-10
	# https://github.com/mage2pro/core/blob/11.6.1/Core/RAM.php#L85-L89
	# @used-by :func:`Df.Core.lib.cache.o.df_ram()`
	@staticmethod
	def s() -> RAM:
		if None is RAM.__s:
			RAM.__s = RAM()
		return RAM.__s
