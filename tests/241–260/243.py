# 2027-01-01 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from contextlib import nullcontext
from pathlib import Path
from unittest.mock import patch
from Df.Harness.Completion import JournalReconciler as _jr_mod
from Df.Harness.Completion.JournalReconciler import JournalReconciler
from Df.Harness.Config.AtomicWriter import AtomicWriter
from Df.Harness.Journal import IntegrityAuditor, JournalSplitReuniter as _jsr_mod
from Df.Harness.Journal.ConflictReconcileCompatibility import ConflictReconcileCompatibility
from Df.Harness.Journal.JournalCli import JournalCli
from Df.Harness.Journal.JournalSplitReuniter import JournalSplitReuniter
from Df.Harness.Meta.Builders import Builders
from Df.Harness.Meta.HeaderRenderer import HeaderRenderer
from Df.Harness.Meta.ProjectIdentity import ProjectIdentity
from Df.Harness.Runtime.SettingsLoader import SettingsLoader
from Df.Harness.lib import admission_ops, completion_core, completion_state, journal_core, path_resolve, text_workflow
from Df.Harness.lib.admission_ops import dfh_admission_binding, dfh_capture_admission
from Df.Harness.lib.cli_registry_defs import JOURNAL_COMMANDS, REGISTRY, dfh_add_registered_parsers, dfh_ensure_builtin_plugins
from Df.Harness.lib.completion_checks import dfh_intermediate_or_language_issues
from Df.Harness.lib.completion_core import dfh_hash, dfh_turn_key
from Df.Harness.lib.journal_core import TURN_RESERVATIONS_FILE, dfh_digest, dfh_journal_pair_dirs, dfh_state_dir, dfh_step_file
from Df.Harness.lib.journal_integrity_ops import dfh_journal_validation_errors
from Df.Harness.lib.journal_records import dfh_answer_groups, dfh_verify_answer
from Df.Harness.lib.journal_reservations import RELEASED_CONFLICT_STATUS, dfh_iter_turn_reservations
from Df.Harness.lib.journal_sync_ops import PENDING_INDEX_FILE
from agent_tools import metadata as _at_meta, path_registry as _at_pr
from agent_tools.meta import blocks as _am_blocks, builders as _am_builders, identity as _am_ident, transcripts as _am_trans
import argparse
import atexit
import json
import tempfile
import unittest
# 2027-01-01
# "Implement transactional journal-reunite-turn command for split turns":
# https://github.com/dmitry-ai/harness/issues/1613
_REG = path_resolve.dfh_load_registry()
_SETTINGS = SettingsLoader().run()
_ORIG_PP, _ORIG_RJDD, _ORIG_CJDI, _ORIG_RES = (path_resolve.dfh_project_paths, path_resolve.dfh_resolve_journal_data_dir, journal_core.dfh_canonicalize_journal_dir_identity, Path.resolve)
_PP_CACHE: dict[Path, object] = {}
dfh_ensure_builtin_plugins(target_cmd='journal-reunite-turn')
dfh_add_registered_parsers(argparse.ArgumentParser().add_subparsers(dest='command'), target_cmd='journal-reunite-turn')
dfh_intermediate_or_language_issues([{'text': 'Привет'}], 'Привет мир это короткий прогрев локали.')
_ = (Builders, IntegrityAuditor, _at_meta, _am_blocks, _am_builders, _am_ident, _am_trans)
_TD = tempfile.TemporaryDirectory()
atexit.register(_TD.cleanup)
_TD_ROOT = Path(_TD.name).resolve()
_TD_PREFIX = str(_TD_ROOT)
for _n in ('t1', 't2', 't3', 't4_oc', 't4_pend', 't5', 't6', 't7', 't8'):
	_r = _TD_ROOT / _n
	for _rel in ('ꘖ/data/turns', 'ꘖ/data/scratch', 'ꙮ/≻/1–20', 'ꙮ/≺/1–20'):
		(_r / _rel).mkdir(parents=True, exist_ok=True)
	(dfh_state_dir(_r / 'ꙮ') / 'answer-groups').mkdir(parents=True, exist_ok=True)
	_PP_CACHE[_r] = _PP_CACHE[_r / 'ꙮ'] = _ORIG_PP(_r, registry=_REG, exact_root=True)
dfh_journal_validation_errors((_TD_ROOT / 't1' / 'ꙮ').resolve(), project_root=_TD_ROOT / 't1', strict_sequence=True)
# 2027-01-01
# "Implement transactional journal-reunite-turn command for split turns":
# https://github.com/dmitry-ai/harness/issues/1613
class T243(unittest.TestCase):
	_CID = '33333333-3333-3333-3333-333333333333'
	_RESP_FINAL = '# 1. Итог\n\nВсе работы по задаче выполнены и проверены полностью.  \n'
	_RESP_JUNK = 'arch-auditor [R1] https://github.com/dmitry-ai/harness/issues/1583'
	_SC: dict[str, dict[str, object]] = {}
	# 2027-01-01
	# "Implement transactional journal-reunite-turn command for split turns":
	# https://github.com/dmitry-ai/harness/issues/1613
	# @used-by :meth:`T243._seed_split()`
	def _mk_root(self, name: str) -> Path:
		root = _TD_ROOT / name
		no_op, empty_l, get_reg, get_set = (lambda *_a, **_kw: None, lambda *_a, **_kw: [], lambda *_a, **_kw: _REG, lambda *_a, **_kw: _SETTINGS)
		# 2027-01-02
		# "Remove dfh_ensure_project_journal_upgraded call sites across completion and workflow modules (Slice A2)":
		# https://github.com/dmitry-ai/harness/issues/1704
		targets = ((_at_meta, '_resolve_ag_paths_safe', no_op), (_am_ident, '_resolve_ag_paths_safe', no_op), (ProjectIdentity, 'resolve_ag_paths_safe', no_op), (ProjectIdentity, 'antigravity_project_dirs', empty_l), (text_workflow, 'dfh_text_roots', empty_l), (SettingsLoader, 'run', get_set), (path_resolve, 'dfh_load_registry', get_reg), (journal_core, 'dfh_load_registry', get_reg), (admission_ops, 'dfh_load_registry', get_reg), (completion_state, 'dfh_load_registry', get_reg), (_jr_mod, 'dfh_load_registry', get_reg), (_jsr_mod, 'dfh_load_registry', get_reg), (path_resolve, 'dfh_project_paths', T243._fast_pp), (completion_core, 'dfh_project_paths', T243._fast_pp), (journal_core, 'dfh_project_paths', T243._fast_pp), (_at_pr, 'project_paths', T243._fast_pp), (path_resolve, 'dfh_resolve_journal_data_dir', T243._fast_rjdd), (journal_core, 'dfh_canonicalize_journal_dir_identity', T243._fast_cjdi), (AtomicWriter, 'run', T243._fast_aw), (Path, 'resolve', T243._fast_resolve))
		for obj, attr, fn in targets:
			p = patch.object(obj, attr, new=fn)
			p.start()
			self.addCleanup(p.stop)
		return root
	# 2027-01-01
	# "Implement transactional journal-reunite-turn command for split turns":
	# https://github.com/dmitry-ai/harness/issues/1613
	# @used-by :meth:`T243.t1()`
	# @used-by :meth:`T243.t2()`
	# @used-by :meth:`T243.t3()`
	# @used-by :meth:`T243.t4()`
	# @used-by :meth:`T243.t5()`
	# @used-by :meth:`T243.t6()`
	# @used-by :meth:`T243.t7()`
	# @used-by :meth:`T243.t8()`
	def _seed_split(self, name: str, *, platform: str='antigravity') -> dict[str, object]:
		self._mk_root(name)
		return self._SC[name]
	# 2027-01-01
	# "Implement transactional journal-reunite-turn command for split turns":
	# https://github.com/dmitry-ai/harness/issues/1613
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		sc = self._seed_split('t1')
		req_dir, res_dir = dfh_journal_pair_dirs(sc['jdir'])
		pre_r3 = dfh_step_file(res_dir, 3, directory=sc['jdir']).read_bytes()
		out = JournalSplitReuniter(sc['root'], sc['tk'], [sc['k1'], sc['k2']], {'dry_run': True, 'journal_directory': sc['jdir'], 'source_body_step': 4}).run()
		self.assertTrue(out['valid'] and out['dry_run'])
		self.assertEqual((out['steps'], out['absorbed_turn_keys']), ([1, 2, 3, 4], [sc['k1'], sc['k2']]))
		self.assertFalse(dfh_step_file(req_dir, 1, directory=sc['jdir']).exists() or dfh_step_file(res_dir, 1, directory=sc['jdir']).exists())
		self.assertEqual(dfh_step_file(res_dir, 3, directory=sc['jdir']).read_bytes(), pre_r3)
		self.assertIn(sc['tk'], dfh_iter_turn_reservations(sc['jdir'], include_released=True))
	# 2027-01-01
	# "Implement transactional journal-reunite-turn command for split turns":
	# https://github.com/dmitry-ai/harness/issues/1613
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		sc = self._seed_split('t2')
		(sc['turns'] / PENDING_INDEX_FILE).write_text(json.dumps({'bootstrapped': True, 'entries': {sc['tk']: {'status': 'open'}}, 'version': 1}), encoding='utf-8')
		out = JournalSplitReuniter(sc['root'], sc['tk'], [sc['k1'], sc['k2']], {'journal_directory': sc['jdir'], 'source_body_step': 4}).run()
		self.assertTrue(out['valid'] and (not out['dry_run']))
		self.assertEqual(dfh_journal_validation_errors(sc['jdir'], project_root=sc['root'], strict_sequence=True), [])
		self.assertNotIn(sc['tk'], dfh_iter_turn_reservations(sc['jdir'], include_released=True))
		_, res_dir = dfh_journal_pair_dirs(sc['jdir'])
		hdr1, body1 = HeaderRenderer.extract_leading(dfh_step_file(res_dir, 1, directory=sc['jdir']).read_text(encoding='utf-8'))
		self.assertEqual((body1, hdr1['Journal']['Step'], hdr1['Time']['Duration']), (self._RESP_FINAL, [1, 2, 3, 4], '05:00:21'))
		self.assertEqual(hdr1['Issues']['Closed'], ['https://github.com/dmitry-ai/harness/issues/1583'])
		self.assertEqual(dfh_step_file(res_dir, 3, directory=sc['jdir']).read_bytes(), dfh_step_file(res_dir, 1, directory=sc['jdir']).read_bytes())
		st = json.loads((sc['turns'] / f"{sc['tk']}.json").read_text(encoding='utf-8'))
		self.assertTrue(ConflictReconcileCompatibility.is_restored_conflict_turn(st))
		self.assertEqual((len(st['requests']), st['reunited_from_turn_keys']), (4, [sc['k1'], sc['k2']]))
		self.assertFalse(sc['g1'].exists() or sc['g2'].exists() or (sc['turns'] / f"{sc['k1']}.json").exists() or (sc['turns'] / f"{sc['k2']}.json").exists())
		self.assertTrue((sc['turns'] / PENDING_INDEX_FILE).is_file())
		self.assertEqual(json.loads((sc['turns'] / PENDING_INDEX_FILE).read_text(encoding='utf-8'))['entries'], {})
		self.assertEqual(len(dfh_answer_groups(sc['jdir'])), 1)
	# 2027-01-01
	# "Implement transactional journal-reunite-turn command for split turns":
	# https://github.com/dmitry-ai/harness/issues/1613
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		from Df.Harness.Journal import JournalSplitReuniter as mod
		sc = self._seed_split('t3')
		req_dir, res_dir = dfh_journal_pair_dirs(sc['jdir'])
		pre_files = [sc['turns'] / f"{sc['tk']}.json", sc['turns'] / f"{sc['k1']}.json", sc['turns'] / f"{sc['k2']}.json", sc['g1'], sc['g2'], sc['res_f'], dfh_step_file(res_dir, 3, directory=sc['jdir']), dfh_step_file(res_dir, 4, directory=sc['jdir'])]
		pre = {p: p.read_bytes() for p in pre_files}
		adm_dir = sc['root'] / 'ꘖ/data/publication-admissions'
		pre_adms = set(adm_dir.glob('*.json'))
		with patch.object(mod, 'dfh_prune_turn_reservations_locked', side_effect=RuntimeError('simulated prune failure')), self.assertRaisesRegex(RuntimeError, 'simulated prune failure'):
			JournalSplitReuniter(sc['root'], sc['tk'], [sc['k1'], sc['k2']], {'journal_directory': sc['jdir'], 'source_body_step': 4}).run()
		self.assertFalse(dfh_step_file(req_dir, 1, directory=sc['jdir']).exists() or dfh_step_file(res_dir, 1, directory=sc['jdir']).exists() or (dfh_state_dir(sc['jdir']) / 'answer-groups' / f"native-{sc['tk']}.json").exists())
		self.assertEqual({p: p.read_bytes() for p in pre}, pre)
		self.assertEqual(set(adm_dir.glob('*.json')), pre_adms)
	# 2027-01-01
	# "Implement transactional journal-reunite-turn command for split turns":
	# https://github.com/dmitry-ai/harness/issues/1613
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		sc_oc = self._seed_split('t4_oc', platform='opencode')
		with self.assertRaisesRegex(ValueError, 'antigravity'):
			JournalSplitReuniter(sc_oc['root'], sc_oc['tk'], [sc_oc['k1']], {'journal_directory': sc_oc['jdir'], 'source_body_step': 3}).run()
		sc = self._seed_split('t4_pend')
		(dfh_state_dir(sc['jdir']) / '1.json').write_text('{}', encoding='utf-8')
		with self.assertRaisesRegex(ValueError, 'pending'):
			JournalSplitReuniter(sc['root'], sc['tk'], [sc['k1'], sc['k2']], {'journal_directory': sc['jdir'], 'source_body_step': 4}).run()
		with self.assertRaisesRegex(ValueError, 'absorb'):
			JournalSplitReuniter(sc['root'], sc['tk'], [sc['tk']], {'journal_directory': sc['jdir']}).run()
	# 2027-01-01
	# "Implement transactional journal-reunite-turn command for split turns":
	# https://github.com/dmitry-ai/harness/issues/1613
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		self.assertIn('journal-reunite-turn', JOURNAL_COMMANDS)
		dfh_ensure_builtin_plugins(target_cmd='journal-reunite-turn')
		self.assertIsNone(REGISTRY['journal-reunite-turn']['text_fn'])
		sub = argparse.ArgumentParser().add_subparsers(dest='command')
		dfh_add_registered_parsers(sub, target_cmd='journal-reunite-turn')
		sc = self._seed_split('t5')
		resp_f = sc['root'] / 'ꘖ/data/scratch/curated.md'
		resp_f.write_text(self._RESP_FINAL, encoding='utf-8')
		bad = argparse.Namespace(absorb_key=[sc['k1']], dry_run=False, issues_closed=[], issues_created=[], journal=sc['jdir'], project=sc['root'], response_file=resp_f, source_body_step=3, sync_title=False, target_key=sc['tk'])
		with self.assertRaisesRegex(ValueError, 'mutually exclusive'):
			JournalCli.exec_reunite(bad)
		ok_args = argparse.Namespace(absorb_key=[sc['k1'], sc['k2']], dry_run=False, issues_closed=[], issues_created=[], journal=sc['jdir'], project=sc['root'], response_file=resp_f, source_body_step=None, sync_title=False, target_key=sc['tk'])
		out = JournalCli.exec_reunite(ok_args)
		self.assertTrue(out['valid'] and [1, 2, 3, 4] == out['steps'])
	# 2027-01-01
	# "Implement transactional journal-reunite-turn command for split turns":
	# https://github.com/dmitry-ai/harness/issues/1613
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		sc = self._seed_split('t6')
		JournalSplitReuniter(sc['root'], sc['tk'], [sc['k1'], sc['k2']], {'journal_directory': sc['jdir'], 'source_body_step': 4}).run()
		_, res_dir = dfh_journal_pair_dirs(sc['jdir'])
		full_txt = dfh_step_file(res_dir, 1, directory=sc['jdir']).read_text(encoding='utf-8')
		st = json.loads((sc['turns'] / f"{sc['tk']}.json").read_text(encoding='utf-8'))
		reqs, rids = ([r['text'] for r in st['requests']], [r['id'] for r in st['requests']])
		self.assertEqual(dfh_verify_answer(sc['jdir'], reqs, full_txt, f"native-{sc['tk']}", rids), [1, 2, 3, 4])
		self.assertTrue(ConflictReconcileCompatibility.is_restored_conflict_turn(st))
	# 2027-01-01
	# "Implement transactional journal-reunite-turn command for split turns":
	# https://github.com/dmitry-ai/harness/issues/1613
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		sc = self._seed_split('t7')
		JournalSplitReuniter(sc['root'], sc['tk'], [sc['k1'], sc['k2']], {'journal_directory': sc['jdir'], 'response_text': self._RESP_FINAL}).run()
		st = json.loads((sc['turns'] / f"{sc['tk']}.json").read_text(encoding='utf-8'))
		native = {'active_turn_id': None, 'conversation_id': self._CID, 'native_backend': 'b', 'platform': 'antigravity', 'primary': True, 'source_file': '', 'turns': [{'aborted': False, 'completed': True, 'final_step': 35, 'owned': True, 'requests': st['requests'], 'response': 'Different native text', 'start_step': 0, 'turn_id': 't0'}]}
		ops = {'directory': lambda _r, _d=None: sc['jdir'], 'folder': lambda _r: sc['turns'], 'locked': lambda _p: nullcontext(), 'title_sync_fn': lambda cid, title, backend=None: {'changed': False, 'conversation_id': cid, 'synced': True, 'title': title}}
		res = JournalReconciler(sc['root'], self._CID, journal_directory=sc['jdir'], preloaded_native=native, _ops=ops).run()
		self.assertTrue(res['valid'])
		self.assertEqual('delivered', json.loads((sc['turns'] / f"{sc['tk']}.json").read_text(encoding='utf-8'))['status'])
	# 2027-01-01
	# "Implement transactional journal-reunite-turn command for split turns":
	# https://github.com/dmitry-ai/harness/issues/1613
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		sc = self._seed_split('t8')
		pre = {p: p.read_bytes() for p in (sc['turns'] / f"{sc['tk']}.json", sc['turns'] / f"{sc['k1']}.json", sc['turns'] / f"{sc['k2']}.json", sc['g1'], sc['g2'], sc['res_f'])}
		with patch.object(_jsr_mod, 'dfh_rebuild_pending_index', side_effect=[KeyboardInterrupt('post-write interrupt'), {}]), self.assertRaises(KeyboardInterrupt):
			JournalSplitReuniter(sc['root'], sc['tk'], [sc['k1'], sc['k2']], {'journal_directory': sc['jdir'], 'source_body_step': 4}).run()
		self.assertEqual({p: p.read_bytes() for p in pre}, pre)
		mid_k = dfh_turn_key({'conversation_id': self._CID, 'native_backend': 'b', 'platform': 'antigravity'}, {'turn_id': 't25'})
		self._write_turn_state(sc['turns'] / f'{mid_k}.json', {'conversation_id': self._CID, 'key': mid_k, 'native_start_step': 25, 'platform': 'antigravity', 'status': 'delivered'})
		with self.assertRaisesRegex(ValueError, 'Intervening'):
			JournalSplitReuniter(sc['root'], sc['tk'], [sc['k1'], sc['k2']], {'journal_directory': sc['jdir'], 'source_body_step': 4}).run()
	# 2027-01-01
	# "Implement transactional journal-reunite-turn command for split turns":
	# https://github.com/dmitry-ai/harness/issues/1613
	# @used-by :meth:`T243._seed_one()`
	@classmethod
	def _build_frag(cls, root: Path, jdir: Path, spec: dict[str, object]) -> tuple[Path, Path]:
		req_dir, res_dir = dfh_journal_pair_dirs(jdir)
		key, reqs, steps = (str(spec['key']), list(spec['reqs']), list(spec['steps']))
		hdr = {'Journal': {'Conversation': '1, 2, 3, 4', 'Step': steps[0]}, 'Project': {'Name': 'Test', 'Path': root.as_posix()}, 'Time': {'Duration': '00:21:56', 'Request': '2026-12-31 23:00:36 UTC+3', 'Response': str(spec['response_time'])}, 'Trace': {'Conversation ID': cls._CID}}
		if spec.get('issues'):
			hdr['Issues'] = dict(spec['issues'])
		full = HeaderRenderer(hdr).render() + str(spec['response'])
		req_texts, req_ids = ([str(r['text']) for r in reqs], [str(r['id']) for r in reqs])
		ident = dfh_admission_binding(jdir, req_texts, full, f'native-{key}', req_ids)
		cap = dfh_capture_admission([root], req_texts, full, ident)
		for st, txt in zip(steps, req_texts):
			dfh_step_file(req_dir, st, directory=jdir).write_bytes(txt.encode('utf-8'))
			dfh_step_file(res_dir, st, directory=jdir).write_bytes(full.encode('utf-8'))
		gf = dfh_state_dir(jdir) / 'answer-groups' / f'native-{key}.json'
		gf.write_text(json.dumps({'admission': dict(cap.reference), 'journal': str(jdir), 'request_ids': req_ids, 'requests': req_texts, 'response_sha256': dfh_digest(full.encode('utf-8')), 'status': 'complete', 'steps': steps, 'tokens': ['tok' for _ in steps], 'turn': f'native-{key}', 'version': 1}), encoding='utf-8')
		rec = {'admission': dict(cap.reference), 'body_sha256': dfh_hash(str(spec['response']).encode('utf-8')), 'final_step': int(spec['start_step']) + 5, 'group_file': str(gf), 'group_sha256': dfh_hash(gf.read_bytes()), 'journal_steps': steps, 'recorded_at': '2026-12-31T20:22:33+00:00', 'response_file': str(dfh_step_file(res_dir, steps[0], directory=jdir)), 'response_sha256': dfh_digest(full.encode('utf-8'))}
		cls._write_turn_state(root / 'ꘖ/data/turns' / f'{key}.json', {'conversation_id': cls._CID, 'delivery': {**rec, 'delivered_completed_at': '2026-12-31T20:22:31+00:00', 'verified': True}, 'journal': str(jdir), 'journal_record': dict(rec), 'key': key, 'native_start_step': int(spec['start_step']), 'native_turn_id': f"ag-{cls._CID}-{spec['start_step']}", 'platform': str(spec['platform']), 'requests': reqs, 'status': 'delivered'})
		return (gf, Path(cap.reference['file']))
	# 2027-01-01
	# "Implement transactional journal-reunite-turn command for split turns":
	# https://github.com/dmitry-ai/harness/issues/1613
	# @used-by :meth:`T243._mk_root()`
	# @used-by :meth:`T243._seed_all()`
	@staticmethod
	def _fast_aw(aw_self) -> None:
		p = aw_self._AtomicWriter__path
		p.parent.mkdir(parents=True, exist_ok=True)
		p.write_bytes(aw_self._AtomicWriter__data)
	# 2027-01-01
	# "Implement transactional journal-reunite-turn command for split turns":
	# https://github.com/dmitry-ai/harness/issues/1613
	# @used-by :meth:`T243._mk_root()`
	@staticmethod
	def _fast_cjdi(d) -> Path:
		p = d if isinstance(d, Path) else Path(str(d))
		return p if p in _PP_CACHE else _ORIG_CJDI(d)
	# 2027-01-01
	# "Implement transactional journal-reunite-turn command for split turns":
	# https://github.com/dmitry-ai/harness/issues/1613
	# @used-by :meth:`T243._mk_root()`
	# @used-by :meth:`T243._seed_all()`
	@staticmethod
	def _fast_pp(path: str | Path, **kw: object) -> object:
		p = Path(path)
		return _PP_CACHE[p] if p in _PP_CACHE else _ORIG_PP(path, **kw)
	# 2027-01-01
	# "Implement transactional journal-reunite-turn command for split turns":
	# https://github.com/dmitry-ai/harness/issues/1613
	# @used-by :meth:`T243._mk_root()`
	@staticmethod
	def _fast_resolve(p: Path, strict: bool=False) -> Path:
		s = str(p)
		return p if (not strict) and s.startswith(_TD_PREFIX) and '..' not in p.parts else _ORIG_RES(p, strict=strict)
	# 2027-01-01
	# "Implement transactional journal-reunite-turn command for split turns":
	# https://github.com/dmitry-ai/harness/issues/1613
	# @used-by :meth:`T243._mk_root()`
	@staticmethod
	def _fast_rjdd(eff: Path) -> Path:
		hit = _PP_CACHE.get(eff)
		return hit.data_dir if None is not hit else _ORIG_RJDD(eff)
	# 2027-01-01
	# "Implement transactional journal-reunite-turn command for split turns":
	# https://github.com/dmitry-ai/harness/issues/1613
	# @used-by tests/241–260/243.py
	@classmethod
	def _seed_all(cls) -> None:
		with patch.object(AtomicWriter, 'run', cls._fast_aw), patch.object(path_resolve, 'dfh_project_paths', cls._fast_pp):
			for name, plat in (('t1', 'antigravity'), ('t2', 'antigravity'), ('t3', 'antigravity'), ('t4_oc', 'opencode'), ('t4_pend', 'antigravity'), ('t5', 'antigravity'), ('t6', 'antigravity'), ('t7', 'antigravity'), ('t8', 'antigravity')):
				cls._SC[name] = cls._seed_one(name, plat)
			w = cls._SC['t1']
			JournalSplitReuniter(w['root'], w['tk'], [w['k1'], w['k2']], {'dry_run': True, 'journal_directory': w['jdir'], 'source_body_step': 4}).run()
	# 2027-01-01
	# "Implement transactional journal-reunite-turn command for split turns":
	# https://github.com/dmitry-ai/harness/issues/1613
	# @used-by :meth:`T243._seed_all()`
	@classmethod
	def _seed_one(cls, name: str, platform: str) -> dict[str, object]:
		root = _TD_ROOT / name
		jdir, j_state, turns = ((root / 'ꙮ').resolve(), dfh_state_dir((root / 'ꙮ').resolve()), root / 'ꘖ/data/turns')
		t_reqs = [{'id': f'{cls._CID}-0', 'native_step': 0, 'text': 'Делай задачу один.'}, {'id': f'{cls._CID}-10', 'native_step': 10, 'text': 'Дополнение к задаче один.'}]
		f1_reqs, f2_reqs = ([{'id': f'{cls._CID}-20', 'native_step': 20, 'text': 'Уточнение к задаче один.'}], [{'id': f'{cls._CID}-30', 'native_step': 30, 'text': 'Финальный штрих задачи один.'}])
		nat = {'conversation_id': cls._CID, 'native_backend': 'b', 'platform': platform}
		tk, k1, k2 = (dfh_turn_key(nat, {'turn_id': 't0'}), dfh_turn_key(nat, {'turn_id': 't20'}), dfh_turn_key(nat, {'turn_id': 't30'}))
		res_f = j_state / TURN_RESERVATIONS_FILE
		res_f.write_text(json.dumps({'journal': str(jdir), 'reservations': {tk: {'conversation_id': cls._CID, 'request_ids': [r['id'] for r in t_reqs], 'status': RELEASED_CONFLICT_STATUS, 'steps': [1, 2]}}, 'version': 1}), encoding='utf-8')
		cls._write_turn_state(turns / f'{tk}.json', {'conversation_id': cls._CID, 'created_at': '2026-12-31T15:22:10+00:00', 'journal': str(jdir), 'key': tk, 'native_backend': 'b', 'native_start_step': 0, 'native_turn_id': 't0', 'platform': platform, 'project_root': str(root), 'requests': t_reqs, 'role': 'primary', 'status': 'conflict'})
		g1, a1 = cls._build_frag(root, jdir, {'key': k1, 'platform': platform, 'reqs': f1_reqs, 'response': cls._RESP_JUNK, 'response_time': '2026-12-31 22:58:51 UTC+3', 'start_step': 20, 'steps': [3]})
		g2, a2 = cls._build_frag(root, jdir, {'issues': {'Closed': ['https://github.com/dmitry-ai/harness/issues/1583']}, 'key': k2, 'platform': platform, 'reqs': f2_reqs, 'response': cls._RESP_FINAL, 'response_time': '2026-12-31 23:22:31 UTC+3', 'start_step': 30, 'steps': [4]})
		return {'a1': a1, 'a2': a2, 'g1': g1, 'g2': g2, 'jdir': jdir, 'k1': k1, 'k2': k2, 'res_f': res_f, 'root': root, 'tk': tk, 'turns': turns}
	# 2027-01-01
	# "Implement transactional journal-reunite-turn command for split turns":
	# https://github.com/dmitry-ai/harness/issues/1613
	# @used-by :meth:`T243._build_frag()`
	# @used-by :meth:`T243._seed_one()`
	# @used-by :meth:`T243.t8()`
	@staticmethod
	def _write_turn_state(path: Path, data: dict[str, object]) -> None:
		path.write_text(json.dumps(data), encoding='utf-8')
T243._seed_all()