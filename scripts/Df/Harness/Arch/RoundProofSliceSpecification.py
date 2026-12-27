# 2026-12-22 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-22 "Implement round-sliced platform ReviewProver and ProofVerifier contracts": https://github.com/dmitry-ai/harness/issues/818
from __future__ import annotations
from typing import Any
# 2026-12-27
# "Introduce RFC 8259 LF-only JsonlLineCodec across core trace readers":
# https://github.com/dmitry-ai/harness/issues/1102
from Df.Harness.Codec.JsonlLineCodec import JsonlLineCodec
from Df.Harness.lib.trace_review import dfh_finalize_executor_checks
import json
import re
class RoundProofSliceSpecification:
	CONTENT_KEY_RE = re.compile(r',\s*"(?:content|kb_inputs)"\s*:')
	RECEIPT_START_RE = re.compile(r'\{\s*"(?:arch_review_input|upwork_review_input)"\s*:')
	# @used-by :meth:`RoundProofSliceSpecification.slice_executor_metadata()`
	@staticmethod
	def __recompute_list_meta(r: dict[str, Any], sliced_h: list[Any], sliced_s: list[Any]) -> None:
		r['observation_history'] = sliced_h
		r['metadata_sources'] = sliced_s
		if isinstance(r.get('observed'), dict):
			if sliced_h and isinstance(sliced_h[-1], dict):
				r['observed'] = {k: sliced_h[-1].get(k) if k in sliced_h[-1] else v for k, v in r['observed'].items()}
			else:
				r['observed'] = {k: None if k in ('effort', 'model') else v for k, v in r['observed'].items()}
		req, obs = (r.get('requested'), r.get('observed'))
		ver = r.get('verification') if isinstance(r.get('verification'), dict) else {}
		if isinstance(req, dict) and isinstance(obs, dict):
			rebuilt = dfh_finalize_executor_checks(str(r.get('surface') or ''), str(r.get('role') or ''), str(r.get('conversation_id') or ''), r.get('parent_id'), req, obs, sliced_h, sliced_s, str(ver.get('detail') or ''))
			r['verification'] = rebuilt['verification']
	# @used-by :meth:`RoundProofSliceSpecification.slice_executor_metadata()`
	@staticmethod
	def __slice_ag_meta(r: dict[str, Any], hist: dict[str, Any], final_step: int) -> None:
		mids = hist.get('model_ids')
		if isinstance(mids, list):
			kept = [it for it in mids if not isinstance(it, dict) or (not isinstance(it.get('step'), int)) or it['step'] <= final_step]
			new_hist = dict(hist)
			new_hist['model_ids'] = kept
			r['observation_history'] = new_hist
			if isinstance(r.get('observed'), dict):
				new_obs = dict(r['observed'])
				new_obs['model_ids'] = sorted({it['value'] for it in kept if isinstance(it, dict) and 'value' in it})
				r['observed'] = new_obs
	# @used-by :meth:`RoundProofSliceSpecification.slice_executor_metadata()`
	@staticmethod
	def __slice_step_list(items: Any, final_step: int) -> list[Any] | None:
		if isinstance(items, list):
			r: list[Any] | None = [it for it in items if not isinstance(it, dict) or (not isinstance(it.get('step'), int)) or it['step'] <= final_step]
		else:
			r = None
		return r
	# @used-by :meth:`Df.Harness.Arch.StrategistTracePolicy.StrategistTracePolicy.extract_anchored_receipt_headers()`
	@classmethod
	def extract_anchored_receipt_headers(cls, text: str) -> list[str]:
		r: list[str] = []
		for start_m in cls.RECEIPT_START_RE.finditer(text):
			cm = cls.CONTENT_KEY_RE.search(text, start_m.end())
			if None is not cm:
				r.append(text[start_m.start():cm.start()].rstrip() + '\n}')
		return r
	# @used-by :func:`Df.Harness.lib.ag_review_wait.dfh_ag_review_inputs()`
	# @used-by :func:`Df.Harness.lib.codex_metadata.dfh_codex_review_inputs()`
	# @used-by :meth:`Df.Harness.Platform.OpenCode.ReviewProver.ReviewProver.__collect_review_inputs()`
	@staticmethod
	def filter_expected_package(items: list[dict[str, Any]], expected_package_sha256: str | None, error_msg: str) -> list[dict[str, Any]]:
		exp = str(expected_package_sha256 or '').strip()
		r = [it for it in items if it.get('package_sha256') == exp] if exp else list(items)
		if not r:
			raise ValueError(error_msg)
		return r
	# @used-by :meth:`Df.Harness.Platform.Antigravity.ReviewProver.ReviewProver.__build_extra_fields()`
	# @used-by :meth:`Df.Harness.Platform.Codex.ReviewProver.ReviewProver.__build_extra_fields()`
	# @used-by :meth:`Df.Harness.Platform.OpenCode.ReviewProver.ReviewProver.__build_extra_fields()`
	@staticmethod
	def proof_extra_fields(round_start_step: int | None, expected_package_sha256: str | None) -> dict[str, Any]:
		r: dict[str, Any] = {}
		if None is not round_start_step:
			r['round_start_step'] = int(round_start_step)
		if expected_package_sha256 and str(expected_package_sha256).strip():
			r['expected_package_sha256'] = str(expected_package_sha256).strip()
		return r
	# @used-by :meth:`Df.Harness.Platform.Antigravity.ReviewProver.ReviewProver.__slice_round()`
	# @used-by tests/81–100/99.py::T99::t6
	@staticmethod
	def slice_ag_raw_bytes(raw: bytes, *, round_start_step: int | None=None, final_step: int | None=None, legacy_full_raw: bool=False) -> bytes:
		# 2026-12-27
		# "Introduce RFC 8259 LF-only JsonlLineCodec across core trace readers":
		# https://github.com/dmitry-ai/harness/issues/1102
		lines = JsonlLineCodec.split_bytes_keepends(raw)
		parsed = [(line, json.loads(line.decode('utf-8-sig')).get('step_index')) for line in lines if line.strip()]
		last_idx = max((idx for _, idx in parsed if isinstance(idx, int)), default=None)
		if legacy_full_raw and None is round_start_step and (None is final_step or (None is not last_idx and final_step >= last_idx)):
			r = raw
		else:
			r = b''.join((line for line, idx in parsed if isinstance(idx, int) and (None is round_start_step or idx > round_start_step) and (None is final_step or idx <= final_step)))
		return r
	# @used-by :meth:`Df.Harness.Arch.DispatchAborter.DispatchAborter.__trace_response_texts()`
	# @used-by :meth:`Df.Harness.Arch.DispatchAborter.DispatchAborter.__verify_crashed_antigravity()`
	# @used-by :meth:`Df.Harness.Platform.Antigravity.ReviewProver.ReviewProver.__slice_round()`
	@staticmethod
	def slice_ag_rows(rows: list[dict[str, Any]], *, round_start_step: int | None=None, final_step: int | None=None) -> list[dict[str, Any]]:
		return [row for row in rows if isinstance(row, dict) and isinstance(row.get('step_index'), int) and (None is round_start_step or row['step_index'] > round_start_step) and (None is final_step or row['step_index'] <= final_step)]
	# @used-by :meth:`Df.Harness.Platform.Codex.ReviewProver.ReviewProver.run()`
	# @used-by tests/81–100/99.py::T99::t6
	@staticmethod
	def slice_codex_raw_bytes(raw: bytes, *, round_start_step: int | None=None, final_step: int | None=None, last_parsed_step: int | None=None, legacy_full_raw: bool=False) -> bytes:
		if legacy_full_raw and None is round_start_step and (None is final_step or (None is not last_parsed_step and final_step >= last_parsed_step)):
			r = raw
		else:
			# 2026-12-27
			# "Introduce RFC 8259 LF-only JsonlLineCodec across core trace readers":
			# https://github.com/dmitry-ai/harness/issues/1102
			r = b''.join((line for idx, line in enumerate(JsonlLineCodec.split_bytes_keepends(raw)) if (None is round_start_step or idx > round_start_step) and (None is final_step or idx <= final_step)))
		return r
	# @used-by :func:`Df.Harness.lib.codex_metadata.dfh_codex_review_inputs()`
	# @used-by :meth:`Df.Harness.Arch.DispatchAborter.DispatchAborter.__trace_response_texts()`
	# @used-by :meth:`Df.Harness.Arch.DispatchAborter.DispatchAborter.__verify_crashed_codex()`
	# @used-by :meth:`Df.Harness.Platform.Codex.ReviewProver.ReviewProver.__select_final_event()`
	# @used-by :meth:`Df.Harness.Platform.Codex.ReviewProver.ReviewProver.run()`
	@staticmethod
	def slice_codex_rows(rows: list[tuple[int, dict[str, Any]]], *, round_start_step: int | None=None, final_step: int | None=None) -> list[tuple[int, dict[str, Any]]]:
		return [(idx, item) for idx, item in rows if (None is round_start_step or idx > round_start_step) and (None is final_step or idx <= final_step)]
	# @used-by :meth:`Df.Harness.Platform.Antigravity.ReviewProver.ReviewProver.__build_extra_fields()`
	# @used-by :meth:`Df.Harness.Platform.Codex.ReviewProver.ReviewProver.__build_extra_fields()`
	# @used-by :meth:`Df.Harness.Platform.OpenCode.ReviewProver.ReviewProver.run()`
	@classmethod
	def slice_executor_metadata(cls, exec_meta: dict[str, Any], *, final_step: int | None=None) -> dict[str, Any]:
		if None is final_step or not isinstance(exec_meta, dict):
			r = exec_meta
		else:
			r = dict(exec_meta)
			hist = exec_meta.get('observation_history')
			if isinstance(hist, dict):
				cls.__slice_ag_meta(r, hist, final_step)
			elif isinstance(hist, list):
				sliced_s = cls.__slice_step_list(exec_meta.get('metadata_sources'), final_step)
				sliced_h = cls.__slice_step_list(hist, final_step)
				cls.__recompute_list_meta(r, sliced_h if None is not sliced_h else [], sliced_s if None is not sliced_s else [])
		return r
	# @used-by :meth:`Df.Harness.Platform.Antigravity.ProofVerifier.ProofVerifier.run()`
	# @used-by :meth:`Df.Harness.Platform.Codex.ProofVerifier.ProofVerifier.run()`
	# @used-by :meth:`Df.Harness.Platform.OpenCode.ProofVerifier.ProofVerifier.run()`
	@staticmethod
	def slice_kwargs(native: dict[str, Any]) -> dict[str, Any]:
		r: dict[str, Any] = {}
		if isinstance(native.get('round_start_step'), int):
			r['round_start_step'] = native['round_start_step']
		if isinstance(native.get('final_step'), int):
			r['expected_final_step'] = native['final_step']
		if isinstance(native.get('expected_package_sha256'), str) and native['expected_package_sha256'].strip():
			r['expected_package_sha256'] = native['expected_package_sha256'].strip()
		return r
	# @used-by :meth:`Df.Harness.Platform.OpenCode.ReviewProver.ReviewProver.run()`
	@staticmethod
	def slice_opencode_trace(c_msgs: list[dict[str, Any]], c_parts: dict[str, list[dict[str, Any]]], *, round_start_step: int | None=None, final_step: int | None=None) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, list[dict[str, Any]]]]:
		round_msgs = [m for m in c_msgs if (None is round_start_step or int(m.get('seq') or 0) > round_start_step) and (None is final_step or int(m.get('seq') or 0) <= final_step)]
		trace_msgs = list(round_msgs)
		if None is not final_step:
			for pos, msg in enumerate(c_msgs):
				if int(msg.get('seq') or 0) == final_step and pos + 1 < len(c_msgs) and 'idle' == c_msgs[pos + 1].get('type'):
					trace_msgs.append(c_msgs[pos + 1])
					break
		keep_ids = {str(m['id']) for m in trace_msgs}
		return (round_msgs, trace_msgs, {mid: plist for mid, plist in c_parts.items() if mid in keep_ids})
