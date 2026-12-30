# 2026-12-29 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any
from Df.Core.Codec.FileUriCodec import FileUriCodec
from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
from Df.Harness.Codec.PathUriCodec import PathUriCodec
from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
# 2026-12-30
# "Enforce analytical mutation fallthrough on refreshed PreToolUse policies in DenialPolicyRefresher":
# https://github.com/dmitry-ai/harness/issues/1360
from Df.Harness.Gate.AnalyticalToolCallSpecification import AnalyticalToolCallSpecification
from Df.Harness.Gate.EmergencyOverrideStore import EmergencyOverrideStore
from Df.Harness.Gate.HookWorkspaceLocator import HookWorkspaceLocator
# 2026-12-29
# "Wire bounded DenialPolicyRefresher proxy into PreToolRegistry":
# https://github.com/dmitry-ai/harness/issues/1285
from Df.Harness.Model.CognitiveProfile import CognitiveProfile
from Df.Harness.Policy.ActivePolicyProjection import ActivePolicyProjection
from Df.Harness.Policy.JournalReferenceAttachmentReader import JournalReferenceAttachmentReader
from Df.Harness.Policy.PolicyCompilerService import PolicyCompilerService
from Df.Harness.Policy.PriorAssistantContextReader import PriorAssistantContextReader
from Df.Harness.Policy.PriorTurnContext import PriorTurnContext
from Df.Harness.lib.storage import dfh_locked, dfh_replace_bytes
import dataclasses
import json
# 2026-12-29
# "Wire bounded DenialPolicyRefresher proxy into PreToolRegistry":
# https://github.com/dmitry-ai/harness/issues/1285
import math
import time
# 2026-12-29
# "Add bounded PreToolUse denial policy refresh proxy via DenialPolicyRefresher":
# https://github.com/dmitry-ai/harness/issues/1255
class DenialPolicyRefresher:
	MAX_REFRESH_PER_ASPECT = 1
	REFRESH_STATE_KEY = 'denial_refresh_aspects'
	# 2026-12-29
	# "Wire bounded DenialPolicyRefresher proxy into PreToolRegistry":
	# https://github.com/dmitry-ai/harness/issues/1285
	REFRESH_TIMEOUT_S = CognitiveProfile.DEFAULT_DENIAL_REFRESH_TIMEOUT_S
	__NON_PRIMARY_ROLES = frozenset({'arch', 'arch-auditor', 'arch-strategist', 'child', 'strategist'})
	# 2026-12-29
	# "Add bounded PreToolUse denial policy refresh proxy via DenialPolicyRefresher":
	# https://github.com/dmitry-ai/harness/issues/1255
	# @used-by :meth:`DenialPolicyRefresher.__resolve_pre_tool_turn()`
	@classmethod
	def __candidate_roots(cls, payload: Mapping[str, Any], target_path: str | None) -> list[Path]:
		out: list[Path] = []
		raw_cwd = str(payload.get('cwd') or '').strip()
		if raw_cwd:
			out.append(cls.__decode_root(raw_cwd))
		for raw_ws in (payload.get('workspacePaths') or payload.get('workspace_paths') or ()):
			if isinstance(raw_ws, str) and raw_ws.strip():
				out.append(cls.__decode_root(raw_ws))
		if target_path and str(target_path).strip():
			tp = cls.__decode_root(str(target_path))
			out.append(tp if tp.is_dir() else tp.parent)
		return list(dict.fromkeys(out))
	# 2026-12-29
	# "Add bounded PreToolUse denial policy refresh proxy via DenialPolicyRefresher":
	# https://github.com/dmitry-ai/harness/issues/1255
	# @used-by :meth:`DenialPolicyRefresher.__run_locked()`
	@classmethod
	def __commit_atomic(cls, tdir: Path, tk: str, update: Mapping[str, Any], lock_timeout: float) -> bool:
		r = False
		try:
			safe_tk, st_path = cls.__resolve_state_path(tdir, tk)
			with dfh_locked(tdir / f'turn-{safe_tk}.lock', timeout=max(0.05, float(lock_timeout))):
				st = cls.__load_state(st_path)
				if 'open' == str(st.get('status') or ''):
					cur = dict(st.get(cls.REFRESH_STATE_KEY) if isinstance(st.get(cls.REFRESH_STATE_KEY), Mapping) else {})
					st[cls.REFRESH_STATE_KEY] = {**cur, **{aid: int(cur.get(aid) or 0) + 1 for aid in (update.get('aspect_ids') or ())}}
					if None is not update.get('clean_doc'):
						st['aspect_policy'] = dict(update['clean_doc'])
					dfh_replace_bytes(st_path, (json.dumps(st, ensure_ascii=False, indent='\t', sort_keys=True) + '\n').encode('utf-8'))
					eff_cid, ap = (str(update.get('cid') or st.get('conversation_id') or '').strip(), st.get('aspect_policy'))
					if eff_cid and isinstance(ap, Mapping):
						ActivePolicyProjection.sync(tdir, eff_cid, safe_tk, ap)
					r = True
		except (OSError, TimeoutError, ValueError):
			r = False
		return r
	# 2026-12-29
	# "Add bounded PreToolUse denial policy refresh proxy via DenialPolicyRefresher":
	# https://github.com/dmitry-ai/harness/issues/1255
	# @used-by :meth:`DenialPolicyRefresher.__candidate_roots()`
	# @used-by :meth:`DenialPolicyRefresher.__follow_pointer()`
	@staticmethod
	def __decode_root(raw: str) -> Path:
		s = raw.strip()
		p = Path(FileUriCodec.decode_file_uri(s)) if s.lower().startswith('file://') else PathUriCodec.normalize_host_path(s)
		return p.resolve()
	# 2026-12-29
	# "Add bounded PreToolUse denial policy refresh proxy via DenialPolicyRefresher":
	# https://github.com/dmitry-ai/harness/issues/1255
	# @used-by :meth:`DenialPolicyRefresher.__resolve_pre_tool_turn()`
	@classmethod
	def __follow_pointer(cls, tdir: Path, cid: str) -> tuple[Path | None, str]:
		cur_tdir, visited, r = (tdir.resolve(), set(), (None, ''))
		for _ in range(4):
			key = cur_tdir.as_posix().lower()
			ptr = None if key in visited else ActiveTurnPointer.read(cur_tdir, cid)
			visited.add(key)
			if (not isinstance(ptr, Mapping)) or cls.__is_non_primary(ptr):
				break
			h_raw = str(ptr.get('handoff_target_root') or '').strip()
			nxt = cls.__turns_dir_for_root(cls.__decode_root(h_raw)) if h_raw else None
			if (not h_raw) or (None is not nxt and nxt.resolve() == cur_tdir):
				tk = str(ptr.get('turn_key') or '').strip()
				r = (Path(str(ptr.get('turns_dir') or cur_tdir)).resolve(), tk) if tk else (None, '')
				break
			if None is nxt:
				break
			cur_tdir = nxt.resolve()
		return r
	# 2026-12-29
	# "Add bounded PreToolUse denial policy refresh proxy via DenialPolicyRefresher":
	# https://github.com/dmitry-ai/harness/issues/1255
	# @used-by :meth:`DenialPolicyRefresher.maybe_recompile()`
	@staticmethod
	def __has_refresh_signal(tdir: Path, tk: str, st: Mapping[str, Any], cid: str) -> tuple[bool, PriorTurnContext]:
		reqs, clars = (st.get('requests') or (), st.get('clarifications') or ())
		step = st.get('native_start_step') if int is type(st.get('native_start_step')) else None
		# 2026-12-30
		# "Short-circuit redundant policy refreshes in DenialPolicyRefresher when referenced specs are
		# already compiled":
		# https://github.com/dmitry-ai/harness/issues/1359
		specs, ref_sha = JournalReferenceAttachmentReader.resolve_referenced_specs(tdir, tk, {'clarifications': clars, 'requests': reqs}, {'journal_dir': st.get('journal'), 'project_root': st.get('project_root')})
		pctx = PriorAssistantContextReader.load_prior_context(tdir, cid, tk, step) if cid else PriorTurnContext()
		has_uncompiled = any((not bool(it.get('policy_compiled', False)) for it in pctx.prior_user_requests))
		specs_uncompiled = bool(specs) and (not DenialPolicyRefresher.__specs_already_compiled(st, ref_sha))
		return (bool(specs_uncompiled or has_uncompiled), pctx)
	# 2026-12-29
	# "Add bounded PreToolUse denial policy refresh proxy via DenialPolicyRefresher":
	# https://github.com/dmitry-ai/harness/issues/1255
	# @used-by :meth:`DenialPolicyRefresher.__follow_pointer()`
	@classmethod
	def __is_non_primary(cls, ptr: Mapping[str, Any]) -> bool:
		role = str(ptr.get('role') or '').strip().lower()
		agent = str(ptr.get('agent') or '').strip().lower()
		return role in cls.__NON_PRIMARY_ROLES or agent in cls.__NON_PRIMARY_ROLES
	# 2026-12-29
	# "Add bounded PreToolUse denial policy refresh proxy via DenialPolicyRefresher":
	# https://github.com/dmitry-ai/harness/issues/1255
	# @used-by :meth:`DenialPolicyRefresher.__commit_atomic()`
	# @used-by :meth:`DenialPolicyRefresher.__run_locked()`
	# @used-by :meth:`DenialPolicyRefresher.maybe_recompile()`
	@staticmethod
	def __load_state(path: Path) -> dict[str, Any]:
		r: dict[str, Any] = {}
		if path.is_file() and (not HookWorkspaceLocator.is_link(path)):
			try:
				doc = json.loads(path.read_text(encoding='utf-8'))
				if isinstance(doc, dict):
					r = doc
			except (OSError, ValueError):
				r = {}
		return r
	# 2026-12-29
	# "Add bounded PreToolUse denial policy refresh proxy via DenialPolicyRefresher":
	# https://github.com/dmitry-ai/harness/issues/1255
	# @used-by :meth:`DenialPolicyRefresher.__run_locked()`
	@staticmethod
	def __merge_denial(pctx: PriorTurnContext, denial: Mapping[str, Any], aspect_ids: Sequence[str]) -> PriorTurnContext:
		raw_reason = str(denial.get('reason') or '').strip()
		missing_ids = [aid for aid in aspect_ids if aid not in raw_reason]
		eff_reason = f"[{', '.join(missing_ids)}] {raw_reason}".strip() if missing_ids else raw_reason
		disp = str(denial.get('target_display') or denial.get('target') or '').strip()
		rec = {'gate_name': str(denial.get('gate_name') or 'APP-ASPECTS-GATE').strip(), 'reason': eff_reason, 'target_display': disp, 'tool_name': str(denial.get('tool_name') or '').strip()}
		merged, _ = PriorTurnContext.normalize_denials([*pctx.recent_gate_denials, rec])
		return dataclasses.replace(pctx, recent_gate_denials=merged)
	# 2026-12-29
	# "Add bounded PreToolUse denial policy refresh proxy via DenialPolicyRefresher":
	# https://github.com/dmitry-ai/harness/issues/1255
	# @used-by :meth:`DenialPolicyRefresher.__run_locked()`
	@staticmethod
	def __merged_registry(tdir: Path, tk: str, extra_reg: Any) -> Any:
		if None is extra_reg:
			r = None
		else:
			from Df.Harness.App.AppRegistry import AppRegistry
			from Df.Harness.Aspect.AspectCatalog import AspectCatalog
			from Df.Harness.Aspect.AspectRegistry import AspectRegistry
			root = JournalReferenceAttachmentReader.resolve_project_root(tdir, tk)
			base = AppRegistry.merged_registry_for_root(root, AspectCatalog.default_registry()) if None is not root else AspectCatalog.default_registry()
			merged = AspectRegistry()
			seen: set[str] = set()
			for spec in (*base.all_specs(), *extra_reg.all_specs()):
				if spec.id not in seen:
					seen.add(spec.id)
					merged.register(spec)
			r = merged
		return r
	# 2026-12-29
	# "Add bounded PreToolUse denial policy refresh proxy via DenialPolicyRefresher":
	# https://github.com/dmitry-ai/harness/issues/1255
	# @used-by :meth:`DenialPolicyRefresher.__run_locked()`
	# @used-by :meth:`DenialPolicyRefresher.maybe_recompile()`
	@classmethod
	def __pending_aspects(cls, st: Mapping[str, Any], aspect_ids: Sequence[str]) -> list[str]:
		raw = st.get(cls.REFRESH_STATE_KEY)
		counts = raw if isinstance(raw, Mapping) else {}
		uniq = sorted({str(a).strip() for a in (aspect_ids or ()) if str(a).strip()})
		return [aid for aid in uniq if cls.MAX_REFRESH_PER_ASPECT > int(counts.get(aid) or 0)]
	# 2026-12-29
	# "Add bounded PreToolUse denial policy refresh proxy via DenialPolicyRefresher":
	# https://github.com/dmitry-ai/harness/issues/1255
	# @used-by :meth:`DenialPolicyRefresher.recompile_for_pre_tool()`
	@classmethod
	def __resolve_pre_tool_turn(cls, payload: Mapping[str, Any] | None, target_path: str | None) -> tuple[Path | None, str, str]:
		eff = payload if isinstance(payload, Mapping) else {}
		p_cid, _, _ = HookWorkspaceLocator.extract_payload_context(eff)
		cid = p_cid or str(eff.get('trajectory_id') or eff.get('conversation_id') or eff.get('session_id') or '').strip()
		r: tuple[Path | None, str, str] = (None, '', '')
		if cid:
			for root in cls.__candidate_roots(eff, target_path):
				tdir = cls.__turns_dir_for_root(root)
				if None is not tdir:
					eff_tdir, tk = cls.__follow_pointer(tdir, cid)
					if None is not eff_tdir and tk:
						r = (eff_tdir, cid, tk)
						break
		return r
	# 2026-12-29
	# "Add bounded PreToolUse denial policy refresh proxy via DenialPolicyRefresher":
	# https://github.com/dmitry-ai/harness/issues/1255
	# @used-by :meth:`DenialPolicyRefresher.__commit_atomic()`
	# @used-by :meth:`DenialPolicyRefresher.maybe_recompile()`
	@staticmethod
	def __resolve_state_path(tdir: Path, turn_key: str) -> tuple[str, Path]:
		tk = str(turn_key or '').strip()
		if (not tk) or tk in ('.', '..') or any((ch in tk for ch in ('/', '\\', '\x00'))):
			raise ValueError(f'Invalid turn_key for DenialPolicyRefresher: {turn_key!r}')
		st_path = tdir / f'{tk}.json'
		if st_path.parent.resolve() != tdir:
			raise ValueError(f'Turn state path escapes turns_dir: {turn_key!r}')
		return (tk, st_path)
	# 2026-12-29
	# "Add bounded PreToolUse denial policy refresh proxy via DenialPolicyRefresher":
	# https://github.com/dmitry-ai/harness/issues/1255
	# @used-by :meth:`DenialPolicyRefresher.maybe_recompile()`
	@classmethod
	def __run_locked(cls, tdir: Path, tk: str, denial: Mapping[str, Any], ctx_pack: Mapping[str, Any]) -> TurnAspectPolicy | None:
		st = cls.__load_state(ctx_pack['st_path'])
		pending = cls.__pending_aspects(st, denial.get('aspect_ids') or ()) if 'open' == str(st.get('status') or '') else []
		r: TurnAspectPolicy | None = None
		if pending and 0.05 <= (rem := ctx_pack['deadline'] - time.monotonic()):
			opts, cid, clean_doc, committed = (ctx_pack['opts'], ctx_pack['cid'], None, False)
			try:
				merged_ctx = cls.__merge_denial(ctx_pack['pctx'], denial, pending)
				plat = str(st.get('platform') or (st.get('aspect_policy') or {}).get('platform') or '').strip()
				step = st.get('native_start_step') if int is type(st.get('native_start_step')) else None
				eff_ops = {'journal_dir': st.get('journal'), 'project_root': st.get('project_root'), **(opts.get('ops') or {})}
				eff_reg = opts.get('registry') or cls.__merged_registry(tdir, tk, opts.get('extra_registry'))
				doc = PolicyCompilerService.compile_turn_policy(tdir, tk, conversation_id=cid, platform=plat, requests=st.get('requests') or (), clarifications=st.get('clarifications') or (), prior_policy=merged_ctx, registry=eff_reg, extractor=opts.get('extractor'), timeout=rem, backend=st.get('native_backend'), instance=st.get('instance'), ops=eff_ops, persist=False, cur_start_step=step)
				if isinstance(doc, Mapping) and (not doc.get('last_error')) and (not doc.get('pending_retry')):
					clean_doc = dict(doc)
			finally:
				committed = cls.__commit_atomic(tdir, tk, {'aspect_ids': pending, 'cid': cid, 'clean_doc': clean_doc}, min(1.0, max(0.05, ctx_pack['deadline'] - time.monotonic())))
			if committed and None is not clean_doc:
				r = TurnAspectPolicy.from_dict(clean_doc)
		return r
	# 2026-12-30
	# "Short-circuit redundant policy refreshes in DenialPolicyRefresher when referenced specs are
	# already compiled":
	# https://github.com/dmitry-ai/harness/issues/1359
	# @used-by :meth:`DenialPolicyRefresher.__has_refresh_signal()`
	@staticmethod
	def __specs_already_compiled(st: Mapping[str, Any], ref_sha: str) -> bool:
		ap = st.get('aspect_policy')
		r = False
		if isinstance(ap, Mapping) and ref_sha and ref_sha == str(ap.get('compiled_ref_sha') or '') and str(ap.get('circuit_key') or '').strip() and (not ap.get('pending_retry')) and (not ap.get('policy_verification_required')) and (not str(ap.get('last_error') or '').strip()) and (not str(ap.get('failed_circuit_key') or '').strip()):
			c_step, c_clar = (ap.get('compiled_user_step'), ap.get('compiled_clarifications_count'))
			steps = [v for it in (st.get('requests') or ()) if isinstance(it, Mapping) and int is type(v := it.get('native_step', it.get('step'))) and 0 <= v]
			clars = sum((1 for it in (st.get('clarifications') or ()) if isinstance(it, Mapping) and int is type(it.get('answer_step')) and 0 <= it['answer_step']))
			r = ((not steps) or (int is type(c_step) and max(steps) <= c_step)) and int is type(c_clar) and clars <= c_clar
		return r
	# 2026-12-29
	# "Add bounded PreToolUse denial policy refresh proxy via DenialPolicyRefresher":
	# https://github.com/dmitry-ai/harness/issues/1255
	# @used-by :meth:`DenialPolicyRefresher.__follow_pointer()`
	# @used-by :meth:`DenialPolicyRefresher.__resolve_pre_tool_turn()`
	@staticmethod
	def __turns_dir_for_root(root: Path) -> Path | None:
		found = HookWorkspaceLocator.fast_turns_dir(root)
		if None is not found:
			r: Path | None = found[1]
		else:
			from Df.Harness.lib import journal as dfh_journal
			r = dfh_journal.dfh_turns_dir(root, explicit_only=True)
		return r
	# 2026-12-29
	# "Wire bounded DenialPolicyRefresher proxy into PreToolRegistry":
	# https://github.com/dmitry-ai/harness/issues/1285
	# @used-by :meth:`DenialPolicyRefresher.maybe_recompile()`
	# @used-by tests/141–160/152.py::T152::t1
	# @used-by tests/141–160/152.py::T152::t5
	@classmethod
	def default_timeout_seconds(cls, config: Mapping[str, Any] | None=None) -> float:
		raw = CognitiveProfile.control_plane_config(config).get('denial_refresh_timeout_s')
		val = float(raw) if isinstance(raw, (int, float)) and (not isinstance(raw, bool)) else float('nan')
		return val if math.isfinite(val) and 0.05 <= val <= PolicyCompilerService.DEFAULT_TIMEOUT_S else cls.REFRESH_TIMEOUT_S
	# 2026-12-29
	# "Add bounded PreToolUse denial policy refresh proxy via DenialPolicyRefresher":
	# https://github.com/dmitry-ai/harness/issues/1255
	# @used-by :meth:`DenialPolicyRefresher.recompile_for_pre_tool()`
	# @used-by tests/141–160/152.py::T152::t6
	# @used-by tests/41–60/56.py::T56::t11
	# @used-by tests/41–60/56.py::T56::t12
	# @used-by tests/41–60/56.py::T56::t15
	@classmethod
	def maybe_recompile(cls, turns_dir: Path | str, turn_key: str, denial: Mapping[str, Any], opts: Mapping[str, Any] | None=None) -> TurnAspectPolicy | None:
		tdir, eff_opts, r = (Path(turns_dir).resolve(), dict(opts or {}), None)
		# 2026-12-29
		# "Wire bounded DenialPolicyRefresher proxy into PreToolRegistry":
		# https://github.com/dmitry-ai/harness/issues/1285
		cap = cls.default_timeout_seconds(eff_opts.get('config') if isinstance(eff_opts.get('config'), Mapping) else None)
		budget = min(max(0.05, float(eff_opts.get('timeout') or cap)), cap)
		deadline = time.monotonic() + budget
		try:
			tk, st_path = cls.__resolve_state_path(tdir, turn_key)
		except ValueError:
			tk, st_path = ('', None)
		st = cls.__load_state(st_path) if None is not st_path else {}
		cid = str(eff_opts.get('conversation_id') or st.get('conversation_id') or '').strip()
		pending = cls.__pending_aspects(st, denial.get('aspect_ids') or ()) if 'open' == str(st.get('status') or '') else []
		has_sig, pctx = cls.__has_refresh_signal(tdir, tk, st, cid) if pending else (False, PriorTurnContext())
		if pending and has_sig and 0.05 <= (rem := deadline - time.monotonic()):
			try:
				with dfh_locked(tdir / f'turn-{tk}-denial-refresh.lock', timeout=rem):
					r = cls.__run_locked(tdir, tk, denial, {'cid': cid, 'deadline': deadline, 'opts': eff_opts, 'pctx': pctx, 'st_path': st_path})
			except (OSError, TimeoutError, ValueError):
				r = None
		return r
	# 2026-12-29
	# "Add bounded PreToolUse denial policy refresh proxy via DenialPolicyRefresher":
	# https://github.com/dmitry-ai/harness/issues/1255
	# @used-by :meth:`Df.Harness.App.AppAspectPreToolGate.AppAspectPreToolGate.__maybe_refresh_denial()`
	# @used-by :meth:`Df.Harness.Aspect.StageAdapter.StageAdapter.refresh_on_pre_tool_denial()`
	# @used-by tests/141–160/152.py::T152::t7
	# @used-by tests/41–60/56.py::T56::t14
	# @used-by tests/41–60/56.py::T56::t15
	@classmethod
	def recompile_for_pre_tool(cls, payload: Mapping[str, Any] | None, denial: Mapping[str, Any], *, target_path: str | None=None, opts: Mapping[str, Any] | None=None) -> TurnAspectPolicy | None:
		tdir, cid, tk = cls.__resolve_pre_tool_turn(payload, target_path)
		r: TurnAspectPolicy | None = None
		if None is not tdir and tk:
			pol = cls.maybe_recompile(tdir, tk, denial, {'conversation_id': cid, **(opts or {})})
			# 2026-12-30
			# "Enforce analytical mutation fallthrough on refreshed PreToolUse policies in
			# DenialPolicyRefresher":
			# https://github.com/dmitry-ai/harness/issues/1360
			eff = EmergencyOverrideStore.overlay_policy(pol, tdir, cid) if None is not pol and cid else pol
			r = AnalyticalToolCallSpecification.enforce_pre_tool_policy(eff, payload)
		return r