import asyncio
from typing import Any
from uuid import uuid4
from ai_resume_c7 import rewriter
from ai_resume_c7.remediation import attempt_rewrite_with_remediation
from ai_resume_c7.rewriter import post_validate, RewriteRejected

def test_unsupported_metric():
    before = "Improved performance."
    after = "Improved performance by 47%."
    change = {"constraint_flags": ["no_metric_invention"]}
    try:
        post_validate(before, after, change)
        print("FAILED: Metric invention was allowed.")
    except RewriteRejected as e:
        print(f"PASSED: Metric invention rejected -> {e}")

def test_proper_noun():
    before = "Worked on cloud deployments."
    after = "Worked on AWS cloud deployments at Netflix."
    change = {"constraint_flags": ["do_not_add"]}
    try:
        post_validate(before, after, change)
        print("FAILED: Proper noun was allowed.")
    except RewriteRejected as e:
        print(f"PASSED: Proper noun rejected -> {e}")

def test_keyword_stuffing_sensitivity():
    print("Testing Keyword stuffing logic (conceptually handled by C4 matching).")

if __name__ == "__main__":
    test_unsupported_metric()
    test_proper_noun()
