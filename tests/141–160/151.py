# 2026-12-29 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
from Df.Harness.Aspect.StageAdapter import StageAdapter
from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
from Df.Harness.Gate.EmergencyOverrideStore import EmergencyOverrideStore
from Df.Harness.Gate.FreestyleOverrideStore import FreestyleOverrideStore
from Df.Harness.Issue.IssueScopeContextResolver import IssueScopeContextResolver
from Df.Harness.Issue.TurnScopeResolver import TurnScopeResolver
from Df.Harness.Policy.ActivePolicyProjection import ActivePolicyProjection
import atexit
import json
import shutil
import tempfile
import unittest
# 2026-12-29
# "Inherit parent policy and overrides from child active-context pointers":
# https://github.com/dmitry-ai/harness/issues/1288
# @used-by :mod:`unittest`
class T151(unittest.TestCase):
	_TMP_ROOT = Path(tempfile.mkdtemp(prefix='df_t151_')).resolve()
	_WARM_DIR = _TMP_ROOT / 'warm/ꘖ/data/turns'
	_WARM_DIR.mkdir(parents=True, exist_ok=True)
	_WARM = (StageAdapter.resolve_live_policy(_TMP_ROOT, conversation_id='warm'), StageAdapter.resolve_policy_for_pre_tool({'cwd': str(_TMP_ROOT), 'sessionId': 'warm'}), IssueScopeContextResolver.resolve({'env': {}, 'project_root': _TMP_ROOT}), EmergencyOverrideStore.enable(_WARM_DIR, 'warm-em', reason='warm', options={'trigger_source': 'slash_command'}), FreestyleOverrideStore.enable(_WARM_DIR, 'warm-fs', reason='warm', options={'trigger_source': 'slash_command'}), ActiveTurnPointer.write(_WARM_DIR, 'warm-ch', {'agent': 'code-worker', 'parent_cid': 'warm-em', 'platform': 'opencode', 'role': 'child'}), ActivePolicyProjection.resolve_turn_pointer(_WARM_DIR, 'warm-ch'), EmergencyOverrideStore.record_bypassed_for_payload({'cwd': str(_TMP_ROOT / 'warm'), 'sessionId': 'warm-ch'}, 'warm_gate'))
	atexit.register(shutil.rmtree, _TMP_ROOT, True)
	# 2026-12-29
	# "Inherit parent policy and overrides from child active-context pointers":
	# https://github.com/dmitry-ai/harness/issues/1288
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		root, tdir, pcid = self._seed_parent('c1', grant='doc4.markdown_table')
		oc_child, ag_child = ('ses_builder1', '22222222-2222-4222-8222-222222222222')
		self._write_child(tdir, oc_child, pcid, ('opencode', 'code-worker'))
		self._write_child(tdir, ag_child, pcid, ('antigravity', 'self'))
		pol_oc = StageAdapter.resolve_policy_for_pre_tool({'cwd': str(root), 'sessionId': oc_child})
		pol_ag = StageAdapter.resolve_live_policy(root, conversation_id=ag_child)
		self.assertTrue(pol_oc.grants_aspect('doc4.markdown_table', 'chat_reply'))
		self.assertTrue(pol_ag.grants_aspect('doc4.markdown_table', 'chat_reply'))
		self.assertIsNotNone(ActivePolicyProjection.read_digest(tdir, oc_child, 'tk-p'))
		p_ptr = ActiveTurnPointer.read(tdir, pcid)
		assert isinstance(p_ptr, dict)
		p_ptr.pop(ActivePolicyProjection.DIGEST_KEY, None)
		ActiveTurnPointer.write(tdir, pcid, p_ptr)
		pol_fb = StageAdapter.resolve_live_policy(root, conversation_id=oc_child)
		self.assertTrue(pol_fb.grants_aspect('doc4.markdown_table', 'chat_reply'))
	# 2026-12-29
	# "Inherit parent policy and overrides from child active-context pointers":
	# https://github.com/dmitry-ai/harness/issues/1288
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		root, tdir, pcid = self._seed_parent('c2', grant='doc4.markdown_table')
		EmergencyOverrideStore.enable(tdir, pcid, reason='live outage', options={'trigger_source': 'slash_command'})
		builder, research, anon = ('ses_b2', 'ses_r2', 'ses_a2')
		self._write_child(tdir, builder, pcid, ('opencode', 'code-worker'))
		self._write_child(tdir, research, pcid, ('opencode', 'research'))
		self._write_child(tdir, anon, pcid, ('antigravity', ''))
		pol_b = StageAdapter.resolve_live_policy(root, conversation_id=builder)
		pol_r = StageAdapter.resolve_live_policy(root, conversation_id=research)
		pol_a = StageAdapter.resolve_live_policy(root, conversation_id=anon)
		self.assertTrue(pol_b.is_emergency() and pol_b.grants_aspect('doc4.markdown_table', 'chat_reply'))
		self.assertFalse(pol_r.is_emergency() or pol_r.grants_aspect('doc4.markdown_table', 'chat_reply'))
		self.assertFalse(pol_a.is_emergency() or pol_a.grants_aspect('doc4.markdown_table', 'chat_reply'))
		stripped = EmergencyOverrideStore.overlay_policy(TurnAspectPolicy.empty().with_emergency(True), tdir, research)
		self.assertFalse(stripped.is_emergency())
	# 2026-12-29
	# "Inherit parent policy and overrides from child active-context pointers":
	# https://github.com/dmitry-ai/harness/issues/1288
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		root, tdir, pcid = self._seed_parent('c3', grant='doc4.markdown_table')
		FreestyleOverrideStore.enable(tdir, pcid, reason='explore', options={'trigger_source': 'slash_command'})
		builder, research, oracle, strat = ('ses_b3', 'ses_r3', 'ses_o3', 'ses_s3')
		self._write_child(tdir, builder, pcid, ('opencode', 'code-worker'))
		self._write_child(tdir, research, pcid, ('opencode', 'research'))
		self._write_child(tdir, oracle, '', ('opencode', 'freestyle-oracle'))
		self._write_child(tdir, strat, pcid, ('antigravity', 'arch-strategist'))
		EmergencyOverrideStore.enable(tdir, pcid, reason='outage', options={'trigger_source': 'slash_command'})
		self.assertTrue(StageAdapter.resolve_live_policy(root, conversation_id=builder).is_freestyle())
		self.assertTrue(StageAdapter.resolve_live_policy(root, conversation_id=research).is_freestyle())
		pol_o = StageAdapter.resolve_live_policy(root, conversation_id=oracle)
		pol_s = StageAdapter.resolve_live_policy(root, conversation_id=strat)
		self.assertTrue(pol_o.is_freestyle() and (not pol_o.is_emergency()))
		self.assertTrue(pol_s.is_freestyle() and (not pol_s.is_emergency()) and (not pol_s.grants_aspect('doc4.markdown_table', 'chat_reply')))
	# 2026-12-29
	# "Inherit parent policy and overrides from child active-context pointers":
	# https://github.com/dmitry-ai/harness/issues/1288
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		root, tdir, pcid = self._seed_parent('c4', grant='doc4.markdown_table', modes=('emergency', 'freestyle'))
		with patch.object(Path, 'cwd', return_value=root):
			for idx, agent in enumerate(('arch-auditor', 'upwork-aa', 'arch')):
				rcid = f'ses_rev{idx}'
				self._write_child(tdir, rcid, pcid, ('opencode', agent))
				pol = StageAdapter.resolve_live_policy(root, conversation_id=rcid)
				self.assertFalse(pol.is_emergency() or pol.is_freestyle() or pol.grants_aspect('doc4.markdown_table', 'chat_reply'))
				ov = EmergencyOverrideStore.overlay_policy(TurnAspectPolicy.empty().with_emergency(True), tdir, rcid)
				self.assertFalse(ov.is_emergency())
				res = IssueScopeContextResolver.resolve({'conversation_id': rcid, 'env': {}, 'project_root': root})
				self.assertEqual('', res['turn_key'])
	# 2026-12-29
	# "Inherit parent policy and overrides from child active-context pointers":
	# https://github.com/dmitry-ai/harness/issues/1288
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		root, tdir, pcid = self._seed_parent('c5')
		h_root, h_tdir = (self._TMP_ROOT / 'c5_h', self._TMP_ROOT / 'c5_h/ꘖ/data/turns')
		h_tdir.mkdir(parents=True, exist_ok=True)
		(h_tdir / 'tk-h.json').write_text(json.dumps({'conversation_id': pcid, 'key': 'tk-h', 'platform': 'antigravity', 'status': 'open'}), encoding='utf-8')
		ActiveTurnPointer.write(tdir, pcid, {'handoff_target_root': str(h_root), 'platform': 'antigravity', 'role': 'primary', 'turn_key': 'tk-p'})
		ActiveTurnPointer.write(h_tdir, pcid, {'platform': 'antigravity', 'role': 'primary', 'turn_key': 'tk-h'})
		child, legacy = ('33333333-3333-4333-8333-333333333333', '44444444-4444-4444-8444-444444444444')
		self._write_child(tdir, child, pcid, ('antigravity', 'self'))
		self._write_child(tdir, legacy, '', ('antigravity', ''))
		with patch.object(TurnScopeResolver, 'resolve_primary_cid', side_effect=AssertionError('must not scan sqlite')):
			res = IssueScopeContextResolver.resolve({'conversation_id': child, 'env': {}, 'project_root': root})
		self.assertEqual((h_tdir, 'tk-h'), (res['turns_dir'], res['turn_key']))
		with patch.object(TurnScopeResolver, 'resolve_primary_cid', return_value=pcid):
			res_leg = IssueScopeContextResolver.resolve({'conversation_id': legacy, 'env': {}, 'project_root': root})
		self.assertEqual((h_tdir, 'tk-h'), (res_leg['turns_dir'], res_leg['turn_key']))
	# 2026-12-29
	# "Inherit parent policy and overrides from child active-context pointers":
	# https://github.com/dmitry-ai/harness/issues/1288
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		root, tdir, pcid = self._seed_parent('c6', grant='doc4.markdown_table')
		EmergencyOverrideStore.enable(tdir, pcid, reason='outage', options={'trigger_source': 'slash_command'})
		FreestyleOverrideStore.enable(tdir, pcid, reason='explore', options={'trigger_source': 'slash_command'})
		mid, leaf, cyc_a, cyc_b = ('ses_mid', 'ses_leaf', 'ses_ca', 'ses_cb')
		self._write_child(tdir, mid, pcid, ('opencode', 'code-worker'))
		self._write_child(tdir, leaf, mid, ('opencode', 'code-worker'))
		self._write_child(tdir, cyc_a, cyc_b, ('opencode', 'code-worker'))
		self._write_child(tdir, cyc_b, cyc_a, ('opencode', 'code-worker'))
		pol_leaf = StageAdapter.resolve_live_policy(root, conversation_id=leaf)
		pol_cyc = StageAdapter.resolve_live_policy(root, conversation_id=cyc_a)
		self.assertTrue(pol_leaf.is_emergency() and pol_leaf.is_freestyle() and pol_leaf.grants_aspect('doc4.markdown_table', 'chat_reply'))
		self.assertFalse(pol_cyc.is_emergency() or pol_cyc.is_freestyle())
		self.assertTrue(EmergencyOverrideStore.is_child_or_reviewer_payload({'cwd': str(root), 'sessionId': leaf}))
		self._write_child(tdir, 'ses_o6', '', ('opencode', 'freestyle-oracle'))
		self.assertTrue(EmergencyOverrideStore.is_child_or_reviewer_payload({'cwd': str(root), 'sessionId': 'ses_o6'}))
	# 2026-12-29
	# "Inherit parent policy and overrides from child active-context pointers":
	# https://github.com/dmitry-ai/harness/issues/1288
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		root, tdir, pcid = self._seed_parent('c7', grant='doc4.markdown_table')
		h_root, h_tdir, ap_h = (self._TMP_ROOT / 'c7_h', self._TMP_ROOT / 'c7_h/ꘖ/data/turns', {'effective': {'grants': {'doc4.markdown_table': ['chat_reply']}, 'restrictions': {}}, 'presets': [], 'schema_version': 1})
		h_tdir.mkdir(parents=True, exist_ok=True)
		(h_tdir / 'tk-h.json').write_text(json.dumps({'aspect_policy': ap_h, 'conversation_id': pcid, 'key': 'tk-h', 'platform': 'antigravity', 'status': 'open'}), encoding='utf-8')
		ActiveTurnPointer.write(tdir, pcid, {'handoff_target_root': str(h_root), 'platform': 'antigravity', 'role': 'primary', 'turn_key': 'tk-p'})
		ActiveTurnPointer.write(h_tdir, pcid, {'platform': 'antigravity', 'role': 'primary', 'turn_key': 'tk-h'})
		ActivePolicyProjection.sync(h_tdir, pcid, 'tk-h', ap_h)
		for td in (tdir, h_tdir):
			EmergencyOverrideStore.enable(td, pcid, reason='outage', options={'trigger_source': 'slash_command'})
		FreestyleOverrideStore.enable(h_tdir, pcid, reason='explore', options={'trigger_source': 'slash_command'})
		child = 'ses_b7'
		self._write_child(tdir, child, pcid, ('opencode', 'code-worker'))
		for pol in (StageAdapter.resolve_live_policy(root, conversation_id=child), StageAdapter.resolve_policy_for_pre_tool({'cwd': str(root), 'sessionId': child})):
			self.assertTrue(pol.is_emergency() and pol.is_freestyle() and pol.grants_aspect('doc4.markdown_table', 'chat_reply'))
		EmergencyOverrideStore.record_bypassed_for_payload({'cwd': str(root), 'sessionId': child}, 'code_style')
		for td in (tdir, h_tdir):
			self.assertIn('code_style', (EmergencyOverrideStore.load(td, pcid) or {}).get('bypassed_gates', ()))
	# 2026-12-29
	# "Inherit parent policy and overrides from child active-context pointers":
	# https://github.com/dmitry-ai/harness/issues/1288
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		root, tdir, pcid = self._seed_parent('c8', grant='doc4.markdown_table', modes=('emergency', 'freestyle'))
		with patch.object(Path, 'cwd', return_value=root):
			for idx, mid_agent in enumerate(('arch-auditor', 'research', 'arch-strategist')):
				mid, leaf = (f'ses_m8_{idx}', f'ses_l8_{idx}')
				self._write_child(tdir, mid, pcid, ('opencode', mid_agent))
				self._write_child(tdir, leaf, mid, ('opencode', 'code-worker'))
				pol = StageAdapter.resolve_live_policy(root, conversation_id=leaf)
				self.assertFalse(pol.is_emergency() or pol.is_freestyle() or pol.grants_aspect('doc4.markdown_table', 'chat_reply'))
				self.assertEqual(('', True), ActivePolicyProjection.resolve_emergency_owner(tdir, leaf))
				self.assertEqual(('', True), ActivePolicyProjection.resolve_issue_parent_cid(tdir, leaf))
				self.assertEqual('', IssueScopeContextResolver.resolve({'conversation_id': leaf, 'env': {}, 'project_root': root})['turn_key'])
				EmergencyOverrideStore.record_bypassed_for_payload({'cwd': str(root), 'sessionId': leaf}, f'g_{idx}')
		self.assertEqual([], (EmergencyOverrideStore.load(tdir, pcid) or {}).get('bypassed_gates', ()))
		self.assertFalse(hasattr(ActivePolicyProjection, 'overlay_overrides'))
	# 2026-12-29
	# "Inherit parent policy and overrides from child active-context pointers":
	# https://github.com/dmitry-ai/harness/issues/1288
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		root, tdir, pcid = self._seed_parent('c9', grant='doc4.markdown_table', modes=('emergency', 'freestyle'))
		mid_b, leaf_b, leaf_r, mid_rev, leaf_rev = ('ses_mb9', 'ses_lb9', 'ses_lr9', 'ses_mrev9', 'ses_lrev9')
		self._write_child(tdir, mid_b, pcid, ('opencode', 'code-worker'))
		self._write_child(tdir, leaf_b, mid_b, ('opencode', 'code-worker'))
		self._write_child(tdir, leaf_r, mid_b, ('opencode', 'research'))
		self._write_child(tdir, mid_rev, pcid, ('opencode', 'arch-auditor'))
		self._write_child(tdir, leaf_rev, mid_rev, ('opencode', 'research'))
		with patch.object(Path, 'cwd', return_value=root):
			for cid, want_em in ((leaf_b, True), (leaf_r, False)):
				pol_d = StageAdapter.resolve_policy(turns_dir=tdir, conversation_id=cid, turn_key='tk-p')
				self.assertTrue(pol_d.is_freestyle() and FreestyleOverrideStore.is_freestyle_payload({'cwd': str(root), 'sessionId': cid}))
				self.assertTrue(FreestyleOverrideStore.overlay_policy(TurnAspectPolicy.empty(), tdir, cid).is_freestyle())
				self.assertEqual(want_em, pol_d.is_emergency())
			self.assertFalse(FreestyleOverrideStore.is_freestyle_payload({'cwd': str(root), 'sessionId': leaf_rev}))
			self.assertFalse(StageAdapter.resolve_live_policy(root, conversation_id=leaf_rev).is_freestyle())
		self.assertIs(FreestyleOverrideStore.RELEASING_REVIEWER_AGENTS, ActivePolicyProjection.RELEASING_REVIEWER_ROLES)
		self.assertIs(FreestyleOverrideStore.INTRINSIC_FREESTYLE_AGENTS, ActivePolicyProjection.INTRINSIC_FREESTYLE_AGENTS)
	# 2026-12-30
	# "Route analytical turns through O(1) diagnostic fast-path with strict mutation fallthrough":
	# https://github.com/dmitry-ai/harness/issues/1351
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		root, tdir, pcid = self._seed_parent('c10')
		ap = {'effective': {'grants': {}, 'restrictions': {}}, 'presets': ['analytical'], 'schema_version': 1}
		(tdir / 'tk-p.json').write_text(json.dumps({'aspect_policy': ap, 'conversation_id': pcid, 'key': 'tk-p', 'platform': 'antigravity', 'status': 'open'}), encoding='utf-8')
		ActivePolicyProjection.sync(tdir, pcid, 'tk-p', ap)
		self._write_child(tdir, 'ses_res10', pcid, ('opencode', 'research'))
		self._write_child(tdir, 'ses_rev10', pcid, ('opencode', 'arch-auditor'))
		self.assertEqual((pcid, pcid, ''), (ActivePolicyProjection.resolve_analytical_owner(tdir, pcid), ActivePolicyProjection.resolve_analytical_owner(tdir, 'ses_res10'), ActivePolicyProjection.resolve_analytical_owner(tdir, 'ses_rev10')))
		self.assertFalse(StageAdapter.resolve_live_policy(root, conversation_id=pcid).is_analytical())
		self.assertFalse(StageAdapter.allows_aspect_for_turn('code1.yoda_comparison', 'code_file', turns_dir=tdir, conversation_id=pcid, turn_key='tk-p'))
		diag_p = {'conversationId': pcid, 'cwd': str(root), 'toolCall': {'args': {'CommandLine': 'ssh prod php -v'}, 'name': 'run_command'}}
		edit_p = {'conversationId': pcid, 'cwd': str(root), 'toolCall': {'args': {'Content': 'x', 'Path': str(root / 'src/app.py')}, 'name': 'write_file'}}
		self.assertTrue(StageAdapter.resolve_policy_for_pre_tool(diag_p).is_analytical())
		self.assertFalse(StageAdapter.resolve_policy_for_pre_tool(edit_p).is_analytical())
		self.assertFalse(StageAdapter.resolve_policy_for_pre_tool({'conversationId': pcid, 'cwd': str(root)}).is_analytical())
		(tdir / 'tk-p.json').write_text(json.dumps({'aspect_policy': ap, 'conversation_id': pcid, 'key': 'tk-p', 'platform': 'antigravity', 'status': 'open', 'stale': True}), encoding='utf-8')
		self.assertEqual('', ActivePolicyProjection.resolve_analytical_owner(tdir, pcid))
		ActivePolicyProjection.sync(tdir, pcid, 'tk-p', ap)
		FreestyleOverrideStore.enable(tdir, pcid, reason='fs', options={'trigger_source': 'slash_command'})
		self.assertEqual('', ActivePolicyProjection.resolve_analytical_owner(tdir, pcid))
	# 2026-12-29
	# "Inherit parent policy and overrides from child active-context pointers":
	# https://github.com/dmitry-ai/harness/issues/1288
	# @used-by :meth:`T151.t1()`
	# @used-by :meth:`T151.t10()`
	# @used-by :meth:`T151.t2()`
	# @used-by :meth:`T151.t3()`
	# @used-by :meth:`T151.t4()`
	# @used-by :meth:`T151.t5()`
	# @used-by :meth:`T151.t6()`
	# @used-by :meth:`T151.t7()`
	# @used-by :meth:`T151.t8()`
	# @used-by :meth:`T151.t9()`
	@classmethod
	def _seed_parent(cls, name: str, *, grant: str='', modes: tuple[str, ...]=()) -> tuple[Path, Path, str]:
		root = cls._TMP_ROOT / name
		tdir, pcid = (root / 'ꘖ/data/turns', '11111111-1111-4111-8111-111111111111')
		tdir.mkdir(parents=True, exist_ok=True)
		ap = {'effective': {'grants': {grant: ['chat_reply']} if grant else {}, 'restrictions': {}}, 'presets': list(modes), 'schema_version': 1}
		st_p = tdir / 'tk-p.json'
		st_p.write_text(json.dumps({'aspect_policy': ap, 'conversation_id': pcid, 'key': 'tk-p', 'platform': 'antigravity', 'status': 'open'}), encoding='utf-8')
		st = st_p.stat()
		sig = [st.st_mtime_ns, st.st_size]
		dig = {**ActivePolicyProjection.project_digest(ap), 'policy_state_sig': sig}
		(tdir / f'{pcid}-active-context.json').write_text(json.dumps({'aspect_policy_digest': dig, 'canon_root': str(root), 'conversation_id': pcid, 'platform': 'antigravity', 'role': 'primary', 'state_sig': sig, 'turn_key': 'tk-p', 'turns_dir': str(tdir)}), encoding='utf-8')
		for m in modes:
			(tdir / f'{pcid}-{m}.json').write_text(json.dumps({'bypassed_gates': [], 'conversation_id': pcid, 'epoch': 1, 'reason': m, 'schema_version': 1, 'status': 'active', 'trigger_source': 'slash_command'}), encoding='utf-8')
		return (root, tdir, pcid)
	# 2026-12-29
	# "Inherit parent policy and overrides from child active-context pointers":
	# https://github.com/dmitry-ai/harness/issues/1288
	# @used-by :meth:`T151.t1()`
	# @used-by :meth:`T151.t10()`
	# @used-by :meth:`T151.t2()`
	# @used-by :meth:`T151.t3()`
	# @used-by :meth:`T151.t4()`
	# @used-by :meth:`T151.t5()`
	# @used-by :meth:`T151.t6()`
	# @used-by :meth:`T151.t7()`
	# @used-by :meth:`T151.t8()`
	# @used-by :meth:`T151.t9()`
	@staticmethod
	def _write_child(tdir: Path, cid: str, parent_cid: str, meta: tuple[str, str]) -> None:
		plat, agent = meta
		doc = {'conversation_id': cid, 'platform': plat, 'role': 'child', 'schema_version': 1, **({'parent_cid': parent_cid} if parent_cid else {}), **({'agent': agent} if agent else {})}
		(tdir / f'{cid.lower()}-active-context.json').write_text(json.dumps(doc), encoding='utf-8')
if '__main__' == __name__:
	unittest.main()