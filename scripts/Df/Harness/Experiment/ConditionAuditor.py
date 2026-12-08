# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from Df.Harness.Experiment.CallChainParser import CallChainParser
# 2026-12-08 "Migrate remaining codec consumers and replace ConditionAuditor string unescaping": https://github.com/dmitry-ai/harness/issues/624
from Df.Harness.lib.storage import dfh_iter_embedded_json_objects
from agent_tools.research import request_context
# 2026-12-05 "Propagate explicit Chrome profile selectors across collectors, Upwork extract, and provenance": https://github.com/dmitry-ai/harness/issues/545
CONTEXT_FIELDS = {'browser_context_id', 'chrome_profile', 'currency', 'egress', 'language', 'selected_country', 'session', 'session_id', 'state_fingerprint', 'url_country'}
# 2026-12-08 "Migrate remaining codec consumers and replace ConditionAuditor string unescaping": https://github.com/dmitry-ai/harness/issues/624
MODE_PATTERNS: dict[str, tuple[tuple[str, ...], bool]] = {'incognito': (('incognito', 'isIncognito'), True), 'isolated': (('isolated',), True), 'normal': (('incognito', 'isIncognito'), False)}
# 2026-11-26 "Move analysis workflow classes into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/380
class ConditionAuditor:
	# @used-by :meth:`Df.Harness.Experiment.RunAuditor.RunAuditor.issues()`
	# @used-by :meth:`test_df_harness_s11_wave2a_review.DfHarnessS11Wave2aReviewTests.test_experiment_validators_and_evaluators()`
	# @used-by :meth:`test_explicit_profile_collectors_and_upwork.ExplicitProfileCollectorsTests.test_05_source_evaluator_and_experiment_schema_profile_provenance()`
	# @used-by :meth:`test_remaining_codec_consumers.RemainingCodecConsumersTests.__audit_session()`
	def __init__(self, run: dict, artifacts: dict, native_texts_fn) -> None:
		self.__run = run
		self.__artifacts = artifacts
		self.__native_texts = native_texts_fn
	# @used-by :meth:`ConditionAuditor.issues()`
	def __check_egress(self, conditions: dict, issues: list[str]) -> None:
		egress = conditions.get('egress', {})
		if isinstance(egress, dict) and 'verified' == egress.get('verification'):
			ids = egress.get('evidence', [])
			issues += self.evidence_issues(ids, self.__artifacts, 'Verified IP country')
			candidates = [self.__artifacts.get(ident, {}) for ident in ids]
			if not any(('geolocation' == item.get('role') and True is item.get('geolocation_verified') and (item.get('country') == egress.get('country')) for item in candidates)):
				issues.append('IP country needs a saved same-transport geolocation measurement, not a regional URL or language')
			if self.__run['requirement']['method'] in ('browser_scenario', 'admin', 'serp') and any(('native-browser' != item.get('transport') for item in candidates)):
				issues.append('Browser IP geography must be measured in that native browser transport; a Python HTTP client can have different proxy/egress')
	# 2026-12-08 "Migrate remaining codec consumers and replace ConditionAuditor string unescaping": https://github.com/dmitry-ai/harness/issues/624
	# @used-by :meth:`ConditionAuditor.issues()`
	def __check_session(self, conditions: dict, issues: list[str]) -> None:
		session = conditions.get('session', {})
		if isinstance(session, dict) and 'verified' == session.get('verification'):
			ids = session.get('evidence', [])
			issues += self.evidence_issues(ids, self.__artifacts, 'Verified browser mode')
			events = [ev for ev in self.__native_texts(ids) if 'inspect' in CallChainParser.event_actions(ev)]
			if not self.__matches_session_mode(events, session.get('mode')):
				issues.append('Browser mode needs native browser context inspection; no cookies does not prove Incognito')
	# 2026-12-08 "Migrate remaining codec consumers and replace ConditionAuditor string unescaping": https://github.com/dmitry-ai/harness/issues/624
	# @used-by :meth:`ConditionAuditor.__check_session()`
	@staticmethod
	def __matches_session_mode(events: list[dict], mode) -> bool:
		spec = MODE_PATTERNS.get(mode) if isinstance(mode, str) else None
		if None is spec:
			r = False
		else:
			keys, expected = spec
			r = any((expected is obj.get(key) for ev in events for obj in dfh_iter_embedded_json_objects(ev.get('result')) for key in keys))
		return r
	# @used-by :meth:`ConditionAuditor.__check_egress()`
	# @used-by :meth:`ConditionAuditor.__check_session()`
	# @used-by :meth:`Df.Harness.Experiment.BrowserStepAuditor.BrowserStepAuditor.__check_phase()`
	# @used-by :meth:`Df.Harness.Experiment.BrowserStepAuditor.BrowserStepAuditor.__check_step()`
	@staticmethod
	def evidence_issues(ids, artifacts: dict, label: str) -> list[str]:
		return [label + ': recorded primary artifact IDs required'] if not isinstance(ids, list) or not ids or any((not isinstance(x, str) or x not in artifacts for x in ids)) else []
	# @used-by :meth:`Df.Harness.Experiment.RunAuditor.RunAuditor.issues()`
	# @used-by :meth:`test_df_harness_s11_wave2a_review.DfHarnessS11Wave2aReviewTests.test_experiment_validators_and_evaluators()`
	# @used-by :meth:`test_explicit_profile_collectors_and_upwork.ExplicitProfileCollectorsTests.test_05_source_evaluator_and_experiment_schema_profile_provenance()`
	# @used-by :meth:`test_remaining_codec_consumers.RemainingCodecConsumersTests.__audit_session()`
	def issues(self) -> list[str]:
		conditions = self.__run.get('conditions', {})
		if not isinstance(conditions, dict):
			r = ['Experimental conditions must be an object']
		else:
			r = []
			try:
				request_context({key: value for key, value in conditions.items() if key in CONTEXT_FIELDS})
			except (ValueError, TypeError):
				r.append('Invalid session/egress conditions')
			self.__check_session(conditions, r)
			self.__check_egress(conditions, r)
		return r
