# 2026-12-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-24 "Support lite preset in TurnAspectPolicy and project Aspect Policy metadata": https://github.com/dmitry-ai/harness/issues/873
from __future__ import annotations
from collections.abc import Mapping
from pathlib import Path
from typing import Any
import json
class AspectPolicyPresenter:
	# @used-by :meth:`AspectPolicyPresenter.turn_begin_segment()`
	@staticmethod
	def __format_map(entries: Mapping[str, list[str]]) -> str:
		return ','.join((f"{aid}:{'|'.join(surfs)}" for aid, surfs in sorted(entries.items()) if surfs))
	# @used-by :meth:`AspectPolicyPresenter.journal_block()`
	@staticmethod
	def __load_state(turn_state: Mapping[str, Any] | Path | None) -> Mapping[str, Any] | None:
		r: Mapping[str, Any] | None = None
		if isinstance(turn_state, Mapping):
			r = turn_state
		elif isinstance(turn_state, Path) and turn_state.is_file() and (not turn_state.is_symlink()):
			try:
				parsed = json.loads(turn_state.read_text(encoding='utf-8'))
				if isinstance(parsed, Mapping):
					r = parsed
			except (OSError, ValueError):
				r = None
		return r
	# @used-by :meth:`AspectPolicyPresenter.journal_block()`
	# @used-by :meth:`AspectPolicyPresenter.turn_begin_segment()`
	@staticmethod
	def __norm_map(raw: Any) -> dict[str, list[str]]:
		out: dict[str, list[str]] = {}
		if isinstance(raw, Mapping):
			for key in sorted(raw):
				aid = str(key or '').strip()
				vals = raw[key]
				if aid and isinstance(vals, (list, tuple, set, frozenset)):
					clean = sorted({str(v).strip() for v in vals if str(v).strip()})
					if clean:
						out[aid] = clean
		return out
	# @used-by :meth:`AspectPolicyPresenter.journal_block()`
	# @used-by :meth:`AspectPolicyPresenter.turn_begin_segment()`
	@staticmethod
	def __norm_presets(raw: Any) -> list[str]:
		return sorted({str(p).strip().lower() for p in raw if isinstance(p, str) and p.strip()}) if isinstance(raw, (list, tuple, set, frozenset)) else []
	# @used-by :meth:`Df.Harness.Meta.Blocks.Blocks.build_aspect_policy()`
	@classmethod
	def journal_block(cls, turn_state: Mapping[str, Any] | Path | None) -> dict[str, Any] | None:
		st = cls.__load_state(turn_state)
		ap = st.get('aspect_policy') if isinstance(st, Mapping) and isinstance(st.get('aspect_policy'), Mapping) else None
		r: dict[str, Any] | None = None
		if None is not ap:
			eff = ap.get('effective') if isinstance(ap.get('effective'), Mapping) else {}
			presets, grants, rests = (cls.__norm_presets(ap.get('presets')), cls.__norm_map(eff.get('grants')), cls.__norm_map(eff.get('restrictions')))
			if presets or grants or rests:
				pol_sha = str(ap.get('policy_sha256') or '').strip()
				pairs = (('Policy SHA-256', pol_sha or None), ('Presets', presets or None), ('Grants', grants or None), ('Restrictions', rests or None))
				r = {k: v for k, v in pairs if None is not v}
		return r
	# @used-by :func:`Df.Harness.lib.hook_pre_invocation_ops._format_aspect_policy_part()`
	@classmethod
	def turn_begin_segment(cls, res: Mapping[str, Any] | None) -> str:
		dig = res.get('aspect_policy_digest') if isinstance(res, Mapping) and isinstance(res.get('aspect_policy_digest'), Mapping) else None
		r = ''
		if None is not dig:
			presets = cls.__norm_presets(dig.get('presets'))
			grants = cls.__norm_map(dig.get('active_grants'))
			rests = cls.__norm_map(dig.get('active_restrictions'))
			if presets or grants or rests:
				parts: list[str] = []
				if presets:
					parts.append(f"presets={','.join(presets)}")
				if grants:
					parts.append(f'grants={cls.__format_map(grants)}')
				if rests:
					parts.append(f'restrictions={cls.__format_map(rests)}')
				pol_sha = str(dig.get('policy_sha256') or '').strip()
				if pol_sha:
					parts.append(f'sha={pol_sha[:12]}')
				r = f", aspect_policy={';'.join(parts)}"
		return r