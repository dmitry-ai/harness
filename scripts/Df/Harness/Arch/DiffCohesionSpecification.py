# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping, Sequence
from pathlib import Path, PurePosixPath
from typing import Any
from Df.Core.Git.GitBatchBlobReader import GitBatchBlobReader
from Df.Core.lib.git import df_git_read_text
from Df.Harness.Aspect.StageAdapter import StageAdapter
from Df.Harness.Tdd.CodeClassifier import CodeClassifier
from Df.Harness.Tdd.CommentDiff import CommentDiff
import ast
import re
# 2026-12-27 "Enforce AST and Xref diff cohesion in PrePrepareStaticGate and WorktreeRebaseVerifier": https://github.com/dmitry-ai/harness/issues/1052
class DiffCohesionSpecification:
	HUB_MODULE_STEMS = frozenset({
		'AppRegistry', 'AspectCatalog', 'GateEngine', 'PreToolRegistry', 'ProjectPaths', 'StageAdapter', '__init__', 'cli_operation_defs', 'cli_registry', 'cli_registry_defs', 'hook_budget_ops',
	})
	__NO_CHANGE = frozenset({'comment_only', 'unchanged', 'whitespace_only'})
	__PLATFORMS = frozenset({'Antigravity', 'Codex', 'OpenCode'})
	__WAIVE_ASPECTS = ('exec5.issue_atomic_scope', 'gate.arch_audit')
	__WAIVE_SURFACES = ('any', 'code_file', 'markdown_file')
	__XREF_LANGS = frozenset({'Java', 'Js', 'Python'})
	__XREF_TAG_RE = re.compile(r'#\s*@(?:used-by|uses)\s+:(?:class|func|meth|mod):`([^`]+)`')
	# 2026-12-27 "Enforce AST and Xref diff cohesion in PrePrepareStaticGate and WorktreeRebaseVerifier": https://github.com/dmitry-ai/harness/issues/1052
	# @used-by :meth:`DiffCohesionSpecification.check_preflight()`
	@classmethod
	def __active_prod_files(cls, repo: Path, target_rels: Sequence[str], base_texts: Mapping[str, str | None] | None) -> dict[str, str]:
		out: dict[str, str] = {}
		for raw in target_rels:
			rel = str(raw or '').strip().replace('\\', '/').lstrip('./')
			if (not rel.endswith('.py')) or 'production' != CodeClassifier(rel).classify() or Path(rel).stem in cls.HUB_MODULE_STEMS:
				continue
			fp = repo / rel
			if not fp.is_file():
				continue
			cur = fp.read_text(encoding='utf-8', errors='replace')
			base = base_texts.get(rel) if None is not base_texts else None
			# 2026-12-29
			# "Add MemberOrderRefactorSpecification and member-order-fix CLI for verified class reordering":
			# https://github.com/dmitry-ai/harness/issues/1247
			# 2026-12-31
			# "Add LiteralUnicodeRefactorSpecification for verified literal-Unicode diff routing":
			# https://github.com/dmitry-ai/harness/issues/1503
			from Df.Harness.Tdd.LiteralUnicodeRefactorSpecification import LiteralUnicodeRefactorSpecification
			if None is not base and (base == cur or CommentDiff(rel, base, cur).classify() in cls.__NO_CHANGE or LiteralUnicodeRefactorSpecification.is_pure_refactor(rel, base, cur)):
				continue
			out[rel] = cur
		return out
	# 2026-12-27 "Enforce AST and Xref diff cohesion in PrePrepareStaticGate and WorktreeRebaseVerifier": https://github.com/dmitry-ai/harness/issues/1052
	# @used-by :meth:`DiffCohesionSpecification.__build_graph()`
	@staticmethod
	def __aliases_for_rel(rel: str) -> tuple[str, ...]:
		no_ext = rel[:-3] if rel.endswith('.py') else rel
		no_init = no_ext[:-9] if no_ext.endswith('/__init__') else no_ext
		out: list[str] = []
		for base in (no_init, *(no_init[len(p):] for p in ('scripts/', 'src/') if no_init.startswith(p))):
			dotted = base.replace('/', '.').strip('.')
			if dotted and dotted not in out:
				out.append(dotted)
		return tuple(out)
	# 2026-12-27 "Enforce AST and Xref diff cohesion in PrePrepareStaticGate and WorktreeRebaseVerifier": https://github.com/dmitry-ai/harness/issues/1052
	# @used-by :meth:`DiffCohesionSpecification.__extract_edges()`
	@classmethod
	def __ast_edges(cls, rel: str, source: str, alias_map: Mapping[str, str]) -> set[str]:
		out: set[str] = set()
		try:
			tree = ast.parse(source)
		except SyntaxError:
			tree = None
		if None is not tree:
			for node in ast.walk(tree):
				if isinstance(node, (ast.Import, ast.ImportFrom)):
					cls.__collect_node_imports(rel, node, alias_map, out)
		return out
	# 2026-12-27 "Enforce AST and Xref diff cohesion in PrePrepareStaticGate and WorktreeRebaseVerifier": https://github.com/dmitry-ai/harness/issues/1052
	# @used-by :meth:`DiffCohesionSpecification.check_preflight()`
	@classmethod
	def __build_graph(cls, active: Mapping[str, str]) -> tuple[dict[str, set[str]], dict[str, list[str]]]:
		alias_map: dict[str, str] = {}
		groups: dict[str, list[str]] = {}
		for rel in sorted(active):
			groups.setdefault(cls.__logical_key(rel), []).append(rel)
			for alias in cls.__aliases_for_rel(rel):
				alias_map.setdefault(alias, rel)
		adj: dict[str, set[str]] = {k: set() for k in groups}
		for rel, src in sorted(active.items()):
			u = cls.__logical_key(rel)
			for dep in cls.__extract_edges(rel, src, alias_map):
				v = cls.__logical_key(dep)
				if v != u and v in adj:
					adj[u].add(v)
					adj[v].add(u)
		return (adj, groups)
	# 2026-12-27 "Enforce AST and Xref diff cohesion in PrePrepareStaticGate and WorktreeRebaseVerifier": https://github.com/dmitry-ai/harness/issues/1052
	# @used-by :meth:`DiffCohesionSpecification.__ast_edges()`
	@classmethod
	def __collect_node_imports(cls, rel: str, node: ast.Import | ast.ImportFrom, alias_map: Mapping[str, str], out: set[str]) -> None:
		if isinstance(node, ast.Import):
			for al in node.names:
				cls.__resolve_dotted(al.name, alias_map, out)
		else:
			mod = cls.__import_from_module(rel, node)
			cls.__resolve_dotted(mod, alias_map, out)
			for al in node.names:
				cls.__resolve_dotted(f'{mod}.{al.name}' if mod else al.name, alias_map, out)
	# 2026-12-27 "Enforce AST and Xref diff cohesion in PrePrepareStaticGate and WorktreeRebaseVerifier": https://github.com/dmitry-ai/harness/issues/1052
	# @used-by :meth:`DiffCohesionSpecification.check_preflight()`
	@staticmethod
	def __components(adj: Mapping[str, set[str]], groups: Mapping[str, list[str]]) -> list[list[str]]:
		seen: set[str] = set()
		comps: list[list[str]] = []
		for start in sorted(adj):
			if start in seen:
				continue
			stack, members = ([start], [])
			seen.add(start)
			while stack:
				cur = stack.pop()
				members.extend(groups[cur])
				for nb in sorted(adj[cur]):
					if nb not in seen:
						seen.add(nb)
						stack.append(nb)
			comps.append(sorted(members))
		return sorted(comps)
	# 2026-12-27 "Enforce AST and Xref diff cohesion in PrePrepareStaticGate and WorktreeRebaseVerifier": https://github.com/dmitry-ai/harness/issues/1052
	# @used-by :meth:`DiffCohesionSpecification.__build_graph()`
	@classmethod
	def __extract_edges(cls, rel: str, source: str, alias_map: Mapping[str, str]) -> set[str]:
		out = cls.__ast_edges(rel, source, alias_map)
		for tok in cls.__XREF_TAG_RE.findall(source):
			cls.__resolve_dotted(tok.split('(', 1)[0].strip(), alias_map, out)
		return out
	# 2026-12-27 "Enforce AST and Xref diff cohesion in PrePrepareStaticGate and WorktreeRebaseVerifier": https://github.com/dmitry-ai/harness/issues/1052
	# @used-by :meth:`DiffCohesionSpecification.check_worktree()`
	@staticmethod
	def __git_changed_files(wt_path: Path, target_branch: str) -> list[str]:
		if not (wt_path / '.git').exists():
			r: list[str] = []
		else:
			raw = df_git_read_text(wt_path, 'diff', '--name-only', f'{target_branch}..HEAD')
			r = [ln.strip() for ln in (raw or '').splitlines() if ln.strip()]
		return r
	# 2026-12-27 "Enforce AST and Xref diff cohesion in PrePrepareStaticGate and WorktreeRebaseVerifier": https://github.com/dmitry-ai/harness/issues/1052
	# @used-by :meth:`DiffCohesionSpecification.__collect_node_imports()`
	@staticmethod
	def __import_from_module(rel: str, node: ast.ImportFrom) -> str:
		if 0 < node.level:
			parts = Path(rel).with_suffix('').parts
			pkg_parts = parts[:-1] if 'scripts' != parts[0] else parts[1:-1]
			base = pkg_parts[:max(0, len(pkg_parts) - (node.level - 1))]
			r = '.'.join((*base, *(node.module.split('.') if node.module else ())))
		else:
			r = str(node.module or '')
		return r
	# 2026-12-27 "Enforce AST and Xref diff cohesion in PrePrepareStaticGate and WorktreeRebaseVerifier": https://github.com/dmitry-ai/harness/issues/1052
	# @used-by :meth:`DiffCohesionSpecification.__build_graph()`
	@classmethod
	def __logical_key(cls, rel: str) -> str:
		parts = PurePosixPath(rel).parts
		if 6 <= len(parts) and ('scripts', 'Df', 'Harness', 'Platform') == parts[:4] and parts[4] in cls.__PLATFORMS:
			r = f"family:platform/{'/'.join(parts[5:])}"
		elif 6 == len(parts) and ('scripts', 'Df', 'Harness', 'Aspect', 'Checks') == parts[:5] and parts[5].endswith('Check.py'):
			r = 'family:aspect_checks'
		elif 6 <= len(parts) and ('scripts', 'Df', 'Harness', 'Xref') == parts[:4] and parts[4] in cls.__XREF_LANGS:
			r = 'family:xref_lang'
		else:
			r = rel
		return r
	# 2026-12-27 "Enforce AST and Xref diff cohesion in PrePrepareStaticGate and WorktreeRebaseVerifier": https://github.com/dmitry-ai/harness/issues/1052
	# @used-by :meth:`DiffCohesionSpecification.is_waived()`
	@classmethod
	def __policy_grants(cls, pol: Any) -> bool:
		return None is not pol and (bool(pol.is_unrestricted()) or any((pol.grants_aspect(aid, surf) for aid in cls.__WAIVE_ASPECTS for surf in cls.__WAIVE_SURFACES)))
	# 2026-12-27 "Enforce AST and Xref diff cohesion in PrePrepareStaticGate and WorktreeRebaseVerifier": https://github.com/dmitry-ai/harness/issues/1052
	# @used-by :meth:`DiffCohesionSpecification.__collect_node_imports()`
	# @used-by :meth:`DiffCohesionSpecification.__extract_edges()`
	@staticmethod
	def __resolve_dotted(dotted: str, alias_map: Mapping[str, str], out: set[str]) -> None:
		cur = dotted.strip().strip('.')
		while cur:
			hit = alias_map.get(cur)
			if None is not hit:
				out.add(hit)
				break
			cur = cur.rsplit('.', 1)[0] if '.' in cur else ''
	# 2026-12-27 "Enforce AST and Xref diff cohesion in PrePrepareStaticGate and WorktreeRebaseVerifier": https://github.com/dmitry-ai/harness/issues/1052
	# @used-by :meth:`Df.Harness.Arch.PrePrepareStaticGate.PrePrepareStaticGate.__filter_code_budgets()`
	# @used-by :meth:`DiffCohesionSpecification.check_worktree()`
	# @used-by tests/121–140/131.py::T131::t7
	# @used-by tests/201–220/214.py::T214::t5
	# @used-by tests/61–80/78.py::T78::t1
	# @used-by tests/61–80/78.py::T78::t2
	@classmethod
	def check_preflight(cls, repo: Path | None, target_rels: Sequence[str], ctx: Mapping[str, Any] | None=None) -> list[str]:
		c = ctx if isinstance(ctx, Mapping) else {}
		r: list[str] = []
		if None is not repo and target_rels and (not cls.is_waived(repo, c)):
			bases = c.get('base_texts') if isinstance(c.get('base_texts'), Mapping) else None
			active = cls.__active_prod_files(Path(repo).resolve(), target_rels, bases)
			if 2 <= len(active):
				adj, groups = cls.__build_graph(active)
				comps = cls.__components(adj, groups)
				if 2 <= len(comps):
					desc = '; '.join((f"[{', '.join(fs)}]" for fs in comps))
					r.append(f'DISJOINT_DIFF_COMPONENTS: Production diff splits into {len(comps)} disconnected component(s) after hub subtraction ({desc}); split into separate atomic issues.')
		return r
	# 2026-12-27 "Enforce AST and Xref diff cohesion in PrePrepareStaticGate and WorktreeRebaseVerifier": https://github.com/dmitry-ai/harness/issues/1052
	# @used-by :meth:`Df.Harness.Git.WorktreeRebaseVerifier.WorktreeRebaseVerifier.__run_land_checks()`
	# @used-by tests/61–80/78.py::T78::t4
	@classmethod
	def check_worktree(cls, wt_path: Path, target_branch: str, ctx: Mapping[str, Any] | None=None) -> str | None:
		wt = Path(wt_path).resolve()
		rels = [p for p in cls.__git_changed_files(wt, target_branch) if p.endswith('.py') and (wt / p).is_file() and 'production' == CodeClassifier(p).classify()]
		if 2 > len(rels):
			r: str | None = None
		else:
			blobs = GitBatchBlobReader.read_batch_text(wt, [f'{target_branch}:{p}' for p in rels])
			bases = {p: blobs.get(f'{target_branch}:{p}') for p in rels}
			errs = cls.check_preflight(wt, rels, {**(ctx if isinstance(ctx, Mapping) else {}), 'base_texts': bases})
			r = errs[0] if errs else None
		return r
	# 2026-12-27 "Enforce AST and Xref diff cohesion in PrePrepareStaticGate and WorktreeRebaseVerifier": https://github.com/dmitry-ai/harness/issues/1052
	# @used-by :meth:`DiffCohesionSpecification.check_preflight()`
	@classmethod
	def is_waived(cls, repo: Path | None, ctx: Mapping[str, Any] | None=None) -> bool:
		c = ctx if isinstance(ctx, Mapping) else {}
		if None is not c.get('policy'):
			r = cls.__policy_grants(c.get('policy'))
		else:
			bases = [Path(b) for b in (c.get('root'), c.get('project_root'), repo) if None is not b and str(b).strip()]
			r = any((cls.__policy_grants(StageAdapter.resolve_live_policy(b, conversation_id=c.get('conversation_id'))) for b in dict.fromkeys(bases)))
		return r