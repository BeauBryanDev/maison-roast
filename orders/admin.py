from django.contrib import admin
from .models import Complaint, Order, ProductOrder


class ProductOrderInline(admin.TabularInline):
    """Line items, edited in place on the order they belong to."""

    model = ProductOrder
    extra = 0
    # Autocomplete keeps this usable once the catalog outgrows a plain <select>.
    autocomplete_fields = ['product']


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ('order_number', 'customer_name', 'customer_email', 'user',
                    'is_active', 'created_at', 'updated_at')
    search_fields = ('order_number', 'customer_name', 'customer_email')
    list_filter = ('is_active', 'created_at')
    date_hierarchy = 'created_at'
    ordering = ('-created_at',)
    inlines = [ProductOrderInline]
    # created_at/updated_at are auto_now_add/auto_now: Django ignores any value
    # posted for them, so an editable widget would silently discard input.
    readonly_fields = ('created_at', 'updated_at')
    # The changelist shows order.user, which is a FK -- without this the list is
    # one extra query per row.
    list_select_related = ('user',)


@admin.register(ProductOrder)
class ProductOrderAdmin(admin.ModelAdmin):
    list_display = ('order', 'product', 'quantity', 'price_per_item')
    list_filter = ('order__is_active',)
    search_fields = ('order__order_number', 'product__name')
    autocomplete_fields = ['product']
    list_select_related = ('order', 'product')


@admin.register(Complaint)
class ComplaintAdmin(admin.ModelAdmin):
    """Superuser-only. Cases are created by Basil's tool, never by hand."""

    list_display = ('claim_number', 'status', 'user', 'order', 'product', 'created_at')
    list_filter = ('status',)
    search_fields = ('id', 'order__order_number', 'user__username')
    list_select_related = ('user', 'order', 'product')
    ordering = ('-created_at',)
    # Only status, admin_notes, customer_response and resolved_at are editable; the
    # rest is the customer's submission and must stay as filed.
    readonly_fields = ('id', 'claim_number', 'user', 'customer_name', 'order', 'product', 'title',
                       'customer_notes', 'created_at', 'updated_at')
    fieldsets = (
        ("Customer's submission", {
            'fields': ('claim_number', 'id', 'user', 'customer_name', 'order', 'product', 'title',
                       'customer_notes', 'created_at', 'updated_at'),
        }),
        ('Handling', {
            'fields': ('status', 'resolved_at'),
        }),
        ('Internal notes (never shown to the customer)', {
            'fields': ('admin_notes',),
        }),
        ('Reply to the customer (Basil reads this back to them)', {
            'fields': ('customer_response',),
            'description': 'Write this as if the customer will read it. Say what '
                           'was decided and what they need to do next, if anything.',
        }),
    )

    def has_module_permission(self, request):
        return request.user.is_superuser

    def has_view_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_change_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_add_permission(self, request):
        return False
