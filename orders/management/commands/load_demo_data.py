"""Fill an empty database with sample products and orders.

Handy for trying the project locally or for a demo deployment:

    python manage.py load_demo_data

Products are matched by article, so running the command twice does not
create duplicates. It refuses to run with DEBUG off unless --force is given,
to protect a real shop database.
"""

from decimal import Decimal
from pathlib import Path

from django.conf import settings
from django.core.files import File
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from orders.cart import price_items
from orders.models import Order, OrderItem
from products.models import Category, Product, ProductImage

DEMO_IMAGES = Path(settings.BASE_DIR) / 'demo' / 'images'
# article -> photos in demo/images, the first one is the main photo
PHOTOS = {'DEMO-SAP-ZIM': ['winter-boots-1.jpg', 'winter-boots-2.jpg']}

CATEGORIES = {
    'obuv': 'Обувь',
    'specodezhda': 'Спецодежда',
    'siz': 'Перчатки и СИЗ',
}

# category, name, article, price, wholesale price, wholesale from, stock, sizes, color, featured
PRODUCTS = [
    ('obuv', 'Сапоги резиновые', 'DEMO-SAP-REZ', '1200', '950', 20, 200, '38-46', 'зелёный', False),
    ('obuv', 'Ботинки летние', 'DEMO-BOT-LET', '2600', '2200', 12, 80, '39-45', 'чёрный', False),
    ('obuv', 'Берцы рабочие', 'DEMO-BER', '4200', '3600', 10, 60, '40-46', 'чёрный', True),
    ('obuv', 'Сапоги зимние утеплённые', 'DEMO-SAP-ZIM', '3500', '2900', 10, 120, '39-46', 'чёрный',
     True),
    ('specodezhda', 'Костюм рабочий летний', 'DEMO-KOS-LET', '2800', '2400', 10, 45, '46-58',
     'синий', True),
    ('specodezhda', 'Куртка утеплённая', 'DEMO-KUR-UT', '3900', None, 1, 0, '48-60', 'тёмно-синий',
     False),
    ('specodezhda', 'Жилет сигнальный', 'DEMO-ZHIL', '350', '250', 50, 500, '', 'оранжевый', False),
    ('siz', 'Перчатки х/б с ПВХ', 'DEMO-PER-HB', '40', '28', 100, 3000, '', 'белый', False),
    ('siz', 'Перчатки прорезиненные', 'DEMO-PER-REZ', '90', '70', 100, 1200, '', 'синий', False),
    ('siz', 'Каска защитная', 'DEMO-KAS', None, None, 1, 30, '', 'жёлтый', False),
]

# status, source, customer, items [(article, size, qty)], extra fields
ORDERS = [
    (Order.Status.NEW, Order.Source.SITE,
     {'customer_name': 'Азамат', 'phone': '+996 700 000 001', 'region': 'osh',
      'locality': 'г. Узген', 'comment': 'Отправить автобусом'},
     [('DEMO-SAP-ZIM', '42', 6), ('DEMO-SAP-ZIM', '43', 6), ('DEMO-PER-HB', '', 200)]),
    (Order.Status.CONFIRMED, Order.Source.WHATSAPP,
     {'customer_name': 'ОсОО «СтройМонтаж»', 'phone': '+996 700 000 002', 'region': 'bishkek',
      'locality': 'Бишкек', 'address': 'ул. Примерная, 1', 'deposit': Decimal('10000')},
     [('DEMO-KOS-LET', '50', 10), ('DEMO-ZHIL', '', 50)]),
    (Order.Status.SHIPPED, Order.Source.PHONE,
     {'customer_name': 'Нурлан', 'phone': '+996 700 000 003', 'region': 'issyk_kul',
      'locality': 'Каракол'},
     [('DEMO-BER', '44', 4)]),
    (Order.Status.COMPLETED, Order.Source.INSTAGRAM,
     {'customer_name': 'Айгерим', 'phone': '+996 700 000 004', 'region': 'chuy',
      'locality': 'г. Кант'},
     [('DEMO-SAP-REZ', '41', 20)]),
]


def money(value):
    return Decimal(value) if value is not None else None


class Command(BaseCommand):
    help = 'Заполнить базу демонстрационными товарами и заказами'

    def add_arguments(self, parser):
        parser.add_argument(
            '--force', action='store_true', help='run even when DEBUG is off',
        )
        parser.add_argument(
            '--no-orders', action='store_true', help='create products only',
        )

    @transaction.atomic
    def handle(self, *args, force=False, no_orders=False, **options):
        if not settings.DEBUG and not force:
            raise CommandError('DEBUG is off: this looks like a real database. Use --force.')

        categories = {
            slug: Category.objects.update_or_create(slug=slug, defaults={'name': name})[0]
            for slug, name in CATEGORIES.items()
        }

        products = {}
        for cat, name, article, price, wprice, wmin, stock, sizes, color, featured in PRODUCTS:
            products[article], _ = Product.objects.update_or_create(
                article=article,
                defaults={
                    'category': categories[cat],
                    'name': name,
                    'price': money(price),
                    'wholesale_price': money(wprice),
                    'wholesale_min_qty': wmin,
                    'stock': stock,
                    'sizes': sizes,
                    'color': color,
                    'is_featured': featured,
                },
            )

        self.attach_photos(products)

        created_orders = 0
        demo_phones = [customer['phone'] for _, _, customer, _ in ORDERS]
        if not no_orders and not Order.objects.filter(phone__in=demo_phones).exists():
            for status, source, customer, items in ORDERS:
                order = Order.objects.create(status=status, source=source, **customer)
                # Same pricing as the website: wholesale counts all sizes of a product.
                priced, _ = price_items(
                    [(products[article], size, qty) for article, size, qty in items]
                )
                for item in priced:
                    OrderItem.objects.create(
                        order=order, product=item['product'], size=item['size'],
                        quantity=item['qty'], unit_price=item['unit'],
                    )
                order.recalculate_total()
                created_orders += 1

        self.stdout.write(self.style.SUCCESS(
            f'Demo data ready: {len(products)} products, {created_orders} new orders.'
        ))

    def attach_photos(self, products):
        """Copy demo photos into media storage, unless the files are already there.

        Hosting without a persistent disk loses uploaded files on restart, so the
        check looks at the storage, not only at the database.
        """
        for article, names in PHOTOS.items():
            product = products[article]
            if product.image and product.image.storage.exists(product.image.name):
                continue
            paths = [DEMO_IMAGES / name for name in names if (DEMO_IMAGES / name).exists()]
            if not paths:
                continue
            product.extra_images.all().delete()
            main, *extra = paths
            with main.open('rb') as file:
                product.image.save(main.name, File(file), save=True)
            for position, path in enumerate(extra, 1):
                with path.open('rb') as file:
                    image = ProductImage(product=product, order=position)
                    image.image.save(path.name, File(file), save=True)
