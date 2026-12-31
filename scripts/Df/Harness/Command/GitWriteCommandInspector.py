# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# "Enforce dual-layer main-checkout Git mutation guard with lease-bound WorktreeMerger token":
# https://github.com/dmitry-ai/harness/issues/840
from __future__ import annotations
class GitWriteCommandInspector:
	LEASE_TOKEN_ENV = 'HARNESS_MERGER_LEASE_TOKEN'
	ROUTED_MUTATING_SUBCOMMANDS = frozenset({
		'add', 'am', 'apply', 'branch', 'checkout', 'checkout-index', 'cherry-pick', 'clean', 'commit', 'fetch', 'filter-branch', 'merge', 'mv', 'pull', 'push', 'read-tree', 'rebase', 'reset', 'restore', 'revert', 'rm', 'stash', 'switch', 'symbolic-ref', 'tag', 'update-index', 'update-ref',
	})
	__ALWAYS_MUTATING = frozenset({
		'add', 'am', 'apply', 'checkout', 'checkout-index', 'cherry-pick', 'clean', 'commit', 'filter-branch', 'merge', 'mv', 'pull', 'read-tree', 'rebase', 'reset', 'restore', 'revert', 'rm', 'switch', 'update-index', 'update-ref',
	})
	__BRANCH_MUTATING_FLAGS = frozenset({
		'-C', '-D', '-M', '-c', '-d', '-f', '-m', '--copy', '--delete', '--edit-description', '--force', '--move', '--set-upstream-to', '--unset-upstream',
	})
	__BRANCH_READ_FLAGS = frozenset({
		'-a', '-l', '-r', '-v', '-vv', '--all', '--contains', '--list', '--merged', '--no-contains', '--no-merged', '--points-at', '--remotes', '--show-current',
	})
	__CD_CMDS = frozenset({'cd', 'chdir', 'set-location', 'sl'})
	__DIR_OPT_PREFIXES = (('--git-dir=', '--git-dir'), ('--work-tree=', '--work-tree'))
	__DIR_OPTS = frozenset({'-C', '--git-dir', '--work-tree'})
	__ENV_SETTER_CMDS = frozenset({'export', 'new-item', 'set', 'set-content', 'set-item', 'setx'})
	__GIT_ENV_KEYS = ('GIT_DIR', 'GIT_WORK_TREE')
	__POPD_CMDS = frozenset({'pop-location', 'popd'})
	__PUSHD_CMDS = frozenset({'push-location', 'pushd'})
	__PUSH_VALUE_OPTS = frozenset({'-o', '--exec', '--push-option', '--receive-pack', '--recurse-submodules', '--repo'})
	__STASH_READ_OPS = frozenset({'list', 'show'})
	__TAG_MUTATING_FLAGS = frozenset({'-a', '-d', '-f', '-m', '-s', '-u', '--annotate', '--delete', '--force', '--sign'})
	__TAG_READ_FLAGS = frozenset({'-l', '-n', '-v', '--contains', '--list', '--merged', '--no-contains', '--no-merged', '--points-at', '--verify'})
	__VALUE_GLOBAL_OPTS = frozenset({'-C', '-c', '--config-env', '--exec-path', '--git-dir', '--namespace', '--super-prefix', '--work-tree'})
	__WRAPPER_CMDS = frozenset({'&', 'command', 'env', 'exec', 'nohup', 'sudo', 'time'})
	# @used-by :meth:`GitWriteCommandInspector.__collect_segment()`
	@classmethod
	def __apply_cwd_transition(cls, words: list[str], cwd_stack: list[str]) -> None:
		cmd = words[0].lower() if words else ''
		if cmd in cls.__POPD_CMDS and cwd_stack:
			cwd_stack.pop()
		elif cmd in cls.__CD_CMDS or cmd in cls.__PUSHD_CMDS:
			arg = cls.__extract_cd_target(words[1:])
			if arg:
				target = cls.__join_cwd(cwd_stack[-1] if cwd_stack else None, arg)
				if cmd in cls.__PUSHD_CMDS or (not cwd_stack):
					cwd_stack.append(target)
				else:
					cwd_stack[-1] = target
	# @used-by :meth:`GitWriteCommandInspector.__apply_cwd_transition()`
	@staticmethod
	def __extract_cd_target(args: list[str]) -> str:
		r = ''
		for tok in args:
			low = tok.lower()
			if low.startswith(('-path:', '-literalpath:')):
				r = tok.split(':', 1)[1]
				break
			if tok and '/d' != low and (not tok.startswith('-')):
				r = tok
				break
		return r
	# @used-by :meth:`GitWriteCommandInspector.__collect_segment()`
	@classmethod
	def __capture_env_assignments(cls, words: list[str], inherited: dict[str, str]) -> dict[str, str]:
		env_map = dict(inherited)
		for idx, tok in enumerate(words):
			pair = cls.__parse_env_pair(tok, words, idx)
			if None is not pair and pair[0] in cls.__GIT_ENV_KEYS:
				env_map[pair[0]] = pair[1]
		return env_map
	# @used-by :meth:`GitWriteCommandInspector.extract_git_invocations()`
	@classmethod
	def __collect_segment(cls, seg: list, out: list[tuple[list[str], dict[str, str], str | None]], shared_env: dict[str, str], cwd_stack: list[str]) -> None:
		words, nested = ([], [])
		for tok in seg:
			if tok.kind in ('scriptblock', 'subshell'):
				nested.append(tok.value)
			elif 'word' == tok.kind:
				words.append(tok.value)
		seg_env = cls.__capture_env_assignments(words, shared_env)
		if words and (words[0].lower() in cls.__ENV_SETTER_CMDS or cls.__normalize_env_tok(words[0]).startswith('$env:')):
			shared_env.update(seg_env)
		cls.__apply_cwd_transition(words, cwd_stack)
		cur_cwd = cwd_stack[-1] if cwd_stack else None
		for inner in nested:
			out.extend(cls.extract_git_invocations(inner, inherited_env=seg_env, inherited_cwd=cur_cwd))
		git_argv = cls.__strip_to_git_argv(words)
		if None is not git_argv:
			out.append((git_argv, seg_env, cur_cwd))
	# @used-by :meth:`GitWriteCommandInspector.__step_global_opt()`
	@classmethod
	def __extract_dir_opt(cls, tok: str, tokens: list[str] | tuple[str, ...], idx: int) -> tuple[tuple[str, str] | None, int]:
		r: tuple[tuple[str, str] | None, int] = (None, idx)
		if tok in cls.__DIR_OPTS and idx + 1 < len(tokens):
			r = ((tok, tokens[idx + 1]), idx + 2)
		elif tok.startswith('-C') and 2 < len(tok):
			r = (('-C', tok[2:]), idx + 1)
		else:
			for pref, kind in cls.__DIR_OPT_PREFIXES:
				if tok.startswith(pref):
					r = ((kind, tok[len(pref):]), idx + 1)
					break
		return r
	# @used-by :meth:`GitWriteCommandInspector.extract_push_local_target()`
	@classmethod
	def __extract_push_remote(cls, rest: list[str] | tuple[str, ...]) -> str:
		r, idx, n = ('', 0, len(rest))
		while idx < n:
			tok = str(rest[idx])
			if '--' == tok:
				r = str(rest[idx + 1]) if idx + 1 < n else ''
				break
			if tok.startswith('--repo=') or ('--repo' == tok and idx + 1 < n):
				r = tok[7:] if tok.startswith('--repo=') else str(rest[idx + 1])
				break
			if tok in cls.__PUSH_VALUE_OPTS and idx + 1 < n:
				idx += 2
			elif tok.startswith('-'):
				idx += 1
			else:
				r = tok
				break
		return r
	# @used-by :meth:`GitWriteCommandInspector.is_mutating_argv()`
	@classmethod
	def __is_mutating_branch(cls, rest: list[str] | tuple[str, ...]) -> bool:
		has_mut = any((t in cls.__BRANCH_MUTATING_FLAGS or t.startswith('--set-upstream-to=') for t in rest))
		has_read = any((t in cls.__BRANCH_READ_FLAGS or t.startswith(('--contains=', '--format=', '--merged=', '--no-merged=', '--points-at=', '--sort=')) for t in rest))
		pos = [t for t in rest if t and (not t.startswith('-'))]
		return has_mut or ((not has_read) and bool(pos))
	# @used-by :meth:`GitWriteCommandInspector.is_mutating_argv()`
	@staticmethod
	def __is_mutating_fetch(rest: list[str] | tuple[str, ...]) -> bool:
		r = False
		for tok in rest:
			if tok and (not tok.startswith('-')) and (':' in tok):
				is_url = tok.startswith(('file://', 'git://', 'http://', 'https://', 'ssh://'))
				is_win_drive = 2 <= len(tok) and tok[0].isalpha() and ':' == tok[1]
				if (not is_url) and (not is_win_drive):
					r = True
					break
		return r
	# @used-by :meth:`GitWriteCommandInspector.is_mutating_argv()`
	@classmethod
	def __is_mutating_push(cls, rest: list[str] | tuple[str, ...]) -> bool:
		return None is not cls.extract_push_local_target(rest)
	# @used-by :meth:`GitWriteCommandInspector.is_mutating_argv()`
	@classmethod
	def __is_mutating_stash(cls, rest: list[str] | tuple[str, ...]) -> bool:
		return (not rest) or str(rest[0]).lower() not in cls.__STASH_READ_OPS
	# @used-by :meth:`GitWriteCommandInspector.is_mutating_argv()`
	@staticmethod
	def __is_mutating_symbolic_ref(rest: list[str] | tuple[str, ...]) -> bool:
		has_del = any(('--delete' == t or (t.startswith('-') and (not t.startswith('--')) and 'd' in t[1:]) for t in rest))
		pos = [t for t in rest if t and (not t.startswith('-'))]
		return has_del or 2 <= len(pos)
	# @used-by :meth:`GitWriteCommandInspector.is_mutating_argv()`
	@classmethod
	def __is_mutating_tag(cls, rest: list[str] | tuple[str, ...]) -> bool:
		has_mut = any((t in cls.__TAG_MUTATING_FLAGS or t.startswith(('-m', '--message=')) for t in rest))
		has_read = any((t in cls.__TAG_READ_FLAGS or t.startswith(('--contains=', '--format=', '--list', '--points-at=', '--sort=')) for t in rest))
		pos = [t for t in rest if t and (not t.startswith('-'))]
		return has_mut or ((not has_read) and bool(pos))
	# @used-by :meth:`GitWriteCommandInspector.__strip_to_git_argv()`
	@classmethod
	def __is_wrapper_prefix(cls, tok: str) -> bool:
		low = tok.lower()
		is_assign = '=' in tok and (not tok.startswith('-')) and (not low.endswith(('.exe', '.cmd', '.bat')))
		return low in cls.__WRAPPER_CMDS or is_assign or low.startswith('$env:')
	# @used-by :meth:`GitWriteCommandInspector.__apply_cwd_transition()`
	@staticmethod
	def __join_cwd(base: str | None, target: str) -> str:
		is_abs = target.startswith(('/', '\\')) or (2 <= len(target) and target[0].isalpha() and ':' == target[1])
		return target if is_abs or (not base) else f"{base.rstrip('/\\')}/{target}"
	# @used-by :meth:`GitWriteCommandInspector.__collect_segment()`
	# @used-by :meth:`GitWriteCommandInspector.__parse_env_pair()`
	# @used-by :meth:`GitWriteCommandInspector.__words_assign_lease_token()`
	@staticmethod
	def __normalize_env_tok(tok: str) -> str:
		low = tok.lower()
		if low.startswith('${env:') and '}' in low:
			low = '$env:' + low[6:].replace('}', '', 1)
		if low.startswith('env:\\') or low.startswith('env:/'):
			low = 'env:' + low[5:]
		return low
	# @used-by :meth:`GitWriteCommandInspector.__capture_env_assignments()`
	@classmethod
	def __parse_env_pair(cls, tok: str, words: list[str], idx: int) -> tuple[str, str] | None:
		r: tuple[str, str] | None = None
		norm = cls.__normalize_env_tok(tok)
		if norm.startswith('$env:') and '=' in norm:
			r = (norm[5:].split('=', 1)[0].upper(), tok.split('=', 1)[1])
		elif norm.startswith('$env:') and idx + 2 < len(words) and '=' == words[idx + 1]:
			r = (norm[5:].upper(), words[idx + 2])
		elif norm.startswith('env:') and idx + 1 < len(words):
			val_idx = idx + 2 if '-value' == words[idx + 1].lower() and idx + 2 < len(words) else idx + 1
			r = (norm[4:].upper(), words[val_idx])
		elif '=' in tok and (not tok.startswith('-')):
			k, v = tok.split('=', 1)
			r = (k.upper(), v)
		return r
	# @used-by :meth:`GitWriteCommandInspector.has_lease_token_injection()`
	@classmethod
	def __segment_assigns_lease_token(cls, seg: list) -> bool:
		r, key, words = (False, cls.LEASE_TOKEN_ENV.lower(), [])
		for tok in seg:
			if tok.kind in ('scriptblock', 'subshell') and cls.has_lease_token_injection(tok.value):
				r = True
				break
			if 'word' == tok.kind:
				words.append(tok.value)
		if (not r) and words:
			r = cls.__words_assign_lease_token(words, key)
		return r
	# @used-by :meth:`GitWriteCommandInspector.parse_git_argv()`
	@classmethod
	def __step_global_opt(cls, tokens: list[str] | tuple[str, ...], idx: int) -> tuple[int, tuple[str, str] | None, int | None, bool]:
		tok = tokens[idx]
		dir_opt, nxt = cls.__extract_dir_opt(tok, tokens, idx)
		if None is not dir_opt:
			r = (nxt, dir_opt, None, False)
		elif '--' == tok:
			r = (idx, None, None, True)
		elif tok in cls.__VALUE_GLOBAL_OPTS:
			r = (idx + 2, None, None, False)
		elif tok.startswith('-'):
			r = (idx + 1, None, None, False)
		else:
			r = (idx, None, idx, True)
		return r
	# @used-by :meth:`GitWriteCommandInspector.__collect_segment()`
	@classmethod
	def __strip_to_git_argv(cls, words: list[str]) -> list[str] | None:
		idx = 0
		while idx < len(words) and cls.__is_wrapper_prefix(words[idx]):
			idx += 1
		r: list[str] | None = None
		if idx < len(words):
			exe = words[idx].replace('\\', '/').rsplit('/', 1)[-1].lower()
			if exe in ('git', 'git.cmd', 'git.exe'):
				r = words[idx + 1:]
		return r
	# @used-by :meth:`GitWriteCommandInspector.__segment_assigns_lease_token()`
	@classmethod
	def __words_assign_lease_token(cls, words: list[str], key: str) -> bool:
		lows = [cls.__normalize_env_tok(w) for w in words]
		r = any((w.startswith(f'{key}=') or w.startswith(f'$env:{key}=') or ('setenvironmentvariable' in w and key in ' '.join(lows)) for w in lows))
		if not r:
			r = any((f'$env:{key}' == lows[i] and i + 1 < len(lows) and '=' == lows[i + 1] for i in range(len(lows))))
		if (not r) and lows[0] in cls.__ENV_SETTER_CMDS:
			r = any((key == w or w.startswith(f'{key}=') or f'env:{key}' == w or f'$env:{key}' == w for w in lows[1:]))
		return r
	# @used-by :meth:`Df.Harness.Cli.GitShim.GitShim.__resolve_guarded_worktree_remove()`
	# @used-by :meth:`Df.Harness.Cli.GitShim.GitShim.__verify_mutating()`
	@classmethod
	def expand_attached_global_opts(cls, argv: list[str] | tuple[str, ...]) -> list[str]:
		tokens = list(argv)
		sub_idx, _ = cls.parse_git_argv(tokens)
		limit = len(tokens) if None is sub_idx else sub_idx
		out: list[str] = []
		for tok in tokens[:limit]:
			if tok.startswith('-C') and 2 < len(tok):
				out.extend(['-C', tok[2:]])
			elif tok.startswith('--git-dir='):
				out.extend(['--git-dir', tok[10:]])
			elif tok.startswith('--work-tree='):
				out.extend(['--work-tree', tok[12:]])
			else:
				out.append(tok)
		out.extend(tokens[limit:])
		return out
	# @used-by :meth:`Df.Harness.Gate.LandedRepoResolutionSpecification.LandedRepoResolutionSpecification.__legacy_v0_base_cwd()`
	# @used-by :meth:`Df.Harness.Gate.MainCheckoutGitMutationGate.MainCheckoutGitMutationGate.__check_mutating_git()`
	# @used-by :meth:`Df.Harness.Git.MainCheckoutMutationSpecification.MainCheckoutMutationSpecification.__is_unparsed_env_seg()`
	# @used-by :meth:`Df.Harness.Git.MainCheckoutMutationSpecification.MainCheckoutMutationSpecification.extract_mutating_target_paths()`
	# @used-by :meth:`Df.Harness.Git.TagImmutabilitySpecification.TagImmutabilitySpecification.command_violation()`
	# @used-by :meth:`GitWriteCommandInspector.__collect_segment()`
	@classmethod
	def extract_git_invocations(cls, cmd: str, *, inherited_env: dict[str, str] | None=None, inherited_cwd: str | None=None) -> list[tuple[list[str], dict[str, str], str | None]]:
		out: list[tuple[list[str], dict[str, str], str | None]] = []
		shared_env = dict(inherited_env or {})
		cwd_stack = [inherited_cwd] if inherited_cwd else []
		if str(cmd or '').strip():
			from Df.Harness.Command.ShellLexer import ShellLexer
			for seg in ShellLexer(cmd).split_token_segments():
				cls.__collect_segment(seg, out, shared_env, cwd_stack)
		return out
	# @used-by :meth:`Df.Harness.Git.MainCheckoutMutationSpecification.MainCheckoutMutationSpecification.__extract_inv_target_paths()`
	# @used-by :meth:`Df.Harness.Git.MainCheckoutMutationSpecification.MainCheckoutMutationSpecification.check_argv()`
	# @used-by :meth:`GitWriteCommandInspector.__is_mutating_push()`
	@classmethod
	def extract_push_local_target(cls, rest: list[str] | tuple[str, ...]) -> str | None:
		remote = cls.__extract_push_remote(rest)
		r: str | None = None
		if remote:
			if remote.lower().startswith('file://'):
				raw = remote[7:]
				if raw.lower().startswith('localhost/'):
					raw = raw[9:]
				r = raw[1:] if 3 <= len(raw) and '/' == raw[0] and raw[1].isalpha() and ':' == raw[2] else raw
			else:
				is_win_drive = 2 <= len(remote) and remote[0].isalpha() and ':' == remote[1]
				has_sep = ('/' in remote or '\\' in remote) and '://' not in remote and (is_win_drive or ':' not in remote.split('/', 1)[0])
				if remote in ('.', '..', '.git') or is_win_drive or has_sep:
					r = remote
		return r
	# @used-by :meth:`Df.Harness.Gate.MainCheckoutGitMutationGate.MainCheckoutGitMutationGate.check()`
	# @used-by :meth:`Df.Harness.Git.MainCheckoutMutationSpecification.MainCheckoutMutationSpecification.extract_mutating_target_paths()`
	# @used-by :meth:`GitWriteCommandInspector.__segment_assigns_lease_token()`
	@classmethod
	def has_lease_token_injection(cls, cmd: str) -> bool:
		r = False
		if cls.LEASE_TOKEN_ENV.lower() in str(cmd or '').lower():
			from Df.Harness.Command.ShellLexer import ShellLexer
			r = any((cls.__segment_assigns_lease_token(seg) for seg in ShellLexer(cmd).split_token_segments()))
		return r
	# @used-by :meth:`Df.Harness.Gate.MainCheckoutGitMutationGate.MainCheckoutGitMutationGate.__check_mutating_git()`
	# @used-by :meth:`Df.Harness.Git.MainCheckoutMutationSpecification.MainCheckoutMutationSpecification.check_argv()`
	# @used-by :meth:`Df.Harness.Git.MainCheckoutMutationSpecification.MainCheckoutMutationSpecification.extract_mutating_target_paths()`
	@classmethod
	def is_mutating_argv(cls, argv: list[str] | tuple[str, ...]) -> bool:
		norm = cls.normalize_git_argv(argv)
		sub_idx, _ = cls.parse_git_argv(norm)
		r = False
		if None is not sub_idx:
			sub, rest = (str(norm[sub_idx]).lower(), norm[sub_idx + 1:])
			checkers = {'branch': cls.__is_mutating_branch, 'fetch': cls.__is_mutating_fetch, 'push': cls.__is_mutating_push, 'stash': cls.__is_mutating_stash, 'symbolic-ref': cls.__is_mutating_symbolic_ref, 'tag': cls.__is_mutating_tag}
			r = True if sub in cls.__ALWAYS_MUTATING else (checkers[sub](rest) if sub in checkers else False)
		return r
	# @used-by :meth:`Df.Harness.Gate.LandedRepoResolutionSpecification.LandedRepoResolutionSpecification.__legacy_v0_base_cwd()`
	# @used-by :meth:`Df.Harness.Git.MainCheckoutMutationSpecification.MainCheckoutMutationSpecification.__extract_inv_target_paths()`
	# @used-by :meth:`Df.Harness.Git.MainCheckoutMutationSpecification.MainCheckoutMutationSpecification.check_argv()`
	# @used-by :meth:`Df.Harness.Git.PushValidator.PushValidator.validate()`
	# @used-by :meth:`Df.Harness.Git.TagImmutabilitySpecification.TagImmutabilitySpecification.__resolve_invocation_repo()`
	# @used-by :meth:`Df.Harness.Git.TagImmutabilitySpecification.TagImmutabilitySpecification.argv_violation()`
	# @used-by :meth:`GitWriteCommandInspector.is_mutating_argv()`
	@staticmethod
	def normalize_git_argv(argv: list[str] | tuple[str, ...]) -> list[str]:
		tokens = [str(t) for t in argv]
		if tokens:
			exe = tokens[0].replace('\\', '/').rsplit('/', 1)[-1].lower()
			if exe in ('git', 'git.cmd', 'git.exe'):
				tokens = tokens[1:]
		return tokens
	# @used-by :meth:`Df.Harness.Cli.GitShim.GitShim.__prepare()`
	# @used-by :meth:`Df.Harness.Cli.GitShim.GitShim.__resolve_guarded_worktree_remove()`
	# @used-by :meth:`Df.Harness.Gate.LandedRepoResolutionSpecification.LandedRepoResolutionSpecification.__legacy_v0_base_cwd()`
	# @used-by :meth:`Df.Harness.Gate.UnresolvedActionLedger.UnresolvedActionLedger.__extract_git_repo()`
	# @used-by :meth:`Df.Harness.Gate.UnresolvedActionLedger.UnresolvedActionLedger.__git_subcommand()`
	# @used-by :meth:`Df.Harness.Git.MainCheckoutMutationSpecification.MainCheckoutMutationSpecification.__extract_inv_target_paths()`
	# @used-by :meth:`Df.Harness.Git.MainCheckoutMutationSpecification.MainCheckoutMutationSpecification.check_argv()`
	# @used-by :meth:`Df.Harness.Git.PushValidator.PushValidator.__verify_tag_immutability()`
	# @used-by :meth:`Df.Harness.Git.PushValidator.PushValidator.validate()`
	# @used-by :meth:`Df.Harness.Git.TagImmutabilitySpecification.TagImmutabilitySpecification.__resolve_invocation_repo()`
	# @used-by :meth:`Df.Harness.Git.TagImmutabilitySpecification.TagImmutabilitySpecification.argv_violation()`
	# @used-by :meth:`Df.Harness.Grounding.CommandHygieneAuditSpecification.CommandHygieneAuditSpecification.__inv_signature()`
	# @used-by :meth:`Df.Harness.Perf.CommandIncidentClassifier.CommandIncidentClassifier.__is_benign_exit1_inv()`
	# @used-by :meth:`GitWriteCommandInspector.expand_attached_global_opts()`
	# @used-by :meth:`GitWriteCommandInspector.is_mutating_argv()`
	@classmethod
	def parse_git_argv(cls, argv: list[str] | tuple[str, ...]) -> tuple[int | None, tuple[tuple[str, str], ...]]:
		tokens = list(argv)
		idx, sub_idx, dirs = (0, None, [])
		while idx < len(tokens):
			idx, dir_opt, sub_idx, stop = cls.__step_global_opt(tokens, idx)
			if None is not dir_opt:
				dirs.append(dir_opt)
			if stop:
				break
		return (sub_idx, tuple(dirs))