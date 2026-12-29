# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any
import dataclasses
import hashlib
import json
# 2026-12-26 "Fix multi-turn SCOPE-1 policy compilation and cross-repo gate enforcement": https://github.com/dmitry-ai/harness/issues/993
@dataclass(frozen=True)
class PriorTurnContext:
	# 2026-12-28
	# "Implement Emergency Mode CLI commands and policy compiler integration":
	# https://github.com/dmitry-ai/harness/issues/1146
	MAX_DENIALS = 8
	MAX_DENIALS_TOTAL_CHARS = 1600
	MAX_EXCERPT_CHARS = 2400
	# 2026-12-27 "Add multi-turn conversation obligation memory and conversation default lifetime to PolicyCompilerService": https://github.com/dmitry-ai/harness/issues/1019
	MAX_EXCERPTS_TOTAL_CHARS = 4800
	MAX_REQUESTS_TOTAL_CHARS = 3200
	MAX_WINDOW_TURNS = 8
	policy: Mapping[str, Any] | None = None
	assistant_excerpt: str = ''
	excerpt_sha256: str = ''
	# 2026-12-27 "Resolve user-referenced journal sections in PolicyCompilerService": https://github.com/dmitry-ai/harness/issues/997
	referenced_journal_specs: tuple[Mapping[str, str], ...] = ()
	referenced_specs_sha256: str = ''
	# 2026-12-27 "Add multi-turn conversation obligation memory and conversation default lifetime to PolicyCompilerService": https://github.com/dmitry-ai/harness/issues/1019
	prior_user_requests: tuple[Mapping[str, Any], ...] = ()
	prior_assistant_excerpts: tuple[Mapping[str, Any], ...] = ()
	history_sha256: str = ''
	# 2026-12-28
	# "Implement Emergency Mode CLI commands and policy compiler integration":
	# https://github.com/dmitry-ai/harness/issues/1146
	recent_gate_denials: tuple[Mapping[str, Any], ...] = ()
	# 2026-12-28
	# "Implement Emergency Mode CLI commands and policy compiler integration":
	# https://github.com/dmitry-ai/harness/issues/1146
	# @used-by :meth:`Df.Harness.Policy.PolicyCircuitBreaker.PolicyCircuitBreaker.compute_key()`
	# @used-by tests/101–120/106.py::T106::t3
	@property
	def denials_sha256(self) -> str:
		return self.compute_denials_sha(self.recent_gate_denials)
	# 2026-12-27 "Add multi-turn conversation obligation memory and conversation default lifetime to PolicyCompilerService": https://github.com/dmitry-ai/harness/issues/1019
	# @used-by :meth:`Df.Harness.Policy.PolicyCompilerService.PolicyCompilerService.__compile_unlocked()`
	# @used-by tests/41–60/56.py::T56::t1
	def with_policy(self, policy: Mapping[str, Any] | None) -> PriorTurnContext:
		return dataclasses.replace(self, policy=policy)
	# 2026-12-28
	# "Implement Emergency Mode CLI commands and policy compiler integration":
	# https://github.com/dmitry-ai/harness/issues/1146
	# @used-by tests/101–120/106.py::T106::t2
	def with_recent_gate_denials(self, denials: Sequence[Mapping[str, Any]]) -> PriorTurnContext:
		norm, _ = self.normalize_denials(denials)
		return dataclasses.replace(self, recent_gate_denials=norm)
	# 2026-12-27 "Resolve user-referenced journal sections in PolicyCompilerService": https://github.com/dmitry-ai/harness/issues/997
	# @used-by :meth:`Df.Harness.Policy.PolicyCompilerService.PolicyCompilerService.compile_turn_policy()`
	# @used-by tests/41–60/42.py::T42::t12
	# @used-by tests/41–60/56.py::T56::t1
	def with_referenced_specs(self, specs: Sequence[Mapping[str, str]], specs_sha256: str='') -> PriorTurnContext:
		# 2026-12-27 "Add multi-turn conversation obligation memory and conversation default lifetime to PolicyCompilerService": https://github.com/dmitry-ai/harness/issues/1019
		return dataclasses.replace(self, referenced_journal_specs=tuple(specs or ()), referenced_specs_sha256=str(specs_sha256 or ''))
	# 2026-12-27 "Add multi-turn conversation obligation memory and conversation default lifetime to PolicyCompilerService": https://github.com/dmitry-ai/harness/issues/1019
	# @used-by :meth:`PriorTurnContext.normalize_window()`
	@staticmethod
	def __bound_entries(items: Sequence[dict[str, Any]], budget: int) -> tuple[dict[str, Any], ...]:
		kept: list[dict[str, Any]] = []
		rem = max(0, int(budget))
		for entry in reversed(items):
			if 0 >= rem:
				break
			txt = str(entry.get('text') or '').strip()
			if not txt:
				continue
			if len(txt) <= rem:
				kept.append({**entry, 'text': txt})
				rem -= len(txt)
			else:
				tail = txt[-rem:].strip()
				if tail:
					kept.append({**entry, 'text': tail})
				rem = 0
		kept.reverse()
		return tuple(kept)
	# 2026-12-27 "Add multi-turn conversation obligation memory and conversation default lifetime to PolicyCompilerService": https://github.com/dmitry-ai/harness/issues/1019
	# @used-by :meth:`PriorTurnContext.normalize_window()`
	@classmethod
	def __norm_excerpt_items(cls, items: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
		out: list[dict[str, Any]] = []
		for item in items or ():
			if isinstance(item, Mapping):
				txt = cls.normalize_excerpt(str(item.get('text') or ''))[0]
				if txt:
					step = item.get('native_step')
					out.append({'native_step': step if int is type(step) and 0 <= step else 0, 'text': txt, 'turn_key': str(item.get('turn_key') or '').strip()})
		return out
	# 2026-12-27 "Add multi-turn conversation obligation memory and conversation default lifetime to PolicyCompilerService": https://github.com/dmitry-ai/harness/issues/1019
	# @used-by :meth:`PriorTurnContext.normalize_window()`
	@staticmethod
	def __norm_request_items(items: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
		out: list[dict[str, Any]] = []
		for item in items or ():
			if isinstance(item, Mapping):
				txt = str(item.get('text') or '').strip()
				if txt:
					step = item.get('native_step')
					src = str(item.get('source_kind') or '').strip().lower()
					eff_src = 'clarification' if 'clarification' == src else 'user_input'
					out.append({'native_step': step if int is type(step) and 0 <= step else 0, 'policy_compiled': bool(item.get('policy_compiled', False)), 'source_kind': eff_src, 'status': str(item.get('status') or '').strip().lower(), 'text': txt, 'turn_key': str(item.get('turn_key') or '').strip()})
		return out
	# 2026-12-28
	# "Implement Emergency Mode CLI commands and policy compiler integration":
	# https://github.com/dmitry-ai/harness/issues/1146
	# @used-by :meth:`PriorTurnContext.denials_sha256()`
	# @used-by :meth:`PriorTurnContext.normalize_denials()`
	@staticmethod
	def compute_denials_sha(denials: Sequence[Mapping[str, Any]]) -> str:
		if not denials:
			r = ''
		else:
			enc = json.dumps([dict(d) for d in denials], ensure_ascii=False, sort_keys=True, separators=(',', ':'))
			r = hashlib.sha256(enc.encode('utf-8')).hexdigest()
		return r
	# 2026-12-27 "Add multi-turn conversation obligation memory and conversation default lifetime to PolicyCompilerService": https://github.com/dmitry-ai/harness/issues/1019
	# @used-by :meth:`PriorTurnContext.normalize_window()`
	@staticmethod
	def compute_history_sha(requests: Sequence[Mapping[str, Any]], excerpts: Sequence[Mapping[str, Any]]) -> str:
		if not requests and (not excerpts):
			r = ''
		else:
			enc = json.dumps({'prior_assistant_excerpts': [dict(e) for e in excerpts], 'prior_user_requests': [dict(q) for q in requests]}, ensure_ascii=False, sort_keys=True, separators=(',', ':'))
			r = hashlib.sha256(enc.encode('utf-8')).hexdigest()
		return r
	# 2026-12-26 "Fix multi-turn SCOPE-1 policy compilation and cross-repo gate enforcement": https://github.com/dmitry-ai/harness/issues/993
	# @used-by :meth:`Df.Harness.Policy.PriorAssistantContextReader.PriorAssistantContextReader.load_prior_context()`
	# @used-by :meth:`PriorTurnContext.from_value()`
	# @used-by tests/101–120/106.py::T106::t2
	# @used-by tests/41–60/42.py::T42::t12
	@classmethod
	def empty(cls) -> PriorTurnContext:
		return cls()
	# 2026-12-26 "Fix multi-turn SCOPE-1 policy compilation and cross-repo gate enforcement": https://github.com/dmitry-ai/harness/issues/993
	# @used-by :meth:`Df.Harness.Policy.PolicyCompilerService.PolicyCompilerService.__compile_unlocked()`
	# @used-by :meth:`Df.Harness.Policy.PolicyCompilerService.PolicyCompilerService.__resolve_prior_context()`
	# @used-by :meth:`Df.Harness.Policy.PolicyPromptBuilder.PolicyPromptBuilder.build()`
	@classmethod
	def from_value(cls, value: Mapping[str, Any] | PriorTurnContext | None) -> PriorTurnContext:
		if isinstance(value, cls):
			r = value
		elif isinstance(value, Mapping):
			r = cls(policy=value)
		else:
			r = cls.empty()
		return r
	# 2026-12-28
	# "Implement Emergency Mode CLI commands and policy compiler integration":
	# https://github.com/dmitry-ai/harness/issues/1146
	# @used-by :meth:`Df.Harness.Policy.DenialPolicyRefresher.DenialPolicyRefresher.__merge_denial()`
	# @used-by :meth:`Df.Harness.Policy.PolicyPromptBuilder.PolicyPromptBuilder.__norm_denials()`
	# @used-by :meth:`Df.Harness.Policy.PriorAssistantContextReader.PriorAssistantContextReader.__collect_recent_denials()`
	# @used-by :meth:`PriorTurnContext.with_recent_gate_denials()`
	# @used-by tests/101–120/106.py::T106::t2
	@classmethod
	def normalize_denials(cls, items: Sequence[Mapping[str, Any]] | None) -> tuple[tuple[dict[str, str], ...], str]:
		kept, rem = ([], cls.MAX_DENIALS_TOTAL_CHARS)
		for it in reversed(list(items or ())[-cls.MAX_DENIALS:]):
			if isinstance(it, Mapping):
				ent = {'denied_at': str(it.get('denied_at') or '').strip(), 'gate_name': str(it.get('gate_name') or '').strip(), 'reason': str(it.get('reason') or '').strip()[:240], 'target_display': str(it.get('target_display') or '').strip()[:120], 'tool_name': str(it.get('tool_name') or '').strip()}
				size = len(ent['gate_name']) + len(ent['reason']) + len(ent['target_display'])
				if (ent['gate_name'] or ent['reason']) and size <= rem:
					kept.append(ent)
					rem -= size
		kept.reverse()
		return (tuple(kept), cls.compute_denials_sha(kept))
	# 2026-12-26 "Fix multi-turn SCOPE-1 policy compilation and cross-repo gate enforcement": https://github.com/dmitry-ai/harness/issues/993
	# @used-by :meth:`Df.Harness.Policy.PolicyPromptBuilder.PolicyPromptBuilder.__norm_prior_context()`
	# @used-by :meth:`Df.Harness.Policy.PriorAssistantContextReader.PriorAssistantContextReader.__read_excerpt()`
	# @used-by :meth:`PriorTurnContext.__norm_excerpt_items()`
	# @used-by :meth:`PriorTurnContext.with_excerpt()`
	@classmethod
	def normalize_excerpt(cls, text: str | None) -> tuple[str, str]:
		clean = str(text or '').strip()
		if cls.MAX_EXCERPT_CHARS < len(clean):
			clean = clean[-cls.MAX_EXCERPT_CHARS:].strip()
		return (clean, hashlib.sha256(clean.encode('utf-8')).hexdigest()) if clean else ('', '')
	# 2026-12-27 "Add multi-turn conversation obligation memory and conversation default lifetime to PolicyCompilerService": https://github.com/dmitry-ai/harness/issues/1019
	# @used-by :meth:`Df.Harness.Policy.PolicyPromptBuilder.PolicyPromptBuilder.__norm_prior_window()`
	# @used-by :meth:`Df.Harness.Policy.PriorAssistantContextReader.PriorAssistantContextReader.__collect_window_history()`
	# @used-by tests/41–60/56.py::T56::t1
	@classmethod
	def normalize_window(cls, requests: Sequence[Mapping[str, Any]], excerpts: Sequence[Mapping[str, Any]]) -> tuple[tuple[dict[str, Any], ...], tuple[dict[str, Any], ...], str]:
		n_reqs = cls.__bound_entries(cls.__norm_request_items(requests), cls.MAX_REQUESTS_TOTAL_CHARS)
		n_excs = cls.__bound_entries(cls.__norm_excerpt_items(excerpts), cls.MAX_EXCERPTS_TOTAL_CHARS)
		return (n_reqs, n_excs, cls.compute_history_sha(n_reqs, n_excs))
	# 2026-12-26 "Fix multi-turn SCOPE-1 policy compilation and cross-repo gate enforcement": https://github.com/dmitry-ai/harness/issues/993
	# @used-by tests/41–60/42.py::T42::t3
	@classmethod
	def with_excerpt(cls, excerpt: str | None, policy: Mapping[str, Any] | None=None) -> PriorTurnContext:
		clean, sha = cls.normalize_excerpt(excerpt)
		return cls(policy=policy, assistant_excerpt=clean, excerpt_sha256=sha)
