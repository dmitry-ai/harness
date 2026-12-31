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
	__HEX_CHARS = frozenset('0123456789abcdefABCDEF')
	__PUSH_DESTRUCTIVE_FLAGS = frozenset({'-d', '-f', '--delete', '--force', '--mirror', '--prune'})
	__PUSH_VALUE_OPTS = frozenset({'-o', '--exec', '--push-option', '--receive-pack', '--recurse-submodules', '--repo'})
	__TAG_DESTRUCTIVE_FLAGS = frozenset({'-d', '-f', '--delete', '--force'})
	__TAG_VALUE_OPTS = frozenset({'-F', '-m', '-n', '-u', '--cleanup', '--contains', '--file', '--format', '--local-user', '--merged', '--message', '--no-contains', '--no-merged', '--points-at', '--sort'})
	# 2026-12-31
	# "Enforce Git tag immutability across Harness Git enforcement planes":
	# https://github.com/dmitry-ai/harness/issues/1529
	# @used-by :meth:`TagImmutabilitySpecification.verify_push_remote_tags()`
	@classmethod
	def __collect_push_tag_targets(cls, repo: Path, refspecs: list[str], has_tags: bool, local_tags_fn: Callable[[Path], dict[str, str]] | None) -> list[tuple[str, str]]:
		loc_map = local_tags_fn(repo) if None is not local_tags_fn else (cls.__read_local_tags(repo) if has_tags else None)
		allow_rev = None is local_tags_fn
		r: list[tuple[str, str]] = list((loc_map or {}).items()) if has_tags else []
		for spec in refspecs:
			name, sha, explicit = cls.__resolve_refspec_tag(repo, spec, loc_map, allow_rev=allow_rev)
			if name and (sha or explicit):
				r.append((name, sha))
		return r
	# 2026-12-31
	# "Enforce Git tag immutability across Harness Git enforcement planes":
	# https://github.com/dmitry-ai/harness/issues/1529
	# @used-by :meth:`TagImmutabilitySpecification.__push_violation()`
	# @used-by :meth:`TagImmutabilitySpecification.__tag_violation()`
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
	# 2026-12-31
	# "Enforce Git tag immutability across Harness Git enforcement planes":
	# https://github.com/dmitry-ai/harness/issues/1529
	# @used-by :meth:`TagImmutabilitySpecification.__resolve_src_sha()`
	@classmethod
	def __is_hex_sha(cls, raw: str) -> bool:
		return 40 == len(raw) and all((ch in cls.__HEX_CHARS for ch in raw))
	# 2026-12-31
	# "Enforce Git tag immutability across Harness Git enforcement planes":
	# https://github.com/dmitry-ai/harness/issues/1529
	# @used-by :meth:`TagImmutabilitySpecification.__read_remote_tags()`
	@staticmethod
	def __parse_ls_remote_tags(raw: str) -> dict[str, str]:
		direct, peeled = ({}, {})
		for line in (raw or '').splitlines():
			parts = line.strip().split('\t', 1)
			if 2 == len(parts) and parts[1].startswith('refs/tags/'):
				ref = parts[1][len('refs/tags/'):]
				if ref.endswith('^{}'):
					peeled[ref[:-3]] = parts[0].strip()
				else:
					direct[ref] = parts[0].strip()
		return {name: peeled.get(name, sha) for name, sha in direct.items() if peeled.get(name, sha)}
	# 2026-12-31
	# "Enforce Git tag immutability across Harness Git enforcement planes":
	# https://github.com/dmitry-ai/harness/issues/1529
	# @used-by :meth:`TagImmutabilitySpecification.verify_push_remote_tags()`
	@classmethod
	def __parse_push_targets(cls, rest: Sequence[str]) -> tuple[str, list[str], bool]:
		state: dict[str, Any] = {'end_opts': False, 'has_tags': False, 'remote': '', 'specs': []}
		idx = 0
		while idx < len(rest):
			idx = cls.__step_push_target(rest, idx, state)
		return (state['remote'] or 'origin', state['specs'], bool(state['has_tags']))
	# 2026-12-31
	# "Enforce Git tag immutability across Harness Git enforcement planes":
	# https://github.com/dmitry-ai/harness/issues/1529
	# @used-by :meth:`TagImmutabilitySpecification.argv_violation()`
	@classmethod
	def __push_violation(cls, rest: Sequence[str]) -> str | None:
		r, end_opts, idx, n = (None, False, 0, len(rest))
		while idx < n and None is r:
			tok = str(rest[idx])
			if (not end_opts) and '--' == tok:
				end_opts, idx = (True, idx + 1)
			elif (not end_opts) and tok in cls.__PUSH_VALUE_OPTS and idx + 1 < n:
				idx += 2
			elif (not end_opts) and (tok in cls.__PUSH_DESTRUCTIVE_FLAGS or tok.startswith(('--force-with-lease', '--force-if-includes')) or cls.__has_short_flag(tok, 'df', 'o')):
				r = f'EXEC-5 / {cls.ASPECT_ID}: Destructive git push flag {tok!r} is prohibited; published refs and tags are immutable.'
			elif (not end_opts) and tok.startswith('-'):
				idx += 1
			elif tok.startswith((':', '+')):
				r = f'EXEC-5 / {cls.ASPECT_ID}: Destructive git push refspec {tok!r} is prohibited; published refs and tags are immutable.'
			else:
				idx += 1
		return r
	# 2026-12-31
	# "Enforce Git tag immutability across Harness Git enforcement planes":
	# https://github.com/dmitry-ai/harness/issues/1529
	# @used-by :meth:`TagImmutabilitySpecification.__collect_push_tag_targets()`
	# @used-by :meth:`TagImmutabilitySpecification.__read_remote_tags()`
	# @used-by :meth:`TagImmutabilitySpecification.__resolve_src_sha()`
	@staticmethod
	def __read_local_tags(repo: Path) -> dict[str, str]:
		from Df.Harness.Git.RepoGate import RepoGate
		proc = RepoGate(repo).run_read(['for-each-ref', '--format=%(objectname)\t%(*objectname)\t%(refname:short)', 'refs/tags'], check=False)
		out: dict[str, str] = {}
		if 0 == proc.returncode:
			for line in proc.stdout.decode('utf-8', errors='replace').splitlines():
				parts = line.split('\t')
				if 3 == len(parts) and parts[2].strip():
					sha = parts[1].strip() or parts[0].strip()
					if sha:
						out[parts[2].strip()] = sha
		return out
	# 2026-12-31
	# "Enforce Git tag immutability across Harness Git enforcement planes":
	# https://github.com/dmitry-ai/harness/issues/1529
	# @used-by :meth:`TagImmutabilitySpecification.verify_push_remote_tags()`
	@classmethod
	def __read_remote_tags(cls, repo: Path, remote: str, remote_tags_fn: Callable[[Path, str], dict[str, str]] | None) -> dict[str, str]:
		if None is not remote_tags_fn:
			r = remote_tags_fn(repo, remote)
		else:
			from Df.Harness.Git.RepoGate import RepoGate
			local_dir = LocalTagRefReader.resolve_local_origin_dir(repo, remote)
			if None is not local_dir:
				r = cls.__read_local_tags(local_dir)
			else:
				proc = RepoGate(repo).run_read(['ls-remote', '--tags', remote], check=False)
				r = cls.__parse_ls_remote_tags(proc.stdout.decode('utf-8', errors='replace')) if 0 == proc.returncode else {}
		return r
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
	# 2026-12-31
	# "Enforce Git tag immutability across Harness Git enforcement planes":
	# https://github.com/dmitry-ai/harness/issues/1529
	# @used-by :meth:`TagImmutabilitySpecification.__collect_push_tag_targets()`
	@classmethod
	def __resolve_refspec_tag(cls, repo: Path, spec: str, loc_map: dict[str, str] | None, *, allow_rev: bool) -> tuple[str, str, bool]:
		clean = spec.lstrip('+')
		src, sep, dst = clean.partition(':')
		name, src_raw, src_key, explicit = ('', '', '', False)
		if sep and dst.startswith('refs/tags/'):
			name, src_raw, explicit = (dst[len('refs/tags/'):], src, True)
			src_key = src[len('refs/tags/'):] if src.startswith('refs/tags/') else src
		elif sep and src.startswith('refs/tags/') and dst and '/' not in dst:
			name, src_raw, src_key, explicit = (dst, src, src[len('refs/tags/'):], True)
		elif (not sep) and clean.startswith('refs/tags/'):
			name = src_key = clean[len('refs/tags/'):]
			src_raw, explicit = (clean, True)
		elif (not sep) and '/' not in clean and clean not in ('', 'HEAD', 'main', 'master'):
			name = src_raw = src_key = clean
		sha = cls.__resolve_src_sha(repo, (src_raw, src_key, explicit), loc_map, allow_rev=allow_rev) if name else ''
		return (name, sha, explicit)
	# 2026-12-31
	# "Enforce Git tag immutability across Harness Git enforcement planes":
	# https://github.com/dmitry-ai/harness/issues/1529
	# @used-by :meth:`TagImmutabilitySpecification.__resolve_src_sha()`
	@staticmethod
	def __resolve_rev_sha(repo: Path, rev: str) -> str:
		from Df.Harness.Git.RepoGate import RepoGate
		proc = RepoGate(repo).run_read(['rev-parse', '--verify', f'{rev}^{{commit}}'], check=False)
		return proc.stdout.decode('utf-8', errors='replace').strip() if 0 == proc.returncode else ''
	# 2026-12-31
	# "Enforce Git tag immutability across Harness Git enforcement planes":
	# https://github.com/dmitry-ai/harness/issues/1529
	# @used-by :meth:`TagImmutabilitySpecification.__resolve_refspec_tag()`
	@classmethod
	def __resolve_src_sha(cls, repo: Path, src_info: tuple[str, str, bool], loc_map: dict[str, str] | None, *, allow_rev: bool) -> str:
		src_raw, src_key, explicit = src_info
		if explicit and cls.__is_hex_sha(src_raw):
			r = src_raw.lower()
		elif None is not loc_map:
			r = str(loc_map.get(src_key) or '')
		else:
			oid, needs_pack = LocalTagRefReader.resolve_tag_oid(repo, src_key) if src_key else (None, False)
			r = (cls.__read_local_tags(repo).get(src_key) or '') if needs_pack else str(oid or '')
		if (not r) and explicit and allow_rev and src_raw and (not src_raw.startswith('refs/tags/')):
			r = cls.__resolve_rev_sha(repo, src_raw)
		return r
	# 2026-12-31
	# "Enforce Git tag immutability across Harness Git enforcement planes":
	# https://github.com/dmitry-ai/harness/issues/1529
	# @used-by :meth:`TagImmutabilitySpecification.__parse_push_targets()`
	@classmethod
	def __step_push_target(cls, rest: Sequence[str], idx: int, state: dict[str, Any]) -> int:
		tok, nxt = (str(rest[idx]), idx + 1)
		if state['end_opts'] or (not tok.startswith('-')):
			if not state['remote']:
				state['remote'] = tok
			else:
				state['specs'].append(tok)
		elif '--' == tok:
			state['end_opts'] = True
		elif '--tags' == tok:
			state['has_tags'] = True
		elif tok.startswith('--repo='):
			state['remote'] = tok[7:]
		elif tok in cls.__PUSH_VALUE_OPTS and idx + 1 < len(rest):
			state['remote'] = str(rest[idx + 1]) if '--repo' == tok else state['remote']
			nxt = idx + 2
		return nxt
	# 2026-12-31
	# "Enforce Git tag immutability across Harness Git enforcement planes":
	# https://github.com/dmitry-ai/harness/issues/1529
	# @used-by :meth:`TagImmutabilitySpecification.argv_violation()`
	@classmethod
	def __tag_violation(cls, rest: Sequence[str]) -> str | None:
		r, idx, n = (None, 0, len(rest))
		while idx < n and None is r:
			tok = str(rest[idx])
			if '--' == tok:
				break
			if tok in cls.__TAG_DESTRUCTIVE_FLAGS or cls.__has_short_flag(tok, 'df', 'Fmnu'):
				r = f'EXEC-5 / {cls.ASPECT_ID}: Deleting or force-updating Git tags via git tag {tok!r} is prohibited; published tags are immutable.'
			elif tok in cls.__TAG_VALUE_OPTS and idx + 1 < n:
				idx += 2
			else:
				idx += 1
		return r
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
	def argv_violation(cls, argv: Sequence[str], *, subcommand: str | None=None) -> str | None:
		norm = GitWriteCommandInspector.normalize_git_argv(argv)
		sub_idx, _ = GitWriteCommandInspector.parse_git_argv(norm)
		sub = subcommand.lower() if None is not subcommand else (str(norm[sub_idx]).lower() if None is not sub_idx else '')
		rest = norm[sub_idx + 1:] if None is not sub_idx else norm
		if 'tag' == sub:
			r = cls.__tag_violation(rest)
		elif 'update-ref' == sub:
			r = cls.__update_ref_violation(rest)
		elif 'push' == sub:
			r = cls.__push_violation(rest)
		else:
			r = None
		return r
	# 2026-12-31
	# "Enforce Git tag immutability across Harness Git enforcement planes":
	# https://github.com/dmitry-ai/harness/issues/1529
	# @used-by :meth:`Df.Harness.Gate.TagImmutabilityGate.TagImmutabilityGate.check()`
	# @used-by tests/221–240/223.py::T223::t5
	@classmethod
	def command_violation(cls, cmd: str) -> str | None:
		r: str | None = None
		if 'git' in (cmd or '').lower():
			from Df.Harness.Command.CommandParser import CommandParser
			for argv, _, _ in GitWriteCommandInspector.extract_git_invocations(CommandParser.expand_local_vars(cmd)):
				if None is not (err := cls.argv_violation(argv)):
					r = err
					break
		return r
	# 2026-12-31
	# "Enforce Git tag immutability across Harness Git enforcement planes":
	# https://github.com/dmitry-ai/harness/issues/1529
	# @used-by :meth:`Df.Harness.Git.HookRunner.HookRunner.__run_pre_push()`
	# @used-by :meth:`Df.Harness.Git.PushValidator.PushValidator.__verify_tag_immutability()`
	# @used-by tests/221–240/223.py::T223::t5
	@classmethod
	def is_waived(cls, *, policy: Any=None, payload: dict[str, Any] | None=None, repo: Path | str | None=None) -> bool:
		pol = policy if None is not policy else cls.__resolve_policy(payload, repo)
		eff = pol.without_intrinsic_freestyle() if None is not pol and hasattr(pol, 'without_intrinsic_freestyle') else pol
		return False if None is eff else bool(eff.is_unrestricted_cli() or eff.grants_aspect(cls.ASPECT_ID, 'shell') or eff.grants_aspect(cls.ASPECT_ID, 'any'))
	# 2026-12-31
	# "Enforce Git tag immutability across Harness Git enforcement planes":
	# https://github.com/dmitry-ai/harness/issues/1529
	# @used-by :meth:`Df.Harness.Git.HookRunner.HookRunner.__run_pre_push()`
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
	# 2026-12-31
	# "Enforce Git tag immutability across Harness Git enforcement planes":
	# https://github.com/dmitry-ai/harness/issues/1529
	# @used-by :meth:`Df.Harness.Git.PushValidator.PushValidator.__verify_tag_immutability()`
	# @used-by tests/221–240/223.py::T223::t4
	# @used-by tests/221–240/223.py::T223::t5
	# @used-by tests/221–240/223.py::T223::t8
	@classmethod
	def verify_push_remote_tags(cls, repo: Path, rest: Sequence[str], *, remote_tags_fn: Callable[[Path, str], dict[str, str]] | None=None, local_tags_fn: Callable[[Path], dict[str, str]] | None=None) -> str | None:
		remote, specs, has_tags = cls.__parse_push_targets(rest)
		targets = cls.__collect_push_tag_targets(Path(repo).resolve(), specs, has_tags, local_tags_fn)
		r: str | None = None
		if targets:
			rem_tags = cls.__read_remote_tags(Path(repo).resolve(), remote, remote_tags_fn)
			for tag_name, local_sha in targets:
				rem_sha = rem_tags.get(tag_name)
				if rem_sha and ((not local_sha) or rem_sha.lower() != local_sha.lower()):
					shown = local_sha[:12] if local_sha else '<unresolved>'
					r = f'EXEC-5 / {cls.ASPECT_ID}: Remote tag refs/tags/{tag_name} on {remote} already points to {rem_sha[:12]} (cannot move to {shown}); published tags are immutable.'
					break
		return r