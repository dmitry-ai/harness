# 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
from Df.Harness.Arch.ReviewIndexRepository import ReviewIndexRepository
from Df.Harness.Arch.ReviewPackageState import ReviewPackageState
from Df.Harness.Gate.EpistemicConvergenceGate import EpistemicConvergenceGate
from Df.Harness.Gate.PreToolRegistry import PreToolRegistry
from agent_tools.gates import epistemic_convergence
import atexit
import hashlib
import importlib
import json
import shutil
import tempfile
import unittest
# 2026-12-31
# "Remove shell command parsing from EpistemicConvergenceGate":
# https://github.com/dmitry-ai/harness/issues/1584
class T235(unittest.TestCase):
	_EXP_TOOLS = frozenset({'invoke_subagent', 'send_message', 'subagent'})
	_ISS = 'https://github.com/example-test/sandbox/issues/1584'
	_PAR = '11111111-1111-4111-8111-111111111111'
	_REV = '22222222-2222-4222-8222-222222222222'
	_TMP = Path(tempfile.mkdtemp(prefix='df_t235_')).resolve()
	atexit.register(shutil.rmtree, _TMP, True)
	# 2026-12-31
	# "Remove shell command parsing from EpistemicConvergenceGate":
	# https://github.com/dmitry-ai/harness/issues/1584
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		self.assertEqual(self._EXP_TOOLS, EpistemicConvergenceGate.TOOLS)
		self.assertEqual(self._EXP_TOOLS, epistemic_convergence.TOOLS)
		self.assertEqual(self._EXP_TOOLS, PreToolRegistry.BUILTIN_TOOLS_MANIFEST['epistemic_convergence'])
		root, pkg_rel, _ = self.__seed_pkg('shell_ignore', state=ReviewPackageState.DISPATCHED)
		cmd = f'python scripts/harness.py arch-prepare "{root}" --parent {self._PAR} --kind design --issue {self._ISS}'
		pay = {'conversationId': self._PAR, 'cwd': str(root)}
		self.assertIsNone(EpistemicConvergenceGate.check('run_command', {'CommandLine': cmd}, pay))
		self.assertIsNone(epistemic_convergence.check('run_command', {'CommandLine': cmd}, pay))
		disp_cmd = f'python scripts/harness.py arch-dispatch "{root}" --package {pkg_rel} --parent {self._PAR} --reviewer {self._REV}'
		self.assertIsNone(EpistemicConvergenceGate.check('run_command', {'CommandLine': disp_cmd}, pay))
		self.assertIsNone(epistemic_convergence.check('run_command', {'CommandLine': disp_cmd}, pay))
	# 2026-12-31
	# "Remove shell command parsing from EpistemicConvergenceGate":
	# https://github.com/dmitry-ai/harness/issues/1584
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		root, pkg_rel, pkg_sha = self.__seed_pkg('invoke_dispatch', state=ReviewPackageState.FROZEN)
		pay = {'conversationId': self._PAR, 'cwd': str(root)}
		args = {'Prompt': f'Audit {pkg_rel} ({pkg_sha})', 'TypeName': 'arch-auditor'}
		self.assertIsNone(epistemic_convergence.check('invoke_subagent', args, pay))
		self.assertEqual(ReviewPackageState.DISPATCHED, ReviewIndexRepository.load(root)['packages'][pkg_sha]['state'])
		root_rec, pkg_rec, sha_rec = self.__seed_pkg('invoke_recorded', state=ReviewPackageState.RECORDED)
		err_rec = epistemic_convergence.check('invoke_subagent', {'Prompt': f'Audit {pkg_rec} ({sha_rec})', 'TypeName': 'arch-auditor'}, {'conversationId': self._PAR, 'cwd': str(root_rec)})
		self.assertIsNotNone(err_rec)
	# 2026-12-31
	# "Remove shell command parsing from EpistemicConvergenceGate":
	# https://github.com/dmitry-ai/harness/issues/1584
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		root, pkg_rel, pkg_sha = self.__seed_pkg('warm_block', state=ReviewPackageState.FROZEN)
		pay = {'conversationId': self._PAR, 'cwd': str(root)}
		msg_err = epistemic_convergence.check('send_message', {'Message': f'Audit {pkg_rel} ({pkg_sha})', 'Recipient': self._REV}, pay)
		self.assertIn('Warm delta continuation blocked', str(msg_err or ''))
		sub_err = epistemic_convergence.check('subagent', {'agent': 'arch-auditor', 'prompt': f'Audit {pkg_rel} ({pkg_sha})', 'sessionID': 'ses_stale_rev'}, pay)
		self.assertIn('Warm delta continuation blocked', str(sub_err or ''))
	# 2026-12-31
	# "Remove shell command parsing from EpistemicConvergenceGate":
	# https://github.com/dmitry-ai/harness/issues/1584
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		imported: list[str] = []
		real_imp = importlib.import_module
		with patch.dict(PreToolRegistry._PreToolRegistry__MODULE_ENTRY_CACHE, {}, clear=True), patch('importlib.import_module', side_effect=lambda name, *a, **kw: (imported.append(name) or real_imp(name, *a, **kw))):
			for tool in ('run_command', 'bash', 'exec_command', 'exec', 'shell'):
				gates = PreToolRegistry.discover(tool_name=tool)
				self.assertNotIn('agent_tools.gates.epistemic_convergence', [g['module'] for g in gates])
		self.assertNotIn('agent_tools.gates.epistemic_convergence', imported)
		for tool in ('invoke_subagent', 'send_message', 'subagent'):
			self.assertIn('agent_tools.gates.epistemic_convergence', [g['module'] for g in PreToolRegistry.discover(tool_name=tool)])
	# 2026-12-31
	# "Remove shell command parsing from EpistemicConvergenceGate":
	# https://github.com/dmitry-ai/harness/issues/1584
	# @used-by :meth:`T235.t1()`
	# @used-by :meth:`T235.t2()`
	# @used-by :meth:`T235.t3()`
	@classmethod
	def __seed_pkg(cls, name: str, *, state: str) -> tuple[Path, str, str]:
		root = cls._TMP / name
		pkg_rel = 'ꘖ/data/arch-reviews/packages/design-t235.json'
		pkg_p = root / pkg_rel
		pkg_p.parent.mkdir(parents=True, exist_ok=True)
		raw = json.dumps({'issue_url': cls._ISS, 'review_mode': 'falsifier', 'schema_version': 1, 'subject_kind': 'design'}).encode('utf-8')
		pkg_p.write_bytes(raw)
		sha = hashlib.sha256(raw).hexdigest()
		entry = {'issue_url': cls._ISS, 'package': pkg_rel, 'package_sha256': sha, 'parent_id': cls._PAR, 'scope_key': ReviewPackageState.scope_key(cls._PAR, cls._ISS, 'design'), 'state': state, 'subject_kind': 'design'}
		ReviewIndexRepository.locked_update(root, lambda cur: (cur.setdefault('packages', {}).__setitem__(sha, entry) or cur, True))
		return (root, pkg_rel, sha)
if '__main__' == __name__:
	unittest.main()