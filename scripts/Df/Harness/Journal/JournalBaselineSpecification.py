# 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any
import hashlib
import re
# 2026-12-31
# "Verify pre-existing journal baseline integrity in StopChecksGate":
# https://github.com/dmitry-ai/harness/issues/1535
class JournalBaselineSpecification:
	__BUCKET_RE = re.compile(r'^(\d+)[-–](\d+)$')
	__BUCKET_SIZE = 20
	__RANGE_SEP = '–'
	__V1_PAIR = ('req', 'res')
	__V2_PAIR = ('≻', '≺')
	# 2026-12-31
	# "Verify pre-existing journal baseline integrity in StopChecksGate":
	# https://github.com/dmitry-ai/harness/issues/1535
	# @used-by :meth:`JournalBaselineSpecification.capture()`
	@classmethod
	def __active_dirs(cls, side_dir: Path, reserved: set[int]) -> list[Path]:
		r: list[Path] = []
		if side_dir.is_dir():
			buckets = sorted((c for c in side_dir.iterdir() if c.is_dir() and cls.__BUCKET_RE.fullmatch(c.name)), key=lambda p: int(p.name.replace('–', '-').split('-', 1)[0]))
			seen = {side_dir, *buckets[-2:], *(side_dir / cls.__bucket_name(st) for st in reserved if int is type(st) and 1 <= st)}
			r = sorted((d for d in seen if d.is_dir()), key=lambda p: p.as_posix())
		return r
	# 2026-12-31
	# "Verify pre-existing journal baseline integrity in StopChecksGate":
	# https://github.com/dmitry-ai/harness/issues/1535
	# @used-by :meth:`JournalBaselineSpecification.__active_dirs()`
	@classmethod
	def __bucket_name(cls, step: int) -> str:
		start = ((step - 1) // cls.__BUCKET_SIZE) * cls.__BUCKET_SIZE + 1
		return f'{start}{cls.__RANGE_SEP}{start + cls.__BUCKET_SIZE - 1}'
	# 2026-12-31
	# "Verify pre-existing journal baseline integrity in StopChecksGate":
	# https://github.com/dmitry-ai/harness/issues/1535
	# @used-by :meth:`JournalBaselineSpecification.verify()`
	@classmethod
	def __check_entry(cls, jdir: Path, rel: str, meta: Any, exempt: set[int]) -> str | None:
		r: str | None = None
		if isinstance(meta, Mapping) and meta.get('step') not in exempt:
			fp = jdir / rel
			try:
				st = fp.stat() if fp.is_file() else None
			except OSError:
				st = None
			if None is st:
				r = f'Pre-existing journal entry deleted: {rel}'
			elif st.st_size != meta.get('size'):
				r = f'Pre-existing journal entry modified: {rel}'
			elif st.st_mtime_ns != meta.get('mtime_ns') and (not meta.get('sha256') or cls.__file_sha256(fp) != meta.get('sha256')):
				r = f'Pre-existing journal entry modified: {rel}'
		return r
	# 2026-12-31
	# "Verify pre-existing journal baseline integrity in StopChecksGate":
	# https://github.com/dmitry-ai/harness/issues/1535
	# @used-by :meth:`JournalBaselineSpecification.verify()`
	@staticmethod
	def __committed_steps(state: Mapping[str, Any]) -> set[int]:
		return {s for slot in ('prepared', 'journal_record', 'delivery') if isinstance(rec := state.get(slot), Mapping) and isinstance(rec.get('journal_steps'), list) for s in rec['journal_steps'] if int is type(s) and 1 <= s}
	# 2026-12-31
	# "Verify pre-existing journal baseline integrity in StopChecksGate":
	# https://github.com/dmitry-ai/harness/issues/1535
	# @used-by :meth:`JournalBaselineSpecification.__check_entry()`
	# @used-by :meth:`JournalBaselineSpecification.__scan_dir()`
	@staticmethod
	def __file_sha256(path: Path) -> str | None:
		try:
			r: str | None = hashlib.sha256(path.read_bytes()).hexdigest()
		except OSError:
			r = None
		return r
	# 2026-12-31
	# "Verify pre-existing journal baseline integrity in StopChecksGate":
	# https://github.com/dmitry-ai/harness/issues/1535
	# @used-by :meth:`JournalBaselineSpecification.__scan_dir()`
	@staticmethod
	def __is_step_md(path: Path) -> bool:
		return path.is_file() and '.md' == path.suffix.lower() and path.stem.isascii() and path.stem.isdigit() and 1 <= int(path.stem)
	# 2026-12-31
	# "Verify pre-existing journal baseline integrity in StopChecksGate":
	# https://github.com/dmitry-ai/harness/issues/1535
	# @used-by :meth:`JournalBaselineSpecification.capture()`
	@classmethod
	def __pair_dirs(cls, jdir: Path) -> tuple[Path, Path]:
		has_v2 = (jdir / cls.__V2_PAIR[0]).is_dir() or (jdir / cls.__V2_PAIR[1]).is_dir()
		has_v1 = (jdir / cls.__V1_PAIR[0]).is_dir() or (jdir / cls.__V1_PAIR[1]).is_dir()
		pair = cls.__V1_PAIR if has_v1 and (not has_v2) else cls.__V2_PAIR
		return (jdir / pair[0], jdir / pair[1])
	# 2026-12-31
	# "Verify pre-existing journal baseline integrity in StopChecksGate":
	# https://github.com/dmitry-ai/harness/issues/1535
	# @used-by :meth:`JournalBaselineSpecification.capture()`
	@classmethod
	def __scan_dir(cls, eff: Path, folder: Path, reserved: set[int], entries: dict[str, dict[str, Any]]) -> None:
		for fp in sorted(folder.iterdir(), key=lambda p: p.name):
			if cls.__is_step_md(fp) and int(fp.stem) not in reserved:
				try:
					st = fp.stat()
				except OSError:
					continue
				sha = cls.__file_sha256(fp)
				if None is not sha:
					entries[fp.relative_to(eff).as_posix()] = {'mtime_ns': st.st_mtime_ns, 'sha256': sha, 'size': st.st_size, 'step': int(fp.stem)}
	# 2026-12-31
	# "Verify pre-existing journal baseline integrity in StopChecksGate":
	# https://github.com/dmitry-ai/harness/issues/1535
	# @used-by :func:`Df.Harness.lib.journal_integrity_ops.dfh_sync_begin_turn_state()`
	# @used-by tests/221–240/224.py::T224::t1
	# @used-by tests/221–240/224.py::T224::t3
	# @used-by tests/221–240/224.py::T224::t4
	# @used-by tests/221–240/224.py::T224::t5
	@classmethod
	def capture(cls, jdir: Path, *, reserved_steps: Iterable[int]=()) -> dict[str, Any]:
		eff = Path(jdir).resolve()
		reserved = {s for s in (reserved_steps or ()) if int is type(s) and 1 <= s}
		entries: dict[str, dict[str, Any]] = {}
		for side_dir in cls.__pair_dirs(eff):
			for folder in cls.__active_dirs(side_dir, reserved):
				cls.__scan_dir(eff, folder, reserved, entries)
		return {'entries': entries, 'journal_dir': eff.as_posix()}
	# 2026-12-31
	# "Verify pre-existing journal baseline integrity in StopChecksGate":
	# https://github.com/dmitry-ai/harness/issues/1535
	# @used-by :meth:`Df.Harness.Gate.StopChecksGate.StopChecksGate.__check_journal_integrity()`
	# @used-by tests/221–240/224.py::T224::t3
	# @used-by tests/221–240/224.py::T224::t4
	@classmethod
	def verify(cls, state: Mapping[str, Any]) -> list[str]:
		base = state.get('journal_baseline')
		r: list[str] = []
		if isinstance(base, Mapping) and base.get('journal_dir') and isinstance(base.get('entries'), Mapping):
			exempt = cls.__committed_steps(state) | {s for s in (state.get('reserved_journal_steps') or ()) if int is type(s) and 1 <= s}
			jdir = Path(str(base['journal_dir']))
			r = [err for rel, meta in sorted(base['entries'].items()) if None is not (err := cls.__check_entry(jdir, str(rel), meta, exempt))]
		return r