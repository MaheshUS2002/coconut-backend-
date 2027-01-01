"""Email notification service using Gmail SMTP."""

from email.message import EmailMessage
import smtplib
import socket
import ssl

from app.core.config import settings
from app.core.exceptions import AppException, ExternalServiceError, UnauthorizedError


class EmailService:
    """Handles outbound SMTP emails."""

    @staticmethod
    def send_email(recipient: str, subject: str, body: str) -> None:
        sender = settings.GMAIL_SENDER_EMAIL
        app_password = settings.GMAIL_APP_PASSWORD

        if not sender or not app_password:
            raise AppException(
                detail="Gmail sender credentials are not configured",
                status_code=500,
            )

        message = EmailMessage()
        message["From"] = f"Monkey Coconut Management Team <{sender}>"
        message["To"] = recipient
        message["Subject"] = subject
        message.set_content(body)

        try:
            ssl_context = ssl.create_default_context()
            ssl_context.check_hostname = False
            smtp_ips = list(
                dict.fromkeys(
                    info[4][0]
                    for info in socket.getaddrinfo("smtp.gmail.com", 465, socket.AF_INET)
                )
            )
            sent = False
            last_error: Exception | None = None
            for smtp_ip in smtp_ips:
                try:
                    with smtplib.SMTP_SSL(smtp_ip, 465, context=ssl_context, timeout=30) as smtp:
                        smtp.login(sender, app_password)
                        smtp.send_message(message)
                    sent = True
                    break
                except (smtplib.SMTPException, OSError, TimeoutError) as error:
                    last_error = error
            if not sent:
                raise last_error or RuntimeError("Unable to connect to Gmail SMTP")
        except smtplib.SMTPAuthenticationError as exc:
            raise UnauthorizedError(
                "Gmail authentication failed. Check the sender email and app password."
            ) from exc
        except smtplib.SMTPException as exc:
            raise ExternalServiceError(f"Unable to send email: {exc}") from exc
        except Exception as exc:
            raise ExternalServiceError(f"Unable to connect to Gmail SMTP: {exc}") from exc

    @classmethod
    def send_labour_work_reminder(cls, recipient: str) -> dict[str, str]:
        cls.send_email(
            recipient=recipient,
            subject="Tomorrow Work Reminder",
            body=(
                "Monkey Coconut Management Team..!!\n\n"
                "Tommorow work is there...My dear Boyy ! Get ready .....!"
            ),
        )
        return {"message": "Email sent successfully", "recipient": recipient}

    @classmethod
    def send_registration_otp(
        cls,
        recipient: str,
        otp: str,
        expire_minutes: int,
    ) -> None:
        cls.send_email(
            recipient=recipient,
            subject="Verify Your Account - Monkey Coconut Management",
            body=(
                f"Hello,\n\n"
                f"Thank you for registering with Monkey Coconut Management.\n"
                f"Your email verification OTP is: {otp}\n\n"
                f"This OTP expires in {expire_minutes} minutes.\n\n"
                f"Monkey Coconut Management Team"
            ),
        )

    @classmethod
    def send_password_reset_otp(
        cls,
        recipient: str,
        otp: str,
        role: str,
        expire_minutes: int,
    ) -> None:
        cls.send_email(
            recipient=recipient,
            subject="Password Reset OTP - Monkey Coconut Management",
            body=(
                f"Hello,\n\n"
                f"We received a password reset request for your {role} account.\n"
                f"Your One-Time Password (OTP) is: {otp}\n\n"
                f"This OTP is valid for {expire_minutes} minutes. "
                f"If you did not request a password reset, please ignore this email.\n\n"
                f"Monkey Coconut Management Team"
            ),
        )
