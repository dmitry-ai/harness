# 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Harness.Tdd.TestLayoutSpecification import TestLayoutSpecification
import os
# 2026-12-31
# "Unify unrestricted CLI policy across Git hooks, shim, and test firewall":
# https://github.com/dmitry-ai/harness/issues/1487
class HermeticFirewallPolicyGate:
	MAX_CACHE = 32
	__CACHE: dict[tuple[str, str, str], tuple[tuple[Path, ...], tuple[tuple[int, int] | None, ...], bool]] = {}
	__CID_ENV_KEYS = ('ANTIGRAVITY_CONVERSATION_ID', 'ANTIGRAVITY_TRAJECTORY_ID', 'CODEX_THREAD_ID', 'OPENCODE_SESSION_ID')
	# 2026-12-31
	# "Unify unrestricted CLI policy across Git hooks, shim, and test firewall":
	# https://github.com/dmitry-ai/harness/issues/1487
	# @used-by :meth:`HermeticFirewallPolicyGate.is_unrestricted_cli()`
	@classmethod
	def __active_cid(cls) -> str:
		return next((v for k in cls.__CID_ENV_KEYS if (v := str(os.environ.get(k) or '').strip())), '')
	# 2026-12-31
	# "Unify unrestricted CLI policy across Git hooks, shim, and test firewall":
	# https://github.com/dmitry-ai/harness/issues/1487
	# @used-by :meth:`HermeticFirewallPolicyGate.__watch_paths()`
	@staticmethod
	def __collect_turns_watch(tdir: Path, cid: str, out: list[Path]) -> None:
		from Df.Harness.Policy.ActivePolicyProjection import ActivePolicyProjection
		c_low = cid.lower()
		etdir = ActivePolicyProjection.resolve_handoff_turns_dir(tdir, ecid0 := ActivePolicyProjection.resolve_turn_pointer(tdir, c_low)[0])
		ecid, ptr = ActivePolicyProjection.resolve_turn_pointer(etdir, ecid0)
		for d in dict.fromkeys((tdir, etdir)):
			out.append(d)
			for who in dict.fromkeys((c_low, ecid.lower())):
				out.extend((d / f'{who}-active-context.json', d / f'{who}-emergency.json', d / f'{who}-freestyle.json'))
		if isinstance(ptr, dict) and (tk := str(ptr.get('turn_key') or '').strip()):
			out.append(etdir / f'{tk}.json')
	# 2026-12-31
	# "Unify unrestricted CLI policy across Git hooks, shim, and test firewall":
	# https://github.com/dmitry-ai/harness/issues/1487
	# @used-by :meth:`HermeticFirewallPolicyGate.is_unrestricted_cli()`
	@staticmethod
	def __stat_sig(paths: tuple[Path, ...]) -> tuple[tuple[int, int] | None, ...]:
		sig: list[tuple[int, int] | None] = []
		for p in paths:
			try:
				st = os.stat(p)
				sig.append((st.st_mtime_ns, st.st_size))
			except OSError:
				sig.append(None)
		return tuple(sig)
	# 2026-12-31
	# "Unify unrestricted CLI policy across Git hooks, shim, and test firewall":
	# https://github.com/dmitry-ai/harness/issues/1487
	# @used-by :meth:`HermeticFirewallPolicyGate.is_unrestricted_cli()`
	@classmethod
	def __watch_paths(cls, repo_root: Path, cid: str, paths_file: str) -> tuple[Path, ...]:
		from Df.Harness.Arch.RepoOwnerResolver import RepoOwnerResolver
		from Df.Harness.Aspect.StageAdapter import StageAdapter
		out: list[Path] = [repo_root / '.agents/paths.json', repo_root / 'ꘖ/data/turns', repo_root / '_/ꘖ/data/turns']
		if paths_file:
			out.append(Path(paths_file))
		owner = RepoOwnerResolver.resolve_repo_owner(repo_root, allow_registry_scan=False, standalone_fallback=True)
		for base in dict.fromkeys((p for p in (owner, repo_root) if None is not p)):
			if None is not (td := StageAdapter.turns_dir_for_root(base)):
				cls.__collect_turns_watch(td, cid, out)
		return tuple(dict.fromkeys(out))
	# 2026-12-31
	# "Unify unrestricted CLI policy across Git hooks, shim, and test firewall":
	# https://github.com/dmitry-ai/harness/issues/1487
	# @used-by tests/101–120/117.py::T117::t11
	# @used-by tests/101–120/117.py::T117::t8
	# @used-by tests/101–120/117.py::T117::t9
	@classmethod
	def clear_cache(cls) -> None:
		cls.__CACHE.clear()
	# 2026-12-31
	# "Unify unrestricted CLI policy across Git hooks, shim, and test firewall":
	# https://github.com/dmitry-ai/harness/issues/1487
	# @used-by :meth:`Df.Harness.Receipt.HermeticTestFirewall.HermeticTestFirewall.__wrap_unittest_run()`
	# @used-by :meth:`Df.Harness.Receipt.HermeticTestFirewall.HermeticTestFirewall.create_pytest_plugin()`
	@classmethod
	def is_unrestricted_cli(cls, tests_dir: Path | str | None, *, is_armed: bool=False) -> bool:
		r = False
		if (not is_armed) and None is not tests_dir and (cid := cls.__active_cid()):
			try:
				repo_root = TestLayoutSpecification.resolve_repo_root(Path(tests_dir).resolve())
				pf = str(os.environ.get('HARNESS_PATHS_FILE') or '').strip()
				key = (str(repo_root), cid, pf)
				hit = cls.__CACHE.get(key)
				if None is not hit and cls.__stat_sig(hit[0]) == hit[1]:
					r = hit[2]
				else:
					from Df.Harness.Aspect.StageAdapter import StageAdapter
					val = bool(StageAdapter.resolve_live_policy(repo_root, conversation_id=cid, allow_fallback=False).is_unrestricted_cli())
					wpaths = cls.__watch_paths(repo_root, cid, pf)
					entry = (wpaths, cls.__stat_sig(wpaths), val)
					cls.__CACHE = {key: entry} if cls.MAX_CACHE <= len(cls.__CACHE) else {**cls.__CACHE, key: entry}
					r = val
			except (OSError, RuntimeError, ValueError):
				r = False
		return r