# Owner: M3 (ML)
from app.triage.normalize import normalize_location, normalize_text, text_hash


def test_normalize_text_ignores_case_punctuation_and_spacing():
    assert normalize_text("No  Internet since 8 AM!!!") == "no internet since 8 am"


def test_same_normalised_text_gives_the_same_64_char_hash():
    a, b = text_hash("No  Internet since 8 AM!!!"), text_hash("no internet since 8 am")
    assert a == b and len(a) == 64 and all(ch in "0123456789abcdef" for ch in a)


def test_different_text_gives_a_different_hash():
    assert text_hash("no internet") != text_hash("no internet since 8 am")


def test_location_is_city_first_and_lowercase():
    assert normalize_location("Sardarpura, Jodhpur") == "jodhpur/sardarpura"
    assert normalize_location("  sardarpura ,  JODHPUR ") == "jodhpur/sardarpura"


def test_single_part_location_and_blank_values():
    assert normalize_location("Jodhpur") == "jodhpur"
    assert normalize_location(None) is None and normalize_location("   ") is None


def test_alias_is_expanded():
    assert normalize_location("Sardarpura, JDH") == "jodhpur/sardarpura"
