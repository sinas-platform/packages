"""Tests for the gmail package's gmail/build_raw_message function.

The function's code is read from packages/gmail/package.yaml and run here
the way Sinas runs it (handler(input_data, context)), so what is tested is
what ships. Each test decodes the base64url message it returns and checks
what a mail client would see.

    python -m unittest discover -s scripts -p "test_*.py"
"""
import base64
import email
import unittest
from email import policy
from pathlib import Path

import yaml

PACKAGE = Path(__file__).resolve().parents[1] / "packages" / "gmail" / "package.yaml"


def load_package() -> dict:
    return yaml.safe_load(PACKAGE.read_text())


def load_handler():
    spec = load_package()["spec"]
    (function,) = [f for f in spec["functions"] if f["name"] == "build_raw_message"]
    scope: dict = {}
    exec(compile(function["code"], "gmail/build_raw_message", "exec"), scope)
    return scope["handler"]


HANDLER = load_handler()


def build(**fields) -> dict:
    return HANDLER(fields, {})


def decode(result: dict) -> email.message.EmailMessage:
    raw = result["raw"]
    if "=" in raw.rstrip("="):
        raise AssertionError("padding inside the base64url string")
    if set(raw) - set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_="):
        raise AssertionError("not base64url")
    return email.message_from_bytes(base64.urlsafe_b64decode(raw), policy=policy.default)


def text(msg: email.message.EmailMessage) -> str:
    """The body as a client shows it: lines end in CRLF on the wire."""
    return msg.get_content().replace("\r\n", "\n")


class BuildRawMessageTest(unittest.TestCase):
    def test_plain_message(self):
        result = build(to=["sam@example.com"], subject="Q3 planning", body="Hi Sam,\n\nSee you Monday.\n")
        self.assertEqual(set(result), {"raw"})
        msg = decode(result)
        self.assertEqual(msg["To"], "sam@example.com")
        self.assertEqual(msg["Subject"], "Q3 planning")
        self.assertEqual(msg.get_content_type(), "text/plain")
        self.assertEqual(msg.get_content_charset(), "utf-8")
        self.assertEqual(text(msg), "Hi Sam,\n\nSee you Monday.\n")
        for header in ("Cc", "Bcc", "In-Reply-To", "References", "From"):
            self.assertIsNone(msg[header], header)

    def test_utf8_subject_is_rfc2047_encoded(self):
        subject = "Überweisung für März — 5 €"
        result = build(to=["ana@example.com"], subject=subject, body="x")
        raw_bytes = base64.urlsafe_b64decode(result["raw"])
        header_block = raw_bytes.split(b"\r\n\r\n", 1)[0]
        header_block.decode("ascii")  # every header is 7-bit on the wire
        self.assertIn(b"=?utf-8?", header_block.lower())
        self.assertEqual(decode(result)["Subject"], subject)

    def test_long_subject_folds_and_round_trips(self):
        subject = "Réunion " + "très importante " * 12
        self.assertEqual(decode(build(to=["a@example.com"], subject=subject, body="x"))["Subject"], subject.strip())

    def test_utf8_body_round_trips(self):
        body = "Grüße aus Köln — ça va? 日本語\n" + ("long line " * 30) + "\n"
        result = build(to=["a@example.com"], subject="s", body=body)
        base64.urlsafe_b64decode(result["raw"]).decode("ascii")  # 7-bit on the wire
        msg = decode(result)
        self.assertIn(msg["Content-Transfer-Encoding"], ("quoted-printable", "base64"))
        self.assertEqual(text(msg), body)

    def test_recipients_with_display_names(self):
        msg = decode(build(
            to=["Ana Lima <ana@example.com>", "sam@example.com"],
            cc=["Jörg Müller <jorg@example.de>"],
            bcc=["audit@example.com"],
            subject="s",
            body="x",
        ))
        self.assertEqual(
            [(a.display_name, a.addr_spec) for a in msg["To"].addresses],
            [("Ana Lima", "ana@example.com"), ("", "sam@example.com")],
        )
        self.assertEqual([(a.display_name, a.addr_spec) for a in msg["Cc"].addresses], [("Jörg Müller", "jorg@example.de")])
        self.assertEqual([a.addr_spec for a in msg["Bcc"].addresses], ["audit@example.com"])

    def test_empty_optional_fields_are_left_out(self):
        result = build(to=["a@example.com"], cc=[], bcc=[""], subject="s", body="x", threadId="", inReplyTo="", references="")
        self.assertEqual(set(result), {"raw"})
        msg = decode(result)
        for header in ("Cc", "Bcc", "In-Reply-To", "References"):
            self.assertIsNone(msg[header], header)

    def test_reply_sets_thread_and_headers(self):
        result = build(
            to=["sam@example.com"],
            subject="Re: Q3 planning",
            body="Thanks!",
            threadId="18c2f0a1b2c3d4e5",
            inReplyTo="<CAB2@mail.example.com>",
            references="<CAA1@mail.example.com>",
        )
        self.assertEqual(result["threadId"], "18c2f0a1b2c3d4e5")
        msg = decode(result)
        self.assertEqual(msg["In-Reply-To"], "<CAB2@mail.example.com>")
        self.assertEqual(msg["References"], "<CAA1@mail.example.com> <CAB2@mail.example.com>")

    def test_reply_without_references_and_bare_message_id(self):
        msg = decode(build(to=["a@example.com"], subject="Re: s", body="x", inReplyTo="CAB2@mail.example.com"))
        self.assertEqual(msg["In-Reply-To"], "<CAB2@mail.example.com>")
        self.assertEqual(msg["References"], "<CAB2@mail.example.com>")

    def test_references_already_holding_the_answered_id(self):
        msg = decode(build(
            to=["a@example.com"], subject="Re: s", body="x",
            inReplyTo="<b@x>", references="<a@x> <b@x>",
        ))
        self.assertEqual(msg["References"], "<a@x> <b@x>")

    def test_header_injection_is_refused(self):
        for fields in (
            {"subject": "Hello\r\nBcc: evil@example.com"},
            {"subject": "Hello\nX-Evil: 1"},
            {"to": ["a@example.com\r\nBcc: evil@example.com"]},
            {"inReplyTo": "<a@x>\nBcc: evil@example.com"},
        ):
            with self.subTest(fields=fields):
                args = {"to": ["a@example.com"], "subject": "s", "body": "x", **fields}
                with self.assertRaises(ValueError):
                    HANDLER(args, {})

    def test_bad_addresses_are_refused(self):
        for to in ([], [""], ["not-an-address"], ["Lima, Ana <ana@example.com>"]):
            with self.subTest(to=to):
                with self.assertRaises(ValueError):
                    build(to=to, subject="s", body="x")

    def test_long_message_ids_stay_literal(self):
        answered = "<CAKx" + "a" * 90 + "@mail.gmail.com>"
        earlier = [f"<ref{i}-" + "b" * 40 + "@mail.example.com>" for i in range(4)]
        result = build(
            to=["a@example.com"], subject="Re: s", body="x",
            inReplyTo=answered, references=" ".join(earlier),
        )
        raw_bytes = base64.urlsafe_b64decode(result["raw"])
        header_block = raw_bytes.split(b"\r\n\r\n", 1)[0].decode("ascii")
        self.assertNotIn("=?", header_block)
        self.assertIn(f"In-Reply-To: {answered}\r\n", header_block)
        self.assertTrue(all(len(line) <= 998 for line in header_block.split("\r\n")))
        msg = decode(result)
        self.assertEqual(msg["In-Reply-To"], answered)
        self.assertEqual(msg["References"].split(), earlier + [answered])

    def test_bad_message_ids_are_refused(self):
        for value in ("<café@example.com>", "<" + "a" * 950 + "@x>"):
            with self.subTest(value=value[:20]):
                with self.assertRaises(ValueError):
                    build(to=["a@example.com"], subject="s", body="x", inReplyTo=value)

    def test_two_in_reply_to_ids_are_refused(self):
        with self.assertRaises(ValueError):
            build(to=["a@example.com"], subject="s", body="x", inReplyTo="<a@x> <b@x>")


class PackageWiringTest(unittest.TestCase):
    """The tools take the function's fields, and the assistant uses them."""

    def setUp(self):
        self.spec = load_package()["spec"]
        self.pipelines = {p["name"]: p for p in self.spec["pipelines"]}
        (self.function,) = [f for f in self.spec["functions"] if f["name"] == "build_raw_message"]

    def test_tools_take_readable_fields(self):
        for name, operation in (("compose-draft", "create-draft"), ("send-email", "send-message")):
            with self.subTest(pipeline=name):
                pipeline = self.pipelines[name]
                self.assertTrue(pipeline["asTool"])
                self.assertEqual(pipeline["inputSchema"], self.function["inputSchema"])
                self.assertEqual(set(pipeline["inputSchema"]["required"]), {"to", "subject", "body"})
                self.assertNotIn("raw", pipeline["inputSchema"]["properties"])
                steps = pipeline["steps"]
                self.assertEqual(steps[0]["function"], "gmail/build_raw_message")
                self.assertEqual((steps[1]["connector"], steps[1]["operation"]), ("gmail/gmail-api", operation))

    def test_every_field_is_read_by_the_function(self):
        for field in self.function["inputSchema"]["properties"]:
            self.assertIn(f'"{field}"', self.function["code"], field)

    def test_assistant_drafts_but_cannot_send(self):
        (agent,) = [a for a in self.spec["agents"] if a["name"] == "assistant"]
        self.assertEqual(agent["enabledPipelines"], ["gmail/compose-draft"])
        (gmail,) = [c for c in agent["enabledConnectors"] if c["connector"] == "gmail/gmail-api"]
        self.assertFalse({"create-draft", "send-message"} & set(gmail["operations"]))


if __name__ == "__main__":
    unittest.main()
