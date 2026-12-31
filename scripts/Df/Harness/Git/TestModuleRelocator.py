# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Collection, Mapping, Sequence
from pathlib import Path
from Df.Harness.Tdd.TestLayoutSpecification import TestLayoutSpecification
# 2026-12-31
# "Persist worktree replay projections atomically with preimage rollback":
# https://github.com/dmitry-ai/harness/issues/1459
from Df.Harness.lib.storage import dfh_replace_bytes
import ast
import io
import tokenize
# 2026-12-30
# "Implement atomic TestModuleRelocator replay across worktree landings":
# https://github.com/dmitry-ai/harness/issues/1394
class TestModuleRelocator:
	# 2026-12-30
	# "Implement atomic TestModuleRelocator replay across worktree landings":
	# https://github.com/dmitry-ai/harness/issues/1394
	# @used-by :meth:`TestModuleRelocator.__splice_tokens()`
	@staticmethod
	def __line_offsets(src: str) -> list[int]:
		offs, pos = ([0], 0)
		for ln in src.splitlines(keepends=True):
			pos += len(ln)
			offs.append(pos)
		return offs
	# 2026-12-30
	# "Implement atomic TestModuleRelocator replay across worktree landings":
	# https://github.com/dmitry-ai/harness/issues/1394
	# @used-by :meth:`TestModuleRelocator.__splice_tokens()`
	@staticmethod
	def __replace_pairs(text: str, pairs: Sequence[tuple[str, str]]) -> str:
		out = text
		for old, new in pairs:
			if old in out:
				out = out.replace(old, new)
		return out
	# 2026-12-30
	# "Implement atomic TestModuleRelocator replay across worktree landings":
	# https://github.com/dmitry-ai/harness/issues/1394
	# @used-by :meth:`TestModuleRelocator.relocate_source()`
	@classmethod
	def __splice_tokens(cls, src: str, old_cls: str, new_cls: str, pairs: tuple[Sequence[tuple[str, str]], Sequence[tuple[str, str]]]) -> str:
		str_pairs, cmt_pairs = pairs
		offs, edits, prev_str = (cls.__line_offsets(src), [], '')
		for tok in tokenize.generate_tokens(io.StringIO(src).readline):
			rep: str | None = None
			if tokenize.NAME == tok.type and old_cls == tok.string and '.' != prev_str:
				rep = new_cls
			elif tokenize.STRING == tok.type:
				rep = cls.__replace_pairs(tok.string, str_pairs)
			elif tokenize.COMMENT == tok.type:
				rep = cls.__replace_pairs(tok.string, cmt_pairs)
			if None is not rep and rep != tok.string:
				edits.append((offs[tok.start[0] - 1] + tok.start[1], offs[tok.end[0] - 1] + tok.end[1], rep))
			if tok.type not in (tokenize.NL, tokenize.NEWLINE, tokenize.INDENT, tokenize.DEDENT, tokenize.COMMENT):
				prev_str = tok.string
		out = src
		for start, end, rep in reversed(edits):
			out = out[:start] + rep + out[end:]
		return out
	# 2026-12-30
	# "Implement atomic TestModuleRelocator replay across worktree landings":
	# https://github.com/dmitry-ai/harness/issues/1394
	# @used-by :meth:`Df.Harness.Git.BatchReplayEngine.BatchReplayEngine.__commit_reloc_sets()`
	# @used-by :meth:`Df.Harness.Git.BatchReplayEngine.BatchReplayEngine.classify_files()`
	# @used-by :meth:`Df.Harness.Git.WorktreeDiffBaseSpecification.WorktreeDiffBaseSpecification.__is_auto_reconcilable()`
	# @used-by tests/181–200/181.py::T181::t1
	@staticmethod
	def is_relocatable_test_rel(rel: str) -> bool:
		norm = str(rel or '').strip().replace('\\', '/').lstrip('./')
		return norm.startswith('tests/') and None is not TestLayoutSpecification.parse_numbered_rel(norm)
	# 2026-12-30
	# "Implement atomic TestModuleRelocator replay across worktree landings":
	# https://github.com/dmitry-ai/harness/issues/1394
	# @used-by :meth:`TestModuleRelocator.relocate_in_tree()`
	@staticmethod
	def next_free_number(repo_root: Path, *, reserved: Collection[int]=()) -> int:
		tdir = Path(repo_root).resolve() / 'tests'
		nums = [p[1] for fp in (TestLayoutSpecification.discover_test_files(tdir) if tdir.is_dir() else ()) if None is not (p := TestLayoutSpecification.parse_numbered_rel(fp))]
		return max((*nums, *reserved), default=0) + 1
	# 2026-12-30
	# "Implement atomic TestModuleRelocator replay across worktree landings":
	# https://github.com/dmitry-ai/harness/issues/1394
	# @used-by :meth:`Df.Harness.Git.BatchReplayEngine.BatchReplayEngine.__write_relocated_test()`
	# @used-by tests/181–200/181.py::T181::t1
	@classmethod
	def relocate_in_tree(cls, staging: Path, old_rel: str, src_text: str, *, reserved: set[int] | None=None) -> tuple[str, str]:
		stg = Path(staging).resolve()
		new_n = cls.next_free_number(stg, reserved=reserved or ())
		if None is not reserved:
			reserved.add(new_n)
		new_rel = cls.target_rel_for(new_n)
		new_src = cls.relocate_source(src_text, old_rel, new_rel)
		# 2026-12-31
		# "Persist worktree replay projections atomically with preimage rollback":
		# https://github.com/dmitry-ai/harness/issues/1459
		dfh_replace_bytes(stg / new_rel, new_src.replace('\r\n', '\n').encode('utf-8'))
		return (new_rel, new_src)
	# 2026-12-30
	# "Implement atomic TestModuleRelocator replay across worktree landings":
	# https://github.com/dmitry-ai/harness/issues/1394
	# @used-by :meth:`TestModuleRelocator.relocate_in_tree()`
	# @used-by :meth:`TestModuleRelocator.remap_path_and_content()`
	@classmethod
	def relocate_source(cls, src: str, old_rel: str, new_rel: str) -> str:
		old_p, new_p = (TestLayoutSpecification.parse_numbered_rel(old_rel), TestLayoutSpecification.parse_numbered_rel(new_rel))
		if None is old_p or None is new_p or old_p[1] == new_p[1]:
			r = src
		else:
			old_cls, new_cls = (TestLayoutSpecification.expected_class_name(old_p[1]), TestLayoutSpecification.expected_class_name(new_p[1]))
			old_tail, new_tail = (f'{old_p[0]}/{old_p[1]}.py', f'{new_p[0]}/{new_p[1]}.py')
			str_pairs = ((old_rel, new_rel), (old_tail, new_tail), (f'{old_cls}::', f'{new_cls}::'))
			cmt_pairs = (*str_pairs, (f'{old_cls}.', f'{new_cls}.'))
			try:
				out = cls.__splice_tokens(src, old_cls, new_cls, (str_pairs, cmt_pairs))
				ast.parse(out)
				r = out
			except (SyntaxError, tokenize.TokenError):
				r = src
		return r
	# 2026-12-30
	# "Implement atomic TestModuleRelocator replay across worktree landings":
	# https://github.com/dmitry-ai/harness/issues/1394
	# @used-by :meth:`Df.Harness.Git.BatchReplayEngine.BatchReplayEngine.__write_relocated_test()`
	# @used-by tests/181–200/181.py::T181::t2
	@classmethod
	def remap_path_and_content(cls, rel: str, text: str, relocation_map: Mapping[str, str]) -> tuple[str, str]:
		norm = str(rel or '').strip().replace('\\', '/').lstrip('./')
		new_rel = relocation_map.get(norm)
		return (new_rel, cls.relocate_source(text, norm, new_rel)) if new_rel else (norm, text)
	# 2026-12-30
	# "Implement atomic TestModuleRelocator replay across worktree landings":
	# https://github.com/dmitry-ai/harness/issues/1394
	# @used-by :meth:`TestModuleRelocator.relocate_in_tree()`
	@staticmethod
	def target_rel_for(num: int) -> str:
		return f'tests/{TestLayoutSpecification.bucket_for_number(num)}/{int(num)}.py'
