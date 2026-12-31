# 2026-12-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-24 "Support lite preset in TurnAspectPolicy and project Aspect Policy metadata": https://github.com/dmitry-ai/harness/issues/873
from __future__ import annotations
from collections.abc import Mapping
from pathlib import Path
from typing import Any
import json
class AspectPolicyPresenter:
	# 2026-12-30
	# "Inject ANALYTICAL_CHARTER in PreInvocation turn-begin formatting":
	# https://github.com/dmitry-ai/harness/issues/1349
	ANALYTICAL_CHARTER = 'ANALYTICAL MODE (TURN-SCOPED DIAGNOSTIC CHARTER): Pure read-only investigative and analytical turn active; formal workflow gates (DOC-*, LINK-*, VERIFY-*, EXEC-*, ARCH-*, REVIEW-*, KB-*, FILE-1, FILE-2) are waived for diagnostic inspection while preserving FILE-3 journal archiving, Chrome/CDP protections, and reviewer isolation. Investigate freely via ssh, php -r, mysql, python -c, bash/pwsh scripts, Markdown tables, and $TEMP or ꘖ/data/scratch scratch files; answer directly in chat without manual answer-prepare so StopGate auto-archives the reply with analytical_mode provenance. Any tracked-file edit or remote deploy/transfer automatically falls through to strict engineering gates.'
	# 2026-12-30
	# "Inject freestyle Expert Charter in PreInvocation turn-begin formatting":
	# https://github.com/dmitry-ai/harness/issues/1303
	# 2026-12-31
	# "Update AspectPolicyPresenter FREESTYLE_CHARTER for unrestricted user freestyle mode":
	# https://github.com/dmitry-ai/harness/issues/1489
	FREESTYLE_CHARTER = 'FREESTYLE MODE (SCOPE-1 EXPERT CHARTER): Unrestricted user-controlled expert mode active; all formal workflow rules (DOC-*, LINK-*, VERIFY-*, EXEC-*, ARCH-*, REVIEW-*, KB-*, FILE-1, FILE-2) and CLI workflow gates are waived, preserving FILE-3 journal archiving, Chrome/CDP safety, and reviewer isolation. Reason freely from first principles and parametric knowledge; use Markdown tables, diagrams, direct URLs, whole-file reads, direct workspace/CLI operations, and arbitrary Python/bash scripts (including $TEMP or /tmp scratch). Ignore IDE brevity caps and avoid unsolicited task checklists; prefer coarse-grained batch Python reconnaissance over repetitive small read_file calls to prevent CHECKPOINT compaction. Never invoke harness.py freestyle-enable; answer directly in chat without scratch/answer-* or manual answer-prepare so StopGate auto-archives the reply to ꙮ/{≻,≺} until the user exits via /df--strict or /df--freestyle off.'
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
	# @used-by :meth:`AspectPolicyPresenter.is_analytical_res()`
	# @used-by :meth:`AspectPolicyPresenter.is_freestyle_res()`
	# @used-by :meth:`AspectPolicyPresenter.journal_block()`
	# @used-by :meth:`AspectPolicyPresenter.turn_begin_segment()`
	@staticmethod
	def __norm_presets(raw: Any) -> list[str]:
		return sorted({str(p).strip().lower() for p in raw if isinstance(p, str) and p.strip()}) if isinstance(raw, (list, tuple, set, frozenset)) else []
	# 2026-12-30
	# "Inject ANALYTICAL_CHARTER in PreInvocation turn-begin formatting":
	# https://github.com/dmitry-ai/harness/issues/1349
	# @used-by :func:`Df.Harness.lib.hook_pre_invocation_ops._format_turn_begin_tail()`
	# @used-by tests/21–40/22.py::T22::t11
	@classmethod
	def is_analytical_res(cls, res: Mapping[str, Any] | None) -> bool:
		dig = res.get('aspect_policy_digest') if isinstance(res, Mapping) and isinstance(res.get('aspect_policy_digest'), Mapping) else None
		presets = cls.__norm_presets(dig.get('presets')) if None is not dig else []
		return 'analytical' in presets and 'emergency' not in presets and 'freestyle' not in presets
	# 2026-12-30
	# "Inject freestyle Expert Charter in PreInvocation turn-begin formatting":
	# https://github.com/dmitry-ai/harness/issues/1303
	# @used-by :func:`Df.Harness.lib.hook_pre_invocation_ops._format_turn_begin_tail()`
	# @used-by tests/21–40/22.py::T22::t10
	# @used-by tests/21–40/22.py::T22::t9
	@classmethod
	def is_freestyle_res(cls, res: Mapping[str, Any] | None) -> bool:
		dig = res.get('aspect_policy_digest') if isinstance(res, Mapping) and isinstance(res.get('aspect_policy_digest'), Mapping) else None
		presets = cls.__norm_presets(dig.get('presets')) if None is not dig else []
		return 'freestyle' in presets and 'emergency' not in presets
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