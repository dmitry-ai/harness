# 2026-12-28 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping, Sequence
from contextlib import suppress
from pathlib import Path
from typing import Any
import os
import tempfile
# 2026-12-28
# "Aggregate cross-repository execution receipts in ReceiptEventAdapter":
# https://github.com/dmitry-ai/harness/issues/1107
class CrossRepoReceiptLocator:
	__EVENT_PATH_KEYS = ('commit_scope', 'cwd', 'path', 'rebase_scope', 'repo_root', 'scope')
	__HARNESS_MARKS = ('ai/harness', 'dmitry-ai/harness')
	__PAYLOAD_ARG_KEYS = ('AbsolutePath', 'Cwd', 'FilePath', 'Path', 'TargetFile', 'cwd', 'filePath', 'file_path', 'path', 'workdir')
	__TURNS_REL = 'ꘖ/data/turns'
	# 2027-01-02
	# "Resolve V3 turns and worktree paths in CrossRepoReceiptLocator (Slice S3)":
	# https://github.com/dmitry-ai/harness/issues/1672
	__V3_TURNS_REL = 'ꘖ/Ⰿ/♕/turns'
	# 2026-12-28
	# "Aggregate cross-repository execution receipts in ReceiptEventAdapter":
	# https://github.com/dmitry-ai/harness/issues/1107
	# @used-by :meth:`CrossRepoReceiptLocator.__append_targets()`
	# @used-by :meth:`CrossRepoReceiptLocator.__push_unique_path()`
	# @used-by :meth:`CrossRepoReceiptLocator.__resolve_one_target()`
	# @used-by :meth:`CrossRepoReceiptLocator.collect_target_paths()`
	@staticmethod
	def __anchor_path(raw: str | Path | None, base: Path | None) -> Path | None:
		from Df.Harness.Tdd.WorktreeScope import WorktreeScope
		txt = str(raw or '').strip().split('::wt:', 1)[0].strip()
		cand = Path(txt) if txt and (not WorktreeScope.is_runner_script(txt)) else None
		return None if None is cand else (cand if cand.is_absolute() else (base / cand if None is not base else None))
	# 2026-12-28
	# "Aggregate cross-repository execution receipts in ReceiptEventAdapter":
	# https://github.com/dmitry-ai/harness/issues/1107
	# @used-by :meth:`CrossRepoReceiptLocator.__append_targets()`
	# @used-by :meth:`CrossRepoReceiptLocator.resolve_tagged_turns_dirs()`
	@classmethod
	def __append_dir(cls, cand: Path | None, is_prim: bool, state: tuple[list[tuple[Path, bool]], set[str], bool, Path]) -> None:
		out, seen, prim_tmp, tmp = state
		with suppress(OSError, ValueError):
			if None is not cand and cand.is_dir() and (not cls.__is_link(cand)) and ((not prim_tmp) or (res := cand.resolve()).is_relative_to(tmp)) and (nk := os.path.normcase(str((res := cand.resolve())))) not in seen:
				seen.add(nk)
				out.append((res, is_prim))
	# 2026-12-28
	# "Aggregate cross-repository execution receipts in ReceiptEventAdapter":
	# https://github.com/dmitry-ai/harness/issues/1107
	# @used-by :meth:`CrossRepoReceiptLocator.resolve_tagged_turns_dirs()`
	@classmethod
	def __append_targets(cls, tgts: tuple[str | Path, ...], out: list[tuple[Path, bool]], seen: set[str], tmp: Path) -> None:
		anchor = out[0][0] if out else (cls.__anchor_path(tgts[0], None) if tgts else None)
		# 2027-01-02
		# "Resolve V3 turns and worktree paths in CrossRepoReceiptLocator (Slice S3)":
		# https://github.com/dmitry-ai/harness/issues/1672
		prim_root = out[0][0].parents[3] if out and 4 <= len(out[0][0].parts) and ('ꘖ', 'Ⰿ'.casefold(), '♕', 'turns') == tuple((x.casefold() for x in out[0][0].parts[-4:])) else (out[0][0].parents[2] if out and 3 <= len(out[0][0].parts) and ('ꘖ', 'data', 'turns') == tuple((x.lower() for x in out[0][0].parts[-3:])) else None)
		prim_tmp = False
		with suppress(OSError, ValueError):
			prim_tmp = None is not anchor and anchor.resolve().is_relative_to(tmp)
		for raw in tgts:
			cls.__append_dir(cls.__resolve_one_target(raw, prim_root), False, (out, seen, prim_tmp, tmp))
	# 2026-12-28
	# "Aggregate cross-repository execution receipts in ReceiptEventAdapter":
	# https://github.com/dmitry-ai/harness/issues/1107
	# @used-by :meth:`CrossRepoReceiptLocator.receipts_signature()`
	@staticmethod
	def __dir_sig(tdir: Path) -> list[Any]:
		from Df.Harness.Receipt.AtomicJsonlAppender import AtomicJsonlAppender
		from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
		rp, r = (tdir / ExecutionReceiptRepository.RECEIPT_FILENAME, [None, None])
		with suppress(OSError):
			r = [[int(st.st_mtime_ns), int(st.st_size)] if p.exists() and (st := p.stat()) else None for p in (AtomicJsonlAppender(rp).backup_path(), rp)]
		return r
	# 2026-12-28
	# "Aggregate cross-repository execution receipts in ReceiptEventAdapter":
	# https://github.com/dmitry-ai/harness/issues/1107
	# @used-by :meth:`CrossRepoReceiptLocator.collect_target_paths()`
	@classmethod
	def __extract_event_raws(cls, events: Sequence[Mapping[str, Any]]) -> tuple[list[str], bool]:
		maps = [ev for ev in (events or ()) if isinstance(ev, Mapping)]
		return ([v for ev in maps for v in (*(str(ev.get(k) or '').strip() for k in cls.__EVENT_PATH_KEYS), *(str(t or '').strip() for t in ((ev.get('test_info') or {}).get('target_paths') or ()))) if v], any((m in ' '.join((str(ev.get(k) or '') for k in ('cmd', 'path', 'repo', 'scope', 'url'))).replace('\\', '/').lower() for ev in maps for m in cls.__HARNESS_MARKS)))
	# 2026-12-28
	# "Aggregate cross-repository execution receipts in ReceiptEventAdapter":
	# https://github.com/dmitry-ai/harness/issues/1107
	# @used-by :meth:`CrossRepoReceiptLocator.collect_target_paths()`
	@classmethod
	def __extract_payload_raws(cls, payload: Mapping[str, Any] | None) -> list[str]:
		tc = payload.get('toolCall') if isinstance(payload, Mapping) and isinstance(payload.get('toolCall'), Mapping) else {}
		args = next((a for a in (tc.get('args'), payload.get('args'), payload.get('tool_input')) if isinstance(a, Mapping)), {}) if isinstance(payload, Mapping) else {}
		return [v for v in (str(payload.get('cwd') or '').strip(), *(str(args.get(k) or '').strip() for k in cls.__PAYLOAD_ARG_KEYS)) if v] if isinstance(payload, Mapping) else []
	# 2026-12-28
	# "Aggregate cross-repository execution receipts in ReceiptEventAdapter":
	# https://github.com/dmitry-ai/harness/issues/1107
	# @used-by :meth:`CrossRepoReceiptLocator.__resolve_one_target()`
	@classmethod
	def __fast_local_turns(cls, cand: Path, filename: str) -> Path | None:
		# 2027-01-02
		# "Resolve V3 turns and worktree paths in CrossRepoReceiptLocator (Slice S3)":
		# https://github.com/dmitry-ai/harness/issues/1672
		if cand.is_dir() and (not cls.__is_link(cand)) and (('ꘖ', 'data', 'turns') == tuple((p.lower() for p in cand.parts[-3:])) or ('ꘖ', 'Ⰿ'.casefold(), '♕', 'turns') == tuple((p.casefold() for p in cand.parts[-4:])) or (cand / filename).is_file()):
			r: Path | None = cand.resolve()
		else:
			wt_d = next((td for i in range(len(cand.parts) - 3) if None is not (td := (cls.__v3_turns_at(Path(*cand.parts[:i])) if ('ꘖ', '♺', 'worktrees') == (cand.parts[i], cand.parts[i + 1], cand.parts[i + 2].lower()) else (p.resolve() if ('ꘖ', 'data', 'worktrees') == (cand.parts[i], cand.parts[i + 1].lower(), cand.parts[i + 2].lower()) and (p := Path(*cand.parts[:i + 2]) / 'turns').is_dir() and (not cls.__is_link(p)) else None)))), None)
			r = wt_d or next((d for anc in (cand, *cand.parents[:7]) if None is not (d := cls.__v3_turns_at(anc) or next((p.resolve() for rel in (cls.__TURNS_REL, '_/ꘖ/data/turns') if (p := anc / rel).is_dir() and (not cls.__is_link(p))), None))), None)
		return r
	# 2026-12-28
	# "Aggregate cross-repository execution receipts in ReceiptEventAdapter":
	# https://github.com/dmitry-ai/harness/issues/1107
	# @used-by :meth:`CrossRepoReceiptLocator.collect_target_paths()`
	@classmethod
	def __harness_turns_dir(cls, anchor: Path | None) -> Path | None:
		r: Path | None = None
		with suppress(ImportError, KeyError, OSError, ValueError):
			if None is anchor or (not anchor.resolve().is_relative_to(Path(tempfile.gettempdir()).resolve())):
				# 2027-01-02
				# "Resolve V3 turns and worktree paths in CrossRepoReceiptLocator (Slice S3)":
				# https://github.com/dmitry-ai/harness/issues/1672
				pick = lambda p: cls.__v3_turns_at(p) or (c.resolve() if (c := p / cls.__TURNS_REL).is_dir() and (not any((cls.__is_link(x) for x in (p, p / 'ꘖ', p / 'ꘖ/data', c)))) else None)
				r = next((hit for p in Path(__file__).resolve().parents if None is not (hit := pick(p))), None)
				if None is r:
					from Df.Harness.lib.path_resolve import dfh_var_value
					r = pick(Path(dfh_var_value('HARNESS_META')))
		return r
	# 2026-12-28
	# "Aggregate cross-repository execution receipts in ReceiptEventAdapter":
	# https://github.com/dmitry-ai/harness/issues/1107
	# @used-by :meth:`CrossRepoReceiptLocator.__append_dir()`
	# @used-by :meth:`CrossRepoReceiptLocator.__fast_local_turns()`
	# @used-by :meth:`CrossRepoReceiptLocator.__harness_turns_dir()`
	# @used-by :meth:`CrossRepoReceiptLocator.__v3_turns_at()`
	@staticmethod
	def __is_link(path: Path) -> bool:
		return path.is_symlink() or (hasattr(path, 'is_junction') and path.is_junction())
	# 2026-12-28
	# "Aggregate cross-repository execution receipts in ReceiptEventAdapter":
	# https://github.com/dmitry-ai/harness/issues/1107
	# @used-by :meth:`CrossRepoReceiptLocator.collect_target_paths()`
	@classmethod
	def __mentions_harness(cls, paths: Sequence[Path]) -> bool:
		return any((m in os.path.normcase(str(p)).replace('\\', '/') for p in paths for m in cls.__HARNESS_MARKS))
	# 2026-12-28
	# "Aggregate cross-repository execution receipts in ReceiptEventAdapter":
	# https://github.com/dmitry-ai/harness/issues/1107
	# @used-by :meth:`CrossRepoReceiptLocator.resolve_tagged_turns_dirs()`
	@staticmethod
	def __norm_seq(val: str | Path | Sequence[str | Path] | None) -> tuple[str | Path, ...]:
		return () if None is val else ((val,) if isinstance(val, (str, Path)) else tuple((x for x in val if None is not x and str(x).strip())))
	# 2026-12-28
	# "Aggregate cross-repository execution receipts in ReceiptEventAdapter":
	# https://github.com/dmitry-ai/harness/issues/1107
	# @used-by :meth:`CrossRepoReceiptLocator.collect_target_paths()`
	@classmethod
	def __push_unique_path(cls, raw: str | Path | None, out: list[Path], seen: set[str], base: Path | None=None) -> None:
		with suppress(OSError, ValueError):
			if None is not (abs_c := cls.__anchor_path(raw, base)) and (nk := os.path.normcase(str((res := abs_c.resolve())))) not in seen:
				seen.add(nk)
				out.append(res)
	# 2026-12-28
	# "Aggregate cross-repository execution receipts in ReceiptEventAdapter":
	# https://github.com/dmitry-ai/harness/issues/1107
	# @used-by :meth:`CrossRepoReceiptLocator.__append_targets()`
	@classmethod
	def __resolve_one_target(cls, raw: str | Path, prim_root: Path | None=None) -> Path | None:
		from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
		from Df.Harness.Tdd.WorktreeScope import WorktreeScope
		abs_c, r = (cls.__anchor_path(raw, prim_root), None)
		with suppress(OSError, ValueError):
			if None is not abs_c and (None is prim_root or 'worktrees' in str(abs_c).lower() or (not abs_c.resolve().is_relative_to(prim_root))):
				r = cls.__fast_local_turns(abs_c, ExecutionReceiptRepository.RECEIPT_FILENAME)
				if None is r:
					cand = WorktreeScope.extract_worktree_root(str(abs_c)) or abs_c
					r = ExecutionReceiptRepository.resolve_turns_dir(cand, env={}) if cand.exists() else None
		return r
	# 2027-01-02
	# "Resolve V3 turns and worktree paths in CrossRepoReceiptLocator (Slice S3)":
	# https://github.com/dmitry-ai/harness/issues/1672
	# @used-by :meth:`CrossRepoReceiptLocator.__fast_local_turns()`
	# @used-by :meth:`CrossRepoReceiptLocator.__harness_turns_dir()`
	@classmethod
	def __v3_turns_at(cls, root: Path) -> Path | None:
		s, td = (root / 'ꘖ/Ⰿ/♕/.v3-layout.json', root / cls.__V3_TURNS_REL)
		return td.resolve() if td.is_dir() and s.is_file() and (not any((cls.__is_link(x) for x in (root, root / 'ꘖ', root / 'ꘖ/Ⰿ', root / 'ꘖ/Ⰿ/♕', s, td)))) else None
	# 2026-12-28
	# "Aggregate cross-repository execution receipts in ReceiptEventAdapter":
	# https://github.com/dmitry-ai/harness/issues/1107
	# @used-by :func:`Df.Harness.lib.completion_checks.dfh_issue_first_status()`
	# @used-by :func:`Df.Harness.lib.completion_checks.dfh_tdd_status()`
	# @used-by :meth:`Df.Harness.Issue.IssueFirstCheckpointStore.IssueFirstCheckpointStore.__merge_receipts()`
	# @used-by :meth:`Df.Harness.Issue.IssueFirstCheckpointStore.IssueFirstCheckpointStore.__run_fast_tail()`
	# @used-by :meth:`Df.Harness.Issue.IssueFirstCheckpointStore.IssueFirstCheckpointStore.__run_segment()`
	# @used-by :meth:`Df.Harness.Receipt.ExecutionReceiptRepository.ExecutionReceiptRepository.collect_target_paths()`
	# @used-by :meth:`Df.Harness.Tdd.EventsExtractor.EventsExtractor.__merge_receipts()`
	# @used-by :meth:`Df.Harness.Tdd.TddCheckpointProjection.TddCheckpointProjection.__merge_delta_receipts()`
	# @used-by :meth:`Df.Harness.Tdd.TddCheckpointProjection.TddCheckpointProjection.__run_fast_tail()`
	# @used-by :meth:`Df.Harness.Tdd.TddCheckpointProjection.TddCheckpointProjection.__run_segment()`
	# @used-by tests/101–120/119.py::T119::t1
	# @used-by tests/101–120/119.py::T119::t12
	# @used-by tests/241–260/256.py::T256::t4
	@classmethod
	def collect_target_paths(cls, cwd: str | Path | None, events: Sequence[Mapping[str, Any]]=(), *, payload: Mapping[str, Any] | None=None) -> tuple[Path, ...]:
		ev_raws, has_h = cls.__extract_event_raws(events)
		base = cls.__anchor_path(cwd or (payload.get('cwd') if isinstance(payload, Mapping) else None), None)
		out, seen = ([], set())
		for raw in (base, *ev_raws, *cls.__extract_payload_raws(payload)):
			cls.__push_unique_path(raw, out, seen, base)
		if has_h or cls.__mentions_harness(out):
			cls.__push_unique_path(cls.__harness_turns_dir(out[0] if out else None), out, seen, None)
		return tuple(out)
	# 2026-12-28
	# "Aggregate cross-repository execution receipts in ReceiptEventAdapter":
	# https://github.com/dmitry-ai/harness/issues/1107
	# @used-by :meth:`Df.Harness.Receipt.ExecutionReceiptRepository.ExecutionReceiptRepository.query()`
	@classmethod
	def query_aggregated(cls, repo_cls: Any, turns_dirs: Sequence[Path | tuple[Path, bool]], filters: Mapping[str, Any]) -> list[dict[str, Any]]:
		read_fn, match_fn = (filters.get('read_fn') or getattr(repo_cls, '_ExecutionReceiptRepository__read_records_cached'), filters.get('match_fn') or getattr(repo_cls, '_ExecutionReceiptRepository__matches_filters'))
		has_id, out, seen = (bool(filters.get('cid') or filters.get('actor_cid')), [], set())
		for idx, item in enumerate(turns_dirs):
			tdir, is_prim = item if isinstance(item, tuple) else (item, 0 == idx)
			eff_tk, dir_keys = (filters.get('turn_key') if is_prim or (not has_id) else None, set())
			for rec in read_fn(tdir / repo_cls.RECEIPT_FILENAME):
				if (dk := (rec.get('kind'), rec.get('run_id'), rec.get('ts'), rec.get('pid'), rec.get('actor_conversation_id'), rec.get('action'), rec.get('repo'), rec.get('number'), rec.get('target_path'), rec.get('path'), rec.get('worktree_path'), rec.get('command_sha256'))) not in seen and match_fn(rec, filters.get('kind'), filters.get('kinds'), filters.get('cid'), filters.get('actor_cid'), eff_tk, filters.get('start_ts'), filters.get('end_ts')):
					dir_keys.add(dk)
					out.append(rec)
			seen.update(dir_keys)
		out.sort(key=lambda item: str(item.get('ts') or ''))
		return out
	# 2026-12-28
	# "Aggregate cross-repository execution receipts in ReceiptEventAdapter":
	# https://github.com/dmitry-ai/harness/issues/1107
	# @used-by :meth:`Df.Harness.Issue.IssueFirstCheckpointStore.IssueFirstCheckpointStore.__receipts_sig()`
	# @used-by :meth:`Df.Harness.Tdd.TddCheckpointProjection.TddCheckpointProjection.__receipts_sig()`
	# @used-by tests/101–120/119.py::T119::t4
	@classmethod
	def receipts_signature(cls, turns_dir: str | Path | Sequence[str | Path] | None, target_paths: str | Path | Sequence[str | Path] | None=(), *, env: Mapping[str, str] | None=None) -> list[Any]:
		dirs = cls.resolve_turns_dirs(turns_dir, target_paths, env=env)
		return [None, None] if not dirs else (cls.__dir_sig(dirs[0]) if 1 == len(dirs) else [[str(d), cls.__dir_sig(d)] for d in dirs])
	# 2026-12-28
	# "Aggregate cross-repository execution receipts in ReceiptEventAdapter":
	# https://github.com/dmitry-ai/harness/issues/1107
	# @used-by :meth:`CrossRepoReceiptLocator.resolve_turns_dirs()`
	# @used-by :meth:`Df.Harness.Receipt.ExecutionReceiptRepository.ExecutionReceiptRepository.query()`
	@classmethod
	def resolve_tagged_turns_dirs(cls, primary_turns_dir: str | Path | Sequence[str | Path] | None, target_paths: str | Path | Sequence[str | Path] | None=(), *, env: Mapping[str, str] | None=None) -> tuple[tuple[Path, bool], ...]:
		from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
		eff_env = os.environ if None is env else env
		env_dir = str(eff_env.get('HARNESS_EXECUTION_RECEIPTS_DIR') or '').strip()
		prims, tgts, tmp, out, seen = (cls.__norm_seq(primary_turns_dir), cls.__norm_seq(target_paths), Path(tempfile.gettempdir()).resolve(), [], set())
		seed_tgt = None if env_dir else (tgts[0] if tgts else None)
		seeds = [ExecutionReceiptRepository.resolve_turns_dir(explicit_turns_dir=p, env=eff_env) for p in prims] if prims else [ExecutionReceiptRepository.resolve_turns_dir(seed_tgt, env=eff_env)]
		for s in seeds:
			cls.__append_dir(s, True, (out, seen, False, tmp))
		if not env_dir:
			cls.__append_targets(tgts, out, seen, tmp)
		return tuple(out)
	# 2026-12-28
	# "Aggregate cross-repository execution receipts in ReceiptEventAdapter":
	# https://github.com/dmitry-ai/harness/issues/1107
	# @used-by :meth:`CrossRepoReceiptLocator.receipts_signature()`
	# @used-by tests/101–120/119.py::T119::t1
	# @used-by tests/101–120/119.py::T119::t12
	# @used-by tests/241–260/256.py::T256::t4
	@classmethod
	def resolve_turns_dirs(cls, primary_turns_dir: str | Path | Sequence[str | Path] | None, target_paths: str | Path | Sequence[str | Path] | None=(), *, env: Mapping[str, str] | None=None) -> tuple[Path, ...]:
		return tuple((d for d, _ in cls.resolve_tagged_turns_dirs(primary_turns_dir, target_paths, env=env)))
	# 2026-12-28
	# "Aggregate cross-repository execution receipts in ReceiptEventAdapter":
	# https://github.com/dmitry-ai/harness/issues/1107
	# @used-by :meth:`Df.Harness.Issue.IssueFirstCheckpointStore.IssueFirstCheckpointStore.__merge_receipts()`
	# @used-by :meth:`Df.Harness.Tdd.TddCheckpointProjection.TddCheckpointProjection.__merge_delta_receipts()`
	@staticmethod
	def signature_requires_replay(prev_sig: Any, new_sig: Any) -> bool:
		is_multi = lambda s: isinstance(s, list) and bool(s) and isinstance(s[0], list) and 2 == len(s[0]) and isinstance(s[0][0], str)
		return (prev_sig != new_sig) if is_multi(prev_sig) or is_multi(new_sig) else False