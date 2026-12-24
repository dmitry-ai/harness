# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from datetime import datetime
from pathlib import Path
from typing import Any
from Df.Core.lib.array.clean.main import df_clean_null
from Df.Harness.Meta.TimestampFormatter import TimestampFormatter
import json
import os
import re
import sys
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
class Blocks:
	# 2026-12-02 "Project turn-mutated GitHub issues into journal response metadata headers": https://github.com/dmitry-ai/harness/issues/516
	__ISSUE_ACTION_LABELS = (('create', 'Created'), ('edit', 'Edited'), ('comment', 'Commented'), ('close', 'Closed'))
	# @used-by :func:`agent_tools.meta.blocks._journal_step_paths()`
	# @used-by :meth:`Blocks.build_journal_trace()`
	# @used-by :meth:`test_df_harness_s11_wave2b.DfHarnessS11Wave2bTests.test_meta_classes_render_headers_identity_transcripts_and_metrics()`
	# @used-by :meth:`test_df_harness_s11_wave2b_meta.DfHarnessS11Wave2bMetaTests.test_meta_classes_render_headers_identity_transcripts_and_metrics()`
	def __init__(self, journal_dir: Path, steps: list[int]) -> None:
		self.__journal_dir, self.__steps = (journal_dir, steps)
	# @used-by :func:`agent_tools.meta.blocks._journal_step_paths()`
	# @used-by :meth:`Blocks.build_journal_trace()`
	# @used-by :meth:`test_df_harness_s11_wave2b.DfHarnessS11Wave2bTests.test_meta_classes_render_headers_identity_transcripts_and_metrics()`
	# @used-by :meth:`test_df_harness_s11_wave2b_meta.DfHarnessS11Wave2bMetaTests.test_meta_classes_render_headers_identity_transcripts_and_metrics()`
	def step_paths(self) -> tuple[str | list[str] | None, str | list[str] | None]:
		from agent_tools import journal
		req_dir, res_dir = journal.journal_pair_dirs(self.__journal_dir)
		clean = sorted({int(s) for s in (self.__steps or ()) if int is type(s) and 1 <= s})
		if not clean:
			r: tuple[str | list[str] | None, str | list[str] | None] = (None, None)
		else:
			req_paths, res_paths = ([TimestampFormatter.posix_path(journal.step_file(req_dir, st, directory=self.__journal_dir)) for st in clean], [TimestampFormatter.posix_path(journal.step_file(res_dir, st, directory=self.__journal_dir)) for st in clean])
			r = (req_paths[0], res_paths[0]) if 1 == len(clean) else (req_paths, res_paths)
		return r
	# 2026-12-02 "Project turn-mutated GitHub issues into journal response metadata headers": https://github.com/dmitry-ai/harness/issues/516
	# @used-by :meth:`Blocks.__group_issue_urls()`
	@staticmethod
	def __collect_issue_actions(info: dict[str, Any]) -> set[str]:
		acts = {str(a).strip().lower() for a in (info.get('actions') or ()) if a}
		last = str(info.get('last_action') or '').strip().lower()
		return acts | ({last} if last else set())
	# 2026-12-10 "Enforce cross-repository DOC-5 issue ownership and problem-metadata conversation binding": https://github.com/dmitry-ai/harness/issues/658
	# @used-by :meth:`Blocks.env_with_conversation()`
	@staticmethod
	def __detect_conversation_platform(cid: str, project_root: str | Path | None, out: dict[str, str]) -> str:
		r = Blocks.__turn_state_platform(cid, project_root)
		if r not in ('antigravity', 'codex'):
			from Df.Harness.Meta.Builders import Builders
			env_plat = Builders.detect_env_platform(out)[0]
			r = env_plat if env_plat in ('antigravity', 'codex') else ('codex' if out.get('CODEX_HOME') and (not out.get('ANTIGRAVITY_APP_DATA_DIR')) else 'antigravity')
		return r
	# @used-by :meth:`Blocks.__format_clarification_entry()`
	@staticmethod
	def __format_clarification_answers(item: dict[str, Any]) -> list[dict[str, str]]:
		return [{'ID': str(a.get('id') or 'A1').strip() or 'A1', 'Text': str(a.get('text') or '').strip()} for a in (item.get('answers') or ()) if isinstance(a, dict) and str(a.get('text') or '').strip()]
	# @used-by :meth:`Blocks.build_clarifications()`
	@staticmethod
	def __format_clarification_entry(item: dict[str, Any], tz: Any) -> dict[str, Any]:
		ans = Blocks.__format_clarification_answers(item)
		qs = [str(q).strip() for q in (item.get('questions') or ()) if str(q).strip()]
		raw_out = '' if ans else str(item.get('raw_output') or '').strip()
		pairs = (('Ask Step', item.get('ask_step')), ('Answer Step', item.get('answer_step')), ('Asked At', Blocks.__format_clarification_ts(item.get('asked_at'), tz)), ('Answered At', Blocks.__format_clarification_ts(item.get('answered_at'), tz)), ('Questions', qs or None), ('Answers', ans or None), ('Raw Output', raw_out or None))
		return {k: v for k, v in pairs if None is not v}
	# @used-by :meth:`Blocks.__format_clarification_entry()`
	@staticmethod
	def __format_clarification_ts(raw: Any, tz: Any) -> str | None:
		text = str(raw or '').strip()
		dt = TimestampFormatter.parse_timestamp(text) if text else None
		return TimestampFormatter(dt, tz=tz).format_local() if None is not dt else (text or None)
	# 2026-12-02 "Enforce GateEnforcementPolicy with standalone FILE-6 guard and journal telemetry": https://github.com/dmitry-ai/harness/issues/525
	# @used-by :meth:`Blocks.build_lite_override()`
	@staticmethod
	def __format_lite_override(lease: dict[str, Any], ts: dict[str, Any]) -> dict[str, Any]:
		diag = ts.get('lite_deferred_diagnostics') if isinstance(ts.get('lite_deferred_diagnostics'), dict) else {}
		gates = list(dict.fromkeys([*(str(g).strip() for g in (lease.get('deferred_gates') or ()) if str(g).strip()), *(str(k).strip() for k in diag if str(k).strip())]))
		consent_pairs = (('Source', lease.get('consent_source')), ('Step', lease.get('consent_step')), ('Answer ID', lease.get('consent_answer_id')), ('Text', str(lease.get('consent_text') or '').strip() or None))
		consent = {k: v for k, v in consent_pairs if None is not v}
		return {'Mode': 'lite', 'Status': str(lease.get('status') or ''), 'Reason': str(lease.get('reason') or '').strip(), 'Deferred Gates': gates, 'Consent': consent}
	# 2026-12-02 "Project turn-mutated GitHub issues into journal response metadata headers": https://github.com/dmitry-ai/harness/issues/516
	# @used-by :meth:`Blocks.build_issues()`
	@staticmethod
	def __group_issue_urls(turn_issues: dict[str, dict[str, Any]]) -> dict[str, list[str]] | None:
		out: dict[str, list[str]] = {}
		for act_key, label in Blocks.__ISSUE_ACTION_LABELS:
			urls = sorted({u for u, info in turn_issues.items() if isinstance(info, dict) and act_key in Blocks.__collect_issue_actions(info)})
			if urls:
				out[label] = urls
		return out or None
	# @used-by :meth:`Blocks.build_clarifications()`
	@staticmethod
	def __load_turn_clarifications(turn: dict[str, Any], state_path: Path | None) -> list[dict[str, Any]]:
		raw = turn.get('clarifications') if isinstance(turn, dict) else None
		if (not raw) and None is not state_path and state_path.is_file():
			try:
				raw = json.loads(state_path.read_text(encoding='utf-8')).get('clarifications')
			except (OSError, ValueError):
				raw = None
		return [item for item in (raw or ()) if isinstance(item, dict)]
	# 2026-12-02 "Project turn-mutated GitHub issues into journal response metadata headers": https://github.com/dmitry-ai/harness/issues/516
	# @used-by :meth:`Blocks.build_issues()`
	# @used-by :meth:`Blocks.build_lite_override()`
	@staticmethod
	def __load_turn_state(state_path: Path | None) -> dict[str, Any] | None:
		r: dict[str, Any] | None = None
		if None is not state_path and state_path.is_file():
			try:
				parsed = json.loads(state_path.read_text(encoding='utf-8'))
			except (OSError, ValueError):
				parsed = None
			if isinstance(parsed, dict):
				r = parsed
		return r
	# 2026-12-10 "Enforce cross-repository DOC-5 issue ownership and problem-metadata conversation binding": https://github.com/dmitry-ai/harness/issues/658
	# @used-by :meth:`Blocks.__summary_matches_root()`
	@staticmethod
	def __parse_workspace_uris(raw_uris: Any) -> list[str]:
		if isinstance(raw_uris, str):
			try:
				parsed = json.loads(raw_uris)
			except ValueError:
				parsed = []
		else:
			parsed = raw_uris
		return [str(u).strip() for u in parsed if isinstance(u, str) and u.strip()] if isinstance(parsed, list) else []
	# @used-by :meth:`Blocks.build_journal_trace()`
	# @used-by :meth:`Blocks.build_turn_trace()`
	@staticmethod
	def __resolve_optional_path(path: str | Path | None, canon_root: Path | None) -> str | None:
		if None is path:
			r: str | None = None
		else:
			p = Path(path)
			r = TimestampFormatter.posix_path(p.resolve() if p.is_absolute() else ((canon_root / p).resolve() if None is not canon_root else p))
		return r
	# 2026-12-10 "Enforce cross-repository DOC-5 issue ownership and problem-metadata conversation binding": https://github.com/dmitry-ai/harness/issues/658
	# @used-by :meth:`Blocks.summary_title_for_root()`
	@staticmethod
	def __summary_matches_root(summary_row: dict[str, Any], canon_root: Path) -> bool:
		uris = Blocks.__parse_workspace_uris(summary_row.get('workspace_uris'))
		if not uris:
			r = True
		else:
			target = TimestampFormatter.posix_path(canon_root.resolve()).lower().rstrip('/')
			r = any((Blocks.__uri_matches_target(u, target) for u in uris))
		return r
	# 2026-12-10 "Enforce cross-repository DOC-5 issue ownership and problem-metadata conversation binding": https://github.com/dmitry-ai/harness/issues/658
	# @used-by :meth:`Blocks.__detect_conversation_platform()`
	@staticmethod
	def __turn_state_platform(cid: str, project_root: str | Path | None) -> str:
		r = ''
		if None is not project_root and str(project_root).strip():
			try:
				from Df.Harness.Meta.TranscriptReader import TranscriptReader
				from agent_tools.path_registry import canonicalize_root_dir, project_paths
				hit = TranscriptReader.find_turn_state_for_conversation(project_paths(canonicalize_root_dir(project_root), exact_root=True).turns_dir, cid)
				r = str((hit[1] or {}).get('platform') or '').strip().lower() if None is not hit else ''
			except (OSError, ValueError):
				r = ''
		return r
	# 2026-12-10 "Enforce cross-repository DOC-5 issue ownership and problem-metadata conversation binding": https://github.com/dmitry-ai/harness/issues/658
	# @used-by :meth:`Blocks.__summary_matches_root()`
	@staticmethod
	def __uri_matches_target(uri: str, target: str) -> bool:
		r = False
		if 'file:' == uri[:5].casefold():
			from Df.Harness.Codec.PathUriCodec import PathUriCodec
			try:
				r = TimestampFormatter.posix_path(PathUriCodec.local_uri_to_path(uri, require_absolute=True)).lower().rstrip('/') == target
			except (OSError, ValueError):
				r = False
		return r
	# @used-by :func:`agent_tools.meta.blocks._build_agent_block()`
	# @used-by :meth:`Df.Harness.Meta.Builders.Builders.build_github_issue()`
	# @used-by :meth:`Df.Harness.Meta.Builders.Builders.build_journal()`
	@staticmethod
	def build_agent(platform: str | None, instance_id: str | None, model: str | None, effort: str | None) -> dict[str, Any]:
		sys_name = TimestampFormatter.system_display_name(platform)
		r: dict[str, Any] = {k: v for k, v in (('System', sys_name), ('Instance', str(instance_id) if instance_id else None)) if v}
		if model:
			r.update({'Effort': effort, 'Model': model})
		elif effort:
			r['Effort'] = effort
		return r
	# 2026-12-20 "Implement composite deliverable envelope codec and journal artifact header metadata": https://github.com/dmitry-ai/harness/issues/788
	# @used-by :func:`test_deliverable_reconciliation_parity._build_sample_composite()`
	# @used-by :meth:`Df.Harness.Journal.ArtifactBackfillReconciler.ArtifactBackfillReconciler.__build_header()`
	# @used-by :meth:`Df.Harness.Meta.Builders.Builders.build_journal()`
	# @used-by :meth:`test_deliverable_envelope_codec.DeliverableEnvelopeCodecTests.test_03_inline_dedup_header_artifacts_block_and_stdlib_ops_isolation()`
	@staticmethod
	def build_artifacts(turn: dict[str, Any] | None, *, artifacts: list[dict[str, Any]] | tuple[dict[str, Any], ...] | None=None) -> list[dict[str, Any]] | None:
		from Df.Harness.lib.artifact_envelope_ops import dfh_format_artifact_header_entry
		raw = artifacts if None is not artifacts else (turn.get('embedded_artifacts') if isinstance(turn, dict) else None)
		return [e for item in (raw or ()) if isinstance(item, dict) and (e := dfh_format_artifact_header_entry(item))] or None
	# 2026-12-24 "Support lite preset in TurnAspectPolicy and project Aspect Policy metadata": https://github.com/dmitry-ai/harness/issues/873
	# @used-by :meth:`Df.Harness.Meta.Builders.Builders.build_journal()`
	# @used-by :meth:`test_aspect_policy_lite_and_meta.AspectPolicyLiteAndMetaTests.test_02_journal_header_projects_aspect_policy_block_and_preserves_clean_body_sha()`
	@staticmethod
	def build_aspect_policy(turn_state: dict[str, Any] | Path | None) -> dict[str, Any] | None:
		from Df.Harness.Aspect.AspectPolicyPresenter import AspectPolicyPresenter
		return AspectPolicyPresenter.journal_block(turn_state)
	# @used-by :func:`agent_tools.meta.blocks._build_clarifications_block()`
	# @used-by :meth:`Df.Harness.Meta.Builders.Builders.build_journal()`
	# @used-by :meth:`test_df_harness_s11_wave2b_meta_cov.DfHarnessS11Wave2bMetaCovTests.test_blocks_clarifications_builders_problem_codex_and_turn_state()`
	@staticmethod
	def build_clarifications(turn: dict[str, Any], state_path: Path | None, tz: Any) -> list[dict[str, Any]] | None:
		raw = Blocks.__load_turn_clarifications(turn, state_path)
		items = [entry for item in raw if (entry := Blocks.__format_clarification_entry(item, tz))]
		return items or None
	# 2026-12-02 "Project turn-mutated GitHub issues into journal response metadata headers": https://github.com/dmitry-ai/harness/issues/516
	# @used-by :meth:`Df.Harness.Meta.Builders.Builders.build_journal()`
	# @used-by :meth:`test_journal_metadata_issues_block.JournalMetadataIssuesBlockTests.test_blocks_build_issues_groups_mutating_actions_excludes_fetch_and_isolates_foreign_turns()`
	@staticmethod
	def build_issues(turn: dict[str, Any], state_path: Path | None, *, root: Path | None=None) -> dict[str, list[str]] | None:
		from Df.Harness.Issue.CompetingTurnChecker import CompetingTurnChecker
		from Df.Harness.Issue.TurnAuditor import TurnAuditor
		turn_state = Blocks.__load_turn_state(state_path)
		ts_cid = str((turn_state or {}).get('conversation_id') or '').strip()
		competing = CompetingTurnChecker(root, ts_cid).has_competing() if None is not root else False
		turn_issues = TurnAuditor.collect_turn_issues(turn if isinstance(turn, dict) else {}, turn_state, has_competing_open_turns=competing)
		return Blocks.__group_issue_urls(turn_issues)
	# @used-by :func:`agent_tools.meta.blocks._build_journal_block()`
	# @used-by :meth:`Df.Harness.Meta.Builders.Builders.build_github_issue()`
	# @used-by :meth:`Df.Harness.Meta.Builders.Builders.build_journal()`
	@staticmethod
	def build_journal(steps: list[int] | tuple[int, ...], conv_label: str | None) -> dict[str, Any]:
		step_val = TimestampFormatter.format_step_value(steps)
		return {k: v for k, v in (('Step', step_val), ('Conversation', conv_label or None)) if None is not v}
	# @used-by :func:`agent_tools.meta.blocks._build_journal_trace()`
	# @used-by :meth:`Df.Harness.Meta.Builders.Builders.build_github_issue()`
	# @used-by :meth:`Df.Harness.Meta.Builders.Builders.build_journal()`
	@staticmethod
	def build_journal_trace(jdir: Path | None, steps: list[int], group_file: str | Path | None, *, canon_root: Path | None=None, require_steps: bool=False, clean_null_fn=None) -> dict[str, Any]:
		r: dict[str, Any] = {}
		if None is not jdir and (steps or (not require_steps)):
			req_paths, res_paths = Blocks(jdir, steps).step_paths()
			pairs = (('Request', req_paths), ('Response', res_paths), ('Group', Blocks.__resolve_optional_path(group_file, canon_root)))
			r = (clean_null_fn if None is not clean_null_fn else df_clean_null)(dict(pairs))
		return r
	# 2026-12-02 "Enforce GateEnforcementPolicy with standalone FILE-6 guard and journal telemetry": https://github.com/dmitry-ai/harness/issues/525
	# @used-by :meth:`Df.Harness.Meta.Builders.Builders.build_journal()`
	# @used-by :meth:`test_lite_gate_enforcement_policy.LiteGateEnforcementPolicyTests.test_09_journal_header_blocks_builders_renderer_telemetry_and_clean_body_sha()`
	@staticmethod
	def build_lite_override(root: Path | None, turn_state: dict[str, Any] | Path | None, *, cid: str | None=None, turn_key: str | None=None) -> dict[str, Any] | None:
		r: dict[str, Any] | None = None
		if None is not root:
			from Df.Harness.Gate.LiteOverrideStore import LiteOverrideStore
			from Df.Harness.lib import journal as dfh_journal
			ts = turn_state if isinstance(turn_state, dict) else (Blocks.__load_turn_state(turn_state) or {})
			eff_cid = str(ts.get('conversation_id') or cid or '').strip().lower()
			eff_key = str(ts.get('key') or turn_key or '').strip()
			if eff_cid and eff_key:
				lease = LiteOverrideStore.load_lease(dfh_journal.dfh_turns_dir(Path(root)), eff_key)
				owner_ok = isinstance(lease, dict) and str(lease.get('conversation_id') or '').strip().lower() == eff_cid and str(lease.get('turn_key') or '').strip() == eff_key
				if owner_ok and lease.get('status') in ('active', 'prepared_for_delivery', 'consumed'):
					r = Blocks.__format_lite_override(lease, ts)
		return r
	# @used-by :func:`agent_tools.meta.blocks._build_time_block()`
	# @used-by :meth:`Df.Harness.Meta.Builders.Builders.build_journal()`
	@staticmethod
	def build_time(eff_req_dt: datetime | None, eff_res_dt: datetime, tz: Any) -> dict[str, Any]:
		r: dict[str, Any] = {}
		if None is not eff_req_dt:
			r['Request'] = TimestampFormatter(eff_req_dt, tz=tz).format_local()
		r['Response'] = TimestampFormatter(eff_res_dt, tz=tz).format_local()
		duration = TimestampFormatter.format_duration_timecode(eff_req_dt, eff_res_dt)
		if None is not duration:
			r['Duration'] = duration
		return r
	# @used-by :func:`agent_tools.meta.blocks._build_trace_block()`
	# @used-by :meth:`Df.Harness.Meta.Builders.Builders.build_github_issue()`
	# @used-by :meth:`Df.Harness.Meta.Builders.Builders.build_journal()`
	@staticmethod
	def build_trace(*, cid: str | None, subagent_cid: str | None=None, turn_trace: dict[str, Any], journal_trace: dict[str, Any], transcript_path: str | Path | None=None) -> dict[str, Any]:
		r: dict[str, Any] = {}
		if cid:
			r['Conversation ID'] = cid
		if subagent_cid and subagent_cid != cid:
			r['Subagent ID'] = subagent_cid
		if turn_trace:
			r['Turn'] = turn_trace
		if journal_trace:
			r['Journal'] = journal_trace
		if transcript_path:
			tp = Path(transcript_path)
			r['Transcript'] = TimestampFormatter.posix_path(tp.resolve() if tp.is_absolute() else tp)
		return r
	# @used-by :func:`agent_tools.meta.blocks._build_turn_trace()`
	# @used-by :meth:`Df.Harness.Meta.Builders.Builders.build_github_issue()`
	# @used-by :meth:`Df.Harness.Meta.Builders.Builders.build_journal()`
	@staticmethod
	def build_turn_trace(*, turn_index: int | None, turn_id: Any, turn_key: str | None, start_step: int | None, final_step: int | None=None, tool_step: int | None=None, state_path: str | Path | None=None, canon_root: Path | None=None, clean_null_fn=None) -> dict[str, Any]:
		pairs = (
			('Number', turn_index if isinstance(turn_index, int) and 1 <= turn_index else None),
			('ID', str(turn_id) if turn_id else None),
			('Key', str(turn_key) if turn_key else None),
			('Start Step', start_step),
			('Final Step', final_step),
			('Tool Step', tool_step),
			('State', Blocks.__resolve_optional_path(state_path, canon_root)),
		)
		return (clean_null_fn if None is not clean_null_fn else df_clean_null)(dict(pairs))
	# @used-by :func:`agent_tools.meta.blocks._conversation_label()`
	# @used-by :meth:`Df.Harness.Meta.Builders.Builders.build_github_issue()`
	# @used-by :meth:`Df.Harness.Meta.Builders.Builders.build_journal()`
	@staticmethod
	def conversation_label(*, summary_title: str | None, conversation_steps: list[int] | tuple[int, ...] | None, current_steps: list[int] | tuple[int, ...] | None) -> str | None:
		from agent_tools.completion import format_conversation_journal_title
		all_steps = sorted({int(s) for s in (*(conversation_steps or ()), *(current_steps or ())) if int is type(s) and 1 <= s})
		title = str(summary_title or '').strip()
		if (not title) or title.lower() in ('new conversation', 'untitled'):
			r: str | None = format_conversation_journal_title(all_steps) if all_steps else None
		elif not all_steps:
			r = title
		else:
			formatted = format_conversation_journal_title(all_steps)
			r = title if title == formatted or (not re.fullmatch(r'\d+(?:,\s*\d+)*', title)) else formatted
		return r
	# @used-by :meth:`Blocks.env_with_conversation()`
	@staticmethod
	def __apply_env_platform_cid(out: dict[str, str], plat: str, cid: str) -> dict[str, str]:
		drop = {'antigravity': ('CODEX_THREAD_ID', 'OPENCODE_SESSION_ID'), 'codex': ('ANTIGRAVITY_CONVERSATION_ID', 'ANTIGRAVITY_SOURCE_METADATA', 'OPENCODE_SESSION_ID'), 'opencode': ('ANTIGRAVITY_CONVERSATION_ID', 'ANTIGRAVITY_SOURCE_METADATA', 'CODEX_THREAD_ID')}[plat]
		prev_oc = str(out.get('OPENCODE_SESSION_ID') or '').strip().lower()
		out[{'antigravity': 'ANTIGRAVITY_CONVERSATION_ID', 'codex': 'CODEX_THREAD_ID', 'opencode': 'OPENCODE_SESSION_ID'}[plat]] = cid
		for key in drop:
			out.pop(key, None)
		if 'opencode' == plat and prev_oc != cid.lower():
			for key in ('OPENCODE_ACCOUNT', 'OPENCODE_DATA_DIR', 'OPENCODE_DB_PATH', 'OPENCODE_DESKTOP_TEST_ROOT', 'OPENCODE_INSTANCE', 'XDG_DATA_HOME'):
				out.pop(key, None)
		elif 'antigravity' == plat:
			from Df.Harness.Meta.TranscriptReader import TranscriptReader
			if TranscriptReader.parse_antigravity_source_metadata(out)[0] != cid:
				out.pop('ANTIGRAVITY_SOURCE_METADATA', None)
		return out
	# 2026-12-10 "Enforce cross-repository DOC-5 issue ownership and problem-metadata conversation binding": https://github.com/dmitry-ai/harness/issues/658
	# 2026-12-12 "Integrate OpenCode into Harness metadata and agent context resolution": https://github.com/dmitry-ai/harness/issues/691
	# @used-by :meth:`Df.Harness.Meta.Builders.Builders.build_problem()`
	# @used-by :meth:`test_cross_repo_null_issue_and_problem_metadata_cli.CrossRepoNullIssueAndProblemMetadataCliTests.test_05_f1_to_f4_verified_clean_relative_path_platform_and_non_file_uri_hardening()`
	# @used-by :meth:`test_opencode_metadata_and_arch.OpenCodeMetadataAndArchTests.test_02_builders_detect_env_github_issue_and_blocks_env_with_conversation()`
	# @used-by :meth:`test_opencode_metadata_and_arch.OpenCodeMetadataAndArchTests.test_06_r2_cross_instance_and_empty_platform_resolution()`
	@staticmethod
	def env_with_conversation(env: dict[str, str] | None, conversation_id: str | None, project_root: str | Path | None=None) -> dict[str, str] | None:
		raw_cid = str(conversation_id or '').strip()
		if not raw_cid:
			r = env
		else:
			is_oc = bool(TimestampFormatter.OPENCODE_SESSION_RE.fullmatch(raw_cid))
			cid = raw_cid if is_oc else raw_cid.lower()
			if not is_oc and (not TimestampFormatter.UUID_RE.fullmatch(cid)):
				raise ValueError(f'Invalid --conversation ID: {conversation_id}')
			out = dict(os.environ) if None is env else dict(env)
			plat = 'opencode' if is_oc else Blocks.__detect_conversation_platform(cid, project_root, out)
			r = Blocks.__apply_env_platform_cid(out, plat, cid)
		return r
	# @used-by :func:`agent_tools.meta.blocks._resolve_conversation_steps()`
	# @used-by :meth:`Df.Harness.Meta.Builders.Builders.build_github_issue()`
	# @used-by :meth:`Df.Harness.Meta.Builders.Builders.build_journal()`
	@staticmethod
	def resolve_conversation_steps(canon_root: Path | None, jdir: Path | None, cid: str | None) -> list[int] | None:
		r: list[int] | None = None
		if None is not canon_root and None is not jdir and cid:
			try:
				from agent_tools.completion import conversation_journal_steps
				r = conversation_journal_steps(canon_root, jdir, cid)
			except Exception:
				r = None
		return r
	# @used-by :func:`agent_tools.meta.blocks._resolve_hook()`
	# @used-by :meth:`test_df_harness_s11_wave2b_meta_cov.DfHarnessS11Wave2bMetaCovTests.test_blocks_clarifications_builders_problem_codex_and_turn_state()`
	@staticmethod
	def resolve_hook(name: str, module: Any, default: Any) -> Any:
		facade = sys.modules.get('agent_tools.metadata')
		facade_fn = getattr(facade, name, default) if None is not facade else default
		return facade_fn if facade_fn is not default else getattr(module, name, default)
	# 2026-12-10 "Enforce cross-repository DOC-5 issue ownership and problem-metadata conversation binding": https://github.com/dmitry-ai/harness/issues/658
	# @used-by :meth:`Df.Harness.Meta.Builders.Builders.build_github_issue()`
	# @used-by :meth:`Df.Harness.Meta.Builders.Builders.build_journal()`
	# @used-by :meth:`test_cross_repo_null_issue_and_problem_metadata_cli.CrossRepoNullIssueAndProblemMetadataCliTests.test_04_problem_metadata_cli_conversation_flag_and_launcher_title_filter()`
	# @used-by :meth:`test_cross_repo_null_issue_and_problem_metadata_cli.CrossRepoNullIssueAndProblemMetadataCliTests.test_05_f1_to_f4_verified_clean_relative_path_platform_and_non_file_uri_hardening()`
	@staticmethod
	def summary_title_for_root(summary_row: dict[str, Any] | None, canon_root: Path | None) -> str | None:
		raw = str(summary_row.get('title') or '').strip() if isinstance(summary_row, dict) else ''
		if not raw:
			r: str | None = None
		elif None is not canon_root and re.fullmatch(r'\d+(?:,\s*\d+)*', raw) and (not Blocks.__summary_matches_root(summary_row, canon_root)):
			r = None
		else:
			r = raw
		return r
