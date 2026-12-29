# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping
from pathlib import Path
from typing import Any
from Df.Harness.Gate.HookWorkspaceLocator import HookWorkspaceLocator
from Df.Harness.Meta.HeaderRenderer import HeaderRenderer
from Df.Harness.Policy.PriorTurnContext import PriorTurnContext
from Df.Harness.lib.hook_runtime_ops import AUX_TURN_SUFFIXES
import json
# 2026-12-26 "Fix multi-turn SCOPE-1 policy compilation and cross-repo gate enforcement": https://github.com/dmitry-ai/harness/issues/993
class PriorAssistantContextReader:
	MAX_EXCERPT_CHARS = PriorTurnContext.MAX_EXCERPT_CHARS
	MAX_READ_BYTES = 131072
	# 2026-12-27 "Add multi-turn conversation obligation memory and conversation default lifetime to PolicyCompilerService": https://github.com/dmitry-ai/harness/issues/1019
	MAX_WINDOW_TURNS = PriorTurnContext.MAX_WINDOW_TURNS
	__EXCLUDED_STATUSES = frozenset({'abandoned', 'handed_off'})
	__RESPONSE_SLOTS = ('delivery', 'journal_record', 'prepared')
	# 2026-12-26 "Fix multi-turn SCOPE-1 policy compilation and cross-repo gate enforcement": https://github.com/dmitry-ai/harness/issues/993
	# @used-by :meth:`PriorAssistantContextReader.__resolve_existing_file()`
	@staticmethod
	def __bucket_migrated_path(cand: Path) -> Path | None:
		r: Path | None = None
		if '.md' == cand.suffix.lower() and cand.stem.isdigit():
			st_num = int(cand.stem)
			lo = ((st_num - 1) // 20) * 20 + 1
			r = cand.parent / f'{lo}\u2013{lo + 19}' / cand.name
		return r
	# 2026-12-27 "Add multi-turn conversation obligation memory and conversation default lifetime to PolicyCompilerService": https://github.com/dmitry-ai/harness/issues/1019
	# @used-by :meth:`PriorAssistantContextReader.__extract_turn_requests()`
	@staticmethod
	def __clar_compiled_limit(st: Mapping[str, Any], compiled: bool) -> int | None:
		ap = st.get('aspect_policy') if compiled and isinstance(st.get('aspect_policy'), Mapping) else None
		if None is ap:
			r: int | None = 0
		elif 'compiled_clarifications_count' not in ap:
			r = None
		else:
			cnt = ap.get('compiled_clarifications_count')
			r = cnt if int is type(cnt) and 0 <= cnt else 0
		return r
	# 2026-12-27 "Add multi-turn conversation obligation memory and conversation default lifetime to PolicyCompilerService": https://github.com/dmitry-ai/harness/issues/1019
	# @used-by :meth:`PriorAssistantContextReader.__extract_turn_clarifications()`
	@staticmethod
	def __clar_step_state(c_step: Any, fallback: int, limit: int | None, valid_idx: int) -> tuple[int, bool, int]:
		if int is type(c_step) and 0 <= c_step:
			r = (c_step, None is limit or valid_idx < limit, valid_idx + 1)
		else:
			r = (fallback if 0 <= fallback else 0, False, valid_idx)
		return r
	# 2026-12-27 "Add multi-turn conversation obligation memory and conversation default lifetime to PolicyCompilerService": https://github.com/dmitry-ai/harness/issues/1019
	# @used-by :meth:`PriorAssistantContextReader.__extract_turn_clarifications()`
	@classmethod
	def __clar_text(cls, item: Any) -> str:
		r = ''
		if isinstance(item, Mapping):
			parts = [t for a in (item.get('answers') or ()) if isinstance(a, Mapping) and (t := cls.__clean_str(a.get('text')))]
			r = '; '.join(parts) if parts else cls.__clean_str(item.get('raw_output'))
		return r
	# 2026-12-27 "Add multi-turn conversation obligation memory and conversation default lifetime to PolicyCompilerService": https://github.com/dmitry-ai/harness/issues/1019
	# @used-by :meth:`PriorAssistantContextReader.__clar_text()`
	# @used-by :meth:`PriorAssistantContextReader.__extract_req_list()`
	@staticmethod
	def __clean_str(val: Any) -> str:
		return val.strip() if isinstance(val, str) else ''
	# 2026-12-27 "Add multi-turn conversation obligation memory and conversation default lifetime to PolicyCompilerService": https://github.com/dmitry-ai/harness/issues/1019
	# @used-by :meth:`PriorAssistantContextReader.load_prior_context()`
	@classmethod
	def __collect_prior_turns(cls, turns_dir: Path, cid_low: str, turn_key: str, cur_start: int | None) -> list[tuple[int, str, dict[str, Any]]]:
		turns: list[tuple[int, str, dict[str, Any]]] = []
		if cid_low and turns_dir.is_dir():
			for sf in sorted(turns_dir.glob('*.json')):
				cand = cls.__read_prior_turn(sf, cid_low, turn_key, cur_start)
				if None is not cand:
					turns.append(cand)
			turns.sort(key=lambda item: (item[0], item[1]))
		return turns
	# 2026-12-28
	# "Implement Emergency Mode CLI commands and policy compiler integration":
	# https://github.com/dmitry-ai/harness/issues/1146
	# @used-by :meth:`PriorAssistantContextReader.load_prior_context()`
	@staticmethod
	def __collect_recent_denials(turns_dir: Path, cid_low: str, turn_key: str, window: list[tuple[int, str, dict[str, Any]]]) -> tuple[tuple[dict[str, str], ...], str]:
		from Df.Harness.Gate.UnresolvedActionLedger import UnresolvedActionLedger
		keys = list(dict.fromkeys([*(stem for _, stem, _ in window[-3:] if stem), *( (turn_key,) if turn_key else () )]))
		raw = [it for tk in keys for it in UnresolvedActionLedger.read_unresolved(turns_dir, tk, conversation_id=cid_low)]
		return PriorTurnContext.normalize_denials(raw)
	# 2026-12-27 "Add multi-turn conversation obligation memory and conversation default lifetime to PolicyCompilerService": https://github.com/dmitry-ai/harness/issues/1019
	# @used-by :meth:`PriorAssistantContextReader.load_prior_context()`
	@classmethod
	def __collect_window_history(cls, window: list[tuple[int, str, dict[str, Any]]], turns_dir: Path, compiled_keys: set[tuple[int, str]]) -> tuple[tuple[dict[str, Any], ...], tuple[dict[str, Any], ...], str]:
		raw_reqs: list[dict[str, Any]] = []
		raw_excs: list[dict[str, Any]] = []
		for step, stem, st in window:
			for req in cls.__extract_turn_requests(step, stem, st):
				if (req['native_step'], req['source_kind']) in compiled_keys:
					req['policy_compiled'] = True
				raw_reqs.append(req)
			exc_txt, _ = cls.__read_excerpt(cls.__resolve_response_file(st, turns_dir))
			if exc_txt:
				raw_excs.append({'native_step': step if 0 <= step else 0, 'text': exc_txt, 'turn_key': stem})
		return PriorTurnContext.normalize_window(raw_reqs, raw_excs)
	# 2026-12-27 "Add multi-turn conversation obligation memory and conversation default lifetime to PolicyCompilerService": https://github.com/dmitry-ai/harness/issues/1019
	# @used-by :meth:`PriorAssistantContextReader.load_prior_context()`
	@classmethod
	def __compiled_delta_keys(cls, turns: list[tuple[int, str, dict[str, Any]]]) -> set[tuple[int, str]]:
		keys: set[tuple[int, str]] = set()
		for _, _, st in turns:
			if cls.__is_turn_compiled(st):
				ap = st['aspect_policy']
				deltas = (*(ap.get('deltas') or ()), *(ap.get('conversation_deltas') or ()))
				keys.update((k for d in deltas if None is not (k := cls.__delta_key(d))))
		return keys
	# 2026-12-27 "Add multi-turn conversation obligation memory and conversation default lifetime to PolicyCompilerService": https://github.com/dmitry-ai/harness/issues/1019
	# @used-by :meth:`PriorAssistantContextReader.__compiled_delta_keys()`
	@staticmethod
	def __delta_key(d: Any) -> tuple[int, str] | None:
		r: tuple[int, str] | None = None
		if isinstance(d, Mapping):
			step = d.get('native_step')
			if int is type(step) and 0 <= step:
				sk = 'clarification' if 'clarification' == str(d.get('source_kind') or '').strip().lower() else 'user_input'
				r = (step, sk)
		return r
	# 2026-12-27 "Add multi-turn conversation obligation memory and conversation default lifetime to PolicyCompilerService": https://github.com/dmitry-ai/harness/issues/1019
	# @used-by :meth:`PriorAssistantContextReader.__extract_turn_requests()`
	@classmethod
	def __extract_req_list(cls, raw: Any, meta: tuple[int, str, str, int | None], seen: set[tuple[int, str]]) -> list[dict[str, Any]]:
		step, stem, status, limit = meta
		out: list[dict[str, Any]] = []
		for req in (raw if isinstance(raw, list) else ()):
			txt = cls.__clean_str(req.get('text')) if isinstance(req, Mapping) else ''
			if txt:
				eff = cls.__req_step(req, step)
				if (eff, txt) not in seen:
					seen.add((eff, txt))
					out.append({'native_step': eff, 'policy_compiled': None is limit or eff <= limit, 'source_kind': 'user_input', 'status': status, 'text': txt, 'turn_key': stem})
		return out
	# 2026-12-27 "Add multi-turn conversation obligation memory and conversation default lifetime to PolicyCompilerService": https://github.com/dmitry-ai/harness/issues/1019
	# @used-by :meth:`PriorAssistantContextReader.__extract_turn_requests()`
	@classmethod
	def __extract_turn_clarifications(cls, st: Mapping[str, Any], meta: tuple[int, str, str, int | None]) -> list[dict[str, Any]]:
		step, stem, status, limit = meta
		out, valid_idx = ([], 0)
		for item in (st.get('clarifications') or ()):
			if (txt := cls.__clar_text(item)):
				eff_step, is_comp, valid_idx = cls.__clar_step_state(item.get('answer_step'), step, limit, valid_idx)
				out.append({'native_step': eff_step, 'policy_compiled': is_comp, 'source_kind': 'clarification', 'status': status, 'text': txt, 'turn_key': stem})
		return out
	# 2026-12-27 "Add multi-turn conversation obligation memory and conversation default lifetime to PolicyCompilerService": https://github.com/dmitry-ai/harness/issues/1019
	# @used-by :meth:`PriorAssistantContextReader.__collect_window_history()`
	@classmethod
	def __extract_turn_requests(cls, step: int, stem: str, st: Mapping[str, Any]) -> list[dict[str, Any]]:
		status = str(st.get('status') or '').strip().lower()
		compiled = cls.__is_turn_compiled(st)
		seen: set[tuple[int, str]] = set()
		deliv = st.get('delivery') if isinstance(st.get('delivery'), Mapping) else {}
		out = cls.__extract_req_list(st.get('requests'), (step, stem, status, cls.__req_compiled_limit(st, compiled)), seen)
		out.extend(cls.__extract_req_list(st.get('uncovered_requests'), (step, stem, status, -1), seen))
		out.extend(cls.__extract_req_list(deliv.get('native_requests'), (step, stem, status, -1), seen))
		out.extend(cls.__extract_turn_clarifications(st, (step, stem, status, cls.__clar_compiled_limit(st, compiled))))
		return out
	# 2026-12-27 "Add multi-turn conversation obligation memory and conversation default lifetime to PolicyCompilerService": https://github.com/dmitry-ai/harness/issues/1019
	# @used-by :meth:`PriorAssistantContextReader.__compiled_delta_keys()`
	# @used-by :meth:`PriorAssistantContextReader.__extract_turn_requests()`
	@staticmethod
	def __is_turn_compiled(st: Mapping[str, Any]) -> bool:
		ap = st.get('aspect_policy')
		return isinstance(ap, Mapping) and (not bool(ap.get('pending_retry'))) and (not bool(ap.get('last_error'))) and (not bool(ap.get('policy_verification_required')))
	# 2026-12-26 "Fix multi-turn SCOPE-1 policy compilation and cross-repo gate enforcement": https://github.com/dmitry-ai/harness/issues/993
	# @used-by :meth:`PriorAssistantContextReader.load_prior_context()`
	@staticmethod
	def __pick_newer(cur: tuple[int, str, Any] | None, rank: tuple[int, str], val: Any) -> tuple[int, str, Any] | None:
		return (rank[0], rank[1], val) if None is not val and (None is cur or rank > (cur[0], cur[1])) else cur
	# 2026-12-26 "Fix multi-turn SCOPE-1 policy compilation and cross-repo gate enforcement": https://github.com/dmitry-ai/harness/issues/993
	# @used-by :meth:`PriorAssistantContextReader.__resolve_response_file()`
	@staticmethod
	def __project_root_for_turn(st: Mapping[str, Any], turns_dir: Path) -> Path | None:
		raw = str(st.get('project_root') or '').strip()
		if raw:
			r: Path | None = Path(raw)
		elif 'turns' == turns_dir.name and 'data' == turns_dir.parent.name and '\ua616' == turns_dir.parent.parent.name:
			r = turns_dir.parent.parent.parent
		else:
			r = None
		return r
	# 2026-12-26 "Fix multi-turn SCOPE-1 policy compilation and cross-repo gate enforcement": https://github.com/dmitry-ai/harness/issues/993
	# @used-by :meth:`PriorAssistantContextReader.__read_excerpt()`
	@classmethod
	def __read_bounded_text(cls, path: Path) -> str:
		size = path.stat().st_size
		if cls.MAX_READ_BYTES >= size:
			raw = path.read_bytes()
		else:
			with path.open('rb') as fh:
				fh.seek(size - cls.MAX_READ_BYTES)
				raw = fh.read(cls.MAX_READ_BYTES)
		return raw.decode('utf-8', errors='replace')
	# 2026-12-26 "Fix multi-turn SCOPE-1 policy compilation and cross-repo gate enforcement": https://github.com/dmitry-ai/harness/issues/993
	# @used-by :meth:`PriorAssistantContextReader.__collect_window_history()`
	# @used-by :meth:`PriorAssistantContextReader.load_prior_context()`
	@classmethod
	def __read_excerpt(cls, resp_p: Path | None) -> tuple[str, str]:
		r: tuple[str, str] = ('', '')
		if None is not resp_p and resp_p.is_file() and (not HookWorkspaceLocator.is_link(resp_p)):
			try:
				raw = cls.__read_bounded_text(resp_p)
			except OSError:
				raw = ''
			if raw:
				body = HeaderRenderer.strip_leading(raw.lstrip('\ufeff'))
				r = PriorTurnContext.normalize_excerpt(body)
		return r
	# 2026-12-26 "Fix multi-turn SCOPE-1 policy compilation and cross-repo gate enforcement": https://github.com/dmitry-ai/harness/issues/993
	# @used-by :meth:`PriorAssistantContextReader.__read_prior_turn()`
	@staticmethod
	def __read_json_dict(path: Path) -> dict[str, Any] | None:
		r: dict[str, Any] | None = None
		if path.is_file() and (not HookWorkspaceLocator.is_link(path)):
			try:
				parsed = json.loads(path.read_text(encoding='utf-8'))
				if isinstance(parsed, dict):
					r = parsed
			except (OSError, ValueError):
				r = None
		return r
	# 2026-12-26 "Fix multi-turn SCOPE-1 policy compilation and cross-repo gate enforcement": https://github.com/dmitry-ai/harness/issues/993
	# @used-by :meth:`PriorAssistantContextReader.__collect_prior_turns()`
	@classmethod
	def __read_prior_turn(cls, sf: Path, cid_low: str, turn_key: str, cur_start: int | None) -> tuple[int, str, dict[str, Any]] | None:
		r: tuple[int, str, dict[str, Any]] | None = None
		if sf.stem != turn_key and (not sf.name.endswith(AUX_TURN_SUFFIXES)) and (not HookWorkspaceLocator.is_link(sf)):
			st = cls.__read_json_dict(sf)
			# 2026-12-27 "Add multi-turn conversation obligation memory and conversation default lifetime to PolicyCompilerService": https://github.com/dmitry-ai/harness/issues/1019
			if None is not st and cid_low == str(st.get('conversation_id') or '').strip().lower() and str(st.get('status') or '').strip().lower() not in cls.__EXCLUDED_STATUSES:
				raw_s = st.get('native_start_step')
				step = raw_s if int is type(raw_s) else -1
				if None is cur_start or step < cur_start:
					r = (step, sf.stem, st)
		return r
	# 2026-12-27 "Add multi-turn conversation obligation memory and conversation default lifetime to PolicyCompilerService": https://github.com/dmitry-ai/harness/issues/1019
	# @used-by :meth:`PriorAssistantContextReader.__extract_turn_requests()`
	@staticmethod
	def __req_compiled_limit(st: Mapping[str, Any], compiled: bool) -> int | None:
		ap = st.get('aspect_policy') if compiled and isinstance(st.get('aspect_policy'), Mapping) else None
		if None is ap:
			r: int | None = -1
		elif 'compiled_user_step' not in ap:
			r = None
		else:
			cus = ap.get('compiled_user_step')
			r = cus if int is type(cus) and 0 <= cus else -1
		return r
	# 2026-12-27 "Add multi-turn conversation obligation memory and conversation default lifetime to PolicyCompilerService": https://github.com/dmitry-ai/harness/issues/1019
	# @used-by :meth:`PriorAssistantContextReader.__extract_req_list()`
	@staticmethod
	def __req_step(req: Mapping[str, Any], fallback: int) -> int:
		rs = req.get('native_step') if 'native_step' in req else req.get('step')
		return rs if int is type(rs) and 0 <= rs else (fallback if 0 <= fallback else 0)
	# 2026-12-27 "Add multi-turn conversation obligation memory and conversation default lifetime to PolicyCompilerService": https://github.com/dmitry-ai/harness/issues/1019
	# @used-by :meth:`PriorAssistantContextReader.__resolve_response_file()`
	@classmethod
	def __resolve_conflict_evidence(cls, st: Mapping[str, Any], base_root: Path | None) -> Path | None:
		deliv = st.get('delivery') if isinstance(st.get('delivery'), Mapping) else None
		raw = str(deliv.get('conflict_evidence') or '').strip() if None is not deliv else ''
		r: Path | None = None
		if raw and None is not base_root:
			p = Path(raw)
			cand = p if p.is_absolute() else base_root / p
			hit = cls.__resolve_existing_file(cand)
			if None is not hit:
				try:
					if hit.resolve().is_relative_to(base_root.resolve()):
						r = hit
				except OSError:
					r = None
		return r
	# 2026-12-26 "Fix multi-turn SCOPE-1 policy compilation and cross-repo gate enforcement": https://github.com/dmitry-ai/harness/issues/993
	# @used-by :meth:`PriorAssistantContextReader.__resolve_conflict_evidence()`
	# @used-by :meth:`PriorAssistantContextReader.__resolve_response_file()`
	@classmethod
	def __resolve_existing_file(cls, cand: Path) -> Path | None:
		r: Path | None = None
		for probe in (cand, cls.__bucket_migrated_path(cand)):
			if None is not probe and probe.is_file() and (not HookWorkspaceLocator.is_link(probe)):
				r = probe
				break
		return r
	# 2026-12-26 "Fix multi-turn SCOPE-1 policy compilation and cross-repo gate enforcement": https://github.com/dmitry-ai/harness/issues/993
	# @used-by :meth:`PriorAssistantContextReader.__collect_window_history()`
	# @used-by :meth:`PriorAssistantContextReader.load_prior_context()`
	@classmethod
	def __resolve_response_file(cls, st: Mapping[str, Any], turns_dir: Path) -> Path | None:
		base_root = cls.__project_root_for_turn(st, turns_dir)
		r: Path | None = None
		for key in cls.__RESPONSE_SLOTS:
			sec = st.get(key)
			raw = str(sec.get('response_file') or '').strip() if isinstance(sec, Mapping) else ''
			if raw:
				p = Path(raw)
				cand = p if p.is_absolute() else (base_root / p if None is not base_root else p)
				hit = cls.__resolve_existing_file(cand)
				if None is not hit:
					r = hit
					break
		# 2026-12-27 "Add multi-turn conversation obligation memory and conversation default lifetime to PolicyCompilerService": https://github.com/dmitry-ai/harness/issues/1019
		if None is r:
			r = cls.__resolve_conflict_evidence(st, base_root)
		return r
	# 2026-12-26 "Fix multi-turn SCOPE-1 policy compilation and cross-repo gate enforcement": https://github.com/dmitry-ai/harness/issues/993
	# @used-by :meth:`Df.Harness.Completion.CompletionRefusalClassifier.CompletionRefusalClassifier.collect_conversation_context()`
	# @used-by :meth:`Df.Harness.Policy.DenialPolicyRefresher.DenialPolicyRefresher.__has_refresh_signal()`
	# @used-by :meth:`Df.Harness.Policy.PolicyCompilerService.PolicyCompilerService.compile_turn_policy()`
	# @used-by tests/101–120/106.py::T106::t3
	# @used-by tests/41–60/42.py::T42::t1
	# @used-by tests/41–60/42.py::T42::t9
	# @used-by tests/41–60/56.py::T56::t10
	# @used-by tests/41–60/56.py::T56::t2
	# @used-by tests/41–60/56.py::T56::t8
	@classmethod
	def load_prior_context(cls, turns_dir: Path, conversation_id: str, turn_key: str, cur_start: int | None) -> PriorTurnContext:
		# 2026-12-27 "Add multi-turn conversation obligation memory and conversation default lifetime to PolicyCompilerService": https://github.com/dmitry-ai/harness/issues/1019
		cid_low = str(conversation_id or '').strip().lower()
		turns = cls.__collect_prior_turns(turns_dir, cid_low, turn_key, cur_start)
		best_pol: tuple[int, str, Any] | None = None
		best_resp: tuple[int, str, Any] | None = None
		for step, stem, st in turns:
			rank = (step, stem)
			ap = st.get('aspect_policy')
			best_pol = cls.__pick_newer(best_pol, rank, ap if isinstance(ap, dict) else None)
			best_resp = cls.__pick_newer(best_resp, rank, cls.__resolve_response_file(st, turns_dir))
		pol = best_pol[2] if None is not best_pol else None
		ctx_txt, ctx_sha = cls.__read_excerpt(best_resp[2] if None is not best_resp else None)
		window = turns[-cls.MAX_WINDOW_TURNS:]
		p_reqs, p_excs, h_sha = cls.__collect_window_history(window, turns_dir, cls.__compiled_delta_keys(turns))
		# 2026-12-28
		# "Implement Emergency Mode CLI commands and policy compiler integration":
		# https://github.com/dmitry-ai/harness/issues/1146
		denials, _ = cls.__collect_recent_denials(turns_dir, cid_low, turn_key, window)
		return PriorTurnContext(policy=pol, assistant_excerpt=ctx_txt, excerpt_sha256=ctx_sha, prior_user_requests=p_reqs, prior_assistant_excerpts=p_excs, history_sha256=h_sha, recent_gate_denials=denials) if (None is not pol or ctx_txt or p_reqs or p_excs or denials) else PriorTurnContext.empty()