import re

from django.db import transaction

from orders.models import Complaint, ComplaintStatus, Order, Status

from .menu import _fold

SUFFIX_LEN = 8
TITLE_MAX = 120
NOTES_MAX = 2000
OPEN_STATES = (ComplaintStatus.OPEN, ComplaintStatus.IN_REVIEW)


def _suffix(order_number):
    """Last 8 characters of what the customer typed, or None if too short."""
    cleaned = re.sub(r'[\s-]', '', str(order_number or '')).upper()
    return cleaned[-SUFFIX_LEN:] if len(cleaned) >= SUFFIX_LEN else None


def _find_line(order, product_name, product_id):
    """The line on `order` the customer means, or None."""
    lines = list(order.product_orders.select_related('product'))

    if product_id is not None:
        return next((l for l in lines if l.product_id == product_id), None)

    target = _fold(product_name)
    if not target:
        return None

    for line in lines:
        name = _fold(line.product.name)
        if target == name or target in name or name in target:
            return line
    return None


def submit_complaint_case(user, 
                          order_number, 
                          product_name, 
                          title,
                          customer_notes, 
                          product_id=None):
    
    if user is None or not user.is_authenticated:
        return {'error': 'Please sign in to open a complaint case.'}

    suffix = _suffix(order_number)
    if suffix is None:
        return {'error': (
            f'I need the last {SUFFIX_LEN} characters of the order number '
            '(the part after the final hyphen).'
        )}

    title = str(title or '').strip()[:TITLE_MAX]
    customer_notes = str(customer_notes or '').strip()[:NOTES_MAX]
    if not title or not customer_notes:
        return {'error': 'A title and the customer\'s account are both required.'}

    # Same tenancy filter as MyOrderList, so another customer's order never matches.
    matches = list(
        Order.objects.filter(
            user=user, is_active=True, 
            order_number__iendswith=suffix
        )[:2]
    )
    if len(matches) != 1:
        return {'error': 'No order of yours matches that number.'}
    order = matches[0]

    if order.status != Status.PAID:
        return {'error': 'Cases can only be opened for paid orders.'}

    line = _find_line(order, product_name, product_id)
    if line is None:
        contents = ', '.join(l.product.name for l in order.product_orders.select_related('product'))
        return {'error': f'That product is not on this order. It contains: {contents}.'}

    with transaction.atomic():
        # Lock the order so two simultaneous calls cannot both pass the duplicate check.
        Order.objects.select_for_update().get(pk=order.pk)

        existing = Complaint.objects.filter(
            order=order, product=line.product, status__in=OPEN_STATES
        ).first()
        if existing:
            return {
                'claim_number': existing.claim_number,
                'status': existing.status,
                'order_number': order.order_number,
                'product': line.product.name,
                'message': 'A case for this item is already open.',
            }

        case = Complaint.objects.create(
            user=user,
            customer_name=order.customer_name,
            order=order,
            product=line.product,
            title=title,
            customer_notes=customer_notes,
        )

    return {
        'claim_number': case.claim_number,
        'status': case.status,
        'order_number': order.order_number,
        'product': line.product.name,
        'message': 'Case opened. A member of our team will review it.',
    }
