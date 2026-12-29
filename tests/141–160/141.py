# 2026-12-29 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from Df.Harness.Gate.RepoLinkResolver import RepoLinkResolver
from Df.Harness.Grounding.LocalSourceAuditor import LocalSourceAuditor
from Df.Harness.lib.grounding import dfh_markdown_parser
from agent_tools import evidence_loader as _warm_el, path_registry as _warm_pr
import json
import tempfile
import unittest
# 2026-12-29
# "Stratify grounding attribution scope and unify active corpus hydration":
# https://github.com/dmitry-ai/harness/issues/1277
# @used-by :mod:`unittest`
class T141(unittest.TestCase):
	_CODE_URL = 'https://github.com/dmitry-ai/harness/blob/2026-12-29/rules/04-statement-structure.md'
	_TIER0_URL = 'https://github.com/dmitry-ai/harness--meta/blob/2026-12-29/ꙮ/≻/621–640/625.md'
	_WARM = (dfh_markdown_parser(), _warm_el, _warm_pr.project_paths(Path('.'), exact_root=True))
	# 2026-12-29
	# "Stratify grounding attribution scope and unify active corpus hydration":
	# https://github.com/dmitry-ai/harness/issues/1277
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		with tempfile.TemporaryDirectory() as td, patch.object(RepoLinkResolver, 'resolve_blob_with_path', side_effect=self._fake_blob):
			root = Path(td).resolve()
			ok_code = f'See [rules]({self._CODE_URL}) with budget 23033 bytes and 6584 tokens.\n'
			bad_quote = f'See [rules]({self._CODE_URL}) stating «unmatched nonexistent rule wording».\n'
			bad_tier0 = f'Prompt [625]({self._TIER0_URL}) reports 99999 items.\n'
			self.assertEqual([], LocalSourceAuditor(root, ok_code).run())
			self.assertTrue(any(('Verbatim quote' in e for e in LocalSourceAuditor(root, bad_quote).run())))
			self.assertTrue(any(('99999' in e for e in LocalSourceAuditor(root, bad_tier0).run())))
	# 2026-12-29
	# "Stratify grounding attribution scope and unify active corpus hydration":
	# https://github.com/dmitry-ai/harness/issues/1277
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			iss_url, http_url = ('https://github.com/dmitry-ai/harness/issues/1274', 'https://example.com/metrics')
			self._seed_evidence(root, iss_url, http_url)
			disc_md = f'Parent [Issue #1274]({iss_url}) targets 300 SLOC down to 255 SLOC.\n'
			self.assertEqual([], LocalSourceAuditor(root, disc_md).run())
			self.assertEqual([], LocalSourceAuditor(root, disc_md, observed_texts={iss_url: ['Parent epic text.']}).run())
			http_bad = f'Report [metrics]({http_url}) measured 98765 ms.\n'
			http_ok = f'Report [metrics]({http_url}) measured 150 ms.\n'
			self.assertTrue(any(('98765' in e for e in LocalSourceAuditor(root, http_bad).run())))
			self.assertEqual([], LocalSourceAuditor(root, http_ok).run())
	# 2026-12-29
	# "Stratify grounding attribution scope and unify active corpus hydration":
	# https://github.com/dmitry-ai/harness/issues/1277
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		with tempfile.TemporaryDirectory() as td, patch.object(RepoLinkResolver, 'resolve_blob_with_path', side_effect=self._fake_blob):
			root = Path(td).resolve()
			(root / 'source.md').write_text('Order 55110 has 12 rows.\n', encoding='utf-8')
			plan = root / '🕮/Plans/p.md'
			plan.parent.mkdir(parents=True)
			plan.write_text('Plan mentions alpha beta gamma delta.\n', encoding='utf-8')
			doc = root / 'analysis.md'
			md_ok = f'# 1. Check\n\nPrimary [source](source.md) lists 55110.\n\nCode [rules]({self._CODE_URL}) uses 23033 bytes.\n\nPlan [p](🕮/Plans/p.md) sets 255 SLOC.\n'
			md_bad_q = 'Plan [p](🕮/Plans/p.md) says «unmatched plan quote wording here».\n'
			self.assertEqual([], LocalSourceAuditor(root, md_ok, doc_path=doc).run())
			self.assertTrue(any(('Verbatim quote' in e for e in LocalSourceAuditor(root, md_bad_q, doc_path=doc).run())))
	# 2026-12-29
	# "Stratify grounding attribution scope and unify active corpus hydration":
	# https://github.com/dmitry-ai/harness/issues/1277
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		with tempfile.TemporaryDirectory() as td, patch.object(RepoLinkResolver, 'resolve_blob_with_path', side_effect=self._fake_blob):
			root = Path(td).resolve()
			(root / 'source.md').write_text('Order 55110 has 12 rows.\n', encoding='utf-8')
			empty_ok = 'Discourse [Issue #1274](https://github.com/dmitry-ai/harness/issues/1274) mentions `order_id/12345` and «free unlinked phrase».\n'
			empty_calc = 'Unlinked math 18000 + 6000 = 25000 fails.\n'
			mixed_bad = f'Compare [source](source.md) and [rules]({self._CODE_URL}) showing 8888 items.\n'
			mixed_ok = f'Compare [source](source.md) and [rules]({self._CODE_URL}) showing 12 rows and «Lead with conclusion».\n'
			self.assertEqual([], LocalSourceAuditor(root, empty_ok).run())
			self.assertTrue(any(('derived_calc mismatch' in e for e in LocalSourceAuditor(root, empty_calc).run())))
			self.assertTrue(any(('8888' in e for e in LocalSourceAuditor(root, mixed_bad).run())))
			self.assertEqual([], LocalSourceAuditor(root, mixed_ok).run())
	# 2026-12-29
	# "Stratify grounding attribution scope and unify active corpus hydration":
	# https://github.com/dmitry-ai/harness/issues/1277
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			spec = '2026-12-29:rules/04-statement-structure.md'
			with patch('Df.Harness.Gate.RepoLinkResolver.find_local_code_repo', return_value=root), patch('Df.Harness.Gate.RepoLinkResolver.run_git_read', return_value=SimpleNamespace(returncode=0)), patch('Df.Harness.Gate.RepoLinkResolver.GitBatchBlobReader.read_batch_text', return_value={spec: 'Rule text.'}):
				res = RepoLinkResolver(root)
				self.assertEqual(('dmitry-ai/harness@2026-12-29:rules/04-statement-structure.md', 'rules/04-statement-structure.md', 'Rule text.'), res.resolve_blob_with_path(self._CODE_URL))
				self.assertEqual(('dmitry-ai/harness@2026-12-29:rules/04-statement-structure.md', 'Rule text.'), res.resolve_blob(self._CODE_URL))
			dj = root / 'ꘖ/KB/Evidence/HTTP/direct.json'
			dj.parent.mkdir(parents=True)
			dj.write_text(json.dumps({'text': 'Direct metric 777.', 'url': 'https://www.example.org/direct'}), encoding='utf-8')
			self.assertEqual([], LocalSourceAuditor(root, 'Direct [doc](https://example.org/direct) shows 777 ms.\n').run())
			self.assertTrue(any(('55555' in e for e in LocalSourceAuditor(root, 'Direct [doc](https://example.org/direct) shows 55555 ms.\n').run())))
	# 2026-12-29
	# "Stratify grounding attribution scope and unify active corpus hydration":
	# https://github.com/dmitry-ai/harness/issues/1277
	# @used-by :meth:`T141.t1()`
	# @used-by :meth:`T141.t3()`
	# @used-by :meth:`T141.t4()`
	@classmethod
	def _fake_blob(cls, url: str) -> tuple[str, str, str] | None:
		if url == cls._CODE_URL:
			r: tuple[str, str, str] | None = ('dmitry-ai/harness@2026-12-29:rules/04-statement-structure.md', 'rules/04-statement-structure.md', 'Lead with conclusion and 8888 budget tokens.')
		elif url == cls._TIER0_URL:
			r = ('dmitry-ai/harness--meta@2026-12-29:ꙮ/≻/621–640/625.md', 'ꙮ/≻/621–640/625.md', 'Original prompt mentions 42 items.')
		else:
			r = None
		return r
	# 2026-12-29
	# "Stratify grounding attribution scope and unify active corpus hydration":
	# https://github.com/dmitry-ai/harness/issues/1277
	# @used-by :meth:`T141.t2()`
	@staticmethod
	def _seed_evidence(root: Path, iss_url: str, http_url: str) -> None:
		gh = root / 'ꘖ/KB/Evidence/GitHub/dmitry-ai__harness/issue-1274.json'
		gh.parent.mkdir(parents=True)
		gh.write_text(json.dumps({'body': 'Parent epic text.', 'html_url': iss_url, 'title': 'Epic'}), encoding='utf-8')
		hp = root / 'ꘖ/KB/Evidence/HTTP/obs1'
		hp.mkdir(parents=True)
		(hp / 'response.bin').write_text('<html><head><title>Metrics</title></head><body><p>Latency is 150 ms.</p></body></html>', encoding='utf-8')
		(hp / 'observation.json').write_text(json.dumps({'content_type': 'text/html', 'status': 200, 'url': http_url}), encoding='utf-8')
if '__main__' == __name__:
	unittest.main()