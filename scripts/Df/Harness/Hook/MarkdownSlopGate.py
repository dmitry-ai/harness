# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
# 2026-11-29 "Enforce one-way legacy ratchet on edits to existing Markdown files in MarkdownSlopGate and ResponseAuditor": https://github.com/dmitry-ai/harness/issues/470
# 2026-12-23 "Route MarkdownSlopGate through GateEngine and shared DOC-4 scan context": https://github.com/dmitry-ai/harness/issues/858
from Df.Harness.lib.hook_markdown_ops import dfh_is_request_journal_file, dfh_resolve_markdown_content_with_baseline
import re
# 2026-11-26 "Move turn lifecycle subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/383
class MarkdownSlopGate:
	# 2026-12-23 "Route MarkdownSlopGate through GateEngine and shared DOC-4 scan context": https://github.com/dmitry-ai/harness/issues/858
	# @used-by :meth:`MarkdownSlopGate.check_violation()`
	def __evaluate_content(self, content: str, baseline: str | None, resolved: str) -> str | None:
		from Df.Harness.Aspect.AspectCatalog import AspectCatalog
		from Df.Harness.Aspect.GateEngine import GateEngine
		from Df.Harness.Aspect.Stage import Stage
		from Df.Harness.Aspect.StageAdapter import StageAdapter
		from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
		# 2026-12-27 "Defer PreTool policy loading and inject AnswerAuditContext across completion": https://github.com/dmitry-ai/harness/issues/1038
		tgt, ctx = StageAdapter.for_pre_tool(self.__payload, raw_text=content, baseline_text=baseline, allow_disk_baseline=False, policy=TurnAspectPolicy.empty())
		viols = GateEngine(AspectCatalog.sub_registry(AspectCatalog.MARKDOWN_ASPECT_IDS)).evaluate(Stage.PRE_TOOL, tgt, ctx)['violations']
		if viols:
			policy = StageAdapter.resolve_policy_for_pre_tool(self.__payload, target_path=resolved)
			if policy.grants or policy.is_unrestricted():
				viols = GateEngine(AspectCatalog.sub_registry({v.aspect_id for v in viols})).evaluate(Stage.PRE_TOOL, tgt, ctx, policy=policy)['violations']
		return self.__format_violations(viols) if viols else None
	# @used-by :func:`agent_tools.gates.markdown_slop.check()`
	# @used-by :func:`check_markdown_slop._evaluate_payload()`
	# @used-by tests/21–40/26.py
	# @used-by tests/21–40/26.py::T26::t2
	# @used-by tests/21–40/26.py::T26::t8
	# @used-by tests/61–80/72.py
	# @used-by tests/61–80/72.py::T72::t5
	def __init__(self, payload: dict) -> None:
		self.__payload = payload
	# 2026-12-02 "Enforce GateEnforcementPolicy with standalone FILE-6 guard and journal telemetry": https://github.com/dmitry-ai/harness/issues/525
	# @used-by :meth:`MarkdownSlopGate.run()`
	def __resolve_violation_decision(self, violation: str, pending_deferrals: dict | None) -> dict:
		from Df.Harness.Gate.GateEnforcementPolicy import GateEnforcementPolicy
		resolved = GateEnforcementPolicy.resolve_pre_tool_lease(self.__payload) if GateEnforcementPolicy.can_defer_hook_gate('markdown_slop') else None
		if None is resolved:
			r = {'decision': 'deny', 'reason': f'REJECTED (DOC-4 / VERIFY-1 Anti-Slop Hook): {violation}'}
		else:
			self.__record_deferral(resolved, pending_deferrals)
			r = {'decision': 'allow'}
		return r
	# 2026-12-23 "Register markdown_slop builtin gate and remove embedded RulesServerGate hook": https://github.com/dmitry-ai/harness/issues/859
	# @used-by :func:`agent_tools.gates.markdown_slop.check()`
	# @used-by :meth:`MarkdownSlopGate.run()`
	def check_violation(self) -> str | None:
		tool_call = self.__payload.get('toolCall', {})
		name, args = (tool_call.get('name', ''), tool_call.get('args', {}))
		raw_p = str(args.get('Path', '') or '')
		cwd = str(self.__payload.get('cwd') or '').strip()
		p_obj = Path(raw_p) if raw_p else None
		resolved = str(p_obj if None is p_obj or p_obj.is_absolute() or (not cwd) else Path(cwd) / p_obj) if None is not p_obj else ''
		norm_p = resolved.replace('\\', '/').lower()
		r: str | None = None
		if name in ('write_file', 'edit_file') and resolved and norm_p.endswith('.md') and (not dfh_is_request_journal_file(norm_p)):
			content, baseline = dfh_resolve_markdown_content_with_baseline(name, args, resolved)
			r = self.__evaluate_content(content, baseline, resolved) if content and isinstance(content, str) else None
		return r
	# 2026-11-29 "Enforce one-way legacy ratchet on edits to existing Markdown files in MarkdownSlopGate and ResponseAuditor": https://github.com/dmitry-ai/harness/issues/470
	# 2026-12-23 "Register markdown_slop builtin gate and remove embedded RulesServerGate hook": https://github.com/dmitry-ai/harness/issues/859
	# @used-by :func:`check_markdown_slop._evaluate_payload()`
	# @used-by tests/21–40/26.py
	# @used-by tests/21–40/26.py::T26::t2
	# @used-by tests/21–40/26.py::T26::t8
	# @used-by tests/61–80/72.py
	# @used-by tests/61–80/72.py::T72::t5
	def run(self, *, pending_deferrals: dict | None=None) -> dict:
		violation = self.check_violation()
		return self.__resolve_violation_decision(violation, pending_deferrals) if violation else {'decision': 'allow'}
	# 2026-12-23 "Route MarkdownSlopGate through GateEngine and shared DOC-4 scan context": https://github.com/dmitry-ai/harness/issues/858
	# @used-by :meth:`MarkdownSlopGate.__evaluate_content()`
	@staticmethod
	def __format_violations(viols: tuple) -> str:
		doc4 = [v.message for v in viols if 'DOC-4' == v.rule_ref]
		if doc4:
			r = re.sub('^DOC-4\\s+', '', doc4[0])
		else:
			from Df.Core.lib.array.other.unique_fast import dfa_unique_fast
			unique = dfa_unique_fast([v.message for v in viols])
			r = unique[0] if 1 == len(unique) else f'{len(unique)} grounding issues: ' + '; '.join(unique)
		return r
	# 2026-12-02 "Enforce GateEnforcementPolicy with standalone FILE-6 guard and journal telemetry": https://github.com/dmitry-ai/harness/issues/525
	# @used-by :meth:`MarkdownSlopGate.__resolve_violation_decision()`
	@staticmethod
	def __record_deferral(resolved: tuple, pending_deferrals: dict | None) -> None:
		if None is pending_deferrals:
			from Df.Harness.Gate.GateEnforcementPolicy import GateEnforcementPolicy
			GateEnforcementPolicy.record_deferred_pre_tool(resolved[0], resolved[1], resolved[2], 'markdown_slop')
		else:
			pending_deferrals['resolved'] = resolved
			pending_deferrals.setdefault('gates', []).append('markdown_slop')