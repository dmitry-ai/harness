# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
# 2026-12-08 "Implement leaf review contracts and non-waivable ReviewPromptPreToolGate": https://github.com/dmitry-ai/harness/issues/632
# 2026-12-22 "Implement ReviewerIsolationPreToolGate and Tier-0 anti-strawman enforcement": https://github.com/dmitry-ai/harness/issues/816
from Df.Harness.Arch.ReviewerCallFilter import ReviewerCallFilter
# 2026-12-22 "Implement StrategistTracePolicy and cross-platform arch-pivot-input provenance": https://github.com/dmitry-ai/harness/issues/824
from Df.Harness.Arch.StrategistTracePolicy import StrategistTracePolicy
from Df.Harness.Review.PromptBiasSpecification import PromptBiasSpecification
from Df.Harness.lib.path_resolve import dfh_project_paths
from Df.Harness.lib.path_template import dfh_is_linked
from Df.Harness.lib.proof_metadata import dfh_executor_metadata_equivalent, dfh_reuse_equivalent_proof
from Df.Harness.lib.request_binding import dfh_native_project_fields
from Df.Harness.lib.storage import dfh_write_immutable_bytes
from Df.Harness.lib.trace_common import dfh_parse_tool_args
from agent_tools.research import json_data
import hashlib
import json
import re
# 2026-11-26 "Move turn lifecycle subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/383
# 2026-11-28 "Recognize cross-repo approved arch-auditor receipts in Enforcement.verify_staged": https://github.com/dmitry-ai/harness/issues/467
# 2026-12-08 "Implement TurnCompactionAdapter and DispatchAborter trace-defect duality": https://github.com/dmitry-ai/harness/issues/609
_ARCH_PKG_RE = re.compile(r'arch-reviews[/\\]packages[/\\]([A-Za-z0-9._-]+\.json)')
# 2026-12-22 "Implement StrategistTracePolicy and cross-platform arch-pivot-input provenance": https://github.com/dmitry-ai/harness/issues/824
# @used-by :func:`_arch_target_repo_roots()`
def _arch_index_packages(arch_dir: Path) -> tuple[bool, set[str]]:
	idx_raw = arch_dir / 'index.json'
	if (not idx_raw.exists()) or dfh_is_linked(idx_raw):
		r: tuple[bool, set[str]] = (not idx_raw.exists(), set())
	else:
		try:
			r = StrategistTracePolicy.index_package_digests(json.loads(idx_raw.resolve().read_text(encoding='utf-8')))
		except (OSError, ValueError):
			r = (False, set())
	return r
# 2026-12-14 "Propagate storage_root across platform review provers and verifiers": https://github.com/dmitry-ai/harness/issues/717
# @used-by :func:`dfh_review_trace_defects()`
def _arch_target_repo_roots(root: Path, prompts, *, storage_root: Path | None=None) -> tuple[Path, ...]:
	project_root = Path(root).resolve()
	pkg_root = Path(storage_root).resolve() if None is not storage_root else project_root
	daily_root = next((p for p in project_root.parents if 'daily' == p.name), project_root.parent)
	arch_dir = dfh_project_paths(pkg_root, exact_root=True).data_dir / 'arch-reviews'
	pkgs_dir = arch_dir / 'packages'
	idx_ok, idx_pkgs = _arch_index_packages(arch_dir)
	out: list[Path] = []
	if idx_ok and (not dfh_is_linked(pkgs_dir)) and pkgs_dir.is_dir():
		pkgs_res = pkgs_dir.resolve()
		names = {m.group(1) for p in (prompts or ()) if isinstance(p, str) for m in _ARCH_PKG_RE.finditer(p)}
		for name in sorted(names):
			raw_repo = _read_verified_package_repo(pkgs_dir / name, pkgs_res, idx_pkgs)
			if None is not raw_repo:
				out.extend(_validated_target_roots(raw_repo, project_root, daily_root))
	return tuple(dict.fromkeys(out))
# @used-by :func:`_validated_target_roots()`
def _enclosing_target_root(raw_target: Path) -> Path | None:
	parts = raw_target.parts
	if 4 <= len(parts) and ('\u2c0f', '\u227b', '\u2655', '\u26ef') == parts[-4:]:
		r: Path | None = raw_target.parents[3]
	elif 5 <= len(raw_target.parents) and 'worktrees' == raw_target.parent.name and 'data' == raw_target.parents[1].name and '\ua616' == raw_target.parents[2].name and '_' == raw_target.parents[3].name:
		r = raw_target.parents[4]
	elif 4 <= len(raw_target.parents) and 'worktrees' == raw_target.parent.name and 'data' == raw_target.parents[1].name and '\ua616' == raw_target.parents[2].name:
		r = raw_target.parents[3]
	elif 'code' == raw_target.name and (raw_target.parent / '_').is_dir():
		r = raw_target.parent
	else:
		r = None
	return r
# @used-by :func:`_arch_target_repo_roots()`
def _read_verified_package_repo(cand: Path, pkgs_res: Path, idx_pkgs: set[str]) -> str | None:
	r: str | None = None
	if (not dfh_is_linked(cand)) and cand.is_file():
		res = cand.resolve()
		if res.is_relative_to(pkgs_res):
			try:
				raw = res.read_bytes()
				sha = hashlib.sha256(raw).hexdigest()
				# 2026-12-22 "Implement StrategistTracePolicy and cross-platform arch-pivot-input provenance": https://github.com/dmitry-ai/harness/issues/824
				if StrategistTracePolicy.package_stem_matches_sha(res.stem, sha) and ((not idx_pkgs) or sha in idx_pkgs):
					val = json.loads(raw.decode('utf-8')).get('target_repo')
					r = val.strip() if isinstance(val, str) and val.strip() else None
			except (OSError, ValueError):
				r = None
	return r
# @used-by :func:`_arch_target_repo_roots()`
# @used-by :meth:`Df.Harness.Gate.ReviewerIsolationPreToolGate.ReviewerIsolationPreToolGate.__active_package_target_roots()`
def _validated_target_roots(raw_repo: str, project_root: Path, daily_root: Path) -> list[Path]:
	raw_p = Path(raw_repo)
	out: list[Path] = []
	if not dfh_is_linked(raw_p):
		try:
			res = raw_p.resolve()
		except OSError:
			res = None
		if None is not res and res.is_dir() and (res / '.git').exists() and res != daily_root and (not project_root.is_relative_to(res)):
			out.append(res)
			enc = _enclosing_target_root(raw_p)
			if None is not enc and (not dfh_is_linked(enc)):
				enc_res = enc.resolve()
				if enc_res != daily_root and (not project_root.is_relative_to(enc_res)):
					out.append(enc_res)
	return out
# @used-by :func:`_iter_normalized_tool_calls()`
def _ag_calls_from_row(rows_list: list, pos: int, row: dict) -> list[tuple]:
	calls = [c for c in (row.get('tool_calls') if isinstance(row.get('tool_calls'), list) else ()) if isinstance(c, dict)]
	nxt_texts: list[str] = []
	for nxt in rows_list[pos + 1:pos + max(4, len(calls) + 2)]:
		if not (isinstance(nxt, dict) and 'GENERIC' == nxt.get('type')):
			break
		nxt_texts.append(str(nxt.get('content') or ''))
	r: list[tuple] = []
	for idx, call in enumerate(calls):
		# 2026-12-22 "Implement ReviewerIsolationPreToolGate and Tier-0 anti-strawman enforcement": https://github.com/dmitry-ai/harness/issues/816
		if not ReviewerCallFilter.is_ag_call_denied(call, nxt_texts, call_idx=idx, call_count=len(calls)):
			args = dfh_parse_tool_args(call.get('args', {}))
			r.append((str(call.get('name') or ''), args, str(args.get('CommandLine') or ''), nxt_texts))
	return r
# @used-by :func:`dfh_partial_candidate_read_issues()`
def _check_candidate_read_coverage(info: dict) -> str | None:
	r: str | None = None
	if not info['full_read'] and info['intervals']:
		total = info['total_lines']
		merged = _merge_line_intervals(info['intervals'])
		min_s, max_e = (merged[0][0], merged[-1][1])
		name = info['path'].name
		if 0 == total and (1 < len(merged) or (100 >= max_e and 1 == min_s)):
			r = f'reviewer performed a partial/truncated read of candidate response {name} (lines {min_s}-{max_e})'
		elif 0 < total and (1 < len(merged) or 1 < min_s or max_e < total):
			detail = f'non-contiguous intervals {merged} of {total}' if 1 < len(merged) else f'lines {min_s}-{max_e} of {total}'
			r = f'reviewer performed a partial/truncated read of candidate response {name} ({detail})'
	return r
# @used-by :func:`dfh_reviewer_isolation_issues()`
# @used-by :meth:`test_tdd_receipts_and_command_consumers.TestTddReceiptsAndCommandConsumers.test_cdp_bypass_trace_review_and_gate_consumers_quine_safe()`
def _check_isolation_call(project_root: Path, daily_root: Path, name: str, args: dict, raw_cmd: str, extra_allowed_roots: tuple[Path, ...]=()) -> list[str]:
	r: list[str] = []
	# 2026-12-12 "Implement OpenCode review provenance and platform adapter modules": https://github.com/dmitry-ai/harness/issues/689
	if name in ('edit', 'edit_file', 'multi_replace_file_content', 'patch', 'replace_file_content', 'write', 'write_file', 'write_to_file') or name.endswith(('write_file', 'edit_file', 'write_to_file', 'apply_patch')) or 'apply_patch' in name:
		r.append(f'reviewer called mutating tool {name}')
	if name in ('exec', 'shell') or name.endswith(('run_command', 'exec_command')):
		cmd_text = raw_cmd or str(args.get('CommandLine') or args.get('cmd') or args.get('command') or '')
		if _is_file_writing_isolation_cmd(cmd_text):
			r.append('reviewer executed a file-writing command or ad-hoc generator script')
	for key in ('AbsolutePath', 'Path', 'TargetFile', 'DirectoryPath', 'SearchPath', 'Cwd', 'path', 'workdir'):
		val = args.get(key)
		if isinstance(val, str) and val.strip():
			from agent_tools.project_rename_state import find_sibling_project_path
			sib = find_sibling_project_path(val, project_root, daily_root, extra_allowed_roots=extra_allowed_roots)
			if None is not sib:
				r.append(f'reviewer accessed sibling project path {sib}')
	return r
# @used-by :func:`_iter_normalized_tool_calls()`
def _codex_calls_from_row(row: dict) -> list[tuple]:
	pay = row.get('payload') if isinstance(row.get('payload'), dict) else {}
	r: list[tuple] = []
	if pay.get('type') in ('function_call', 'custom_tool_call'):
		raw_in = pay.get('arguments', pay.get('input', {}))
		raw_cmd = raw_in if isinstance(raw_in, str) else json.dumps(raw_in, ensure_ascii=False)
		r.append((str(pay.get('name') or ''), dfh_parse_tool_args(raw_in), raw_cmd, []))
	return r
# @used-by :func:`dfh_partial_candidate_read_issues()`
def _collect_candidate_read(root_resolved: Path, args: dict, nxt_texts: list[str], candidate_reads: dict[str, dict]) -> None:
	raw_path = str(args.get('AbsolutePath') or args.get('Path') or args.get('TargetFile') or args.get('path') or '').strip()
	norm_p = raw_path.replace('\\', '/').lower()
	is_cand = bool(raw_path) and (norm_p.endswith(('/answer.md', '/candidate.md')) or '/reviews/candidates/' in norm_p or ('/data/scratch/' in norm_p and ('answer' in Path(norm_p).name or 'candidate' in Path(norm_p).name)))
	if is_cand:
		try:
			p_obj = Path(raw_path)
			rp = p_obj.resolve() if p_obj.is_absolute() else (root_resolved / p_obj).resolve()
		except OSError:
			rp = Path(raw_path)
		entry = candidate_reads.setdefault(rp.as_posix().lower(), {'path': rp, 'intervals': [], 'full_read': False, 'total_lines': 0})
		_update_candidate_read_entry(entry, rp, args, nxt_texts)
# 2026-12-07 "Implement PytestReceiptPlugin and migrate remaining command consumers to CommandParser": https://github.com/dmitry-ai/harness/issues/566
# 2026-12-22 "Implement ReviewerIsolationPreToolGate and Tier-0 anti-strawman enforcement": https://github.com/dmitry-ai/harness/issues/816
# @used-by :func:`_check_isolation_call()`
def _is_file_writing_isolation_cmd(cmd_text: str) -> bool:
	return ReviewerCallFilter.is_unsafe_reviewer_command(cmd_text)
# @used-by :func:`dfh_partial_candidate_read_issues()`
# @used-by :func:`dfh_reviewer_isolation_issues()`
def _iter_normalized_tool_calls(rows):
	rows_list = rows if isinstance(rows, list) else []
	for pos, entry in enumerate(rows_list):
		row = entry[1] if isinstance(entry, tuple) and 2 == len(entry) else entry
		if isinstance(row, dict):
			yield from (_codex_calls_from_row(row) if 'response_item' == row.get('type') else _ag_calls_from_row(rows_list, pos, row))
# @used-by :func:`_check_candidate_read_coverage()`
# @used-by :meth:`test_df_harness_s11_wave2d_platform_cov.DfHarnessS11Wave2dPlatformCovTests.test_trace_effects_review_and_clarifications()`
def _merge_line_intervals(intervals: list) -> list[list[int]]:
	r: list[list[int]] = []
	for s_val, e_val in sorted(intervals):
		if not r or r[-1][1] + 1 < s_val:
			r.append([s_val, e_val])
		else:
			r[-1][1] = max(r[-1][1], e_val)
	return r
# 2026-12-12 "Implement OpenCode review provenance and platform adapter modules": https://github.com/dmitry-ai/harness/issues/689
# @used-by :func:`_update_candidate_read_entry()`
def _parse_int_or_none(value) -> int | None:
	if isinstance(value, int) and (not isinstance(value, bool)):
		r: int | None = value
	elif isinstance(value, str) and value.isdigit():
		r = int(value)
	else:
		r = None
	return r
# @used-by :func:`_collect_candidate_read()`
def _update_candidate_read_entry(entry: dict, rp: Path, args: dict, nxt_texts: list[str]) -> None:
	if rp.is_file():
		try:
			entry['total_lines'] = max(entry['total_lines'], len(rp.read_text(encoding='utf-8', errors='replace').splitlines()))
		except OSError:
			pass
	for txt in nxt_texts:
		m_tl = re.search('Total Lines:\\s*(\\d+)', txt)
		if m_tl:
			entry['total_lines'] = max(entry['total_lines'], int(m_tl.group(1)))
	start_ln, end_ln = (args.get('StartLine', args.get('offset')), args.get('EndLine', args.get('limit')))
	if None is start_ln and None is end_ln:
		entry['full_read'] = True
	else:
		s_val = _parse_int_or_none(start_ln) or 1
		raw_end = _parse_int_or_none(end_ln)
		e_val = (s_val + raw_end - 1 if 'EndLine' not in args and 'limit' in args else raw_end) if None is not raw_end else max(entry['total_lines'], 800)
		entry['intervals'].append((s_val, e_val))
# 2026-12-14 "Propagate storage_root across platform review provers and verifiers": https://github.com/dmitry-ai/harness/issues/717
# @used-by :meth:`Df.Harness.Platform.Antigravity.ReviewProver.ReviewProver.run()`
# @used-by :meth:`Df.Harness.Platform.Codex.ReviewProver.ReviewProver.run()`
# @used-by :meth:`Df.Harness.Platform.OpenCode.ReviewProver.ReviewProver.run()`
# @used-by :meth:`test_arch_review_cli.ArchReviewCliTests.test_build_native_review_proof_forwards_arch_role_on_bare_workspace()`
# @used-by :meth:`test_arch_strategist_provenance.ArchStrategistProvenanceTests.test_02_trace_review_enforces_envelope_and_grants_pivot_target_repo_access()`
# @used-by :meth:`test_cross_repo_arch_audit.CrossRepoArchAuditTests.test_arch_role_allows_downward_target_repo_only_and_blocks_ancestors_and_aa()`
# @used-by :meth:`test_policy_provenance_and_circuit_breaker.PolicyProvenanceAndCircuitBreakerTests.test_05_bare_workspace_policy_identity_role_guard_and_strict_types()`
def dfh_build_native_review_proof(root, surface: str, parent_id: str, reviewer_id: str, agent_name: str, log_path, parent_log, raw_log_bytes: bytes, final_step, final_text: str, matched_prompts, rows, *, diff_error: str='Existing reviewer proof changed; preserve both and recheck native progress', extra_fields_fn=None, write: bool=True, role: str='AA', storage_root=None) -> dict:
	# 2026-12-08 "Implement TurnCompactionAdapter and DispatchAborter trace-defect duality": https://github.com/dmitry-ai/harness/issues/609
	sess, eff_store = (Path(root).resolve(), Path(storage_root).resolve() if None is not storage_root else Path(root).resolve())
	bias_issues, isolation_issues = dfh_review_trace_defects(sess, matched_prompts, rows, role=role, storage_root=eff_store)
	if bias_issues:
		raise ValueError('Reviewer prompt biases verdict or omits negative schema outcomes: ' + '; '.join(bias_issues))
	if isolation_issues:
		raise ValueError('Independent reviewer isolation violated: ' + '; '.join(isolation_issues))
	extra = extra_fields_fn() if None is not extra_fields_fn else {}
	digest = hashlib.sha256(raw_log_bytes).hexdigest()
	sess_extra = {'session_root': sess.as_posix(), 'storage_root': eff_store.as_posix()} if eff_store != sess else {}
	proof = {'surface': surface, 'parent_id': parent_id, 'reviewer_id': reviewer_id, 'agent_name': agent_name, 'status': 'completed', 'native_log': str(log_path), 'parent_log': str(parent_log), 'native_log_sha256': digest, 'final_step': final_step, 'final_response_sha256': hashlib.sha256(final_text.encode('utf-8')).hexdigest(), 'final_response': final_text, **dfh_native_project_fields(eff_store, role=role), **sess_extra, **extra}
	return dfh_persist_review_proof(eff_store, reviewer_id, digest, final_text, proof, write=write, diff_error=diff_error)
# 2026-12-08 "Implement leaf review contracts and non-waivable ReviewPromptPreToolGate": https://github.com/dmitry-ai/harness/issues/632
# @used-by :meth:`test_review_prompt_gate.ReviewPromptGateTests.test_05_trace_review_delegates_role_scoped_bias_checks()`
def dfh_collect_prompt_bias_issues(prompts, *, review_kind: str='upwork') -> list[str]:
	return PromptBiasSpecification(review_kind=review_kind).collect_issues(prompts)
# @used-by :func:`Df.Harness.lib.ag_inputs.dfh_native_requests()`
# @used-by :func:`Df.Harness.lib.codex_trace.dfh_codex_native_requests()`
# @used-by :func:`Df.Harness.lib.oc_db.dfh_oc_native_requests()`
def dfh_current_turn_requests(selected, conversation_id: str, surface: str, error_msg: str, *, id_fmt: str='{cid}-{idx}', extra=None) -> list[dict]:
	if not selected:
		raise ValueError(error_msg)
	meta = extra or {}
	return [{'id': id_fmt.format(cid=conversation_id, idx=index), 'text': text, 'native_conversation_id': conversation_id, 'native_step': index, 'surface': surface, **meta, 'project_binding': binding} for index, text, binding in selected]
# @used-by :meth:`Df.Harness.Arch.RoundProofSliceSpecification.RoundProofSliceSpecification.__recompute_list_meta()`
# @used-by :meth:`Df.Harness.Platform.Antigravity.ExecutorMetadataReader.ExecutorMetadataReader.run()`
# @used-by :meth:`Df.Harness.Platform.Codex.ExecutorMetadataReader.ExecutorMetadataReader.run()`
# @used-by :meth:`Df.Harness.Platform.OpenCode.ExecutorMetadataReader.ExecutorMetadataReader.run()`
def dfh_finalize_executor_checks(surface: str, role: str, conversation_id: str, parent_id, requested: dict, observed: dict, history, sources, detail: str, *, force_model_mismatch: bool=False) -> dict:
	checks = {key: 'unverified' if not requested.get(key) or (not observed.get(key)) else ('verified' if requested[key] == observed[key] else 'mismatch') for key in ('model', 'effort')}
	if force_model_mismatch:
		checks['model'] = 'mismatch'
	status = 'mismatch' if 'mismatch' in checks.values() else ('verified' if {'verified'} == set(checks.values()) else 'unverified')
	return {'schema_version': 1, 'surface': surface, 'role': role, 'conversation_id': conversation_id, 'parent_id': parent_id, 'requested': requested, 'observed': observed, 'observation_history': history, 'metadata_sources': sources, 'verification': {'status': status, **checks, 'detail': detail}}
# @used-by :meth:`Df.Harness.Platform.Antigravity.ToolTraceReader.ToolTraceReader.__extract_step_event()`
# @used-by :meth:`Df.Harness.Platform.Codex.ToolTraceReader.ToolTraceReader.__build_call_event()`
# @used-by :meth:`Df.Harness.Platform.OpenCode.ToolTraceReader.ToolTraceReader.__build_event()`
def dfh_make_tool_trace_event(event_id: str, step, output_step, name: str, arguments, result, successful: bool, created_at, completed_at, sha_payload, *, namespace=None) -> dict:
	r = {'id': event_id, 'step': step, 'output_step': output_step, 'name': name, 'arguments': arguments, 'result': result, 'successful': successful, 'created_at': created_at, 'completed_at': completed_at, 'native_event_sha256': hashlib.sha256(json_data(sha_payload)).hexdigest()}
	if None is not namespace:
		r['namespace'] = namespace
	return r
# @used-by :func:`Df.Harness.lib.trace_effects.dfh_collect_subagent_bfs()`
# @used-by :func:`dfh_reviewer_isolation_issues()`
# @used-by :meth:`test_df_harness_s11_wave2d_platform_cov.DfHarnessS11Wave2dPlatformCovTests.test_trace_effects_review_and_clarifications()`
def dfh_partial_candidate_read_issues(project_root: Path, rows: list) -> list[str]:
	candidate_reads: dict[str, dict] = {}
	root_resolved = Path(project_root).resolve()
	for name, args, _, nxt_texts in _iter_normalized_tool_calls(rows):
		# 2026-12-12 "Implement OpenCode review provenance and platform adapter modules": https://github.com/dmitry-ai/harness/issues/689
		if 'read' == name or name.endswith(('view_file', 'read_file')):
			_collect_candidate_read(root_resolved, args, nxt_texts, candidate_reads)
	r: list[str] = []
	for info in candidate_reads.values():
		err = _check_candidate_read_coverage(info)
		if None is not err:
			r.append(err)
	return r
# @used-by :func:`dfh_build_native_review_proof()`
# @used-by :meth:`test_reused_reviewer_and_metadata_drift_m5.ReusedReviewerAndMetadataDriftM5Tests.test_tolerates_monotonic_same_model_metadata_append_and_rejects_model_change()`
# @used-by :meth:`test_reused_reviewer_and_metadata_drift_m5.ReusedReviewerAndMetadataDriftM5Tests.test_verify_native_proof_accepts_reused_reviewer_send_message_and_rejects_self_mention()`
def dfh_persist_review_proof(root, reviewer_id: str, digest: str, final_text: str, proof: dict, *, write: bool=True, diff_error: str='Existing reviewer proof changed; preserve both and recheck native progress') -> dict:
	pp = dfh_project_paths(root, exact_root=True)
	root_p = pp.root
	target = pp.evidence_dir / 'Reviews' / f'{reviewer_id}-{digest[:16]}-native.json'
	authored = target.with_name(target.stem + '-authored.txt')
	proof['authored_response'] = authored.relative_to(root_p).as_posix() if authored.is_relative_to(root_p) else authored.as_posix()
	if write:
		dfh_write_immutable_bytes(authored, final_text.encode('utf-8'), diff_error='Immutable native authored response differs')
		reused = dfh_reuse_equivalent_proof(target, proof)
		if None is not reused:
			proof = reused
		else:
			dfh_write_immutable_bytes(target, json_data(proof), diff_error=diff_error)
	return {'proof': target.relative_to(root_p).as_posix() if target.is_relative_to(root_p) else target.as_posix(), **proof}
# 2026-12-08 "Implement leaf review contracts and non-waivable ReviewPromptPreToolGate": https://github.com/dmitry-ai/harness/issues/632
# @used-by :meth:`test_review_prompt_gate.ReviewPromptGateTests.test_05_trace_review_delegates_role_scoped_bias_checks()`
# @used-by :meth:`test_schema_help_facade.SchemaHelpFacadeTests.test_03_review_topic_leaf_import_isolation_and_prompt_bias_zero()`
# @used-by :meth:`test_upwork_workflow_roundtrip_and_cold_budget.UpworkWorkflowRoundtripAndColdBudgetTests.test_01_producer_consumer_roundtrip_review_contracts_and_validator()`
def dfh_prompt_bias_issues(prompt_text, *, review_kind: str='upwork') -> list[str]:
	return PromptBiasSpecification(review_kind=review_kind).issues(prompt_text)
# @used-by :func:`Df.Harness.lib.ag_inputs.dfh_require_current_binding()`
# @used-by :func:`Df.Harness.lib.codex_trace.dfh_codex_require_current_binding()`
# @used-by :func:`Df.Harness.lib.oc_db.dfh_oc_require_current_binding()`
def dfh_require_turn_binding(selected, active, r, error_msg: str):
	if not selected or (not active):
		raise ValueError(error_msg)
	return r
# 2026-12-08 "Implement TurnCompactionAdapter and DispatchAborter trace-defect duality": https://github.com/dmitry-ai/harness/issues/609
# 2026-12-08 "Implement leaf review contracts and non-waivable ReviewPromptPreToolGate": https://github.com/dmitry-ai/harness/issues/632
# 2026-12-22 "Implement StrategistTracePolicy and cross-platform arch-pivot-input provenance": https://github.com/dmitry-ai/harness/issues/824
# @used-by :func:`dfh_build_native_review_proof()`
# @used-by :meth:`Df.Harness.Arch.DispatchAborter.DispatchAborter.__verify_crashed_antigravity()`
# @used-by :meth:`Df.Harness.Arch.DispatchAborter.DispatchAborter.__verify_crashed_codex()`
# @used-by :meth:`Df.Harness.Arch.OpenCodeCrashVerifier.OpenCodeCrashVerifier.verify_crashed()`
# @used-by :meth:`test_arch_convergence_contracts.ArchConvergenceContractsTests.test_04_dispatch_aborter_antigravity_trace_defect_duality()`
# @used-by :meth:`test_arch_strategist_provenance.ArchStrategistProvenanceTests.test_02_trace_review_enforces_envelope_and_grants_pivot_target_repo_access()`
# @used-by :meth:`test_arch_strategist_provenance.ArchStrategistProvenanceTests.test_06_antigravity_system_message_unwrap_and_live_pretool_isolation_parity()`
# @used-by :meth:`test_review_prompt_gate.ReviewPromptGateTests.test_05_trace_review_delegates_role_scoped_bias_checks()`
def dfh_review_trace_defects(root, prompts, rows, *, role: str='AA', storage_root=None) -> tuple[list[str], list[str]]:
	extra_roots = _arch_target_repo_roots(root, prompts, storage_root=storage_root) if StrategistTracePolicy.allows_target_repo_roots(role) else ()
	return (StrategistTracePolicy.prompt_defects(prompts, role=role), dfh_reviewer_isolation_issues(root, rows, extra_allowed_roots=extra_roots))
# @used-by :func:`dfh_review_trace_defects()`
# @used-by :meth:`Df.Harness.Platform.TraceAnalyzer.TraceAnalyzer.run()`
# @used-by :meth:`test_arch_m92_wt2_isolation_gate.ArchM92Wt2IsolationGateTests.test_02_reviewer_call_filter_envelopes_anti_spoof_and_multi_call_rows()`
# @used-by :meth:`test_finalized_project_contract.FinalizedProjectContractTests.test_rename_project_preserves_all_seven_stages_config_journal_handoff_and_review_lineage()`
# @used-by :meth:`test_issue45_to_48.Issue45To48Tests.test_issue47_partial_candidate_read_blocked()`
# @used-by :meth:`test_project_rename.ProjectRenameTests.test_rename_preserves_launcher_handoff_reg_hash_and_review_lineage()`
def dfh_reviewer_isolation_issues(root, rows, *, extra_allowed_roots: tuple[Path, ...]=()) -> list[str]:
	project_root = Path(root).resolve()
	daily_root = next((p for p in project_root.parents if 'daily' == p.name), project_root.parent)
	r: list[str] = []
	for name, args, raw_cmd, _ in _iter_normalized_tool_calls(rows):
		r.extend(_check_isolation_call(project_root, daily_root, name, args, raw_cmd, extra_allowed_roots))
	r.extend(dfh_partial_candidate_read_issues(project_root, rows))
	return r
# @used-by :meth:`Df.Harness.Platform.Antigravity.ProofVerifier.ProofVerifier.run()`
# @used-by :meth:`Df.Harness.Platform.Codex.ProofVerifier.ProofVerifier.run()`
# @used-by :meth:`Df.Harness.Platform.OpenCode.ProofVerifier.ProofVerifier.run()`
# @used-by :meth:`test_df_harness_s11_wave2d_platform_cov.DfHarnessS11Wave2dPlatformCovTests.test_trace_effects_review_and_clarifications()`
# @used-by :meth:`test_reused_reviewer_and_metadata_drift_m5.ReusedReviewerAndMetadataDriftM5Tests.test_tolerates_monotonic_same_model_metadata_append_and_rejects_model_change()`
def dfh_verify_review_proof_core(root, native: dict, r: dict, fields, *, trace_error: str='Review proof differs from the current native trace', identity_error: str='Review proof has a different explicit project identity', allow_legacy_generation_model: bool=False, storage_root=None) -> dict:
	for field in fields:
		if native.get(field) != r.get(field):
			raise ValueError(trace_error)
	if 'client_text_workspace' == r['project_kind'] or any((key in native for key in ('project_id', 'project_kind'))):
		for key in ('project_id', 'project_kind'):
			if native.get(key) != r.get(key):
				raise ValueError(identity_error)
	authored = Path(storage_root or root) / r['authored_response']
	if authored.exists() and hashlib.sha256(authored.read_bytes()).hexdigest() != r['final_response_sha256']:
		raise ValueError('Immutable native authored reviewer response changed')
	if 'executor_metadata' in native and (not dfh_executor_metadata_equivalent(native['executor_metadata'], r.get('executor_metadata'), allow_legacy_generation_model=allow_legacy_generation_model)):
		raise ValueError('Native executor metadata differs from saved reviewer proof')
	return r
