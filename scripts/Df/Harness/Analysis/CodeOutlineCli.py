# 2026-12-21 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-21 "Implement standalone code-outline and evidence-excerpt inspection CLI": https://github.com/dmitry-ai/harness/issues/811
from __future__ import annotations
# 2026-12-30 "Fix single-target limitation in code-outline CLI":
# https://github.com/dmitry-ai/harness/issues/1413
from collections.abc import Sequence
from pathlib import Path
from typing import Any
from Df.Harness.lib.code_size_ops import dfh_analyze_python_source
import ast
import json
class CodeOutlineCli:
	DEFAULT_MAX_CHARS = 1200
	# @used-by :meth:`CodeOutlineCli.code_outline()`
	@classmethod
	def __collect_outline_body(cls, tree: ast.Module, sym: str) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
		classes: list[dict[str, Any]] = []
		funcs: list[dict[str, Any]] = []
		for n in tree.body:
			if isinstance(n, ast.ClassDef) and cls.__matches_public_sym(n.name, sym):
				classes.append(cls.__extract_class(n))
			elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and cls.__matches_public_sym(n.name, sym):
				funcs.append(cls.__extract_func(n))
		return (classes, funcs)
	# @used-by :meth:`CodeOutlineCli.__read_local_evidence()`
	@staticmethod
	def __extract_anchors(doc: dict[str, Any]) -> list[str]:
		ambig = {str(x).strip().lstrip('#') for x in (doc.get('ambiguous_anchors') or ()) if x}
		raw = doc.get('anchors') if isinstance(doc.get('anchors'), list) else ()
		out: list[str] = []
		for item in raw:
			aid = item.get('id') if isinstance(item, dict) else (item if isinstance(item, str) else '')
			clean = str(aid or '').strip().lstrip('#')
			if clean and clean not in ambig and f'#{clean}' not in out:
				out.append(f'#{clean}')
		return out
	# @used-by :meth:`CodeOutlineCli.__collect_outline_body()`
	@classmethod
	def __extract_class(cls, node: ast.ClassDef) -> dict[str, Any]:
		methods = [cls.__extract_func(b) for b in node.body if isinstance(b, (ast.FunctionDef, ast.AsyncFunctionDef)) and ('__init__' == b.name or (not b.name.startswith('_')))]
		bases = [ast.unparse(b) for b in node.bases]
		return {'bases': bases, 'end_line': int(getattr(node, 'end_lineno', node.lineno) or node.lineno), 'line': int(node.lineno), 'methods': methods, 'name': node.name}
	# @used-by :meth:`CodeOutlineCli.code_outline()`
	@staticmethod
	def __extract_dict_keys(tree: ast.Module) -> dict[str, list[str]]:
		out: dict[str, list[str]] = {}
		for node in tree.body:
			name, val = (None, None)
			if isinstance(node, ast.Assign) and 1 == len(node.targets) and isinstance(node.targets[0], ast.Name):
				name, val = (node.targets[0].id, node.value)
			elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
				name, val = (node.target.id, node.value)
			if name and (not name.startswith('_')) and isinstance(val, ast.Dict):
				keys = [k.value for k in val.keys if isinstance(k, ast.Constant) and isinstance(k.value, str)]
				if keys:
					out[name] = keys
		return out
	# @used-by :meth:`CodeOutlineCli.__read_local_evidence()`
	@staticmethod
	def __extract_doc_text(doc: dict[str, Any]) -> str:
		direct = str(doc.get('text') or doc.get('plain_text') or doc.get('markdown') or '')
		if direct:
			r = direct
		else:
			secs = doc.get('sections') if isinstance(doc.get('sections'), list) else ()
			r = '\n'.join((str(s.get('content') or '').strip() for s in secs if isinstance(s, dict) and str(s.get('content') or '').strip()))
		return r
	# @used-by :meth:`CodeOutlineCli.__collect_outline_body()`
	# @used-by :meth:`CodeOutlineCli.__extract_class()`
	@staticmethod
	def __extract_func(node: ast.FunctionDef | ast.AsyncFunctionDef) -> dict[str, Any]:
		args_s = ast.unparse(node.args)
		ret_s = f' -> {ast.unparse(node.returns)}' if None is not node.returns else ''
		prefix = 'async def ' if isinstance(node, ast.AsyncFunctionDef) else 'def '
		return {'end_line': int(getattr(node, 'end_lineno', node.lineno) or node.lineno), 'line': int(node.lineno), 'name': node.name, 'signature': f'{prefix}{node.name}({args_s}){ret_s}'}
	# 2026-12-30 "Fix single-target limitation in code-outline CLI":
	# https://github.com/dmitry-ai/harness/issues/1413
	# @used-by :meth:`CodeOutlineCli.format_outline()`
	@staticmethod
	def __format_single_outline(res: dict[str, Any]) -> str:
		if not res.get('valid'):
			r = str(res.get('error') or 'Invalid code target') + '\n'
		else:
			c4 = res.get('code4') or {}
			lines = [f"File: {res.get('path')} | CODE-4: sloc={c4.get('file_sloc', 0)}/300 max_fn={c4.get('max_func_sloc', 0)}/20 max_cc={c4.get('max_mccabe', 0)}/8"]
			for k, v in (res.get('dict_keys') or {}).items():
				lines.append(f"Dict {k}: {', '.join(v)}")
			for f in res.get('functions') or ():
				lines.append(f"L{f['line']}: {f['signature']}")
			for c in res.get('classes') or ():
				lines.append(f"L{c['line']}: class {c['name']}")
				for m in c.get('methods') or ():
					lines.append(f"  L{m['line']}: {c['name']}.{m['name']} -> {m['signature']}")
			r = '\n'.join(lines) + '\n'
		return r
	# @used-by :meth:`CodeOutlineCli.__collect_outline_body()`
	@staticmethod
	def __matches_public_sym(name: str, sym: str) -> bool:
		return (not name.startswith('_')) and ((not sym) or sym == name)
	# @used-by :meth:`CodeOutlineCli.evidence_excerpt()`
	@staticmethod
	def __query_evidence_by_url(raw: str, project_root: Path | None, query: str, max_chars: int) -> dict[str, Any]:
		from Df.Harness.Research.EvidenceQuerier import EvidenceQuerier
		root = Path(project_root).resolve() if None is not project_root else Path.cwd().resolve()
		lim = max(40, int(max_chars))
		quotes = {raw: [query.strip()]} if query.strip() else None
		res = EvidenceQuerier(root, urls=[raw], include_anchors=True, include_excerpts=True, max_excerpt_chars=lim, valid_only=True, per_url_quotes=quotes).query()
		obs = res.get('observations') or []
		if not obs:
			r: dict[str, Any] = {'error': f'Evidence capture not found: {raw}', 'target': raw, 'valid': False}
		else:
			hit = obs[0]
			anchors = [f"#{str(a).lstrip('#')}" for a in (hit.get('anchors') or ()) if a]
			excerpt = str(hit.get('excerpt') or '')[:lim]
			r = {'anchors': anchors, 'excerpt': excerpt, 'source_file': str(hit.get('observation') or ''), 'title': str(hit.get('title') or ''), 'total_chars': len(excerpt), 'url': str(hit.get('final_url') or hit.get('url') or ''), 'valid': True}
		return r
	# @used-by :meth:`CodeOutlineCli.__read_local_evidence()`
	@staticmethod
	def __read_json_dict(path: Path) -> dict[str, Any]:
		try:
			obj = json.loads(path.read_text(encoding='utf-8'))
		except (OSError, ValueError):
			obj = {}
		return obj if isinstance(obj, dict) else {}
	# @used-by :meth:`CodeOutlineCli.evidence_excerpt()`
	@classmethod
	def __read_local_evidence(cls, src_p: Path, query: str, max_chars: int) -> dict[str, Any]:
		eff_p = src_p
		if 'observation.json' == src_p.name:
			eff_p = next((p for p in (src_p.parent / 'extracted-html.json', src_p.parent / 'extracted-document.json') if p.is_file()), src_p)
		doc = cls.__read_json_dict(eff_p) if '.json' == eff_p.suffix.lower() else {'text': eff_p.read_text(encoding='utf-8', errors='replace'), 'title': eff_p.name}
		obs_p = eff_p.parent / 'observation.json'
		obs = cls.__read_json_dict(obs_p) if obs_p.is_file() else {}
		text = cls.__extract_doc_text(doc)
		url = str(doc.get('url') or obs.get('final_url') or obs.get('url') or '')
		return {'anchors': cls.__extract_anchors(doc), 'excerpt': cls.__slice_text(text, query, max_chars), 'source_file': eff_p.as_posix(), 'title': str(doc.get('title') or ''), 'total_chars': len(text), 'url': url, 'valid': True}
	# @used-by :meth:`CodeOutlineCli.evidence_excerpt()`
	@staticmethod
	def __resolve_local_path(raw: str, project_root: Path | None) -> Path | None:
		cand = Path(raw)
		if cand.is_file():
			r: Path | None = cand.resolve()
		else:
			proj_cand = (Path(project_root).resolve() / cand) if None is not project_root else None
			r = proj_cand.resolve() if None is not proj_cand and proj_cand.is_file() else None
		return r
	# @used-by :meth:`CodeOutlineCli.code_outline()`
	@staticmethod
	def __resolve_python_target(target: str, repo_root: Path | None) -> tuple[Path | None, str]:
		raw = str(target or '').strip()
		sym = ''
		if ':' in raw and (not (2 <= len(raw) and ':' == raw[1] and 1 == raw.count(':'))):
			left, sym = raw.rsplit(':', 1)
		else:
			left = raw
		cand = Path(left)
		base = Path(repo_root).resolve() if None is not repo_root else Path.cwd().resolve()
		if cand.is_file():
			r: Path | None = cand.resolve()
		elif (base / cand).is_file():
			r = (base / cand).resolve()
		else:
			rel_py = Path(*left.split('.')).with_suffix('.py')
			r = next((p.resolve() for p in (base / 'scripts' / rel_py, base / rel_py) if p.is_file()), None)
		return (r, sym.strip())
	# @used-by :meth:`CodeOutlineCli.__read_local_evidence()`
	@staticmethod
	def __slice_text(text: str, query: str, max_chars: int) -> str:
		lim = max(40, int(max_chars))
		q = str(query or '').strip()
		idx = text.lower().find(q.lower()) if q else -1
		if 0 > idx:
			r = text[:lim]
		else:
			start = max(0, idx - lim // 4)
			r = text[start:start + lim]
		return r
	# @used-by :meth:`CodeOutlineCli.code_outline()`
	@staticmethod
	def __summarize_code4(metrics: dict[str, Any]) -> dict[str, int]:
		fn_m = metrics.get('functions') or {}
		max_fn = max((int(f.get('sloc', 0)) for f in fn_m.values()), default=0)
		max_cc = max((int(f.get('mccabe', 0)) for f in fn_m.values()), default=0)
		return {'file_sloc': int(metrics.get('file_sloc', 0)), 'max_func_sloc': max_fn, 'max_mccabe': max_cc}
	# @used-by :meth:`CodeOutlineCli.code_outline_batch()`
	@classmethod
	def code_outline(cls, target: str, *, repo_root: Path | None=None) -> dict[str, Any]:
		path, sym = cls.__resolve_python_target(target, repo_root)
		if None is path:
			r: dict[str, Any] = {'error': f'Target module not found: {target}', 'target': target, 'valid': False}
		else:
			src = path.read_text(encoding='utf-8', errors='replace')
			try:
				tree = ast.parse(src, filename=str(path))
			except SyntaxError as exc:
				r = {'error': f'Syntax error in {path.as_posix()}: {exc}', 'path': path.as_posix(), 'target': target, 'valid': False}
			else:
				classes, funcs = cls.__collect_outline_body(tree, sym)
				r = {'classes': classes, 'code4': cls.__summarize_code4(dfh_analyze_python_source(src)), 'dict_keys': cls.__extract_dict_keys(tree), 'functions': funcs, 'path': path.as_posix(), 'symbol': sym or None, 'valid': True}
		return r
	# 2026-12-30 "Fix single-target limitation in code-outline CLI":
	# https://github.com/dmitry-ai/harness/issues/1413
	# @used-by :func:`Df.Harness.lib.cli_registry_handlers.dfh_exec_code_outline()`
	# @used-by tests/181–200/186.py::T186::t1
	@classmethod
	def code_outline_batch(cls, targets: Sequence[str], *, repo_root: Path | None=None) -> dict[str, Any]:
		items = [str(t) for t in targets if str(t or '').strip()]
		if not items:
			r: dict[str, Any] = {'count': 0, 'error': 'No targets provided', 'results': [], 'valid': False}
		elif 1 == len(items):
			r = cls.code_outline(items[0], repo_root=repo_root)
		else:
			results = [cls.code_outline(t, repo_root=repo_root) for t in items]
			r = {'count': len(results), 'results': results, 'valid': all((bool(it.get('valid')) for it in results))}
		return r
	# @used-by :func:`Df.Harness.lib.cli_registry_handlers.dfh_exec_evidence_excerpt()`
	@classmethod
	def evidence_excerpt(cls, path_or_url: str, *, project_root: Path | None=None, query: str='', max_chars: int=DEFAULT_MAX_CHARS) -> dict[str, Any]:
		raw = str(path_or_url or '').strip()
		if '://' in raw:
			r = cls.__query_evidence_by_url(raw, project_root, query, max_chars)
		else:
			src_p = cls.__resolve_local_path(raw, project_root)
			if None is src_p:
				r = {'error': f'Evidence capture not found: {raw}', 'target': raw, 'valid': False}
			else:
				r = cls.__read_local_evidence(src_p, query, max_chars)
		return r
	# @used-by :func:`Df.Harness.lib.cli_registry_handlers.dfh_format_evidence_excerpt()`
	@staticmethod
	def format_excerpt(res: dict[str, Any]) -> str:
		if not res.get('valid'):
			r = str(res.get('error') or 'Invalid evidence target') + '\n'
		else:
			lines = [f"Title: {res.get('title') or '(untitled)'}", f"Source: {res.get('source_file')}", f"Anchors: {', '.join(res.get('anchors') or ())}", f"Excerpt ({len(res.get('excerpt') or '')}/{res.get('total_chars', 0)} chars):", str(res.get('excerpt') or '')]
			r = '\n'.join(lines) + '\n'
		return r
	# @used-by :func:`Df.Harness.lib.cli_registry_handlers.dfh_format_code_outline()`
	# @used-by tests/181–200/186.py::T186::t1
	@staticmethod
	def format_outline(res: dict[str, Any]) -> str:
		# 2026-12-30 "Fix single-target limitation in code-outline CLI":
		# https://github.com/dmitry-ai/harness/issues/1413
		if not isinstance(res.get('results'), list):
			r = CodeOutlineCli.__format_single_outline(res)
		else:
			items = res['results']
			r = '\n'.join((CodeOutlineCli.__format_single_outline(it).rstrip('\n') for it in items)) + '\n' if items else str(res.get('error') or 'No targets provided') + '\n'
		return r