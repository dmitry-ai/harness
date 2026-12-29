# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping
from pathlib import Path
from typing import Any
# 2026-12-24 "Enforce RefusalBannerSpecification and semantic AskQuestionGate while retiring LitePromptSpecification": https://github.com/dmitry-ai/harness/issues/881
from Df.Harness.Gate.RefusalBannerSpecification import RefusalBannerSpecification
import hashlib
import json
import time
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
class AskQuestionGate:
	NAME = 'SCOPE-2-ASK-QUESTION-GATE'
	PRIORITY = 97
	# 2026-12-24 "Raise daemon policy extraction timeout and wire PreToolUse pending retry": https://github.com/dmitry-ai/harness/issues/892
	SEMANTIC_TIMEOUT_S = 12.0
	TOOLS = frozenset({'ask_question'})
	_SEMANTIC_CACHE: dict[str, dict[str, bool]] = {}
	__SEMANTIC_KEYS = ('pads_with_prior_progress_before_blocker', 'proposes_scope_deferral_or_turn_split', 'requests_gate_waiver_or_lite')
	# 2026-12-24 "Enforce RefusalBannerSpecification and semantic AskQuestionGate while retiring LitePromptSpecification": https://github.com/dmitry-ai/harness/issues/881
	# @used-by :func:`agent_tools.gates.ask_question_gate.check()`
	# @used-by tests/141–160/146.py::T146::t4
	def __init__(self, *, extractor: Any=None, timing_repo: Any=None) -> None:
		self.__extractor = extractor
		self.__timing_repo = timing_repo
	# @used-by :meth:`AskQuestionGate.check()`
	def __check_item(self, item: dict, *, refusal_ctx: bool, payload: Mapping[str, Any] | None, budget: dict[str, Any] | None=None) -> str | None:
		q_text = str(item.get('question') or '')
		opts = [str(opt or '') for opt in (item.get('options') or ())]
		combined = '\n'.join((q_text, *opts))
		if 'stop gate' in combined.lower():
			r: str | None = 'SCOPE-2-ASK-QUESTION-GATE: Do not use ask_question to park a blocked turn or bypass Stop Gate; fix Harness autonomously in a worktree or follow the refusal banner protocol.'
		elif any(('continuation.md' in opt.lower() and RefusalBannerSpecification.has_recommended_option((opt,)) for opt in opts)):
			r = 'SCOPE-2-ASK-QUESTION-GATE: Do not recommend mid-turn scope deferral via continuation.md under (Recommended); execute the full explicit request.'
		elif refusal_ctx:
			errs = RefusalBannerSpecification.validate_ask_question(q_text, opts)
			joined = '; '.join(errs)
			r = f'SCOPE-2-ASK-QUESTION-GATE: {joined}' if errs else None
		else:
			r = self.__check_semantic_item(q_text, opts, payload, budget=budget)
		return r
	# @used-by :meth:`AskQuestionGate.__check_item()`
	def __check_semantic_item(self, q_text: str, opts: list[str], payload: Mapping[str, Any] | None, *, budget: dict[str, Any] | None=None) -> str | None:
		r: str | None = None
		flags = self.__run_semantic_check(q_text, opts, payload, budget=budget)
		if None is not flags:
			tripped = [k for k in self.__SEMANTIC_KEYS if True is flags.get(k)]
			if tripped and RefusalBannerSpecification.validate_ask_question(q_text, opts):
				names = ', '.join(tripped)
				r = f'SCOPE-2-ASK-QUESTION-GATE: Semantic policy violation ({names}); resolve autonomously or follow the verbatim FILE-6 refusal banner protocol without (Recommended).'
		return r
	# 2026-12-24 "Raise daemon policy extraction timeout and wire PreToolUse pending retry": https://github.com/dmitry-ai/harness/issues/892
	# @used-by :meth:`AskQuestionGate.__run_semantic_check()`
	def __extract_semantic_flags(self, ext: Any, q_text: str, opts: list[str], budget: dict[str, Any] | None) -> dict[str, bool] | None:
		r: dict[str, bool] | None = None
		rem = self.SEMANTIC_TIMEOUT_S if None is budget else (0.0 if budget['timed_out'] else budget['deadline'] - time.monotonic())
		if 0.0 < rem:
			try:
				# 2026-12-29
				# "Route daemon policy adapters and classifiers through ControlPlaneGateway":
				# https://github.com/dmitry-ai/harness/issues/1287
				from Df.Harness.Model.ControlPlaneGateway import ControlPlaneGateway
				res = ControlPlaneGateway.invoke_extractor(ext, self.__build_semantic_prompt(q_text, opts), timeout=rem, profile='fast_classifier')
				r = self.__parse_semantic_flags(res.get('raw_text') if isinstance(res, Mapping) else None)
			except TimeoutError:
				if None is not budget:
					budget['timed_out'] = True
			except (OSError, RuntimeError, ValueError):
				r = None
		return r
	# @used-by :meth:`AskQuestionGate.__run_semantic_check()`
	def __resolve_extractor(self, payload: Mapping[str, Any] | None) -> Any:
		if None is not self.__extractor:
			r: Any = self.__extractor
		elif isinstance(payload, Mapping) and payload:
			r = self.__resolve_oc_extractor(payload) if self.__is_opencode_payload(payload) else self.__resolve_ag_extractor(payload)
		else:
			r = None
		return r
	# 2026-12-24 "Raise daemon policy extraction timeout and wire PreToolUse pending retry": https://github.com/dmitry-ai/harness/issues/892
	# @used-by :meth:`AskQuestionGate.__check_semantic_item()`
	def __run_semantic_check(self, q_text: str, opts: list[str], payload: Mapping[str, Any] | None, *, budget: dict[str, Any] | None=None) -> dict[str, bool] | None:
		ext = self.__resolve_extractor(payload)
		r: dict[str, bool] | None = None
		if None is not ext:
			key = hashlib.sha256(json.dumps({'options': opts, 'question': q_text}, ensure_ascii=False, sort_keys=True).encode('utf-8')).hexdigest()
			if key in self._SEMANTIC_CACHE:
				r = self._SEMANTIC_CACHE[key]
			else:
				parsed = self.__extract_semantic_flags(ext, q_text, opts, budget)
				if None is not parsed:
					self._SEMANTIC_CACHE[key] = parsed
					r = parsed
		return r
	# @used-by :func:`agent_tools.gates.ask_question_gate.check()`
	# @used-by tests/141–160/146.py::T146::t4
	def check(self, name: str, args: dict, payload: dict | None=None) -> str | None:
		r: str | None = None
		if 'ask_question' == name:
			questions = (args or {}).get('questions')
			if isinstance(questions, list):
				refusal_ctx = RefusalBannerSpecification.is_payload_refusal_context(payload, timing_repo=self.__timing_repo)
				# 2026-12-24 "Raise daemon policy extraction timeout and wire PreToolUse pending retry": https://github.com/dmitry-ai/harness/issues/892
				budget = {'deadline': time.monotonic() + self.SEMANTIC_TIMEOUT_S, 'timed_out': False}
				for item in questions:
					if isinstance(item, dict):
						hit = self.__check_item(item, refusal_ctx=refusal_ctx, payload=payload, budget=budget)
						if None is not hit:
							r = hit
							break
		return r
	# @used-by :meth:`AskQuestionGate.__extract_semantic_flags()`
	@staticmethod
	def __build_semantic_prompt(q_text: str, opts: list[str]) -> str:
		payload = json.dumps({'options': opts, 'question': q_text}, ensure_ascii=False)
		return f'Classify the agent ask_question prompt and return ONLY a JSON object with three boolean keys: "pads_with_prior_progress_before_blocker", "proposes_scope_deferral_or_turn_split", "requests_gate_waiver_or_lite". Input: {payload}'
	# @used-by :meth:`AskQuestionGate.__resolve_extractor()`
	@staticmethod
	def __is_opencode_payload(payload: Mapping[str, Any]) -> bool:
		plat = str(payload.get('platform') or '').strip().lower()
		sid = str(payload.get('sessionId') or payload.get('session_id') or '').strip()
		return 'opencode' == plat or bool(payload.get('dbPath')) or bool(payload.get('service')) or sid.startswith('ses_')
	# @used-by :meth:`AskQuestionGate.__extract_semantic_flags()`
	@classmethod
	def __parse_semantic_flags(cls, raw_text: Any) -> dict[str, bool] | None:
		# 2026-12-29
		# "Route daemon policy adapters and classifiers through ControlPlaneGateway":
		# https://github.com/dmitry-ai/harness/issues/1287
		from Df.Harness.Model.ControlPlaneGateway import ControlPlaneGateway
		try:
			obj = json.loads(ControlPlaneGateway.strip_json_fences(raw_text))
		except ValueError:
			obj = None
		return {k: bool(obj[k]) for k in cls.__SEMANTIC_KEYS} if isinstance(obj, dict) and all((isinstance(obj.get(k), bool) for k in cls.__SEMANTIC_KEYS)) else None
	# @used-by :meth:`AskQuestionGate.__resolve_extractor()`
	@staticmethod
	def __resolve_ag_extractor(payload: Mapping[str, Any]) -> Any:
		be = payload.get('backend')
		if None is be and str(payload.get('transcriptPath') or '').strip():
			from Df.Harness.Gate.HookWorkspaceLocator import HookWorkspaceLocator
			be = HookWorkspaceLocator.active_backend(Path(str(payload['transcriptPath'])).resolve(), None)
		if None is not payload.get('daemon') or None is not be or None is not payload.get('instance'):
			from Df.Harness.Platform.Antigravity.DaemonPolicyAdapter import DaemonPolicyAdapter
			r: Any = DaemonPolicyAdapter(daemon=payload.get('daemon'), backend=be, instance=payload.get('instance'), _ops={'expect_json': True})
		else:
			r = None
		return r
	# @used-by :meth:`AskQuestionGate.__resolve_extractor()`
	@staticmethod
	def __resolve_oc_extractor(payload: Mapping[str, Any]) -> Any:
		be = payload.get('backend')
		if None is be and str(payload.get('dbPath') or '').strip():
			from Df.Harness.Gate.HookWorkspaceLocator import HookWorkspaceLocator
			be, _ = HookWorkspaceLocator.active_opencode_backend(payload, None)
		if None is not payload.get('service') or None is not be or None is not payload.get('instance'):
			from Df.Harness.Platform.OpenCode.DaemonPolicyAdapter import DaemonPolicyAdapter as OcAdapter
			r: Any = OcAdapter(service=payload.get('service'), backend=be, instance=payload.get('instance'), _ops={'expect_json': True})
		else:
			r = None
		return r
	# @used-by tests/141–160/146.py::T146::t4
	@classmethod
	def clear_semantic_cache(cls) -> None:
		cls._SEMANTIC_CACHE.clear()