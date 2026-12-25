# 2026-10-17 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from Df.Harness.Cleanup.Scanner import Scanner as ProjectCleanupScanner
from Df.Harness.lib.cleanup_mutation_ops import dfh_collect_folder_ancestors as _collect_folder_ancestors, dfh_finish_pending, dfh_prune_folders, dfh_remove_antigravity, dfh_restore_antigravity
from Df.Harness.lib.cleanup_store_ops import ACTIVE_CODEX_GLOBS as _ACTIVE_CODEX_GLOBS, ACTIVE_READONLY_HISTORY as _ACTIVE_READONLY_HISTORY, STATUS_NAMES as _STATUS_NAMES, dfh_age, dfh_antigravity_projects, dfh_base_age, dfh_belongs_cached, dfh_candidates, dfh_catalog_projects, dfh_codex_glob_scope as _codex_glob_scope, dfh_count_indexed_conversations, dfh_guard_history_db as _guard_history_db, dfh_legacy_initialization, dfh_linked, dfh_load_conversation_index, dfh_path_key, dfh_read_store_json as _json
from .cleanup_audit import maybe_write_cleanup_manifest, record_cleanup_answer_log
from .runtime import settings
from .storage import create_bytes, locked, replace_bytes
# 2026-11-26 "Move turn lifecycle subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/383
# @used-by unused
def _age(root, state, config):
	return dfh_age(root, state, config)
# @used-by unused
def _base_age(root, state, config):
	return dfh_base_age(root, state, config)
# @used-by unused
def _belongs_cached(raw_path, wanted, prefix, key_cache):
	return dfh_belongs_cached(raw_path, wanted, prefix, key_cache)
# @used-by :func:`cleanup_projects()`
# @used-by :func:`conversations()`
def _count_indexed_conversations(root, ag_projects, homes, catalog, index):
	return dfh_count_indexed_conversations(root, ag_projects, homes, catalog, index)
# @used-by :func:`cleanup_projects()`
def _finish_pending(directory, root):
	dfh_finish_pending(directory, root, replace_bytes_fn=replace_bytes)
# @used-by :func:`cleanup_projects()`
# @used-by :func:`conversations()`
def _load_conversation_index(backend, homes):
	return dfh_load_conversation_index(backend, homes)
# @used-by :func:`cleanup_projects()`
def antigravity_projects(directory, root):
	return dfh_antigravity_projects(directory, root)
# @used-by :func:`cleanup_projects()`
def candidates(daily, config, now):
	return dfh_candidates(daily, config, now)
# @used-by :func:`cleanup_projects()`
def catalog_projects(catalog, root, homes):
	return dfh_catalog_projects(catalog, root, homes)
# @used-by :meth:`Df.Harness.Upwork.CliRunner.CliRunner.__run_cleanup()`
def cleanup_projects(*, apply=False, daily_root=None, now=None, config=None, ag_directory=None, ag_backend=None, folders=None, control=None):
	ops = {
		'antigravity_projects': antigravity_projects,
		'candidates': candidates,
		'catalog_projects': catalog_projects,
		'conversations': conversations,
		'count_indexed': _count_indexed_conversations,
		'default_conversations': _DEFAULT_CONVERSATIONS,
		'finish_pending': _finish_pending,
		'load_index': _load_conversation_index,
		'maybe_manifest': maybe_write_cleanup_manifest,
		'remove_antigravity': remove_antigravity,
		'restore_antigravity': restore_antigravity,
		'settings': settings,
	}
	return ProjectCleanupScanner(apply=apply, daily_root=daily_root, now=now, config=config, ag_directory=ag_directory, ag_backend=ag_backend, folders=folders, control=control, _ops=ops).run()
# @used-by :func:`cleanup_projects()`
# @used-by :mod:`agent_tools.cleanup`
def conversations(root, ag_projects, backend, homes, catalog):
	return _count_indexed_conversations(root, ag_projects, homes, catalog, _load_conversation_index(backend, homes))
_DEFAULT_CONVERSATIONS = conversations
# @used-by unused
def legacy_initialization(root):
	return dfh_legacy_initialization(root)
# @used-by :func:`record_cleanup_answer()`
def linked(path):
	return dfh_linked(path)
# @used-by unused
def path_key(value):
	return dfh_path_key(value)
# @used-by unused
def prune_folders(value, removed_ids):
	return dfh_prune_folders(value, removed_ids)
# @used-by :func:`agent_tools.cleanup_audit.run_cleanup_report_cli()`
def record_cleanup_answer(body, *, now=None, log_root=None, config=None, manifest_path=None, project_root=None, env=None):
	return record_cleanup_answer_log(body, now=now, log_root=log_root, config=config, manifest_path=manifest_path, project_root=project_root, env=env, settings_fn=settings, linked_fn=linked)
# @used-by :func:`cleanup_projects()`
def remove_antigravity(root, directory, folders, expected, check):
	return dfh_remove_antigravity(root, directory, folders, expected, check, replace_bytes_fn=replace_bytes)
# @used-by :func:`cleanup_projects()`
def restore_antigravity(root, directory, folders):
	return dfh_restore_antigravity(root, directory, folders, create_bytes_fn=create_bytes, replace_bytes_fn=replace_bytes)
