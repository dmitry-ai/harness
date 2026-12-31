# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
from Df.Harness.Arch.ReviewerCallFilter import ReviewerCallFilter
from Df.Harness.Gate.FailfastGate import FailfastGate
from Df.Harness.Receipt.ReceiptEventAdapter import ReceiptEventAdapter
from Df.Harness.Tdd.CommandInspector import CommandInspector
from Df.Harness.Tdd.Evaluator import Evaluator
from Df.Harness.Tdd.EventsExtractor import EventsExtractor
from Df.Harness.Tdd.Exemption import Exemption
from Df.Harness.Tdd.OutcomeParser import OutcomeParser
from Df.Harness.lib.completion_checks import dfh_is_client_deliverable_path
from Df.Harness.lib.issue import dfh_is_excluded_meta_rel
from agent_tools.upwork_data import DocxMarkdownExtractor, PdfMarkdownExtractor, discover_pdf_ligature_repairs, extract_attachment_markdown, format_table_bullet_rows, sanitize_kb_markdown
from git_fixture_cache import clone_template_git_repo
import io
import tempfile
import unittest
import zipfile
import zlib
# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
class T28(unittest.TestCase):
	# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		for flag in ('-SkipTests', '-SkipTests:$true', '-SkipTests:true', '-SkipTests:1'):
			info = CommandInspector(f'powershell -NoProfile -ExecutionPolicy Bypass -File "C:\\repo\\build.ps1" {flag}').classify_test_command()
			self.assertFalse(info['is_test_cmd'] or info['is_full_suite'], flag)
		enabled = CommandInspector('pwsh -NoProfile "C:\\repo\\worktrees\\t1\\build.ps1" -SkipTests:$false').classify_test_command()
		self.assertTrue(enabled['is_test_cmd'] and enabled['is_full_suite'])
		full = CommandInspector('powershell -NoProfile -ExecutionPolicy Bypass -File "C:\\repo\\worktrees\\t1\\build.ps1" -VerifyOnly').classify_test_command()
		self.assertTrue(full['is_test_cmd'] and full['is_full_suite'] and full['ordinary_full_suite'])
		self.assertIn('C:\\repo\\worktrees\\t1\\build.ps1', full['target_paths'])
		for cmd in ('powershell -NoProfile -Command Get-Content C:\\repo\\build.ps1', 'powershell -NoProfile -c Test-Path .\\build.ps1', 'powershell -NoProfile -File other.ps1 C:\\repo\\build.ps1'):
			info_no = CommandInspector(cmd).classify_test_command()
			self.assertFalse(info_no['is_test_cmd'] or info_no['is_full_suite'], cmd)
	# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		for cmd in ('php -r "vendor/bin/phpunit"', 'php script.php tests'):
			info = CommandInspector(cmd).classify_test_command()
			self.assertFalse(info['is_test_cmd'] or info['is_full_suite'], cmd)
		for cmd in ('php "C:/repo/vendor/bin/phpunit" --stop-on-failure "C:/repo/app/design/Test"', 'php -d memory_limit=2G vendor/bin/phpunit --stop-on-failure tests'):
			info_f = CommandInspector(cmd).classify_test_command()
			self.assertTrue(info_f['is_test_cmd'] and info_f['is_full_suite'] and info_f['ordinary_full_suite'], cmd)
		for cmd in ('php vendor/bin/phpunit --filter Foo tests', 'php vendor/bin/phpunit tests/Unit/EmailInlineCssTest.php'):
			info_p = CommandInspector(cmd).classify_test_command()
			self.assertTrue(info_p['is_test_cmd'] and (not info_p['is_full_suite']), cmd)
		miss = FailfastGate.missing_failfast_flag('php vendor/bin/phpunit tests')
		self.assertEqual(('phpunit', '--stop-on-failure'), (miss[0], miss[1]))
		self.assertIsNone(FailfastGate.missing_failfast_flag('php vendor/bin/phpunit --stop-on-failure tests'))
		deny, ov = FailfastGate().evaluate('run_command', {'CommandLine': 'php vendor/bin/phpunit tests', 'WaitMsBeforeAsync': 500})
		self.assertTrue(None is deny and None is not ov and '--stop-on-failure' in ov['CommandLine'] and 10000 == ov['WaitMsBeforeAsync'])
	# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = clone_template_git_repo(Path(td).resolve() / 'r')
			events = [
				EventsExtractor.build_file_write_event(1, root / 'tests/21–40/28.py', non_executable=False),
				EventsExtractor.build_command_event(2, 'php vendor/bin/phpunit --stop-on-failure tests/21–40/28.py', ['Command exited with code 1.\nFAILURES!'], cwd=root),
				EventsExtractor.build_file_write_event(3, root / 'scripts/Df/Harness/Tdd/CommandInspector.py', non_executable=False),
				EventsExtractor.build_command_event(4, 'php vendor/bin/phpunit --stop-on-failure tests', ['Command exited with code 0.\nOK (1 test, 4 assertions)'], cwd=root),
			]
			res = Evaluator(events).evaluate()
			self.assertTrue(res['verified'], res)
			self.assertEqual(4, next(iter(res['scopes'].values()))['last_full_green_step'])
	# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		stream = io.BytesIO()
		doc_xml = '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><w:body><w:p><w:pPr><w:pStyle w:val="Heading2"/></w:pPr><w:r><w:t>Audit Scope</w:t></w:r></w:p><w:p><w:pPr><w:pStyle w:val="Heading3"/></w:pPr><w:r><w:t>Tracking Goals</w:t></w:r></w:p><w:tbl><w:tr><w:tc><w:p><w:r><w:t>Metric</w:t></w:r></w:p></w:tc><w:tc><w:p><w:r><w:t>Target</w:t></w:r></w:p></w:tc></w:tr><w:tr><w:tc><w:p><w:r><w:t>Purchase</w:t></w:r></w:p></w:tc><w:tc><w:p><w:r><w:t>100%</w:t></w:r></w:p></w:tc></w:tr></w:tbl><w:p><w:pPr><w:numPr><w:ilvl w:val="0"/><w:numId w:val="2"/></w:numPr></w:pPr><w:r><w:t>Intro - </w:t></w:r><w:r><w:fldChar w:fldCharType="begin"/></w:r><w:r><w:instrText>HYPERLINK "https://loom.com/share/abc123"</w:instrText></w:r><w:r><w:fldChar w:fldCharType="separate"/></w:r><w:r><w:t>Watch Video Overview</w:t></w:r><w:r><w:fldChar w:fldCharType="end"/></w:r></w:p></w:body></w:document>'
		num_xml = '<w:numbering xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:abstractNum w:abstractNumId="7"><w:lvl w:ilvl="0"><w:numFmt w:val="decimal"/></w:lvl></w:abstractNum><w:num w:numId="2"><w:abstractNumId w:val="7"/></w:num></w:numbering>'
		with zipfile.ZipFile(stream, 'w') as archive:
			archive.writestr('word/document.xml', doc_xml)
			archive.writestr('word/numbering.xml', num_xml)
		md = DocxMarkdownExtractor(stream.getvalue()).extract()
		self.assertIn('# Audit Scope', md)
		self.assertIn('## Tracking Goals', md)
		self.assertIn('- Metric: Purchase; Target: 100%', md)
		self.assertIn('1. Intro - [Watch Video Overview](https://loom.com/share/abc123)', md)
	# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		xml_sample = '<pdf2xml><page number="1"><fontspec id="0" size="12" family="Helvetica"/><fontspec id="1" size="16" family="Helvetica-Bold"/><text top="40" left="50" height="18" font="1">Phase 1: Overview</text><text top="80" left="50" height="14" font="0">•</text><text top="80" left="70" height="14" font="1">Goal:</text><text top="80" left="115" height="14" font="0">Fix <a href="https://example.org/checkout">checkout</a> server-</text><text top="98" left="70" height="14" font="0">side pipeline.</text></page></pdf2xml>'
		with patch.object(PdfMarkdownExtractor, '_run_poppler', return_value=xml_sample):
			md_xml = PdfMarkdownExtractor(b'%PDF-1.4').extract()
		self.assertIn('## Phase 1: Overview', md_xml)
		self.assertIn('- **Goal:** Fix [checkout](https://example.org/checkout) server-side pipeline.', md_xml)
		cmap = b'begincmap\n<0010> <FB01>\n<0011> <FB02>\n<0020> <006F>\n<0021> <0065>\n<0022> <0072>\nendcmap'
		bt = b'BT [<0020000E00210022>] TJ ET'
		raw_pdf = b'%PDF-1.4\nstream\n' + zlib.compress(cmap) + b'\nendstream\nstream\n' + zlib.compress(bt) + b'\nendstream'
		self.assertEqual('offer', discover_pdf_ligature_repairs(raw_pdf).get('o er'))
		with patch('agent_tools.upwork_data._find_poppler_tool', return_value=None):
			self.assertEqual('offer', PdfMarkdownExtractor(raw_pdf).extract())
	# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		self.assertEqual(['- Channel: Web; Events: 42'], format_table_bullet_rows([[' Web ', ' 42 ']], ['Channel', 'Events']))
		self.assertEqual('- Channel: Web; Events: 42', sanitize_kb_markdown('| Channel | Events |\n| --- | --- |\n| Web | 42 |'))
		self.assertEqual('- Channel: Web; Events: 42', extract_attachment_markdown('report.csv', b'Channel,Events\nWeb,42\n'))
	# 2026-12-26 "Fix false positives in turn path-classification predicates": https://github.com/dmitry-ai/harness/issues/991
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			self.assertFalse(dfh_is_client_deliverable_path(base / 'Ⰿ/≻/♕/⛯/app/Foo.php', base))
			self.assertTrue(dfh_is_client_deliverable_path(base / 'letters/reply.md', base))
			self.assertTrue(dfh_is_client_deliverable_path(base / 'Ⰿ/≻/♕/draft.md', base))
			self.assertTrue(dfh_is_excluded_meta_rel('.git') and dfh_is_excluded_meta_rel('sub/.git') and dfh_is_excluded_meta_rel('.git/HEAD'))
			self.assertFalse(dfh_is_excluded_meta_rel('.gitignore') or dfh_is_excluded_meta_rel('app/Foo.php'))
			bound_cmd = f'$dst = "{base.as_posix()}"; foreach ($f in @("a.txt")) {{ Copy-Item -Force a.txt "$dst/$f" }}'
			self.assertTrue(bool(CommandInspector.shell_write_targets(bound_cmd, cwd=base)))
			self.assertTrue(ReviewerCallFilter.is_unsafe_reviewer_command(bound_cmd))
			self.assertTrue(ReviewerCallFilter.is_unsafe_reviewer_command(f'echo pwn > {base.as_posix()}/$f'))
	# 2026-12-30
	# "Recognize magento-phpunit-check and clean PHP worktree-land transitions in TDD Evaluator":
	# https://github.com/dmitry-ai/harness/issues/1424
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		full = CommandInspector('python harness.py magento-phpunit-check C:/repo/Catalog/Test').classify_test_command()
		self.assertTrue(full['is_test_cmd'] and full['is_full_suite'] and full['ordinary_full_suite'])
		one = CommandInspector('python harness.py magento-phpunit-check C:/repo/Catalog/Test/Image.php').classify_test_command()
		self.assertTrue(one['is_test_cmd'] and (not one['is_full_suite']))
		jxml = CommandInspector('python harness.py magento-phpunit-check --junit-xml out.xml').classify_test_command()
		self.assertFalse(jxml['is_test_cmd'] or jxml['is_full_suite'])
		land = OutcomeParser('Command exited with code 0.\nCommand output:\n{"landed": true, "main_repo": "C:/repo", "test_result": null, "test_runs": 0, "valid": true}').parse()
		self.assertTrue(land['worktree_land_landed'] and (not land['worktree_land_full_green']) and 'C:/repo' == land['worktree_land_main_repo'])
	# 2026-12-30
	# "Recognize magento-phpunit-check and clean PHP worktree-land transitions in TDD Evaluator":
	# https://github.com/dmitry-ai/harness/issues/1424
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = clone_template_git_repo(Path(td).resolve() / 'm')
			wt = root / 'ꘖ/data/worktrees/php1'
			t_file, t_dir = (wt / 'Catalog/Test/Image.php', wt / 'Catalog/Test')
			t_dir.mkdir(parents=True)
			(wt / 'Catalog/Plugin').mkdir(parents=True)
			land_out = f'Command exited with code 0.\nCommand output:\n{{"landed": true, "main_repo": "{root.as_posix()}", "test_result": null, "test_runs": 0, "valid": true}}'
			base_ev = [
				EventsExtractor.build_file_write_event(1, t_file, non_executable=False),
				EventsExtractor.build_command_event(2, f'python harness.py magento-phpunit-check "{t_file.as_posix()}"', ['Command exited with code 1.\nFAIL'], cwd=wt),
				EventsExtractor.build_file_write_event(3, wt / 'Catalog/Plugin/Image.php', non_executable=False),
			]
			land_ev = EventsExtractor.build_command_event(5, f'python harness.py worktree-land "{wt.as_posix()}"', [land_out], cwd=root)
			res_ok = Evaluator([*base_ev, EventsExtractor.build_command_event(4, f'python harness.py magento-phpunit-check "{t_dir.as_posix()}"', ['Command exited with code 0.\nPASS'], cwd=wt), land_ev]).evaluate()
			self.assertTrue(res_ok['verified'], res_ok)
			self.assertEqual('LANDED', next(iter(res_ok['scopes'].values()))['state'])
			res_no = Evaluator([*base_ev, land_ev]).evaluate()
			self.assertFalse(res_no['verified'])
			self.assertNotEqual('LANDED', next(iter(res_no['scopes'].values()))['state'])
	# 2026-12-30
	# "Recognize magento-phpunit-check and clean PHP worktree-land transitions in TDD Evaluator":
	# https://github.com/dmitry-ai/harness/issues/1424
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		self.assertFalse(CommandInspector('python harness.py magento-phpunit-check --format text').classify_test_command()['is_test_cmd'])
		boot_cmd = CommandInspector('python harness.py magento-phpunit-check --bootstrap C:/m/dev/tests/unit/framework/bootstrap.php C:/repo/Catalog/Test').classify_test_command()
		self.assertTrue(boot_cmd['is_test_cmd'] and boot_cmd['is_full_suite'] and boot_cmd['ordinary_full_suite'])
		with tempfile.TemporaryDirectory() as td:
			root = clone_template_git_repo(Path(td).resolve() / 'm')
			wt = root / 'ꘖ/data/worktrees/php2'
			t_dir, t_file = (wt / 'Catalog/Test', wt / 'Catalog/Test/A.php')
			t_dir.mkdir(parents=True)
			(wt / '.git').write_text('gitdir: ../.git/worktrees/php2\n', encoding='utf-8')
			deny, _ = FailfastGate().evaluate('run_command', {'CommandLine': f'python scripts/harness.py magento-phpunit-check "{t_dir.as_posix()}"', 'cwd': wt.as_posix()})
			self.assertIsNone(deny)
			rec = {'exit_code': 0, 'kind': 'worktree_merge', 'main_repo': root.as_posix(), 'ok': True, 'platform': 'opencode', 'ts': '2026-12-30T10:00:02Z', 'worktree_path': wt.as_posix()}
			merged = ReceiptEventAdapter.merge_tdd_events([EventsExtractor.build_command_event(2, f'python harness.py worktree-land "{wt.as_posix()}"', ['Command exited with code 0.'], cwd=root)], [rec], step_timestamps={2: '2026-12-30T10:00:01Z'})
			rec_ev = next((e for e in merged if e.get('from_receipt')))
			self.assertTrue(rec_ev['outcome']['worktree_land_landed'] and (not rec_ev['outcome']['worktree_land_full_green']) and 2 == rec_ev['step'])
			land_out = f'Command exited with code 0.\nCommand output:\n{{"landed": true, "main_repo": "{root.as_posix()}", "test_result": null, "test_runs": 0, "valid": true}}'
			c_ev = [EventsExtractor.build_file_write_event(1, t_file, non_executable=False), EventsExtractor.build_command_event(2, f'python harness.py magento-phpunit-check "{t_file.as_posix()}"', ['Command exited with code 1.\nFAIL'], cwd=wt), EventsExtractor.build_file_write_event(3, wt / 'Catalog/A.php', non_executable=False), EventsExtractor.build_command_event(4, f'python harness.py magento-phpunit-check "{t_dir.as_posix()}" && python harness.py worktree-land "{wt.as_posix()}"', [land_out], cwd=wt)]
			res_c = Evaluator(c_ev).evaluate()
			self.assertTrue(res_c['verified'] and 'LANDED' == next(iter(res_c['scopes'].values()))['state'], res_c)
	# 2026-12-31
	# "Resolve worktree checkout in Exemption.is_write_event_exempt":
	# https://github.com/dmitry-ai/harness/issues/1517
	# @used-by :mod:`unittest`
	def t11(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = clone_template_git_repo(Path(td).resolve() / 'm')
			gone_wt = root / 'ꘖ/data/worktrees/landed1'
			live_wt = root / 'ꘖ/data/worktrees/live1'
			live_wt.mkdir(parents=True)
			(live_wt / '.git').write_text('gitdir: ../.git/worktrees/live1\n', encoding='utf-8')
			self.assertFalse(Exemption.is_write_event_exempt(gone_wt / 'tests/1–20/1.py', str(root), git_non_exec_fn=lambda r, rel, **kw: r == root))
			self.assertTrue(Exemption.is_write_event_exempt(live_wt / 'tests/1–20/1.py', str(root), git_non_exec_fn=lambda r, rel, **kw: r == live_wt and 'tests/1–20/1.py' == rel))
			self.assertTrue(Exemption.is_write_event_exempt(root / 'tests/1–20/1.py', str(root), git_non_exec_fn=lambda r, rel, **kw: r == root and 'tests/1–20/1.py' == rel))
			land_out = f'Command exited with code 0.\nCommand output:\n{{"landed": true, "main_repo": "{root.as_posix()}", "test_result": {{"ok": true, "valid": true}}, "test_runs": 1, "valid": true}}'
			t_f = gone_wt / 'tests/1–20/1.py'
			evs = [EventsExtractor.build_file_write_event(1, t_f), EventsExtractor.build_command_event(2, f'python -m pytest -x "{t_f.as_posix()}"', ['Command exited with code 1.\nFAILED'], cwd=gone_wt), EventsExtractor.build_file_write_event(3, gone_wt / 'scripts/a.py', non_executable=False), EventsExtractor.build_command_event(4, f'python harness.py worktree-land "{gone_wt.as_posix()}"', [land_out], cwd=root)]
			res = Evaluator(evs).evaluate()
			self.assertTrue(res['verified'], res)