# 2026-12-29 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from urllib.parse import unquote
from Df.Harness.lib.grounding import dfh_is_client_deliverable_doc, dfh_is_primary_local_source
import re
# 2026-12-29
# "Stratify grounding attribution scope and unify active corpus hydration":
# https://github.com/dmitry-ai/harness/issues/1277
class AttributionScopeSpecification:
	__GITHUB_BLOB_RE = re.compile(r'^https?://github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+/blob/[^/?#\s]+/(?P<path>[^?#\s]+)', re.I)
	__GITHUB_DISCOURSE_RE = re.compile(r'^https?://(?:www\.)?github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+/(?:issues|pull|pulls|commit|commits|compare|releases|discussions|actions)(?:[/?#]|$)', re.I)
	__PLAN_DOC_RE = re.compile(r'(?:/plans/|/🕮/plans/|/\.opencode/(?:plans|artifacts)/|/\.opencode/(?:implementation_plan|plan|walkthrough)\.md$|/brain/[a-f0-9-]{36}/)', re.I)
	# 2026-12-29
	# "Stratify grounding attribution scope and unify active corpus hydration":
	# https://github.com/dmitry-ai/harness/issues/1277
	# @used-by :meth:`Df.Harness.Grounding.LocalSourceAuditor.LocalSourceAuditor.__audit_inline_block()`
	@classmethod
	def evidential_ext_urls(cls, ext_urls: list[str]) -> list[str]:
		return [u for u in ext_urls if cls.is_evidential_ext_url(u)]
	# 2026-12-29
	# "Stratify grounding attribution scope and unify active corpus hydration":
	# https://github.com/dmitry-ai/harness/issues/1277
	# @used-by :meth:`AttributionScopeSpecification.is_evidential_ext_url()`
	# @used-by :meth:`AttributionScopeSpecification.is_github_blob_url()`
	# @used-by :meth:`AttributionScopeSpecification.is_object_of_discourse_url()`
	@classmethod
	def github_blob_rel_path(cls, url: str) -> str | None:
		m = cls.__GITHUB_BLOB_RE.match((url or '').strip())
		return unquote(m.group('path')).strip('/') if None is not m else None
	# 2026-12-29
	# "Stratify grounding attribution scope and unify active corpus hydration":
	# https://github.com/dmitry-ai/harness/issues/1277
	# @used-by :meth:`AttributionScopeSpecification.is_pure_discourse_block()`
	@classmethod
	def has_discourse_ref(cls, local_discourse: list[Path], ext_urls: list[str]) -> bool:
		return bool(local_discourse) or any((cls.is_object_of_discourse_url(u) for u in ext_urls))
	# 2026-12-29
	# "Stratify grounding attribution scope and unify active corpus hydration":
	# https://github.com/dmitry-ai/harness/issues/1277
	# @used-by :meth:`AttributionScopeSpecification.is_pure_discourse_block()`
	@classmethod
	def has_evidential_ext_url(cls, ext_urls: list[str]) -> bool:
		return any((cls.is_evidential_ext_url(u) for u in ext_urls))
	# 2026-12-29
	# "Stratify grounding attribution scope and unify active corpus hydration":
	# https://github.com/dmitry-ai/harness/issues/1277
	# @used-by :meth:`AttributionScopeSpecification.evidential_ext_urls()`
	# @used-by :meth:`AttributionScopeSpecification.has_evidential_ext_url()`
	@classmethod
	def is_evidential_ext_url(cls, url: str) -> bool:
		if cls.is_external_http_candidate(url):
			r = True
		else:
			rel = cls.github_blob_rel_path(url)
			r = None is not rel and cls.is_evidential_repo_path(rel)
		return r
	# 2026-12-29
	# "Stratify grounding attribution scope and unify active corpus hydration":
	# https://github.com/dmitry-ai/harness/issues/1277
	# @used-by :meth:`AttributionScopeSpecification.is_evidential_ext_url()`
	# @used-by :meth:`AttributionScopeSpecification.is_object_of_discourse_url()`
	# @used-by :meth:`Df.Harness.Grounding.ActiveCorpusBuilder.ActiveCorpusBuilder.__collect_repo_entries()`
	@staticmethod
	def is_evidential_repo_path(rel_path: str) -> bool:
		clean = str(rel_path or '').strip().replace('\\', '/').lstrip('/')
		return bool(clean) and dfh_is_primary_local_source(Path('/' + clean))
	# 2026-12-29
	# "Stratify grounding attribution scope and unify active corpus hydration":
	# https://github.com/dmitry-ai/harness/issues/1277
	# @used-by :meth:`AttributionScopeSpecification.is_evidential_ext_url()`
	# @used-by :meth:`Df.Harness.Grounding.ActiveCorpusBuilder.ActiveCorpusBuilder.__collect_http_entries()`
	# @used-by :meth:`Df.Harness.Grounding.ActiveCorpusBuilder.ActiveCorpusBuilder.__ingest_direct_json()`
	@classmethod
	def is_external_http_candidate(cls, url: str) -> bool:
		s = (url or '').strip()
		return s.lower().startswith(('http://', 'https://')) and (not cls.is_github_discourse_url(s)) and (not cls.is_github_blob_url(s))
	# 2026-12-29
	# "Stratify grounding attribution scope and unify active corpus hydration":
	# https://github.com/dmitry-ai/harness/issues/1277
	# @used-by :meth:`AttributionScopeSpecification.is_external_http_candidate()`
	# @used-by :meth:`Df.Harness.Grounding.ActiveCorpusBuilder.ActiveCorpusBuilder.__collect_repo_entries()`
	@classmethod
	def is_github_blob_url(cls, url: str) -> bool:
		return None is not cls.github_blob_rel_path(url)
	# 2026-12-29
	# "Stratify grounding attribution scope and unify active corpus hydration":
	# https://github.com/dmitry-ai/harness/issues/1277
	# @used-by :meth:`AttributionScopeSpecification.is_external_http_candidate()`
	# @used-by :meth:`AttributionScopeSpecification.is_object_of_discourse_url()`
	@classmethod
	def is_github_discourse_url(cls, url: str) -> bool:
		return None is not cls.__GITHUB_DISCOURSE_RE.match((url or '').strip())
	# 2026-12-29
	# "Stratify grounding attribution scope and unify active corpus hydration":
	# https://github.com/dmitry-ai/harness/issues/1277
	# @used-by :meth:`AttributionScopeSpecification.has_discourse_ref()`
	@classmethod
	def is_object_of_discourse_url(cls, url: str) -> bool:
		if cls.is_github_discourse_url(url):
			r = True
		else:
			rel = cls.github_blob_rel_path(url)
			r = None is not rel and (not cls.is_evidential_repo_path(rel))
		return r
	# 2026-12-29
	# "Stratify grounding attribution scope and unify active corpus hydration":
	# https://github.com/dmitry-ai/harness/issues/1277
	# @used-by :meth:`Df.Harness.Grounding.LocalSourceAuditor.LocalSourceAuditor.__resolve_default_sources()`
	@classmethod
	def is_plan_doc_path(cls, doc_path: Path | None) -> bool:
		if None is doc_path:
			r = False
		else:
			norm = '/' + doc_path.as_posix().lower().lstrip('/')
			r = None is not cls.__PLAN_DOC_RE.search(norm) and 'task.md' != doc_path.name.lower()
		return r
	# 2026-12-29
	# "Stratify grounding attribution scope and unify active corpus hydration":
	# https://github.com/dmitry-ai/harness/issues/1277
	# @used-by :meth:`Df.Harness.Grounding.LocalSourceAuditor.LocalSourceAuditor.__audit_inline_block()`
	@classmethod
	def is_pure_discourse_block(cls, doc_path: Path | None, primary_here: list[Path], local_discourse: list[Path], ext_urls: list[str]) -> bool:
		return (not dfh_is_client_deliverable_doc(doc_path)) and (not primary_here) and (not cls.has_evidential_ext_url(ext_urls)) and cls.has_discourse_ref(local_discourse, ext_urls)
	# 2026-12-29
	# "Stratify grounding attribution scope and unify active corpus hydration":
	# https://github.com/dmitry-ai/harness/issues/1277
	# @used-by :meth:`Df.Harness.Grounding.LocalSourceAuditor.LocalSourceAuditor.__audit_inline_block()`
	@staticmethod
	def local_discourse_refs(local_all: list[Path], primary_here: list[Path]) -> list[Path]:
		prim = set(primary_here)
		return [p for p in local_all if p not in prim and 'analysis.md' != p.name.lower()]
	# 2026-12-29
	# "Stratify grounding attribution scope and unify active corpus hydration":
	# https://github.com/dmitry-ai/harness/issues/1277
	# @used-by :meth:`Df.Harness.Grounding.BlockLineAuditor.BlockLineAuditor.audit()`
	@staticmethod
	def requires_strict_prose_numbers(doc_path: Path | None, has_evidential_source: bool) -> bool:
		return bool(has_evidential_source) or dfh_is_client_deliverable_doc(doc_path)