# 2026-12-08 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-08 "Implement worktree single-pass audit, factual claim verifier, and ADR precedent store": https://github.com/dmitry-ai/harness/issues/613
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
_NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
_PARENT_ID = '11111111-1111-4111-8111-111111111111'
_PARENT_ID_2 = '33333333-3333-4333-8333-333333333333'
_REVIEWER_ID = '22222222-2222-4222-8222-222222222222'
_ISSUE_URL = 'https://github.com/dmitry-ai/harness/issues/608'
# @used-by :func:`_init_git_repo()`
# @used-by :meth:`ArchWorktreeClaimsAndAdrPrecedentsTests.test_01_factual_claim_verifier_ast_symbols_imports_and_sloc_ratchet()`
# @used-by :meth:`ArchWorktreeClaimsAndAdrPrecedentsTests.test_02a_worktree_policy_cap_and_staged_commit_guard()`
# @used-by :meth:`ArchWorktreeClaimsAndAdrPrecedentsTests.test_02b_worktree_policy_never_shadows_design_and_tracks_post_allow()`
def _git(cwd: Path, *args: str) -> str:
	proc = subprocess.run(['git', '-C', str(cwd), *args], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=30, check=False, creationflags=_NO_WINDOW)
	if 0 != proc.returncode:
		raise AssertionError(f'git {args} failed: {proc.stdout}\n{proc.stderr}')
	return proc.stdout.strip()
# @used-by :meth:`ArchWorktreeClaimsAndAdrPrecedentsTests.test_01_factual_claim_verifier_ast_symbols_imports_and_sloc_ratchet()`
# @used-by :meth:`ArchWorktreeClaimsAndAdrPrecedentsTests.test_02a_worktree_policy_cap_and_staged_commit_guard()`
# @used-by :meth:`ArchWorktreeClaimsAndAdrPrecedentsTests.test_02b_worktree_policy_never_shadows_design_and_tracks_post_allow()`
def _init_git_repo(repo: Path) -> None:
	repo.mkdir(parents=True, exist_ok=True)
	_git(repo, 'init', '-b', 'main')
	_git(repo, 'config', 'user.email', 'test@example.com')
	_git(repo, 'config', 'user.name', 'Test User')
	_git(repo, 'remote', 'add', 'origin', 'https://github.com/dmitry-ai/harness.git')
	(repo / 'README.md').write_text('seed\n', encoding='utf-8')
	_git(repo, 'add', 'README.md')
	_git(repo, 'commit', '-m', 'seed')
# @used-by :meth:`ArchWorktreeClaimsAndAdrPrecedentsTests.test_02a_worktree_policy_cap_and_staged_commit_guard()`
# @used-by :meth:`ArchWorktreeClaimsAndAdrPrecedentsTests.test_02b_worktree_policy_never_shadows_design_and_tracks_post_allow()`
# @used-by :meth:`ArchWorktreeClaimsAndAdrPrecedentsTests.test_03_unified_worktree_code_diff_with_spec_runs_full_design_invariants_and_satisfies_proxy()`
# @used-by :meth:`ArchWorktreeClaimsAndAdrPrecedentsTests.test_04b_post_round2_normative_escalation_and_adr_unblock_lifecycle()`
# @used-by :meth:`ArchWorktreeClaimsAndAdrPrecedentsTests.test_05_cli_commands_registration_and_protocol_parity()`
def _record_verdict(proj: Path, pkg_rel: str, pkg_sha: str, *, result: str, findings: list[dict], outcome: str='grounded', participants_ok: bool=True, reviewer_id: str=_REVIEWER_ID, parent_id: str=_PARENT_ID) -> dict:
	from Df.Harness.Arch.ReviewStore import ReviewStore
	verdict = {'schema_version': 1, 'review_mode': 'falsifier', 'package': pkg_rel, 'package_sha256': pkg_sha, 'result': result, 'summary': f'Verdict {result}', 'pattern_checks': [{'pattern': 'Strategy', 'category': 'Behavioral', 'participants_verified': participants_ok, 'overengineering_risk': 'low' if 'approved' == result else 'high', 'outcome': outcome, 'evidence': 'Checked module.'}], 'findings': findings}
	raw = json.dumps(verdict).encode('utf-8')
	proof = {'final_response_sha256': hashlib.sha256(raw).hexdigest(), 'proof': 'stub-proof'}
	return ReviewStore(proj, auth_fn=lambda *a, **kw: proof).record_review(raw, parent_id=parent_id, reviewer_id=reviewer_id)
# @used-by :meth:`ArchWorktreeClaimsAndAdrPrecedentsTests.test_02a_worktree_policy_cap_and_staged_commit_guard()`
# @used-by :meth:`ArchWorktreeClaimsAndAdrPrecedentsTests.test_02b_worktree_policy_never_shadows_design_and_tracks_post_allow()`
# @used-by :meth:`ArchWorktreeClaimsAndAdrPrecedentsTests.test_03_unified_worktree_code_diff_with_spec_runs_full_design_invariants_and_satisfies_proxy()`
# @used-by :meth:`ArchWorktreeClaimsAndAdrPrecedentsTests.test_04b_post_round2_normative_escalation_and_adr_unblock_lifecycle()`
# @used-by :meth:`ArchWorktreeClaimsAndAdrPrecedentsTests.test_05_cli_commands_registration_and_protocol_parity()`
def _strategy_spec(participants: str, extra: str='', collab: str='Engine delegates checks to policy.') -> str:
	return f'- **Pattern:** Strategy\n- **Category:** Behavioral\n- **Intent:** Encapsulate policy decisions.\n- **Participants:** {participants}\n- **Collaboration:** {collab}\n- **Consequences:** Decoupled verification.\n{extra}'
class ArchWorktreeClaimsAndAdrPrecedentsTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_factual_claim_verifier_ast_symbols_imports_and_sloc_ratchet(self) -> None:
		from Df.Harness.Arch.FactualClaimVerifier import FactualClaimVerifier
		with tempfile.TemporaryDirectory() as td:
			repo = Path(td).resolve() / 'repo'
			_init_git_repo(repo)
			mod = repo / 'src/engine.py'
			mod.parent.mkdir(parents=True)
			mod.write_text('import json\nfrom Df.Harness.lib.code_size_ops import dfh_analyze_python_source\nTOP_CONST = 1\nclass Engine:\n\tdef run(self):\n\t\treturn json.dumps({})\n', encoding='utf-8')
			self.assertTrue(FactualClaimVerifier.verify(repo, 'src/engine.py', claim='symbol_exists', symbol='Engine.run')['verified'])
			self.assertTrue(FactualClaimVerifier.verify(repo, 'src/engine.py', claim='symbol_exists', symbol='TOP_CONST')['verified'])
			self.assertFalse(FactualClaimVerifier.verify(repo, 'src/engine.py', claim='symbol_exists', symbol='Engine.missing')['verified'])
			self.assertTrue(FactualClaimVerifier.verify(repo, 'src/engine.py', claim='import_exists', symbol='Df.Harness.lib.code_size_ops')['verified'])
			self.assertFalse(FactualClaimVerifier.verify(repo, 'src/engine.py', claim='import_exists', symbol='Df.Harness.Gate.PreToolRegistry')['verified'])
			self.assertTrue(FactualClaimVerifier.verify(repo, 'src/engine.py', claim='sloc_budget')['verified'])
			self.assertFalse(FactualClaimVerifier.verify(repo, 'src/engine.py', claim='sloc_budget', limit=2)['verified'])
			big = repo / 'src/legacy_big.py'
			big.write_text('def f():\n' + ''.join((f'\tx{i} = {i}\n' for i in range(25))) + '\treturn x0\n', encoding='utf-8')
			self.assertFalse(FactualClaimVerifier.verify(repo, 'src/legacy_big.py', claim='sloc_budget')['verified'])
			_git(repo, 'add', 'src/legacy_big.py')
			_git(repo, 'commit', '-m', 'legacy')
			self.assertTrue(FactualClaimVerifier.verify(repo, 'src/legacy_big.py', claim='sloc_budget')['verified'])
		proc = subprocess.run([sys.executable, '-c', f'import sys; sys.path.insert(0, {str(SCRIPTS)!r}); import Df.Harness.Arch.FactualClaimVerifier; assert not any(m.startswith("Df.Harness.Gate") for m in sys.modules)'], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=30, check=False, creationflags=_NO_WINDOW)
		self.assertEqual(0, proc.returncode, proc.stderr)
	# @used-by :mod:`unittest`
	def test_02a_worktree_policy_cap_and_staged_commit_guard(self) -> None:
		from Df.Harness.Arch.Enforcement import Enforcement
		from Df.Harness.Arch.ReviewStore import ReviewStore
		from Df.Harness.Arch.WorktreeAuditPolicy import WorktreeAuditPolicy
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			repo = base / 'repo'
			_init_git_repo(repo)
			wt = base / 'wt-task'
			_git(repo, 'worktree', 'add', '-b', 'task/demo', str(wt))
			self.assertTrue(WorktreeAuditPolicy.is_linked_worktree(wt))
			self.assertFalse(WorktreeAuditPolicy.is_linked_worktree(repo))
			self.assertFalse(WorktreeAuditPolicy.tracker_path(wt).is_relative_to(wt))
			hist_prep = ReviewStore.prepare_package(repo, _PARENT_ID, kind='design', spec_text=_strategy_spec('`src/old.py` (`OldOnly`)'), repo=repo, issue_url='https://github.com/dmitry-ai/harness/issues/100')
			_record_verdict(repo, hist_prep['package'], hist_prep['package_sha256'], result='approved', findings=[])
			payload = {'conversationId': _PARENT_ID, 'cwd': str(wt), 'enforce_arch_audit': True}
			for idx in range(1, 9):
				code = f'class Mod{idx}:\n\tdef run(self):\n\t\treturn {idx}\n'
				self.assertIsNone(Enforcement.evaluate_pre_tool_use('write_file', {'Path': str(wt / f'src/mod_{idx}.py'), 'Content': code}, payload))
				WorktreeAuditPolicy.record_allowed_worktree_edit(wt, f'src/mod_{idx}.py')
			err9 = Enforcement.evaluate_pre_tool_use('write_file', {'Path': str(wt / 'src/mod_9.py'), 'Content': 'class Mod9:\n\tpass\n'}, payload)
			self.assertIn('Worktree single-pass edit budget exceeded', err9 or '')
			f1 = wt / 'src/mod_1.py'
			f1.parent.mkdir(parents=True, exist_ok=True)
			f1.write_text('class Mod1:\n\tdef run(self):\n\t\treturn 1\n', encoding='utf-8')
			staged_errs = Enforcement().verify_staged(wt, ['src/mod_1.py'], use_index=False, strict=True, conversation_id=_PARENT_ID)
			self.assertTrue(any(('ARCH-AUDIT-GATE' in e for e in staged_errs)))
	# @used-by :mod:`unittest`
	def test_02b_worktree_policy_never_shadows_design_and_tracks_post_allow(self) -> None:
		from Df.Harness.Arch.DesignProxyEvaluator import DesignProxyEvaluator
		from Df.Harness.Arch.Enforcement import Enforcement
		from Df.Harness.Arch.ReviewStore import ReviewStore
		from Df.Harness.Arch.WorktreeAuditPolicy import WorktreeAuditPolicy
		from Df.Harness.Gate.PreToolRegistry import PreToolRegistry
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			repo = base / 'repo'
			_init_git_repo(repo)
			gov_prep = ReviewStore.prepare_package(repo, _PARENT_ID, kind='design', spec_text=_strategy_spec('`src/allowed.py` (`Allowed`)'), repo=repo, issue_url=_ISSUE_URL)
			_record_verdict(repo, gov_prep['package'], gov_prep['package_sha256'], result='approved', findings=[])
			wt = base / 'wt-gov'
			_git(repo, 'worktree', 'add', '-b', 'task/gov', str(wt))
			bad_code = f'# {_ISSUE_URL}\nclass Wrong:\n\tpass\n'
			gov_err = Enforcement.evaluate_pre_tool_use('write_file', {'Path': str(wt / 'src/other.py'), 'Content': bad_code}, {'conversationId': _PARENT_ID, 'cwd': str(wt), 'enforce_arch_audit': True})
			self.assertIn('Pattern-washing detected', gov_err or '')
			with patch.object(PreToolRegistry, 'discover', return_value=[{'name': 'DENY', 'priority': 1, 'check': lambda *a: 'denied', 'module': 'ext.deny', 'tools': None}]):
				PreToolRegistry().run('write_file', {'Path': str(wt / 'src/denied.py'), 'Content': 'class D:\n\tpass\n'}, {'cwd': str(wt)}, record_stall=False)
			self.assertNotIn('src/denied.py', WorktreeAuditPolicy.load_tracked_files(wt))
			with patch.object(PreToolRegistry, 'discover', return_value=[{'name': 'OK', 'priority': 1, 'check': lambda *a: None, 'module': 'ext.ok', 'tools': None}]):
				PreToolRegistry().run('write_file', {'Path': str(wt / 'src/ok_post.py'), 'Content': 'class O:\n\tpass\n'}, {'cwd': str(wt)}, record_stall=False)
			self.assertIn('src/ok_post.py', WorktreeAuditPolicy.load_tracked_files(wt))
			status, err_v = DesignProxyEvaluator.evaluate_pre_tool_write('src/fresh.py', None, 'class F:\n\tpass\n', {'triggered': True}, {'approved_subjects': {}}, [repo], repo=wt, conversation_id=_PARENT_ID)
			self.assertEqual('no_governing_design', status)
			self.assertEqual(err_v, DesignProxyEvaluator.verify_pre_tool_write('src/fresh.py', None, 'class F:\n\tpass\n', {'triggered': True}, {'approved_subjects': {}}, [repo], repo=wt, conversation_id=_PARENT_ID))
	# @used-by :mod:`unittest`
	def test_03_unified_worktree_code_diff_with_spec_runs_full_design_invariants_and_satisfies_proxy(self) -> None:
		from Df.Harness.Arch.DesignProxyEvaluator import DesignProxyEvaluator
		from Df.Harness.Arch.Enforcement import Enforcement
		from Df.Harness.Arch.ReviewIndexRepository import ReviewIndexRepository
		from Df.Harness.Arch.ReviewStore import ReviewStore
		with tempfile.TemporaryDirectory() as td:
			proj = Path(td).resolve()
			ro = proj / 'src/readonly_mod.py'
			ro.parent.mkdir(parents=True)
			ro.write_text('class BaseReader:\n\tdef fetch(self):\n\t\treturn 1\n', encoding='utf-8')
			(proj / 'src/engine.py').write_text('class UnifiedEngine:\n\tdef run(self):\n\t\treturn 1\n', encoding='utf-8')
			bad_spec = _strategy_spec('`src/engine.py` (`UnifiedEngine`), `src/readonly_mod.py` (`BaseReader`, read-only)', collab='Engine calls `BaseReader.nonexistent`.')
			with self.assertRaises(ValueError) as ctx:
				ReviewStore.prepare_package(proj, _PARENT_ID, kind='code_diff', spec_text=bad_spec, repo=proj, files=['src/engine.py'], issue_url=_ISSUE_URL)
			self.assertIn('MISSING_SYMBOL_CONTRACT', str(ctx.exception))
			good_spec = _strategy_spec('`src/engine.py` (`UnifiedEngine`), `src/readonly_mod.py` (`BaseReader`, read-only)', collab='Engine calls `BaseReader.fetch`.')
			prep = ReviewStore.prepare_package(proj, _PARENT_ID, kind='code_diff', spec_text=good_spec, repo=proj, files=['src/engine.py'], issue_url=_ISSUE_URL)
			pkg_data = json.loads((proj / prep['package']).read_text(encoding='utf-8'))
			self.assertTrue(pkg_data.get('unified_design'))
			self.assertIn('allowed_cross_imports', pkg_data)
			rec = _record_verdict(proj, prep['package'], prep['package_sha256'], result='approved', findings=[])
			self.assertEqual('approved', rec['result'])
			idx = ReviewIndexRepository.load(proj)
			self.assertTrue(idx['approved_subjects'][prep['subject_sha256']].get('unified_design'))
			code_errs = DesignProxyEvaluator.verify_code_entries([{'rel': 'src/engine.py', 'symbols': {'UnifiedEngine', 'run'}, 'head_cross_imports': set(), 'new_cross_imports': set()}], idx, [proj], repo=proj, diff_urls=[_ISSUE_URL])
			self.assertEqual([], code_errs)
			unit = {'section_origin': 'completed_work', 'has_proposal_markers': False, 'issue_urls': [_ISSUE_URL], 'text': f'Updated `src/engine.py` per {_ISSUE_URL} using Strategy.'}
			self.assertTrue(DesignProxyEvaluator.response_unit_satisfied_by_design(unit, idx, _PARENT_ID, [proj], workspace_root=proj))
			merged, _ = Enforcement.load_merged_index([ReviewIndexRepository.index_path(proj)])
			self.assertIn('accepted_adr_precedents', merged)
	# @used-by :mod:`unittest`
	def test_04a_precedent_keys_and_user_consent_verification(self) -> None:
		from Df.Harness.Arch.AdrPrecedentStore import AdrPrecedentStore
		from Df.Harness.Arch.FindingSignatureNormalizer import FindingSignatureNormalizer
		self.assertEqual('src/mod.py|__module__|overengineering', FindingSignatureNormalizer.precedent_key({'target': 'src/mod.py', 'violation_class': 'overengineering'}))
		self.assertEqual('src/mod.py|__module__|suboptimal_paradigm', AdrPrecedentStore.build_precedent_key('src/mod.py', None, 'suboptimal_paradigm'))
		with self.assertRaises(ValueError):
			AdrPrecedentStore.build_precedent_key('*', 'Foo', 'overengineering')
		with self.assertRaises(ValueError):
			AdrPrecedentStore.build_precedent_key('src/mod.py', '*', 'overengineering')
		with self.assertRaises(ValueError):
			AdrPrecedentStore.build_precedent_key('src/mod.py', 'Foo', 'pattern_washing')
		ok_ru = {'requests': [{'id': 'r1', 'native_step': 1, 'text': 'Одобряю ADR-прецедент: зафиксируй решение в пользу Strategy.'}], 'clarifications': []}
		self.assertIsNotNone(AdrPrecedentStore.verify_user_adr_consent(ok_ru))
		ok_clar = {'requests': [], 'clarifications': [{'answer_step': 2, 'questions': ['Approve ADR precedent for Strategy?'], 'answers': [{'id': 'A1', 'text': 'Yes, approve ADR'}]}]}
		self.assertIsNotNone(AdrPrecedentStore.verify_user_adr_consent(ok_clar))
		refuse = {'requests': [{'id': 'r1', 'native_step': 1, 'text': 'Approve ADR precedent.'}, {'id': 'r2', 'native_step': 2, 'text': 'No, reject that ADR precedent.'}], 'clarifications': []}
		self.assertIsNone(AdrPrecedentStore.verify_user_adr_consent(refuse))
		self.assertIsNone(AdrPrecedentStore.verify_user_adr_consent({'requests': [], 'clarifications': []}))
	# @used-by :mod:`unittest`
	def test_04b_post_round2_normative_escalation_and_adr_unblock_lifecycle(self) -> None:
		from Df.Harness.Arch.AdrPrecedentStore import AdrPrecedentStore
		from Df.Harness.Arch.ConvergenceLedger import ConvergenceLedger
		from Df.Harness.Arch.Enforcement import Enforcement
		from Df.Harness.Arch.ReviewIndexRepository import ReviewIndexRepository
		from Df.Harness.Arch.ReviewStore import ReviewStore
		consent = AdrPrecedentStore.verify_user_adr_consent({'requests': [{'id': 'r1', 'native_step': 1, 'text': 'Approve ADR precedent for Engine Strategy.'}], 'clarifications': []})
		with tempfile.TemporaryDirectory() as td:
			proj = Path(td).resolve()
			mod = proj / 'src/mod.py'
			mod.parent.mkdir(parents=True)
			mod.write_text('class Engine:\n\tdef run(self):\n\t\treturn 1\n', encoding='utf-8')
			f_norm = {'id': 'F-1', 'violation_class': 'overengineering', 'rule_id': 'arch-1:overengineering', 'severity': 'significant', 'target': 'src/mod.py', 'symbol': 'Engine', 'description': 'Strategy adds abstraction.', 'status': 'open'}
			p1 = ReviewStore.prepare_package(proj, _PARENT_ID, kind='design', spec_text=_strategy_spec('`src/mod.py` (`Engine`)', 'R1.\n'), repo=proj, issue_url=_ISSUE_URL)
			_record_verdict(proj, p1['package'], p1['package_sha256'], result='needs_changes', findings=[f_norm], outcome='overengineered')
			art_key = ConvergenceLedger.artifact_key(_ISSUE_URL, 'design')
			with self.assertRaises(ValueError):
				AdrPrecedentStore.record_precedent(proj, artifact_key=art_key, target='src/mod.py', symbol='Engine', violation_class='overengineering', decision='User approved Strategy architecture for long-term extensibility.', issue_url=_ISSUE_URL, consent=consent)
			p2 = ReviewStore.prepare_package(proj, _PARENT_ID, kind='design', spec_text=_strategy_spec('`src/mod.py` (`Engine`)', 'R2.\n'), repo=proj, issue_url=_ISSUE_URL)
			r2 = _record_verdict(proj, p2['package'], p2['package_sha256'], result='needs_changes', findings=[f_norm], outcome='overengineered', reviewer_id='22222222-2222-4222-8222-222222222223')
			self.assertEqual(ConvergenceLedger.USER_ADR_REQUIRED, r2['convergence']['state'])
			self.assertEqual('user_adr_escalation', r2['convergence']['remediation']['action'])
			self.assertIn('adr_escalation_card', r2['convergence']['remediation'])
			with self.assertRaises(ValueError) as blk_ctx:
				ReviewStore.prepare_package(proj, _PARENT_ID_2, kind='design', spec_text=_strategy_spec('`src/mod.py` (`Engine`)', 'R3.\n'), repo=proj, issue_url=_ISSUE_URL)
			self.assertIn('USER_ADR_REQUIRED', str(blk_ctx.exception))
			rec_adr = AdrPrecedentStore.record_precedent(proj, artifact_key=art_key, target='src/mod.py', symbol='Engine', violation_class='overengineering', decision='User explicitly approved Strategy architecture for long-term extensibility.', issue_url=_ISSUE_URL, consent=consent, parent_id=_PARENT_ID)
			self.assertEqual('src/mod.py|engine|overengineering', rec_adr['precedent_key'])
			with self.assertRaises(ValueError):
				AdrPrecedentStore.record_precedent(proj, artifact_key=art_key, target='src/mod.py', symbol='Engine', violation_class='overengineering', decision='Conflicting different rationale trying to mutate immutable precedent.', issue_url=_ISSUE_URL, consent=consent)
			idx = ReviewIndexRepository.load(proj)
			self.assertEqual(ConvergenceLedger.CONVERGING, idx['convergence_ledgers'][art_key]['state'])
			self.assertEqual([], Enforcement.blocking_findings(idx))
			self.assertTrue(ReviewStore.inspect_status(proj, issue_url=_ISSUE_URL)['valid'])
			p3 = ReviewStore.prepare_package(proj, _PARENT_ID, kind='design', spec_text=_strategy_spec('`src/mod.py` (`Engine`)', 'R2.\n'), repo=proj, issue_url=_ISSUE_URL)
			p3_data = json.loads((proj / p3['package']).read_text(encoding='utf-8'))
			self.assertTrue(any(('src/mod.py|engine|overengineering' == x.get('precedent_key') for x in p3_data.get('accepted_adr_precedents') or ())))
			self.assertIsNotNone(p3_data.get('delta_verify_context'))
			r3 = _record_verdict(proj, p3['package'], p3['package_sha256'], result='needs_changes', findings=[f_norm], outcome='grounded', reviewer_id='22222222-2222-4222-8222-222222222224')
			self.assertEqual(('approved', 'accepted_adr_precedent'), (r3['result'], r3['approval_provenance']))
	# @used-by :mod:`unittest`
	def test_05_cli_commands_registration_and_protocol_parity(self) -> None:
		from Df.Harness.Arch.AdrPrecedentStore import AdrPrecedentStore
		from Df.Harness.Arch.ConvergenceLedger import ConvergenceLedger
		from Df.Harness.Arch.ReviewCli import ReviewCli
		from Df.Harness.Arch.ReviewStore import ReviewStore
		from Df.Harness.Upwork.CliRunner import CliRunner
		from Df.Harness.lib.cli_registry_defs import ARCH_COMMANDS, dfh_registered_commands
		from agent_tools import links
		import check_markdown_slop
		for cmd in ('arch-verify-factual-claim', 'arch-record-adr-precedent'):
			self.assertIn(cmd, ARCH_COMMANDS)
			self.assertIn(cmd, dfh_registered_commands())
		parser = CliRunner._CliRunner__build_parser({'workspace_root': str(WT_ROOT), 'daily_root': 'daily', 'platforms': {'antigravity': {'instances': {}}, 'codex': {'instances': {}}}}, None, 'test', target_cmd='arch-record-adr-precedent')
		ns = parser.parse_args(['arch-record-adr-precedent', '.', '--artifact-key', 'k', '--target', 'src/mod.py', '--violation-class', 'overengineering', '--decision', 'User approved Strategy decision for clarity.', '--platform', 'antigravity'])
		self.assertEqual('antigravity', ns.platform)
		cmds: dict[str, object] = {}
		ReviewCli().register(lambda n, h, a, fn, **kw: cmds.setdefault(n, fn))
		with tempfile.TemporaryDirectory() as td:
			proj = Path(td).resolve()
			mod = proj / 'src/mod.py'
			mod.parent.mkdir(parents=True)
			mod.write_text('class Engine:\n\tdef run(self):\n\t\treturn 1\n', encoding='utf-8')
			self.assertTrue(cmds['arch-verify-factual-claim'](SimpleNamespace(repo=proj, file='src/mod.py', claim='symbol_exists', symbol='Engine.run', limit=None))['verified'])
			f_norm = {'id': 'F-1', 'violation_class': 'overengineering', 'rule_id': 'arch-1:overengineering', 'severity': 'significant', 'target': 'src/mod.py', 'symbol': 'Engine', 'description': 'Strategy adds abstraction.', 'status': 'open'}
			p1 = ReviewStore.prepare_package(proj, _PARENT_ID, kind='design', spec_text=_strategy_spec('`src/mod.py` (`Engine`)', 'R1.\n'), repo=proj, issue_url=_ISSUE_URL)
			_record_verdict(proj, p1['package'], p1['package_sha256'], result='needs_changes', findings=[f_norm], outcome='overengineered')
			p2 = ReviewStore.prepare_package(proj, _PARENT_ID, kind='design', spec_text=_strategy_spec('`src/mod.py` (`Engine`)', 'R2.\n'), repo=proj, issue_url=_ISSUE_URL)
			_record_verdict(proj, p2['package'], p2['package_sha256'], result='needs_changes', findings=[f_norm], outcome='overengineered', reviewer_id='22222222-2222-4222-8222-222222222225')
			art_key = ConvergenceLedger.artifact_key(_ISSUE_URL, 'design')
			with patch.object(AdrPrecedentStore, 'resolve_active_turn_consent', return_value=({'authorized': True, 'source': 'requests', 'text': 'Approve ADR precedent'}, _PARENT_ID)):
				res_adr = cmds['arch-record-adr-precedent'](SimpleNamespace(project=proj, artifact_key=art_key, target='src/mod.py', symbol='Engine', violation_class='overengineering', decision='User approved Strategy architecture in Round 2 escalation.', issue=_ISSUE_URL, conversation=_PARENT_ID, platform='antigravity', backend=None))
			self.assertTrue(res_adr['valid'])
			self.assertEqual('src/mod.py|engine|overengineering', res_adr['precedent_key'])
		proto = WT_ROOT / 'agents/arch-protocol.md'
		ptxt = proto.read_text(encoding='utf-8')
		self.assertIn('accepted_adr_precedents', ptxt)
		self.assertEqual([], links.validate_file(proto, local_anchors=True, readable_links=True))
		self.assertEqual([], check_markdown_slop.markdown_slop_issues(ptxt))
if '__main__' == __name__:
	unittest.main()
