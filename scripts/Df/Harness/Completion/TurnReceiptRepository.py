# 2026-12-06 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import Any
from Df.Harness.lib.completion_core import dfh_read_meta, dfh_turns_folder
from Df.Harness.lib.path_resolve import dfh_load_registry, dfh_same_project_root
from Df.Harness.lib.path_schema import dfh_canonicalize_root_dir
# 2026-12-12 "Wire OpenCode into Harness turn completion lifecycle and liveness probing": https://github.com/dmitry-ai/harness/issues/690
from Df.Harness.lib.runtime_conversations import OPENCODE_SESSION_RE
from Df.Harness.lib.runtime_instances import dfh_platform_adapter_name
import re
_ACTIVE_STATUSES = frozenset({'open', 'preparation_unverified', 'prepared'})
_TURN_KEY_RE = re.compile(r'^[0-9a-f]{40}$')
_UUID_RE = re.compile(r'^[a-f0-9-]{36}$')
# 2026-12-06 "Inject answer-prepare command in PreInvocation and resolve conversation via TurnReceiptRepository": https://github.com/dmitry-ai/harness/issues/555
class TurnReceiptRepository:
	# @used-by :func:`Df.Harness.lib.completion_commands._resolve_cli_turn_context()`
	# @used-by :meth:`test_opencode_lifecycle_and_liveness.OpenCodeLifecycleAndLivenessTests.test_02_turn_receipt_repository_and_group_steps_for_cid()`
	# @used-by :meth:`test_turn_begin_ux_and_receipt_repo.TurnBeginUxAndReceiptRepoTests.test_receipt_repository_pure_storage_and_invariants()`
	def __init__(self, root: str | Path, *, folder_fn: Any=None, read_fn: Any=None, settings_fn: Any=None) -> None:
		self.__root = dfh_canonicalize_root_dir(root, dfh_load_registry())
		self.__folder_fn = folder_fn or dfh_turns_folder
		self.__read_fn = read_fn or dfh_read_meta
		self.__settings_fn = settings_fn
	# @used-by :meth:`TurnReceiptRepository.find_active_receipt()`
	def __load_receipt(self, turn_key: str) -> dict[str, Any]:
		if not _TURN_KEY_RE.fullmatch(turn_key):
			raise ValueError('Invalid turn_key format: expected 40-char lowercase hex')
		path = self.__folder_fn(self.__root) / f'{turn_key}.json'
		if not path.is_file():
			raise ValueError(f'Missing turn receipt for turn_key={turn_key}; no neighbouring chat fallback')
		try:
			data = self.__read_fn(path)
		except (OSError, ValueError) as exc:
			raise ValueError(f'Corrupted turn receipt for turn_key={turn_key}: {exc}') from exc
		return data
	# @used-by :meth:`TurnReceiptRepository.__validate_receipt()`
	def __validate_platform_and_cid(self, turn_key: str, data: dict[str, Any], expected_platform: str | None) -> str:
		rec_plat = str(data.get('platform') or '').strip()
		if not rec_plat:
			raise ValueError(f'Turn receipt for turn_key={turn_key} lacks a valid platform')
		rec_kind = dfh_platform_adapter_name(rec_plat, settings_fn=self.__settings_fn)
		if expected_platform and rec_kind != dfh_platform_adapter_name(expected_platform, settings_fn=self.__settings_fn):
			raise ValueError(f'Turn receipt platform {rec_plat!r} disagrees with expected platform {expected_platform!r}')
		cid = str(data.get('conversation_id') or '').strip()
		# 2026-12-12 "Wire OpenCode into Harness turn completion lifecycle and liveness probing": https://github.com/dmitry-ai/harness/issues/690
		bad_ag = 'antigravity' == rec_kind and (not _UUID_RE.fullmatch(cid.lower()))
		bad_oc = 'opencode' == rec_kind and (not OPENCODE_SESSION_RE.fullmatch(cid))
		if not cid or bad_ag or bad_oc:
			raise ValueError(f'Turn receipt for turn_key={turn_key} lacks a valid conversation_id')
		return cid
	# @used-by :meth:`TurnReceiptRepository.find_active_receipt()`
	def __validate_receipt(self, turn_key: str, data: dict[str, Any], expected_platform: str | None) -> str:
		if turn_key != str(data.get('key') or '').strip().lower():
			raise ValueError(f'Turn receipt key mismatch for turn_key={turn_key}')
		if not dfh_same_project_root(data.get('project_root'), self.__root):
			raise ValueError(f'Turn receipt for turn_key={turn_key} belongs to another project root')
		if data.get('role') not in (None, 'primary'):
			raise ValueError(f'Turn receipt for turn_key={turn_key} is not a primary user turn')
		if str(data.get('status') or '').strip() not in _ACTIVE_STATUSES:
			raise ValueError(f"Turn receipt for turn_key={turn_key} has non-active status {data.get('status')!r}")
		return self.__validate_platform_and_cid(turn_key, data, expected_platform)
	# @used-by :func:`Df.Harness.lib.completion_commands._bind_cli_turn_receipt()`
	# @used-by :meth:`test_turn_begin_ux_and_receipt_repo.TurnBeginUxAndReceiptRepoTests.test_receipt_repository_pure_storage_and_invariants()`
	def exists(self, turn_key: str) -> bool:
		key = str(turn_key or '').strip().lower()
		return bool(_TURN_KEY_RE.fullmatch(key)) and (self.__folder_fn(self.__root) / f'{key}.json').is_file()
	# @used-by :meth:`TurnReceiptRepository.resolve_conversation_id()`
	# @used-by :meth:`test_turn_begin_ux_and_receipt_repo.TurnBeginUxAndReceiptRepoTests.test_receipt_repository_pure_storage_and_invariants()`
	def find_active_receipt(self, turn_key: str, *, expected_platform: str | None=None) -> dict[str, Any]:
		key = str(turn_key or '').strip().lower()
		data = self.__load_receipt(key)
		cid = self.__validate_receipt(key, data, expected_platform)
		return {'turn_key': key, 'conversation_id': cid, 'platform': str(data['platform']).strip(), 'status': str(data['status']).strip()}
	# @used-by :func:`Df.Harness.lib.completion_commands._bind_cli_turn_receipt()`
	# @used-by :meth:`test_opencode_lifecycle_and_liveness.OpenCodeLifecycleAndLivenessTests.test_02_turn_receipt_repository_and_group_steps_for_cid()`
	# @used-by :meth:`test_turn_begin_ux_and_receipt_repo.TurnBeginUxAndReceiptRepoTests.test_receipt_repository_pure_storage_and_invariants()`
	def resolve_conversation_id(self, turn_key: str, *, expected_platform: str | None=None) -> str:
		return self.find_active_receipt(turn_key, expected_platform=expected_platform)['conversation_id']