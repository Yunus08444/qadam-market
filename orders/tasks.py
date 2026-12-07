import logging

from celery import shared_task

from .notifications import TelegramError, notify_new_order

logger = logging.getLogger(__name__)


@shared_task(
    autoretry_for=(TelegramError,),
    retry_backoff=30,  # 30 s, 60 s, 120 s ... between attempts
    retry_backoff_max=600,
    retry_jitter=True,
    max_retries=5,
)
def send_order_notification(order_id):
    """Tell the managers about a new order in Telegram.

    Runs in the Celery worker, so the customer doesn't wait for Telegram,
    and a short network outage only delays the message instead of losing it.
    """
    return notify_new_order(order_id)
