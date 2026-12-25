# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Core.lib.git import df_git_read_text
from Df.Harness.Gate.XrefChecker import XrefChecker
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
class XrefWorktreeGate:
	# @used-by :func:`agent_tools.xref_gate.verify_worktree_xref_changes()`
	# @used-by :meth:`test_df_harness_s11_wave2b_gate.DfHarnessS11Wave2bGateTests.test_gate_staged_and_repo_checks()`
	# @used-by :meth:`test_tier0_symbol_contract_verifier.Tier0SymbolContractVerifierTests.test_06_self_hosted_xref_gates_route_engine_edits_and_clean_rollout_commits()`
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
	# @used-by :meth:`test_df_harness_s11_wave2b_gate.DfHarnessS11Wave2bGateTests.test_gate_staged_and_repo_checks()`
	# @used-by :meth:`test_tier0_symbol_contract_verifier.Tier0SymbolContractVerifierTests.test_06_self_hosted_xref_gates_route_engine_edits_and_clean_rollout_commits()`
	def verify(self) -> list[str]:
		changed = self.__git_changed_paths()
		changed_set = set(changed)
		self_hosted = XrefChecker.has_xref_engine_paths(changed_set)
		langs = ['java', 'js', 'python'] if self_hosted else sorted({lg for rel in changed for lg in (XrefChecker.lang_for_rel(rel),) if None is not lg})
		errs: list[str] = []
		if langs and (self.__strict or XrefChecker.is_governed_repo(self.__wt, changed)):
			for lang in langs:
				if self.__strict or XrefChecker.is_repo_lang_synced(self.__wt, lang, changed_set):
					res = XrefChecker.run_repo_check(self.__wt, lang=lang, self_hosted=self_hosted)
					errs.extend((XrefChecker.format_error(e) for e in res['issues']))
				else:
					cur_texts = {rel: (self.__wt / rel).read_text(encoding='utf-8', errors='replace') for rel in changed if lang == XrefChecker.lang_for_rel(rel) and (self.__wt / rel).is_file()}
					errs.extend(XrefChecker.verify_legacy_changed_files(self.__wt, lang, list(cur_texts), cur_texts, lambda r, p: df_git_read_text(r, 'show', f'{self.__target_branch}:{p}')))
		return errs
