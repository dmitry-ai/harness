# 2026-12-28 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
from Df.Harness.Arch.RepoOwnerResolver import RepoOwnerResolver
from Df.Harness.Aspect.StageAdapter import StageAdapter
from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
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
from Df.Harness.Gate.GateEnforcementPolicy import GateEnforcementPolicy
from Df.Harness.Git.CommitMessagePolicySpecification import CommitMessagePolicySpecification
from Df.Harness.Git.HookRunner import HookRunner
from Df.Harness.Git.MainCheckoutMutationSpecification import MainCheckoutMutationSpecification
from Df.Harness.Git.PushValidator import PushValidator
from Df.Harness.Git.RepoGate import RepoGate
from Df.Harness.Policy.ActivePolicyProjection import ActivePolicyProjection
import atexit
import json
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
	# @used-by :meth:`T117.t1()`
	# @used-by :meth:`T117.t2()`
	# @used-by :meth:`T117.t3()`
	# @used-by :meth:`T117.t4()`
	@classmethod
	def _tmp_repo(cls, name: str) -> Path:
		if None is cls._td:
			cls._td = tempfile.TemporaryDirectory()
			atexit.register(cls._td.cleanup)
		root = Path(cls._td.name).resolve() / name
		(root / '.git').mkdir(parents=True, exist_ok=True)
		return root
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
		(root / '\ua616').mkdir(parents=True, exist_ok=True)
		envs = {'environments': {'local': {'kind': 'local', 'root_dir': (root / 'loc').as_posix(), 'url': 'https://loc/'}, 'production': {'confinement_prefix': '/srv/app', 'edge_cache': {'api_key_env': 'EM_MISS_K', 'api_secret_env': 'EM_MISS_S', 'provider': 'sucuri_waf'}, 'kind': 'remote', 'requires_receipt_from': ['local'], 'root_dir': '/srv/app/html', 'ssh_target': 'u@prod', 'url': 'https://prod/'}}, 'schema_version': 1}
		(root / '\ua616/environments.json').write_text(json.dumps(envs), encoding='utf-8')
		pdir = PayloadWorkspace.stage_files(root / 'st', {'a.txt': b'ok\n'})
		stub_cls = type('_EmStubOrch', (AbstractDeployOrchestrator,), {'_build_execution_plan': lambda *_a: {'env': 'production'}, '_capture_preflight': lambda *_a: {'ok': True}, '_execute_plan': lambda *_a: {'exit_code': 0, 'ok': True, 'timed_out': False}, '_rollback': lambda *_a: {'ok': True}, '_validate_payload': lambda *_a: ['PROVENANCE_FAILED'], '_validate_payload_safety': lambda *_a: ['SAFETY_FAILED']})
		orch = stub_cls(root, transport=SshPosixTransport(ssh_exe=Path('ssh')), verifier=StorefrontVerifier(probe_fn=lambda u, _t: {'bytes': 8, 'errors': [], 'ok': True, 'status': 200, 'url': u}), purger=EdgeCachePurger())
		orch.leases.quarantine('production', owner='prev', reason='stuck')
		opts = DeployRunOptions(conversation_id='conv-em-t4')
		self.assertFalse(orch.deploy('production', payload_dir=pdir, repo_heads={'s': '1' * 40}, options=opts)['valid'])
		EmergencyOverrideStore.enable(root / '\ua616/data/turns', 'conv-em-t4', reason='site down')
		res = orch.deploy('production', payload_dir=pdir, repo_heads={'s': '1' * 40}, options=opts)
		res2 = orch.deploy('production', payload_dir=pdir, repo_heads={'s': '1' * 40}, options=opts)
		self.assertTrue(res['valid'] and res2['valid'] and 'EMERGENCY_MODE_ACTIVE' in res['warnings'])
		self.assertTrue(orch.leases.status('production', env_kind='remote')['quarantined'])