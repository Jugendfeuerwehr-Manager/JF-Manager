"""Who may do what with a count.

Rights always come from the count's own department, never from a request
parameter. Counting is its own right so helpers can count without booking
rights; organisation-wide scope alone grants nothing.
"""

from inventory.api.access import can_manage_department, visible_item_department_ids
from stocktaking.models import StockCount

VIEW = "stocktaking.view_stockcount"
COUNT = "stocktaking.count_stockcount"
BOOK = "stocktaking.book_stockcount"
# Not part of any role: deleting a count is left to administrators.
DELETE = "stocktaking.delete_stockcount"


def may(user, department_id, permission) -> bool:
    return can_manage_department(user, department_id, permission)


def may_count(user, count: StockCount) -> bool:
    return may(user, count.department_id, COUNT) or may(user, count.department_id, BOOK)


def may_book(user, count: StockCount) -> bool:
    return may(user, count.department_id, BOOK)


def may_delete(user, count: StockCount) -> bool:
    return may(user, count.department_id, DELETE)


def may_view(user, count: StockCount) -> bool:
    return may(user, count.department_id, VIEW) or may_count(user, count)


def visible_counts(user):
    department_ids = set()
    for permission in (VIEW, COUNT, BOOK):
        allowed = visible_item_department_ids(user, permission)
        if allowed is None:
            return StockCount.objects.all()
        department_ids |= allowed
    return StockCount.objects.filter(department_id__in=department_ids)
