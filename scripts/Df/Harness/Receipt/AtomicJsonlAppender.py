# 2026-12-07 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import Any
import json
import os
import threading
import time
# 2026-12-07 "Add ExecutionReceiptRepository and migrate Issue-First gate off command regexes": https://github.com/dmitry-ai/harness/issues/565
class AtomicJsonlAppender:
	DEFAULT_MAX_BYTES = 4_194_304
	__THREAD_LOCK = threading.RLock()
	# @used-by :meth:`Df.Harness.Issue.IssueFirstCheckpointStore.IssueFirstCheckpointStore.__receipts_sig()`
	# @used-by :meth:`Df.Harness.Receipt.ExecutionReceiptRepository.ExecutionReceiptRepository.__read_records_cached()`
	# @used-by :meth:`Df.Harness.Receipt.ExecutionReceiptRepository.ExecutionReceiptRepository.has_run_id()`
	# @used-by :meth:`Df.Harness.Receipt.ExecutionReceiptRepository.ExecutionReceiptRepository.record()`
	# @used-by :meth:`Df.Harness.Tdd.TddCheckpointProjection.TddCheckpointProjection.__receipts_sig()`
	# @used-by :meth:`test_execution_receipts_issue_first.TestExecutionReceiptsIssueFirst.test_atomic_appender_rotation_concurrency_and_no_stray_dir()`
	# @used-by :meth:`test_opencode_pretool_latency_and_cache.OpenCodePreToolLatencyAndCacheTests.test_02_scoped_receipt_cache_reads_jsonl_once_and_invalidates_on_append()`
	# @used-by :meth:`test_opencode_pretool_latency_and_cache.OpenCodePreToolLatencyAndCacheTests.test_06_f2_receipt_cache_invalidates_when_backup_file_changes()`
	# @used-by :meth:`test_watchdog_worktree_self_repair_and_quota.WatchdogWorktreeSelfRepairAndQuotaTests.test_04_subagent_concurrency_harness_self_repair_quota_carveout()`
	def __init__(self, path: Path | str, *, max_bytes: int=DEFAULT_MAX_BYTES) -> None:
		self.__path = Path(path)
		self.__max_bytes = max(1, int(max_bytes))
	# @used-by :meth:`AtomicJsonlAppender.append_line()`
	def __append_locked(self, line: bytes) -> bool:
		self.__rotate_if_needed()
		flags = os.O_WRONLY | os.O_CREAT | os.O_APPEND | getattr(os, 'O_BINARY', 0)
		fd = os.open(str(self.__path), flags, 0o666)
		r = False
		try:
			if AtomicJsonlAppender.__lock_fd(fd):
				try:
					os.lseek(fd, 0, os.SEEK_END)
					os.write(fd, line)
					r = True
				finally:
					AtomicJsonlAppender.__unlock_fd(fd)
		finally:
			os.close(fd)
		return r
	# @used-by :meth:`AtomicJsonlAppender.__append_locked()`
	@staticmethod
	def __lock_fd(fd: int) -> bool:
		locked = False
		for _ in range(25):
			try:
				if 'nt' == os.name:
					import msvcrt
					os.lseek(fd, 0, os.SEEK_SET)
					msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
				else:
					import fcntl
					fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
				locked = True
				break
			except OSError:
				time.sleep(0.002)
		return locked
	# @used-by :meth:`AtomicJsonlAppender.read_records()`
	@staticmethod
	def __read_single(path: Path) -> list[dict[str, Any]]:
		r: list[dict[str, Any]] = []
		if path.is_file():
			try:
				raw = path.read_text(encoding='utf-8', errors='replace')
			except OSError:
				raw = ''
			for line in raw.splitlines():
				if line.strip():
					try:
						obj = json.loads(line)
					except ValueError:
						obj = None
					if isinstance(obj, dict):
						r.append(obj)
		return r
	# @used-by :meth:`AtomicJsonlAppender.__append_locked()`
	def __rotate_if_needed(self) -> None:
		try:
			if self.__path.is_file() and self.__max_bytes <= self.__path.stat().st_size:
				os.replace(self.__path, self.backup_path())
		except OSError:
			pass
	# @used-by :meth:`AtomicJsonlAppender.__append_locked()`
	@staticmethod
	def __unlock_fd(fd: int) -> None:
		try:
			if 'nt' == os.name:
				import msvcrt
				os.lseek(fd, 0, os.SEEK_SET)
				msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
			else:
				import fcntl
				fcntl.flock(fd, fcntl.LOCK_UN)
		except OSError:
			pass
	# @used-by :meth:`Df.Harness.Receipt.ExecutionReceiptRepository.ExecutionReceiptRepository.record()`
	# @used-by :meth:`test_execution_receipts_issue_first.TestExecutionReceiptsIssueFirst.test_atomic_appender_rotation_concurrency_and_no_stray_dir()`
	# @used-by :meth:`test_opencode_pretool_latency_and_cache.OpenCodePreToolLatencyAndCacheTests.test_02_scoped_receipt_cache_reads_jsonl_once_and_invalidates_on_append()`
	# @used-by :meth:`test_watchdog_worktree_self_repair_and_quota.WatchdogWorktreeSelfRepairAndQuotaTests.test_04_subagent_concurrency_harness_self_repair_quota_carveout()`
	def append_line(self, record: dict[str, Any]) -> bool:
		r = False
		if self.__path.parent.is_dir():
			try:
				line = (json.dumps(record, ensure_ascii=False, separators=(',', ':')) + '\n').encode('utf-8')
				with AtomicJsonlAppender.__THREAD_LOCK:
					r = self.__append_locked(line)
			except OSError:
				r = False
		return r
	# @used-by :meth:`AtomicJsonlAppender.__rotate_if_needed()`
	# @used-by :meth:`AtomicJsonlAppender.read_records()`
	# @used-by :meth:`Df.Harness.Issue.IssueFirstCheckpointStore.IssueFirstCheckpointStore.__receipts_sig()`
	# @used-by :meth:`Df.Harness.Receipt.ExecutionReceiptRepository.ExecutionReceiptRepository.__read_records_cached()`
	# @used-by :meth:`Df.Harness.Tdd.TddCheckpointProjection.TddCheckpointProjection.__receipts_sig()`
	# @used-by :meth:`test_opencode_pretool_latency_and_cache.OpenCodePreToolLatencyAndCacheTests.test_06_f2_receipt_cache_invalidates_when_backup_file_changes()`
	def backup_path(self) -> Path:
		return self.__path.with_name(self.__path.name + '.1')
	# @used-by :meth:`Df.Harness.Receipt.ExecutionReceiptRepository.ExecutionReceiptRepository.__read_records_cached()`
	# @used-by :meth:`Df.Harness.Receipt.ExecutionReceiptRepository.ExecutionReceiptRepository.has_run_id()`
	# @used-by :meth:`test_execution_receipts_issue_first.TestExecutionReceiptsIssueFirst.test_atomic_appender_rotation_concurrency_and_no_stray_dir()`
	# @used-by :meth:`test_opencode_pretool_latency_and_cache.OpenCodePreToolLatencyAndCacheTests.test_02_scoped_receipt_cache_reads_jsonl_once_and_invalidates_on_append()`
	def read_records(self) -> list[dict[str, Any]]:
		return AtomicJsonlAppender.__read_single(self.backup_path()) + AtomicJsonlAppender.__read_single(self.__path)
