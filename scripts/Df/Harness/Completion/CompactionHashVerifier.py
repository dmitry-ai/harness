# 2026-12-21 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any
# 2027-01-02
# "Route V3 compaction and rule read-digests to ꘖ/♺/turns/read-digests (Slice R2)":
# https://github.com/dmitry-ai/harness/issues/1698
from Df.Harness.lib.path_template import dfh_is_linked
from Df.Harness.lib.storage import dfh_locked, dfh_replace_bytes
import hashlib
import json
import re
import time
# 2026-12-21 "Implement SHA-256 COMPACT-1 verification and live active_worktrees diagnostics": https://github.com/dmitry-ai/harness/issues/806
class CompactionHashVerifier:
	__MAX_HASH_BYTES = 16 * 1024 * 1024
	__SAFE_ID_RE = re.compile(r'[^A-Za-z0-9_.-]+')
	# @used-by :meth:`CompactionHashVerifier.extract_recorded_hashes()`
	@classmethod
	def __collect_index_hashes(cls, root_res: Path, index_payload: Mapping[str, Any] | None) -> dict[str, str]:
		r: dict[str, str] = {}
		entries = index_payload.get('file_index') if isinstance(index_payload, Mapping) else None
		for entry in entries if isinstance(entries, Sequence) else ():
			sha = entry.get('sha256') if isinstance(entry, Mapping) else None
			raw_p = entry.get('path') if isinstance(entry, Mapping) else None
			if raw_p and isinstance(sha, str) and sha:
				r[cls.__resolve_rel(root_res, str(raw_p))[1].lower()] = sha
		return r
	# 2027-01-02
	# "Route V3 compaction and rule read-digests to ꘖ/♺/turns/read-digests (Slice R2)":
	# https://github.com/dmitry-ai/harness/issues/1698
	# @used-by :meth:`CompactionHashVerifier.read_digests_dir()`
	# @used-by :meth:`CompactionHashVerifier.recovery_paths()`
	@staticmethod
	def __ensure_temp_gitignore(temp_dir: Path) -> None:
		if not dfh_is_linked(temp_dir):
			gi = temp_dir / '.gitignore'
			if (not gi.is_file()) or b'*\n' != gi.read_bytes():
				temp_dir.mkdir(parents=True, exist_ok=True)
				dfh_replace_bytes(gi, b'*\n')
	# @used-by :meth:`CompactionHashVerifier.build_recovery_receipt()`
	@classmethod
	def __existing_hashes(cls, root: Path, receipt_path: Path | None, read_fn: Any) -> dict[str, str]:
		r: dict[str, str] = {}
		if None is not read_fn and None is not receipt_path and receipt_path.is_file():
			try:
				data = read_fn(receipt_path)
			except (OSError, ValueError):
				data = None
			if isinstance(data, Mapping):
				r.update(cls.extract_recorded_hashes(root, data, None))
		return r
	# @used-by :meth:`CompactionHashVerifier.record_pre_read_digest()`
	@classmethod
	def __find_turns_dir(cls, base: Path) -> tuple[Path, Path] | None:
		r: tuple[Path, Path] | None = None
		for depth, anc in enumerate((base, *base.parents)):
			if 6 < depth:
				break
			# 2027-01-02
			# "Route V3 compaction and rule read-digests to ꘖ/♺/turns/read-digests (Slice R2)":
			# https://github.com/dmitry-ai/harness/issues/1698
			rels = ('ꘖ/Ⰿ/♕/turns',) if cls.__is_v3_root(anc) else ('ꘖ/data/turns', '_/ꘖ/data/turns')
			for rel in rels:
				cand = anc / rel
				if cand.is_dir() and (not dfh_is_linked(cand)):
					r = (anc.resolve(), cand.resolve())
					break
			if None is not r:
				break
		return r
	# 2027-01-02
	# "Route V3 compaction and rule read-digests to ꘖ/♺/turns/read-digests (Slice R2)":
	# https://github.com/dmitry-ai/harness/issues/1698
	# @used-by :meth:`CompactionHashVerifier.__find_turns_dir()`
	# @used-by :meth:`CompactionHashVerifier.read_digests_dir()`
	# @used-by :meth:`CompactionHashVerifier.recovery_paths()`
	@staticmethod
	def __is_v3_root(anc: Path) -> bool:
		s = anc / 'ꘖ/Ⰿ/♕/.v3-layout.json'
		return s.is_file() and (not any((dfh_is_linked(p) for p in (anc / 'ꘖ', anc / 'ꘖ/Ⰿ', anc / 'ꘖ/Ⰿ/♕', s))))
	# @used-by :meth:`CompactionHashVerifier.build_recovery_receipt()`
	@classmethod
	def __load_pre_read_digests(cls, root: Path, turns_dir: Path | None, conversation_id: str | None) -> dict[str, str]:
		r: dict[str, str] = {}
		cid = cls.__safe_cid(conversation_id)
		# 2027-01-02
		# "Route V3 compaction and rule read-digests to ꘖ/♺/turns/read-digests (Slice R2)":
		# https://github.com/dmitry-ai/harness/issues/1698
		fp = (cls.read_digests_dir(turns_dir) / f'{cid}.json') if None is not turns_dir and cid else None
		data = cls.__read_json_mapping(fp)
		entries = data.get('digests') if isinstance(data, Mapping) else None
		if isinstance(entries, Mapping):
			root_res = root.resolve()
			for raw_p, rec in entries.items():
				sha = rec.get('sha256') if isinstance(rec, Mapping) else rec
				if isinstance(sha, str) and sha:
					r[cls.__resolve_rel(root_res, str(raw_p))[1].lower()] = sha
		return r
	# @used-by :meth:`CompactionHashVerifier.__load_pre_read_digests()`
	@staticmethod
	def __read_json_mapping(fp: Path | None) -> Mapping[str, Any] | None:
		r: Mapping[str, Any] | None = None
		if None is not fp and fp.is_file():
			try:
				raw = json.loads(fp.read_text(encoding='utf-8'))
			except (OSError, ValueError):
				raw = None
			r = raw if isinstance(raw, Mapping) else None
		return r
	# @used-by :meth:`CompactionHashVerifier.record_pre_read_digest()`
	@classmethod
	def __persist_read_digest(cls, tdir: Path, cid: str, rel: str, sha: str) -> bool:
		# 2027-01-02
		# "Route V3 compaction and rule read-digests to ꘖ/♺/turns/read-digests (Slice R2)":
		# https://github.com/dmitry-ai/harness/issues/1698
		fp, r = (cls.read_digests_dir(tdir, ensure_gitignore=True) / f'{cid}.json', False)
		try:
			fp.parent.mkdir(parents=True, exist_ok=True)
			with dfh_locked(fp.with_suffix('.lock'), timeout=0):
				cur = json.loads(fp.read_text(encoding='utf-8')) if fp.is_file() else {}
				digests = dict(cur.get('digests')) if isinstance(cur, Mapping) and isinstance(cur.get('digests'), Mapping) else {}
				digests[rel] = {'sha256': sha, 'ts': time.time()}
				dfh_replace_bytes(fp, (json.dumps({'conversation_id': cid, 'digests': digests}, ensure_ascii=False, indent='\t', sort_keys=True) + '\n').encode('utf-8'))
				r = True
		except (OSError, TimeoutError, ValueError):
			r = False
		return r
	# @used-by :meth:`CompactionHashVerifier.__collect_index_hashes()`
	# @used-by :meth:`CompactionHashVerifier.__load_pre_read_digests()`
	# @used-by :meth:`CompactionHashVerifier.build_file_hashes()`
	# @used-by :meth:`CompactionHashVerifier.extract_recorded_hashes()`
	# @used-by :meth:`CompactionHashVerifier.record_pre_read_digest()`
	# @used-by :meth:`CompactionHashVerifier.verify_evicted_files()`
	@staticmethod
	def __resolve_rel(root_res: Path, raw_p: str) -> tuple[Path, str]:
		p_obj = Path(raw_p)
		resolved = (p_obj if p_obj.is_absolute() else (root_res / p_obj)).resolve()
		return (resolved, resolved.relative_to(root_res).as_posix() if resolved.is_relative_to(root_res) else resolved.as_posix())
	# @used-by :meth:`CompactionHashVerifier.__load_pre_read_digests()`
	# @used-by :meth:`CompactionHashVerifier.record_pre_read_digest()`
	@classmethod
	def __safe_cid(cls, conversation_id: str | None) -> str:
		raw = str(conversation_id or '').strip()
		return cls.__SAFE_ID_RE.sub('-', raw).strip('-.')[:64] if raw else ''
	# @used-by :meth:`CompactionHashVerifier.build_recovery_receipt()`
	@classmethod
	def build_file_hashes(cls, root: Path, paths: Sequence[str], *, existing_hashes: Mapping[str, str] | None=None) -> dict[str, str]:
		root_res = root.resolve()
		prior = {k.replace('\\', '/').lower(): v for k, v in (existing_hashes or {}).items() if isinstance(v, str) and v}
		r: dict[str, str] = {}
		for ps in (str(p or '').strip() for p in (paths or ())):
			if ps:
				_, rel = cls.__resolve_rel(root_res, ps)
				sha = prior.get(rel.lower())
				if None is not sha:
					r[rel] = sha
		return dict(sorted(r.items()))
	# @used-by :func:`Df.Harness.lib.completion_recovery._execute_checkpoint_recovery()`
	# @used-by tests/241–260/260.py::T260::t13
	@classmethod
	def build_recovery_receipt(cls, root: Path, key: str, comp: Mapping[str, Any], compact_mode: bool, rel_dir: str, now_fn: Any, *, receipt_path: Path | None=None, read_fn: Any=None, conversation_id: str | None=None, turns_dir: Path | None=None) -> dict[str, Any]:
		pre_reads, evicted = (list(comp.get('pre_checkpoint_read_files') or []), list(comp.get('evicted_unreread_files') or []))
		eff_tdir = turns_dir if None is not turns_dir else (receipt_path.parent if None is not receipt_path else None)
		baseline = cls.__existing_hashes(root, receipt_path, read_fn)
		baseline.update(cls.__load_pre_read_digests(root, eff_tdir, conversation_id))
		hashes = cls.build_file_hashes(root, [*pre_reads, *evicted], existing_hashes=baseline)
		return {'baseline_source': 'pre_read_digests', 'turn_key': key, 'recovered_at': now_fn(), 'compact_mode': compact_mode, 'covered_checkpoint_step': comp.get('last_checkpoint_step'), 'checkpoint_steps': list(comp.get('checkpoint_steps') or []), 'pre_checkpoint_tool_steps': list(comp.get('pre_checkpoint_tool_steps') or []), 'pre_checkpoint_read_files': pre_reads, 'post_checkpoint_read_files': list(comp.get('post_checkpoint_read_files') or []), 'evicted_unreread_files': evicted, 'recovery_dir': rel_dir, 'file_hashes': hashes}
	# @used-by :meth:`CompactionHashVerifier.__existing_hashes()`
	# @used-by :meth:`CompactionHashVerifier.verify_evicted_files()`
	@classmethod
	def extract_recorded_hashes(cls, root: Path, receipt: Mapping[str, Any] | None, index_payload: Mapping[str, Any] | None=None) -> dict[str, str]:
		root_res = root.resolve()
		use_index = not (isinstance(receipt, Mapping) and 'pre_read_digests' == receipt.get('baseline_source'))
		r = cls.__collect_index_hashes(root_res, index_payload) if use_index else {}
		f_hashes = receipt.get('file_hashes') if isinstance(receipt, Mapping) else None
		for raw_p, sha in f_hashes.items() if isinstance(f_hashes, Mapping) else ():
			if isinstance(sha, str) and sha:
				r[cls.__resolve_rel(root_res, str(raw_p))[1].lower()] = sha
		return r
	# @used-by :meth:`CompactionHashVerifier.record_pre_read_digest()`
	# @used-by :meth:`CompactionHashVerifier.verify_evicted_files()`
	@classmethod
	def hash_file(cls, path: Path, *, hash_fn=None) -> str | None:
		try:
			raw = path.read_bytes() if path.is_file() and cls.__MAX_HASH_BYTES >= path.stat().st_size else None
		except OSError:
			raw = None
		return None if None is raw else (hash_fn(raw) if None is not hash_fn else hashlib.sha256(raw).hexdigest())
	# 2027-01-02
	# "Route V3 compaction and rule read-digests to ꘖ/♺/turns/read-digests (Slice R2)":
	# https://github.com/dmitry-ai/harness/issues/1698
	# @used-by :meth:`CompactionHashVerifier.__load_pre_read_digests()`
	# @used-by :meth:`CompactionHashVerifier.__persist_read_digest()`
	# @used-by :meth:`Df.Harness.Gate.RuleReadWindowStore.RuleReadWindowStore.store_path()`
	# @used-by tests/241–260/260.py::T260::t13
	@classmethod
	def read_digests_dir(cls, turns_dir: Path, *, ensure_gitignore: bool=False) -> Path:
		td = Path(turns_dir).resolve()
		if not (4 <= len(td.parts) and ('ꘖ', 'Ⰿ', '♕', 'turns') == td.parts[-4:] and cls.__is_v3_root(td.parents[3])):
			r = td / 'read-digests'
		else:
			temp_dir = td.parents[3] / 'ꘖ/♺'
			if ensure_gitignore:
				cls.__ensure_temp_gitignore(temp_dir)
			r = temp_dir / 'turns/read-digests'
		return r
	# @used-by :func:`Df.Harness.lib.completion_compaction.dfh_compaction_status()`
	# @used-by :meth:`CompactionHashVerifier.verify_evicted_files()`
	@staticmethod
	def receipt_covers_checkpoint(receipt: Mapping[str, Any] | None, last_cp: Any) -> bool:
		cov = receipt.get('covered_checkpoint_step') if isinstance(receipt, Mapping) else None
		return isinstance(receipt, Mapping) and (None is last_cp or (isinstance(cov, int) and cov >= last_cp))
	# @used-by :meth:`Df.Harness.Aspect.Observers.PreToolReceiptObserver.PreToolReceiptObserver.__record_read_digest()`
	# @used-by :meth:`Df.Harness.Gate.PreToolPostAllowRecorder.PreToolPostAllowRecorder.__record_read_digest()`
	# @used-by tests/241–260/260.py::T260::t13
	@classmethod
	def record_pre_read_digest(cls, target_path: str | Path, payload: Mapping[str, Any] | None=None) -> bool:
		r = False
		raw_t = str(target_path or '').strip()
		p_map = payload if isinstance(payload, Mapping) else {}
		cid = cls.__safe_cid(str(p_map.get('conversationId') or p_map.get('conversation_id') or p_map.get('sessionId') or p_map.get('session_id') or ''))
		cwd_raw = str(p_map.get('cwd') or '').strip()
		if raw_t and cid:
			base = Path(cwd_raw).resolve() if cwd_raw else Path(raw_t).resolve().parent
			found = cls.__find_turns_dir(base) or cls.__find_turns_dir(Path(raw_t).resolve().parent)
			if None is not found:
				root_res, tdir = found
				disk_p, rel = cls.__resolve_rel(root_res, raw_t)
				sha = cls.hash_file(disk_p)
				if None is not sha:
					r = cls.__persist_read_digest(tdir, cid, rel, sha)
		return r
	# 2027-01-02
	# "Route compaction recovery and arch review lookups to V3 contours (Slice B4)":
	# https://github.com/dmitry-ai/harness/issues/1713
	# @used-by :func:`Df.Harness.lib.completion_compaction._read_recovery_artifacts()`
	# @used-by :func:`Df.Harness.lib.completion_compaction.dfh_write_compaction_index_file()`
	# @used-by :func:`Df.Harness.lib.completion_recovery._execute_checkpoint_recovery()`
	# @used-by tests/241–260/252.py::T252::t3
	@classmethod
	def recovery_paths(cls, turns_dir: Path, key: str, *, ensure_gitignore: bool=False) -> tuple[Path, Path]:
		td = Path(turns_dir).resolve()
		if not (4 <= len(td.parts) and ('ꘖ', 'Ⰿ', '♕', 'turns') == td.parts[-4:] and cls.__is_v3_root(td.parents[3])):
			r = (td / f'{key}-recovery', td / f'{key}-checkpoint-recovery.json')
		else:
			temp_dir = td.parents[3] / 'ꘖ/♺'
			if ensure_gitignore:
				cls.__ensure_temp_gitignore(temp_dir)
			base = temp_dir / 'turns' / key
			r = (base / 'recovery', base / 'checkpoint-recovery.json')
		return r
	# @used-by :func:`Df.Harness.lib.completion_compaction.dfh_compaction_status()`
	@classmethod
	def verify_evicted_files(cls, root: Path, evicted_files: Sequence[str], *, post_writes: Sequence[str]=(), receipt: Mapping[str, Any] | None=None, index_payload: Mapping[str, Any] | None=None, last_checkpoint_step: Any=None, hash_fn=None) -> tuple[list[str], list[str]]:
		if not cls.receipt_covers_checkpoint(receipt, last_checkpoint_step):
			r = (list(evicted_files), [])
		else:
			root_res, rem, ok = (root.resolve(), [], [])
			recorded = cls.extract_recorded_hashes(root_res, receipt, index_payload)
			written = {cls.__resolve_rel(root_res, str(w))[1].lower() for w in (post_writes or ()) if str(w or '').strip()}
			for raw_p in evicted_files or ():
				disk_p, rel = cls.__resolve_rel(root_res, str(raw_p))
				exp = recorded.get(rel.lower())
				cur = cls.hash_file(disk_p, hash_fn=hash_fn) if (None is not exp and rel.lower() not in written) else None
				(ok if None is not exp and cur == exp else rem).append(str(raw_p))
			r = (rem, ok)
		return r