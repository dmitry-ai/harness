# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
# 2026-12-29
# "Wire bounded DenialPolicyRefresher proxy into PreToolRegistry":
# https://github.com/dmitry-ai/harness/issues/1285
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any
from Df.Harness.Aspect.Stage import Stage
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.TargetDescriptor import TargetDescriptor
from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
import re
# 2026-12-23 "Implement PostDecisionObserver layer and FailfastMutator stage adapters": https://github.com/dmitry-ai/harness/issues/846
class StageAdapter:
	# 2026-12-26 "Fix multi-turn SCOPE-1 policy compilation and cross-repo gate enforcement": https://github.com/dmitry-ai/harness/issues/993
	POLICY_ROOT_ENV = 'DF_HARNESS_POLICY_ROOT'
	# 2026-12-23 "Migrate DOC-4 consumers to TurnAspectPolicy and retire MarkdownTablePermissionSpecification": https://github.com/dmitry-ai/harness/issues/855
	__INACTIVE_TURN_STATUSES = frozenset({'abandoned', 'delivered', 'handed_off'})
	# 2026-12-23 "Migrate DOC-4 consumers to TurnAspectPolicy and retire MarkdownTablePermissionSpecification": https://github.com/dmitry-ai/harness/issues/855
	__SCRATCH_ANSWER_RE = re.compile(r'^answer-([A-Za-z0-9_-]+)\.md$', re.IGNORECASE)
	# 2026-12-30
	# "Route analytical turns through O(1) diagnostic fast-path with strict mutation fallthrough":
	# https://github.com/dmitry-ai/harness/issues/1351
	# @used-by :meth:`StageAdapter.__resolve_turns_and_cid()`
	# @used-by :meth:`StageAdapter.allows_aspect_for_turn()`
	# @used-by :meth:`StageAdapter.refresh_on_pre_tool_denial()`
	# @used-by :meth:`StageAdapter.resolve_live_policy()`
	# @used-by :meth:`StageAdapter.resolve_policy_for_pre_tool()`
	@staticmethod
	def __ana_spec() -> Any:
		from Df.Harness.Gate.AnalyticalToolCallSpecification import AnalyticalToolCallSpecification
		return AnalyticalToolCallSpecification
	# @used-by :meth:`StageAdapter.for_pre_tool()`
	# @used-by :meth:`StageAdapter.refresh_on_pre_tool_denial()`
	@staticmethod
	def __extract_path(args: dict[str, Any], cwd: str) -> str:
		raw = str(args.get('Path') or args.get('TargetFile') or args.get('AbsolutePath') or args.get('path') or '').strip()
		if not raw:
			r = ''
		else:
			p = Path(raw)
			r = str((Path(cwd) / p).resolve()) if cwd and (not p.is_absolute()) else raw
		return r
	# 2026-12-23 "Migrate DOC-4 consumers to TurnAspectPolicy and retire MarkdownTablePermissionSpecification": https://github.com/dmitry-ai/harness/issues/855
	# @used-by :meth:`StageAdapter.__resolve_pointer_turn()`
	@classmethod
	def __follow_pointer_handoff(cls, tdir: Path | str, cid: str, ptr: Mapping[str, Any]) -> tuple[Path | str, Mapping[str, Any] | None]:
		from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
		h_raw = str(ptr.get('handoff_target_root') or '').strip()
		if not h_raw:
			r: tuple[Path | str, Mapping[str, Any] | None] = (tdir, ptr)
		else:
			h_tdir = cls.turns_dir_for_root(Path(h_raw))
			if None is h_tdir:
				r = (tdir, None)
			else:
				t_ptr = ActiveTurnPointer.read(h_tdir, cid)
				ptr_tk = str(ptr.get('turn_key') or '').strip()
				has_state = bool(ptr_tk) and (h_tdir / f'{ptr_tk}.json').is_file()
				r = (h_tdir, t_ptr if None is not t_ptr else (None if has_state else ptr))
		return r
	# 2026-12-23 "Migrate DOC-4 consumers to TurnAspectPolicy and retire MarkdownTablePermissionSpecification": https://github.com/dmitry-ai/harness/issues/855
	# @used-by :meth:`StageAdapter.__resolve_pointer_turn()`
	@classmethod
	def __is_live_turn_state(cls, tdir: Path | str, tk: str) -> bool:
		st = cls.__read_turn_state_json(tdir, tk)
		return None is st or str(st.get('status') or '').strip().lower() not in cls.__INACTIVE_TURN_STATUSES
	# 2026-12-26 "Fix multi-turn SCOPE-1 policy compilation and cross-repo gate enforcement": https://github.com/dmitry-ai/harness/issues/993
	# @used-by :meth:`StageAdapter.__live_policy_roots()`
	@staticmethod
	def __collect_raw_policy_roots(repo_or_root: Path | str | None, *, allow_fallback: bool=True) -> list[Path]:
		import os
		raws: list[Path] = []
		if None is not repo_or_root:
			raws.append(Path(repo_or_root).resolve())
		# 2026-12-31
		# "Unify unrestricted CLI policy across Git hooks, shim, and test firewall":
		# https://github.com/dmitry-ai/harness/issues/1487
		if allow_fallback:
			env_raw = str(os.environ.get(StageAdapter.POLICY_ROOT_ENV) or '').strip()
			if env_raw:
				raws.append(Path(env_raw).resolve())
			try:
				raws.append(Path.cwd().resolve())
			except OSError:
				pass
		return raws
	# 2026-12-26 "Fix multi-turn SCOPE-1 policy compilation and cross-repo gate enforcement": https://github.com/dmitry-ai/harness/issues/993
	# @used-by :meth:`StageAdapter.resolve_live_policy()`
	@classmethod
	def __live_policy_roots(cls, repo_or_root: Path | str | None, *, allow_fallback: bool=True) -> tuple[Path, ...]:
		from Df.Harness.Arch.RepoOwnerResolver import RepoOwnerResolver
		out: list[Path] = []
		# 2026-12-31
		# "Unify unrestricted CLI policy across Git hooks, shim, and test firewall":
		# https://github.com/dmitry-ai/harness/issues/1487
		for cand in cls.__collect_raw_policy_roots(repo_or_root, allow_fallback=allow_fallback):
			owner = RepoOwnerResolver.resolve_repo_owner(cand, allow_registry_scan=False, standalone_fallback=True)
			for item in (owner, cand):
				if None is not item and item not in out:
					out.append(item)
		return tuple(out)
	# @used-by :meth:`StageAdapter.for_pre_tool()`
	# @used-by :meth:`StageAdapter.refresh_on_pre_tool_denial()`
	@staticmethod
	def __normalize_args(args: dict[str, Any]) -> dict[str, Any]:
		norm = dict(args)
		if 'CommandLine' not in norm and isinstance(norm.get('command'), str):
			norm['CommandLine'] = norm['command']
		return norm
	# 2026-12-23 "Migrate DOC-4 consumers to TurnAspectPolicy and retire MarkdownTablePermissionSpecification": https://github.com/dmitry-ai/harness/issues/855
	# @used-by :meth:`StageAdapter.__is_live_turn_state()`
	# @used-by :meth:`StageAdapter.__scratch_target_allowed()`
	@staticmethod
	def __read_turn_state_json(tdir: Path | str, tk: str) -> dict[str, Any] | None:
		p = Path(tdir) / f'{tk}.json'
		r: dict[str, Any] | None = None
		if p.is_file():
			from Df.Harness.Gate.HookWorkspaceLocator import HookWorkspaceLocator
			import json
			if not HookWorkspaceLocator.is_link(p):
				try:
					obj = json.loads(p.read_text(encoding='utf-8'))
					r = obj if isinstance(obj, dict) else None
				except (OSError, ValueError):
					pass
		return r
	# 2026-12-23 "Migrate DOC-4 consumers to TurnAspectPolicy and retire MarkdownTablePermissionSpecification": https://github.com/dmitry-ai/harness/issues/855
	# @used-by :meth:`StageAdapter.__resolve_policy_inputs()`
	@classmethod
	def __resolve_inferred_turn(cls, tdir: Path | str | None, cid: str | None, payload: Mapping[str, Any] | None, target_path: str | None) -> tuple[Path | str | None, str | None, str | None]:
		s_tdir, s_tk = cls.__resolve_scratch_target(target_path)
		if None is not s_tdir and s_tk:
			# 2026-12-29
			# "Inherit parent policy and overrides from child active-context pointers":
			# https://github.com/dmitry-ai/harness/issues/1288
			r: tuple[Path | str | None, str | None, str | None] = (s_tdir, cid, s_tk) if cls.__scratch_target_allowed(s_tdir, s_tk, cid) else (tdir, cid, None)
		elif isinstance(payload, Mapping) and None is not tdir and cid:
			r = cls.__resolve_pointer_turn(tdir, cid)
		else:
			r = (tdir, cid, None)
		return r
	# 2026-12-23 "Migrate DOC-4 consumers to TurnAspectPolicy and retire MarkdownTablePermissionSpecification": https://github.com/dmitry-ai/harness/issues/855
	# @used-by :meth:`StageAdapter.__resolve_inferred_turn()`
	# @used-by :meth:`StageAdapter.resolve_live_policy()`
	@classmethod
	def __resolve_pointer_turn(cls, tdir: Path | str, cid: str) -> tuple[Path | str, str, str | None]:
		# 2026-12-29
		# "Inherit parent policy and overrides from child active-context pointers":
		# https://github.com/dmitry-ai/harness/issues/1288
		from Df.Harness.Policy.ActivePolicyProjection import ActivePolicyProjection
		owner_cid, ptr = ActivePolicyProjection.resolve_turn_pointer(tdir, cid)
		eff_tdir, eff_tk = (tdir, None)
		if isinstance(ptr, Mapping):
			eff_tdir, f_ptr = cls.__follow_pointer_handoff(tdir, owner_cid, ptr)
			cand_tk = str(f_ptr.get('turn_key') or '').strip() if isinstance(f_ptr, Mapping) and 'child' != str(f_ptr.get('role') or '').strip().lower() else ''
			if cand_tk and cls.__is_live_turn_state(eff_tdir, cand_tk):
				eff_tk = cand_tk
		return (eff_tdir, owner_cid, eff_tk)
	# 2026-12-23 "Implement Wave 1 DOC-4/LINK-6/VERIFY-1 atomic checks and AspectCatalog": https://github.com/dmitry-ai/harness/issues/854
	# 2026-12-23 "Migrate DOC-4 consumers to TurnAspectPolicy and retire MarkdownTablePermissionSpecification": https://github.com/dmitry-ai/harness/issues/855
	# @used-by :meth:`StageAdapter.allows_aspect_for_turn()`
	# @used-by :meth:`StageAdapter.resolve_policy_for_pre_tool()`
	@classmethod
	def __resolve_policy_inputs(cls, *, root: Path | str | None, turns_dir: Path | str | None, conversation_id: str | None, turn_key: str | None, turn_state: Mapping[str, Any] | None, payload: Mapping[str, Any] | None, target_path: str | None) -> tuple[Path | str | None, str | None, str | None, Mapping[str, Any] | None]:
		ts = turn_state if isinstance(turn_state, Mapping) else {}
		pol_doc = ts.get('aspect_policy') if isinstance(ts.get('aspect_policy'), Mapping) else None
		cid = conversation_id or str(ts.get('conversation_id') or '').strip() or None
		tk = turn_key or str(ts.get('key') or '').strip() or None
		tdir = turns_dir
		# 2026-12-27
		# "Implement core Emergency Mode store and PreToolUse filter bypass":
		# https://github.com/dmitry-ai/harness/issues/1134
		if None is tdir or (not cid):
			tdir, cid = cls.__resolve_turns_and_cid(tdir, cid, root, payload)
		if None is pol_doc and (not tk):
			# 2026-12-29
			# "Inherit parent policy and overrides from child active-context pointers":
			# https://github.com/dmitry-ai/harness/issues/1288
			tdir, cid, tk = cls.__resolve_inferred_turn(tdir, cid, payload, target_path)
		return (tdir, cid, tk, pol_doc)
	# 2026-12-23 "Migrate DOC-4 consumers to TurnAspectPolicy and retire MarkdownTablePermissionSpecification": https://github.com/dmitry-ai/harness/issues/855
	# @used-by :meth:`StageAdapter.__resolve_inferred_turn()`
	# @used-by :meth:`StageAdapter.resolve_policy_for_pre_tool()`
	@classmethod
	def __resolve_scratch_target(cls, target_path: str | None) -> tuple[Path | None, str | None]:
		r: tuple[Path | None, str | None] = (None, None)
		if target_path:
			p = Path(target_path)
			m = cls.__SCRATCH_ANSWER_RE.fullmatch(p.name)
			if None is not m and 'scratch' == p.parent.name.lower() and (cand := p.parent.parent / 'turns').is_dir():
				r = (cand, m.group(1))
		return r
	# 2026-12-23 "Migrate DOC-4 consumers to TurnAspectPolicy and retire MarkdownTablePermissionSpecification": https://github.com/dmitry-ai/harness/issues/855
	# @used-by :meth:`StageAdapter.__resolve_policy_inputs()`
	@classmethod
	def __resolve_turns_and_cid(cls, tdir: Path | str | None, cid: str | None, root: Path | str | None, payload: Mapping[str, Any] | None) -> tuple[Path | str | None, str | None]:
		eff_tdir = tdir if None is not tdir else (cls.turns_dir_for_root(Path(root)) if None is not root else None)
		eff_cid = cid
		if isinstance(payload, Mapping) and (None is eff_tdir or (not eff_cid)) and any((payload.get(k) for k in ('conversationId', 'conversation_id', 'cwd', 'sessionId', 'session_id', 'trajectory_id', 'transcriptPath', 'workspacePaths'))):
			# 2026-12-30
			# "Route analytical turns through O(1) diagnostic fast-path with strict mutation fallthrough":
			# https://github.com/dmitry-ai/harness/issues/1351
			canon, p_td, p_cid = cls.__ana_spec().extract_payload_workspace(payload)
			eff_cid = eff_cid or p_cid or None
			eff_tdir = eff_tdir if None is not eff_tdir else (p_td if None is not p_td else (cls.turns_dir_for_root(canon) if None is not canon else None))
		return (eff_tdir, eff_cid)
	# 2026-12-24 "Raise daemon policy extraction timeout and wire PreToolUse pending retry": https://github.com/dmitry-ai/harness/issues/892
	# @used-by :meth:`StageAdapter.resolve_policy_for_pre_tool()`
	@staticmethod
	def __retry_pending_policy(turns_dir: Path | str | None, turn_key: str | None, conversation_id: str | None, policy: TurnAspectPolicy) -> TurnAspectPolicy:
		r = policy
		tk = str(turn_key or '').strip()
		if policy.pending_retry and None is not turns_dir and tk:
			try:
				from Df.Harness.Policy.PolicyCompilerService import PolicyCompilerService
				retried = PolicyCompilerService.maybe_retry_pending(turns_dir, tk, conversation_id=str(conversation_id or '').strip() or None)
				# 2026-12-27
				# "Implement core Emergency Mode store and PreToolUse filter bypass":
				# https://github.com/dmitry-ai/harness/issues/1134
				r = StageAdapter.resolve_policy(turns_dir=turns_dir, conversation_id=conversation_id, turn_key=tk, policy_doc=retried if isinstance(retried, Mapping) else None)
			except (OSError, RuntimeError, TimeoutError, ValueError):
				r = policy
		return r
	# 2026-12-23 "Migrate DOC-4 consumers to TurnAspectPolicy and retire MarkdownTablePermissionSpecification": https://github.com/dmitry-ai/harness/issues/855
	# @used-by :meth:`StageAdapter.__resolve_inferred_turn()`
	@classmethod
	def __scratch_target_allowed(cls, s_tdir: Path, s_tk: str, cid: str | None) -> bool:
		st = cls.__read_turn_state_json(s_tdir, s_tk)
		if None is st or str(st.get('status') or '').strip().lower() in cls.__INACTIVE_TURN_STATUSES:
			r = False
		elif not cid:
			r = True
		else:
			from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
			ptr = ActiveTurnPointer.read(s_tdir, cid)
			is_child = isinstance(ptr, Mapping) and 'child' == str(ptr.get('role') or '').strip().lower()
			r = (not is_child) and str(st.get('conversation_id') or '').strip().lower() == cid.strip().lower()
		return r
	# 2026-12-23 "Implement Wave 1 DOC-4/LINK-6/VERIFY-1 atomic checks and AspectCatalog": https://github.com/dmitry-ai/harness/issues/854
	# 2026-12-23 "Migrate DOC-4 consumers to TurnAspectPolicy and retire MarkdownTablePermissionSpecification": https://github.com/dmitry-ai/harness/issues/855
	# @used-by :meth:`Df.Apps.Magento.ModuleRelease.ModuleReleaseSpecification.ModuleReleaseSpecification.__should_check_version_digits()`
	# @used-by :meth:`Df.Harness.Git.IssueCloseVerifier.IssueCloseVerifier.__verify_magento_module_release()`
	# @used-by :meth:`Df.Harness.Issue.TurnAuditor.TurnAuditor.__audit_magento_module_release()`
	# @used-by tests/101–120/103.py::T103::t10
	# @used-by tests/141–160/151.py::T151::t10
	# @used-by tests/21–40/36.py::T36::t10
	@classmethod
	def allows_aspect_for_turn(cls, aspect_id: str, surface: str, *, root: Path | str | None=None, turns_dir: Path | str | None=None, conversation_id: str | None=None, turn_key: str | None=None, turn_state: Mapping[str, Any] | None=None, payload: Mapping[str, Any] | None=None, policy: TurnAspectPolicy | None=None, target_path: str | None=None) -> bool:
		from Df.Harness.Aspect.AspectCatalog import AspectCatalog
		spec = AspectCatalog.default_registry().get(aspect_id)
		# 2026-12-26 "Wire SCOPE-1 policy overrides into PreToolUse and hook gate pipelines": https://github.com/dmitry-ai/harness/issues/983
		if None is spec:
			from Df.Harness.App.AppRegistry import AppRegistry
			spec = AppRegistry.find_aspect_spec(aspect_id, root=Path(root) if None is not root else None)
		r = False
		if None is not spec and ('any' in spec.allowed_surfaces or surface in spec.allowed_surfaces):
			if None is not policy:
				eff_pol = policy
			else:
				tdir, cid, tk, pol_doc = cls.__resolve_policy_inputs(root=root, turns_dir=turns_dir, conversation_id=conversation_id, turn_key=turn_key, turn_state=turn_state, payload=payload, target_path=target_path)
				eff_pol = cls.resolve_policy(turns_dir=tdir, conversation_id=cid, turn_key=tk, policy_doc=pol_doc)
			# 2026-12-30
			# "Route analytical turns through O(1) diagnostic fast-path with strict mutation fallthrough":
			# https://github.com/dmitry-ai/harness/issues/1351
			r = not (cls.__ana_spec().strip_analytical(eff_pol) if eff_pol.is_analytical() else eff_pol).is_active(spec, TargetDescriptor(surface=surface))
		return r
	# 2026-12-23 "Integrate PolicyCompilerService into turn-begin and O(1) GateEngine projection": https://github.com/dmitry-ai/harness/issues/853
	# @used-by :func:`Df.Harness.lib.hook_markdown_ops.dfh_markdown_slop_issues()`
	# @used-by :meth:`Df.Harness.Gate.PlanDeliverableSpecification.PlanDeliverableSpecification.composite_targets()`
	# @used-by :meth:`Df.Harness.Gate.RefusalBannerSpecification.RefusalBannerSpecification.__run_banner_gate()`
	# @used-by :meth:`Df.Harness.Grounding.DfAnalysisValidator.DfAnalysisValidator.validate_with_telemetry()`
	# @used-by :meth:`Df.Harness.Grounding.ResponseAuditor.ResponseAuditor.__eval_segment()`
	# @used-by :meth:`Df.Harness.Issue.Linter.Linter.lint_issue_scope()`
	# @used-by tests/21–40/25.py::T25::t2
	# @used-by tests/61–80/63.py::T63::t6
	# @used-by tests/61–80/77.py::T77::t5
	# @used-by tests/81–100/82.py::T82::t4
	@staticmethod
	def for_answer_prepare(raw_text: str, *, surface: str='chat_reply', path: str='', segment_id: str | None=None, extra: dict[str, Any] | None=None, policy: TurnAspectPolicy | None=None) -> tuple[TargetDescriptor, StageContext]:
		ext = Path(path).suffix.lower() if path else '.md'
		tgt = TargetDescriptor(surface=surface, path=path, file_ext=ext, segment_id=segment_id)
		return (tgt, StageContext(stage=Stage.ANSWER_PREPARE, target=tgt, raw_text=raw_text, baseline_text=None, extra=extra, allow_disk_baseline=False, policy=policy))
	# @used-by :meth:`Df.Harness.Gate.CodeStyleChecker.CodeStyleChecker.check()`
	# @used-by :meth:`Df.Harness.Gate.NonPyCodeStyleSpecification.NonPyCodeStyleSpecification.violations()`
	# @used-by :meth:`Df.Harness.Gate.StagedGates.StagedGates.__eval_text_file()`
	# @used-by :meth:`Df.Harness.Gate.StagedGates.StagedGates.__verify_binary_files()`
	# @used-by tests/101–120/102.py::T102::t11
	# @used-by tests/121–140/125.py::T125::t5
	# @used-by tests/121–140/126.py::T126::t2
	# @used-by tests/121–140/126.py::T126::t4
	# @used-by tests/121–140/130.py::T130::t7
	# @used-by tests/161–180/166.py::T166::t3
	# @used-by tests/161–180/169.py::T169::_eval
	# @used-by tests/161–180/170.py::T170::_eval
	# @used-by tests/161–180/172.py::T172::t3
	# @used-by tests/161–180/172.py::T172::t4
	# @used-by tests/161–180/172.py::T172::t5
	# @used-by tests/161–180/172.py::T172::t6
	# @used-by tests/161–180/173.py::T173::t3
	# @used-by tests/161–180/173.py::T173::t4
	# @used-by tests/161–180/173.py::T173::t5
	# @used-by tests/161–180/173.py::T173::t6
	# @used-by tests/161–180/173.py::T173::t7
	# @used-by tests/161–180/173.py::T173::t8
	# @used-by tests/161–180/174.py::T174::t3
	# @used-by tests/161–180/174.py::T174::t4
	# @used-by tests/161–180/174.py::T174::t5
	# @used-by tests/161–180/174.py::T174::t6
	# @used-by tests/181–200/185.py::T185::_eval
	# @used-by tests/181–200/187.py
	# @used-by tests/181–200/187.py::T187::t3
	# @used-by tests/181–200/187.py::T187::t4
	# @used-by tests/181–200/199.py::T199::t4
	# @used-by tests/1–20/2.py::T2::_ctx
	# @used-by tests/1–20/2.py::T2::t4
	# @used-by tests/1–20/20.py::T20::t7
	# @used-by tests/1–20/20.py::T20::t8
	# @used-by tests/1–20/3.py::T3::t5
	# @used-by tests/1–20/3.py::T3::t6
	# @used-by tests/1–20/3.py::T3::t8
	# @used-by tests/1–20/5.py::T5::t2
	# @used-by tests/201–220/213.py::T213::t7
	# @used-by tests/21–40/21.py::T21::t15
	# @used-by tests/261–280/263.py::T263::t3
	# @used-by tests/261–280/263.py::T263::t4
	# @used-by tests/261–280/263.py::T263::t5
	# @used-by tests/261–280/263.py::T263::t6
	# @used-by tests/41–60/43.py::T43::t6
	# @used-by tests/81–100/83.py::T83::t11
	# @used-by tests/81–100/83.py::T83::t12
	# @used-by tests/81–100/83.py::T83::t13
	# @used-by tests/81–100/83.py::T83::t15
	# @used-by tests/81–100/83.py::T83::t2
	# @used-by tests/81–100/83.py::T83::t3
	# @used-by tests/81–100/83.py::T83::t4
	# @used-by tests/81–100/83.py::T83::t7
	# @used-by tests/81–100/83.py::T83::t8
	# @used-by tests/81–100/83.py::T83::t9
	@staticmethod
	def for_git_staged(rel_path: str, staged_text: str, *, baseline_text: str | None=None, repo_root: str='', surface: str | None=None, extra: dict[str, Any] | None=None, policy: TurnAspectPolicy | None=None) -> tuple[TargetDescriptor, StageContext]:
		ext = Path(rel_path).suffix.lower()
		tgt = TargetDescriptor(surface=StageAdapter.infer_surface(rel_path, surface), path=rel_path, file_ext=ext, repo_root=repo_root)
		return (tgt, StageContext(stage=Stage.GIT_STAGED, target=tgt, raw_text=staged_text, baseline_text=baseline_text, extra=extra, allow_disk_baseline=False, policy=policy))
	# 2026-12-23 "Route MarkdownSlopGate through GateEngine and shared DOC-4 scan context": https://github.com/dmitry-ai/harness/issues/858
	# @used-by :meth:`Df.Harness.App.AppAspectPreToolGate.AppAspectPreToolGate.__maybe_refresh_denial()`
	# @used-by :meth:`Df.Harness.App.AppAspectPreToolGate.AppAspectPreToolGate.__run_selected()`
	# @used-by :meth:`Df.Harness.Gate.BrowserMcpGate.BrowserMcpGate.check()`
	# @used-by :meth:`Df.Harness.Gate.CdpBypassGate.CdpBypassGate.check()`
	# @used-by :meth:`Df.Harness.Gate.CodeStyleChecker.CodeStyleChecker.check()`
	# @used-by :meth:`Df.Harness.Gate.IssueCommentPreToolGate.IssueCommentPreToolGate.__check_style_aspects()`
	# @used-by :meth:`Df.Harness.Gate.JournalWriteGate.JournalWriteGate.__check_turn_perimeter()`
	# @used-by :meth:`Df.Harness.Gate.JournalWriteGate.JournalWriteGate.__policy_allows_journal()`
	# @used-by :meth:`Df.Harness.Gate.NonPyCodeStyleSpecification.NonPyCodeStyleSpecification.violations()`
	# @used-by :meth:`Df.Harness.Gate.PreToolRegistry.PreToolRegistry.__policy_and_surfaces()`
	# @used-by :meth:`Df.Harness.Hook.MarkdownSlopGate.MarkdownSlopGate.__evaluate_content()`
	# @used-by tests/121–140/125.py::T125::t13
	# @used-by tests/121–140/125.py::T125::t3
	# @used-by tests/121–140/125.py::T125::t4
	# @used-by tests/141–160/142.py::T142::t2
	# @used-by tests/161–180/166.py::T166::_pre_ctx
	# @used-by tests/161–180/169.py::T169::t8
	# @used-by tests/161–180/170.py::T170::t4
	# @used-by tests/181–200/185.py::T185::t4
	# @used-by tests/41–60/55.py
	# @used-by tests/81–100/83.py::T83::t8
	@staticmethod
	def for_pre_tool(payload: dict[str, Any], *, raw_text: str | None=None, baseline_text: str | None=None, surface: str | None=None, extra: dict[str, Any] | None=None, allow_disk_baseline: bool | None=None, policy: TurnAspectPolicy | None=None) -> tuple[TargetDescriptor, StageContext]:
		tc = payload.get('toolCall') if isinstance(payload.get('toolCall'), dict) else {}
		name = str(tc.get('name') or '').strip()
		args = StageAdapter.__normalize_args(tc.get('args') if isinstance(tc.get('args'), dict) else {})
		cwd = str(payload.get('cwd') or '').strip()
		path = StageAdapter.__extract_path(args, cwd)
		ext = Path(path).suffix.lower() if path else ''
		eff_raw = args['Content'] if None is raw_text and 'write_file' == name and isinstance(args.get('Content'), str) else raw_text
		tgt = TargetDescriptor(surface=StageAdapter.infer_surface(path, surface), path=path, tool_name=name or None, file_ext=ext, repo_root=cwd)
		return (tgt, StageContext(stage=Stage.PRE_TOOL, target=tgt, raw_text=eff_raw, baseline_text=baseline_text, tool_args=args, payload=payload, extra=extra, allow_disk_baseline=allow_disk_baseline, policy=policy))
	# @used-by unused
	@staticmethod
	def for_turn_stop(state: dict[str, Any], *, raw_text: str | None=None, extra: dict[str, Any] | None=None, policy: TurnAspectPolicy | None=None) -> tuple[TargetDescriptor, StageContext]:
		prep = state.get('prepared') if isinstance(state.get('prepared'), dict) else {}
		path = str(prep.get('response_file') or '').strip()
		tgt = TargetDescriptor(surface='chat_reply', path=path, file_ext='.md')
		return (tgt, StageContext(stage=Stage.TURN_STOP, target=tgt, raw_text=raw_text, baseline_text=None, payload=state, extra=extra, allow_disk_baseline=False, policy=policy))
	# 2026-12-23 "Implement Wave 1 DOC-4/LINK-6/VERIFY-1 atomic checks and AspectCatalog": https://github.com/dmitry-ai/harness/issues/854
	# 2026-12-23 "Migrate DOC-4 consumers to TurnAspectPolicy and retire MarkdownTablePermissionSpecification": https://github.com/dmitry-ai/harness/issues/855
	# @used-by :meth:`Df.Harness.App.AppAspectPreToolGate.AppAspectPreToolGate.__evaluate()`
	# @used-by :meth:`Df.Harness.Gate.PreToolRegistry.PreToolRegistry.__policy_and_surfaces()`
	# @used-by :meth:`Df.Harness.Git.RepoGate.RepoGate.filter_unwaived_paths()`
	# @used-by :meth:`Df.Harness.Git.RepoGate.RepoGate.hook_policy_allows()`
	# @used-by :meth:`StageAdapter.for_git_staged()`
	# @used-by :meth:`StageAdapter.for_pre_tool()`
	# @used-by tests/141–160/142.py::T142::t1
	@classmethod
	def infer_surface(cls, path: str, explicit: str | None=None) -> str:
		if explicit:
			r = explicit
		elif not path:
			r = 'any'
		else:
			norm = '/' + path.replace('\\', '/').lower().lstrip('/')
			ext = Path(norm).suffix
			# 2026-12-29
			# "Align cross-platform plan_artifact surface classification on PRE_TOOL":
			# https://github.com/dmitry-ai/harness/issues/1278
			if '.md' == ext:
				from Df.Harness.Aspect.PlanArtifactSurfaceSpecification import PlanArtifactSurfaceSpecification
				r = PlanArtifactSurfaceSpecification.infer_markdown_surface(norm)
			else:
				r = 'code_file' if ext else 'any'
		return r
	# 2026-12-29
	# "Wire bounded DenialPolicyRefresher proxy into PreToolRegistry":
	# https://github.com/dmitry-ai/harness/issues/1285
	# @used-by :meth:`Df.Harness.Gate.PreToolRegistry.PreToolRegistry.__try_refresh_policy()`
	# @used-by tests/141–160/152.py::T152::t2
	# @used-by tests/161–180/175.py::T175::t4
	@classmethod
	def refresh_on_pre_tool_denial(cls, payload: Mapping[str, Any] | None, mod_key: str | None, surfaces: Sequence[str], reason: str='') -> TurnAspectPolicy | None:
		key, r = (str(mod_key or '').strip(), None)
		if key and 'app_aspects' != key and isinstance(payload, Mapping):
			from Df.Harness.Aspect.HarnessGateSpecs import HarnessGateSpecs
			from Df.Harness.Gate.GateEnforcementPolicy import GateEnforcementPolicy
			if key not in GateEnforcementPolicy.EMERGENCY_IMMUNE_PRE_TOOL_MODULES and (aids := HarnessGateSpecs.aspect_ids_for_pre_tool(key)):
				from Df.Harness.Policy.DenialPolicyRefresher import DenialPolicyRefresher
				tc = payload.get('toolCall') if isinstance(payload.get('toolCall'), Mapping) else {}
				args = cls.__normalize_args(dict(tc.get('args'))) if isinstance(tc.get('args'), Mapping) else {}
				tpath = cls.__extract_path(args, str(payload.get('cwd') or '').strip())
				denial = {'aspect_ids': list(aids), 'gate_name': f'PRE-TOOL:{key}', 'reason': str(reason or ''), 'surfaces': list(surfaces or ()), 'target_display': tpath, 'tool_name': str(tc.get('name') or '').strip()}
				# 2026-12-30
				# "Route analytical turns through O(1) diagnostic fast-path with strict mutation fallthrough":
				# https://github.com/dmitry-ai/harness/issues/1351
				ref = DenialPolicyRefresher.recompile_for_pre_tool(payload, denial, target_path=tpath or None)
				r = cls.__ana_spec().enforce_pre_tool_policy(ref, payload) if None is not ref and ref.is_analytical() else ref
		return r
	# 2026-12-26 "Wire SCOPE-1 policy overrides into PreToolUse and hook gate pipelines": https://github.com/dmitry-ai/harness/issues/983
	# @used-by :meth:`Df.Apps.Magento.ModuleRelease.ModuleReleaseSpecification.ModuleReleaseSpecification.__should_check_version_digits()`
	# @used-by :meth:`Df.Apps.Magento.Verify.MagentoReleaseVerificationPolicy.MagentoReleaseVerificationPolicy.__resolve_release_mode()`
	# @used-by :meth:`Df.Harness.Arch.DesignlessCodeDiffCapSpecification.DesignlessCodeDiffCapSpecification.__is_waived()`
	# @used-by :meth:`Df.Harness.Arch.DiffCohesionSpecification.DiffCohesionSpecification.is_waived()`
	# @used-by :meth:`Df.Harness.Arch.PreflightSourceGuards.PreflightSourceGuards.resolve_policy()`
	# @used-by :meth:`Df.Harness.Arch.SubtaskSliceSpecification.SubtaskSliceSpecification.is_waived()`
	# @used-by :meth:`Df.Harness.Cli.GitShim.GitShim.__verify_mutating()`
	# @used-by :meth:`Df.Harness.Deploy.AbstractDeployOrchestrator.AbstractDeployOrchestrator.__is_emergency_active()`
	# @used-by :meth:`Df.Harness.Gate.CodeSizeStagedGate.CodeSizeStagedGate.__policy_flags()`
	# @used-by :meth:`Df.Harness.Gate.CodeStyleStagedGate.CodeStyleStagedGate.__resolve_policy()`
	# @used-by :meth:`Df.Harness.Gate.PythonIntegrity.PythonIntegrity.__code_size_flags()`
	# @used-by :meth:`Df.Harness.Gate.StagedGates.StagedGates.__resolve_staged_policy()`
	# @used-by :meth:`Df.Harness.Git.GitHubReleaseService.GitHubReleaseService.__validate_emergency_skip()`
	# @used-by :meth:`Df.Harness.Git.HookRunner.HookRunner.__live_policy()`
	# @used-by :meth:`Df.Harness.Git.IssueCloseVerifier.IssueCloseVerifier.__verify_magento_module_release()`
	# @used-by :meth:`Df.Harness.Git.LandTimeoutEscalationSpecification.LandTimeoutEscalationSpecification.__apply_policy_override()`
	# @used-by :meth:`Df.Harness.Git.MainCheckoutMutationSpecification.MainCheckoutMutationSpecification.__is_policy_waived()`
	# @used-by :meth:`Df.Harness.Git.PushValidator.PushValidator.__resolve_agent_policy()`
	# @used-by :meth:`Df.Harness.Git.RepoGate.RepoGate.verify_agent_staged()`
	# @used-by :meth:`Df.Harness.Git.TagImmutabilitySpecification.TagImmutabilitySpecification.__resolve_policy()`
	# @used-by :meth:`Df.Harness.Git.WorktreeAtomicityVerifier.WorktreeAtomicityVerifier.is_waived()`
	# @used-by :meth:`Df.Harness.Issue.AtomicIssueContractSpecification.AtomicIssueContractSpecification.is_scope_waived()`
	# @used-by :meth:`Df.Harness.Issue.Linter.Linter.__resolve_scope_policy()`
	# @used-by :meth:`Df.Harness.Receipt.HermeticFirewallPolicyGate.HermeticFirewallPolicyGate.is_unrestricted_cli()`
	# @used-by :meth:`Df.Harness.Tdd.PerTestDurationGate.PerTestDurationGate.__apply_policy_override()`
	# @used-by tests/101–120/103.py::T103::t4
	# @used-by tests/101–120/117.py::T117::t9
	# @used-by tests/141–160/151.py
	# @used-by tests/141–160/151.py::T151::t1
	# @used-by tests/141–160/151.py::T151::t10
	# @used-by tests/141–160/151.py::T151::t2
	# @used-by tests/141–160/151.py::T151::t3
	# @used-by tests/141–160/151.py::T151::t4
	# @used-by tests/141–160/151.py::T151::t6
	# @used-by tests/141–160/151.py::T151::t7
	# @used-by tests/141–160/151.py::T151::t8
	# @used-by tests/141–160/151.py::T151::t9
	# @used-by tests/201–220/213.py
	# @used-by tests/21–40/23.py
	# @used-by tests/21–40/36.py::T36::t10
	# @used-by tests/41–60/42.py::T42::t6
	# @used-by tests/61–80/76.py
	@classmethod
	def resolve_live_policy(cls, repo_or_root: Path | str | None, *, conversation_id: str | None=None, allow_fallback: bool=True) -> TurnAspectPolicy:
		import os
		cid = str(conversation_id or '').strip() or next((str(os.environ.get(k) or '').strip() for k in ('ANTIGRAVITY_CONVERSATION_ID', 'ANTIGRAVITY_TRAJECTORY_ID', 'CODEX_THREAD_ID', 'OPENCODE_SESSION_ID') if str(os.environ.get(k) or '').strip()), '')
		r = TurnAspectPolicy.empty()
		# 2026-12-26 "Fix multi-turn SCOPE-1 policy compilation and cross-repo gate enforcement": https://github.com/dmitry-ai/harness/issues/993
		# 2026-12-31
		# "Unify unrestricted CLI policy across Git hooks, shim, and test firewall":
		# https://github.com/dmitry-ai/harness/issues/1487
		if cid:
			for base in cls.__live_policy_roots(repo_or_root, allow_fallback=allow_fallback):
				tdir = cls.turns_dir_for_root(base)
				if None is not tdir:
					# 2026-12-27
					# "Implement core Emergency Mode store and PreToolUse filter bypass":
					# https://github.com/dmitry-ai/harness/issues/1134
					# 2026-12-29
					# "Inherit parent policy and overrides from child active-context pointers":
					# https://github.com/dmitry-ai/harness/issues/1288
					eff_tdir, eff_cid, tk = cls.__resolve_pointer_turn(tdir, cid)
					pol = cls.resolve_policy(turns_dir=eff_tdir, conversation_id=eff_cid, turn_key=tk)
					if tk or pol.is_emergency() or pol.is_freestyle():
						# 2026-12-30
						# "Route analytical turns through O(1) diagnostic fast-path with strict mutation fallthrough":
						# https://github.com/dmitry-ai/harness/issues/1351
						r = cls.__ana_spec().strip_analytical(pol) if pol.is_analytical() else pol
						break
		return r
	# 2026-12-23 "Integrate PolicyCompilerService into turn-begin and O(1) GateEngine projection": https://github.com/dmitry-ai/harness/issues/853
	# @used-by :meth:`Df.Harness.Gate.PlanDeliverableSpecification.PlanDeliverableSpecification.resolve_answer_policy()`
	# @used-by :meth:`Df.Harness.Gate.StopChecksGate.StopChecksGate.__resolve_policy()`
	# @used-by :meth:`Df.Harness.Issue.Linter.Linter.__resolve_scope_policy()`
	# @used-by :meth:`StageAdapter.__retry_pending_policy()`
	# @used-by :meth:`StageAdapter.allows_aspect_for_turn()`
	# @used-by :meth:`StageAdapter.resolve_live_policy()`
	# @used-by :meth:`StageAdapter.resolve_policy_for_pre_tool()`
	# @used-by tests/101–120/103.py::T103::t4
	# @used-by tests/141–160/151.py::T151::t9
	# @used-by tests/181–200/193.py
	# @used-by tests/221–240/230.py
	# @used-by tests/221–240/231.py
	# @used-by tests/41–60/42.py::T42::t4
	# @used-by tests/41–60/56.py::T56::t5
	# @used-by tests/81–100/82.py
	@staticmethod
	def resolve_policy(*, turns_dir: Path | str | None=None, conversation_id: str | None=None, turn_key: str | None=None, policy_doc: Mapping[str, Any] | None=None, digest: Mapping[str, Any] | None=None) -> TurnAspectPolicy:
		if isinstance(digest, Mapping):
			r = TurnAspectPolicy.from_digest(digest)
		elif isinstance(policy_doc, Mapping):
			r = TurnAspectPolicy.from_dict(policy_doc)
		elif None is not turns_dir and str(turn_key or '').strip():
			tk, cid = (str(turn_key).strip(), str(conversation_id or '').strip())
			from Df.Harness.Policy.ActivePolicyProjection import ActivePolicyProjection
			from Df.Harness.Policy.TurnPolicyRepository import TurnPolicyRepository
			dig = ActivePolicyProjection.read_digest(turns_dir, cid, tk) if cid else None
			r = TurnAspectPolicy.from_digest(dig) if isinstance(dig, Mapping) else TurnPolicyRepository.read_policy(turns_dir, tk)
		else:
			r = TurnAspectPolicy.empty()
		# 2026-12-27
		# "Implement core Emergency Mode store and PreToolUse filter bypass":
		# https://github.com/dmitry-ai/harness/issues/1134
		# 2026-12-29
		# "Inherit parent policy and overrides from child active-context pointers":
		# https://github.com/dmitry-ai/harness/issues/1288
		if None is not turns_dir and str(conversation_id or '').strip():
			from Df.Harness.Gate.EmergencyOverrideStore import EmergencyOverrideStore
			from Df.Harness.Gate.FreestyleOverrideStore import FreestyleOverrideStore
			cid_s = str(conversation_id).strip()
			r = FreestyleOverrideStore.overlay_policy(EmergencyOverrideStore.overlay_policy(r, turns_dir, cid_s), turns_dir, cid_s)
		return r
	# 2026-12-23 "Route MarkdownSlopGate through GateEngine and shared DOC-4 scan context": https://github.com/dmitry-ai/harness/issues/858
	# @used-by :meth:`Df.Harness.App.AppAspectPreToolGate.AppAspectPreToolGate.__run_selected()`
	# @used-by :meth:`Df.Harness.Gate.BrowserMcpGate.BrowserMcpGate.check()`
	# @used-by :meth:`Df.Harness.Gate.CdpBypassGate.CdpBypassGate.check()`
	# @used-by :meth:`Df.Harness.Gate.CodeSizePreToolGate.CodeSizePreToolGate.__policy_flags()`
	# @used-by :meth:`Df.Harness.Gate.CodeStylePreToolGate.CodeStylePreToolGate.__check_nonpy()`
	# @used-by :meth:`Df.Harness.Gate.CodeStylePreToolGate.CodeStylePreToolGate.__check_python()`
	# @used-by :meth:`Df.Harness.Gate.IssueCommentPreToolGate.IssueCommentPreToolGate.__check_style_aspects()`
	# @used-by :meth:`Df.Harness.Gate.JournalWriteGate.JournalWriteGate.__check_turn_perimeter()`
	# @used-by :meth:`Df.Harness.Gate.JournalWriteGate.JournalWriteGate.__policy_allows_journal()`
	# @used-by :meth:`Df.Harness.Gate.PreToolRegistry.PreToolRegistry.__policy_and_surfaces()`
	# @used-by :meth:`Df.Harness.Git.TagImmutabilitySpecification.TagImmutabilitySpecification.__resolve_policy()`
	# @used-by :meth:`Df.Harness.Hook.MarkdownSlopGate.MarkdownSlopGate.__evaluate_content()`
	# @used-by :meth:`Df.Harness.Hook.RulesServerGate.RulesServerGate.__apply_failfast()`
	# @used-by tests/141–160/151.py
	# @used-by tests/141–160/151.py::T151::t1
	# @used-by tests/141–160/151.py::T151::t10
	# @used-by tests/141–160/151.py::T151::t7
	# @used-by tests/61–80/68.py
	@classmethod
	def resolve_policy_for_pre_tool(cls, payload: Mapping[str, Any] | None, *, target_path: str | None=None) -> TurnAspectPolicy:
		has_cid = isinstance(payload, Mapping) and any((payload.get(k) for k in ('conversationId', 'conversation_id', 'sessionId', 'session_id', 'trajectory_id', 'transcriptPath')))
		s_tdir, s_tk = cls.__resolve_scratch_target(target_path)
		has_scratch = None is not s_tdir and bool(s_tk) and (s_tdir / f'{s_tk}.json').is_file()
		if not (has_cid or has_scratch):
			r = TurnAspectPolicy.empty()
		else:
			tdir, cid, tk, pol_doc = cls.__resolve_policy_inputs(root=None, turns_dir=None, conversation_id=None, turn_key=None, turn_state=None, payload=payload, target_path=target_path)
			# 2026-12-24 "Raise daemon policy extraction timeout and wire PreToolUse pending retry": https://github.com/dmitry-ai/harness/issues/892
			r = cls.__retry_pending_policy(tdir, tk, cid, cls.resolve_policy(turns_dir=tdir, conversation_id=cid, turn_key=tk, policy_doc=pol_doc))
			# 2026-12-30
			# "Route analytical turns through O(1) diagnostic fast-path with strict mutation fallthrough":
			# https://github.com/dmitry-ai/harness/issues/1351
			if r.is_analytical():
				r = cls.__ana_spec().enforce_pre_tool_policy(r, payload) or TurnAspectPolicy.empty()
		return r
	# 2026-12-23 "Migrate DOC-4 consumers to TurnAspectPolicy and retire MarkdownTablePermissionSpecification": https://github.com/dmitry-ai/harness/issues/855
	# 2026-12-31
	# "Unify unrestricted CLI policy across Git hooks, shim, and test firewall":
	# https://github.com/dmitry-ai/harness/issues/1487
	# @used-by :meth:`Df.Harness.Gate.EmergencyBypassRecorder.EmergencyBypassRecorder.__resolve_turns_dir()`
	# @used-by :meth:`Df.Harness.Git.LandTimeoutEscalationSpecification.LandTimeoutEscalationSpecification.__read_turn_doc()`
	# @used-by :meth:`Df.Harness.Receipt.HermeticFirewallPolicyGate.HermeticFirewallPolicyGate.__watch_paths()`
	# @used-by :meth:`StageAdapter.__follow_pointer_handoff()`
	# @used-by :meth:`StageAdapter.__resolve_turns_and_cid()`
	# @used-by :meth:`StageAdapter.resolve_live_policy()`
	@staticmethod
	def turns_dir_for_root(root_path: Path) -> Path | None:
		from Df.Harness.Gate.HookWorkspaceLocator import HookWorkspaceLocator
		found = HookWorkspaceLocator.fast_turns_dir(root_path)
		if None is not found:
			r: Path | None = found[1]
		else:
			from Df.Harness.lib import journal as dfh_journal
			r = dfh_journal.dfh_turns_dir(root_path, explicit_only=True)
		return r