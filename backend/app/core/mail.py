"""Plain-text email over SMTP. In dev, Mailpit (docker compose) catches everything."""

import smtplib
import ssl
from email.message import EmailMessage

from app.core.config import Settings


class MailError(Exception):
    """The email could not be handed to the mail server."""


class Mailer:
    def __init__(self, settings: Settings):
        self.settings = settings

    def send(self, to: str, subject: str, body: str) -> None:
        s = self.settings
        try:
            message = EmailMessage()
            message["From"], message["To"], message["Subject"] = s.mail_from, to, subject
            message.set_content(body)
            with smtplib.SMTP(s.smtp_host, s.smtp_port, timeout=5) as smtp:
                if s.smtp_user:  # a real provider: never send the password in clear
                    smtp.starttls(context=ssl.create_default_context())
                    smtp.login(s.smtp_user, s.smtp_password)
                smtp.send_message(message)
        except (OSError, smtplib.SMTPException, ValueError) as error:
            raise MailError(str(error)) from error
