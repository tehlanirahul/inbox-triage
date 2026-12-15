"""Transparent rule-based message classification for inbox-triage.

Every decision is explainable: each classified message carries the list of
rules that fired, so the digest can show *why* something landed where it did.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path
from typing import Any

CATEGORIES = ("needs-reply", "deadline-bill", "info-only")

# (pattern, reason) pairs, matched case-insensitively against subject + body.
REPLY_RULES: list[tuple[str, str]] = [
    (r"\?\s*$", "ends with a question"),
    (r"\b(please|kindly)\s+(reply|respond|confirm|advise|review|sign|approve)\b", "asks for a reply/action"),
    (r"\b(can|could|would) you\b", "direct request"),
    (r"\b(let me know|get back to me|your thoughts|waiting for your)\b", "awaiting your input"),
    (r"\b(interview|meeting|call)\b.*\b(schedule|book|confirm|invite)\b", "scheduling request"),
    (r"\b(action required|response needed|reply needed)\b", "explicitly needs a response"),
]

BILL_RULES: list[tuple[str, str]] = [
    (r"\b(invoice|bill|statement|balance due|amount due|payment due|minimum payment)\b", "billing language"),
    (r"\b(due date|deadline|expires?|expiry|renewal|overdue|past due)\b", "deadline language"),
    (r"[$€£₹]\s?\d", "mentions an amount"),
    (r"\b(pay|payment|autopay|direct debit)\b", "payment language"),
]

INFO_RULES: list[tuple[str, str]] = [
    (r"\b(newsletter|digest|weekly update|unsubscribe|promotion|sale|% off)\b", "bulk/marketing mail"),
    (r"\b(receipt|confirmation|confirmed|shipped|delivered|tracking)\b", "automated confirmation"),
    (r"\b(no[- ]reply|do not reply|automated message)\b", "no-reply sender notice"),
]

DATE_PATTERNS = [
    re.compile(r"\b(\d{4}-\d{2}-\d{2})\b"),
    re.compile(r"\b(\d{1,2})/(\d{1,2})/(\d{4})\b"),
    re.compile(
        r"\b(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s+(\d{1,2}),?\s+(\d{4})\b",
        re.IGNORECASE,
    ),
]
_MONTHS = {name: i for i, name in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], start=1)}


@dataclass
class Message:
    sender: str
    subject: str
    body: str
    date: date | None = None


@dataclass
class Classified:
    message: Message
    category: str
    reasons: list[str] = field(default_factory=list)
    due: date | None = None

    def urgency_key(self, today: date) -> tuple:
        """Sort key: dated deadlines first (soonest first), then newest mail."""
        if self.due is not None:
            return (0, (self.due - today).days)
        sent = self.message.date
        return (1, -(sent.toordinal() if sent else 0))


def parse_date(value: Any) -> date | None:
    """Parse an ISO date/datetime string; return None if unparseable."""
    if not value:
        return None
    text = str(value).strip()
    try:
        return datetime.fromisoformat(text.replace("Z", "+00:00")).date()
    except ValueError:
        return None


def extract_due_date(text: str) -> date | None:
    """Find the first explicit calendar date mentioned in *text*."""
    match = DATE_PATTERNS[0].search(text)
    if match:
        return parse_date(match.group(1))
    match = DATE_PATTERNS[1].search(text)
    if match:
        month, day, year = (int(g) for g in match.groups())
        try:
            return date(year, month, day)
        except ValueError:
            return None
    match = DATE_PATTERNS[2].search(text)
    if match:
        month = _MONTHS[match.group(1).lower()[:3]]
        try:
            return date(int(match.group(3)), month, int(match.group(2)))
        except ValueError:
            return None
    return None


def _match(rules: list[tuple[str, str]], text: str) -> list[str]:
    return [reason for pattern, reason in rules
            if re.search(pattern, text, re.IGNORECASE | re.MULTILINE)]


def classify(message: Message) -> Classified:
    """Classify one message. Billing/deadline signals win over reply
    signals (a bill that asks you to pay is still a bill); explicit
    no-reply/bulk signals demote to info-only unless a deadline is present."""
    text = f"{message.subject}\n{message.body}"
    due = extract_due_date(text)
    bill = _match(BILL_RULES, text)
    reply = _match(REPLY_RULES, text)
    info = _match(INFO_RULES, text)

    if bill and (due is not None or len(bill) >= 2):
        reasons = bill + ([f"date mentioned: {due.isoformat()}"] if due else [])
        return Classified(message, "deadline-bill", reasons, due)
    if reply and not info:
        return Classified(message, "needs-reply", reply, due)
    if bill:
        return Classified(message, "deadline-bill", bill, due)
    if reply:
        return Classified(message, "needs-reply", reply, due)
    return Classified(message, "info-only", info or ["no action signals found"], due)


def load_messages(path: Path) -> list[Message]:
    """Load a JSON list of {sender, subject, body, date} objects."""
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"{path}: invalid JSON ({exc})") from exc
    if not isinstance(raw, list):
        raise ValueError(f"{path}: expected a JSON list of messages")
    messages = []
    for index, item in enumerate(raw, start=1):
        if not isinstance(item, dict):
            raise ValueError(f"{path}: entry {index} is not an object")
        messages.append(Message(
            sender=str(item.get("sender", "(unknown sender)")),
            subject=str(item.get("subject", "(no subject)")),
            body=str(item.get("body", "")),
            date=parse_date(item.get("date")),
        ))
    return messages


def render_digest(classified: list[Classified], today: date) -> str:
    """Render the Markdown digest, most urgent first within each section."""
    titles = {
        "needs-reply": "Needs reply",
        "deadline-bill": "Deadlines & bills",
        "info-only": "Info only",
    }
    lines = [f"# Inbox digest — {today.isoformat()}", ""]
    counts = {c: sum(1 for item in classified if item.category == c) for c in CATEGORIES}
    lines.append(
        f"{len(classified)} message(s): {counts['needs-reply']} need a reply, "
        f"{counts['deadline-bill']} deadline/bill, {counts['info-only']} info only."
    )
    for category in CATEGORIES:
        items = sorted(
            (i for i in classified if i.category == category),
            key=lambda i: i.urgency_key(today),
        )
        lines += ["", f"## {titles[category]} ({len(items)})", ""]
        if not items:
            lines.append("_Nothing here._")
        for item in items:
            msg = item.message
            when = msg.date.isoformat() if msg.date else "undated"
            due = f" — due {item.due.isoformat()}" if item.due else ""
            lines.append(f"- **{msg.subject}** — {msg.sender} ({when}){due}")
            lines.append(f"  - why: {'; '.join(item.reasons)}")
    lines.append("")
    return "\n".join(lines)
