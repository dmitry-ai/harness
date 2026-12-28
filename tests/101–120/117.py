# 2026-12-28 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
from Df.Harness.Aspect.StageAdapter import StageAdapter
from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
from Df.Harness.Command.GitWriteCommandInspector import GitWriteCommandInspector
from Df.Harness.Gate.GateEnforcementPolicy import GateEnforcementPolicy
from Df.Harness.Git.CommitMessagePolicySpecification import CommitMessagePolicySpecification
from Df.Harness.Git.HookRunner import HookRunner
from Df.Harness.Git.MainCheckoutMutationSpecification import MainCheckoutMutationSpecification
from Df.Harness.Git.PushValidator import PushValidator
from Df.Harness.Git.RepoGate import RepoGate
import atexit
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