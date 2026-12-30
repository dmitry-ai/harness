# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Sequence
from typing import Any
# 2026-12-28
# "Enforce SCOPE-1 gating for privileged magento-deploy flags and setup:db:status classification":
# https://github.com/dmitry-ai/harness/issues/1158
from Df.Apps.Magento.Common.MagentoDeployInvocationInspector import MagentoDeployInvocationInspector
# 2026-12-30
# "Extract MagentoPosixReadOnlySpecification to admit benign stream redirects and read-only POSIX
# SSH diagnostics":
# https://github.com/dmitry-ai/harness/issues/1373
from Df.Apps.Magento.Common.MagentoPosixReadOnlySpecification import MagentoPosixReadOnlySpecification
from Df.Harness.Command.CommandParser import CommandParser
from Df.Harness.Command.ShellLexer import ShellLexer
# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
class MagentoCommandClassifier:
	__COMPOSER_RO = frozenset({'about', 'diagnose', 'info', 'licenses', 'list', 'outdated', 'show', 'status', 'validate'})
	__FIND_MUT = frozenset({'-delete', '-exec', '-execdir', '-fls', '-fprint', '-fprint0', '-fprintf', '-ok', '-okdir'})
	__GIT_BRANCH_RO = frozenset({'--all', '--list', '--remotes', '--show-current', '--verbose', '-a', '-l', '-r', '-v', '-vv'})
	__GIT_RO = frozenset({'cat-file', 'describe', 'diff', 'log', 'ls-files', 'ls-tree', 'rev-list', 'rev-parse', 'show', 'status'})
	__GIT_TAG_RO = frozenset({'--list', '-l', '-n'})
	# 2026-12-28
	# "Enforce SCOPE-1 gating for privileged magento-deploy flags and setup:db:status classification":
	# https://github.com/dmitry-ai/harness/issues/1158
	__MAGENTO_RO = frozenset({'--version', '-V', 'cache:status', 'config:show', 'deploy:mode:show', 'indexer:info', 'indexer:status', 'info:adminuri', 'info:backups:list', 'info:currency:list', 'info:dependencies:show-framework', 'info:dependencies:show-modules', 'info:language:list', 'info:timezone:list', 'list', 'maintenance:status', 'module:status', 'setup:db:status'})
	__PHP_LONG_RO = frozenset({'--ini', '--modules', '--syntax-check', '--version'})
	__PHP_RO_SHORT = frozenset('ilmv')
	__PHP_SAFE_INI = frozenset({'date.timezone', 'display_errors', 'error_reporting', 'max_execution_time', 'memory_limit', 'opcache.enable_cli'})
	__PHP_SAFE_SHORT = frozenset('ilmnqv')
	# 2026-12-27 "Forbid cross-environment Magento artifact uploads and reckless Composer updates": https://github.com/dmitry-ai/harness/issues/1018
	__REMOTE_XFER = frozenset({'ftp', 'lftp', 'ncftp', 'plink', 'pscp', 'psftp', 'rclone', 'rsync', 'scp', 'sftp', 'winscp', 'winscp.com'})
	__SANCTIONED_SUBS = frozenset({'magento-deploy', 'magento-deploy-lease', 'magento-module-release-check', 'magento-sync', 'magento-verify-local'})
	__SEP_OPS = frozenset({';', '&&', '||', '|', '|&', '\n'})
	__SHELL_EXES = frozenset({'ash', 'bash', 'dash', 'sh', 'zsh'})
	__SSH_VAL_FLAGS = frozenset({'-B', '-D', '-E', '-F', '-I', '-J', '-L', '-O', '-Q', '-R', '-S', '-W', '-b', '-c', '-e', '-i', '-l', '-m', '-o', '-p', '-w'})
	__STDIN_SHELL_ARGS = frozenset({'-e', '-es', '-eu', '-euo', '-o', '-s', '-se', '-u', '-x', 'pipefail'})
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`MagentoCommandClassifier.classify()`
	@classmethod
	def __classify_one(cls, command: str, inv: Any) -> dict[str, Any] | None:
		exe = str(getattr(inv, 'executable', '') or '').lower()
		# 2026-12-28
		# "Enforce SCOPE-1 gating for privileged magento-deploy flags and setup:db:status classification":
		# https://github.com/dmitry-ai/harness/issues/1158
		dep_info = MagentoDeployInvocationInspector.inspect_invocation(inv)
		sub = 'magento-deploy' if dep_info['is_magento_deploy'] else MagentoDeployInvocationInspector.harness_subcommand(inv)
		if sub in cls.__SANCTIONED_SUBS:
			r: dict[str, Any] | None = cls.__classify_sanctioned(sub, inv)
		elif exe in cls.__REMOTE_XFER:
			r = {'blocked': True, 'kind': 'raw_remote_transfer', 'read_only': False, 'reason': f'Raw remote transfer ({exe}) blocked; use harness.py magento-deploy'}
		elif 'ssh' == exe:
			r = cls.__eval_ssh(command, inv)
		else:
			r = None
		return r
	# 2026-12-28
	# "Enforce SCOPE-1 gating for privileged magento-deploy flags and setup:db:status classification":
	# https://github.com/dmitry-ai/harness/issues/1158
	# @used-by :meth:`MagentoCommandClassifier.__classify_one()`
	@classmethod
	def __classify_sanctioned(cls, sub: str, inv: Any) -> dict[str, Any]:
		info = MagentoDeployInvocationInspector.inspect_invocation(inv) if 'magento-deploy' == sub else {'dynamic': False, 'flags': ()}
		if info['dynamic']:
			r = {'blocked': True, 'kind': 'magento_deploy_dynamic_args', 'read_only': False, 'reason': 'magento-deploy dynamic or subshell arguments blocked; pass literal flags'}
		elif any((f.startswith('--allow-p') for f in info['flags'])):
			r = {'blocked': True, 'kind': 'magento_deploy_package_removal', 'read_only': False, 'reason': 'magento-deploy --allow-package-removal requires explicit SCOPE-1 user grant (magento.deploy_lockdown)'}
		else:
			r = {'blocked': False, 'kind': 'sanctioned_harness_cli', 'read_only': False, 'reason': ''}
		return r
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`MagentoCommandClassifier.__direct_stdin_payload()`
	@classmethod
	def __direct_heredoc_text(cls, command: str, segs: Sequence[tuple[str, list[Any]]], idx: int, redirs: Sequence[tuple[str, str]]) -> str:
		r = ''
		if 1 == len(redirs) and idx + 1 < len(segs) and segs[idx][0] not in ('|', '|&'):
			nxt_op, nxt_toks = segs[idx + 1]
			hd_tok = next((t for t in segs[idx][1] if 'redirect' == t.kind and t.value in ('<<', '<<-')), None)
			if '\n' == nxt_op and 1 == len(nxt_toks) and 'heredoc' == nxt_toks[0].kind and None is not hd_tok:
				tail = command[hd_tok.span.end:].lstrip(' \t')
				r = cls.__extract_heredoc_body(tail.split(None, 1)[0] if tail else '', str(nxt_toks[0].value))
		return r
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`MagentoCommandClassifier.__eval_ssh_shell()`
	@classmethod
	def __direct_stdin_payload(cls, command: str, inv: Any) -> str:
		redirs = tuple(getattr(inv, 'redirects', ()) or ())
		r = ''
		if command and (not any((str(op) not in ('<<', '<<-') for op, _ in redirs))):
			segs = cls.__split_op_segments(command)
			span = getattr(inv, 'span', None)
			idx = next((i for i, (_, tks) in enumerate(segs) if None is not span and tks and tks[0].span.start <= span.start < tks[-1].span.end), -1)
			if -1 != idx:
				pipe_ok = 0 < idx and '|' == segs[idx][0] and (not redirs) and (not bool(getattr(inv, 'has_heredoc', False))) and segs[idx - 1][0] not in ('|', '|&')
				r = cls.__literal_producer_text(segs[idx - 1][1]) if pipe_ok else cls.__direct_heredoc_text(command, segs, idx, redirs)
		return r
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`MagentoCommandClassifier.__step_php_opt()`
	@classmethod
	def __eval_php_short_cluster(cls, chars: set[str]) -> tuple[bool, bool, bool]:
		bad = (not chars) or (not chars.issubset(cls.__PHP_SAFE_SHORT))
		return ((not bad) and bool(chars & cls.__PHP_RO_SHORT), (not bad) and 'l' in chars, bad)
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`MagentoCommandClassifier.__classify_one()`
	@classmethod
	def __eval_ssh(cls, command: str, inv: Any) -> dict[str, Any]:
		remote_cmd = cls.__extract_ssh_remote_cmd(tuple((str(a) for a in (getattr(inv, 'args', ()) or ()))))
		ro = False
		if not any((m in remote_cmd for m in ('$(', '`', '<(', '>('))):
			remote_invs = tuple(CommandParser.parse_all(remote_cmd)) if remote_cmd else ()
			shell_invs = tuple((ri for ri in remote_invs if str(getattr(ri, 'executable', '') or '').lower() in cls.__SHELL_EXES))
			if shell_invs or bool(getattr(inv, 'has_heredoc', False)):
				ro = cls.__eval_ssh_shell(command, inv, remote_invs, shell_invs)
			# 2026-12-30
			# "Extract MagentoPosixReadOnlySpecification to admit benign stream redirects and read-only POSIX
			# SSH diagnostics":
			# https://github.com/dmitry-ai/harness/issues/1373
			elif remote_invs and (not any((str(op) not in ('<<', '<<-') and (not MagentoPosixReadOnlySpecification.is_safe_ro_redirect(str(op), str(tgt))) for op, tgt in (getattr(inv, 'redirects', ()) or ())))):
				ro = all((cls.__is_remote_inv_readonly(ri) for ri in remote_invs))
		return {'blocked': not ro, 'kind': 'readonly_remote_ssh' if ro else 'raw_remote_deploy', 'read_only': ro, 'reason': '' if ro else 'Raw mutating remote SSH deployment blocked; use harness.py magento-deploy'}
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`MagentoCommandClassifier.__eval_ssh()`
	@classmethod
	def __eval_ssh_shell(cls, command: str, inv: Any, remote_invs: Sequence[Any], shell_invs: Sequence[Any]) -> bool:
		other_ok = all((cls.__is_cr_strip_tr(ri) for ri in remote_invs if str(getattr(ri, 'executable', '') or '').lower() not in cls.__SHELL_EXES))
		shell_ok = all((cls.__is_stdin_shell_inv(ri) for ri in shell_invs))
		piped = cls.__direct_stdin_payload(command, inv)
		p_invs = CommandParser.parse_all(piped) if piped and (not any((m in piped for m in ('$(', '`', '<(', '>(')))) else ()
		return other_ok and shell_ok and bool(p_invs) and all((cls.__is_remote_inv_readonly(pi) for pi in p_invs))
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`MagentoCommandClassifier.__direct_heredoc_text()`
	@staticmethod
	def __extract_heredoc_body(raw_delim: str, raw_body: str) -> str:
		if 2 <= len(raw_delim) and raw_delim[0] == raw_delim[-1] and raw_delim[0] in ("'", '"'):
			delim = raw_delim[1:-1]
		elif raw_delim.startswith('\\') and 1 < len(raw_delim):
			delim = raw_delim[1:]
		else:
			delim = ''
		lines = raw_body.splitlines()
		return '\n'.join(lines[:-1]).strip() if delim and lines and lines[-1].lstrip('\t') == delim else ''
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`MagentoCommandClassifier.__eval_ssh()`
	@classmethod
	def __extract_ssh_remote_cmd(cls, args: Sequence[str]) -> str:
		i, n = (0, len(args))
		while i < n and str(args[i]).startswith('-'):
			tok = str(args[i])
			if '--' == tok:
				i += 1
				break
			i += 2 if tok in cls.__SSH_VAL_FLAGS else 1
		return ' '.join((str(a) for a in args[i + 1:])).strip() if i < n else ''
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`MagentoCommandClassifier.__is_cr_strip_tr()`
	# @used-by :meth:`MagentoCommandClassifier.__is_remote_inv_readonly()`
	# @used-by :meth:`MagentoCommandClassifier.__is_stdin_shell_inv()`
	@staticmethod
	def __has_unsafe_inv_meta(inv: Any, *, any_redir: bool=False) -> bool:
		has_wr = bool(getattr(inv, 'wrappers', ())) or bool(getattr(inv, 'env_overrides', ()))
		redirs = tuple(getattr(inv, 'redirects', ()) or ())
		# 2026-12-30
		# "Extract MagentoPosixReadOnlySpecification to admit benign stream redirects and read-only POSIX
		# SSH diagnostics":
		# https://github.com/dmitry-ai/harness/issues/1373
		has_rd = bool(redirs) if any_redir else any(('>' in str(op) and (not MagentoPosixReadOnlySpecification.is_safe_ro_redirect(str(op), str(tgt))) for op, tgt in redirs))
		return has_wr or has_rd or bool(getattr(inv, 'has_heredoc', False))
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`MagentoCommandClassifier.__is_php_script_readonly()`
	# @used-by :meth:`MagentoCommandClassifier.__is_remote_inv_readonly()`
	@classmethod
	def __is_composer_readonly(cls, args: Sequence[str]) -> bool:
		i, saw_ver, sub = (0, not args, '')
		while i < len(args):
			a = args[i]
			if a in ('-d', '--working-dir'):
				i += 2
			elif '--' == a:
				sub = '--'
				break
			elif a.startswith('-'):
				if a in ('--version', '-V'):
					saw_ver = True
				i += 1
			else:
				sub = a.lower()
				break
		return sub in cls.__COMPOSER_RO if sub else saw_ver
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`MagentoCommandClassifier.__eval_ssh_shell()`
	@classmethod
	def __is_cr_strip_tr(cls, inv: Any) -> bool:
		exe = str(getattr(inv, 'executable', '') or '').lower()
		args = tuple((str(a) for a in (getattr(inv, 'args', ()) or ())))
		return (not cls.__has_unsafe_inv_meta(inv, any_redir=True)) and 'tr' == exe and args in (('-d', '\\r'), ('-d', '\r'))
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`MagentoCommandClassifier.__is_remote_inv_readonly()`
	@classmethod
	def __is_git_readonly(cls, args: Sequence[str]) -> bool:
		i, bad, sub = (0, False, '')
		while i < len(args):
			a = args[i]
			if a in ('-C', '--git-dir', '--work-tree'):
				i += 2
			elif a.startswith(('-c', '--config-env', '--exec-path', '--upload-pack')):
				bad = True
				break
			elif not a.startswith('-'):
				sub = a.lower()
				break
			else:
				i += 1
		return (not bad) and cls.__is_git_sub_readonly(sub, args[i + 1:])
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`MagentoCommandClassifier.__is_git_readonly()`
	@classmethod
	def __is_git_sub_readonly(cls, sub: str, rest: Sequence[str]) -> bool:
		if any(('--output' == a or a.startswith('--output=') for a in rest)):
			r = False
		elif 'branch' == sub:
			r = all((a in cls.__GIT_BRANCH_RO for a in rest))
		elif 'tag' == sub:
			r = all((a in cls.__GIT_TAG_RO or a.startswith('--sort=') for a in rest))
		else:
			r = sub in cls.__GIT_RO
		return r
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`MagentoCommandClassifier.__is_php_script_readonly()`
	# @used-by :meth:`MagentoCommandClassifier.__is_remote_inv_readonly()`
	@classmethod
	def __is_magento_readonly(cls, args: Sequence[str]) -> bool:
		sub = next((a.lower() for a in args if a and (not a.startswith('-'))), '')
		return sub in cls.__MAGENTO_RO or (not sub and any((a in ('--version', '-V') for a in args)))
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`MagentoCommandClassifier.__is_remote_inv_readonly()`
	@classmethod
	def __is_php_readonly(cls, args: Sequence[str]) -> bool:
		i, saw_ro, saw_lint, bad = cls.__scan_php_opts(args)
		if bad:
			r = False
		elif i >= len(args):
			r = saw_ro
		elif saw_lint:
			r = not any((a.startswith('-') for a in args[i:]))
		else:
			r = cls.__is_php_script_readonly(args[i], args[i + 1:])
		return r
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`MagentoCommandClassifier.__is_php_readonly()`
	@classmethod
	def __is_php_script_readonly(cls, script: str, rest: Sequence[str]) -> bool:
		norm = str(script).replace('\\', '/').lower()
		if norm.endswith('bin/magento'):
			r = cls.__is_magento_readonly(rest)
		elif norm.endswith('composer.phar') or norm.endswith('/composer') or 'composer' == norm:
			r = cls.__is_composer_readonly(rest)
		else:
			r = False
		return r
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`MagentoCommandClassifier.__is_remote_inv_readonly()`
	@classmethod
	def __is_posix_readonly(cls, exe: str, args: Sequence[str]) -> bool:
		# 2026-12-30
		# "Extract MagentoPosixReadOnlySpecification to admit benign stream redirects and read-only POSIX
		# SSH diagnostics":
		# https://github.com/dmitry-ai/harness/issues/1373
		return MagentoPosixReadOnlySpecification.is_posix_readonly(exe, args)
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`MagentoCommandClassifier.__eval_ssh()`
	# @used-by :meth:`MagentoCommandClassifier.__eval_ssh_shell()`
	@classmethod
	def __is_remote_inv_readonly(cls, inv: Any) -> bool:
		if cls.__has_unsafe_inv_meta(inv):
			r = False
		else:
			exe = str(getattr(inv, 'executable', '') or '').lower()
			raw = str(getattr(inv, 'raw_executable', '') or '').replace('\\', '/').lower()
			args = tuple((str(a) for a in (getattr(inv, 'args', ()) or ())))
			if raw.endswith('bin/magento'):
				r = cls.__is_magento_readonly(args)
			elif 'php' == exe:
				r = cls.__is_php_readonly(args)
			elif 'composer' == exe:
				r = cls.__is_composer_readonly(args)
			elif 'git' == exe:
				r = cls.__is_git_readonly(args)
			elif 'find' == exe:
				r = not any((a.lower() in cls.__FIND_MUT for a in args))
			else:
				r = cls.__is_posix_readonly(exe, args)
		return r
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`MagentoCommandClassifier.__literal_producer_text()`
	@staticmethod
	def __is_safe_echo_arg(tok: Any) -> bool:
		no_exp = 'single' == tok.quote or ('$' not in str(tok.raw) and '`' not in str(tok.raw))
		return no_exp and (not str(tok.value).startswith('-'))
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`MagentoCommandClassifier.__eval_ssh_shell()`
	@classmethod
	def __is_stdin_shell_inv(cls, inv: Any) -> bool:
		args = tuple((str(a) for a in (getattr(inv, 'args', ()) or ())))
		return (not cls.__has_unsafe_inv_meta(inv, any_redir=True)) and all((a in cls.__STDIN_SHELL_ARGS for a in args))
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`MagentoCommandClassifier.__direct_stdin_payload()`
	@classmethod
	def __literal_producer_text(cls, toks: Sequence[Any]) -> str:
		r = ''
		if toks and all((t.kind in ('here_string', 'word') for t in toks)):
			if 1 == len(toks) and 'here_string' == toks[0].kind and 'single' == toks[0].quote:
				r = str(toks[0].value).strip()
			elif 'word' == toks[0].kind and str(toks[0].value).lower() in ('echo', 'write-output') and '$' not in str(toks[0].raw) and 1 < len(toks) and all((cls.__is_safe_echo_arg(t) for t in toks[1:])):
				r = '\n'.join((str(t.value) for t in toks[1:])).strip()
		return r
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`MagentoCommandClassifier.__is_php_readonly()`
	@classmethod
	def __scan_php_opts(cls, args: Sequence[str]) -> tuple[int, bool, bool, bool]:
		i, saw_ro, saw_lint, bad = (0, False, False, False)
		while i < len(args) and args[i].startswith('-'):
			i, ro_hit, lint_hit, bad_hit = cls.__step_php_opt(args, i)
			saw_ro, saw_lint, bad = (saw_ro or ro_hit, saw_lint or lint_hit, bad or bad_hit)
		return (i, saw_ro, saw_lint, bad)
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`MagentoCommandClassifier.__direct_stdin_payload()`
	@classmethod
	def __split_op_segments(cls, command: str) -> list[tuple[str, list[Any]]]:
		segs, cur, lead = ([], [], '')
		for tok in ShellLexer(command).tokenize():
			if 'op' == tok.kind and (tok.value in cls.__SEP_OPS or ('&' == tok.value and bool(cur))):
				if cur:
					segs.append((lead, cur))
					cur = []
				lead = tok.value
			else:
				cur.append(tok)
		if cur:
			segs.append((lead, cur))
		return segs
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`MagentoCommandClassifier.__scan_php_opts()`
	@classmethod
	def __step_php_opt(cls, args: Sequence[str], i: int) -> tuple[int, bool, bool, bool]:
		tok = args[i]
		if tok.startswith('--'):
			bad = tok not in cls.__PHP_LONG_RO
			r = (i + 1, not bad, '--syntax-check' == tok, bad)
		elif '-d' == tok or tok.startswith('-d'):
			val = args[i + 1] if '-d' == tok and i + 1 < len(args) else ('' if '-d' == tok else tok[2:])
			r = (i + (2 if '-d' == tok else 1), False, False, val.split('=', 1)[0].strip().lower() not in cls.__PHP_SAFE_INI)
		else:
			ro_hit, lint_hit, bad = cls.__eval_php_short_cluster(set(tok[1:]))
			r = (i + 1, ro_hit, lint_hit, bad)
		return r
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`Df.Apps.Magento.Aspect.MagentoDeployLockdownCheck.MagentoDeployLockdownCheck.evaluate()`
	# @used-by tests/161–180/178.py::T178::t1
	# @used-by tests/161–180/178.py::T178::t2
	# @used-by tests/161–180/178.py::T178::t3
	# @used-by tests/161–180/178.py::T178::t5
	# @used-by tests/1–20/14.py::T14::t11
	# @used-by tests/1–20/14.py::T14::t12
	# @used-by tests/1–20/14.py::T14::t13
	# @used-by tests/1–20/14.py::T14::t16
	# @used-by tests/1–20/14.py::T14::t17
	# @used-by tests/1–20/14.py::T14::t18
	# @used-by tests/1–20/14.py::T14::t5
	# @used-by tests/1–20/14.py::T14::t9
	# @used-by tests/21–40/40.py::T40::t12
	@classmethod
	def classify(cls, command: str, *, invocations: Sequence[Any] | None=None) -> dict[str, Any]:
		# 2026-12-28
		# "Enforce SCOPE-1 gating for privileged magento-deploy flags and setup:db:status classification":
		# https://github.com/dmitry-ai/harness/issues/1158
		pairs, opaque = MagentoDeployInvocationInspector.expand_invocations(command or '', invocations=invocations)
		r: dict[str, Any] = {'blocked': True, 'kind': 'magento_deploy_dynamic_args', 'read_only': False, 'reason': 'Opaque nested subprocess or excessive shell nesting depth blocked; pass literal commands'} if opaque else {'blocked': False, 'kind': 'local_other', 'read_only': True, 'reason': ''}
		if not r['blocked']:
			for src, inv in pairs:
				res = cls.__classify_one(src, inv)
				if None is not res:
					r = res
					if r['blocked']:
						break
		return r
	# 2026-12-28
	# "Enforce SCOPE-1 gating for privileged magento-deploy flags and setup:db:status classification":
	# https://github.com/dmitry-ai/harness/issues/1158
	# @used-by tests/1–20/14.py::T14::t19
	@classmethod
	def extract_magento_deploy_flags(cls, command: str, *, invocations: Sequence[Any] | None=None) -> tuple[str, ...]:
		return MagentoDeployInvocationInspector.inspect_command(command, invocations=invocations)['flags']