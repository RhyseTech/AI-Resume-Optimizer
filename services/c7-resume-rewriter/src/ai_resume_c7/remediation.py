import json
import logging
from typing import Any

from .config import settings
from . import rewriter

logger = logging.getLogger(__name__)

def attempt_rewrite_with_remediation(before_text: str, change: dict) -> tuple[str, dict]:
    """
    Attempt to rewrite the text by calling Groq. If post-validation fails due to a constraint
    violation (e.g. proper noun added), catch the exception, append a firm corrective instruction
    to the prompt (remediation), and try again up to settings.groq_max_retries (or hardcoded 2).
    
    If it fails all remediation attempts, raises RewriteRejected.
    """
    max_attempts = 3
    last_error: Exception | None = None
    
    # We will temporarily add remediation instructions to the change dictionary for the LLM context
    current_change = dict(change)
    remediation_history = []
    
    for attempt in range(max_attempts):
        if remediation_history:
            # Provide explicit feedback to the LLM based on previous failures
            current_change["remediation_feedback"] = remediation_history
            
        try:
            after_text, usage = rewriter._call_groq(before_text, current_change)
            
            # Post-generation constraint checks
            rewriter.post_validate(before_text, after_text, current_change)
            
            # Full before/after diff validation
            rewriter._validate_diff(before_text, after_text, current_change)
            
            return after_text, usage
            
        except rewriter.RewriteRejected as e:
            last_error = e
            error_msg = str(e)
            logger.warning(f"Rewrite attempt {attempt + 1} rejected: {error_msg}")
            
            # Record the failure so the next LLM attempt explicitly avoids it
            remediation_history.append(f"PREVIOUS ATTEMPT FAILED: {error_msg}. YOU MUST CORRECT THIS IN YOUR NEXT RESPONSE.")
            
    raise rewriter.RewriteRejected(f"Failed to produce a valid rewrite after {max_attempts} remediation attempts. Last error: {last_error}")
