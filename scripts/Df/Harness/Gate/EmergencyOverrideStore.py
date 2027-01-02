# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Iterator, Mapping, Sequence
from contextlib import closing, contextmanager
from contextvars import ContextVar
from pathlib import Path
from typing import Any
from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
# 2027-01-02
# "Resolve V3 turns and worktree paths in EmergencyOverrideStore (Slice S4)":
# https://github.com/dmitry-ai/harness/issues/1681
from Df.Harness.Gate.HookWorkspaceLocator import HookWorkspaceLocator
import hashlib
import json
import re
import sqlite3
# 2026-12-27
# "Implement core Emergency Mode store and PreToolUse filter bypass":
# https://github.com/dmitry-ai/harness/issues/1134
class EmergencyOverrideStore:
	EMERGENCY_CLI_SUBCMDS = frozenset({'emergency-disable', 'emergency-enable', 'emergency-status'})
	SCHEMA_VERSION = 1
	SLASH_TOKEN = '/df--emergency'
	SUFFIX = '-emergency.json'
	TRIGGER_SOURCES = frozenset({'agent_cli', 'slash_command', 'user_nl_directive'})
	__OVERLAY_SUSPENDED: ContextVar[bool] = ContextVar('df_em_overlay_suspended', default=False)
	__SAFE_ID_RE = re.compile(r'[^A-Za-z0-9_.-]+')
	__UNQUOTED_META = frozenset('&|<>(){}\n\r`')
	__VALID_STATUSES = frozenset({'active', 'revoked'})
	# 2026-12-29
	# "Preserve Emergency Mode bypassed_gates audit trail across epoch re-activation":
	# https://github.com/dmitry-ai/harness/issues/1244
	# @used-by :meth:`EmergencyOverrideStore.enable()`
	@staticmethod
	def __carry_turn_audit(prev: Mapping[str, Any] | None, step: int | None, src: str) -> tuple[list[str], str]:
		same = isinstance(prev, Mapping) and ('active' == prev.get('status') or (int is type(step) and step in (prev.get('activated_step'), prev.get('revoked_step'), prev.get('revoked_turn_step'))))
		return (list(prev.get('bypassed_gates') or ()) if same else [], str(prev.get('initial_trigger_source') or prev.get('trigger_source') or src) if same else src)
	# 2026-12-27
	# "Implement core Emergency Mode store and PreToolUse filter bypass":
	# https://github.com/dmitry-ai/harness/issues/1134
	# @used-by :meth:`EmergencyOverrideStore.is_child_or_reviewer_payload()`
	# @used-by :meth:`EmergencyOverrideStore.record_bypassed_for_payload()`
	@staticmethod
	def __extract_payload_turns(payload: Mapping[str, Any] | None) -> tuple[Path | None, str, Path | None, dict[str, Any]]:
		r: tuple[Path | None, str, Path | None, dict[str, Any]] = (None, '', None, {})
		if isinstance(payload, Mapping):
			norm = dict(payload)
			for dst, srcs in (('conversationId', ('conversation_id', 'trajectory_id')), ('dbPath', ('db_path',)), ('sessionId', ('session_id',)), ('transcriptPath', ('transcript_path',))):
				norm.setdefault(dst, next((norm.get(s) for s in srcs if norm.get(s)), None))
			cid, raw_root, t_path, found = HookWorkspaceLocator.resolve_payload_workspace(norm)
			eff_cid = str(cid or norm.get('conversationId') or norm.get('sessionId') or '').strip().lower()
			# 2027-01-02
			# "Resolve V3 turns and worktree paths in EmergencyOverrideStore (Slice S4)":
			# https://github.com/dmitry-ai/harness/issues/1681
			tdir = found[1] if None is not found else (fb if None is not raw_root and (fb := raw_root / ('ꘖ/Ⰿ/♕/turns' if HookWorkspaceLocator.is_v3_root(raw_root) else 'ꘖ/data/turns')).is_dir() else None)
			r = (tdir, eff_cid, t_path, norm)
		return r
	# 2026-12-29
	# "Inherit parent policy and overrides from child active-context pointers":
	# https://github.com/dmitry-ai/harness/issues/1288
	# @used-by :meth:`EmergencyOverrideStore.record_bypassed_for_payload()`
	@staticmethod
	def __handoff_turns_dir(tdir: Path, owner: str) -> Path | None:
		from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
		ptr = ActiveTurnPointer.read(tdir, owner)
		ho_raw = str(ptr.get('handoff_target_root') or '').strip() if isinstance(ptr, Mapping) else ''
		# 2027-01-02
		# "Resolve V3 turns and worktree paths in EmergencyOverrideStore (Slice S4)":
		# https://github.com/dmitry-ai/harness/issues/1681
		ho_tdir = (ho_r := Path(ho_raw).resolve()) / ('ꘖ/Ⰿ/♕/turns' if HookWorkspaceLocator.is_v3_root(ho_r) else 'ꘖ/data/turns') if ho_raw else None
		return ho_tdir if None is not ho_tdir and ho_tdir != tdir.resolve() and ho_tdir.is_dir() else None
	# 2026-12-31
	# "Short-circuit workflow CLI gates in O(1) for freestyle and emergency sessions":
	# https://github.com/dmitry-ai/harness/issues/1474
	# @used-by :meth:`EmergencyOverrideStore.is_clean_emergency_cli()`
	@classmethod
	def __split_clean_emergency_segs(cls, raw: str) -> list[str]:
		ok = bool(raw.strip()) and (not any((tok in raw for tok in ('$(', '`', '\\"', "\\'"))))
		segs, cur, quote, i, n = ([], [], '', 0, len(raw))
		while ok and i < n:
			ch = raw[i]
			if quote or ch in ('"', "'"):
				quote, i = ('' if ch == quote else (quote or ch), i + 1)
				cur.append(ch)
			elif '2>&1' == raw[i:i + 4] and (0 == i or raw[i - 1].isspace()) and (n == i + 4 or raw[i + 4] in ' \t;&|'):
				i += 4
			elif ';' == ch or raw[i:i + 2] in ('&&', '||'):
				seg = ''.join(cur).strip()
				ok, cur, i = (bool(seg), [], i + (1 if ';' == ch else 2))
				segs.append(seg)
			else:
				ok, i = (ch not in cls.__UNQUOTED_META and (not ('\\' == ch and (i + 1 >= n or raw[i + 1] in '"\' \t;&|<>'))), i + 1)
				cur.append(ch)
		return [*segs, tail] if ok and (not quote) and (tail := ''.join(cur).strip()) else []
	# 2026-12-27
	# "Implement core Emergency Mode store and PreToolUse filter bypass":
	# https://github.com/dmitry-ai/harness/issues/1134
	# @used-by :meth:`EmergencyOverrideStore.is_child_or_reviewer_payload()`
	@classmethod
	def __is_opencode_child_or_reviewer(cls, norm: Mapping[str, Any], ptr: Mapping[str, Any] | None, cid: str) -> bool:
		db_raw = str((ptr or {}).get('db_path') or norm.get('dbPath') or '').strip()
		be_raw = str((ptr or {}).get('backend') or norm.get('backend') or '').strip()
		if db_raw:
			db_p: Path | None = Path(db_raw)
		elif be_raw and cid.startswith('ses_'):
			from Df.Harness.Gate.HookWorkspaceLocator import HookWorkspaceLocator
			_, db_p = HookWorkspaceLocator.active_opencode_backend(norm, Path(be_raw))
		else:
			db_p = None
		r = False
		if None is not db_p and db_p.is_file():
			# 2026-12-29
			# "Inherit parent policy and overrides from child active-context pointers":
			# https://github.com/dmitry-ai/harness/issues/1288
			from Df.Harness.Policy.ActivePolicyProjection import ActivePolicyProjection
			try:
				with closing(sqlite3.connect(db_p.resolve().as_uri() + '?mode=ro', uri=True, timeout=0.5)) as conn:
					row = conn.execute('SELECT parent_id, agent FROM session_v2 WHERE LOWER(id)=LOWER(?)', (cid,)).fetchone()
					r = None is not row and (bool(str(row[0] or '').strip()) or str(row[1] or '').strip().lower() in ActivePolicyProjection.NON_PRIMARY_ROLES)
			except (OSError, sqlite3.Error):
				r = False
		return r
	# 2026-12-27
	# "Implement core Emergency Mode store and PreToolUse filter bypass":
	# https://github.com/dmitry-ai/harness/issues/1134
	# @used-by :meth:`EmergencyOverrideStore.is_clean_emergency_cli()`
	@staticmethod
	def __is_trusted_harness_script(raw_target: str) -> bool:
		norm = str(raw_target or '').strip().replace('\\', '/')
		cf = norm.casefold()
		tails = ('/Ⰿ/≻/♕/⛯/scripts/harness.py'.casefold(), '/artifacts/≻/deliverables/⛯/scripts/harness.py'.casefold())
		# 2027-01-02
		# "Resolve V3 turns and worktree paths in EmergencyOverrideStore (Slice S4)":
		# https://github.com/dmitry-ai/harness/issues/1681
		trusted_suf = cf in ('harness.py', 'scripts/harness.py', './harness.py', './scripts/harness.py') or cf.endswith(tails) or (any((tok in cf for tok in ('/data/worktrees/', '/♺/worktrees/', '/runtime-snapshots/'))) and cf.endswith('/scripts/harness.py'))
		if trusted_suf:
			r = True
		else:
			try:
				r = Path(norm).resolve() == (Path(__file__).resolve().parents[3] / 'harness.py').resolve()
			except OSError:
				r = False
		return r
	# 2026-12-27
	# "Implement core Emergency Mode store and PreToolUse filter bypass":
	# https://github.com/dmitry-ai/harness/issues/1134
	# @used-by :meth:`EmergencyOverrideStore.enable()`
	# @used-by :meth:`EmergencyOverrideStore.record_bypassed_gate()`
	# @used-by :meth:`EmergencyOverrideStore.revoke()`
	@classmethod
	def __lock_path(cls, turns_dir: Path | str, conversation_id: str) -> Path:
		return Path(turns_dir) / f'{cls.__safe_cid(conversation_id)}-emergency.lock'
	# 2026-12-27
	# "Implement core Emergency Mode store and PreToolUse filter bypass":
	# https://github.com/dmitry-ai/harness/issues/1134
	# @used-by :meth:`EmergencyOverrideStore.enable()`
	# @used-by :meth:`EmergencyOverrideStore.record_bypassed_gate()`
	# @used-by :meth:`EmergencyOverrideStore.revoke()`
	@classmethod
	def __persist(cls, turns_dir: Path | str, conversation_id: str, doc: Mapping[str, Any]) -> None:
		from Df.Harness.lib.storage import dfh_replace_bytes
		path = cls.store_path(turns_dir, conversation_id)
		path.parent.mkdir(parents=True, exist_ok=True)
		dfh_replace_bytes(path, (json.dumps(doc, ensure_ascii=False, indent='\t', sort_keys=True) + '\n').encode('utf-8'))
	# 2026-12-27
	# "Implement core Emergency Mode store and PreToolUse filter bypass":
	# https://github.com/dmitry-ai/harness/issues/1134
	# @used-by :meth:`EmergencyOverrideStore.sync_nl_presets()`
	# @used-by :meth:`EmergencyOverrideStore.try_slash_emergency()`
	@staticmethod
	def __revoked_blocks_step(existing: Mapping[str, Any] | None, step: int | None) -> bool:
		rstep = existing.get('revoked_step') if isinstance(existing, Mapping) and 'revoked' == existing.get('status') else None
		return int is type(rstep) and (None is step or step <= rstep)
	# 2026-12-29
	# "Preserve same-turn Emergency Mode waiver on StopGate after emergency-disable":
	# https://github.com/dmitry-ai/harness/issues/1241
	# @used-by :meth:`EmergencyOverrideStore.revoke()`
	@staticmethod
	def __revoke_steps(rec: Mapping[str, Any], revoked_step: int | None) -> tuple[int | None, int | None]:
		steps = [s for s in (revoked_step, rec.get('activated_step'), rec.get('revoked_step')) if int is type(s)]
		eff = max(steps) if steps else None
		turn_s = revoked_step if int is type(revoked_step) else (rec.get('activated_step') if int is type(rec.get('activated_step')) else None)
		return (eff, turn_s)
	# 2026-12-27
	# "Implement core Emergency Mode store and PreToolUse filter bypass":
	# https://github.com/dmitry-ai/harness/issues/1134
	# @used-by :meth:`EmergencyOverrideStore.__lock_path()`
	# @used-by :meth:`EmergencyOverrideStore.store_path()`
	@classmethod
	def __safe_cid(cls, conversation_id: str) -> str:
		safe = cls.__SAFE_ID_RE.sub('_', str(conversation_id or '').strip().lower()).strip('_')
		if not safe or safe in ('.', '..'):
			raise ValueError(f'Invalid conversation_id for EmergencyOverrideStore: {conversation_id!r}')
		return safe
	# 2026-12-27
	# "Implement core Emergency Mode store and PreToolUse filter bypass":
	# https://github.com/dmitry-ai/harness/issues/1134
	# @used-by :meth:`EmergencyOverrideStore.enable()`
	# @used-by :meth:`EmergencyOverrideStore.revoke()`
	@staticmethod
	def __sync_projection(turns_dir: Path | str, conversation_id: str, active: bool) -> None:
		from Df.Harness.Policy.ActivePolicyProjection import ActivePolicyProjection
		ActivePolicyProjection.sync_emergency(turns_dir, conversation_id, active)
	# 2026-12-27
	# "Implement core Emergency Mode store and PreToolUse filter bypass":
	# https://github.com/dmitry-ai/harness/issues/1134
	# @used-by :meth:`Df.Harness.Meta.Builders.Builders.build_journal()`
	# @used-by tests/101–120/103.py::T103::t1
	# @used-by tests/121–140/132.py::T132::t1
	# @used-by tests/121–140/132.py::T132::t2
	@classmethod
	def build_journal_metadata(cls, project_root: Path | str | None, conversation_id: str | None) -> dict[str, Any] | None:
		r: dict[str, Any] | None = None
		cid = str(conversation_id or '').strip()
		if None is not project_root and cid:
			from Df.Harness.lib import journal as dfh_journal
			rec = cls.load(dfh_journal.dfh_turns_dir(Path(project_root)), cid)
			if None is not rec:
				# 2026-12-29
				# "Preserve Emergency Mode bypassed_gates audit trail across epoch re-activation":
				# https://github.com/dmitry-ai/harness/issues/1244
				init_src = rec.get('initial_trigger_source')
				r = {'Activated At': rec.get('activated_at'), 'Bypassed Gates': list(rec.get('bypassed_gates') or ()), 'Epoch': rec.get('epoch'), **({'Initial Trigger': init_src} if init_src and init_src != rec.get('trigger_source') else {}), 'Reason': rec.get('reason'), 'Status': rec.get('status'), 'Trigger': rec.get('trigger_source'), **({'Revoked At': rec['revoked_at']} if rec.get('revoked_at') else {})}
		return r
	# 2026-12-27
	# "Implement core Emergency Mode store and PreToolUse filter bypass":
	# https://github.com/dmitry-ai/harness/issues/1134
	# @used-by :meth:`Df.Harness.Gate.EmergencyOverrideCli.EmergencyOverrideCli.exec_enable()`
	# @used-by :meth:`EmergencyOverrideStore.sync_nl_presets()`
	# @used-by :meth:`EmergencyOverrideStore.try_slash_emergency()`
	# @used-by tests/101–120/103.py::T103::t1
	# @used-by tests/101–120/103.py::T103::t10
	# @used-by tests/101–120/103.py::T103::t11
	# @used-by tests/101–120/103.py::T103::t12
	# @used-by tests/101–120/103.py::T103::t13
	# @used-by tests/101–120/103.py::T103::t14
	# @used-by tests/101–120/103.py::T103::t15
	# @used-by tests/101–120/103.py::T103::t16
	# @used-by tests/101–120/103.py::T103::t17
	# @used-by tests/101–120/103.py::T103::t4
	# @used-by tests/101–120/103.py::T103::t5
	# @used-by tests/101–120/103.py::T103::t7
	# @used-by tests/101–120/106.py::T106::t6
	# @used-by tests/101–120/106.py::T106::t7
	# @used-by tests/101–120/116.py::T116::t1
	# @used-by tests/101–120/116.py::T116::t10
	# @used-by tests/101–120/116.py::T116::t11
	# @used-by tests/101–120/116.py::T116::t2
	# @used-by tests/101–120/116.py::T116::t3
	# @used-by tests/101–120/116.py::T116::t4
	# @used-by tests/101–120/116.py::T116::t5
	# @used-by tests/101–120/116.py::T116::t6
	# @used-by tests/101–120/116.py::T116::t7
	# @used-by tests/101–120/116.py::T116::t8
	# @used-by tests/101–120/116.py::T116::t9
	# @used-by tests/101–120/117.py::T117::_seed_fw
	# @used-by tests/101–120/117.py::T117::t4
	# @used-by tests/121–140/132.py::T132::t1
	# @used-by tests/121–140/132.py::T132::t2
	# @used-by tests/121–140/132.py::T132::t3
	# @used-by tests/121–140/132.py::T132::t4
	# @used-by tests/121–140/132.py::T132::t5
	# @used-by tests/121–140/135.py::T135::t11
	# @used-by tests/141–160/145.py::T145::t13
	# @used-by tests/141–160/151.py
	# @used-by tests/141–160/151.py::T151::t2
	# @used-by tests/141–160/151.py::T151::t3
	# @used-by tests/141–160/151.py::T151::t6
	# @used-by tests/141–160/151.py::T151::t7
	# @used-by tests/141–160/154.py::T154::t1
	# @used-by tests/141–160/154.py::T154::t7
	# @used-by tests/201–220/206.py::T206::t2
	# @used-by tests/221–240/230.py::T230::t4
	# @used-by tests/221–240/230.py::T230::t5
	# @used-by tests/241–260/251.py::T251::_seed_em
	# @used-by tests/241–260/251.py::T251::t7
	# @used-by tests/241–260/257.py::T257::t5
	@classmethod
	def enable(cls, turns_dir: Path | str, conversation_id: str, *, reason: str, options: Mapping[str, Any] | None=None) -> dict[str, Any]:
		from Df.Harness.lib.completion_core import dfh_now
		from Df.Harness.lib.storage import dfh_locked
		opts = options if isinstance(options, Mapping) else {}
		cid, clean_reason, src, step = (str(conversation_id or '').strip().lower(), ' '.join(str(reason or '').strip().split()), str(opts.get('trigger_source') or 'agent_cli').strip(), opts.get('activated_step'))
		if not cid or (not clean_reason) or src not in cls.TRIGGER_SOURCES:
			raise ValueError('EmergencyOverrideStore.enable requires conversation_id, non-empty reason, and valid trigger_source')
		tdir = Path(turns_dir)
		with dfh_locked(cls.__lock_path(tdir, cid)):
			prev = cls.load(tdir, cid)
			now = dfh_now()
			# 2026-12-29
			# "Preserve Emergency Mode bypassed_gates audit trail across epoch re-activation":
			# https://github.com/dmitry-ai/harness/issues/1244
			gates, init_src = cls.__carry_turn_audit(prev, step, src)
			doc = {'activated_at': now, 'activated_step': step if int is type(step) else None, 'bypassed_gates': gates, 'conversation_id': cid, 'epoch': (int(prev.get('epoch') or 0) if isinstance(prev, dict) else 0) + 1, 'initial_trigger_source': init_src, 'reason': clean_reason, 'revoked_at': None, 'revoked_reason': None, 'revoked_step': prev.get('revoked_step') if isinstance(prev, dict) else None, 'schema_version': cls.SCHEMA_VERSION, 'status': 'active', 'trigger_source': src, 'updated_at': now}
			cls.__persist(tdir, cid, doc)
		cls.__sync_projection(tdir, cid, True)
		return doc
	# 2026-12-27
	# "Implement core Emergency Mode store and PreToolUse filter bypass":
	# https://github.com/dmitry-ai/harness/issues/1134
	# @used-by :meth:`Df.Harness.Policy.PresetPolicyReconciler.PresetPolicyReconciler.filter_revoked_requests()`
	# @used-by :meth:`EmergencyOverrideStore.try_slash_emergency()`
	# @used-by tests/101–120/103.py::T103::t8
	@classmethod
	def has_slash_emergency(cls, requests: Sequence[Mapping[str, Any]] | None) -> tuple[int, str] | None:
		hit, tok = (None, cls.SLASH_TOKEN)
		for idx, item in enumerate(requests or ()):
			txt = str(item.get('text') or '').lstrip() if isinstance(item, Mapping) else ''
			if txt == tok or (txt.startswith(tok) and txt[len(tok)].isspace()):
				raw_s = item.get('native_step') if 'native_step' in item else item.get('step')
				step = raw_s if int is type(raw_s) and 0 <= raw_s else idx
				if None is hit or step >= hit[0]:
					hit = (step, ' '.join(txt[len(tok):].strip().split()) or 'Explicit /df--emergency command')
		return hit
	# 2026-12-27
	# "Implement core Emergency Mode store and PreToolUse filter bypass":
	# https://github.com/dmitry-ai/harness/issues/1134
	# @used-by :meth:`Df.Harness.Gate.EmergencyOverrideCli.EmergencyOverrideCli.__is_non_primary()`
	# @used-by :meth:`Df.Harness.Gate.FreestyleOverrideCli.FreestyleOverrideCli.__is_non_primary()`
	# @used-by :meth:`Df.Harness.Gate.PreToolRegistry.PreToolRegistry.__is_priority0_emergency_cli()`
	# @used-by tests/101–120/103.py::T103::t9
	# @used-by tests/141–160/151.py::T151::t6
	@classmethod
	def is_child_or_reviewer_payload(cls, payload: Mapping[str, Any] | None) -> bool:
		tdir, cid, t_path, norm = cls.__extract_payload_turns(payload)
		if not cid:
			r = True
		else:
			from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
			from Df.Harness.Gate.HookWorkspaceLocator import HookWorkspaceLocator
			ptr = ActiveTurnPointer.read(tdir, cid) if None is not tdir else None
			# 2026-12-29
			# "Preserve same-turn Emergency Mode waiver on StopGate after emergency-disable":
			# https://github.com/dmitry-ai/harness/issues/1241
			non_prim = cls.is_non_primary_pointer(ptr) or cls.__is_opencode_child_or_reviewer(norm, ptr, cid)
			be = None if non_prim else HookWorkspaceLocator.active_backend(t_path, None)
			r = non_prim or (None is not be and bool(HookWorkspaceLocator.summary_parent_cid(be, cid)))
		return r
	# 2026-12-27
	# "Implement core Emergency Mode store and PreToolUse filter bypass":
	# https://github.com/dmitry-ai/harness/issues/1134
	# @used-by :meth:`Df.Harness.Gate.PreToolRegistry.PreToolRegistry.__is_priority0_emergency_cli()`
	# @used-by tests/101–120/103.py::T103::t11
	# @used-by tests/101–120/103.py::T103::t6
	# @used-by tests/101–120/103.py::T103::t9
	# @used-by tests/201–220/206.py::T206::t3
	# @used-by tests/241–260/257.py::T257::t5
	@classmethod
	def is_clean_emergency_cli(cls, command: str) -> bool:
		# 2026-12-31
		# "Short-circuit workflow CLI gates in O(1) for freestyle and emergency sessions":
		# https://github.com/dmitry-ai/harness/issues/1474
		from Df.Harness.lib.trace_inspection import CommandParser
		return bool(segs := cls.__split_clean_emergency_segs(str(command or ''))) and all((1 == len(invs := CommandParser.parse_all(seg)) and None is not (hit := CommandParser.classify_invocation(inv := invs[0])) and 'harness' == hit[0] and hit[1] in cls.EMERGENCY_CLI_SUBCMDS and all(('word' == t.kind for t in inv.tokens)) and cls.__is_trusted_harness_script(inv.python_target) and (not inv.env_overrides) and (not inv.redirects) and (not inv.has_heredoc) and (not inv.wrappers) and (not inv.is_inside_loop) and (not inv.is_non_exec) for seg in segs))
	# 2026-12-27
	# "Implement core Emergency Mode store and PreToolUse filter bypass":
	# https://github.com/dmitry-ai/harness/issues/1134
	# 2026-12-29
	# "Preserve same-turn Emergency Mode waiver on StopGate after emergency-disable":
	# https://github.com/dmitry-ai/harness/issues/1241
	# @used-by :meth:`Df.Harness.Gate.EmergencyCompletionSpecification.EmergencyCompletionSpecification.matching_record()`
	# @used-by :meth:`EmergencyOverrideStore.is_child_or_reviewer_payload()`
	@classmethod
	def is_non_primary_pointer(cls, ptr: Mapping[str, Any] | None) -> bool:
		# 2026-12-29
		# "Inherit parent policy and overrides from child active-context pointers":
		# https://github.com/dmitry-ai/harness/issues/1288
		from Df.Harness.Policy.ActivePolicyProjection import ActivePolicyProjection
		roles = ActivePolicyProjection.NON_PRIMARY_ROLES
		return isinstance(ptr, Mapping) and (str(ptr.get('role') or '').strip().lower() in roles or str(ptr.get('agent') or '').strip().lower() in roles)
	# 2026-12-27
	# "Implement core Emergency Mode store and PreToolUse filter bypass":
	# https://github.com/dmitry-ai/harness/issues/1134
	# @used-by :meth:`Df.Harness.Gate.EmergencyCompletionSpecification.EmergencyCompletionSpecification.matching_record()`
	# @used-by :meth:`Df.Harness.Gate.EmergencyOverrideCli.EmergencyOverrideCli.exec_disable()`
	# @used-by :meth:`Df.Harness.Gate.EmergencyOverrideCli.EmergencyOverrideCli.exec_status()`
	# @used-by :meth:`Df.Harness.Gate.EmergencyReportSpecification.EmergencyReportSpecification.__applicable_record()`
	# @used-by :meth:`EmergencyOverrideStore.build_journal_metadata()`
	# @used-by :meth:`EmergencyOverrideStore.enable()`
	# @used-by :meth:`EmergencyOverrideStore.load_active()`
	# @used-by :meth:`EmergencyOverrideStore.overlay_policy()`
	# @used-by :meth:`EmergencyOverrideStore.record_bypassed_gate()`
	# @used-by :meth:`EmergencyOverrideStore.revoke()`
	# @used-by :meth:`EmergencyOverrideStore.sync_nl_presets()`
	# @used-by :meth:`EmergencyOverrideStore.try_slash_emergency()`
	# @used-by tests/141–160/151.py::T151::t7
	# @used-by tests/141–160/151.py::T151::t8
	# @used-by tests/241–260/251.py::T251::t1
	# @used-by tests/241–260/251.py::T251::t2
	# @used-by tests/241–260/251.py::T251::t3
	# @used-by tests/241–260/251.py::T251::t4
	# @used-by tests/241–260/251.py::T251::t5
	# @used-by tests/241–260/251.py::T251::t6
	# @used-by tests/241–260/251.py::T251::t7
	# @used-by tests/241–260/257.py::T257::t5
	@classmethod
	def load(cls, turns_dir: Path | str | None, conversation_id: str | None) -> dict[str, Any] | None:
		r, cid = (None, str(conversation_id or '').strip().lower())
		if None is not turns_dir and cid:
			try:
				path = cls.store_path(turns_dir, cid)
				data = json.loads(path.read_text(encoding='utf-8')) if path.is_file() and (not path.is_symlink()) else None
			except (OSError, ValueError):
				data = None
			if isinstance(data, dict) and cls.SCHEMA_VERSION == data.get('schema_version') and data.get('status') in cls.__VALID_STATUSES and cid == str(data.get('conversation_id') or '').strip().lower():
				r = data
		return r
	# 2026-12-27
	# "Implement core Emergency Mode store and PreToolUse filter bypass":
	# https://github.com/dmitry-ai/harness/issues/1134
	# @used-by :func:`Df.Harness.lib.lite_lease._emergency_store_lease()`
	# @used-by :meth:`Df.Harness.Deploy.AbstractDeployOrchestrator.AbstractDeployOrchestrator.__is_emergency_active()`
	# @used-by :meth:`Df.Harness.Gate.EmergencyBypassRecorder.EmergencyBypassRecorder.__active_targets()`
	# @used-by :meth:`Df.Harness.Gate.EmergencyOverrideCli.EmergencyOverrideCli.exec_status()`
	# @used-by :meth:`Df.Harness.Gate.EmergencyReportSpecification.EmergencyReportSpecification.resolve_capture_provenance()`
	# @used-by :meth:`Df.Harness.Gate.FreestyleReadOnlyGuard.FreestyleReadOnlyGuard.__load_active_emergency()`
	# @used-by :meth:`Df.Harness.Gate.GateEnforcementPolicy.GateEnforcementPolicy.__has_lite_candidate()`
	# @used-by :meth:`Df.Harness.Policy.PresetPolicyReconciler.PresetPolicyReconciler.__effective_presets()`
	# @used-by :meth:`Df.Harness.Policy.PresetPolicyReconciler.PresetPolicyReconciler.reconcile_doc()`
	# @used-by tests/101–120/103.py::T103::t1
	# @used-by tests/101–120/103.py::T103::t10
	# @used-by tests/101–120/103.py::T103::t7
	# @used-by tests/101–120/106.py::T106::t4
	# @used-by tests/101–120/106.py::T106::t5
	# @used-by tests/101–120/106.py::T106::t6
	# @used-by tests/101–120/112.py::T112::t2
	# @used-by tests/101–120/112.py::T112::t4
	# @used-by tests/101–120/112.py::T112::t5
	# @used-by tests/101–120/112.py::T112::t6
	# @used-by tests/141–160/153.py::T153::t4
	# @used-by tests/201–220/206.py::T206::t2
	# @used-by tests/221–240/230.py
	@classmethod
	def load_active(cls, turns_dir: Path | str | None, conversation_id: str | None) -> dict[str, Any] | None:
		rec = cls.load(turns_dir, conversation_id)
		return rec if isinstance(rec, dict) and 'active' == rec.get('status') else None
	# 2026-12-27
	# "Implement core Emergency Mode store and PreToolUse filter bypass":
	# https://github.com/dmitry-ai/harness/issues/1134
	# @used-by :meth:`Df.Harness.Aspect.StageAdapter.StageAdapter.resolve_policy()`
	# @used-by :meth:`Df.Harness.Policy.DenialPolicyRefresher.DenialPolicyRefresher.recompile_for_pre_tool()`
	# @used-by tests/141–160/151.py::T151::t2
	# @used-by tests/141–160/151.py::T151::t4
	@classmethod
	def overlay_policy(cls, policy: Any, turns_dir: Path | str | None, conversation_id: str | None) -> Any:
		r, cid = (policy, str(conversation_id or '').strip().lower())
		# 2026-12-31
		# "Short-circuit workflow CLI gates in O(1) for freestyle and emergency sessions":
		# https://github.com/dmitry-ai/harness/issues/1474
		if isinstance(policy, TurnAspectPolicy) and cls.__OVERLAY_SUSPENDED.get():
			r = policy.with_emergency(False)
		elif isinstance(policy, TurnAspectPolicy) and None is not turns_dir and cid:
			# 2026-12-29
			# "Inherit parent policy and overrides from child active-context pointers":
			# https://github.com/dmitry-ai/harness/issues/1288
			from Df.Harness.Policy.ActivePolicyProjection import ActivePolicyProjection
			owner, blocked = ActivePolicyProjection.resolve_emergency_owner(turns_dir, cid)
			rec = None if blocked or (not owner) else cls.load(turns_dir, owner)
			r = policy.with_emergency(False) if blocked else (policy.with_emergency(True) if isinstance(rec, dict) and 'active' == rec.get('status') else (policy.with_emergency(False) if isinstance(rec, dict) or policy.is_emergency() else policy))
		return r
	# 2026-12-27
	# "Implement core Emergency Mode store and PreToolUse filter bypass":
	# https://github.com/dmitry-ai/harness/issues/1134
	# @used-by :meth:`Df.Harness.Gate.FreestyleReadOnlyGuard.FreestyleReadOnlyGuard.fast_path_decision()`
	# @used-by :meth:`Df.Harness.Gate.PreToolRegistry.PreToolRegistry.__try_defer_gate()`
	# @used-by tests/101–120/103.py::T103::t10
	# @used-by tests/141–160/151.py
	# @used-by tests/141–160/151.py::T151::t7
	# @used-by tests/141–160/151.py::T151::t8
	# @used-by tests/241–260/257.py::T257::t5
	@classmethod
	def record_bypassed_for_payload(cls, payload: Mapping[str, Any] | None, gate_name: str) -> None:
		tdir, cid, _, _ = cls.__extract_payload_turns(payload)
		if None is not tdir and cid and gate_name:
			# 2026-12-29
			# "Inherit parent policy and overrides from child active-context pointers":
			# https://github.com/dmitry-ai/harness/issues/1288
			from Df.Harness.Policy.ActivePolicyProjection import ActivePolicyProjection
			owner, blocked = ActivePolicyProjection.resolve_emergency_owner(tdir, cid)
			if (not blocked) and owner:
				cls.record_bypassed_gate(tdir, owner, gate_name)
				ho_tdir = cls.__handoff_turns_dir(tdir, owner)
				if None is not ho_tdir:
					cls.record_bypassed_gate(ho_tdir, owner, gate_name)
	# 2026-12-27
	# "Implement core Emergency Mode store and PreToolUse filter bypass":
	# https://github.com/dmitry-ai/harness/issues/1134
	# @used-by :meth:`Df.Harness.Gate.EmergencyBypassRecorder.EmergencyBypassRecorder.__record_to_dirs()`
	# @used-by :meth:`EmergencyOverrideStore.record_bypassed_for_payload()`
	# @used-by tests/101–120/103.py::T103::t1
	# @used-by tests/121–140/132.py::T132::t1
	# @used-by tests/121–140/132.py::T132::t2
	@classmethod
	def record_bypassed_gate(cls, turns_dir: Path | str, conversation_id: str, gate_name: str) -> None:
		cid, clean = (str(conversation_id or '').strip().lower(), str(gate_name or '').strip())
		# 2026-12-31
		# "Short-circuit workflow CLI gates in O(1) for freestyle and emergency sessions":
		# https://github.com/dmitry-ai/harness/issues/1474
		if cid and clean and cls.store_path(turns_dir, cid).is_file() and clean not in ((cls.load(turns_dir, cid) or {}).get('bypassed_gates') or ()):
			from Df.Harness.lib.completion_core import dfh_now
			from Df.Harness.lib.storage import dfh_locked
			tdir = Path(turns_dir)
			with dfh_locked(cls.__lock_path(tdir, cid)):
				rec = cls.load(tdir, cid)
				if isinstance(rec, dict) and 'active' == rec.get('status'):
					gates = list(dict.fromkeys([*(str(g).strip() for g in (rec.get('bypassed_gates') or ()) if str(g).strip()), clean]))
					if gates != rec.get('bypassed_gates'):
						rec.update({'bypassed_gates': gates, 'updated_at': dfh_now()})
						cls.__persist(tdir, cid, rec)
	# 2026-12-27
	# "Implement core Emergency Mode store and PreToolUse filter bypass":
	# https://github.com/dmitry-ai/harness/issues/1134
	# @used-by :meth:`Df.Harness.Gate.EmergencyOverrideCli.EmergencyOverrideCli.exec_disable()`
	# @used-by tests/101–120/103.py::T103::t1
	# @used-by tests/101–120/103.py::T103::t10
	# @used-by tests/101–120/103.py::T103::t11
	# @used-by tests/101–120/103.py::T103::t12
	# @used-by tests/101–120/103.py::T103::t13
	# @used-by tests/101–120/103.py::T103::t14
	# @used-by tests/101–120/103.py::T103::t15
	# @used-by tests/101–120/103.py::T103::t16
	# @used-by tests/101–120/103.py::T103::t17
	# @used-by tests/101–120/103.py::T103::t4
	# @used-by tests/101–120/103.py::T103::t8
	# @used-by tests/101–120/106.py::T106::t4
	# @used-by tests/101–120/106.py::T106::t5
	# @used-by tests/101–120/106.py::T106::t6
	# @used-by tests/101–120/106.py::T106::t7
	# @used-by tests/101–120/116.py::T116::t2
	# @used-by tests/101–120/116.py::T116::t7
	# @used-by tests/101–120/116.py::T116::t8
	# @used-by tests/121–140/132.py::T132::t1
	# @used-by tests/121–140/132.py::T132::t2
	# @used-by tests/121–140/132.py::T132::t3
	# @used-by tests/121–140/132.py::T132::t4
	# @used-by tests/121–140/132.py::T132::t5
	# @used-by tests/141–160/145.py::T145::t13
	@classmethod
	def revoke(cls, turns_dir: Path | str, conversation_id: str, *, reason: str='', revoked_step: int | None=None) -> dict[str, Any] | None:
		cid, r = (str(conversation_id or '').strip().lower(), None)
		if cid and cls.store_path(turns_dir, cid).is_file():
			from Df.Harness.lib.completion_core import dfh_now
			from Df.Harness.lib.storage import dfh_locked
			tdir = Path(turns_dir)
			with dfh_locked(cls.__lock_path(tdir, cid)):
				rec = cls.load(tdir, cid)
				if isinstance(rec, dict) and 'active' == rec.get('status'):
					now = dfh_now()
					# 2026-12-29
					# "Preserve same-turn Emergency Mode waiver on StopGate after emergency-disable":
					# https://github.com/dmitry-ai/harness/issues/1241
					eff_step, turn_step = cls.__revoke_steps(rec, revoked_step)
					rec.update({'epoch': int(rec.get('epoch') or 0) + 1, 'revoked_at': now, 'revoked_reason': ' '.join(str(reason or '').strip().split()) or None, 'revoked_step': eff_step, 'revoked_turn_step': turn_step, 'status': 'revoked', 'updated_at': now})
					cls.__persist(tdir, cid, rec)
					r = rec
			if None is not r:
				cls.__sync_projection(tdir, cid, False)
		return r
	# 2026-12-27
	# "Implement core Emergency Mode store and PreToolUse filter bypass":
	# https://github.com/dmitry-ai/harness/issues/1134
	# @used-by :meth:`Df.Harness.Gate.EmergencyCompletionSpecification.EmergencyCompletionSpecification.__has_store_file()`
	# @used-by :meth:`Df.Harness.Gate.EmergencyOverrideCli.EmergencyOverrideCli.exec_enable()`
	# @used-by :meth:`EmergencyOverrideStore.__persist()`
	# @used-by :meth:`EmergencyOverrideStore.load()`
	# @used-by :meth:`EmergencyOverrideStore.record_bypassed_gate()`
	# @used-by :meth:`EmergencyOverrideStore.revoke()`
	@classmethod
	def store_path(cls, turns_dir: Path | str, conversation_id: str) -> Path:
		return Path(turns_dir) / f'{cls.__safe_cid(conversation_id)}{cls.SUFFIX}'
	# 2026-12-31
	# "Short-circuit workflow CLI gates in O(1) for freestyle and emergency sessions":
	# https://github.com/dmitry-ai/harness/issues/1474
	# @used-by :meth:`Df.Harness.Gate.FreestyleReadOnlyGuard.FreestyleReadOnlyGuard.__invoke_preserved_mod()`
	@classmethod
	@contextmanager
	def suspend_emergency_overlay(cls) -> Iterator[None]:
		tok = cls.__OVERLAY_SUSPENDED.set(True)
		try:
			yield
		finally:
			cls.__OVERLAY_SUSPENDED.reset(tok)
	# 2026-12-27
	# "Implement core Emergency Mode store and PreToolUse filter bypass":
	# https://github.com/dmitry-ai/harness/issues/1134
	# @used-by :meth:`Df.Harness.Policy.PresetPolicyReconciler.PresetPolicyReconciler.sync_nl_presets()`
	# @used-by tests/101–120/103.py::T103::t8
	@classmethod
	def sync_nl_presets(cls, ops: Mapping[str, Any] | None, prior_presets: Sequence[str], cur_presets: Sequence[str], user_step: int | None=None) -> list[str]:
		tdir = (ops or {}).get('turns_dir') if isinstance(ops, Mapping) else None
		cid = str((ops or {}).get('conversation_id') or '').strip().lower() if isinstance(ops, Mapping) else ''
		em = TurnAspectPolicy.EMERGENCY_PRESET
		merged = {str(p).strip().lower() for p in (*prior_presets, *cur_presets) if str(p).strip()} - {em}
		if None is not tdir and cid:
			existing = cls.load(tdir, cid)
			wants = any((em == str(p).strip().lower() for p in cur_presets))
			if wants and (not cls.__revoked_blocks_step(existing, user_step)):
				if not (isinstance(existing, dict) and 'active' == existing.get('status')):
					cls.enable(tdir, cid, reason='User natural-language emergency directive', options={'activated_step': user_step, 'trigger_source': 'user_nl_directive'})
				merged.add(em)
			elif isinstance(existing, dict) and 'active' == existing.get('status'):
				merged.add(em)
		return sorted(merged)
	# 2026-12-27
	# "Implement core Emergency Mode store and PreToolUse filter bypass":
	# https://github.com/dmitry-ai/harness/issues/1134
	# @used-by :meth:`Df.Harness.Policy.PresetPolicyReconciler.PresetPolicyReconciler.reconcile_before_compile()`
	# @used-by tests/101–120/103.py::T103::t16
	# @used-by tests/101–120/103.py::T103::t8
	@classmethod
	def try_slash_emergency(cls, ops: Mapping[str, Any] | None, requests: Sequence[Mapping[str, Any]], base_ctx: Mapping[str, Any]) -> dict[str, Any] | None:
		hit = cls.has_slash_emergency(requests)
		tdir = (ops or {}).get('turns_dir') if isinstance(ops, Mapping) else None
		cid = str((ops or {}).get('conversation_id') or '').strip().lower() if isinstance(ops, Mapping) else ''
		r: dict[str, Any] | None = None
		if None is not hit and None is not tdir and cid and (not cls.__revoked_blocks_step(existing := cls.load(tdir, cid), hit[0])):
			if not (isinstance(existing, dict) and 'active' == existing.get('status') and hit[0] == existing.get('activated_step')):
				cls.enable(tdir, cid, reason=hit[1], options={'activated_step': hit[0], 'trigger_source': 'slash_command'})
			em, eff = (TurnAspectPolicy.EMERGENCY_PRESET, dict(base_ctx['prior_eff']))
			presets = sorted({*(str(p).strip().lower() for p in (base_ctx.get('prior_presets') or ()) if str(p).strip()), em})
			pol_sha = hashlib.sha256(json.dumps({'effective': eff, 'presets': presets}, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode('utf-8')).hexdigest()
			r = {'circuit_key': base_ctx['circuit_key'], 'compiled_clarifications_count': int(base_ctx.get('clar_count') or 0), 'compiled_user_step': base_ctx.get('user_step'), 'conversation_deltas': list(base_ctx.get('prior_deltas') or ()), 'conversation_presets': [p for p in presets if em != p], 'deltas': [], 'effective': eff, 'latency_ms': 0, 'model': 'deterministic:/df--emergency', 'package_sha256': '', 'pending_retry': False, 'platform': str(base_ctx.get('platform') or ''), 'policy_sha256': pol_sha, 'policy_verification_required': False, 'presets': presets, 'registry_version': str(base_ctx.get('reg_ver') or ''), 'retry_attempts': 0, 'schema_version': 1}
		return r