# 2026-10-20 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from datetime import datetime, timezone
# 2026-11-27 "Move repository and grounding subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/382
from Df.Harness.Text.SourceCheckValidator import SourceCheckValidator
from Df.Harness.Text.SourceEvaluator import SourceEvaluator
from Df.Harness.Text.SourceIntegrityChecker import SourceIntegrityChecker
from Df.Harness.Text.SourceProber import SourceProber
from Df.Harness.Text.SourceReceiptReader import SourceReceiptReader
from Df.Harness.Text.SourceReceiptStore import SourceReceiptStore
from Df.Harness.lib.text_sources import SOURCE_MAX_AGE, dfh_check_claim_sources as check_claim_sources, dfh_check_source_links as check_links, dfh_source_attempt as _attempt, dfh_source_urls as source_urls
# @used-by unused
def _evaluate(root, candidate, spec):
	return SourceEvaluator(root, candidate, spec).evaluate()
# @used-by unused
def probe_links(root, candidate, *, fetcher=None):
	return SourceProber(root, candidate, fetcher=fetcher).probe()
# @used-by unused
def read_source_check(root, candidate, reference):
	return SourceReceiptReader(root, candidate, reference).read()
# @used-by unused
def save_source_check(root, candidate, spec):
	return SourceReceiptStore(root, candidate, spec).save()
# @used-by unused
def source_integrity(root, candidate, reference):
	return SourceIntegrityChecker(root, candidate, reference).check()
# @used-by unused
def validate_source_checks(root, candidate, records):
	return SourceCheckValidator(root, candidate, records).validate()
