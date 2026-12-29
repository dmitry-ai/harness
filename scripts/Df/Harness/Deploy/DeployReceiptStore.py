# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping, Sequence
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from agent_tools.storage import locked, replace_bytes
import hashlib
import json
# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
class DeployReceiptStore:
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`Df.Harness.Deploy.AbstractDeployOrchestrator.AbstractDeployOrchestrator.__init__()`
	# @used-by tests/1–20/7.py::T7::t2
	# @used-by tests/21–40/32.py::T32::t4
	def __init__(self, receipts_dir: Path | str) -> None:
		self.__dir = Path(receipts_dir).resolve()
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`DeployReceiptStore.verify()`
	# @used-by tests/21–40/40.py::T40::t4
	def load(self, env_name: str, *, state_sha256: str='') -> dict[str, Any] | None:
		safe = self.__safe_env_name(env_name)
		# 2026-12-26 "Harden streaming SSH transport and end-to-end deploy provenance verification": https://github.com/dmitry-ai/harness/issues/977
		idx = self.__load_file(self.__dir / f'{safe}-{state_sha256[:16]}.json') if state_sha256 else None
		if None is not idx and state_sha256 == str(idx.get('state_sha256') or ''):
			r: dict[str, Any] | None = idx
		else:
			r = self.__load_file(self.__dir / f'{safe}.json')
		return r
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`Df.Apps.Magento.Cli.MagentoCliAdapter.MagentoCliAdapter.exec_verify_local()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator.verify_local()`
	# @used-by :meth:`Df.Harness.Deploy.AbstractDeployOrchestrator.AbstractDeployOrchestrator.__verify_and_finalize()`
	# @used-by tests/101–120/118.py::T118::t3
	# @used-by tests/101–120/118.py::T118::t7
	# @used-by tests/1–20/15.py::T15::t10
	# @used-by tests/1–20/15.py::T15::t14
	# @used-by tests/1–20/15.py::T15::t15
	# @used-by tests/1–20/17.py::T17::t17
	# @used-by tests/1–20/7.py::T7::t10
	# @used-by tests/1–20/7.py::T7::t13
	# @used-by tests/1–20/7.py::T7::t16
	# @used-by tests/1–20/7.py::T7::t2
	# @used-by tests/1–20/7.py::T7::t7
	# @used-by tests/1–20/7.py::T7::t8
	# @used-by tests/1–20/7.py::T7::t9
	# @used-by tests/21–40/30.py::T30::t10
	# @used-by tests/21–40/30.py::T30::t12
	# @used-by tests/21–40/30.py::T30::t13
	# @used-by tests/21–40/30.py::T30::t14
	# @used-by tests/21–40/30.py::T30::t15
	# @used-by tests/21–40/30.py::T30::t2
	# @used-by tests/21–40/30.py::T30::t3
	# @used-by tests/21–40/30.py::T30::t5
	# @used-by tests/21–40/30.py::T30::t6
	# @used-by tests/21–40/30.py::T30::t8
	# @used-by tests/21–40/30.py::T30::t9
	# @used-by tests/21–40/32.py::T32::t4
	# @used-by tests/21–40/32.py::T32::t9
	# @used-by tests/61–80/67.py::T67::t5
	def save(self, env_name: str, *, repo_heads: Mapping[str, str], valid: bool, checks: Sequence[Mapping[str, Any]]=(), non_git_digests: Mapping[str, str] | None=None, payload_sha256: str='', metadata: Mapping[str, Any] | None=None, conversation_id: str='', owner: str='') -> dict[str, Any]:
		safe = self.__safe_env_name(env_name)
		norm_heads = {str(k).strip(): str(v).strip() for k, v in sorted(repo_heads.items(), key=lambda kv: str(kv[0]).strip())}
		norm_ng = {str(k).strip(): str(v).strip() for k, v in sorted((non_git_digests or {}).items(), key=lambda kv: str(kv[0]).strip())}
		digest = self.compute_state_sha256(norm_heads, non_git_digests=norm_ng)
		doc: dict[str, Any] = {'checks': [dict(c) for c in checks], 'conversation_id': str(conversation_id or ''), 'env': safe, 'metadata': dict(metadata or {}), 'non_git_digests': norm_ng, 'owner': str(owner or ''), 'payload_sha256': str(payload_sha256 or ''), 'recorded_at': datetime.now(timezone.utc).isoformat(), 'repo_heads': norm_heads, 'schema_version': 1, 'state_sha256': digest, 'valid': bool(valid)}
		self.__write_json(self.__dir / f'{safe}.json', doc)
		# 2026-12-26 "Harden streaming SSH transport and end-to-end deploy provenance verification": https://github.com/dmitry-ai/harness/issues/977
		if digest:
			self.__write_json(self.__dir / f'{safe}-{digest[:16]}.json', doc)
		return doc
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`DeployReceiptStore.verify_upstreams()`
	# @used-by tests/1–20/17.py::T17::t17
	# @used-by tests/1–20/7.py::T7::t2
	# @used-by tests/1–20/7.py::T7::t7
	# @used-by tests/21–40/32.py::T32::t4
	# @used-by tests/61–80/67.py::T67::t5
	def verify(self, env_name: str, *, repo_heads: Mapping[str, str], non_git_digests: Mapping[str, str] | None=None, payload_sha256: str | None=None) -> tuple[bool, str]:
		expected = self.compute_state_sha256(repo_heads, non_git_digests=non_git_digests)
		# 2026-12-26 "Harden streaming SSH transport and end-to-end deploy provenance verification": https://github.com/dmitry-ai/harness/issues/977
		latest = self.load(env_name)
		invalidated = None is not latest and expected == str(latest.get('state_sha256') or '') and (True is not latest.get('valid'))
		rec = latest if invalidated else self.load(env_name, state_sha256=expected)
		if None is rec:
			r = (False, f'missing receipt for environment {env_name!r}')
		elif True is not rec.get('valid'):
			r = (False, f'latest receipt for environment {env_name!r} is not valid')
		elif expected != str(rec.get('state_sha256') or ''):
			r = (False, f"receipt digest mismatch for {env_name!r} (verified={str(rec.get('state_sha256') or '')[:12]}, current={expected[:12]})")
		# 2026-12-26 "Dispatch Magento CLI and release verifiers via AppRegistry": https://github.com/dmitry-ai/harness/issues/965
		elif (rec_psha := str(rec.get('payload_sha256') or '')) and None is not payload_sha256 and payload_sha256 != rec_psha:
			r = (False, f'payload_sha256 mismatch for {env_name!r}')
		else:
			r = (True, 'matched')
		return r
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`Df.Harness.Deploy.AbstractDeployOrchestrator.AbstractDeployOrchestrator.__evaluate_standard_pre_checks()`
	# @used-by tests/1–20/7.py::T7::t2
	def verify_upstreams(self, upstream_envs: Sequence[str], *, repo_heads: Mapping[str, str], non_git_digests: Mapping[str, str] | None=None, payload_sha256: str | None=None) -> dict[str, Any]:
		checked: dict[str, dict[str, Any]] = {}
		errors: list[str] = []
		for env_name in upstream_envs:
			ok, reason = self.verify(env_name, repo_heads=repo_heads, non_git_digests=non_git_digests, payload_sha256=payload_sha256)
			checked[env_name] = {'ok': ok, 'reason': reason}
			if not ok:
				errors.append(f'UPSTREAM_RECEIPT_MISSING: {reason}')
		return {'checked': checked, 'errors': errors, 'valid': not errors}
	# 2026-12-26 "Harden streaming SSH transport and end-to-end deploy provenance verification": https://github.com/dmitry-ai/harness/issues/977
	# @used-by :meth:`DeployReceiptStore.load()`
	@staticmethod
	def __load_file(path: Path) -> dict[str, Any] | None:
		r: dict[str, Any] | None = None
		if path.is_file():
			try:
				doc = json.loads(path.read_text(encoding='utf-8'))
				r = doc if isinstance(doc, dict) else None
			except (OSError, ValueError):
				r = None
		return r
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`DeployReceiptStore.load()`
	# @used-by :meth:`DeployReceiptStore.save()`
	@staticmethod
	def __safe_env_name(env_name: str) -> str:
		clean = str(env_name or '').strip()
		if not clean or any((ch in clean for ch in ('/', '\\', '..', '\x00'))):
			raise ValueError(f'Unsafe environment name: {env_name!r}')
		return clean
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`DeployReceiptStore.save()`
	@staticmethod
	def __write_json(path: Path, doc: Mapping[str, Any]) -> None:
		path.parent.mkdir(parents=True, exist_ok=True)
		with locked(path.with_suffix('.lock')):
			replace_bytes(path, (json.dumps(doc, ensure_ascii=False, indent='\t', sort_keys=True) + '\n').encode('utf-8'))
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`DeployReceiptStore.save()`
	# @used-by :meth:`DeployReceiptStore.verify()`
	@staticmethod
	def compute_state_sha256(repo_heads: Mapping[str, str], *, non_git_digests: Mapping[str, str] | None=None) -> str:
		norm_heads = {str(k).strip(): str(v).strip() for k, v in sorted(repo_heads.items(), key=lambda kv: str(kv[0]).strip())}
		norm_ng = {str(k).strip(): str(v).strip() for k, v in sorted((non_git_digests or {}).items(), key=lambda kv: str(kv[0]).strip())}
		blob = json.dumps({'non_git_digests': norm_ng, 'repo_heads': norm_heads}, ensure_ascii=False, separators=(',', ':'), sort_keys=True)
		return hashlib.sha256(blob.encode('utf-8')).hexdigest()