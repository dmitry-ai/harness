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
	def __check_entry(cls, ctx: dict[str, Any], rel: str, meta: Any) -> str | None:
		r: str | None = None
		# 2027-01-01 "Accept admitted concurrent journal updates in JournalBaselineSpecification":
		# https://github.com/dmitry-ai/harness/issues/1645
		if isinstance(meta, Mapping) and meta.get('step') not in ctx['exempt']:
			fp = ctx['jdir'] / rel
			st = cls.__stat_file(fp)
			if None is st:
				r = f'Pre-existing journal entry deleted: {rel}'
			elif st.st_size != meta.get('size') or st.st_mtime_ns != meta.get('mtime_ns'):
				r = cls.__verify_modified_entry(ctx, fp, rel, meta)
		return r
	# 2026-12-31
	# "Verify pre-existing journal baseline integrity in StopChecksGate":
	# https://github.com/dmitry-ai/harness/issues/1535
	# @used-by :meth:`JournalBaselineSpecification.verify()`
	@staticmethod
	def __committed_steps(state: Mapping[str, Any]) -> set[int]:
		return {s for slot in ('prepared', 'journal_record', 'delivery') if isinstance(rec := state.get(slot), Mapping) and isinstance(rec.get('journal_steps'), list) for s in rec['journal_steps'] if int is type(s) and 1 <= s}
	# 2027-01-01 "Accept admitted concurrent journal updates in JournalBaselineSpecification":
	# https://github.com/dmitry-ai/harness/issues/1645
	# @used-by :meth:`JournalBaselineSpecification.__matches_admitted_group()`
	@classmethod
	def __entry_sha_matches_group(cls, side: str, step: int, grp: Mapping[str, Any], actual_sha: str) -> bool:
		if side in ('≺', 'res'):
			r = actual_sha == grp.get('response_sha256')
		elif side in ('≻', 'req'):
			r = cls.__request_sha_matches(step, grp, actual_sha)
		else:
			r = False
		return r
	# 2026-12-31
	# "Verify pre-existing journal baseline integrity in StopChecksGate":
	# https://github.com/dmitry-ai/harness/issues/1535
	# @used-by :meth:`JournalBaselineSpecification.__scan_dir()`
	# @used-by :meth:`JournalBaselineSpecification.__verify_modified_entry()`
	@staticmethod
	def __file_sha256(path: Path) -> str | None:
		try:
			r: str | None = hashlib.sha256(path.read_bytes()).hexdigest()
		except OSError:
			r = None
		return r
	# 2027-01-01 "Accept admitted concurrent journal updates in JournalBaselineSpecification":
	# https://github.com/dmitry-ai/harness/issues/1645
	# @used-by :meth:`JournalBaselineSpecification.__verify_group_admission()`
	@staticmethod
	def __group_shape_ok(grp: Mapping[str, Any]) -> bool:
		reqs, rids, steps = (grp.get('requests'), grp.get('request_ids'), grp.get('steps'))
		if not (isinstance(reqs, list) and isinstance(steps, list) and len(reqs) == len(steps)):
			r = False
		else:
			r = (None is rids or (isinstance(rids, list) and len(rids) == len(reqs))) and all((isinstance(grp.get(k), str) for k in ('response_sha256', 'turn')))
		return r
	# 2027-01-01 "Accept admitted concurrent journal updates in JournalBaselineSpecification":
	# https://github.com/dmitry-ai/harness/issues/1645
	# @used-by :meth:`JournalBaselineSpecification.__load_complete_groups()`
	@staticmethod
	def __index_group_steps(grp: dict[str, Any], by_step: dict[int, list[dict[str, Any]]]) -> None:
		for st in grp['steps']:
			if int is type(st) and 1 <= st:
				by_step.setdefault(st, []).append(grp)
	# 2026-12-31
	# "Verify pre-existing journal baseline integrity in StopChecksGate":
	# https://github.com/dmitry-ai/harness/issues/1535
	# @used-by :meth:`JournalBaselineSpecification.__scan_dir()`
	@staticmethod
	def __is_step_md(path: Path) -> bool:
		return path.is_file() and '.md' == path.suffix.lower() and path.stem.isascii() and path.stem.isdigit() and 1 <= int(path.stem)
	# 2027-01-01 "Accept admitted concurrent journal updates in JournalBaselineSpecification":
	# https://github.com/dmitry-ai/harness/issues/1645
	# @used-by :meth:`JournalBaselineSpecification.__matches_admitted_group()`
	# @uses :func:`Df.Harness.lib.journal_core.dfh_state_dir()`
	@classmethod
	def __load_complete_groups(cls, ctx: dict[str, Any]) -> dict[int, list[dict[str, Any]]]:
		cached = ctx.get('groups')
		if None is not cached:
			r: dict[int, list[dict[str, Any]]] = cached
		else:
			from Df.Harness.lib.journal_core import dfh_state_dir
			import json
			by_step: dict[int, list[dict[str, Any]]] = {}
			gdir = dfh_state_dir(ctx['jdir']) / 'answer-groups'
			if gdir.is_dir():
				for gf in sorted(gdir.glob('*.json')):
					if None is not (grp := cls.__read_complete_group(gf, json.loads)):
						cls.__index_group_steps(grp, by_step)
			ctx['groups'] = by_step
			r = by_step
		return r
	# 2027-01-01 "Accept admitted concurrent journal updates in JournalBaselineSpecification":
	# https://github.com/dmitry-ai/harness/issues/1645
	# @used-by :meth:`JournalBaselineSpecification.__verify_modified_entry()`
	@classmethod
	def __matches_admitted_group(cls, ctx: dict[str, Any], rel: str, step: Any, actual_sha: str) -> bool:
		r = False
		if int is type(step):
			side = rel.split('/', 1)[0]
			for grp in cls.__load_complete_groups(ctx).get(step, ()):
				if cls.__entry_sha_matches_group(side, step, grp, actual_sha) and cls.__verify_group_admission(ctx['jdir'], grp):
					r = True
					break
		return r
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
	# 2027-01-01 "Accept admitted concurrent journal updates in JournalBaselineSpecification":
	# https://github.com/dmitry-ai/harness/issues/1645
	# @used-by :meth:`JournalBaselineSpecification.__load_complete_groups()`
	@staticmethod
	def __read_complete_group(gf: Path, loads_fn: Any) -> dict[str, Any] | None:
		r: dict[str, Any] | None = None
		if gf.is_file() and (not gf.is_symlink()):
			try:
				raw = loads_fn(gf.read_bytes().decode('utf-8-sig'))
			except (OSError, UnicodeDecodeError, ValueError):
				raw = None
			if isinstance(raw, dict) and 'complete' == raw.get('status') and isinstance(raw.get('steps'), list):
				r = raw
		return r
	# 2027-01-01 "Accept admitted concurrent journal updates in JournalBaselineSpecification":
	# https://github.com/dmitry-ai/harness/issues/1645
	# @used-by :meth:`JournalBaselineSpecification.__entry_sha_matches_group()`
	@staticmethod
	def __request_sha_matches(step: int, grp: Mapping[str, Any], actual_sha: str) -> bool:
		reqs, steps = (grp.get('requests'), grp.get('steps'))
		r = False
		if isinstance(reqs, list) and isinstance(steps, list) and len(reqs) == len(steps) and step in steps:
			txt = reqs[steps.index(step)]
			r = isinstance(txt, str) and actual_sha == hashlib.sha256(txt.encode('utf-8')).hexdigest()
		return r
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
	# 2027-01-01 "Accept admitted concurrent journal updates in JournalBaselineSpecification":
	# https://github.com/dmitry-ai/harness/issues/1645
	# @used-by :meth:`JournalBaselineSpecification.__check_entry()`
	@staticmethod
	def __stat_file(path: Path) -> Any:
		try:
			r = path.stat() if path.is_file() else None
		except OSError:
			r = None
		return r
	# 2027-01-01 "Accept admitted concurrent journal updates in JournalBaselineSpecification":
	# https://github.com/dmitry-ai/harness/issues/1645
	# @used-by :meth:`JournalBaselineSpecification.__matches_admitted_group()`
	# @uses :func:`Df.Core.lib.json_io.df_json_bytes()`
	# @uses :func:`Df.Core.lib.sha256.df_sha256()`
	# @uses :func:`Df.Harness.lib.admission_ops.dfh_verify_admission()`
	@classmethod
	def __verify_group_admission(cls, jdir: Path, grp: Mapping[str, Any]) -> bool:
		r = False
		if cls.__group_shape_ok(grp):
			from Df.Core.lib.json_io import df_json_bytes
			from Df.Core.lib.sha256 import df_sha256
			from Df.Harness.lib.admission_ops import dfh_verify_admission
			ident = {'journal': str(jdir.resolve()), 'request_ids': grp.get('request_ids'), 'requests_sha256': df_sha256(df_json_bytes(grp['requests'])), 'response_sha256': grp['response_sha256'], 'turn': grp['turn']}
			try:
				dfh_verify_admission(grp.get('admission'), ident)
				r = True
			except (KeyError, OSError, TypeError, ValueError):
				r = False
		return r
	# 2027-01-01 "Accept admitted concurrent journal updates in JournalBaselineSpecification":
	# https://github.com/dmitry-ai/harness/issues/1645
	# @used-by :meth:`JournalBaselineSpecification.__check_entry()`
	@classmethod
	def __verify_modified_entry(cls, ctx: dict[str, Any], fp: Path, rel: str, meta: Mapping[str, Any]) -> str | None:
		actual = cls.__file_sha256(fp)
		if None is not actual and (actual == meta.get('sha256') or cls.__matches_admitted_group(ctx, rel, meta.get('step'), actual)):
			r: str | None = None
		else:
			r = f'Pre-existing journal entry modified: {rel}'
		return r
	# 2026-12-31
	# "Verify pre-existing journal baseline integrity in StopChecksGate":
	# https://github.com/dmitry-ai/harness/issues/1535
	# @used-by :func:`Df.Harness.lib.journal_integrity_ops.dfh_sync_begin_turn_state()`
	# @used-by tests/221–240/224.py::T224::t1
	# @used-by tests/221–240/224.py::T224::t3
	# @used-by tests/221–240/224.py::T224::t4
	# @used-by tests/221–240/224.py::T224::t5
	# @used-by tests/221–240/224.py::T224::t6
	# @used-by tests/221–240/224.py::T224::t7
	# @used-by tests/221–240/224.py::T224::t8
	# @used-by tests/221–240/224.py::T224::t9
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
	# @used-by tests/221–240/224.py::T224::t6
	# @used-by tests/221–240/224.py::T224::t7
	# @used-by tests/221–240/224.py::T224::t8
	# @used-by tests/221–240/224.py::T224::t9
	@classmethod
	def verify(cls, state: Mapping[str, Any]) -> list[str]:
		base = state.get('journal_baseline')
		r: list[str] = []
		if isinstance(base, Mapping) and base.get('journal_dir') and isinstance(base.get('entries'), Mapping):
			exempt = cls.__committed_steps(state) | {s for s in (state.get('reserved_journal_steps') or ()) if int is type(s) and 1 <= s}
			# 2027-01-01 "Accept admitted concurrent journal updates in JournalBaselineSpecification":
			# https://github.com/dmitry-ai/harness/issues/1645
			ctx: dict[str, Any] = {'exempt': exempt, 'groups': None, 'jdir': Path(str(base['journal_dir']))}
			r = [err for rel, meta in sorted(base['entries'].items()) if None is not (err := cls.__check_entry(ctx, str(rel), meta))]
		return r