import uuid
from decimal import Decimal

from django.db import models
from django.conf import settings


class Status(models.TextChoices):
        PENDING = 'PENDING', 'Pending'
        PAID = 'PAID', 'Paid'
        CANCELLED = 'CANCELLED', 'Cancelled'
        DELIVERED = 'DELIVERED', 'Delivered'
        REFUNDED = 'REFUNDED', 'Refunded'
        
class Order(models.Model):
    
    # optional link to the authenticated user who placed the order
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='orders'
    )

    order_number = models.CharField(max_length=50, unique=True)
    customer_name = models.CharField(max_length=100)
    customer_email = models.EmailField()
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    # Since PENDING is the correct state for every order at creation time 
    # it is th default status value
    status = models.CharField(
        max_length=10,
        choices=Status.choices,
        default=Status.PENDING,
    )
    
    stripe_checkout_session_id = models.CharField(
        max_length=255, 
        null=True, 
        blank=True,
        unique=True,
    )
    
    stripe_payment_intent_id = models.CharField(
        max_length=255, 
        null=True, 
        blank=True,
    )
    
    @property
    def total(self):
        """Sum of the line items.

        Templates cannot sum across a loop -- the previous order detail page
        used {% widthratio %}, which returns an integer, so $2.99 x 2 rendered
        as "$6" instead of $5.98. Money arithmetic belongs here, in Decimal.

        Uses the prefetch cache when the queryset prefetched product_orders
        (OrderDetail.get_queryset does).
        """
        return sum(
            (line.subtotal for line in self.product_orders.all()),
            Decimal('0.00'),
        )

    def __str__(self) -> str:
        return f"Order {self.order_number} -{self.is_active} by {self.customer_name}" 
    

class ProductOrder(models.Model):
    
    order = models.ForeignKey(Order, related_name='product_orders', on_delete=models.CASCADE)
    product = models.ForeignKey('products.Product', on_delete=models.CASCADE)
    quantity = models.PositiveIntegerField()
    price_per_item = models.DecimalField(max_digits=10, decimal_places=2)
    
    @property
    def subtotal(self):
        """price_per_item * quantity, in Decimal -- never rounded for display."""
        return self.price_per_item * self.quantity

    def __str__(self) -> str:
        return f"{self.quantity} x {self.product} for Order {self.order.order_number}"


class ComplaintStatus(models.TextChoices):
    OPEN = 'OPEN', 'Open'
    IN_REVIEW = 'IN_REVIEW', 'In review'
    RESOLVED = 'RESOLVED', 'Resolved'
    REJECTED = 'REJECTED', 'Rejected'


class Complaint(models.Model):
    """A customer complaint about one product on one paid order.

    The id is the claim number Basil gives back. PROTECT on order and product
    because ProductOrder.product is CASCADE: without it, deleting a product
    would silently delete the complaint along with its evidence.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='complaints',
    )
    customer_name = models.CharField(max_length=100)
    order = models.ForeignKey(Order, on_delete=models.PROTECT, 
                              related_name='complaints')
    product = models.ForeignKey(
        'products.Product', on_delete=models.PROTECT, 
        related_name='complaints'
    )
    title = models.CharField(max_length=120)
    customer_notes = models.TextField(max_length=2000)
    status = models.CharField(
        max_length=10,
        choices=ComplaintStatus.choices,
        default=ComplaintStatus.OPEN,
    )
    admin_notes = models.TextField(blank=True)
    # Written by staff for the customer; Basil may read it back. admin_notes is internal.
    customer_response = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        indexes = [models.Index(fields=['status', '-created_at'])]

    @property
    def claim_number(self):
        """First 8 characters of the id, uppercase: the short number customers quote."""
        return str(self.id)[:8].upper()

    def __str__(self) -> str:
        return f"Complaint {self.claim_number} ({self.status}) on Order {self.order.order_number}"
