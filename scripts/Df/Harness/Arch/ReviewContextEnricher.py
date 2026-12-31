# 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping, Sequence
from contextlib import suppress
from pathlib import Path
from typing import Any
from Df.Core.Git.GitBatchBlobReader import GitBatchBlobReader
from Df.Core.Git.ImmutableGitReadCache import ImmutableGitReadCache
from Df.Core.Git.SystemGitResolver import SystemGitResolver
from Df.Harness.App.AppRegistry import AppRegistry
# 2026-12-31
# "Enforce MutationSurfaceAuditor atomicity_checks in arch-auditor":
# https://github.com/dmitry-ai/harness/issues/1483
from Df.Harness.Arch.MutationSurfaceAuditor import MutationSurfaceAuditor
from Df.Harness.Arch.PreflightSourceGuards import PreflightSourceGuards
from Df.Harness.Tdd.CodeClassifier import CodeClassifier
import os
import subprocess
# 2026-12-31
# "Add test-file Tier-0 checks and exemplar enrichment to arch-prepare":
# https://github.com/dmitry-ai/harness/issues/1463
class ReviewContextEnricher:
	COMPACT_EXCERPT_CHARS = 2048
	MAX_COMPANION_TESTS = 4
	MAX_EXCERPT_CHARS = 4096
	MAX_EXEMPLAR_ARCHETYPES = 3
	MAX_EXEMPLARS_PER_ARCH = 2
	# 2026-12-31
	# "Attach direct Xref callers and callees context in ReviewContextEnricher":
	# https://github.com/dmitry-ai/harness/issues/1588
	MAX_XREF_REFS = 25
	__NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
	__SKIP_DIRS = CodeClassifier.SKIP_SCAN_DIRS | frozenset({'.agents'})
	# 2026-12-31
	# "Add test-file Tier-0 checks and exemplar enrichment to arch-prepare":
	# https://github.com/dmitry-ai/harness/issues/1463
	# @used-by :meth:`ReviewContextEnricher.check_modified_tests()`
	@classmethod
	def __baseline_texts(cls, repo_p: Path, test_rels: Sequence[str], base_ref: str | None=None) -> dict[str, str | None] | None:
		r: dict[str, str | None] | None = None
		if test_rels and (repo_p / '.git').exists():
			eff_ref = base_ref if base_ref else cls.__diff_base_ref(repo_p)
			blobs = GitBatchBlobReader.read_batch_text(repo_p, [f'{eff_ref}:{rel}' for rel in test_rels])
			r = {rel: blobs.get(f'{eff_ref}:{rel}') for rel in test_rels}
		return r
	# 2026-12-31
	# "Add test-file Tier-0 checks and exemplar enrichment to arch-prepare":
	# https://github.com/dmitry-ai/harness/issues/1463
	# @used-by :meth:`ReviewContextEnricher.__collect_author_exemplars()`
	# @used-by :meth:`ReviewContextEnricher.project_compact_extras()`
	@staticmethod
	def __clamp_excerpt(item: Mapping[str, Any], limit: int) -> dict[str, Any]:
		out = dict(item)
		if isinstance(txt := out.get('content'), str) and limit < len(txt):
			out['content'] = txt[:limit]
			out['truncated'] = True
		return out
	# 2026-12-31
	# "Add test-file Tier-0 checks and exemplar enrichment to arch-prepare":
	# https://github.com/dmitry-ai/harness/issues/1463
	# @used-by :meth:`ReviewContextEnricher.collect_extras()`
	@classmethod
	def __collect_author_exemplars(cls, repo_p: Path, target_rels: Sequence[str], root: Path | None=None) -> list[dict[str, Any]]:
		out: list[dict[str, Any]] = []
		cat = cls.__load_exemplar_catalog()
		if None is not cat and target_rels:
			owned = next((pkg for rel in target_rels if None is not (pkg := cat.locate_owned_module(repo_p / rel, repo_p))), None)
			first_t = repo_p / target_rels[0]
			core_root = cat.resolve_git_core_root(first_t) if None is not owned else None
			if None is not core_root:
				cdir = cls.__exemplar_cache_dir(cat, first_t, root)
				for arch, dom in cls.__target_archetypes(cat, target_rels):
					res = cat.exemplars_for(arch, core_root, domain=dom, cache_dir=cdir)
					items = [cls.__clamp_excerpt({'content': e['content'], 'path': e['path'], 'truncated': False}, cls.MAX_EXCERPT_CHARS) for e in (res.get('exemplars') or ())[:cls.MAX_EXEMPLARS_PER_ARCH] if isinstance(e, Mapping) and e.get('content')]
					if items:
						out.append({'archetype': arch, 'author_gold_tag': str(res.get('author_gold_tag') or ''), 'exemplars': items})
		return out
	# 2026-12-31
	# "Add test-file Tier-0 checks and exemplar enrichment to arch-prepare":
	# https://github.com/dmitry-ai/harness/issues/1463
	# @used-by :meth:`ReviewContextEnricher.collect_extras()`
	@classmethod
	def __collect_companion_tests(cls, repo_p: Path, target_rels: Sequence[str], dirty_tests: Sequence[str] | None=None) -> list[dict[str, Any]]:
		rels = cls.__companion_test_candidates(repo_p, target_rels, dirty_tests)[:cls.MAX_COMPANION_TESTS]
		return [ex for rel in rels if None is not (ex := cls.__read_excerpt(repo_p, rel))]
	# 2026-12-31
	# "Attach direct Xref callers and callees context in ReviewContextEnricher":
	# https://github.com/dmitry-ai/harness/issues/1588
	# @used-by :meth:`ReviewContextEnricher.collect_extras()`
	@classmethod
	def __collect_xref_context(cls, repo_p: Path, target_rels: Sequence[str]) -> list[dict[str, Any]]:
		return [it for rel in target_rels if None is not (it := cls.__extract_file_xref(repo_p, rel))]
	# 2026-12-31
	# "Add test-file Tier-0 checks and exemplar enrichment to arch-prepare":
	# https://github.com/dmitry-ai/harness/issues/1463
	# @used-by :meth:`ReviewContextEnricher.__collect_companion_tests()`
	@classmethod
	def __companion_test_candidates(cls, repo_p: Path, target_rels: Sequence[str], dirty_tests: Sequence[str] | None=None) -> list[str]:
		out = list(dirty_tests) if None is not dirty_tests else list(cls.dirty_test_files(repo_p))
		for rel in target_rels:
			norm = str(rel).strip().replace('\\', '/').lstrip('./')
			if norm.endswith('.php') and '/' in norm:
				mod, rest = norm.split('/', 1)
				cand = f'{mod}/Test/{rest}'
				if cand not in out and cls.__is_test_candidate(repo_p, cand):
					out.append(cand)
		return out
	# 2026-12-31
	# "Add test-file Tier-0 checks and exemplar enrichment to arch-prepare":
	# https://github.com/dmitry-ai/harness/issues/1463
	# @used-by :meth:`ReviewContextEnricher.__baseline_texts()`
	@classmethod
	def __diff_base_ref(cls, repo_p: Path) -> str:
		if cls.__has_diverged_main(repo_p):
			mb = cls.__git_lines(repo_p, 'merge-base', 'main', 'HEAD')
			r = mb[0].strip() if mb and mb[0].strip() else 'main'
		else:
			r = 'HEAD'
		return r
	# 2026-12-31
	# "Add test-file Tier-0 checks and exemplar enrichment to arch-prepare":
	# https://github.com/dmitry-ai/harness/issues/1463
	# @used-by :meth:`ReviewContextEnricher.__collect_author_exemplars()`
	@staticmethod
	def __exemplar_cache_dir(cat: Any, target: Path, root: Path | None) -> Path | None:
		roots = cat.candidate_receipt_roots(target, project_root=root)
		return (roots[0] / 'magento-exemplar-cache') if roots else None
	# 2026-12-31
	# "Attach direct Xref callers and callees context in ReviewContextEnricher":
	# https://github.com/dmitry-ai/harness/issues/1588
	# @used-by :meth:`ReviewContextEnricher.__collect_xref_context()`
	@classmethod
	def __extract_file_xref(cls, repo_p: Path, rel: str) -> dict[str, Any] | None:
		norm = str(rel).strip().replace('\\', '/').lstrip('./')
		fp = repo_p / norm if norm.endswith('.py') else None
		r: dict[str, Any] | None = None
		if None is not fp and fp.is_file():
			try:
				lines = fp.read_text(encoding='utf-8', errors='replace').splitlines()
			except OSError:
				lines = []
			callers = sorted({s[10:].strip() for ln in lines if (s := ln.strip()).startswith('# @used-by') and s[10:].strip()})
			callees = sorted({s[7:].strip() for ln in lines if (s := ln.strip()).startswith('# @uses') and s[7:].strip()})
			if callers or callees:
				lim = cls.MAX_XREF_REFS
				r = {'callees': callees[:lim], 'callers': callers[:lim], 'path': norm, 'truncated': lim < len(callers) or lim < len(callees)}
		return r
	# 2026-12-31
	# "Add test-file Tier-0 checks and exemplar enrichment to arch-prepare":
	# https://github.com/dmitry-ai/harness/issues/1463
	# @used-by :meth:`ReviewContextEnricher.__diff_base_ref()`
	# @used-by :meth:`ReviewContextEnricher.dirty_test_files()`
	@classmethod
	def __git_lines(cls, repo_p: Path, *args: str) -> list[str]:
		git_bin = SystemGitResolver.resolve() or 'git'
		cp = subprocess.run([git_bin, '--no-optional-locks', '-C', str(repo_p), *args], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', errors='replace', env={**os.environ, 'GIT_OPTIONAL_LOCKS': '0'}, check=False, timeout=30, creationflags=cls.__NO_WINDOW)
		return cp.stdout.splitlines() if 0 == cp.returncode else []
	# 2026-12-31
	# "Add test-file Tier-0 checks and exemplar enrichment to arch-prepare":
	# https://github.com/dmitry-ai/harness/issues/1463
	# @used-by :meth:`ReviewContextEnricher.__diff_base_ref()`
	# @used-by :meth:`ReviewContextEnricher.dirty_test_files()`
	@classmethod
	def __has_diverged_main(cls, repo_p: Path) -> bool:
		gdir = ImmutableGitReadCache.resolve_git_dir(repo_p)
		if None is not gdir and (gdir / 'HEAD').is_file():
			h, m = (ImmutableGitReadCache.read_head_oid(repo_p), ImmutableGitReadCache.read_ref_oid(gdir, ImmutableGitReadCache.resolve_common_dir(gdir), 'refs/heads/main'))
		else:
			h, m = ('', '')
		return bool(m) and h != m
	# 2026-12-31
	# "Add test-file Tier-0 checks and exemplar enrichment to arch-prepare":
	# https://github.com/dmitry-ai/harness/issues/1463
	# @used-by :meth:`ReviewContextEnricher.__companion_test_candidates()`
	# @used-by :meth:`ReviewContextEnricher.dirty_test_files()`
	@classmethod
	def __is_test_candidate(cls, repo_p: Path, norm: str) -> bool:
		in_skip = any((part.lower() in cls.__SKIP_DIRS for part in Path(norm).parts))
		return bool(norm) and (not in_skip) and (repo_p / norm).is_file() and CodeClassifier.is_test_file(norm)
	# 2026-12-31
	# "Add test-file Tier-0 checks and exemplar enrichment to arch-prepare":
	# https://github.com/dmitry-ai/harness/issues/1463
	# @used-by :meth:`ReviewContextEnricher.__collect_author_exemplars()`
	@staticmethod
	def __load_exemplar_catalog() -> Any:
		r: Any = None
		with suppress(KeyError, ImportError, OSError):
			r = AppRegistry.load_symbol('magento', 'author_exemplar_catalog')
		return r
	# 2026-12-31
	# "Add test-file Tier-0 checks and exemplar enrichment to arch-prepare":
	# https://github.com/dmitry-ai/harness/issues/1463
	# @used-by :meth:`ReviewContextEnricher.__collect_companion_tests()`
	@classmethod
	def __read_excerpt(cls, repo_p: Path, rel: str) -> dict[str, Any] | None:
		fp = repo_p / rel
		r: dict[str, Any] | None = None
		if fp.is_file():
			with suppress(OSError):
				txt = fp.read_text(encoding='utf-8', errors='replace')
				r = {'content': txt[:cls.MAX_EXCERPT_CHARS], 'path': rel, 'truncated': cls.MAX_EXCERPT_CHARS < len(txt)}
		return r
	# 2026-12-31
	# "Add test-file Tier-0 checks and exemplar enrichment to arch-prepare":
	# https://github.com/dmitry-ai/harness/issues/1463
	# @used-by :meth:`ReviewContextEnricher.__collect_author_exemplars()`
	@classmethod
	def __target_archetypes(cls, cat: Any, target_rels: Sequence[str]) -> list[tuple[str, str]]:
		picked: dict[str, str] = {}
		for rel in target_rels:
			norm = str(rel).strip().replace('\\', '/').lstrip('./')
			arch = cat.classify_archetype(norm)
			if None is not arch and arch not in picked:
				parts = [p for p in norm.split('/') if p]
				picked[arch] = parts[0] if 1 < len(parts) else ''
				if cls.MAX_EXEMPLAR_ARCHETYPES <= len(picked):
					break
		return list(picked.items())
	# 2026-12-31
	# "Add test-file Tier-0 checks and exemplar enrichment to arch-prepare":
	# https://github.com/dmitry-ai/harness/issues/1463
	# @used-by :meth:`ReviewContextEnricher.evaluate_and_collect()`
	# @used-by tests/201–220/204.py::T204::t2
	# @used-by tests/201–220/204.py::T204::t5
	# @used-by tests/201–220/204.py::T204::t7
	@classmethod
	def check_modified_tests(cls, kind: str, repo: Path | None, root: Path | None=None, opts: Mapping[str, Any] | None=None) -> list[str]:
		r: list[str] = []
		if 'code_diff' == kind and None is not repo:
			o = opts or {}
			repo_p = Path(repo).resolve()
			dt = o.get('dirty_tests')
			test_rels = list(dt) if None is not dt else cls.dirty_test_files(repo_p)
			if test_rels:
				pol = PreflightSourceGuards.resolve_policy(repo_p, root)
				if not pol.is_unrestricted():
					from Df.Harness.Gate.StagedGates import StagedGates
					baselines = cls.__baseline_texts(repo_p, test_rels, base_ref=o.get('base_ref'))
					r = [f'TEST_STATIC_ASPECT_VIOLATION: {e}' for e in StagedGates(repo_p, test_rels, use_index=False, policy=pol).verify_per_file(policy=pol, baseline_texts=baselines)]
		return r
	# 2026-12-31
	# "Add test-file Tier-0 checks and exemplar enrichment to arch-prepare":
	# https://github.com/dmitry-ai/harness/issues/1463
	# @used-by :meth:`ReviewContextEnricher.evaluate_and_collect()`
	# @used-by tests/201–220/204.py::T204::t3
	# @used-by tests/201–220/204.py::T204::t5
	# @used-by tests/201–220/207.py::T207::t4
	# @used-by tests/201–220/207.py::T207::t8
	@classmethod
	def collect_extras(cls, kind: str, repo: Path | None, target_rels: Sequence[str], opts: Mapping[str, Any] | None=None) -> dict[str, Any]:
		out: dict[str, Any] = {}
		if 'code_diff' == kind and None is not repo:
			o = opts or {}
			repo_p = Path(repo).resolve()
			if (tests := cls.__collect_companion_tests(repo_p, target_rels, o.get('dirty_tests'))):
				out['companion_tests'] = tests
			if (exemplars := cls.__collect_author_exemplars(repo_p, target_rels, o.get('root'))):
				out['author_exemplars'] = exemplars
			# 2026-12-31
			# "Enforce MutationSurfaceAuditor atomicity_checks in arch-auditor":
			# https://github.com/dmitry-ai/harness/issues/1483
			if (surface := MutationSurfaceAuditor.extract(repo_p, target_rels)):
				out['mutation_and_resource_surface'] = surface
			# 2026-12-31
			# "Attach direct Xref callers and callees context in ReviewContextEnricher":
			# https://github.com/dmitry-ai/harness/issues/1588
			if (xref := cls.__collect_xref_context(repo_p, target_rels)):
				out['xref_context'] = xref
		return out
	# 2026-12-31
	# "Add test-file Tier-0 checks and exemplar enrichment to arch-prepare":
	# https://github.com/dmitry-ai/harness/issues/1463
	# @used-by :meth:`ReviewContextEnricher.__companion_test_candidates()`
	# @used-by :meth:`ReviewContextEnricher.check_modified_tests()`
	# @used-by :meth:`ReviewContextEnricher.evaluate_and_collect()`
	# @used-by tests/201–220/204.py::T204::t6
	@classmethod
	def dirty_test_files(cls, repo_p: Path, raw_candidates: Sequence[str] | None=None) -> list[str]:
		if None is not raw_candidates:
			r = sorted({norm for item in raw_candidates if cls.__is_test_candidate(repo_p, norm := item.strip().replace('\\', '/').lstrip('./'))})
		elif (repo_p / '.git').exists():
			diff_h = cls.__git_lines(repo_p, 'diff', '--name-only', 'HEAD')
			raw = diff_h if diff_h else cls.__git_lines(repo_p, 'diff', '--cached', '--name-only')
			raw.extend(cls.__git_lines(repo_p, 'ls-files', '--others', '--exclude-standard'))
			if cls.__has_diverged_main(repo_p):
				raw.extend(cls.__git_lines(repo_p, 'diff', '--name-only', 'main...HEAD'))
			r = sorted({norm for item in raw if cls.__is_test_candidate(repo_p, norm := item.strip().replace('\\', '/').lstrip('./'))})
		else:
			r = []
		return r
	# 2026-12-31
	# "Add test-file Tier-0 checks and exemplar enrichment to arch-prepare":
	# https://github.com/dmitry-ai/harness/issues/1463
	# @used-by :meth:`Df.Harness.Arch.PrePrepareStaticGate.PrePrepareStaticGate.prepare_artifacts()`
	# @used-by tests/201–220/204.py::T204::t8
	# @used-by tests/201–220/204.py::T204::t9
	@classmethod
	def evaluate_and_collect(cls, kind: str, repo: Path | None, target_rels: Sequence[str], opts: Path | Mapping[str, Any] | None=None) -> tuple[list[str], dict[str, Any]]:
		if 'code_diff' != kind or None is repo:
			r: tuple[list[str], dict[str, Any]] = ([], {})
		else:
			root = opts.get('root') if isinstance(opts, Mapping) else opts
			git_ctx = opts.get('git_ctx') if isinstance(opts, Mapping) else None
			repo_p = Path(repo).resolve()
			dirty = cls.dirty_test_files(repo_p, git_ctx[0]) if None is not git_ctx else cls.dirty_test_files(repo_p)
			base_ref = git_ctx[1] if None is not git_ctx else None
			errs = cls.check_modified_tests(kind, repo, root, {'base_ref': base_ref, 'dirty_tests': dirty})
			extras = {} if errs else cls.collect_extras(kind, repo, target_rels, {'dirty_tests': dirty, 'root': root})
			r = (errs, extras)
		return r
	# 2026-12-31
	# "Add test-file Tier-0 checks and exemplar enrichment to arch-prepare":
	# https://github.com/dmitry-ai/harness/issues/1463
	# @used-by :meth:`Df.Harness.Arch.PrePrepareStaticGate.PrePrepareStaticGate.artifact_extras()`
	@staticmethod
	def merge_artifact_extras(out: dict[str, Any], art: Mapping[str, Any]) -> dict[str, Any]:
		# 2026-12-31
		# "Enforce MutationSurfaceAuditor atomicity_checks in arch-auditor":
		# https://github.com/dmitry-ai/harness/issues/1483
		# 2026-12-31
		# "Attach direct Xref callers and callees context in ReviewContextEnricher":
		# https://github.com/dmitry-ai/harness/issues/1588
		for key in ('author_exemplars', 'companion_tests', 'mutation_and_resource_surface', 'xref_context'):
			if isinstance(val := art.get(key), list) and val:
				out[key] = list(val)
		return out
	# 2026-12-31
	# "Add test-file Tier-0 checks and exemplar enrichment to arch-prepare":
	# https://github.com/dmitry-ai/harness/issues/1463
	# @used-by :meth:`Df.Harness.Arch.ReviewInputProjector.ReviewInputProjector.project()`
	@classmethod
	def project_compact_extras(cls, out: dict[str, Any]) -> dict[str, Any]:
		if isinstance(ct := out.get('companion_tests'), list):
			out['companion_tests'] = [cls.__clamp_excerpt(it, cls.COMPACT_EXCERPT_CHARS) for it in ct if isinstance(it, Mapping)]
		if isinstance(ae := out.get('author_exemplars'), list):
			out['author_exemplars'] = [{**grp, 'exemplars': [cls.__clamp_excerpt(ex, cls.COMPACT_EXCERPT_CHARS) for ex in (grp.get('exemplars') or ()) if isinstance(ex, Mapping)]} for grp in ae if isinstance(grp, Mapping)]
		return out
	# 2026-12-31
	# "Add test-file Tier-0 checks and exemplar enrichment to arch-prepare":
	# https://github.com/dmitry-ai/harness/issues/1463
	# @used-by :meth:`Df.Harness.Arch.PrePrepareStaticGate.PrePrepareStaticGate.prepare_artifacts()`
	@staticmethod
	def unpack_pre_result(pre_res: Any) -> tuple[dict[str, str | None] | None, tuple[list[str], str] | None]:
		return pre_res if isinstance(pre_res, tuple) and 2 == len(pre_res) else (pre_res, None)
