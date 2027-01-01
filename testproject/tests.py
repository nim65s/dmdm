"""Main test code."""

# from email.iterators import _structure

from django.core import mail
from django.test import TestCase

from dmdm.mail import send_mail


class TestDMDM(TestCase):
    """Main test class."""

    def test_send_mail(self):
        """Test to send a mail."""
        subject = "subject"
        from_email = "sender@example.org"
        recipient_list = ["someone@example.com"]

        self.assertEqual(len(mail.outbox), 0)

        message = "## This is a mail\n\nwith *some* markup"
        send_mail(subject, message, from_email, recipient_list)

        self.assertEqual(len(mail.outbox), 1)
        parts = mail.outbox[0].message().get_payload()
        self.assertEqual(len(parts), 2)
        self.assertEqual(parts[0].get_content_type(), "text/plain")
        self.assertEqual(parts[1].get_content_type(), "text/html")
        self.assertIn(b"some", parts[0].get_payload(decode=True))
        self.assertIn(b"some", parts[1].get_payload(decode=True))
        self.assertIn(b"*some*", parts[0].get_payload(decode=True))
        self.assertNotIn(b"*some*", parts[1].get_payload(decode=True))
        self.assertIn("<h2>", mail.outbox[0].alternatives[0][0])
        self.assertNotIn("<h1>", mail.outbox[0].alternatives[0][0])

        send_mail(
            subject,
            "test_email_template.md",
            from_email,
            recipient_list,
            {"template_variable": "value"},
        )

        self.assertEqual(len(mail.outbox), 2)
        self.assertIn("*some*", mail.outbox[0].body)
        self.assertIn("<h1>", mail.outbox[1].alternatives[0][0])
        self.assertNotIn("<h2>", mail.outbox[1].alternatives[0][0])
        self.assertIn("value", mail.outbox[1].alternatives[0][0])

    def test_default_sender(self):
        """Resolve the default at send time, without overriding explicit senders."""
        recipients = ["recipient@example.org"]
        with self.settings(DEFAULT_FROM_EMAIL="default@example.org"):
            send_mail("subject", "body", None, recipients)
            send_mail("subject", "body", "custom@example.org", recipients)
        with self.settings(DEFAULT_FROM_EMAIL="changed@example.org"):
            send_mail("subject", "body", None, recipients)

        self.assertEqual(
            [message.from_email for message in mail.outbox],
            ["default@example.org", "custom@example.org", "changed@example.org"],
        )

    def test_required_arguments(self):
        """As in Django, both sender and recipient arguments are required."""
        with self.assertRaisesRegex(TypeError, "from_email"):
            send_mail("subject", "body", recipient_list=["recipient@example.org"])
        with self.assertRaisesRegex(TypeError, "recipient_list"):
            send_mail("subject", "body", None)

    def test_inline_images(self):
        subject = "subject"
        from_email = "sender@example.org"
        recipient_list = ["someone@example.com"]
        message = "hello\n![cat](testproject/cat.png)"

        send_mail(subject, message, from_email, recipient_list)

        msg = mail.outbox[0].message()

        # expected `_structure(msg)`:
        # multipart/alternative
        #     text/plain
        #     multipart/related
        #         text/html
        #         image/png

        self.assertEqual(len([p for p in msg.walk()]), 5)
