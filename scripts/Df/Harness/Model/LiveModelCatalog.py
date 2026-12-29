# 2026-12-29 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any
import hashlib
import json
import re
# 2026-12-29
# "Implement model-agnostic ControlPlaneGateway, LiveModelCatalog, and CapabilityModelRanker core":
# https://github.com/dmitry-ai/harness/issues/1286
@dataclass(frozen=True)
class LiveModelCatalog:
	platform: str
	entries: tuple[LiveModelCatalog.Entry, ...]
	catalog_sha256: str
	__ECONOMY_HINTS = ('efficient', 'fast', 'lite', 'quick', 'speed')
	__FLAGSHIP_HINTS = ('flagship', 'frontier', 'most capable', 'reasoning flagship')
	__GENERIC_TOKENS = frozenset({'all', 'and', 'default', 'for', 'group', 'model', 'models', 'pool', 'primary', 'quota', 'the', 'tier', 'weekly'})
	__THINK_RE = re.compile(r'(?:^|[\s(_-])(xhigh|high|medium|low|minimal)(?:$|[\s)_-])', re.I)
	__TOKEN_RE = re.compile(r'[a-z]{3,}', re.I)
	# 2026-12-29
	# "Implement model-agnostic ControlPlaneGateway, LiveModelCatalog, and CapabilityModelRanker core":
	# https://github.com/dmitry-ai/harness/issues/1286
	@dataclass(frozen=True)
	class Entry:
		model_id: str
		label: str = ''
		provider_id: str = ''
		is_orchestrator: bool = False
		tier: str = 'economy'
		thinking_level: str = ''
		supported_thinking_levels: tuple[str, ...] = ()
		tag_description: str = ''
		quota_fraction_5h: float | None = None
		quota_fraction_weekly: float | None = None
		sort_rank: int = 0
		# 2026-12-29
		# "Implement model-agnostic ControlPlaneGateway, LiveModelCatalog, and CapabilityModelRanker core":
		# https://github.com/dmitry-ai/harness/issues/1286
		# @used-by :meth:`LiveModelCatalog.__structural_digest()`
		def structural_dict(self) -> dict[str, Any]:
			return {'is_orchestrator': self.is_orchestrator, 'label': self.label, 'model_id': self.model_id, 'provider_id': self.provider_id, 'sort_rank': self.sort_rank, 'supported_thinking_levels': list(self.supported_thinking_levels), 'tag_description': self.tag_description, 'thinking_level': self.thinking_level, 'tier': self.tier}
	# 2026-12-29
	# "Implement model-agnostic ControlPlaneGateway, LiveModelCatalog, and CapabilityModelRanker core":
	# https://github.com/dmitry-ai/harness/issues/1286
	# @used-by :meth:`LiveModelCatalog.__quota_group_spec()`
	@classmethod
	def __bucket_floors(cls, buckets: Sequence[Any]) -> tuple[float | None, float | None]:
		vals_5h: list[float] = []
		vals_wk: list[float] = []
		for b in buckets:
			if not isinstance(b, Mapping):
				continue
			val = cls.__float_or_none(b.get('remainingFraction'))
			if None is val:
				continue
			tag = f"{b.get('window') or ''} {b.get('bucketId') or ''}".lower()
			if '5h' in tag:
				vals_5h.append(val)
			elif 'weekly' in tag:
				vals_wk.append(val)
		return (min(vals_5h) if vals_5h else None, min(vals_wk) if vals_wk else None)
	# 2026-12-29
	# "Implement model-agnostic ControlPlaneGateway, LiveModelCatalog, and CapabilityModelRanker core":
	# https://github.com/dmitry-ai/harness/issues/1286
	# @used-by :meth:`LiveModelCatalog.from_antigravity()`
	@staticmethod
	def __extract_ag_data(data: Mapping[str, Any] | None) -> tuple[list[Mapping[str, Any]], list[Mapping[str, Any]]]:
		if not isinstance(data, Mapping):
			r: tuple[list[Mapping[str, Any]], list[Mapping[str, Any]]] = ([], [])
		else:
			us = data.get('userStatus') if isinstance(data.get('userStatus'), Mapping) else {}
			cmd = us.get('cascadeModelConfigData') if isinstance(us.get('cascadeModelConfigData'), Mapping) else {}
			raw_c = cmd.get('clientModelConfigs') or data.get('clientModelConfigs') or data.get('configs') or ()
			raw_s = cmd.get('clientModelSorts') or data.get('clientModelSorts') or ()
			cfgs = [c for c in raw_c if isinstance(c, Mapping)] if isinstance(raw_c, Sequence) else []
			sorts = [s for s in raw_s if isinstance(s, Mapping)] if isinstance(raw_s, Sequence) else []
			r = (cfgs, sorts)
		return r
	# 2026-12-29
	# "Implement model-agnostic ControlPlaneGateway, LiveModelCatalog, and CapabilityModelRanker core":
	# https://github.com/dmitry-ai/harness/issues/1286
	# @used-by :meth:`LiveModelCatalog.from_antigravity()`
	@classmethod
	def __extract_quota_groups(cls, quota_summary: Mapping[str, Any] | None) -> list[dict[str, Any]]:
		if not isinstance(quota_summary, Mapping):
			r: list[dict[str, Any]] = []
		else:
			top = quota_summary.get('quota_summary') if isinstance(quota_summary.get('quota_summary'), Mapping) else quota_summary
			resp = next((top[k] for k in ('response', 'quotaSummary') if isinstance(top.get(k), Mapping)), top)
			raw_groups = [g for g in (resp.get('groups') or ()) if isinstance(g, Mapping)]
			specs = [sp for g in raw_groups if None is not (sp := cls.__quota_group_spec(g))]
			top_spec = cls.__quota_group_spec({'buckets': resp.get('buckets') or ()})
			if None is not top_spec:
				specs.append(top_spec)
			r = specs
		return r
	# 2026-12-29
	# "Implement model-agnostic ControlPlaneGateway, LiveModelCatalog, and CapabilityModelRanker core":
	# https://github.com/dmitry-ai/harness/issues/1286
	# @used-by :meth:`LiveModelCatalog.from_antigravity()`
	@staticmethod
	def __extract_sort_tiers(sorts: Sequence[Mapping[str, Any]]) -> dict[str, str]:
		tiers: dict[str, str] = {}
		for sort_obj in sorts:
			groups = [g for g in (sort_obj.get('groups') or ()) if isinstance(g, Mapping)]
			for g_idx, grp in enumerate(groups):
				tier = 'flagship' if 0 == g_idx and 1 < len(groups) else 'economy'
				for lbl in grp.get('modelLabels') or ():
					if isinstance(lbl, str) and lbl.strip():
						tiers.setdefault(lbl.strip().lower(), tier)
		return tiers
	# 2026-12-29
	# "Implement model-agnostic ControlPlaneGateway, LiveModelCatalog, and CapabilityModelRanker core":
	# https://github.com/dmitry-ai/harness/issues/1286
	# @used-by :meth:`LiveModelCatalog.__match_group_floors()`
	# @used-by :meth:`LiveModelCatalog.__quota_group_spec()`
	@classmethod
	def __extract_tokens(cls, text: str) -> frozenset[str]:
		return frozenset((t.lower() for t in cls.__TOKEN_RE.findall(text) if t.lower() not in cls.__GENERIC_TOKENS))
	# 2026-12-29
	# "Implement model-agnostic ControlPlaneGateway, LiveModelCatalog, and CapabilityModelRanker core":
	# https://github.com/dmitry-ai/harness/issues/1286
	# @used-by :meth:`LiveModelCatalog.__bucket_floors()`
	# @used-by :meth:`LiveModelCatalog.__merge_quota()`
	@staticmethod
	def __float_or_none(raw: Any) -> float | None:
		return float(raw) if isinstance(raw, (int, float)) and (not isinstance(raw, bool)) else None
	# 2026-12-29
	# "Implement model-agnostic ControlPlaneGateway, LiveModelCatalog, and CapabilityModelRanker core":
	# https://github.com/dmitry-ai/harness/issues/1286
	# @used-by :meth:`LiveModelCatalog.__match_group_floors()`
	@staticmethod
	def __group_matches_entry(grp: Mapping[str, Any], mid: str, lbl: str, tokens: frozenset[str]) -> bool:
		if grp['ids'] or grp['labels']:
			r = mid.lower() in grp['ids'] or lbl.lower() in grp['labels']
		else:
			r = bool(tokens & grp['tokens'])
		return r
	# 2026-12-29
	# "Implement model-agnostic ControlPlaneGateway, LiveModelCatalog, and CapabilityModelRanker core":
	# https://github.com/dmitry-ai/harness/issues/1286
	# @used-by :meth:`LiveModelCatalog.__parse_ag_entry()`
	@classmethod
	def __infer_tier(cls, label: str, tag_desc: str, sort_tiers: Mapping[str, str]) -> str:
		low_tag = tag_desc.lower()
		if label.lower() in sort_tiers:
			r = sort_tiers[label.lower()]
		elif any((h in low_tag for h in cls.__ECONOMY_HINTS)):
			r = 'economy'
		elif any((h in low_tag for h in cls.__FLAGSHIP_HINTS)):
			r = 'flagship'
		else:
			r = 'economy'
		return r
	# 2026-12-29
	# "Implement model-agnostic ControlPlaneGateway, LiveModelCatalog, and CapabilityModelRanker core":
	# https://github.com/dmitry-ai/harness/issues/1286
	# @used-by :meth:`LiveModelCatalog.__parse_ag_entry()`
	@classmethod
	def __match_group_floors(cls, groups: Sequence[Mapping[str, Any]], mid: str, lbl: str, prov: str) -> tuple[float | None, float | None]:
		tokens = cls.__extract_tokens(f'{lbl} {mid} {prov}')
		matched = [g['floors'] for g in groups if cls.__group_matches_entry(g, mid, lbl, tokens)]
		if not matched:
			matched = [g['floors'] for g in groups if g['generic']]
		return (cls.__min_opt([f[0] for f in matched]), cls.__min_opt([f[1] for f in matched]))
	# 2026-12-29
	# "Implement model-agnostic ControlPlaneGateway, LiveModelCatalog, and CapabilityModelRanker core":
	# https://github.com/dmitry-ai/harness/issues/1286
	# @used-by :meth:`LiveModelCatalog.__parse_ag_entry()`
	@classmethod
	def __merge_quota(cls, cfg: Mapping[str, Any], floor_5h: float | None) -> float | None:
		qi = cfg.get('quotaInfo') if isinstance(cfg.get('quotaInfo'), Mapping) else {}
		q_item = cls.__float_or_none(qi.get('remainingFraction'))
		vals = [v for v in (q_item, floor_5h) if None is not v]
		return min(vals) if vals else None
	# 2026-12-29
	# "Implement model-agnostic ControlPlaneGateway, LiveModelCatalog, and CapabilityModelRanker core":
	# https://github.com/dmitry-ai/harness/issues/1286
	# @used-by :meth:`LiveModelCatalog.__match_group_floors()`
	@staticmethod
	def __min_opt(vals: Sequence[float | None]) -> float | None:
		clean = [v for v in vals if None is not v]
		return min(clean) if clean else None
	# 2026-12-29
	# "Implement model-agnostic ControlPlaneGateway, LiveModelCatalog, and CapabilityModelRanker core":
	# https://github.com/dmitry-ai/harness/issues/1286
	# @used-by :meth:`LiveModelCatalog.from_antigravity()`
	@classmethod
	def __parse_ag_entry(cls, idx: int, cfg: Mapping[str, Any], sort_tiers: Mapping[str, str], q_groups: Sequence[Mapping[str, Any]]) -> LiveModelCatalog.Entry | None:
		moa = cfg.get('modelOrAlias') if isinstance(cfg.get('modelOrAlias'), Mapping) else {}
		mid = str(moa.get('model') or moa.get('alias') or '').strip()
		if not mid:
			r: LiveModelCatalog.Entry | None = None
		else:
			lbl, tag = (str(cfg.get('label') or '').strip(), str(cfg.get('tagDescription') or cfg.get('tagTitle') or '').strip())
			prov = str(cfg.get('providerID') or cfg.get('provider') or '').strip()
			lvls = cls.__parse_thinking_levels(cfg.get('supportedThinkingLevels'))
			m_th = cls.__THINK_RE.search(f'{lbl} {mid}')
			think = m_th.group(1).lower() if None is not m_th else ''
			is_orch = bool(cfg.get('isOrchestrator')) or 'orchestrator' in f'{lbl} {mid}'.lower()
			q5, qw = cls.__match_group_floors(q_groups, mid, lbl, prov)
			r = cls.Entry(model_id=mid, label=lbl, provider_id=prov, is_orchestrator=is_orch, tier=cls.__infer_tier(lbl, tag, sort_tiers), thinking_level=think, supported_thinking_levels=lvls, tag_description=tag, quota_fraction_5h=cls.__merge_quota(cfg, q5), quota_fraction_weekly=qw, sort_rank=idx)
		return r
	# 2026-12-29
	# "Implement model-agnostic ControlPlaneGateway, LiveModelCatalog, and CapabilityModelRanker core":
	# https://github.com/dmitry-ai/harness/issues/1286
	# @used-by :meth:`LiveModelCatalog.from_opencode()`
	@staticmethod
	def __parse_oc_model_spec(raw: Any) -> tuple[str, str]:
		if isinstance(raw, Mapping):
			pid, mid = (str(raw.get('providerID') or '').strip(), str(raw.get('id') or raw.get('modelID') or '').strip())
			r = (f'{pid}/{mid}' if pid and mid else mid, pid)
		elif isinstance(raw, str) and raw.strip():
			txt = raw.strip()
			pid = txt.split('/', 1)[0].strip() if '/' in txt else ''
			r = (txt, pid)
		else:
			r = ('', '')
		return r
	# 2026-12-29
	# "Implement model-agnostic ControlPlaneGateway, LiveModelCatalog, and CapabilityModelRanker core":
	# https://github.com/dmitry-ai/harness/issues/1286
	# @used-by :meth:`LiveModelCatalog.__parse_ag_entry()`
	@staticmethod
	def __parse_thinking_levels(raw: Any) -> tuple[str, ...]:
		if isinstance(raw, Sequence) and (not isinstance(raw, (str, bytes))):
			r = tuple((str(x).strip().lower() for x in raw if str(x).strip()))
		else:
			r = ()
		return r
	# 2026-12-29
	# "Implement model-agnostic ControlPlaneGateway, LiveModelCatalog, and CapabilityModelRanker core":
	# https://github.com/dmitry-ai/harness/issues/1286
	# @used-by :meth:`LiveModelCatalog.__extract_quota_groups()`
	@classmethod
	def __quota_group_spec(cls, grp: Mapping[str, Any]) -> dict[str, Any] | None:
		buckets = grp.get('buckets') or ()
		floors = cls.__bucket_floors(buckets) if isinstance(buckets, Sequence) else (None, None)
		if None is floors[0] and None is floors[1]:
			r: dict[str, Any] | None = None
		else:
			ids = frozenset((str(x).strip().lower() for x in (grp.get('modelIds') or ()) if str(x).strip()))
			lbls = frozenset((str(x).strip().lower() for x in (grp.get('modelLabels') or ()) if str(x).strip()))
			b_ids = ' '.join((str(b.get('bucketId') or '') for b in buckets if isinstance(b, Mapping)))
			name = grp.get('displayName') or grp.get('label') or ''
			tokens = cls.__extract_tokens(f'{name} {b_ids}')
			r = {'floors': floors, 'generic': not (ids or lbls or tokens), 'ids': ids, 'labels': lbls, 'tokens': tokens}
		return r
	# 2026-12-29
	# "Implement model-agnostic ControlPlaneGateway, LiveModelCatalog, and CapabilityModelRanker core":
	# https://github.com/dmitry-ai/harness/issues/1286
	# @used-by :meth:`LiveModelCatalog.from_antigravity()`
	# @used-by :meth:`LiveModelCatalog.from_opencode()`
	@staticmethod
	def __structural_digest(platform: str, entries: Sequence[LiveModelCatalog.Entry]) -> str:
		payload = {'entries': [e.structural_dict() for e in entries], 'platform': platform, 'schema_version': 1}
		return hashlib.sha256(json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode('utf-8')).hexdigest()
	# 2026-12-29
	# "Implement model-agnostic ControlPlaneGateway, LiveModelCatalog, and CapabilityModelRanker core":
	# https://github.com/dmitry-ai/harness/issues/1286
	# @used-by :meth:`Df.Harness.Platform.Antigravity.DaemonPolicyAdapter.DaemonPolicyAdapter.__discover_catalog()`
	# @used-by :meth:`Df.Harness.Platform.Antigravity.DaemonPolicyAdapter.DaemonPolicyAdapter.__query_status()`
	# @used-by tests/141–160/144.py::T144::t1
	# @used-by tests/141–160/144.py::T144::t10
	# @used-by tests/141–160/144.py::T144::t2
	# @used-by tests/141–160/144.py::T144::t3
	# @used-by tests/141–160/144.py::T144::t4
	# @used-by tests/141–160/144.py::T144::t6
	# @used-by tests/141–160/144.py::T144::t9
	@classmethod
	def from_antigravity(cls, user_status: Mapping[str, Any] | None, *, quota_summary: Mapping[str, Any] | None=None) -> LiveModelCatalog:
		cfgs, sorts = cls.__extract_ag_data(user_status)
		sort_tiers, q_groups = (cls.__extract_sort_tiers(sorts), cls.__extract_quota_groups(quota_summary))
		seen: set[str] = set()
		out: list[LiveModelCatalog.Entry] = []
		for idx, cfg in enumerate(cfgs):
			ent = cls.__parse_ag_entry(idx, cfg, sort_tiers, q_groups)
			if None is not ent and ent.model_id not in seen:
				seen.add(ent.model_id)
				out.append(ent)
		entries = tuple(out)
		return cls(platform='antigravity', entries=entries, catalog_sha256=cls.__structural_digest('antigravity', entries))
	# 2026-12-29
	# "Implement model-agnostic ControlPlaneGateway, LiveModelCatalog, and CapabilityModelRanker core":
	# https://github.com/dmitry-ai/harness/issues/1286
	# @used-by :meth:`Df.Harness.Platform.OpenCode.DaemonPolicyAdapter.DaemonPolicyAdapter.extract()`
	# @used-by tests/141–160/144.py::T144::t4
	@classmethod
	def from_opencode(cls, service: Mapping[str, Any] | None=None, *, explicit_pins: Sequence[str]=(), model_override: Mapping[str, Any] | None=None) -> LiveModelCatalog:
		svc = service if isinstance(service, Mapping) else {}
		raw_items: list[Any] = [model_override, svc.get('policy_model'), *(explicit_pins or ())]
		out: list[LiveModelCatalog.Entry] = []
		seen: set[str] = set()
		for idx, item in enumerate(raw_items):
			mid, pid = cls.__parse_oc_model_spec(item)
			if mid and mid not in seen:
				seen.add(mid)
				out.append(cls.Entry(model_id=mid, label=mid, provider_id=pid, tier='economy', sort_rank=idx))
		out.append(cls.Entry(model_id='', label='opencode/default', provider_id='', tier='economy', sort_rank=len(out)))
		entries = tuple(out)
		return cls(platform='opencode', entries=entries, catalog_sha256=cls.__structural_digest('opencode', entries))