# 2026-12-21 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-21 "Implement standalone code-outline and evidence-excerpt inspection CLI": https://github.com/dmitry-ai/harness/issues/811
from __future__ import annotations
from pathlib import Path
import json
import subprocess
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
# @used-by :mod:`unittest`
class CodeOutlineAndEvidenceExcerptTests(unittest.TestCase):
	# @used-by :meth:`CodeOutlineAndEvidenceExcerptTests.test_01_code_outline_extracts_public_ast_signatures_dict_keys_and_code4_budgets()`
	@staticmethod
	def __sample_module_source() -> str:
		return (
			'from __future__ import annotations\n'
			"CONFIG = {'alpha': 1, 'beta': 2}\n"
			'def _hidden() -> None:\n'
			'\tpass\n'
			'def public_fn(x: int, *, flag: bool=False) -> dict:\n'
			'\tif flag:\n'
			'\t\treturn {"ok": True, "x": x}\n'
			'\treturn {"ok": False, "x": x}\n'
			'class SampleService:\n'
			'\tLIMIT = 10\n'
			'\tdef __init__(self, name: str) -> None:\n'
			'\t\tself.name = name\n'
			'\tdef __private(self) -> None:\n'
			'\t\tpass\n'
			'\tdef run(self, name: str) -> str:\n'
			'\t\treturn name\n'
		)
	# @used-by :mod:`unittest`
	def test_01_code_outline_extracts_public_ast_signatures_dict_keys_and_code4_budgets(self) -> None:
		from Df.Harness.Analysis.CodeOutlineCli import CodeOutlineCli
		with tempfile.TemporaryDirectory() as td:
			mod = Path(td).resolve() / 'sample_mod.py'
			mod.write_text(self.__sample_module_source(), encoding='utf-8')
			res = CodeOutlineCli.code_outline(str(mod))
			self.assertTrue(res['valid'], res)
			self.assertEqual(mod.resolve().as_posix(), res['path'])
			self.assertGreater(res['code4']['file_sloc'], 0)
			self.assertGreater(res['code4']['max_func_sloc'], 0)
			self.assertGreaterEqual(res['code4']['max_mccabe'], 2)
			self.assertEqual(['public_fn'], [f['name'] for f in res['functions']])
			self.assertIn('flag: bool=False', res['functions'][0]['signature'])
			self.assertEqual(['SampleService'], [c['name'] for c in res['classes']])
			self.assertEqual(['__init__', 'run'], [m['name'] for m in res['classes'][0]['methods']])
			self.assertEqual(['alpha', 'beta'], res['dict_keys'].get('CONFIG'))
			cls_res = CodeOutlineCli.code_outline(f'{mod}:SampleService')
			self.assertTrue(cls_res['valid'], cls_res)
			self.assertEqual(['SampleService'], [c['name'] for c in cls_res['classes']])
			self.assertEqual([], cls_res['functions'])
			txt = CodeOutlineCli.format_outline(res)
			self.assertIn('SampleService.__init__', txt)
			self.assertIn('SampleService.run', txt)
			self.assertIn('Dict CONFIG: alpha, beta', txt)
			self.assertIn('CODE-4', txt)
			self.assertTrue(txt.endswith('\n'))
	# @used-by :mod:`unittest`
	def test_02_code_outline_resolves_dotted_module_and_fails_cleanly_on_missing_or_syntax_error(self) -> None:
		from Df.Harness.Analysis.CodeOutlineCli import CodeOutlineCli
		res = CodeOutlineCli.code_outline('Df.Harness.Analysis.CodeOutlineCli', repo_root=WT_ROOT)
		self.assertTrue(res['valid'], res)
		self.assertTrue(any(('CodeOutlineCli' == c['name'] for c in res['classes'])))
		self.assertGreater(res['code4']['max_func_sloc'], 5)
		self.assertGreater(res['code4']['max_mccabe'], 1)
		miss = CodeOutlineCli.code_outline('Df.Harness.NonExistent.MissingModule', repo_root=WT_ROOT)
		self.assertFalse(miss['valid'])
		self.assertIn('not found', miss['error'].lower())
		with tempfile.TemporaryDirectory() as td:
			bad = Path(td).resolve() / 'broken.py'
			bad.write_text('def oops(:\n\tpass\n', encoding='utf-8')
			syn = CodeOutlineCli.code_outline(str(bad))
			self.assertFalse(syn['valid'])
			self.assertIn('syntax error', syn['error'].lower())
	# @used-by :mod:`unittest`
	def test_03_evidence_excerpt_delegates_url_to_evidence_querier_and_reads_local_bundles(self) -> None:
		from Df.Harness.Analysis.CodeOutlineCli import CodeOutlineCli
		with tempfile.TemporaryDirectory() as td:
			proj = Path(td).resolve()
			ev_dir = proj / '\ua616/KB/Evidence/HTTP/docs-example'
			ev_dir.mkdir(parents=True)
			(ev_dir / 'observation.json').write_text(json.dumps({'final_url': 'https://docs.example.com/quota', 'kind': 'get', 'observed_at': '2026-12-21T10:00:00Z', 'status': 200, 'url': 'https://docs.example.com/quota'}), encoding='utf-8')
			body = 'Intro text. ' * 20 + 'Critical section: weekly uniform pacing formula is remaining / time_left. ' + 'Trailing padding. ' * 300
			doc = {'ambiguous_anchors': ['dup-id'], 'anchors': ['intro', 'weekly-pacing', 'dup-id'], 'headings': [{'anchor': 'weekly-pacing', 'level': 2, 'section_anchors': ['weekly-pacing'], 'text': 'Weekly Pacing'}], 'sections': [{'anchor': 'weekly-pacing', 'content': body, 'heading': 'Weekly Pacing', 'section_anchors': ['weekly-pacing']}], 'text': body, 'title': 'Quota Guide', 'word_count': len(body.split())}
			doc_p = ev_dir / 'extracted-html.json'
			doc_p.write_text(json.dumps(doc), encoding='utf-8')
			res_p = CodeOutlineCli.evidence_excerpt(str(doc_p), query='weekly uniform pacing', max_chars=240)
			self.assertTrue(res_p['valid'], res_p)
			self.assertEqual('Quota Guide', res_p['title'])
			self.assertEqual('https://docs.example.com/quota', res_p['url'])
			self.assertEqual(['#intro', '#weekly-pacing'], res_p['anchors'])
			self.assertIn('weekly uniform pacing', res_p['excerpt'])
			self.assertLessEqual(len(res_p['excerpt']), 240)
			res_obs = CodeOutlineCli.evidence_excerpt(str(ev_dir / 'observation.json'), query='weekly uniform pacing', max_chars=200)
			self.assertTrue(res_obs['valid'], res_obs)
			self.assertEqual(doc_p.resolve().as_posix(), res_obs['source_file'])
			res_u = CodeOutlineCli.evidence_excerpt('https://docs.example.com/quota#weekly-pacing', project_root=proj, max_chars=200)
			self.assertTrue(res_u['valid'], res_u)
			self.assertEqual('Quota Guide', res_u['title'])
			self.assertEqual('https://docs.example.com/quota', res_u['url'])
			self.assertIn('#weekly-pacing', res_u['anchors'])
			self.assertNotIn('#dup-id', res_u['anchors'])
			self.assertLessEqual(len(res_u['excerpt']), 200)
			txt = CodeOutlineCli.format_excerpt(res_p)
			self.assertIn('#weekly-pacing', txt)
			self.assertTrue(txt.endswith('\n'))
	# @used-by :mod:`unittest`
	def test_04_cli_registry_registration_live_subprocess_and_independent_of_schema_help(self) -> None:
		from argparse import Namespace
		from Df.Harness.lib import cli_registry_defs, cli_registry_handlers
		cli_registry_defs.dfh_ensure_builtin_plugins(target_cmd='code-outline')
		cli_registry_defs.dfh_ensure_builtin_plugins(target_cmd='evidence-excerpt')
		self.assertIn('code-outline', cli_registry_defs.REGISTRY)
		self.assertIn('evidence-excerpt', cli_registry_defs.REGISTRY)
		h_out = cli_registry_handlers.dfh_exec_code_outline(Namespace(repo=WT_ROOT, target='Df.Harness.Analysis.CodeOutlineCli'))
		self.assertTrue(h_out['valid'])
		self.assertIn('CODE-4', cli_registry_handlers.dfh_format_code_outline(h_out, Namespace(format='text')))
		h_ev = cli_registry_handlers.dfh_exec_evidence_excerpt(Namespace(max_chars=120, project=WT_ROOT, query='', target=str(SCRIPTS / 'README-agent-tools.md')))
		self.assertTrue(h_ev['valid'])
		self.assertIn('Title:', cli_registry_handlers.dfh_format_evidence_excerpt(h_ev, Namespace(format='text')))
		proc = subprocess.run([sys.executable, str(SCRIPTS / 'harness.py'), 'code-outline', str(SCRIPTS / 'Df/Harness/Analysis/CodeOutlineCli.py')], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', check=False, timeout=30)
		self.assertEqual(0, proc.returncode, proc.stderr)
		parsed = json.loads(proc.stdout)
		self.assertTrue(parsed['valid'])
		self.assertGreater(parsed['code4']['max_func_sloc'], 0)
		self.assertGreater(parsed['code4']['max_mccabe'], 0)
		self.assertTrue(any(('CodeOutlineCli' == c['name'] for c in parsed['classes'])))
		probe = subprocess.run([sys.executable, '-c', f'import sys; sys.path.insert(0, {str(SCRIPTS)!r}); from Df.Harness.Analysis.CodeOutlineCli import CodeOutlineCli; print("Df.Harness.Analysis.SchemaHelp" in sys.modules)'], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', check=False, timeout=20)
		self.assertEqual(0, probe.returncode, probe.stderr)
		self.assertEqual('False', probe.stdout.strip())
if '__main__' == __name__:
	unittest.main()