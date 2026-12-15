import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from inbox_triage.cli import main
from inbox_triage.core import Message, classify, extract_due_date, load_messages, render_digest


def msg(subject, body, sender="someone@example.com", when="2026-01-12"):
    from inbox_triage.core import parse_date
    return Message(sender, subject, body, parse_date(when))


class TestClassify(unittest.TestCase):
    def test_question_needs_reply(self):
        result = classify(msg("Report", "Could you review this and let me know?"))
        self.assertEqual(result.category, "needs-reply")
        self.assertTrue(result.reasons)

    def test_bill_with_due_date(self):
        result = classify(msg("Bill ready", "Amount due: $86.40. Due date: 2026-01-20."))
        self.assertEqual(result.category, "deadline-bill")
        self.assertEqual(result.due, date(2026, 1, 20))

    def test_newsletter_is_info_only(self):
        result = classify(msg("Weekly update", "Our newsletter. Unsubscribe anytime."))
        self.assertEqual(result.category, "info-only")

    def test_no_reply_confirmation_is_info_only(self):
        result = classify(msg("Shipped", "Automated message: tracking number 123."))
        self.assertEqual(result.category, "info-only")

    def test_plain_message_defaults_to_info(self):
        result = classify(msg("FYI", "The office is closed on Monday."))
        self.assertEqual(result.category, "info-only")

    def test_extract_due_date_formats(self):
        self.assertEqual(extract_due_date("by January 31, 2026 please"), date(2026, 1, 31))
        self.assertEqual(extract_due_date("due 01/31/2026"), date(2026, 1, 31))
        self.assertIsNone(extract_due_date("no date here"))


class TestDigestAndCli(unittest.TestCase):
    def test_digest_groups_and_sorts_by_due_date(self):
        items = [
            classify(msg("Later bill", "Amount due $10, due date 2026-02-01.")),
            classify(msg("Sooner bill", "Amount due $10, due date 2026-01-15.")),
            classify(msg("Question", "Can you confirm?")),
        ]
        digest = render_digest(items, date(2026, 1, 12))
        self.assertLess(digest.index("Sooner bill"), digest.index("Later bill"))
        self.assertIn("## Needs reply (1)", digest)
        self.assertIn("why:", digest)

    def test_load_and_cli_end_to_end(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "m.json"
            src.write_text('[{"sender": "a@example.com", "subject": "Hi",'
                           ' "body": "Can you reply?", "date": "2026-01-12"}]')
            self.assertEqual(len(load_messages(src)), 1)
            out = Path(tmp) / "digest.md"
            self.assertEqual(main([str(src), "-o", str(out), "--today", "2026-01-12"]), 0)
            self.assertIn("Needs reply (1)", out.read_text())

    def test_cli_missing_input(self):
        self.assertEqual(main(["/nonexistent/messages.json"]), 2)


if __name__ == "__main__":
    unittest.main()
