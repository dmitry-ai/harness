# 2027-01-02 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from contextlib import suppress
from pathlib import Path
from typing import Any
from Df.Harness.lib.hook_runtime_ops import AUX_TURN_SUFFIXES
from Df.Harness.lib.process import dfh_pid_is_alive
import io
import json
import os
import shutil
import stat
import tarfile
import time
import uuid
# 2027-01-02
# "Implement RecyclableGcService for V3 recyclable contour retention (Slice S5)":
# https://github.com/dmitry-ai/harness/issues/1683
class RecyclableGcService:
	RECYCLABLE_RETENTION_SECONDS = 864000
	STOP_GATE_SWEEP_LIMIT = 16
	__KIND_MAP = {'active-turns': 'active-turns', 'leases': 'leases', 'locks': 'locks', 'test-worker-slots': 'test-worker-slots', 'turns': 'turn_dir', 'worktrees': 'worktree'}
	__PROTECTED_NAMES = frozenset({'.gitignore'})
	__STOP_GATE_SKIP = frozenset({'active-turns', 'locks', 'worktrees'})
	# 2027-01-02
	# "Implement RecyclableGcService for V3 recyclable contour retention (Slice S5)":
	# https://github.com/dmitry-ai/harness/issues/1683
	# @used-by :meth:`RecyclableGcService.exec_cli()`
	# @used-by :meth:`RecyclableGcService.sweep_stop_gate()`
	# @used-by tests/241–260/258.py::T258::t1
	# @used-by tests/241–260/258.py::T258::t10
	# @used-by tests/241–260/258.py::T258::t2
	# @used-by tests/241–260/258.py::T258::t5
	# @used-by tests/241–260/258.py::T258::t8
	# @used-by tests/241–260/258.py::T258::t9
	def __init__(self, project_root: str | Path, *, now_ts: float | None=None) -> None:
		from Df.Harness.lib.path_resolve import dfh_project_paths
		self.__root = Path(project_root).resolve()
		self.__pp = dfh_project_paths(self.__root, exact_root=True)
		self.__now = time.time() if None is now_ts else float(now_ts)
	# 2027-01-02
	# "Implement RecyclableGcService for V3 recyclable contour retention (Slice S5)":
	# https://github.com/dmitry-ai/harness/issues/1683
	# @used-by :meth:`RecyclableGcService.__dispose_item()`
	def __backup_worktree(self, wt: Path) -> dict[str, Any] | None:
		r: dict[str, Any] | None = None
		if (wt / '.git').exists():
			from Df.Harness.Git.RepoGate import RepoGate
			gate = RepoGate(wt)
			st_p, ah_p = (gate.run_read(['status', '--porcelain'], check=False), gate.run_read(['rev-list', '--count', 'HEAD', '--not', '--remotes'], check=False))
			if 0 != st_p.returncode or 0 != ah_p.returncode:
				raise RuntimeError(f'Git inspection failed for worktree {wt.name}')
			ahead = int(ah_p.stdout.strip() or b'0') if ah_p.stdout.strip().isdigit() else 0
			if bool(st_p.stdout.strip()) or 0 < ahead:
				r = self.__write_worktree_backup(gate, wt)
		return r
	# 2027-01-02
	# "Implement RecyclableGcService for V3 recyclable contour retention (Slice S5)":
	# https://github.com/dmitry-ai/harness/issues/1683
	# @used-by :meth:`RecyclableGcService.__process_gc_item()`
	def __dispose_item(self, entry: Path, kind: str, rep: dict[str, Any]) -> bool:
		if 'worktree' != kind:
			r = self.__remove_path(entry)
		else:
			try:
				if None is not (bak := self.__backup_worktree(entry)):
					rep['backed_up_worktrees'].append(bak)
				r = self.__remove_worktree(entry)
			except (OSError, RuntimeError) as exc:
				rep['errors'].append(f'{entry.name}: {exc}')
				rep['valid'], r = (False, False)
		return r
	# 2027-01-02
	# "Implement RecyclableGcService for V3 recyclable contour retention (Slice S5)":
	# https://github.com/dmitry-ai/harness/issues/1683
	# @used-by :meth:`RecyclableGcService.__process_gc_item()`
	def __is_pinned(self, entry: Path, kind: str, open_keys: set[str], live_wts: set[str]) -> bool:
		if 'locks' == kind or entry.name.endswith('.lock'):
			r = True
		elif 'turn_dir' == kind:
			r = entry.name in open_keys
		elif kind in ('leases', 'test-worker-slots'):
			r = self.__lease_or_slot_pinned(entry)
		elif 'active-turns' == kind:
			r = self.__owner_doc_pinned(self.__read_json(entry), 'turn_key', 'conversation_id', open_keys)
		elif 'worktree' == kind:
			r = entry.resolve().as_posix().casefold() in live_wts or self.__owner_doc_pinned(self.__read_json(entry / '.harness-owner.json'), 'owner_turn_key', 'owner_conversation_id', open_keys)
		else:
			r = False
		return r
	# 2027-01-02
	# "Implement RecyclableGcService for V3 recyclable contour retention (Slice S5)":
	# https://github.com/dmitry-ai/harness/issues/1683
	# @used-by :meth:`RecyclableGcService.__sweep()`
	def __process_gc_item(self, item: tuple[Path, str, str], ctx: dict[str, Any], rep: dict[str, Any]) -> None:
		entry, rel, kind = item
		if self.__is_pinned(entry, kind, ctx['open_keys'], ctx['live_wts']):
			rep['pinned'].append(rel)
		elif self.__entry_mtime(entry, max_nodes=ctx['max_nodes']) <= ctx['cutoff']:
			rep['candidates'].append(rel)
			if ctx['apply'] and self.__dispose_item(entry, kind, rep):
				rep['removed'].append(rel)
	# 2027-01-02
	# "Implement RecyclableGcService for V3 recyclable contour retention (Slice S5)":
	# https://github.com/dmitry-ai/harness/issues/1683
	# @used-by :meth:`RecyclableGcService.__dispose_item()`
	def __remove_worktree(self, wt: Path) -> bool:
		from Df.Harness.Git.RepoGate import RepoGate
		main_r = RepoGate(wt).main_repo() if (wt / '.git').is_file() else None
		if None is not main_r and main_r != wt and (main_r / '.git').exists():
			from agent_tools.worktree_flow import worktree_cleanup
			r = bool(worktree_cleanup(main_r, wt, force=True).get('valid'))
		else:
			r = self.__remove_path(wt)
		return r
	# 2027-01-02
	# "Implement RecyclableGcService for V3 recyclable contour retention (Slice S5)":
	# https://github.com/dmitry-ai/harness/issues/1683
	# @used-by :meth:`RecyclableGcService.run()`
	# @used-by :meth:`RecyclableGcService.sweep_stop_gate()`
	def __sweep(self, *, apply: bool, stop_gate_mode: bool, limit: int | None) -> dict[str, Any]:
		temp_dir, rep = (self.__pp.temp_dir, self.__empty_report(apply))
		if temp_dir.is_dir() and (not self.__is_link(temp_dir)):
			ctx = {'apply': apply, 'cutoff': self.__now - self.RECYCLABLE_RETENTION_SECONDS, 'live_wts': set() if stop_gate_mode else self.__live_ticket_worktrees(temp_dir / 'leases'), 'max_nodes': 64 if stop_gate_mode else None, 'open_keys': self.__open_turn_keys(self.__pp.turns_dir)}
			items = self.__iter_gc_items(temp_dir, stop_gate_mode=stop_gate_mode)
			for item in (items if None is limit else items[:max(limit * 4, 32)]):
				if None is not limit and len(rep['removed']) >= limit:
					break
				self.__process_gc_item(item, ctx, rep)
		return rep
	# 2027-01-02
	# "Implement RecyclableGcService for V3 recyclable contour retention (Slice S5)":
	# https://github.com/dmitry-ai/harness/issues/1683
	# @used-by :meth:`RecyclableGcService.__backup_worktree()`
	def __write_worktree_backup(self, gate: Any, wt: Path) -> dict[str, Any]:
		from Df.Harness.lib.storage import dfh_local_dir_for
		bak_base = dfh_local_dir_for(self.__root, exact_root=True) / 'deploy/abandoned-worktrees'
		stem = f'{wt.name}-{int(self.__now)}'
		bak_dir = bak_base / (f'{stem}-{uuid.uuid4().hex[:6]}' if (bak_base / stem).exists() else stem)
		bak_tmp = bak_base / f'.{bak_dir.name}-{os.getpid()}.tmp'
		shutil.rmtree(bak_tmp, ignore_errors=True)
		bak_tmp.mkdir(parents=True, exist_ok=True)
		try:
			b_name, p_name, u_name = self.__stage_backup_files(gate, wt, bak_tmp)
			with (bak_tmp / b_name).open('r+b') as fh:
				os.fsync(fh.fileno())
			os.replace(bak_tmp, bak_dir)
		except BaseException:
			shutil.rmtree(bak_tmp, ignore_errors=True)
			raise
		return {'backup_dir': bak_dir.as_posix(), 'bundle': (bak_dir / b_name).as_posix(), 'patch': (bak_dir / p_name).as_posix(), 'untracked_archive': (bak_dir / u_name).as_posix() if u_name else None, 'worktree': wt.name}
	# 2027-01-02
	# "Implement RecyclableGcService for V3 recyclable contour retention (Slice S5)":
	# https://github.com/dmitry-ai/harness/issues/1683
	# @used-by :meth:`RecyclableGcService.exec_cli()`
	# @used-by tests/241–260/258.py::T258::t1
	# @used-by tests/241–260/258.py::T258::t10
	# @used-by tests/241–260/258.py::T258::t2
	# @used-by tests/241–260/258.py::T258::t5
	# @used-by tests/241–260/258.py::T258::t8
	# @used-by tests/241–260/258.py::T258::t9
	def run(self, *, apply: bool=True) -> dict[str, Any]:
		return self.__empty_report(False, skipped_non_v3=True) if not getattr(self.__pp, 'is_v3', False) else self.__sweep(apply=apply, stop_gate_mode=False, limit=None)
	# 2027-01-02
	# "Implement RecyclableGcService for V3 recyclable contour retention (Slice S5)":
	# https://github.com/dmitry-ai/harness/issues/1683
	# @used-by :meth:`RecyclableGcService.__stage_backup_files()`
	@classmethod
	def __archive_untracked(cls, gate: Any, wt: Path, dest_dir: Path) -> str | None:
		u_res = gate.run_read(['ls-files', '--others', '--exclude-standard', '-z'], check=False)
		if 0 != u_res.returncode:
			raise RuntimeError(f'Git ls-files failed for worktree {wt.name}')
		rels = [x.decode('utf-8', errors='replace') for x in u_res.stdout.split(b'\x00') if x] if u_res.stdout else []
		r: str | None = None
		if rels:
			from Df.Harness.lib.storage import dfh_replace_bytes
			buf = io.BytesIO()
			with tarfile.open(fileobj=buf, mode='w:gz') as tf:
				for rel in rels:
					if (fp := wt / rel).is_file() and (not cls.__is_link(fp)):
						tf.add(fp, arcname=rel)
			r = f'{wt.name}-untracked.tar.gz'
			dfh_replace_bytes(dest_dir / r, buf.getvalue())
		return r
	# 2027-01-02
	# "Implement RecyclableGcService for V3 recyclable contour retention (Slice S5)":
	# https://github.com/dmitry-ai/harness/issues/1683
	# @used-by :meth:`RecyclableGcService.__remove_path()`
	@staticmethod
	def __chmod_retry(fn: Any, path: str, _exc: BaseException) -> None:
		with suppress(OSError):
			os.chmod(path, stat.S_IWRITE)
			fn(path)
	# 2027-01-02
	# "Implement RecyclableGcService for V3 recyclable contour retention (Slice S5)":
	# https://github.com/dmitry-ai/harness/issues/1683
	# @used-by :meth:`RecyclableGcService.dispose_delivered_turn()`
	# @used-by :meth:`RecyclableGcService.on_turn_abandoned()`
	@classmethod
	def __cleanup_turn_tmps(cls, folder: Path, key: str) -> int:
		pfxs = (f'{key}-', f'{key}.', f'.{key}-', f'.{key}.')
		return sum((1 for e in cls.__sorted_dir(folder) if e.name.endswith('.tmp') and e.name.startswith(pfxs) and cls.__remove_path(e, file_only=True)))
	# 2027-01-02
	# "Implement RecyclableGcService for V3 recyclable contour retention (Slice S5)":
	# https://github.com/dmitry-ai/harness/issues/1683
	# @used-by :meth:`RecyclableGcService.__sweep()`
	# @used-by :meth:`RecyclableGcService.run()`
	# @used-by :meth:`RecyclableGcService.sweep_stop_gate()`
	@classmethod
	def __empty_report(cls, apply: bool, **extra: Any) -> dict[str, Any]:
		return {'applied': apply, 'backed_up_worktrees': [], 'candidates': [], 'errors': [], 'pinned': [], 'removed': [], 'retention_seconds': cls.RECYCLABLE_RETENTION_SECONDS, 'valid': True, **extra}
	# 2027-01-02
	# "Implement RecyclableGcService for V3 recyclable contour retention (Slice S5)":
	# https://github.com/dmitry-ai/harness/issues/1683
	# @used-by :meth:`RecyclableGcService.__process_gc_item()`
	# @used-by :meth:`RecyclableGcService.prune_expired_turn_sidecars()`
	@classmethod
	def __entry_mtime(cls, entry: Path, *, max_nodes: int | None=None) -> float:
		r = float('inf')
		with suppress(OSError):
			r = float(os.lstat(entry).st_mtime)
			if entry.is_dir() and (not cls.__is_link(entry)):
				r = cls.__walk_dir_mtime(entry, r, max_nodes=max_nodes)
		return r
	# 2027-01-02
	# "Implement RecyclableGcService for V3 recyclable contour retention (Slice S5)":
	# https://github.com/dmitry-ai/harness/issues/1683
	# @used-by :meth:`RecyclableGcService.__archive_untracked()`
	# @used-by :meth:`RecyclableGcService.__entry_mtime()`
	# @used-by :meth:`RecyclableGcService.__iter_gc_items()`
	# @used-by :meth:`RecyclableGcService.__open_turn_keys()`
	# @used-by :meth:`RecyclableGcService.__remove_path()`
	# @used-by :meth:`RecyclableGcService.__sweep()`
	# @used-by :meth:`RecyclableGcService.__walk_dir_mtime()`
	# @used-by :meth:`RecyclableGcService.prune_expired_turn_sidecars()`
	@staticmethod
	def __is_link(path: Path) -> bool:
		r = False
		with suppress(OSError):
			r = stat.S_ISLNK(os.lstat(path).st_mode) or path.is_junction()
		return r
	# 2027-01-02
	# "Implement RecyclableGcService for V3 recyclable contour retention (Slice S5)":
	# https://github.com/dmitry-ai/harness/issues/1683
	# @used-by :meth:`RecyclableGcService.__sweep()`
	@classmethod
	def __iter_gc_items(cls, temp_dir: Path, *, stop_gate_mode: bool) -> list[tuple[Path, str, str]]:
		items: list[tuple[Path, str, str]] = []
		skip = cls.__PROTECTED_NAMES | (cls.__STOP_GATE_SKIP if stop_gate_mode else frozenset())
		for top in (p for p in cls.__sorted_dir(temp_dir) if p.name not in skip and (not cls.__is_link(p))):
			if top.is_dir():
				kind = cls.__KIND_MAP.get(top.name, 'item')
				items.extend(((c, f'{top.name}/{c.name}', kind) for c in cls.__sorted_dir(top) if not cls.__is_link(c)))
			else:
				items.append((top, top.name, 'file'))
		return items
	# 2027-01-02
	# "Implement RecyclableGcService for V3 recyclable contour retention (Slice S5)":
	# https://github.com/dmitry-ai/harness/issues/1683
	# @used-by :meth:`RecyclableGcService.__is_pinned()`
	@classmethod
	def __lease_or_slot_pinned(cls, entry: Path) -> bool:
		r = True
		if (not entry.is_dir()) and '.json' == entry.suffix.lower() and isinstance(doc := cls.__read_json(entry), dict):
			pids = [o['pid'] for o in (doc, doc.get('holder'), *(doc.get('queue') or ())) if isinstance(o, dict) and int is type(o.get('pid'))]
			r = any((dfh_pid_is_alive(p) for p in pids))
		return r
	# 2027-01-02
	# "Implement RecyclableGcService for V3 recyclable contour retention (Slice S5)":
	# https://github.com/dmitry-ai/harness/issues/1683
	# @used-by :meth:`RecyclableGcService.__sweep()`
	@classmethod
	def __live_ticket_worktrees(cls, leases_dir: Path) -> set[str]:
		live: set[str] = set()
		for td in (p for p in cls.__sorted_dir(leases_dir) if p.is_dir() and p.name.endswith('-tickets')):
			for fp in (f for f in cls.__sorted_dir(td) if '.json' == f.suffix.lower()):
				if isinstance(doc := cls.__read_json(fp), dict) and doc.get('status') in ('queued', 'running'):
					live.update((Path(raw).resolve().as_posix().casefold() for raw in (*(doc.get('worktrees') or ()), doc.get('worktree_path'), doc.get('worktree')) if isinstance(raw, str) and raw.strip()))
		return live
	# 2027-01-02
	# "Implement RecyclableGcService for V3 recyclable contour retention (Slice S5)":
	# https://github.com/dmitry-ai/harness/issues/1683
	# @used-by :meth:`RecyclableGcService.__sweep()`
	# @used-by :meth:`RecyclableGcService.prune_expired_turn_sidecars()`
	@classmethod
	def __open_turn_keys(cls, folder: Path) -> set[str]:
		keys: set[str] = set()
		for e in cls.__sorted_dir(folder):
			if e.name.endswith('.json') and (not any((e.name.endswith(s) for s in AUX_TURN_SUFFIXES))) and (not cls.__is_link(e)) and e.is_file() and isinstance(d := cls.__read_json(e), dict) and 'open' == d.get('status'):
				keys.add(e.stem)
				if rk := str(d.get('key') or '').strip():
					keys.add(rk)
		return keys
	# 2027-01-02
	# "Implement RecyclableGcService for V3 recyclable contour retention (Slice S5)":
	# https://github.com/dmitry-ai/harness/issues/1683
	# @used-by :meth:`RecyclableGcService.__is_pinned()`
	@staticmethod
	def __owner_doc_pinned(doc: Any, tk_key: str, cid_key: str, open_keys: set[str]) -> bool:
		r = True
		if isinstance(doc, dict) and ((tk := str(doc.get(tk_key) or '').strip()) or (cid := str(doc.get(cid_key) or '').strip())):
			cid = str(doc.get(cid_key) or '').strip()
			if tk not in open_keys:
				from Df.Harness.Journal.LivenessProbe import LivenessProbe
				r = bool(cid) and LivenessProbe.STATE_MISSING_OR_KILLED != LivenessProbe.classify_platform_liveness(doc, cid)
		return r
	# 2027-01-02
	# "Implement RecyclableGcService for V3 recyclable contour retention (Slice S5)":
	# https://github.com/dmitry-ai/harness/issues/1683
	# @used-by :meth:`RecyclableGcService.__is_pinned()`
	# @used-by :meth:`RecyclableGcService.__lease_or_slot_pinned()`
	# @used-by :meth:`RecyclableGcService.__live_ticket_worktrees()`
	# @used-by :meth:`RecyclableGcService.__open_turn_keys()`
	@staticmethod
	def __read_json(path: Path) -> Any:
		r = None
		with suppress(OSError, ValueError):
			r = json.loads(path.read_text(encoding='utf-8')) if path.is_file() else None
		return r
	# 2027-01-02
	# "Implement RecyclableGcService for V3 recyclable contour retention (Slice S5)":
	# https://github.com/dmitry-ai/harness/issues/1683
	# @used-by :meth:`RecyclableGcService.__cleanup_turn_tmps()`
	# @used-by :meth:`RecyclableGcService.__dispose_item()`
	# @used-by :meth:`RecyclableGcService.__remove_worktree()`
	# @used-by :meth:`RecyclableGcService.dispose_delivered_turn()`
	# @used-by :meth:`RecyclableGcService.prune_expired_turn_sidecars()`
	@classmethod
	def __remove_path(cls, entry: Path, *, file_only: bool=False) -> bool:
		r = False
		if (not cls.__is_link(entry)) and (not file_only) and entry.is_dir():
			shutil.rmtree(entry, onexc=cls.__chmod_retry)
			r = not entry.exists()
		elif (not cls.__is_link(entry)) and entry.is_file():
			with suppress(OSError):
				entry.unlink()
				r = True
		return r
	# 2027-01-02
	# "Implement RecyclableGcService for V3 recyclable contour retention (Slice S5)":
	# https://github.com/dmitry-ai/harness/issues/1683
	# @used-by :meth:`RecyclableGcService.__cleanup_turn_tmps()`
	# @used-by :meth:`RecyclableGcService.__iter_gc_items()`
	# @used-by :meth:`RecyclableGcService.__live_ticket_worktrees()`
	# @used-by :meth:`RecyclableGcService.__open_turn_keys()`
	# @used-by :meth:`RecyclableGcService.prune_expired_turn_sidecars()`
	@staticmethod
	def __sorted_dir(folder: Path) -> list[Path]:
		r: list[Path] = []
		with suppress(OSError):
			r = sorted(folder.iterdir(), key=lambda p: p.name) if folder.is_dir() else []
		return r
	# 2027-01-02
	# "Implement RecyclableGcService for V3 recyclable contour retention (Slice S5)":
	# https://github.com/dmitry-ai/harness/issues/1683
	# @used-by :meth:`RecyclableGcService.__write_worktree_backup()`
	@classmethod
	def __stage_backup_files(cls, gate: Any, wt: Path, bak_tmp: Path) -> tuple[str, str, str | None]:
		from Df.Harness.lib.storage import dfh_replace_bytes
		b_p, p_p = (bak_tmp / f'{wt.name}.bundle', bak_tmp / f'{wt.name}.patch')
		b_res, d_res = (gate.run_read(['bundle', 'create', str(b_p), 'HEAD'], check=False), gate.run_read(['diff', 'HEAD'], check=False))
		if 0 != b_res.returncode or (not b_p.is_file()) or 0 != d_res.returncode:
			raise RuntimeError(f'Failed to back up dirty worktree {wt.name}')
		dfh_replace_bytes(p_p, d_res.stdout)
		return (b_p.name, p_p.name, cls.__archive_untracked(gate, wt, bak_tmp))
	# 2027-01-02
	# "Implement RecyclableGcService for V3 recyclable contour retention (Slice S5)":
	# https://github.com/dmitry-ai/harness/issues/1683
	# @used-by :meth:`RecyclableGcService.__entry_mtime()`
	@classmethod
	def __walk_dir_mtime(cls, entry: Path, best: float, *, max_nodes: int | None) -> float:
		r, seen = (best, 0)
		for cur, dirs, files in os.walk(entry, followlinks=False):
			cur_p = Path(cur)
			dirs[:] = [d for d in dirs if not cls.__is_link(cur_p / d)]
			if None is not max_nodes and (seen := seen + len(dirs) + len(files)) > max_nodes:
				r = float('inf')
				break
			for name in (*dirs, *files):
				with suppress(OSError):
					r = max(r, float(os.lstat(cur_p / name).st_mtime))
		return r
	# 2027-01-02
	# "Implement RecyclableGcService for V3 recyclable contour retention (Slice S5)":
	# https://github.com/dmitry-ai/harness/issues/1683
	# @used-by :meth:`Df.Harness.Completion.JournalReconciler.JournalReconciler.__prune_delivered_checkpoint_recovery()`
	# @used-by :meth:`Df.Harness.Completion.TurnSidecarCleaner.TurnSidecarCleaner.cleanup_turn_sidecars()`
	# @used-by :meth:`Df.Harness.Hook.StopGate.StopGate.__run_post_allow_gc()`
	# @used-by tests/241–260/258.py::T258::t3
	@classmethod
	def dispose_delivered_turn(cls, turns_dir: Path, turn_key: str) -> dict[str, int]:
		folder, key = (Path(turns_dir), str(turn_key or '').strip())
		r = {'checkpoint_files': 0, 'recovery_dirs': 0, 'tmp_files': 0, 'turn_temp_dirs': 0}
		if key:
			is_v3 = 4 <= len(folder.parents) and ('ꘖ', 'Ⰿ'.casefold(), '♕', 'turns') == tuple((p.casefold() for p in folder.parts[-4:]))
			if is_v3 and (td := folder.parents[2] / '♺/turns' / key).is_dir() and cls.__remove_path(td):
				r['turn_temp_dirs'] = 1
			if folder.is_dir():
				if (rd := folder / f'{key}-recovery').is_dir() and cls.__remove_path(rd):
					r['recovery_dirs'] = 1
				if cls.__remove_path(folder / f'{key}-checkpoint-recovery.json', file_only=True):
					r['checkpoint_files'] = 1
				r['tmp_files'] = cls.__cleanup_turn_tmps(folder, key)
		return r
	# 2027-01-02
	# "Implement RecyclableGcService for V3 recyclable contour retention (Slice S5)":
	# https://github.com/dmitry-ai/harness/issues/1683
	# @used-by :meth:`RecyclableGcService.register_commands()`
	@classmethod
	def exec_cli(cls, args: Any) -> dict[str, Any]:
		return cls(args.project).run(apply=not bool(getattr(args, 'status', False)))
	# 2027-01-02
	# "Implement RecyclableGcService for V3 recyclable contour retention (Slice S5)":
	# https://github.com/dmitry-ai/harness/issues/1683
	# @used-by :meth:`Df.Harness.Completion.TurnSidecarCleaner.TurnSidecarCleaner.on_turn_abandoned()`
	# @used-by :meth:`Df.Harness.Journal.LivenessProbe.LivenessProbe.__mark_one_turn_abandoned()`
	# @used-by :meth:`Df.Harness.Journal.TurnSanitizer.TurnSanitizer.__abandon_turn()`
	# @used-by tests/241–260/258.py::T258::t3
	@classmethod
	def on_turn_abandoned(cls, turns_dir: Path, cid: str, turn_key: str) -> dict[str, int]:
		folder, key, clean_cid = (Path(turns_dir), str(turn_key or '').strip(), str(cid or '').strip())
		if clean_cid:
			from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
			ActiveTurnPointer.clear_if_turn_key(folder, clean_cid, key)
		return {'tmp_files': cls.__cleanup_turn_tmps(folder, key) if key and folder.is_dir() else 0}
	# 2027-01-02
	# "Implement RecyclableGcService for V3 recyclable contour retention (Slice S5)":
	# https://github.com/dmitry-ai/harness/issues/1683
	# @used-by :meth:`Df.Harness.Completion.JournalReconciler.JournalReconciler.__sync_delivered_title()`
	# @used-by tests/241–260/258.py::T258::t9
	@classmethod
	def prune_expired_turn_sidecars(cls, turns_dir: Path, *, retention_seconds: float=RECYCLABLE_RETENTION_SECONDS, now_ts: float | None=None) -> list[str]:
		folder, removed = (Path(turns_dir), [])
		if folder.is_dir() and (not cls.__is_link(folder)):
			cutoff, open_keys = ((time.time() if None is now_ts else float(now_ts)) - float(retention_seconds), cls.__open_turn_keys(folder))
			for e in cls.__sorted_dir(folder):
				nm = e.name
				is_cand = (nm.endswith('-recovery') and e.is_dir()) or (nm.endswith(('-checkpoint-recovery.json', '.tmp')) and e.is_file())
				owned = (nm[:-9] in open_keys) if nm.endswith('-recovery') else ((nm[:-25] in open_keys) if nm.endswith('-checkpoint-recovery.json') else any((nm.startswith((f'{k}-', f'{k}.', f'.{k}-', f'.{k}.')) for k in open_keys)))
				if is_cand and (not owned) and cls.__entry_mtime(e) <= cutoff and cls.__remove_path(e):
					removed.append(nm)
		return removed
	# 2027-01-02
	# "Implement RecyclableGcService for V3 recyclable contour retention (Slice S5)":
	# https://github.com/dmitry-ai/harness/issues/1683
	# @used-by :func:`Df.Harness.lib.cli_registry_defs._register_cli_group()`
	@classmethod
	def register_commands(cls, register_fn: Any) -> None:
		register_fn('gc', 'Sweep expired unpinned V3 recyclable artifacts with 10-day retention and dirty worktree backup', (('project', {'type': Path}), ('--status', {'action': 'store_true', 'help': 'Preview expired recyclable candidates and pinned items without deleting'})), cls.exec_cli, exit_code_fn=lambda res: 0 if res.get('valid') else 2)
	# 2027-01-02
	# "Implement RecyclableGcService for V3 recyclable contour retention (Slice S5)":
	# https://github.com/dmitry-ai/harness/issues/1683
	# @used-by :meth:`Df.Harness.Shadow.ReplayRunner.ReplayRunner.run()`
	@staticmethod
	def shadow_replay_base(ws_root: str | Path) -> Path:
		from Df.Harness.lib.path_resolve import dfh_project_paths
		from Df.Harness.lib.storage import dfh_temp_dir_for
		pp = dfh_project_paths(ws_root, exact_root=True)
		return (dfh_temp_dir_for(ws_root, exact_root=True) if getattr(pp, 'is_v3', False) else pp.scratch_dir) / 'shadow-replay'
	# 2027-01-02
	# "Implement RecyclableGcService for V3 recyclable contour retention (Slice S5)":
	# https://github.com/dmitry-ai/harness/issues/1683
	# @used-by :meth:`Df.Harness.Hook.StopGate.StopGate.__run_post_allow_gc()`
	# @used-by tests/241–260/258.py::T258::t4
	@classmethod
	def sweep_stop_gate(cls, root: str | Path, *, limit: int=STOP_GATE_SWEEP_LIMIT, now_ts: float | None=None) -> dict[str, Any]:
		proj = Path(root).resolve()
		if not (proj / 'ꘖ/Ⰿ/♕/.v3-layout.json').is_file():
			r = cls.__empty_report(False, skipped_non_v3=True)
		else:
			try:
				r = cls(proj, now_ts=now_ts)._RecyclableGcService__sweep(apply=True, stop_gate_mode=True, limit=max(0, int(limit)))
			except OSError as exc:
				r = cls.__empty_report(False, errors=[str(exc)])
		return r