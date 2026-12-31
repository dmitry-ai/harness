# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Core.lib.state import df_is_windows
import os
import tempfile
import time
# 2026-11-26 "Move turn lifecycle subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/383
class AtomicWriter:
	# @used-by :func:`Df.Harness.lib.storage.dfh_create_bytes()`
	# @used-by :func:`Df.Harness.lib.storage.dfh_replace_bytes()`
	# @used-by :meth:`Df.Harness.Config.LkgConfigHealer.LkgConfigHealer.__repair_one_tracked()`
	# @used-by :meth:`Df.Harness.Config.LkgConfigHealer.LkgConfigHealer.load_json_with_heal()`
	# @used-by :meth:`Df.Harness.Gate.ActiveTurnPointer.ActiveTurnPointer.__atomic_write_json()`
	# @used-by :meth:`Df.Harness.Receipt.PerTestDurationPlugin.PerTestDurationPlugin.write_records_shard()`
	# @used-by tests/161–180/180.py::T180::t5
	# @used-by tests/181–200/181.py::T181::t6
	# @used-by tests/81–100/85.py::T85::t12
	# @used-by tests/81–100/87.py::T87::t7
	def __init__(self, path: str | Path, data: bytes, *, mode: str='replace') -> None:
		self.__path = Path(path)
		self.__data = data
		self.__mode = mode
	# @used-by :meth:`AtomicWriter.run()`
	def __commit(self, temp: Path, target: Path) -> None:
		if 'create' == self.__mode:
			(os.rename if df_is_windows() else os.link)(temp, target)
		else:
			for attempt in range(10):
				try:
					os.replace(temp, target)
					break
				except PermissionError:
					if 9 == attempt:
						raise
					time.sleep(0.025)
	# @used-by :meth:`AtomicWriter.run()`
	def __should_skip_fsync(self) -> bool:
		r = False
		if '1' == os.environ.get('HARNESS_TEST_NO_FSYNC'):
			try:
				r = self.__path.resolve().is_relative_to(Path(tempfile.gettempdir()).resolve())
			except (OSError, ValueError):
				r = False
		return r
	# @used-by :func:`Df.Harness.lib.storage.dfh_create_bytes()`
	# @used-by :func:`Df.Harness.lib.storage.dfh_replace_bytes()`
	# @used-by :meth:`Df.Harness.Config.LkgConfigHealer.LkgConfigHealer.__repair_one_tracked()`
	# @used-by :meth:`Df.Harness.Config.LkgConfigHealer.LkgConfigHealer.load_json_with_heal()`
	# @used-by :meth:`Df.Harness.Gate.ActiveTurnPointer.ActiveTurnPointer.__atomic_write_json()`
	# @used-by :meth:`Df.Harness.Receipt.PerTestDurationPlugin.PerTestDurationPlugin.write_records_shard()`
	def run(self) -> None:
		self.__path.parent.mkdir(parents=True, exist_ok=True)
		if 'create' == self.__mode or (not self.__path.is_file()) or self.__path.read_bytes() != self.__data:
			fd, name = tempfile.mkstemp(prefix=f'.{self.__path.name}.', dir=self.__path.parent)
			temp = Path(name)
			try:
				with os.fdopen(fd, 'wb') as stream:
					stream.write(self.__data)
					stream.flush()
					if not self.__should_skip_fsync():
						os.fsync(stream.fileno())
				self.__commit(temp, self.__path)
			finally:
				temp.unlink(missing_ok=True)
