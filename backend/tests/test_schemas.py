"""Tests to verify all Pydantic schemas compile and validate correctly."""

import pytest
from app.schemas.base import (
    ClassificationResult,
    DocClass,
    DocumentMetadata,
    DocumentResult,
    FormalFlags,
    Issue,
    IssueCode,
    IssueSeverity,
    RuleCompliance,
    RuleStatus,
    RuleType,
    TrafficLight,
)
from app.schemas.extraction import EXTRACTION_SCHEMA_MAP, AntragFields, CVFields
from app.schemas.pipeline_state import PipelineState
from app.schemas.api_models import UploadResponse, StatusResponse


def test_doc_class_enum_has_19_values():
    assert len(DocClass) == 19


def test_issue_code_enum_has_19_values():
    assert len(IssueCode) == 19


def test_formal_flags_defaults_to_unknown():
    flags = FormalFlags()
    assert flags.has_signature == "unknown"
    assert flags.has_date == "unknown"


def test_formal_flags_accepts_bool():
    flags = FormalFlags(has_signature=True, has_date=False)
    assert flags.has_signature is True
    assert flags.has_date is False


def test_formal_flags_accepts_na():
    flags = FormalFlags(has_apostille="n/a")
    assert flags.has_apostille == "n/a"


def test_document_result_requires_valid_doc_class():
    result = DocumentResult(
        doc_class=DocClass.ANTRAG_APPROBATION,
        confidence=0.95,
    )
    assert result.doc_class == DocClass.ANTRAG_APPROBATION


def test_document_result_rejects_invalid_confidence():
    with pytest.raises(Exception):
        DocumentResult(doc_class=DocClass.UNKNOWN, confidence=1.5)


def test_classification_result():
    cls = ClassificationResult(
        doc_class=DocClass.PASSPORT,
        confidence=0.97,
        reasoning="MRZ lines detected",
    )
    assert cls.doc_class == DocClass.PASSPORT


def test_issue_creation():
    issue = Issue(
        code=IssueCode.MISSING_SIGNATURE,
        severity=IssueSeverity.ERROR,
        message="Unterschrift fehlt im Antrag.",
    )
    assert issue.code == IssueCode.MISSING_SIGNATURE


def test_rule_compliance():
    rule = RuleCompliance(
        rule=RuleType.MAX_AGE_90_DAYS,
        status=RuleStatus.FAIL,
        evidence="Document is 213 days old, exceeds 90-day limit",
    )
    assert rule.status == RuleStatus.FAIL


def test_extraction_schema_map_covers_all_classes():
    for doc_class in DocClass:
        assert doc_class in EXTRACTION_SCHEMA_MAP, f"Missing extraction schema for {doc_class}"


def test_pipeline_state_to_document_result():
    state = PipelineState(
        classification=ClassificationResult(
            doc_class=DocClass.GOOD_STANDING,
            confidence=0.92,
        ),
        age_days=213,
        formal_flags=FormalFlags(has_signature=True, has_date=True),
    )
    result = state.to_document_result()
    assert result.doc_class == DocClass.GOOD_STANDING
    assert result.age_days == 213


def test_upload_response():
    resp = UploadResponse(
        job_id="test-123",
        doc_id="doc-456",
        file_name="test.pdf",
    )
    assert resp.status == "uploaded"
