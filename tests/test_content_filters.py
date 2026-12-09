"""Checks that prompt hints and shopping posts stay off the website.

Run from the Snewzy folder:  python3 -m unittest tests.test_content_filters -v
"""
import unittest
from types import SimpleNamespace

from news_hub.modules.config_loader import KeywordsConfig
from news_hub.modules.fetcher import is_excluded, is_on_topic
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


class FocusTopics(unittest.TestCase):
    """Site focus (2026-12-08): AI, finance incl. war/politics effects, tech culture."""
    kw = KeywordsConfig(focus_topics=["ai", "stocks", "tariffs", "war", "smart glasses", "s&p"])

    def test_on_topic_titles_are_kept(self):
        for t in ["AI startup raises $50 million", "Stocks fall as tariffs bite",
                  "Meta's new smart glasses sell out", "S&P 500 hits a record",
                  "How the war is moving oil and chip prices"]:
            self.assertTrue(is_on_topic(t, "", self.kw), t)

    def test_match_in_feed_text_counts(self):
        self.assertTrue(is_on_topic("Big week for Apple", "Analysts say AI features drove sales.", self.kw))

    def test_off_topic_titles_are_dropped(self):
        for t in ["The Ghost of Tsushima anime's first trailer delivers brutality",
                  "Best hiking boots for winter", "New Star Wars show gets a date"]:
            self.assertFalse(is_on_topic(t, "", self.kw), t)

    def test_whole_words_only(self):
        # "ai" must not match inside "said" or "mountain"; "war" not inside "software"
        self.assertFalse(is_on_topic("He said the mountain software update was fine", "", self.kw))

    def test_empty_focus_keeps_everything(self):
        self.assertTrue(is_on_topic("Best hiking boots for winter", "", KeywordsConfig()))


if __name__ == "__main__":
    unittest.main()
