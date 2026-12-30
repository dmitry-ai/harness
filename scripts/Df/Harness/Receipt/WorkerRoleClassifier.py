# 2026-12-22 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import Any
import re
# 2026-12-22 "Implement cross-platform code-worker role and quota-gated flat orchestration": https://github.com/dmitry-ai/harness/issues/820
class WorkerRoleClassifier:
	__AF_RE = re.compile(r'\baf\b', re.I)
	# 2026-12-30
	# "Enforce quota-gated ORACLE concurrency and upwork-aa role classification":
	# https://github.com/dmitry-ai/harness/issues/1353
	__EXACT_ROLES = {'arch-auditor': 'ARCH', 'arch-strategist': 'STRATEGIST', 'code-worker': 'BUILDER', 'freestyle-oracle': 'ORACLE', 'self': 'SELF', 'upwork-aa': 'AA'}
	__SPAWN_AGENT_RE = re.compile(r'(?i)"(?:task_name|agent_type|subagent_type|role|agent)"\s*:\s*"([^"]+)"')
	# @used-by :meth:`WorkerRoleClassifier.classify_role()`
	# @used-by :meth:`WorkerRoleClassifier.is_aa_child()`
	# @used-by :meth:`WorkerRoleClassifier.is_builder_agent()`
	@staticmethod
	def __norm_agent(raw: Any) -> str:
		text = str(raw or '').strip().replace('\\', '/')
		return Path(text).stem.strip().lower() if text else ''
	# @used-by :meth:`Df.Harness.Gate.SubagentConcurrencyPreToolGate.SubagentConcurrencyPreToolGate.__is_all_oracle()`
	# @used-by :meth:`WorkerRoleClassifier.is_aa_child()`
	# @used-by :meth:`WorkerRoleClassifier.spawn_step_bucket()`
	# @used-by tests/161–180/171.py::T171::t5
	@classmethod
	def classify_role(cls, platform: str, agent: Any) -> str:
		raw_s = str(agent or '').strip()
		name = cls.__norm_agent(raw_s)
		# 2026-12-30
		# "Enforce quota-gated ORACLE concurrency and upwork-aa role classification":
		# https://github.com/dmitry-ai/harness/issues/1353
		exact = cls.__EXACT_ROLES.get(name)
		return exact if None is not exact else ('AF' if name in ('af-worker', 'upwork-af') or bool(cls.__AF_RE.search(raw_s)) else 'OTHER')
	# @used-by :meth:`Df.Harness.Platform.Antigravity.TurnScanner.TurnScanner.__resolve_subagent_child()`
	# @used-by :meth:`Df.Harness.Platform.Codex.TurnScanner.TurnScanner.__resolve_subagent_child()`
	# @used-by :meth:`Df.Harness.Platform.OpenCode.TurnScanner.TurnScanner.__resolve_subagent_child()`
	# @used-by tests/161–180/171.py::T171::t5
	@classmethod
	def is_aa_child(cls, platform: str, agent: Any, *, aa_hint: bool=False) -> bool:
		plat, raw_s = (str(platform or '').strip().lower(), str(agent or '').strip())
		name = cls.__norm_agent(raw_s)
		# 2026-12-30
		# "Enforce quota-gated ORACLE concurrency and upwork-aa role classification":
		# https://github.com/dmitry-ai/harness/issues/1353
		if 'antigravity' == plat:
			r = name in ('self', 'upwork-aa') or ((not name) and bool(aa_hint))
		elif not name:
			r = bool(aa_hint)
		else:
			r = cls.classify_role(plat, raw_s) not in ('AF', 'ARCH', 'BUILDER', 'ORACLE', 'STRATEGIST') and bool(aa_hint or raw_s)
		return r
	# @used-by :meth:`Df.Harness.Arch.PivotDivergenceSpecification.PivotDivergenceSpecification.verify_pivot_builder()`
	# @used-by :meth:`Df.Harness.Gate.QuotaCachePolicy.QuotaCachePolicy.active_pivot_recorded_at()`
	# @used-by :meth:`Df.Harness.Gate.SubagentConcurrencyPreToolGate.SubagentConcurrencyPreToolGate.__iter_non_exempt_workers()`
	# @used-by :meth:`Df.Harness.Policy.ActivePolicyProjection.ActivePolicyProjection.__is_builder_child()`
	@classmethod
	def is_builder_agent(cls, agent: Any, *, platform: str='') -> bool:
		name, plat = (cls.__norm_agent(agent), str(platform or '').strip().lower())
		return 'code-worker' == name or ('self' == name and plat in ('', 'antigravity'))
	# @used-by :func:`Df.Harness.lib.trace_effects._track_other_subagent()`
	# @used-by tests/161–180/171.py::T171::t5
	@classmethod
	def spawn_step_bucket(cls, scan_text: str) -> str | None:
		roles = [cls.classify_role('', m.group(1)) for m in cls.__SPAWN_AGENT_RE.finditer(str(scan_text or ''))]
		# 2026-12-30
		# "Enforce quota-gated ORACLE concurrency and upwork-aa role classification":
		# https://github.com/dmitry-ai/harness/issues/1353
		if 'AF' in roles:
			r: str | None = 'af_subagent_steps'
		elif roles and all((role in ('ARCH', 'BUILDER', 'ORACLE', 'STRATEGIST') for role in roles)):
			r = None
		else:
			r = 'aa_subagent_steps'
		return r
