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
		# 2026-12-31 "Scope git.tag_immutability strictly to published remote tags":
		# https://github.com/dmitry-ai/harness/issues/1557
		repo = self._mk_repo('t2')
		(repo / '.git/refs/tags/11.7.4').write_text('a' * 40 + '\n', encoding='utf-8')
		bad = (['git', 'update-ref', '-d', 'refs/tags/11.7.4'], ['git', 'update-ref', 'refs/tags/11.7.4', 'a' * 40], ['git', 'update-ref', '--stdin'], ['git', 'update-ref', '--stdin', '-z'], ['git', 'push', '--mirror', 'origin'], ['git', 'push', '--no-verify', 'origin', 'main'], ['git', 'push', '-f', '--follow-tags', 'origin', 'main'], ['git', 'push', '--prune', '--tags', 'origin'], ['git', 'push', '--prune', 'origin', 'refs/tags/11.7.4'], ['git', 'push', '-f', '--tags', 'origin'], ['git', 'push', '--force', 'origin', 'refs/tags/11.7.4'], ['git', 'push', '--force-with-lease', 'origin', 'refs/tags/11.7.4'], ['git', 'push', '--delete', 'origin', 'refs/tags/11.7.4'], ['git', 'push', '-d', 'origin', 'refs/tags/11.7.4'], ['git', 'push', 'origin', ':refs/tags/11.7.4'], ['git', 'push', 'origin', '+refs/tags/11.7.4:refs/tags/11.7.4'], ['git', 'push', 'origin', '+HEAD:refs/tags/11.7.4'])
		bad_local = (['git', 'push', '--delete', 'origin', '11.7.4'], ['git', 'push', 'origin', ':11.7.4'], ['git', 'push', '-f', 'origin', '11.7.4'], ['git', 'push', 'origin', '+11.7.4'], ['git', 'push', 'origin', '+11.7.4:11.7.3'])
		ok = (['git', 'tag', '11.7.5'], ['git', 'tag', '-a', '-m', 'fix draft', '11.7.5'], ['git', 'tag', '-mfix', '11.7.5'], ['git', 'tag', '-l'], ['git', 'tag', '-d', 'draft-tag'], ['git', 'tag', '-f', 'draft-tag'], ['git', 'update-ref', 'refs/heads/dev', 'a' * 40], ['git', 'push', 'origin', 'main'], ['git', 'push', 'origin', 'refs/tags/11.7.5'], ['git', 'push', '--delete', 'origin', 'feature-branch'], ['git', 'push', 'origin', ':refs/heads/feature-branch'], ['git', 'push', '--force-with-lease', 'origin', 'feature-branch'], ['git', 'push', 'origin', '+refs/heads/dev:refs/heads/dev'], ['git', 'push', '--prune', 'origin'])
		for argv in bad:
			self.assertIsNotNone(TagImmutabilitySpecification.argv_violation(argv), msg=str(argv))
		for argv in bad_local:
			self.assertIsNotNone(TagImmutabilitySpecification.argv_violation(argv, repo=repo), msg=str(argv))
		for argv in ok:
			self.assertIsNone(TagImmutabilitySpecification.argv_violation(argv, repo=repo), msg=str(argv))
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
		# 2026-12-31 "Scope git.tag_immutability strictly to published remote tags":
		# https://github.com/dmitry-ai/harness/issues/1557
		repo, a = (self._mk_repo('t4'), 'a' * 40)
		probed: list[str] = []
		probe_ok = lambda _r, t: (probed.append(t), (a, True) if '11.7.4' == t else (None, True))[1]
		probe_err = lambda _r, t: (probed.append(t), (None, False))[1]
		self.assertIsNotNone(TagImmutabilitySpecification.verify_local_tag_mutation(repo, ['-d', '11.7.4'], probe_fn=probe_ok))
		self.assertIsNotNone(TagImmutabilitySpecification.verify_local_tag_mutation(repo, ['-f', '11.7.4'], probe_fn=probe_ok))
		self.assertIsNotNone(TagImmutabilitySpecification.verify_local_tag_mutation(repo, ['-d', 'draft', '11.7.4'], probe_fn=probe_ok))
		self.assertIsNotNone(TagImmutabilitySpecification.verify_local_tag_mutation(repo, ['-d', 'draft'], probe_fn=probe_err))
		probed.clear()
		self.assertIsNone(TagImmutabilitySpecification.verify_local_tag_mutation(repo, ['-d', 'draft'], probe_fn=probe_ok))
		self.assertIsNone(TagImmutabilitySpecification.verify_local_tag_mutation(repo, ['-f', 'draft', 'HEAD'], probe_fn=probe_ok))
		self.assertEqual(['draft', 'draft'], probed)
		probed.clear()
		self.assertIsNone(TagImmutabilitySpecification.verify_local_tag_mutation(repo, ['11.7.5'], probe_fn=probe_ok))
		self.assertIsNone(TagImmutabilitySpecification.verify_local_tag_mutation(repo, ['-l'], probe_fn=probe_ok))
		self.assertEqual([], probed)
	# 2026-12-31
	# "Enforce Git tag immutability across Harness Git enforcement planes":
	# https://github.com/dmitry-ai/harness/issues/1529
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		from Df.Harness.Git.TagImmutabilitySpecification import TagImmutabilitySpecification
		# 2026-12-31 "Scope git.tag_immutability strictly to published remote tags":
		# https://github.com/dmitry-ai/harness/issues/1557
		repo = self._mk_repo('t5')
		(repo / '.git/refs/tags/11.7.4').write_text('a' * 40 + '\n', encoding='utf-8')
		sub = repo / 'nested/sub'
		sub.mkdir(parents=True, exist_ok=True)
		self.assertIsNotNone(TagImmutabilitySpecification.command_violation('$t = "11.7.4"; git push origin :refs/tags/$t'))
		self.assertIsNotNone(TagImmutabilitySpecification.command_violation('git update-ref --stdin'))
		self.assertIsNotNone(TagImmutabilitySpecification.command_violation('git push --delete origin 11.7.4', cwd=sub))
		self.assertIsNotNone(TagImmutabilitySpecification.command_violation(f'git --git-dir "{repo / ".git"}" push --delete origin 11.7.4'))
		self.assertIsNotNone(TagImmutabilitySpecification.command_violation(f'GIT_DIR="{repo / ".git"}" git push --delete origin 11.7.4'))
		self.assertIsNone(TagImmutabilitySpecification.command_violation('git push --delete origin feature-branch', cwd=sub))
		self.assertIsNone(TagImmutabilitySpecification.command_violation('git push --force-with-lease origin feature-branch', cwd=sub))
		self.assertIsNone(TagImmutabilitySpecification.command_violation('git tag -d draft-tag', cwd=sub))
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
		# 2026-12-31 "Scope git.tag_immutability strictly to published remote tags":
		# https://github.com/dmitry-ai/harness/issues/1557
		from Df.Harness.Git.ReleaseTagPublisher import ReleaseTagPublisher
		repo, a = (self._mk_repo('t6'), 'a' * 40)
		pol_empty, pol_tag = (TurnAspectPolicy.empty(), TurnAspectPolicy(grants={'git.tag_immutability': frozenset({'shell'})}, policy_sha256='t2'))
		probe_fn = lambda _r, t, **_kw: (a, True) if '11.7.4' == t else ((None, False) if 'neterr' == t else (None, True))
		with patch('Df.Harness.Cli.GitShim.is_agent_git_context', return_value=True), patch.object(MainCheckoutMutationSpecification, 'verify_or_raise'), patch.object(RepoGate, 'ensure_hooks') as m_hooks, patch.object(RepoGate, 'verify_push_blob_sizes'), patch.object(RepoGate, 'run_read') as m_read, patch.object(ReleaseTagPublisher, 'probe_pushed_tag_sha', side_effect=probe_fn):
			with patch.object(StageAdapter, 'resolve_live_policy', return_value=pol_empty):
				[GitShim(av, cwd=repo).run() for av in (['tag', '-l'], ['tag', '-d', 'draft'])]
				m_hooks.assert_not_called()
				[GitShim(av, cwd=repo).run() for av in (['push', 'origin', '--delete', 'feature-branch'], ['push', 'origin', 'refs/tags/11.7.5'])]
				m_read.assert_not_called()
				for argv in (['tag', '-d', '11.7.4'], ['tag', '-d', 'neterr'], ['update-ref', '-d', 'refs/tags/11.7.4'], ['update-ref', '--stdin'], ['push', 'origin', ':refs/tags/11.7.4']):
					with self.assertRaisesRegex(ValueError, 'tag_immutability'):
						GitShim(argv, cwd=repo).run()
			with patch.object(StageAdapter, 'resolve_live_policy', return_value=pol_empty.with_freestyle(True, intrinsic=True)), self.assertRaisesRegex(ValueError, 'tag_immutability'):
				GitShim(['tag', '-f', '11.7.4'], cwd=repo).run()
			with patch.object(StageAdapter, 'resolve_live_policy', return_value=pol_tag):
				[GitShim(av, cwd=repo).run() for av in (['tag', '-f', '11.7.4'], ['push', '--force', 'origin', 'refs/tags/11.7.4:refs/tags/11.7.4'])]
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
		# 2026-12-31 "Scope git.tag_immutability strictly to published remote tags":
		# https://github.com/dmitry-ai/harness/issues/1557
		repo, a = (self._mk_repo('t8'), 'a' * 40)
		probe_ok = lambda _r, t: (a, True) if '11.7.4' == t else (None, True)
		self.assertIsNotNone(TagImmutabilitySpecification.verify_local_tag_mutation(repo, ['-af', '11.7.4', '-m', 'msg'], probe_fn=probe_ok))
		self.assertIsNotNone(TagImmutabilitySpecification.verify_local_tag_mutation(repo, ['-am', 'Release 11.7.4', '-f', '11.7.4'], probe_fn=probe_ok))
		self.assertIsNotNone(TagImmutabilitySpecification.verify_local_tag_mutation(repo, ['-afm', 'msg', '11.7.4'], probe_fn=probe_ok))
		self.assertIsNotNone(TagImmutabilitySpecification.verify_local_tag_mutation(repo, ['-fF', 'notes.txt', '11.7.4'], probe_fn=probe_ok))
		self.assertIsNotNone(TagImmutabilitySpecification.verify_local_tag_mutation(repo, ['-d', '--', '11.7.4'], probe_fn=probe_ok))
		self.assertIsNotNone(TagImmutabilitySpecification.verify_local_tag_mutation(repo, ['-d'], probe_fn=probe_ok))
		self.assertIsNone(TagImmutabilitySpecification.verify_local_tag_mutation(repo, ['-mmsg', '-f', 'draft', 'HEAD'], probe_fn=probe_ok))
		bare = self._TMP / 't8_bare'
		(bare / 'refs/tags').mkdir(parents=True, exist_ok=True)
		(bare / 'HEAD').write_text('ref: refs/heads/main\n', encoding='utf-8')
		(bare / 'refs/tags/11.7.4').write_text(f'{a}\n', encoding='utf-8')
		(repo / '.git/config').write_text(f'[remote "origin"]\n\turl = {bare}\n', encoding='utf-8')
		self.assertIsNotNone(TagImmutabilitySpecification.verify_local_tag_mutation(repo, ['-d', '11.7.4']))
		self.assertIsNone(TagImmutabilitySpecification.verify_local_tag_mutation(repo, ['-d', 'local-only']))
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
			# 2026-12-31 "Scope git.tag_immutability strictly to published remote tags":
			# https://github.com/dmitry-ai/harness/issues/1557
			with patch.object(StageAdapter, 'resolve_policy_for_pre_tool', return_value=pol_gw):
				d_ref = PreToolRegistry().run('run_command', {'CommandLine': 'git update-ref -d refs/tags/11.7.4'}, {'cwd': str(repo)}, record_stall=False)
				d_push = PreToolRegistry().run('run_command', {'CommandLine': 'git push --no-verify origin --delete remote-only'}, {'cwd': str(repo)}, record_stall=False)
				a_draft = PreToolRegistry().run('run_command', {'CommandLine': 'git tag -d draft-tag'}, {'cwd': str(repo)}, record_stall=False)
				a_br = PreToolRegistry().run('run_command', {'CommandLine': 'git push --delete origin feature-branch'}, {'cwd': str(repo)}, record_stall=False)
			with patch.object(StageAdapter, 'resolve_policy_for_pre_tool', return_value=pol_ti):
				a_push = PreToolRegistry().run('run_command', {'CommandLine': 'git push origin :refs/tags/11.7.4'}, {'cwd': str(repo)}, record_stall=False)
				d_nv = PreToolRegistry().run('run_command', {'CommandLine': 'git commit --no-verify -m x'}, {'cwd': str(repo)}, record_stall=False)
		self.assertTrue('deny' == d_ref['decision'] and 'tag_immutability' in str(d_ref.get('reason')) and 'deny' == d_push['decision'])
		self.assertTrue('allow' == a_draft['decision'] and 'allow' == a_br['decision'] and 'allow' == a_push['decision'] and 'deny' == d_nv['decision'])
	# 2026-12-31 "Add isolated TagImmutabilityGate PreToolUse gate":
	# https://github.com/dmitry-ai/harness/issues/1540
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		from Df.Harness.Gate.TagImmutabilityGate import TagImmutabilityGate
		repo = self._mk_repo('t10')
		gate = TagImmutabilityGate()
		self.assertIsNone(gate.check('run_command', {'CommandLine': 'echo hello'}, {}))
		self.assertIsNone(gate.check('write_file', {'CommandLine': 'git tag -d 11.7.4'}, {}))
		# 2026-12-31 "Forward payload cwd in TagImmutabilityGate.check":
		# https://github.com/dmitry-ai/harness/issues/1562
		(repo / '.git/refs/tags/11.7.4').write_text('a' * 40 + '\n', encoding='utf-8')
		self.assertIsNotNone(gate.check('run_command', {'CommandLine': 'git push --delete origin 11.7.4'}, {'cwd': str(repo)}))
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
	# @used-by :meth:`T223.t2()`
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