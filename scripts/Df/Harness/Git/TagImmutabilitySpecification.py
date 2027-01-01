# 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any
from Df.Harness.Aspect.HarnessGateSpecs import HarnessGateSpecs
from Df.Harness.Command.GitWriteCommandInspector import GitWriteCommandInspector
from Df.Harness.Git.LocalTagRefReader import LocalTagRefReader
# 2026-12-31
# "Enforce Git tag immutability across Harness Git enforcement planes":
# https://github.com/dmitry-ai/harness/issues/1529
class TagImmutabilitySpecification:
	ASPECT_ID = HarnessGateSpecs.TAG_IMMUTABILITY_ASPECT_ID
	VERIFIED_WRITE_SUBCOMMANDS = frozenset({'cherry-pick', 'commit', 'filter-branch', 'merge', 'push', 'rebase', 'tag', 'update-ref'})
	ZERO_OID = '0' * 40
	# 2026-12-31 "Scope git.tag_immutability strictly to published remote tags":
	# https://github.com/dmitry-ai/harness/issues/1557
	__PUSH_BOOL_FLAGS = {'--follow-tags': 'has_tags', '--mirror': 'has_mirror', '--no-verify': 'has_no_verify', '--tags': 'has_tags'}
	__PUSH_DESTRUCTIVE_FLAGS = frozenset({'-d', '-f', '--delete', '--force', '--prune'})
	__PUSH_VALUE_OPTS = frozenset({'-o', '--exec', '--push-option', '--receive-pack', '--recurse-submodules', '--repo'})
	__TAG_DESTRUCTIVE_FLAGS = frozenset({'-d', '-f', '--delete', '--force'})
	__TAG_VALUE_OPTS = frozenset({'-F', '-m', '-n', '-u', '--cleanup', '--contains', '--file', '--format', '--local-user', '--merged', '--message', '--no-contains', '--no-merged', '--points-at', '--sort'})
	# 2026-12-31 "Scope git.tag_immutability strictly to published remote tags":
	# https://github.com/dmitry-ai/harness/issues/1557
	# @used-by :meth:`TagImmutabilitySpecification.verify_local_tag_mutation()`
	@classmethod
	def __extract_tag_mutation(cls, rest: Sequence[str]) -> tuple[bool, list[str]]:
		is_dest, is_del, end_opts, idx, pos = (False, False, False, 0, [])
		while idx < len(rest):
			tok = str(rest[idx])
			if (not end_opts) and '--' == tok:
				end_opts, idx = (True, idx + 1)
			elif (not end_opts) and tok.startswith('-'):
				if tok in cls.__TAG_DESTRUCTIVE_FLAGS or cls.__has_short_flag(tok, 'df', 'Fmnu'):
					is_dest = True
					is_del = is_del or (tok in ('-d', '--delete') or cls.__has_short_flag(tok, 'd', 'Fmnu'))
				takes_val = tok in cls.__TAG_VALUE_OPTS or cls.__short_takes_next(tok, 'Fmu')
				idx += 2 if takes_val and idx + 1 < len(rest) else 1
			else:
				pos.append(tok)
				idx += 1
		return (is_dest, pos if is_del else pos[:1])
	# 2026-12-31 "Scope git.tag_immutability strictly to published remote tags":
	# https://github.com/dmitry-ai/harness/issues/1557
	# @used-by :meth:`TagImmutabilitySpecification.__resolve_invocation_repo()`
	@staticmethod
	def __find_git_root(start: Path | None) -> Path | None:
		r: Path | None = None
		if None is not start:
			for anc in (start, *start.parents):
				if (anc / '.git').exists() or ((anc / 'HEAD').is_file() and (anc / 'refs').is_dir()):
					r = anc
					break
		return r
	# 2026-12-31
	# "Enforce Git tag immutability across Harness Git enforcement planes":
	# https://github.com/dmitry-ai/harness/issues/1529
	# @used-by :meth:`TagImmutabilitySpecification.__extract_tag_mutation()`
	# @used-by :meth:`TagImmutabilitySpecification.__is_push_dest_flag()`
	@staticmethod
	def __has_short_flag(tok: str, chars: str, stop_chars: str) -> bool:
		r = False
		if tok.startswith('-') and (not tok.startswith('--')) and 1 < len(tok):
			for ch in tok[1:]:
				if ch in stop_chars:
					break
				if ch in chars:
					r = True
					break
		return r
	# 2026-12-31 "Scope git.tag_immutability strictly to published remote tags":
	# https://github.com/dmitry-ai/harness/issues/1557
	# @used-by :meth:`TagImmutabilitySpecification.__refspec_targets_tag()`
	@staticmethod
	def __is_local_tag(repo: Path | None, name: str) -> bool:
		r = False
		if None is not repo and name and 'HEAD' != name and (not name.startswith(('refs/heads/', 'refs/remotes/'))):
			oid, needs_pack = LocalTagRefReader.resolve_tag_oid(repo, name)
			r = None is not oid or needs_pack
		return r
	# 2026-12-31 "Scope git.tag_immutability strictly to published remote tags":
	# https://github.com/dmitry-ai/harness/issues/1557
	# @used-by :meth:`TagImmutabilitySpecification.__step_push_token()`
	@classmethod
	def __is_push_dest_flag(cls, tok: str) -> bool:
		return tok in cls.__PUSH_DESTRUCTIVE_FLAGS or tok.startswith(('--force-with-lease', '--force-if-includes')) or cls.__has_short_flag(tok, 'df', 'o')
	# 2026-12-31 "Scope git.tag_immutability strictly to published remote tags":
	# https://github.com/dmitry-ai/harness/issues/1557
	# @used-by :meth:`TagImmutabilitySpecification.__push_violation()`
	@classmethod
	def __parse_push_flags(cls, rest: Sequence[str]) -> dict[str, Any]:
		st: dict[str, Any] = {'dest_flags': [], 'end_opts': False, 'has_mirror': False, 'has_no_verify': False, 'has_remote': False, 'has_tags': False, 'specs': []}
		idx = 0
		while idx < len(rest):
			idx = cls.__step_push_token(rest, idx, st)
		return st
	# 2026-12-31 "Scope git.tag_immutability strictly to published remote tags":
	# https://github.com/dmitry-ai/harness/issues/1557
	# @used-by :meth:`TagImmutabilitySpecification.verify_local_tag_mutation()`
	@staticmethod
	def __probe_origin_tag(repo: Path, tag_name: str) -> tuple[str | None, bool]:
		from Df.Harness.Git.ReleaseTagPublisher import ReleaseTagPublisher
		return ReleaseTagPublisher.probe_pushed_tag_sha(repo, tag_name)
	# 2026-12-31
	# "Enforce Git tag immutability across Harness Git enforcement planes":
	# https://github.com/dmitry-ai/harness/issues/1529
	# @used-by :meth:`TagImmutabilitySpecification.argv_violation()`
	@classmethod
	def __push_violation(cls, rest: Sequence[str], repo: Path | None=None) -> str | None:
		# 2026-12-31 "Scope git.tag_immutability strictly to published remote tags":
		# https://github.com/dmitry-ai/harness/issues/1557
		st = cls.__parse_push_flags(rest)
		tag_specs = [sp for sp in st['specs'] if cls.__refspec_targets_tag(sp, repo)]
		bad_spec = next((sp for sp in tag_specs if sp.startswith((':', '+'))), None)
		if st['has_mirror']:
			r: str | None = f"EXEC-5 / {cls.ASPECT_ID}: Destructive git push flag '--mirror' is prohibited; published tags are immutable."
		elif st['has_no_verify']:
			r = f"EXEC-5 / {cls.ASPECT_ID}: git push '--no-verify' is prohibited because it bypasses pre-push tag immutability enforcement."
		elif st['dest_flags'] and (st['has_tags'] or tag_specs):
			r = f"EXEC-5 / {cls.ASPECT_ID}: Destructive git push flag {st['dest_flags'][0]!r} targeting tags is prohibited; published tags are immutable."
		elif None is not bad_spec:
			r = f'EXEC-5 / {cls.ASPECT_ID}: Destructive git push refspec {bad_spec!r} targeting tags is prohibited; published tags are immutable.'
		else:
			r = None
		return r
	# 2026-12-31 "Scope git.tag_immutability strictly to published remote tags":
	# https://github.com/dmitry-ai/harness/issues/1557
	# @used-by :meth:`TagImmutabilitySpecification.__push_violation()`
	@classmethod
	def __refspec_targets_tag(cls, spec: str, repo: Path | None) -> bool:
		clean = spec.lstrip('+')
		src, sep, dst = clean.partition(':')
		if sep:
			if dst.startswith(('refs/heads/', 'refs/remotes/')):
				r = False
			elif dst.startswith('refs/tags/') or src.startswith('refs/tags/'):
				r = True
			else:
				r = cls.__is_local_tag(repo, dst) or cls.__is_local_tag(repo, src)
		elif clean.startswith(('refs/heads/', 'refs/remotes/')):
			r = False
		elif clean.startswith('refs/tags/'):
			r = True
		else:
			r = cls.__is_local_tag(repo, clean)
		return r
	# 2026-12-31 "Scope git.tag_immutability strictly to published remote tags":
	# https://github.com/dmitry-ai/harness/issues/1557
	# @used-by :meth:`TagImmutabilitySpecification.command_violation()`
	@classmethod
	def __resolve_invocation_repo(cls, argv: Sequence[str], env_map: dict[str, str], inv_cwd: str | None, base_cwd: Path | str | None) -> Path | None:
		cur = cls.__safe_path(str(base_cwd), None) if base_cwd else cls.__safe_path(str(Path.cwd()), None)
		if inv_cwd:
			cur = cls.__safe_path(inv_cwd, cur) or cur
		git_dir = cls.__safe_path(env_map['GIT_DIR'], cur) if env_map.get('GIT_DIR') else None
		_, dirs = GitWriteCommandInspector.parse_git_argv(GitWriteCommandInspector.normalize_git_argv(argv))
		for kind, val in dirs:
			if '-C' == kind and val:
				cur = cls.__safe_path(val, cur) or cur
			elif '--git-dir' == kind and val:
				git_dir = cls.__safe_path(val, cur)
		return cls.__find_git_root(git_dir) if None is not git_dir else cls.__find_git_root(cur)
	# 2026-12-31
	# "Enforce Git tag immutability across Harness Git enforcement planes":
	# https://github.com/dmitry-ai/harness/issues/1529
	# @used-by :meth:`TagImmutabilitySpecification.is_waived()`
	@staticmethod
	def __resolve_policy(payload: dict[str, Any] | None, repo: Path | str | None) -> Any:
		from Df.Harness.Aspect.StageAdapter import StageAdapter
		if isinstance(payload, dict):
			r = StageAdapter.resolve_policy_for_pre_tool(payload)
		elif None is not repo:
			r = StageAdapter.resolve_live_policy(repo)
		else:
			r = None
		return r
	# 2026-12-31 "Scope git.tag_immutability strictly to published remote tags":
	# https://github.com/dmitry-ai/harness/issues/1557
	# @used-by :meth:`TagImmutabilitySpecification.__resolve_invocation_repo()`
	@staticmethod
	def __safe_path(raw: str, base: Path | None) -> Path | None:
		from Df.Harness.Git.HostPathNormalizer import HostPathNormalizer
		r: Path | None = None
		try:
			p = HostPathNormalizer(raw).normalize()
			r = (p if p.is_absolute() or None is base else base / p).resolve()
		except (OSError, ValueError):
			r = None
		return r
	# 2026-12-31 "Scope git.tag_immutability strictly to published remote tags":
	# https://github.com/dmitry-ai/harness/issues/1557
	# @used-by :meth:`TagImmutabilitySpecification.__extract_tag_mutation()`
	@staticmethod
	def __short_takes_next(tok: str, value_chars: str) -> bool:
		r = False
		if tok.startswith('-') and (not tok.startswith('--')) and 1 < len(tok):
			for i, ch in enumerate(tok[1:], start=1):
				if ch in value_chars:
					r = len(tok) - 1 == i
					break
		return r
	# 2026-12-31 "Scope git.tag_immutability strictly to published remote tags":
	# https://github.com/dmitry-ai/harness/issues/1557
	# @used-by :meth:`TagImmutabilitySpecification.__parse_push_flags()`
	@classmethod
	def __step_push_token(cls, rest: Sequence[str], idx: int, st: dict[str, Any]) -> int:
		tok, nxt = (str(rest[idx]), idx + 1)
		if st['end_opts'] or (not tok.startswith('-')):
			st['specs'].append(tok) if st['has_remote'] else st.__setitem__('has_remote', True)
		elif '--' == tok:
			st['end_opts'] = True
		elif tok in cls.__PUSH_VALUE_OPTS and idx + 1 < len(rest):
			st['has_remote'] = st['has_remote'] or '--repo' == tok
			nxt = idx + 2
		elif tok in cls.__PUSH_BOOL_FLAGS or tok.startswith('--repo='):
			st[cls.__PUSH_BOOL_FLAGS.get(tok, 'has_remote')] = True
		elif cls.__is_push_dest_flag(tok):
			st['dest_flags'].append(tok)
		return nxt
	# 2026-12-31
	# "Enforce Git tag immutability across Harness Git enforcement planes":
	# https://github.com/dmitry-ai/harness/issues/1529
	# @used-by :meth:`TagImmutabilitySpecification.argv_violation()`
	@classmethod
	def __update_ref_violation(cls, rest: Sequence[str]) -> str | None:
		r, end_opts = (None, False)
		for raw in rest:
			tok = str(raw)
			if (not end_opts) and '--' == tok:
				end_opts = True
			elif ((not end_opts) and '--stdin' == tok) or tok.startswith('refs/tags/'):
				r = f'EXEC-5 / {cls.ASPECT_ID}: Mutating or deleting tags via git update-ref ({tok}) is prohibited; published tags are immutable.'
				break
		return r
	# 2026-12-31
	# "Enforce Git tag immutability across Harness Git enforcement planes":
	# https://github.com/dmitry-ai/harness/issues/1529
	# @used-by :meth:`Df.Harness.Git.PushValidator.PushValidator.__verify_tag_immutability()`
	# @used-by :meth:`TagImmutabilitySpecification.command_violation()`
	# @used-by tests/221–240/223.py::T223::t2
	@classmethod
	def argv_violation(cls, argv: Sequence[str], *, subcommand: str | None=None, repo: Path | None=None) -> str | None:
		norm = GitWriteCommandInspector.normalize_git_argv(argv)
		sub_idx, _ = GitWriteCommandInspector.parse_git_argv(norm)
		sub = subcommand.lower() if None is not subcommand else (str(norm[sub_idx]).lower() if None is not sub_idx else '')
		rest = norm[sub_idx + 1:] if None is not sub_idx else norm
		# 2026-12-31 "Scope git.tag_immutability strictly to published remote tags":
		# https://github.com/dmitry-ai/harness/issues/1557
		if 'update-ref' == sub:
			r = cls.__update_ref_violation(rest)
		elif 'push' == sub:
			r = cls.__push_violation(rest, repo=repo)
		else:
			r = None
		return r
	# 2026-12-31
	# "Enforce Git tag immutability across Harness Git enforcement planes":
	# https://github.com/dmitry-ai/harness/issues/1529
	# @used-by :meth:`Df.Harness.Gate.TagImmutabilityGate.TagImmutabilityGate.check()`
	# @used-by tests/221–240/223.py::T223::t5
	@classmethod
	def command_violation(cls, cmd: str, *, cwd: Path | str | None=None) -> str | None:
		r: str | None = None
		if 'git' in (cmd or '').lower():
			from Df.Harness.Command.CommandParser import CommandParser
			# 2026-12-31 "Scope git.tag_immutability strictly to published remote tags":
			# https://github.com/dmitry-ai/harness/issues/1557
			for argv, env_map, inv_cwd in GitWriteCommandInspector.extract_git_invocations(CommandParser.expand_local_vars(cmd)):
				eff_repo = cls.__resolve_invocation_repo(argv, env_map, inv_cwd, cwd)
				if None is not (err := cls.argv_violation(argv, repo=eff_repo)):
					r = err
					break
		return r
	# 2026-12-31
	# "Enforce Git tag immutability across Harness Git enforcement planes":
	# https://github.com/dmitry-ai/harness/issues/1529
	# @used-by :meth:`Df.Harness.Git.HookRunner.HookRunner.__check_pre_push()`
	# @used-by :meth:`Df.Harness.Git.PushValidator.PushValidator.__validate_write_subcommand()`
	# @used-by :meth:`Df.Harness.Git.PushValidator.PushValidator.__verify_tag_immutability()`
	# @used-by tests/221–240/223.py::T223::t5
	@classmethod
	def is_waived(cls, *, policy: Any=None, payload: dict[str, Any] | None=None, repo: Path | str | None=None) -> bool:
		pol = policy if None is not policy else cls.__resolve_policy(payload, repo)
		eff = pol.without_intrinsic_freestyle() if None is not pol and hasattr(pol, 'without_intrinsic_freestyle') else pol
		return False if None is eff else bool(eff.is_unrestricted_cli() or eff.grants_aspect(cls.ASPECT_ID, 'shell') or eff.grants_aspect(cls.ASPECT_ID, 'any'))
	# 2026-12-31 "Scope git.tag_immutability strictly to published remote tags":
	# https://github.com/dmitry-ai/harness/issues/1557
	# @used-by :meth:`Df.Harness.Git.PushValidator.PushValidator.__verify_tag_immutability()`
	# @used-by tests/221–240/223.py::T223::t4
	# @used-by tests/221–240/223.py::T223::t8
	@classmethod
	def verify_local_tag_mutation(cls, repo: Path, rest: Sequence[str], *, probe_fn: Callable[[Path, str], tuple[str | None, bool]] | None=None) -> str | None:
		is_dest, names = cls.__extract_tag_mutation(rest)
		r: str | None = None
		if is_dest and (not names):
			r = f'EXEC-5 / {cls.ASPECT_ID}: Destructive git tag mutation without a resolvable tag name is prohibited; published tags are immutable.'
		elif is_dest:
			probe = probe_fn if None is not probe_fn else cls.__probe_origin_tag
			resolved = Path(repo).resolve()
			for tag_name in names:
				rem_sha, probe_ok = probe(resolved, tag_name)
				if not probe_ok:
					r = f'EXEC-5 / {cls.ASPECT_ID}: Unable to verify whether tag refs/tags/{tag_name} is published on origin; failing closed to protect published tags.'
					break
				if None is not rem_sha:
					r = f'EXEC-5 / {cls.ASPECT_ID}: Tag refs/tags/{tag_name} is already published on origin ({rem_sha[:12]}); deleting or force-updating published tags is prohibited.'
					break
		return r
	# 2026-12-31
	# "Enforce Git tag immutability across Harness Git enforcement planes":
	# https://github.com/dmitry-ai/harness/issues/1529
	# @used-by :meth:`Df.Harness.Git.HookRunner.HookRunner.__check_pre_push()`
	# @used-by tests/221–240/223.py::T223::t3
	@classmethod
	def verify_pre_push_lines(cls, lines: Sequence[str] | None) -> str | None:
		r: str | None = None
		for raw in lines or ():
			parts = str(raw).strip().split()
			if 4 == len(parts) and parts[2].startswith('refs/tags/'):
				loc_ref, loc_oid, rem_ref, rem_oid = parts
				if cls.ZERO_OID == loc_oid or '(delete)' == loc_ref:
					r = f'EXEC-5 / {cls.ASPECT_ID}: Deleting remote tag {rem_ref} via git push is prohibited; published tags are immutable.'
					break
				if cls.ZERO_OID != rem_oid and rem_oid.lower() != loc_oid.lower():
					r = f'EXEC-5 / {cls.ASPECT_ID}: Overwriting existing remote tag {rem_ref} ({rem_oid[:12]} -> {loc_oid[:12]}) is prohibited; published tags are immutable.'
					break
		return r