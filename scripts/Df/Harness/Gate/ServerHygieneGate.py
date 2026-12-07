# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from Df.Harness.Command.CommandParser import CommandParser
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
# 2026-12-07 "Implement PytestReceiptPlugin and migrate remaining command consumers to CommandParser": https://github.com/dmitry-ai/harness/issues/566
class ServerHygieneGate:
	NAME = 'SERVER-HYGIENE-GATE'
	PRIORITY = 20
	TOOLS = frozenset({'run_command', 'write_file', 'edit_file'})
	__BACKUP_EXTS = ('.b' + 'ackup', '.b' + 'ak', '.or' + 'ig')
	__BACKUP_TAG = '_b' + 'ackup'
	__REMOTE_HOSTS = ('nxcli' + '.io', 'nxcli' + '.net')
	# @used-by :meth:`ServerHygieneGate.check()`
	@staticmethod
	def __has_backup_artifact(text: str) -> bool:
		low = str(text or '').lower()
		r = ServerHygieneGate.__BACKUP_TAG in low
		if not r:
			for ext in ServerHygieneGate.__BACKUP_EXTS:
				pos = low.find(ext)
				while -1 != pos:
					end = pos + len(ext)
					if end == len(low) or (not (low[end].isalnum() or '_' == low[end])):
						r = True
						break
					pos = low.find(ext, end)
				if r:
					break
		return r
	# @used-by :meth:`ServerHygieneGate.check()`
	@staticmethod
	def __is_remote_cmd(cmd: str) -> bool:
		r = False
		for inv in CommandParser.parse_all(cmd):
			if 'ssh' == inv.executable or any((h in tok.lower() for tok in inv.argv for h in ServerHygieneGate.__REMOTE_HOSTS)):
				r = True
				break
		return r
	# @used-by :meth:`ServerHygieneGate.check()`
	@staticmethod
	def __is_remote_script(content: str) -> bool:
		low = content.lower()
		return any((h in low for h in (*ServerHygieneGate.__REMOTE_HOSTS, 'ss' + 'h.exe')))
	# @used-by :func:`agent_tools.gates.server_hygiene.check()`
	# @used-by :meth:`test_df_harness_s11_wave2b_gate.DfHarnessS11Wave2bGateTests.test_gate_pretool_classes_cover_all_guards()`
	# @used-by :meth:`test_tdd_receipts_and_command_consumers.TestTddReceiptsAndCommandConsumers.test_cdp_bypass_trace_review_and_gate_consumers_quine_safe()`
	def check(self, name: str, args: dict, payload: dict | None=None) -> str | None:
		r = None
		if 'run_command' == name:
			cmd = args.get('CommandLine', '')
			if ServerHygieneGate.__is_remote_cmd(cmd) and ServerHygieneGate.__has_backup_artifact(cmd):
				r = 'Creating backup files (*' + '.bak, *' + '.backup, _' + 'backup, *' + '.orig) on remote servers is strictly prohibited! Use local Git.'
		elif name in ('write_file', 'edit_file'):
			content = args.get('Content') if 'write_file' == name else args.get('Replacement')
			if isinstance(content, str) and content and ServerHygieneGate.__is_remote_script(content) and ServerHygieneGate.__has_backup_artifact(content):
				r = 'Script contains server backup commands (*' + '.bak, *' + '.backup, _' + 'backup)! Creating backups on remote servers is strictly prohibited! Use local Git.'
		return r
