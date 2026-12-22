import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import blog_draft_notify as n  # noqa: E402

BODY = """Intro line that is not a section.

## Назва
Christmas apps for Mac in 2026

## Опис
An honest roundup of festive desktop apps for December.

## Тип
Порівняння

## Сезон
Різдво, опублікувати до 2026-12-05

## SEO-запит
christmas apps for mac

## GEO-запити
- What are the best Christmas apps for Mac?
- How do I put Christmas lights on my Mac screen?

## Цінність
Seasonal peak in December, no fresh 2026 roundup ranks yet.

## Медіа
garland-showcase.mp4 as cover; record snow over a browser window

## Не підтверджено
нічого

## Джерела
- https://apps.apple.com/
"""


class Sections(unittest.TestCase):
    def test_buttons_for_a_pr_url(self):
        url = "https://github.com/saintsereda/wonderfall-site/pull/120"
        self.assertEqual(n.buttons(url), {"inline_keyboard": [[
            {"text": "✅ Змерджити", "callback_data": "pr:merge:wonderfall:120"},
            {"text": "Відкрити PR", "url": url},
        ]]})

    def test_no_buttons_for_other_repos_or_without_a_pr_number(self):
        self.assertIsNone(n.buttons("https://github.com/saintsereda/wonderfall-site"))
        self.assertIsNone(n.buttons("https://github.com/saintsereda/expensa-site/pull/120"))

    def test_text_under_each_heading(self):
        s = n.sections(BODY)
        self.assertEqual(s["SEO-запит"], "christmas apps for mac")
        self.assertTrue(s["GEO-запити"].startswith("- What are"))
        self.assertNotIn("Intro", " ".join(s.values()))


PR_URL = "https://github.com/saintsereda/wonderfall-site/pull/7"


class Message(unittest.TestCase):
    def setUp(self):
        self.msg = n.build_message("PR title", PR_URL, BODY)

    def test_short_layout(self):
        self.assertEqual(self.msg, "\n".join([
            "❄️ <b>Нова чернетка: Christmas apps for Mac in 2026</b>",
            "",
            "An honest roundup of festive desktop apps for December.",
            "",
            "Порівняння · christmas apps for mac · Різдво, опублікувати до 2026-12-05",
        ]))

    def test_details_stay_in_the_pr(self):
        for text in ("best Christmas apps", "Seasonal peak", "record snow", "GEO", "Цінність", "Медіа", PR_URL):
            self.assertNotIn(text, self.msg)

    def test_link_is_kept_when_there_are_no_buttons(self):
        self.assertIn("https://example.com/pr", n.build_message("t", "https://example.com/pr", BODY))

    def test_description_is_one_short_sentence(self):
        body = BODY.replace("An honest roundup of festive desktop apps for December.",
                            "First sentence. " + "word " * 80 + "\n\nSecond paragraph.")
        msg = n.build_message("t", PR_URL, body)
        self.assertIn("\nFirst sentence.\n", msg)
        self.assertNotIn("Second paragraph", msg)
        long = BODY.replace("An honest roundup of festive desktop apps for December.", "word " * 80)
        line = n.build_message("t", PR_URL, long).split("\n")[2]
        self.assertLessEqual(len(line), 160)
        self.assertTrue(line.endswith("…"))

    def test_seasonal_draft_is_marked(self):
        self.assertTrue(self.msg.startswith("❄️"))

    def test_evergreen_is_not_marked(self):
        body = BODY.replace("Різдво, опублікувати до 2026-12-05", "вічнозелена")
        self.assertTrue(n.build_message("t", PR_URL, body).startswith("📝"))

    def test_nothing_unconfirmed_is_left_out(self):
        self.assertNotIn("⚠️", self.msg)

    def notes(self, text):
        """Lines of the notes block for a given «Не підтверджено» section."""
        msg = n.build_message("t", PR_URL, BODY.replace("## Не підтверджено\nнічого", "## Не підтверджено\n" + text))
        head = "\n\n⚠️ <b>Зверни увагу перед мерджем:</b>\n"
        return msg.split(head)[1].split("\n") if head in msg else []

    def test_notes_are_listed(self):
        # 2026-12-22: «Не підтверджено: 2 пункти» did not say what the two were.
        self.assertEqual(self.notes("- competitor price\n- **b** & [c](https://example.com)"), ["• competitor price", "• b &amp; c"])
        self.assertEqual(self.notes("one paragraph\nwithout bullets"), ["• one paragraph without bullets"])
        self.assertEqual(self.notes("Old claims:\n- a\n  wrapped\n  - nested\n- b"), ["• a wrapped nested", "• b"])

    def test_only_three_notes_are_shown(self):
        self.assertEqual(self.notes("- a\n- b\n- c"), ["• a", "• b", "• c"])
        self.assertEqual(self.notes("- a\n- b\n- c\n- d\n- e"), ["• a", "• b", "• c", "…і ще 2 в PR"])

    def test_long_note_is_cut(self):
        note = self.notes("- " + "word " * 80)[0]
        self.assertLessEqual(len(note), 122)
        self.assertTrue(note.endswith("…"))

    def test_nothing_as_a_bullet_or_with_a_period_is_left_out(self):
        for text in ("- нічого", "Нічого."):
            self.assertEqual(self.notes(text), [])

    def test_html_is_escaped(self):
        body = BODY.replace("Christmas apps for Mac in 2026", "A <b> & B")
        self.assertIn("A &lt;b&gt; &amp; B", n.build_message("t", PR_URL, body))

    def test_missing_sections_are_skipped(self):
        msg = n.build_message("Fallback title", PR_URL, "## SEO-запит\nrain on desktop\n")
        self.assertEqual(msg, "📝 <b>Нова чернетка: Fallback title</b>\n\nrain on desktop")


if __name__ == "__main__":
    unittest.main()
