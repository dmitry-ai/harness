# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping
from contextlib import suppress
from pathlib import Path
from typing import Any
import json
import tempfile
# 2026-12-27 "Check Harness arch-reviews index in QuotaCachePolicy.active_pivot_recorded_at for cross-project pivots": https://github.com/dmitry-ai/harness/issues/1034
class ActivePivotIndexReader:
	__INDEX_REL = 'ꘖ/data/arch-reviews/index.json'
	# 2027-01-02
	# "Resolve V3 arch-reviews index path in ActivePivotIndexReader (Slice S3)":
	# https://github.com/dmitry-ai/harness/issues/1675
	__V3_INDEX_REL = 'ꘖ/Ⰿ/♕/arch-reviews/index.json'
	# 2026-12-27 "Check Harness arch-reviews index in QuotaCachePolicy.active_pivot_recorded_at for cross-project pivots": https://github.com/dmitry-ai/harness/issues/1034
	# @used-by :meth:`ActivePivotIndexReader.__harness_index()`
	@classmethod
	def __chain_unlinked(cls, root: Path, idx_p: Path) -> bool:
		# 2027-01-02
		# "Resolve V3 arch-reviews index path in ActivePivotIndexReader (Slice S3)":
		# https://github.com/dmitry-ai/harness/issues/1675
		v3 = '♕' == idx_p.parents[1].name
		chain = (root, root / 'ꘖ', root / 'ꘖ/Ⰿ', root / 'ꘖ/Ⰿ/♕', root / 'ꘖ/Ⰿ/♕/.v3-layout.json', idx_p.parent, idx_p) if v3 else (root, root / 'ꘖ', root / 'ꘖ/data', idx_p.parent, idx_p)
		return not any((cls.__is_link(p) for p in chain))
	# 2026-12-27 "Check Harness arch-reviews index in QuotaCachePolicy.active_pivot_recorded_at for cross-project pivots": https://github.com/dmitry-ai/harness/issues/1034
	# @used-by :meth:`ActivePivotIndexReader.find_active_pivot()`
	@classmethod
	def __find_in_index(cls, idx_p: Path, cid_low: str, *, strict: bool) -> str | None:
		idx = cls.__load_matching_index(idx_p, cid_low, strict=strict)
		leds = idx.get('convergence_ledgers') if isinstance(idx, Mapping) and isinstance(idx.get('convergence_ledgers'), Mapping) else {}
		return next((str(e['pivot_recorded_at']).strip() for e in leds.values() if isinstance(e, Mapping) and 'PIVOT_BUILDER_REQUIRED' == e.get('state') and str(e.get('pivot_recorded_at') or '').strip() and cls.__owner_matches(idx, e, cid_low, strict=strict)), None)
	# 2026-12-27 "Check Harness arch-reviews index in QuotaCachePolicy.active_pivot_recorded_at for cross-project pivots": https://github.com/dmitry-ai/harness/issues/1034
	# @used-by :meth:`ActivePivotIndexReader.find_active_pivot()`
	@classmethod
	def __harness_index(cls, turns_dir: Path, local_idx: Path) -> Path | None:
		r: Path | None = None
		with suppress(OSError, ValueError):
			h_rt, tmp = (cls.harness_root(), Path(tempfile.gettempdir()).resolve())
			if None is not h_rt and ((not turns_dir.resolve().is_relative_to(tmp)) or h_rt.resolve().is_relative_to(tmp)):
				# 2027-01-02
				# "Resolve V3 arch-reviews index path in ActivePivotIndexReader (Slice S3)":
				# https://github.com/dmitry-ai/harness/issues/1675
				idx_p = h_rt / (cls.__V3_INDEX_REL if (h_rt / 'ꘖ/Ⰿ/♕/.v3-layout.json').is_file() else cls.__INDEX_REL)
				if idx_p.is_file() and cls.__chain_unlinked(h_rt, idx_p) and idx_p.resolve() != local_idx.resolve():
					r = idx_p
		return r
	# 2026-12-27 "Check Harness arch-reviews index in QuotaCachePolicy.active_pivot_recorded_at for cross-project pivots": https://github.com/dmitry-ai/harness/issues/1034
	# @used-by :meth:`ActivePivotIndexReader.__chain_unlinked()`
	# @used-by :meth:`ActivePivotIndexReader.__load_matching_index()`
	# @used-by :meth:`ActivePivotIndexReader.harness_root()`
	@staticmethod
	def __is_link(path: Path) -> bool:
		return path.is_symlink() or (hasattr(path, 'is_junction') and path.is_junction())
	# 2026-12-27 "Check Harness arch-reviews index in QuotaCachePolicy.active_pivot_recorded_at for cross-project pivots": https://github.com/dmitry-ai/harness/issues/1034
	# @used-by :meth:`ActivePivotIndexReader.__find_in_index()`
	@classmethod
	def __load_matching_index(cls, idx_p: Path, cid_low: str, *, strict: bool) -> dict[str, Any] | None:
		r: dict[str, Any] | None = None
		if ((not strict) or cid_low) and idx_p.is_file() and (not cls.__is_link(idx_p)):
			with suppress(OSError, ValueError):
				raw = idx_p.read_bytes()
				if b'PIVOT_BUILDER_REQUIRED' in raw and ((not strict) or cid_low.encode('utf-8') in raw.lower()):
					obj = json.loads(raw.decode('utf-8'))
					r = obj if isinstance(obj, dict) else None
		return r
	# 2026-12-27 "Check Harness arch-reviews index in QuotaCachePolicy.active_pivot_recorded_at for cross-project pivots": https://github.com/dmitry-ai/harness/issues/1034
	# @used-by :meth:`ActivePivotIndexReader.__find_in_index()`
	@staticmethod
	def __owner_matches(idx: Mapping[str, Any], entry: Mapping[str, Any], cid_low: str, *, strict: bool) -> bool:
		owner = ''
		if isinstance(pivots := idx.get('pivots'), Mapping) and isinstance(pkgs := idx.get('packages'), Mapping):
			piv = pivots.get(str(entry.get('active_pivot_id') or '').strip())
			pkg = pkgs.get(str(piv.get('package_sha256') or '')) if isinstance(piv, Mapping) else None
			owner = str(pkg.get('parent_id') or '').strip().lower() if isinstance(pkg, Mapping) else ''
		return (bool(cid_low) and owner == cid_low) if strict else ((not cid_low) or owner in ('', cid_low))
	# 2026-12-27 "Check Harness arch-reviews index in QuotaCachePolicy.active_pivot_recorded_at for cross-project pivots": https://github.com/dmitry-ai/harness/issues/1034
	# @used-by :meth:`Df.Harness.Gate.QuotaCachePolicy.QuotaCachePolicy.active_pivot_recorded_at()`
	# @used-by tests/1–20/11.py::T11::t12
	# @used-by tests/241–260/256.py::T256::t7
	@classmethod
	def find_active_pivot(cls, turns_dir: Path, cid: str) -> str | None:
		cid_low, local_idx = (str(cid or '').strip().lower(), turns_dir.parent / 'arch-reviews/index.json')
		r = cls.__find_in_index(local_idx, cid_low, strict=False)
		if None is r and cid_low and None is not (h_idx := cls.__harness_index(turns_dir, local_idx)):
			r = cls.__find_in_index(h_idx, cid_low, strict=True)
		return r
	# 2026-12-27 "Check Harness arch-reviews index in QuotaCachePolicy.active_pivot_recorded_at for cross-project pivots": https://github.com/dmitry-ai/harness/issues/1034
	# @used-by :meth:`ActivePivotIndexReader.__harness_index()`
	# @used-by tests/1–20/11.py::T11::t12
	@classmethod
	def harness_root(cls) -> Path | None:
		# 2027-01-02
		# "Resolve V3 arch-reviews index path in ActivePivotIndexReader (Slice S3)":
		# https://github.com/dmitry-ai/harness/issues/1675
		return next((p for p in Path(__file__).resolve().parents if (not cls.__is_link(p)) and (((p / 'ꘖ/Ⰿ/♕/.v3-layout.json').is_file() and (p / cls.__V3_INDEX_REL).is_file()) or (p / cls.__INDEX_REL).is_file())), None)
