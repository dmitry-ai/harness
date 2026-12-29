# 2026-12-29 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping, Sequence
from typing import Any
import re
# 2026-12-29
# "Implement structural ModelFamilyClassifier across ag_wire, QuotaCachePolicy, and ag_inputs":
# https://github.com/dmitry-ai/harness/issues/1289
class ModelFamilyClassifier:
	__EFFORT_SET = frozenset({'high', 'low', 'max', 'medium', 'minimal', 'ultra', 'xhigh'})
	__FAMILY_3P_RE = re.compile(r'(?i)(?:^|[^a-z0-9])(3p|anthropic|claude|codex|gpt|haiku|o1|o3|o4|openai|opus|sonnet)(?:$|[^a-z0-9])')
	__FAMILY_GEMINI_RE = re.compile(r'(?i)(?:^|[^a-z0-9])(flash|gemini|google|orchestrator|pro)(?:$|[^a-z0-9])')
	__GEMINI_SLUG_RE = re.compile(r'^gemini-(?:\d+(?:\.\d+)?-)?([a-z0-9-]+)$')
	__STRUCT_SEQ_KEYS = ('modelIds', 'modelLabels')
	__STRUCT_STR_KEYS = ('providerID', 'provider', 'id', 'modelID', 'model', 'label')
	# 2026-12-29
	# "Implement structural ModelFamilyClassifier across ag_wire, QuotaCachePolicy, and ag_inputs":
	# https://github.com/dmitry-ai/harness/issues/1289
	# @used-by :meth:`ModelFamilyClassifier.bucket_family()`
	# @used-by :meth:`ModelFamilyClassifier.classify_family()`
	@classmethod
	def __classify_mapping_fields(cls, obj: Mapping[str, Any]) -> str | None:
		vals: list[str] = [str(obj[k]).strip() for k in cls.__STRUCT_STR_KEYS if isinstance(obj.get(k), str) and str(obj[k]).strip()]
		for sk in cls.__STRUCT_SEQ_KEYS:
			raw = obj.get(sk)
			if isinstance(raw, Sequence) and (not isinstance(raw, (str, bytes))):
				vals.extend((str(x).strip() for x in raw if str(x).strip()))
		fams = {fam for v in vals if None is not (fam := cls.__classify_text(v))}
		return '3p' if '3p' in fams else ('gemini' if 'gemini' in fams else None)
	# 2026-12-29
	# "Implement structural ModelFamilyClassifier across ag_wire, QuotaCachePolicy, and ag_inputs":
	# https://github.com/dmitry-ai/harness/issues/1289
	# @used-by :meth:`ModelFamilyClassifier.__classify_mapping_fields()`
	# @used-by :meth:`ModelFamilyClassifier.bucket_family()`
	# @used-by :meth:`ModelFamilyClassifier.classify_family()`
	@classmethod
	def __classify_text(cls, text: str) -> str | None:
		s = text.strip()
		if (not s) or s.lower() in ('auto', 'default', 'inherit'):
			r: str | None = None
		elif cls.__FAMILY_3P_RE.search(s):
			r = '3p'
		elif cls.__FAMILY_GEMINI_RE.search(s):
			r = 'gemini'
		else:
			r = None
		return r
	# 2026-12-29
	# "Implement structural ModelFamilyClassifier across ag_wire, QuotaCachePolicy, and ag_inputs":
	# https://github.com/dmitry-ai/harness/issues/1289
	# @used-by :meth:`ModelFamilyClassifier.iter_quota_buckets()`
	@classmethod
	def bucket_family(cls, bucket: Mapping[str, Any], group_label: str='', *, group: Mapping[str, Any] | None=None) -> str | None:
		b_fam = cls.__classify_mapping_fields(bucket) if isinstance(bucket, Mapping) else None
		g_fam = cls.__classify_mapping_fields(group) if isinstance(group, Mapping) else None
		if '3p' in (b_fam, g_fam):
			r: str | None = '3p'
		elif 'gemini' in (b_fam, g_fam):
			r = 'gemini'
		else:
			probe = f"{bucket.get('bucketId') or ''} {group_label}".strip() if isinstance(bucket, Mapping) else str(group_label or '').strip()
			r = cls.__classify_text(probe)
		return r
	# 2026-12-29
	# "Implement structural ModelFamilyClassifier across ag_wire, QuotaCachePolicy, and ag_inputs":
	# https://github.com/dmitry-ai/harness/issues/1289
	# @used-by :meth:`Df.Harness.Gate.QuotaCachePolicy.QuotaCachePolicy.classify_model_family()`
	# @used-by :meth:`ModelFamilyClassifier.generation_matches_orchestrator()`
	# @used-by tests/141–160/147.py::T147::t1
	# @used-by tests/141–160/147.py::T147::t5
	@classmethod
	def classify_family(cls, raw_model: Any) -> str | None:
		return cls.__classify_mapping_fields(raw_model) if isinstance(raw_model, Mapping) else cls.__classify_text(str(raw_model or ''))
	# 2026-12-29
	# "Implement structural ModelFamilyClassifier across ag_wire, QuotaCachePolicy, and ag_inputs":
	# https://github.com/dmitry-ai/harness/issues/1289
	# @used-by :func:`Df.Harness.lib.ag_wire.dfh_generation_matches_executor()`
	# @used-by :meth:`ModelFamilyClassifier.generation_matches_orchestrator()`
	@classmethod
	def gemini_family(cls, value: str) -> str | None:
		r: str | None = None
		match = cls.__GEMINI_SLUG_RE.match(value.strip().lower())
		if match:
			tokens = match.group(1).split('-')
			while 1 < len(tokens) and (tokens[-1] in cls.__EFFORT_SET or 'tiered' == tokens[-1] or 1 == len(tokens[-1])):
				tokens.pop()
			r = '-'.join(tokens) if tokens else None
		return r
	# 2026-12-29
	# "Implement structural ModelFamilyClassifier across ag_wire, QuotaCachePolicy, and ag_inputs":
	# https://github.com/dmitry-ai/harness/issues/1289
	# @used-by :func:`Df.Harness.lib.ag_wire.dfh_generation_matches_executor()`
	# @used-by tests/141–160/147.py::T147::t5
	@classmethod
	def generation_matches_orchestrator(cls, generation_model: str, orchestrator_families: Sequence[str]) -> bool:
		fams = tuple((str(f or '').strip().lower() for f in (orchestrator_families or ()) if str(f or '').strip()))
		g_fam = cls.gemini_family(generation_model)
		if (not fams) or None is g_fam or 'gemini' != cls.classify_family(generation_model) or any(('3p' == cls.classify_family(f) for f in fams)):
			r = False
		elif 1 < len(fams):
			r = g_fam in frozenset(fams)
		else:
			r = True
		return r
	# 2026-12-29
	# "Implement structural ModelFamilyClassifier across ag_wire, QuotaCachePolicy, and ag_inputs":
	# https://github.com/dmitry-ai/harness/issues/1289
	# @used-by :meth:`Df.Harness.Gate.QuotaCachePolicy.QuotaCachePolicy.extract_buckets()`
	# @used-by :meth:`Df.Harness.Gate.QuotaCachePolicy.QuotaCachePolicy.present_bucket_families()`
	# @used-by tests/141–160/147.py::T147::t5
	@classmethod
	def iter_quota_buckets(cls, q: Mapping[str, Any]) -> list[tuple[Mapping[str, Any], str | None]]:
		summary = q.get('quota_summary') if isinstance(q.get('quota_summary'), Mapping) else q
		resp = next((summary[k] for k in ('response', 'quotaSummary') if isinstance(summary.get(k), Mapping)), summary)
		out: list[tuple[Mapping[str, Any], str | None]] = [(b, cls.bucket_family(b, '')) for b in (resp.get('buckets') or ()) if isinstance(b, Mapping)]
		groups = resp.get('groups') if isinstance(resp.get('groups'), list) else ()
		for g in groups:
			if isinstance(g, Mapping):
				lbl = str(g.get('displayName') or g.get('label') or '').strip()
				out.extend(((b, cls.bucket_family(b, lbl, group=g)) for b in (g.get('buckets') or ()) if isinstance(b, Mapping)))
		return out