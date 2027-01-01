# 2027-01-02 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
from unittest import mock
from Df.Harness.Aspect.StageAdapter import StageAdapter
from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
from Df.Harness.Git.HookRunner import HookRunner
import tempfile
import unittest
# 2027-01-02
# "Skip all Harness checks for human Git invocations in HookRunner (Slice S4)":
# https://github.com/dmitry-ai/harness/issues/1677
class T257(unittest.TestCase):
	# 2027-01-02
	# "Skip all Harness checks for human Git invocations in HookRunner (Slice S4)":
	# https://github.com/dmitry-ai/harness/issues/1677
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t1(self) -> None:
		calls: list[str] = []
		with tempfile.TemporaryDirectory() as tmp:
			root = Path(tmp).resolve()
			msg_f = root / 'COMMIT_EDITMSG'
			msg_f.write_text('human msg\n', encoding='utf-8')
			gate = SimpleNamespace(root=root, staged_paths=lambda: (calls.append('staged') or ['a.py']), verify_agent_staged=lambda *_a, **_k: calls.append('agent'), verify_issue_workflow=lambda *_a, **_k: calls.append('issue'), verify_push_blob_sizes=lambda **_k: calls.append('push') or (_ for _ in ()).throw(ValueError('PUSH')), verify_staged_blob_sizes=lambda *_a: calls.append('blob') or (_ for _ in ()).throw(ValueError('BLOB')))
			hr = HookRunner(gate)
			with mock.patch.object(StageAdapter, 'resolve_live_policy', side_effect=lambda _r: (calls.append('policy') or TurnAspectPolicy.empty())):
				self.assertEqual((0, 0, 0), (hr.run('pre-commit', agent_context=False), hr.run('commit-msg', [str(msg_f)], agent_context=False), hr.run('pre-push', stdin_text='a b c d\n', agent_context=False)))
				self.assertEqual([], calls)
				self.assertEqual((2, 2), (hr.run('pre-commit', agent_context=True), hr.run('pre-push', stdin_text='a b c d\n', agent_context=True)))
				self.assertIn('blob', calls)
				self.assertIn('push', calls)
