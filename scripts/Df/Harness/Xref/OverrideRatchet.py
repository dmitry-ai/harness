# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Collection, Mapping, Sequence
# 2026-12-27
# "Ratchet untouched legacy override methods in Xref check_file_local":
# https://github.com/dmitry-ai/harness/issues/1118
class OverrideRatchet:
	# 2026-12-27
	# "Ratchet untouched legacy override methods in Xref check_file_local":
	# https://github.com/dmitry-ai/harness/issues/1118
	# @used-by :meth:`Df.Harness.Xref.Java.Syncer.Syncer.check_file_local()`
	# @used-by :meth:`Df.Harness.Xref.Js.Syncer.Syncer.check_file_local()`
	# @used-by :meth:`Df.Harness.Xref.Php.Syncer.Syncer.check_file_local()`
	# @used-by :meth:`Df.Harness.Xref.Python.Syncer.Syncer.check_file_local()`
	@staticmethod
	def is_untouched_override(key: str, cur_slice: tuple[str, ...], base_slices: Mapping[str, Collection[tuple[str, ...]]], *, strict_existing: bool) -> bool:
		return (not strict_existing) and cur_slice in base_slices.get(key, ())
	# 2026-12-27
	# "Ratchet untouched legacy override methods in Xref check_file_local":
	# https://github.com/dmitry-ai/harness/issues/1118
	# @used-by :meth:`Df.Harness.Xref.Java.Syncer.Syncer.__build_baseline_slices()`
	# @used-by :meth:`Df.Harness.Xref.Java.Syncer.Syncer.check_file_local()`
	# @used-by :meth:`Df.Harness.Xref.Js.Syncer.Syncer.__build_baseline_slices()`
	# @used-by :meth:`Df.Harness.Xref.Js.Syncer.Syncer.check_file_local()`
	# @used-by :meth:`Df.Harness.Xref.Php.Syncer.Syncer.__build_baseline_slices()`
	# @used-by :meth:`Df.Harness.Xref.Php.Syncer.Syncer.check_file_local()`
	# @used-by :meth:`Df.Harness.Xref.Python.Syncer.Syncer.__build_baseline_slices()`
	# @used-by :meth:`Df.Harness.Xref.Python.Syncer.Syncer.check_file_local()`
	@staticmethod
	def slice_symbol(lines: Sequence[str], start_line: int, end_line: int) -> tuple[str, ...]:
		lo = max(0, int(start_line) - 1)
		hi = min(len(lines), max(lo, int(end_line)))
		return tuple(lines[lo:hi])