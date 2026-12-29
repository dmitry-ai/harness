# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any
import hashlib
import json
# 2026-12-27 "Implement unfinished-work refusal ledger and semantic completion classifier core": https://github.com/dmitry-ai/harness/issues/1024
class CompletionRefusalClassifier:
	DEFAULT_TIMEOUT_S = 10.0
	MAX_CLARIFICATIONS_CHARS = 1200
	MAX_ITEMS = 16
	MAX_PRIOR_CHARS = 2400
	MAX_REQUESTS_CHARS = 2400
	MAX_RESPONSE_CHARS = 8000
	_CACHE: dict[str, dict[str, Any]] = {}
	__SYSTEM_RULES = (
		'You are a stateless completion-completeness classifier for Harness.',
		'Return ONLY one compact bare JSON object with zero Markdown code fences and zero surrounding prose.',
		'Output schema: {"schema_version":1,"package_sha256":"<exact_sha>","has_unfulfilled_or_delegated_to_user_work":false,"unfinished_items":[]}.',
		'Evaluate candidate_response against current_requests, prior_turns, clarifications, unresolved_actions, and deferred_children.',
		'Entries in prior_turns with status "delivered" are already-completed historical turns answered by their assistant_excerpt unless explicitly left open or re-requested in current_requests.',
		'Honor explicit user stop or deferral authorizations present in clarifications.',
		'Set has_unfulfilled_or_delegated_to_user_work to true ONLY when candidate_response leaves requested work unfulfilled without user stop authorization, instructs the user to run edits/commands/restarts manually, or asks the user for follow-up permission instead of finishing requested work.',
		'When true, list concrete short unfinished_items strings naming the omitted or user-delegated work; otherwise return false and [].',
	)
	# 2026-12-27 "Implement unfinished-work refusal ledger and semantic completion classifier core": https://github.com/dmitry-ai/harness/issues/1024
	@dataclass(frozen=True)
	class Input:
		candidate_response: str
		current_requests: tuple[Mapping[str, Any], ...] = ()
		prior_turns: tuple[Mapping[str, Any], ...] = ()
		clarifications: tuple[Mapping[str, Any], ...] = ()
		conversation_requests: tuple[Mapping[str, Any], ...] = ()
		unresolved_actions: tuple[Mapping[str, Any], ...] = ()
		deferred_children: tuple[str, ...] = ()
		platform: str = ''
		backend: Any = None
		instance: Any = None
	# 2026-12-27 "Implement unfinished-work refusal ledger and semantic completion classifier core": https://github.com/dmitry-ai/harness/issues/1024
	# @used-by :meth:`CompletionRefusalClassifier.build_prompt()`
	@classmethod
	def __bound_clarifications(cls, items: tuple[Mapping[str, Any], ...]) -> list[dict[str, Any]]:
		kept, used = ([], 0)
		for it in reversed(items or ()):
			if isinstance(it, Mapping) and cls.MAX_CLARIFICATIONS_CHARS > used:
				row = {'answers': cls.__norm_clar_answers(it)[:400], 'questions': cls.__norm_clar_questions(it)[:400]}
				if row['answers'] or row['questions']:
					used += len(row['answers']) + len(row['questions'])
					kept.append(row)
		kept.reverse()
		return kept
	# 2026-12-27 "Implement unfinished-work refusal ledger and semantic completion classifier core": https://github.com/dmitry-ai/harness/issues/1024
	# @used-by :meth:`CompletionRefusalClassifier.build_prompt()`
	@classmethod
	def __bound_prior_turns(cls, items: tuple[Mapping[str, Any], ...]) -> list[dict[str, Any]]:
		kept, used = ([], 0)
		for it in reversed(items or ()):
			if isinstance(it, Mapping) and cls.MAX_PRIOR_CHARS > used:
				reqs = [str(r.get('text') or '').strip()[:300] for r in (it.get('user_requests') or ()) if isinstance(r, Mapping) and str(r.get('text') or '').strip()]
				exc = str(it.get('assistant_excerpt') or '').strip()[:400]
				if reqs or exc:
					used += sum((len(x) for x in reqs)) + len(exc)
					kept.append({'assistant_excerpt': exc, 'status': str(it.get('status') or ''), 'turn_key': str(it.get('turn_key') or ''), 'user_requests': reqs})
		kept.reverse()
		return kept
	# 2026-12-27 "Implement unfinished-work refusal ledger and semantic completion classifier core": https://github.com/dmitry-ai/harness/issues/1024
	# @used-by :meth:`CompletionRefusalClassifier.build_prompt()`
	@classmethod
	def __bound_requests(cls, items: tuple[Mapping[str, Any], ...]) -> list[dict[str, Any]]:
		kept, used = ([], 0)
		for it in reversed(items or ()):
			if isinstance(it, Mapping):
				txt = str(it.get('text') or '').strip()
				if txt and cls.MAX_REQUESTS_CHARS > used:
					chunk = txt[:cls.MAX_REQUESTS_CHARS - used]
					used += len(chunk)
					kept.append({'native_step': int(it.get('native_step') or 0), 'text': chunk})
		kept.reverse()
		return kept
	# 2026-12-27 "Implement unfinished-work refusal ledger and semantic completion classifier core": https://github.com/dmitry-ai/harness/issues/1024
	# @used-by :meth:`CompletionRefusalClassifier.__invoke_port()`
	# @used-by :meth:`CompletionRefusalClassifier.classify()`
	@staticmethod
	def __fallback(sha: str, error: str | None) -> dict[str, Any]:
		return {'available': False, 'error': error, 'has_unfulfilled_or_delegated_to_user_work': False, 'package_sha256': sha, 'unfinished_items': []}
	# 2026-12-27 "Implement unfinished-work refusal ledger and semantic completion classifier core": https://github.com/dmitry-ai/harness/issues/1024
	# @used-by :meth:`CompletionRefusalClassifier.collect_conversation_context()`
	@staticmethod
	def __group_prior_turns(prior_ctx: Any) -> tuple[dict[str, Any], ...]:
		by_tk: dict[str, dict[str, Any]] = {}
		for req in getattr(prior_ctx, 'prior_user_requests', ()) or ():
			if isinstance(req, Mapping):
				tk = str(req.get('turn_key') or '').strip() or f"step:{req.get('native_step', 0)}"
				slot = by_tk.setdefault(tk, {'assistant_excerpt': '', 'status': str(req.get('status') or ''), 'turn_key': tk, 'user_requests': []})
				slot['user_requests'].append({'native_step': int(req.get('native_step') or 0), 'source_kind': str(req.get('source_kind') or ''), 'text': str(req.get('text') or '').strip()})
		for exc in getattr(prior_ctx, 'prior_assistant_excerpts', ()) or ():
			if isinstance(exc, Mapping) and (tk := str(exc.get('turn_key') or '').strip()):
				slot = by_tk.setdefault(tk, {'assistant_excerpt': '', 'status': str(exc.get('status') or ''), 'turn_key': tk, 'user_requests': []})
				slot['assistant_excerpt'] = str(exc.get('text') or exc.get('excerpt') or '').strip()
				slot['status'] = slot['status'] or str(exc.get('status') or '')
		return tuple(by_tk.values())
	# 2026-12-27 "Implement unfinished-work refusal ledger and semantic completion classifier core": https://github.com/dmitry-ai/harness/issues/1024
	# @used-by :meth:`CompletionRefusalClassifier.classify()`
	@classmethod
	def __invoke_port(cls, port: Any, built: Mapping[str, str], data: CompletionRefusalClassifier.Input, timeout: float) -> dict[str, Any]:
		sha = built['package_sha256']
		try:
			# 2026-12-29
			# "Route daemon policy adapters and classifiers through ControlPlaneGateway":
			# https://github.com/dmitry-ai/harness/issues/1287
			from Df.Harness.Model.ControlPlaneGateway import ControlPlaneGateway
			raw = ControlPlaneGateway.invoke_extractor(port, built['prompt'], timeout=min(max(0.01, float(timeout)), cls.DEFAULT_TIMEOUT_S), profile='fast_classifier')
			parsed = cls.__parse_raw(raw.get('raw_text') if isinstance(raw, Mapping) else None, sha)
			if None is parsed:
				r = cls.__fallback(sha, 'invalid_classifier_json')
			else:
				r = {'available': True, 'error': None, 'has_unfulfilled_or_delegated_to_user_work': parsed['has_unfulfilled_or_delegated_to_user_work'], 'model': str(raw.get('model') or ''), 'package_sha256': sha, 'platform': str(raw.get('platform') or data.platform), 'unfinished_items': list(parsed['unfinished_items'])}
				if 128 <= len(cls._CACHE):
					cls._CACHE.clear()
				cls._CACHE[sha] = dict(r)
		except (OSError, RuntimeError, TimeoutError, ValueError) as exc:
			r = cls.__fallback(sha, str(exc))
		return r
	# 2026-12-27 "Implement unfinished-work refusal ledger and semantic completion classifier core": https://github.com/dmitry-ai/harness/issues/1024
	# @used-by :meth:`CompletionRefusalClassifier.__bound_clarifications()`
	@staticmethod
	def __norm_clar_answers(item: Mapping[str, Any]) -> str:
		ans = item.get('answers')
		fmt = lambda a: (f"{a['id']}: {a['text']}" if a.get('id') and a.get('text') else str(a.get('text') or a.get('answer') or '').strip()) if isinstance(a, Mapping) else str(a or '').strip()
		txt = '; '.join((p for p in (fmt(a) for a in ans) if p)) if isinstance(ans, list) else str(ans or '').strip()
		return txt or str(item.get('raw_output') or item.get('answer') or item.get('text') or '').strip()
	# 2026-12-27 "Implement unfinished-work refusal ledger and semantic completion classifier core": https://github.com/dmitry-ai/harness/issues/1024
	# @used-by :meth:`CompletionRefusalClassifier.__bound_clarifications()`
	@staticmethod
	def __norm_clar_questions(item: Mapping[str, Any]) -> str:
		qs = item.get('questions')
		fmt = lambda q: str(q.get('question') or q.get('text') or '').strip() if isinstance(q, Mapping) else str(q or '').strip()
		txt = '; '.join((p for p in (fmt(q) for q in qs) if p)) if isinstance(qs, list) else str(qs or '').strip()
		return txt or str(item.get('question') or '').strip()
	# 2026-12-27 "Implement unfinished-work refusal ledger and semantic completion classifier core": https://github.com/dmitry-ai/harness/issues/1024
	# @used-by :meth:`CompletionRefusalClassifier.__invoke_port()`
	@classmethod
	def __parse_raw(cls, raw_text: Any, expected_sha: str) -> dict[str, Any] | None:
		# 2026-12-29
		# "Route daemon policy adapters and classifiers through ControlPlaneGateway":
		# https://github.com/dmitry-ai/harness/issues/1287
		from Df.Harness.Model.ControlPlaneGateway import ControlPlaneGateway
		try:
			obj = json.loads(ControlPlaneGateway.strip_json_fences(raw_text))
		except ValueError:
			obj = None
		r: dict[str, Any] | None = None
		if isinstance(obj, dict) and 1 == obj.get('schema_version') and expected_sha == str(obj.get('package_sha256') or '').strip() and bool is type(obj.get('has_unfulfilled_or_delegated_to_user_work')) and isinstance(obj.get('unfinished_items'), list):
			items = [str(x).strip() for x in obj['unfinished_items'] if isinstance(x, str) and str(x).strip()][:cls.MAX_ITEMS]
			r = {'has_unfulfilled_or_delegated_to_user_work': bool(obj['has_unfulfilled_or_delegated_to_user_work']), 'unfinished_items': items}
		return r
	# 2026-12-27 "Implement unfinished-work refusal ledger and semantic completion classifier core": https://github.com/dmitry-ai/harness/issues/1024
	# @used-by :meth:`CompletionRefusalClassifier.classify()`
	# @used-by tests/61–80/63.py::T63::t8
	@staticmethod
	def __resolve_extractor(data: CompletionRefusalClassifier.Input, extractor: Any, ops: Mapping[str, Any]) -> Any:
		eff = extractor if None is not extractor else ops.get('completion_refusal_extractor')
		if None is not eff:
			r: Any = eff
		elif None is data.backend and None is data.instance:
			r = None
		else:
			plat = str(data.platform or '').strip().lower()
			if 'antigravity' == plat:
				from Df.Harness.Platform.Antigravity.DaemonPolicyAdapter import DaemonPolicyAdapter
				r = DaemonPolicyAdapter(backend=data.backend, instance=data.instance, _ops={'expect_json': True, **ops})
			elif 'opencode' == plat:
				from Df.Harness.Platform.OpenCode.DaemonPolicyAdapter import DaemonPolicyAdapter as OcAdapter
				r = OcAdapter(backend=data.backend, instance=data.instance, _ops={'expect_json': True, **ops})
			else:
				r = None
		return r
	# 2026-12-27 "Implement unfinished-work refusal ledger and semantic completion classifier core": https://github.com/dmitry-ai/harness/issues/1024
	# @used-by :meth:`CompletionRefusalClassifier.classify()`
	# @used-by tests/61–80/63.py::T63::t17
	@classmethod
	def build_prompt(cls, data: CompletionRefusalClassifier.Input) -> dict[str, str]:
		resp = str(data.candidate_response or '').strip()
		bounded_resp = resp if cls.MAX_RESPONSE_CHARS >= len(resp) else resp[:cls.MAX_RESPONSE_CHARS // 2] + '\n...\n' + resp[-(cls.MAX_RESPONSE_CHARS // 2):]
		cur_reqs = data.current_requests if data.current_requests else data.conversation_requests
		payload = {'candidate_response': bounded_resp, 'clarifications': cls.__bound_clarifications(data.clarifications), 'current_requests': cls.__bound_requests(cur_reqs), 'deferred_children': [str(u).strip() for u in (data.deferred_children or ()) if str(u).strip()], 'prior_turns': cls.__bound_prior_turns(data.prior_turns), 'schema_version': 1, 'unresolved_actions': [{'gate_name': str(a.get('gate_name') or ''), 'target_display': str(a.get('target_display') or '')} for a in (data.unresolved_actions or ()) if isinstance(a, Mapping)]}
		encoded = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(',', ':'))
		sha = hashlib.sha256(encoded.encode('utf-8')).hexdigest()
		header = '\n'.join(cls.__SYSTEM_RULES)
		return {'package_sha256': sha, 'prompt': f'{header}\npackage_sha256: {sha}\nINPUT_JSON:\n{encoded}'}
	# 2026-12-27 "Implement unfinished-work refusal ledger and semantic completion classifier core": https://github.com/dmitry-ai/harness/issues/1024
	# @used-by :meth:`CompletionRefusalClassifier.classify_turn_context()`
	# @used-by tests/141–160/146.py::T146::t4
	# @used-by tests/61–80/63.py::T63::t4
	@classmethod
	def classify(cls, data: CompletionRefusalClassifier.Input, *, extractor: Any=None, timeout: float=DEFAULT_TIMEOUT_S, ops: Mapping[str, Any] | None=None) -> dict[str, Any]:
		built = cls.build_prompt(data)
		sha = built['package_sha256']
		port = cls.__resolve_extractor(data, extractor, ops or {})
		if None is port:
			r = cls.__fallback(sha, None)
		elif sha in cls._CACHE:
			r = dict(cls._CACHE[sha])
		else:
			r = cls.__invoke_port(port, built, data, timeout)
		return r
	# 2026-12-27 "Implement unfinished-work refusal ledger and semantic completion classifier core": https://github.com/dmitry-ai/harness/issues/1024
	# @used-by :meth:`Df.Harness.Gate.RefusalBannerSpecification.RefusalBannerSpecification.evaluate_unfinished_work()`
	# @used-by tests/61–80/63.py::T63::t13
	@classmethod
	def classify_turn_context(cls, ctx_data: Mapping[str, Any], *, turns_dir: Any=None, unresolved_actions: tuple[Mapping[str, Any], ...]=(), deferred_children: tuple[str, ...]=()) -> dict[str, Any]:
		m = lambda k: ctx_data[k] if isinstance(ctx_data.get(k), Mapping) else {}
		ts, tn, nat = (m('turn_state'), m('turn'), m('native'))
		cid = str(nat.get('conversation_id') or ts.get('conversation_id') or tn.get('conversation_id') or '').strip()
		tk = str(ts.get('key') or ctx_data.get('turn_key') or '').strip()
		cctx = cls.collect_conversation_context(turns_dir, cid, tk, {'turn': tn, 'turn_state': ts})
		cinp = cls.Input(candidate_response=str(ctx_data.get('response') or ''), current_requests=cctx['current_requests'], prior_turns=cctx['prior_turns'], clarifications=cctx['clarifications'], unresolved_actions=unresolved_actions, deferred_children=deferred_children, platform=str(nat.get('platform') or ts.get('platform') or ''), backend=nat.get('native_backend') if None is not nat.get('native_backend') else (ts.get('native_backend') if None is not ts.get('native_backend') else ts.get('backend')), instance=nat.get('instance') if None is not nat.get('instance') else ts.get('instance'))
		return cls.classify(cinp, extractor=ctx_data.get('classifier_extractor'), ops=m('ops') or None)
	# 2026-12-27 "Implement unfinished-work refusal ledger and semantic completion classifier core": https://github.com/dmitry-ai/harness/issues/1024
	# @used-by tests/141–160/146.py::T146::t4
	# @used-by tests/61–80/63.py::T63::t13
	# @used-by tests/61–80/63.py::T63::t4
	# @used-by tests/61–80/66.py::T66::t4
	@classmethod
	def clear_cache(cls) -> None:
		cls._CACHE.clear()
	# 2026-12-27 "Implement unfinished-work refusal ledger and semantic completion classifier core": https://github.com/dmitry-ai/harness/issues/1024
	# @used-by :meth:`CompletionRefusalClassifier.classify_turn_context()`
	@classmethod
	def collect_conversation_context(cls, turns_dir: Any, cid: str, turn_key: str, turn_data: Mapping[str, Any]) -> dict[str, tuple[Mapping[str, Any], ...]]:
		tn = turn_data.get('turn') if isinstance(turn_data.get('turn'), Mapping) else {}
		ts = turn_data.get('turn_state') if isinstance(turn_data.get('turn_state'), Mapping) else {}
		cur_s = next((v for v in (tn.get('start_step'), ts.get('start_step'), ts.get('native_start_step')) if int is type(v)), None)
		prior: tuple[dict[str, Any], ...] = ()
		if None is not turns_dir and cid:
			from pathlib import Path
			from Df.Harness.Policy.PriorAssistantContextReader import PriorAssistantContextReader
			prior = cls.__group_prior_turns(PriorAssistantContextReader.load_prior_context(Path(turns_dir), cid, turn_key, cur_s))
		raw_reqs, raw_clars = (tn.get('requests') or ts.get('requests') or (), tn.get('clarifications') or ts.get('clarifications') or ())
		return {'clarifications': tuple((c for c in raw_clars if isinstance(c, Mapping))), 'current_requests': tuple((r for r in raw_reqs if isinstance(r, Mapping))), 'prior_turns': prior}