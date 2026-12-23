# 2026-12-12 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import Any
from Df.Harness.Arch.RoundProofSliceSpecification import RoundProofSliceSpecification
# 2026-12-22 "Implement StrategistTracePolicy and cross-platform arch-pivot-input provenance": https://github.com/dmitry-ai/harness/issues/824
from Df.Harness.Arch.StrategistTracePolicy import StrategistTracePolicy
from Df.Harness.Platform.OpenCode.ExecutorMetadataReader import ExecutorMetadataReader
from Df.Harness.lib.oc_db import dfh_oc_extract_subagent_session_ids, dfh_oc_part_output_text, dfh_oc_paths, dfh_oc_require_current_binding, dfh_oc_session_messages_and_parts
from Df.Harness.lib.path_resolve import dfh_load_registry, dfh_same_project_root
from Df.Harness.lib.path_schema import dfh_canonicalize_root_dir
# 2026-12-12 "Recover truncated OpenCode shell review-input receipts in ReviewProver": https://github.com/dmitry-ai/harness/issues/694
from Df.Harness.lib.path_template import dfh_is_linked
from Df.Harness.lib.storage import dfh_iter_embedded_json_objects
from Df.Harness.lib.trace_review import dfh_build_native_review_proof
from agent_tools.research import inside
import hashlib
import json
import re
# 2026-12-12 "Implement OpenCode review provenance and platform adapter modules": https://github.com/dmitry-ai/harness/issues/689
# 2026-12-12 "Recover truncated OpenCode shell review-input receipts in ReviewProver": https://github.com/dmitry-ai/harness/issues/694
_CONTENT_KEY_RE = RoundProofSliceSpecification.CONTENT_KEY_RE
_EXIT_TAIL_RE = re.compile(r'\nExit code:\s*-?\d+\s*$')
_FINAL_FINISH = frozenset({'end_turn', 'length', 'stop'})
_IMMUTABLE_SESSION_KEYS = ('agent', 'directory', 'id', 'model', 'parent_id', 'project_id', 'time_created', 'version')
_RECEIPT_START_RE = RoundProofSliceSpecification.RECEIPT_START_RE
_TRUNCATED_OUT_RE = re.compile(r'(?m)^\[(?:part of )?lines?\s+\d+(?:-\d+)?\s+of\s+\d+\s+cut\b[^\r\n\]]*?full output saved to\s+([^\r\n\]]+)\]\r?$')
class ReviewProver:
	# 2026-12-14 "Propagate storage_root across platform review provers and verifiers": https://github.com/dmitry-ai/harness/issues/717
	# 2026-12-22 "Implement round-sliced platform ReviewProver and ProofVerifier contracts": https://github.com/dmitry-ai/harness/issues/818
	# @used-by :func:`agent_tools.platforms.opencode.native_review_proof()`
	# @used-by :meth:`Df.Harness.Platform.OpenCode.ProofVerifier.ProofVerifier.run()`
	# @used-by :meth:`ReviewProver.collect_verified_inputs()`
	# @used-by :meth:`test_platform_review_storage_root.PlatformReviewStorageRootTests.test_03_opencode_prover_verifier_and_crash_verifier_split_session_and_storage_root()`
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
	# 2026-12-12 "Recover truncated OpenCode shell review-input receipts in ReviewProver": https://github.com/dmitry-ai/harness/issues/694
	# 2026-12-22 "Implement round-sliced platform ReviewProver and ProofVerifier contracts": https://github.com/dmitry-ai/harness/issues/818
	# 2026-12-22 "Implement StrategistTracePolicy and cross-platform arch-pivot-input provenance": https://github.com/dmitry-ai/harness/issues/824
	# @used-by :meth:`ReviewProver.__match_truncated_receipts()`
	def __anchored_header_slices(self, prefix: str) -> list[str]:
		return StrategistTracePolicy.extract_anchored_receipt_headers(prefix, self.__role)
	# 2026-12-22 "Implement round-sliced platform ReviewProver and ProofVerifier contracts": https://github.com/dmitry-ai/harness/issues/818
	# @used-by :meth:`ReviewProver.run()`
	def __build_extra_fields(self, db_path: Path, assignment: str, rev_inputs: list[dict[str, Any]], exec_meta: dict[str, Any], resolved_inst: Any) -> dict[str, Any]:
		r: dict[str, Any] = {'assignment_sha256': hashlib.sha256(assignment.encode('utf-8')).hexdigest(), 'assignment_source': 'native-parent-subagent.prompt', 'executor_metadata': exec_meta, 'model_selection': exec_meta['requested'], 'model_verification': 'native child model/effort checked against actual parent subagent spawn parameters', 'native_db_path': str(db_path), 'observed_model': exec_meta['observed'], 'review_inputs': rev_inputs, **RoundProofSliceSpecification.proof_extra_fields(self.__round_start_step, self.__expected_package_sha256)}
		if resolved_inst:
			r['instance'] = resolved_inst
		return r
	# @used-by :meth:`ReviewProver.normalize_rows()`
	# @used-by :meth:`ReviewProver.run()`
	@classmethod
	def __build_normalized_rows(cls, c_msgs: list[dict[str, Any]], c_parts: dict[str, list[dict[str, Any]]]) -> list[dict[str, Any]]:
		rows: list[dict[str, Any]] = []
		for msg in c_msgs:
			calls = [c for p in c_parts.get(str(msg['id']), ()) for c in (cls.__normalize_tool_part(p),) if None is not c]
			if calls:
				rows.append({'tool_calls': calls})
		return rows
	# 2026-12-22 "Implement round-sliced platform ReviewProver and ProofVerifier contracts": https://github.com/dmitry-ai/harness/issues/818
	# @used-by :meth:`ReviewProver.__collect_parent_spawns()`
	def __filter_round_spawns(self, hits: list[tuple[int, int, str]], c_msgs: list[dict[str, Any]], final_seq: int | None) -> list[str]:
		end_ts = next((int(m.get('time_created') or 0) for m in c_msgs if int(m.get('seq') or 0) == final_seq), None) if None is not final_seq else None
		start_ts = next((int(m.get('time_created') or 0) for m in c_msgs if int(m.get('seq') or 0) == self.__round_start_step), None) if None is not self.__round_start_step else None
		return [txt for idx, (_, ts, txt) in enumerate(hits) if txt and ((0 == idx and None is self.__round_start_step) or ((None is start_ts or ts > start_ts) and (None is end_ts or ts <= end_ts)))]
	# 2026-12-22 "Implement round-sliced platform ReviewProver and ProofVerifier contracts": https://github.com/dmitry-ai/harness/issues/818
	# @used-by :meth:`ReviewProver.run()`
	def __collect_parent_spawns(self, p_msgs: list[dict[str, Any]], p_parts: dict[str, list[dict[str, Any]]], *, c_msgs: list[dict[str, Any]] | None=None, final_seq: int | None=None) -> tuple[int, str, list[str]]:
		hits = [(int(m.get('seq') or 0), int(m.get('time_created') or 0), txt) for m in p_msgs for p in p_parts.get(str(m['id']), ()) for txt in (self.__match_spawn_prompt(p),) if None is not txt]
		all_prompts = [txt for _, _, txt in hits if txt]
		if not hits or not all_prompts:
			raise ValueError('Native OpenCode parent reviewer assignment is unavailable')
		sliced = None is not self.__expected_final_step or None is not self.__round_start_step
		prompts = self.__filter_round_spawns(hits, c_msgs or [], final_seq) if sliced else all_prompts
		return (hits[0][0], all_prompts[0], prompts)
	# 2026-12-22 "Implement round-sliced platform ReviewProver and ProofVerifier contracts": https://github.com/dmitry-ai/harness/issues/818
	# @used-by :meth:`ReviewProver.run()`
	def __collect_review_inputs(self, c_msgs: list[dict[str, Any]], c_parts: dict[str, list[dict[str, Any]]], db_path: Path) -> list[dict[str, Any]]:
		root_p = dfh_canonicalize_root_dir(self.__storage_root or self.__root, dfh_load_registry())
		found = [item for msg in c_msgs for part in c_parts.get(str(msg['id']), ()) for item in self.__extract_part_receipts(part, root_p, int(msg.get('seq') or 0), db_path)]
		return RoundProofSliceSpecification.filter_expected_package(found, self.__expected_package_sha256, 'Native OpenCode reviewer has no successful review-input execution for this immutable package')
	# 2026-12-22 "Implement round-sliced platform ReviewProver and ProofVerifier contracts": https://github.com/dmitry-ai/harness/issues/818
	# @used-by :meth:`ReviewProver.__validate_child_completion()`
	@staticmethod
	def __extract_final_assistant(c_msgs: list[dict[str, Any]], c_parts: dict[str, list[dict[str, Any]]], *, target_msg: dict[str, Any] | None=None) -> tuple[int | None, str]:
		msg = target_msg if None is not target_msg else (c_msgs[-2] if 2 <= len(c_msgs) else None)
		r: tuple[int | None, str] = (None, '')
		if isinstance(msg, dict) and 'assistant' == msg.get('type'):
			data = msg.get('data') if isinstance(msg.get('data'), dict) else {}
			finish = str(data.get('finish') or '').strip().lower()
			parts = c_parts.get(str(msg['id']), ())
			has_tool = any(('tool' == p.get('type') for p in parts))
			if finish in _FINAL_FINISH and (not data.get('error')) and (not has_tool or 'stop' == finish):
				joined = ''.join((str((p.get('data') or {}).get('text') or '') for p in parts if 'text' == p.get('type') and isinstance(p.get('data'), dict)))
				if joined.strip():
					r = (int(msg.get('seq') or 0), joined)
		return r
	# @used-by :meth:`ReviewProver.__collect_review_inputs()`
	# @used-by :meth:`ReviewProver.collect_verified_inputs()`
	def __extract_part_receipts(self, part: dict[str, Any], root_p: Path, seq: int, db_path: Path) -> list[dict[str, Any]]:
		pdata = part.get('data') if 'tool' == part.get('type') else None
		state = pdata.get('state') if isinstance(pdata, dict) and 'shell' == pdata.get('name') else None
		r: list[dict[str, Any]] = []
		if isinstance(state, dict) and 'completed' == state.get('status') and None is state.get('error'):
			meta = state.get('metadata') if isinstance(state.get('metadata'), dict) else {}
			cmd = str((state.get('input') or {}).get('command') or '') if isinstance(state.get('input'), dict) else ''
			if StrategistTracePolicy.is_input_command(cmd, self.__role) and meta.get('exit') in (None, 0):
				# 2026-12-12 "Recover truncated OpenCode shell review-input receipts in ReviewProver": https://github.com/dmitry-ai/harness/issues/694
				out_text, cid = (dfh_oc_part_output_text(pdata), str(part.get('call_id') or ''))
				r = self.__match_part_receipts(out_text, cmd, root_p, cid, seq)
				if (not r) and True is meta.get('truncated'):
					r = self.__match_truncated_receipts(out_text, cmd, root_p, cid, seq, db_path)
		return r
	# 2026-12-12 "Recover truncated OpenCode shell review-input receipts in ReviewProver": https://github.com/dmitry-ai/harness/issues/694
	# @used-by :meth:`ReviewProver.__read_saved_shell_out()`
	@staticmethod
	def __is_unlinked_within(cand: Path, shell_root: Path) -> bool:
		try:
			r = cand.is_absolute() and ('..' not in cand.parts) and shell_root.is_dir() and cand.is_file() and (not dfh_is_linked(shell_root)) and (not dfh_is_linked(cand)) and cand.resolve().is_relative_to(shell_root.resolve())
		except OSError:
			r = False
		return r
	# @used-by :meth:`ReviewProver.__extract_part_receipts()`
	# @used-by :meth:`ReviewProver.__match_truncated_receipts()`
	def __match_part_receipts(self, out_text: str, cmd: str, root_p: Path, call_id: str, seq: int) -> list[dict[str, Any]]:
		key = StrategistTracePolicy.receipt_key(self.__role)
		r: list[dict[str, Any]] = []
		for obj in dfh_iter_embedded_json_objects(out_text, parse_root=False):
			if 1 != obj.get(key) or True is not obj.get('verified') or obj.get('reviewer_id') != self.__reviewer_id or obj.get('parent_id') != self.__parent_id or (not dfh_same_project_root(obj.get('project_root'), root_p)):
				continue
			try:
				pkg = inside(root_p, obj.get('package', ''))
			except ValueError:
				pkg = None
			if None is not pkg and pkg.is_file() and pkg.name in cmd and hashlib.sha256(pkg.read_bytes()).hexdigest() == obj.get('package_sha256'):
				r.append({'call_id': call_id, 'output_step': seq, 'package': obj['package'], 'package_sha256': obj['package_sha256']})
		return r
	# @used-by :meth:`ReviewProver.__collect_parent_spawns()`
	def __match_spawn_prompt(self, part: dict[str, Any]) -> str | None:
		pdata = part.get('data') if 'tool' == part.get('type') else None
		state = pdata.get('state') if isinstance(pdata, dict) and 'subagent' == pdata.get('name') else None
		r: str | None = None
		if isinstance(state, dict) and 'error' != state.get('status'):
			inp = state.get('input') if isinstance(state.get('input'), dict) else {}
			meta = state.get('metadata') if isinstance(state.get('metadata'), dict) else {}
			blob = '\n'.join((str(meta.get('sessionID') or ''), str(inp.get('sessionID') or ''), dfh_oc_part_output_text(pdata)))
			if self.__reviewer_id in dfh_oc_extract_subagent_session_ids(blob):
				r = str(inp.get('prompt') or '').strip()
		return r
	# 2026-12-12 "Recover truncated OpenCode shell review-input receipts in ReviewProver": https://github.com/dmitry-ai/harness/issues/694
	# @used-by :meth:`ReviewProver.__extract_part_receipts()`
	def __match_truncated_receipts(self, out_text: str, cmd: str, root_p: Path, call_id: str, seq: int, db_path: Path) -> list[dict[str, Any]]:
		cuts = list(_TRUNCATED_OUT_RE.finditer(out_text))
		r: list[dict[str, Any]] = []
		for cut in cuts:
			for cand in self.__anchored_header_slices(out_text[:cut.start()]):
				r.extend(self.__match_part_receipts(cand, cmd, root_p, call_id, seq))
		if not r:
			for cut in cuts:
				saved = self.__read_saved_shell_out(cut.group(1), db_path, out_text, cut)
				if None is not saved:
					r.extend(self.__match_part_receipts(saved, cmd, root_p, call_id, seq))
		return r
	# 2026-12-12 "Recover truncated OpenCode shell review-input receipts in ReviewProver": https://github.com/dmitry-ai/harness/issues/694
	# @used-by :meth:`ReviewProver.__read_saved_shell_out()`
	@staticmethod
	def __matches_sqlite_bounds(saved: str, out_text: str, cut: re.Match[str]) -> bool:
		norm = lambda s: s.replace('\r\n', '\n')
		saved_n = norm(saved)
		head = norm(out_text[:cut.start()]).rstrip('\n')
		tail = _EXIT_TAIL_RE.sub('', norm(out_text[cut.end():])).lstrip('\n').rstrip('\n')
		return (bool(head) or bool(tail)) and ((not head) or saved_n.startswith(head)) and ((not tail) or saved_n.rstrip('\n').endswith(tail))
	# @used-by :meth:`ReviewProver.__build_normalized_rows()`
	@staticmethod
	def __normalize_tool_part(part: dict[str, Any]) -> dict[str, Any] | None:
		pdata = part.get('data') if 'tool' == part.get('type') else None
		state = pdata.get('state') if isinstance(pdata, dict) else None
		r: dict[str, Any] | None = None
		if isinstance(pdata, dict) and isinstance(state, dict):
			name = str(pdata.get('name') or '')
			# 2026-12-22 "Implement ReviewerIsolationPreToolGate and Tier-0 anti-strawman enforcement": https://github.com/dmitry-ai/harness/issues/816
			from Df.Harness.Arch.ReviewerCallFilter import ReviewerCallFilter
			if not ReviewerCallFilter.is_opencode_denied_part(name, state):
				r = {'args': state.get('input') if isinstance(state.get('input'), dict) else {}, 'name': name}
		return r
	# 2026-12-12 "Recover truncated OpenCode shell review-input receipts in ReviewProver": https://github.com/dmitry-ai/harness/issues/694
	# @used-by :meth:`ReviewProver.__match_truncated_receipts()`
	@classmethod
	def __read_saved_shell_out(cls, raw_path: str, db_path: Path, out_text: str, cut: re.Match[str]) -> str | None:
		r: str | None = None
		cand, shell_root = (Path(raw_path.strip()), db_path.parent / 'shell')
		if cls.__is_unlinked_within(cand, shell_root):
			try:
				text = cand.read_text(encoding='utf-8', errors='replace')
				if cls.__matches_sqlite_bounds(text, out_text, cut):
					r = text
			except OSError:
				r = None
		return r
	# 2026-12-22 "Implement round-sliced platform ReviewProver and ProofVerifier contracts": https://github.com/dmitry-ai/harness/issues/818
	# @used-by :meth:`ReviewProver.__validate_child_completion()`
	def __resolve_completion_msg(self, c_sess: dict[str, Any], c_msgs: list[dict[str, Any]]) -> dict[str, Any] | None:
		if None is not self.__expected_final_step:
			pos = next((i for i, m in enumerate(c_msgs) if int(m.get('seq') or 0) == self.__expected_final_step), None)
			idle_ok = None is not pos and pos + 1 < len(c_msgs) and 'idle' == c_msgs[pos + 1].get('type') and 'succeeded' == str((c_msgs[pos + 1].get('data') or {}).get('outcome') or '').strip().lower()
			if not idle_ok:
				raise ValueError('OpenCode reviewer has no succeeded idle completion after expected_final_step')
			r: dict[str, Any] | None = c_msgs[pos]
		else:
			t_busy, t_idle = (c_sess.get('time_busy'), c_sess.get('time_idle'))
			if c_sess.get('idle_outcome') not in (None, 'succeeded') or (None is not t_busy and (None is t_idle or t_idle < t_busy)):
				raise ValueError('OpenCode reviewer session is still running or ended unsuccessfully')
			if not c_msgs or 'idle' != c_msgs[-1].get('type') or 'succeeded' != str((c_msgs[-1].get('data') or {}).get('outcome') or '').strip().lower():
				raise ValueError('OpenCode reviewer has no succeeded trailing idle completion record')
			r = c_msgs[-2] if 2 <= len(c_msgs) else None
		return r
	# 2026-12-22 "Implement round-sliced platform ReviewProver and ProofVerifier contracts": https://github.com/dmitry-ai/harness/issues/818
	# @used-by :meth:`ReviewProver.run()`
	def __validate_child_completion(self, c_sess: dict[str, Any], c_msgs: list[dict[str, Any]], c_parts: dict[str, list[dict[str, Any]]]) -> tuple[int, str]:
		if self.__parent_id == self.__reviewer_id or c_sess.get('parent_id') != self.__parent_id:
			raise ValueError('OpenCode session does not establish this parent/child relationship')
		final_seq, final_text = self.__extract_final_assistant(c_msgs, c_parts, target_msg=self.__resolve_completion_msg(c_sess, c_msgs))
		if None is final_seq or not final_text.strip() or (None is not self.__round_start_step and final_seq <= self.__round_start_step):
			raise ValueError('OpenCode reviewer has no completed final native turn')
		return (final_seq, final_text)
	# @used-by :meth:`Df.Harness.Platform.OpenCode.ToolTraceReader.ToolTraceReader.run()`
	# @used-by :meth:`ReviewProver.run()`
	@staticmethod
	def canonical_trace_bytes(session: dict[str, Any], messages: list[dict[str, Any]], parts: dict[str, list[dict[str, Any]]]) -> bytes:
		imm_sess = {k: session.get(k) for k in _IMMUTABLE_SESSION_KEYS}
		return (json.dumps({'messages': messages, 'parts': parts, 'session': imm_sess}, ensure_ascii=False, sort_keys=True) + '\n').encode('utf-8')
	# 2026-12-12 "Integrate OpenCode into Harness metadata and agent context resolution": https://github.com/dmitry-ai/harness/issues/691
	# @used-by :meth:`Df.Harness.Arch.OpenCodeCrashVerifier.OpenCodeCrashVerifier.verify_crashed()`
	# @used-by :meth:`test_arch_strategist_provenance.ArchStrategistProvenanceTests.test_03_antigravity_codex_and_opencode_extract_arch_pivot_input_receipts_and_truncated_headers()`
	@classmethod
	def collect_verified_inputs(cls, root, parent_id: str, reviewer_id: str, c_msgs: list[dict[str, Any]], c_parts: dict[str, list[dict[str, Any]]], db_path: Path, *, role: str='ARCH') -> list[dict[str, Any]]:
		prover = cls(root, parent_id, reviewer_id, write=False, role=role)
		root_p = dfh_canonicalize_root_dir(root, dfh_load_registry())
		return [item for msg in c_msgs for part in c_parts.get(str(msg['id']), ()) for item in prover.__extract_part_receipts(part, root_p, int(msg.get('seq') or 0), db_path)]
	# 2026-12-12 "Integrate OpenCode into Harness metadata and agent context resolution": https://github.com/dmitry-ai/harness/issues/691
	# @used-by :meth:`Df.Harness.Arch.OpenCodeCrashVerifier.OpenCodeCrashVerifier.verify_crashed()`
	# @used-by :meth:`test_arch_m92_wt2_isolation_gate.ArchM92Wt2IsolationGateTests.test_02_reviewer_call_filter_envelopes_anti_spoof_and_multi_call_rows()`
	@classmethod
	def normalize_rows(cls, c_msgs: list[dict[str, Any]], c_parts: dict[str, list[dict[str, Any]]]) -> list[dict[str, Any]]:
		return cls.__build_normalized_rows(c_msgs, c_parts)
	# @used-by :func:`agent_tools.platforms.opencode.native_review_proof()`
	# @used-by :meth:`Df.Harness.Platform.OpenCode.ProofVerifier.ProofVerifier.run()`
	# @used-by :meth:`test_platform_review_storage_root.PlatformReviewStorageRootTests.test_03_opencode_prover_verifier_and_crash_verifier_split_session_and_storage_root()`
	def run(self) -> dict[str, Any]:
		paths = dfh_oc_paths(self.__backend, instance=self.__instance, conversation_id=self.__reviewer_id or self.__parent_id, settings_fn=self.__ops.get('settings'))
		db_path = Path(paths['db_path']).resolve()
		p_sess, p_msgs, p_parts = dfh_oc_session_messages_and_parts(db_path, self.__parent_id)
		c_sess, c_msgs, c_parts = dfh_oc_session_messages_and_parts(db_path, self.__reviewer_id)
		final_seq, final_text = self.__validate_child_completion(c_sess, c_msgs, c_parts)
		spawn_seq, assignment, matched = self.__collect_parent_spawns(p_msgs, p_parts, c_msgs=c_msgs, final_seq=final_seq)
		dfh_oc_require_current_binding(self.__root, self.__parent_id, backend=db_path, session=p_sess, messages=p_msgs, until=spawn_seq, role=self.__role, settings_fn=self.__ops.get('settings'))
		resolved_inst = paths['instance'] or self.__instance
		exec_meta = RoundProofSliceSpecification.slice_executor_metadata(ExecutorMetadataReader(self.__root, self.__reviewer_id, role=self.__role, parent_id=self.__parent_id, backend=db_path, instance=resolved_inst, _ops=self.__ops).run(), final_step=final_seq)
		if 'mismatch' == exec_meta['verification']['status']:
			raise ValueError('Observed OpenCode reviewer model/effort differs from the native parent spawn selection')
		round_msgs, trace_msgs, trace_parts = RoundProofSliceSpecification.slice_opencode_trace(c_msgs, c_parts, round_start_step=self.__round_start_step, final_step=final_seq)
		rev_inputs = self.__collect_review_inputs(round_msgs, c_parts, db_path)
		# 2026-12-23 "Implement POLICY provenance verification and circuit breaker": https://github.com/dmitry-ai/harness/issues/849
		if StrategistTracePolicy.allows_target_repo_roots(self.__role) or StrategistTracePolicy.is_policy(self.__role):
			matched.extend((str(it['package']) for it in rev_inputs if it.get('package')))
		rows = self.__build_normalized_rows(round_msgs, c_parts)
		raw = self.canonical_trace_bytes(c_sess, trace_msgs, trace_parts)
		return dfh_build_native_review_proof(self.__root, 'opencode-ui', self.__parent_id, self.__reviewer_id, str(c_sess.get('agent') or ''), db_path, db_path, raw, final_seq, final_text, matched, rows, diff_error='Existing OpenCode proof differs; preserve both versions', extra_fields_fn=lambda: self.__build_extra_fields(db_path, assignment, rev_inputs, exec_meta, resolved_inst), write=self.__write, role=self.__role, storage_root=self.__storage_root)
