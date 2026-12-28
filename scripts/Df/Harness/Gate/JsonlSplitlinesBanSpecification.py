# 2026-12-28 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections import Counter
import ast
# 2026-12-28
# "Add JsonlSplitlinesBanSpecification static AST guard":
# https://github.com/dmitry-ai/harness/issues/1169
class JsonlSplitlinesBanSpecification:
	__EXEMPT_PATHS = frozenset({'scripts/df/harness/codec/jsonllinecodec.py', 'scripts/df/harness/gate/jsonlsplitlinesbanspecification.py'})
	__MARKS = ('execution-receipts', 'hook-timings', 'jsonl', 'land-attempts', 'rollout', 'transcript', 'turn-incidents', 'turn-metrics')
	__MSG = 'JsonlSplitlinesBanSpecification: prohibited {kind} on a JSONL stream in {rel}:{lineno}; parse JSONL via Df.Harness.Codec.JsonlLineCodec (RFC 8259 LF-only framing)'
	__TARGET_PREFIXES = ('apps/', 'platforms/', 'scripts/')
	# 2026-12-28
	# "Add JsonlSplitlinesBanSpecification static AST guard":
	# https://github.com/dmitry-ai/harness/issues/1169
	# @used-by :meth:`JsonlSplitlinesBanSpecification.__filter_ratchet()`
	@classmethod
	def __baseline_counts(cls, baseline_source: str | None, rel: str) -> Counter[str]:
		r: Counter[str] = Counter()
		if None is not baseline_source:
			try:
				btree = ast.parse(baseline_source)
			except SyntaxError:
				btree = None
			if None is not btree:
				r = Counter((sig for sig, _ in cls.__scan_findings(btree, rel)))
		return r
	# 2026-12-28
	# "Add JsonlSplitlinesBanSpecification static AST guard":
	# https://github.com/dmitry-ai/harness/issues/1169
	# @used-by :meth:`JsonlSplitlinesBanSpecification.__scan_findings()`
	@classmethod
	def __call_kind(cls, node: ast.Call) -> str | None:
		fn, r = (node.func, None)
		if isinstance(fn, ast.Attribute) and fn.attr in ('read_text', 'splitlines'):
			r = f'.{fn.attr}()'
		elif ((isinstance(fn, ast.Name) and 'open' == fn.id) or (isinstance(fn, ast.Attribute) and 'open' == fn.attr)) and cls.__is_text_read_mode(node):
			r = 'text-mode open()'
		return r
	# 2026-12-28
	# "Add JsonlSplitlinesBanSpecification static AST guard":
	# https://github.com/dmitry-ai/harness/issues/1169
	# @used-by :meth:`JsonlSplitlinesBanSpecification.evaluate_source()`
	@classmethod
	def __filter_ratchet(cls, findings: list[tuple[str, str]], baseline_source: str | None, rel: str) -> list[str]:
		out: list[str] = []
		if findings:
			base_counts, seen, emitted = (cls.__baseline_counts(baseline_source, rel), Counter(), set())
			for sig, msg in findings:
				seen[sig] += 1
				if seen[sig] > base_counts.get(sig, 0) and msg not in emitted:
					emitted.add(msg)
					out.append(msg)
		return out
	# 2026-12-28
	# "Add JsonlSplitlinesBanSpecification static AST guard":
	# https://github.com/dmitry-ai/harness/issues/1169
	# @used-by :meth:`JsonlSplitlinesBanSpecification.__scan_findings()`
	@staticmethod
	def __has_json_loads(own: list[ast.AST]) -> bool:
		return any((isinstance(n, ast.Call) and ((isinstance(n.func, ast.Attribute) and 'loads' == n.func.attr) or (isinstance(n.func, ast.Name) and 'loads' == n.func.id)) for n in own))
	# 2026-12-28
	# "Add JsonlSplitlinesBanSpecification static AST guard":
	# https://github.com/dmitry-ai/harness/issues/1169
	# @used-by :meth:`JsonlSplitlinesBanSpecification.__call_kind()`
	@staticmethod
	def __is_text_read_mode(node: ast.Call) -> bool:
		pos = 1 if isinstance(node.func, ast.Name) else 0
		mode_node = next((kw.value for kw in node.keywords if 'mode' == kw.arg), node.args[pos] if pos < len(node.args) else None)
		if None is mode_node:
			r = True
		elif isinstance(mode_node, ast.Constant) and isinstance(mode_node.value, str):
			r = 'b' not in mode_node.value and ('r' in mode_node.value or '+' in mode_node.value or (not mode_node.value))
		else:
			r = False
		return r
	# 2026-12-28
	# "Add JsonlSplitlinesBanSpecification static AST guard":
	# https://github.com/dmitry-ai/harness/issues/1169
	# @used-by :meth:`JsonlSplitlinesBanSpecification.__scan_findings()`
	@classmethod
	def __mentions_mark(cls, own: list[ast.AST], scope_name: str) -> bool:
		toks = [scope_name.lower(), *(t.lower() for t in (cls.__node_token(n) for n in own) if t)]
		return any((m in t for t in toks for m in cls.__MARKS))
	# 2026-12-28
	# "Add JsonlSplitlinesBanSpecification static AST guard":
	# https://github.com/dmitry-ai/harness/issues/1169
	# @used-by :meth:`JsonlSplitlinesBanSpecification.__mentions_mark()`
	@staticmethod
	def __node_token(node: ast.AST) -> str:
		if isinstance(node, ast.Constant) and isinstance(node.value, str):
			r = node.value
		elif isinstance(node, ast.Name):
			r = node.id
		elif isinstance(node, ast.Attribute):
			r = node.attr
		else:
			r = node.arg if isinstance(node, ast.arg) else ''
		return r
	# 2026-12-28
	# "Add JsonlSplitlinesBanSpecification static AST guard":
	# https://github.com/dmitry-ai/harness/issues/1169
	# @used-by :meth:`JsonlSplitlinesBanSpecification.evaluate_source()`
	# @used-by :meth:`JsonlSplitlinesBanSpecification.is_target()`
	@staticmethod
	def __norm_rel(rel_path: str) -> str:
		r = str(rel_path or '').strip().replace('\\', '/')
		while r.startswith('./') or r.startswith('/'):
			r = r[2:] if r.startswith('./') else r[1:]
		return r
	# 2026-12-28
	# "Add JsonlSplitlinesBanSpecification static AST guard":
	# https://github.com/dmitry-ai/harness/issues/1169
	# @used-by :meth:`JsonlSplitlinesBanSpecification.__scan_findings()`
	@staticmethod
	def __own_nodes(scope: ast.AST) -> list[ast.AST]:
		stack, out = (list(ast.iter_child_nodes(scope)), [])
		while stack:
			node = stack.pop()
			if not isinstance(node, (ast.AsyncFunctionDef, ast.ClassDef, ast.FunctionDef)):
				out.append(node)
				stack.extend(ast.iter_child_nodes(node))
		return out
	# 2026-12-28
	# "Add JsonlSplitlinesBanSpecification static AST guard":
	# https://github.com/dmitry-ai/harness/issues/1169
	# @used-by :meth:`JsonlSplitlinesBanSpecification.__baseline_counts()`
	# @used-by :meth:`JsonlSplitlinesBanSpecification.evaluate_source()`
	@classmethod
	def __scan_findings(cls, tree: ast.Module, rel: str) -> list[tuple[str, str]]:
		out: list[tuple[str, str]] = []
		scopes = [(tree, 'module'), *((n, n.name) for n in ast.walk(tree) if isinstance(n, (ast.AsyncFunctionDef, ast.ClassDef, ast.FunctionDef)))]
		for scope, name in scopes:
			own = cls.__own_nodes(scope)
			hits = [(c, k) for c in own if isinstance(c, ast.Call) and None is not (k := cls.__call_kind(c))]
			if hits and cls.__has_json_loads(own) and cls.__mentions_mark(own, name):
				out.extend(((f'{k}:{name}', cls.__MSG.format(kind=k, lineno=c.lineno, rel=rel)) for c, k in hits))
		return out
	# 2026-12-28
	# "Add JsonlSplitlinesBanSpecification static AST guard":
	# https://github.com/dmitry-ai/harness/issues/1169
	# @used-by :meth:`Df.Harness.Aspect.Checks.StagedAstGuardsCheck.StagedAstGuardsCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Gate.CommandRegexBanPreToolGate.CommandRegexBanPreToolGate.__evaluate_jsonl()`
	# @used-by tests/101–120/102.py::T102::t10
	# @used-by tests/101–120/102.py::T102::t9
	@classmethod
	def evaluate_source(cls, source: str, *, rel_path: str, baseline_source: str | None=None) -> list[str]:
		rel = cls.__norm_rel(rel_path)
		if not cls.is_target(rel):
			r: list[str] = []
		else:
			try:
				tree = ast.parse(source or '')
			except SyntaxError:
				r = []
			else:
				r = cls.__filter_ratchet(cls.__scan_findings(tree, rel), baseline_source, rel)
		return r
	# 2026-12-28
	# "Add JsonlSplitlinesBanSpecification static AST guard":
	# https://github.com/dmitry-ai/harness/issues/1169
	# @used-by :meth:`Df.Harness.Aspect.Checks.StagedAstGuardsCheck.StagedAstGuardsCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Gate.CommandRegexBanPreToolGate.CommandRegexBanPreToolGate.__is_any_target()`
	# @used-by :meth:`JsonlSplitlinesBanSpecification.evaluate_source()`
	@classmethod
	def is_target(cls, rel_path: str) -> bool:
		low = cls.__norm_rel(rel_path).lower()
		return low.startswith(cls.__TARGET_PREFIXES) and low.endswith('.py') and low not in cls.__EXEMPT_PATHS