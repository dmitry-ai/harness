# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any
from Df.Apps.Magento.Common.MagentoWorkspaceRouter import MagentoWorkspaceRouter
from Df.Apps.Magento.Common.PhpLexer import PhpLexer
from Df.Harness.lib.storage import dfh_replace_bytes
import hashlib
import json
import os
import re
import tempfile
# 2026-12-30
# "Replace hardcoded MagentoCoreReuseCheck with self-indexing CoreHelperCatalog":
# https://github.com/dmitry-ai/harness/issues/1437
class CoreHelperCatalog:
	DEFAULT_M_LATEST = MagentoWorkspaceRouter.DEFAULT_M_LATEST
	SCHEMA_VERSION = 2
	__DOC_SEE_RE = re.compile(r'@see\s+\\?([a-z_][a-z0-9_]*)\s*\(\)', re.IGNORECASE)
	__MAX_MEM_CACHE = 4
	__MEM_CACHE: dict[str, dict[str, Any]] = {}
	__STDLIB_PRIMITIVES = frozenset({'array_filter', 'array_key_exists', 'array_map', 'array_unique', 'asort', 'end', 'explode', 'file_get_contents', 'implode', 'json_decode', 'json_encode', 'ksort', 'reset', 'sort', 'str_ends_with', 'str_replace', 'str_starts_with', 'strcasecmp', 'stripos', 'strpos', 'uasort', 'usort'})
	# 2026-12-30
	# "Replace hardcoded MagentoCoreReuseCheck with self-indexing CoreHelperCatalog":
	# https://github.com/dmitry-ai/harness/issues/1437
	# @used-by :meth:`CoreHelperCatalog.__build_catalog()`
	# @used-by :meth:`CoreHelperCatalog.__resolve_method_facades()`
	@staticmethod
	def __add_idx(target: dict[str, list[str]], key: str, fn_name: str) -> None:
		if fn_name not in (b := target.setdefault(key, [])):
			b.append(fn_name)
	# 2026-12-30
	# "Replace hardcoded MagentoCoreReuseCheck with self-indexing CoreHelperCatalog":
	# https://github.com/dmitry-ai/harness/issues/1437
	# @used-by :meth:`CoreHelperCatalog.load()`
	@classmethod
	def __build_catalog(cls, core_root: Path, lib_files: Sequence[tuple[str, Path]], tree_sha: str) -> dict[str, Any]:
		fns, stdlib, services, raw_m = ({}, {}, {}, [])
		for rel, fp in lib_files:
			for rec, mcalls in cls.__index_file(rel, fp.read_text(encoding='utf-8', errors='replace')):
				fns[rec['name']] = rec
				for p in rec['wraps_stdlib']:
					cls.__add_idx(stdlib, p, rec['name'])
				for svc in rec['wraps_service']:
					cls.__add_idx(services, svc, rec['name'])
				raw_m.extend(((rec['name'], callee, meth) for callee, meth in mcalls))
		methods = cls.__resolve_method_facades(fns, raw_m)
		rank = lambda k, items: sorted(items, key=lambda n: cls.__rank_helper(k, n))
		return {'core_root': core_root.as_posix(), 'file_count': len(lib_files), 'from_cache': False, 'functions': fns, 'method_facades': {k: rank(k, v) for k, v in sorted(methods.items())}, 'schema_version': cls.SCHEMA_VERSION, 'service_facades': {k: rank(k, v) for k, v in sorted(services.items())}, 'stdlib_wrappers': {k: rank(k, v) for k, v in sorted(stdlib.items())}, 'tree_sha': tree_sha}
	# 2026-12-30
	# "Replace hardcoded MagentoCoreReuseCheck with self-indexing CoreHelperCatalog":
	# https://github.com/dmitry-ai/harness/issues/1437
	# @used-by :meth:`CoreHelperCatalog.__extract_body_facts()`
	@staticmethod
	def __collect_idiom_tags(name: str, dom: str, calls: set[str], body: Sequence[tuple[str, str]]) -> set[str]:
		nl, strs = (name.lower(), {v.strip('\'"').lower() for k, v in body if 'STR' == k})
		return {tag for tag, ok in (('array_unique', 'array_flip' in calls and 'array_keys' in calls and ('unique' in nl or 'unique' in dom)), ('strcasecmp', 'strcmp' in calls and 'mb_strtolower' in calls and nl.endswith('_ci')), ('stripos', 'df_contains' in calls and 'mb_strtoupper' in calls and nl.endswith('_ci')), ('csv_explode', 'explode' in calls and (bool(calls & {'df_trim', 'trim'}) or 'trim' in strs) and ('csv' in nl or 'csv' in dom)), ('intval_map', 'array_map' in calls and 'intval' in strs), ('array_key_exists', 'dfa' == nl or ('array_key_exists' in calls and 'select' in dom))) if ok}
	# 2026-12-30
	# "Replace hardcoded MagentoCoreReuseCheck with self-indexing CoreHelperCatalog":
	# https://github.com/dmitry-ai/harness/issues/1437
	# @used-by :meth:`CoreHelperCatalog.__parse_func()`
	@classmethod
	def __extract_body_facts(cls, meta: tuple[str, str, str], body: Sequence[tuple[str, str]], aliases: Mapping[str, str]) -> tuple[list[str], list[str], list[tuple[str, str]]]:
		name, dom, doc = meta
		nl, is_core = (name.lower(), dom.startswith('core/'))
		stdlib = {m.group(1).lower() for m in cls.__DOC_SEE_RE.finditer(doc) if is_core and m.group(1).lower() in cls.__STDLIB_PRIMITIVES} | {nl[len(pfx):] for pfx in ('df_', 'dfa_', 'dfp_') if is_core and nl.startswith(pfx) and nl[len(pfx):] in cls.__STDLIB_PRIMITIVES}
		calls = {body[i][1].lower() for i, (k, _) in enumerate(body) if 'ID' == k and i + 1 < len(body) and '(' == body[i + 1][1]}
		services, mcalls, short = (set(), [], 220 >= sum((1 for k, _ in body if 'DOC' != k)))
		for i, (k, _) in enumerate(body):
			if 'ID' == k and i + 1 < len(body) and '(' == body[i + 1][1]:
				cls.__record_call_fact(body, i, (aliases, short, calls, is_core), (stdlib, services, mcalls))
		return (sorted(stdlib | cls.__collect_idiom_tags(name, dom, calls, body)), sorted(services), mcalls)
	# 2026-12-30
	# "Replace hardcoded MagentoCoreReuseCheck with self-indexing CoreHelperCatalog":
	# https://github.com/dmitry-ai/harness/issues/1437
	# @used-by :meth:`CoreHelperCatalog.__build_catalog()`
	@classmethod
	def __index_file(cls, rel: str, raw: str) -> list[tuple[dict[str, Any], list[tuple[str, str]]]]:
		toks, _ = PhpLexer.tokenize(raw)
		aliases, out, i, depth, last_doc = (cls.parse_use_aliases(toks), [], 0, 0, '')
		while i < len(toks):
			k, v = toks[i]
			if 'DOC' == k:
				last_doc, i = (v, i + 1)
			elif v in ('{', '}'):
				depth, i = (depth + 1 if '{' == v else max(0, depth - 1), i + 1)
			elif 0 == depth and 'ID' == k and 'function' == v.lower():
				item, i = cls.__parse_func(rel, toks, i + 1, (aliases, last_doc))
				last_doc = ''
				if None is not item:
					out.append(item)
			else:
				last_doc, i = ('' if ';' == v else last_doc, i + 1)
		return out
	# 2026-12-30
	# "Replace hardcoded MagentoCoreReuseCheck with self-indexing CoreHelperCatalog":
	# https://github.com/dmitry-ai/harness/issues/1437
	# @used-by :meth:`CoreHelperCatalog.load()`
	@classmethod
	def __iter_lib_files(cls, core_root: Path) -> tuple[list[tuple[str, Path]], str]:
		entries: list[tuple[str, Path, int, int]] = []
		rpos = core_root.as_posix().rstrip('/') + '/'
		if core_root.is_dir():
			with os.scandir(core_root) as it:
				for child in it:
					if child.is_dir(follow_symlinks=False) and os.path.isdir(lib_d := os.path.join(child.path, 'lib')):
						cls.__scan_php_tree(lib_d, rpos, entries)
		entries.sort(key=lambda it: it[0].lower())
		return ([(rel, fp) for rel, fp, _, _ in entries], hashlib.sha256(''.join((f'{rel}\0{sz}\0{mt}\0' for rel, _, sz, mt in entries)).encode('utf-8')).hexdigest())
	# 2026-12-30
	# "Replace hardcoded MagentoCoreReuseCheck with self-indexing CoreHelperCatalog":
	# https://github.com/dmitry-ai/harness/issues/1437
	# @used-by :meth:`CoreHelperCatalog.__index_file()`
	@classmethod
	def __parse_func(cls, rel: str, toks: Sequence[tuple[str, str]], i: int, meta: tuple[Mapping[str, str], str]) -> tuple[tuple[dict[str, Any], list[tuple[str, str]]] | None, int]:
		aliases, doc = meta
		i += int(i < len(toks) and '&' == toks[i][1])
		name = toks[i][1] if i < len(toks) and 'ID' == toks[i][0] else ''
		if (not name) or i + 1 >= len(toks) or '(' != toks[i + 1][1]:
			r: tuple[tuple[dict[str, Any], list[tuple[str, str]]] | None, int] = (None, i + 1)
		else:
			b_idx = PhpLexer.skip_balanced(toks, i + 2, '(', ')')
			while b_idx < len(toks) and toks[b_idx][1] not in ('{', ';'):
				b_idx += 1
			is_blk = b_idx < len(toks) and '{' == toks[b_idx][1]
			b_end = PhpLexer.skip_balanced(toks, b_idx + 1, '{', '}') if is_blk else min(len(toks), b_idx + 1)
			if is_blk and name.lower().startswith('df'):
				dom = cls.domain_for_rel(rel)
				stdlib, svcs, mcalls = cls.__extract_body_facts((name, dom, doc), toks[b_idx + 1:min(len(toks), b_end - 1)], aliases)
				sig = name + ' '.join((v for _, v in toks[i + 1:b_idx])).replace(' ( ', '(').replace(' )', ')').replace(' , ', ', ')
				r = (({'domain': dom, 'file': rel, 'name': name, 'signature': sig, 'wraps_method': [], 'wraps_service': svcs, 'wraps_stdlib': stdlib}, mcalls), b_end)
			else:
				r = (None, b_end)
		return r
	# 2026-12-30
	# "Replace hardcoded MagentoCoreReuseCheck with self-indexing CoreHelperCatalog":
	# https://github.com/dmitry-ai/harness/issues/1437
	# @used-by :meth:`CoreHelperCatalog.__parse_use_stmt()`
	@staticmethod
	def __parse_use_item(parts: Sequence[str], prefix: str, aliases: dict[str, str]) -> None:
		if parts and parts[0].lower() not in ('const', 'function'):
			ai = next((k for k, p in enumerate(parts) if 'as' == p.lower()), -1)
			fq = (prefix + ''.join(parts[:ai] if 0 <= ai else parts)).lstrip('\\')
			if fq and (al := (''.join(parts[ai + 1:]) if 0 <= ai else fq.rsplit('\\', 1)[-1])):
				aliases[al] = fq
	# 2026-12-30
	# "Replace hardcoded MagentoCoreReuseCheck with self-indexing CoreHelperCatalog":
	# https://github.com/dmitry-ai/harness/issues/1437
	# @used-by :meth:`CoreHelperCatalog.parse_use_aliases()`
	@classmethod
	def __parse_use_stmt(cls, toks: Sequence[tuple[str, str]], start: int, aliases: dict[str, str]) -> int:
		j, buf, prefix, skip = (start, [], '', start < len(toks) and toks[start][1].lower() in ('const', 'function'))
		while j < len(toks) and ';' != toks[j][1]:
			v = toks[j][1]
			if '{' == v:
				prefix, buf = (''.join(buf), [])
			elif v in (',', '}'):
				if not skip:
					cls.__parse_use_item(buf, prefix, aliases)
				buf, prefix = ([], '' if '}' == v else prefix)
			else:
				buf.append(v)
			j += 1
		if (not skip) and buf:
			cls.__parse_use_item(buf, prefix, aliases)
		return j
	# 2026-12-30
	# "Replace hardcoded MagentoCoreReuseCheck with self-indexing CoreHelperCatalog":
	# https://github.com/dmitry-ai/harness/issues/1437
	# @used-by :meth:`CoreHelperCatalog.__build_catalog()`
	@staticmethod
	def __rank_helper(key: str, name: str) -> tuple[int, int, str]:
		nl, kl = (name.lower(), key.lower())
		mid = kl in nl or ('array_unique' == kl and 'unique' in nl) or ('csv_explode' == kl and 'csv' in nl) or ('intval_map' == kl and 'int' in nl)
		return (0 if nl in (f'df_{kl}', f'dfa_{kl}') else (1 if mid else 2), len(name), name)
	# 2026-12-30
	# "Replace hardcoded MagentoCoreReuseCheck with self-indexing CoreHelperCatalog":
	# https://github.com/dmitry-ai/harness/issues/1437
	# @used-by :meth:`CoreHelperCatalog.load()`
	@classmethod
	def __read_disk_cache(cls, cpath: Path | None, tree_sha: str) -> dict[str, Any] | None:
		try:
			doc = json.loads(cpath.read_text(encoding='utf-8')) if None is not cpath and cpath.is_file() else None
		except (OSError, ValueError):
			doc = None
		return {**doc, 'from_cache': True} if isinstance(doc, dict) and cls.SCHEMA_VERSION == doc.get('schema_version') and tree_sha == doc.get('tree_sha') else None
	# 2026-12-30
	# "Replace hardcoded MagentoCoreReuseCheck with self-indexing CoreHelperCatalog":
	# https://github.com/dmitry-ai/harness/issues/1437
	# @used-by :meth:`CoreHelperCatalog.__record_call_fact()`
	@classmethod
	def __receiver_callee(cls, body: Sequence[tuple[str, str]], close_idx: int, aliases: Mapping[str, str]) -> str | None:
		depth, j = (0, close_idx)
		while 0 <= j and 0 != (depth := depth + (1 if ')' == body[j][1] else (-1 if '(' == body[j][1] else 0))):
			j -= 1
		cname = body[j - 1][1] if 0 < j and 'ID' == body[j - 1][0] else ''
		return cls.extract_class_arg(body, j + 1, aliases) if 'df_o' == cname.lower() else (cname if cname.lower().startswith('df') else None)
	# 2026-12-30
	# "Replace hardcoded MagentoCoreReuseCheck with self-indexing CoreHelperCatalog":
	# https://github.com/dmitry-ai/harness/issues/1437
	# @used-by :meth:`CoreHelperCatalog.__extract_body_facts()`
	@classmethod
	def __record_call_fact(cls, body: Sequence[tuple[str, str]], i: int, ctx: tuple[Mapping[str, str], bool, set[str], bool], acc: tuple[set[str], set[str], list[tuple[str, str]]]) -> None:
		aliases, short, calls, is_core = ctx
		stdlib, services, mcalls = acc
		low, prev = (body[i][1].lower(), body[i - 1][1] if 0 < i else '')
		if '->' == prev and short and 2 <= i and ')' == body[i - 2][1]:
			if None is not (callee := cls.__receiver_callee(body, i - 2, aliases)):
				mcalls.append((callee, body[i][1]))
		elif prev not in ('::', '->'):
			if is_core and short and low in cls.__STDLIB_PRIMITIVES and (not ('array_unique' == low and (calls & {'array_diff', 'array_diff_assoc', 'array_diff_key'}))):
				stdlib.add(low)
			elif 'df_o' == low and None is not (svc := cls.extract_class_arg(body, i + 2, aliases)):
				services.add(svc)
	# 2026-12-30
	# "Replace hardcoded MagentoCoreReuseCheck with self-indexing CoreHelperCatalog":
	# https://github.com/dmitry-ai/harness/issues/1437
	# @used-by :meth:`CoreHelperCatalog.__build_catalog()`
	@classmethod
	def __resolve_method_facades(cls, fns: Mapping[str, dict[str, Any]], raw_m: Sequence[tuple[str, str, str]]) -> dict[str, list[str]]:
		methods: dict[str, list[str]] = {}
		for name, callee, meth in raw_m:
			for svc in ((callee,) if '\\' in callee else (fns.get(callee) or {}).get('wraps_service', ())):
				key = f'{svc}::{meth}'
				cls.__add_idx(methods, key, name)
				if key not in fns[name]['wraps_method']:
					fns[name]['wraps_method'].append(key)
		return methods
	# 2026-12-30
	# "Replace hardcoded MagentoCoreReuseCheck with self-indexing CoreHelperCatalog":
	# https://github.com/dmitry-ai/harness/issues/1437
	# @used-by :meth:`CoreHelperCatalog.__iter_lib_files()`
	@classmethod
	def __scan_php_tree(cls, cur_dir: str, pfx: str, out: list[tuple[str, Path, int, int]]) -> None:
		with os.scandir(cur_dir) as it:
			for ent in it:
				if ent.is_dir(follow_symlinks=False):
					cls.__scan_php_tree(ent.path, pfx, out)
				elif ent.is_file(follow_symlinks=False) and ent.name.lower().endswith('.php'):
					st, pos = (ent.stat(follow_symlinks=False), ent.path.replace('\\', '/'))
					out.append((pos[len(pfx):] if pos.lower().startswith(pfx.lower()) else ent.name, Path(ent.path), st.st_size, st.st_mtime_ns))
	# 2027-01-01
	# "Prevent CoreHelperCatalog.resolve_core_root from escaping tempfile.gettempdir()":
	# https://github.com/dmitry-ai/harness/issues/1616
	# @used-by :meth:`CoreHelperCatalog.resolve_core_root()`
	@staticmethod
	def __scoped_ancestors(target: Path | str | None) -> tuple[list[Path], bool]:
		r: tuple[list[Path], bool] = ([], False)
		if None is not target:
			tmp_root, tp = (Path(tempfile.gettempdir()).resolve(), Path(target).resolve())
			base = tp if tp.is_dir() else tp.parent
			in_tmp = base.is_relative_to(tmp_root)
			r = ([a for a in (base, *base.parents) if (not in_tmp) or (a != tmp_root and a.is_relative_to(tmp_root))], in_tmp)
		return r
	# 2026-12-30
	# "Replace hardcoded MagentoCoreReuseCheck with self-indexing CoreHelperCatalog":
	# https://github.com/dmitry-ai/harness/issues/1437
	# @used-by :meth:`CoreHelperCatalog.exec_cli()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.MagentoCoreReuseCheck.MagentoCoreReuseCheck.evaluate()`
	# @used-by :meth:`Df.Apps.Magento.Common.AuthorExemplarCatalog.AuthorExemplarCatalog.__extract_helpers()`
	@staticmethod
	def cache_dir_for(path: Path | str) -> Path | None:
		tmp_root, resolved = (Path(tempfile.gettempdir()).resolve(), Path(path).resolve())
		in_tmp = resolved.is_relative_to(tmp_root)
		return next((a / 'ꘖ/data/core-helper-catalog' for a in (resolved, *resolved.parents) if ((not in_tmp) or (a != tmp_root and a.is_relative_to(tmp_root))) and (a / 'ꘖ/data').is_dir()), None)
	# 2026-12-30
	# "Replace hardcoded MagentoCoreReuseCheck with self-indexing CoreHelperCatalog":
	# https://github.com/dmitry-ai/harness/issues/1437
	# @used-by tests/181–200/199.py::T199::t2
	@classmethod
	def clear_memory_cache(cls) -> None:
		cls.__MEM_CACHE.clear()
	# 2026-12-30
	# "Replace hardcoded MagentoCoreReuseCheck with self-indexing CoreHelperCatalog":
	# https://github.com/dmitry-ai/harness/issues/1437
	# @used-by :meth:`CoreHelperCatalog.__parse_func()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.MagentoCoreReuseCheck.MagentoCoreReuseCheck.__exempt_domains()`
	@staticmethod
	def domain_for_rel(rel: str) -> str:
		low = [p.lower() for p in rel.replace('\\', '/').split('/') if p]
		idx = low.index('lib') if 'lib' in low else -1
		return '/'.join((s for s in (low[idx - 1] if 0 < idx else '', *(p[:-4] if p.endswith('.php') else p for p in low[idx + 1:])) if s and '.' != s)) if 0 <= idx else (low[0] if low else '')
	# 2026-12-30
	# "Replace hardcoded MagentoCoreReuseCheck with self-indexing CoreHelperCatalog":
	# https://github.com/dmitry-ai/harness/issues/1437
	# @used-by :func:`Df.Harness.lib.cli_registry_handlers.dfh_exec_magento_core_search()`
	# @used-by tests/181–200/199.py::T199::t5
	@classmethod
	def exec_cli(cls, args: Any) -> dict[str, Any]:
		explicit, q = (getattr(args, 'core_root', None), str(getattr(args, 'query', '') or ''))
		croot = Path(explicit).resolve() if None is not explicit else cls.resolve_core_root(getattr(args, 'target', None), m_latest_root=getattr(args, 'm_latest', None))
		if None is croot or (not (croot / 'Core/lib').is_dir()):
			r: dict[str, Any] = {'core_root': '', 'errors': ['mage2pro/core root with Core/lib not found'], 'exit_code': 2, 'match_count': 0, 'matches': [], 'query': q, 'valid': False}
		else:
			cat = cls.load(croot, cache_dir=cls.cache_dir_for(croot))
			matches = cls.search(cat, q, limit=int(getattr(args, 'limit', 20) or 20))
			r = {'core_root': croot.as_posix(), 'errors': [], 'exit_code': 0, 'function_count': len(cat['functions']), 'match_count': len(matches), 'matches': matches, 'query': q, 'tree_sha': cat['tree_sha'], 'valid': True}
		return r
	# 2026-12-30
	# "Replace hardcoded MagentoCoreReuseCheck with self-indexing CoreHelperCatalog":
	# https://github.com/dmitry-ai/harness/issues/1437
	# @used-by :meth:`CoreHelperCatalog.__receiver_callee()`
	# @used-by :meth:`CoreHelperCatalog.__record_call_fact()`
	# @used-by :meth:`Df.Apps.Magento.Common.CoreHelperIdiomMatcher.CoreHelperIdiomMatcher.__collect_var_types()`
	# @used-by :meth:`Df.Apps.Magento.Common.CoreHelperIdiomMatcher.CoreHelperIdiomMatcher.__match_df_o()`
	# @used-by :meth:`Df.Apps.Magento.Common.CoreHelperIdiomMatcher.CoreHelperIdiomMatcher.__resolve_receiver_type()`
	@staticmethod
	def extract_class_arg(toks: Sequence[tuple[str, str]], start: int, aliases: Mapping[str, str]) -> str | None:
		parts, j = ([], start)
		while j < len(toks) and toks[j][0] in ('ID', 'NS'):
			parts.append(toks[j][1])
			j += 1
		raw = ''.join(parts).lstrip('\\') if parts and j + 1 < len(toks) and '::' == toks[j][1] and 'class' == toks[j + 1][1].lower() else ''
		head = raw.split('\\', 1)[0]
		return ((aliases[head] + raw[len(head):]) if head in aliases else raw) if raw else None
	# 2026-12-30
	# "Replace hardcoded MagentoCoreReuseCheck with self-indexing CoreHelperCatalog":
	# https://github.com/dmitry-ai/harness/issues/1437
	# @used-by :func:`Df.Harness.lib.cli_registry_handlers.dfh_format_magento_core_search()`
	# @used-by tests/181–200/199.py::T199::t5
	@staticmethod
	def format_text(res: Mapping[str, Any], _args: Any=None) -> str:
		return '\n'.join([f"magento-core-search query={res.get('query')!r} matches={res.get('match_count', 0)}/{res.get('function_count', 0)}", *(f"- {m['signature']} [{m['domain']}] ({m['file']})" for m in res.get('matches') or ()), *(f'- ERROR: {e}' for e in res.get('errors') or ())]) + '\n'
	# 2026-12-30
	# "Replace hardcoded MagentoCoreReuseCheck with self-indexing CoreHelperCatalog":
	# https://github.com/dmitry-ai/harness/issues/1437
	# @used-by :meth:`CoreHelperCatalog.exec_cli()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.MagentoCoreReuseCheck.MagentoCoreReuseCheck.evaluate()`
	# @used-by :meth:`Df.Apps.Magento.Common.AuthorExemplarCatalog.AuthorExemplarCatalog.__extract_helpers()`
	# @used-by tests/181–200/199.py::T199::t1
	# @used-by tests/181–200/199.py::T199::t2
	# @used-by tests/181–200/199.py::T199::t3
	@classmethod
	def load(cls, core_root: Path | str, *, cache_dir: Path | str | None=None) -> dict[str, Any]:
		root = Path(core_root).resolve()
		rkey, (files, tree_sha) = (root.as_posix().lower(), cls.__iter_lib_files(root))
		if None is not (mem := cls.__MEM_CACHE.get(rkey)) and tree_sha == mem.get('tree_sha'):
			r = {**mem, 'from_cache': True}
		else:
			cpath = (Path(cache_dir).resolve() / f'core-helpers-{hashlib.sha256(rkey.encode()).hexdigest()[:12]}.json') if None is not cache_dir else None
			r = cls.__read_disk_cache(cpath, tree_sha) or cls.__build_catalog(root, files, tree_sha)
			if (not r['from_cache']) and None is not cpath:
				cpath.parent.mkdir(parents=True, exist_ok=True)
				dfh_replace_bytes(cpath, json.dumps(r, ensure_ascii=False, sort_keys=True).encode('utf-8'))
			while cls.__MAX_MEM_CACHE <= len(cls.__MEM_CACHE):
				cls.__MEM_CACHE.pop(next(iter(cls.__MEM_CACHE)))
			cls.__MEM_CACHE[rkey] = r
		return r
	# 2026-12-30
	# "Replace hardcoded MagentoCoreReuseCheck with self-indexing CoreHelperCatalog":
	# https://github.com/dmitry-ai/harness/issues/1437
	# @used-by :meth:`CoreHelperCatalog.__index_file()`
	# @used-by :meth:`Df.Apps.Magento.Common.CoreHelperIdiomMatcher.CoreHelperIdiomMatcher.match_source()`
	@classmethod
	def parse_use_aliases(cls, toks: Sequence[tuple[str, str]]) -> dict[str, str]:
		aliases, i, depth = ({}, 0, 0)
		while i < len(toks):
			k, v = toks[i]
			depth += 1 if '{' == v else (-1 if '}' == v and 0 < depth else 0)
			i = (cls.__parse_use_stmt(toks, i + 1, aliases) if 0 == depth and 'ID' == k and 'use' == v.lower() else i) + 1
		return aliases
	# 2026-12-30
	# "Replace hardcoded MagentoCoreReuseCheck with self-indexing CoreHelperCatalog":
	# https://github.com/dmitry-ai/harness/issues/1437
	# @used-by :meth:`CoreHelperCatalog.exec_cli()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.MagentoCoreReuseCheck.MagentoCoreReuseCheck.evaluate()`
	# @used-by tests/181–200/199.py::T199::t6
	@classmethod
	def resolve_core_root(cls, target: Path | str | None=None, *, m_latest_root: Path | str | None=None) -> Path | None:
		# 2027-01-01
		# "Prevent CoreHelperCatalog.resolve_core_root from escaping tempfile.gettempdir()":
		# https://github.com/dmitry-ai/harness/issues/1616
		ancs, in_tmp = cls.__scoped_ancestors(target)
		cands = [p for a in ancs for p in (a, a / 'vendor/mage2pro/core')]
		if not (in_tmp and None is m_latest_root):
			cands.append(Path(cls.DEFAULT_M_LATEST if None is m_latest_root else m_latest_root).resolve() / 'Ⰿ/≻/♕/⛯/𝐖/2/latest/⛯/vendor/mage2pro/core')
		return next((c.resolve() for c in cands if (c / 'Core/lib').is_dir() and (c / 'composer.json').is_file()), None)
	# 2026-12-30
	# "Replace hardcoded MagentoCoreReuseCheck with self-indexing CoreHelperCatalog":
	# https://github.com/dmitry-ai/harness/issues/1437
	# @used-by :meth:`CoreHelperCatalog.exec_cli()`
	# @used-by :meth:`Df.Apps.Magento.Common.AuthorExemplarCatalog.AuthorExemplarCatalog.__extract_helpers()`
	@staticmethod
	def search(catalog: Mapping[str, Any], query: str, *, limit: int=20) -> list[dict[str, Any]]:
		q = str(query or '').strip().lower()
		scored = [(0 if (nl := n.lower()) == q else (1 if nl.startswith(q) else (2 if q in nl else 3)), len(nl), nl, rec) for n, rec in (catalog.get('functions') or {}).items() if (not q) or q in ' '.join((n.lower(), str(rec.get('domain') or ''), str(rec.get('file') or ''), str(rec.get('signature') or ''), ' '.join(rec.get('wraps_stdlib') or ()), ' '.join(rec.get('wraps_service') or ()), ' '.join(rec.get('wraps_method') or ()))).lower()]
		scored.sort(key=lambda it: it[:3])
		return [it[3] for it in scored[:max(1, int(limit))]]