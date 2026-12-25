# 2026-10-20 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
# 2026-11-27 "Move repository and grounding subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/382
from Df.Harness.Text.ClaimMapValidator import ClaimMapValidator
from Df.Harness.Text.ClaimRegistryStore import ClaimRegistryStore
from Df.Harness.lib.text_claims import dfh_claim_subset as subset, dfh_evidence_inputs as evidence_inputs, dfh_primary_numbers as primary_numbers, dfh_registry_path as registry_path, dfh_text_digest as digest, dfh_text_issue as _issue, dfh_text_nonempty as _nonempty
from .text_sections import content_blocks as blocks
# @used-by unused
def save_registry(root, candidate, *, expected_sha256=None, reference=None, reassessments=None):
	return ClaimRegistryStore(root, candidate, expected_sha256=expected_sha256, reference=reference, reassessments=reassessments).save()
# @used-by unused
def validate_map(root, text, kind, manifest):
	return ClaimMapValidator(root, text, kind, manifest).validate()
