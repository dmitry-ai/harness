# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
# 2026-12-23 "Implement StageContext flyweight providers and GateEngine pipeline": https://github.com/dmitry-ai/harness/issues/845
class TextBaselineProvider:
	# @used-by :meth:`Df.Harness.Aspect.StageContext.StageContext.baseline_text()`
	@staticmethod
	def read_baseline(path: str, explicit: str | None, *, allow_disk_fallback: bool=False) -> str | None:
		if None is not explicit:
			r: str | None = explicit
		elif (not allow_disk_fallback) or (not path):
			r = None
		else:
			p = Path(path)
			try:
				r = p.read_text(encoding='utf-8', errors='replace') if p.is_file() else None
			except OSError:
				r = None
		return r
	# @used-by :meth:`Df.Harness.Aspect.StageContext.StageContext.raw_text()`
	@staticmethod
	def resolve_text(path: str, explicit: str | None) -> str:
		if None is not explicit:
			r = explicit
		elif not path:
			r = ''
		else:
			p = Path(path)
			try:
				r = p.read_text(encoding='utf-8', errors='replace') if p.is_file() else ''
			except OSError:
				r = ''
		return r