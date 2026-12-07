from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from rest_framework.authtoken.models import Token

from orders.models import Order
from orders.tests import VALID_CUSTOMER, OrderTestCase

from .models import CustomerProfile, normalize_phone

User = get_user_model()
PASSWORD = 'Tuz-Sapog-2026'


def make_customer(phone='+996555123456', wholesale=False, name='Азамат'):
    user = User.objects.create_user(username=phone, password=PASSWORD, first_name=name)
    CustomerProfile.objects.create(user=user, phone=phone, is_wholesale=wholesale)
    return user


class NormalizePhoneTests(TestCase):
    def test_different_formats_give_the_same_number(self):
        for raw in ('+996 555 12-34-56', '996555123456', '0555 123 456', '(0555) 12 34 56'):
            with self.subTest(raw=raw):
                self.assertEqual(normalize_phone(raw), '+996555123456')

    def test_empty(self):
        self.assertEqual(normalize_phone(''), '')


class SignUpTests(TestCase):
    def signup(self, **overrides):
        data = {
            'name': 'Азамат', 'phone': '0555 123 456', 'company': 'Магазин «Нур»',
            'password1': PASSWORD, 'password2': PASSWORD, **overrides,
        }
        return self.client.post(reverse('signup'), data)

    def test_signup_creates_customer_and_logs_in(self):
        response = self.signup()

        self.assertRedirects(response, reverse('account'))
        profile = CustomerProfile.objects.get()
        self.assertEqual(profile.phone, '+996555123456')
        self.assertEqual(profile.company, 'Магазин «Нур»')
        self.assertFalse(profile.is_wholesale)
        self.assertEqual(profile.user.username, '+996555123456')
        self.assertEqual(int(self.client.session['_auth_user_id']), profile.user.pk)

    def test_same_phone_in_another_format_is_rejected(self):
        make_customer()
        response = self.signup(phone='+996 555 12 34 56')

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'уже зарегистрирован')
        self.assertEqual(CustomerProfile.objects.count(), 1)

    def test_passwords_must_match(self):
        response = self.signup(password2='something-else-1')

        self.assertContains(response, 'Пароли не совпадают')
        self.assertFalse(User.objects.exists())

    def test_weak_password_is_rejected(self):
        response = self.signup(password1='12345678', password2='12345678')

        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.exists())

    def test_signed_in_user_is_sent_to_account(self):
        self.client.force_login(make_customer())
        self.assertRedirects(self.client.get(reverse('signup')), reverse('account'))


class LoginTests(TestCase):
    def test_login_with_phone_in_any_format(self):
        make_customer()
        response = self.client.post(
            reverse('login'), {'username': '0555 12-34-56', 'password': PASSWORD}
        )

        self.assertRedirects(response, reverse('account'))

    def test_wrong_password(self):
        make_customer()
        response = self.client.post(
            reverse('login'), {'username': '+996555123456', 'password': 'wrong-password'}
        )

        self.assertContains(response, 'Неверный телефон или пароль')

    def test_logout(self):
        self.client.force_login(make_customer())
        response = self.client.post(reverse('logout'))

        self.assertRedirects(response, reverse('home'))
        self.assertNotIn('_auth_user_id', self.client.session)


class AccountPageTests(OrderTestCase):
    def setUp(self):
        self.user = make_customer()
        self.other = make_customer(phone='+996700000000', name='Бакыт')

    def test_requires_login(self):
        response = self.client.get(reverse('account'))
        self.assertRedirects(response, f"{reverse('login')}?next={reverse('account')}")

    def test_shows_only_own_orders(self):
        mine = Order.objects.create(customer=self.user, phone='+996555123456')
        theirs = Order.objects.create(customer=self.other, phone='+996700000000')
        self.client.force_login(self.user)

        response = self.client.get(reverse('account'))

        self.assertContains(response, f'№{mine.number}')
        self.assertNotContains(response, f'№{theirs.number}')

    def test_order_detail_of_another_customer_is_404(self):
        theirs = Order.objects.create(customer=self.other, phone='+996700000000')
        self.client.force_login(self.user)

        response = self.client.get(reverse('account_order', args=[theirs.public_id]))

        self.assertEqual(response.status_code, 404)

    def test_order_detail(self):
        order = Order.objects.create(customer=self.user, phone='+996555123456')
        self.client.force_login(self.user)

        response = self.client.get(reverse('account_order', args=[order.public_id]))

        self.assertContains(response, f'Заказ №{order.number}')


class CheckoutWithAccountTests(OrderTestCase):
    def checkout(self):
        return self.client.post(reverse('checkout'), VALID_CUSTOMER)

    def test_order_is_linked_to_signed_in_customer(self):
        user = make_customer()
        self.client.force_login(user)
        self.add_to_cart(self.boots, 2)

        self.checkout()

        self.assertEqual(Order.objects.get().customer, user)

    def test_guest_order_has_no_customer(self):
        self.add_to_cart(self.boots, 2)
        self.checkout()

        self.assertIsNone(Order.objects.get().customer)

    def test_staff_session_does_not_attach_orders(self):
        staff = User.objects.create_user('manager', password=PASSWORD, is_staff=True)
        self.client.force_login(staff)
        self.add_to_cart(self.boots, 2)

        self.checkout()

        self.assertIsNone(Order.objects.get().customer)

    def test_checkout_form_is_prefilled_from_account(self):
        self.client.force_login(make_customer())
        self.add_to_cart(self.boots, 1)

        response = self.client.get(reverse('order_list'))

        self.assertEqual(response.context['form'].initial['phone'], '+996555123456')
        self.assertEqual(response.context['form'].initial['customer_name'], 'Азамат')

    def test_regular_customer_pays_retail_below_minimum(self):
        self.client.force_login(make_customer())
        self.add_to_cart(self.boots, 2)

        self.checkout()

        self.assertEqual(Order.objects.get().items.get().unit_price, Decimal('1250.00'))

    def test_wholesale_customer_gets_wholesale_price_at_any_quantity(self):
        self.client.force_login(make_customer(wholesale=True))
        self.add_to_cart(self.boots, 2)

        response = self.client.get(reverse('order_list'))
        self.assertContains(response, 'Вы оптовый клиент')

        self.checkout()
        self.assertEqual(Order.objects.get().items.get().unit_price, Decimal('1000.00'))

    def test_wholesale_customer_without_wholesale_price_pays_retail(self):
        self.client.force_login(make_customer(wholesale=True))
        self.add_to_cart(self.gloves, 3)

        self.checkout()

        self.assertIsNone(Order.objects.get().items.get().unit_price)


class ApiWithAccountTests(OrderTestCase):
    def post_order(self, user=None, quantity=2):
        if user:
            token = Token.objects.create(user=user)
            self.client.defaults['HTTP_AUTHORIZATION'] = f'Token {token.key}'
        return self.client.post(
            '/api/v1/orders/',
            {**VALID_CUSTOMER, 'items': [{'product': self.boots.pk, 'quantity': quantity}]},
            content_type='application/json',
        )

    def test_wholesale_customer_token_gets_wholesale_price(self):
        user = make_customer(wholesale=True)
        response = self.post_order(user)

        self.assertEqual(response.status_code, 201)
        order = Order.objects.get()
        self.assertEqual(order.customer, user)
        self.assertEqual(order.items.get().unit_price, Decimal('1000.00'))

    def test_anonymous_api_order_pays_retail(self):
        self.post_order()

        order = Order.objects.get()
        self.assertIsNone(order.customer)
        self.assertEqual(order.items.get().unit_price, Decimal('1250.00'))


class CustomerAdminTests(TestCase):
    def test_manager_can_mark_customer_as_wholesale(self):
        admin = User.objects.create_superuser('admin', password=PASSWORD)
        customer = make_customer()
        self.client.force_login(admin)

        response = self.client.get(reverse('admin:accounts_customerprofile_changelist'))

        self.assertContains(response, '+996555123456')
        self.assertContains(response, 'is_wholesale')
        self.assertFalse(customer.customer.is_wholesale)
