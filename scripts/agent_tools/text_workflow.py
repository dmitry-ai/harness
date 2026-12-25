# 2026-10-20 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
# 2026-11-27 "Move repository and grounding subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/382
from Df.Harness.Text.IntegrityVerifier import IntegrityVerifier as TextIntegrityVerifier
from Df.Harness.Text.Workspace import Workspace as ClientTextWorkspace
from Df.Harness.lib.text_sections import TEXT_KINDS as KINDS
from Df.Harness.lib.text_workflow import APPLIED_CHECK_KEYS as _APPLIED_CHECK_KEYS, dfh_find_registered_text as _find_registered, dfh_gate_paths as gate_paths, dfh_gate_requests as gate_requests, dfh_has_linked_ancestor as _has_linked_ancestor, dfh_hash_or_none as _hash_or_none, dfh_immutable_text as _immutable, dfh_read_json_sig as _read, dfh_record_text_answer as record_answer, dfh_target_bytes as _target_bytes, dfh_text_folder as _folder, dfh_text_roots as _roots, dfh_write_candidate_output as write_candidate_output
# @used-by unused
def _applied_integrity(root, name, entry, *, require_live_proof=True):
	return TextIntegrityVerifier(ClientTextWorkspace(root)).applied_integrity(name, entry, require_live_proof=require_live_proof)
# @used-by unused
def _claim_snapshot(root, checked):
	return TextIntegrityVerifier(ClientTextWorkspace(root)).claim_snapshot(checked)
# @used-by unused
def _document(root, name):
	return ClientTextWorkspace(root).document(name)
# @used-by unused
def _index(root):
	return ClientTextWorkspace(root).index()
# @used-by unused
def _reconciled_integrity(root, name, entry):
	return TextIntegrityVerifier(ClientTextWorkspace(root)).reconciled_integrity(name, entry)
# @used-by unused
def _save_index(root, value):
	ClientTextWorkspace(root).save_index(value)
# @used-by unused
def _verify_applied_successor(root, name, current, original):
	return TextIntegrityVerifier(ClientTextWorkspace(root)).verify_applied_successor(name, current, original)
# @used-by unused
def apply(root, reference):
	return ClientTextWorkspace(root).apply(reference)
# @used-by unused
def begin(root, spec):
	return ClientTextWorkspace(root, strict=True).begin(spec)
# @used-by unused
def check(root, ident, candidate, manifest=None, *, run_replay=False, replay_record=None, warning_dispositions=None, applied=False):
	return ClientTextWorkspace(root).check(ident, candidate, manifest, run_replay=run_replay, replay_record=replay_record, warning_dispositions=warning_dispositions, applied=applied)
# @used-by unused
def gate(root, *, targets=None, response=None, publication=False, capture=False):
	return ClientTextWorkspace(root).gate(targets=targets, response=response, publication=publication, capture=capture)
# @used-by unused
def integrity_snapshot(root, entries):
	return TextIntegrityVerifier(ClientTextWorkspace(root)).snapshot(entries)
# @used-by unused
def operation(root, ident):
	return ClientTextWorkspace(root).operation(ident)
# @used-by unused
def operation_meta(root, ident):
	return ClientTextWorkspace(root).operation_meta(ident)
# @used-by unused
def read_check(root, reference):
	return ClientTextWorkspace(root).read_check(reference)
# @used-by unused
def refresh_check(root, reference, *, applied=False):
	return ClientTextWorkspace(root).refresh_check(reference, applied=applied)
# @used-by unused
def scope_issues(op, base, candidate):
	return ClientTextWorkspace.scope_issues(op, base, candidate)
# @used-by :func:`Df.Harness.lib.admission_ops.dfh_verify_admission()`
def verify_integrity(graph):
	if not isinstance(graph, dict) or 1 != graph.get('schema_version') or not isinstance(graph.get('root'), str) or not Path(graph['root']).is_absolute() or not isinstance(graph.get('targets'), list):
		raise ValueError('Invalid historical text integrity graph')
	return TextIntegrityVerifier(ClientTextWorkspace(graph['root'])).verify(graph)
