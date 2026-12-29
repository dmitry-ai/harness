# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping
from pathlib import Path
from typing import Any
from Df.Harness.Issue.AtomicIssueContractSpecification import AtomicIssueContractSpecification
# 2026-12-27 "Wire live CLI context into issue atomicity verification": https://github.com/dmitry-ai/harness/issues/1058
from Df.Harness.Issue.IssueScopeContextResolver import IssueScopeContextResolver
from Df.Harness.lib.path_template import dfh_is_linked
from Df.Harness.lib.storage import dfh_locked, dfh_replace_bytes
import hashlib
import json
import re
import time
# 2026-12-27 "Implement IssueAtomicityVerifier and register exec5.issue_atomic_scope in AspectCatalog": https://github.com/dmitry-ai/harness/issues/1051
class IssueAtomicityVerifier:
	DEFAULT_TIMEOUT_S = 12.0
	MAX_BODY_CHARS = 6000
	MAX_CACHE_ENTRIES = 128
	MAX_TASKS = 8
	_CACHE: dict[str, dict[str, Any]] = {}
	__SAFE_KEY_RE = re.compile(r'[^A-Za-z0-9_.-]+')
	__SYSTEM_RULES = (
		'You are a stateless GitHub issue atomicity verifier for Harness.',
		'Return ONLY one compact bare JSON object with zero Markdown code fences and zero surrounding prose.',
		'Output schema: {"schema_version":1,"package_sha256":"<exact_sha>","atomic":true,"detected_tasks":[],"rationale":""}.',
		# 2026-12-27 "Wire live CLI context into issue atomicity verification": https://github.com/dmitry-ai/harness/issues/1058
		'When is_parent is true (a parent_epic decomposing work into ## Subtask Slices), keep atomic true if all slices serve one cohesive initiative; set atomic false ONLY if it bundles unrelated initiatives.',
		'When is_parent is false (a leaf issue), set atomic false when the title or body bundles two or more unrelated actions (e.g. Verb1 X and Verb2 Y across independent modules or bugfixes), while keeping atomic true for cohesive coupled pairs (e.g. encode and decode, Pipes and Filters, producer and consumer) or one problem with its direct fix and tests.',
		'When atomic is false, list short strings naming the distinct bundled tasks in detected_tasks and explain briefly in rationale.',
	)
	# 2026-12-27 "Wire live CLI context into issue atomicity verification": https://github.com/dmitry-ai/harness/issues/1058
	# @used-by :meth:`IssueAtomicityVerifier.__invoke_port()`
	@classmethod
	def __attempt_extract(cls, port: Any, built: Mapping[str, str], binding: Mapping[str, Any], rem: float) -> tuple[dict[str, Any], bool]:
		sha = built['package_sha256']
		try:
			# 2026-12-29
			# "Route daemon policy adapters and classifiers through ControlPlaneGateway":
			# https://github.com/dmitry-ai/harness/issues/1287
			from Df.Harness.Model.ControlPlaneGateway import ControlPlaneGateway
			raw = ControlPlaneGateway.invoke_extractor(port, built['prompt'], timeout=max(0.01, rem), profile='fast_classifier')
			parsed = cls.__parse_raw(raw.get('raw_text') if isinstance(raw, Mapping) else None, sha)
			r: tuple[dict[str, Any], bool] = (cls.__fallback(sha, 'invalid_verifier_json', reason='invalid_verifier_json'), False) if None is parsed else (cls.__ok_result(raw, parsed, binding, sha), False)
		except (TimeoutError, ValueError) as exc:
			r = (cls.__fallback(sha, str(exc), reason=f'{type(exc).__name__}:{exc}'), False)
		except (OSError, RuntimeError) as exc:
			r = (cls.__fallback(sha, str(exc), reason=f'{type(exc).__name__}:{exc}'), True)
		return r
	# 2026-12-27 "Implement IssueAtomicityVerifier and register exec5.issue_atomic_scope in AspectCatalog": https://github.com/dmitry-ai/harness/issues/1051
	# @used-by :meth:`IssueAtomicityVerifier.__read_disk_cache()`
	# @used-by :meth:`IssueAtomicityVerifier.__write_disk_cache()`
	@classmethod
	def __cache_path(cls, turns_dir: Path | None, turn_key: str) -> Path | None:
		safe = cls.__SAFE_KEY_RE.sub('_', str(turn_key or '').strip()).strip('_')
		if None is turns_dir or (not safe) or safe in ('.', '..'):
			r: Path | None = None
		else:
			cand = Path(turns_dir) / f'{safe}-issue-atomicity.json'
			r = None if dfh_is_linked(Path(turns_dir)) or dfh_is_linked(cand) else cand
		return r
	# 2026-12-27 "Wire live CLI context into issue atomicity verification": https://github.com/dmitry-ai/harness/issues/1058
	# @used-by :meth:`IssueAtomicityVerifier.__resolve_turn_binding()`
	@classmethod
	def __direct_binding(cls, ctx: Mapping[str, Any]) -> dict[str, Any] | None:
		if not cls.__is_prebound(ctx):
			r: dict[str, Any] | None = None
		else:
			raw_td = ctx.get('turns_dir')
			cand = Path(str(raw_td)).resolve() if raw_td else None
			tdir = None if None is cand or dfh_is_linked(cand) else cand
			r = {'backend': ctx.get('backend'), 'instance': ctx.get('instance'), 'platform': str(ctx.get('platform') or '').strip().lower(), 'turn_key': str(ctx.get('turn_key') or '').strip(), 'turns_dir': tdir}
		return r
	# 2026-12-27 "Implement IssueAtomicityVerifier and register exec5.issue_atomic_scope in AspectCatalog": https://github.com/dmitry-ai/harness/issues/1051
	# 2026-12-27 "Wire live CLI context into issue atomicity verification": https://github.com/dmitry-ai/harness/issues/1058
	# @used-by :meth:`IssueAtomicityVerifier.__attempt_extract()`
	# @used-by :meth:`IssueAtomicityVerifier.__invoke_port()`
	# @used-by :meth:`IssueAtomicityVerifier.__verify_uncached()`
	@staticmethod
	def __fallback(sha: str, error: str | None, *, reason: str | None=None) -> dict[str, Any]:
		eff_reason = reason or error or 'verifier_unavailable'
		return {'atomic': True, 'available': False, 'cached': False, 'detected_tasks': [], 'error': error, 'package_sha256': sha, 'rationale': '', 'verifier_unavailable_reason': eff_reason}
	# 2026-12-27 "Implement IssueAtomicityVerifier and register exec5.issue_atomic_scope in AspectCatalog": https://github.com/dmitry-ai/harness/issues/1051
	# @used-by :meth:`IssueAtomicityVerifier.__verify_uncached()`
	@classmethod
	def __invoke_port(cls, port: Any, built: Mapping[str, str], binding: Mapping[str, Any], timeout: float) -> dict[str, Any]:
		# 2026-12-27 "Wire live CLI context into issue atomicity verification": https://github.com/dmitry-ai/harness/issues/1058
		budget = min(max(0.01, float(timeout)), cls.DEFAULT_TIMEOUT_S)
		deadline = time.monotonic() + budget
		r = cls.__fallback(built['package_sha256'], None, reason='deadline_exhausted')
		for attempt in range(2):
			rem = deadline - time.monotonic()
			if 0 < attempt and 0.05 >= rem:
				break
			r, retryable = cls.__attempt_extract(port, built, binding, rem)
			if not retryable:
				break
		return r
	# 2026-12-27 "Wire live CLI context into issue atomicity verification": https://github.com/dmitry-ai/harness/issues/1058
	# @used-by :meth:`IssueAtomicityVerifier.__direct_binding()`
	@staticmethod
	def __is_prebound(ctx: Mapping[str, Any]) -> bool:
		ready_dir = None is not ctx.get('turns_dir') or (not ctx.get('project_root'))
		has_port = None is not ctx.get('extractor') or (bool(ctx.get('platform')) and (None is not ctx.get('backend') or None is not ctx.get('instance')))
		return ready_dir and has_port
	# 2026-12-27 "Wire live CLI context into issue atomicity verification": https://github.com/dmitry-ai/harness/issues/1058
	# @used-by :meth:`IssueAtomicityVerifier.__attempt_extract()`
	@classmethod
	def __ok_result(cls, raw: Mapping[str, Any], parsed: Mapping[str, Any], binding: Mapping[str, Any], sha: str) -> dict[str, Any]:
		r = {'atomic': parsed['atomic'], 'available': True, 'cached': False, 'detected_tasks': parsed['detected_tasks'], 'error': None, 'model': str(raw.get('model') or ''), 'package_sha256': sha, 'platform': str(raw.get('platform') or binding.get('platform') or ''), 'rationale': parsed['rationale']}
		cls.__store_memory(sha, r)
		return r
	# 2026-12-27 "Implement IssueAtomicityVerifier and register exec5.issue_atomic_scope in AspectCatalog": https://github.com/dmitry-ai/harness/issues/1051
	# @used-by :meth:`IssueAtomicityVerifier.__attempt_extract()`
	@classmethod
	def __parse_raw(cls, raw_text: Any, expected_sha: str) -> dict[str, Any] | None:
		# 2026-12-29
		# "Route daemon policy adapters and classifiers through ControlPlaneGateway":
		# https://github.com/dmitry-ai/harness/issues/1287
		from Df.Harness.Model.ControlPlaneGateway import ControlPlaneGateway
		try:
			obj = json.loads(ControlPlaneGateway.strip_json_fences(raw_text))
		except ValueError:
			obj = None
		r: dict[str, Any] | None = None
		if isinstance(obj, dict) and 1 == obj.get('schema_version') and expected_sha == str(obj.get('package_sha256') or '').strip() and bool is type(obj.get('atomic')) and isinstance(obj.get('detected_tasks'), list) and isinstance(obj.get('rationale', ''), str):
			tasks = [str(x).strip() for x in obj['detected_tasks'] if isinstance(x, str) and str(x).strip()][:cls.MAX_TASKS]
			r = {'atomic': bool(obj['atomic']), 'detected_tasks': tasks, 'rationale': str(obj.get('rationale') or '').strip()}
		return r
	# 2026-12-27 "Implement IssueAtomicityVerifier and register exec5.issue_atomic_scope in AspectCatalog": https://github.com/dmitry-ai/harness/issues/1051
	# @used-by :meth:`IssueAtomicityVerifier.__verify_uncached()`
	@classmethod
	def __read_disk_cache(cls, turns_dir: Path | None, turn_key: str, sha: str) -> dict[str, Any] | None:
		path = cls.__cache_path(turns_dir, turn_key)
		r: dict[str, Any] | None = None
		if None is not path and path.is_file():
			try:
				data = json.loads(path.read_text(encoding='utf-8'))
			except (OSError, ValueError):
				data = None
			entries = data.get('entries') if isinstance(data, dict) and isinstance(data.get('entries'), dict) else {}
			hit = entries.get(sha)
			if isinstance(hit, dict) and sha == str(hit.get('package_sha256') or ''):
				r = {**hit, 'cached': True}
		return r
	# 2026-12-27 "Implement IssueAtomicityVerifier and register exec5.issue_atomic_scope in AspectCatalog": https://github.com/dmitry-ai/harness/issues/1051
	# @used-by :meth:`IssueAtomicityVerifier.__verify_uncached()`
	@staticmethod
	def __resolve_extractor(binding: Mapping[str, Any], extractor: Any, ops: Mapping[str, Any]) -> Any:
		eff = extractor if None is not extractor else ops.get('issue_atomicity_extractor')
		if None is not eff:
			r: Any = eff
		elif None is binding.get('backend') and None is binding.get('instance'):
			r = None
		else:
			plat = str(binding.get('platform') or '').strip().lower()
			if 'antigravity' == plat:
				from Df.Harness.Platform.Antigravity.DaemonPolicyAdapter import DaemonPolicyAdapter
				r = DaemonPolicyAdapter(backend=binding.get('backend'), instance=binding.get('instance'), _ops={'expect_json': True, **ops})
			elif 'opencode' == plat:
				from Df.Harness.Platform.OpenCode.DaemonPolicyAdapter import DaemonPolicyAdapter as OcAdapter
				r = OcAdapter(backend=binding.get('backend'), instance=binding.get('instance'), _ops={'expect_json': True, **ops})
			else:
				r = None
		return r
	# 2026-12-27 "Implement IssueAtomicityVerifier and register exec5.issue_atomic_scope in AspectCatalog": https://github.com/dmitry-ai/harness/issues/1051
	# @used-by :meth:`IssueAtomicityVerifier.__verify_uncached()`
	@classmethod
	def __resolve_turn_binding(cls, ctx: Mapping[str, Any]) -> dict[str, Any]:
		# 2026-12-27 "Wire live CLI context into issue atomicity verification": https://github.com/dmitry-ai/harness/issues/1058
		direct = cls.__direct_binding(ctx)
		return direct if None is not direct else IssueScopeContextResolver.resolve(ctx)
	# 2026-12-27 "Implement IssueAtomicityVerifier and register exec5.issue_atomic_scope in AspectCatalog": https://github.com/dmitry-ai/harness/issues/1051
	# @used-by :meth:`IssueAtomicityVerifier.__ok_result()`
	# @used-by :meth:`IssueAtomicityVerifier.__verify_uncached()`
	@classmethod
	def __store_memory(cls, sha: str, entry: Mapping[str, Any]) -> None:
		if cls.MAX_CACHE_ENTRIES <= len(cls._CACHE):
			cls._CACHE.clear()
		cls._CACHE[sha] = dict(entry)
	# 2026-12-27 "Implement IssueAtomicityVerifier and register exec5.issue_atomic_scope in AspectCatalog": https://github.com/dmitry-ai/harness/issues/1051
	# @used-by :meth:`IssueAtomicityVerifier.verify()`
	@classmethod
	def __verify_uncached(cls, built: Mapping[str, str], c: Mapping[str, Any]) -> dict[str, Any]:
		sha = built['package_sha256']
		binding = cls.__resolve_turn_binding(c)
		disk_hit = cls.__read_disk_cache(binding['turns_dir'], binding['turn_key'], sha)
		if None is not disk_hit:
			cls.__store_memory(sha, disk_hit)
			r = disk_hit
		else:
			ops = c['ops'] if isinstance(c.get('ops'), Mapping) else {}
			port = cls.__resolve_extractor(binding, c.get('extractor'), ops)
			if None is port:
				# 2026-12-27 "Wire live CLI context into issue atomicity verification": https://github.com/dmitry-ai/harness/issues/1058
				r = cls.__fallback(sha, None, reason='no_extractor_binding')
			else:
				r = cls.__invoke_port(port, built, binding, float(c.get('timeout') or cls.DEFAULT_TIMEOUT_S))
				if r.get('available') and bool(c.get('allow_disk_write')):
					cls.__write_disk_cache(binding['turns_dir'], binding['turn_key'], sha, r)
		return r
	# 2026-12-27 "Implement IssueAtomicityVerifier and register exec5.issue_atomic_scope in AspectCatalog": https://github.com/dmitry-ai/harness/issues/1051
	# @used-by :meth:`IssueAtomicityVerifier.__verify_uncached()`
	@classmethod
	def __write_disk_cache(cls, turns_dir: Path | None, turn_key: str, sha: str, entry: Mapping[str, Any]) -> None:
		path = cls.__cache_path(turns_dir, turn_key)
		if None is not path and path.parent.is_dir():
			try:
				with dfh_locked(path.with_suffix('.lock'), timeout=5.0):
					prev: dict[str, Any] = {}
					if path.is_file() and (not dfh_is_linked(path)):
						loaded = json.loads(path.read_text(encoding='utf-8'))
						if isinstance(loaded, dict) and isinstance(loaded.get('entries'), dict):
							prev = dict(loaded['entries'])
					if cls.MAX_CACHE_ENTRIES <= len(prev) and sha not in prev:
						prev.pop(next(iter(prev)))
					prev[sha] = {k: v for k, v in entry.items() if 'cached' != k}
					dfh_replace_bytes(path, (json.dumps({'entries': prev, 'schema_version': 1}, ensure_ascii=False, indent='\t', sort_keys=True) + '\n').encode('utf-8'))
			except (OSError, TimeoutError, ValueError):
				pass
	# 2026-12-27 "Implement IssueAtomicityVerifier and register exec5.issue_atomic_scope in AspectCatalog": https://github.com/dmitry-ai/harness/issues/1051
	# @used-by :meth:`IssueAtomicityVerifier.verify()`
	# @used-by tests/61–80/77.py::T77::t2
	@classmethod
	def build_prompt(cls, title: str, body: str, *, is_parent: bool=False) -> dict[str, str]:
		clean = AtomicIssueContractSpecification.strip_leading_metadata(body).strip()
		bounded = clean if cls.MAX_BODY_CHARS >= len(clean) else clean[:cls.MAX_BODY_CHARS // 2] + '\n...\n' + clean[-(cls.MAX_BODY_CHARS // 2):]
		payload = {'body': bounded, 'is_parent': bool(is_parent), 'schema_version': 1, 'title': str(title or '').strip()}
		encoded = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(',', ':'))
		sha = hashlib.sha256(encoded.encode('utf-8')).hexdigest()
		header = '\n'.join(cls.__SYSTEM_RULES)
		return {'package_sha256': sha, 'prompt': f'{header}\npackage_sha256: {sha}\nINPUT_JSON:\n{encoded}'}
	# 2026-12-27 "Implement IssueAtomicityVerifier and register exec5.issue_atomic_scope in AspectCatalog": https://github.com/dmitry-ai/harness/issues/1051
	# @used-by :meth:`Df.Harness.Aspect.Checks.Exec5IssueAtomicScopeCheck.Exec5IssueAtomicScopeCheck.evaluate()`
	# @used-by tests/61–80/77.py::T77::t2
	# @used-by tests/61–80/77.py::T77::t4
	@classmethod
	def check_violations(cls, title: str, body: str, ctx: Mapping[str, Any] | None=None) -> list[dict[str, str]]:
		res = cls.verify(title, body, ctx)
		r: list[dict[str, str]] = []
		if res.get('available') and (not res.get('atomic')):
			tasks = ', '.join(res.get('detected_tasks') or ()) or 'multiple independent tasks'
			rat = str(res.get('rationale') or '').strip()
			suffix = f' ({rat})' if rat else ''
			r.append({'code': 'BUNDLED_CONCERNS_DETECTED', 'message': f'Issue bundles multiple unrelated concerns ({tasks}){suffix}; split into separate atomic issues.'})
		return r
	# 2026-12-27 "Implement IssueAtomicityVerifier and register exec5.issue_atomic_scope in AspectCatalog": https://github.com/dmitry-ai/harness/issues/1051
	# @used-by tests/141–160/146.py::T146::t4
	# @used-by tests/61–80/77.py::T77::t2
	# @used-by tests/61–80/77.py::T77::t3
	# @used-by tests/61–80/77.py::T77::t4
	# @used-by tests/61–80/77.py::T77::t5
	# @used-by tests/61–80/80.py::T80::t2
	# @used-by tests/81–100/82.py::T82::t1
	# @used-by tests/81–100/82.py::T82::t2
	# @used-by tests/81–100/82.py::T82::t3
	# @used-by tests/81–100/82.py::T82::t4
	# @used-by tests/81–100/82.py::T82::t5
	@classmethod
	def clear_cache(cls) -> None:
		cls._CACHE.clear()
	# 2026-12-27 "Implement IssueAtomicityVerifier and register exec5.issue_atomic_scope in AspectCatalog": https://github.com/dmitry-ai/harness/issues/1051
	# @used-by :meth:`IssueAtomicityVerifier.check_violations()`
	# @used-by tests/141–160/146.py::T146::t4
	# @used-by tests/61–80/77.py::T77::t3
	# @used-by tests/61–80/77.py::T77::t4
	# @used-by tests/81–100/82.py::T82::t5
	@classmethod
	def verify(cls, title: str, body: str, ctx: Mapping[str, Any] | None=None) -> dict[str, Any]:
		c = ctx if isinstance(ctx, Mapping) else {}
		built = cls.build_prompt(title, body, is_parent=bool(c.get('is_parent')))
		sha = built['package_sha256']
		return {**cls._CACHE[sha], 'cached': True} if sha in cls._CACHE else cls.__verify_uncached(built, c)