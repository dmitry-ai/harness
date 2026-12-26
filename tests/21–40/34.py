# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
from Df.Harness.lib.path_discovery import dfh_candidate_discovery_roots
from agent_tools.issues.repo_locator import clear_repo_locator_cache, find_local_code_repo
from agent_tools.path_registry import load_registry, store_value, var_value
import json
import tempfile
import unittest
# 2026-12-26 "Register Software search root in paths.json for CLI external repo resolution": https://github.com/dmitry-ai/harness/issues/979
class T34(unittest.TestCase):
	# 2026-12-26 "Register Software search root in paths.json for CLI external repo resolution": https://github.com/dmitry-ai/harness/issues/979
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		paths_file = Path(__file__).resolve().parents[2] / 'paths.json'
		raw = json.loads(paths_file.read_text(encoding='utf-8'))
		roots = raw['harness_stores']['code_repo_search_roots']
		self.assertIn('${PROVISION_CODE}/Software', roots)
		reg = load_registry(paths_file)
		expanded = list(store_value('code_repo_search_roots', registry=reg))
		self.assertIn(f"{var_value('PROVISION_CODE', registry=reg)}/Software", expanded)
	# 2026-12-26 "Register Software search root in paths.json for CLI external repo resolution": https://github.com/dmitry-ai/harness/issues/979
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			repo = root / 'Software' / 'IntelliJ IDEA' / '\u2c0f' / '\u227b' / '\u2655' / '\u26ef' / '\U0001d40f'
			(repo / '.git').mkdir(parents=True)
			(repo / '.git' / 'config').write_text('[remote "origin"]\n\turl = https://github.com/dmitrii-fediuk/IntelliJ_IDEA.git\n', encoding='utf-8')
			reg_file = root / 'paths.json'
			reg_data = {'harness_stores': {'code_repo_search_roots': ['${PROVISION_CODE}/Software']}, 'project_overlays': {'candidates': [], 'discovery_globs': [], 'discovery_roots': []}, 'project_profiles': {'default': {'fs_version': 1, 'journal_version': 3, 'paths': {}}}, 'relocations': {}, 'tools': {}, 'variables': {'PROVISION_CODE': root.as_posix()}, 'version': 1}
			reg_file.write_text(json.dumps(reg_data), encoding='utf-8')
			reg = load_registry(reg_file)
			roots = list(store_value('code_repo_search_roots', registry=reg))
			clear_repo_locator_cache()
			try:
				with patch('agent_tools.path_registry.load_registry', return_value=reg), patch('agent_tools.path_registry.store_value', return_value=roots):
					found = find_local_code_repo('dmitrii-fediuk/IntelliJ_IDEA')
			finally:
				clear_repo_locator_cache()
			self.assertEqual(repo, found)
	# 2026-12-26 "Add clients/m/* discovery glob in paths.json": https://github.com/dmitry-ai/harness/issues/992
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		paths_file = Path(__file__).resolve().parents[2] / 'paths.json'
		raw = json.loads(paths_file.read_text(encoding='utf-8'))
		globs = raw['project_overlays']['discovery_globs']
		self.assertIn('${DF_CLIENTS}m/*', globs)
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			proj = root / 'clients' / 'm' / 'latest'
			(proj / '\ua616').mkdir(parents=True)
			(proj / '\ua616/paths.json').write_text(json.dumps({'fs_version': 2, 'journal_version': 3, 'profile': 'v2', 'version': 1}), encoding='utf-8')
			reg_data = {'harness_stores': {}, 'project_overlays': {'candidates': ['\ua616/paths.json'], 'discovery_globs': ['${DF_CLIENTS}m/*'], 'discovery_roots': []}, 'project_profiles': {'default': {'fs_version': 1, 'journal_version': 3, 'paths': {}}, 'v2': {'fs_version': 2, 'journal_version': 3, 'paths': {}}}, 'relocations': {}, 'tools': {}, 'variables': {'DF_CLIENTS': f"{(root / 'clients').as_posix()}/"}, 'version': 1}
			reg_file = root / 'paths.json'
			reg_file.write_text(json.dumps(reg_data), encoding='utf-8')
			reg = load_registry(reg_file)
			_, cands = dfh_candidate_discovery_roots(reg)
			self.assertIn(proj, cands)