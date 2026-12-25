# 2026-10-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from Df.Harness.Grounding.ProbabilityClaimChecker import ProbabilityClaimChecker
# 2026-11-26 "Move repository and grounding subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/382
# @used-by :func:`Df.Harness.lib.completion_commands._collect_check_payload()`
# @used-by :meth:`Df.Harness.Completion.AnswerPreparer.AnswerPreparer.__check_causal_probability()`
# @used-by :meth:`Df.Harness.Project.FactualNoteValidator.FactualNoteValidator.issues()`
def unsupported_probability_claims(text):
	return ProbabilityClaimChecker(text).check()