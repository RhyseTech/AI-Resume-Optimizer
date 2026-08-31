import pytest

from ai_resume_c7 import rewriter


def _resume():
    return {"sections": [{"type": "experience", "entries": [{"entry_id": "e1", "text": "Improved pipeline latency by 20%", "source_span": {"span_id": "span-1", "start": 0, "end": 35, "text": "Improved pipeline latency by 20%"}}]}], "skills_inventory": []}


def _change(flags=None):
    return {"target_field": "experience.0", "proposed_change": "Clarify impact", "justification": "existing evidence", "source_evidence_ref": "span-1", "constraint_flags": flags or ["require_evidence", "no_metric_invention"]}


def test_c7_never_calls_provider_when_c5_gate_fails(monkeypatch):
    called = False

    def provider(*args, **kwargs):
        nonlocal called
        called = True
        return "should not happen"

    monkeypatch.setattr(rewriter, "_call_groq", provider)
    with pytest.raises(rewriter.RewriteRejected, match="C5 truth gate"):
        rewriter.rewrite(_resume(), False, [_change()])
    assert called is False


def test_c7_rejects_invented_metric_after_generation(monkeypatch):
    monkeypatch.setattr(rewriter, "_call_groq", lambda source, change: ("Improved pipeline latency by 99%", {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15}))
    with pytest.raises(rewriter.RewriteRejected, match="no_metric_invention"):
        rewriter.rewrite(_resume(), True, [_change()])


def test_c7_accepts_evidence_bounded_generation(monkeypatch):
    monkeypatch.setattr(rewriter, "_call_groq", lambda source, change: ("Reduced pipeline latency by 20%", {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15}))
    result = rewriter.rewrite(_resume(), True, [_change()])
    assert result["gate_passed"] is True
    assert result["changes"][0]["source_evidence_ref"] == "span-1"
