# 2026-12-29 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Harness.Tdd.DiffCoverage import DiffCoverage
from Df.Harness.Xref.Python.Tags import Tags
import re
# 2026-12-29
# "Optimize worktree-land verification with single-pass PEP 669 coverage and merge-tree probing":
# https://github.com/dmitry-ai/harness/issues/1270
class XrefCallerSelector:
	__MAX_XREF_FILES = 64
	__XREF_LINE_RE = re.compile(r'^\s*#\s*@used-by\s+(.+?)\s*$', re.M)
	# 2026-12-29
	# "Optimize worktree-land verification with single-pass PEP 669 coverage and merge-tree probing":
	# https://github.com/dmitry-ai/harness/issues/1270
	# @used-by :meth:`Df.Harness.Git.WorktreeRebaseVerifier.WorktreeRebaseVerifier.__resolve_xref_target()`
	# @used-by :meth:`Df.Harness.Git.WorktreeRebaseVerifier.WorktreeRebaseVerifier.__select_preflight_tests()`
	# @used-by tests/61–80/78.py::T78::t11
	# @used-by tests/61–80/78.py::T78::t9
	def __init__(self, wt_path: Path) -> None:
		self.__wt_path = Path(wt_path)
	# 2026-12-29
	# "Optimize worktree-land verification with single-pass PEP 669 coverage and merge-tree probing":
	# https://github.com/dmitry-ai/harness/issues/1270
	# @used-by :meth:`XrefCallerSelector.__process_xref_node()`
	def __collect_node_tags(self, cur: Path, seed_line: int | None, sym: str | None) -> list[str]:
		lines = cur.read_text(encoding='utf-8', errors='replace').splitlines()
		if None is not seed_line:
			r = XrefCallerSelector.__extract_header_tags(lines, seed_line)
		elif None is not sym:
			r = XrefCallerSelector.__extract_local_symbol_tags(lines, sym)
		else:
			r = XrefCallerSelector.__XREF_LINE_RE.findall('\n'.join(lines))
		return r
	# 2026-12-29
	# "Optimize worktree-land verification with single-pass PEP 669 coverage and merge-tree probing":
	# https://github.com/dmitry-ai/harness/issues/1270
	# @used-by :meth:`XrefCallerSelector.__process_xref_node()`
	def __dispatch_xref_tags(self, tests_dir: Path, cur: Path, tags: list[str], state: tuple[dict[Path, Path], list[tuple[Path, int | None, str | None]]]) -> bool:
		hits, queue = state
		closed = bool(tags)
		for raw in tags:
			kind, target = self.resolve_xref_target(tests_dir, raw, cur)
			if 'test' == kind and isinstance(target, Path):
				hits[target.resolve()] = target
			elif 'prod' == kind and isinstance(target, tuple):
				queue.append((target[0], None, target[1]))
			elif 'local' == kind and isinstance(target, str):
				queue.append((cur, None, target))
			elif 'unresolved' == kind:
				closed = False
		return closed
	# 2026-12-29
	# "Optimize worktree-land verification with single-pass PEP 669 coverage and merge-tree probing":
	# https://github.com/dmitry-ai/harness/issues/1270
	# @used-by :meth:`XrefCallerSelector.__resolve_sphinx_target()`
	def __find_prod_module(self, parts: list[str]) -> Path | None:
		r: Path | None = None
		for base in (self.__wt_path / 'scripts', self.__wt_path / 'src', self.__wt_path):
			hit = next((p for k in range(len(parts), 0, -1) for p in (base / ('/'.join(parts[:k]) + '.py'), base / '/'.join(parts[:k]) / '__init__.py') if p.is_file()), None)
			if None is not hit:
				r = hit
				break
		return r
	# 2026-12-29
	# "Optimize worktree-land verification with single-pass PEP 669 coverage and merge-tree probing":
	# https://github.com/dmitry-ai/harness/issues/1270
	# @used-by :meth:`XrefCallerSelector.walk_xref_callers()`
	def __process_xref_node(self, tests_dir: Path, node: tuple[Path, int | None, str | None], seen: tuple[set[Path], set[tuple[Path, str]]], state: tuple[dict[Path, Path], list[tuple[Path, int | None, str | None]]]) -> bool:
		cur, seed_line, sym = node
		seen_files, seen_syms = seen
		ok = True
		if cur.is_file():
			res_p = cur.resolve()
			if None is not sym:
				if (res_p, sym) not in seen_syms:
					seen_syms.add((res_p, sym))
					ok = self.__dispatch_xref_tags(tests_dir, cur, self.__collect_node_tags(cur, None, sym), state)
			elif None is not seed_line:
				ok = self.__dispatch_xref_tags(tests_dir, cur, self.__collect_node_tags(cur, seed_line, None), state)
			elif res_p not in seen_files:
				seen_files.add(res_p)
				ok = self.__dispatch_xref_tags(tests_dir, cur, self.__collect_node_tags(cur, None, None), state)
		return ok
	# 2026-12-29
	# "Optimize worktree-land verification with single-pass PEP 669 coverage and merge-tree probing":
	# https://github.com/dmitry-ai/harness/issues/1270
	# @used-by :meth:`XrefCallerSelector.resolve_xref_target()`
	def __resolve_sphinx_target(self, role: str, parts: list[str], cur_file: Path) -> tuple[str, str | Path | tuple[Path, str | None] | None]:
		head = parts[0]
		if 'unittest' == head:
			r: tuple[str, str | Path | tuple[Path, str | None] | None] = ('ignore', None)
		elif 'mod' != role and (1 == len(parts) or head == cur_file.stem):
			r = ('local', parts[-1])
		else:
			hit = self.__find_prod_module(parts)
			if None is hit or ('mod' == role and hit.resolve() == cur_file.resolve()):
				r = ('unresolved', None)
			else:
				r = ('prod', (hit, None if 'mod' == role else parts[-1]))
		return r
	# 2026-12-29
	# "Optimize worktree-land verification with single-pass PEP 669 coverage and merge-tree probing":
	# https://github.com/dmitry-ai/harness/issues/1270
	# @used-by :meth:`Df.Harness.Git.WorktreeRebaseVerifier.WorktreeRebaseVerifier.__resolve_xref_target()`
	# @used-by :meth:`XrefCallerSelector.__dispatch_xref_tags()`
	def resolve_xref_target(self, tests_dir: Path, raw_rest: str, cur_file: Path) -> tuple[str, str | Path | tuple[Path, str | None] | None]:
		parsed = None if 'unused' == raw_rest else Tags.parse_xref_target(raw_rest)
		if 'unused' == raw_rest:
			r: tuple[str, str | Path | tuple[Path, str | None] | None] = ('ignore', None)
		elif None is not parsed and 'py_file' == parsed[0] and parsed[1].startswith('tests/'):
			cand = (self.__wt_path / parsed[1]).resolve()
			r = ('test', cand) if cand.is_file() and cand.is_relative_to(tests_dir.resolve()) else ('unresolved', None)
		elif None is not parsed and 'sphinx' == parsed[0]:
			r = self.__resolve_sphinx_target(parsed[1], parsed[2], cur_file)
		else:
			r = ('unresolved', None)
		return r
	# 2026-12-29
	# "Optimize worktree-land verification with single-pass PEP 669 coverage and merge-tree probing":
	# https://github.com/dmitry-ai/harness/issues/1270
	# @used-by :meth:`Df.Harness.Git.WorktreeRebaseVerifier.WorktreeRebaseVerifier.__select_preflight_tests()`
	# @used-by tests/61–80/78.py::T78::t11
	def select_preflight_tests(self, tests_dir: Path, added: dict, diff_base: str, total_tests: int) -> tuple[list[Path], bool]:
		raw_sel = DiffCoverage.select_targeted_test_modules(self.__wt_path, list(added), base_ref=diff_base, include_working_tree=False)
		xref_tests, xref_closed = self.walk_xref_callers(tests_dir, added, max_tests=max(1, min(32, total_tests // 4)))
		found: dict[Path, Path] = {}
		for cand in (*raw_sel, *xref_tests):
			found.setdefault(cand.resolve(), cand)
		return (sorted(found.values()), xref_closed)
	# 2026-12-29
	# "Optimize worktree-land verification with single-pass PEP 669 coverage and merge-tree probing":
	# https://github.com/dmitry-ai/harness/issues/1270
	# @used-by :meth:`XrefCallerSelector.select_preflight_tests()`
	# @used-by tests/61–80/78.py::T78::t9
	def walk_xref_callers(self, tests_dir: Path, added: dict, *, max_tests: int) -> tuple[list[Path], bool]:
		queue: list[tuple[Path, int | None, str | None]] = [(self.__wt_path / rel, int(fn.get('start_line', fn.get('lineno', 1))), None) for rel, funcs in sorted(added.items()) for fn in funcs]
		seen_files: set[Path] = set()
		seen_syms: set[tuple[Path, str]] = set()
		hits: dict[Path, Path] = {}
		closed = True
		while queue and len(hits) <= max_tests and len(seen_files) + len(seen_syms) < XrefCallerSelector.__MAX_XREF_FILES:
			closed = self.__process_xref_node(tests_dir, queue.pop(0), (seen_files, seen_syms), (hits, queue)) and closed
		if len(hits) > max_tests or len(seen_files) + len(seen_syms) >= XrefCallerSelector.__MAX_XREF_FILES:
			closed = False
		return (sorted(hits.values()), closed)
	# 2026-12-29
	# "Optimize worktree-land verification with single-pass PEP 669 coverage and merge-tree probing":
	# https://github.com/dmitry-ai/harness/issues/1270
	# @used-by :meth:`XrefCallerSelector.__collect_node_tags()`
	# @used-by :meth:`XrefCallerSelector.__extract_local_symbol_tags()`
	@staticmethod
	def __extract_header_tags(lines: list[str], start_line: int) -> list[str]:
		tags: list[str] = []
		idx = start_line - 2
		while 0 <= idx and (not lines[idx].strip() or lines[idx].lstrip().startswith(('#', '@'))):
			if lines[idx].lstrip().startswith('#'):
				m = XrefCallerSelector.__XREF_LINE_RE.match(lines[idx])
				if None is not m:
					tags.append(m.group(1))
			idx -= 1
		return tags
	# 2026-12-29
	# "Optimize worktree-land verification with single-pass PEP 669 coverage and merge-tree probing":
	# https://github.com/dmitry-ai/harness/issues/1270
	# @used-by :meth:`XrefCallerSelector.__collect_node_tags()`
	@staticmethod
	def __extract_local_symbol_tags(lines: list[str], sym: str) -> list[str]:
		pat = re.compile(rf'^\s*(?:async\s+)?(?:def|class)\s+{re.escape(sym)}\b')
		tags: list[str] = []
		for idx, line in enumerate(lines, start=1):
			if None is not pat.match(line):
				tags.extend(XrefCallerSelector.__extract_header_tags(lines, idx))
		return tags