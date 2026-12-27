# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
# 2026-12-26 "Migrate remaining per-file git show callers to GitBatchBlobReader": https://github.com/dmitry-ai/harness/issues/961
from Df.Core.Git.GitBatchBlobReader import GitBatchBlobReader
from Df.Core.lib.git import df_git_read_text
from Df.Harness.Gate.XrefChecker import XrefChecker
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
class XrefWorktreeGate:
	# @used-by :func:`agent_tools.xref_gate.verify_worktree_xref_changes()`
	# @used-by tests/1–20/19.py::T19::t5
	# @used-by tests/1–20/6.py::T6::t9
	# @used-by tests/21–40/21.py::T21::t10
	# @used-by tests/21–40/21.py::T21::t8
	# @used-by tests/81–100/85.py::T85::t5
	def __init__(self, wt_path: Path, target_branch: str, *, strict: bool=False) -> None:
		self.__wt = Path(wt_path).resolve()
		self.__target_branch = target_branch
		self.__strict = strict
	# 2026-12-25 "Remove XREF_METHOD_COLLISION from Tier-0 and route self-hosted Xref worktree gates": https://github.com/dmitry-ai/harness/issues/916
	# @used-by :meth:`XrefWorktreeGate.verify()`
	def __git_changed_paths(self) -> list[str]:
		raw = df_git_read_text(self.__wt, 'diff', '--name-only', '--diff-filter=ACMRD', f'{self.__target_branch}...HEAD') or ''
		return sorted({ln.strip().replace('\\', '/') for ln in raw.splitlines() if ln.strip()})
	# 2026-12-25 "Remove XREF_METHOD_COLLISION from Tier-0 and route self-hosted Xref worktree gates": https://github.com/dmitry-ai/harness/issues/916
	# @used-by :func:`agent_tools.xref_gate.verify_worktree_xref_changes()`
	# @used-by tests/1–20/19.py::T19::t5
	# @used-by tests/1–20/6.py::T6::t9
	# @used-by tests/21–40/21.py::T21::t10
	# @used-by tests/21–40/21.py::T21::t8
	# @used-by tests/81–100/85.py::T85::t5
	def verify(self) -> list[str]:
		changed = self.__git_changed_paths()
		changed_set = set(changed)
		self_hosted = XrefChecker.has_xref_engine_paths(changed_set)
		# 2026-12-27 "Ratcheted PHP Xref verification": https://github.com/dmitry-ai/harness/issues/1066
		langs = sorted(XrefChecker.LANG_EXTS) if self_hosted else sorted({lg for rel in changed for lg in (XrefChecker.lang_for_rel(rel),) if None is not lg})
		errs: list[str] = []
		if langs and (self.__strict or XrefChecker.is_governed_repo(self.__wt, changed)):
			for lang in langs:
				if self.__strict or XrefChecker.is_repo_lang_synced(self.__wt, lang, changed_set):
					res = XrefChecker.run_repo_check(self.__wt, lang=lang, self_hosted=self_hosted)
					errs.extend((XrefChecker.format_error(e) for e in res['issues']))
				else:
					cur_texts = {rel: (self.__wt / rel).read_text(encoding='utf-8', errors='replace') for rel in changed if lang == XrefChecker.lang_for_rel(rel) and (self.__wt / rel).is_file()}
					# 2026-12-26 "Migrate remaining per-file git show callers to GitBatchBlobReader": https://github.com/dmitry-ai/harness/issues/961
					base_texts = GitBatchBlobReader.read_batch_text(self.__wt, [f'{self.__target_branch}:{p}' for p in cur_texts]) if cur_texts else {}
					errs.extend(XrefChecker.verify_legacy_changed_files(self.__wt, lang, list(cur_texts), cur_texts, lambda _r, p: base_texts.get(f'{self.__target_branch}:{p}')))
		return errs
