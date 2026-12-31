# 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from unittest.mock import patch
from Df.Harness.Aspect.StageAdapter import StageAdapter
from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
from Df.Harness.Command.ShellCallNormalizer import ShellCallNormalizer
from Df.Harness.Gate.PreToolRegistry import PreToolRegistry
from Df.Harness.Gate.ServerHygieneGate import ServerHygieneGate
from Df.Harness.Git.ShellInspector import ShellInspector
import unittest
# 2026-12-31
# "Emit deferred advisories for remote backup and external HTTP shell probes":
# https://github.com/dmitry-ai/harness/issues/1570
class T232(unittest.TestCase):
	_WARM = (PreToolRegistry.discover(tool_name='bash'), PreToolRegistry().run('bash', {'command': 'echo warm'}, {}, record_stall=False), ServerHygieneGate(), ShellInspector(), StageAdapter, TurnAspectPolicy)
	# 2026-12-31
	# "Emit deferred advisories for remote backup and external HTTP shell probes":
	# https://github.com/dmitry-ai/harness/issues/1570
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		insp = ShellInspector()
		for cmd in ('curl -s https://example.com', 'wget https://example.com/a', 'iwr https://example.com', 'Invoke-WebRequest https://example.com'):
			self.assertTrue(bool(insp.adhoc_external_http_commands(cmd)), cmd)
			self.assertEqual(insp.adhoc_external_http_commands(cmd), insp.unpersisted_http_fetch_commands(cmd), cmd)
		for safe in ('curl http://127.0.0.1:8080/health', 'curl http://localhost/ping', 'python scripts/harness.py collect-http https://example.com', 'curl http://127.0.0.1:9222/json'):
			self.assertEqual([], insp.adhoc_external_http_commands(safe), safe)
	# 2026-12-31
	# "Emit deferred advisories for remote backup and external HTTP shell probes":
	# https://github.com/dmitry-ai/harness/issues/1570
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		gate = ServerHygieneGate()
		self.assertEqual(ShellCallNormalizer.SHELL_TOOLS | frozenset({'edit_file', 'write_file'}), ServerHygieneGate.TOOLS)
		for tool, key in (('run_command', 'CommandLine'), ('bash', 'command'), ('exec_command', 'cmd'), ('exec', 'command'), ('shell', 'command')):
			res = gate.check(tool, {key: 'ssh u@host "cp env.php env.php.b' + 'ak"'}, {})
			self.assertTrue(isinstance(res, dict) and 'allow' == res.get('decision'), tool)
			self.assertEqual('SERVER-HYGIENE-GATE', res['advisory']['rule_id'], tool)
			self.assertIn('[HARNESS HINT]', res['reason'], tool)
	# 2026-12-31
	# "Emit deferred advisories for remote backup and external HTTP shell probes":
	# https://github.com/dmitry-ai/harness/issues/1570
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		gate = ServerHygieneGate()
		bak = '.b' + 'ak'
		for cmd in (f'ssh u@host "ls -la *{bak}"', 'ssh u@host "find /var/www -name *.or' + 'ig"', 'ssh u@host "grep foo a.b' + 'ackup"', f'ssh u@host "rg foo a{bak}"', f'ssh u@host "rm -f a{bak}"', f'ssh u@host "stat a{bak}"', f'ssh u@host "cat a{bak}"', f'ssh u@host "head -n 5 a{bak}"', f'ssh u@host "tail -n 5 a{bak}"', f'ssh u@host "wc -l a{bak}"', f'ssh u@host "du -sh a{bak}"', f'ssh u@host "test -f a{bak}"'):
			self.assertIsNone(gate.check('run_command', {'CommandLine': cmd}, {}), cmd)
		res_red = gate.check('run_command', {'CommandLine': f'ssh u@host "cat env.php > env.php{bak}"'}, {})
		self.assertTrue(isinstance(res_red, dict) and 'SERVER-HYGIENE-GATE' == res_red['advisory']['rule_id'])
		res_w = gate.check('write_file', {'Content': 'ss' + 'h.exe u@' + 'nxcli' + f'.io cp a a{bak}', 'Path': 'a.sh'}, {})
		self.assertIsInstance(res_w, str)
	# 2026-12-31
	# "Emit deferred advisories for remote backup and external HTTP shell probes":
	# https://github.com/dmitry-ai/harness/issues/1570
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		gate = ServerHygieneGate()
		for tool, key, cmd in (('run_command', 'CommandLine', 'curl -s https://example.com'), ('bash', 'command', 'wget https://example.com/x'), ('exec_command', 'cmd', 'iwr https://example.com')):
			res = gate.check(tool, {key: cmd}, {})
			self.assertTrue(isinstance(res, dict) and 'allow' == res.get('decision') and 'HTTP-FETCH-ADVISORY' == res['advisory']['rule_id'], tool)
		self.assertIsNone(gate.check('bash', {'command': 'curl http://127.0.0.1:8080/ok'}, {}))
		self.assertIsNone(gate.check('run_command', {'CommandLine': 'python scripts/harness.py collect-http https://example.com'}, {}))
		with patch.object(StageAdapter, 'resolve_policy_for_pre_tool', return_value=TurnAspectPolicy.empty()):
			pending: dict = {}
			res_live = PreToolRegistry().run('bash', {'command': 'curl -s https://example.com'}, {}, record_stall=False, pending_deferrals=pending)
			self.assertTrue('allow' == res_live['decision'] and any(('HTTP-FETCH-ADVISORY' == a.get('rule_id') for a in pending.get('advisories') or ())))
