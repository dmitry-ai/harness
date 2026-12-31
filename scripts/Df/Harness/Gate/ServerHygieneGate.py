# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from Df.Harness.Command.CommandParser import CommandParser
# 2026-12-31
# "Emit deferred advisories for remote backup and external HTTP shell probes":
# https://github.com/dmitry-ai/harness/issues/1570
from Df.Harness.Command.ShellCallNormalizer import ShellCallNormalizer
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
# 2026-12-07 "Implement PytestReceiptPlugin and migrate remaining command consumers to CommandParser": https://github.com/dmitry-ai/harness/issues/566
class ServerHygieneGate:
	NAME = 'SERVER-HYGIENE-GATE'
	PRIORITY = 20
	# 2026-12-31
	# "Emit deferred advisories for remote backup and external HTTP shell probes":
	# https://github.com/dmitry-ai/harness/issues/1570
	TOOLS = ShellCallNormalizer.SHELL_TOOLS | frozenset({'edit_file', 'write_file'})
	__BACKUP_EXTS = ('.b' + 'ackup', '.b' + 'ak', '.or' + 'ig')
	__BACKUP_TAG = '_b' + 'ackup'
	# 2026-12-31
	# "Emit deferred advisories for remote backup and external HTTP shell probes":
	# https://github.com/dmitry-ai/harness/issues/1570
	__DIAG_EXES = frozenset({'cat', 'du', 'find', 'grep', 'head', 'ls', 'rg', 'rm', 'stat', 'tail', 'test', 'wc'})
	__FIND_MUT_FLAGS = frozenset({'-exec', '-execdir', '-ok', '-okdir'})
	__HTTP_RULE = 'HTTP-FETCH-ADVISORY'
	__REMOTE_HOSTS = ('nxcli' + '.io', 'nxcli' + '.net')
	# 2026-12-31
	# "Emit deferred advisories for remote backup and external HTTP shell probes":
	# https://github.com/dmitry-ai/harness/issues/1570
	__SSH_VAL_FLAGS = frozenset({'-B', '-D', '-E', '-F', '-I', '-J', '-L', '-O', '-Q', '-R', '-S', '-W', '-b', '-c', '-e', '-i', '-l', '-m', '-o', '-p', '-w'})
	# @used-by :func:`agent_tools.gates.server_hygiene.check()`
	# @used-by tests/221–240/232.py::T232::t2
	# @used-by tests/221–240/232.py::T232::t3
	# @used-by tests/221–240/232.py::T232::t4
	def check(self, name: str, args: dict, payload: dict | None=None) -> str | dict | None:
		r: str | dict | None = None
		# 2026-12-31
		# "Emit deferred advisories for remote backup and external HTTP shell probes":
		# https://github.com/dmitry-ai/harness/issues/1570
		if ShellCallNormalizer.is_shell_tool(name):
			cmd = ShellCallNormalizer.extract_command(ShellCallNormalizer.normalize_args(name, args or {}))
			r = ServerHygieneGate.__check_shell(cmd) if cmd else None
		elif name in ('write_file', 'edit_file'):
			content = args.get('Content') if 'write_file' == name else args.get('Replacement')
			if isinstance(content, str) and content and ServerHygieneGate.__is_remote_script(content) and ServerHygieneGate.__has_backup_artifact(content):
				r = 'Script contains server backup commands (*' + '.bak, *' + '.backup, _' + 'backup)! Creating backups on remote servers is strictly prohibited! Use local Git.'
		return r
	# 2026-12-31
	# "Emit deferred advisories for remote backup and external HTTP shell probes":
	# https://github.com/dmitry-ai/harness/issues/1570
	# @used-by :meth:`ServerHygieneGate.__check_shell()`
	@staticmethod
	def __advisory(rule_id: str, hint: str) -> dict:
		return {'advisory': {'hint': hint, 'rule_id': rule_id}, 'decision': 'allow', 'reason': f'[HARNESS HINT] ({rule_id}): {hint}'}
	# 2026-12-31
	# "Emit deferred advisories for remote backup and external HTTP shell probes":
	# https://github.com/dmitry-ai/harness/issues/1570
	# @used-by :meth:`ServerHygieneGate.check()`
	@classmethod
	def __check_shell(cls, cmd: str) -> dict | None:
		r: dict | None = None
		if cls.__is_remote_cmd(cmd) and cls.__has_backup_artifact(cmd) and (not cls.__is_diagnostic_remote_cmd(cmd)):
			r = cls.__advisory(cls.NAME, 'Avoid creating backup files (*' + '.bak, *' + '.backup, _' + 'backup, *' + '.orig) on remote servers; use local Git instead.')
		elif 'http://' in cmd.lower() or 'https://' in cmd.lower():
			from Df.Harness.Git.ShellInspector import ShellInspector
			if ShellInspector().adhoc_external_http_commands(cmd):
				r = cls.__advisory(cls.__HTTP_RULE, 'Ad-hoc external HTTP probe in shell does not persist Evidence for VERIFY-1; use harness.py collect or collect-http before citing this source.')
		return r
	# @used-by :meth:`ServerHygieneGate.__check_shell()`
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
	# 2026-12-31
	# "Emit deferred advisories for remote backup and external HTTP shell probes":
	# https://github.com/dmitry-ai/harness/issues/1570
	# @used-by :meth:`ServerHygieneGate.__check_shell()`
	@classmethod
	def __is_diagnostic_remote_cmd(cls, cmd: str) -> bool:
		invs = CommandParser.parse_all(cmd)
		r = bool(invs) and all(('ssh' == inv.executable for inv in invs))
		if r:
			for inv in invs:
				payload = cls.__ssh_remote_cmd(inv.args)
				sub = CommandParser.parse_all(payload) if payload and '>' not in payload else ()
				if (not sub) or any((ri.executable not in cls.__DIAG_EXES or ('find' == ri.executable and any((a in cls.__FIND_MUT_FLAGS for a in ri.args))) for ri in sub)):
					r = False
					break
		return r
	# @used-by :meth:`ServerHygieneGate.__check_shell()`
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
	# 2026-12-31
	# "Emit deferred advisories for remote backup and external HTTP shell probes":
	# https://github.com/dmitry-ai/harness/issues/1570
	# @used-by :meth:`ServerHygieneGate.__is_diagnostic_remote_cmd()`
	@classmethod
	def __ssh_remote_cmd(cls, args: tuple[str, ...]) -> str:
		idx, n = (0, len(args))
		while idx < n and args[idx].startswith('-') and '--' != args[idx]:
			idx += 2 if args[idx] in cls.__SSH_VAL_FLAGS else 1
		idx += int(idx < n and '--' == args[idx])
		tail = args[idx + 1:] if idx < n else ()
		return tail[0] if 1 == len(tail) else ' '.join(tail)
