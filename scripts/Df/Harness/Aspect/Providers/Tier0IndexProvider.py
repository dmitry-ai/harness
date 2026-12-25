# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping, Sequence
from pathlib import Path
from types import MappingProxyType
# 2026-12-23 "Implement StageContext flyweight providers and GateEngine pipeline": https://github.com/dmitry-ai/harness/issues/845
class Tier0IndexProvider:
	# @used-by :meth:`Df.Harness.Aspect.StageContext.StageContext.tier0_index()`
	@staticmethod
	def build(paths: Sequence[str | Path]) -> Mapping[str, str]:
		out: dict[str, str] = {}
		for raw in paths:
			p = Path(str(raw))
			try:
				if p.is_file():
					out[p.resolve().as_posix()] = p.read_text(encoding='utf-8', errors='replace')
			except OSError:
				pass
		return MappingProxyType(out)