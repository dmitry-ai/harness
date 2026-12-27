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
from Df.Harness.Issue.IssueScopeContextResolver import IssueScopeContextResolver
from Df.Harness.Issue.Linter import Linter
from Df.Harness.Issue.Service import Service
from Df.Harness.Platform.Antigravity.DaemonPolicyAdapter import DaemonPolicyAdapter
from Df.Harness.Policy.ActivePolicyProjection import ActivePolicyProjection as _warm_app
from Df.Harness.Policy.TurnPolicyRepository import TurnPolicyRepository as _warm_tpr
from agent_tools import github_issue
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
	_WARM = (AspectCatalog.sub_registry(AspectCatalog.ISSUE_SCOPE_ASPECT_IDS), IssueScopeContextResolver.resolve({'env': {}}), Linter().lint('Warm issue body text.\n', is_title=False, parent_number=1), Linter().lint_issue_scope('Warm title', _GOOD_LEAF, {'env': {}, 'policy': TurnAspectPolicy.empty()}), TurnTelemetryRepository.sync_active_pointer(_TMP_ROOT, _TMP_ROOT, 'w', 'w', native_start_step=0, backend=_TMP_ROOT), _warm_ro.workspace_issue_allowances(None), _warm_app.read_digest(_TMP_ROOT, 'warm', 'warm'), _warm_tpr.read_policy(_TMP_ROOT, 'warm'), StageAdapter.resolve_policy(), WorktreeAuditPolicy.logical_unit_count(_TMP_ROOT, ['scripts/a.py']), github_issue.build_parser())
	atexit.register(shutil.rmtree, _TMP_ROOT, True)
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
	@classmethod
	def _seed_ws(cls, name: str, body_text: str, *, slug: str='acme/demo') -> tuple[Path, Path, Path]:
		root = cls._TMP_ROOT / name
		tdir, sc = (root / '\ua616/data/turns', root / '\ua616/data/scratch')
		tdir.mkdir(parents=True, exist_ok=True)
		sc.mkdir(parents=True, exist_ok=True)
		(root / '.git').mkdir(exist_ok=True)
		(root / '.git/config').write_text(f'[remote "origin"]\n\turl = https://github.com/{slug}.git\n', encoding='utf-8')
		bf = sc / 'body.md'
		bf.write_text(body_text, encoding='utf-8')
		return (root, tdir, bf)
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
if '__main__' == __name__:
	unittest.main()
