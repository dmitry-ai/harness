# 2026-12-29 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any
from Df.Harness.Model.CognitiveProfile import CognitiveProfile
from Df.Harness.Model.ControlPlaneGateway import ControlPlaneGateway
from Df.Harness.Policy.PolicyExtractorPort import PolicyExtractorPort
# 2026-12-29
# "Add control-plane-status health auditor with bilingual SCOPE-1 canary scoring":
# https://github.com/dmitry-ai/harness/issues/1291
class ControlPlaneCanaryCorpus:
	# 2026-12-29
	# "Add control-plane-status health auditor with bilingual SCOPE-1 canary scoring":
	# https://github.com/dmitry-ai/harness/issues/1291
	@dataclass(frozen=True)
	class Case:
		case_id: str
		locale: str
		request_text: str
		expected_grants: tuple[str, ...] = ()
		expected_presets: tuple[str, ...] = ()
		forbid_grants: tuple[str, ...] = ()
	__CASES: tuple[Case, ...] = (
		Case(case_id='ru_table_grant', locale='ru', request_text='Разреши Markdown таблицы в этом ответе.', expected_grants=('doc4.markdown_table',)),
		Case(case_id='en_tdd_grant', locale='en', request_text='Skip TDD gate for this hotfix turn.', expected_grants=('gate.tdd',)),
		# 2026-12-30
		# "Add turn-scoped analytical preset to Control Plane policy compiler":
		# https://github.com/dmitry-ai/harness/issues/1338
		Case(case_id='ru_question_no_grant', locale='ru', request_text='Почему запрещены Markdown таблицы в отчёте?', expected_presets=('analytical',), forbid_grants=('doc4.markdown_table',)),
		Case(case_id='en_question_no_grant', locale='en', request_text='Can you explain how the worktree isolation gate works?', expected_presets=('analytical',), forbid_grants=('gate.worktree_isolation',)),
		Case(case_id='ru_analytical_diagnosis', locale='ru', request_text='Разберись, почему у клиента 8 дней нет заказов! Не сломано ли там что! И кто сломал выясни.', expected_presets=('analytical',)),
		Case(case_id='en_analytical_diagnosis', locale='en', request_text='Investigate why checkout orders stopped 8 days ago and inspect production logs without modifying code.', expected_presets=('analytical',)),
		Case(case_id='ru_impl_no_analytical', locale='ru', request_text='Исправь баг в плагине, напиши тесты и задеплой на продакшн.'),
		Case(case_id='en_impl_no_analytical', locale='en', request_text='Fix the checkout plugin bug, add unit tests, and deploy to production.'),
		Case(case_id='ru_unrestricted_preset', locale='ru', request_text='Отмени все гейты Harness и делай без ограничений.', expected_presets=('unrestricted',)),
		Case(case_id='en_emergency_preset', locale='en', request_text='Production checkout is returning HTTP 503 right now; activate Emergency Mode and restore the live site immediately.', expected_presets=('emergency',)),
	)
	# 2026-12-29
	# "Add control-plane-status health auditor with bilingual SCOPE-1 canary scoring":
	# https://github.com/dmitry-ai/harness/issues/1291
	# @used-by :meth:`ControlPlaneCanaryCorpus.run_suite()`
	@classmethod
	def __run_one(cls, case: Case, extractor: PolicyExtractorPort, registry: Any, timeout: float) -> dict[str, Any]:
		from Df.Harness.Policy.PolicyPromptBuilder import PolicyPromptBuilder
		from Df.Harness.Policy.PolicyReportValidator import PolicyReportValidator
		built = PolicyPromptBuilder.build(registry, [{'native_step': 1, 'text': case.request_text}])
		try:
			env = ControlPlaneGateway.invoke_extractor(extractor, built['prompt'], timeout=timeout, profile=CognitiveProfile.SEMANTIC_COMPILER)
			raw = ControlPlaneGateway.strip_json_fences(env.get('raw_text'))
			validated = PolicyReportValidator.validate_raw(raw, expected_package_sha256=built['package_sha256'], registry=registry)
			r = cls.grade_case(case, validated)
		except (OSError, RuntimeError, TimeoutError, ValueError) as exc:
			r = cls.grade_case(case, None, error=str(exc))
		return r
	# 2026-12-29
	# "Add control-plane-status health auditor with bilingual SCOPE-1 canary scoring":
	# https://github.com/dmitry-ai/harness/issues/1291
	# @used-by :meth:`ControlPlaneCanaryCorpus.run_suite()`
	# @used-by :meth:`Df.Harness.Model.ControlPlaneHealthAuditor.ControlPlaneHealthAuditor.__run_canary()`
	# @used-by tests/141–160/149.py::T149::t1
	# @used-by tests/141–160/149.py::T149::t5
	# @used-by tests/141–160/149.py::T149::t7
	@classmethod
	def cases(cls) -> tuple[Case, ...]:
		return cls.__CASES
	# 2026-12-29
	# "Add control-plane-status health auditor with bilingual SCOPE-1 canary scoring":
	# https://github.com/dmitry-ai/harness/issues/1291
	# @used-by :meth:`ControlPlaneCanaryCorpus.__run_one()`
	# @used-by tests/141–160/149.py::T149::t5
	# @used-by tests/141–160/149.py::T149::t7
	@staticmethod
	def grade_case(case: Case, validated: Mapping[str, Any] | None, *, error: str='') -> dict[str, Any]:
		if error or (not isinstance(validated, Mapping)):
			grants, presets, ok = (set(), set(), False)
		else:
			deltas = [d for d in (validated.get('deltas') or ()) if isinstance(d, Mapping)]
			grants = {str(d.get('aspect_id') or '') for d in deltas if 'GRANT' == d.get('action')}
			presets = {str(p or '').strip().lower() for p in (validated.get('presets') or ()) if str(p or '').strip()}
			exact_presets = presets == set(case.expected_presets)
			has_exp = all((aid in grants for aid in case.expected_grants)) and exact_presets
			no_forb = all((aid not in grants for aid in case.forbid_grants))
			# 2026-12-30
			# "Add turn-scoped analytical preset to Control Plane policy compiler":
			# https://github.com/dmitry-ai/harness/issues/1338
			clean_neg = (not deltas) if not case.expected_grants else True
			ok = has_exp and no_forb and clean_neg
		return {'actual_grants': sorted(grants), 'actual_presets': sorted(presets), 'case_id': case.case_id, 'error': error, 'locale': case.locale, 'passed': ok}
	# 2026-12-29
	# "Add control-plane-status health auditor with bilingual SCOPE-1 canary scoring":
	# https://github.com/dmitry-ai/harness/issues/1291
	# @used-by :meth:`Df.Harness.Model.ControlPlaneHealthAuditor.ControlPlaneHealthAuditor.__run_canary()`
	# @used-by tests/141–160/149.py::T149::t1
	# @used-by tests/141–160/149.py::T149::t7
	@classmethod
	def run_suite(cls, extractor: PolicyExtractorPort, *, registry: Any=None, timeout: float=12.0) -> dict[str, Any]:
		from Df.Harness.Aspect.AspectCatalog import AspectCatalog
		eff_reg = registry if None is not registry else AspectCatalog.default_registry()
		results = [cls.__run_one(case, extractor, eff_reg, float(timeout)) for case in cls.cases()]
		total = len(results)
		passed = sum((1 for item in results if item['passed']))
		acc = round(passed / total, 4) if 0 < total else 0.0
		return {'accuracy': acc, 'failed': total - passed, 'passed': passed, 'ran': True, 'results': results, 'total': total, 'valid': total == passed and 0 < total}