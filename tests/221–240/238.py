# 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from unittest.mock import patch
from Df.Harness.Command.ShellCallNormalizer import ShellCallNormalizer
from Df.Harness.Gate.PreToolRegistry import PreToolRegistry
import importlib
import unittest
# 2026-12-31
# "Synchronize PreToolRegistry BUILTIN_TOOLS_MANIFEST with gate TOOLS":
# https://github.com/dmitry-ai/harness/issues/1591
class T238(unittest.TestCase):
	_MODS = ('batch_synthesis', 'epistemic_convergence', 'external_write', 'issue_first', 'journal_write', 'server_hygiene', 'tdd')
	_WARM = (PreToolRegistry.discover(tool_name='run_command'),)
	# 2026-12-31
	# "Synchronize PreToolRegistry BUILTIN_TOOLS_MANIFEST with gate TOOLS":
	# https://github.com/dmitry-ai/harness/issues/1591
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		for mod_key in self._MODS:
			live_tools = getattr(importlib.import_module(f'agent_tools.gates.{mod_key}'), 'TOOLS')
			self.assertEqual(live_tools, PreToolRegistry.BUILTIN_TOOLS_MANIFEST[mod_key], mod_key)
	# 2026-12-31
	# "Synchronize PreToolRegistry BUILTIN_TOOLS_MANIFEST with gate TOOLS":
	# https://github.com/dmitry-ai/harness/issues/1591
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		imported: list[str] = []
		real_imp = importlib.import_module
		with patch.dict(PreToolRegistry._PreToolRegistry__MODULE_ENTRY_CACHE, {}, clear=True), patch('importlib.import_module', side_effect=lambda name, *a, **kw: (imported.append(name) or real_imp(name, *a, **kw))):
			for tool in sorted(ShellCallNormalizer.SHELL_TOOLS):
				mods = [g['module'] for g in PreToolRegistry.discover(tool_name=tool)]
				self.assertNotIn('agent_tools.gates.batch_synthesis', mods, tool)
				for wid in ('external_write', 'issue_first', 'journal_write', 'server_hygiene', 'tdd'):
					self.assertIn(f'agent_tools.gates.{wid}', mods, (tool, wid))
		self.assertNotIn('agent_tools.gates.batch_synthesis', imported)
		self.assertIn('agent_tools.gates.batch_synthesis', [g['module'] for g in PreToolRegistry.discover(tool_name='write_file')])
if '__main__' == __name__:
	unittest.main()