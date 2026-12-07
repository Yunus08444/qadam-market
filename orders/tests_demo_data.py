from decimal import Decimal
from io import StringIO

from django.core.management import CommandError, call_command
from django.test import TestCase, override_settings

from orders.models import Order
from products.models import Category, Product


def run(*args):
    out = StringIO()
    call_command('load_demo_data', *args, stdout=out)
    return out.getvalue()


@override_settings(DEBUG=True)
class LoadDemoDataTests(TestCase):
    def test_creates_catalog_and_orders(self):
        output = run()

        self.assertEqual(Category.objects.count(), 3)
        self.assertEqual(Product.objects.count(), 10)
        self.assertEqual(Order.objects.count(), 4)
        self.assertIn('10 products, 4 new orders', output)

    def test_wholesale_price_counts_all_sizes(self):
        run()
        order = Order.objects.get(phone='+996 700 000 001')
        boots = order.items.filter(article='DEMO-SAP-ZIM')

        # 6 + 6 pairs reach the wholesale minimum of 10 together.
        self.assertEqual({item.unit_price for item in boots}, {Decimal('2900')})
        self.assertEqual(order.total, Decimal('2900') * 12 + Decimal('28') * 200)

    def test_running_twice_does_not_duplicate(self):
        run()
        output = run()

        self.assertEqual(Product.objects.count(), 10)
        self.assertEqual(Order.objects.count(), 4)
        self.assertIn('0 new orders', output)

    def test_no_orders_flag(self):
        run('--no-orders')

        self.assertEqual(Product.objects.count(), 10)
        self.assertFalse(Order.objects.exists())

    @override_settings(DEBUG=False)
    def test_refuses_without_debug(self):
        with self.assertRaises(CommandError):
            run()
        self.assertFalse(Product.objects.exists())

    @override_settings(DEBUG=False)
    def test_force_runs_without_debug(self):
        run('--force', '--no-orders')

        self.assertEqual(Product.objects.count(), 10)
