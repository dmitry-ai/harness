# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping
from pathlib import Path
import json
import os
import sqlite3
# 2026-11-26 "Move repository and grounding subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/382
# 2026-12-07 "Add ExecutionReceiptRepository and migrate Issue-First gate off command regexes": https://github.com/dmitry-ai/harness/issues/565
class TurnScopeResolver:
	# @used-by :func:`agent_tools.issues.turn_scope.select_target_open_turns()`
	# @used-by :meth:`Df.Harness.Arch.ReadOnlyTurnSpecification.ReadOnlyTurnSpecification.is_zero_code_writes_for_workspace()`
	# @used-by :meth:`Df.Harness.Arch.TriageIssuePolicy.TriageIssuePolicy.is_fatigued_for_workspace()`
	# @used-by :meth:`Df.Harness.Issue.EvidenceWorkspace.EvidenceWorkspace.record_issue_in_open_turns()`
	# @used-by :meth:`Df.Harness.Magento.DeployGuard.DeployGuard.__resolve_open_turns()`
	# @used-by :meth:`test_df_harness_s11_wave2c_cov_issues_b.DfHarnessS11Wave2CCovIssuesBTests.test_turn_auditor_scope_completeness_and_turn_scope_resolver()`
	# @used-by :meth:`test_df_harness_s11_wave2c_issues.DfHarnessS11Wave2CIssuesTests.test_issue_turn_lib_session_scope_and_pending_peers()`
	# @used-by :meth:`test_execution_receipts_issue_first.TestExecutionReceiptsIssueFirst.test_codex_and_antigravity_multihop_parent_resolution_and_builders()`
	# @used-by :meth:`test_opencode_metadata_and_arch.OpenCodeMetadataAndArchTests.test_05_turn_scope_resolver_opencode_multihop_case_insensitive_and_cycle_safe()`
	# @used-by :meth:`test_opencode_metadata_and_arch.OpenCodeMetadataAndArchTests.test_06_r2_cross_instance_and_empty_platform_resolution()`
	def __init__(self, open_files: list[tuple[Path, str, str]], active_plat: str, active_cid: str, *, env: dict[str, str] | None=None) -> None:
		self.__open_files = open_files
		self.__active_plat = active_plat
		self.__active_cid = active_cid
		self.__environ = dict(os.environ) if None is env else dict(env)
	# @used-by :meth:`TurnScopeResolver.select()`
	def __match_open_by_cid(self, cid: str) -> list[Path]:
		cid_low = cid.lower()
		return [tfile for tfile, _, t_cid in self.__open_files if t_cid and cid_low == t_cid.lower()]
	# @used-by :meth:`TurnScopeResolver.__walk_codex_parent()`
	@staticmethod
	def __read_codex_parent_from_rollout(rollout_path: Path) -> str:
		r = ''
		if rollout_path.is_file():
			try:
				first = rollout_path.read_text(encoding='utf-8', errors='replace').splitlines()[0]
				obj = json.loads(first)
				pay = obj.get('payload') if isinstance(obj, dict) and 'session_meta' == obj.get('type') else {}
				src = pay.get('source') if isinstance(pay, dict) else {}
				sub = src.get('subagent') if isinstance(src, dict) else {}
				ts = sub.get('thread_spawn') if isinstance(sub, dict) else {}
				r = str(ts.get('parent_thread_id') or '').strip().lower() if isinstance(ts, dict) else ''
			except (IndexError, OSError, ValueError):
				r = ''
		return r
	# @used-by :meth:`TurnScopeResolver.__walk_codex_parent()`
	@staticmethod
	def __read_codex_rollout_map(env: Mapping[str, str]) -> dict[str, Path]:
		from Df.Harness.lib.codex_trace import dfh_state_db_files
		from Df.Harness.lib.trace_common import dfh_open_readonly_sqlite
		cx_home = str(env.get('CODEX_HOME') or '').strip()
		out: dict[str, Path] = {}
		if cx_home:
			for db in dfh_state_db_files({'home': Path(cx_home)}):
				try:
					with dfh_open_readonly_sqlite(db) as conn:
						for tid, rpath in conn.execute('SELECT id, rollout_path FROM threads').fetchall():
							if tid and rpath:
								out[str(tid).strip().lower()] = Path(str(rpath))
				except (OSError, sqlite3.Error):
					continue
		return out
	# @used-by :meth:`TurnScopeResolver.select()`
	def __sole_untagged_open_turn(self) -> list[Path]:
		r: list[Path] = []
		if 1 == len(self.__open_files):
			tfile, t_plat, t_cid = self.__open_files[0]
			if (not t_cid) and ((not self.__active_plat) or (not t_plat) or self.__active_plat == t_plat):
				r = [tfile]
		return r
	# @used-by :meth:`TurnScopeResolver.resolve_primary_cid()`
	@staticmethod
	def __walk_antigravity_parent(cid: str, env: Mapping[str, str]) -> str:
		cur, visited = (cid, {cid})
		try:
			from agent_tools.meta.builders import _collect_ag_issue_ctx
			for _ in range(8):
				ctx = _collect_ag_issue_ctx(dict(env), cur)
				nxt = str(ctx.get('primary_cid') or '').strip().lower()
				if not nxt or nxt in visited:
					break
				visited.add(nxt)
				cur = nxt
		except Exception:
			pass
		return cur
	# @used-by :meth:`TurnScopeResolver.resolve_primary_cid()`
	@staticmethod
	def __walk_codex_parent(cid: str, env: Mapping[str, str]) -> str:
		cur, visited = (cid, {cid})
		rmap = TurnScopeResolver.__read_codex_rollout_map(env)
		for _ in range(8):
			rp = rmap.get(cur)
			if None is rp:
				break
			nxt = TurnScopeResolver.__read_codex_parent_from_rollout(rp)
			if not nxt or nxt in visited:
				break
			visited.add(nxt)
			cur = nxt
		return cur
	# 2026-12-12 "Integrate OpenCode into Harness metadata and agent context resolution": https://github.com/dmitry-ai/harness/issues/691
	# @used-by :meth:`TurnScopeResolver.resolve_primary_cid()`
	@staticmethod
	def __walk_opencode_parent(cid: str, env: Mapping[str, str]) -> str:
		from Df.Harness.lib.oc_db import dfh_oc_resolve_session_db, dfh_oc_walk_parent_on_conn
		from Df.Harness.lib.trace_common import dfh_open_readonly_sqlite
		db_p, _, canon = dfh_oc_resolve_session_db(cid, env=env)
		r = canon or cid
		if None is not db_p and db_p.is_file():
			try:
				with dfh_open_readonly_sqlite(db_p) as conn:
					r = dfh_oc_walk_parent_on_conn(conn, r)
			except (OSError, sqlite3.Error):
				pass
		return r
	# @used-by :meth:`Df.Harness.Arch.DesignIssueScopeResolver.DesignIssueScopeResolver.__extend_parent_cids()`
	# @used-by :meth:`Df.Harness.Arch.Enforcement.Enforcement.__resolve_commit_cids()`
	# @used-by :meth:`Df.Harness.Arch.ReadOnlyTurnSpecification.ReadOnlyTurnSpecification.is_zero_code_writes_for_workspace()`
	# @used-by :meth:`Df.Harness.Gate.TurnTelemetryRecorder.TurnTelemetryRecorder.__fallback_scope_parent()`
	# @used-by :meth:`Df.Harness.Git.LandAttemptLedger.LandAttemptLedger.__resolve_session_primary_cid()`
	# @used-by :meth:`Df.Harness.Issue.ParentRequirementSpecification.ParentRequirementSpecification.__resolve_session_cids()`
	# @used-by :meth:`Df.Harness.Magento.DeployGuard.DeployGuard.__resolve_open_turns()`
	# @used-by :meth:`Df.Harness.Meta.Builders.Builders.__collect_codex_issue_ctx()`
	# @used-by :meth:`Df.Harness.Receipt.ExecutionReceiptRepository.ExecutionReceiptRepository.__resolve_session_identity()`
	# @used-by :meth:`Df.Harness.Tdd.RatchetTurnScope.RatchetTurnScope.__resolve_parent_cid()`
	# @used-by :meth:`Df.Harness.Tdd.WorktreeLandParityChecker.WorktreeLandParityChecker.__find_active_turn()`
	# @used-by :meth:`Df.Harness.Tdd.WriteClassificationReceipt.WriteClassificationReceipt.__resolve_antigravity_parent()`
	# @used-by :meth:`Df.Harness.Tdd.WriteClassificationReceipt.WriteClassificationReceipt.__resolve_parent_for_platform()`
	# @used-by :meth:`TurnScopeResolver.select()`
	# @used-by :meth:`test_execution_receipts_issue_first.TestExecutionReceiptsIssueFirst.test_codex_and_antigravity_multihop_parent_resolution_and_builders()`
	# @used-by :meth:`test_opencode_metadata_and_arch.OpenCodeMetadataAndArchTests.test_05_turn_scope_resolver_opencode_multihop_case_insensitive_and_cycle_safe()`
	# @used-by :meth:`test_opencode_metadata_and_arch.OpenCodeMetadataAndArchTests.test_06_r2_cross_instance_and_empty_platform_resolution()`
	@staticmethod
	def resolve_primary_cid(platform: str, active_cid: str, *, env: Mapping[str, str] | None=None) -> str:
		from Df.Harness.lib.runtime_conversations import OPENCODE_SESSION_RE
		eff_env = os.environ if None is env else env
		plat, raw_cid = (str(platform or '').strip().lower(), str(active_cid or '').strip())
		if (not plat) and OPENCODE_SESSION_RE.fullmatch(raw_cid):
			plat = 'opencode'
		cid = raw_cid.lower()
		if not raw_cid:
			r = ''
		elif 'antigravity' == plat:
			r = TurnScopeResolver.__walk_antigravity_parent(cid, eff_env)
		elif 'codex' == plat:
			r = TurnScopeResolver.__walk_codex_parent(cid, eff_env)
		elif 'opencode' == plat:
			r = TurnScopeResolver.__walk_opencode_parent(raw_cid, eff_env)
		else:
			r = cid
		return r
	# @used-by :func:`agent_tools.issues.turn_scope.select_target_open_turns()`
	# @used-by :meth:`Df.Harness.Arch.ReadOnlyTurnSpecification.ReadOnlyTurnSpecification.is_zero_code_writes_for_workspace()`
	# @used-by :meth:`Df.Harness.Arch.TriageIssuePolicy.TriageIssuePolicy.is_fatigued_for_workspace()`
	# @used-by :meth:`Df.Harness.Issue.EvidenceWorkspace.EvidenceWorkspace.record_issue_in_open_turns()`
	# @used-by :meth:`Df.Harness.Magento.DeployGuard.DeployGuard.__resolve_open_turns()`
	# @used-by :meth:`test_df_harness_s11_wave2c_cov_issues_b.DfHarnessS11Wave2CCovIssuesBTests.test_turn_auditor_scope_completeness_and_turn_scope_resolver()`
	# @used-by :meth:`test_df_harness_s11_wave2c_issues.DfHarnessS11Wave2CIssuesTests.test_issue_turn_lib_session_scope_and_pending_peers()`
	# @used-by :meth:`test_execution_receipts_issue_first.TestExecutionReceiptsIssueFirst.test_codex_and_antigravity_multihop_parent_resolution_and_builders()`
	# @used-by :meth:`test_opencode_metadata_and_arch.OpenCodeMetadataAndArchTests.test_05_turn_scope_resolver_opencode_multihop_case_insensitive_and_cycle_safe()`
	# @used-by :meth:`test_opencode_metadata_and_arch.OpenCodeMetadataAndArchTests.test_06_r2_cross_instance_and_empty_platform_resolution()`
	def select(self) -> tuple[list[Path], str, str]:
		from Df.Harness.lib.runtime_conversations import OPENCODE_SESSION_RE
		if not self.__active_cid:
			r = ([self.__open_files[0][0]], '', self.__active_plat or self.__open_files[0][1]) if 1 == len(self.__open_files) else ([], '', self.__active_plat)
		else:
			eff_plat = self.__active_plat or ('opencode' if OPENCODE_SESSION_RE.fullmatch(self.__active_cid) else '')
			targets = self.__match_open_by_cid(self.__active_cid)
			rec_cid = self.__active_cid
			if (not targets) and eff_plat in ('antigravity', 'codex', 'opencode'):
				parent_cid = TurnScopeResolver.resolve_primary_cid(eff_plat, self.__active_cid, env=self.__environ)
				if parent_cid and parent_cid.lower() != self.__active_cid.lower():
					targets = self.__match_open_by_cid(parent_cid)
					if targets:
						rec_cid = parent_cid
			if not targets:
				targets = self.__sole_untagged_open_turn()
			r = (targets, rec_cid, eff_plat)
		return r
