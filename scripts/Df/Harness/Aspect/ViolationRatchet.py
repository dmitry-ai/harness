# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections import Counter
from collections.abc import Sequence
from Df.Harness.Aspect.Violation import Violation
# 2026-12-23 "Implement stdlib AspectCore metadata registry and violation ratchet": https://github.com/dmitry-ai/harness/issues/844
class ViolationRatchet:
	# 2026-12-23 "Route MarkdownSlopGate through GateEngine and shared DOC-4 scan context": https://github.com/dmitry-ai/harness/issues/858
	# @used-by :meth:`ViolationRatchet.__filter_doc4_by_aspect()`
	@staticmethod
	def __filter_aspect_excess(cand_items: Sequence[Violation], base_items: Sequence[Violation]) -> list[Violation]:
		excess = len(cand_items) - len(base_items)
		if 0 >= excess:
			r: list[Violation] = []
		else:
			credit = Counter(((v.aspect_id, v.effective_fingerprint()) for v in base_items))
			fresh, fallback = ([], [])
			for v in cand_items:
				key = (v.aspect_id, v.effective_fingerprint())
				if 0 < credit.get(key, 0):
					credit[key] -= 1
					fallback.append(v)
				else:
					fresh.append(v)
			r = (fresh + fallback)[:excess]
		return r
	# 2026-12-23 "Route MarkdownSlopGate through GateEngine and shared DOC-4 scan context": https://github.com/dmitry-ai/harness/issues/858
	# @used-by :meth:`ViolationRatchet.filter_new()`
	@staticmethod
	def __filter_doc4_by_aspect(candidate: Sequence[Violation], baseline: Sequence[Violation]) -> tuple[Violation, ...]:
		base_by_id: dict[str, list[Violation]] = {}
		cand_by_id: dict[str, list[Violation]] = {}
		for v in baseline:
			base_by_id.setdefault(v.aspect_id, []).append(v)
		for v in candidate:
			cand_by_id.setdefault(v.aspect_id, []).append(v)
		out: list[Violation] = []
		for aid, items in cand_by_id.items():
			out.extend(ViolationRatchet.__filter_aspect_excess(items, base_by_id.get(aid, ())))
		return tuple(out)
	# 2026-12-23 "Route MarkdownSlopGate through GateEngine and shared DOC-4 scan context": https://github.com/dmitry-ai/harness/issues/858
	# @used-by :meth:`Df.Harness.Aspect.Checks.Code1CanonicalTermCasingCheck.Code1CanonicalTermCasingCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Code1HardcodedPathLiteralCheck.Code1HardcodedPathLiteralCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Code1LiteralUnicodeCheck.Code1LiteralUnicodeCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Code1StringifiedClassNameCheck.Code1StringifiedClassNameCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Code1StringifiedCodeBlobCheck.Code1StringifiedCodeBlobCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Code2PhpDirectorySeparatorCheck.Code2PhpDirectorySeparatorCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Code2PhpPrivatePropNamingCheck.Code2PhpPrivatePropNamingCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.CodeOperationalAtomicityCheck.CodeOperationalAtomicityCheck.__eval_bytes()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.CodeOperationalAtomicityCheck.CodeOperationalAtomicityCheck.__eval_source()`
	# @used-by :meth:`Df.Harness.Aspect.GateEngine.GateEngine.__eval_single()`
	@staticmethod
	def filter_new(candidate: Sequence[Violation], baseline: Sequence[Violation]) -> tuple[Violation, ...]:
		if candidate and all(('DOC-4' == v.rule_ref for v in candidate)):
			r = ViolationRatchet.__filter_doc4_by_aspect(candidate, baseline)
		else:
			credit = Counter(((v.aspect_id, v.effective_fingerprint()) for v in baseline))
			out: list[Violation] = []
			for v in candidate:
				key = (v.aspect_id, v.effective_fingerprint())
				if 0 < credit.get(key, 0):
					credit[key] -= 1
				else:
					out.append(v)
			r = tuple(out)
		return r