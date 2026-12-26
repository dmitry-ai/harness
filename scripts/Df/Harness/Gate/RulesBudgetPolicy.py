# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from dataclasses import dataclass
# 2026-12-27 "Implement trigger-aware RulesBudgetPolicy for always_on and model_decision rules": https://github.com/dmitry-ai/harness/issues/1002
@dataclass(frozen=True)
class RulesBudgetPolicy:
	max_always_on_file_bytes: int = 4500
	max_model_decision_file_bytes: int = 16000
	max_always_on_bytes: int = 24000
	max_always_on_tokens: int = 7000
	max_local_map_bytes: int = 4500
	max_local_module_bytes: int = 16000
	file_bytes_override: int | None = None
	# 2026-12-27 "Implement trigger-aware RulesBudgetPolicy for always_on and model_decision rules": https://github.com/dmitry-ai/harness/issues/1002
	# @used-by :meth:`Df.Harness.Gate.RulesAuditChecker.RulesAuditChecker.__init__()`
	# @used-by :meth:`Df.Harness.Gate.RulesAuditChecker.RulesAuditChecker.check_budget_smells()`
	# @used-by :meth:`Df.Harness.Gate.RulesAuditor.RulesAuditor.__init__()`
	# @used-by :meth:`Df.Harness.Gate.RulesManifest.RulesManifest.__init__()`
	# @used-by tests/41–60/47.py::T47::t1
	@classmethod
	def from_overrides(cls, *, max_file_bytes: int | None=None, max_always_on_bytes: int | None=None, max_always_on_tokens: int | None=None) -> RulesBudgetPolicy:
		base = cls()
		return cls(
			max_always_on_file_bytes=base.max_always_on_file_bytes,
			max_model_decision_file_bytes=base.max_model_decision_file_bytes,
			max_always_on_bytes=base.max_always_on_bytes if None is max_always_on_bytes else max_always_on_bytes,
			max_always_on_tokens=base.max_always_on_tokens if None is max_always_on_tokens else max_always_on_tokens,
			max_local_map_bytes=base.max_local_map_bytes,
			max_local_module_bytes=base.max_local_module_bytes,
			file_bytes_override=max_file_bytes,
		)
	# 2026-12-27 "Implement trigger-aware RulesBudgetPolicy for always_on and model_decision rules": https://github.com/dmitry-ai/harness/issues/1002
	# @used-by :meth:`Df.Harness.Gate.RulesAuditChecker.RulesAuditChecker.check_budget_smells()`
	# @used-by :meth:`Df.Harness.Gate.RulesAuditor.RulesAuditor.__check_shared_rule_content()`
	# @used-by :meth:`Df.Harness.Gate.RulesManifest.RulesManifest.__validate_rule_entry()`
	# @used-by :meth:`RulesBudgetPolicy.to_dict()`
	# @used-by tests/41–60/47.py::T47::t1
	def limit_for_trigger(self, trigger: str | None) -> int:
		if None is not self.file_bytes_override:
			r = self.file_bytes_override
		else:
			r = self.max_model_decision_file_bytes if 'model_decision' == str(trigger or '').strip() else self.max_always_on_file_bytes
		return r
	# 2026-12-27 "Implement trigger-aware RulesBudgetPolicy for always_on and model_decision rules": https://github.com/dmitry-ai/harness/issues/1002
	# @used-by :meth:`Df.Harness.Gate.RulesAuditor.RulesAuditor.audit()`
	# @used-by tests/41–60/47.py::T47::t1
	def to_dict(self) -> dict[str, int]:
		always_lim = self.limit_for_trigger('always_on')
		model_lim = self.limit_for_trigger('model_decision')
		return {
			'max_always_on_bytes': self.max_always_on_bytes,
			'max_always_on_file_bytes': always_lim,
			'max_always_on_tokens': self.max_always_on_tokens,
			'max_file_bytes': always_lim,
			'max_local_map_bytes': self.max_local_map_bytes,
			'max_local_module_bytes': self.max_local_module_bytes,
			'max_model_decision_file_bytes': model_lim,
		}
