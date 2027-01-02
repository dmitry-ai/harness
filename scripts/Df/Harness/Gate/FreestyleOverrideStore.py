# 2026-12-29 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any
from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
# 2026-12-29
# "Inherit parent policy and overrides from child active-context pointers":
# https://github.com/dmitry-ai/harness/issues/1288
from Df.Harness.Policy.ActivePolicyProjection import ActivePolicyProjection
import json
import re
# 2026-12-29
# "Implement FreestyleOverrideStore policy preset and CLI":
# https://github.com/dmitry-ai/harness/issues/1283
class FreestyleOverrideStore:
	ENTER_TOKENS = ('/df--freestyle', '$df--freestyle')
	EXIT_TOKENS = ('$df--freestyle disable', '$df--freestyle off', '$df--strict', '/df--freestyle disable', '/df--freestyle off', '/df--strict')
	FREESTYLE_CLI_SUBCMDS = frozenset({'freestyle-disable', 'freestyle-enable', 'freestyle-status'})
	# 2026-12-29
	# "Inherit parent policy and overrides from child active-context pointers":
	# https://github.com/dmitry-ai/harness/issues/1288
	INTRINSIC_FREESTYLE_AGENTS = ActivePolicyProjection.INTRINSIC_FREESTYLE_AGENTS
	RELEASING_REVIEWER_AGENTS = ActivePolicyProjection.RELEASING_REVIEWER_ROLES
	SCHEMA_VERSION = 1
	SUFFIX = '-freestyle.json'
	TRIGGER_SOURCES = frozenset({'slash_command', 'user_cli', 'user_nl_directive'})
	__SAFE_ID_RE = re.compile(r'[^A-Za-z0-9_.-]+')
	__VALID_STATUSES = frozenset({'active', 'revoked'})
	# 2026-12-29
	# "Implement FreestyleOverrideStore policy preset and CLI":
	# https://github.com/dmitry-ai/harness/issues/1283
	# @used-by :meth:`FreestyleOverrideStore.is_freestyle_payload()`
	@staticmethod
	def __extract_payload_turns(payload: Mapping[str, Any] | None) -> tuple[Path | None, str]:
		r: tuple[Path | None, str] = (None, '')
		if isinstance(payload, Mapping):
			norm = dict(payload)
			for dst, srcs in (('conversationId', ('conversation_id', 'trajectory_id')), ('dbPath', ('db_path',)), ('sessionId', ('session_id',)), ('transcriptPath', ('transcript_path',))):
				norm.setdefault(dst, next((norm.get(s) for s in srcs if norm.get(s)), None))
			from Df.Harness.Gate.HookWorkspaceLocator import HookWorkspaceLocator
			cid, raw_root, _, found = HookWorkspaceLocator.resolve_payload_workspace(norm)
			eff_cid = str(cid or norm.get('conversationId') or norm.get('sessionId') or '').strip().lower()
			# 2027-01-02
			# "Route Gate and TurnStatePerimeterCheck runtime lookups to V3 contours (Slice B2)":
			# https://github.com/dmitry-ai/harness/issues/1711
			tdir = found[1] if None is not found else (fb if None is not raw_root and (fb := raw_root / ('ꘖ/Ⰿ/♕/turns' if HookWorkspaceLocator.is_v3_root(raw_root) else 'ꘖ/data/turns')).is_dir() else None)
			r = (tdir, eff_cid)
		return r
	# 2026-12-29
	# "Implement FreestyleOverrideStore policy preset and CLI":
	# https://github.com/dmitry-ai/harness/issues/1283
	# @used-by :meth:`FreestyleOverrideStore.is_freestyle_payload()`
	@classmethod
	def __is_active_for_cid(cls, turns_dir: Path | str, cid: str) -> bool:
		# 2026-12-31
		# "Distinguish intrinsic read-only freestyle from user freestyle in TurnAspectPolicy":
		# https://github.com/dmitry-ai/harness/issues/1486
		return cls.__overlay_state(turns_dir, cid)[0]
	# 2026-12-29
	# "Implement FreestyleOverrideStore policy preset and CLI":
	# https://github.com/dmitry-ai/harness/issues/1283
	# @used-by :meth:`FreestyleOverrideStore.enable()`
	# @used-by :meth:`FreestyleOverrideStore.revoke()`
	@classmethod
	def __lock_path(cls, turns_dir: Path | str, conversation_id: str) -> Path:
		return Path(turns_dir) / f'{cls.__safe_cid(conversation_id)}-freestyle.lock'
	# 2026-12-29
	# "Implement FreestyleOverrideStore policy preset and CLI":
	# https://github.com/dmitry-ai/harness/issues/1283
	# @used-by :meth:`FreestyleOverrideStore.has_slash_enter()`
	# @used-by :meth:`FreestyleOverrideStore.has_slash_exit()`
	@staticmethod
	def __match_leading_token(raw_text: str, tokens: Sequence[str]) -> tuple[str, str] | None:
		words = str(raw_text or '').split()
		low = [w.lower() for w in words]
		r: tuple[str, str] | None = None
		for tok in tokens:
			parts = tok.split()
			if low[:len(parts)] == parts:
				r = (tok, ' '.join(words[len(parts):]))
				break
		return r
	# 2026-12-31
	# "Distinguish intrinsic read-only freestyle from user freestyle in TurnAspectPolicy":
	# https://github.com/dmitry-ai/harness/issues/1486
	# @used-by :meth:`FreestyleOverrideStore.__is_active_for_cid()`
	# @used-by :meth:`FreestyleOverrideStore.overlay_policy()`
	@classmethod
	def __overlay_state(cls, turns_dir: Path | str, cid: str) -> tuple[bool, bool]:
		owner, intrinsic, blocked = ActivePolicyProjection.resolve_freestyle_owner(turns_dir, cid)
		return ((not blocked) and (intrinsic or (bool(owner) and None is not cls.load_active(turns_dir, owner))), (not blocked) and intrinsic)
	# 2026-12-29
	# "Implement FreestyleOverrideStore policy preset and CLI":
	# https://github.com/dmitry-ai/harness/issues/1283
	# @used-by :meth:`FreestyleOverrideStore.enable()`
	# @used-by :meth:`FreestyleOverrideStore.revoke()`
	@classmethod
	def __persist(cls, turns_dir: Path | str, conversation_id: str, doc: Mapping[str, Any]) -> None:
		from Df.Harness.lib.storage import dfh_replace_bytes
		path = cls.store_path(turns_dir, conversation_id)
		path.parent.mkdir(parents=True, exist_ok=True)
		dfh_replace_bytes(path, (json.dumps(doc, ensure_ascii=False, indent='\t', sort_keys=True) + '\n').encode('utf-8'))
	# 2026-12-29
	# "Implement FreestyleOverrideStore policy preset and CLI":
	# https://github.com/dmitry-ai/harness/issues/1283
	# @used-by :meth:`FreestyleOverrideStore.revoke()`
	@staticmethod
	def __revoke_steps(rec: Mapping[str, Any], revoked_step: int | None) -> tuple[int | None, int | None]:
		steps = [s for s in (revoked_step, rec.get('activated_step'), rec.get('revoked_step')) if int is type(s)]
		eff = max(steps) if steps else None
		turn_s = revoked_step if int is type(revoked_step) else (rec.get('activated_step') if int is type(rec.get('activated_step')) else None)
		return (eff, turn_s)
	# 2026-12-29
	# "Implement FreestyleOverrideStore policy preset and CLI":
	# https://github.com/dmitry-ai/harness/issues/1283
	# @used-by :meth:`FreestyleOverrideStore.__lock_path()`
	# @used-by :meth:`FreestyleOverrideStore.store_path()`
	@classmethod
	def __safe_cid(cls, conversation_id: str) -> str:
		safe = cls.__SAFE_ID_RE.sub('_', str(conversation_id or '').strip().lower()).strip('_')
		if not safe or safe in ('.', '..'):
			raise ValueError(f'Invalid conversation_id for FreestyleOverrideStore: {conversation_id!r}')
		return safe
	# 2026-12-29
	# "Implement FreestyleOverrideStore policy preset and CLI":
	# https://github.com/dmitry-ai/harness/issues/1283
	# @used-by :meth:`FreestyleOverrideStore.enable()`
	# @used-by :meth:`FreestyleOverrideStore.revoke()`
	@staticmethod
	def __sync_projection(turns_dir: Path | str, conversation_id: str, active: bool) -> None:
		ActivePolicyProjection.sync_freestyle(turns_dir, conversation_id, active)
	# 2026-12-29
	# "Implement FreestyleOverrideStore policy preset and CLI":
	# https://github.com/dmitry-ai/harness/issues/1283
	# @used-by :meth:`Df.Harness.Meta.Builders.Builders.build_journal()`
	# @used-by tests/141–160/145.py::T145::t1
	@classmethod
	def build_journal_metadata(cls, project_root: Path | str | None, conversation_id: str | None) -> dict[str, Any] | None:
		r: dict[str, Any] | None = None
		cid = str(conversation_id or '').strip()
		if None is not project_root and cid:
			from Df.Harness.lib import journal as dfh_journal
			rec = cls.load(dfh_journal.dfh_turns_dir(Path(project_root)), cid)
			if None is not rec:
				r = {'Activated At': rec.get('activated_at'), 'Epoch': rec.get('epoch'), 'Reason': rec.get('reason'), 'Status': rec.get('status'), 'Trigger': rec.get('trigger_source'), **({'Revoked At': rec['revoked_at']} if rec.get('revoked_at') else {})}
		return r
	# 2026-12-29
	# "Implement FreestyleOverrideStore policy preset and CLI":
	# https://github.com/dmitry-ai/harness/issues/1283
	# @used-by :meth:`Df.Harness.Gate.FreestyleOverrideCli.FreestyleOverrideCli.exec_enable()`
	# @used-by :meth:`Df.Harness.Policy.PresetPolicyReconciler.PresetPolicyReconciler.__apply_freestyle_enter()`
	# @used-by :meth:`Df.Harness.Policy.PresetPolicyReconciler.PresetPolicyReconciler.__sync_freestyle_nl()`
	# @used-by tests/101–120/117.py::T117::_seed_fw
	# @used-by tests/101–120/117.py::T117::t9
	# @used-by tests/141–160/145.py::T145::t1
	# @used-by tests/141–160/145.py::T145::t10
	# @used-by tests/141–160/145.py::T145::t12
	# @used-by tests/141–160/145.py::T145::t13
	# @used-by tests/141–160/145.py::T145::t14
	# @used-by tests/141–160/145.py::T145::t15
	# @used-by tests/141–160/145.py::T145::t3
	# @used-by tests/141–160/145.py::T145::t4
	# @used-by tests/141–160/151.py
	# @used-by tests/141–160/151.py::T151::t10
	# @used-by tests/141–160/151.py::T151::t3
	# @used-by tests/141–160/151.py::T151::t6
	# @used-by tests/141–160/151.py::T151::t7
	# @used-by tests/141–160/153.py::T153::t3
	# @used-by tests/141–160/153.py::T153::t5
	# @used-by tests/141–160/153.py::T153::t6
	# @used-by tests/141–160/153.py::T153::t8
	# @used-by tests/141–160/154.py::T154::t1
	# @used-by tests/141–160/154.py::T154::t11
	# @used-by tests/141–160/154.py::T154::t13
	# @used-by tests/141–160/154.py::T154::t16
	# @used-by tests/141–160/154.py::T154::t19
	# @used-by tests/141–160/154.py::T154::t4
	# @used-by tests/141–160/154.py::T154::t5
	# @used-by tests/141–160/154.py::T154::t6
	# @used-by tests/141–160/154.py::T154::t7
	# @used-by tests/141–160/154.py::T154::t9
	# @used-by tests/141–160/155.py
	# @used-by tests/141–160/155.py::T155::t1
	# @used-by tests/141–160/155.py::T155::t11
	# @used-by tests/141–160/155.py::T155::t12
	# @used-by tests/141–160/155.py::T155::t2
	# @used-by tests/141–160/155.py::T155::t3
	# @used-by tests/141–160/155.py::T155::t4
	# @used-by tests/141–160/155.py::T155::t5
	# @used-by tests/141–160/155.py::T155::t8
	# @used-by tests/141–160/155.py::T155::t9
	# @used-by tests/141–160/156.py::T156::t1
	# @used-by tests/141–160/156.py::T156::t2
	# @used-by tests/141–160/156.py::T156::t3
	# @used-by tests/141–160/156.py::T156::t6
	# @used-by tests/141–160/156.py::T156::t8
	# @used-by tests/201–220/206.py::T206::t1
	# @used-by tests/221–240/230.py::T230::t5
	# @used-by tests/241–260/247.py::T247::t3
	# @used-by tests/241–260/251.py::T251::t1
	# @used-by tests/241–260/251.py::T251::t5
	@classmethod
	def enable(cls, turns_dir: Path | str, conversation_id: str, *, reason: str, options: Mapping[str, Any] | None=None) -> dict[str, Any]:
		from Df.Harness.lib.completion_core import dfh_now
		from Df.Harness.lib.storage import dfh_locked
		opts = options if isinstance(options, Mapping) else {}
		cid, clean_reason, src, step = (str(conversation_id or '').strip().lower(), ' '.join(str(reason or '').strip().split()), str(opts.get('trigger_source') or '').strip(), opts.get('activated_step'))
		if not cid or (not clean_reason) or src not in cls.TRIGGER_SOURCES:
			raise ValueError('FreestyleOverrideStore.enable requires conversation_id, non-empty reason, and user-only trigger_source')
		tdir = Path(turns_dir)
		with dfh_locked(cls.__lock_path(tdir, cid)):
			prev = cls.load(tdir, cid)
			now = dfh_now()
			doc = {'activated_at': now, 'activated_step': step if int is type(step) else None, 'conversation_id': cid, 'epoch': (int(prev.get('epoch') or 0) if isinstance(prev, dict) else 0) + 1, 'reason': clean_reason, 'revoked_at': None, 'revoked_reason': None, 'revoked_step': prev.get('revoked_step') if isinstance(prev, dict) else None, 'revoked_turn_step': None, 'schema_version': cls.SCHEMA_VERSION, 'status': 'active', 'trigger_source': src, 'updated_at': now}
			cls.__persist(tdir, cid, doc)
		cls.__sync_projection(tdir, cid, True)
		return doc
	# 2026-12-29
	# "Implement FreestyleOverrideStore policy preset and CLI":
	# https://github.com/dmitry-ai/harness/issues/1283
	# @used-by :meth:`Df.Harness.Policy.PresetPolicyReconciler.PresetPolicyReconciler.__try_freestyle()`
	# @used-by :meth:`Df.Harness.Policy.PresetPolicyReconciler.PresetPolicyReconciler.filter_revoked_requests()`
	# @used-by tests/141–160/145.py::T145::t10
	# @used-by tests/141–160/145.py::T145::t2
	@classmethod
	def has_slash_enter(cls, requests: Sequence[Mapping[str, Any]] | None) -> tuple[int, str] | None:
		hit: tuple[int, str] | None = None
		for idx, item in enumerate(requests or ()):
			txt = str(item.get('text') or '') if isinstance(item, Mapping) else ''
			if None is cls.__match_leading_token(txt, cls.EXIT_TOKENS) and None is not (m := cls.__match_leading_token(txt, cls.ENTER_TOKENS)):
				raw_s = item.get('native_step') if 'native_step' in item else item.get('step')
				step = raw_s if int is type(raw_s) and 0 <= raw_s else idx
				if None is hit or step >= hit[0]:
					hit = (step, m[1] or f'Explicit {m[0]} command')
		return hit
	# 2026-12-29
	# "Implement FreestyleOverrideStore policy preset and CLI":
	# https://github.com/dmitry-ai/harness/issues/1283
	# @used-by :meth:`Df.Harness.Policy.PresetPolicyReconciler.PresetPolicyReconciler.__try_freestyle()`
	# @used-by tests/141–160/145.py::T145::t10
	# @used-by tests/141–160/145.py::T145::t2
	@classmethod
	def has_slash_exit(cls, requests: Sequence[Mapping[str, Any]] | None) -> tuple[int, str] | None:
		hit: tuple[int, str] | None = None
		for idx, item in enumerate(requests or ()):
			txt = str(item.get('text') or '') if isinstance(item, Mapping) else ''
			if None is not (m := cls.__match_leading_token(txt, cls.EXIT_TOKENS)):
				raw_s = item.get('native_step') if 'native_step' in item else item.get('step')
				step = raw_s if int is type(raw_s) and 0 <= raw_s else idx
				if None is hit or step >= hit[0]:
					hit = (step, m[1] or f'Explicit {m[0]} command')
		return hit
	# 2026-12-29
	# "Implement FreestyleOverrideStore policy preset and CLI":
	# https://github.com/dmitry-ai/harness/issues/1283
	# @used-by tests/141–160/145.py::T145::t10
	# @used-by tests/141–160/145.py::T145::t15
	# @used-by tests/141–160/145.py::T145::t3
	# @used-by tests/141–160/151.py::T151::t9
	@classmethod
	def is_freestyle_payload(cls, payload: Mapping[str, Any] | None) -> bool:
		tdir, cid = cls.__extract_payload_turns(payload)
		return None is not tdir and bool(cid) and cls.__is_active_for_cid(tdir, cid)
	# 2026-12-29
	# "Implement FreestyleOverrideStore policy preset and CLI":
	# https://github.com/dmitry-ai/harness/issues/1283
	# @used-by :meth:`FreestyleOverrideStore.is_intrinsic_pointer()`
	@classmethod
	def is_intrinsic_agent(cls, agent: str | None) -> bool:
		# 2026-12-29
		# "Inherit parent policy and overrides from child active-context pointers":
		# https://github.com/dmitry-ai/harness/issues/1288
		return str(agent or '').strip().lower() in ActivePolicyProjection.INTRINSIC_FREESTYLE_ROLES
	# 2026-12-29
	# "Implement FreestyleOverrideStore policy preset and CLI":
	# https://github.com/dmitry-ai/harness/issues/1283
	# @used-by unused
	@classmethod
	def is_intrinsic_pointer(cls, ptr: Mapping[str, Any] | None) -> bool:
		return isinstance(ptr, Mapping) and (cls.is_intrinsic_agent(ptr.get('agent')) or cls.is_intrinsic_agent(ptr.get('role')))
	# 2026-12-29
	# "Implement FreestyleOverrideStore policy preset and CLI":
	# https://github.com/dmitry-ai/harness/issues/1283
	# @used-by :meth:`Df.Harness.Gate.FreestyleCompletionSpecification.FreestyleCompletionSpecification.is_analytical_state()`
	# @used-by :meth:`Df.Harness.Gate.FreestyleCompletionSpecification.FreestyleCompletionSpecification.matching_record()`
	@classmethod
	def is_releasing_reviewer(cls, ptr: Mapping[str, Any] | None) -> bool:
		return isinstance(ptr, Mapping) and (str(ptr.get('role') or '').strip().lower() in cls.RELEASING_REVIEWER_AGENTS or str(ptr.get('agent') or '').strip().lower() in cls.RELEASING_REVIEWER_AGENTS)
	# 2026-12-29
	# "Implement FreestyleOverrideStore policy preset and CLI":
	# https://github.com/dmitry-ai/harness/issues/1283
	# @used-by :meth:`Df.Harness.Gate.FreestyleCompletionSpecification.FreestyleCompletionSpecification.matching_record()`
	# @used-by :meth:`Df.Harness.Gate.FreestyleCompletionSpecification.FreestyleCompletionSpecification.revoked_step_for()`
	# @used-by :meth:`Df.Harness.Gate.FreestyleOverrideCli.FreestyleOverrideCli.exec_disable()`
	# @used-by :meth:`Df.Harness.Gate.FreestyleOverrideCli.FreestyleOverrideCli.exec_status()`
	# @used-by :meth:`Df.Harness.Policy.PresetPolicyReconciler.PresetPolicyReconciler.__apply_freestyle_enter()`
	# @used-by :meth:`Df.Harness.Policy.PresetPolicyReconciler.PresetPolicyReconciler.__sync_freestyle_nl()`
	# @used-by :meth:`Df.Harness.Policy.PresetPolicyReconciler.PresetPolicyReconciler.__try_freestyle()`
	# @used-by :meth:`FreestyleOverrideStore.build_journal_metadata()`
	# @used-by :meth:`FreestyleOverrideStore.enable()`
	# @used-by :meth:`FreestyleOverrideStore.load_active()`
	# @used-by :meth:`FreestyleOverrideStore.revoke()`
	# @used-by tests/141–160/153.py::T153::t3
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
	# 2026-12-29
	# "Implement FreestyleOverrideStore policy preset and CLI":
	# https://github.com/dmitry-ai/harness/issues/1283
	# @used-by :meth:`Df.Harness.Gate.FreestyleCompletionSpecification.FreestyleCompletionSpecification.is_step_exempt()`
	# @used-by :meth:`Df.Harness.Gate.FreestyleOverrideCli.FreestyleOverrideCli.exec_status()`
	# @used-by :meth:`Df.Harness.Gate.FreestyleReadOnlyGuard.FreestyleReadOnlyGuard.__classify_store_mode()`
	# @used-by :meth:`Df.Harness.Policy.PresetPolicyReconciler.PresetPolicyReconciler.__apply_freestyle_exit()`
	# @used-by :meth:`Df.Harness.Policy.PresetPolicyReconciler.PresetPolicyReconciler.reconcile_doc()`
	# @used-by :meth:`FreestyleOverrideStore.__overlay_state()`
	# @used-by tests/141–160/145.py::T145::t1
	# @used-by tests/141–160/153.py::T153::t2
	# @used-by tests/141–160/153.py::T153::t3
	# @used-by tests/141–160/153.py::T153::t4
	# @used-by tests/141–160/153.py::T153::t6
	# @used-by tests/141–160/153.py::T153::t8
	@classmethod
	def load_active(cls, turns_dir: Path | str | None, conversation_id: str | None) -> dict[str, Any] | None:
		rec = cls.load(turns_dir, conversation_id)
		return rec if isinstance(rec, dict) and 'active' == rec.get('status') else None
	# 2026-12-29
	# "Implement FreestyleOverrideStore policy preset and CLI":
	# https://github.com/dmitry-ai/harness/issues/1283
	# @used-by :meth:`Df.Harness.Aspect.StageAdapter.StageAdapter.resolve_policy()`
	# @used-by tests/141–160/145.py::T145::t10
	# @used-by tests/141–160/145.py::T145::t14
	# @used-by tests/141–160/151.py::T151::t9
	@classmethod
	def overlay_policy(cls, policy: Any, turns_dir: Path | str | None, conversation_id: str | None) -> Any:
		r, cid = (policy, str(conversation_id or '').strip().lower())
		if isinstance(policy, TurnAspectPolicy) and None is not turns_dir and cid:
			# 2026-12-31
			# "Distinguish intrinsic read-only freestyle from user freestyle in TurnAspectPolicy":
			# https://github.com/dmitry-ai/harness/issues/1486
			active, intrinsic = cls.__overlay_state(turns_dir, cid)
			if active != policy.is_freestyle() or intrinsic != policy.is_intrinsic_freestyle():
				r = policy.with_freestyle(active, intrinsic=intrinsic)
		return r
	# 2026-12-29
	# "Implement FreestyleOverrideStore policy preset and CLI":
	# https://github.com/dmitry-ai/harness/issues/1283
	# @used-by :meth:`Df.Harness.Gate.FreestyleOverrideCli.FreestyleOverrideCli.exec_disable()`
	# @used-by :meth:`Df.Harness.Policy.PresetPolicyReconciler.PresetPolicyReconciler.__apply_freestyle_exit()`
	# @used-by tests/101–120/117.py::T117::t9
	# @used-by tests/141–160/145.py::T145::t1
	# @used-by tests/141–160/145.py::T145::t12
	# @used-by tests/141–160/145.py::T145::t4
	# @used-by tests/141–160/153.py::T153::t4
	# @used-by tests/141–160/153.py::T153::t5
	# @used-by tests/141–160/155.py::T155::t3
	# @used-by tests/141–160/156.py::T156::t2
	# @used-by tests/141–160/156.py::T156::t6
	# @used-by tests/241–260/247.py::T247::t3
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
					eff_step, turn_step = cls.__revoke_steps(rec, revoked_step)
					rec.update({'epoch': int(rec.get('epoch') or 0) + 1, 'revoked_at': now, 'revoked_reason': ' '.join(str(reason or '').strip().split()) or None, 'revoked_step': eff_step, 'revoked_turn_step': turn_step, 'status': 'revoked', 'updated_at': now})
					cls.__persist(tdir, cid, rec)
					r = rec
			if None is not r:
				cls.__sync_projection(tdir, cid, False)
		return r
	# 2026-12-29
	# "Implement FreestyleOverrideStore policy preset and CLI":
	# https://github.com/dmitry-ai/harness/issues/1283
	# @used-by :meth:`Df.Harness.Gate.FreestyleCompletionSpecification.FreestyleCompletionSpecification.__has_store_file()`
	# @used-by :meth:`Df.Harness.Gate.FreestyleOverrideCli.FreestyleOverrideCli.exec_enable()`
	# @used-by :meth:`FreestyleOverrideStore.__persist()`
	# @used-by :meth:`FreestyleOverrideStore.load()`
	# @used-by :meth:`FreestyleOverrideStore.revoke()`
	@classmethod
	def store_path(cls, turns_dir: Path | str, conversation_id: str) -> Path:
		return Path(turns_dir) / f'{cls.__safe_cid(conversation_id)}{cls.SUFFIX}'