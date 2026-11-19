from orders.models import Complaint

MAX_LIMIT = 10

NOTE = (
    "team_response is the team's own reply, written for the customer. Quote or "
    "summarise it as written and add nothing to it. An empty team_response "
    "means nobody has replied yet."
)


def read_complaints(user, limit=5):
    if user is None or not user.is_authenticated:
        return {'error': 'Please sign in to see your cases.'}

    try:
        limit = max(1, min(int(limit), MAX_LIMIT))
    except (TypeError, ValueError):
        limit = 5

    # Tenancy: only the caller's own cases. admin_notes is internal and is never read here.
    cases = (
        Complaint.objects
        .filter(user=user)
        .select_related('order', 'product')
        .order_by('-created_at')[:limit]
    )

    results = [{
        'claim_number': c.claim_number,
        'status': c.status,
        'status_label': c.get_status_display(),
        'product': c.product.name,
        'order_number_ending': c.order.order_number[-8:],
        'title': c.title,
        'filed_at': c.created_at.isoformat(),
        'resolved_at': c.resolved_at.isoformat() if c.resolved_at else None,
        'team_response': c.customer_response,
    } for c in cases]

    return {'count': len(results), 'cases': results, 'note': NOTE}
