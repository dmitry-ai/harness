# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any
import hashlib
# 2026-12-26 "Fix multi-turn SCOPE-1 policy compilation and cross-repo gate enforcement": https://github.com/dmitry-ai/harness/issues/993
@dataclass(frozen=True)
class PriorTurnContext:
	MAX_EXCERPT_CHARS = 2400
	policy: Mapping[str, Any] | None = None
	assistant_excerpt: str = ''
	excerpt_sha256: str = ''
	# 2026-12-26 "Fix multi-turn SCOPE-1 policy compilation and cross-repo gate enforcement": https://github.com/dmitry-ai/harness/issues/993
	# @used-by :meth:`Df.Harness.Policy.PriorAssistantContextReader.PriorAssistantContextReader.load_prior_context()`
	# @used-by :meth:`PriorTurnContext.from_value()`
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
	# 2026-12-26 "Fix multi-turn SCOPE-1 policy compilation and cross-repo gate enforcement": https://github.com/dmitry-ai/harness/issues/993
	# @used-by :meth:`Df.Harness.Policy.PolicyPromptBuilder.PolicyPromptBuilder.__norm_prior_context()`
	# @used-by :meth:`Df.Harness.Policy.PriorAssistantContextReader.PriorAssistantContextReader.__read_excerpt()`
	# @used-by :meth:`PriorTurnContext.with_excerpt()`
	@classmethod
	def normalize_excerpt(cls, text: str | None) -> tuple[str, str]:
		clean = str(text or '').strip()
		if cls.MAX_EXCERPT_CHARS < len(clean):
			clean = clean[-cls.MAX_EXCERPT_CHARS:].strip()
		return (clean, hashlib.sha256(clean.encode('utf-8')).hexdigest()) if clean else ('', '')
	# 2026-12-26 "Fix multi-turn SCOPE-1 policy compilation and cross-repo gate enforcement": https://github.com/dmitry-ai/harness/issues/993
	# @used-by tests/41–60/42.py::T42::t3
	@classmethod
	def with_excerpt(cls, excerpt: str | None, policy: Mapping[str, Any] | None=None) -> PriorTurnContext:
		clean, sha = cls.normalize_excerpt(excerpt)
		return cls(policy=policy, assistant_excerpt=clean, excerpt_sha256=sha)