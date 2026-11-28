"""Checks that prompt hints and shopping posts stay off the website.

Run from the Snewzy folder:  python3 -m unittest tests.test_content_filters -v
"""
import unittest
from types import SimpleNamespace

from news_hub.modules.config_loader import KeywordsConfig
from news_hub.modules.fetcher import is_excluded
from news_hub.modules.summarizer import parse_response


class PromptHints(unittest.TestCase):
    def test_leading_hint_is_removed(self):
        # Seen live on 2026-11-28 in the Alice Huang summary
        s, _ = parse_response("SUMMARY: [2-4 sentences] The article details an unproven claim.\nBULLET POINTS:\n- one")
        self.assertEqual(s, "The article details an unproven claim.")

    def test_hint_on_its_own_line_is_removed(self):
        s, _ = parse_response("SUMMARY:\n[2-4 sentences]\nShares rose 5%.\nBULLET POINTS:\n- one")
        self.assertEqual(s, "Shares rose 5%.")

    def test_hint_in_bullets_is_removed(self):
        _, b = parse_response("SUMMARY: Shares rose.\nBULLET POINTS:\n- [key point] Revenue up\n- Costs down")
        self.assertEqual(b, "- Revenue up\n- Costs down")

    def test_brackets_inside_the_news_are_kept(self):
        s, _ = parse_response("SUMMARY: The bill [HR 1234] passed. It goes to the Senate.\nBULLET POINTS:\n- one")
        self.assertEqual(s, "The bill [HR 1234] passed. It goes to the Senate.")

    def test_reply_that_is_only_a_hint_is_rejected(self):
        self.assertEqual(parse_response("SUMMARY: [2-4 sentences]\nBULLET POINTS:\n- one"), (None, None))


class ShoppingPosts(unittest.TestCase):
    kw = KeywordsConfig()

    def test_sale_posts_from_the_live_run_are_excluded(self):
        for t in ["The Peak Design Gear We Love Is Up to 40 Percent Off at Shop.com",
                  "HexClad Pans Black Friday Sale: Save Up to $70 (2026)",
                  "Oura Ring 5 Is $100 Off This Black Friday and Cyber Week (2026)",
                  "Best Cyber Monday laptop deals", "Save 30% off Pixel phones",
                  "Wired coupon codes for December"]:
            self.assertTrue(is_excluded(t, self.kw), t)

    def test_news_is_kept(self):
        for t in ["Nvidia hits pause on chip shipments to Southeast Asia",
                  "Salesforce buys an AI startup", "Wholesale prices fell in October",
                  "How far can you track a Samsung SmartTag?",
                  "S&P considers Nvidia credit downgrade over governance"]:
            self.assertFalse(is_excluded(t, self.kw), t)

    def test_config_can_still_override_the_list(self):
        self.assertFalse(is_excluded("Black Friday Sale: 50% off", SimpleNamespace(exclude_titles=["coupon"])))


if __name__ == "__main__":
    unittest.main()
