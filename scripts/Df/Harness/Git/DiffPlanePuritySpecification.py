# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping, Sequence
from pathlib import Path
from Df.Core.Git.GitBatchBlobReader import GitBatchBlobReader
# 2026-12-27
# "Strip comments from DiffPlanePuritySpecification contract tokens"
# https://github.com/dmitry-ai/harness/issues/1060
from Df.Harness.Git.DiffContractTokenExtractor import DiffContractTokenExtractor
from Df.Harness.Tdd.CodeClassifier import CodeClassifier
from Df.Harness.Tdd.CommentDiff import CommentDiff
from Df.Harness.Tdd.DiffContract import DiffContract
import ast
import posixpath
import re
# 2026-12-27 "Enforce single-pass staged diff plane purity in StagedGates": https://github.com/dmitry-ai/harness/issues/1053
class DiffPlanePuritySpecification:
	NORMATIVE_PREFIXES = ('agents/', 'platforms/', 'references/', 'rules/', 'skills/')
	# 2026-12-31
	# "Resolve C# and PowerShell test references in DiffPlanePuritySpecification":
	# https://github.com/dmitry-ai/harness/issues/1496
	__CS_DECL_KW = frozenset({'class', 'enum', 'interface', 'struct'})
	__CS_IDENT_RE = re.compile(r'^[A-Za-z_][A-Za-z0-9_]*$')
	__CS_SKIP_PREV = frozenset({',', '.', ':'})
	__JS_IMPORT_RE = re.compile(r"""(?:require(?:\.resolve)?|import)\s*\(\s*['"](\.[^'"]*)['"]\s*\)|(?:from|\bimport)\s+['"](\.[^'"]*)['"]""")
	__PATCH_STR_RE = re.compile(r"""['"]([A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)+)['"]""")
	__PHP_USE_RE = re.compile(r'\buse\s+(?:(?:function|const)\s+)?([A-Za-z_\\][A-Za-z0-9_\\]+)')
	__STRIP_EXTS = ('.cjs', '.cts', '.js', '.jsx', '.mjs', '.mts', '.php', '.py', '.ts', '.tsx')
	__XREF_TAG_RE = re.compile(r'#\s*@(?:used-by|uses)\s+:(?:class|func|meth|mod):`([^`]+)`')
	# 2026-12-27 "Enforce single-pass staged diff plane purity in StagedGates": https://github.com/dmitry-ai/harness/issues/1053
	# @used-by :meth:`DiffPlanePuritySpecification.__check_tests()`
	@classmethod
	def __aliases_for_rel(cls, rel: str) -> tuple[str, ...]:
		# 2026-12-29
		# "Resolve JS and PHP test-to-production imports in DiffPlanePuritySpecification":
		# https://github.com/dmitry-ai/harness/issues/1234
		no_ext = next((rel[:-len(ext)] for ext in cls.__STRIP_EXTS if rel.endswith(ext)), rel)
		no_init = no_ext[:-9] if no_ext.endswith('/__init__') else (no_ext[:-6] if no_ext.endswith('/index') else no_ext)
		out: list[str] = []
		for base in (no_init, *(no_init[len(p):] for p in ('scripts/', 'src/') if no_init.startswith(p))):
			dotted = base.replace('/', '.').strip('.')
			if dotted and dotted not in out:
				out.append(dotted)
		return tuple(out)
	# 2026-12-27 "Enforce single-pass staged diff plane purity in StagedGates": https://github.com/dmitry-ai/harness/issues/1053
	# @used-by :meth:`DiffPlanePuritySpecification.verify_staged()`
	@classmethod
	def __check_docs(cls, exec_prod: Sequence[tuple[str, str | None, str | None]], norm_docs: Sequence[tuple[str, str | None, str | None]]) -> list[str]:
		r: list[str] = []
		if exec_prod and norm_docs:
			prod_tokens = cls.__prod_contract_tokens(exec_prod)
			# 2026-12-27
			# "Strip comments from DiffPlanePuritySpecification contract tokens"
			# https://github.com/dmitry-ai/harness/issues/1060
			bad = [rel for rel, old_t, new_t in norm_docs if not (cls.__extract_doc_tokens(old_t, new_t) & prod_tokens)]
			if bad:
				r.append(f"UNRELATED_NORMATIVE_DOC_DIFF: Staged normative Markdown file(s) ({', '.join(bad[:6])}) do not reference any identifier changed in staged production code; split unrelated doc edits into a separate issue.")
		return r
	# 2026-12-27 "Enforce single-pass staged diff plane purity in StagedGates": https://github.com/dmitry-ai/harness/issues/1053
	# @used-by :meth:`DiffPlanePuritySpecification.verify_staged()`
	@classmethod
	def __check_tests(cls, repo: Path, exec_prod: Sequence[tuple[str, str | None, str | None]], exec_tests: Sequence[tuple[str, str | None, str | None]]) -> list[str]:
		r: list[str] = []
		if exec_prod and exec_tests:
			prod_targets = {a for rel, _, _ in exec_prod for a in cls.__aliases_for_rel(rel)}
			prod_used = '\n'.join(((new_t or old_t or '') for _, old_t, new_t in exec_prod))
			# 2026-12-29
			# "Resolve JS and PHP test-to-production imports in DiffPlanePuritySpecification":
			# https://github.com/dmitry-ai/harness/issues/1234
			# 2026-12-31
			# "Resolve C# and PowerShell test references in DiffPlanePuritySpecification":
			# https://github.com/dmitry-ai/harness/issues/1496
			bad = [rel for rel, _, new_t in exec_tests if rel not in prod_used and (not cls.__test_references_prod(repo, rel, new_t or '', prod_targets)) and (not cls.__cs_or_script_references_prod(rel, new_t or '', exec_prod))]
			if bad:
				r.append(f"UNRELATED_TEST_REFACTOR_DIFF: Staged executable test file(s) ({', '.join(bad[:6])}) do not reference staged production code via AST/patch/@used-by; split unrelated test refactors into a separate issue.")
		return r
	# 2026-12-27 "Enforce single-pass staged diff plane purity in StagedGates": https://github.com/dmitry-ai/harness/issues/1053
	# @used-by :meth:`DiffPlanePuritySpecification.verify_staged()`
	@classmethod
	def __classify_entries(cls, repo: Path, paths: Sequence[str], blobs: Mapping[str, str | None], use_index: bool) -> dict[str, list[tuple[str, str | None, str | None]]]:
		buckets: dict[str, list[tuple[str, str | None, str | None]]] = {'comment_only': [], 'exec_prod': [], 'exec_test': [], 'norm_doc': []}
		from_idx = use_index and (repo / '.git').exists()
		for rel in paths:
			old_txt = blobs.get(f'HEAD:{rel}')
			new_txt = blobs.get(f':{rel}') if from_idx else ((repo / rel).read_text(encoding='utf-8', errors='replace') if (repo / rel).is_file() else None)
			kind = cls.__classify_one(rel, old_txt, new_txt)
			if None is not kind:
				buckets[kind].append((rel, old_txt, new_txt))
		return buckets
	# 2026-12-27 "Enforce single-pass staged diff plane purity in StagedGates": https://github.com/dmitry-ai/harness/issues/1053
	# @used-by :meth:`DiffPlanePuritySpecification.__classify_entries()`
	@classmethod
	def __classify_one(cls, rel: str, old_txt: str | None, new_txt: str | None) -> str | None:
		eff = new_txt if None is not new_txt else old_txt
		if cls.__is_normative_md(rel) and old_txt != new_txt:
			r: str | None = 'norm_doc'
		elif not CodeClassifier.is_software_code_file(rel, content=eff):
			r = None
		else:
			cw = CommentDiff(rel, old_txt, new_txt).classify() if None is not old_txt and None is not new_txt else None
			# 2026-12-29
			# "Add MemberOrderRefactorSpecification and member-order-fix CLI for verified class reordering":
			# https://github.com/dmitry-ai/harness/issues/1247
			# 2026-12-31
			# "Add LiteralUnicodeRefactorSpecification for verified literal-Unicode diff routing":
			# https://github.com/dmitry-ai/harness/issues/1503
			from Df.Harness.Tdd.LiteralUnicodeRefactorSpecification import LiteralUnicodeRefactorSpecification
			if cw in ('comment_only', 'whitespace_only'):
				r = 'comment_only'
			elif 'unchanged' == cw or LiteralUnicodeRefactorSpecification.is_pure_refactor(rel, old_txt, new_txt):
				r = None
			else:
				r = 'exec_test' if CodeClassifier.is_test_file(rel, content=eff) else 'exec_prod'
		return r
	# 2026-12-31
	# "Resolve C# and PowerShell test references in DiffPlanePuritySpecification":
	# https://github.com/dmitry-ai/harness/issues/1496
	# @used-by :meth:`DiffPlanePuritySpecification.__check_tests()`
	@classmethod
	def __cs_or_script_references_prod(cls, rel: str, source: str, exec_prod: Sequence[tuple[str, str | None, str | None]]) -> bool:
		low = rel.lower()
		if low.endswith('.cs'):
			r = cls.__cs_references_prod(source, exec_prod)
		elif low.endswith(('.ps1', '.sh')):
			r = cls.__script_references_prod(rel, source, exec_prod)
		else:
			r = False
		return r
	# 2026-12-31
	# "Resolve C# and PowerShell test references in DiffPlanePuritySpecification":
	# https://github.com/dmitry-ai/harness/issues/1496
	# @used-by :meth:`DiffPlanePuritySpecification.__cs_or_script_references_prod()`
	@classmethod
	def __cs_references_prod(cls, source: str, exec_prod: Sequence[tuple[str, str | None, str | None]]) -> bool:
		types = {t for p, old_t, new_t in exec_prod if p.lower().endswith('.cs') for t in cls.__cs_types_in_source(new_t or old_t or '')}
		t_lex = CommentDiff.lex_language('csharp', source)
		return None is not t_lex and bool(types & set(t_lex[0]))
	# 2026-12-31
	# "Resolve C# and PowerShell test references in DiffPlanePuritySpecification":
	# https://github.com/dmitry-ai/harness/issues/1496
	# @used-by :meth:`DiffPlanePuritySpecification.__cs_references_prod()`
	@classmethod
	def __cs_types_in_source(cls, source: str) -> set[str]:
		lexed = CommentDiff.lex_language('csharp', source)
		toks = lexed[0] if None is not lexed else ()
		out: set[str] = set()
		for i in range(len(toks) - 1):
			if toks[i] in cls.__CS_DECL_KW and cls.__CS_IDENT_RE.fullmatch(toks[i + 1]):
				if 0 == i or toks[i - 1] not in cls.__CS_SKIP_PREV:
					out.add(toks[i + 1])
		return out
	# 2026-12-27
	# "Strip comments from DiffPlanePuritySpecification contract tokens"
	# https://github.com/dmitry-ai/harness/issues/1060
	# @used-by :meth:`DiffPlanePuritySpecification.__check_docs()`
	@staticmethod
	def __extract_doc_tokens(old_txt: str | None, new_txt: str | None) -> set[str]:
		old_clean = DiffContractTokenExtractor.strip_doc_noise(old_txt) if None is not old_txt else None
		new_clean = DiffContractTokenExtractor.strip_doc_noise(new_txt) if None is not new_txt else None
		_, _, changed = DiffContractTokenExtractor.diff_line_spans(old_clean, new_clean)
		return DiffContractTokenExtractor.extract_contract_tokens(changed, include_backticks=True)
	# 2026-12-27 "Enforce single-pass staged diff plane purity in StagedGates": https://github.com/dmitry-ai/harness/issues/1053
	# @used-by :meth:`DiffPlanePuritySpecification.__classify_one()`
	@classmethod
	def __is_normative_md(cls, rel: str) -> bool:
		low = rel.lower()
		return low.endswith('.md') and (low.startswith(cls.NORMATIVE_PREFIXES) or (low.startswith('apps/') and any((f'/{seg}/' in low for seg in ('references', 'rules', 'skills')))))
	# 2026-12-29
	# "Resolve JS and PHP test-to-production imports in DiffPlanePuritySpecification":
	# https://github.com/dmitry-ai/harness/issues/1234
	# @used-by :meth:`DiffPlanePuritySpecification.__nonpy_import_targets()`
	@classmethod
	def __js_import_targets(cls, rel: str, source: str) -> set[str]:
		out, base_dir = (set(), posixpath.dirname(rel))
		for g1, g2 in cls.__JS_IMPORT_RE.findall(source):
			joined = posixpath.normpath(posixpath.join(base_dir, g1 or g2))
			clean = next((joined[:-len(ext)] for ext in cls.__STRIP_EXTS if joined.endswith(ext)), joined)
			clean = clean[:-6] if clean.endswith('/index') else clean
			if '.' == clean:
				out.add('index')
			elif not clean.startswith('..'):
				tok = clean.replace('/', '.').strip('.')
				if tok:
					out.add(tok)
		return out
	# 2026-12-27 "Enforce single-pass staged diff plane purity in StagedGates": https://github.com/dmitry-ai/harness/issues/1053
	# @used-by :meth:`DiffPlanePuritySpecification.__test_references_prod()`
	@staticmethod
	def __matches_prod(refs: set[str], prod_targets: set[str]) -> bool:
		r = False
		for ref in refs:
			cur = ref.strip().strip('.')
			while cur:
				if cur in prod_targets:
					r = True
					break
				cur = cur.rsplit('.', 1)[0] if '.' in cur else ''
			if r:
				break
		return r
	# 2026-12-27 "Enforce single-pass staged diff plane purity in StagedGates": https://github.com/dmitry-ai/harness/issues/1053
	# @used-by :meth:`DiffPlanePuritySpecification.verify_staged()`
	@staticmethod
	def __norm_paths(staged_paths: Sequence[str]) -> list[str]:
		out: list[str] = []
		for raw in staged_paths or ():
			rel = str(raw or '').strip().replace('\\', '/')
			while rel.startswith(('./', '/')):
				rel = rel[2:] if rel.startswith('./') else rel[1:]
			if rel and (not rel.casefold().startswith(('\ua616/', '\ua66e/', '.git/'))) and rel not in out:
				out.append(rel)
		return out
	# 2026-12-27 "Enforce single-pass staged diff plane purity in StagedGates": https://github.com/dmitry-ai/harness/issues/1053
	# @used-by :meth:`DiffPlanePuritySpecification.__check_docs()`
	@staticmethod
	def __prod_contract_tokens(exec_prod: Sequence[tuple[str, str | None, str | None]]) -> set[str]:
		toks: set[str] = set()
		for rel, old_t, new_t in exec_prod:
			# 2026-12-27
			# "Strip comments from DiffPlanePuritySpecification contract tokens"
			# https://github.com/dmitry-ai/harness/issues/1060
			stem = DiffContractTokenExtractor.stem_token(Path(rel).stem)
			if None is not stem:
				toks.add(stem)
			s_old, is_py_o = DiffContractTokenExtractor.strip_code_comments(rel, old_t)
			s_new, is_py_n = DiffContractTokenExtractor.strip_code_comments(rel, new_t)
			old_idx, new_idx, changed = DiffContractTokenExtractor.diff_line_spans(s_old, s_new)
			toks.update(DiffContractTokenExtractor.extract_contract_tokens(changed))
			if is_py_o or is_py_n:
				toks.update(DiffContractTokenExtractor.ast_defs_on_lines(s_old or '', old_idx), DiffContractTokenExtractor.ast_defs_on_lines(s_new or '', new_idx))
		return toks
	# 2026-12-29
	# "Resolve JS and PHP test-to-production imports in DiffPlanePuritySpecification":
	# https://github.com/dmitry-ai/harness/issues/1234
	# @used-by :meth:`DiffPlanePuritySpecification.__test_import_targets()`
	@classmethod
	def __nonpy_import_targets(cls, rel: str, source: str) -> set[str]:
		return cls.__js_import_targets(rel, source) | cls.__php_import_targets(source)
	# 2026-12-29
	# "Resolve JS and PHP test-to-production imports in DiffPlanePuritySpecification":
	# https://github.com/dmitry-ai/harness/issues/1234
	# @used-by :meth:`DiffPlanePuritySpecification.__nonpy_import_targets()`
	@classmethod
	def __php_import_targets(cls, source: str) -> set[str]:
		out: set[str] = set()
		for raw_use in cls.__PHP_USE_RE.findall(source):
			parts = [p for p in raw_use.strip('\\').split('\\') if p]
			out.update(('.'.join(parts[i:]) for i in range(0, len(parts) - 1)))
		return out
	# 2026-12-29
	# "Resolve JS and PHP test-to-production imports in DiffPlanePuritySpecification":
	# https://github.com/dmitry-ai/harness/issues/1234
	# @used-by :meth:`DiffPlanePuritySpecification.__test_import_targets()`
	@staticmethod
	def __py_import_targets(source: str) -> set[str]:
		out: set[str] = set()
		try:
			tree = ast.parse(source)
		except SyntaxError:
			tree = None
		if None is not tree:
			for node in ast.walk(tree):
				if isinstance(node, ast.Import):
					out.update((al.name for al in node.names if al.name))
				elif isinstance(node, ast.ImportFrom) and node.module:
					out.add(node.module)
					out.update((f'{node.module}.{al.name}' for al in node.names if al.name and '*' != al.name))
		return out
	# 2026-12-31
	# "Resolve C# and PowerShell test references in DiffPlanePuritySpecification":
	# https://github.com/dmitry-ai/harness/issues/1496
	# @used-by :meth:`DiffPlanePuritySpecification.__cs_or_script_references_prod()`
	@staticmethod
	def __script_references_prod(rel: str, source: str, exec_prod: Sequence[tuple[str, str | None, str | None]]) -> bool:
		stripped = (DiffContractTokenExtractor.strip_code_comments(rel, source)[0] or '').replace('\\', '/').lower()
		paths = (p.replace('\\', '/').lower() for p, _, _ in exec_prod)
		return any((None is not re.search(rf'(?<![a-z0-9_.-]){re.escape(p)}(?![a-z0-9_./-])', stripped) for p in paths))
	# 2026-12-27 "Enforce single-pass staged diff plane purity in StagedGates": https://github.com/dmitry-ai/harness/issues/1053
	# @used-by :meth:`DiffPlanePuritySpecification.__test_references_prod()`
	@classmethod
	def __test_import_targets(cls, source: str, rel: str='') -> set[str]:
		out = set(cls.__PATCH_STR_RE.findall(source))
		out.update((tok.split('(', 1)[0].strip() for tok in cls.__XREF_TAG_RE.findall(source)))
		# 2026-12-29
		# "Resolve JS and PHP test-to-production imports in DiffPlanePuritySpecification":
		# https://github.com/dmitry-ai/harness/issues/1234
		out.update(cls.__nonpy_import_targets(rel, source) if rel and (not rel.endswith('.py')) else cls.__py_import_targets(source))
		return out
	# 2026-12-27 "Enforce single-pass staged diff plane purity in StagedGates": https://github.com/dmitry-ai/harness/issues/1053
	# @used-by :meth:`DiffPlanePuritySpecification.__check_tests()`
	@classmethod
	def __test_references_prod(cls, repo: Path, rel: str, source: str, prod_targets: set[str]) -> bool:
		refs = cls.__test_import_targets(source, rel)
		r = cls.__matches_prod(refs, prod_targets)
		if not r:
			for ref in sorted(refs):
				if ref.startswith('agent_tools.'):
					cand = repo / ('scripts/' + ref.replace('.', '/') + '.py')
					if cand.is_file() and cls.__matches_prod(cls.__test_import_targets(cand.read_text(encoding='utf-8', errors='replace')), prod_targets):
						r = True
						break
		return r
	# 2026-12-27 "Enforce single-pass staged diff plane purity in StagedGates": https://github.com/dmitry-ai/harness/issues/1053
	# @used-by :meth:`Df.Harness.Gate.StagedGates.StagedGates.verify()`
	# @used-by tests/121–140/131.py::T131::t7
	# @used-by tests/201–220/214.py::T214::t5
	# @used-by tests/61–80/79.py::T79::t1
	# @used-by tests/61–80/79.py::T79::t2
	# @used-by tests/61–80/79.py::T79::t3
	# @used-by tests/61–80/79.py::T79::t5
	# @used-by tests/61–80/79.py::T79::t6
	# @used-by tests/81–100/86.py::T86::t1
	# @used-by tests/81–100/86.py::T86::t11
	# @used-by tests/81–100/86.py::T86::t12
	# @used-by tests/81–100/86.py::T86::t2
	# @used-by tests/81–100/86.py::T86::t3
	# @used-by tests/81–100/86.py::T86::t4
	# @used-by tests/81–100/86.py::T86::t5
	# @used-by tests/81–100/86.py::T86::t6
	# @used-by tests/81–100/86.py::T86::t7
	# @used-by tests/81–100/86.py::T86::t8
	# @used-by tests/81–100/86.py::T86::t9
	@classmethod
	def verify_staged(cls, repo_root: Path, staged_paths: Sequence[str], *, use_index: bool=True) -> list[str]:
		paths = cls.__norm_paths(staged_paths)
		r: list[str] = []
		if 2 <= len(paths) and any((CodeClassifier.is_software_code_file(p) for p in paths)):
			repo = Path(repo_root).resolve()
			has_git = (repo / '.git').exists()
			specs = ([f'HEAD:{p}' for p in paths] if has_git else []) + ([f':{p}' for p in paths] if use_index and has_git else [])
			blobs = GitBatchBlobReader.read_batch_text(repo, specs) if specs else {}
			buckets = cls.__classify_entries(repo, paths, blobs, use_index)
			r.extend(cls.__check_docs(buckets['exec_prod'], buckets['norm_doc']))
			r.extend(cls.__check_tests(repo, buckets['exec_prod'], buckets['exec_test']))
			exec_cnt, cmt_cnt = (len(buckets['exec_prod']) + len(buckets['exec_test']), len(buckets['comment_only']))
			if 1 <= exec_cnt and DiffContract.MIXED_COMMIT_COMMENT_THRESHOLD < cmt_cnt:
				r.append(f'MIXED_BULK_COMMENT_AND_EXECUTABLE_COMMIT: Mixed bulk comment-only ({cmt_cnt} files, threshold {DiffContract.MIXED_COMMIT_COMMENT_THRESHOLD}) and executable ({exec_cnt} file(s)) changes in one commit; split executable edits from bulk annotation passes into separate child issues.')
		return r