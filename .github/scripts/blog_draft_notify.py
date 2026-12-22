#!/usr/bin/env python3
"""Telegram message about a new blog draft PR (label blog-draft).

  blog_draft_notify.py --title T --url U --body-file F [--dry-run]

Reads the fixed `## <section>` headings the writer routine puts in the PR body
(see docs/blog/rules.md in the Wonderfall workspace) and sends them to TELEGRAM_CHAT_ID. A missing section
is left out of the message rather than failing it.
"""
import argparse
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import telegram  # noqa: E402

NOTHING = {"", "нічого", "-", "none", "nothing"}


def sections(body):
    """Text under each `## name` heading, up to the next one, stripped."""
    out, name, lines = {}, None, []
    for line in (body or "").splitlines():
        match = re.match(r"^##\s+(.+?)\s*$", line)
        if match:
            if name is not None:
                out[name] = "\n".join(lines).strip()
            name, lines = match.group(1), []
        elif name is not None:
            lines.append(line)
    if name is not None:
        out[name] = "\n".join(lines).strip()
    return out


# The Telegram notice is a heads-up with the merge button; the full PR body stays on GitHub.
# Andrew asked for a short one on 2026-12-21: title, one sentence, one meta line, then the notes to check.
DESC_CHARS = 160
META_CHARS = 40
# Notes from «Не підтверджено» are listed, not counted: a bare number says nothing (Andrew, 2026-12-22).
NOTE_CHARS = 120
NOTES_SHOWN = 3


def brief(text, limit):
    """One line of at most `limit` characters, cut at a word boundary with an ellipsis."""
    text = " ".join(re.sub(r"\*\*|__|`", "", text).split())
    if len(text) <= limit:
        return text
    return text[: limit - 1].rsplit(" ", 1)[0].rstrip(" ,;:—–-") + "…"


def first_sentence(text):
    paragraph = re.split(r"\n\s*\n", text.strip(), maxsplit=1)[0]
    return re.split(r"(?<=[.!?])\s", " ".join(paragraph.split()), maxsplit=1)[0]


def note_items(text):
    """Top-level bullets of a section, each on one line; plain text is one item, «нічого» is none."""
    items, bullets = [], False
    for line in text.splitlines():
        match = re.match(r"[-*]\s+(.*)", line)
        if match:
            if not bullets:  # an intro line above the list is not an item
                items, bullets = [], True
            items.append(match.group(1))
        elif items:
            items[-1] += " " + re.sub(r"^[-*]\s+", "", line.strip())
        else:
            items.append(line.strip())
    items = [re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", " ".join(item.split())) for item in items]
    return [item for item in items if item.lower().rstrip(".") not in NOTHING]


def build_message(title, url, body):
    s = sections(body)
    esc = telegram.esc
    seasonal = s.get("Сезон", "").strip().lower() not in NOTHING | {"вічнозелена", "evergreen"}
    head = "❄️ " if seasonal else "📝 "
    lines = [head + "<b>Нова чернетка: %s</b>" % esc(s.get("Назва") or title)]
    if s.get("Опис"):
        lines += ["", esc(brief(first_sentence(s["Опис"]), DESC_CHARS))]
    meta = [brief(s[key].strip().splitlines()[0], META_CHARS) for key in ("Тип", "SEO-запит", "Сезон")
            if s.get(key, "").strip() and (key != "Сезон" or seasonal)]
    if meta:
        lines += ["", esc(" · ".join(meta))]
    notes = note_items(s.get("Не підтверджено", ""))
    if notes:
        lines += ["", "⚠️ <b>Зверни увагу перед мерджем:</b>"]
        lines += ["• " + esc(brief(note, NOTE_CHARS)) for note in notes[:NOTES_SHOWN]]
        if len(notes) > NOTES_SHOWN:
            lines.append("…і ще %d в PR" % (len(notes) - NOTES_SHOWN))
    if buttons(url) is None:
        lines += ["", esc(url)]
    return "\n".join(lines)


def buttons(url):
    """Merge and open buttons for this repo's draft PR, or None for any other url.

    The merge button is handled by the Midweek Ops bot (src/worker/modules/telegram/callbacks/pr.ts),
    which knows this repo as `wonderfall`; keep the data format in step with it.
    """
    match = re.fullmatch(r"https://github\.com/saintsereda/(?:wonderfall-site|SnowMyScreen)/pull/(\d+)", url or "")
    if not match:
        return None
    return {"inline_keyboard": [[
        {"text": "✅ Змерджити", "callback_data": "pr:merge:wonderfall:%s" % match.group(1)},
        {"text": "Відкрити PR", "url": url},
    ]]}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--title", required=True)
    p.add_argument("--url", required=True)
    p.add_argument("--body-file", required=True)
    p.add_argument("--dry-run", action="store_true")
    a = p.parse_args()
    with open(a.body_file, encoding="utf-8") as f:
        message = build_message(a.title, a.url, f.read())
    token, chat = os.environ.get("TELEGRAM_TOKEN"), os.environ.get("TELEGRAM_CHAT_ID")
    if a.dry_run or not (token and chat):
        print(message)
        if not a.dry_run:
            print("TELEGRAM_TOKEN or TELEGRAM_CHAT_ID missing: printed instead of sent", file=sys.stderr)
        return
    telegram.send_telegram(message, token, chat, reply_markup=buttons(a.url))


if __name__ == "__main__":
    main()
