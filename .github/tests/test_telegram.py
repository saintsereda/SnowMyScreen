import io
import os
import sys
import unittest
import urllib.error

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import telegram as t  # noqa: E402

MARKUP = {"inline_keyboard": [[{"text": "x", "callback_data": "y"}]]}


class Telegram(unittest.TestCase):
    def test_reply_markup_is_sent_with_the_html_message(self):
        calls = []
        t.send_telegram("<b>x</b>", "tok", "1", call=lambda p, tok: calls.append(p) or {"ok": True}, reply_markup=MARKUP)
        self.assertEqual(calls[0]["reply_markup"], MARKUP)

    def test_plain_text_retry_keeps_reply_markup(self):
        calls = []

        def call(payload, token):
            calls.append(payload)
            if payload.get("parse_mode") == "HTML":
                raise urllib.error.HTTPError("u", 400, "bad", {}, io.BytesIO(b""))
            return {"ok": True}

        t.send_telegram("<b>x</b>", "tok", "1", call=call, reply_markup=MARKUP)
        self.assertEqual(calls[1]["reply_markup"], MARKUP)
        self.assertNotIn("parse_mode", calls[1])

    def test_no_reply_markup_key_when_not_given(self):
        calls = []
        t.send_telegram("x", "tok", "1", call=lambda p, tok: calls.append(p) or {"ok": True})
        self.assertNotIn("reply_markup", calls[0])


if __name__ == "__main__":
    unittest.main()
