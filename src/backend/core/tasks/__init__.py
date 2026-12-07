"""Celery tasks of the forms core app."""

from .mail import send_invitation_email

__all__ = ["send_invitation_email"]
