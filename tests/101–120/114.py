# 2026-12-28 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from contextlib import ExitStack
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import importlib
import json
import os
import sys
import tempfile
import unittest
_SCRIPTS = str(Path(__file__).resolve().parents[2] / 'scripts')
if _SCRIPTS not in sys.path:
	sys.path.insert(0, _SCRIPTS)
from Df.Harness.Arch.SubtaskSliceSpecification import SubtaskSliceSpecification
from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
from Df.Harness.Issue.ChildCreatePolicySpecification import ChildCreatePolicySpecification
from Df.Harness.Issue.EvidenceWorkspace import EvidenceWorkspace
from Df.Harness.Issue.Linter import Linter
from Df.Harness.Issue.ParentRequirementSpecification import ParentRequirementSpecification
from Df.Harness.Issue.Service import Service
_WARM_MODS = {m: importlib.import_module(m) for m in ('Df.Harness.Arch.Enforcement', 'Df.Harness.Arch.ReadOnlyTurnSpecification', 'Df.Harness.Arch.RepoOwnerResolver', 'Df.Harness.Arch.ReviewIndexRepository', 'Df.Harness.Arch.TriageIssuePolicy', 'Df.Harness.Arch.TriggerClassifier', 'Df.Harness.Arch.WorktreeAuditPolicy', 'Df.Harness.Aspect.AspectCatalog', 'Df.Harness.Aspect.StageAdapter', 'Df.Harness.Issue.AtomicIssueContractSpecification', 'Df.Harness.Issue.IssueMetadataPrepender', 'Df.Harness.Issue.IssueScopeContextResolver', 'Df.Harness.Policy.ActivePolicyProjection', 'Df.Harness.Policy.TurnPolicyRepository', 'Df.Harness.Receipt.ExecutionReceiptRepository', 'agent_tools.path_registry')}
_WARM = (_WARM_MODS['Df.Harness.Aspect.AspectCatalog'].AspectCatalog.sub_registry(_WARM_MODS['Df.Harness.Aspect.AspectCatalog'].AspectCatalog.ISSUE_SCOPE_ASPECT_IDS), _WARM_MODS['Df.Harness.Issue.IssueScopeContextResolver'].IssueScopeContextResolver.resolve({'env': {}}), Linter().lint('Warm issue body text.\n', is_title=False, parent_number=1), Linter().lint_issue_scope('Warm', 'Parent: #1\nScope Kind: `executable_code`\nTarget Slice: `scripts/a.py`\nAcceptance Invariant: Warm leaf issue contract body text.\n', {'env': {}, 'policy': TurnAspectPolicy.empty()}), _WARM_MODS['Df.Harness.Arch.ReadOnlyTurnSpecification'].ReadOnlyTurnSpecification.workspace_issue_allowances(None), _WARM_MODS['Df.Harness.Aspect.StageAdapter'].StageAdapter.resolve_policy())
# 2026-12-28
# "Enforce Parent-Design-First and Sequential Sibling Cap in ChildCreatePolicySpecification":
# https://github.com/dmitry-ai/harness/issues/1168
class T114(unittest.TestCase):
	_CHILD_DOC = '## Problem\n\nParent: #100  \nScope Kind: `normative_rule`  \nTarget Slice: `rules/00-scope.md`  \nAcceptance Invariant: Rule wording stays consistent without code edits.  \n'
	_CHILD_S1 = '## Problem\n\nParent: #100  \nSlice: `S-1`  \nScope Kind: `executable_code`  \nTarget Slice: `scripts/a.py`  \nAcceptance Invariant: Slice one stays valid and bounded across callers.  \n'
	_CHILD_S2 = '## Problem\n\nParent: #100  \nSlice: `S-2`  \nScope Kind: `executable_code`  \nTarget Slice: `scripts/b.py`  \nAcceptance Invariant: Slice two stays valid and bounded across callers.  \n'
	_EPIC_BODY = '## Problem\n\nScope Kind: `parent_epic`  \nStatus: `decomposition_required`  \n\n## Subtask Slices\n\n1. `S-1`: `scripts/a.py` (first slice).  \n1. `S-2`: `scripts/b.py` (second slice).  \n'
	_PAR_BODY = '## Problem\n\nScope Kind: `parent_epic`  \nStatus: `decomposition_required`  \n\n## Subtask Slices\n\n1. `S-1` [parallel]: `scripts/a.py` (first slice).  \n1. `S-2` [parallel]: `scripts/b.py` (second slice).  \n'
	_PARENT_URL = 'https://github.com/dmitry-ai/demo-repo/issues/100'
	_REPO = 'dmitry-ai/demo-repo'
	# 2026-12-28
	# "Enforce Parent-Design-First and Sequential Sibling Cap in ChildCreatePolicySpecification":
	# https://github.com/dmitry-ai/harness/issues/1168
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			self._seed_parent(root, approved=False)
			bf = root / 'child.md'
			bf.write_text(self._CHILD_S1, encoding='utf-8')
			store = {100: {'body': self._EPIC_BODY, 'html_url': self._PARENT_URL, 'id': 9100, 'number': 100, 'state': 'open', 'title': 'Epic'}}
			args = SimpleNamespace(body_file=str(bf), consume_input=False, label=[], no_metadata=True, parent='100', project_root=str(root), repo=self._REPO, repo_root=None, target_locale='en-US', title='Child S1', title_file=None)
			svc = Service(api_fn=self._fake_api(store), linter=Linter())
			with self._iso(root):
				with patch.object(Service, '_Service__dump_fn', lambda _d: None), self.assertRaises(ValueError) as ctx:
					svc.cmd_create(args)
				self.assertIn('PARENT_DESIGN_FIRST', str(ctx.exception))
				self._seed_parent(root, approved=True)
				with patch.object(Service, '_Service__dump_fn', lambda _d: None):
					self.assertEqual(0, svc.cmd_create(args))
	# 2026-12-28
	# "Enforce Parent-Design-First and Sequential Sibling Cap in ChildCreatePolicySpecification":
	# https://github.com/dmitry-ai/harness/issues/1168
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			self._seed_parent(root, approved=True, open_sibling=101)
			bf = root / 'c2.md'
			bf.write_text(self._CHILD_S2, encoding='utf-8')
			store = {100: {'body': self._EPIC_BODY, 'html_url': self._PARENT_URL, 'id': 9100, 'number': 100, 'state': 'open', 'title': 'Epic'}}
			args = SimpleNamespace(body_file=str(bf), consume_input=False, label=[], no_metadata=True, parent='100', project_root=str(root), repo=self._REPO, repo_root=None, target_locale='en-US', title='Child S2', title_file=None)
			svc = Service(api_fn=self._fake_api(store), linter=Linter())
			with self._iso(root):
				with patch.object(Service, '_Service__dump_fn', lambda _d: None), self.assertRaises(ValueError) as ctx:
					svc.cmd_create(args)
				self.assertIn('SEQUENTIAL_SIBLING_CAP', str(ctx.exception))
				self._seed_parent(root, approved=True, body=self._PAR_BODY, open_sibling=101)
				with patch.object(Service, '_Service__dump_fn', lambda _d: None):
					self.assertEqual(0, svc.cmd_create(args))
	# 2026-12-28
	# "Enforce Parent-Design-First and Sequential Sibling Cap in ChildCreatePolicySpecification":
	# https://github.com/dmitry-ai/harness/issues/1168
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			self._seed_parent(root, approved=False, open_sibling=101)
			store = {100: {'body': self._EPIC_BODY, 'html_url': self._PARENT_URL, 'id': 9100, 'number': 100, 'state': 'open', 'title': 'Epic'}, 101: {'body': self._CHILD_S1, 'html_url': f'https://github.com/{self._REPO}/issues/101', 'id': 9101, 'number': 101, 'state': 'open', 'title': 'Child S1'}}
			svc = Service(api_fn=self._fake_api(store), linter=Linter())
			ed_only = SimpleNamespace(body_file=None, consume_input=False, issue=101, label=[], no_metadata=True, parent='100', project_root=str(root), repo=self._REPO, repo_root=None, state=None, target_locale='en-US', title=None, title_file=None)
			with self._iso(root):
				with patch.object(Service, '_Service__dump_fn', lambda _d: None), self.assertRaises(ValueError) as ctx:
					svc.cmd_edit(ed_only)
				self.assertIn('PARENT_DESIGN_FIRST', str(ctx.exception))
				self._seed_parent(root, approved=True, open_sibling=101)
				ed_title = SimpleNamespace(body_file=None, consume_input=False, issue=101, label=[], no_metadata=True, parent='100', project_root=str(root), repo=self._REPO, repo_root=None, state=None, target_locale='en-US', title='Child S1 Renamed', title_file=None)
				with patch.object(Service, '_Service__dump_fn', lambda _d: None):
					self.assertEqual(0, svc.cmd_edit(ed_only))
					self.assertEqual(0, svc.cmd_edit(ed_title))
	# 2026-12-28
	# "Enforce Parent-Design-First and Sequential Sibling Cap in ChildCreatePolicySpecification":
	# https://github.com/dmitry-ai/harness/issues/1168
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			self._seed_parent(root, approved=False, open_sibling=101)
			bf = root / 'doc.md'
			bf.write_text(self._CHILD_DOC, encoding='utf-8')
			store = {100: {'body': self._EPIC_BODY, 'html_url': self._PARENT_URL, 'id': 9100, 'number': 100, 'state': 'open', 'title': 'Epic'}}
			args = SimpleNamespace(body_file=str(bf), consume_input=False, label=[], no_metadata=True, parent='100', project_root=str(root), repo=self._REPO, repo_root=None, target_locale='en-US', title='Doc Child', title_file=None)
			svc = Service(api_fn=self._fake_api(store), linter=Linter(), conversation_id='cid-waive')
			with self._iso(root):
				with patch.object(Service, '_Service__dump_fn', lambda _d: None):
					self.assertEqual(0, svc.cmd_create(args))
				bf.write_text(self._CHILD_S2, encoding='utf-8')
				waive = TurnAspectPolicy(grants={'exec5.issue_atomic_scope': frozenset({'markdown_file'})}, policy_sha256='w1')
				with patch.object(Service, '_Service__dump_fn', lambda _d: None), patch('Df.Harness.Aspect.StageAdapter.StageAdapter.resolve_live_policy', return_value=waive):
					self.assertEqual(0, svc.cmd_create(args))
	# 2026-12-28
	# "Enforce Parent-Design-First and Sequential Sibling Cap in ChildCreatePolicySpecification":
	# https://github.com/dmitry-ai/harness/issues/1168
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		parsed = SubtaskSliceSpecification.parse_slices(self._PAR_BODY)
		self.assertTrue(all((s['parallel'] for s in parsed)))
		sibs = [{'body': self._CHILD_S1, 'number': 101}]
		self.assertTrue(SubtaskSliceSpecification.allows_parallel_siblings(self._PAR_BODY, sibs, self._CHILD_S2))
		self.assertFalse(SubtaskSliceSpecification.allows_parallel_siblings(self._EPIC_BODY, sibs, self._CHILD_S2))
		overlap = '## Subtask Slices\n\n1. `S-1` [parallel]: `scripts/a.py`.\n1. `S-2` [parallel]: `scripts/a.py`, `scripts/b.py`.\n'
		self.assertFalse(SubtaskSliceSpecification.allows_parallel_siblings(overlap, sibs, self._CHILD_S2))
	# 2026-12-28
	# "Enforce Parent-Design-First and Sequential Sibling Cap in ChildCreatePolicySpecification":
	# https://github.com/dmitry-ai/harness/issues/1168
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			self._seed_parent(root, approved=True)
			idx_p = root / 'ꘖ/data/arch-reviews/index.json'
			idx = json.loads(idx_p.read_text(encoding='utf-8'))
			idx['not_planned_replacements'] = {self._PARENT_URL: [{'modules': ['scripts/foo_bar.py']}]}
			idx_p.write_text(json.dumps(idx), encoding='utf-8')
			err = ChildCreatePolicySpecification.check_not_planned_overlap(self._REPO, 'Update scripts/foo_bar.py', root, None)
			self.assertEqual(100, (err or {}).get('required_parent'))
			(root / 'ꘖ/KB/Evidence/GitHub/dmitry-ai__demo-repo/issue-100.json').unlink()
			triage_rec = {'body': 'Status: `triage_only`\n', 'html_url': self._PARENT_URL, 'number': 100, 'state': 'open'}
			svc = Service(api_fn=lambda *_a, **_k: triage_rec, linter=Linter(), workspace=EvidenceWorkspace())
			with self._iso(root):
				with self.assertRaises(ValueError) as ctx:
					svc.verify_and_persist_parent_issue([], self._REPO, 100, project_root=root, require_design_ready=True)
			self.assertIn('TRIAGE_ONLY_LOCK', str(ctx.exception))
	# 2026-12-31
	# "Exempt parent epics and fulfilled slots in check_not_planned_overlap":
	# https://github.com/dmitry-ai/harness/issues/1525
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			self._seed_parent(root, approved=True)
			idx_p = root / 'ꘖ/data/arch-reviews/index.json'
			idx = json.loads(idx_p.read_text(encoding='utf-8'))
			idx['not_planned_replacements'] = {self._PARENT_URL: [{'issue_url': f'https://github.com/{self._REPO}/issues/101', 'modules': ['scripts/foo_bar.py']}]}
			idx_p.write_text(json.dumps(idx), encoding='utf-8')
			epic_txt = 'Scope Kind: parent_epic\nStatus: decomposition_required\nUpdate scripts/foo_bar.py'
			with self._iso(root):
				self.assertIsNone(ChildCreatePolicySpecification.check_not_planned_overlap(self._REPO, epic_txt, root, None))
				self.assertEqual(100, (ChildCreatePolicySpecification.check_not_planned_overlap(self._REPO, 'Fix scripts/foo_bar.py', root, None) or {}).get('required_parent'))
				ev = root / 'ꘖ/KB/Evidence/GitHub/dmitry-ai__demo-repo/issue-102.json'
				ev.write_text(json.dumps({'body': 'Parent: #100\nTarget Slice: `scripts/foo_bar.py`', 'number': 102, 'parent_number': 100, 'repo': self._REPO, 'state': 'closed', 'state_reason': 'completed'}), encoding='utf-8')
				self.assertIsNone(ChildCreatePolicySpecification.check_not_planned_overlap(self._REPO, 'Fix scripts/foo_bar.py', root, None))
	# 2026-12-31
	# "Exempt parent epics and fulfilled slots in check_not_planned_overlap":
	# https://github.com/dmitry-ai/harness/issues/1525
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			self._seed_parent(root, approved=True)
			idx_p = root / 'ꘖ/data/arch-reviews/index.json'
			idx = json.loads(idx_p.read_text(encoding='utf-8'))
			idx['not_planned_replacements'] = {self._PARENT_URL: [{'issue_url': f'https://github.com/{self._REPO}/issues/101', 'modules': ['scripts/a.py', 'scripts/b.py']}]}
			idx_p.write_text(json.dumps(idx), encoding='utf-8')
			ev_dir = root / 'ꘖ/KB/Evidence/GitHub/dmitry-ai__demo-repo'
			(ev_dir / 'issue-102.json').write_text(json.dumps({'issue': {'body': 'Parent: #100\nTarget Slice: `scripts/a.py`', 'number': 102, 'parent_number': 100, 'state': 'closed', 'state_reason': 'completed'}}), encoding='utf-8')
			(ev_dir / 'issue-103.json').write_text(json.dumps({'body': 'Parent: #100\nTarget Slice: `scripts/b.py`', 'number': 103, 'parent_number': 100, 'state': 'closed', 'state_reason': 'duplicate'}), encoding='utf-8')
			with self._iso(root):
				with patch.object(EvidenceWorkspace, 'find_tracked_child_issues', side_effect=AssertionError('must stay lazy')):
					self.assertIsNone(ChildCreatePolicySpecification.check_not_planned_overlap(self._REPO, 'Touch scripts/unrelated.py', root, None))
				self.assertIsNone(ChildCreatePolicySpecification.check_not_planned_overlap(self._REPO, 'Fix scripts/a.py', root, None))
				err = ChildCreatePolicySpecification.check_not_planned_overlap(self._REPO, 'Fix scripts/a.py and scripts/b.py', root, None)
				self.assertEqual(['scripts/b.py'], (err or {}).get('matched_modules'))
	# 2026-12-31
	# "Allow self-repair child attachment under open approved parent epics":
	# https://github.com/dmitry-ai/harness/issues/1598
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t9(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			sr_body = f'{self._CHILD_S2}Self-Repair: true  \n'
			sk_body = self._CHILD_S2.replace('`executable_code`', '`self_repair`')
			bf = root / 'sr.md'
			bf.write_text(sr_body, encoding='utf-8')
			store = {100: {'body': self._EPIC_BODY, 'html_url': self._PARENT_URL, 'id': 9100, 'number': 100, 'state': 'open', 'title': 'Epic'}}
			args = SimpleNamespace(body_file=str(bf), consume_input=False, label=[], no_metadata=True, parent='100', project_root=str(root), repo=self._REPO, repo_root=None, target_locale='en-US', title='Fix gate bug', title_file=None)
			svc = Service(api_fn=self._fake_api(store), linter=Linter())
			with self._iso(root):
				self._seed_parent(root, approved=False, open_sibling=101)
				with self.assertRaises(ValueError) as ctx:
					svc.cmd_create(args)
				self.assertIn('PARENT_DESIGN_FIRST', str(ctx.exception))
				self._seed_parent(root, approved=True, open_sibling=101)
				self.assertEqual(0, svc.cmd_create(args))
				ChildCreatePolicySpecification.verify_and_persist_parent({'api_fn': self._fake_api(store), 'child_body': sk_body, 'parent_number': 100, 'project_root': str(root), 'repo': self._REPO, 'workspace': EvidenceWorkspace()})
	# 2026-12-28
	# "Enforce Parent-Design-First and Sequential Sibling Cap in ChildCreatePolicySpecification":
	# https://github.com/dmitry-ai/harness/issues/1168
	# @used-by :meth:`T114.t1()`
	# @used-by :meth:`T114.t2()`
	# @used-by :meth:`T114.t3()`
	# @used-by :meth:`T114.t4()`
	# @used-by :meth:`T114.t9()`
	@classmethod
	def _fake_api(cls, store: dict[int, dict]) -> object:
		# @used-by :meth:`T114._fake_api()`
		def _call(endpoint: str, *, method: str='GET', payload: dict | None=None, paginate: bool=False):
			if 'POST' == method and endpoint.endswith('/issues'):
				num = max(store) + 1
				store[num] = {'body': (payload or {}).get('body', ''), 'html_url': f'https://github.com/{cls._REPO}/issues/{num}', 'id': 9000 + num, 'number': num, 'state': 'open', 'title': (payload or {}).get('title', '')}
				r = store[num]
			elif 'PATCH' == method and '/issues/' in endpoint:
				num = int(endpoint.rsplit('/', 1)[-1])
				store[num].update(payload or {})
				r = store[num]
			elif 'GET' == method and '/issues/' in endpoint:
				r = store[int(endpoint.rsplit('/', 1)[-1])]
			else:
				r = {'ok': True}
			return r
		return _call
	# 2026-12-28
	# "Enforce Parent-Design-First and Sequential Sibling Cap in ChildCreatePolicySpecification":
	# https://github.com/dmitry-ai/harness/issues/1168
	# @used-by :meth:`T114.t1()`
	# @used-by :meth:`T114.t2()`
	# @used-by :meth:`T114.t3()`
	# @used-by :meth:`T114.t4()`
	# @used-by :meth:`T114.t6()`
	# @used-by :meth:`T114.t7()`
	# @used-by :meth:`T114.t8()`
	# @used-by :meth:`T114.t9()`
	@staticmethod
	def _iso(root: Path, *, policy: TurnAspectPolicy | None=None) -> ExitStack:
		tgts = [(root / 'ꘖ/KB/Evidence/GitHub', root / 'ꘖ/data/turns')]
		pol = TurnAspectPolicy.empty() if None is policy else policy
		sc = {'allow_disk_write': False, 'backend': None, 'code_repo': None, 'conversation_id': None, 'instance': None, 'platform': None, 'policy': pol, 'project_root': root, 'repo_root': None, 'turn_key': None, 'turns_dir': root / 'ꘖ/data/turns'}
		st = ExitStack()
		st.enter_context(patch.dict(os.environ, {}, clear=True))
		st.enter_context(patch.object(Service, '_Service__dump_fn', lambda _d: None))
		st.enter_context(patch('Df.Harness.Issue.IssueScopeContextResolver.IssueScopeContextResolver.resolve', return_value=sc))
		st.enter_context(patch.object(EvidenceWorkspace, 'resolve_issue_targets', return_value=tgts))
		st.enter_context(patch('Df.Harness.Issue.Service.ExecutionReceiptRepository.record_issue_action'))
		st.enter_context(patch('Df.Harness.Aspect.StageAdapter.StageAdapter.resolve_live_policy', return_value=pol))
		return st
	# 2026-12-28
	# "Enforce Parent-Design-First and Sequential Sibling Cap in ChildCreatePolicySpecification":
	# https://github.com/dmitry-ai/harness/issues/1168
	# @used-by :meth:`T114.t1()`
	# @used-by :meth:`T114.t2()`
	# @used-by :meth:`T114.t3()`
	# @used-by :meth:`T114.t4()`
	# @used-by :meth:`T114.t6()`
	# @used-by :meth:`T114.t7()`
	# @used-by :meth:`T114.t8()`
	# @used-by :meth:`T114.t9()`
	@classmethod
	def _seed_parent(cls, root: Path, *, approved: bool=False, body: str | None=None, open_sibling: int | None=None) -> None:
		ev = root / 'ꘖ/KB/Evidence/GitHub/dmitry-ai__demo-repo'
		ev.mkdir(parents=True, exist_ok=True)
		(root / 'ꘖ/data/turns').mkdir(parents=True, exist_ok=True)
		pbody = cls._EPIC_BODY if None is body else body
		(ev / 'issue-100.json').write_text(json.dumps({'body': pbody, 'html_url': cls._PARENT_URL, 'number': 100, 'repo': cls._REPO, 'state': 'open'}), encoding='utf-8')
		if None is not open_sibling:
			(ev / f'issue-{open_sibling}.json').write_text(json.dumps({'body': cls._CHILD_S1, 'html_url': f'https://github.com/{cls._REPO}/issues/{open_sibling}', 'number': open_sibling, 'parent_number': 100, 'repo': cls._REPO, 'state': 'open'}), encoding='utf-8')
		arch = root / 'ꘖ/data/arch-reviews'
		arch.mkdir(parents=True, exist_ok=True)
		subs = {'s1': {'issue_url': cls._PARENT_URL, 'kind': 'design', 'package': 'ꘖ/data/arch-reviews/packages/p1.json'}} if approved else {}
		if approved:
			pkg = arch / 'packages/p1.json'
			pkg.parent.mkdir(parents=True, exist_ok=True)
			pkg.write_text(json.dumps({'spec_text': pbody}), encoding='utf-8')
		(arch / 'index.json').write_text(json.dumps({'approved_subjects': subs}), encoding='utf-8')
if '__main__' == __name__:
	unittest.main()
