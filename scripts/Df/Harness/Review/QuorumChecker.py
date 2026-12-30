# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
# 2026-11-26 "Move analysis workflow classes into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/380
class QuorumChecker:
	# @used-by :meth:`Df.Harness.Review.QuorumEvaluator.QuorumEvaluator.quorum_satisfied()`
	# @used-by tests/141–160/159.py::T159::t1
	def __init__(self, evaluator, package: dict, latest: dict, eligible: list[dict], *, allow_falsifier_or_cached: bool=True) -> None:
		self.__evaluator = evaluator
		self.__package = package
		self.__latest = latest
		self.__eligible = eligible
		self.__allow_fast = allow_falsifier_or_cached
	# @used-by :meth:`Df.Harness.Review.QuorumEvaluator.QuorumEvaluator.quorum_satisfied()`
	# @used-by tests/141–160/159.py::T159::t1
	def satisfied(self) -> bool:
		# 2026-12-30
		# "Unify Review quorum and mode resolution on a single independent falsifier":
		# https://github.com/dmitry-ai/harness/issues/1312
		eligible = [item for item in self.__eligible if 'significant' != self.__package['risk'] or item.get('independent')]
		return 1 <= len({item['reviewer_id'] for item in eligible})
