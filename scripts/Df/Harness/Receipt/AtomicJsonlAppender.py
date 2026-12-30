# 2026-12-07 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import Any
# 2026-12-27
# "Introduce RFC 8259 LF-only JsonlLineCodec across core trace readers":
# https://github.com/dmitry-ai/harness/issues/1102
from Df.Harness.Codec.JsonlLineCodec import JsonlLineCodec
import json
import os
import tempfile
import threading
import time
# 2026-12-07 "Add ExecutionReceiptRepository and migrate Issue-First gate off command regexes": https://github.com/dmitry-ai/harness/issues/565
class AtomicJsonlAppender:
	DEFAULT_MAX_BYTES = 4_194_304
	__THREAD_LOCK = threading.RLock()
	# @used-by :meth:`Df.Harness.Gate.LandedRepoResolutionSpecification.LandedRepoResolutionSpecification.mirror_landing()`
	# @used-by :meth:`Df.Harness.Gate.LandedRepoResolutionSpecification.LandedRepoResolutionSpecification.read_worktree_landings()`
	# @used-by :meth:`Df.Harness.Receipt.CrossRepoReceiptLocator.CrossRepoReceiptLocator.__dir_sig()`
	# @used-by :meth:`Df.Harness.Receipt.ExecutionReceiptRepository.ExecutionReceiptRepository.__read_records_cached()`
	# @used-by :meth:`Df.Harness.Receipt.ExecutionReceiptRepository.ExecutionReceiptRepository.has_run_id()`
	# @used-by :meth:`Df.Harness.Receipt.ExecutionReceiptRepository.ExecutionReceiptRepository.record()`
	# @used-by tests/181–200/197.py::T197::t1
	# @used-by tests/181–200/197.py::T197::t5
	# @used-by tests/181–200/197.py::T197::t6
	# @used-by tests/81–100/99.py::T99::t6
	def __init__(self, path: Path | str, *, max_bytes: int=DEFAULT_MAX_BYTES) -> None:
		self.__path = Path(path)
		self.__max_bytes = max(1, int(max_bytes))
	# @used-by :meth:`Df.Harness.Gate.LandedRepoResolutionSpecification.LandedRepoResolutionSpecification.mirror_landing()`
	# @used-by :meth:`Df.Harness.Receipt.ExecutionReceiptRepository.ExecutionReceiptRepository.record()`
	# @used-by tests/181–200/197.py::T197::t1
	# @used-by tests/181–200/197.py::T197::t5
	# @used-by tests/181–200/197.py::T197::t6
	# @used-by tests/81–100/99.py::T99::t6
	def append_line(self, record: dict[str, Any]) -> bool:
		r = False
		if self.__path.parent.is_dir():
			try:
				line = (json.dumps(record, ensure_ascii=False, separators=(',', ':')) + '\n').encode('utf-8')
				# 2026-12-31
				# "Truncate NUL tails and fsync durable JSONL appenders":
				# https://github.com/dmitry-ai/harness/issues/1436
				r = AtomicJsonlAppender.append_bytes(self.__path, line, max_bytes=self.__max_bytes, backup_path=self.backup_path())
			except OSError:
				r = False
		return r
	# @used-by :meth:`AtomicJsonlAppender.append_line()`
	# @used-by :meth:`AtomicJsonlAppender.read_records()`
	# @used-by :meth:`Df.Harness.Receipt.CrossRepoReceiptLocator.CrossRepoReceiptLocator.__dir_sig()`
	# @used-by :meth:`Df.Harness.Receipt.ExecutionReceiptRepository.ExecutionReceiptRepository.__read_records_cached()`
	def backup_path(self) -> Path:
		return self.__path.with_name(self.__path.name + '.1')
	# @used-by :meth:`Df.Harness.Gate.LandedRepoResolutionSpecification.LandedRepoResolutionSpecification.read_worktree_landings()`
	# @used-by :meth:`Df.Harness.Receipt.ExecutionReceiptRepository.ExecutionReceiptRepository.__read_records_cached()`
	# @used-by :meth:`Df.Harness.Receipt.ExecutionReceiptRepository.ExecutionReceiptRepository.has_run_id()`
	# @used-by tests/181–200/197.py::T197::t1
	# @used-by tests/181–200/197.py::T197::t5
	# @used-by tests/181–200/197.py::T197::t6
	# @used-by tests/81–100/99.py::T99::t6
	def read_records(self) -> list[dict[str, Any]]:
		return AtomicJsonlAppender.__read_single(self.backup_path()) + AtomicJsonlAppender.__read_single(self.__path)
	# @used-by :meth:`AtomicJsonlAppender.append_bytes()`
	# @used-by :meth:`AtomicJsonlAppender.rotate_locked()`
	@staticmethod
	def __lock_fd(fd: int, timeout: float=2.0) -> bool:
		# 2026-12-31
		# "Truncate NUL tails and fsync durable JSONL appenders":
		# https://github.com/dmitry-ai/harness/issues/1436
		locked, deadline, delay = (False, time.monotonic() + timeout, 0.002)
		while True:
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
				if time.monotonic() >= deadline:
					break
				time.sleep(delay)
				delay = min(0.05, delay * 2.0)
		return locked
	# @used-by :meth:`AtomicJsonlAppender.read_records()`
	@staticmethod
	def __read_single(path: Path) -> list[dict[str, Any]]:
		r: list[dict[str, Any]] = []
		if path.is_file():
			# 2026-12-27
			# "Introduce RFC 8259 LF-only JsonlLineCodec across core trace readers":
			# https://github.com/dmitry-ai/harness/issues/1102
			try:
				raw = path.read_bytes().decode('utf-8-sig', errors='replace')
			except OSError:
				raw = ''
			for line in JsonlLineCodec.split_lines(raw):
				# 2026-12-31
				# "Truncate NUL tails and fsync durable JSONL appenders":
				# https://github.com/dmitry-ai/harness/issues/1436
				cleaned = line.strip('\x00')
				if cleaned.strip():
					try:
						obj = json.loads(cleaned)
					except ValueError:
						obj = None
					if isinstance(obj, dict):
						r.append(obj)
		return r
	# 2026-12-31
	# "Truncate NUL tails and fsync durable JSONL appenders":
	# https://github.com/dmitry-ai/harness/issues/1436
	# @used-by :meth:`AtomicJsonlAppender.append_bytes()`
	# @used-by :meth:`AtomicJsonlAppender.rotate_locked()`
	@staticmethod
	def __rotate_under_lock(path: Path, max_bytes: int | None, backup_path: Path | None) -> bool:
		r = False
		if None is not max_bytes and None is not backup_path:
			try:
				if path.is_file() and max_bytes <= path.stat().st_size:
					for attempt in range(5):
						try:
							os.replace(path, backup_path)
							r = True
							break
						except PermissionError:
							if 4 == attempt:
								break
							time.sleep(0.005 * (attempt + 1))
			except OSError:
				r = False
		return r
	# @used-by :meth:`AtomicJsonlAppender.append_bytes()`
	# @used-by :meth:`AtomicJsonlAppender.rotate_locked()`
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
	# 2026-12-31
	# "Truncate NUL tails and fsync durable JSONL appenders":
	# https://github.com/dmitry-ai/harness/issues/1436
	# @used-by :meth:`AtomicJsonlAppender.append_bytes()`
	@staticmethod
	def __write_data_locked(path: Path, line: bytes) -> None:
		flags = os.O_RDWR | os.O_CREAT | getattr(os, 'O_BINARY', 0)
		fd = os.open(str(path), flags, 0o666)
		try:
			AtomicJsonlAppender.truncate_nul_tail(fd)
			os.lseek(fd, 0, os.SEEK_END)
			os.write(fd, line)
			AtomicJsonlAppender.fsync_if_durable(fd, path)
		finally:
			os.close(fd)
	# 2026-12-31
	# "Truncate NUL tails and fsync durable JSONL appenders":
	# https://github.com/dmitry-ai/harness/issues/1436
	# @used-by :meth:`AtomicJsonlAppender.append_line()`
	# @used-by :meth:`Df.Harness.Perf.HookTimingLogRepository.HookTimingLogRepository.append_record()`
	@staticmethod
	def append_bytes(path: Path, line: bytes, *, max_bytes: int | None=None, backup_path: Path | None=None) -> bool:
		flags = os.O_RDWR | os.O_CREAT | getattr(os, 'O_BINARY', 0)
		r = False
		with AtomicJsonlAppender.__THREAD_LOCK:
			lfd = os.open(str(AtomicJsonlAppender.lock_path(path)), flags, 0o666)
			try:
				if AtomicJsonlAppender.__lock_fd(lfd):
					try:
						AtomicJsonlAppender.__rotate_under_lock(path, max_bytes, backup_path)
						AtomicJsonlAppender.__write_data_locked(path, line)
						r = True
					finally:
						AtomicJsonlAppender.__unlock_fd(lfd)
			finally:
				os.close(lfd)
		return r
	# 2026-12-31
	# "Truncate NUL tails and fsync durable JSONL appenders":
	# https://github.com/dmitry-ai/harness/issues/1436
	# @used-by :meth:`AtomicJsonlAppender.__write_data_locked()`
	# @used-by :meth:`Df.Harness.Hook.TraceStepJournal.TraceStepJournal.__write_delta_locked()`
	@staticmethod
	def fsync_if_durable(fd: int, path: Path) -> None:
		skip = False
		if '1' == os.environ.get('HARNESS_TEST_NO_FSYNC'):
			try:
				skip = path.resolve().is_relative_to(Path(tempfile.gettempdir()).resolve())
			except (OSError, ValueError):
				skip = False
		if not skip:
			os.fsync(fd)
	# 2026-12-31
	# "Truncate NUL tails and fsync durable JSONL appenders":
	# https://github.com/dmitry-ai/harness/issues/1436
	# @used-by :meth:`AtomicJsonlAppender.append_bytes()`
	# @used-by :meth:`AtomicJsonlAppender.rotate_locked()`
	# @used-by tests/181–200/197.py::T197::t5
	@staticmethod
	def lock_path(path: Path) -> Path:
		return path.with_name(path.name + '.lock')
	# 2026-12-31
	# "Truncate NUL tails and fsync durable JSONL appenders":
	# https://github.com/dmitry-ai/harness/issues/1436
	# @used-by :meth:`Df.Harness.Perf.HookTimingLogRepository.HookTimingLogRepository.rotate_if_needed()`
	@staticmethod
	def rotate_locked(path: Path, max_bytes: int, backup_path: Path) -> bool:
		flags = os.O_RDWR | os.O_CREAT | getattr(os, 'O_BINARY', 0)
		r = False
		with AtomicJsonlAppender.__THREAD_LOCK:
			lfd = os.open(str(AtomicJsonlAppender.lock_path(path)), flags, 0o666)
			try:
				if AtomicJsonlAppender.__lock_fd(lfd):
					try:
						r = AtomicJsonlAppender.__rotate_under_lock(path, max_bytes, backup_path)
					finally:
						AtomicJsonlAppender.__unlock_fd(lfd)
			finally:
				os.close(lfd)
		return r
	# 2026-12-31
	# "Truncate NUL tails and fsync durable JSONL appenders":
	# https://github.com/dmitry-ai/harness/issues/1436
	# @used-by :meth:`AtomicJsonlAppender.__write_data_locked()`
	@staticmethod
	def truncate_nul_tail(fd: int) -> int:
		size = os.lseek(fd, 0, os.SEEK_END)
		end, tail_nl = (size, True)
		while 0 < end:
			start = max(0, end - 8192)
			os.lseek(fd, start, os.SEEK_SET)
			chunk = os.read(fd, end - start)
			if not chunk:
				break
			trimmed = chunk.rstrip(b'\x00')
			end = start + len(trimmed)
			if trimmed:
				tail_nl = b'\n' == trimmed[-1:]
				break
		if end < size:
			os.ftruncate(fd, end)
			if 0 < end and (not tail_nl):
				os.lseek(fd, end, os.SEEK_SET)
				os.write(fd, b'\n')
		return end
