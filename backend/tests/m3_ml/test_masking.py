# Owner: M3 (ML)
import pytest

from app.triage.masking import PiiMasker

masker = PiiMasker()


@pytest.mark.parametrize("raw", ["9829012345", "+91 98290 12345", "+91-9829012345", "098290-12345", "98290 12345"])
def test_indian_mobile_formats_are_masked(raw):
    result = masker.mask(f"Please call me on {raw} today")
    assert "[PHONE]" in result.text and "98290" not in result.text
    assert result.masked_counts["PHONE"] == 1


def test_email_and_upi_are_masked_differently():
    result = masker.mask("mail a.b@gmail.com or pay via rahul@okhdfc")
    assert "[EMAIL]" in result.text and "[UPI]" in result.text
    assert "gmail" not in result.text and "okhdfc" not in result.text


def test_transaction_references_are_masked():
    assert "[TXN_REF]" in masker.mask("Txn ref 4021XXXX8812 failed").text
    assert "[TXN_REF]" in masker.mask("reference 402198765432100 pending").text


def test_amounts_and_times_are_left_alone():
    text = "I recharged Rs 299 at 10:15 AM and was billed Rs 1,180"
    assert masker.mask(text).text == text


def test_text_without_personal_data_is_unchanged_with_no_counts():
    result = masker.mask("No internet since morning")
    assert result.text == "No internet since morning" and result.masked_counts == {}


def test_sample_normal_case_is_masked_as_expected(sample_complaints):
    s = sample_complaints["S-NORMAL-1"]
    result = masker.mask(s["text"])
    for token in s["expect"]["masked_contains"]:
        assert token in result.text
    assert "98765" not in result.text and "8812" not in result.text
    assert "299" in result.text  # the amount stays


def test_alphanumeric_transaction_ids_are_masked():
    from app.triage.masking import PiiMasker
    out = PiiMasker().mask("Transaction ID TXN884213 and ref UTR-AB12345 failed, order 299 plan")
    assert "TXN884213" not in out.text and "AB12345" not in out.text and "[TXN_REF]" in out.text
    assert "plan" in out.text  # ordinary words are untouched
