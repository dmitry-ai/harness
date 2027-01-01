# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
# 2026-12-02 "Enforce GateEnforcementPolicy with standalone FILE-6 guard and journal telemetry": https://github.com/dmitry-ai/harness/issues/525
from pathlib import Path
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
class StopChecksGate:
	# 2026-12-27 "Wire unconditional unfinished-work refusal banner across completion and stop gates": https://github.com/dmitry-ai/harness/issues/1033
	# 2026-12-31
	# "Add unconditional SyntheticSystemMessageSpecification across completion and stop gates":
	# https://github.com/dmitry-ai/harness/issues/1539
	__RECEIPT_AWARE_GATES = frozenset({'answer_prepare_receipt', 'ephemeral_artifact_link', 'heading_numbering', 'scatter_banner', 'synthetic_system_message', 'unfinished_work_banner'})
	# 2026-12-02 "Enforce GateEnforcementPolicy with standalone FILE-6 guard and journal telemetry": https://github.com/dmitry-ai/harness/issues/525
	# 2026-12-29
	# "Reorder StopChecksGate class body to place instance run before static helpers":
	# https://github.com/dmitry-ai/harness/issues/1266
	# @used-by :func:`agent_tools.gates.stop_checks.run_stop_gates()`
	# @used-by tests/101–120/103.py::T103::t15
	# @used-by tests/101–120/116.py::T116::t5
	# @used-by tests/101–120/116.py::T116::t9
	# @used-by tests/121–140/132.py::T132::t4
	# @used-by tests/121–140/132.py::T132::t5
	# @used-by tests/21–40/37.py::T37::t20
	# @used-by tests/21–40/37.py::T37::t4
	# @used-by tests/221–240/224.py::T224::t5
	# @used-by tests/221–240/224.py::T224::t6
	# @used-by tests/221–240/225.py::T225::t3
	# @used-by tests/61–80/66.py::T66::t6
	# @used-by tests/61–80/66.py::T66::t7
	# @uses :meth:`Df.Harness.Gate.StopChecksGate.StopChecksGate.__check_arch_audit()`
	# @uses :meth:`Df.Harness.Gate.StopChecksGate.StopChecksGate.__check_code_lifecycle()`
	# @uses :meth:`Df.Harness.Gate.StopChecksGate.StopChecksGate.__check_ephemeral_artifact_links()`
	# @uses :meth:`Df.Harness.Gate.StopChecksGate.StopChecksGate.__check_heading_numbering()`
	# @uses :meth:`Df.Harness.Gate.StopChecksGate.StopChecksGate.__check_issue_first()`
	# @uses :meth:`Df.Harness.Gate.StopChecksGate.StopChecksGate.__check_journal_integrity()`
	# @uses :meth:`Df.Harness.Gate.StopChecksGate.StopChecksGate.__check_plan_deliverable()`
	# @uses :meth:`Df.Harness.Gate.StopChecksGate.StopChecksGate.__check_prepared()`
	# @uses :meth:`Df.Harness.Gate.StopChecksGate.StopChecksGate.__check_problem_report()`
	# @uses :meth:`Df.Harness.Gate.StopChecksGate.StopChecksGate.__check_receipt()`
	# @uses :meth:`Df.Harness.Gate.StopChecksGate.StopChecksGate.__check_scatter_banner()`
	# @uses :meth:`Df.Harness.Gate.StopChecksGate.StopChecksGate.__check_tdd()`
	def run(self, state: dict, *, turns_dir: Path | None=None) -> dict | None:
		from Df.Harness.Gate.GateEnforcementPolicy import GateEnforcementPolicy
		lite_lease, pol = (StopChecksGate.__resolve_lite_lease(state, turns_dir), StopChecksGate.__resolve_policy(state, turns_dir))
		# 2026-12-24 "Bind signed AnswerPrepareReceipt to StopChecksGate verification": https://github.com/dmitry-ai/harness/issues/872
		receipt_ver = StopChecksGate.__verify_receipt(state)
		r = None
		for _, gate_id, fn in sorted(StopChecksGate.STOP_GATES, key=lambda item: item[0]):
			# 2026-12-26 "Wire SCOPE-1 policy overrides into staged and completion gates": https://github.com/dmitry-ai/harness/issues/984
			# 2026-12-28
			# "Implement Emergency Mode accountability gate across completion and stop planes":
			# https://github.com/dmitry-ai/harness/issues/1166
			if GateEnforcementPolicy.is_answer_gate_waived(gate_id, pol, lite_lease) or (None is not lite_lease and GateEnforcementPolicy.can_defer_answer_gate(gate_id)):
				continue
			# 2026-12-27 "Wire unconditional unfinished-work refusal banner across completion and stop gates": https://github.com/dmitry-ai/harness/issues/1033
			hit = StopChecksGate.__call_stop_gate(gate_id, fn, state, (receipt_ver, turns_dir))
			if None is not hit:
				r = hit
				break
		return r
	# 2026-12-20 "Integrate composite deliverable assembly and plan artifact specifications into completion gates": https://github.com/dmitry-ai/harness/issues/791
	# @used-by :meth:`StopChecksGate.__check_ephemeral_artifact_links()`
	@staticmethod
	def __audit_prepared_ephemeral_links(state: dict) -> list[str]:
		prep = state.get('prepared')
		raw_file = str(prep.get('response_file') or '').strip() if isinstance(prep, dict) else ''
		r: list[str] = []
		if raw_file:
			rf = Path(raw_file)
			if rf.is_file():
				try:
					from Df.Harness.Gate.EphemeralArtifactLinkSpecification import EphemeralArtifactLinkSpecification
					r = EphemeralArtifactLinkSpecification.violations(rf.read_text(encoding='utf-8', errors='replace'))
				except OSError:
					r = []
		return r
	# 2026-12-07 "Wire heading_numbering gate across Harness completion pipelines with fixture migration": https://github.com/dmitry-ai/harness/issues/586
	# @used-by :meth:`StopChecksGate.__check_heading_numbering()`
	@staticmethod
	def __audit_prepared_heading_numbering(state: dict) -> list[str]:
		prep = state.get('prepared')
		raw_file = str(prep.get('response_file') or '').strip() if isinstance(prep, dict) else ''
		r: list[str] = []
		if raw_file:
			rf = Path(raw_file)
			if rf.is_file():
				try:
					from Df.Harness.Grounding.HeadingNumberingEvaluator import HeadingNumberingEvaluator
					r = list(HeadingNumberingEvaluator(rf.read_text(encoding='utf-8', errors='replace')).evaluate().get('violations') or [])
				except OSError:
					r = []
		return r
	# 2026-12-02 "Enforce GateEnforcementPolicy with standalone FILE-6 guard and journal telemetry": https://github.com/dmitry-ai/harness/issues/525
	# @used-by :meth:`StopChecksGate.__check_scatter_banner()`
	@staticmethod
	def __audit_prepared_scatter_banner(state: dict) -> list[str]:
		prep = state.get('prepared')
		raw_file = str(prep.get('response_file') or '').strip() if isinstance(prep, dict) else ''
		r: list[str] = []
		if raw_file:
			rf = Path(raw_file)
			if rf.is_file():
				try:
					from Df.Harness.Grounding.ScatterBannerAuditor import ScatterBannerAuditor
					from Df.Harness.Meta.HeaderRenderer import HeaderRenderer
					r = ScatterBannerAuditor(HeaderRenderer.strip_leading(rf.read_text(encoding='utf-8', errors='replace'))).audit()
				except OSError:
					r = []
		return r
	# 2026-12-27 "Wire unconditional unfinished-work refusal banner across completion and stop gates": https://github.com/dmitry-ai/harness/issues/1033
	# @used-by :meth:`StopChecksGate.__check_unfinished_work_banner()`
	# @used-by tests/101–120/113.py::T113::t4
	@staticmethod
	def __audit_prepared_unfinished_banner(state: dict, eff_dir: Path | None, live_unresolved: list[dict]) -> list[str]:
		prep = state.get('prepared')
		raw_file = str(prep.get('response_file') or '').strip() if isinstance(prep, dict) else ''
		rf = Path(raw_file) if raw_file else None
		if None is rf or (not rf.is_file()):
			r = ['FILE-6 unfinished-work refusal banner: unresolved mutating denials remain without a verified prepared response'] if live_unresolved else []
		else:
			try:
				from Df.Harness.Gate.RefusalBannerSpecification import RefusalBannerSpecification
				clean_ts = {k: v for k, v in state.items() if k not in ('backend', 'instance', 'native_backend')}
				root = Path(str(state['project_root'])) if state.get('project_root') else None
				res = RefusalBannerSpecification.evaluate_unfinished_work({'blocked_report': StopChecksGate.__is_blocked_report(state), 'response': rf.read_text(encoding='utf-8', errors='replace'), 'root': root, 'scope_deferral_chk': state.get('scope_deferral_check'), 'turn_key': state.get('key'), 'turn_state': clean_ts, 'turns_dir': eff_dir})
				r = list(res.get('violations') or ())
			except OSError:
				r = []
		return r
	# 2026-12-27 "Wire unconditional unfinished-work refusal banner across completion and stop gates": https://github.com/dmitry-ai/harness/issues/1033
	# @used-by :meth:`StopChecksGate.run()`
	@staticmethod
	def __call_stop_gate(gate_id: str, fn, state: dict, extra: tuple) -> dict | None:
		receipt_ver, turns_dir = extra
		# 2026-12-28
		# "Implement Emergency Mode accountability gate across completion and stop planes":
		# https://github.com/dmitry-ai/harness/issues/1166
		if 'emergency_report' == gate_id:
			r = fn(state, turns_dir=turns_dir)
		elif 'unfinished_work_banner' == gate_id:
			r = fn(state, receipt_ver=receipt_ver, turns_dir=turns_dir)
		elif gate_id in StopChecksGate.__RECEIPT_AWARE_GATES:
			r = fn(state, receipt_ver=receipt_ver)
		else:
			r = fn(state)
		return r
	# @used-by :meth:`StopChecksGate.run()`
	# @used-by :mod:`Df.Harness.Gate.StopChecksGate`
	@staticmethod
	def __check_arch_audit(state: dict) -> dict | None:
		aac = state.get('arch_audit_check') if isinstance(state.get('arch_audit_check'), dict) else {}
		if False is not aac.get('verified'):
			r = None
		else:
			detail = '; '.join((str(v) for v in (aac.get('violations') or ()))) or 'ARCH-1 / ARCH-2 architecture pattern specification or arch-auditor verification failed'
			r = {'decision': 'continue', 'reason': f'ARCH-AUDIT Stop Gate: {detail}. Resolve architecture specification or arch-auditor findings and re-run harness.py answer-prepare.'}
		return r
	# @used-by :meth:`StopChecksGate.run()`
	# @used-by :mod:`Df.Harness.Gate.StopChecksGate`
	@staticmethod
	def __check_code_lifecycle(state: dict) -> dict | None:
		clc = state.get('code_lifecycle_check') if isinstance(state.get('code_lifecycle_check'), dict) else {}
		if False is not clc.get('verified') or StopChecksGate.__is_blocked_report(state):
			r = None
		else:
			detail = '; '.join((str(v) for v in (clc.get('violations') or ()))) or 'code/issue or similar_projects parity lifecycle incomplete'
			r = {'decision': 'continue', 'reason': f'EXEC-5 Stop Gate: {detail}. Resolve pending code/issue or similar_projects parity checks and re-run harness.py answer-prepare.'}
		return r
	# 2026-12-28
	# "Implement Emergency Mode accountability gate across completion and stop planes":
	# https://github.com/dmitry-ai/harness/issues/1166
	# @used-by :mod:`Df.Harness.Gate.StopChecksGate`
	@staticmethod
	def __check_emergency_report(state: dict, *, turns_dir: Path | None=None) -> dict | None:
		from Df.Harness.Gate.EmergencyReportSpecification import EmergencyReportSpecification
		return EmergencyReportSpecification.check_stop_state(state, turns_dir=turns_dir)
	# 2026-12-20 "Integrate composite deliverable assembly and plan artifact specifications into completion gates": https://github.com/dmitry-ai/harness/issues/791
	# 2026-12-24 "Bind signed AnswerPrepareReceipt to StopChecksGate verification": https://github.com/dmitry-ai/harness/issues/872
	# @used-by :meth:`StopChecksGate.run()`
	# @used-by :mod:`Df.Harness.Gate.StopChecksGate`
	@staticmethod
	def __check_ephemeral_artifact_links(state: dict, *, receipt_ver: dict | None=None) -> dict | None:
		# 2026-12-26 "Wire SCOPE-1 policy overrides into staged and completion gates": https://github.com/dmitry-ai/harness/issues/984
		issues = [] if StopChecksGate.__receipt_covers(state, 'ephemeral_artifact_link', receipt_ver=receipt_ver) else StopChecksGate.__audit_prepared_ephemeral_links(state)
		return None if not issues else {'decision': 'continue', 'reason': f"LINK-EPHEMERAL Stop Gate: {'; '.join(issues)}. Re-run harness.py answer-prepare to ingest user-facing artifacts into the composite journal envelope."}
	# 2026-12-07 "Wire heading_numbering gate across Harness completion pipelines with fixture migration": https://github.com/dmitry-ai/harness/issues/586
	# 2026-12-24 "Bind signed AnswerPrepareReceipt to StopChecksGate verification": https://github.com/dmitry-ai/harness/issues/872
	# @used-by :meth:`StopChecksGate.run()`
	# @used-by :mod:`Df.Harness.Gate.StopChecksGate`
	@staticmethod
	def __check_heading_numbering(state: dict, *, receipt_ver: dict | None=None) -> dict | None:
		hnc = state.get('heading_numbering_check') if isinstance(state.get('heading_numbering_check'), dict) else None
		issues: list[str] = []
		if None is hnc:
			issues = [] if StopChecksGate.__receipt_covers(state, 'heading_numbering', receipt_ver=receipt_ver) else StopChecksGate.__audit_prepared_heading_numbering(state)
		elif False is hnc.get('verified'):
			issues = [str(v) for v in hnc.get('violations', ())] or ['DOC-4 heading numbering verification failed']
		return None if not issues else {'decision': 'continue', 'reason': f"DOC-4 / HEADING-NUMBERING Stop Gate: {'; '.join(issues)}. Fix section heading numbering and re-run harness.py answer-prepare."}
	# @used-by :meth:`StopChecksGate.run()`
	# @used-by :mod:`Df.Harness.Gate.StopChecksGate`
	@staticmethod
	def __check_issue_first(state: dict) -> dict | None:
		ifc = state.get('issue_first_check') if isinstance(state.get('issue_first_check'), dict) else {}
		if False is not ifc.get('verified') or StopChecksGate.__is_blocked_report(state):
			r = None
		else:
			detail = '; '.join((str(v) for v in (ifc.get('violations') or ()))) or 'Issue-First verification failed (parent GitHub issue required before tests and code)'
			r = {'decision': 'continue', 'reason': f'EXEC-5 Stop Gate (ISSUE-FIRST): {detail}. Establish a parent GitHub issue via df_github_issue.py before tests/code and re-run harness.py answer-prepare.'}
		return r
	# 2026-12-31
	# "Verify pre-existing journal baseline integrity in StopChecksGate":
	# https://github.com/dmitry-ai/harness/issues/1535
	# @used-by :meth:`StopChecksGate.run()`
	# @used-by :mod:`Df.Harness.Gate.StopChecksGate`
	@staticmethod
	def __check_journal_integrity(state: dict) -> dict | None:
		from Df.Harness.Journal.JournalBaselineSpecification import JournalBaselineSpecification
		errs = JournalBaselineSpecification.verify(state)
		return None if not errs else {'decision': 'continue', 'reason': f"FILE-3 / JOURNAL-INTEGRITY Stop Gate: {'; '.join(errs)}. Restore pre-existing journal files unmodified before finishing."}
	# 2026-12-26 "Wire SCOPE-1 policy overrides into staged and completion gates": https://github.com/dmitry-ai/harness/issues/984
	# @used-by :meth:`StopChecksGate.run()`
	# @used-by :mod:`Df.Harness.Gate.StopChecksGate`
	@staticmethod
	def __check_plan_deliverable(state: dict) -> dict | None:
		pdc = state.get('plan_deliverable_check') if isinstance(state.get('plan_deliverable_check'), dict) else {}
		if False is not pdc.get('verified') or StopChecksGate.__is_blocked_report(state):
			r = None
		else:
			detail = '; '.join((str(v) for v in (pdc.get('violations') or ()))) or 'PLAN-DELIVERABLE check failed'
			r = {'decision': 'continue', 'reason': f'PLAN-DELIVERABLE Stop Gate: {detail}. Re-run harness.py answer-prepare to ingest user-facing artifacts into the composite journal envelope.'}
		return r
	# @used-by :meth:`StopChecksGate.run()`
	# @used-by :mod:`Df.Harness.Gate.StopChecksGate`
	@staticmethod
	def __check_prepared(state: dict) -> dict | None:
		prep = state.get('prepared')
		if state.get('status') in ('prepared', 'delivered') and isinstance(prep, dict) and state.get('readiness_check', {}).get('verified'):
			r = None
		else:
			detail = (state.get('readiness_check') or {}).get('detail') or 'answer-prepare has not succeeded for the current turn'
			r = {'decision': 'continue', 'reason': f'FILE-3 / EXEC-5 Stop Gate: Turn is not prepared ({detail}). Run harness.py answer-prepare and output the exact prepared response.'}
		return r
	# 2026-11-28 "Wire ProblemReportEvaluator into answer-check, answer-prepare, Stop Gate, TurnAuditor, and CrashAuditor": https://github.com/dmitry-ai/harness/issues/430
	# @used-by :meth:`StopChecksGate.run()`
	# @used-by :mod:`Df.Harness.Gate.StopChecksGate`
	@staticmethod
	def __check_problem_report(state: dict) -> dict | None:
		prc = state.get('problem_report_check') if isinstance(state.get('problem_report_check'), dict) else {}
		if False is not prc.get('verified'):
			r = None
		else:
			detail = '; '.join((str(v) for v in (prc.get('violations') or ()))) or 'DOC-5 problem report hierarchy or GitHub issue validity check failed'
			r = {'decision': 'continue', 'reason': f'PROBLEM-REPORT Stop Gate: {detail}. Resolve DOC-5 structure or open parent GitHub issue errors and re-run harness.py answer-prepare.'}
		return r
	# 2026-12-24 "Bind signed AnswerPrepareReceipt to StopChecksGate verification": https://github.com/dmitry-ai/harness/issues/872
	# @used-by :meth:`StopChecksGate.run()`
	# @used-by :mod:`Df.Harness.Gate.StopChecksGate`
	@staticmethod
	def __check_receipt(state: dict, *, receipt_ver: dict | None=None) -> dict | None:
		ver = receipt_ver if None is not receipt_ver else StopChecksGate.__verify_receipt(state)
		if (not ver['present']) or ver['valid']:
			r = None
		else:
			r = {'decision': 'continue', 'reason': f"FILE-3 / ANSWER-PREPARE-RECEIPT Stop Gate: {ver['reason']}. Re-run harness.py answer-prepare to generate a fresh signed receipt."}
		return r
	# 2026-12-02 "Enforce GateEnforcementPolicy with standalone FILE-6 guard and journal telemetry": https://github.com/dmitry-ai/harness/issues/525
	# 2026-12-24 "Bind signed AnswerPrepareReceipt to StopChecksGate verification": https://github.com/dmitry-ai/harness/issues/872
	# @used-by :meth:`StopChecksGate.run()`
	# @used-by :mod:`Df.Harness.Gate.StopChecksGate`
	@staticmethod
	def __check_scatter_banner(state: dict, *, receipt_ver: dict | None=None) -> dict | None:
		sbc = state.get('scatter_banner_check') if isinstance(state.get('scatter_banner_check'), dict) else None
		issues: list[str] = []
		if None is sbc:
			issues = [] if StopChecksGate.__receipt_covers(state, 'scatter_banner', receipt_ver=receipt_ver) else StopChecksGate.__audit_prepared_scatter_banner(state)
		elif False is sbc.get('valid') or False is sbc.get('verified'):
			issues = [str(v) for v in (sbc.get('issues') or sbc.get('violations') or ())] or ['FILE-6 warning banner missing']
		return None if not issues else {'decision': 'continue', 'reason': f"FILE-6 Stop Gate (scatter_banner): {'; '.join(issues)}. Add the mandatory uppercase FILE-6 warning banner and re-run harness.py answer-prepare."}
	# 2026-12-31
	# "Add unconditional SyntheticSystemMessageSpecification across completion and stop gates":
	# https://github.com/dmitry-ai/harness/issues/1539
	# @used-by :mod:`Df.Harness.Gate.StopChecksGate`
	@staticmethod
	def __check_synthetic_system_message(state: dict, *, receipt_ver: dict | None=None) -> dict | None:
		from Df.Harness.Gate.SyntheticSystemMessageSpecification import SyntheticSystemMessageSpecification
		return SyntheticSystemMessageSpecification.check_stop_state(state, receipt_ver=receipt_ver)
	# @used-by :meth:`StopChecksGate.run()`
	# @used-by :mod:`Df.Harness.Gate.StopChecksGate`
	@staticmethod
	def __check_tdd(state: dict) -> dict | None:
		tddc = state.get('tdd_check') if isinstance(state.get('tdd_check'), dict) else {}
		if False is not tddc.get('verified') or StopChecksGate.__is_blocked_report(state):
			r = None
		else:
			detail = '; '.join((str(v) for v in (tddc.get('violations') or ()))) or 'TDD Red-First / Full-Suite-Green verification failed'
			r = {'decision': 'continue', 'reason': f'EXEC-2 Stop Gate: {detail}. Resolve TDD violations, run the full test suite to GREEN, and re-run harness.py answer-prepare.'}
		return r
	# 2026-12-27 "Wire unconditional unfinished-work refusal banner across completion and stop gates": https://github.com/dmitry-ai/harness/issues/1033
	# @used-by :mod:`Df.Harness.Gate.StopChecksGate`
	@staticmethod
	def __check_unfinished_work_banner(state: dict, *, receipt_ver: dict | None=None, turns_dir: Path | None=None) -> dict | None:
		uwb = state.get('unfinished_work_banner_check') if isinstance(state.get('unfinished_work_banner_check'), dict) else None
		if None is not uwb and False is uwb.get('verified'):
			issues = [str(v) for v in (uwb.get('violations') or ())] or ['FILE-6 unfinished-work refusal banner missing']
		else:
			from Df.Harness.Gate.UnresolvedActionLedger import UnresolvedActionLedger
			from Df.Harness.lib import journal as dfh_journal
			eff_dir = Path(turns_dir) if None is not turns_dir else (dfh_journal.dfh_turns_dir(Path(str(state['project_root']))) if state.get('project_root') else None)
			live = UnresolvedActionLedger.read_unresolved(eff_dir, state.get('key'), conversation_id=state.get('conversation_id'))
			issues = [] if StopChecksGate.__is_uwb_fast_ok(state, uwb, live, receipt_ver) else StopChecksGate.__audit_prepared_unfinished_banner(state, eff_dir, live)
		return None if not issues else {'decision': 'continue', 'reason': f"FILE-6 / UNFINISHED-WORK Stop Gate: {'; '.join(issues)}. Start the response at byte 0 with the verbatim 3-line unfinished-work banner and section # 1 listing all unfinished items, then re-run harness.py answer-prepare."}
	# 2026-12-02 "Defer StopChecksGate hygiene checks on blocked_report turns": https://github.com/dmitry-ai/harness/issues/530
	# @used-by :meth:`StopChecksGate.__audit_prepared_unfinished_banner()`
	# @used-by :meth:`StopChecksGate.__check_code_lifecycle()`
	# @used-by :meth:`StopChecksGate.__check_issue_first()`
	# @used-by :meth:`StopChecksGate.__check_plan_deliverable()`
	# @used-by :meth:`StopChecksGate.__check_tdd()`
	@staticmethod
	def __is_blocked_report(state: dict) -> bool:
		prep = state.get('prepared')
		rc = state.get('readiness_check')
		kind = state.get('completion_kind') or (prep.get('completion_kind') if isinstance(prep, dict) else None)
		return state.get('status') in ('prepared', 'delivered') and isinstance(prep, dict) and isinstance(rc, dict) and (True is rc.get('verified')) and ('blocked_report' == kind)
	# 2026-12-27 "Wire unconditional unfinished-work refusal banner across completion and stop gates": https://github.com/dmitry-ai/harness/issues/1033
	# @used-by :meth:`StopChecksGate.__check_unfinished_work_banner()`
	@staticmethod
	def __is_uwb_fast_ok(state: dict, uwb: dict | None, live: list[dict], receipt_ver: dict | None) -> bool:
		sig = lambda a: (str(a.get('target_key') or ''), str(a.get('gate_name') or ''), str(a.get('denied_at') or ''))
		audited = {sig(a) for a in ((uwb or {}).get('unresolved_actions') or ()) if isinstance(a, dict)}
		has_new = any((sig(a) not in audited for a in live))
		ver = receipt_ver if None is not receipt_ver else StopChecksGate.__verify_receipt(state)
		uwb_ok = isinstance(uwb, dict) and True is uwb.get('verified')
		covered = StopChecksGate.__receipt_covers(state, 'unfinished_work_banner', receipt_ver=ver)
		return (not has_new) and ((covered and (None is uwb or uwb_ok)) if ver['present'] else uwb_ok)
	# 2026-12-24 "Bind signed AnswerPrepareReceipt to StopChecksGate verification": https://github.com/dmitry-ai/harness/issues/872
	# @used-by :meth:`StopChecksGate.__check_ephemeral_artifact_links()`
	# @used-by :meth:`StopChecksGate.__check_heading_numbering()`
	# @used-by :meth:`StopChecksGate.__check_scatter_banner()`
	# @used-by :meth:`StopChecksGate.__is_uwb_fast_ok()`
	@staticmethod
	def __receipt_covers(state: dict, gate_id: str, *, receipt_ver: dict | None=None) -> bool:
		ver = receipt_ver if None is not receipt_ver else StopChecksGate.__verify_receipt(state)
		return ver['valid'] and gate_id in ver['completed_gates']
	# 2026-12-02 "Enforce GateEnforcementPolicy with standalone FILE-6 guard and journal telemetry": https://github.com/dmitry-ai/harness/issues/525
	# @used-by :meth:`StopChecksGate.run()`
	@staticmethod
	def __resolve_lite_lease(state: dict, turns_dir: Path | None) -> dict | None:
		from Df.Harness.Gate.GateEnforcementPolicy import GateEnforcementPolicy
		from Df.Harness.lib import journal as dfh_journal
		eff_dir = Path(turns_dir) if None is not turns_dir else (dfh_journal.dfh_turns_dir(Path(str(state['project_root']))) if state.get('project_root') else None)
		cid = str(state.get('conversation_id') or '').strip()
		tk = str(state.get('key') or '').strip()
		prep = state.get('prepared') if isinstance(state.get('prepared'), dict) else {}
		body_sha = str(prep.get('body_sha256') or '').strip()
		return GateEnforcementPolicy.load_active_lease(eff_dir, cid, tk, allow_prepared=bool(body_sha), response_sha256=body_sha or None) if None is not eff_dir and cid and tk else None
	# 2026-12-26 "Wire SCOPE-1 policy overrides into staged and completion gates": https://github.com/dmitry-ai/harness/issues/984
	# @used-by :meth:`StopChecksGate.run()`
	@staticmethod
	def __resolve_policy(state: dict, turns_dir: Path | None):
		from Df.Harness.Aspect.StageAdapter import StageAdapter
		from Df.Harness.lib import journal as dfh_journal
		ap = state.get('aspect_policy') if isinstance(state.get('aspect_policy'), dict) else None
		# 2026-12-28
		# "Implement Emergency Mode accountability gate across completion and stop planes":
		# https://github.com/dmitry-ai/harness/issues/1166
		eff_dir = Path(turns_dir) if None is not turns_dir else (dfh_journal.dfh_turns_dir(Path(str(state['project_root']))) if state.get('project_root') else None)
		# 2026-12-29
		# "Preserve same-turn Emergency Mode waiver on StopGate after emergency-disable":
		# https://github.com/dmitry-ai/harness/issues/1241
		from Df.Harness.Gate.EmergencyCompletionSpecification import EmergencyCompletionSpecification
		cid = str(state.get('conversation_id') or '').strip() or None
		pol = StageAdapter.resolve_policy(policy_doc=ap, turns_dir=eff_dir, conversation_id=cid, turn_key=str(state.get('key') or '').strip() or None)
		return EmergencyCompletionSpecification.overlay_policy(pol, eff_dir, cid, EmergencyCompletionSpecification.resolve_turn_step(None, state))
	# 2026-12-24 "Bind signed AnswerPrepareReceipt to StopChecksGate verification": https://github.com/dmitry-ai/harness/issues/872
	# @used-by :meth:`StopChecksGate.__check_receipt()`
	# @used-by :meth:`StopChecksGate.__is_uwb_fast_ok()`
	# @used-by :meth:`StopChecksGate.__receipt_covers()`
	# @used-by :meth:`StopChecksGate.run()`
	@staticmethod
	def __verify_receipt(state: dict) -> dict:
		from Df.Harness.Aspect.AnswerPrepareReceipt import AnswerPrepareReceipt
		return AnswerPrepareReceipt.verify(state)
	STOP_GATES = (
		(10, 'prepared', __check_prepared),
		# 2026-12-24 "Bind signed AnswerPrepareReceipt to StopChecksGate verification": https://github.com/dmitry-ai/harness/issues/872
		(12, 'answer_prepare_receipt', __check_receipt),
		# 2026-12-31
		# "Verify pre-existing journal baseline integrity in StopChecksGate":
		# https://github.com/dmitry-ai/harness/issues/1535
		(13, 'journal_integrity', __check_journal_integrity),
		# 2026-12-31
		# "Add unconditional SyntheticSystemMessageSpecification across completion and stop gates":
		# https://github.com/dmitry-ai/harness/issues/1539
		(13, 'synthetic_system_message', __check_synthetic_system_message),
		# 2026-12-28
		# "Implement Emergency Mode accountability gate across completion and stop planes":
		# https://github.com/dmitry-ai/harness/issues/1166
		(14, 'emergency_report', __check_emergency_report),
		# 2026-12-02 "Enforce GateEnforcementPolicy with standalone FILE-6 guard and journal telemetry": https://github.com/dmitry-ai/harness/issues/525
		(15, 'scatter_banner', __check_scatter_banner),
		# 2026-12-27 "Wire unconditional unfinished-work refusal banner across completion and stop gates": https://github.com/dmitry-ai/harness/issues/1033
		(16, 'unfinished_work_banner', __check_unfinished_work_banner),
		(20, 'issue_first', __check_issue_first),
		(30, 'code_lifecycle', __check_code_lifecycle),
		(35, 'arch_audit', __check_arch_audit),
		(37, 'problem_report', __check_problem_report),
		# 2026-12-07 "Wire heading_numbering gate across Harness completion pipelines with fixture migration": https://github.com/dmitry-ai/harness/issues/586
		(38, 'heading_numbering', __check_heading_numbering),
		# 2026-12-20 "Integrate composite deliverable assembly and plan artifact specifications into completion gates": https://github.com/dmitry-ai/harness/issues/791
		(39, 'ephemeral_artifact_link', __check_ephemeral_artifact_links),
		# 2026-12-26 "Wire SCOPE-1 policy overrides into staged and completion gates": https://github.com/dmitry-ai/harness/issues/984
		(40, 'plan_deliverable', __check_plan_deliverable),
		(45, 'tdd', __check_tdd),
	)
