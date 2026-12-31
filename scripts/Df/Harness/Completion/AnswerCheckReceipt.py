# 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping
from pathlib import Path
from typing import Any
from Df.Core.Git.ImmutableGitReadCache import ImmutableGitReadCache
from Df.Harness.Completion.PrimaryDeliverableCheckpoint import PrimaryDeliverableCheckpoint
from Df.Harness.Meta.HeaderRenderer import HeaderRenderer
from Df.Harness.lib.completion_core import dfh_persist, dfh_turns_folder
from Df.Harness.lib.path_resolve import dfh_project_paths
import hashlib
import json
import os
# 2026-12-31
# "Add AnswerCheckReceipt for single-pass answer-prepare verification":
# https://github.com/dmitry-ai/harness/issues/1590
class AnswerCheckReceipt:
	SCHEMA_VERSION = 1
	__FINGERPRINT_KEYS = ('blocked_report', 'body_sha256', 'evidence_dir_sig', 'policy_sha256', 'repos_head_map_sha256', 'response_sha256', 'transcript_size_mtime', 'turn_key', 'turn_state_sha256')
	__PREFIX = 'df-ac-receipt:v1:'
	# 2026-12-31
	# "Add AnswerCheckReceipt for single-pass answer-prepare verification":
	# https://github.com/dmitry-ai/harness/issues/1590
	# @used-by :meth:`AnswerCheckReceipt.build()`
	# @used-by :meth:`AnswerCheckReceipt.verify()`
	@classmethod
	def __canonical_digest(cls, fields: Mapping[str, Any]) -> str:
		payload = {k: fields[k] for k in cls.__FINGERPRINT_KEYS}
		payload['schema_version'] = cls.SCHEMA_VERSION
		raw = cls.__PREFIX + json.dumps(payload, ensure_ascii=False, separators=(',', ':'), sort_keys=True)
		return hashlib.sha256(raw.encode('utf-8')).hexdigest()
	# 2026-12-31
	# "Add AnswerCheckReceipt for single-pass answer-prepare verification":
	# https://github.com/dmitry-ai/harness/issues/1590
	# @used-by :meth:`AnswerCheckReceipt.build()`
	# @used-by :meth:`AnswerCheckReceipt.verify()`
	@classmethod
	def __compute_fields(cls, root: Path, turn_key: str, response: str, ctx: Mapping[str, Any]) -> dict[str, Any]:
		ops = ctx.get('ops') if isinstance(ctx.get('ops'), Mapping) else None
		tdir = (ops.get('folder') or dfh_turns_folder)(root) if ops else dfh_turns_folder(root)
		body = HeaderRenderer.strip_leading(response or '')
		return {'blocked_report': bool(ctx.get('blocked_report')), 'body_sha256': hashlib.sha256(body.encode('utf-8')).hexdigest(), 'evidence_dir_sig': cls.__evidence_sig(root), 'policy_sha256': cls.__policy_sha(ctx), 'repos_head_map_sha256': cls.__repos_head_sig(root, ctx), 'response_sha256': hashlib.sha256((response or '').encode('utf-8')).hexdigest(), 'transcript_size_mtime': cls.__transcript_sig(ctx), 'turn_key': str(turn_key or '').strip(), 'turn_state_sha256': cls.__file_sha(tdir / f'{str(turn_key or "").strip()}.json')}
	# 2026-12-31
	# "Add AnswerCheckReceipt for single-pass answer-prepare verification":
	# https://github.com/dmitry-ai/harness/issues/1590
	# @used-by :meth:`AnswerCheckReceipt.__compute_fields()`
	@staticmethod
	def __evidence_sig(root: Path) -> str:
		ev_dir = dfh_project_paths(root, exact_root=True).evidence_dir
		rows: list[str] = []
		if ev_dir.is_dir():
			for dirpath, dirnames, filenames in os.walk(ev_dir):
				dirnames.sort()
				for fn in sorted(filenames):
					fp = Path(dirpath) / fn
					try:
						st = fp.stat()
						rows.append(f'{fp.relative_to(ev_dir).as_posix()}:{st.st_size}:{st.st_mtime_ns}')
					except OSError:
						continue
		return hashlib.sha256('\n'.join(rows).encode('utf-8')).hexdigest()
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
	# 2026-12-31
	# "Add AnswerCheckReceipt for single-pass answer-prepare verification":
	# https://github.com/dmitry-ai/harness/issues/1590
	# @used-by :meth:`AnswerCheckReceipt.__compute_fields()`
	@staticmethod
	def __policy_sha(ctx: Mapping[str, Any]) -> str:
		raw = ctx.get('policy_sha256')
		if isinstance(raw, str) and raw.strip():
			r = raw.strip()
		elif None is not (pol := ctx.get('aspect_policy')):
			r = str(getattr(pol, 'policy_sha256', None) or (pol.get('policy_sha256') if isinstance(pol, Mapping) else '') or '').strip()
		else:
			val = ctx.get('value') if isinstance(ctx.get('value'), Mapping) else {}
			ap = val.get('aspect_policy') if isinstance(val.get('aspect_policy'), Mapping) else {}
			r = str(ap.get('policy_sha256') or '').strip()
		return r
	# 2026-12-31
	# "Add AnswerCheckReceipt for single-pass answer-prepare verification":
	# https://github.com/dmitry-ai/harness/issues/1590
	# @used-by :meth:`AnswerCheckReceipt.__repos_head_sig()`
	@staticmethod
	def __collect_repo_candidates(root: Path, ctx: Mapping[str, Any]) -> list[Path]:
		cands: list[Path] = [Path(root).resolve()]
		if (sub := cands[0] / 'Ⰿ/≻/♕/⛯').is_dir():
			cands.append(sub)
		val = ctx.get('value') if isinstance(ctx.get('value'), Mapping) else {}
		for key in ('code_lifecycle_check', 'issue_first_check'):
			chk = val.get(key)
			repos = chk.get('repos') if isinstance(chk, Mapping) else None
			if isinstance(repos, Mapping):
				cands.extend((Path(str(rp)).resolve() for rp in repos if str(rp).strip()))
		return cands
	# 2026-12-31
	# "Add AnswerCheckReceipt for single-pass answer-prepare verification":
	# https://github.com/dmitry-ai/harness/issues/1590
	# @used-by :meth:`AnswerCheckReceipt.__compute_fields()`
	@classmethod
	def __repos_head_sig(cls, root: Path, ctx: Mapping[str, Any]) -> str:
		cands = sorted(set(cls.__collect_repo_candidates(root, ctx)), key=lambda x: x.as_posix().lower())
		heads = {p.as_posix().lower(): oid for p in cands if (oid := ImmutableGitReadCache.read_head_oid(p))}
		return hashlib.sha256(json.dumps(heads, ensure_ascii=False, separators=(',', ':'), sort_keys=True).encode('utf-8')).hexdigest()
	# 2026-12-31
	# "Add AnswerCheckReceipt for single-pass answer-prepare verification":
	# https://github.com/dmitry-ai/harness/issues/1590
	# @used-by :meth:`AnswerCheckReceipt.__compute_fields()`
	@staticmethod
	def __transcript_sig(ctx: Mapping[str, Any]) -> str:
		native = ctx.get('native') if isinstance(ctx.get('native'), Mapping) else {}
		val = ctx.get('value') if isinstance(ctx.get('value'), Mapping) else {}
		raw_p = next((str(v).strip() for v in (native.get('transcript_path'), native.get('source_path'), val.get('transcript_path')) if v and str(v).strip()), '')
		try:
			st = Path(raw_p).stat() if raw_p and Path(raw_p).is_file() else None
			r = f'{st.st_size}:{st.st_mtime_ns}' if None is not st else ''
		except OSError:
			r = ''
		return r
	# 2026-12-31
	# "Add AnswerCheckReceipt for single-pass answer-prepare verification":
	# https://github.com/dmitry-ai/harness/issues/1590
	# @used-by :meth:`AnswerCheckReceipt.persist_if_valid()`
	# @used-by tests/221–240/239.py::T239::t1
	# @used-by tests/221–240/239.py::T239::t2
	# @used-by tests/221–240/239.py::T239::t4
	@classmethod
	def build(cls, root: Path, turn_key: str, response: str, ctx: Mapping[str, Any]) -> dict[str, Any]:
		fields = cls.__compute_fields(Path(root).resolve(), turn_key, response, ctx)
		return {**fields, 'receipt_sha256': cls.__canonical_digest(fields), 'schema_version': cls.SCHEMA_VERSION}
	# 2026-12-31
	# "Add AnswerCheckReceipt for single-pass answer-prepare verification":
	# https://github.com/dmitry-ai/harness/issues/1590
	# @used-by :meth:`AnswerCheckReceipt.persist_if_valid()`
	# @used-by tests/221–240/239.py::T239::t1
	# @used-by tests/221–240/239.py::T239::t2
	# @used-by tests/221–240/239.py::T239::t4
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
		tk = str(result.get('turn_key') or '').strip()
		if result.get('valid') and 'primary' == result.get('role') and tk and (not payload.get('lite_deferred_diagnostics')):
			eff_resp = str(payload.get('response') or response)
			cls.persist(root, tk, cls.build(root, tk, eff_resp, payload), ops=payload.get('ops'))
		return result
	# 2026-12-31
	# "Add AnswerCheckReceipt for single-pass answer-prepare verification":
	# https://github.com/dmitry-ai/harness/issues/1590
	# @used-by :meth:`AnswerCheckReceipt.persist()`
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
		ok = cls.verify_for_preparer(runner, ops)
		if not ok:
			for fn in checks:
				fn()
		return ok
	# 2026-12-31
	# "Add AnswerCheckReceipt for single-pass answer-prepare verification":
	# https://github.com/dmitry-ai/harness/issues/1590
	# @used-by :meth:`AnswerCheckReceipt.verify_for_preparer()`
	# @used-by tests/221–240/239.py::T239::t1
	# @used-by tests/221–240/239.py::T239::t2
	@classmethod
	def verify(cls, root: Path, turn_key: str, response: str, ctx: Mapping[str, Any]) -> dict[str, Any]:
		path = cls.receipt_path(root, turn_key, ops=ctx.get('ops') if isinstance(ctx.get('ops'), Mapping) else None)
		r: dict[str, Any] = {'present': path.is_file(), 'valid': False}
		if path.is_file():
			try:
				rec = json.loads(path.read_text(encoding='utf-8'))
			except (OSError, ValueError):
				rec = None
			if isinstance(rec, Mapping) and int is type(rec.get('schema_version')) and cls.SCHEMA_VERSION == rec.get('schema_version'):
				exp = cls.__compute_fields(Path(root).resolve(), turn_key, response, ctx)
				if all((rec.get(k) == exp[k] for k in cls.__FINGERPRINT_KEYS)) and rec.get('receipt_sha256') == cls.__canonical_digest(exp):
					r = {'present': True, 'receipt': dict(rec), 'valid': True}
		return r
	# 2026-12-31
	# "Add AnswerCheckReceipt for single-pass answer-prepare verification":
	# https://github.com/dmitry-ai/harness/issues/1590
	# @used-by :meth:`AnswerCheckReceipt.run_pre_hygiene()`
	@classmethod
	def verify_for_preparer(cls, runner: Any, ops: Mapping[str, Any]) -> bool:
		tk = str(runner.value.get('key') or runner.result.get('turn_key') or '').strip()
		if (not tk) or (not cls.receipt_path(runner.root, tk, ops=ops).is_file()):
			r = False
		else:
			ctx = {'aspect_policy': runner.active_policy(), 'blocked_report': runner.blocked_report, 'native': runner.native, 'ops': ops, 'value': runner.value}
			r = cls.verify(runner.root, tk, runner.response, ctx)['valid']
			if r:
				runner.result.pop('_begin_hygiene_fresh', None)
		return r