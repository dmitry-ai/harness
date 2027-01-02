# 2026-12-09 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-09 "Retire turn_budget PreToolGate into post-allow TurnTelemetryRecorder facade": https://github.com/dmitry-ai/harness/issues/642
from __future__ import annotations
from collections.abc import Mapping
from contextlib import closing, suppress
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlparse
import hashlib
import json
import os
import re
import sqlite3
_OVERLAY_CANDIDATES = ('.agents/paths.json', '_/ꘖ/paths.json', 'ꘖ/paths.json')
# 2027-01-02
# "Route fast-path runtime locators and local caches to V3 contours (Slice S2)":
# https://github.com/dmitry-ai/harness/issues/1665
_REDIRECTING_PATH_KEYS = frozenset({'agent_dir', 'data_dir', 'meta_dir', 'temp_dir', 'tracked_dir', 'turns_dir'})
_REDIRECTING_VAR_KEYS = frozenset({'AGENT_DIR', 'AGENT_DIR_NAME', 'ARTIFACTS_DIR_NAME', 'DATA_DIR', 'DATA_DIR_NAME', 'DELIVERABLES_DIR_NAME', 'META_DIR_NAME', 'PROJECT_META_ROOT', 'RECYCLABLE_DIR_NAME', 'TEMP_DIR', 'TRACKED_DIR', 'TURNS_DIR'})
# 2027-01-02
# "Add V3 profile names to HookWorkspaceLocator safe default profiles":
# https://github.com/dmitry-ai/harness/issues/1707
_SAFE_DEFAULT_PROFILES = frozenset({'default', 'server', 'upwork', 'v2', 'v2_software', 'v2_upwork', 'v3', 'v3_software', 'v3_upwork'})
_SAFE_DUAL_PROFILES = frozenset({'dual_repo'})
# 2026-12-12 "Support OpenCode sessions in Harness lifecycle and PreToolUse hooks": https://github.com/dmitry-ai/harness/issues/692
_OPENCODE_SID_RE = re.compile(r'^ses_[A-Za-z0-9_-]+$')
_TRANSCRIPT_UUID_RE = re.compile(r'(?:^|[/\\])brain[/\\]([a-f0-9-]{36})(?:[/\\]|$)', re.IGNORECASE)
_UUID_RE = re.compile(r'[a-f0-9-]{36}')
# 2027-01-02
# "Route fast-path runtime locators and local caches to V3 contours (Slice S2)":
# https://github.com/dmitry-ai/harness/issues/1665
_V3_OVERLAY_REL = 'ꘖ/Ⰿ/♕/paths.json'
_V3_SENTINEL_REL = 'ꘖ/Ⰿ/♕/.v3-layout.json'
_V3_TURNS_REL = 'ꘖ/Ⰿ/♕/turns'
class HookWorkspaceLocator:
	# 2027-01-02
	# "Route fast-path runtime locators and local caches to V3 contours (Slice S2)":
	# https://github.com/dmitry-ai/harness/issues/1665
	# @used-by :meth:`HookWorkspaceLocator.fast_turns_dir()`
	@classmethod
	def __discover_overlays(cls, cur: Path, is_v3: bool) -> list[Path]:
		v3_ov = cur / _V3_OVERLAY_REL
		if is_v3 and (v3_ov.exists() or cls.is_link(v3_ov)):
			r = [v3_ov]
		else:
			r = [cur / rel for rel in _OVERLAY_CANDIDATES if (cur / rel).exists() or cls.is_link(cur / rel)]
		return r
	# @used-by :meth:`HookWorkspaceLocator.expected_open_state()`
	@classmethod
	def __has_competing_cid_state(cls, turns_dir: Path, exp_key: str, cid: str, live: int) -> bool:
		from Df.Harness.lib.hook_runtime_ops import AUX_TURN_SUFFIXES
		cid_b, target_name, r = (cid.encode('ascii'), f'{exp_key}.json', False)
		try:
			for sf in turns_dir.iterdir():
				if '.json' != sf.suffix or target_name == sf.name or sf.name.endswith(AUX_TURN_SUFFIXES):
					continue
				if cls.is_link(sf):
					r = True
					break
				raw = sf.read_bytes()
				if cid_b in raw.lower() and cls.__state_competes(raw, cid, live):
					r = True
					break
		except OSError:
			r = True
		return r
	# @used-by :meth:`HookWorkspaceLocator.expected_open_state()`
	@staticmethod
	def __is_matching_open_state(st: Any, active_be: Path, cid: str, live: int, *, platform: str='antigravity') -> bool:
		cid_low = cid.lower()
		prefix = 'oc' if 'opencode' == platform else 'ag'
		if not isinstance(st, dict) or 'open' != st.get('status') or st.get('handed_off_to') or cid_low != str(st.get('conversation_id') or '').strip().lower():
			r = False
		else:
			step, tid, be_raw = (st.get('native_start_step'), str(st.get('native_turn_id') or '').strip().lower(), str(st.get('native_backend') or '').strip())
			step_ok = (isinstance(step, int) and (not isinstance(step, bool)) and live == step) or f'{prefix}-{cid_low}-{live}' == tid
			be_ok = (not be_raw) or Path(be_raw).resolve() == active_be.resolve()
			r = step_ok and be_ok
		return r
	# @used-by :meth:`HookWorkspaceLocator.fast_turns_dir()`
	@classmethod
	def __overlay_allows(cls, ov_p: Path, *, is_dual: bool) -> bool:
		ov = None
		if (not cls.is_link(ov_p)) and (not cls.is_link(ov_p.parent)) and ov_p.is_file():
			with suppress(OSError, ValueError):
				ov = json.loads(ov_p.read_text(encoding='utf-8-sig'))
		paths_v, vars_v = (ov.get('paths'), ov.get('variables')) if isinstance(ov, dict) else (None, None)
		return isinstance(ov, dict) and False is not ov.get('tracked') and (not ov.get('extends')) and ('profile' not in ov or ov.get('profile') in (_SAFE_DUAL_PROFILES if is_dual else _SAFE_DEFAULT_PROFILES)) and (None is paths_v or (isinstance(paths_v, dict) and (not _REDIRECTING_PATH_KEYS.intersection(paths_v)))) and (None is vars_v or (isinstance(vars_v, dict) and (not _REDIRECTING_VAR_KEYS.intersection(vars_v))))
	# @used-by :meth:`HookWorkspaceLocator.extract_payload_context()`
	@staticmethod
	def __path_from_raw(raw: str) -> Path:
		is_uri = raw.lower().startswith('file://')
		p_str = unquote(urlparse(raw).path) if is_uri else raw
		return Path(p_str[1:] if is_uri and 3 <= len(p_str) and '/' == p_str[0] and ':' == p_str[2] else p_str).resolve()
	# @used-by :meth:`HookWorkspaceLocator.__has_competing_cid_state()`
	@staticmethod
	def __state_competes(raw: bytes, cid: str, live: int) -> bool:
		try:
			st = json.loads(raw.decode('utf-8'))
		except (UnicodeDecodeError, ValueError):
			r = True
		else:
			if not isinstance(st, dict) or cid.lower() != str(st.get('conversation_id') or '').strip().lower():
				r = False
			else:
				step, tid = (st.get('native_start_step'), str(st.get('native_turn_id') or '').strip().lower())
				cid_l = cid.lower()
				same_step = (isinstance(step, int) and (not isinstance(step, bool)) and live == step) or tid in (f'ag-{cid_l}-{live}', f'oc-{cid_l}-{live}')
				r = bool('handed_off' == st.get('status') or st.get('handed_off_to') or same_step)
		return r
	# @used-by :meth:`HookWorkspaceLocator.unwrap_project_root()`
	@staticmethod
	def __unwrap_dual_subdir(path: Path) -> Path:
		r = path
		for cur in (path, *path.parents):
			if cur.name in ('code', '_') and ((cur.parent / '_/ꘖ').is_dir() or (cur.parent / '_/ꙮ').is_dir()):
				r = cur.parent.resolve()
				break
			if (cur / '.agents').exists() or (cur / 'ꘖ').exists() or (cur / 'ꙮ').exists() or ((cur / '.git').exists() and cur.name not in ('code', '_')):
				break
		return r
	# @used-by :meth:`Df.Harness.App.AppAspectPreToolGate.AppAspectPreToolGate.__fallback_native_db_apps()`
	# @used-by :meth:`Df.Harness.Gate.ActiveTurnPointer.ActiveTurnPointer.__bootstrap_open_binding()`
	# @used-by :meth:`Df.Harness.Gate.ActiveTurnPointer.ActiveTurnPointer.__primary_binding()`
	# @used-by :meth:`Df.Harness.Gate.AskQuestionGate.AskQuestionGate.__resolve_ag_extractor()`
	# @used-by :meth:`Df.Harness.Gate.EmergencyOverrideStore.EmergencyOverrideStore.is_child_or_reviewer_payload()`
	# @used-by :meth:`Df.Harness.Gate.RepoTouchLedger.RepoTouchLedger.__parent_binding()`
	# @used-by :meth:`Df.Harness.Gate.RuleReadWindowStore.RuleReadWindowStore.__lookup_parent_binding()`
	# @used-by :meth:`Df.Harness.Gate.SubagentConcurrencyPreToolGate.SubagentConcurrencyPreToolGate.__count_running()`
	# @used-by :meth:`Df.Harness.Gate.SubagentConcurrencyPreToolGate.SubagentConcurrencyPreToolGate.__resolve_backend()`
	# @used-by :meth:`Df.Harness.Gate.TurnTelemetryRecorder.TurnTelemetryRecorder.__find_parent_open_binding()`
	# @used-by :meth:`Df.Harness.Gate.TurnTelemetryRecorder.TurnTelemetryRecorder.__resolve_child_parent_cid()`
	# @used-by :meth:`Df.Harness.Gate.UnresolvedActionLedger.UnresolvedActionLedger.__parent_binding()`
	# @used-by :meth:`Df.Harness.Issue.IssueFirstPreToolReceipt.IssueFirstPreToolReceipt.__parent_bind()`
	# @used-by :meth:`Df.Harness.Issue.IssueFirstPreToolReceipt.IssueFirstPreToolReceipt.__resolve_sub_parent()`
	# @used-by :meth:`Df.Harness.Tdd.RatchetTurnScope.RatchetTurnScope.__resolve_parent_cid()`
	# @used-by :meth:`Df.Harness.Tdd.WriteClassificationReceipt.WriteClassificationReceipt.__resolve_antigravity_parent()`
	@staticmethod
	def active_backend(t_path: Path | None, backend_override: Path | None) -> Path | None:
		return Path(backend_override).resolve() if None is not backend_override else (t_path.parents[4].resolve() if None is not t_path and 5 <= len(t_path.parents) and 'brain' == t_path.parents[3].name else None)
	# 2026-12-12 "Support OpenCode sessions in Harness lifecycle and PreToolUse hooks": https://github.com/dmitry-ai/harness/issues/692
	# @used-by :meth:`Df.Harness.App.AppAspectPreToolGate.AppAspectPreToolGate.__fallback_native_db_apps()`
	# @used-by :meth:`Df.Harness.Gate.ActiveTurnPointer.ActiveTurnPointer.__bootstrap_opencode_binding()`
	# @used-by :meth:`Df.Harness.Gate.ActiveTurnPointer.ActiveTurnPointer.__primary_binding()`
	# @used-by :meth:`Df.Harness.Gate.AskQuestionGate.AskQuestionGate.__resolve_oc_extractor()`
	# @used-by :meth:`Df.Harness.Gate.EmergencyOverrideStore.EmergencyOverrideStore.__is_opencode_child_or_reviewer()`
	# @used-by :meth:`Df.Harness.Gate.RuleReadWindowStore.RuleReadWindowStore.__lookup_parent_binding()`
	@staticmethod
	def active_opencode_backend(payload: Mapping[str, Any] | None, backend_override: Path | None) -> tuple[Path | None, Path | None]:
		raw_db = str((payload or {}).get('dbPath') or '').strip()
		src = Path(backend_override) if None is not backend_override else (Path(raw_db) if raw_db else None)
		r: tuple[Path | None, Path | None] = (None, None)
		if None is not src:
			cand = src.resolve()
			if cand.is_file() or 'opencode.db' == cand.name.lower() or cand.suffix.lower() in ('.db', '.sqlite', '.sqlite3'):
				r = (cand.parent, cand)
			elif (cand / 'opencode.db').is_file():
				r = (cand, cand / 'opencode.db')
			elif (cand / 'data/opencode/opencode.db').is_file():
				r = (cand / 'data/opencode', cand / 'data/opencode/opencode.db')
		return r
	# @used-by :meth:`Df.Harness.Gate.ActiveTurnPointer.ActiveTurnPointer.__bootstrap_open_binding()`
	# @used-by :meth:`Df.Harness.Gate.ActiveTurnPointer.ActiveTurnPointer.__bootstrap_opencode_binding()`
	@classmethod
	def expected_open_state(cls, turns_dir: Path, active_be: Path, cid: str, live: int, *, platform: str='antigravity') -> tuple[str, dict[str, Any]] | None:
		eff_plat = 'opencode' if 'opencode' == platform else 'antigravity'
		prefix = 'oc' if 'opencode' == eff_plat else 'ag'
		identity = [eff_plat, str(active_be.resolve()), cid, f'{prefix}-{cid}-{live}']
		exp_key = hashlib.sha256((json.dumps(identity, ensure_ascii=False, indent=2) + '\n').encode('utf-8')).hexdigest()[:40]
		st_p = turns_dir / f'{exp_key}.json'
		r: tuple[str, dict[str, Any]] | None = None
		if st_p.is_file() and (not cls.is_link(st_p)):
			try:
				st = json.loads(st_p.read_bytes().decode('utf-8'))
			except (OSError, UnicodeDecodeError, ValueError):
				st = None
			if cls.__is_matching_open_state(st, active_be, cid, live, platform=eff_plat) and (not cls.__has_competing_cid_state(turns_dir, exp_key, cid.lower(), live)):
				r = (str(st.get('key') or exp_key).strip() or exp_key, st)
		return r
	# @used-by :meth:`Df.Apps.Magento.Aspect.AuthorExemplarGroundingCheck.AuthorExemplarGroundingCheck.__resolve_turn_key()`
	# @used-by :meth:`Df.Harness.App.AppAspectPreToolGate.AppAspectPreToolGate.__resolve_fallback_apps()`
	# @used-by :meth:`Df.Harness.Gate.ActiveTurnPointer.ActiveTurnPointer.resolve_turn_context()`
	# @used-by :meth:`Df.Harness.Policy.DenialPolicyRefresher.DenialPolicyRefresher.__resolve_pre_tool_turn()`
	# @used-by :meth:`Df.Harness.Tdd.RatchetTurnScope.RatchetTurnScope.__payload_identity()`
	# @used-by :meth:`HookWorkspaceLocator.resolve_payload_workspace()`
	@classmethod
	def extract_payload_context(cls, payload: Mapping[str, Any]) -> tuple[str, Path | None, Path | None]:
		t_raw = str(payload.get('transcriptPath') or '').strip()
		raw_cid = str(payload.get('conversationId') or payload.get('sessionId') or '').strip()
		ws = payload.get('workspacePaths')
		cwd_raw = str(payload.get('cwd') or '').strip() or (ws[0].strip() if isinstance(ws, list) and 1 == len(ws) and isinstance(ws[0], str) else '')
		cwd_p = cls.__path_from_raw(cwd_raw) if cwd_raw else None
		if _OPENCODE_SID_RE.fullmatch(raw_cid) and (not t_raw):
			r: tuple[str, Path | None, Path | None] = (raw_cid, cwd_p, None)
		else:
			cid = raw_cid.lower()
			m = _TRANSCRIPT_UUID_RE.search(t_raw) if (not _UUID_RE.fullmatch(cid)) and t_raw else None
			cid = m.group(1).lower() if None is not m else cid
			r = (cid if _UUID_RE.fullmatch(cid) else '', cwd_p, cls.__path_from_raw(t_raw) if t_raw else None)
		return r
	# @used-by :meth:`Df.Harness.App.AppAspectPreToolGate.AppAspectPreToolGate.__probe_turns_pointer()`
	# @used-by :meth:`Df.Harness.Aspect.StageAdapter.StageAdapter.turns_dir_for_root()`
	# @used-by :meth:`Df.Harness.Gate.ActiveTurnPointer.ActiveTurnPointer.__follow_fast_handoff()`
	# @used-by :meth:`Df.Harness.Gate.ActiveTurnPointer.ActiveTurnPointer.__resolve_fast()`
	# @used-by :meth:`Df.Harness.Gate.AnalyticalToolCallSpecification.AnalyticalToolCallSpecification.extract_payload_workspace()`
	# @used-by :meth:`Df.Harness.Gate.RefusalBannerSpecification.RefusalBannerSpecification.__resolve_turns_dir()`
	# @used-by :meth:`Df.Harness.Gate.SelfRepairContextSpecification.SelfRepairContextSpecification.__resolve_pointer_turn()`
	# @used-by :meth:`Df.Harness.Gate.TurnTelemetryRecorder.TurnTelemetryRecorder.__scan_parent_open_turn()`
	# @used-by :meth:`Df.Harness.Git.WorktreeCreator.WorktreeCreator.__find_active_pointer()`
	# @used-by :meth:`Df.Harness.Git.WorktreeCreator.WorktreeCreator.__follow_handoff_ptr()`
	# @used-by :meth:`Df.Harness.Policy.ActivePolicyProjection.ActivePolicyProjection.resolve_handoff_turns_dir()`
	# @used-by :meth:`Df.Harness.Policy.DenialPolicyRefresher.DenialPolicyRefresher.__turns_dir_for_root()`
	# @used-by :meth:`HookWorkspaceLocator.resolve_payload_workspace()`
	# @used-by tests/241–260/255.py::T255::t2
	# @used-by tests/241–260/255.py::T255::t3
	@classmethod
	def fast_turns_dir(cls, start_root: Path) -> tuple[Path, Path] | None:
		cur = cls.unwrap_project_root(start_root)
		# 2027-01-02
		# "Route fast-path runtime locators and local caches to V3 contours (Slice S2)":
		# https://github.com/dmitry-ai/harness/issues/1665
		sent = cur / _V3_SENTINEL_REL
		is_v3, sent_any = (cls.is_v3_root(cur), sent.exists() or cls.is_link(sent))
		dual_dir, def_dir = (cur / '_/ꘖ/data/turns', cur / 'ꘖ/data/turns')
		is_dual = (not is_v3) and (dual_dir.is_dir() or (cur / '_/ꘖ').exists() or (cur / '_/ꙮ').exists() or ((cur / '_').is_dir() and (cur / 'code').is_dir()))
		ovs = cls.__discover_overlays(cur, is_v3)
		if (sent_any and (not is_v3)) or os.environ.get('HARNESS_PATHS_FILE', '').strip() or (ovs and (1 != len(ovs) or (not cls.__overlay_allows(ovs[0], is_dual=is_dual)))):
			r: tuple[Path, Path] | None = None
		elif is_v3:
			v3_dir = cur / _V3_TURNS_REL
			r = (cur, v3_dir) if v3_dir.is_dir() and (not cls.is_link(v3_dir)) else None
		elif is_dual:
			r = (cur, dual_dir) if dual_dir.is_dir() and (not any((cls.is_link(s) for s in (cur / '_', cur / '_/ꘖ', cur / '_/ꘖ/data', dual_dir)))) else None
		else:
			r = (cur, def_dir) if def_dir.is_dir() and (not any((cls.is_link(s) for s in (cur / 'ꘖ', cur / 'ꘖ/data', def_dir)))) else None
		return r
	# @used-by :meth:`Df.Harness.Aspect.StageAdapter.StageAdapter.__read_turn_state_json()`
	# @used-by :meth:`Df.Harness.Completion.TurnTelemetryRepository.TurnTelemetryRepository.__collect_candidate_paths()`
	# @used-by :meth:`Df.Harness.Completion.TurnTelemetryRepository.TurnTelemetryRepository.__is_matching_launcher_turn()`
	# @used-by :meth:`Df.Harness.Completion.TurnTelemetryRepository.TurnTelemetryRepository.__read_budget_snapshot()`
	# @used-by :meth:`Df.Harness.Completion.TurnTelemetryRepository.TurnTelemetryRepository.__state_platform()`
	# @used-by :meth:`Df.Harness.Gate.ActiveTurnPointer.ActiveTurnPointer.__atomic_write_json()`
	# @used-by :meth:`Df.Harness.Gate.ActiveTurnPointer.ActiveTurnPointer.read()`
	# @used-by :meth:`Df.Harness.Gate.AnalyticalToolCallSpecification.AnalyticalToolCallSpecification.is_scratch_or_temp_path()`
	# @used-by :meth:`Df.Harness.Gate.RuleReadWindowStore.RuleReadWindowStore.__can_have_parent()`
	# @used-by :meth:`Df.Harness.Gate.TurnTelemetryRecorder.TurnTelemetryRecorder.__collect_cid_turns()`
	# @used-by :meth:`Df.Harness.Gate.UnresolvedActionLedger.UnresolvedActionLedger.__can_have_parent_binding()`
	# @used-by :meth:`Df.Harness.Journal.JournalCoordinateResolver.JournalCoordinateResolver.__is_confined_path()`
	# @used-by :meth:`Df.Harness.Journal.JournalCoordinateResolver.JournalCoordinateResolver.__norm_dir()`
	# @used-by :meth:`Df.Harness.Policy.DenialPolicyRefresher.DenialPolicyRefresher.__load_state()`
	# @used-by :meth:`Df.Harness.Policy.JournalReferenceAttachmentReader.JournalReferenceAttachmentReader.__read_json_dict()`
	# @used-by :meth:`Df.Harness.Policy.PolicyCompilerService.PolicyCompilerService.__read_json_dict()`
	# @used-by :meth:`Df.Harness.Policy.PriorAssistantContextReader.PriorAssistantContextReader.__read_excerpt()`
	# @used-by :meth:`Df.Harness.Policy.PriorAssistantContextReader.PriorAssistantContextReader.__read_json_dict()`
	# @used-by :meth:`Df.Harness.Policy.PriorAssistantContextReader.PriorAssistantContextReader.__read_prior_turn()`
	# @used-by :meth:`Df.Harness.Policy.PriorAssistantContextReader.PriorAssistantContextReader.__resolve_existing_file()`
	# @used-by :meth:`Df.Harness.Policy.TurnPolicyRepository.TurnPolicyRepository.__load_state_readonly()`
	# @used-by :meth:`Df.Harness.Policy.TurnPolicyRepository.TurnPolicyRepository.__load_state_strict()`
	# @used-by :meth:`HookWorkspaceLocator.__discover_overlays()`
	# @used-by :meth:`HookWorkspaceLocator.__has_competing_cid_state()`
	# @used-by :meth:`HookWorkspaceLocator.__overlay_allows()`
	# @used-by :meth:`HookWorkspaceLocator.expected_open_state()`
	# @used-by :meth:`HookWorkspaceLocator.fast_turns_dir()`
	# @used-by :meth:`HookWorkspaceLocator.is_v3_root()`
	@staticmethod
	def is_link(path: Path) -> bool:
		return path.is_symlink() or (hasattr(path, 'is_junction') and path.is_junction())
	# 2027-01-02
	# "Route fast-path runtime locators and local caches to V3 contours (Slice S2)":
	# https://github.com/dmitry-ai/harness/issues/1665
	# @used-by :meth:`Df.Harness.Gate.ActiveTurnPointer.ActiveTurnPointer.pointer_path()`
	# @used-by :meth:`Df.Harness.Gate.AnalyticalToolCallSpecification.AnalyticalToolCallSpecification.__resolve_ws_fallback()`
	# @used-by :meth:`Df.Harness.Gate.AnalyticalToolCallSpecification.AnalyticalToolCallSpecification.is_scratch_or_temp_path()`
	# @used-by :meth:`Df.Harness.Gate.EmergencyOverrideStore.EmergencyOverrideStore.__extract_payload_turns()`
	# @used-by :meth:`Df.Harness.Gate.EmergencyOverrideStore.EmergencyOverrideStore.__handoff_turns_dir()`
	# @used-by :meth:`Df.Harness.Gate.FreestyleOverrideStore.FreestyleOverrideStore.__extract_payload_turns()`
	# @used-by :meth:`HookWorkspaceLocator.fast_turns_dir()`
	@classmethod
	def is_v3_root(cls, cur: Path) -> bool:
		sent = cur / _V3_SENTINEL_REL
		return sent.is_file() and (not any((cls.is_link(s) for s in (cur / 'ꘖ', cur / 'ꘖ/Ⰿ', cur / 'ꘖ/Ⰿ/♕', sent))))
	# 2026-12-12 "Support OpenCode sessions in Harness lifecycle and PreToolUse hooks": https://github.com/dmitry-ai/harness/issues/692
	# @used-by :meth:`Df.Harness.Gate.ActiveTurnPointer.ActiveTurnPointer.__bootstrap_opencode_binding()`
	# @used-by :meth:`Df.Harness.Gate.ActiveTurnPointer.ActiveTurnPointer.__is_fresh_primary()`
	@staticmethod
	def oc_session_step(db_p: Path | None, cid: str) -> tuple[str, str, int | None]:
		r: tuple[str, str, int | None] = ('unavailable', '', None)
		if None is not db_p and db_p.is_file() and cid:
			with suppress(OSError, sqlite3.Error), closing(sqlite3.connect(db_p.resolve().as_uri() + '?mode=ro', uri=True, timeout=5)) as conn:
				row = conn.execute('SELECT id, parent_id FROM session_v2 WHERE id=?', (cid,)).fetchone()
				if None is row:
					row = conn.execute('SELECT id, parent_id FROM session_v2 WHERE LOWER(id)=LOWER(?) LIMIT 1', (cid,)).fetchone()
				if None is not row:
					real_id = str(row[0])
					if row[1]:
						r = ('child', real_id, None)
					else:
						u_row = conn.execute("SELECT MAX(seq) FROM session_message WHERE session_id=? AND type='user'", (real_id,)).fetchone()
						r = ('primary', real_id, int(u_row[0]) if u_row and None is not u_row[0] else None)
		return r
	# @used-by :meth:`Df.Harness.Gate.AnalyticalToolCallSpecification.AnalyticalToolCallSpecification.__resolve_ws_fallback()`
	# @used-by :meth:`Df.Harness.Gate.EmergencyOverrideStore.EmergencyOverrideStore.__extract_payload_turns()`
	# @used-by :meth:`Df.Harness.Gate.FreestyleOverrideStore.FreestyleOverrideStore.__extract_payload_turns()`
	# @used-by :meth:`Df.Harness.Gate.RefusalBannerSpecification.RefusalBannerSpecification.is_payload_refusal_context()`
	# @used-by :meth:`Df.Harness.Gate.RepoTouchLedger.RepoTouchLedger.__parent_binding()`
	# @used-by :meth:`Df.Harness.Gate.RuleReadWindowStore.RuleReadWindowStore.__resolve_child_binding()`
	# @used-by :meth:`Df.Harness.Gate.SubagentConcurrencyPreToolGate.SubagentConcurrencyPreToolGate.__resolve_session_context()`
	# @used-by :meth:`Df.Harness.Gate.TurnTelemetryRecorder.TurnTelemetryRecorder.record_allowed_write_telemetry()`
	# @used-by :meth:`Df.Harness.Gate.UnresolvedActionLedger.UnresolvedActionLedger.__parent_binding()`
	# @used-by :meth:`Df.Harness.Issue.IssueFirstPreToolReceipt.IssueFirstPreToolReceipt.__extract_payload_cid()`
	# @used-by :meth:`Df.Harness.Tdd.WriteClassificationReceipt.WriteClassificationReceipt.__resolve_payload_identity()`
	# @used-by tests/101–120/109.py
	# @used-by tests/101–120/111.py
	# @used-by tests/61–80/68.py
	@classmethod
	def resolve_payload_workspace(cls, payload: Mapping[str, Any]) -> tuple[str, Path | None, Path | None, tuple[Path, Path] | None]:
		cid, raw_root, t_path = cls.extract_payload_context(payload)
		raw_cid = cid or str(payload.get('conversationId') or payload.get('sessionId') or '').strip()
		return (raw_cid, raw_root, t_path, cls.fast_turns_dir(raw_root) if None is not raw_root else None)
	# 2026-12-09 "Retire turn_budget PreToolGate into post-allow TurnTelemetryRecorder facade": https://github.com/dmitry-ai/harness/issues/642
	# @used-by :meth:`Df.Harness.Gate.ActiveTurnPointer.ActiveTurnPointer.__bootstrap_open_binding()`
	# @used-by :meth:`Df.Harness.Gate.EmergencyOverrideCli.EmergencyOverrideCli.__has_configured_parent()`
	# @used-by :meth:`Df.Harness.Gate.EmergencyOverrideStore.EmergencyOverrideStore.is_child_or_reviewer_payload()`
	# @used-by :meth:`Df.Harness.Gate.FreestyleOverrideCli.FreestyleOverrideCli.__has_configured_parent()`
	# @used-by :meth:`Df.Harness.Gate.RepoTouchLedger.RepoTouchLedger.__parent_cid()`
	# @used-by :meth:`Df.Harness.Gate.RuleReadWindowStore.RuleReadWindowStore.__parent_cid()`
	# @used-by :meth:`Df.Harness.Gate.TurnTelemetryRecorder.TurnTelemetryRecorder.__resolve_child_parent_cid()`
	# @used-by :meth:`Df.Harness.Gate.UnresolvedActionLedger.UnresolvedActionLedger.__parent_cid()`
	# @used-by :meth:`Df.Harness.Issue.IssueFirstPreToolReceipt.IssueFirstPreToolReceipt.__resolve_sub_parent()`
	# @used-by :meth:`Df.Harness.Tdd.RatchetTurnScope.RatchetTurnScope.__resolve_parent_cid()`
	# @used-by :meth:`Df.Harness.Tdd.WriteClassificationReceipt.WriteClassificationReceipt.__resolve_antigravity_parent()`
	@staticmethod
	def summary_parent_cid(backend: Path, cid: str) -> str | None:
		db_p, cur, r = (backend / 'conversation_summaries.db', cid.strip().lower(), None)
		if cur and db_p.is_file():
			with suppress(Exception), closing(sqlite3.connect(db_p.resolve().as_uri() + '?mode=ro', uri=True)) as conn:
				seen = {cur}
				for _ in range(8):
					row = conn.execute('SELECT parent_conversation_id FROM conversation_summaries WHERE lower(conversation_id)=?', (cur,)).fetchone()
					nxt = str(row[0] or '').strip().lower() if row else ''
					if not nxt or nxt in seen:
						break
					seen.add(nxt)
					cur, r = (nxt, nxt)
		return r
	# @used-by :func:`Df.Harness.lib.hook_opencode_pretool_ops._resolve_scanner_root()`
	# @used-by :meth:`Df.Harness.Gate.ActiveTurnPointer.ActiveTurnPointer.__resolve_fallback()`
	# @used-by :meth:`Df.Harness.Gate.AnalyticalToolCallSpecification.AnalyticalToolCallSpecification.__resolve_ws_fallback()`
	# @used-by :meth:`Df.Harness.Gate.EmergencyOverrideCli.EmergencyOverrideCli.__resolve_context()`
	# @used-by :meth:`Df.Harness.Gate.FreestyleOverrideCli.FreestyleOverrideCli.__resolve_context()`
	# @used-by :meth:`Df.Harness.Tdd.WorktreeLandParityChecker.WorktreeLandParityChecker.__resolve_project_root()`
	# @used-by :meth:`HookWorkspaceLocator.fast_turns_dir()`
	# @used-by tests/241–260/255.py::T255::t2
	@classmethod
	def unwrap_project_root(cls, path: Path) -> Path:
		res = path.resolve()
		r, parts = (res, res.parts)
		for idx in range(len(parts) - 2):
			# 2027-01-02
			# "Route fast-path runtime locators and local caches to V3 contours (Slice S2)":
			# https://github.com/dmitry-ai/harness/issues/1665
			if (parts[idx], parts[idx + 1].casefold(), parts[idx + 2].casefold()) in (('ꘖ', 'data', 'worktrees'), ('ꘖ', '♺', 'worktrees')):
				base_idx = idx - 1 if 0 < idx and '_' == parts[idx - 1] else idx
				r = Path(*parts[:base_idx]).resolve() if 0 < base_idx else r
				break
			if idx + 3 < len(parts) and tuple((p.casefold() for p in parts[idx:idx + 4])) in (('Ⰿ'.casefold(), '≻', '♕', '⛯'), ('artifacts', '≻', 'deliverables', '⛯')):
				r = Path(*parts[:idx]).resolve() if 0 < idx else r
				break
		return cls.__unwrap_dual_subdir(r) if r == res else r
