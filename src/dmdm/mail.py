"""Main source file."""

from collections.abc import ItemsView
from typing import Any

from django.conf import settings
from django.core.mail import EmailMultiAlternatives, get_connection
from django.core.mail.backends.base import BaseEmailBackend
from django.http import HttpRequest
from django.template.loader import get_template
from django.utils.encoding import force_bytes
from nmdmail.api import EmailContent


class DMDM(EmailMultiAlternatives):
    def __init__(
        self,
        *args,
        html: str | None = None,
        inline_images: ItemsView[str, bytes] | None = None,
        **kwargs,
    ):
        super().__init__(*args, **kwargs)
        if html is None:
            raise AttributeError("you probably need html here")
        self.attach_alternative(html, "text/html")
        self.inline_images: ItemsView[str, bytes] | list[tuple[str, bytes]] = (
            inline_images or []
        )

    def _add_bodies(self, msg):
        msg.make_alternative()
        encoding = self.encoding or settings.DEFAULT_CHARSET
        for alternative in self.alternatives:
            maintype, subtype = alternative.mimetype.split("/", 1)
            content = alternative.content
            if maintype == "text":
                if isinstance(content, bytes):
                    content = content.decode()
                msg.add_alternative(content, subtype=subtype, charset=encoding)
            else:
                content = force_bytes(content, encoding=encoding, strings_only=True)
                msg.add_alternative(content, maintype=maintype, subtype=subtype)

        for filename, data in self.inline_images:
            msg.get_payload()[-1].add_related(data, "image", "png", cid=filename)

        return msg


def send_mail(
    subject: str,
    message: str,
    from_email: str | None = None,
    recipient_list: list[str] | None = None,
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
    """Drop in replacement for django.core.email.send_mail."""
    if recipient_list is None:
        raise TypeError("send_mail() requires a recipient_list")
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
        connection=connection,
        reply_to=reply_to,
        headers=headers,
        html=content.html,
        inline_images=content.inline_images,
    )

    if attachments:
        for filename, data, mimetype in attachments:
            mail.attach(filename, data, mimetype)

    return mail.send()
