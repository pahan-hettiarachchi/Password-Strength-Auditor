"""Repeatable unit tests using fictional/example passwords only."""
import unittest

from auditor import audit_password, calculate_entropy


class AuditorTests(unittest.TestCase):
    def test_common_password(self):
        result = audit_password("password")
        self.assertEqual(result["level"], "VERY WEAK")
        self.assertEqual(result["score"], 0)

    def test_weak_short_password(self):
        result = audit_password("abc123")
        self.assertIn(result["level"], ("VERY WEAK", "WEAK"))

    def test_strong_password(self):
        result = audit_password("Xk9#mQ2$vL7!pR4&")
        self.assertIn(result["level"], ("STRONG", "VERY STRONG"))

    def test_keyboard_pattern_detected(self):
        result = audit_password("qwertyUI123!")
        self.assertTrue(any("keyboard-adjacent" in f for f in result["findings"]))

    def test_sequence_detected(self):
        result = audit_password("abcd1234EFGH!")
        self.assertTrue(any("sequence" in f for f in result["findings"]))

    def test_repeated_chars_detected(self):
        result = audit_password("aaaBBB111!!!")
        self.assertTrue(any("repeated" in f for f in result["findings"]))

    def test_dictionary_word_detected(self):
        result = audit_password("Dr4g0nRider99!")
        self.assertTrue(any("dictionary word" in f for f in result["findings"]))

    def test_personal_info_detected(self):
        result = audit_password("Pahan1234!xQ", personal_info=["pahan"])
        self.assertTrue(any("personal information" in f for f in result["findings"]))

    def test_empty_password_raises(self):
        with self.assertRaises(ValueError):
            audit_password("")

    def test_entropy_increases_with_length(self):
        self.assertLess(calculate_entropy("abcd"), calculate_entropy("abcdefgh"))

    def test_crack_times_present(self):
        result = audit_password("correct horse battery staple!9Q")
        self.assertIn("MD5 (fast, unsalted)", result["crack_times"])

    def test_repeated_padding_is_not_scored_as_strong(self):
        # Long and high character variety, but just the same chunk
        # repeated many times — should not score as STRONG/VERY STRONG.
        result = audit_password("pahan123!" * 11)
        self.assertTrue(any("repeated or structured content" in f for f in result["findings"]))
        self.assertNotIn(result["level"], ("STRONG", "VERY STRONG"))

    def test_repeated_name_padding_detected(self):
        result = audit_password(
            "pahanhettiarachchi" * 5, personal_info=["pahan"]
        )
        self.assertTrue(any("repeated or structured content" in f for f in result["findings"]))
        self.assertNotIn(result["level"], ("STRONG", "VERY STRONG"))

    def test_genuinely_random_long_password_not_penalized(self):
        # A real high-entropy password should NOT trigger the
        # repetition penalty just because it's long.
        result = audit_password("qT9#vL2$mK7!rW4&zX1@nB8%jF5^hP3*")
        self.assertFalse(any("repeated or structured content" in f for f in result["findings"]))


if __name__ == "__main__":
    unittest.main()
