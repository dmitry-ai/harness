# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from Df.Harness.Arch.TriageIssuePolicy import TriageIssuePolicy
from Df.Harness.Aspect.StageAdapter import StageAdapter as _warm_sa
from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
# 2026-12-31 "Fail fast on ineligible commit target issues before staged scans":
# https://github.com/dmitry-ai/harness/issues/1572
from Df.Harness.Command import GitWriteCommandInspector as _warm_gwi
from Df.Harness.Gate import GateEnforcementPolicy as _warm_gep
from Df.Harness.Git.IssueWorkflowVerifier import IssueWorkflowVerifier
from Df.Harness.Git.MainCheckoutMutationSpecification import MainCheckoutMutationSpecification
from Df.Harness.Git.PushValidator import PushValidator
from Df.Harness.Git.RepoGate import RepoGate
from Df.Harness.Issue import EvidenceWorkspace as _warm_ew
from Df.Harness.Issue import Linter as _warm_ln
from Df.Harness.Issue import ParentRequirementSpecification as _warm_prs
from Df.Harness.Issue.AtomicIssueContractSpecification import AtomicIssueContractSpecification
from agent_tools import issue_lifecycle as _warm_il
# 2026-12-31 "Fail fast on ineligible commit target issues before staged scans":
# https://github.com/dmitry-ai/harness/issues/1572
from agent_tools import path_registry as _warm_pr
import json
import tempfile
import unittest
# 2026-12-27 "Implement AtomicIssueContractSpecification and decomposition_required parent commit lock": https://github.com/dmitry-ai/harness/issues/1050
# @used-by :mod:`unittest`
class T76(unittest.TestCase):
	# 2026-12-31 "Fail fast on ineligible commit target issues before staged scans":
	# https://github.com/dmitry-ai/harness/issues/1572
	_WARM = (_warm_pr.load_registry(), _warm_sa.resolve_live_policy(Path('.').resolve()))
	# 2026-12-27 "Implement AtomicIssueContractSpecification and decomposition_required parent commit lock": https://github.com/dmitry-ai/harness/issues/1050
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		valid = 'Scope Kind: `executable_code`\nTarget Slice: `scripts/Df/Harness/Issue/A.py`, `scripts/Df/Harness/Issue/B.py`\nAcceptance Invariant: `A` validates passports and `B` blocks unwaived parent commits.'
		self.assertEqual([], AtomicIssueContractSpecification.validate_leaf_passport(valid))
		prefixed = '```json\n{\n\t"Time": "2026-12-27T11:00:00+03:00",\n\t"Issue": "https://github.com/dmitry-ai/harness/issues/1050",\n\t"Project": {\n\t\t"Path": "C:/work/demo"\n\t}\n}\n```\n\n' + valid
		self.assertEqual(valid, AtomicIssueContractSpecification.strip_leading_metadata(prefixed))
		self.assertEqual([], AtomicIssueContractSpecification.validate_leaf_passport(prefixed))
	# 2026-12-27 "Implement AtomicIssueContractSpecification and decomposition_required parent commit lock": https://github.com/dmitry-ai/harness/issues/1050
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		from Df.Harness.Issue.AtomicIssueContractSpecification import AtomicIssueContractSpecification
		miss = AtomicIssueContractSpecification.validate_leaf_passport('## Summary\nNo passport here.')
		self.assertTrue(any(('MISSING_ATOMIC_ISSUE_PASSPORT' == e['code'] for e in miss)))
		self.assertFalse(any(('ARCH' in e['code'] for e in miss)))
		bad_kind = 'Scope Kind: `random_kind`\nTarget Slice: `scripts/Df/Harness/Issue/A.py`\nAcceptance Invariant: Validates the random scope contract cleanly.'
		self.assertTrue(any(('INVALID_ATOMIC_ISSUE_PASSPORT' == e['code'] for e in AtomicIssueContractSpecification.validate_leaf_passport(bad_kind))))
		nine = ', '.join((f'`scripts/Df/Harness/Issue/Mod{i}.py`' for i in range(9)))
		over = f'Scope Kind: `executable_code`\nTarget Slice: {nine}\nAcceptance Invariant: Touches nine production units above the cap.'
		self.assertTrue(any(('INVALID_ATOMIC_ISSUE_PASSPORT' == e['code'] for e in AtomicIssueContractSpecification.validate_leaf_passport(over))))
	# 2026-12-27 "Implement AtomicIssueContractSpecification and decomposition_required parent commit lock": https://github.com/dmitry-ai/harness/issues/1050
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		from Df.Harness.Issue.AtomicIssueContractSpecification import AtomicIssueContractSpecification
		multi_inv = 'Scope Kind: `executable_code`\nTarget Slice: `scripts/Df/Harness/Issue/A.py`\nAcceptance Invariant: First invariant statement is long enough.\nAcceptance Invariant: Second invariant statement bundles another goal.'
		self.assertTrue(any(('INVALID_ATOMIC_ISSUE_PASSPORT' == e['code'] for e in AtomicIssueContractSpecification.validate_leaf_passport(multi_inv))))
		short_inv = 'Scope Kind: `normative_rule`\nTarget Slice: `rules/08-execution-and-tools.md`\nAcceptance Invariant: Too short.'
		self.assertTrue(any(('INVALID_ATOMIC_ISSUE_PASSPORT' == e['code'] for e in AtomicIssueContractSpecification.validate_leaf_passport(short_inv))))
		with tempfile.TemporaryDirectory() as td:
			repo = Path(td)
			p_files = [f'scripts/Df/Harness/Platform/{p}/Adapter.py' for p in ('Antigravity', 'Codex', 'OpenCode')] + [f'scripts/Df/Harness/Issue/U{i}.py' for i in range(7)]
			body = f"Scope Kind: `executable_code`\nTarget Slice: {', '.join((f'`{x}`' for x in p_files))}\nAcceptance Invariant: Platform adapter family folds to eight logical production units."
			self.assertEqual([], AtomicIssueContractSpecification.validate_leaf_passport(body, {'repo': repo}))
	# 2026-12-27 "Implement AtomicIssueContractSpecification and decomposition_required parent commit lock": https://github.com/dmitry-ai/harness/issues/1050
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		from Df.Harness.Arch.TriageIssuePolicy import TriageIssuePolicy
		from Df.Harness.Issue.AtomicIssueContractSpecification import AtomicIssueContractSpecification
		epic = 'Status: `decomposition_required`\n## Architecture (Software Design Patterns)\n- **Pattern:** Specification\n'
		rec = {'issue': {'body': epic, 'number': 1047, 'state': 'open'}}
		self.assertTrue(TriageIssuePolicy.is_decomposition_required_record(rec))
		self.assertIsNone(TriageIssuePolicy.deferred_design_mode(rec))
		self.assertFalse(TriageIssuePolicy.is_deferred_design_record(rec))
		TriageIssuePolicy.assert_design_ready(rec, repo='dmitry-ai/harness', number=1047, require_design_ready=True)
		self.assertEqual([], AtomicIssueContractSpecification.validate_leaf_passport(epic, {'is_parent': True}))
		self.assertTrue(AtomicIssueContractSpecification.is_decomposition_required_text('Scope Kind: `parent_epic`\n## Architecture (Software Design Patterns)'))
		self.assertTrue(AtomicIssueContractSpecification.is_decomposition_required_text('```json\n{"Status": "decomposition_required"}\n```\n## Architecture (Software Design Patterns)'))
	# 2026-12-27 "Implement AtomicIssueContractSpecification and decomposition_required parent commit lock": https://github.com/dmitry-ai/harness/issues/1050
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td)
			ev_p = self._write_issue(root, 10, 'Status: `decomposition_required`\n## Architecture (Software Design Patterns)\n')
			ver = IssueWorkflowVerifier(SimpleNamespace(root=root))
			with patch('Df.Harness.Aspect.StageAdapter.StageAdapter.resolve_live_policy', return_value=TurnAspectPolicy.empty()):
				with self.assertRaises(ValueError) as ctx:
					ver._IssueWorkflowVerifier__verify_parent_and_children(root, 'acme/demo', 10, 'https://github.com/acme/demo/issues/10', ev_p, is_commit_url=True)
				self.assertIn('DECOMPOSITION_REQUIRED_LOCK', str(ctx.exception))
			waived = TurnAspectPolicy(grants={'exec5.issue_atomic_scope': frozenset({'any'})})
			with patch('Df.Harness.Aspect.StageAdapter.StageAdapter.resolve_live_policy', return_value=waived):
				self.assertIsNone(ver._IssueWorkflowVerifier__verify_parent_and_children(root, 'acme/demo', 10, 'https://github.com/acme/demo/issues/10', ev_p, is_commit_url=True))
	# 2026-12-27 "Implement AtomicIssueContractSpecification and decomposition_required parent commit lock": https://github.com/dmitry-ai/harness/issues/1050
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td)
			self._write_issue(root, 10, 'Status: `decomposition_required`\n## Architecture (Software Design Patterns)\n')
			c_ev = self._write_issue(root, 11, 'Parent: [Issue #10](https://github.com/acme/demo/issues/10)\nScope Kind: `executable_code`\n', parent_num=10)
			p_ev2 = self._write_issue(root, 12, 'Status: `decomposition_required`\n## Architecture (Software Design Patterns)\n')
			ver = IssueWorkflowVerifier(SimpleNamespace(root=root))
			with patch('Df.Harness.Aspect.StageAdapter.StageAdapter.resolve_live_policy', return_value=TurnAspectPolicy.empty()):
				self.assertIsNone(ver._IssueWorkflowVerifier__verify_parent_and_children(root, 'acme/demo', 11, 'https://github.com/acme/demo/issues/11', c_ev, is_commit_url=True))
				self.assertIsNone(ver._IssueWorkflowVerifier__verify_parent_and_children(root, 'acme/demo', 12, 'https://github.com/acme/demo/issues/12', p_ev2, is_commit_url=False))
	# 2026-12-28
	# "Allow Emergency Mode metadata key in AtomicIssueContractSpecification":
	# https://github.com/dmitry-ai/harness/issues/1175
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		valid = 'Scope Kind: `executable_code`\nTarget Slice: `scripts/Df/Harness/Issue/A.py`\nAcceptance Invariant: `A` strips Emergency Mode metadata headers cleanly.'
		prefixed = '```json\n{\n\t"Time": "2026-12-28T06:00:00+03:00",\n\t"Issue": "https://github.com/dmitry-ai/harness/issues/1175",\n\t"Project": {\n\t\t"Path": "C:/work/demo"\n\t},\n\t"Emergency Mode": {\n\t\t"Status": "active"\n\t}\n}\n```\n\n' + valid
		self.assertEqual(valid, AtomicIssueContractSpecification.strip_leading_metadata(prefixed))
	# 2026-12-30
	# "Allow Freestyle Mode metadata key in AtomicIssueContractSpecification":
	# https://github.com/dmitry-ai/harness/issues/1308
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		valid = 'Scope Kind: `executable_code`\nTarget Slice: `scripts/Df/Harness/Issue/A.py`\nAcceptance Invariant: `A` strips Freestyle Mode metadata headers cleanly.'
		prefixed = '```json\n{\n\t"Time": "2026-12-30T04:40:00+03:00",\n\t"Issue": "https://github.com/dmitry-ai/harness/issues/1308",\n\t"Project": {\n\t\t"Path": "C:/work/demo"\n\t},\n\t"Freestyle Mode": {\n\t\t"Status": "active"\n\t}\n}\n```\n\n' + valid
		self.assertEqual(valid, AtomicIssueContractSpecification.strip_leading_metadata(prefixed))
	# 2026-12-31 "Fail fast on ineligible commit target issues before staged scans":
	# https://github.com/dmitry-ai/harness/issues/1572
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			(root / '.git').mkdir()
			self._write_issue(root, 10, 'Status: `decomposition_required`\n## Architecture (Software Design Patterns)\n')
			self._write_issue(root, 20, 'Scope Kind: `parent_epic`\n## Architecture (Software Design Patterns)\n')
			self._write_issue(root, 21, 'Parent: [Issue #20](https://github.com/acme/demo/issues/20)\nScope Kind: `executable_code`\n', parent_num=20)
			rg = RepoGate(root)
			pv = PushValidator(rg)
			pol = TurnAspectPolicy.empty()
			with patch.object(rg, 'ensure_hooks'), patch.object(rg, 'is_issue_tracked', return_value=True), patch.object(rg, 'staged_paths', return_value=['a.py']), patch.object(rg, 'tdd_project_root', return_value=root), patch.object(rg, 'verify_staged_blob_sizes') as blobs, patch.object(rg, 'verify_agent_staged') as staged, patch.object(MainCheckoutMutationSpecification, 'verify_or_raise'), patch.object(_warm_ew.EvidenceWorkspace, 'origin_repo_slug', return_value='acme/demo'), patch.object(_warm_sa, 'resolve_live_policy', return_value=pol):
				with self.assertRaisesRegex(ValueError, 'DECOMPOSITION_REQUIRED_LOCK'):
					pv.validate(['git', 'commit', '-m', 'https://github.com/acme/demo/issues/10'], cwd=root, agent_context=True, policy=pol)
				with self.assertRaisesRegex(ValueError, 'child'):
					pv.validate(['git', 'commit', '-m', 'https://github.com/acme/demo/issues/20'], cwd=root, agent_context=True, policy=pol)
				self.assertEqual((0, 0), (blobs.call_count, staged.call_count))
				pv.validate(['git', 'commit', '-m', 'https://github.com/acme/demo/issues/21'], cwd=root, agent_context=True, policy=pol)
				self.assertEqual((1, 1), (blobs.call_count, staged.call_count))
	# 2026-12-27 "Implement AtomicIssueContractSpecification and decomposition_required parent commit lock": https://github.com/dmitry-ai/harness/issues/1050
	# @used-by :meth:`T76.t5()`
	# @used-by :meth:`T76.t6()`
	# @used-by :meth:`T76.t9()`
	@staticmethod
	def _write_issue(root: Path, num: int, body: str, parent_num: int | None=None) -> Path:
		ev_dir = root / 'ꘖ' / 'KB' / 'Evidence' / 'github' / 'acme__demo'
		ev_dir.mkdir(parents=True, exist_ok=True)
		ev_p = ev_dir / f'issue-{num}.json'
		rec = {'issue': {'body': body, 'number': num, 'parent_number': parent_num, 'state': 'open'}, 'number': num, 'parent_number': parent_num, 'state': 'open'}
		ev_p.write_text(json.dumps(rec), encoding='utf-8')
		return ev_p
if '__main__' == __name__:
	unittest.main()