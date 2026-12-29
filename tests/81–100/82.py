# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from Df.Harness.Arch.ReadOnlyTurnSpecification import ReadOnlyTurnSpecification as _warm_ro
from Df.Harness.Arch.WorktreeAuditPolicy import WorktreeAuditPolicy
from Df.Harness.Aspect.AspectCatalog import AspectCatalog
from Df.Harness.Aspect.Checks.Exec5IssueAtomicScopeCheck import Exec5IssueAtomicScopeCheck
from Df.Harness.Aspect.StageAdapter import StageAdapter
from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
from Df.Harness.Completion.TurnTelemetryRepository import TurnTelemetryRepository
from Df.Harness.Issue.AtomicIssueContractSpecification import AtomicIssueContractSpecification
from Df.Harness.Issue.IssueAtomicityVerifier import IssueAtomicityVerifier
from Df.Harness.Issue.IssueLintRunner import IssueLintRunner
# 2026-12-27
# "Preserve leading JSON metadata header during df_github_issue edit":
# https://github.com/dmitry-ai/harness/issues/1068
from Df.Harness.Issue.IssueMetadataPrepender import IssueMetadataPrepender as _warm_imp
from Df.Harness.Issue.IssueScopeContextResolver import IssueScopeContextResolver
from Df.Harness.Issue.Linter import Linter
from Df.Harness.Issue.Service import Service
from Df.Harness.Platform.Antigravity.DaemonPolicyAdapter import DaemonPolicyAdapter
from Df.Harness.Policy.ActivePolicyProjection import ActivePolicyProjection as _warm_app
from Df.Harness.Policy.TurnPolicyRepository import TurnPolicyRepository as _warm_tpr
from agent_tools import github_issue
# 2026-12-27
# "Preserve leading JSON metadata header during df_github_issue edit":
# https://github.com/dmitry-ai/harness/issues/1068
from agent_tools.metadata import extract_leading_metadata_header, prepend_metadata_header
from agent_tools.path_registry import project_paths as _warm_pp
import atexit
import json
import os
import shutil
import tempfile
import unittest
# 2026-12-27 "Wire live CLI context into issue atomicity verification": https://github.com/dmitry-ai/harness/issues/1058
# @used-by :mod:`unittest`
class T82(unittest.TestCase):
	_GOOD_LEAF = 'Parent: #1\nScope Kind: `executable_code`\nTarget Slice: `scripts/a.py`\nAcceptance Invariant: Validates live CLI context binding for atomic scope.\n'
	_TMP_ROOT = Path(tempfile.mkdtemp(prefix='df_t82_')).resolve()
	_WARM = (AspectCatalog.sub_registry(AspectCatalog.ISSUE_SCOPE_ASPECT_IDS), IssueScopeContextResolver.resolve({'env': {}}), Linter().lint('Warm issue body text.\n', is_title=False, parent_number=1), Linter().lint_issue_scope('Warm title', _GOOD_LEAF, {'env': {}, 'policy': TurnAspectPolicy.empty()}), TurnTelemetryRepository.sync_active_pointer(_TMP_ROOT, _TMP_ROOT, 'w', 'w', native_start_step=0, backend=_TMP_ROOT), _warm_ro.workspace_issue_allowances(None), _warm_app.read_digest(_TMP_ROOT, 'warm', 'warm'), _warm_tpr.read_policy(_TMP_ROOT, 'warm'), StageAdapter.resolve_policy(), WorktreeAuditPolicy.logical_unit_count(_TMP_ROOT, ['scripts/a.py']), github_issue.build_parser(), extract_leading_metadata_header('plain'), _warm_pp(_TMP_ROOT), _warm_imp)
	atexit.register(shutil.rmtree, _TMP_ROOT, True)
	# 2026-12-27 "Wire live CLI context into issue atomicity verification": https://github.com/dmitry-ai/harness/issues/1058
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		IssueAtomicityVerifier.clear_cache()
		root, tdir, bf = self._seed_ws('live_cli', self._GOOD_LEAF)
		cid, be = ('11111111-1111-4111-8111-111111111182', root / '.gemini/antigravity')
		(tdir / 'tk-live.json').write_text(json.dumps({'conversation_id': cid, 'key': 'tk-live', 'native_backend': str(be), 'platform': 'antigravity', 'status': 'open'}), encoding='utf-8')
		TurnTelemetryRepository.sync_active_pointer(root, tdir, 'tk-live', cid, native_start_step=0, backend=be)
		self.assertEqual(str(root), github_issue.build_parser().parse_args(['lint', '--body-file', str(bf), '--repo-root', str(root)]).repo_root)
		calls, lint_out, svc_out = ([], [], [])
		# @used-by :meth:`T82.t1()`
		def _fake_extract(_self, prompt: str, *, timeout: float=12.0) -> dict:
			calls.append(prompt)
			return self._extract_reply(prompt, False, ['Fix A', 'Rewrite B'])
		svc = Service(api_fn=lambda *_a, **_kw: {}, linter=Linter())
		with patch.dict(os.environ, {}, clear=True), patch.object(DaemonPolicyAdapter, 'extract', _fake_extract), patch('Df.Harness.Issue.IssueLintRunner.dump_json', side_effect=lint_out.append), patch.object(Service, '_Service__dump', side_effect=svc_out.append):
			rc_l = IssueLintRunner(Linter(), SimpleNamespace(body_file=str(bf), conversation=None, parent='1', project_root=None, repo='acme/demo', repo_root=None, target_locale='en-US', title='Fix A and rewrite B', title_file=None)).run()
			IssueAtomicityVerifier.clear_cache()
			rc_s = svc.run_verified_mutation(action='create', repo='acme/demo', consumable=[(bf, bf.read_bytes())], target_locale='en-US', container_text=None, expected_title='Fix A and rewrite B', expected_body=self._GOOD_LEAF, write_fn=lambda: (_ for _ in ()).throw(AssertionError('must not write')), read_fn=lambda _i: {}, kind='issue', id_key='number', consume_input=False, project_root=None, parent_number=1)
		self.assertEqual((2, 2, 2), (rc_l, rc_s, len(calls)))
		self.assertTrue(any(('BUNDLED_CONCERNS_DETECTED' == e['code'] for e in lint_out[-1]['body_errors'])))
		self.assertTrue(any(('BUNDLED_CONCERNS_DETECTED' == e['code'] for e in svc_out[-1]['body_errors'])))
	# 2026-12-27 "Wire live CLI context into issue atomicity verification": https://github.com/dmitry-ai/harness/issues/1058
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		IssueAtomicityVerifier.clear_cache()
		raw_bad = 'Parent: #1\nUnstructured body without passport.\n'
		root, tdir, bf = self._seed_ws('scope1_grant', raw_bad)
		cid = '22222222-2222-4222-8222-222222222282'
		pol_doc = {'effective': {'grants': {'exec5.issue_atomic_scope': ['markdown_file']}}, 'policy_sha256': 'g82'}
		(tdir / 'tk-grant.json').write_text(json.dumps({'aspect_policy': pol_doc, 'conversation_id': cid, 'key': 'tk-grant', 'platform': 'antigravity', 'status': 'open'}), encoding='utf-8')
		svc = Service(api_fn=lambda *_a, **_kw: {}, linter=Linter())
		with patch.dict(os.environ, {}, clear=True), patch('Df.Harness.Issue.IssueLintRunner.dump_json'), patch.object(Service, '_Service__dump'), patch.object(svc.workspace, 'persist_issue_evidence', return_value=None), patch('Df.Harness.Issue.Service.ExecutionReceiptRepository.record_issue_action'):
			rc_l = IssueLintRunner(Linter(), SimpleNamespace(body_file=str(bf), conversation=None, parent='1', project_root=None, repo='acme/demo', repo_root=None, target_locale='en-US', title='Bundle A and B', title_file=None)).run()
			rc_s = svc.run_verified_mutation(action='create', repo='acme/demo', consumable=[(bf, bf.read_bytes())], target_locale='en-US', container_text=None, expected_title='Bundle A and B', expected_body=raw_bad, write_fn=lambda: 7, read_fn=lambda _i: {'body': raw_bad, 'html_url': 'https://github.com/acme/demo/issues/7', 'number': 7, 'state': 'open', 'title': 'Bundle A and B'}, kind='issue', id_key='number', consume_input=False, project_root=None, parent_number=1)
		self.assertEqual((0, 0), (rc_l, rc_s))
		waived = TurnAspectPolicy(grants={'exec5.issue_atomic_scope': frozenset({'markdown_file'})})
		self.assertEqual([], AtomicIssueContractSpecification.validate_leaf_passport('No passport.', {'policy': waived}))
	# 2026-12-27 "Wire live CLI context into issue atomicity verification": https://github.com/dmitry-ai/harness/issues/1058
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		IssueAtomicityVerifier.clear_cache()
		p_files = [f'scripts/Df/Harness/Platform/{p}/Adapter.py' for p in ('Antigravity', 'Codex', 'OpenCode')] + [f'scripts/Df/Harness/Issue/U{i}.py' for i in range(7)]
		ok_body = f"Scope Kind: `executable_code`\nTarget Slice: {', '.join((f'`{x}`' for x in p_files))}\nAcceptance Invariant: Symmetric platform adapters fold to eight logical production units.\n"
		over_body = f"Scope Kind: `executable_code`\nTarget Slice: {', '.join((f'`{x}`' for x in (*p_files, 'scripts/Df/Harness/Issue/U7.py')))}\nAcceptance Invariant: Adding an eighth distinct module exceeds the logical unit cap.\n"
		_, _, bf = self._seed_ws('logical_units', ok_body)
		linter, empty = (Linter(), TurnAspectPolicy.empty())
		self.assertEqual([], linter.lint_issue_scope('Align platform adapters', ok_body, {'consumable': [(bf, ok_body.encode('utf-8'))], 'env': {}, 'policy': empty, 'repo_slug': 'acme/demo'}))
		errs = linter.lint_issue_scope('Align platform adapters', over_body, {'consumable': [(bf, over_body.encode('utf-8'))], 'env': {}, 'policy': empty, 'repo_slug': 'acme/demo'})
		self.assertTrue(any(('INVALID_ATOMIC_ISSUE_PASSPORT' == e['code'] for e in errs)))
	# 2026-12-27 "Wire live CLI context into issue atomicity verification": https://github.com/dmitry-ai/harness/issues/1058
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		IssueAtomicityVerifier.clear_cache()
		seen: list[bool] = []
		# @used-by :meth:`T82.t4()`
		def _rec_ext(prompt: str, *, timeout: float=12.0) -> dict:
			inp = json.loads(prompt.split('INPUT_JSON:\n', 1)[1])
			seen.append(bool(inp['is_parent']))
			return self._extract_reply(prompt, True)
		ext_rec = type('_R', (), {'extract': staticmethod(_rec_ext)})()
		epic_b = 'Scope Kind: `parent_epic`\nStatus: `decomposition_required`\n## Subtask Slices\n1. Slice A\n'
		_, ctx_e = StageAdapter.for_answer_prepare(epic_b, surface='markdown_file', extra={'body': epic_b, 'extractor': ext_rec, 'is_parent': True, 'title': 'Restore live context'}, policy=TurnAspectPolicy.empty())
		_, ctx_l = StageAdapter.for_answer_prepare(self._GOOD_LEAF, surface='markdown_file', extra={'body': self._GOOD_LEAF, 'extractor': ext_rec, 'is_parent': True, 'title': 'Fix single unit'}, policy=TurnAspectPolicy.empty())
		Exec5IssueAtomicScopeCheck().evaluate(ctx_e)
		Exec5IssueAtomicScopeCheck().evaluate(ctx_l)
		self.assertEqual([True, False], seen)
	# 2026-12-27 "Wire live CLI context into issue atomicity verification": https://github.com/dmitry-ai/harness/issues/1058
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		IssueAtomicityVerifier.clear_cache()
		off = IssueAtomicityVerifier.verify('Offline', self._GOOD_LEAF, {'env': {}})
		self.assertTrue((not off['available']) and bool(off.get('verifier_unavailable_reason')))
		n_r, n_t, n_j = ([0], [0], [0])
		r_ext = type('_RT', (), {'extract': staticmethod(lambda p, *, timeout=12.0: (n_r.__setitem__(0, n_r[0] + 1), (_ for _ in ()).throw(RuntimeError('transient')) if 1 == n_r[0] else self._extract_reply(p, False, ['A', 'B']))[1])})()
		t_ext = type('_TO', (), {'extract': staticmethod(lambda *_a, **_kw: (n_t.__setitem__(0, n_t[0] + 1), (_ for _ in ()).throw(TimeoutError('slow')))[1])})()
		j_ext = type('_JS', (), {'extract': staticmethod(lambda *_a, **_kw: (n_j.__setitem__(0, n_j[0] + 1), {'raw_text': 'not-json'})[1])})()
		res_r = IssueAtomicityVerifier.verify('Retry A and B', self._GOOD_LEAF, {'extractor': r_ext})
		res_t = IssueAtomicityVerifier.verify('Timeout A', self._GOOD_LEAF, {'extractor': t_ext})
		res_j = IssueAtomicityVerifier.verify('BadJson A', self._GOOD_LEAF, {'extractor': j_ext})
		self.assertEqual((True, False, 2, 1, 1), (res_r['available'], res_r['atomic'], n_r[0], n_t[0], n_j[0]))
		self.assertTrue(bool(res_t.get('verifier_unavailable_reason')) and 'invalid_verifier_json' == res_j.get('verifier_unavailable_reason'))
	# 2026-12-27
	# "Preserve leading JSON metadata header during df_github_issue edit":
	# https://github.com/dmitry-ai/harness/issues/1068
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		meta = {'Agent': {'Model': 'test', 'System': 'Antigravity'}, 'Issue': 'https://github.com/acme/demo/issues/5', 'Project': {'Name': 'Demo', 'Path': 'C:/demo'}, 'Time': '2026-12-27 10:00:00 UTC+3'}
		orig = prepend_metadata_header(self._GOOD_LEAF, meta)
		upd = 'Parent: #1\nScope Kind: `executable_code`\nTarget Slice: `scripts/a.py`\nAcceptance Invariant: Updated edit preserves leading JSON metadata block.\n'
		root, _, bf = self._seed_ws('edit_preserve_ev', upd)
		ev_p = root / '\ua616/KB/Evidence/GitHub/acme__demo/issue-5.json'
		ev_p.parent.mkdir(parents=True, exist_ok=True)
		ev_p.write_text(json.dumps({'issue': {'body': orig, 'html_url': 'https://github.com/acme/demo/issues/5', 'number': 5, 'parent_number': 1, 'state': 'open', 'title': 'Fix metadata edit'}, 'parent_number': 1}), encoding='utf-8')
		store, patches, out = ({'body': orig}, [], [])
		svc = Service(api_fn=self._fake_edit_api(store, patches), linter=Linter())
		tgts, sc_ctx = self._edit_scope_ctx(root)
		with patch.dict(os.environ, {}, clear=True), patch.object(Service, '_Service__dump', side_effect=out.append), patch.object(IssueScopeContextResolver, 'resolve', return_value=sc_ctx), patch.object(svc.workspace, 'resolve_issue_targets', return_value=tgts), patch('Df.Harness.Issue.Service.ExecutionReceiptRepository.record_issue_action'):
			rc = svc.cmd_edit(self._edit_args(bf, root))
		self.assertEqual((0, 1, True), (rc, len(patches), out[-1]['verified']))
		self.assertEqual((meta, upd.strip()), (extract_leading_metadata_header(patches[0]['body'])[0], extract_leading_metadata_header(patches[0]['body'])[1].strip()))
		saved = json.loads(ev_p.read_text(encoding='utf-8'))
		self.assertEqual(meta, extract_leading_metadata_header((saved.get('issue') or saved).get('body'))[0])
	# 2026-12-27
	# "Preserve leading JSON metadata header during df_github_issue edit":
	# https://github.com/dmitry-ai/harness/issues/1068
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		meta = {'Agent': {'Model': 'test', 'System': 'Antigravity'}, 'Issue': 'https://github.com/acme/demo/issues/5', 'Project': {'Name': 'Demo', 'Path': 'C:/demo'}, 'Time': '2026-12-27 10:00:00 UTC+3'}
		with_meta = prepend_metadata_header(self._GOOD_LEAF, meta)
		root, _, bf = self._seed_ws('edit_idempotent', with_meta)
		store, patches, out = ({'body': with_meta}, [], [])
		svc = Service(api_fn=self._fake_edit_api(store, patches), linter=Linter())
		tgts, sc_ctx = self._edit_scope_ctx(root)
		with patch.dict(os.environ, {}, clear=True), patch.object(Service, '_Service__dump', side_effect=out.append), patch.object(IssueScopeContextResolver, 'resolve', return_value=sc_ctx), patch.object(svc.workspace, 'resolve_issue_targets', return_value=tgts), patch('Df.Harness.Issue.Service.ExecutionReceiptRepository.record_issue_action'):
			rc1 = svc.cmd_edit(self._edit_args(bf, root))
			bf.write_text(self._GOOD_LEAF, encoding='utf-8', newline='\n')
			rc2 = svc.cmd_edit(self._edit_args(bf, root))
		self.assertEqual((0, 0, 1), (rc1, rc2, patches[0]['body'].count('```json')))
		self.assertEqual((1, meta), (patches[1]['body'].count('```json'), extract_leading_metadata_header(patches[1]['body'])[0]))
	# 2026-12-27
	# "Preserve leading JSON metadata header during df_github_issue edit":
	# https://github.com/dmitry-ai/harness/issues/1068
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		meta = {'Agent': {'Model': 'test', 'System': 'Antigravity'}, 'Issue': 'https://github.com/acme/demo/issues/5', 'Project': {'Name': 'Demo', 'Path': 'C:/demo'}, 'Time': '2026-12-27 10:00:00 UTC+3'}
		root, _, bf = self._seed_ws('edit_remote_and_nometa', self._GOOD_LEAF)
		self.assertTrue(github_issue.build_parser().parse_args(['edit', '-R', 'acme/demo', '-i', '5', '--no-metadata']).no_metadata)
		s_rem, p_rem, s_new, p_new, s_no, p_no = ({'body': prepend_metadata_header(self._GOOD_LEAF, meta)}, [], {'body': self._GOOD_LEAF}, [], {'body': prepend_metadata_header(self._GOOD_LEAF, meta)}, [])
		tgts, sc_ctx = self._edit_scope_ctx(root)
		with patch.dict(os.environ, {}, clear=True), patch.object(Service, '_Service__dump'), patch.object(IssueScopeContextResolver, 'resolve', return_value=sc_ctx), patch('Df.Harness.Issue.EvidenceWorkspace.EvidenceWorkspace.resolve_issue_targets', return_value=tgts), patch('Df.Harness.Issue.Service.ExecutionReceiptRepository.record_issue_action'), patch('agent_tools.metadata.build_github_issue_metadata', return_value=meta):
			rc_rem = Service(api_fn=self._fake_edit_api(s_rem, p_rem), linter=Linter()).cmd_edit(self._edit_args(bf, root))
			(root / '\ua616/KB/Evidence/GitHub/acme__demo/issue-5.json').unlink(missing_ok=True)
			rc_new = Service(api_fn=self._fake_edit_api(s_new, p_new), linter=Linter()).cmd_edit(self._edit_args(bf, root))
			rc_no = Service(api_fn=self._fake_edit_api(s_no, p_no), linter=Linter()).cmd_edit(self._edit_args(bf, root, no_meta=True))
		self.assertEqual((0, 0, 0), (rc_rem, rc_new, rc_no))
		self.assertEqual((meta, meta, None), (extract_leading_metadata_header(p_rem[0]['body'])[0], extract_leading_metadata_header(p_new[0]['body'])[0], extract_leading_metadata_header(p_no[0]['body'])[0]))
	# 2026-12-27
	# "Preserve leading JSON metadata header during df_github_issue edit":
	# https://github.com/dmitry-ai/harness/issues/1068
	# @used-by :meth:`T82.t6()`
	# @used-by :meth:`T82.t7()`
	# @used-by :meth:`T82.t8()`
	@staticmethod
	def _edit_args(bf: Path, root: Path, no_meta: bool=False) -> SimpleNamespace:
		return SimpleNamespace(body_file=str(bf), consume_input=False, conversation=None, issue=5, label=None, no_metadata=no_meta, parent=None, project_root=str(root), repo='acme/demo', repo_root=str(root), state=None, target_locale='en-US', title=None, title_file=None)
	# 2026-12-27
	# "Preserve leading JSON metadata header during df_github_issue edit":
	# https://github.com/dmitry-ai/harness/issues/1068
	# @used-by :meth:`T82.t6()`
	# @used-by :meth:`T82.t7()`
	# @used-by :meth:`T82.t8()`
	@staticmethod
	def _edit_scope_ctx(root: Path) -> tuple[list[tuple[Path, Path]], dict]:
		return ([(root / '\ua616/KB/Evidence/GitHub', root / '\ua616/data/turns')], {'backend': None, 'code_repo': root, 'conversation_id': None, 'env': {}, 'instance': None, 'platform': None, 'policy': TurnAspectPolicy.empty(), 'project_root': root, 'turn_key': None, 'turns_dir': None})
	# 2026-12-27
	# "Preserve leading JSON metadata header during df_github_issue edit":
	# https://github.com/dmitry-ai/harness/issues/1068
	# @used-by :meth:`T82.t6()`
	# @used-by :meth:`T82.t7()`
	# @used-by :meth:`T82.t8()`
	@staticmethod
	def _fake_edit_api(store: dict[str, str], patches: list[dict]):
		# @used-by :meth:`T82._fake_edit_api()`
		def _api(endpoint: str, *, method: str='GET', payload: dict | None=None, paginate: bool=False):
			if 'PATCH' == method and isinstance(payload, dict):
				patches.append(dict(payload))
				if 'body' in payload:
					store['body'] = str(payload['body'])
			return {'body': store['body'], 'html_url': 'https://github.com/acme/demo/issues/5', 'id': 500, 'number': 5, 'state': 'open', 'title': 'Fix metadata edit'}
		return _api
	# 2026-12-27 "Wire live CLI context into issue atomicity verification": https://github.com/dmitry-ai/harness/issues/1058
	# @used-by :meth:`T82.t1()`
	# @used-by :meth:`T82.t4()`
	# @used-by :meth:`T82.t5()`
	@staticmethod
	def _extract_reply(prompt: str, atomic: bool, tasks: list[str] | None=None) -> dict:
		sha = next((ln.split(':', 1)[1].strip() for ln in prompt.splitlines() if ln.startswith('package_sha256:')), '')
		pay = {'atomic': atomic, 'detected_tasks': list(tasks or ()), 'package_sha256': sha, 'rationale': 'checked', 'schema_version': 1}
		return {'latency_ms': 1, 'model': 'test', 'platform': 'antigravity', 'raw_text': json.dumps(pay)}
	# 2026-12-27 "Wire live CLI context into issue atomicity verification": https://github.com/dmitry-ai/harness/issues/1058
	# @used-by :meth:`T82.t1()`
	# @used-by :meth:`T82.t2()`
	# @used-by :meth:`T82.t3()`
	# @used-by :meth:`T82.t6()`
	# @used-by :meth:`T82.t7()`
	# @used-by :meth:`T82.t8()`
	@classmethod
	def _seed_ws(cls, name: str, body_text: str, *, slug: str='acme/demo') -> tuple[Path, Path, Path]:
		root = cls._TMP_ROOT / name
		tdir, sc = (root / '\ua616/data/turns', root / '\ua616/data/scratch')
		tdir.mkdir(parents=True, exist_ok=True)
		sc.mkdir(parents=True, exist_ok=True)
		(root / '.git').mkdir(exist_ok=True)
		(root / '.git/config').write_text(f'[remote "origin"]\n\turl = https://github.com/{slug}.git\n', encoding='utf-8')
		bf = sc / 'body.md'
		# 2026-12-27
		# "Preserve leading JSON metadata header during df_github_issue edit":
		# https://github.com/dmitry-ai/harness/issues/1068
		bf.write_text(body_text, encoding='utf-8', newline='\n')
		return (root, tdir, bf)
if '__main__' == __name__:
	unittest.main()
