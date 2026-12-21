# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Harness.Xref.Java.Syncer import Syncer as JavaSyncer
from Df.Harness.Xref.Js.Syncer import Syncer as JsSyncer
from Df.Harness.Xref.Python.Syncer import Syncer as PythonSyncer
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
class Engine:
	# @used-by :func:`agent_tools.xref.run_xref_check()`
	# @used-by :meth:`Df.Harness.Gate.XrefStagedGate.XrefStagedGate.verify()`
	# @used-by :meth:`Df.Harness.Gate.XrefWorktreeGate.XrefWorktreeGate.verify()`
	# @used-by :meth:`test_batch_worktree_lander.BatchWorktreeLanderTests.test_01_batch_land_resolves_shared_xref_overlap_runs_single_suite_tags_both_tips_and_passes_close_verifier()`
	# @used-by :meth:`test_df_harness_s11_wave2b.DfHarnessS11Wave2bTests.test_tdd_and_xref_classes()`
	# @used-by :meth:`test_df_harness_s11_wave2b_xref.DfHarnessS11Wave2bXrefTests.test_python_xref_classes_and_engine_roundtrip()`
	def __init__(self, repo_root: Path | str) -> None:
		self.__repo_root = Path(repo_root).resolve()
	# @used-by :func:`agent_tools.xref.run_xref_check()`
	# @used-by :meth:`Df.Harness.Gate.XrefStagedGate.XrefStagedGate.verify()`
	# @used-by :meth:`Df.Harness.Gate.XrefWorktreeGate.XrefWorktreeGate.verify()`
	# @used-by :meth:`test_batch_worktree_lander.BatchWorktreeLanderTests.test_01_batch_land_resolves_shared_xref_overlap_runs_single_suite_tags_both_tips_and_passes_close_verifier()`
	# @used-by :meth:`test_df_harness_s11_wave2b.DfHarnessS11Wave2bTests.test_tdd_and_xref_classes()`
	# @used-by :meth:`test_df_harness_s11_wave2b_xref.DfHarnessS11Wave2bXrefTests.test_python_xref_classes_and_engine_roundtrip()`
	def check(self, *, lang: str='all', files: list[str] | None=None, overrides_map: dict[str, str] | None=None) -> dict:
		runners = {'java': JavaSyncer.check_repo, 'js': JsSyncer.check_repo, 'python': PythonSyncer.check_repo}
		file_count, issues = (0, [])
		for name in Engine.__selected_langs(lang):
			sub = runners[name](self.__repo_root, files=files, overrides_map=overrides_map)
			file_count += int(sub.get('file_count', 0))
			issues.extend(sub.get('issues') or ())
		return {'file_count': file_count, 'issue_count': len(issues), 'issues': issues, 'lang': lang, 'repo': self.__repo_root.as_posix(), 'valid': not issues}
	# @used-by :meth:`Engine.check()`
	# @used-by :meth:`Engine.sync_repo()`
	@staticmethod
	def __selected_langs(lang: str) -> tuple[str, ...]:
		norm = str(lang or 'all').strip().lower()
		if 'all' == norm:
			r: tuple[str, ...] = ('python', 'js', 'java')
		elif norm in ('javascript', 'js', 'ts', 'typescript'):
			r = ('js',)
		elif norm in ('java', 'python'):
			r = (norm,)
		else:
			r = ()
		return r
	# @used-by :func:`agent_tools.xref.format_xref_text()`
	# @used-by :meth:`test_df_harness_s11_wave2b_xref.DfHarnessS11Wave2bXrefTests.test_python_xref_classes_and_engine_roundtrip()`
	# @used-by :meth:`test_wave3_xref_and_worktree_guard.Wave3XrefAndWorktreeGuardTests.test_02_xref_stdlib_sphinx_diagnostic_in_check_and_no_silent_erasure_in_sync()`
	@staticmethod
	def format_text(res: dict) -> str:
		lines = [f"xref ({res.get('lang', 'all')}): valid={res.get('valid')} files={res.get('file_count', 0)} issues={res.get('issue_count', 0)}"]
		lines.extend((f'  - {issue}' for issue in (res.get('issues') or ())[:50]))
		# 2026-12-20 "Support Python data-model Xref edges and linked-worktree full-suite guard": https://github.com/dmitry-ai/harness/issues/796
		lines.extend((f'  ! {warn}' for warn in (res.get('warnings') or ())[:50]))
		lines.extend((f'  * {changed}' for changed in (res.get('changed_files') or ())[:50]))
		return '\n'.join(lines) + '\n'
	# @used-by :func:`agent_tools.xref.run_xref_sync()`
	# @used-by :meth:`Df.Harness.Git.BatchWorktreeLander.BatchWorktreeLander.__sync_combined_xref()`
	# @used-by :meth:`test_batch_worktree_lander.BatchWorktreeLanderTests.test_01_batch_land_resolves_shared_xref_overlap_runs_single_suite_tags_both_tips_and_passes_close_verifier()`
	# @used-by :meth:`test_df_harness_s11_wave2b_xref_cov.DfHarnessS11Wave2bXrefCovTests.test_java_xref_covers_enums_anon_classes_overrides_and_external_tags()`
	# @used-by :meth:`test_df_harness_s11_wave2b_xref_cov.DfHarnessS11Wave2bXrefCovTests.test_js_xref_covers_classes_arrows_templates_imports_and_sync()`
	# @used-by :meth:`test_df_harness_s11_wave2b_xref_cov.DfHarnessS11Wave2bXrefCovTests.test_python_xref_covers_all_exports_with_overrides_and_stdlib_tags()`
	# @used-by :meth:`test_wave3_xref_and_worktree_guard.Wave3XrefAndWorktreeGuardTests.test_01_xref_dataclass_post_init_init_subclass_set_name_and_property_accessors()`
	# @used-by :meth:`test_wave3_xref_and_worktree_guard.Wave3XrefAndWorktreeGuardTests.test_02_xref_stdlib_sphinx_diagnostic_in_check_and_no_silent_erasure_in_sync()`
	@staticmethod
	def sync_repo(repo: Path, *, lang: str='all', apply: bool=True, files: list[str] | None=None) -> dict:
		runners = {'java': JavaSyncer, 'js': JsSyncer, 'python': PythonSyncer}
		root = Path(repo).resolve()
		# 2026-12-20 "Support Python data-model Xref edges and linked-worktree full-suite guard": https://github.com/dmitry-ai/harness/issues/796
		file_count, changed, warnings = (0, [], [])
		for name in Engine.__selected_langs(lang):
			sub = runners[name](root).sync(apply=apply, files=files)
			file_count += int(sub.get('file_count', 0))
			changed.extend(sub.get('changed_files') or ())
			warnings.extend(sub.get('warnings') or ())
		return {'applied': apply, 'changed_count': len(changed), 'changed_files': changed, 'file_count': file_count, 'lang': lang, 'repo': root.as_posix(), 'valid': True, 'warnings': warnings}
