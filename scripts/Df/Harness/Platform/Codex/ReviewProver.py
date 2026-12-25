# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from typing import Any
from Df.Harness.Arch.RoundProofSliceSpecification import RoundProofSliceSpecification
# 2026-12-22 "Implement StrategistTracePolicy and cross-platform arch-pivot-input provenance": https://github.com/dmitry-ai/harness/issues/824
from Df.Harness.Arch.StrategistTracePolicy import StrategistTracePolicy
from Df.Harness.Platform.Codex.ExecutorMetadataReader import ExecutorMetadataReader
from Df.Harness.lib.codex_metadata import dfh_codex_assignment_source, dfh_codex_model, dfh_codex_review_inputs, dfh_codex_selection, dfh_codex_spawn
from Df.Harness.lib.codex_trace import dfh_codex_paths, dfh_codex_require_current_binding, dfh_codex_trace, dfh_extract_codex_target_subagents
from Df.Harness.lib.trace_common import dfh_parse_tool_args
from Df.Harness.lib.trace_review import dfh_build_native_review_proof
import hashlib
# 2026-11-26 "Move turn lifecycle subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/383
class ReviewProver:
	# 2026-12-14 "Propagate storage_root across platform review provers and verifiers": https://github.com/dmitry-ai/harness/issues/717
	# 2026-12-22 "Implement round-sliced platform ReviewProver and ProofVerifier contracts": https://github.com/dmitry-ai/harness/issues/818
	# @used-by :func:`agent_tools.platforms.codex.native_review_proof()`
	# @used-by :meth:`Df.Harness.Platform.Codex.ProofVerifier.ProofVerifier.run()`
	# @used-by :meth:`test_arch_m92_wt3a_platform_round_slice.ArchM92Wt3aPlatformRoundSliceTests.test_05_r3_fixes_codex_trailing_token_count_r1_survival_and_prompt_bounds()`
	# @used-by :meth:`test_arch_strategist_provenance.ArchStrategistProvenanceTests.test_05_antigravity_codex_and_opencode_provers_require_and_attach_strategist_pivot_inputs()`
	# @used-by :meth:`test_platform_review_storage_root.PlatformReviewStorageRootTests.test_02_codex_review_prover_and_verifier_split_session_and_storage_root()`
	def __init__(self, root, parent_id: str, reviewer_id: str, *, backend=None, instance=None, write: bool=True, wait_timeout: float=0.0, role: str='AA', storage_root=None, round_start_step: int | None=None, expected_final_step: int | None=None, expected_package_sha256: str | None=None, _ops: dict[str, Any] | None=None) -> None:
		self.__root = root
		self.__storage_root = storage_root
		self.__parent_id = parent_id
		self.__reviewer_id = reviewer_id
		self.__backend = backend
		self.__instance = instance
		self.__write = write
		self.__wait_timeout = wait_timeout
		self.__role = role
		self.__round_start_step = round_start_step
		self.__expected_final_step = expected_final_step
		self.__expected_package_sha256 = str(expected_package_sha256).strip() if expected_package_sha256 else None
		self.__ops = _ops or {}
	# 2026-12-08 "Implement TurnCompactionAdapter and DispatchAborter trace-defect duality": https://github.com/dmitry-ai/harness/issues/609
	# 2026-12-22 "Implement round-sliced platform ReviewProver and ProofVerifier contracts": https://github.com/dmitry-ai/harness/issues/818
	# @used-by :meth:`ReviewProver.run()`
	def __build_extra_fields(self, home, rows: list, meta: dict, assignment: str, child_model: dict, selection: dict, resolved_inst, *, final_index: int, rev_inputs: list[dict] | None=None) -> dict[str, Any]:
		eff_inputs = rev_inputs if None is not rev_inputs else dfh_codex_review_inputs(self.__storage_root or self.__root, rows, self.__parent_id, self.__reviewer_id, role=self.__role, round_start_step=self.__round_start_step, final_step=final_index, expected_package_sha256=self.__expected_package_sha256)
		exec_meta = RoundProofSliceSpecification.slice_executor_metadata(ExecutorMetadataReader(self.__root, self.__reviewer_id, role=self.__role, parent_id=self.__parent_id, backend=home, instance=resolved_inst, _ops=self.__ops).run(), final_step=final_index)
		if 'mismatch' == exec_meta['verification']['status']:
			raise ValueError('Observed reviewer model/effort differs from the native parent spawn selection')
		return {'native_profile_home': str(home), 'assignment_sha256': hashlib.sha256(assignment.encode('utf-8')).hexdigest(), 'assignment_source': dfh_codex_assignment_source(rows, meta, assignment), 'review_inputs': eff_inputs, 'observed_model': child_model, 'model_selection': selection, 'executor_metadata': exec_meta, 'model_verification': 'native child model/effort checked against actual parent spawn parameters', **RoundProofSliceSpecification.proof_extra_fields(self.__round_start_step, self.__expected_package_sha256)}
	# 2026-12-08 "Implement TurnCompactionAdapter and DispatchAborter trace-defect duality": https://github.com/dmitry-ai/harness/issues/609
	# 2026-12-22 "Implement round-sliced platform ReviewProver and ProofVerifier contracts": https://github.com/dmitry-ai/harness/issues/818
	# @used-by :meth:`ReviewProver.run()`
	# @used-by :meth:`test_arch_strategist_provenance.ArchStrategistProvenanceTests.test_05_antigravity_codex_and_opencode_provers_require_and_attach_strategist_pivot_inputs()`
	def __collect_arch_review_inputs(self, rows: list, matched: list[str], final_index: int | None=None) -> list[dict] | None:
		r: list[dict] | None = None
		# 2026-12-23 "Remove POLICY subagent role from pre-tool gates and provenance provers": https://github.com/dmitry-ai/harness/issues/856
		if StrategistTracePolicy.allows_target_repo_roots(self.__role):
			try:
				r = dfh_codex_review_inputs(self.__storage_root or self.__root, rows, self.__parent_id, self.__reviewer_id, role=self.__role, round_start_step=self.__round_start_step, final_step=final_index, expected_package_sha256=self.__expected_package_sha256)
				matched.extend((str(it['package']) for it in r if it.get('package')))
			except ValueError:
				r = None
		return r
	# 2026-12-22 "Implement round-sliced platform ReviewProver and ProofVerifier contracts": https://github.com/dmitry-ai/harness/issues/818
	# @used-by :meth:`ReviewProver.__round_text_blob()`
	@staticmethod
	def __extract_content_text(content: Any) -> str:
		if isinstance(content, str):
			r = content
		elif isinstance(content, list):
			r = '\n'.join((part['text'] for part in content if isinstance(part, dict) and isinstance(part.get('text'), str)))
		else:
			r = ''
		return r
	# 2026-12-22 "Implement round-sliced platform ReviewProver and ProofVerifier contracts": https://github.com/dmitry-ai/harness/issues/818
	# @used-by :meth:`ReviewProver.__collect_matched_prompts()`
	@classmethod
	def __round_text_blob(cls, round_rows: list) -> tuple[str, str]:
		final_ts = ''
		parts: list[str] = []
		for _, item in round_rows:
			if isinstance(item, dict):
				ts = str(item.get('timestamp') or '').strip()
				if ts:
					final_ts = ts
				pay = item.get('payload')
				if 'response_item' == item.get('type') and isinstance(pay, dict) and pay.get('type') in ('agent_message', 'message'):
					txt = cls.__extract_content_text(pay.get('content'))
					if txt:
						parts.append(txt)
		return ('\n'.join(parts), final_ts)
	# 2026-12-22 "Implement round-sliced platform ReviewProver and ProofVerifier contracts": https://github.com/dmitry-ai/harness/issues/818
	# @used-by :meth:`ReviewProver.__collect_matched_prompts()`
	@staticmethod
	def __prompt_in_round(msg_txt: str, p_ts: str, blob: str, start_ts: str, final_ts: str) -> bool:
		in_ts = bool(final_ts) and bool(p_ts) and p_ts <= final_ts and ((not start_ts) or p_ts > start_ts)
		return msg_txt.strip() in blob or in_ts
	# 2026-12-22 "Implement round-sliced platform ReviewProver and ProofVerifier contracts": https://github.com/dmitry-ai/harness/issues/818
	# @used-by :meth:`ReviewProver.run()`
	# @used-by :meth:`test_arch_m92_wt3a_platform_round_slice.ArchM92Wt3aPlatformRoundSliceTests.test_05_r3_fixes_codex_trailing_token_count_r1_survival_and_prompt_bounds()`
	def __collect_matched_prompts(self, parent_rows: list, assignment: str, round_rows: list | None=None, *, start_ts: str='') -> list[str]:
		sliced = None is not self.__round_start_step or None is not self.__expected_final_step
		matched = [assignment] if None is self.__round_start_step else []
		blob, final_ts = self.__round_text_blob(round_rows or []) if sliced else ('', '')
		for _, p_item in parent_rows:
			p_pay = p_item.get('payload', {}) if isinstance(p_item, dict) else {}
			if 'response_item' == p_item.get('type') and p_pay.get('type') in ('function_call', 'custom_tool_call') and str(p_pay.get('name') or '').endswith(('send_input', 'send_message')):
				p_args = p_pay.get('arguments', p_pay.get('input', {}))
				if self.__reviewer_id.lower() in dfh_extract_codex_target_subagents(p_args):
					parsed = dfh_parse_tool_args(p_args)
					msg_txt = parsed.get('message') or parsed.get('Message') or parsed.get('input')
					p_ts = str(p_item.get('timestamp') or '').strip()
					if isinstance(msg_txt, str) and msg_txt.strip() and ((not sliced) or self.__prompt_in_round(msg_txt, p_ts, blob, start_ts, final_ts)):
						matched.append(msg_txt)
		return matched
	# 2026-12-22 "Implement round-sliced platform ReviewProver and ProofVerifier contracts": https://github.com/dmitry-ai/harness/issues/818
	# @used-by :meth:`ReviewProver.__validate_child_source()`
	def __select_final_event(self, rows: list) -> tuple[int, dict]:
		sliced = RoundProofSliceSpecification.slice_codex_rows(rows, round_start_step=self.__round_start_step, final_step=self.__expected_final_step)
		events = [(i, item['payload']) for i, item in sliced if 'event_msg' == item.get('type')]
		target = next((ev for ev in events if ev[0] == self.__expected_final_step), None) if None is not self.__expected_final_step else (events[-1] if events else None)
		if None is target or 'task_complete' != target[1].get('type') or (not target[1].get('last_agent_message', '').strip()):
			raise ValueError('Codex reviewer has no completed final native turn')
		return target
	# @used-by :meth:`ReviewProver.run()`
	def __validate_child_source(self, child_row: dict, rows: list) -> tuple[dict, dict, int, dict]:
		meta = rows[0][1]['payload']
		source = meta.get('source')
		if not isinstance(source, dict):
			raise ValueError('Native Codex reviewer is not a spawned child')
		spawn = source.get('subagent', {}).get('thread_spawn', {})
		if self.__parent_id == self.__reviewer_id or spawn.get('parent_thread_id') != self.__parent_id:
			raise ValueError('Codex source does not establish this parent/child relationship')
		if child_row.get('agent_path') and child_row['agent_path'] != spawn.get('agent_path'):
			raise ValueError('Codex child database and session source disagree')
		final_idx, final_ev = self.__select_final_event(rows)
		return (meta, spawn, final_idx, final_ev)
	# @used-by :func:`agent_tools.platforms.codex.native_review_proof()`
	# @used-by :meth:`Df.Harness.Platform.Codex.ProofVerifier.ProofVerifier.run()`
	# @used-by :meth:`test_platform_review_storage_root.PlatformReviewStorageRootTests.test_02_codex_review_prover_and_verifier_split_session_and_storage_root()`
	def run(self) -> dict[str, Any]:
		paths = dfh_codex_paths(self.__backend, profile=self.__instance, conversation_id=self.__reviewer_id or self.__parent_id, platform_settings_fn=self.__ops.get('platform_settings'), settings_fn=self.__ops.get('settings'))
		home = paths['home']
		_, parent_path, _, parent_rows = dfh_codex_trace(home, self.__parent_id, paths=paths, platform_settings_fn=self.__ops.get('platform_settings'), settings_fn=self.__ops.get('settings'))
		child_row, path, raw, rows = dfh_codex_trace(home, self.__reviewer_id, paths=paths, platform_settings_fn=self.__ops.get('platform_settings'), settings_fn=self.__ops.get('settings'))
		meta, spawn, final_index, final = self.__validate_child_source(child_row, rows)
		invocation = dfh_codex_spawn(parent_rows, meta)
		dfh_codex_require_current_binding(self.__root, self.__parent_id, backend=home, rows=parent_rows, until=invocation[0], role=self.__role, platform_settings_fn=self.__ops.get('platform_settings'), settings_fn=self.__ops.get('settings'))
		selection, child_model = (dfh_codex_selection(parent_rows, meta, invocation), dfh_codex_model(RoundProofSliceSpecification.slice_codex_rows(rows, final_step=final_index)))
		if child_model['model'] != selection['model'] or (None is not selection['effort'] and child_model['effort'] != selection['effort']):
			raise ValueError('Observed reviewer model/effort differs from the native parent spawn selection')
		assignment = invocation[2].get('message')
		if not isinstance(assignment, str) or (not assignment.strip()):
			raise ValueError('Native parent reviewer assignment is unavailable')
		round_rows = RoundProofSliceSpecification.slice_codex_rows(rows, round_start_step=self.__round_start_step, final_step=final_index)
		matched = self.__collect_matched_prompts(parent_rows, assignment, round_rows, start_ts=next((str(it.get('timestamp') or '').strip() for idx, it in rows if idx == self.__round_start_step and isinstance(it, dict)), '') if None is not self.__round_start_step else '')
		rev_inputs = self.__collect_arch_review_inputs(rows, matched, final_index)
		sliced_raw = RoundProofSliceSpecification.slice_codex_raw_bytes(raw, round_start_step=self.__round_start_step, final_step=final_index, last_parsed_step=rows[-1][0], legacy_full_raw=None is self.__round_start_step and (not self.__expected_package_sha256))
		resolved_inst = paths['instance'] or self.__instance
		return dfh_build_native_review_proof(self.__root, 'codex-ui', self.__parent_id, self.__reviewer_id, spawn.get('agent_path'), path, parent_path, sliced_raw, final_index, final['last_agent_message'], matched, round_rows, diff_error='Existing Codex proof differs; preserve both versions', extra_fields_fn=lambda: self.__build_extra_fields(home, rows, meta, assignment, child_model, selection, resolved_inst, final_index=final_index, rev_inputs=rev_inputs), write=self.__write, role=self.__role, storage_root=self.__storage_root)
