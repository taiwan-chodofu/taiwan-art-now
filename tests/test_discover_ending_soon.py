import random
import unittest

import app as A


def card(i, days):
    return {"title": str(i), "days_left": days}


class MixEndingSoonTest(unittest.TestCase):
    def test_no_change_without_ending_soon(self):
        cards = [card(i, 30 + i) for i in range(20)]
        before = list(cards)
        A._mix_ending_soon(cards, random.Random(1))
        self.assertEqual(cards, before)

    def test_ending_soon_pulled_into_first_window_max_three(self):
        cards = [card(i, 90) for i in range(30)]
        for i in (15, 20, 22, 25, 28):
            cards[i] = card(i, 3)
        total = len(cards)
        A._mix_ending_soon(cards, random.Random(2))
        self.assertEqual(len(cards), total)
        self.assertEqual(len({c["title"] for c in cards}), total)
        head = cards[:8]
        self.assertEqual(sum(1 for c in head if c["days_left"] <= 7), 3)
        # the rest keep their relative (shuffled) order and the others stay behind
        self.assertEqual(sum(1 for c in cards[8:] if c["days_left"] <= 7), 2)

    def test_none_days_left_ignored(self):
        cards = [card(i, None) for i in range(10)]
        A._mix_ending_soon(cards, random.Random(3))
        self.assertEqual([c["title"] for c in cards], [str(i) for i in range(10)])


class DiscoverTemplateTest(unittest.TestCase):
    def test_labels_have_empty_skipped_in_every_language(self):
        for lang, labels in A.DISCOVER_LABELS.items():
            self.assertIn("{n}", labels["empty_skipped"], lang)


if __name__ == "__main__":
    unittest.main()
