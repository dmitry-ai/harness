# 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping
from typing import Any
from Df.Harness.Command.ShellCallNormalizer import ShellCallNormalizer
# 2026-12-31
# "Normalize cross-platform shell PreToolUse composition pipeline":
# https://github.com/dmitry-ai/harness/issues/1491
class PreToolDecisionComposer:
	# 2026-12-31
	# "Normalize cross-platform shell PreToolUse composition pipeline":
	# https://github.com/dmitry-ai/harness/issues/1491
	# @used-by :meth:`PreToolDecisionComposer.merge_allow()`
	@staticmethod
	def __merge_reasons(first: Any, second: Any) -> str:
		parts: list[str] = []
		for raw in (first, second):
			if isinstance(raw, str):
				for seg in raw.split('; '):
					txt = seg.strip()
					if txt and txt not in parts:
						parts.append(txt)
		return '; '.join(parts)
	# 2026-12-31
	# "Normalize cross-platform shell PreToolUse composition pipeline":
	# https://github.com/dmitry-ai/harness/issues/1491
	# @used-by :meth:`PreToolDecisionComposer.merge_allow()`
	@staticmethod
	def __remap_overwrite(raw_ov: Mapping[str, Any] | None, cmd_key: str) -> dict[str, Any]:
		out: dict[str, Any] = {}
		if isinstance(raw_ov, Mapping):
			for key, val in raw_ov.items():
				eff_k = cmd_key if 'CommandLine' == key and cmd_key in ShellCallNormalizer.CMD_KEYS else str(key)
				out[eff_k] = val
		return out
	# 2026-12-31
	# "Normalize cross-platform shell PreToolUse composition pipeline":
	# https://github.com/dmitry-ai/harness/issues/1491
	# @used-by :meth:`Df.Harness.Gate.PreToolRegistry.PreToolRegistry.__step_gate_result()`
	# @used-by tests/201–220/209.py::T209::t2
	@classmethod
	def apply_gate_result(cls, cur: Mapping[str, Any], raw: Any, gate_name: str, *, cmd_key: str='CommandLine') -> tuple[dict[str, Any], str | None, str | None]:
		if isinstance(raw, Mapping):
			if 'deny' == raw.get('decision'):
				err = str(raw.get('reason') or '').strip()
				reason = err if err.startswith('REJECTED (') else f'REJECTED ({gate_name}): {err}'
				r: tuple[dict[str, Any], str | None, str | None] = ({'decision': 'deny', 'reason': reason}, gate_name, err)
			else:
				r = (cls.merge_allow(cur, raw, cmd_key=cmd_key), None, None)
		elif isinstance(raw, str) and raw:
			r = ({'decision': 'deny', 'reason': f'REJECTED ({gate_name}): {raw}'}, gate_name, raw)
		else:
			r = (cls.merge_allow(cur, {}, cmd_key=cmd_key), None, None)
		return r
	# 2026-12-31
	# "Normalize cross-platform shell PreToolUse composition pipeline":
	# https://github.com/dmitry-ai/harness/issues/1491
	# @used-by :meth:`Df.Harness.Gate.PreToolRegistry.PreToolRegistry.__step_gate_result()`
	# @used-by :meth:`Df.Harness.Hook.RulesServerGate.RulesServerGate.__apply_failfast()`
	# @used-by :meth:`Df.Harness.Hook.RulesServerGate.RulesServerGate.__flush_issue_first_receipt()`
	# @used-by :meth:`Df.Harness.Hook.RulesServerGate.RulesServerGate.__flush_telemetry()`
	# @used-by :meth:`Df.Harness.Hook.RulesServerGate.RulesServerGate.__run_strict()`
	# @used-by tests/201–220/209.py::T209::t2
	@staticmethod
	def effective_args(args: Mapping[str, Any] | None, decision: Mapping[str, Any] | None) -> dict[str, Any]:
		out = dict(args) if isinstance(args, Mapping) else {}
		ov = decision.get('overwrite') if isinstance(decision, Mapping) else None
		if isinstance(ov, Mapping):
			out.update(ov)
			ov_cmd = next((ov[k] for k in ShellCallNormalizer.CMD_KEYS if k in ov and isinstance(ov[k], str)), None)
			if None is not ov_cmd:
				out['CommandLine'] = ov_cmd
		return out
	# 2026-12-31
	# "Normalize cross-platform shell PreToolUse composition pipeline":
	# https://github.com/dmitry-ai/harness/issues/1491
	# @used-by :meth:`Df.Harness.Gate.PreToolRegistry.PreToolRegistry.__eval_refreshed_gate()`
	# @used-by :meth:`Df.Harness.Gate.PreToolRegistry.PreToolRegistry.__step_gate_result()`
	# @used-by tests/201–220/209.py::T209::t2
	@staticmethod
	def is_deny_result(raw: Any) -> bool:
		return (isinstance(raw, str) and bool(raw)) or (isinstance(raw, Mapping) and 'deny' == raw.get('decision'))
	# 2026-12-31
	# "Normalize cross-platform shell PreToolUse composition pipeline":
	# https://github.com/dmitry-ai/harness/issues/1491
	# @used-by :meth:`Df.Harness.Gate.PreToolRegistry.PreToolRegistry.__step_gate_result()`
	# @used-by :meth:`Df.Harness.Gate.PreToolRegistry.PreToolRegistry.flush_deferred_advisories()`
	# @used-by :meth:`Df.Harness.Hook.RulesServerGate.RulesServerGate.__apply_failfast()`
	# @used-by :meth:`PreToolDecisionComposer.apply_gate_result()`
	# @used-by tests/201–220/209.py::T209::t2
	@classmethod
	def merge_allow(cls, base: Mapping[str, Any], update: Mapping[str, Any], *, cmd_key: str='CommandLine') -> dict[str, Any]:
		out: dict[str, Any] = {'decision': 'allow'}
		ov = dict(base.get('overwrite')) if isinstance(base.get('overwrite'), Mapping) else {}
		ov.update(cls.__remap_overwrite(update.get('overwrite') if isinstance(update, Mapping) else None, cmd_key))
		if ov:
			out['overwrite'] = ov
		reason = cls.__merge_reasons(base.get('reason') if isinstance(base, Mapping) else None, update.get('reason') if isinstance(update, Mapping) else None)
		if reason:
			out['reason'] = reason
		return out
