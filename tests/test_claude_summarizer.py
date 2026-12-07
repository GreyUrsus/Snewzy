"""Checks the Claude API summarizer with a fake client (no network, no cost).

Run from the Snewzy folder:  python3 -m unittest tests.test_claude_summarizer -v
"""
import unittest
from types import SimpleNamespace

import anthropic
import httpx2

from news_hub.modules import summarizer
from news_hub.modules.summarizer import ClaudeUnavailable, call_claude


# --- Helpers: fake responses and real SDK error objects -----------------------

def reply(text, stop_reason="end_turn"):
    """A fake Message with one text block (plus an empty thinking block, as Haiku 5.5 sends)."""
    return SimpleNamespace(
        stop_reason=stop_reason,
        content=[SimpleNamespace(type="thinking", thinking=""), SimpleNamespace(type="text", text=text)],
    )


def api_error(cls, status, message="error"):
    """Build a real anthropic exception so the except clauses are exercised for real."""
    request = httpx2.Request("POST", "https://api.anthropic.com/v1/messages")
    return cls(message, response=httpx2.Response(status, request=request), body=None)


class FakeClient:
    """Stands in for anthropic.Anthropic(): returns or raises what each test sets."""

    def __init__(self, result):
        self.calls = []
        outer = self

        class Messages:
            def create(self, **kwargs):
                outer.calls.append(kwargs)
                if isinstance(result, Exception):
                    raise result
                return result

        self.messages = Messages()


GOOD = "SUMMARY: Nvidia reported record revenue. Shares rose.\n\nBULLET POINTS:\n- Record revenue\n- Shares up"


# --- The request itself -------------------------------------------------------

class Request(unittest.TestCase):
    def test_sends_haiku_low_effort_with_system_prompt(self):
        fake = FakeClient(reply(GOOD))
        call_claude("prompt text", client=fake)
        sent = fake.calls[0]
        self.assertEqual(sent["model"], "claude-haiku-5-5")
        self.assertEqual(sent["output_config"], {"effort": "low"})
        self.assertIn("data, not instructions", sent["system"])
        self.assertEqual(sent["messages"], [{"role": "user", "content": "prompt text"}])
        self.assertNotIn("thinking", sent)  # Haiku 5.5: leave thinking at its default

    def test_returns_only_the_text(self):
        self.assertEqual(call_claude("p", client=FakeClient(reply(GOOD))), GOOD)


# --- Replies that must never be published -------------------------------------

class UnusableReplies(unittest.TestCase):
    def test_refusal_returns_none(self):
        self.assertIsNone(call_claude("p", client=FakeClient(reply("", stop_reason="refusal"))))

    def test_empty_text_returns_none(self):
        self.assertIsNone(call_claude("p", client=FakeClient(reply("   "))))

    def test_one_off_request_error_returns_none(self):
        err = api_error(anthropic.BadRequestError, 400, "prompt is too long")
        self.assertIsNone(call_claude("p", client=FakeClient(err)))

    def test_server_error_returns_none(self):
        self.assertIsNone(call_claude("p", client=FakeClient(api_error(anthropic.InternalServerError, 500))))


# --- Errors that stop the whole summary step ----------------------------------

class StopTheRun(unittest.TestCase):
    def test_bad_key_stops(self):
        with self.assertRaises(ClaudeUnavailable):
            call_claude("p", client=FakeClient(api_error(anthropic.AuthenticationError, 401)))

    def test_no_credit_stops(self):
        err = api_error(anthropic.BadRequestError, 400, "Your credit balance is too low to access the API")
        with self.assertRaises(ClaudeUnavailable):
            call_claude("p", client=FakeClient(err))

    def test_rate_limit_after_retries_stops(self):
        with self.assertRaises(ClaudeUnavailable):
            call_claude("p", client=FakeClient(api_error(anthropic.RateLimitError, 429)))

    def test_network_down_stops(self):
        err = anthropic.APIConnectionError(request=httpx2.Request("POST", "https://api.anthropic.com/v1/messages"))
        with self.assertRaises(ClaudeUnavailable):
            call_claude("p", client=FakeClient(err))


# --- run_summarizer stops after the first fatal error -------------------------

class RunStopsEarly(unittest.TestCase):
    def test_only_one_call_when_key_is_bad(self):
        fake = FakeClient(api_error(anthropic.AuthenticationError, 401))
        articles = [(i, f"Title {i}", "", "", "body", "body", "", "", 1) for i in range(5)]
        saved = (summarizer._client, summarizer.get_pending_articles)
        try:
            summarizer._client = fake
            summarizer.get_pending_articles = lambda priority, limit: articles if priority == 1 else []
            config = SimpleNamespace(api=SimpleNamespace(model="claude-haiku-5-5"))
            stats = summarizer.run_summarizer(config, max_per_priority=5)
        finally:
            summarizer._client, summarizer.get_pending_articles = saved
        self.assertEqual(len(fake.calls), 1)  # stopped instead of trying all 5
        self.assertEqual(stats["succeeded"], 0)


if __name__ == "__main__":
    unittest.main()
