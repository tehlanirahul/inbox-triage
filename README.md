# inbox-triage

Classify a batch of messages into **needs reply**, **deadlines & bills**, and
**info only**, and print a Markdown digest sorted by urgency. The rules are
transparent keyword/date heuristics — every item in the digest says *why* it
was classified that way. No dependencies, Python standard library only.

## Why

Most inbox time is not reading mail; it is deciding what deserves attention.
The usual answer is an opaque filter you cannot inspect. inbox-triage takes
the opposite approach: a small set of readable rules (a question mark, "please
confirm", "amount due", an explicit date, "unsubscribe", ...) that you can
read, argue with, and tune. It works on an exported JSON file, so it never
needs access to your mailbox or your credentials.

## Install

```bash
git clone https://github.com/tehlanirahul/inbox-triage.git
cd inbox-triage
pip install .
```

Or run it without installing, from the repo root:

```bash
PYTHONPATH=src python -m inbox_triage --help
```

Requires Python 3.10 or newer.

## Usage

Input is a JSON list of messages with `sender`, `subject`, `body`, and
`date` (ISO format) — see [examples/messages.json](examples/messages.json).

```bash
inbox-triage examples/messages.json --today 2026-01-12
```

```markdown
# Inbox digest — 2026-01-12

6 message(s): 2 need a reply, 2 deadline/bill, 2 info only.

## Needs reply (2)

- **Interview scheduling** — marcus.webb@example.com (2026-01-13)
  - why: ends with a question; direct request
- **Q3 report review** — sarah.lee@example.com (2026-01-12)
  - why: ends with a question; direct request; awaiting your input

## Deadlines & bills (2)

- **Your electricity bill is ready** — billing@utility.example (2026-01-11) — due 2026-01-20
  - why: billing language; deadline language; mentions an amount; payment language; date mentioned: 2026-01-20
- **Lease renewal deadline** — landlord@example.com (2026-01-09) — due 2026-01-31
  - why: deadline language; date mentioned: 2026-01-31

## Info only (2)

- **This week in cloud: your weekly update** — newsletter@techdigest.example (2026-01-12)
  - why: bulk/marketing mail
- **Your order has shipped** — no-reply@shop.example (2026-01-10)
  - why: automated confirmation; no-reply sender notice
```

Add `-o digest.md` to write the digest to a file. `--today` overrides the
system date, which makes output reproducible in tests and scripts.

## How classification works

Rules are evaluated in a deliberate order:

1. **Deadlines & bills** — billing/deadline language plus an explicit date
   (ISO `2026-01-20`, `01/20/2026`, or `January 20, 2026`), or two or more
   billing signals. A bill that asks you to pay is still a bill, so this
   wins over reply signals.
2. **Needs reply** — questions, direct requests ("could you..."), and
   "let me know" phrasing, unless the message also looks like bulk mail.
3. **Info only** — newsletters, promotions, shipping/confirmation notices,
   and anything with no action signals.

Within a section, dated items sort by due date (soonest first); the rest
sort newest first. The rule lists live at the top of
[src/inbox_triage/core.py](src/inbox_triage/core.py) and are meant to be
edited to match your mail.

## Features

- Explainable: every classification lists the rules that fired
- Extracts explicit due dates in three common formats
- Markdown digest that renders anywhere (notes apps, wikis, chat)
- Reads a plain JSON export — no mailbox access, no credentials
- Zero dependencies; Python 3.10+

## Development

```bash
python -m unittest discover -s tests -v
```

## License

MIT — see [LICENSE](LICENSE).
