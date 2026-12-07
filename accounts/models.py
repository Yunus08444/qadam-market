import re

from django.conf import settings
from django.db import models

from orders.models import phone_validator


def normalize_phone(value):
    """Bring a Kyrgyz phone number to one form: '+996555123456'.

    Customers type numbers as '+996 555 12-34-56', '996555123456' or
    '0555 123 456'; all of them must find the same account.
    """
    digits = re.sub(r'\D', '', value or '')
    if digits.startswith('0') and len(digits) == 10:
        digits = '996' + digits[1:]
    return f'+{digits}' if digits else ''


class CustomerProfile(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='customer',
    )
    phone = models.CharField(
        'Телефон', max_length=20, unique=True, validators=[phone_validator]
    )
    company = models.CharField('Компания / магазин', max_length=150, blank=True)
    is_wholesale = models.BooleanField(
        'Оптовый клиент',
        default=False,
        help_text='Подтверждённый оптовик видит оптовые цены при любом количестве.',
    )
    created_at = models.DateTimeField('Зарегистрирован', auto_now_add=True)

    class Meta:
        verbose_name = 'Клиент'
        verbose_name_plural = 'Клиенты'
        ordering = ('-created_at',)

    def __str__(self):
        name = self.user.get_full_name() or self.phone
        return f'{name} ({self.company})' if self.company else name


def is_wholesale_customer(user):
    """True for a signed-in customer whom a manager marked as wholesale."""
    if not getattr(user, 'is_authenticated', False):
        return False
    profile = getattr(user, 'customer', None)
    return bool(profile and profile.is_wholesale)


def customer_account(user):
    """The user to attach an order to: only customers, not staff browsing the site."""
    if getattr(user, 'is_authenticated', False) and getattr(user, 'customer', None):
        return user
    return None
