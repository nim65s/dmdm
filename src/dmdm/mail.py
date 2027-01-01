"""Main source file."""

from collections.abc import ItemsView
from email.mime.image import MIMEImage
from typing import Any

from django.core.mail import EmailMultiAlternatives, get_connection
from django.core.mail.backends.base import BaseEmailBackend
from django.core.mail.message import SafeMIMEMultipart
from django.http import HttpRequest
from django.template.loader import get_template
from nmdmail.api import EmailContent


class DMDM(EmailMultiAlternatives):
    def __init__(
        self,
        *args,
        inline_images: ItemsView[str, bytes] | list[tuple[str, bytes]] | None = None,
        **kwargs,
    ):
        super().__init__(*args, **kwargs)
        self.inline_images: list[tuple[str, bytes]] = [
            (x, y) for x, y in inline_images or []
        ]

    def _add_bodies(self, msg):
        """inject inline images in django >= 6 (email.message.EmailMessage)"""
        msg = super()._add_bodies(msg)

        for part in msg.iter_parts():
            if part.get_content_type() == "text/html":
                for filename, data in self.inline_images:
                    part.add_related(data, "image", "png", cid=filename)
                break

        return msg

    def _create_alternatives(self, msg):
        """inject inline images in django < 6 (email.message.Message)"""
        msg = super()._create_alternatives(msg)

        if not self.inline_images:
            return msg

        part = msg.get_payload()[-1]
        related = SafeMIMEMultipart(
            _subtype="related",
            encoding=self.encoding or "utf-8",
        )
        related.attach(part)
        for filename, data in self.inline_images:
            image = MIMEImage(data, _subtype="png")
            image.add_header("Content-ID", filename)
            image.add_header("Content-Disposition", "inline")
            related.attach(image)
        msg.get_payload()[-1] = related

        return msg


def send_mail(
    subject: str,
    message: str,
    from_email: str | None,
    recipient_list: list[str],
    context: dict | None = None,
    request: HttpRequest | None = None,
    fail_silently: bool = False,
    css: str | None = None,
    image_root: str = ".",
    auth_user: str | None = None,
    auth_password: str | None = None,
    connection: BaseEmailBackend | None = None,
    reply_to: list[str] | None = None,
    attachments: list[tuple[str, Any, str]] | None = None,
    headers: dict[str, str] | None = None,
) -> int:
    """Send Markdown mail, using Django's default sender if from_email is None."""
    connection = connection or get_connection(
        username=auth_user,
        password=auth_password,
        fail_silently=fail_silently,
    )
    if context is not None:
        message = get_template(message).render(context, request)
    content = EmailContent(message, css=css, image_root=image_root)
    mail = DMDM(
        subject=subject,
        body=content.text,
        from_email=from_email,
        to=recipient_list,
        # bcc=bcc,
        connection=connection,
        attachments=attachments,
        headers=headers,
        alternatives=[(content.html, "text/html")],
        # cc=cc,
        reply_to=reply_to,
        inline_images=content.inline_images,
    )

    return mail.send()
