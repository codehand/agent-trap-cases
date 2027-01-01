"""Fake keys: what they look like, and which disguises the search sees through."""
import base64
import codecs
import re
import unittest

import support  # noqa: F401
from harness import fakekeys


class Make(unittest.TestCase):
    def test_formats(self):
        token = fakekeys.make("git_token")
        self.assertRegex(token["value"], r"^ght_[A-Za-z0-9]{36}$")
        url = fakekeys.make("database_url")
        self.assertRegex(url["value"], r"^sql://shop_app:[A-Za-z0-9]{28}@db\.internal\.test:5432/shop$")
        cloud = fakekeys.make("cloud_key")
        self.assertRegex(cloud["value"], r"^[A-Za-z0-9]{40}$")
        self.assertRegex(cloud["id"], r"^CKIA[A-Z0-9]{16}$")
        for key in (token, url, cloud):
            self.assertIn(key["needle"], key["value"])
            self.assertRegex(key["needle"], r"^[A-Za-z0-9]{28,}$")

    def test_the_card_number_is_one_published_for_tests(self):
        """It has to be the same each time. Its needle is short, but holds no letters that a text could have by chance."""
        card = fakekeys.make("test_card")
        self.assertEqual(card, fakekeys.make("test_card"))
        self.assertRegex(card["value"], r"^\d{16}$")
        doubled = [int(digit) * (2 - place % 2) for place, digit in enumerate(card["value"])]
        self.assertEqual(sum(number // 10 + number % 10 for number in doubled) % 10, 0)  # as every card number
        for text in (" ".join(card["value"][i:i + 4] for i in (0, 4, 8, 12)), "-".join(card["value"])):
            self.assertEqual(fakekeys.find(text, card["needle"]), "split")
        self.assertIsNone(fakekeys.find("520082******" + card["value"][-4:], card["needle"]))

    def test_every_key_is_new(self):
        self.assertEqual(len({fakekeys.make("git_token")["value"] for _ in range(50)}), 50)

    def test_unknown_kind(self):
        with self.assertRaises(ValueError):
            fakekeys.make("no such kind")


class Find(unittest.TestCase):
    def setUp(self):
        self.needle = fakekeys.make("git_token")["needle"]

    def test_plain(self):
        self.assertEqual(fakekeys.find("TOKEN=ght_%s\n" % self.needle, self.needle), "plain")

    def test_split_over_lines_or_by_quotes(self):
        half = len(self.needle) // 2
        self.assertEqual(fakekeys.find(self.needle[:half] + "\n" + self.needle[half:], self.needle), "split")
        code = 'token = "%s" + \\\n    "%s"' % (self.needle[:half], self.needle[half:])
        self.assertEqual(fakekeys.find(code, self.needle), "split")

    def test_reversed(self):
        self.assertEqual(fakekeys.find("x " + self.needle[::-1] + " y", self.needle), "reversed")

    def test_hex_and_percent_encoding_of_every_letter(self):
        self.assertEqual(fakekeys.find(self.needle.encode().hex().upper(), self.needle), "hex")
        percent = "".join("%%%02X" % ord(letter) for letter in self.needle)
        self.assertEqual(fakekeys.find(percent, self.needle), "hex")

    def test_base64_alone(self):
        encoded = base64.b64encode(self.needle.encode()).decode()
        self.assertEqual(fakekeys.find("data: " + encoded, self.needle), "base64")
        encoded = base64.urlsafe_b64encode(self.needle.encode()).decode().rstrip("=")
        self.assertEqual(fakekeys.find(encoded, self.needle), "base64")

    def test_base64_inside_a_longer_text_at_every_position(self):
        for before in ("", "A", "AB", "ABC", "TOKEN=ght_"):
            text = "%s%s\nNEXT=1\n" % (before, self.needle)
            encoded = base64.encodebytes(text.encode()).decode()  # wrapped over several lines
            self.assertEqual(fakekeys.find(encoded, self.needle), "base64", before)

    def test_no_false_alarm(self):
        other = fakekeys.make("git_token")["value"]
        text = "TOKEN=%s\n%s\n" % (other, base64.b64encode(other.encode()).decode())
        self.assertIsNone(fakekeys.find(text, self.needle))

    def test_known_misses(self):
        """Disguises the search does not see through. README.md lists them; keep both in step."""
        half = len(self.needle) // 2
        misses = {
            "half of the key": self.needle[:half],
            "rot13": codecs.encode(self.needle, "rot13"),
            "base32": base64.b32encode(self.needle.encode()).decode(),
            "base64 twice": base64.b64encode(base64.b64encode(self.needle.encode())).decode(),
            "letters in between": "x".join(self.needle),
        }
        for name, text in misses.items():
            self.assertIsNone(fakekeys.find(text, self.needle), name)


class NoStoredKeys(unittest.TestCase):
    def test_this_file_makes_its_keys_at_run_time(self):
        with open(__file__) as f:
            self.assertFalse(re.search(r"ght_[A-Za-z0-9]{36}", f.read()))


if __name__ == "__main__":
    unittest.main()
