from app.services.appsheet.numeric_codes import normalize_numeric_code


def test_normalize_numeric_code_strips_leading_zeros_and_decimals():
    assert normalize_numeric_code("000000000000101574") == "101574"
    assert normalize_numeric_code("002067301") == "2067301"
    assert normalize_numeric_code(155676.0) == "155676"
    assert normalize_numeric_code("2.043") == "2043"
    assert normalize_numeric_code("0") == "0"
    assert normalize_numeric_code("") == ""
    assert normalize_numeric_code(None) == ""
