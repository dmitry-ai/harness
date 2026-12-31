# 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from Df.Harness.Aspect.AspectCatalog import AspectCatalog
from Df.Harness.Aspect.HarnessGateSpecs import HarnessGateSpecs
from Df.Harness.Aspect.Polarity import Polarity
from Df.Harness.Aspect.StageAdapter import StageAdapter
from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
from Df.Harness.Cli.GitShim import GitShim
from Df.Harness.Gate.FreestyleReadOnlyGuard import FreestyleReadOnlyGuard
from Df.Harness.Gate.GateEnforcementPolicy import GateEnforcementPolicy
from Df.Harness.Gate.PreToolRegistry import PreToolRegistry
from Df.Harness.Git.HookRunner import HookRunner
from Df.Harness.Git.LocalTagRefReader import LocalTagRefReader
from Df.Harness.Git.MainCheckoutMutationSpecification import MainCheckoutMutationSpecification
from Df.Harness.Git.RepoGate import RepoGate
import atexit
import shutil
import tempfile
import unittest
# 2026-12-31
# "Enforce Git tag immutability across Harness Git enforcement planes":
# https://github.com/dmitry-ai/harness/issues/1529
class T223(unittest.TestCase):
	_TMP = Path(tempfile.mkdtemp(prefix='df_t221_')).resolve()
	atexit.register(shutil.rmtree, _TMP, True)
	# 2026-12-31
	# "Enforce Git tag immutability across Harness Git enforcement planes":
	# https://github.com/dmitry-ai/harness/issues/1529
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		from Df.Harness.Git.TagImmutabilitySpecification import TagImmutabilitySpecification
		reg = AspectCatalog.build_registry()
		spec = reg.get(TagImmutabilitySpecification.ASPECT_ID)
		self.assertIsNotNone(spec)
		self.assertEqual(('git.tag_immutability', Polarity.DEFAULT_ENFORCED, True), (spec.id, spec.polarity, spec.waivable))
		self.assertTrue(any(('а' <= ch.lower() <= 'я' or 'ё' == ch.lower() for ch in spec.description)))
		self.assertNotIn('git.tag_immutability', reg.get('gate.git_write').id)
	# 2026-12-31
	# "Enforce Git tag immutability across Harness Git enforcement planes":
	# https://github.com/dmitry-ai/harness/issues/1529
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		from Df.Harness.Git.TagImmutabilitySpecification import TagImmutabilitySpecification
		bad = (
			['git', 'tag', '-d', '11.7.4'], ['git', 'tag', '--delete', '11.7.4'], ['git', 'tag', '-f', '11.7.4'], ['git', 'tag', '--force', '11.7.4'], ['git', 'tag', '-af', '11.7.4', '-m', 'x'], ['git', 'tag', '-df', '11.7.4'],
			['git', 'update-ref', '-d', 'refs/tags/11.7.4'], ['git', 'update-ref', 'refs/tags/11.7.4', 'a' * 40], ['git', 'update-ref', '--stdin'], ['git', 'update-ref', '--stdin', '-z'],
			['git', 'push', '-f', 'origin', 'main'], ['git', 'push', '--force', 'origin', 'main'], ['git', 'push', '--force-with-lease', 'origin', 'main'], ['git', 'push', '--delete', 'origin', '11.7.4'], ['git', 'push', '-d', 'origin', '11.7.4'], ['git', 'push', '--prune', 'origin'], ['git', 'push', '--mirror', 'origin'], ['git', 'push', 'origin', ':refs/tags/11.7.4'], ['git', 'push', 'origin', ':11.7.4'], ['git', 'push', 'origin', '+refs/tags/11.7.4:refs/tags/11.7.4'],
		)
		ok = (
			['git', 'tag', '11.7.5'], ['git', 'tag', '-a', '-m', 'fix draft', '11.7.5'], ['git', 'tag', '-mfix', '11.7.5'], ['git', 'tag', '-l'],
			['git', 'update-ref', 'refs/heads/dev', 'a' * 40], ['git', 'push', 'origin', 'main'], ['git', 'push', 'origin', 'refs/tags/11.7.5'],
		)
		for argv in bad:
			self.assertIsNotNone(TagImmutabilitySpecification.argv_violation(argv), msg=str(argv))
		for argv in ok:
			self.assertIsNone(TagImmutabilitySpecification.argv_violation(argv), msg=str(argv))
	# 2026-12-31
	# "Enforce Git tag immutability across Harness Git enforcement planes":
	# https://github.com/dmitry-ai/harness/issues/1529
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		from Df.Harness.Git.TagImmutabilitySpecification import TagImmutabilitySpecification
		z, a, b = ('0' * 40, 'a' * 40, 'b' * 40)
		self.assertIsNotNone(TagImmutabilitySpecification.verify_pre_push_lines([f'(delete) {z} refs/tags/11.7.4 {a}']))
		self.assertIsNotNone(TagImmutabilitySpecification.verify_pre_push_lines([f'refs/tags/11.7.4 {b} refs/tags/11.7.4 {a}']))
		self.assertIsNone(TagImmutabilitySpecification.verify_pre_push_lines([f'refs/tags/11.7.5 {b} refs/tags/11.7.5 {z}']))
		self.assertIsNone(TagImmutabilitySpecification.verify_pre_push_lines([f'refs/tags/2026-12-31 {a} refs/tags/2026-12-31 {a}']))
		self.assertIsNone(TagImmutabilitySpecification.verify_pre_push_lines([f'refs/heads/main {b} refs/heads/main {a}']))
	# 2026-12-31
	# "Enforce Git tag immutability across Harness Git enforcement planes":
	# https://github.com/dmitry-ai/harness/issues/1529
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		from Df.Harness.Git.TagImmutabilitySpecification import TagImmutabilitySpecification
		repo, a, b = (self._mk_repo('t4'), 'a' * 40, 'b' * 40)
		rem_calls: list[str] = []
		rem_fn = lambda _r, rem: (rem_calls.append(rem), {'11.7.4': a, '2026-12-31': a})[1]
		loc_fn = lambda _r: {'11.7.4': b, '11.7.5': b, '2026-12-31': a, 'v2': b}
		self.assertIsNotNone(TagImmutabilitySpecification.verify_push_remote_tags(repo, ['origin', 'refs/tags/11.7.4'], remote_tags_fn=rem_fn, local_tags_fn=loc_fn))
		self.assertIsNotNone(TagImmutabilitySpecification.verify_push_remote_tags(repo, ['origin', '11.7.4'], remote_tags_fn=rem_fn, local_tags_fn=loc_fn))
		self.assertIsNotNone(TagImmutabilitySpecification.verify_push_remote_tags(repo, ['--tags', 'origin'], remote_tags_fn=rem_fn, local_tags_fn=loc_fn))
		self.assertIsNotNone(TagImmutabilitySpecification.verify_push_remote_tags(repo, ['origin', 'HEAD:refs/tags/11.7.4'], remote_tags_fn=rem_fn, local_tags_fn=loc_fn))
		self.assertIsNotNone(TagImmutabilitySpecification.verify_push_remote_tags(repo, ['origin', f'{b}:refs/tags/11.7.4'], remote_tags_fn=rem_fn, local_tags_fn=loc_fn))
		self.assertIsNone(TagImmutabilitySpecification.verify_push_remote_tags(repo, ['origin', f'{a}:refs/tags/11.7.4'], remote_tags_fn=rem_fn, local_tags_fn=loc_fn))
		self.assertIsNone(TagImmutabilitySpecification.verify_push_remote_tags(repo, ['origin', 'refs/tags/11.7.5'], remote_tags_fn=rem_fn, local_tags_fn=loc_fn))
		self.assertIsNone(TagImmutabilitySpecification.verify_push_remote_tags(repo, ['origin', 'refs/tags/2026-12-31'], remote_tags_fn=rem_fn, local_tags_fn=loc_fn))
		before = len(rem_calls)
		self.assertIsNone(TagImmutabilitySpecification.verify_push_remote_tags(repo, ['origin', 'main'], remote_tags_fn=rem_fn, local_tags_fn=loc_fn))
		self.assertEqual(before, len(rem_calls))
	# 2026-12-31
	# "Enforce Git tag immutability across Harness Git enforcement planes":
	# https://github.com/dmitry-ai/harness/issues/1529
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		from Df.Harness.Git.TagImmutabilitySpecification import TagImmutabilitySpecification
		repo, a, b = (self._mk_repo('t5'), 'a' * 40, 'b' * 40)
		rem_fn = lambda _r, _rem: {'11.7.4': a}
		fake_read = lambda _s, args, **_kw: SimpleNamespace(returncode=0, stdout=(f'{a}\t\t11.7.4\n{b}\t\tv2\n' if 'for-each-ref' == args[0] else f'{b}\n').encode('utf-8'))
		with patch.object(RepoGate, 'run_read', fake_read):
			with patch.object(LocalTagRefReader, 'resolve_tag_oid', return_value=(None, True)):
				self.assertIsNotNone(TagImmutabilitySpecification.verify_push_remote_tags(repo, ['origin', 'refs/tags/v2:refs/tags/11.7.4'], remote_tags_fn=rem_fn))
			with patch.object(LocalTagRefReader, 'resolve_tag_oid', return_value=(None, False)):
				self.assertIsNotNone(TagImmutabilitySpecification.verify_push_remote_tags(repo, ['origin', 'HEAD:refs/tags/11.7.4'], remote_tags_fn=rem_fn))
		self.assertIsNotNone(TagImmutabilitySpecification.command_violation('$t = "11.7.4"; git push origin :refs/tags/$t'))
		self.assertIsNotNone(TagImmutabilitySpecification.command_violation('git update-ref --stdin'))
		self.assertIsNone(TagImmutabilitySpecification.command_violation('git tag -l && git push origin main'))
		pol_tag = TurnAspectPolicy(grants={'git.tag_immutability': frozenset({'any'})}, policy_sha256='t1')
		with patch.object(StageAdapter, 'resolve_policy_for_pre_tool', return_value=pol_tag) as m_pre:
			self.assertTrue(TagImmutabilitySpecification.is_waived(payload={'sessionId': 's1', 'cwd': str(repo)}))
		m_pre.assert_called_once()
	# 2026-12-31
	# "Enforce Git tag immutability across Harness Git enforcement planes":
	# https://github.com/dmitry-ai/harness/issues/1529
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		from Df.Harness.Git.TagImmutabilitySpecification import TagImmutabilitySpecification
		repo = self._mk_repo('t6')
		pol_empty = TurnAspectPolicy.empty()
		pol_tag = TurnAspectPolicy(grants={'git.tag_immutability': frozenset({'shell'})}, policy_sha256='t2')
		pol_intr = TurnAspectPolicy.empty().with_freestyle(True, intrinsic=True)
		with patch('Df.Harness.Cli.GitShim.is_agent_git_context', return_value=True), patch.object(MainCheckoutMutationSpecification, 'verify_or_raise'), patch.object(RepoGate, 'ensure_hooks') as m_hooks, patch.object(RepoGate, 'verify_push_blob_sizes'):
			with patch.object(StageAdapter, 'resolve_live_policy', return_value=pol_empty):
				GitShim(['tag', '-l'], cwd=repo).run()
				m_hooks.assert_not_called()
				for argv in (['tag', '-d', '11.7.4'], ['update-ref', '-d', 'refs/tags/11.7.4'], ['update-ref', '--stdin'], ['push', 'origin', ':refs/tags/11.7.4']):
					with self.assertRaisesRegex(ValueError, 'tag_immutability'):
						GitShim(argv, cwd=repo).run()
				with patch.object(TagImmutabilitySpecification, 'verify_push_remote_tags', return_value='EXEC-5 / git.tag_immutability: collision'), self.assertRaisesRegex(ValueError, 'collision'):
					GitShim(['push', 'origin', 'refs/tags/11.7.4'], cwd=repo).run()
			with patch.object(StageAdapter, 'resolve_live_policy', return_value=pol_intr), self.assertRaisesRegex(ValueError, 'tag_immutability'):
				GitShim(['tag', '-f', '11.7.4'], cwd=repo).run()
			with patch.object(StageAdapter, 'resolve_live_policy', return_value=pol_tag):
				GitShim(['tag', '-f', '11.7.4'], cwd=repo).run()
				GitShim(['push', '--force', 'origin', 'refs/tags/11.7.4:refs/tags/11.7.4'], cwd=repo).run()
	# 2026-12-31
	# "Enforce Git tag immutability across Harness Git enforcement planes":
	# https://github.com/dmitry-ai/harness/issues/1529
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		repo, z, a, b = (self._mk_repo('t7'), '0' * 40, 'a' * 40, 'b' * 40)
		rg = RepoGate(repo)
		hr = HookRunner(rg)
		pol_empty = TurnAspectPolicy.empty()
		pol_tag = TurnAspectPolicy(grants={'git.tag_immutability': frozenset({'any'})}, policy_sha256='t3')
		pol_intr = TurnAspectPolicy.empty().with_freestyle(True, intrinsic=True)
		with patch.object(rg, 'verify_push_blob_sizes'):
			with patch.object(StageAdapter, 'resolve_live_policy', return_value=pol_empty):
				self.assertEqual(2, hr.run('pre-push', stdin_text=f'(delete) {z} refs/tags/11.7.4 {a}\n', agent_context=True))
				self.assertEqual(2, hr.run('pre-push', stdin_text=f'refs/tags/11.7.4 {b} refs/tags/11.7.4 {a}\n', agent_context=True))
				self.assertEqual(0, hr.run('pre-push', stdin_text=f'refs/tags/11.7.5 {b} refs/tags/11.7.5 {z}\n', agent_context=True))
				self.assertEqual(0, hr.run('pre-push', stdin_text=f'refs/tags/2026-12-31 {a} refs/tags/2026-12-31 {a}\n', agent_context=True))
			with patch.object(StageAdapter, 'resolve_live_policy', return_value=pol_intr):
				self.assertEqual(2, hr.run('pre-push', stdin_text=f'refs/tags/11.7.4 {b} refs/tags/11.7.4 {a}\n', agent_context=True))
			with patch.object(StageAdapter, 'resolve_live_policy', return_value=pol_tag):
				self.assertEqual(0, hr.run('pre-push', stdin_text=f'refs/tags/11.7.4 {b} refs/tags/11.7.4 {a}\n', agent_context=True))
	# 2026-12-31
	# "Enforce Git tag immutability across Harness Git enforcement planes":
	# https://github.com/dmitry-ai/harness/issues/1529
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		from Df.Harness.Git.TagImmutabilitySpecification import TagImmutabilitySpecification
		repo, a, b = (self._mk_repo('t8'), 'a' * 40, 'b' * 40)
		rem_calls, git_calls = ([], [])
		rem_fn = lambda _r, rem: (rem_calls.append(rem), {'11.7.4': a, 'dev': a})[1]
		ls_out = f"{'9' * 40}\trefs/tags/11.7.4\n{a}\trefs/tags/11.7.4^{{}}\n"
		fake_read = lambda _s, args, **_kw: (git_calls.append(args[0]), SimpleNamespace(returncode=0, stdout=(ls_out if 'ls-remote' == args[0] else (f'{a}\t\t11.7.4\n{b}\t\tv2\n' if 'for-each-ref' == args[0] else f'{b}\n')).encode('utf-8')))[1]
		with patch.object(RepoGate, 'run_read', fake_read):
			self.assertIsNotNone(TagImmutabilitySpecification.verify_push_remote_tags(repo, ['origin', 'refs/tags/11.7.4'], local_tags_fn=lambda _r: {'11.7.4': b}))
			with patch.object(LocalTagRefReader, 'resolve_tag_oid', return_value=(None, True)):
				self.assertIsNotNone(TagImmutabilitySpecification.verify_push_remote_tags(repo, ['origin', 'refs/tags/v2:11.7.4'], remote_tags_fn=rem_fn))
			with patch.object(LocalTagRefReader, 'resolve_tag_oid', return_value=(None, False)):
				self.assertIsNotNone(TagImmutabilitySpecification.verify_push_remote_tags(repo, ['--tags', 'origin', 'HEAD:refs/tags/11.7.4'], remote_tags_fn=rem_fn))
				rem_calls.clear()
				git_calls.clear()
				self.assertIsNone(TagImmutabilitySpecification.verify_push_remote_tags(repo, ['origin', 'dev'], remote_tags_fn=rem_fn))
				self.assertEqual(([], []), (rem_calls, git_calls))
	# 2026-12-31 "Add isolated TagImmutabilityGate PreToolUse gate":
	# https://github.com/dmitry-ai/harness/issues/1540
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		repo = self._mk_repo('t9')
		self.assertIn('tag_immutability', PreToolRegistry.BUILTIN_TOOLS_MANIFEST)
		self.assertIn('tag_immutability', GateEnforcementPolicy.NON_WAIVABLE_PRE_TOOL_MODULES)
		self.assertEqual(('git.tag_immutability',), HarnessGateSpecs.aspect_ids_for_pre_tool('tag_immutability'))
		subset = [g for g in PreToolRegistry.discover(tool_name='run_command') if g['module'] in ('agent_tools.gates.git_write', 'agent_tools.gates.tag_immutability')]
		self.assertEqual(2, len(subset))
		pol_gw = TurnAspectPolicy(grants={'gate.git_write': frozenset({'any'})}, policy_sha256='gw1')
		pol_ti = TurnAspectPolicy(grants={'git.tag_immutability': frozenset({'shell'})}, policy_sha256='ti1')
		with patch.object(PreToolRegistry, 'discover', return_value=subset), patch.object(FreestyleReadOnlyGuard, 'fast_path_decision', return_value=None), patch.object(GateEnforcementPolicy, 'resolve_pre_tool_lease', return_value=None), patch.object(StageAdapter, 'refresh_on_pre_tool_denial', return_value=None):
			with patch.object(StageAdapter, 'resolve_policy_for_pre_tool', return_value=pol_gw):
				d_tag = PreToolRegistry().run('run_command', {'CommandLine': 'git tag -d 11.7.4'}, {'cwd': str(repo)}, record_stall=False)
				d_push = PreToolRegistry().run('run_command', {'CommandLine': 'git push origin :refs/tags/11.7.4'}, {'cwd': str(repo)}, record_stall=False)
			with patch.object(StageAdapter, 'resolve_policy_for_pre_tool', return_value=pol_ti):
				a_tag = PreToolRegistry().run('run_command', {'CommandLine': 'git tag -d 11.7.4'}, {'cwd': str(repo)}, record_stall=False)
				d_nv = PreToolRegistry().run('run_command', {'CommandLine': 'git commit --no-verify -m x'}, {'cwd': str(repo)}, record_stall=False)
		self.assertTrue('deny' == d_tag['decision'] and 'tag_immutability' in str(d_tag.get('reason')) and 'deny' == d_push['decision'])
		self.assertTrue('allow' == a_tag['decision'] and 'deny' == d_nv['decision'])
	# 2026-12-31 "Add isolated TagImmutabilityGate PreToolUse gate":
	# https://github.com/dmitry-ai/harness/issues/1540
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		from Df.Harness.Gate.TagImmutabilityGate import TagImmutabilityGate
		repo = self._mk_repo('t10')
		gate = TagImmutabilityGate()
		self.assertIsNone(gate.check('run_command', {'CommandLine': 'echo hello'}, {}))
		self.assertIsNone(gate.check('write_file', {'CommandLine': 'git tag -d 11.7.4'}, {}))
		subset = [g for g in PreToolRegistry.discover(tool_name='run_command') if 'agent_tools.gates.tag_immutability' == g['module']]
		seen: list[tuple[str, tuple[str, ...]]] = []
		pol_ti = TurnAspectPolicy(grants={'git.tag_immutability': frozenset({'any'})}, policy_sha256='ti2')
		ref_fn = lambda _p, mk, _s, _r: (seen.append((str(mk), HarnessGateSpecs.aspect_ids_for_pre_tool(mk))), pol_ti)[1]
		with patch.object(PreToolRegistry, 'discover', return_value=subset), patch.object(FreestyleReadOnlyGuard, 'fast_path_decision', return_value=None), patch.object(GateEnforcementPolicy, 'resolve_pre_tool_lease', return_value=None), patch.object(StageAdapter, 'resolve_policy_for_pre_tool', return_value=TurnAspectPolicy.empty()), patch.object(StageAdapter, 'refresh_on_pre_tool_denial', side_effect=ref_fn):
			res = PreToolRegistry().run('run_command', {'CommandLine': '$t = "11.7.4"; git push origin :refs/tags/$t'}, {'cwd': str(repo)}, record_stall=False)
		self.assertEqual(('allow', [('tag_immutability', ('git.tag_immutability',))]), (res['decision'], seen))
	# 2026-12-31
	# "Enforce Git tag immutability across Harness Git enforcement planes":
	# https://github.com/dmitry-ai/harness/issues/1529
	# @used-by :meth:`T223.t10()`
	# @used-by :meth:`T223.t4()`
	# @used-by :meth:`T223.t5()`
	# @used-by :meth:`T223.t6()`
	# @used-by :meth:`T223.t7()`
	# @used-by :meth:`T223.t8()`
	# @used-by :meth:`T223.t9()`
	@classmethod
	def _mk_repo(cls, name: str) -> Path:
		repo = cls._TMP / name
		(repo / '.git/refs/heads').mkdir(parents=True, exist_ok=True)
		(repo / '.git/refs/tags').mkdir(parents=True, exist_ok=True)
		(repo / '.git/HEAD').write_text('ref: refs/heads/main\n', encoding='utf-8')
		(repo / '.git/config').write_text('[remote "origin"]\n\turl = https://github.com/example-test/mod.git\n', encoding='utf-8')
		return repo
if '__main__' == __name__:
	unittest.main()