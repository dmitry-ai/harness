# 2026-12-28 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from contextlib import chdir
from pathlib import Path
from unittest.mock import patch
from Df.Harness.Aspect.StageAdapter import StageAdapter
from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
from Df.Harness.Cli.GitShim import GitShim
from Df.Harness.Command.GitWriteCommandInspector import GitWriteCommandInspector
from Df.Harness.Deploy.AbstractDeployOrchestrator import AbstractDeployOrchestrator
from Df.Harness.Deploy.DeployRunOptions import DeployRunOptions
from Df.Harness.Deploy.DualEnvironmentLease import DualEnvironmentLease
from Df.Harness.Deploy.EdgeCachePurger import EdgeCachePurger
from Df.Harness.Deploy.PayloadWorkspace import PayloadWorkspace
from Df.Harness.Deploy.SshPosixTransport import SshPosixTransport
from Df.Harness.Deploy.StorefrontVerifier import StorefrontVerifier
from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
from Df.Harness.Gate.EmergencyOverrideStore import EmergencyOverrideStore
from Df.Harness.Gate.FreestyleOverrideStore import FreestyleOverrideStore
from Df.Harness.Git.CommitMessagePolicySpecification import CommitMessagePolicySpecification
from Df.Harness.Git.HookRunner import HookRunner
from Df.Harness.Git.MainCheckoutMutationSpecification import MainCheckoutMutationSpecification
from Df.Harness.Git.PushValidator import PushValidator
from Df.Harness.Git.RepoGate import RepoGate
from Df.Harness.Receipt.HermeticFirewallPolicyGate import HermeticFirewallPolicyGate
from Df.Harness.Receipt.HermeticTestFirewall import HermeticTestFirewall
import atexit
import json
import os
import tempfile
import unittest
# 2026-12-28
# "Bypass Git hook and push blob-size guards during active Emergency Mode":
# https://github.com/dmitry-ai/harness/issues/1177
class T117(unittest.TestCase):
	_td: tempfile.TemporaryDirectory[str] | None = None
	# 2026-12-28
	# "Bypass Git hook and push blob-size guards during active Emergency Mode":
	# https://github.com/dmitry-ai/harness/issues/1177
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		root = self._tmp_repo('hook_runner_em')
		rg = RepoGate(root)
		hr = HookRunner(rg)
		em_pol, norm_pol = (TurnAspectPolicy.empty().with_emergency(True), TurnAspectPolicy.empty())
		with patch.object(rg, 'staged_paths', return_value=['big.bin']), patch.object(rg, 'verify_staged_blob_sizes', side_effect=ValueError('BLOB_TOO_LARGE')), patch.object(rg, 'verify_agent_staged', side_effect=ValueError('STAGED_DENIED')), patch.object(rg, 'verify_push_blob_sizes', side_effect=ValueError('PUSH_BLOB_TOO_LARGE')):
			with patch.object(StageAdapter, 'resolve_live_policy', return_value=norm_pol):
				self.assertEqual(2, hr.run('pre-commit', agent_context=True))
				self.assertEqual(2, hr.run('pre-push', stdin_text='a b c d\n', agent_context=True))
			with patch.object(StageAdapter, 'resolve_live_policy', return_value=em_pol):
				self.assertEqual(0, hr.run('pre-commit', agent_context=True))
				self.assertEqual(0, hr.run('pre-push', stdin_text='a b c d\n', agent_context=True))
	# 2026-12-28
	# "Bypass Git push and commit blob-size guards in PushValidator during active Emergency Mode":
	# https://github.com/dmitry-ai/harness/issues/1178
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		root = self._tmp_repo('push_val_em')
		rg = RepoGate(root)
		pv = PushValidator(rg)
		em_pol, norm_pol = (TurnAspectPolicy.empty().with_emergency(True), TurnAspectPolicy.empty())
		with patch.object(rg, 'ensure_hooks'), patch.object(rg, 'staged_paths', return_value=['big.bin']), patch.object(rg, 'verify_staged_blob_sizes', side_effect=ValueError('BLOB_TOO_LARGE')), patch.object(rg, 'verify_agent_staged', side_effect=ValueError('STAGED_DENIED')), patch.object(rg, 'verify_push_blob_sizes', side_effect=ValueError('PUSH_BLOB_TOO_LARGE')), patch.object(MainCheckoutMutationSpecification, 'verify_or_raise'), patch.object(CommitMessagePolicySpecification, 'verify'):
			with self.assertRaisesRegex(ValueError, 'BLOB_TOO_LARGE'):
				pv.validate(['git', 'commit', '-m', 'msg'], cwd=root, agent_context=True, policy=norm_pol)
			with self.assertRaisesRegex(ValueError, 'PUSH_BLOB_TOO_LARGE'):
				pv.validate(['git', 'push', 'origin', 'main'], cwd=root, agent_context=True, policy=norm_pol)
			pv.validate(['git', 'commit', '-m', 'msg'], cwd=root, agent_context=True, policy=em_pol)
			pv.validate(['git', 'push', 'origin', 'main'], cwd=root, agent_context=True, policy=em_pol)
			self.assertIn('push', GitWriteCommandInspector.ROUTED_MUTATING_SUBCOMMANDS)
	# 2026-12-28
	# "Add Emergency Mode quarantine and pre-check bypasses to Deploy orchestrator and lease":
	# https://github.com/dmitry-ai/harness/issues/1179
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		root = self._tmp_repo('deploy_lease_em')
		leases = DualEnvironmentLease(root / 'leases')
		leases.quarantine('production', owner='prev', reason='SSH timeout')
		self.assertFalse(leases.acquire('production', owner='n1', env_kind='remote')['acquired'])
		self.assertFalse(leases.release('production', owner='n1', env_kind='remote')['valid'])
		em_leases = leases.for_emergency()
		acq = em_leases.acquire('production', owner='em1', env_kind='remote')
		self.assertTrue(acq['acquired'] and acq['quarantine_bypassed'] and (not acq['quarantined']))
		self.assertTrue(leases.status('production', env_kind='remote')['quarantined'])
		rel = em_leases.release('production', owner='em1', env_kind='remote')
		self.assertTrue(rel['valid'] and rel['quarantine_bypassed'])
		self.assertTrue(leases.status('production', env_kind='remote')['quarantined'])
		self.assertTrue(em_leases.acquire('production', owner='em2', env_kind='remote')['acquired'])
	# 2026-12-28
	# "Add Emergency Mode quarantine and pre-check bypasses to Deploy orchestrator and lease":
	# https://github.com/dmitry-ai/harness/issues/1179
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		root = self._tmp_repo('deploy_orch_em')
		(root / 'ꘖ').mkdir(parents=True, exist_ok=True)
		envs = {'environments': {'local': {'kind': 'local', 'root_dir': (root / 'loc').as_posix(), 'url': 'https://loc/'}, 'production': {'confinement_prefix': '/srv/app', 'edge_cache': {'api_key_env': 'EM_MISS_K', 'api_secret_env': 'EM_MISS_S', 'provider': 'sucuri_waf'}, 'kind': 'remote', 'requires_receipt_from': ['local'], 'root_dir': '/srv/app/html', 'ssh_target': 'u@prod', 'url': 'https://prod/'}}, 'schema_version': 1}
		(root / 'ꘖ/environments.json').write_text(json.dumps(envs), encoding='utf-8')
		pdir = PayloadWorkspace.stage_files(root / 'st', {'a.txt': b'ok\n'})
		stub_cls = type('_EmStubOrch', (AbstractDeployOrchestrator,), {'_build_execution_plan': lambda *_a: {'env': 'production'}, '_capture_preflight': lambda *_a: {'ok': True}, '_execute_plan': lambda *_a: {'exit_code': 0, 'ok': True, 'timed_out': False}, '_rollback': lambda *_a: {'ok': True}, '_validate_payload': lambda *_a: ['PROVENANCE_FAILED'], '_validate_payload_safety': lambda *_a: ['SAFETY_FAILED']})
		orch = stub_cls(root, transport=SshPosixTransport(ssh_exe=Path('ssh')), verifier=StorefrontVerifier(probe_fn=lambda u, _t: {'bytes': 8, 'errors': [], 'ok': True, 'status': 200, 'url': u}), purger=EdgeCachePurger())
		orch.leases.quarantine('production', owner='prev', reason='stuck')
		opts = DeployRunOptions(conversation_id='conv-em-t4')
		self.assertFalse(orch.deploy('production', payload_dir=pdir, repo_heads={'s': '1' * 40}, options=opts)['valid'])
		EmergencyOverrideStore.enable(root / 'ꘖ/data/turns', 'conv-em-t4', reason='site down')
		res = orch.deploy('production', payload_dir=pdir, repo_heads={'s': '1' * 40}, options=opts)
		res2 = orch.deploy('production', payload_dir=pdir, repo_heads={'s': '1' * 40}, options=opts)
		self.assertTrue(res['valid'] and res2['valid'] and 'EMERGENCY_MODE_ACTIVE' in res['warnings'])
		self.assertTrue(orch.leases.status('production', env_kind='remote')['quarantined'])
	# 2026-12-31
	# "Unify unrestricted CLI policy across Git hooks, shim, and test firewall":
	# https://github.com/dmitry-ai/harness/issues/1487
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		self.assertFalse(TurnAspectPolicy.empty().is_unrestricted_cli())
		self.assertFalse(TurnAspectPolicy.from_dict({'presets': ['lite']}).is_unrestricted_cli())
		self.assertFalse(TurnAspectPolicy.from_dict({'presets': ['analytical']}).is_unrestricted_cli())
		self.assertFalse(TurnAspectPolicy.empty().with_freestyle(True, intrinsic=True).is_unrestricted_cli())
		self.assertTrue(TurnAspectPolicy.empty().with_emergency(True).is_unrestricted_cli())
		self.assertTrue(TurnAspectPolicy.from_dict({'presets': ['unrestricted']}).is_unrestricted_cli())
		self.assertTrue(TurnAspectPolicy.empty().with_freestyle(True).is_unrestricted_cli())
		self.assertTrue(TurnAspectPolicy.empty().with_freestyle(True, intrinsic=True).with_emergency(True).is_unrestricted_cli())
		narrow = TurnAspectPolicy(grants={'gate.git_write': frozenset({'shell'})})
		self.assertTrue(narrow.without_intrinsic_freestyle().grants_aspect('gate.git_write', 'shell'))
		self.assertFalse(TurnAspectPolicy.empty().with_freestyle(True, intrinsic=True).without_intrinsic_freestyle().is_freestyle())
		self.assertTrue(TurnAspectPolicy.empty().with_freestyle(True).without_intrinsic_freestyle().is_freestyle())
	# 2026-12-31
	# "Unify unrestricted CLI policy across Git hooks, shim, and test firewall":
	# https://github.com/dmitry-ai/harness/issues/1487
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		root = self._tmp_repo('hook_runner_fs')
		msg_f = root / 'COMMIT_EDITMSG'
		msg_f.write_text('no issue url\n', encoding='utf-8')
		rg = RepoGate(root)
		hr = HookRunner(rg)
		fs_u, fs_i = (TurnAspectPolicy.empty().with_freestyle(True), TurnAspectPolicy.empty().with_freestyle(True, intrinsic=True))
		with patch.object(rg, 'staged_paths', return_value=['a.py']), patch.object(rg, 'verify_staged_blob_sizes'), patch.object(rg, 'verify_issue_workflow', side_effect=ValueError('ISSUE_DENIED')), patch.object(rg, 'verify_push_blob_sizes', side_effect=ValueError('PUSH_DENIED')):
			with patch.object(StageAdapter, 'resolve_live_policy', return_value=fs_u):
				self.assertEqual(0, hr.run('pre-commit', agent_context=True))
				self.assertEqual(0, hr.run('commit-msg', [str(msg_f)], agent_context=True))
				self.assertEqual(0, hr.run('pre-push', stdin_text='a b c d\n', agent_context=True))
			with patch.object(StageAdapter, 'resolve_live_policy', return_value=fs_i):
				self.assertEqual(2, hr.run('pre-commit', agent_context=True))
				self.assertEqual(2, hr.run('commit-msg', [str(msg_f)], agent_context=True))
				self.assertEqual(2, hr.run('pre-push', stdin_text='a b c d\n', agent_context=True))
	# 2026-12-31
	# "Unify unrestricted CLI policy across Git hooks, shim, and test firewall":
	# https://github.com/dmitry-ai/harness/issues/1487
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		root = self._tmp_repo('push_shim_fs')
		rg = RepoGate(root)
		pv = PushValidator(rg)
		fs_u, fs_i = (TurnAspectPolicy.empty().with_freestyle(True), TurnAspectPolicy.empty().with_freestyle(True, intrinsic=True))
		with patch.object(rg, 'ensure_hooks'), patch.object(rg, 'staged_paths', return_value=['a.py']), patch.object(rg, 'verify_staged_blob_sizes', side_effect=ValueError('BLOB_DENIED')), patch.object(MainCheckoutMutationSpecification, 'verify_or_raise', side_effect=ValueError('MAIN_DENIED')):
			pv.validate(['git', 'commit', '-m', 'x'], cwd=root, agent_context=True, policy=fs_u)
			with self.assertRaisesRegex(ValueError, 'MAIN_DENIED'):
				pv.validate(['git', 'commit', '-m', 'x'], cwd=root, agent_context=True, policy=fs_i)
			with patch('Df.Harness.Cli.GitShim.is_agent_git_context', return_value=True), patch('Df.Harness.Cli.GitShim.verify_git_write_invocation', side_effect=ValueError('SHIM_DENIED')):
				with patch.object(StageAdapter, 'resolve_live_policy', return_value=fs_u):
					GitShim(['commit', '-m', 'x'], cwd=root).run()
				with patch.object(StageAdapter, 'resolve_live_policy', return_value=fs_i):
					with self.assertRaisesRegex(ValueError, 'MAIN_DENIED'):
						GitShim(['commit', '-m', 'x'], cwd=root).run()
	# 2026-12-31
	# "Unify unrestricted CLI policy across Git hooks, shim, and test firewall":
	# https://github.com/dmitry-ai/harness/issues/1487
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		# 2026-12-31
		# "Pre-seed T117::_seed_fw fixtures to eliminate T117::t11 duration breach":
		# https://github.com/dmitry-ai/harness/issues/1551
		proj, v2_t, wt_t, iso_t = self._FW_USER
		base_env = {'ANTIGRAVITY_TRAJECTORY_ID': '', 'CODEX_THREAD_ID': '', 'DF_HARNESS_POLICY_ROOT': str(proj), 'OPENCODE_SESSION_ID': ''}
		HermeticFirewallPolicyGate.clear_cache()
		with HermeticTestFirewall.suspended(), chdir(proj):
			with patch.dict(os.environ, {**base_env, 'ANTIGRAVITY_CONVERSATION_ID': '11111111-1111-4111-8111-111111111111'}, clear=False):
				self.assertTrue(self._probe_fw_armed(iso_t))
				self.assertFalse(self._probe_fw_armed(v2_t))
				self.assertFalse(self._probe_fw_armed(wt_t))
	# 2026-12-31
	# "Unify unrestricted CLI policy across Git hooks, shim, and test firewall":
	# https://github.com/dmitry-ai/harness/issues/1487
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		base = self._tmp_repo('fw_ut_ov').parent / 'fw_ut_ov_ws'
		repo, t_dir, cust_t = (base / 'standalone', base / 'standalone/tests', base / 'custom_turns')
		for d in (repo / '.git', repo / '.agents', t_dir, cust_t):
			d.mkdir(parents=True, exist_ok=True)
		(repo / '.agents/paths.json').write_text(json.dumps({'paths': {'turns_dir': cust_t.as_posix()}, 'tracked': True}), encoding='utf-8')
		cid, seen = ('55555555-5555-4555-8555-555555555555', [])
		FreestyleOverrideStore.enable(cust_t, cid, reason='user', options={'trigger_source': 'slash_command'})
		case = type('_UtProbe', (unittest.TestCase,), {'runTest': lambda _s: seen.append(HermeticTestFirewall.is_armed())})()
		HermeticFirewallPolicyGate.clear_cache()
		env = {'ANTIGRAVITY_CONVERSATION_ID': cid, 'ANTIGRAVITY_TRAJECTORY_ID': '', 'CODEX_THREAD_ID': '', 'HARNESS_PATHS_FILE': '', 'OPENCODE_SESSION_ID': ''}
		with HermeticTestFirewall.suspended(), patch.dict(os.environ, env, clear=False), HermeticTestFirewall.unittest_scope(t_dir), patch.object(StageAdapter, 'resolve_live_policy', wraps=StageAdapter.resolve_live_policy) as spy:
			case.run()
			case.run()
			self.assertEqual(([False, False], 1), (seen, spy.call_count))
			FreestyleOverrideStore.revoke(cust_t, cid, reason='strict')
			case.run()
			self.assertEqual(([False, False, True], 2), (seen, spy.call_count))
	# 2026-12-31
	# "Unify unrestricted CLI policy across Git hooks, shim, and test firewall":
	# https://github.com/dmitry-ai/harness/issues/1487
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		root = self._tmp_repo('repogate_direct_fs')
		rg = RepoGate(root)
		fs_u, fs_i = (TurnAspectPolicy.empty().with_freestyle(True), TurnAspectPolicy.empty().with_freestyle(True, intrinsic=True))
		self.assertFalse(RepoGate.hook_policy_allows(fs_i, 'main_checkout_git_mutation', extra_surfaces=('shell',)))
		self.assertEqual(['a.py'], RepoGate.filter_unwaived_paths(fs_i, 'issue_first', ['a.py'], extra_surfaces=('shell',)))
		with patch.object(StageAdapter, 'resolve_live_policy', return_value=fs_i), patch.object(rg, 'verify_issue_workflow', side_effect=ValueError('DIRECT_ISSUE_DENIED')):
			with self.assertRaisesRegex(ValueError, 'DIRECT_ISSUE_DENIED'):
				rg.verify_agent_staged(['a.py'], use_index=False)
		with patch.object(StageAdapter, 'resolve_live_policy', return_value=fs_u), patch.object(rg, 'verify_issue_workflow', side_effect=ValueError('NO')), patch('agent_tools.subprocess_hygiene_gate.run_staged_gate', side_effect=ValueError('EXTRA_DENIED')):
			rg.verify_agent_staged(['a.py'], use_index=False)
	# 2026-12-31
	# "Unify unrestricted CLI policy across Git hooks, shim, and test firewall":
	# https://github.com/dmitry-ai/harness/issues/1487
	# @used-by :mod:`unittest`
	def t11(self) -> None:
		# 2026-12-31
		# "Pre-seed T117::_seed_fw fixtures to eliminate T117::t11 duration breach":
		# https://github.com/dmitry-ai/harness/issues/1551
		proj, v2_t, wt_t, _ = self._FW_ROLES
		base_env = {'ANTIGRAVITY_TRAJECTORY_ID': '', 'CODEX_THREAD_ID': '', 'DF_HARNESS_POLICY_ROOT': str(proj), 'OPENCODE_SESSION_ID': ''}
		HermeticFirewallPolicyGate.clear_cache()
		with HermeticTestFirewall.suspended(), chdir(proj):
			with patch.dict(os.environ, {**base_env, 'ANTIGRAVITY_CONVERSATION_ID': '22222222-2222-4222-8222-222222222222'}, clear=False):
				self.assertTrue(self._probe_fw_armed(v2_t))
				self.assertTrue(self._probe_fw_armed(wt_t))
			with patch.dict(os.environ, {**base_env, 'ANTIGRAVITY_CONVERSATION_ID': '33333333-3333-4333-8333-333333333333'}, clear=False):
				self.assertTrue(self._probe_fw_armed(v2_t))
			with patch.dict(os.environ, {**base_env, 'ANTIGRAVITY_CONVERSATION_ID': '44444444-4444-4444-8444-444444444444'}, clear=False):
				self.assertFalse(self._probe_fw_armed(v2_t))
	# 2026-12-31
	# "Unify unrestricted CLI policy across Git hooks, shim, and test firewall":
	# https://github.com/dmitry-ai/harness/issues/1487
	# @used-by :meth:`T117.t11()`
	# @used-by :meth:`T117.t8()`
	@staticmethod
	def _probe_fw_armed(tests_dir: Path) -> bool:
		gen = HermeticTestFirewall.create_pytest_plugin(tests_dir).pytest_runtest_protocol(None, None)
		next(gen)
		try:
			r = HermeticTestFirewall.is_armed()
		finally:
			gen.close()
		return r
	# 2026-12-31
	# "Unify unrestricted CLI policy across Git hooks, shim, and test firewall":
	# https://github.com/dmitry-ai/harness/issues/1487
	# @used-by tests/101–120/117.py
	@classmethod
	def _seed_fw(cls, name: str, *, mode: str) -> tuple[Path, Path, Path, Path]:
		base = cls._tmp_repo(name).parent / f'{name}_ws'
		proj, iso_t = (base / 'proj', base / 'iso/tests')
		v2_t, wt_t, tdir = (proj / 'Ⰿ/≻/♕/⛯/tests', proj / 'ꘖ/data/worktrees/wt1/tests', proj / 'ꘖ/data/turns')
		for d in (v2_t, wt_t, iso_t, tdir, proj / 'Ⰿ/≻/♕/⛯/.git'):
			d.mkdir(parents=True, exist_ok=True)
		(proj / 'ꘖ/data/worktrees/wt1/.git').write_text(f"gitdir: {(proj / 'Ⰿ/≻/♕/⛯/.git/worktrees/wt1').as_posix()}\n", encoding='utf-8')
		if 'user' == mode:
			FreestyleOverrideStore.enable(tdir, '11111111-1111-4111-8111-111111111111', reason='user', options={'trigger_source': 'slash_command'})
		else:
			ActiveTurnPointer.write(tdir, '22222222-2222-4222-8222-222222222222', {'agent': 'arch-strategist', 'conversation_id': '22222222-2222-4222-8222-222222222222', 'role': 'child'})
			(tdir / 'stale001.json').write_text(json.dumps({'aspect_policy': {'presets': ['unrestricted']}, 'conversation_id': '33333333-3333-4333-8333-333333333333', 'key': 'stale001', 'status': 'delivered'}), encoding='utf-8')
			ActiveTurnPointer.write(tdir, '33333333-3333-4333-8333-333333333333', {'conversation_id': '33333333-3333-4333-8333-333333333333', 'role': 'primary', 'turn_key': 'stale001', 'turns_dir': str(tdir)})
			EmergencyOverrideStore.enable(tdir, '44444444-4444-4444-8444-444444444444', reason='outage')
		return (proj, v2_t, wt_t, iso_t)
	# 2026-12-28
	# "Bypass Git hook and push blob-size guards during active Emergency Mode":
	# https://github.com/dmitry-ai/harness/issues/1177
	# @used-by :meth:`T117._seed_fw()`
	# @used-by :meth:`T117.t1()`
	# @used-by :meth:`T117.t10()`
	# @used-by :meth:`T117.t2()`
	# @used-by :meth:`T117.t3()`
	# @used-by :meth:`T117.t4()`
	# @used-by :meth:`T117.t6()`
	# @used-by :meth:`T117.t7()`
	# @used-by :meth:`T117.t9()`
	@classmethod
	def _tmp_repo(cls, name: str) -> Path:
		if None is cls._td:
			cls._td = tempfile.TemporaryDirectory()
			atexit.register(cls._td.cleanup)
		root = Path(cls._td.name).resolve() / name
		(root / '.git').mkdir(parents=True, exist_ok=True)
		return root
# 2026-12-31
# "Pre-seed T117::_seed_fw fixtures to eliminate T117::t11 duration breach":
# https://github.com/dmitry-ai/harness/issues/1551
T117._FW_USER = T117._seed_fw('fw_v2_user', mode='user')
T117._FW_ROLES = T117._seed_fw('fw_v2_roles', mode='roles')