# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from datetime import datetime
from pathlib import Path
from typing import Any
from Df.Harness.Meta.Blocks import Blocks
# 2026-12-12 "Integrate OpenCode into Harness metadata and agent context resolution": https://github.com/dmitry-ai/harness/issues/691
from Df.Harness.Meta.OpenCodeContextReader import OpenCodeContextReader
from Df.Harness.Meta.ProjectIdentity import ProjectIdentity
from Df.Harness.Meta.TimestampFormatter import TimestampFormatter
from Df.Harness.Meta.TranscriptReader import TranscriptReader
import os
import sys
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
class Builders:
	__HOOK_TARGETS = {
		'_ag_transcript_file': ('agent_tools.meta.transcripts', TranscriptReader.ag_transcript_file),
		'_extract_ag_transcript_info': ('agent_tools.meta.transcripts', lambda p, **kw: TranscriptReader(p).extract_ag_info(**kw)),
		'_extract_codex_transcript_info': ('agent_tools.meta.transcripts', TranscriptReader.extract_codex_info),
		'_read_ag_summary_row': ('agent_tools.meta.transcripts', TranscriptReader.read_ag_summary_row),
		'_resolve_ag_model_and_effort': ('agent_tools.meta.transcripts', TranscriptReader.resolve_ag_model_and_effort),
		'_resolve_ag_paths_safe': ('agent_tools.meta.identity', ProjectIdentity.resolve_ag_paths_safe),
		'_resolve_codex_paths_safe': ('agent_tools.meta.identity', ProjectIdentity.resolve_codex_paths_safe),
		'resolve_project_identity': ('agent_tools.meta.identity', lambda r, **kw: ProjectIdentity(r, **kw).resolve()),
	}
	# @used-by :func:`agent_tools.meta.builders.build_github_issue_metadata()`
	# @used-by :meth:`Builders.build_problem()`
	# @used-by :meth:`test_df_harness_s11_wave2b.DfHarnessS11Wave2bTests.test_meta_classes_render_headers_identity_transcripts_and_metrics()`
	# @used-by :meth:`test_df_harness_s11_wave2b_meta.DfHarnessS11Wave2bMetaTests.test_meta_classes_render_headers_identity_transcripts_and_metrics()`
	# @used-by :meth:`test_execution_receipts_issue_first.TestExecutionReceiptsIssueFirst.test_codex_and_antigravity_multihop_parent_resolution_and_builders()`
	# @used-by :meth:`test_opencode_metadata_and_arch.OpenCodeMetadataAndArchTests.test_02_builders_detect_env_github_issue_and_blocks_env_with_conversation()`
	def __init__(self, project_root: str | Path | None=None, *, env: dict[str, str] | None=None, now: datetime | str | None=None, tz=None) -> None:
		self.__project_root = project_root
		self.__env = env
		self.__now = now
		self.__tz = tz
	# @used-by :func:`agent_tools.meta.builders.build_github_issue_metadata()`
	# @used-by :meth:`Builders.build_problem()`
	# @used-by :meth:`test_df_harness_s11_wave2b.DfHarnessS11Wave2bTests.test_meta_classes_render_headers_identity_transcripts_and_metrics()`
	# @used-by :meth:`test_df_harness_s11_wave2b_meta.DfHarnessS11Wave2bMetaTests.test_meta_classes_render_headers_identity_transcripts_and_metrics()`
	# @used-by :meth:`test_execution_receipts_issue_first.TestExecutionReceiptsIssueFirst.test_codex_and_antigravity_multihop_parent_resolution_and_builders()`
	# @used-by :meth:`test_opencode_metadata_and_arch.OpenCodeMetadataAndArchTests.test_02_builders_detect_env_github_issue_and_blocks_env_with_conversation()`
	def build_github_issue(self, *, issue_url: str) -> dict[str, Any]:
		from agent_tools.path_registry import canonicalize_root_dir
		environ = dict(os.environ) if None is self.__env else dict(self.__env)
		platform, active_cid, tool_step = Builders.detect_env_platform(environ)
		ctx = Builders.__collect_issue_env_ctx(environ, platform, active_cid)
		canon_root = canonicalize_root_dir(self.__project_root) if None is not self.__project_root and str(self.__project_root).strip() else None
		state_path, state_obj = Builders.__find_issue_state_pair(canon_root, ctx['primary_cid'])
		st = Builders.__apply_issue_state_details(state_path, state_obj, canon_root, platform, ctx)
		summary_row = ctx['summary_row']
		env_pid = str(environ.get('ANTIGRAVITY_PROJECT_ID') or '').strip() or (summary_row.get('project_id') if isinstance(summary_row, dict) else None)
		project_info = Builders.__fn('resolve_project_identity')(canon_root, ag_paths=ctx['ag_paths'], project_id=env_pid) if None is not canon_root else None
		conv_steps = Blocks.resolve_conversation_steps(canon_root, st['jdir'], ctx['primary_cid'])
		# 2026-12-10 "Enforce cross-repository DOC-5 issue ownership and problem-metadata conversation binding": https://github.com/dmitry-ai/harness/issues/658
		conv_label = Blocks.conversation_label(summary_title=Blocks.summary_title_for_root(summary_row, canon_root), conversation_steps=conv_steps, current_steps=st['steps'])
		turn_trace = Blocks.build_turn_trace(turn_index=ctx['turn_index'], turn_id=st['turn_id'], turn_key=st['turn_key'], start_step=st['start_step'], tool_step=tool_step, state_path=st['state_path'])
		journal_trace = Blocks.build_journal_trace(st['jdir'], st['steps'], st['group_file'], require_steps=True)
		trace_block = Blocks.build_trace(cid=ctx['primary_cid'], subagent_cid=ctx['subagent_cid'], turn_trace=turn_trace, journal_trace=journal_trace, transcript_path=ctx['transcript_path'])
		extras = (('Project', project_info), ('Journal', Blocks.build_journal(st['steps'], conv_label)), ('Agent', Blocks.build_agent(platform, ctx['instance_id'], ctx['model'], ctx['effort'])), ('Trace', trace_block))
		return Builders.__assemble_optional_blocks({'Time': TimestampFormatter(self.__now, tz=self.__tz).format_local(), 'Issue': str(issue_url)}, extras)
	# @used-by :meth:`Builders.build_github_issue()`
	@staticmethod
	def __apply_issue_state_details(state_path: Path | None, state_obj: dict[str, Any] | None, canon_root: Path | None, platform: str | None, ctx: dict[str, Any]) -> dict[str, Any]:
		from agent_tools import journal
		out: dict[str, Any] = {'group_file': None, 'jdir': None, 'start_step': None, 'state_path': state_path, 'steps': [], 'turn_id': None, 'turn_key': None}
		if isinstance(state_obj, dict):
			out['turn_key'] = str(state_obj.get('key') or state_path.stem) if None is not state_path else state_obj.get('key')
			out['turn_id'] = state_obj.get('native_turn_id')
			out['start_step'] = state_obj['native_start_step'] if isinstance(state_obj.get('native_start_step'), int) else None
			out['steps'] = TranscriptReader.extract_turn_steps_from_state(state_obj)
			out['jdir'] = journal.canonicalize_journal_dir_identity(state_obj['journal']) if state_obj.get('journal') else (journal.resolve_journal_dir(canon_root) if None is not canon_root else None)
			out['group_file'] = Builders.__resolve_issue_group_file(state_obj, out['jdir'], out['turn_key'])
			Builders.__refine_issue_ctx_from_state(platform, ctx, out['turn_id'], out['start_step'])
		return out
	# @used-by :meth:`Builders.build_github_issue()`
	# @used-by :meth:`Builders.build_journal()`
	@staticmethod
	def __assemble_optional_blocks(base: dict[str, Any], extras: tuple[tuple[str, Any], ...]) -> dict[str, Any]:
		return {**base, **{k: v for k, v in extras if v}}
	# @used-by :meth:`Builders.__collect_issue_env_ctx()`
	@staticmethod
	def __collect_codex_issue_ctx(environ: dict[str, str], active_cid: str) -> dict[str, Any]:
		cx_home_env = str(environ.get('CODEX_HOME') or '').strip() or None
		cx_paths = Builders.__fn('_resolve_codex_paths_safe')(backend=cx_home_env, conversation_id=active_cid)
		instance_id = cx_paths.get('instance') if isinstance(cx_paths, dict) else None
		try:
			from agent_tools.runtime import _codex_home_conversation_trace
			trace_str = _codex_home_conversation_trace(cx_paths.get('home') if isinstance(cx_paths, dict) else cx_home_env, active_cid, system_paths=cx_paths)
			t_path: Path | None = Path(trace_str).resolve() if trace_str else None
		except Exception:
			t_path = None
		c_info = Builders.__fn('_extract_codex_transcript_info')(t_path) if None is not t_path else {}
		# 2026-12-07 "Add ExecutionReceiptRepository and migrate Issue-First gate off command regexes": https://github.com/dmitry-ai/harness/issues/565
		from Df.Harness.Issue.TurnScopeResolver import TurnScopeResolver
		resolved_prim = TurnScopeResolver.resolve_primary_cid('codex', active_cid, env=environ)
		is_sub = bool(resolved_prim) and resolved_prim.lower() != active_cid.lower()
		return {'ag_paths': None, 'effort': c_info.get('effort'), 'instance_id': instance_id, 'model': c_info.get('model'), 'primary_cid': resolved_prim if is_sub else active_cid, 'subagent_cid': active_cid if is_sub else None, 'summary_row': None, 'transcript_path': t_path, 'turn_index': c_info.get('turn_index')}
	# @used-by :meth:`Builders.build_github_issue()`
	@staticmethod
	def __collect_issue_env_ctx(environ: dict[str, str], platform: str | None, active_cid: str | None) -> dict[str, Any]:
		if 'antigravity' == platform and active_cid:
			r = Builders.collect_ag_issue_ctx(environ, active_cid)
		elif 'codex' == platform and active_cid:
			r = Builders.__collect_codex_issue_ctx(environ, active_cid)
		elif 'opencode' == platform and active_cid:
			r = OpenCodeContextReader.collect_issue_ctx(environ, active_cid)
		else:
			r = {'ag_paths': None, 'effort': None, 'instance_id': None, 'model': None, 'primary_cid': active_cid, 'subagent_cid': None, 'summary_row': None, 'transcript_path': None, 'turn_index': None}
		return r
	# @used-by :meth:`Builders.build_journal()`
	@staticmethod
	def __collect_journal_turn_state(platform: str, cid: str, ag_paths: dict[str, Any] | None, summary_row: dict[str, Any] | None, native: dict[str, Any], turn: dict[str, Any], request_at: Any, response_at: Any) -> dict[str, Any]:
		model, effort = TimestampFormatter.split_model_and_effort(turn.get('model'), turn.get('effort'))
		state: dict[str, Any] = {'effort': effort, 'final_step': turn.get('final_step') if isinstance(turn.get('final_step'), int) else None, 'model': model, 'req_ts': request_at or turn.get('request_timestamp'), 'res_ts': response_at or turn.get('response_timestamp'), 'start_step': turn.get('start_step') if isinstance(turn.get('start_step'), int) else None, 'turn_index': Builders.__resolve_turn_index(turn, native)}
		if 'antigravity' == platform:
			Builders.__enrich_journal_ag(cid, ag_paths, summary_row, native.get('source_file'), state)
		elif 'codex' == platform:
			Builders.__enrich_journal_codex(native.get('source_file'), turn.get('turn_id'), state)
		elif 'opencode' == platform:
			OpenCodeContextReader.enrich_journal_state(cid, native, state)
		return state
	# @used-by :meth:`Builders.__collect_journal_turn_state()`
	@staticmethod
	def __enrich_journal_ag(cid: str, ag_paths: dict[str, Any] | None, summary_row: dict[str, Any] | None, source_file: Any, state: dict[str, Any]) -> None:
		t_path = source_file or (Builders.__fn('_ag_transcript_file')(ag_paths, cid) if cid else None)
		if None is state['req_ts'] or None is state['model'] or None is state['effort'] or None is state['turn_index']:
			t_info = Builders.__fn('_extract_ag_transcript_info')(t_path, start_step=state['start_step'], final_step=state['final_step'])
			Builders.__merge_transcript_fields(state, t_info)
			if None is state['model'] or None is state['effort']:
				fb_m, fb_e = Builders.__fn('_resolve_ag_model_and_effort')(ag_paths, cid, transcript_path=t_path, start_step=state['start_step'])
				state['model'] = state['model'] or fb_m
				state['effort'] = state['effort'] or fb_e
		if None is state['req_ts'] and isinstance(summary_row, dict) and summary_row.get('last_user_input_time'):
			state['req_ts'] = summary_row.get('last_user_input_time')
	# @used-by :meth:`Builders.__collect_journal_turn_state()`
	@staticmethod
	def __enrich_journal_codex(source_file: Any, turn_id: Any, state: dict[str, Any]) -> None:
		if None is state['req_ts'] or None is state['model'] or None is state['effort'] or None is state['turn_index']:
			c_info = Builders.__fn('_extract_codex_transcript_info')(source_file, turn_id=turn_id, start_step=state['start_step'], final_step=state['final_step'])
			Builders.__merge_transcript_fields(state, c_info, include_model=True)
	# @used-by :meth:`Builders.__validate_default_problem_issues()`
	# @used-by :meth:`Builders.build_github_issue()`
	@staticmethod
	def __find_issue_state_pair(canon_root: Path | None, primary_cid: str | None) -> tuple[Path | None, dict[str, Any] | None]:
		r: tuple[Path | None, dict[str, Any] | None] = (None, None)
		if None is not canon_root and primary_cid:
			try:
				from agent_tools.path_registry import project_paths
				hit = TranscriptReader.find_turn_state_for_conversation(project_paths(canon_root, exact_root=True).turns_dir, primary_cid)
				if None is not hit:
					r = hit
			except (OSError, ValueError):
				r = (None, None)
		return r
	# @used-by :meth:`Builders.__collect_codex_issue_ctx()`
	# @used-by :meth:`Builders.__enrich_journal_ag()`
	# @used-by :meth:`Builders.__enrich_journal_codex()`
	# @used-by :meth:`Builders.__insert_source_project()`
	# @used-by :meth:`Builders.__refine_issue_ctx_from_state()`
	# @used-by :meth:`Builders.__resolve_journal_platform()`
	# @used-by :meth:`Builders.build_github_issue()`
	# @used-by :meth:`Builders.build_journal()`
	# @used-by :meth:`Builders.collect_ag_issue_ctx()`
	@staticmethod
	def __fn(name: str) -> Any:
		mod_name, default = Builders.__HOOK_TARGETS[name]
		submod, meta_pkg, facade = (sys.modules.get(mod_name), sys.modules.get('agent_tools.meta'), sys.modules.get('agent_tools.metadata'))
		sub_fn = getattr(submod, name, None) if None is not submod else None
		meta_fn = getattr(meta_pkg, name, None) if None is not meta_pkg else sub_fn
		fac_fn = getattr(facade, name, None) if None is not facade else None
		return fac_fn if None is not fac_fn and fac_fn is not meta_fn else (sub_fn if None is not sub_fn else default)
	# 2026-11-28 "Reject invalid or foreign GitHub issues in problem-metadata builder and CLI": https://github.com/dmitry-ai/harness/issues/429
	# @used-by :meth:`Builders.build_problem()`
	@staticmethod
	def __insert_source_project(meta: dict[str, Any], project_root: str | Path | None, source_project_root: str | Path | None) -> dict[str, Any]:
		from agent_tools.path_registry import canonicalize_root_dir
		r = meta
		if None is not source_project_root and str(source_project_root).strip():
			src_canon = canonicalize_root_dir(source_project_root)
			proj_canon = canonicalize_root_dir(project_root) if None is not project_root and str(project_root).strip() else None
			if src_canon != proj_canon:
				src_info = Builders.__fn('resolve_project_identity')(src_canon)
				ordered = {k: v for key, val in meta.items() for k, v in (((key, val), ('Source Project', src_info)) if 'Project' == key else ((key, val),))}
				r = ordered if 'Source Project' in ordered else {**ordered, 'Source Project': src_info}
		return r
	# 2026-12-14 "Enforce HypothesisCoverageSpec traceability and multi-issue problem metadata": https://github.com/dmitry-ai/harness/issues/455
	# @used-by :meth:`Builders.__resolve_multi_issue_mode()`
	@staticmethod
	def __intrinsic_issue_mode(url: str, canon_root: Path | None, policy: Any) -> tuple[bool, str | None]:
		from Df.Harness.Grounding.ProblemIssueSpecification import ProblemIssueSpecification
		from Df.Harness.lib.issue_turn import dfh_load_issue_record
		parsed = ProblemIssueSpecification.parse_issue_url(url)
		rec = dfh_load_issue_record(ProblemIssueSpecification.find_evidence_files(canon_root, parsed[0], parsed[1])) if None is not parsed else None
		return (True, policy.deferred_design_mode(rec)) if None is not rec else (False, None)
	# @used-by :meth:`Builders.__enrich_journal_ag()`
	# @used-by :meth:`Builders.__enrich_journal_codex()`
	@staticmethod
	def __merge_transcript_fields(state: dict[str, Any], info: dict[str, Any], *, include_model: bool=False) -> None:
		for dst, src in (('req_ts', 'request_timestamp'), ('res_ts', 'response_timestamp'), ('turn_index', 'turn_index')):
			if None is state[dst]:
				state[dst] = info.get(src)
		if include_model:
			state['model'] = state['model'] or info.get('model')
			state['effort'] = state['effort'] or info.get('effort')
	# @used-by :meth:`Builders.__apply_issue_state_details()`
	@staticmethod
	def __refine_issue_ctx_from_state(platform: str | None, ctx: dict[str, Any], turn_id: Any, start_step: int | None) -> None:
		if 'antigravity' == platform and ctx['primary_cid']:
			p_trans = Builders.__fn('_ag_transcript_file')(ctx['ag_paths'], ctx['primary_cid'])
			p_info = Builders.__fn('_extract_ag_transcript_info')(p_trans, start_step=start_step)
			if isinstance(p_info.get('turn_index'), int):
				ctx['turn_index'] = p_info['turn_index']
		elif 'codex' == platform and None is not ctx['transcript_path']:
			c_info = Builders.__fn('_extract_codex_transcript_info')(ctx['transcript_path'], turn_id=turn_id, start_step=start_step)
			if isinstance(c_info.get('turn_index'), int):
				ctx['turn_index'] = c_info['turn_index']
			ctx['model'] = ctx['model'] or c_info.get('model')
			ctx['effort'] = ctx['effort'] or c_info.get('effort')
		elif 'opencode' == platform and ctx['primary_cid']:
			OpenCodeContextReader.refine_issue_ctx(ctx, start_step)
	# @used-by :meth:`Builders.__apply_issue_state_details()`
	@staticmethod
	def __resolve_issue_group_file(state_obj: dict[str, Any], jdir: Path | None, turn_key: str | None) -> Path | None:
		from agent_tools import journal
		hit = next((Path(rec['group_file']) for slot in ('prepared', 'journal_record', 'delivery') if isinstance(rec := state_obj.get(slot), dict) and rec.get('group_file')), None)
		return hit if None is not hit else (journal.state_dir(jdir) / 'answer-groups' / f'native-{turn_key}.json' if None is not jdir and turn_key else None)
	# @used-by :meth:`Builders.build_journal()`
	@staticmethod
	def __resolve_journal_platform(platform: str, native: dict[str, Any], cid: str) -> tuple[dict[str, Any] | None, Any, dict[str, Any] | None]:
		if 'opencode' == platform:
			instance_id, summary_row = OpenCodeContextReader.resolve_journal_platform(native, cid)
			r: tuple[dict[str, Any] | None, Any, dict[str, Any] | None] = (None, instance_id, summary_row)
		else:
			backend_raw, inst = (native.get('native_backend'), native.get('instance'))
			ag_paths = Builders.__fn('_resolve_ag_paths_safe')(backend=backend_raw, instance=inst, conversation_id=cid) if 'antigravity' == platform else None
			cx_paths = Builders.__fn('_resolve_codex_paths_safe')(backend=backend_raw, instance=inst, conversation_id=cid) if 'codex' == platform else None
			instance_id = inst or (ag_paths.get('instance') if isinstance(ag_paths, dict) else None) or (cx_paths.get('instance') if isinstance(cx_paths, dict) else None)
			summary_row = Builders.__fn('_read_ag_summary_row')(ag_paths, cid) if 'antigravity' == platform and cid else None
			r = (ag_paths, instance_id, summary_row)
		return r
	# 2026-12-14 "Enforce HypothesisCoverageSpec traceability and multi-issue problem metadata": https://github.com/dmitry-ai/harness/issues/455
	# @used-by :meth:`Builders.__validate_default_problem_issues()`
	@staticmethod
	def __resolve_multi_issue_mode(all_urls: list[str], canon_root: Path | None, state_obj: dict[str, Any] | None, *, mode: str | None, active_cid: str | None, environ: dict[str, str]) -> dict[str, Any]:
		from Df.Harness.Arch.TriageIssuePolicy import TriageIssuePolicy
		req_mode = str(mode or '').strip().lower() or None
		found_modes = [m for found, m in (Builders.__intrinsic_issue_mode(u, canon_root, TriageIssuePolicy) for u in all_urls) if found]
		if req_mode in ('triage_only', 'design_draft') and any((None is not m and m != req_mode for m in found_modes)):
			raise ValueError(f'DOC-5 / INCONSISTENT_PROBLEM_MODE: Problem metadata --mode {req_mode!r} conflicts with saved issue deferred-design mode')
		if 1 < len(set(found_modes)):
			raise ValueError(f'DOC-5 / INCONSISTENT_PROBLEM_MODE: Problem metadata URLs resolve to conflicting deferred-design modes: {sorted((str(m) for m in set(found_modes)))}')
		pms = [TriageIssuePolicy.validate_problem_mode(u, canon_root, state_obj, mode=mode, conversation_id=active_cid, env=environ) for u in all_urls]
		return {'allow_design_draft': all((pm['allow_design_draft'] for pm in pms)), 'allow_triage_only': all((pm['allow_triage_only'] for pm in pms)), 'mode': next((pm['mode'] for pm in pms if None is not pm['mode']), None)}
	# @used-by :meth:`Builders.__collect_journal_turn_state()`
	@staticmethod
	def __resolve_turn_index(turn: dict[str, Any], native: dict[str, Any]) -> Any:
		r = turn.get('turn_index')
		if not isinstance(r, int) or 1 > r:
			for idx, item in enumerate(native.get('turns') or (), 1):
				if isinstance(item, dict) and item.get('turn_id') == turn.get('turn_id'):
					r = idx
					break
		return r
	# 2026-12-14 "Enforce HypothesisCoverageSpec traceability and multi-issue problem metadata": https://github.com/dmitry-ai/harness/issues/455
	# @used-by :meth:`Builders.__validate_problem_issue()`
	@staticmethod
	def __validate_default_problem_issues(clean_url: str, extra_urls: list[str], canon_root: Path | None, env: dict[str, str] | None, mode: str | None) -> tuple[str | None, list[str]]:
		from Df.Harness.Grounding.ProblemIssueSpecification import ProblemIssueSpecification
		environ = dict(os.environ) if None is env else dict(env)
		_, active_cid, _ = Builders.detect_env_platform(environ)
		_, state_obj = Builders.__find_issue_state_pair(canon_root, active_cid)
		pm = Builders.__resolve_multi_issue_mode([clean_url, *extra_urls], canon_root, state_obj, mode=mode, active_cid=active_cid, environ=environ)
		reqs = list(state_obj.get('requests') or ()) if isinstance(state_obj, dict) else []
		entry = {'issue': clean_url, 'mode': pm['mode'], **({'additional_issues': list(extra_urls)} if extra_urls else {})}
		return (pm['mode'], ProblemIssueSpecification([entry], root=canon_root, turn_state=state_obj, requests=reqs, schema_mode='problem', strict_evidence=True, conversation_id=active_cid, allow_triage_only=pm['allow_triage_only'], allow_design_draft=pm['allow_design_draft']).validate())
	# 2026-11-28 "Reject invalid or foreign GitHub issues in problem-metadata builder and CLI": https://github.com/dmitry-ai/harness/issues/429
	# 2026-12-07 "Implement triage split and zero-subprocess regression genealogy": https://github.com/dmitry-ai/harness/issues/579
	# 2026-12-08 "Implement ReadOnlyTurnSpecification and design_draft turn telemetry": https://github.com/dmitry-ai/harness/issues/610
	# 2026-12-14 "Enforce HypothesisCoverageSpec traceability and multi-issue problem metadata": https://github.com/dmitry-ai/harness/issues/455
	# @used-by :meth:`Builders.build_problem()`
	@staticmethod
	def __validate_problem_issue(clean_url: str | None, *, extra_urls: list[str]=(), project_root: str | Path | None, env: dict[str, str] | None, issue_spec: Any, mode: str | None=None) -> str | None:
		r = str(mode or '').strip().lower() or None
		if None is not clean_url:
			from agent_tools.path_registry import canonicalize_root_dir
			canon_root = canonicalize_root_dir(project_root) if None is not project_root and str(project_root).strip() else None
			if None is not issue_spec:
				errs = list(issue_spec.validate()) if hasattr(issue_spec, 'validate') else [e for u in [clean_url, *extra_urls] for e in issue_spec(u, canon_root)]
			else:
				r, errs = Builders.__validate_default_problem_issues(clean_url, list(extra_urls), canon_root, env, mode)
			if errs:
				raise ValueError('; '.join(errs))
		return r
	# 2026-12-20 "Implement composite deliverable envelope codec and journal artifact header metadata": https://github.com/dmitry-ai/harness/issues/788
	# @used-by :func:`agent_tools.meta.builders.build_journal_metadata()`
	# @used-by :meth:`test_aspect_policy_lite_and_meta.AspectPolicyLiteAndMetaTests.test_02_journal_header_projects_aspect_policy_block_and_preserves_clean_body_sha()`
	# @used-by :meth:`test_deliverable_envelope_codec.DeliverableEnvelopeCodecTests.test_04_builders_build_journal_emits_artifacts_block_only_when_present()`
	# @used-by :meth:`test_journal_metadata_issues_block.JournalMetadataIssuesBlockTests.test_builders_build_journal_emits_optional_issues_block_and_preserves_body_sha256()`
	# @used-by :meth:`test_lite_gate_enforcement_policy.LiteGateEnforcementPolicyTests.test_09_journal_header_blocks_builders_renderer_telemetry_and_clean_body_sha()`
	# @used-by :meth:`test_opencode_metadata_and_arch.OpenCodeMetadataAndArchTests.test_03_builders_build_journal_enriches_opencode_metadata()`
	@staticmethod
	def build_journal(root: str | Path, native: dict[str, Any], turn: dict[str, Any], *, journal_dir: str | Path, steps: list[int], turn_key: str, turn_state_path: str | Path | None=None, group_file: str | Path | None=None, conversation_steps: list[int] | None=None, request_at: datetime | str | None=None, response_at: datetime | str | None=None, tz=None, artifacts: list[dict[str, Any]] | tuple[dict[str, Any], ...] | None=None) -> dict[str, Any]:
		from agent_tools.path_registry import canonicalize_root_dir, project_paths
		canon_root = canonicalize_root_dir(root)
		pp, jdir = (project_paths(canon_root, exact_root=True), Path(journal_dir).resolve())
		platform, cid = (str(native.get('platform') or '').strip().lower(), str(native.get('conversation_id') or '').strip())
		ag_paths, instance_id, summary_row = Builders.__resolve_journal_platform(platform, native, cid)
		project_info = Builders.__fn('resolve_project_identity')(canon_root, ag_paths=ag_paths, project_id=summary_row.get('project_id') if isinstance(summary_row, dict) else None)
		state = Builders.__collect_journal_turn_state(platform, cid, ag_paths, summary_row, native, turn, request_at, response_at)
		time_block = Blocks.build_time(TimestampFormatter.parse_timestamp(state['req_ts']), TimestampFormatter.parse_timestamp(state['res_ts']) or datetime.now().astimezone(), tz)
		conv_steps = Blocks.resolve_conversation_steps(canon_root, jdir, cid) if None is conversation_steps else conversation_steps
		# 2026-12-10 "Enforce cross-repository DOC-5 issue ownership and problem-metadata conversation binding": https://github.com/dmitry-ai/harness/issues/658
		conv_label = Blocks.conversation_label(summary_title=Blocks.summary_title_for_root(summary_row, canon_root), conversation_steps=conv_steps, current_steps=steps)
		state_p = Path(turn_state_path) if None is not turn_state_path else (pp.turns_dir / f'{turn_key}.json')
		turn_trace = Blocks.build_turn_trace(turn_index=state['turn_index'], turn_id=turn.get('turn_id'), turn_key=turn_key, start_step=state['start_step'], final_step=state['final_step'], state_path=state_p, canon_root=canon_root)
		journal_trace = Blocks.build_journal_trace(jdir, steps, group_file, canon_root=canon_root)
		trace_block = Blocks.build_trace(cid=cid, turn_trace=turn_trace, journal_trace=journal_trace, transcript_path=native.get('source_file'))
		# 2026-12-02 "Project turn-mutated GitHub issues into journal response metadata headers": https://github.com/dmitry-ai/harness/issues/516
		# 2026-12-02 "Enforce GateEnforcementPolicy with standalone FILE-6 guard and journal telemetry": https://github.com/dmitry-ai/harness/issues/525
		# 2026-12-20 "Implement composite deliverable envelope codec and journal artifact header metadata": https://github.com/dmitry-ai/harness/issues/788
		# 2026-12-24 "Support lite preset in TurnAspectPolicy and project Aspect Policy metadata": https://github.com/dmitry-ai/harness/issues/873
		extras = (('Journal', Blocks.build_journal(steps, conv_label)), ('Agent', Blocks.build_agent(platform, instance_id, state['model'], state['effort'])), ('Clarifications', Blocks.build_clarifications(turn, state_p, tz)), ('Issues', Blocks.build_issues(turn, state_p, root=canon_root)), ('Lite Override', Blocks.build_lite_override(canon_root, state_p, cid=cid, turn_key=turn_key)), ('Aspect Policy', Blocks.build_aspect_policy(state_p)), ('Artifacts', Blocks.build_artifacts(turn, artifacts=artifacts)), ('Trace', trace_block))
		return Builders.__assemble_optional_blocks({'Time': time_block, 'Project': project_info}, extras)
	# 2026-11-28 "Reject invalid or foreign GitHub issues in problem-metadata builder and CLI": https://github.com/dmitry-ai/harness/issues/429
	# 2026-12-07 "Implement triage split and zero-subprocess regression genealogy": https://github.com/dmitry-ai/harness/issues/579
	# 2026-12-10 "Enforce cross-repository DOC-5 issue ownership and problem-metadata conversation binding": https://github.com/dmitry-ai/harness/issues/658
	# 2026-12-14 "Enforce HypothesisCoverageSpec traceability and multi-issue problem metadata": https://github.com/dmitry-ai/harness/issues/455
	# @used-by :func:`agent_tools.meta.builders.build_problem_metadata()`
	# @used-by :meth:`test_df_harness_s11_wave2b_meta_cov.DfHarnessS11Wave2bMetaCovTests.test_blocks_clarifications_builders_problem_codex_and_turn_state()`
	# @used-by :meth:`test_triage_split_and_regression_genealogy.TriageSplitAndRegressionGenealogyTests.test_02a_mixed_turn_and_builders_enforce_fatigue_and_skip_arch_receipts()`
	# @used-by :meth:`test_turn_issue_disclosure.TurnIssueDisclosureTests.test_step_295_readonly_and_code_editing_mixed_turns_enforce_omitted_created_problem_issue()`
	@staticmethod
	def build_problem(*, issue_url: str | list[str] | tuple[str, ...] | None=None, project_root: str | Path | None=None, source_project_root: str | Path | None=None, allow_no_issue: bool=False, env: dict[str, str] | None=None, now: datetime | str | None=None, tz=None, issue_spec: Any=None, mode: str | None=None, conversation_id: str | None=None, verified_clean: bool=False) -> dict[str, Any]:
		from Df.Harness.Grounding.ProblemIssueSpecification import ProblemIssueSpecification
		from Df.Harness.lib.problem_issue_urls import dfh_normalize_problem_issue_urls
		eff_env = Blocks.env_with_conversation(env, conversation_id, project_root)
		clean_url, extra_urls = dfh_normalize_problem_issue_urls(issue_url, allow_no_issue=allow_no_issue, null_guard=lambda: ProblemIssueSpecification.assert_null_issue_allowed(project_root, source_project_root, verified_clean=verified_clean))
		eff_mode = Builders.__validate_problem_issue(clean_url, extra_urls=extra_urls, project_root=project_root, env=eff_env, issue_spec=issue_spec, mode=mode)
		base = Builders(project_root, env=eff_env, now=now, tz=tz).build_github_issue(issue_url=clean_url or '')
		ordered = {k: v for key, val in base.items() for k, v in (((key, clean_url), ('Additional Issues', extra_urls)) if 'Issue' == key and extra_urls else ((key, clean_url if 'Issue' == key else val),))}
		return Builders.__insert_source_project({**ordered, **({'Mode': eff_mode} if eff_mode in ('triage_only', 'design_draft') else {})}, project_root, source_project_root)
	# @used-by :func:`agent_tools.meta.builders._collect_ag_issue_ctx()`
	# @used-by :meth:`Builders.__collect_issue_env_ctx()`
	@staticmethod
	def collect_ag_issue_ctx(environ: dict[str, str], active_cid: str) -> dict[str, Any]:
		ag_backend_env = str(environ.get('ANTIGRAVITY_APP_DATA_DIR') or '').strip() or None
		ag_inst_env = str(environ.get('ANTIGRAVITY_ACCOUNT') or '').strip() or None
		ag_paths = Builders.__fn('_resolve_ag_paths_safe')(backend=ag_backend_env, instance=ag_inst_env, conversation_id=active_cid)
		if None is ag_paths and ag_backend_env:
			bp = Path(ag_backend_env).resolve()
			ag_paths = {'instance': ag_inst_env, 'backend_dir': bp, 'brain_dir': bp / 'brain', 'conversations_db': bp / 'conversation_summaries.db', 'conversations_dir': bp / 'conversations', 'projects_dir': bp.parent / 'config/projects'}
		active_row = Builders.__fn('_read_ag_summary_row')(ag_paths, active_cid)
		parent_cid = str(active_row.get('parent_conversation_id') or '').strip().lower() if isinstance(active_row, dict) else ''
		subagent_cid = active_cid if parent_cid else None
		primary_cid = parent_cid if parent_cid else active_cid
		summary_row = (Builders.__fn('_read_ag_summary_row')(ag_paths, primary_cid) or active_row) if parent_cid else active_row
		t_path = Builders.__fn('_ag_transcript_file')(ag_paths, active_cid)
		model, effort = Builders.__fn('_resolve_ag_model_and_effort')(ag_paths, active_cid, transcript_path=t_path)
		inst_id = (ag_paths.get('instance') if isinstance(ag_paths, dict) else None) or ag_inst_env
		return {'ag_paths': ag_paths, 'effort': effort, 'instance_id': inst_id, 'model': model, 'primary_cid': primary_cid, 'subagent_cid': subagent_cid, 'summary_row': summary_row, 'transcript_path': t_path, 'turn_index': None}
	# @used-by :func:`agent_tools.meta.builders._detect_env_platform()`
	# @used-by :meth:`Builders.__validate_default_problem_issues()`
	# @used-by :meth:`Builders.build_github_issue()`
	# @used-by :meth:`Df.Harness.Arch.ReadOnlyTurnSpecification.ReadOnlyTurnSpecification.is_zero_code_writes_for_workspace()`
	# @used-by :meth:`Df.Harness.Arch.TriageIssuePolicy.TriageIssuePolicy.is_fatigued_for_workspace()`
	# @used-by :meth:`Df.Harness.Magento.DeployGuard.DeployGuard.__resolve_open_turns()`
	# @used-by :meth:`Df.Harness.Meta.Blocks.Blocks.__detect_conversation_platform()`
	# @used-by :meth:`test_opencode_metadata_and_arch.OpenCodeMetadataAndArchTests.test_02_builders_detect_env_github_issue_and_blocks_env_with_conversation()`
	@staticmethod
	def detect_env_platform(environ: dict[str, str]) -> tuple[str | None, str | None, int | None]:
		meta_cid, tool_step = TranscriptReader.parse_antigravity_source_metadata(environ)
		ag_cid = str(environ.get('ANTIGRAVITY_CONVERSATION_ID') or '').strip().lower() or meta_cid or ''
		cx_cid = str(environ.get('CODEX_THREAD_ID') or '').strip().lower()
		oc_cid = str(environ.get('OPENCODE_SESSION_ID') or '').strip()
		if ag_cid and TimestampFormatter.UUID_RE.fullmatch(ag_cid):
			r: tuple[str | None, str | None, int | None] = ('antigravity', ag_cid, tool_step)
		elif cx_cid and TimestampFormatter.UUID_RE.fullmatch(cx_cid):
			r = ('codex', cx_cid, tool_step)
		elif oc_cid and TimestampFormatter.OPENCODE_SESSION_RE.fullmatch(oc_cid):
			r = ('opencode', oc_cid, tool_step)
		else:
			r = (None, None, tool_step)
		return r
