# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping
from pathlib import Path
from typing import Any
from Df.Harness.Gate.HookWorkspaceLocator import HookWorkspaceLocator
from Df.Harness.Meta.HeaderRenderer import HeaderRenderer
from Df.Harness.Policy.PriorTurnContext import PriorTurnContext
from Df.Harness.lib.hook_runtime_ops import AUX_TURN_SUFFIXES
import json
# 2026-12-26 "Fix multi-turn SCOPE-1 policy compilation and cross-repo gate enforcement": https://github.com/dmitry-ai/harness/issues/993
class PriorAssistantContextReader:
	MAX_EXCERPT_CHARS = PriorTurnContext.MAX_EXCERPT_CHARS
	MAX_READ_BYTES = 131072
	__RESPONSE_SLOTS = ('delivery', 'journal_record', 'prepared')
	# 2026-12-26 "Fix multi-turn SCOPE-1 policy compilation and cross-repo gate enforcement": https://github.com/dmitry-ai/harness/issues/993
	# @used-by :meth:`PriorAssistantContextReader.__resolve_existing_file()`
	@staticmethod
	def __bucket_migrated_path(cand: Path) -> Path | None:
		r: Path | None = None
		if '.md' == cand.suffix.lower() and cand.stem.isdigit():
			st_num = int(cand.stem)
			lo = ((st_num - 1) // 20) * 20 + 1
			r = cand.parent / f'{lo}\u2013{lo + 19}' / cand.name
		return r
	# 2026-12-26 "Fix multi-turn SCOPE-1 policy compilation and cross-repo gate enforcement": https://github.com/dmitry-ai/harness/issues/993
	# @used-by :meth:`PriorAssistantContextReader.load_prior_context()`
	@staticmethod
	def __pick_newer(cur: tuple[int, str, Any] | None, rank: tuple[int, str], val: Any) -> tuple[int, str, Any] | None:
		return (rank[0], rank[1], val) if None is not val and (None is cur or rank > (cur[0], cur[1])) else cur
	# 2026-12-26 "Fix multi-turn SCOPE-1 policy compilation and cross-repo gate enforcement": https://github.com/dmitry-ai/harness/issues/993
	# @used-by :meth:`PriorAssistantContextReader.__resolve_response_file()`
	@staticmethod
	def __project_root_for_turn(st: Mapping[str, Any], turns_dir: Path) -> Path | None:
		raw = str(st.get('project_root') or '').strip()
		if raw:
			r: Path | None = Path(raw)
		elif 'turns' == turns_dir.name and 'data' == turns_dir.parent.name and '\ua616' == turns_dir.parent.parent.name:
			r = turns_dir.parent.parent.parent
		else:
			r = None
		return r
	# 2026-12-26 "Fix multi-turn SCOPE-1 policy compilation and cross-repo gate enforcement": https://github.com/dmitry-ai/harness/issues/993
	# @used-by :meth:`PriorAssistantContextReader.__read_excerpt()`
	@classmethod
	def __read_bounded_text(cls, path: Path) -> str:
		size = path.stat().st_size
		if cls.MAX_READ_BYTES >= size:
			raw = path.read_bytes()
		else:
			with path.open('rb') as fh:
				fh.seek(size - cls.MAX_READ_BYTES)
				raw = fh.read(cls.MAX_READ_BYTES)
		return raw.decode('utf-8', errors='replace')
	# 2026-12-26 "Fix multi-turn SCOPE-1 policy compilation and cross-repo gate enforcement": https://github.com/dmitry-ai/harness/issues/993
	# @used-by :meth:`PriorAssistantContextReader.load_prior_context()`
	@classmethod
	def __read_excerpt(cls, resp_p: Path | None) -> tuple[str, str]:
		r: tuple[str, str] = ('', '')
		if None is not resp_p and resp_p.is_file() and (not HookWorkspaceLocator.is_link(resp_p)):
			try:
				raw = cls.__read_bounded_text(resp_p)
			except OSError:
				raw = ''
			if raw:
				body = HeaderRenderer.strip_leading(raw.lstrip('\ufeff'))
				r = PriorTurnContext.normalize_excerpt(body)
		return r
	# 2026-12-26 "Fix multi-turn SCOPE-1 policy compilation and cross-repo gate enforcement": https://github.com/dmitry-ai/harness/issues/993
	# @used-by :meth:`PriorAssistantContextReader.__read_prior_turn()`
	@staticmethod
	def __read_json_dict(path: Path) -> dict[str, Any] | None:
		r: dict[str, Any] | None = None
		if path.is_file() and (not HookWorkspaceLocator.is_link(path)):
			try:
				parsed = json.loads(path.read_text(encoding='utf-8'))
				if isinstance(parsed, dict):
					r = parsed
			except (OSError, ValueError):
				r = None
		return r
	# 2026-12-26 "Fix multi-turn SCOPE-1 policy compilation and cross-repo gate enforcement": https://github.com/dmitry-ai/harness/issues/993
	# @used-by :meth:`PriorAssistantContextReader.load_prior_context()`
	@classmethod
	def __read_prior_turn(cls, sf: Path, cid_low: str, turn_key: str, cur_start: int | None) -> tuple[int, str, dict[str, Any]] | None:
		r: tuple[int, str, dict[str, Any]] | None = None
		if sf.stem != turn_key and (not sf.name.endswith(AUX_TURN_SUFFIXES)) and (not HookWorkspaceLocator.is_link(sf)):
			st = cls.__read_json_dict(sf)
			if None is not st and cid_low == str(st.get('conversation_id') or '').strip().lower():
				raw_s = st.get('native_start_step')
				step = raw_s if int is type(raw_s) else -1
				if None is cur_start or step < cur_start:
					r = (step, sf.stem, st)
		return r
	# 2026-12-26 "Fix multi-turn SCOPE-1 policy compilation and cross-repo gate enforcement": https://github.com/dmitry-ai/harness/issues/993
	# @used-by :meth:`PriorAssistantContextReader.__resolve_response_file()`
	@classmethod
	def __resolve_existing_file(cls, cand: Path) -> Path | None:
		r: Path | None = None
		for probe in (cand, cls.__bucket_migrated_path(cand)):
			if None is not probe and probe.is_file() and (not HookWorkspaceLocator.is_link(probe)):
				r = probe
				break
		return r
	# 2026-12-26 "Fix multi-turn SCOPE-1 policy compilation and cross-repo gate enforcement": https://github.com/dmitry-ai/harness/issues/993
	# @used-by :meth:`PriorAssistantContextReader.load_prior_context()`
	@classmethod
	def __resolve_response_file(cls, st: Mapping[str, Any], turns_dir: Path) -> Path | None:
		base_root = cls.__project_root_for_turn(st, turns_dir)
		r: Path | None = None
		for key in cls.__RESPONSE_SLOTS:
			sec = st.get(key)
			raw = str(sec.get('response_file') or '').strip() if isinstance(sec, Mapping) else ''
			if raw:
				p = Path(raw)
				cand = p if p.is_absolute() else (base_root / p if None is not base_root else p)
				hit = cls.__resolve_existing_file(cand)
				if None is not hit:
					r = hit
					break
		return r
	# 2026-12-26 "Fix multi-turn SCOPE-1 policy compilation and cross-repo gate enforcement": https://github.com/dmitry-ai/harness/issues/993
	# @used-by :meth:`Df.Harness.Policy.PolicyCompilerService.PolicyCompilerService.compile_turn_policy()`
	# @used-by tests/41–60/42.py::T42::t1
	# @used-by tests/41–60/42.py::T42::t9
	@classmethod
	def load_prior_context(cls, turns_dir: Path, conversation_id: str, turn_key: str, cur_start: int | None) -> PriorTurnContext:
		cid_low = str(conversation_id or '').strip().lower()
		best_pol: tuple[int, str, Any] | None = None
		best_resp: tuple[int, str, Any] | None = None
		if cid_low and turns_dir.is_dir():
			for sf in sorted(turns_dir.glob('*.json')):
				cand = cls.__read_prior_turn(sf, cid_low, turn_key, cur_start)
				if None is not cand:
					rank = (cand[0], cand[1])
					ap = cand[2].get('aspect_policy')
					best_pol = cls.__pick_newer(best_pol, rank, ap if isinstance(ap, dict) else None)
					best_resp = cls.__pick_newer(best_resp, rank, cls.__resolve_response_file(cand[2], turns_dir))
		pol = best_pol[2] if None is not best_pol else None
		ctx_txt, ctx_sha = cls.__read_excerpt(best_resp[2] if None is not best_resp else None)
		return PriorTurnContext(policy=pol, assistant_excerpt=ctx_txt, excerpt_sha256=ctx_sha) if (None is not pol or ctx_txt) else PriorTurnContext.empty()