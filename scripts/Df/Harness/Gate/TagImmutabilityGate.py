# 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from Df.Harness.Aspect.HarnessGateSpecs import HarnessGateSpecs
# 2026-12-31 "Add isolated TagImmutabilityGate PreToolUse gate":
# https://github.com/dmitry-ai/harness/issues/1540
class TagImmutabilityGate:
	ASPECT_ID = HarnessGateSpecs.TAG_IMMUTABILITY_ASPECT_ID
	NAME = 'EXEC-5-TAG-IMMUTABILITY-GATE'
	PRIORITY = 32
	TOOLS = frozenset({'run_command'})
	# 2026-12-31 "Add isolated TagImmutabilityGate PreToolUse gate":
	# https://github.com/dmitry-ai/harness/issues/1540
	# @used-by :func:`agent_tools.gates.tag_immutability.check()`
	# @used-by tests/221–240/223.py::T223::t10
	def check(self, name: str, args: dict, payload: dict | None=None) -> str | None:
		r: str | None = None
		if 'run_command' == name:
			cmd = str((args or {}).get('CommandLine') or '')
			if 'git' in cmd.lower():
				from Df.Harness.Git.TagImmutabilitySpecification import TagImmutabilitySpecification
				# 2026-12-31 "Forward payload cwd in TagImmutabilityGate.check":
				# https://github.com/dmitry-ai/harness/issues/1562
				cwd = payload.get('cwd') if isinstance(payload, dict) else None
				r = TagImmutabilitySpecification.command_violation(cmd, cwd=cwd)
		return r