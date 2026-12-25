# 2026-11-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import Any
from Df.Harness.Grounding.Doc5RequirementChecker import Doc5RequirementChecker
from Df.Harness.Grounding.HeadingTreeParser import HeadingTreeParser
from Df.Harness.Grounding.MixedTurnProblemSchema import MixedTurnProblemSchema
from Df.Harness.Grounding.StandaloneProblemSchema import StandaloneProblemSchema
from Df.Harness.lib.path_resolve import dfh_project_paths
from agent_tools.platforms import adapter
import json
import os
import subprocess
import sys
import tempfile
_NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
# 2026-11-27 "Reorganize Harness scripts into single-class Mage2Pro modules": https://github.com/dmitry-ai/harness/issues/338
# 2026-11-28 "Implement hierarchical mixed-turn DOC-5 parser and problem-issue specification": https://github.com/dmitry-ai/harness/issues/428
# @used-by :mod:`agent_tools.doc5_replay_audit`
class Doc5ReplayAuditor:
	ANSWER_GATE_PATHS = frozenset({
		# 2026-12-14 "Implement acyclic Arch proxy enforcement for read-only paradigm invariants and contrast replay": https://github.com/dmitry-ai/harness/issues/724
		'scripts/Df/Harness/Arch/Evaluator.py',
		'scripts/Df/Harness/Arch/MarkdownArchProposalSpecification.py',
		'scripts/Df/Harness/Arch/ParadigmInvariantSpecification.py',
		'scripts/Df/Harness/Arch/ReadOnlyTurnSpecification.py',
		'scripts/Df/Harness/Arch/RegressionGenealogySpecification.py',
		'scripts/Df/Harness/Arch/ResponseUnitDigestSpecification.py',
		'scripts/Df/Harness/Arch/SpecValidator.py',
		'scripts/Df/Harness/Arch/TriageIssuePolicy.py',
		'scripts/Df/Harness/Arch/TriggerClassifier.py',
		'scripts/Df/Harness/Gate/AnswerChecksGate.py',
		'scripts/Df/Harness/Grounding/CandidateAdmissibilitySpecification.py',
		'scripts/Df/Harness/Grounding/CandidateItemParser.py',
		'scripts/Df/Harness/Grounding/CliCommandAuditor.py',
		'scripts/Df/Harness/Grounding/CliOutputJsonParser.py',
		# 2026-12-21 "Implement conditional one-line clean companion tracks and Command-Line Hygiene audit": https://github.com/dmitry-ai/harness/issues/808
		'scripts/Df/Harness/Grounding/CommandHygieneAuditSpecification.py',
		'scripts/Df/Harness/Grounding/DfAnalysisValidator.py',
		'scripts/Df/Harness/Grounding/Doc5ContextDetector.py',
		'scripts/Df/Harness/Grounding/Doc5ReplayAuditor.py',
		'scripts/Df/Harness/Grounding/Doc5RequirementChecker.py',
		'scripts/Df/Harness/Grounding/EpistemicRegimeSpecification.py',
		'scripts/Df/Harness/Grounding/EvidenceBundleIngestor.py',
		'scripts/Df/Harness/Grounding/HeadingNode.py',
		# 2026-12-07 "Wire heading_numbering gate across Harness completion pipelines with fixture migration": https://github.com/dmitry-ai/harness/issues/586
		'scripts/Df/Harness/Grounding/HeadingNumberingEvaluator.py',
		'scripts/Df/Harness/Grounding/HeadingNumberingSpecification.py',
		'scripts/Df/Harness/Grounding/HeadingTreeParser.py',
		# 2026-12-14 "Enforce HypothesisCoverageSpec traceability and multi-issue problem metadata": https://github.com/dmitry-ai/harness/issues/455
		'scripts/Df/Harness/Grounding/HypothesisCoverageSpecification.py',
		'scripts/Df/Harness/Grounding/LocalSourceAuditor.py',
		'scripts/Df/Harness/Grounding/MixedTurnProblemSchema.py',
		'scripts/Df/Harness/Grounding/ProbabilityClaimChecker.py',
		'scripts/Df/Harness/Grounding/ProblemIssueSpecification.py',
		# 2026-11-28 "Wire ProblemReportEvaluator into answer-check, answer-prepare, Stop Gate, TurnAuditor, and CrashAuditor": https://github.com/dmitry-ai/harness/issues/430
		'scripts/Df/Harness/Grounding/ProblemReportEvaluator.py',
		'scripts/Df/Harness/Grounding/ProblemTrackAuditor.py',
		'scripts/Df/Harness/Grounding/ResponseAuditor.py',
		'scripts/Df/Harness/Grounding/ScatterBannerAuditor.py',
		'scripts/Df/Harness/Grounding/StandaloneProblemSchema.py',
		'scripts/Df/Harness/Hook/VerificationObserver.py',
		'scripts/Df/Harness/lib/grounding_md.py',
		'scripts/Df/Harness/lib/hook_verif_ops.py',
		# 2026-12-14 "Enforce HypothesisCoverageSpec traceability and multi-issue problem metadata": https://github.com/dmitry-ai/harness/issues/455
		'scripts/Df/Harness/lib/problem_issue_urls.py',
		'scripts/agent_tools/cli_command_grounding.py',
		'scripts/agent_tools/cli_output_json.py',
		'scripts/agent_tools/doc5_context.py',
		'scripts/agent_tools/doc5_replay_audit.py',
		'scripts/agent_tools/gates/answer_checks.py',
		'scripts/agent_tools/problem_tracks.py',
		'scripts/agent_tools/response_grounding.py',
		'scripts/agent_tools/statements.py',
		'scripts/agent_tools/verification_observability.py',
	})
	# @used-by :func:`agent_tools.doc5_replay_audit.verify_worktree_answer_gate_corpus()`
	# @used-by :meth:`test_df_harness_s11_final_338.DfHarnessS11Final338Tests.test_doc5_replay_auditor_saved_turns_and_worktree_verify()`
	def __init__(self, wt_path: Path, target_branch: str, *, subprocess_runner=None) -> None:
		self.__wt_path = Path(wt_path)
		self.__target_branch = target_branch
		self.__subprocess_runner = subprocess_runner
	# 2026-12-14 "Implement acyclic Arch proxy enforcement for read-only paradigm invariants and contrast replay": https://github.com/dmitry-ai/harness/issues/724
	# @used-by :meth:`Doc5ReplayAuditor.audit_contrast_corpus()`
	@staticmethod
	def __audit_one_contrast(path: Path, ws_root: Path) -> dict[str, Any]:
		data = json.loads(path.read_text(encoding='utf-8'))
		name = str(data.get('name') or path.stem)
		expected_valid = bool(data.get('expected_valid'))
		errs = Doc5ReplayAuditor.__run_contrast_checks(data, ws_root)
		actual_valid = not errs
		joined = '\n'.join(errs)
		missing = [str(sub) for sub in (data.get('expected_error_substrings') or ()) if str(sub) not in joined]
		matched = (expected_valid == actual_valid) and (not missing)
		return {'name': name, 'file': path.name, 'expected_valid': expected_valid, 'actual_valid': actual_valid, 'missing_substrings': missing, 'errors': errs, 'matched': matched}
	# @used-by :meth:`Doc5ReplayAuditor.audit_corpus()`
	@staticmethod
	def __audit_one_fixture(path: Path, tmp_dir: Path, checker_fn) -> dict[str, Any]:
		data = json.loads(path.read_text(encoding='utf-8'))
		name = str(data.get('name') or path.stem)
		expected = bool(data.get('expected_doc5'))
		case_dir = tmp_dir / path.stem
		case_dir.mkdir(parents=True, exist_ok=True)
		local_repo = str(data.get('local_repo') or '').strip()
		if local_repo:
			git_dir = case_dir / '.git'
			git_dir.mkdir(parents=True, exist_ok=True)
			(git_dir / 'config').write_text(f'[remote "origin"]\n\turl = https://github.com/{local_repo}.git\n', encoding='utf-8')
		tx = case_dir / 'transcript.jsonl'
		tx.write_text(''.join((json.dumps(row, ensure_ascii=False) + '\n' for row in data.get('rows') or ())), encoding='utf-8')
		turn = {'turn_id': f'fixture-{name}', 'start_step': 0, 'requests': [str(data.get('request') or '')], 'issue_actions': list(data.get('issue_actions') or ())}
		actual = bool(checker_fn({'root': case_dir, 'turn': turn, 'native': {'source_file': str(tx)}}))
		return {'name': name, 'file': path.name, 'expected': expected, 'actual': actual, 'matched': expected == actual}
	# @used-by :meth:`Doc5ReplayAuditor.verify_worktree()`
	@staticmethod
	def __changed_files_in_worktree(wt_path: Path, target_branch: str) -> list[str]:
		proc = subprocess.run(['git', '--no-optional-locks', '-C', str(wt_path), 'diff', '--name-only', f'{target_branch}..HEAD'], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=15, creationflags=_NO_WINDOW, check=False)
		return [ln.strip().replace('\\', '/') for ln in proc.stdout.splitlines() if ln.strip()] if 0 == proc.returncode else []
	# @used-by :meth:`Doc5ReplayAuditor.__load_saved_turn_entry()`
	# @used-by :meth:`test_problem_report_governance.ProblemReportGovernanceTests.test_cli_description_exclusion_blocker_detection_and_lazy_answer_gate()`
	@staticmethod
	def __is_problem_response(state: dict[str, Any]) -> bool:
		rf = str((state.get('prepared') or {}).get('response_file') or '').strip()
		r = False
		if rf:
			p = Path(rf)
			if p.is_file():
				try:
					roots = HeadingTreeParser(p.read_text(encoding='utf-8', errors='replace')).parse()
					r = MixedTurnProblemSchema.has_mixed_sections(roots) or StandaloneProblemSchema.has_any_problem_block(roots)
				except OSError:
					r = False
		return r
	# @used-by :meth:`Doc5ReplayAuditor.audit_saved_turns()`
	@staticmethod
	def __load_saved_turn_entry(root_p: Path, state_file: Path) -> dict[str, Any] | None:
		r: dict[str, Any] | None = None
		try:
			state = json.loads(state_file.read_text(encoding='utf-8'))
		except (OSError, ValueError):
			state = None
		if isinstance(state, dict) and 'delivered' == state.get('status') and state.get('conversation_id') and (not Doc5ReplayAuditor.__is_problem_response(state)):
			try:
				native = adapter(state.get('platform')).native_answers(root_p, str(state['conversation_id']), backend=state.get('native_backend'))
			except (FileNotFoundError, OSError, ValueError):
				native = None
			if isinstance(native, dict):
				turn_obj = Doc5ReplayAuditor.__match_native_turn(native, state)
				if None is not turn_obj:
					r = {'key': str(state.get('key') or state_file.stem), 'turn': turn_obj, 'native': native}
		return r
	# @used-by :meth:`Doc5ReplayAuditor.__load_saved_turn_entry()`
	@staticmethod
	def __match_native_turn(native: dict[str, Any], state: dict[str, Any]) -> dict[str, Any] | None:
		turns = [t for t in (native.get('turns') or ()) if isinstance(t, dict)]
		tid = str(state.get('native_turn_id') or '').strip()
		r: dict[str, Any] | None = None
		for t in turns:
			if tid and tid == str(t.get('turn_id') or ''):
				r = t
				break
		if None is r and 1 == len(turns):
			r = turns[0]
		return r
	# @used-by :meth:`Doc5ReplayAuditor.audit_corpus()`
	# @used-by :meth:`Doc5ReplayAuditor.audit_saved_turns()`
	@staticmethod
	def __resolve_checker(checker_fn):
		return checker_fn if None is not checker_fn else (lambda ctx: Doc5RequirementChecker(ctx).is_required())
	# 2026-12-14 "Implement acyclic Arch proxy enforcement for read-only paradigm invariants and contrast replay": https://github.com/dmitry-ai/harness/issues/724
	# @used-by :meth:`Doc5ReplayAuditor.__audit_one_contrast()`
	@staticmethod
	def __run_contrast_checks(data: dict[str, Any], ws_root: Path) -> list[str]:
		from Df.Harness.Grounding.DfAnalysisValidator import DfAnalysisValidator
		resp = str(data.get('response') or '')
		mode = str(data.get('mode') or 'auto')
		reqs = [str(x) for x in (data.get('requests') or ())]
		raw_tctx = data.get('turn_context') if isinstance(data.get('turn_context'), dict) else {}
		tctx = raw_tctx if 'root' in raw_tctx else {**raw_tctx, 'root': str(ws_root)}
		errs = DfAnalysisValidator(resp, mode=mode, requests=reqs, turn_context=tctx).validate(include_scatter_banner=bool(data.get('include_scatter_banner', True)))
		if bool(data.get('check_arch')):
			from Df.Harness.Arch.Evaluator import Evaluator
			ro_turn = {'turn_id': 'ag-contrast-ro', 'touched_files': [], 'issue_first_events': [], 'tdd_events': []}
			arch_res = Evaluator().evaluate_response(ws_root, ro_turn, resp, conversation_id='contrast-cid', turn_state={'key': 'contrast-ro'})
			errs.extend(arch_res['violations'])
		return errs
	# 2026-12-14 "Implement acyclic Arch proxy enforcement for read-only paradigm invariants and contrast replay": https://github.com/dmitry-ai/harness/issues/724
	# @used-by :meth:`Doc5ReplayAuditor.audit_worktree_corpora()`
	# @used-by :meth:`test_paradigm_proxy_and_contrast_corpus.ParadigmProxyAndContrastCorpusTests.test_04_doc5_replay_auditor_contrast_corpus_and_single_subprocess()`
	@staticmethod
	def audit_contrast_corpus(fixtures_dir: Path | str) -> dict[str, Any]:
		root = Path(fixtures_dir).resolve()
		files = sorted(root.glob('*.json')) if root.is_dir() else []
		ws_root = Path(Path.cwd().anchor) / '__df_contrast_isolated_ws__'
		results = [Doc5ReplayAuditor.__audit_one_contrast(fpath, ws_root) for fpath in files]
		failures = [x['file'] for x in results if not x['matched']]
		return {'valid': (0 < len(results)) and (not failures), 'checked': len(results), 'failures': failures, 'results': results}
	# @used-by :func:`agent_tools.doc5_replay_audit.audit_feature_turn_corpus()`
	# @used-by :meth:`Doc5ReplayAuditor.audit_worktree_corpora()`
	# @used-by :meth:`test_df_harness_s11_final_338.DfHarnessS11Final338Tests.test_doc5_replay_auditor_corpus_and_subprocess()`
	# @used-by :meth:`test_turn_issue_disclosure.TurnIssueDisclosureTests.test_doc5_requirement_checker_answer_check_prepare_failures_and_corpus_invariants()`
	@staticmethod
	def audit_corpus(fixtures_dir: Path | str, *, checker_fn=None) -> dict[str, Any]:
		root = Path(fixtures_dir).resolve()
		files = sorted(root.glob('*.json')) if root.is_dir() else []
		fn = Doc5ReplayAuditor.__resolve_checker(checker_fn)
		results: list[dict[str, Any]] = []
		with tempfile.TemporaryDirectory() as td:
			tmp_dir = Path(td)
			for fpath in files:
				results.append(Doc5ReplayAuditor.__audit_one_fixture(fpath, tmp_dir, fn))
		fps = [x['file'] for x in results if (not x['expected']) and x['actual']]
		fns = [x['file'] for x in results if x['expected'] and (not x['actual'])]
		return {'valid': (0 < len(results)) and (not fps) and (not fns), 'checked': len(results), 'false_positives': fps, 'false_negatives': fns, 'results': results}
	# @used-by :func:`agent_tools.doc5_replay_audit.audit_local_saved_turns()`
	# @used-by :meth:`test_df_harness_s11_final_338.DfHarnessS11Final338Tests.test_doc5_replay_auditor_saved_turns_and_worktree_verify()`
	@staticmethod
	def audit_saved_turns(project_root: Path | str, *, limit: int=20, checker_fn=None) -> dict[str, Any]:
		root_p = Path(project_root).resolve()
		turns_dir = dfh_project_paths(root_p, exact_root=True).turns_dir
		files = sorted((p for p in turns_dir.glob('*.json') if '-' not in p.stem), key=lambda p: p.stat().st_mtime, reverse=True) if turns_dir.is_dir() else []
		fn = Doc5ReplayAuditor.__resolve_checker(checker_fn)
		results: list[dict[str, Any]] = []
		for sf in files:
			if len(results) >= limit:
				break
			entry = Doc5ReplayAuditor.__load_saved_turn_entry(root_p, sf)
			if None is not entry:
				req = bool(fn({'root': root_p, 'turn': entry['turn'], 'native': entry['native']}))
				results.append({'turn_key': entry['key'], 'requires_doc5': req})
		fps = [x['turn_key'] for x in results if x['requires_doc5']]
		return {'valid': not fps, 'checked': len(results), 'false_positives': fps, 'results': results}
	# 2026-12-14 "Implement acyclic Arch proxy enforcement for read-only paradigm invariants and contrast replay": https://github.com/dmitry-ai/harness/issues/724
	# @used-by :meth:`Doc5ReplayAuditor.run_worktree_corpus_subprocess()`
	# @used-by :meth:`test_paradigm_proxy_and_contrast_corpus.ParadigmProxyAndContrastCorpusTests.test_07_three_small_doc5_tracks_contrast_error_surface_and_arch_gate_paths()`
	@staticmethod
	def audit_worktree_corpora(wt_path: Path | str, fixtures_dir: Path | str) -> dict[str, Any]:
		doc5 = Doc5ReplayAuditor.audit_corpus(fixtures_dir)
		contrast_dir = Path(wt_path).resolve() / 'tests/fixtures/df_analysis_contrast'
		if contrast_dir.is_dir():
			contrast = Doc5ReplayAuditor.audit_contrast_corpus(contrast_dir)
			doc5['contrast_corpus'] = contrast
			if not contrast['valid']:
				bad = ', '.join(contrast['failures'][:8]) or 'empty contrast corpus'
				doc5['error'] = f'df_analysis_contrast failures: {bad}'
			doc5['valid'] = bool(doc5['valid']) and bool(contrast['valid'])
		return doc5
	# 2026-12-14 "Implement acyclic Arch proxy enforcement for read-only paradigm invariants and contrast replay": https://github.com/dmitry-ai/harness/issues/724
	# @used-by :func:`agent_tools.doc5_replay_audit._run_worktree_corpus_subprocess()`
	# @used-by :meth:`Doc5ReplayAuditor.verify_worktree()`
	# @used-by :meth:`test_df_harness_s11_final_338.DfHarnessS11Final338Tests.test_doc5_replay_auditor_corpus_and_subprocess()`
	# @used-by :meth:`test_paradigm_proxy_and_contrast_corpus.ParadigmProxyAndContrastCorpusTests.test_04_doc5_replay_auditor_contrast_corpus_and_single_subprocess()`
	# @uses :meth:`Doc5ReplayAuditor.audit_worktree_corpora()`
	@staticmethod
	def run_worktree_corpus_subprocess(wt_path: Path, fixtures_dir: Path, *, timeout: float=120.0) -> dict[str, Any]:
		code = 'import json, sys; from pathlib import Path; sys.path.insert(0, sys.argv[1]); from Df.Harness.Grounding.Doc5ReplayAuditor import Doc5ReplayAuditor; print(json.dumps(Doc5ReplayAuditor.audit_worktree_corpora(Path(sys.argv[3]), Path(sys.argv[2]))))'
		env = {**os.environ, 'GIT_OPTIONAL_LOCKS': '0', 'PYTHONDONTWRITEBYTECODE': '1'}
		proc = subprocess.run([sys.executable, '-c', code, str(wt_path / 'scripts'), str(fixtures_dir), str(wt_path)], cwd=str(wt_path), env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=timeout, creationflags=_NO_WINDOW, check=False)
		lines = [ln.strip() for ln in (proc.stdout or '').splitlines() if ln.strip()]
		r: dict[str, Any] = {'valid': False, 'skipped': False, 'checked': 0, 'false_positives': [], 'false_negatives': [], 'error': (proc.stderr or proc.stdout or f'exit {proc.returncode}').strip()}
		if 0 == proc.returncode and lines:
			try:
				parsed = json.loads(lines[-1])
				if isinstance(parsed, dict):
					parsed.setdefault('skipped', False)
					r = parsed
			except ValueError:
				pass
		return r
	# @used-by :func:`agent_tools.doc5_replay_audit.verify_worktree_answer_gate_corpus()`
	# @used-by :meth:`test_df_harness_s11_final_338.DfHarnessS11Final338Tests.test_doc5_replay_auditor_saved_turns_and_worktree_verify()`
	def verify_worktree(self) -> dict[str, Any]:
		changed = set(Doc5ReplayAuditor.__changed_files_in_worktree(self.__wt_path, self.__target_branch))
		touched_gates = sorted(changed & Doc5ReplayAuditor.ANSWER_GATE_PATHS)
		fixtures_dir = self.__wt_path.resolve() / 'tests/fixtures/feature_turns'
		if (not touched_gates) or (not fixtures_dir.is_dir()):
			r: dict[str, Any] = {'valid': True, 'skipped': True, 'checked': 0, 'false_positives': [], 'false_negatives': [], 'touched_gates': touched_gates}
		else:
			runner = self.__subprocess_runner if None is not self.__subprocess_runner else Doc5ReplayAuditor.run_worktree_corpus_subprocess
			r = runner(self.__wt_path.resolve(), fixtures_dir)
			r['touched_gates'] = touched_gates
		return r
