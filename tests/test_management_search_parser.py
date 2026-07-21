import unittest

from app.services.management_search_parser import (
    is_numeric_search_term,
    normalize_numeric_term,
    parse_search_terms,
)


class ManagementSearchParserTest(unittest.TestCase):
    def test_empty_input(self):
        self.assertEqual(parse_search_terms(""), [])
        self.assertEqual(parse_search_terms("   "), [])

    def test_single_term_with_spaces_preserved(self):
        self.assertEqual(parse_search_terms("Arcelor Mittal"), ["Arcelor Mittal"])

    def test_comma_separated_terms(self):
        self.assertEqual(
            parse_search_terms("38848, 38852, 38839"),
            ["38848", "38852", "38839"],
        )

    def test_newline_separated_terms(self):
        self.assertEqual(
            parse_search_terms("38848\n38852\r\n38839"),
            ["38848", "38852", "38839"],
        )

    def test_semicolon_and_tab_separators(self):
        self.assertEqual(
            parse_search_terms("38848;38852\t38839"),
            ["38848", "38852", "38839"],
        )

    def test_space_separated_numeric_list(self):
        self.assertEqual(
            parse_search_terms("38848 38852 38839"),
            ["38848", "38852", "38839"],
        )

    def test_multiple_spaces_separator(self):
        self.assertEqual(
            parse_search_terms("38848   38852"),
            ["38848", "38852"],
        )

    def test_mixed_separators_in_one_input(self):
        self.assertEqual(
            parse_search_terms("38848, 38852\n6102555395; 2051949"),
            ["38848", "38852", "6102555395", "2051949"],
        )

    def test_numeric_term_detection(self):
        self.assertTrue(is_numeric_search_term("038848"))
        self.assertTrue(is_numeric_search_term("6102555395"))
        self.assertFalse(is_numeric_search_term("Arcelor"))
        self.assertFalse(is_numeric_search_term("NF-123"))

    def test_normalize_numeric_term_strips_leading_zeros(self):
        self.assertEqual(normalize_numeric_term("038848"), "38848")
        self.assertEqual(normalize_numeric_term("000"), "0")


if __name__ == "__main__":
    unittest.main()
