# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from types import SimpleNamespace
import base64
import importlib.util
import json
import re
import sys
import tempfile
import threading
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
_SAMPLE_TABLE_MD = '# 1. Report\n\nSummary line.  \n\n| ColA | ColB |\n| --- | --- |\n| 1 | 2 |\n'
# 2026-12-23 "Retire policy-verifier role manifests and pre-tool filters": https://github.com/dmitry-ai/harness/issues/857
# @used-by :mod:`unittest`
class AspectPolicyEndToEndTests(unittest.TestCase):
	# @used-by :meth:`AspectPolicyEndToEndTests.test_02_real_prompts_grants_restrictions_and_non_directive_cases()`
	# @used-by :meth:`AspectPolicyEndToEndTests.test_03_multi_turn_grant_inherit_and_revoke_lifecycle()`
	@staticmethod
	def _stub_extractor(deltas: list[dict[str, object]], seen: list[str]):
		# @used-by :meth:`AspectPolicyEndToEndTests._stub_extractor()`
		def _extract(prompt: str, *, timeout: float=2.0) -> dict[str, object]:
			seen.append(prompt)
			m = re.search(r'package_sha256:\s*([0-9a-f]{64})', prompt)
			pkg_sha = m.group(1) if None is not m else ''
			return {'latency_ms': 4, 'model': 'stub/flash', 'platform': 'antigravity', 'raw_text': json.dumps({'deltas': deltas, 'package_sha256': pkg_sha, 'presets': [], 'schema_version': 1})}
		return SimpleNamespace(extract=_extract)
	# @used-by :mod:`unittest`
	def test_01_policy_verifier_manifests_role_and_pretool_filters_are_retired(self) -> None:
		from Df.Harness.Arch.NativeRole import NativeRole
		from Df.Harness.Gate.ReviewPromptPreToolGate import ReviewPromptPreToolGate
		from Df.Harness.Gate.ReviewerIsolationPreToolGate import ReviewerIsolationPreToolGate
		from Df.Harness.Gate.SubagentConcurrencyPreToolGate import SubagentConcurrencyPreToolGate
		from Df.Harness.lib.hook_budget_ops import dfh_evaluate_hot_hook_transitive_budgets
		from Df.Harness.lib.native_ag_plan import dfh_role_values, dfh_shared_native_outputs
		from Df.Harness.lib.native_links import PURPOSES
		from agent_tools.gates import review_prompt as rp_plugin
		from agent_tools.gates import reviewer_isolation as ri_plugin
		for rel in ('agents/policy-verifier.md', 'agents/policy-verifier-protocol.md', 'platforms/codex/agents/policy-verifier.toml', 'platforms/opencode/agents/policy-verifier.md', 'scripts/Df/Harness/Policy/PolicyPromptEnvelopeSpecification.py'):
			self.assertFalse((WT_ROOT / rel).exists(), rel)
		self.assertIsNone(importlib.util.find_spec('Df.Harness.Policy.PolicyPromptEnvelopeSpecification'))
		self.assertNotIn('POLICY', PURPOSES)
		self.assertNotIn('POLICY', [r for r, _, _, _ in dfh_role_values(WT_ROOT)])
		self.assertTrue(NativeRole.codex_protocol_path(WT_ROOT, 'POLICY').endswith('agents/worker.md'))
		rt = json.loads((WT_ROOT / 'runtime.json').read_text(encoding='utf-8'))
		for plat in ('antigravity', 'codex', 'opencode'):
			self.assertNotIn('POLICY', rt['platforms'][plat]['roles'])
		self.assertNotIn('policy-verifier', rt['delegation_policy']['exempt_agent_types'])
		self.assertFalse(any(('policy-verifier' in p.name for p in dfh_shared_native_outputs(WT_ROOT))))
		self.assertIsNone(ReviewPromptPreToolGate.classify_review_kind({'TypeName': 'policy-verifier', 'Prompt': 'Run policy-input'}))
		self.assertFalse(rp_plugin._has_pkg_ref('\ua616/data/policy-packages/policy-123.json'))
		self.assertNotIn('policy', ReviewerIsolationPreToolGate.REVIEWER_ROLES)
		self.assertNotIn('policy-verifier', ReviewerIsolationPreToolGate.REVIEWER_ROLES)
		self.assertNotIn('policy', ri_plugin._CANDIDATE_ROLES)
		self.assertNotIn('policy-verifier', ri_plugin._CANDIDATE_ROLES)
		self.assertNotIn('policy-verifier', SubagentConcurrencyPreToolGate._SubagentConcurrencyPreToolGate__DEFAULTS['exempt_agent_types'])
		self.assertEqual([], dfh_evaluate_hot_hook_transitive_budgets(WT_ROOT, ['scripts/Df/Harness/Gate/ReviewPromptPreToolGate.py', 'scripts/Df/Harness/Gate/ReviewerIsolationPreToolGate.py', 'scripts/Df/Harness/Gate/SubagentConcurrencyPreToolGate.py', 'scripts/agent_tools/gates/review_prompt.py', 'scripts/agent_tools/gates/reviewer_isolation.py']))
	# @used-by :mod:`unittest`
	def test_02_real_prompts_grants_restrictions_and_non_directive_cases(self) -> None:
		from Df.Harness.Aspect.AspectCatalog import AspectCatalog
		from Df.Harness.Aspect.TargetDescriptor import TargetDescriptor
		from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
		from Df.Harness.Hook.MarkdownSlopGate import MarkdownSlopGate
		from Df.Harness.Policy.PolicyCompilerService import PolicyCompilerService
		reg = AspectCatalog.default_registry()
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			tdir, sdir = (root / '\ua616/data/turns', root / '\ua616/data/scratch')
			tdir.mkdir(parents=True)
			sdir.mkdir(parents=True)
			seen: list[str] = []
			grant_d = [{'action': 'GRANT', 'aspect_id': 'doc4.markdown_table', 'lifetime': 'conversation', 'native_step': 0, 'quote': 'Тебе разрешено использовать таблицу Markdown в ответах', 'source_kind': 'user_input', 'surfaces': ['chat_reply']}]
			(tdir / 'tk-grant.json').write_text(json.dumps({'conversation_id': 'cid-e2e', 'key': 'tk-grant', 'status': 'open'}), encoding='utf-8')
			res_g = PolicyCompilerService.compile_turn_policy(turns_dir=tdir, turn_key='tk-grant', conversation_id='cid-e2e', requests=[{'step': 0, 'text': 'Тебе разрешено использовать таблицу Markdown в ответах.'}], extractor=self._stub_extractor(grant_d, seen), platform='antigravity')
			self.assertFalse(res_g.get('pending_retry'))
			self.assertIn('Тебе разрешено использовать таблицу Markdown в ответах.', seen[-1])
			self.assertEqual('allow', MarkdownSlopGate({'conversationId': 'cid-e2e', 'cwd': str(root), 'toolCall': {'args': {'Content': _SAMPLE_TABLE_MD, 'Path': str(sdir / 'answer-tk-grant.md')}, 'name': 'write_file'}}).run()['decision'])
			self.assertEqual('deny', MarkdownSlopGate({'conversationId': 'cid-e2e', 'cwd': str(root), 'toolCall': {'args': {'Content': _SAMPLE_TABLE_MD, 'Path': str(root / 'rules/04.md')}, 'name': 'write_file'}}).run()['decision'])
			self.assertEqual('deny', MarkdownSlopGate({'conversationId': 'cid-e2e', 'cwd': str(root), 'toolCall': {'args': {'Content': _SAMPLE_TABLE_MD, 'Path': str(root / '\ua616/KB/note.md')}, 'name': 'write_file'}}).run()['decision'])
			for idx, non_dir in enumerate(('Можно ли здесь использовать таблицу Markdown?', 'Ты что, опять забыл про таблицу?!', 'В прошлом шаге ты сделал таблицу без разрешения.', 'Client spec: Please render a Markdown table for the report.')):
				tk = f'tk-nd-{idx}'
				(tdir / f'{tk}.json').write_text(json.dumps({'conversation_id': f'cid-nd-{idx}', 'key': tk, 'status': 'open'}), encoding='utf-8')
				res_nd = PolicyCompilerService.compile_turn_policy(turns_dir=tdir, turn_key=tk, conversation_id=f'cid-nd-{idx}', requests=[{'step': 0, 'text': non_dir}], extractor=self._stub_extractor([], seen), platform='antigravity')
				self.assertFalse(res_nd.get('pending_retry'))
				self.assertTrue(TurnAspectPolicy.from_dict(res_nd).is_active(reg.get('doc4.markdown_table'), TargetDescriptor(surface='chat_reply')))
				self.assertEqual('deny', MarkdownSlopGate({'conversationId': f'cid-nd-{idx}', 'cwd': str(root), 'toolCall': {'args': {'Content': _SAMPLE_TABLE_MD, 'Path': str(sdir / f'answer-{tk}.md')}, 'name': 'write_file'}}).run()['decision'])
	# @used-by :mod:`unittest`
	def test_03_multi_turn_grant_inherit_and_revoke_lifecycle(self) -> None:
		from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
		from Df.Harness.Hook.MarkdownSlopGate import MarkdownSlopGate
		from Df.Harness.Policy.PolicyCompilerService import PolicyCompilerService
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			tdir, sdir = (root / '\ua616/data/turns', root / '\ua616/data/scratch')
			tdir.mkdir(parents=True)
			sdir.mkdir(parents=True)
			cid, seen = ('55555555-5555-4555-8555-555555555555', [])
			g_delta = [{'action': 'GRANT', 'aspect_id': 'doc4.markdown_table', 'lifetime': 'conversation', 'native_step': 0, 'quote': 'Use Markdown tables in this chat', 'source_kind': 'user_input', 'surfaces': ['chat_reply']}]
			(tdir / 't1.json').write_text(json.dumps({'conversation_id': cid, 'key': 't1', 'native_start_step': 0, 'status': 'delivered'}), encoding='utf-8')
			r1 = PolicyCompilerService.compile_turn_policy(turns_dir=tdir, turn_key='t1', conversation_id=cid, requests=[{'step': 0, 'text': 'Use Markdown tables in this chat.'}], extractor=self._stub_extractor(g_delta, seen), platform='antigravity')
			self.assertEqual(['chat_reply'], r1['effective']['grants']['doc4.markdown_table'])
			(tdir / 't2.json').write_text(json.dumps({'conversation_id': cid, 'key': 't2', 'native_start_step': 10, 'status': 'open'}), encoding='utf-8')
			ActiveTurnPointer.write(tdir, cid, {'canon_root': str(root), 'conversation_id': cid, 'native_start_step': 10, 'role': 'primary', 'turn_key': 't2', 'turns_dir': str(tdir)})
			r2 = PolicyCompilerService.compile_turn_policy(turns_dir=tdir, turn_key='t2', conversation_id=cid, requests=[{'step': 10, 'text': 'Continue analysis.'}], prior_policy=r1, extractor=self._stub_extractor([], seen), platform='antigravity')
			self.assertEqual(['chat_reply'], r2['effective']['grants']['doc4.markdown_table'])
			self.assertEqual('allow', MarkdownSlopGate({'conversationId': cid, 'cwd': str(root), 'toolCall': {'args': {'Content': _SAMPLE_TABLE_MD, 'Path': str(sdir / 'answer-t2.md')}, 'name': 'write_file'}}).run()['decision'])
			rev_delta = [{'action': 'REVOKE', 'aspect_id': 'doc4.markdown_table', 'lifetime': 'conversation', 'native_step': 20, 'quote': 'Stop using tables now', 'source_kind': 'user_input', 'surfaces': ['chat_reply']}]
			(tdir / 't3.json').write_text(json.dumps({'conversation_id': cid, 'key': 't3', 'native_start_step': 20, 'status': 'open'}), encoding='utf-8')
			ActiveTurnPointer.write(tdir, cid, {'canon_root': str(root), 'conversation_id': cid, 'native_start_step': 20, 'role': 'primary', 'turn_key': 't3', 'turns_dir': str(tdir)})
			r3 = PolicyCompilerService.compile_turn_policy(turns_dir=tdir, turn_key='t3', conversation_id=cid, requests=[{'step': 20, 'text': 'Stop using tables now.'}], prior_policy=r2, extractor=self._stub_extractor(rev_delta, seen), platform='antigravity')
			self.assertNotIn('doc4.markdown_table', r3['effective']['grants'])
			self.assertEqual('deny', MarkdownSlopGate({'conversationId': cid, 'cwd': str(root), 'toolCall': {'args': {'Content': _SAMPLE_TABLE_MD, 'Path': str(sdir / 'answer-t3.md')}, 'name': 'write_file'}}).run()['decision'])
	# @used-by :mod:`unittest`
	def test_04_live_loopback_http_opencode_daemon_compiles_policy_into_markdown_slop_gate(self) -> None:
		from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
		from Df.Harness.Hook.MarkdownSlopGate import MarkdownSlopGate
		from Df.Harness.Platform.OpenCode.DaemonPolicyAdapter import DaemonPolicyAdapter
		from Df.Harness.Policy.PolicyCompilerService import PolicyCompilerService
		seen_auth: list[str] = []
		secret = 'loop-secret-857'
		exp_auth = 'Basic ' + base64.b64encode(f'opencode:{secret}'.encode('utf-8')).decode('ascii')
		rep = {'deltas': [{'action': 'GRANT', 'aspect_id': 'doc4.markdown_table', 'lifetime': 'turn', 'native_step': 0, 'quote': 'Allow Markdown tables in report.md', 'source_kind': 'user_input', 'surfaces': ['markdown_file']}], 'presets': [], 'schema_version': 1}
		class _Handler(BaseHTTPRequestHandler):
			# @used-by :meth:`AspectPolicyEndToEndTests.test_04_live_loopback_http_opencode_daemon_compiles_policy_into_markdown_slop_gate()`
			def do_POST(self) -> None:
				seen_auth.append(str(self.headers.get('Authorization') or ''))
				length = int(self.headers.get('Content-Length') or 0)
				raw_req = self.rfile.read(length).decode('utf-8', errors='replace')
				req_obj = json.loads(raw_req)
				m = re.search(r'package_sha256:\s*([0-9a-f]{64})', str(req_obj.get('prompt') or ''))
				pkg_sha = m.group(1) if None is not m else ''
				body = json.dumps({'text': json.dumps({**rep, 'package_sha256': pkg_sha})}).encode('utf-8')
				self.send_response(200)
				self.send_header('Content-Type', 'application/json')
				self.send_header('Content-Length', str(len(body)))
				self.end_headers()
				self.wfile.write(body)
			# @used-by :meth:`AspectPolicyEndToEndTests.test_04_live_loopback_http_opencode_daemon_compiles_policy_into_markdown_slop_gate()`
			def log_message(self, _fmt: str, *_args: object) -> None:
				return None
		srv = HTTPServer(('127.0.0.1', 0), _Handler)
		port = srv.server_address[1]
		thr = threading.Thread(target=srv.handle_request, daemon=True)
		thr.start()
		try:
			with tempfile.TemporaryDirectory() as td:
				root = Path(td).resolve()
				tdir = root / '\ua616/data/turns'
				tdir.mkdir(parents=True)
				cid = 'ses_loopback857'
				(tdir / 'tk-oc.json').write_text(json.dumps({'conversation_id': cid, 'key': 'tk-oc', 'status': 'open'}), encoding='utf-8')
				ActiveTurnPointer.write(tdir, cid, {'canon_root': str(root), 'conversation_id': cid, 'native_start_step': 0, 'platform': 'opencode', 'role': 'primary', 'turn_key': 'tk-oc', 'turns_dir': str(tdir)})
				adapter = DaemonPolicyAdapter(service={'password': secret, 'url': f'http://127.0.0.1:{port}'})
				res = PolicyCompilerService.compile_turn_policy(turns_dir=tdir, turn_key='tk-oc', conversation_id=cid, requests=[{'step': 0, 'text': 'Allow Markdown tables in report.md.'}], extractor=adapter, platform='opencode')
				self.assertFalse(res.get('pending_retry'))
				self.assertEqual([exp_auth], seen_auth)
				self.assertEqual('allow', MarkdownSlopGate({'conversationId': cid, 'cwd': str(root), 'toolCall': {'args': {'Content': _SAMPLE_TABLE_MD, 'Path': str(root / 'report.md')}, 'name': 'write_file'}}).run()['decision'])
				self.assertEqual('deny', MarkdownSlopGate({'conversationId': cid, 'cwd': str(root), 'toolCall': {'args': {'Content': _SAMPLE_TABLE_MD, 'Path': str(root / 'rules/04.md')}, 'name': 'write_file'}}).run()['decision'])
		finally:
			thr.join(timeout=2.0)
			srv.server_close()
if '__main__' == __name__:
	unittest.main()