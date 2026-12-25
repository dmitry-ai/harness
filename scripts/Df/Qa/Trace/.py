# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from typing import Any, Iterator
from Df.Core.lib.array.clean.filter import df_filter_tail
from Df.Core.lib.array.map import df_map
from Df.Core.lib.text.starts_ends import df_starts_with
from Df.Qa.lib.bt.entry import df_bt_entry_file
from Df.Qa.lib.bt.filter import df_bt_filter_head
# 2026-11-26 "Port Df/Qa classes and validation libraries": https://github.com/dmitry-ai/harness/issues/325
# 2020-02-27 Filtered iterable collection of backtrace Frame objects.
# https://github.com/mage2pro/core/blob/11.6.1/Qa/Trace.php#L6-L65
class Trace:
	# 2020-02-27 Filter leading internal error frames and trailing archive frames, wrapping the rest in Frame.
	# https://github.com/mage2pro/core/blob/11.6.1/Qa/Trace.php#L13-L39
	# @used-by :func:`Df.Qa.lib.bt.log.df_bt_s()`
	# @used-by :meth:`Df.Qa.Failure.Failure._postface()`
	# @used-by :meth:`test_df_qa.TestDfQa.test_trace_and_failure()`
	def __init__(self, ff: list[dict[str, Any]]) -> None:
		from Df.Qa.Trace.Frame import Frame
		# 2024-03-04 "Skip the leading `df_error()` from the logged backtraces": https://github.com/mage2pro/core/issues/355
		# 2023-07-26 "Skip the leading `df_error_create()` from the logged backtraces": https://github.com/mage2pro/core/issues/262
		# 2023-07-27 "Skip the leading `df_log()` from the logged backtraces": https://github.com/mage2pro/core/issues/284
		ff = df_bt_filter_head(ff, ['df_error', 'df_error_create', 'df_log'])
		# 2017-07-01 Strip trailing archive frames (e.g. phar://) that may carry binary artifacts.
		# 2023-07-26 "Implement `df_filter_tail()`": https://github.com/mage2pro/core/issues/263
		ff = list(df_filter_tail(ff, lambda f: df_starts_with(df_bt_entry_file(f), 'phar://')))
		self.__frames: list[Any] = list(df_map(ff, lambda f: Frame.i(f)))
	# 2020-02-27
	# https://github.com/mage2pro/core/blob/11.6.1/Qa/Trace.php#L55
	# @used-by :meth:`Formatter.Formatter.__format()`
	# @used-by :meth:`test_df_qa.TestDfQa.test_trace_and_failure()`
	def __iter__(self) -> Iterator[Any]:
		return self.getIterator()
	# 2020-02-27
	# https://github.com/mage2pro/core/blob/11.6.1/Qa/Trace.php#L47
	# @used-by :meth:`test_df_qa.TestDfQa.test_trace_and_failure()`
	def __len__(self) -> int:
		return self.count()
	# 2020-02-27
	# https://github.com/mage2pro/core/blob/11.6.1/Qa/Trace.php#L47
	# @used-by :meth:`Trace.__len__()`
	def count(self) -> int:
		return len(self.__frames)
	# 2020-02-27
	# https://github.com/mage2pro/core/blob/11.6.1/Qa/Trace.php#L55
	# @used-by :meth:`Trace.__iter__()`
	def getIterator(self) -> Iterator[Any]:
		return iter(self.__frames)