# 2026-12-08 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-08 "Implement worktree single-pass audit, factual claim verifier, and ADR precedent store": https://github.com/dmitry-ai/harness/issues/613
from __future__ import annotations
from pathlib import Path
from typing import Any
import ast
import subprocess
from Df.Harness.Tdd.CodeClassifier import CodeClassifier
from Df.Harness.lib.code_size_ops import dfh_analyze_python_source, dfh_check_python_budget
from agent_tools.research import inside
_NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
class FactualClaimVerifier:
	VALID_CLAIMS = frozenset({'import_exists', 'sloc_budget', 'symbol_exists'})
	# @used-by :meth:`FactualClaimVerifier.__collect_imports()`
	@staticmethod
	def __collect_from_import(node: ast.ImportFrom, out: set[str]) -> None:
		mod = node.module or ''
		if mod:
			out.add(mod)
		for al in node.names:
			if '*' != al.name:
				out.add(f'{mod}.{al.name}' if mod else f"{'.' * node.level}{al.name}")
	# @used-by :meth:`FactualClaimVerifier.__verify_import()`
	@staticmethod
	def __collect_imports(tree: ast.AST) -> set[str]:
		out: set[str] = set()
		for node in ast.walk(tree):
			if isinstance(node, ast.Import):
				out.update((al.name for al in node.names if al.name))
			elif isinstance(node, ast.ImportFrom):
				FactualClaimVerifier.__collect_from_import(node, out)
		return out
	# @used-by :meth:`FactualClaimVerifier.__collect_symbols()`
	@staticmethod
	def __collect_stmt_symbols(item: ast.stmt, prefix: str, out: set[str]) -> None:
		if isinstance(item, ast.ClassDef):
			qn = FactualClaimVerifier.__qual(prefix, item.name)
			out.add(qn)
			out.update(FactualClaimVerifier.__collect_symbols(item.body, qn))
		elif isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
			out.add(FactualClaimVerifier.__qual(prefix, item.name))
		elif isinstance(item, ast.Assign):
			out.update((FactualClaimVerifier.__qual(prefix, t.id) for t in item.targets if isinstance(t, ast.Name)))
		elif isinstance(item, ast.AnnAssign) and isinstance(item.target, ast.Name):
			out.add(FactualClaimVerifier.__qual(prefix, item.target.id))
	# @used-by :meth:`FactualClaimVerifier.__collect_stmt_symbols()`
	# @used-by :meth:`FactualClaimVerifier.__verify_symbol()`
	@staticmethod
	def __collect_symbols(body: list[ast.stmt], prefix: str='') -> set[str]:
		out: set[str] = set()
		for item in body:
			FactualClaimVerifier.__collect_stmt_symbols(item, prefix, out)
		return out
	# @used-by :meth:`FactualClaimVerifier.__collect_stmt_symbols()`
	@staticmethod
	def __qual(prefix: str, name: str) -> str:
		return f'{prefix}.{name}' if prefix else name
	# @used-by :meth:`FactualClaimVerifier.__verify_parsed()`
	@staticmethod
	def __verify_import(rel: str, tree: ast.AST, symbol: str | None) -> dict[str, Any]:
		tok = str(symbol or '').strip()
		if not tok:
			raise ValueError('Factual claim import_exists requires non-empty --symbol')
		imports = FactualClaimVerifier.__collect_imports(tree)
		matched = tok in imports or any((imp.startswith(f'{tok}.') for imp in imports))
		return {'valid': True, 'claim': 'import_exists', 'target': rel, 'symbol': tok, 'verified': matched, 'imports': sorted(imports)[:40]}
	# @used-by :meth:`FactualClaimVerifier.verify()`
	@staticmethod
	def __verify_parsed(repo_p: Path, rel: str, source: str, claim: str, symbol: str | None, limit: int | None) -> dict[str, Any]:
		if 'sloc_budget' == claim:
			r = FactualClaimVerifier.__verify_sloc(repo_p, rel, source, limit)
		else:
			try:
				tree = ast.parse(source, filename=rel)
			except SyntaxError as exc:
				r = {'valid': True, 'claim': claim, 'target': rel, 'symbol': symbol, 'verified': False, 'syntax_error': str(exc)}
			else:
				r = FactualClaimVerifier.__verify_symbol(rel, tree, symbol) if 'symbol_exists' == claim else FactualClaimVerifier.__verify_import(rel, tree, symbol)
		return r
	# @used-by :meth:`FactualClaimVerifier.__verify_sloc()`
	@staticmethod
	def __git_head_text(repo_p: Path, rel: str) -> str | None:
		r: str | None = None
		if (repo_p / '.git').exists():
			try:
				proc = subprocess.run(['git', '--no-optional-locks', '-C', str(repo_p), 'show', f'HEAD:{rel}'], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=10, check=False, creationflags=_NO_WINDOW)
				r = proc.stdout if 0 == proc.returncode else None
			except (OSError, subprocess.SubprocessError):
				r = None
		return r
	# @used-by :meth:`FactualClaimVerifier.__verify_parsed()`
	@staticmethod
	def __verify_sloc(repo_p: Path, rel: str, source: str, limit: int | None) -> dict[str, Any]:
		cur = dfh_analyze_python_source(source)
		is_test = CodeClassifier.is_test_file(rel)
		b_errs = dfh_check_python_budget(rel, source, baseline_source=None, is_test=is_test)
		if b_errs:
			base = FactualClaimVerifier.__git_head_text(repo_p, rel)
			b_errs = dfh_check_python_budget(rel, source, baseline_source=base, is_test=is_test) if None is not base else b_errs
		funcs = cur['functions']
		verified = cur['file_sloc'] <= limit if None is not limit else not b_errs
		return {'valid': True, 'claim': 'sloc_budget', 'target': rel, 'verified': verified, 'file_sloc': cur['file_sloc'], 'max_func_sloc': max((f['sloc'] for f in funcs.values()), default=0), 'max_mccabe': max((f['mccabe'] for f in funcs.values()), default=0), 'limit': limit, 'violations': b_errs}
	# @used-by :meth:`FactualClaimVerifier.__verify_parsed()`
	@staticmethod
	def __verify_symbol(rel: str, tree: ast.Module, symbol: str | None) -> dict[str, Any]:
		tok = str(symbol or '').strip()
		if not tok:
			raise ValueError('Factual claim symbol_exists requires non-empty --symbol')
		symbols = FactualClaimVerifier.__collect_symbols(tree.body)
		return {'valid': True, 'claim': 'symbol_exists', 'target': rel, 'symbol': tok, 'verified': tok in symbols, 'symbols_sample': sorted(symbols)[:40]}
	# @used-by :meth:`Df.Harness.Arch.ReviewCli.ReviewCli.__exec_arch_verify_factual_claim()`
	# @used-by :meth:`test_arch_worktree_claims_and_adr_precedents.ArchWorktreeClaimsAndAdrPrecedentsTests.test_01_factual_claim_verifier_ast_symbols_imports_and_sloc_ratchet()`
	@staticmethod
	def verify(repo: Path, rel_path: str, *, claim: str, symbol: str | None=None, limit: int | None=None) -> dict[str, Any]:
		if claim not in FactualClaimVerifier.VALID_CLAIMS:
			raise ValueError(f'Unsupported factual claim type: {claim}')
		repo_p = Path(repo).resolve()
		rel = str(rel_path or '').strip().replace('\\', '/').lstrip('./')
		fp = inside(repo_p, rel)
		if not fp.is_file():
			r: dict[str, Any] = {'valid': True, 'claim': claim, 'target': rel, 'symbol': symbol, 'exists': False, 'verified': False, 'error': f'Target file not found: {rel}'}
		else:
			source = fp.read_text(encoding='utf-8', errors='replace')
			r = FactualClaimVerifier.__verify_parsed(repo_p, rel, source, claim, symbol, limit)
		return r
