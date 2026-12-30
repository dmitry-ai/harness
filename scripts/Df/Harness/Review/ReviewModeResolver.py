# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
# 2026-11-26 "Move analysis workflow classes into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/380
class ReviewModeResolver:
	# @used-by :func:`agent_tools.review_alignment.resolve_package_review_mode()`
	# @used-by :meth:`Df.Harness.Review.PackagePreparer.PackagePreparer.__build_data()`
	# @used-by tests/161–180/161.py::T161::t1
	# @used-by tests/161–180/161.py::T161::t2
	def __init__(self, spec: object, package: dict, evaluator) -> None:
		self.__spec = spec
		self.__package = package
		self.__evaluator = evaluator
	# @used-by :func:`agent_tools.review_alignment.resolve_package_review_mode()`
	# @used-by :meth:`Df.Harness.Review.PackagePreparer.PackagePreparer.__build_data()`
	# @used-by tests/161–180/161.py::T161::t1
	# @used-by tests/161–180/161.py::T161::t2
	def resolve(self) -> str | None:
		# 2026-12-30 "Enforce single-falsifier review mode in ReviewModeResolver":
		# https://github.com/dmitry-ai/harness/issues/1314
		is_sig = 'significant' == self.__package.get('risk')
		is_explicit = isinstance(self.__spec, dict) and 'falsifier' == self.__spec.get('review_mode')
		return 'falsifier' if is_sig or is_explicit else None
