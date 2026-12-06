# 2026-11-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import override
from unittest.mock import patch
import json
import sys
import tempfile
import unittest
SCRIPTS = Path(__file__).resolve().parents[1] / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
from agent_tools import journal, path_registry as pr, storage
# 2026-11-24
# "Accelerate project_paths and overlay link resolution with fast-path caching":
# https://github.com/dmitry-ai/harness/issues/174
class PathRegistryPerformanceTests(unittest.TestCase):
	# 2026-11-26
	# "Apply cross-reference annotations across Harness Python and JavaScript":
	# https://github.com/dmitry-ai/harness/issues/305
	# @used-by :meth:`unittest.TestCase.tearDown()`
	# @used-by :mod:`unittest`
	# @see :meth:`unittest.TestCase.tearDown()`
	@override
	def tearDown(self) -> None:
		pr.clear_registry_cache()
	# 2026-12-07 "Add importtime cold-start probes and non-temp path regression tests": https://github.com/dmitry-ai/harness/issues/560
	# @used-by :mod:`unittest`
	def test_canonical_global_hooks_omits_duplicate_markdown_slop_gate_entry(self) -> None:
		from Df.Harness.Upwork.GlobalCustomizationManager import GlobalCustomizationManager
		wt_root = SCRIPTS.parent
		canon = GlobalCustomizationManager.canonical_global_hooks(wt_root)
		manifest = json.loads((wt_root / 'platforms/antigravity/hooks.json').read_text(encoding='utf-8'))
		self.assertNotIn('doc4-anti-slop-gate', canon)
		self.assertEqual(canon, manifest)
		write_cmds: list[str] = []
		md_slop_cmds: list[str] = []
		for section in canon.values():
			for group in section.get('PreToolUse') or ():
				matcher = str(group.get('matcher') or '')
				for hk in group.get('hooks') or ():
					cmd = str(hk.get('command') or '')
					if 'check_markdown_slop.py' in cmd:
						md_slop_cmds.append(cmd)
					if 'write_file' in matcher or 'edit_file' in matcher:
						write_cmds.append(cmd)
		self.assertEqual([], md_slop_cmds)
		self.assertEqual(1, len(write_cmds), write_cmds)
		self.assertIn('check_rules_and_server_gate.py', write_cmds[0])
	# @used-by :mod:`unittest`
	def test_data_dir_for_supports_exact_root_and_state_dir_skips_host_scan(self) -> None:
		with tempfile.TemporaryDirectory() as tmp:
			proj = Path(tmp).resolve() / 'proj'
			(proj / '\ua616/data').mkdir(parents=True)
			j_dir = proj / '\ua66e'
			j_dir.mkdir(parents=True)
			with patch.object(pr, 'resolve_project_root', side_effect=AssertionError('exact_root must skip resolve_project_root')):
				self.assertEqual((proj / '\ua616/data').resolve(), storage.data_dir_for(proj, exact_root=True))
			with patch.object(pr, '_refresh_known_overlay_links', side_effect=AssertionError('must not scan host overlays')):
				s_dir = journal.state_dir(j_dir)
			self.assertEqual((proj / '\ua616/data/.journal').resolve(), s_dir.parent.resolve())
	# 2026-12-07 "Add importtime cold-start probes and non-temp path regression tests": https://github.com/dmitry-ai/harness/issues/560
	# @used-by :mod:`unittest`
	def test_non_temp_overlay_scan_and_scratch_md_skip_journal_disk_inspection(self) -> None:
		from Df.Harness.Hook.RulesServerGate import RulesServerGate
		from Df.Harness.Path import ProjectPaths as pp_mod
		from Df.Harness.lib import hook_markdown_ops, path_discovery, path_resolve, path_schema, path_state
		from Df.Harness.lib.path_template import dfh_path_key
		journal_calls: list[Path] = []
		orig_inspect = path_schema.dfh_inspect_journal_dir_on_disk
		# @used-by :meth:`PathRegistryPerformanceTests.test_non_temp_overlay_scan_and_scratch_md_skip_journal_disk_inspection()`
		def _spy_inspect(jdir: Path, reg) -> tuple:
			journal_calls.append(jdir)
			return orig_inspect(jdir, reg)
		with tempfile.TemporaryDirectory() as tmp:
			base = Path(tmp).resolve()
			proj, ov_proj, linked_repo = (base / 'proj', base / 'ov_proj', base / 'linked_repo')
			for rel in ('\ua616/data/scratch', '\ua66e/\u227b/1\u201320', '\ua66e/\u227a/1\u201320'):
				(proj / rel).mkdir(parents=True)
				(ov_proj / rel).mkdir(parents=True)
			(ov_proj / '\ua66e/\u227b/1\u201320/1.md').write_text('req\n', encoding='utf-8')
			linked_repo.mkdir()
			(ov_proj / '.agents').mkdir()
			(ov_proj / '.agents/paths.json').write_text(json.dumps({'version': 1, 'linked_roots': [linked_repo.as_posix()]}), encoding='utf-8')
			scratch_md = proj / '\ua616/data/scratch/answer-0123456789abcdef0123456789abcdef01234567.md'
			with patch.object(path_state, 'dfh_is_under_tempdir', return_value=False), patch.object(path_schema, 'dfh_inspect_journal_dir_on_disk', side_effect=_spy_inspect), patch.object(pp_mod, 'dfh_inspect_journal_dir_on_disk', side_effect=_spy_inspect):
				pr.clear_registry_cache()
				reg = path_resolve.dfh_load_registry()
				_, host_cands = path_discovery.dfh_candidate_discovery_roots(reg)
				links, _ = path_discovery._scan_overlay_links((ov_proj, *host_cands), reg)
				self.assertEqual(ov_proj.resolve(), links.get(dfh_path_key(linked_repo)))
				self.assertEqual([], journal_calls)
				pr.clear_registry_cache()
				self.assertEqual(proj.resolve(), path_resolve.dfh_resolve_project_root(scratch_md))
				self.assertEqual([], journal_calls)
				self.assertIsNone(hook_markdown_ops.dfh_check_markdown_content('Clean single sentence.  \n', path=scratch_md))
				dec = RulesServerGate({'cwd': str(proj), 'toolCall': {'name': 'write_file', 'args': {'Path': str(scratch_md), 'Content': 'Clean single sentence.  \n'}}}).run()
				self.assertEqual('allow', dec.get('decision'), dec)
				self.assertEqual([], journal_calls)
	# @used-by :mod:`unittest`
	def test_project_paths_fast_cache_hits_and_invalidates_on_fs_mutations(self) -> None:
		with tempfile.TemporaryDirectory() as tmp:
			proj = Path(tmp).resolve() / 'proj'
			(proj / '\ua616').mkdir(parents=True)
			j_dir = proj / '\ua66e'
			j_dir.mkdir(parents=True)
			pp1 = pr.project_paths(j_dir)
			self.assertEqual(1, pp1.fs_version)
			self.assertEqual(3, pp1.journal_version)
			with patch.object(pr, 'resolve_project_root', side_effect=AssertionError('fast cache must skip resolve_project_root')), patch.object(pr, '_journal_cache_sig', side_effect=AssertionError('fast cache must skip 14-stat journal sig')):
				pp2 = pr.project_paths(j_dir)
			self.assertIs(pp1, pp2)
			(j_dir / 'req').mkdir()
			pp_v1j = pr.project_paths(j_dir)
			self.assertEqual(1, pp_v1j.journal_version)
			(proj / '\U0001f56e').mkdir()
			pp_v2 = pr.project_paths(proj)
			self.assertEqual(2, pp_v2.fs_version)
			(proj / '.agents').mkdir()
			(proj / '.agents/paths.json').write_text(json.dumps({'version': 1, 'paths': {'agent_dir': '${PROJECT_ROOT}/_custom_agent'}}), encoding='utf-8')
			pp_ov = pr.project_paths(proj)
			self.assertEqual((proj / '_custom_agent').resolve(), pp_ov.agent_dir)
			(proj / '.agents/paths.json').write_text(json.dumps({'version': 1, 'paths': {'agent_dir': '${PROJECT_ROOT}/_edited_agent'}}), encoding='utf-8')
			pp_ov2 = pr.project_paths(proj)
			self.assertEqual((proj / '_edited_agent').resolve(), pp_ov2.agent_dir)
	# @used-by :mod:`unittest`
	def test_project_paths_lru_retains_more_than_256_entries(self) -> None:
		with tempfile.TemporaryDirectory() as tmp:
			base = Path(tmp).resolve()
			pr.clear_registry_cache()
			for idx in range(280):
				p = base / f'p_{idx}'
				p.mkdir()
				pr.project_paths(p, exact_root=True)
			self.assertGreaterEqual(len(pr._PROJECT_PATHS_CACHE), 280)
	# @used-by :mod:`unittest`
	def test_refresh_known_overlay_links_uses_ttl_and_resets_on_clear(self) -> None:
		pr.clear_registry_cache()
		reg = pr.load_registry()
		with patch.object(pr, '_candidate_discovery_roots', wraps=pr._candidate_discovery_roots) as spy:
			first = pr._refresh_known_overlay_links(reg)
			second = pr._refresh_known_overlay_links(reg)
			self.assertEqual(first, second)
			self.assertEqual(1, spy.call_count)
			pr.clear_registry_cache()
			pr._refresh_known_overlay_links(reg)
			self.assertEqual(2, spy.call_count)
	# @used-by :mod:`unittest`
	def test_resolve_project_root_skips_host_overlay_scan_for_temp_subdirs(self) -> None:
		with tempfile.TemporaryDirectory() as tmp:
			proj = Path(tmp).resolve() / 'temp_proj'
			(proj / '\ua616').mkdir(parents=True)
			j_dir = proj / '\ua66e'
			j_dir.mkdir(parents=True)
			with patch.object(pr, '_refresh_known_overlay_links', side_effect=AssertionError('must not scan host overlays for temp dir')):
				self.assertEqual(proj.resolve(), pr.resolve_project_root(j_dir))
if '__main__' == __name__:
	unittest.main()
