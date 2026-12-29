# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from urllib.parse import urldefrag, urlsplit
# 2026-12-29
# "Stratify grounding attribution scope and unify active corpus hydration":
# https://github.com/dmitry-ai/harness/issues/1277
from Df.Harness.Grounding.AttributionScopeSpecification import AttributionScopeSpecification
from Df.Harness.lib.grounding import dfh_is_primary_local_source, dfh_norm_quote_text
from agent_tools.claims import source_numeric_tokens
import json
import os
import sys
# 2026-11-26 "Move repository and grounding subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/382
class ActiveCorpusBuilder:
	# 2026-12-29
	# "Stratify grounding attribution scope and unify active corpus hydration":
	# https://github.com/dmitry-ai/harness/issues/1277
	__SKIP_EVIDENCE_DIRS = frozenset({'github', 'reviews'})
	# @used-by :func:`agent_tools.grounding_helpers.build_active_corpus_cached()`
	# @used-by :meth:`Df.Harness.Grounding.BlockLineAuditor.BlockLineAuditor.audit()`
	def __init__(self, auditor, active_locals: list[Path], active_exts: list[str], active_primary: list[Path], norm_fn=None, num_fn=None) -> None:
		self.__auditor = auditor
		self.__active_locals = active_locals
		self.__active_exts = active_exts
		self.__active_primary = active_primary
		self.__norm_fn, self.__num_fn = self.resolve_text_helpers(norm_fn, num_fn)
		# 2026-12-29
		# "Stratify grounding attribution scope and unify active corpus hydration":
		# https://github.com/dmitry-ai/harness/issues/1277
		self.has_evidential_source = False
	# 2026-12-29
	# "Stratify grounding attribution scope and unify active corpus hydration":
	# https://github.com/dmitry-ai/harness/issues/1277
	# @used-by :meth:`ActiveCorpusBuilder.build()`
	def __build_label(self, repo_labels: list[str], http_urls: list[str]) -> str:
		if self.__active_primary:
			r = ', '.join((self.__auditor.index.locator_for(p) for p in self.__active_primary[:2]))
		elif repo_labels:
			r = ', '.join(repo_labels[:2])
		elif self.__active_locals:
			r = ', '.join((self.__auditor.index.locator_for(p) for p in self.__active_locals[:2]))
		else:
			r = ', '.join(http_urls[:2])
		return r
	# 2026-12-29
	# "Stratify grounding attribution scope and unify active corpus hydration":
	# https://github.com/dmitry-ai/harness/issues/1277
	# @used-by :meth:`ActiveCorpusBuilder.build()`
	def __collect_http_entries(self, norm_exts: tuple[str, ...]) -> tuple[list[tuple[str, str, set[str]]], list[str], bool]:
		http_urls = [u for u in norm_exts if AttributionScopeSpecification.is_external_http_candidate(u)]
		entries: list[tuple[str, str, set[str]]] = []
		has_ev = False
		if http_urls:
			obs = self.__auditor.observed_texts if None is not self.__auditor.observed_texts else self.__lazy_load_http_observations(self.__auditor.root, self.__auditor.cache)
			bucket = self.__obs_bucket(self.__auditor.cache, obs)
			for nu in http_urls:
				ent = self.__load_ext_url_entry(bucket, nu, self.__norm_fn, self.__num_fn)
				if ent[0]:
					entries.append(ent)
					has_ev = True
		return (entries, http_urls, has_ev)
	# 2026-12-29
	# "Stratify grounding attribution scope and unify active corpus hydration":
	# https://github.com/dmitry-ai/harness/issues/1277
	# @used-by :meth:`ActiveCorpusBuilder.build()`
	def __collect_local_entries(self) -> tuple[list[dict], list[tuple[str, str, set[str]]], bool]:
		prim = set(self.__active_primary)
		infos: list[dict] = []
		disc_entries: list[tuple[str, str, set[str]]] = []
		for p in self.__active_locals:
			inf = self.__auditor.index.load_source_info(p, self.__auditor.cache)
			if p in prim or dfh_is_primary_local_source(p):
				infos.append(inf)
			elif inf.get('raw'):
				disc_entries.append((inf['raw'], inf['norm'], set()))
		return (infos, disc_entries, bool(infos))
	# 2026-12-29
	# "Stratify grounding attribution scope and unify active corpus hydration":
	# https://github.com/dmitry-ai/harness/issues/1277
	# @used-by :meth:`ActiveCorpusBuilder.build()`
	def __collect_repo_entries(self) -> tuple[list[tuple[str, str, set[str]]], list[str], bool]:
		entries: list[tuple[str, str, set[str]]] = []
		labels: list[str] = []
		has_ev = False
		for url in dict.fromkeys(self.__active_exts):
			if AttributionScopeSpecification.is_github_blob_url(url):
				hit = self.__resolve_blob_cached(self.__auditor.root, url, self.__auditor.cache)
				if None is not hit:
					lbl, rel_path, raw = hit
					is_ev = AttributionScopeSpecification.is_evidential_repo_path(rel_path)
					labels.append(lbl)
					entries.append((raw, self.__norm_fn(raw) if raw else '', self.__num_fn(raw) if raw and is_ev else set()))
					has_ev = has_ev or is_ev
		return (entries, labels, has_ev)
	# @used-by :func:`agent_tools.grounding_helpers.build_active_corpus_cached()`
	# @used-by :meth:`Df.Harness.Grounding.BlockLineAuditor.BlockLineAuditor.audit()`
	def build(self) -> tuple[list[dict], str, str, set[str], str]:
		norm_exts = self.__norm_ext_urls(self.__active_exts)
		# 2026-12-29
		# "Stratify grounding attribution scope and unify active corpus hydration":
		# https://github.com/dmitry-ai/harness/issues/1277
		infos, disc_locals, has_loc_ev = self.__collect_local_entries()
		repo_entries, repo_labels, has_repo_ev = self.__collect_repo_entries()
		http_entries, http_urls, has_http_ev = self.__collect_http_entries(norm_exts)
		self.has_evidential_source = has_loc_ev or has_repo_ev or has_http_ev
		infos, combined_raw, combined_norm, ev_nums = self.assemble(infos, disc_locals + repo_entries + http_entries)
		label = self.__build_label(repo_labels, http_urls)
		return (infos, combined_raw, combined_norm, ev_nums, label)
	# 2026-12-29
	# "Stratify grounding attribution scope and unify active corpus hydration":
	# https://github.com/dmitry-ai/harness/issues/1277
	# @used-by :meth:`ActiveCorpusBuilder.__lazy_load_http_observations()`
	@staticmethod
	def __evidence_dirs(root: Path) -> list[Path]:
		from agent_tools.path_registry import project_paths
		ev_dirs: list[Path] = []
		pp_ev = project_paths(root, exact_root=True).evidence_dir
		if pp_ev.is_dir():
			ev_dirs.append(pp_ev.resolve())
		elif (root / '_/ꘖ/KB/Evidence').is_dir():
			ev_dirs.append((root / '_/ꘖ/KB/Evidence').resolve())
		elif (root / 'ꘖ/KB/Evidence').is_dir():
			ev_dirs.append((root / 'ꘖ/KB/Evidence').resolve())
		return ev_dirs
	# 2026-12-29
	# "Stratify grounding attribution scope and unify active corpus hydration":
	# https://github.com/dmitry-ai/harness/issues/1277
	# @used-by :meth:`ActiveCorpusBuilder.__lazy_load_http_observations()`
	@staticmethod
	def __expand_non_www_aliases(out: dict[str, list[str]]) -> None:
		for nu in list(out):
			try:
				parsed = urlsplit(nu)
			except ValueError:
				continue
			host = (parsed.hostname or '').lower()
			if host.startswith('www.') and '.' in host[4:]:
				alias = nu.replace('://www.', '://', 1)
				if alias != nu:
					out.setdefault(alias, []).extend(out[nu])
	# 2026-12-29
	# "Stratify grounding attribution scope and unify active corpus hydration":
	# https://github.com/dmitry-ai/harness/issues/1277
	# @used-by :meth:`ActiveCorpusBuilder.__ingest_http_file()`
	@staticmethod
	def __ingest_direct_json(data: dict, out: dict[str, list[str]]) -> None:
		u = data.get('url') or data.get('html_url')
		if isinstance(u, str) and AttributionScopeSpecification.is_external_http_candidate(u):
			nu = urldefrag(u.strip())[0].rstrip('/')
			for field in ('body', 'text', 'title'):
				val = data.get(field)
				if isinstance(val, str) and val.strip():
					out.setdefault(nu, []).append(val)
	# 2026-12-29
	# "Stratify grounding attribution scope and unify active corpus hydration":
	# https://github.com/dmitry-ai/harness/issues/1277
	# @used-by :meth:`ActiveCorpusBuilder.__lazy_load_http_observations()`
	@classmethod
	def __ingest_http_file(cls, jfile: Path, out: dict[str, list[str]]) -> None:
		data = cls.__read_small_json(jfile)
		if isinstance(data, dict):
			if 'observation.json' == jfile.name:
				from Df.Harness.lib.research import MAX_BYTES
				from agent_tools.evidence_loader import load_observation_bundle
				bundle = load_observation_bundle(jfile, data, max_bytes=MAX_BYTES)
				if bundle.get('valid') and bundle.get('texts'):
					for u in bundle.get('urls') or ():
						out.setdefault(urldefrag(u.strip())[0].rstrip('/'), []).extend(bundle['texts'])
			else:
				cls.__ingest_direct_json(data, out)
	# 2026-12-29
	# "Stratify grounding attribution scope and unify active corpus hydration":
	# https://github.com/dmitry-ai/harness/issues/1277
	# @used-by :meth:`ActiveCorpusBuilder.__collect_http_entries()`
	@classmethod
	def __lazy_load_http_observations(cls, root: Path, cache: dict) -> dict[str, list[str]]:
		cached = cache.get('__lazy_http_obs__')
		if isinstance(cached, dict):
			r = cached
		else:
			out: dict[str, list[str]] = {}
			for ev_dir in cls.__evidence_dirs(root):
				for cur, dirs, files in os.walk(ev_dir):
					if Path(cur) == ev_dir:
						dirs[:] = [d for d in dirs if d.lower() not in cls.__SKIP_EVIDENCE_DIRS]
					for fname in files:
						if fname.endswith('.json') and (not fname.startswith('extracted-')):
							cls.__ingest_http_file(Path(cur) / fname, out)
			cls.__expand_non_www_aliases(out)
			cache['__lazy_http_obs__'] = out
			r = out
		return r
	# @used-by :meth:`ActiveCorpusBuilder.__collect_http_entries()`
	@staticmethod
	def __load_ext_url_entry(bucket: dict, nu: str, norm_fn, num_fn) -> tuple[str, str, set[str]]:
		r = bucket['urls'].get(nu)
		if None is r:
			blobs = [str(t) for t in ((bucket['obs'] or {}).get(nu) or ()) if t]
			raw = '\n'.join(blobs)
			r = (raw, norm_fn(raw) if raw else '', num_fn(raw) if raw else set())
			bucket['urls'][nu] = r
		return r
	# @used-by :meth:`ActiveCorpusBuilder.build()`
	@staticmethod
	def __norm_ext_urls(active_exts: list[str]) -> tuple[str, ...]:
		seen: list[str] = []
		for u in active_exts:
			s = (u or '').strip()
			if s:
				nu = urldefrag(s)[0].rstrip('/')
				if nu not in seen:
					seen.append(nu)
		return tuple(seen)
	# @used-by :meth:`ActiveCorpusBuilder.__collect_http_entries()`
	@staticmethod
	def __obs_bucket(cache: dict, observed_texts: dict | None) -> dict:
		store = cache.setdefault('__obs_buckets__', {})
		oid = 0 if None is observed_texts else id(observed_texts)
		bucket = store.get(oid)
		if None is bucket or bucket['obs'] is not observed_texts:
			bucket = {'obs': observed_texts, 'urls': {}, 'corpora': {}}
			store[oid] = bucket
		return bucket
	# 2026-12-29
	# "Stratify grounding attribution scope and unify active corpus hydration":
	# https://github.com/dmitry-ai/harness/issues/1277
	# @used-by :meth:`ActiveCorpusBuilder.__ingest_http_file()`
	@staticmethod
	def __read_small_json(jfile: Path) -> dict | None:
		r: dict | None = None
		try:
			if 4 * 1024 * 1024 >= jfile.stat().st_size:
				parsed = json.loads(jfile.read_text(encoding='utf-8'))
				if isinstance(parsed, dict):
					r = parsed
		except (OSError, ValueError):
			r = None
		return r
	# 2026-12-29
	# "Stratify grounding attribution scope and unify active corpus hydration":
	# https://github.com/dmitry-ai/harness/issues/1277
	# @used-by :meth:`ActiveCorpusBuilder.__collect_repo_entries()`
	@staticmethod
	def __resolve_blob_cached(root: Path, url: str, cache: dict) -> tuple[str, str, str] | None:
		blobs = cache.setdefault('__repo_blobs__', {})
		nu = urldefrag((url or '').strip())[0].rstrip('/')
		if nu not in blobs:
			from Df.Harness.Gate.RepoLinkResolver import RepoLinkResolver
			blobs[nu] = RepoLinkResolver(root).resolve_blob_with_path(url)
		return blobs[nu]
	# @used-by :func:`agent_tools.grounding_helpers._assemble_corpus()`
	# @used-by :meth:`ActiveCorpusBuilder.build()`
	@staticmethod
	def assemble(infos: list[dict], ext_entries: list[tuple[str, str, set[str]]]) -> tuple[list[dict], str, str, set[str]]:
		raw_parts: list[str] = []
		norm_parts: list[str] = []
		ev_nums: set[str] = set()
		for inf in infos:
			raw_parts.append(inf['raw'])
			if inf['norm']:
				norm_parts.append(inf['norm'])
			ev_nums.update(inf['nums'])
		for raw, norm, nums in ext_entries:
			if raw:
				raw_parts.append(raw)
			if norm:
				norm_parts.append(norm)
			ev_nums.update(nums)
		return (infos, '\n'.join(raw_parts), ' '.join(norm_parts), ev_nums)
	# @used-by unused
	@classmethod
	def collect_local_repo_entries(cls, root: Path, active_exts: list[str], norm_fn=None, num_fn=None) -> tuple[list[tuple[str, str, set[str]]], list[str]]:
		from agent_tools.repo_link_gate import resolve_local_github_blob
		n_fn, t_fn = cls.resolve_text_helpers(norm_fn, num_fn)
		entries: list[tuple[str, str, set[str]]] = []
		labels: list[str] = []
		for url in active_exts:
			if url.lower().startswith('https://github.com/'):
				resolved = resolve_local_github_blob(root, url)
				if None is not resolved:
					label, raw = resolved
					labels.append(label)
					entries.append((raw, n_fn(raw) if raw else '', t_fn(raw) if raw else set()))
		return (entries, labels)
	# @used-by :meth:`ActiveCorpusBuilder.__init__()`
	# @used-by :meth:`ActiveCorpusBuilder.collect_local_repo_entries()`
	@staticmethod
	def resolve_text_helpers(norm_fn=None, num_fn=None):
		mod = sys.modules.get('agent_tools.source_grounding')
		eff_norm = norm_fn if None is not norm_fn else (getattr(mod, 'norm_quote_text', dfh_norm_quote_text) if None is not mod else dfh_norm_quote_text)
		eff_num = num_fn if None is not num_fn else (getattr(mod, '_source_numeric_tokens', source_numeric_tokens) if None is not mod else source_numeric_tokens)
		return (eff_norm, eff_num)