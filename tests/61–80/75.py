# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
# 2026-12-27
# "Pre-warm lazy tdd enforcement imports in T75 to prevent 100ms duration spikes":
# https://github.com/dmitry-ai/harness/issues/1079
from types import SimpleNamespace
from unittest.mock import patch
from Df.Harness.Arch.DesignProxyEvaluator import DesignProxyEvaluator
from Df.Harness.Arch.Enforcement import Enforcement
from Df.Harness.Arch.SubtaskSliceSpecification import SubtaskSliceSpecification
from Df.Harness.Arch.WorktreeAuditPolicy import WorktreeAuditPolicy
from Df.Harness.Aspect.StageAdapter import StageAdapter
from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
import hashlib
# 2026-12-27
# "Pre-warm lazy tdd enforcement imports in T75 to prevent 100ms duration spikes":
# https://github.com/dmitry-ai/harness/issues/1079
import importlib
import json
import tempfile
import unittest
# 2026-12-27 "Enforce parent design subtask slice boundaries in DesignProxyEvaluator and Enforcement": https://github.com/dmitry-ai/harness/issues/1049
class T75(unittest.TestCase):
	_SPEC = (
		'## Architecture (Software Design Patterns)\n'
		'- **Pattern:** Specification\n'
		'- **Participants:** `scripts/Df/Harness/Arch/Alpha.py`, `scripts/Df/Harness/Arch/Beta.py`, `scripts/Df/Harness/Arch/Gamma.py`\n\n'
		'## Subtask Slices\n'
		'1. `WT-1`: `scripts/Df/Harness/Arch/Alpha.py`, `scripts/Df/Harness/Arch/Beta.py` (#201).\n'
		'1. `WT-2`: `scripts/Df/Harness/Arch/Gamma.py`.\n'
	)
	# 2026-12-27
	# "Pre-warm lazy tdd enforcement imports in T75 to prevent 100ms duration spikes":
	# https://github.com/dmitry-ai/harness/issues/1079
	# 2026-12-27
	# "Allow declared single-class path modules in DesignProxyEvaluator":
	# https://github.com/dmitry-ai/harness/issues/1113
	_WARM = (tuple((importlib.import_module(m) for m in ('Df.Harness.Arch.DesignIssueScopeResolver', 'Df.Harness.Arch.FindingScopeSpecification', 'Df.Harness.Arch.RegressionGenealogySpecification', 'Df.Harness.Arch.ReviewStore', 'Df.Harness.Arch.SiblingSupersessionSpecification', 'Df.Harness.Arch.SymbolContractVerifier', 'Df.Harness.Arch.TriageIssuePolicy', 'Df.Harness.Arch.TriggerClassifier', 'Df.Harness.Git.WorktreeTransaction', 'Df.Harness.Issue.EvidenceWorkspace', 'agent_tools.path_registry', 'agent_tools.tdd.enforcement'))), importlib.import_module('agent_tools.path_registry').load_registry())
	# 2026-12-27 "Enforce parent design subtask slice boundaries in DesignProxyEvaluator and Enforcement": https://github.com/dmitry-ai/harness/issues/1049
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		self.assertEqual(8, WorktreeAuditPolicy.MAX_WORKTREE_PROD_FILES)
		slices = SubtaskSliceSpecification.parse_slices(f'```md\n1. `WT-X`: `scripts/Df/Harness/Arch/Fake.py`\n```\n{self._SPEC}')
		self.assertEqual(['WT-1', 'WT-2'], [s['id'] for s in slices])
		self.assertEqual(frozenset({201}), slices[0]['issue_nums'])
		eight = [f'scripts/Df/Harness/Arch/M{i}.py' for i in range(8)]
		nine = [*eight, 'scripts/Df/Harness/Arch/M8.py']
		ok_spec = f"## Subtask Slices\n1. `WT-1`: {', '.join((f'`{p}`' for p in eight))}.\n"
		bad_spec = f"## Subtask Slices\n1. `WT-1`: {', '.join((f'`{p}`' for p in nine))}.\n"
		self.assertIsNone(SubtaskSliceSpecification.check_membership(ok_spec, [eight[0]]))
		err = SubtaskSliceSpecification.check_membership(bad_spec, [nine[0]])
		self.assertTrue(None is not err and 'CROSS_SLICE_BUNDLING_DETECTED' in err)
		plat_nine = [*(f'scripts/Df/Harness/Platform/{p}/Adapter.py' for p in ('Antigravity', 'Codex', 'OpenCode')), *eight[:7]]
		with tempfile.TemporaryDirectory() as td:
			self.assertEqual(8, SubtaskSliceSpecification.slot_unit_count(plat_nine, Path(td)))
	# 2026-12-27 "Enforce parent design subtask slice boundaries in DesignProxyEvaluator and Enforcement": https://github.com/dmitry-ai/harness/issues/1049
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		a, b, g = ('scripts/Df/Harness/Arch/Alpha.py', 'scripts/Df/Harness/Arch/Beta.py', 'scripts/Df/Harness/Arch/Gamma.py')
		# 2026-12-27
		# "Pre-warm lazy tdd enforcement imports in T75 to prevent 100ms duration spikes":
		# https://github.com/dmitry-ai/harness/issues/1079
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			ev_dir = root / '\ua616/KB/Evidence/GitHub/dmitry-ai__harness'
			ev_dir.mkdir(parents=True)
			(ev_dir / 'issue-202.json').write_text(json.dumps({'body': 'Parent: #100\nSlice: `WT-2`\n', 'number': 202, 'parent_number': 100}), encoding='utf-8')
			ctx = {'active_urls': ('https://github.com/dmitry-ai/harness/issues/202',), 'design_issue_url': 'https://github.com/dmitry-ai/harness/issues/100', 'roots': (root,)}
			ctx_num = {'active_urls': ('https://github.com/dmitry-ai/harness/issues/201',), 'design_issue_url': 'https://github.com/dmitry-ai/harness/issues/100', 'roots': (root,)}
			with patch.object(StageAdapter, 'resolve_live_policy', return_value=TurnAspectPolicy.empty()), patch('agent_tools.path_registry.project_paths', side_effect=self._fake_pp), patch('agent_tools.path_registry.store_path', return_value=ev_dir.parent):
				self.assertIsNone(SubtaskSliceSpecification.check_membership(self._SPEC, [a, b]))
				cross = SubtaskSliceSpecification.check_membership(self._SPEC, [a, g])
				self.assertTrue(None is not cross and 'CROSS_SLICE_BUNDLING_DETECTED' in cross)
				err_bound = SubtaskSliceSpecification.check_membership(self._SPEC, [a], ctx)
				self.assertTrue(None is not err_bound and 'WT-2' in err_bound and 'CROSS_SLICE_BUNDLING_DETECTED' in err_bound)
				self.assertIsNone(SubtaskSliceSpecification.check_membership(self._SPEC, [g], ctx))
				self.assertIsNotNone(SubtaskSliceSpecification.check_membership(self._SPEC, [g], ctx_num))
	# 2026-12-27 "Enforce parent design subtask slice boundaries in DesignProxyEvaluator and Enforcement": https://github.com/dmitry-ai/harness/issues/1049
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		a, g = ('scripts/Df/Harness/Arch/Alpha.py', 'scripts/Df/Harness/Arch/Gamma.py')
		self.assertIsNone(SubtaskSliceSpecification.check_membership('## Problem\nNo slices declared.\n', [a, g]))
		waive = TurnAspectPolicy(grants={'exec5.issue_atomic_scope': frozenset({'any'})}, policy_sha256='w-slice')
		with patch.object(StageAdapter, 'resolve_live_policy', return_value=waive):
			self.assertIsNone(SubtaskSliceSpecification.check_membership(self._SPEC, [a, g], {'repo': Path('.')}))
	# 2026-12-27 "Enforce parent design subtask slice boundaries in DesignProxyEvaluator and Enforcement": https://github.com/dmitry-ai/harness/issues/1049
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			wt = root / 'wt'
			wt.mkdir()
			(wt / '.git').write_text('gitdir: ../repo/.git/worktrees/wt\n', encoding='utf-8')
			url = 'https://github.com/dmitry-ai/harness/issues/100'
			idx, _ = self._seed_design(root, url)
			src_b = f'# {url}\nclass Beta:\n\tdef run(self) -> int:\n\t\treturn 1\n'
			src_g = f'# {url}\nclass Gamma:\n\tdef run(self) -> int:\n\t\treturn 2\n'
			# 2026-12-27
			# "Pre-warm lazy tdd enforcement imports in T75 to prevent 100ms duration spikes":
			# https://github.com/dmitry-ai/harness/issues/1079
			with patch('agent_tools.tdd.enforcement._git_head_text', return_value=None), patch('agent_tools.path_registry.project_paths', side_effect=self._fake_pp), patch('agent_tools.path_registry.store_path', return_value=root / '\ua616/KB/Evidence/GitHub'), patch.object(WorktreeAuditPolicy, 'load_tracked_files', return_value={'scripts/Df/Harness/Arch/Alpha.py'}), patch.object(StageAdapter, 'resolve_live_policy', return_value=TurnAspectPolicy.empty()):
				st_ok, err_ok = DesignProxyEvaluator.evaluate_pre_tool_write('scripts/Df/Harness/Arch/Beta.py', None, src_b, {'triggered': True}, idx, [root], repo=wt, conversation_id=None)
				st_bad, err_bad = DesignProxyEvaluator.evaluate_pre_tool_write('scripts/Df/Harness/Arch/Gamma.py', None, src_g, {'triggered': True}, idx, [root], repo=wt, conversation_id=None)
			self.assertEqual(('matched', None), (st_ok, err_ok))
			self.assertEqual('design_mismatch', st_bad)
			self.assertTrue(None is not err_bad and 'CROSS_SLICE_BUNDLING_DETECTED' in err_bad)
	# 2026-12-27 "Enforce parent design subtask slice boundaries in DesignProxyEvaluator and Enforcement": https://github.com/dmitry-ai/harness/issues/1049
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			repo = root / 'repo'
			(repo / 'scripts/Df/Harness/Arch').mkdir(parents=True)
			url = 'https://github.com/dmitry-ai/harness/issues/100'
			idx, _ = self._seed_design(root, url)
			a_rel, g_rel = ('scripts/Df/Harness/Arch/Alpha.py', 'scripts/Df/Harness/Arch/Gamma.py')
			a_src = f'# {url}\nclass Alpha:\n\tdef run(self) -> int:\n\t\treturn 1\n'
			g_src = f'# {url}\nclass Gamma:\n\tdef run(self) -> int:\n\t\treturn 2\n'
			(repo / a_rel).write_text(a_src, encoding='utf-8')
			(repo / g_rel).write_text(g_src, encoding='utf-8')
			idx['approved_modules'] = {a_rel: {'sha256': hashlib.sha256(a_src.encode('utf-8')).hexdigest()}, g_rel: {'sha256': hashlib.sha256(g_src.encode('utf-8')).hexdigest()}}
			idx_p = root / '\ua616/data/arch-reviews/index.json'
			idx_p.parent.mkdir(parents=True, exist_ok=True)
			idx_p.write_text(json.dumps(idx), encoding='utf-8')
			# 2026-12-27
			# "Pre-warm lazy tdd enforcement imports in T75 to prevent 100ms duration spikes":
			# https://github.com/dmitry-ai/harness/issues/1079
			with patch.object(Enforcement, 'arch_index_paths', return_value=[idx_p]), patch.object(Enforcement, '_Enforcement__with_overlay_owner_paths', return_value=[idx_p]), patch('Df.Harness.Arch.Enforcement._git_head_text', return_value=None), patch('agent_tools.path_registry.project_paths', side_effect=self._fake_pp), patch('agent_tools.path_registry.store_path', return_value=root / '\ua616/KB/Evidence/GitHub'), patch.object(StageAdapter, 'resolve_live_policy', return_value=TurnAspectPolicy.empty()):
				errs = Enforcement().verify_staged(repo, [a_rel, g_rel], use_index=False, strict=True)
			self.assertTrue(any(('CROSS_SLICE_BUNDLING_DETECTED' in e for e in errs)), errs)
	# 2026-12-27
	# "Allow declared procedural modules in DesignProxyEvaluator":
	# https://github.com/dmitry-ai/harness/issues/1077
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			url = 'https://github.com/dmitry-ai/harness/issues/100'
			pkg_p = root / '\ua616/data/arch-reviews/packages/design-func.json'
			pkg_p.parent.mkdir(parents=True, exist_ok=True)
			pkg = {'allowed_cross_imports': ['Df.Harness'], 'declared_participants': ['scripts/Df/Harness/Arch/Alpha.py', 'Alpha', 'is_blind_reference_line', 'scripts/Df/Harness/lib/demo_ops.py', 'scripts/agent_tools/gates/demo_gate.py', 'scripts/Df/Harness/lib/bound_ops.py', 'bound_ops.required_fn'], 'issue_url': url, 'spec_text': ''}
			pkg_p.write_text(json.dumps(pkg), encoding='utf-8')
			idx = {'approved_modules': {}, 'approved_subjects': {'sub2': {'issue_url': url, 'kind': 'design', 'package': '\ua616/data/arch-reviews/packages/design-func.json'}}, 'open_findings': [], 'review_owners': {}}
			gate_src = f'# {url}\ndef check(name: str) -> None:\n\treturn None\n'
			lib_src = f'# {url}\ndef _helper() -> int:\n\treturn 1\n'
			wash_cls = f'# {url}\nclass WrongName:\n\tdef run(self) -> int:\n\t\treturn 1\n'
			with patch('agent_tools.tdd.enforcement._git_head_text', return_value=None), patch.object(StageAdapter, 'resolve_live_policy', return_value=TurnAspectPolicy.empty()), patch('Df.Harness.Arch.DesignProxyEvaluator.DesignIssueScopeResolver.resolve_parent_issue_url', return_value=url):
				self.assertEqual(('matched', None), DesignProxyEvaluator.evaluate_pre_tool_write('scripts/agent_tools/gates/demo_gate.py', None, gate_src, {'triggered': True}, idx, [root], repo=root, conversation_id=None))
				self.assertEqual(('matched', None), DesignProxyEvaluator.evaluate_pre_tool_write('scripts/Df/Harness/lib/demo_ops.py', None, lib_src, {'triggered': True}, idx, [root], repo=root, conversation_id=None))
				self.assertEqual('design_mismatch', DesignProxyEvaluator.evaluate_pre_tool_write('scripts/Df/Harness/lib/demo_ops.py', None, wash_cls, {'triggered': True}, idx, [root], repo=root, conversation_id=None)[0])
				self.assertEqual('design_mismatch', DesignProxyEvaluator.evaluate_pre_tool_write('scripts/Df/Harness/lib/bound_ops.py', None, lib_src, {'triggered': True}, idx, [root], repo=root, conversation_id=None)[0])
	# 2026-12-27
	# "Allow declared procedural modules in DesignProxyEvaluator":
	# https://github.com/dmitry-ai/harness/issues/1077
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root, url = (Path(td).resolve(), 'https://github.com/dmitry-ai/harness/issues/100')
			pkg_p = root / '\ua616/data/arch-reviews/packages/design-func2.json'
			pkg_p.parent.mkdir(parents=True, exist_ok=True)
			pkg = {'allowed_cross_imports': ['Df.Harness'], 'declared_participants': ['scripts/Df/Harness/Arch/Alpha.py', 'Alpha', 'is_blind_reference_line', 'scripts/Df/Harness/lib/demo_ops.py', 'demo_ops', 'scripts/Df/Harness/lib/bound_ops.py', 'bound_ops.required_fn'], 'issue_url': url, 'spec_text': ''}
			pkg_p.write_text(json.dumps(pkg), encoding='utf-8')
			idx = {'approved_modules': {}, 'approved_subjects': {'sub3': {'issue_url': url, 'kind': 'design', 'package': '\ua616/data/arch-reviews/packages/design-func2.json'}}, 'open_findings': [], 'review_owners': {}}
			ok_cases = (('scripts/Df/Harness/lib/demo_ops.py', f'# {url}\ndef _helper() -> int:\n\treturn 1\n'), ('scripts/Df/Harness/lib/bound_ops.py', f'# {url}\ndef required_fn() -> int:\n\treturn 1\n'))
			bad_cases = (('scripts/Df/Harness/lib/demo_ops.py', f'# {url}\nclass WrongName:\n\tdef is_blind_reference_line(self) -> int:\n\t\treturn 1\n'), ('scripts/Df/Harness/lib/demo_ops.py', f'# {url}\nclass _WrongName:\n\tdef run(self) -> int:\n\t\treturn 1\n'), ('scripts/Df/Harness/lib/bound_ops.py', f'# {url}\ndef is_blind_reference_line() -> int:\n\treturn 1\n'))
			with patch('agent_tools.tdd.enforcement._git_head_text', return_value=None), patch.object(StageAdapter, 'resolve_live_policy', return_value=TurnAspectPolicy.empty()), patch('Df.Harness.Arch.DesignProxyEvaluator.DesignIssueScopeResolver.resolve_parent_issue_url', return_value=url):
				for rel, src in ok_cases:
					self.assertEqual(('matched', None), DesignProxyEvaluator.evaluate_pre_tool_write(rel, None, src, {'triggered': True}, idx, [root], repo=root, conversation_id=None), rel)
				for rel, src in bad_cases:
					self.assertEqual('design_mismatch', DesignProxyEvaluator.evaluate_pre_tool_write(rel, None, src, {'triggered': True}, idx, [root], repo=root, conversation_id=None)[0], rel)
	# 2026-12-27
	# "Allow declared single-class path modules in DesignProxyEvaluator":
	# https://github.com/dmitry-ai/harness/issues/1113
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root, url = (Path(td).resolve(), 'https://github.com/dmitry-ai/harness/issues/100')
			pkg_p = root / '\ua616/data/arch-reviews/packages/design-cls.json'
			pkg_p.parent.mkdir(parents=True, exist_ok=True)
			pkg = {'allowed_cross_imports': ['Df.Harness'], 'declared_participants': ['scripts/Df/Harness/Codec/JsonlLineCodec.py', 'split_lines', 'parse_bytes_prefix', 'scripts/Df/Harness/Hook/TraceEventCache.py', 'scripts/Df/Harness/Hook/BoundMod.py', 'BoundMod.required_method'], 'issue_url': url, 'spec_text': '- **Pattern:** Adapter\n- **Category:** Structural\n- **Participants:** `scripts/Df/Harness/Codec/JsonlLineCodec.py` (`split_lines`, `parse_bytes_prefix`), `scripts/Df/Harness/Hook/TraceEventCache.py`, `scripts/Df/Harness/Hook/BoundMod.py` (`BoundMod.required_method`).\n'}
			pkg_p.write_text(json.dumps(pkg), encoding='utf-8')
			idx = {'approved_modules': {}, 'approved_subjects': {'sub4': {'issue_url': url, 'kind': 'design', 'package': '\ua616/data/arch-reviews/packages/design-cls.json'}}, 'open_findings': [], 'review_owners': {}}
			ok_cases = (('scripts/Df/Harness/Hook/TraceEventCache.py', f'# {url}\nclass TraceEventCache:\n\tclass Nested:\n\t\tpass\n\tdef run(self) -> int:\n\t\treturn 1\n'), ('scripts/Df/Harness/Hook/BoundMod.py', f'# {url}\nclass BoundMod:\n\tdef required_method(self) -> int:\n\t\treturn 1\n'))
			bad_cases = (('scripts/Df/Harness/Hook/TraceEventCache.py', f'# {url}\nclass WrongName:\n\tdef split_lines(self) -> int:\n\t\treturn 1\n'), ('scripts/Df/Harness/Hook/TraceEventCache.py', f'# {url}\ndef TraceEventCache() -> int:\n\treturn 1\n'), ('scripts/Df/Harness/Hook/TraceEventCache.py', f'# {url}\nclass TraceEventCache:\n\tpass\nclass wrong_helper:\n\tpass\n'), ('scripts/Df/Harness/Codec/JsonlLineCodec.py', f'# {url}\nclass JsonlLineCodec:\n\tdef other(self) -> int:\n\t\treturn 1\n'), ('scripts/Df/Harness/Hook/BoundMod.py', f'# {url}\nclass BoundMod:\n\tdef other_method(self) -> int:\n\t\treturn 1\n'), ('scripts/Df/Harness/Hook/Other.py', f'# {url}\nclass Other:\n\tdef run(self) -> int:\n\t\treturn 1\n'))
			with patch('agent_tools.tdd.enforcement._git_head_text', return_value=None), patch.object(StageAdapter, 'resolve_live_policy', return_value=TurnAspectPolicy.empty()), patch('Df.Harness.Arch.DesignProxyEvaluator.DesignIssueScopeResolver.resolve_parent_issue_url', return_value=url):
				for rel, src in ok_cases:
					self.assertEqual(('matched', None), DesignProxyEvaluator.evaluate_pre_tool_write(rel, None, src, {'triggered': True}, idx, [root], repo=root, conversation_id=None), rel)
				for rel, src in bad_cases:
					self.assertEqual('design_mismatch', DesignProxyEvaluator.evaluate_pre_tool_write(rel, None, src, {'triggered': True}, idx, [root], repo=root, conversation_id=None)[0], rel)
	# 2026-12-27
	# "Allow declared single-class path modules in DesignProxyEvaluator":
	# https://github.com/dmitry-ai/harness/issues/1113
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root, u1, u2 = (Path(td).resolve(), 'https://github.com/dmitry-ai/harness/issues/101', 'https://github.com/dmitry-ai/harness/issues/102')
			for name, pkg in (('single.json', {'allowed_cross_imports': ['Df.Harness'], 'declared_participants': ['scripts/Df/Harness/Arch/Foo.py', 'req_fn'], 'issue_url': u1, 'spec_text': ''}), ('dup.json', {'allowed_cross_imports': ['Df.Harness'], 'declared_participants': ['scripts/Df/Harness/Arch/Evaluator.py', 'Evaluator.evaluate_response', 'scripts/Df/Harness/Tdd/Evaluator.py'], 'issue_url': u2, 'spec_text': ''})):
				p = root / '\ua616/data/arch-reviews/packages' / name
				p.parent.mkdir(parents=True, exist_ok=True)
				p.write_text(json.dumps(pkg), encoding='utf-8')
			idx1 = {'approved_modules': {}, 'approved_subjects': {'s1': {'issue_url': u1, 'kind': 'design', 'package': '\ua616/data/arch-reviews/packages/single.json'}}, 'open_findings': [], 'review_owners': {}}
			idx2 = {'approved_modules': {}, 'approved_subjects': {'s2': {'issue_url': u2, 'kind': 'design', 'package': '\ua616/data/arch-reviews/packages/dup.json'}}, 'open_findings': [], 'review_owners': {}}
			with patch('agent_tools.tdd.enforcement._git_head_text', return_value=None), patch.object(StageAdapter, 'resolve_live_policy', return_value=TurnAspectPolicy.empty()):
				with patch('Df.Harness.Arch.DesignProxyEvaluator.DesignIssueScopeResolver.resolve_parent_issue_url', return_value=u1):
					self.assertEqual('design_mismatch', DesignProxyEvaluator.evaluate_pre_tool_write('scripts/Df/Harness/Arch/Foo.py', None, f'# {u1}\nclass Foo:\n\tdef other(self) -> int:\n\t\treturn 1\n', {'triggered': True}, idx1, [root], repo=root, conversation_id=None)[0])
				with patch('Df.Harness.Arch.DesignProxyEvaluator.DesignIssueScopeResolver.resolve_parent_issue_url', return_value=u2):
					self.assertEqual(('matched', None), DesignProxyEvaluator.evaluate_pre_tool_write('scripts/Df/Harness/Tdd/Evaluator.py', None, f'# {u2}\nclass Evaluator:\n\tdef evaluate_tdd(self) -> int:\n\t\treturn 1\n', {'triggered': True}, idx2, [root], repo=root, conversation_id=None))
	# 2026-12-27
	# "Allow declared single-class path modules in DesignProxyEvaluator":
	# https://github.com/dmitry-ai/harness/issues/1113
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root, url = (Path(td).resolve(), 'https://github.com/dmitry-ai/harness/issues/103')
			spec = '- **Pattern:** Adapter\n- **Category:** Structural\n- **Participants:** `scripts/Df/Harness/Codec/JsonlLineCodec.py` (`split_lines()`, `parse_bytes_prefix()`), `scripts/Df/Harness/Hook/TraceEventCache.py` (GoF `Client` reading `state.json` via `Other.run` and `HARNESS_FLAG`), `scripts/Df/Harness/lib/code_size_ops.py` (`code_size_ops`), `scripts/Df/Harness/Hook/BoundMod.py`, `BoundMod.py` (`BoundMod.required_method`), `scripts/Df/Harness/Arch/Unclosed.py` (' + 'a' * 40 + ' (nested (deep))\n'
			pkg_p = root / '\ua616/data/arch-reviews/packages/edge.json'
			pkg_p.parent.mkdir(parents=True, exist_ok=True)
			pkg_p.write_text(json.dumps({'allowed_cross_imports': ['Df.Harness'], 'declared_participants': ['scripts/Df/Harness/Codec/JsonlLineCodec.py', 'split_lines', 'scripts/Df/Harness/Hook/TraceEventCache.py', 'scripts/Df/Harness/lib/code_size_ops.py', 'scripts/Df/Harness/Hook/BoundMod.py', 'BoundMod.py', 'BoundMod.required_method'], 'issue_url': url, 'spec_text': spec}), encoding='utf-8')
			idx = {'approved_modules': {}, 'approved_subjects': {'s': {'issue_url': url, 'kind': 'design', 'package': '\ua616/data/arch-reviews/packages/edge.json'}}, 'open_findings': [], 'review_owners': {}}
			with patch('agent_tools.tdd.enforcement._git_head_text', return_value=None), patch.object(StageAdapter, 'resolve_live_policy', return_value=TurnAspectPolicy.empty()), patch('Df.Harness.Arch.DesignProxyEvaluator.DesignIssueScopeResolver.resolve_parent_issue_url', return_value=url):
				self.assertEqual(('matched', None), DesignProxyEvaluator.evaluate_pre_tool_write('scripts/Df/Harness/Hook/TraceEventCache.py', None, f'# {url}\nclass TraceEventCache:\n\tpass\n', {'triggered': True}, idx, [root], repo=root, conversation_id=None))
				self.assertEqual(('matched', None), DesignProxyEvaluator.evaluate_pre_tool_write('scripts/Df/Harness/lib/code_size_ops.py', None, f'# {url}\ndef check() -> int:\n\treturn 1\n', {'triggered': True}, idx, [root], repo=root, conversation_id=None))
				for rel, src in (('scripts/Df/Harness/Codec/JsonlLineCodec.py', f'# {url}\nclass JsonlLineCodec:\n\tdef other(self) -> int:\n\t\treturn 1\n'), ('scripts/Df/Harness/Hook/TraceEventCache.py', f'# {url}\nclass split_lines:\n\tpass\n'), ('scripts/Df/Harness/Hook/TraceEventCache.py', f'# {url}\nclass required_method:\n\tpass\n'), ('scripts/Df/Harness/Hook/BoundMod.py', f'# {url}\nclass BoundMod:\n\tdef other(self) -> int:\n\t\treturn 1\n')):
					self.assertEqual('design_mismatch', DesignProxyEvaluator.evaluate_pre_tool_write(rel, None, src, {'triggered': True}, idx, [root], repo=root, conversation_id=None)[0], rel)
	# 2026-12-29
	# "Merge nested Markdown bullets in SubtaskSliceSpecification slice extraction":
	# https://github.com/dmitry-ai/harness/issues/1260
	# @used-by :mod:`unittest`
	def t11(self) -> None:
		a, b, g = ('scripts/Df/Harness/Arch/Alpha.py', 'scripts/Df/Harness/Arch/Beta.py', 'scripts/Df/Harness/Arch/Gamma.py')
		nested = (
			'## Subtask Slices\n'
			'1. **Slice 1 — First (`<= 2` prod files):**\n'
			f'   - `{a}`\n'
			f'   - `{b}`\n'
			'1. **Slice 2 — Second (`<= 1` prod file):**\n'
			f'   - `{g}`\n'
		)
		slices = SubtaskSliceSpecification.parse_slices(nested)
		self.assertEqual(2, len(slices))
		self.assertEqual((a, b), slices[0]['paths'])
		self.assertEqual((g,), slices[1]['paths'])
		self.assertIsNone(SubtaskSliceSpecification.check_membership(nested, [a, b]))
		err = SubtaskSliceSpecification.check_membership(nested, [a, g])
		self.assertTrue(None is not err and 'CROSS_SLICE_BUNDLING_DETECTED' in err)
	# 2026-12-30
	# "Fix AST conflict-marker baseline handling in PreToolUse architecture proxy":
	# https://github.com/dmitry-ai/harness/issues/1409
	# @used-by :mod:`unittest`
	def t12(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root, url, rel = (Path(td).resolve(), 'https://github.com/dmitry-ai/harness/issues/100', 'scripts/Df/Harness/Arch/Alpha.py')
			(root / '.git').mkdir()
			(root / '.git/MERGE_HEAD').write_text('deadbeef\n', encoding='utf-8')
			idx, _ = self._seed_design(root, url)
			body = ('class Alpha:', '\tpass', '')
			head_src, merge_src = ('\n'.join(('import agent_tools.mod_a', *body)), '\n'.join(('import agent_tools.mod_b', *body)))
			conflict_src = '\n'.join(('<<<<<<< HEAD', 'import agent_tools.mod_a', '=======', 'import agent_tools.mod_b', '>>>>>>> main', *body))
			resolved_ok = '\n'.join((f'# {url}', 'import agent_tools.mod_a', 'import agent_tools.mod_b', *body))
			resolved_bad = '\n'.join((f'# {url}', 'import agent_tools.mod_a', 'import agent_tools.mod_b', 'import agent_tools.mod_x', *body))
			with patch('agent_tools.tdd.enforcement._git_head_text', return_value=head_src), patch('Df.Core.Git.GitBatchBlobReader.GitBatchBlobReader.read_batch_text', return_value={f'MERGE_HEAD:{rel}': merge_src}), patch.object(StageAdapter, 'resolve_live_policy', return_value=TurnAspectPolicy.empty()), patch('Df.Harness.Arch.DesignProxyEvaluator.DesignIssueScopeResolver.resolve_parent_issue_url', return_value=url):
				self.assertEqual(('matched', None), DesignProxyEvaluator.evaluate_pre_tool_write(rel, conflict_src, resolved_ok, {'triggered': True}, idx, [root], repo=root, conversation_id=None))
				st_bad, err_bad = DesignProxyEvaluator.evaluate_pre_tool_write(rel, conflict_src, resolved_bad, {'triggered': True}, idx, [root], repo=root, conversation_id=None)
			self.assertTrue('design_mismatch' == st_bad and None is not err_bad and 'agent_tools.mod_x' in err_bad)
	# 2026-12-30
	# "Fix AST conflict-marker baseline handling in PreToolUse architecture proxy":
	# https://github.com/dmitry-ai/harness/issues/1409
	# @used-by :mod:`unittest`
	def t13(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root, rel = (Path(td).resolve(), 'scripts/Df/Harness/Arch/Alpha.py')
			(root / '.git').mkdir()
			tgt = root / rel
			tgt.parent.mkdir(parents=True)
			head_src = '\n'.join(('import pkg_a', 'class Alpha:', '\tpass', ''))
			tgt.write_text('\n'.join(('<<<<<<< HEAD', '# @used-by a', '=======', '# @used-by b', '>>>>>>> main', head_src)), encoding='utf-8')
			resolved_comment = '\n'.join(('# @used-by a', '# @used-by b', head_src))
			empty_idx = {'approved_modules': {}, 'approved_subjects': {}, 'open_findings': [], 'review_owners': {}}
			blocked_idx = {**empty_idx, 'open_findings': [{'description': 'fix me', 'id': 'F-1', 'severity': 'significant', 'status': 'open', 'target': rel}]}
			args = {'Content': resolved_comment, 'Path': str(tgt)}
			payload = {'cwd': str(root), 'enforce_arch_audit': True}
			with patch('Df.Harness.Arch.Enforcement._git_head_text', return_value=head_src), patch('Df.Harness.Arch.Enforcement.RepoReceiptSpecification.load_scoped_index', return_value=(empty_idx, [root])):
				self.assertIsNone(Enforcement.evaluate_pre_tool_use('write_file', args, payload))
				reg_p = root / 'scripts/cli_registry.py'
				reg_p.write_text(head_src, encoding='utf-8')
				self.assertIsNone(Enforcement.evaluate_pre_tool_use('write_file', {'Content': resolved_comment, 'Path': str(reg_p)}, payload))
			with patch('Df.Harness.Arch.Enforcement._git_head_text', return_value=head_src), patch('Df.Harness.Arch.Enforcement.RepoReceiptSpecification.load_scoped_index', return_value=(blocked_idx, [root])):
				self.assertIsNotNone(Enforcement.evaluate_pre_tool_use('write_file', args, payload))
	# 2026-12-30
	# "Fix AST conflict-marker baseline handling in PreToolUse architecture proxy":
	# https://github.com/dmitry-ai/harness/issues/1409
	# @used-by :mod:`unittest`
	def t14(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root, url, rel = (Path(td).resolve(), 'https://github.com/dmitry-ai/harness/issues/100', 'scripts/Df/Harness/Arch/Alpha.py')
			(root / '.git').mkdir()
			(root / '.git/CHERRY_PICK_HEAD').write_text('deadbeef\n', encoding='utf-8')
			tgt = root / rel
			tgt.parent.mkdir(parents=True)
			head_src = '\n'.join(('import agent_tools.mod_a', 'class Alpha:', '\tv = 1', ''))
			pick_src = '\n'.join(('import agent_tools.mod_b', 'class Alpha:', '\tv = 1', ''))
			tgt.write_text('\n'.join(('<<<<<<< HEAD', 'import agent_tools.mod_a', '=======', 'import agent_tools.mod_b', '>>>>>>> pick', 'class Alpha:', '\tv = 1', '')), encoding='utf-8')
			minor_edit = '\n'.join(('import agent_tools.mod_a', 'class Alpha:', '\tv = 2', ''))
			staged_both = '\n'.join((f'# {url}', 'import agent_tools.mod_a', 'import agent_tools.mod_b', 'class Alpha:', '\tv = 2', ''))
			idx, _ = self._seed_design(root, url)
			empty_idx = {'approved_modules': {}, 'approved_subjects': {}, 'open_findings': [], 'review_owners': {}}
			payload = {'cwd': str(root), 'enforce_arch_audit': True}
			with patch('Df.Harness.Arch.Enforcement._git_head_text', return_value=head_src), patch('Df.Harness.Arch.Enforcement.RepoReceiptSpecification.load_scoped_index', return_value=(empty_idx, [root])):
				self.assertIsNone(Enforcement.evaluate_pre_tool_use('write_file', {'Content': head_src, 'Path': str(tgt)}, payload))
				self.assertIsNone(Enforcement.evaluate_pre_tool_use('write_file', {'Content': minor_edit, 'Path': str(tgt)}, payload))
			with patch('Df.Harness.Arch.Enforcement._git_head_text', return_value=head_src), patch('Df.Harness.Arch.Enforcement._git_index_text', return_value=staged_both), patch('Df.Core.Git.GitBatchBlobReader.GitBatchBlobReader.read_batch_text', return_value={f'CHERRY_PICK_HEAD:{rel}': pick_src}), patch('Df.Harness.Arch.Enforcement.RepoReceiptSpecification.load_scoped_index', return_value=(idx, [root])), patch.object(StageAdapter, 'resolve_live_policy', return_value=TurnAspectPolicy.empty()), patch('Df.Harness.Arch.DesignProxyEvaluator.DesignIssueScopeResolver.resolve_parent_issue_url', return_value=url):
				self.assertEqual([], Enforcement().verify_staged(root, [rel], use_index=True, strict=True))
	# 2026-12-27
	# "Pre-warm lazy tdd enforcement imports in T75 to prevent 100ms duration spikes":
	# https://github.com/dmitry-ai/harness/issues/1079
	# @used-by :meth:`T75.t2()`
	# @used-by :meth:`T75.t4()`
	# @used-by :meth:`T75.t5()`
	@staticmethod
	def _fake_pp(rt: Path) -> SimpleNamespace:
		return SimpleNamespace(evidence_dir=Path(rt) / '\ua616/KB/Evidence')
	# 2026-12-27 "Enforce parent design subtask slice boundaries in DesignProxyEvaluator and Enforcement": https://github.com/dmitry-ai/harness/issues/1049
	# @used-by :meth:`T75.t12()`
	# @used-by :meth:`T75.t14()`
	# @used-by :meth:`T75.t4()`
	# @used-by :meth:`T75.t5()`
	@classmethod
	def _seed_design(cls, root: Path, issue_url: str) -> tuple[dict, str]:
		pkg_rel = 'ꘖ/data/arch-reviews/packages/design-demo.json'
		pkg_p = root / pkg_rel
		pkg_p.parent.mkdir(parents=True, exist_ok=True)
		pkg = {'allowed_cross_imports': ['Df.Harness'], 'declared_participants': ['scripts/Df/Harness/Arch/Alpha.py', 'scripts/Df/Harness/Arch/Beta.py', 'scripts/Df/Harness/Arch/Gamma.py'], 'issue_url': issue_url, 'spec_text': cls._SPEC}
		pkg_p.write_text(json.dumps(pkg), encoding='utf-8')
		idx = {'approved_modules': {}, 'approved_subjects': {'sub1': {'issue_url': issue_url, 'kind': 'design', 'package': pkg_rel}}, 'open_findings': [], 'review_owners': {}}
		return (idx, pkg_rel)
