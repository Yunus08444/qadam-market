from django.contrib import admin

from .models import CustomerProfile


@admin.register(CustomerProfile)
class CustomerProfileAdmin(admin.ModelAdmin):
    list_display = ('__str__', 'phone', 'company', 'is_wholesale', 'order_count', 'created_at')
    list_editable = ('is_wholesale',)
    list_filter = ('is_wholesale',)
    search_fields = ('phone', 'company', 'user__first_name')
    readonly_fields = ('user', 'created_at')

    @admin.display(description='Заказов')
    def order_count(self, obj):
        return obj.user.orders.count()

    def get_queryset(self, request):
        return super().get_queryset(request).select_related('user')
