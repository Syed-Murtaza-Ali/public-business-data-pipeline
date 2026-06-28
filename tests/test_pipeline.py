"""Automated tests for the cleaning, matching, and scoring logic.

Run with pytest, or directly:  py tests/test_pipeline.py
No fixtures/frameworks beyond plain asserts.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.cleaning.normalize import (normalize_name, normalize_website,
                                    normalize_phone, normalize_email)
from src.cleaning.record import clean_record
from src.matching.dedupe import find_duplicates
from src.scoring.score import score_record, recommended_contact_method, enrich, is_valid


def test_email_normalization():
    assert normalize_email("  INFO@Example.COM ") == ("info@example.com", True, True)
    assert normalize_email("Jane.Doe@Firm.io") == ("jane.doe@firm.io", True, False)
    assert normalize_email("broken@@x") == ("", False, False)
    assert normalize_email("") == ("", False, False)


def test_phone_normalization_by_country():
    assert normalize_phone("(312) 555-1234", "US") == ("+13125551234", True)
    assert normalize_phone("+1-800-555-0199") == ("+18005550199", True)
    assert normalize_phone("000", "US") == ("", False)          # invalid
    assert normalize_phone("", "US") == ("", False)             # missing


def test_website_normalization():
    assert normalize_website("Example.com/page/?utm_source=ad&id=5") == (
        "https://example.com/page?id=5", "example.com")  # tracking stripped, slash trimmed
    assert normalize_website("https://www.Acme.com//") == ("https://www.acme.com", "acme.com")
    assert normalize_website("garbage") == ("", "")             # invalid


def test_name_normalization_preserves_brands():
    assert normalize_name("  ACME  SOFTWARE  LLC ") == "Acme Software LLC"
    assert normalize_name("iSoftStone") == "iSoftStone"         # brand untouched


def test_missing_value_handling_never_fabricates():
    rec = clean_record({"business_name": "Foo", "phone": "not-a-number",
                        "website": "::::", "email": "nope"})
    assert rec["phone"] == "" and rec["website"] == "" and rec["email"] == ""
    assert "invalid_phone_dropped" in rec["notes"]


def test_duplicate_detection_merges_and_combines():
    recs = [
        {"business_name": "Acme Marketing", "domain": "acme.com", "phone": "+13125550100",
         "email": "", "city": "Chicago", "source_name": "OSM", "source_url": "u1"},
        {"business_name": "Acme Marketing LLC", "domain": "", "phone": "+13125550100",
         "email": "info@acme.com", "city": "Chicago", "source_name": "YP", "source_url": "u2"},
        {"business_name": "Beta Agency", "domain": "beta.com", "phone": "", "email": "",
         "city": "Chicago", "source_name": "OSM", "source_url": "u3"},
    ]
    merged, dups = find_duplicates(recs)
    assert dups == 1 and len(merged) == 2
    acme = next(r for r in merged if r["business_name"].startswith("Acme"))
    assert acme["confirmed_by_multiple_sources"]
    assert acme["domain"] == "acme.com" and acme["email"] == "info@acme.com"  # blanks filled


def test_quality_scoring_and_validity():
    full = {"business_name": "X", "website": "https://x.com", "phone": "+13125550100",
            "email": "ceo@x.com", "email_is_generic": False, "city": "Chicago",
            "country": "United States", "confirmed_by_multiple_sources": True}
    assert score_record(full) == 100
    enrich(full)
    assert is_valid(full)
    assert recommended_contact_method(full) == "Multiple methods"

    bare = {"business_name": "Y"}
    enrich(bare)
    assert not is_valid(bare)
    assert recommended_contact_method(bare) == "No reliable contact method"


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for t in tests:
        t()
        print(f"PASS {t.__name__}")
    print(f"\n{len(tests)} tests passed")
