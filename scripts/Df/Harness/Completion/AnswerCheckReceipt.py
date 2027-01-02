# 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping
from pathlib import Path
from typing import Any
from Df.Core.Git.ImmutableGitReadCache import ImmutableGitReadCache
# 2027-01-01
# "Validate benign Antigravity byte-tails in AnswerCheckReceipt before dfh_begin":
# https://github.com/dmitry-ai/harness/issues/1612
from Df.Harness.Codec.JsonlLineCodec import JsonlLineCodec
from Df.Harness.Command.CommandParser import CommandParser
from Df.Harness.Completion.PrimaryDeliverableCheckpoint import PrimaryDeliverableCheckpoint
from Df.Harness.Meta.HeaderRenderer import HeaderRenderer
from Df.Harness.Tdd.OutcomeParser import OutcomeParser
from Df.Harness.lib.completion_core import dfh_env_conversation_id, dfh_journal_dir, dfh_persist, dfh_read_meta, dfh_turn_lock, dfh_turns_folder
from Df.Harness.lib.hook_runtime_ops import dfh_find_open_turn_state_for_session
from Df.Harness.lib.path_resolve import dfh_load_registry, dfh_project_paths, dfh_same_project_root
from Df.Harness.lib.path_schema import dfh_canonicalize_root_dir
from Df.Harness.lib.runtime_context import dfh_platform_name
from Df.Harness.lib.runtime_instances import dfh_platform_adapter_name
from Df.Harness.lib.storage import dfh_locked
from Df.Harness.lib.trace_common import dfh_parse_tool_args
import hashlib
import json
import os
# 2026-12-31
# "Add AnswerCheckReceipt for single-pass answer-prepare verification":
# https://github.com/dmitry-ai/harness/issues/1590
class AnswerCheckReceipt:
	SCHEMA_VERSION = 1
	# 2027-01-01
	# "Validate benign Antigravity byte-tails in AnswerCheckReceipt before dfh_begin":
	# https://github.com/dmitry-ai/harness/issues/1612
	__ALLOWED_BG_TOOLS = frozenset({'command_status', 'update_focus', 'update_steps'})
	__BENIGN_EPH_PREFIXES = ('Context Meter:', 'Harness PreInvocation:')
	__FINGERPRINT_KEYS = ('blocked_report', 'body_sha256', 'checked_byte_offset', 'evidence_dir_sig', 'policy_sha256', 'repos_head_map_sha256', 'response_sha256', 'transcript_path', 'transcript_prefix_sha256', 'transcript_size_mtime', 'transcript_tail_sha256', 'turn_key', 'turn_snapshot_sha256', 'turn_state_sha256')
	__NATIVE_SNAP_KEYS = ('active_turn_id', 'conversation_id', 'instance', 'native_backend', 'platform', 'primary', 'source_file', 'workspace_root')
	__PREFIX = 'df-ac-receipt:v1:'
	__STATIC_KEYS = ('blocked_report', 'body_sha256', 'evidence_dir_sig', 'policy_sha256', 'repos_head_map_sha256', 'response_sha256', 'transcript_path', 'turn_key', 'turn_state_sha256')
	__TURN_SNAP_KEYS = ('aborted', 'clarifications', 'compaction', 'completed', 'completion_step', 'conversation_id', 'effort', 'embedded_artifacts', 'final_step', 'issue_actions', 'model', 'owned', 'request_timestamp', 'requests', 'response_timestamp', 'start_step', 'touched_files', 'turn_artifacts', 'turn_id', 'turn_index')
	# 2027-01-01
	# "Validate benign Antigravity byte-tails in AnswerCheckReceipt before dfh_begin":
	# https://github.com/dmitry-ai/harness/issues/1612
	# @used-by :meth:`AnswerCheckReceipt.__compute_fields()`
	# @used-by :meth:`AnswerCheckReceipt.build()`
	@classmethod
	def __build_turn_snapshot(cls, ctx: Mapping[str, Any]) -> dict[str, Any] | None:
		nat, trn = (ctx.get('native'), ctx.get('turn'))
		return {'native': {k: nat[k] for k in cls.__NATIVE_SNAP_KEYS if k in nat}, 'turn': {k: trn[k] for k in cls.__TURN_SNAP_KEYS if k in trn}} if isinstance(nat, Mapping) and isinstance(trn, Mapping) else None
	# 2026-12-31
	# "Add AnswerCheckReceipt for single-pass answer-prepare verification":
	# https://github.com/dmitry-ai/harness/issues/1590
	# @used-by :meth:`AnswerCheckReceipt.build()`
	# @used-by :meth:`AnswerCheckReceipt.verify()`
	@classmethod
	def __canonical_digest(cls, fields: Mapping[str, Any]) -> str:
		payload = {**{k: fields[k] for k in cls.__FINGERPRINT_KEYS}, 'schema_version': cls.SCHEMA_VERSION}
		return hashlib.sha256((cls.__PREFIX + json.dumps(payload, ensure_ascii=False, separators=(',', ':'), sort_keys=True)).encode('utf-8')).hexdigest()
	# 2026-12-31
	# "Add AnswerCheckReceipt for single-pass answer-prepare verification":
	# https://github.com/dmitry-ai/harness/issues/1590
	# @used-by :meth:`AnswerCheckReceipt.build()`
	# @used-by :meth:`AnswerCheckReceipt.verify()`
	@classmethod
	def __compute_fields(cls, root: Path, turn_key: str, response: str, ctx: Mapping[str, Any]) -> dict[str, Any]:
		ops = ctx.get('ops') if isinstance(ctx.get('ops'), Mapping) else None
		tdir = (ops.get('folder') or dfh_turns_folder)(root) if ops else dfh_turns_folder(root)
		# 2027-01-01
		# "Validate benign Antigravity byte-tails in AnswerCheckReceipt before dfh_begin":
		# https://github.com/dmitry-ai/harness/issues/1612
		tx_path, offset, pref_sha, tail_sha, size_mt = cls.__transcript_meta(ctx)
		return {'blocked_report': bool(ctx.get('blocked_report')), 'body_sha256': hashlib.sha256(HeaderRenderer.strip_leading(response or '').encode('utf-8')).hexdigest(), 'checked_byte_offset': offset, 'evidence_dir_sig': cls.__evidence_sig(root), 'policy_sha256': cls.__policy_sha(ctx), 'repos_head_map_sha256': cls.__repos_head_sig(root, ctx), 'response_sha256': hashlib.sha256((response or '').encode('utf-8')).hexdigest(), 'transcript_path': tx_path, 'transcript_prefix_sha256': pref_sha, 'transcript_size_mtime': size_mt, 'transcript_tail_sha256': tail_sha, 'turn_key': str(turn_key or '').strip(), 'turn_snapshot_sha256': cls.__json_sha(cls.__build_turn_snapshot(ctx)), 'turn_state_sha256': cls.__file_sha(tdir / f'{str(turn_key or "").strip()}.json')}
	# 2026-12-31
	# "Add AnswerCheckReceipt for single-pass answer-prepare verification":
	# https://github.com/dmitry-ai/harness/issues/1590
	# @used-by :meth:`AnswerCheckReceipt.__compute_fields()`
	@staticmethod
	def __evidence_sig(root: Path) -> str:
		ev_dir = dfh_project_paths(root, exact_root=True).evidence_dir
		rows: list[str] = []
		for dp, dns, fns in os.walk(ev_dir) if ev_dir.is_dir() else ():
			dns.sort()
			for fn in sorted(fns):
				try:
					st = (fp := Path(dp) / fn).stat()
					rows.append(f'{fp.relative_to(ev_dir).as_posix()}:{st.st_size}:{st.st_mtime_ns}')
				except OSError:
					continue
		return hashlib.sha256('\n'.join(rows).encode('utf-8')).hexdigest()
	# 2027-01-01
	# "Validate benign Antigravity byte-tails in AnswerCheckReceipt before dfh_begin":
	# https://github.com/dmitry-ai/harness/issues/1612
	# @used-by :meth:`AnswerCheckReceipt.__load_fast_bundle()`
	@staticmethod
	def __fast_preconditions_ok(root: Path, val: Mapping[str, Any], snap: Any, req_ctx: tuple[str, str, Mapping[str, Any], Mapping[str, Any]]) -> bool:
		eff_plat, cid, cfg, ops = req_ctx
		r = False
		if isinstance(snap, Mapping) and isinstance(snap.get('native'), Mapping) and isinstance(snap.get('turn'), Mapping):
			nat, trn, dir_fn = (snap['native'], snap['turn'], ops.get('directory') or dfh_journal_dir)
			ws, src, be = (nat.get('workspace_root'), str(nat.get('source_file') or '').strip(), str(val.get('native_backend') or '').strip())
			j_ok = None is cfg.get('journal_directory') or dir_fn(root, val.get('journal')) == dir_fn(root, cfg.get('journal_directory'))
			be_ok = (not cfg.get('backend')) or str(Path(cfg['backend']).resolve()) == str(Path(be).resolve())
			src_ok = bool(src) and ((not be) or (not Path(be).is_dir()) or Path(src).resolve().is_relative_to(Path(be).resolve()))
			owner_ok = ((not cfg.get('platform')) or eff_plat.lower() == str(val.get('platform') or '').strip().lower()) and ((not cid) or cid.lower() == str(val.get('conversation_id') or '').strip().lower())
			gates_ok = val.get('status') in ('open', 'prepared') and (not val.get('admission_failure')) and isinstance(val.get('journal_baseline'), Mapping) and (not (isinstance(val.get('aspect_policy'), Mapping) and val['aspect_policy'].get('pending_retry'))) and val.get('requests') == trn.get('requests') and all((not (isinstance(v, Mapping) and False is v.get('verified')) for k, v in val.items() if k.endswith('_check')))
			r = gates_ok and (not val.get('corrupt_transcript_fallback')) and 'primary' == val.get('role', 'primary') and bool(val.get('journal_required', True)) and dfh_same_project_root(val.get('project_root'), root) and j_ok and be_ok and owner_ok and bool(nat.get('primary')) and (not trn.get('completed')) and ((not ws) or dfh_same_project_root(ws, root)) and src_ok and nat.get('conversation_id') == val.get('conversation_id') and trn.get('turn_id') == val.get('native_turn_id')
		return r
	# 2026-12-31
	# "Add AnswerCheckReceipt for single-pass answer-prepare verification":
	# https://github.com/dmitry-ai/harness/issues/1590
	# @used-by :meth:`AnswerCheckReceipt.__compute_fields()`
	@staticmethod
	def __file_sha(path: Path) -> str:
		try:
			r = hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else ''
		except OSError:
			r = ''
		return r
	# 2027-01-01
	# "Validate benign Antigravity byte-tails in AnswerCheckReceipt before dfh_begin":
	# https://github.com/dmitry-ai/harness/issues/1612
	# @used-by :meth:`AnswerCheckReceipt.__tail_is_benign()`
	@classmethod
	def __is_benign_row(cls, row: Any, rec: Mapping[str, Any]) -> bool:
		r = False
		if isinstance(row, Mapping):
			rtype, txt = (str(row.get('type') or '').strip(), str(row.get('content') or ''))
			if 'GENERIC' == rtype:
				r = None is OutcomeParser.extract_ended_bg_task_id(txt) and '[Message]' not in txt and (not OutcomeParser.EXIT_CODE_RE.search(txt) or cls.__is_passing_check_output(txt, rec))
			elif rtype in ('EPHEMERAL_MESSAGE', 'SYSTEM_MESSAGE'):
				hdr = txt.split('content=', 1)[0]
				bg_ok = ('[Message]' not in txt) or ('sender=system' not in hdr and '/task-' in hdr and 'has gone idle' not in txt)
				r = (bg_ok and cls.__is_passing_check_output(txt, rec)) if None is not OutcomeParser.extract_ended_bg_task_id(txt) else ('[Message]' not in txt and any((p in txt for p in cls.__BENIGN_EPH_PREFIXES)))
			elif 'PLANNER_RESPONSE' == rtype:
				tcs = row.get('tool_calls')
				r = isinstance(tcs, list) and bool(tcs) and all((cls.__is_benign_tool_call(tc) for tc in tcs))
		return r
	# 2027-01-01
	# "Validate benign Antigravity byte-tails in AnswerCheckReceipt before dfh_begin":
	# https://github.com/dmitry-ai/harness/issues/1612
	# @used-by :meth:`AnswerCheckReceipt.__is_benign_row()`
	@classmethod
	def __is_benign_tool_call(cls, tc: Any) -> bool:
		r = False
		if isinstance(tc, Mapping):
			name, args = (str(tc.get('name') or '').strip(), dfh_parse_tool_args(tc.get('args')))
			if name in cls.__ALLOWED_BG_TOOLS:
				r = True
			elif 'manage_task' == name:
				r = str(args.get('Action') or '').strip().lower() in ('list', 'status')
			elif 'run_command' == name and 1 == len(invs := CommandParser.parse_all(str(args.get('CommandLine') or '').strip())):
				r = (not invs[0].redirects) and (not invs[0].has_heredoc) and CommandParser.classify_invocation(invs[0]) in (('harness', 'answer-check'), ('harness', 'answer-prepare'))
		return r
	# 2027-01-01
	# "Validate benign Antigravity byte-tails in AnswerCheckReceipt before dfh_begin":
	# https://github.com/dmitry-ai/harness/issues/1612
	# @used-by :meth:`AnswerCheckReceipt.__is_benign_row()`
	@staticmethod
	def __is_passing_check_output(txt: str, rec: Mapping[str, Any]) -> bool:
		r = False
		if 0 == OutcomeParser(txt).parse().get('exit_code') and '"read_only"' in txt and '"valid"' in txt:
			dec = json.JSONDecoder()
			for pos in (i for i, ch in enumerate(txt) if '{' == ch):
				try:
					obj = dec.raw_decode(txt, pos)[0]
					if isinstance(obj, dict) and True is obj.get('read_only') and True is obj.get('valid') and obj.get('turn_key') == rec.get('turn_key') and obj.get('response_sha256') == rec.get('response_sha256'):
						r = True
						break
				except ValueError:
					continue
		return r
	# 2027-01-01
	# "Validate benign Antigravity byte-tails in AnswerCheckReceipt before dfh_begin":
	# https://github.com/dmitry-ai/harness/issues/1612
	# @used-by :meth:`AnswerCheckReceipt.__compute_fields()`
	# @used-by :meth:`AnswerCheckReceipt.__repos_head_sig()`
	# @used-by :meth:`AnswerCheckReceipt.verify()`
	@staticmethod
	def __json_sha(data: Any) -> str:
		return hashlib.sha256(json.dumps(data, ensure_ascii=False, separators=(',', ':'), sort_keys=True).encode('utf-8')).hexdigest() if None is not data else ''
	# 2027-01-01
	# "Validate benign Antigravity byte-tails in AnswerCheckReceipt before dfh_begin":
	# https://github.com/dmitry-ai/harness/issues/1612
	# @used-by :meth:`AnswerCheckReceipt.try_fast_prepare()`
	@classmethod
	def __load_fast_bundle(cls, root: Path, response: str, tgt: tuple[str, str, str], ctx_pair: tuple[Mapping[str, Any], Mapping[str, Any]]) -> tuple[Path, dict[str, Any], dict[str, Any], dict[str, Any]] | None:
		from Df.Harness.Gate.PlanDeliverableSpecification import PlanDeliverableSpecification
		(eff_plat, cid, tk), (cfg, ops) = (tgt, ctx_pair)
		tdir = (ops.get('folder') or dfh_turns_folder)(root)
		spath, r = (tdir / f'{tk}.json', None)
		val, raw_rec = (cls.__read_json_dict(spath, ops.get('read') or dfh_read_meta), cls.__read_json_dict(cls.receipt_path(root, tk, ops=ops)))
		snap = raw_rec.get('turn_snapshot') if isinstance(raw_rec, Mapping) else None
		if isinstance(val, dict) and cls.__fast_preconditions_ok(root, val, snap, (eff_plat, cid, cfg, ops)):
			pol = PlanDeliverableSpecification.resolve_answer_policy(root=root, turns_dir=tdir, turn=snap['turn'], native=snap['native'], turn_state=val)
			v = cls.verify(root, tk, response, {'aspect_policy': pol, 'blocked_report': False, 'native': snap['native'], 'ops': ops, 'value': val})
			if v['valid']:
				r = (spath, val, v['receipt'], snap)
		return r
	# 2026-12-31
	# "Add AnswerCheckReceipt for single-pass answer-prepare verification":
	# https://github.com/dmitry-ai/harness/issues/1590
	# @used-by :meth:`AnswerCheckReceipt.__compute_fields()`
	@staticmethod
	def __policy_sha(ctx: Mapping[str, Any]) -> str:
		raw, pol, val = (ctx.get('policy_sha256'), ctx.get('aspect_policy'), ctx.get('value') if isinstance(ctx.get('value'), Mapping) else {})
		if isinstance(raw, str) and raw.strip():
			r = raw.strip()
		else:
			src = pol if None is not pol else (val.get('aspect_policy') if isinstance(val.get('aspect_policy'), Mapping) else {})
			r = str(getattr(src, 'policy_sha256', None) or (src.get('policy_sha256') if isinstance(src, Mapping) else '') or '').strip()
		return r
	# 2027-01-01
	# "Validate benign Antigravity byte-tails in AnswerCheckReceipt before dfh_begin":
	# https://github.com/dmitry-ai/harness/issues/1612
	# @used-by :meth:`AnswerCheckReceipt.__load_fast_bundle()`
	# @used-by :meth:`AnswerCheckReceipt.verify()`
	@staticmethod
	def __read_json_dict(path: Path, reader: Any=None) -> dict[str, Any] | None:
		try:
			loaded = (reader(path) if None is not reader else json.loads(path.read_bytes().decode('utf-8'))) if path.is_file() else None
		except (OSError, UnicodeDecodeError, ValueError):
			loaded = None
		return loaded if isinstance(loaded, dict) else None
	# 2027-01-01
	# "Validate benign Antigravity byte-tails in AnswerCheckReceipt before dfh_begin":
	# https://github.com/dmitry-ai/harness/issues/1612
	# @used-by :meth:`AnswerCheckReceipt.__transcript_matches()`
	# @used-by :meth:`AnswerCheckReceipt.__transcript_meta()`
	@staticmethod
	def __read_prefix_tail(path: Path, offset: int | None=None) -> tuple[int, int, str, str] | None:
		r: tuple[int, int, str, str] | None = None
		try:
			with path.open('rb') as fh:
				st = os.fstat(fh.fileno())
				eff = st.st_size if None is offset else offset
				if st.st_size >= eff:
					pref = fh.read(min(4096, eff))
					fh.seek(max(0, eff - 256))
					r = (st.st_size, st.st_mtime_ns, hashlib.sha256(pref).hexdigest(), hashlib.sha256(fh.read(eff - max(0, eff - 256))).hexdigest())
		except OSError:
			r = None
		return r
	# 2026-12-31
	# "Add AnswerCheckReceipt for single-pass answer-prepare verification":
	# https://github.com/dmitry-ai/harness/issues/1590
	# @used-by :meth:`AnswerCheckReceipt.__compute_fields()`
	@classmethod
	def __repos_head_sig(cls, root: Path, ctx: Mapping[str, Any]) -> str:
		cands: list[Path] = [Path(root).resolve()]
		if (sub := cands[0] / 'Ⰿ/≻/♕/⛯').is_dir():
			cands.append(sub)
		val = ctx.get('value') if isinstance(ctx.get('value'), Mapping) else {}
		for key in ('code_lifecycle_check', 'issue_first_check'):
			if isinstance(repos := (val.get(key).get('repos') if isinstance(val.get(key), Mapping) else None), Mapping):
				cands.extend((Path(str(rp)).resolve() for rp in repos if str(rp).strip()))
		return cls.__json_sha({p.as_posix().lower(): oid for p in sorted(set(cands), key=lambda x: x.as_posix().lower()) if (oid := ImmutableGitReadCache.read_head_oid(p))})
	# 2027-01-01
	# "Validate benign Antigravity byte-tails in AnswerCheckReceipt before dfh_begin":
	# https://github.com/dmitry-ai/harness/issues/1612
	# @used-by :meth:`AnswerCheckReceipt.try_fast_prepare()`
	@classmethod
	def __run_fast_preparer(cls, root: Path, response: str, bundle: tuple[Path, dict[str, Any], dict[str, Any], dict[str, Any]], ctx_pair: tuple[Mapping[str, Any], Mapping[str, Any]]) -> dict[str, Any]:
		from Df.Harness.Completion.AnswerPreparer import AnswerPreparer
		# 2027-01-02
		# "Remove dfh_ensure_project_journal_upgraded call sites across completion and workflow modules (Slice A2)":
		# https://github.com/dmitry-ai/harness/issues/1704
		(spath, val, rec, snap), (cfg, ops) = (bundle, ctx_pair)
		snap_nat, snap_trn, plat = (dict(snap['native']), dict(snap['turn']), str(val.get('platform') or '').strip().lower())
		fast_ops = {**ops, 'native': lambda *_a, **_k: {**snap_nat, 'turns': [snap_trn if cls.__transcript_matches(rec, None, plat) else {**snap_trn, 'requests': []}]}, 'state': lambda *_a, **_k: (spath, val)}
		res = cfg['build_result'](root, spath, val, snap_trn, dry_run=False, ops=ops)
		return AnswerPreparer(root, response, res, snap_nat, snap_trn, blocked_report=False, response_path=cfg.get('response_path'), _ops=fast_ops).run()
	# 2027-01-01
	# "Validate benign Antigravity byte-tails in AnswerCheckReceipt before dfh_begin":
	# https://github.com/dmitry-ai/harness/issues/1612
	# @used-by :meth:`AnswerCheckReceipt.__transcript_matches()`
	@classmethod
	def __tail_is_benign(cls, path: Path, offset: int, rec: Mapping[str, Any]) -> bool:
		try:
			with path.open('rb') as fh:
				fh.seek(offset)
				lines = JsonlLineCodec.split_bytes_keepends(fh.read())
			r = bool(lines) and all((cls.__is_benign_row(json.loads(ln.decode('utf-8')), rec) for ln in lines))
		except (OSError, UnicodeDecodeError, ValueError):
			r = False
		return r
	# 2027-01-01
	# "Validate benign Antigravity byte-tails in AnswerCheckReceipt before dfh_begin":
	# https://github.com/dmitry-ai/harness/issues/1612
	# @used-by :meth:`AnswerCheckReceipt.__run_fast_preparer()`
	# @used-by :meth:`AnswerCheckReceipt.verify()`
	@classmethod
	def __transcript_matches(cls, rec: Mapping[str, Any], exp: Mapping[str, Any] | None, platform: str) -> bool:
		offset, raw_p = (rec.get('checked_byte_offset'), str(rec.get('transcript_path') or '').strip())
		if int is not type(offset) or 0 > offset:
			r = False
		elif not raw_p:
			r = 0 == offset and '' == rec.get('transcript_size_mtime') and (None is exp or '' == exp.get('transcript_size_mtime'))
		elif None is (pt := cls.__read_prefix_tail(Path(raw_p), offset)) or pt[2] != rec.get('transcript_prefix_sha256') or pt[3] != rec.get('transcript_tail_sha256'):
			r = False
		elif pt[0] == offset:
			r = f'{pt[0]}:{pt[1]}' == rec.get('transcript_size_mtime')
		else:
			r = 'antigravity' == platform and '.jsonl' == Path(raw_p).suffix.lower() and cls.__tail_is_benign(Path(raw_p), offset, rec)
		return r
	# 2027-01-01
	# "Validate benign Antigravity byte-tails in AnswerCheckReceipt before dfh_begin":
	# https://github.com/dmitry-ai/harness/issues/1612
	# @used-by :meth:`AnswerCheckReceipt.__compute_fields()`
	@classmethod
	def __transcript_meta(cls, ctx: Mapping[str, Any]) -> tuple[str, int, str, str, str]:
		nat, val = (ctx.get('native') if isinstance(ctx.get('native'), Mapping) else {}, ctx.get('value') if isinstance(ctx.get('value'), Mapping) else {})
		raw_p = next((str(v).strip() for v in (nat.get('source_file'), nat.get('transcript_path'), nat.get('source_path'), val.get('transcript_path')) if v and str(v).strip()), '')
		p_res = Path(raw_p).resolve() if raw_p and Path(raw_p).is_file() else None
		pt = cls.__read_prefix_tail(p_res) if None is not p_res else None
		return (str(p_res), pt[0], pt[2], pt[3], f'{pt[0]}:{pt[1]}') if None is not p_res and None is not pt else ('', 0, '', '', '')
	# 2026-12-31
	# "Add AnswerCheckReceipt for single-pass answer-prepare verification":
	# https://github.com/dmitry-ai/harness/issues/1590
	# @used-by :meth:`AnswerCheckReceipt.persist_if_valid()`
	# @used-by tests/221–240/239.py::T239::t1
	# @used-by tests/221–240/239.py::T239::t10
	# @used-by tests/221–240/239.py::T239::t2
	# @used-by tests/221–240/239.py::T239::t4
	# @used-by tests/221–240/239.py::T239::t6
	# @used-by tests/221–240/239.py::T239::t7
	# @used-by tests/221–240/239.py::T239::t8
	# @used-by tests/221–240/239.py::T239::t9
	@classmethod
	def build(cls, root: Path, turn_key: str, response: str, ctx: Mapping[str, Any]) -> dict[str, Any]:
		# 2027-01-01
		# "Validate benign Antigravity byte-tails in AnswerCheckReceipt before dfh_begin":
		# https://github.com/dmitry-ai/harness/issues/1612
		fields, snap = (cls.__compute_fields(Path(root).resolve(), turn_key, response, ctx), cls.__build_turn_snapshot(ctx))
		return {**fields, 'receipt_sha256': cls.__canonical_digest(fields), 'schema_version': cls.SCHEMA_VERSION, **({'turn_snapshot': snap} if None is not snap else {})}
	# 2026-12-31
	# "Add AnswerCheckReceipt for single-pass answer-prepare verification":
	# https://github.com/dmitry-ai/harness/issues/1590
	# @used-by :meth:`AnswerCheckReceipt.persist_if_valid()`
	# @used-by tests/221–240/239.py::T239::t1
	# @used-by tests/221–240/239.py::T239::t10
	# @used-by tests/221–240/239.py::T239::t2
	# @used-by tests/221–240/239.py::T239::t4
	# @used-by tests/221–240/239.py::T239::t6
	# @used-by tests/221–240/239.py::T239::t7
	# @used-by tests/221–240/239.py::T239::t8
	# @used-by tests/221–240/239.py::T239::t9
	@classmethod
	def persist(cls, root: Path, turn_key: str, receipt: Mapping[str, Any], *, ops: Mapping[str, Any] | None=None) -> Path:
		path = cls.receipt_path(root, turn_key, ops=ops)
		dfh_persist(path, dict(receipt))
		return path
	# 2026-12-31
	# "Add AnswerCheckReceipt for single-pass answer-prepare verification":
	# https://github.com/dmitry-ai/harness/issues/1590
	# @used-by :func:`Df.Harness.lib.completion_commands.dfh_check_answer()`
	@classmethod
	def persist_if_valid(cls, root: Path, result: dict[str, Any], payload: Mapping[str, Any], response: str) -> dict[str, Any]:
		if result.get('valid') and 'primary' == result.get('role') and (tk := str(result.get('turn_key') or '').strip()) and (not payload.get('lite_deferred_diagnostics')):
			cls.persist(root, tk, cls.build(root, tk, str(payload.get('response') or response), payload), ops=payload.get('ops'))
		return result
	# 2026-12-31
	# "Add AnswerCheckReceipt for single-pass answer-prepare verification":
	# https://github.com/dmitry-ai/harness/issues/1590
	# @used-by :meth:`AnswerCheckReceipt.__load_fast_bundle()`
	# @used-by :meth:`AnswerCheckReceipt.persist()`
	# @used-by :meth:`AnswerCheckReceipt.try_fast_prepare()`
	# @used-by :meth:`AnswerCheckReceipt.verify()`
	# @used-by :meth:`AnswerCheckReceipt.verify_for_preparer()`
	# @used-by tests/221–240/239.py::T239::t3
	@staticmethod
	def receipt_path(root: Path, turn_key: str, *, ops: Mapping[str, Any] | None=None) -> Path:
		tdir = (ops.get('folder') or dfh_turns_folder)(Path(root).resolve()) if ops else dfh_turns_folder(Path(root).resolve())
		return Path(tdir) / f'{str(turn_key or "").strip()}-answer-check-receipt.json'
	# 2026-12-31
	# "Add AnswerCheckReceipt for single-pass answer-prepare verification":
	# https://github.com/dmitry-ai/harness/issues/1590
	# @used-by :meth:`AnswerCheckReceipt.run_hygiene()`
	@classmethod
	def resolve_hygiene_fns(cls, runner: Any, ops: Mapping[str, Any], seal_fn: Any) -> tuple[Any, Any, Any]:
		from Df.Harness.lib.completion_checks import dfh_issue_first_status, dfh_tdd_status
		fresh = bool(runner.result.pop('_begin_hygiene_fresh', False))
		if_fn = (lambda *_a, **_k: runner.result['issue_first_check']) if fresh and isinstance(runner.result.get('issue_first_check'), dict) else (ops.get('issue_first_status') or dfh_issue_first_status)
		tdd_fn = (lambda *_a, **_k: runner.result['tdd_check']) if fresh and isinstance(runner.result.get('tdd_check'), dict) else (ops.get('tdd_status') or dfh_tdd_status)
		if None is (lc_raw := ops.get('code_lifecycle_status')):
			from agent_tools.issue_lifecycle import code_and_issue_lifecycle_status
			lc_raw = code_and_issue_lifecycle_status
		return (if_fn, PrimaryDeliverableCheckpoint.wrap_lifecycle_sealer(lc_raw, runner.value, seal_fn), tdd_fn)
	# 2026-12-31
	# "Add AnswerCheckReceipt for single-pass answer-prepare verification":
	# https://github.com/dmitry-ai/harness/issues/1590
	# @used-by :meth:`Df.Harness.Completion.AnswerPreparer.AnswerPreparer.__check_turn_hygiene()`
	@classmethod
	def run_hygiene(cls, runner: Any, ops: Mapping[str, Any], seal_fn: Any) -> None:
		from Df.Harness.lib.blocked_report_ops import dfh_evaluate_runner_code_hygiene
		from Df.Harness.lib.completion_checks import dfh_intermediate_or_language_issues
		if_fn, lc_fn, tdd_fn = cls.resolve_hygiene_fns(runner, ops, seal_fn)
		dfh_evaluate_runner_code_hygiene(runner, issue_first_fn=if_fn, lifecycle_fn=lc_fn, tdd_fn=tdd_fn)
		lang_issues = (ops.get('lang_issues') or (lambda reqs, resp: dfh_intermediate_or_language_issues(reqs, resp, ops=ops)))(runner.turn['requests'], runner.response)
		runner.value['language_and_stub_check'] = {'verified': not lang_issues, 'issues': lang_issues}
		if lang_issues:
			runner._fail_gate('language_and_stub', '; '.join(lang_issues))
	# 2026-12-31
	# "Add AnswerCheckReceipt for single-pass answer-prepare verification":
	# https://github.com/dmitry-ai/harness/issues/1590
	# @used-by :meth:`Df.Harness.Completion.AnswerPreparer.AnswerPreparer.run()`
	@classmethod
	def run_pre_hygiene(cls, runner: Any, ops: Mapping[str, Any], checks: tuple[Any, ...]) -> bool:
		if not (ok := cls.verify_for_preparer(runner, ops)):
			for fn in checks:
				fn()
		return ok
	# 2027-01-01
	# "Validate benign Antigravity byte-tails in AnswerCheckReceipt before dfh_begin":
	# https://github.com/dmitry-ai/harness/issues/1612
	# @used-by :func:`Df.Harness.lib.completion_commands.dfh_prepare_once()`
	# @used-by tests/221–240/239.py::T239::t10
	@classmethod
	def try_fast_prepare(cls, root: Any, response: str, cfg: Mapping[str, Any], ops: Mapping[str, Any]) -> dict[str, Any] | None:
		r: dict[str, Any] | None = None
		if (not cfg.get('blocked_report')) and (not any((k in ops for k in ('begin', 'native', 'state')))):
			root_p = dfh_canonicalize_root_dir(root, dfh_load_registry())
			tdir = (ops.get('folder') or dfh_turns_folder)(root_p)
			eff_plat = (ops.get('platform_name') or (lambda p: dfh_platform_name(p, settings_fn=ops.get('settings'))))(cfg.get('platform'))
			cid = str(cfg.get('conversation') or '').strip() or dfh_env_conversation_id(dfh_platform_adapter_name(eff_plat, settings_fn=ops.get('settings'))) or ''
			tk = str(cfg.get('expected_turn_key') or '').strip() or (str(found[1].get('key') or '').strip() if cid and None is not (found := dfh_find_open_turn_state_for_session(tdir, cid, include_prepared=True)) else '')
			if tk and cls.receipt_path(root_p, tk, ops=ops).is_file():
				with (ops.get('locked') or dfh_locked)(dfh_turn_lock(root_p, tk, ops=ops)):
					if None is not (bundle := cls.__load_fast_bundle(root_p, response, (eff_plat, cid, tk), (cfg, ops))):
						r = cls.__run_fast_preparer(root_p, response, bundle, (cfg, ops))
		return r
	# 2026-12-31
	# "Add AnswerCheckReceipt for single-pass answer-prepare verification":
	# https://github.com/dmitry-ai/harness/issues/1590
	# @used-by :meth:`AnswerCheckReceipt.__load_fast_bundle()`
	# @used-by :meth:`AnswerCheckReceipt.verify_for_preparer()`
	# @used-by tests/221–240/239.py::T239::t1
	# @used-by tests/221–240/239.py::T239::t2
	# @used-by tests/221–240/239.py::T239::t6
	# @used-by tests/221–240/239.py::T239::t7
	@classmethod
	def verify(cls, root: Path, turn_key: str, response: str, ctx: Mapping[str, Any]) -> dict[str, Any]:
		path = cls.receipt_path(root, turn_key, ops=ctx.get('ops') if isinstance(ctx.get('ops'), Mapping) else None)
		# 2027-01-01
		# "Validate benign Antigravity byte-tails in AnswerCheckReceipt before dfh_begin":
		# https://github.com/dmitry-ai/harness/issues/1612
		rec, r = (cls.__read_json_dict(path), {'present': path.is_file(), 'valid': False})
		if None is not rec and int is type(rec.get('schema_version')) and cls.SCHEMA_VERSION == rec.get('schema_version') and all((k in rec for k in cls.__FINGERPRINT_KEYS)):
			exp = cls.__compute_fields(Path(root).resolve(), turn_key, response, ctx)
			plat = str(((ctx.get('native') or {}).get('platform') if isinstance(ctx.get('native'), Mapping) else '') or ((ctx.get('value') or {}).get('platform') if isinstance(ctx.get('value'), Mapping) else '')).strip().lower()
			if cls.__json_sha(rec.get('turn_snapshot')) == rec.get('turn_snapshot_sha256') and rec.get('receipt_sha256') == cls.__canonical_digest(rec) and all((rec.get(k) == exp[k] for k in cls.__STATIC_KEYS)) and cls.__transcript_matches(rec, exp, plat):
				r = {'present': True, 'receipt': dict(rec), 'valid': True}
		return r
	# 2026-12-31
	# "Add AnswerCheckReceipt for single-pass answer-prepare verification":
	# https://github.com/dmitry-ai/harness/issues/1590
	# @used-by :meth:`AnswerCheckReceipt.run_pre_hygiene()`
	@classmethod
	def verify_for_preparer(cls, runner: Any, ops: Mapping[str, Any]) -> bool:
		tk = str(runner.value.get('key') or runner.result.get('turn_key') or '').strip()
		r = bool(tk) and cls.receipt_path(runner.root, tk, ops=ops).is_file() and cls.verify(runner.root, tk, runner.response, {'aspect_policy': runner.active_policy(), 'blocked_report': runner.blocked_report, 'native': runner.native, 'ops': ops, 'value': runner.value})['valid']
		if r:
			runner.result.pop('_begin_hygiene_fresh', None)
		return r