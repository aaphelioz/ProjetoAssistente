"""Envio de e-mails de verificação e recuperação.

Com SMTP configurado, envia de verdade. Sem SMTP em desenvolvimento,
grava o link em dev-mailbox.log e o devolve apenas em ENVIRONMENT=development.
"""

from __future__ import annotations

import logging
import smtplib
from email.message import EmailMessage
from pathlib import Path

from app.core.config import settings

logger = logging.getLogger(__name__)


class EmailDeliveryError(Exception):
    pass


def _send_smtp(to: str, subject: str, body: str) -> None:
    message = EmailMessage()
    message["From"] = settings.smtp_from
    message["To"] = to
    message["Subject"] = subject
    message.set_content(body)
    try:
        if settings.smtp_use_tls:
            with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=15) as client:
                client.starttls()
                if settings.smtp_user:
                    client.login(settings.smtp_user, settings.smtp_password)
                client.send_message(message)
        else:
            with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=15) as client:
                if settings.smtp_user:
                    client.login(settings.smtp_user, settings.smtp_password)
                client.send_message(message)
    except Exception as exc:  # noqa: BLE001
        logger.exception("Falha ao enviar e-mail via SMTP")
        raise EmailDeliveryError(str(exc)) from exc


def deliver_email(to: str, subject: str, body: str, *, dev_link: str | None = None) -> str | None:
    """Retorna o link apenas em desenvolvimento sem SMTP."""
    if settings.smtp_host:
        _send_smtp(to, subject, body)
        return None
    if settings.is_production:
        logger.error("SMTP não configurado em produção; e-mail não entregue para %s", to)
        raise EmailDeliveryError("Serviço de e-mail não configurado")
    if dev_link:
        path = Path(settings.dev_mailbox_path)
        if not path.is_absolute():
            path = Path.cwd() / path
        with path.open("a", encoding="utf-8") as handle:
            handle.write(f"{subject} | {to} | {dev_link}\n")
        logger.info("E-mail de desenvolvimento: %s", dev_link)
    return dev_link


def verification_email(to: str, token: str) -> str | None:
    link = f"{settings.base_url}/api/auth/verify-email?token={token}"
    body = (
        "Confirme seu e-mail para ativar a conta.\n\n"
        f"{link}\n\n"
        f"O link expira em {settings.email_token_ttl_hours} horas."
    )
    return deliver_email(to, "Confirme seu e-mail", body, dev_link=link)


def password_reset_email(to: str, token: str) -> str | None:
    link = f"{settings.base_url}/reset-password?token={token}"
    body = (
        "Recebemos um pedido para redefinir sua senha.\n\n"
        f"{link}\n\n"
        f"O link expira em {settings.reset_token_ttl_minutes} minutos. "
        "Se não foi você, ignore esta mensagem."
    )
    return deliver_email(to, "Redefinição de senha", body, dev_link=link)
