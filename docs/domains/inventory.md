# Inventory System

## Overview

A Django-based inventory and stock management system for the youth fire brigade. Manages articles, storage locations, stock levels, and transactions.

## Features

- **Article management** with categories and variable attributes (JSON schema)
- **Storage locations** including member assignments
- **Real-time stock tracking** with automatic updates
- **Transaction management** with 6 transaction types
- **Permission-based access** (Admin, Jugendleiter, Mitglied)
- **Discard tracking** with reason codes and statistics

## Data Model

### Category
- `name` – Category name
- `schema` – JSON schema for variable attributes

### Item
- `name` – Article name
- `category` – Associated category
- `base_unit` – Base unit (Stück, Liter, etc.)
- `attributes` – JSON attributes (size, color, etc.)

### StorageLocation
- `name` – Location name
- `is_member` – Whether it's a member-assigned location
- `member` – Linked member (optional)

### Stock
- `item` – Article
- `location` – Storage location
- `quantity` – Quantity (automatically managed via transactions)

### Transaction
- `transaction_type` – IN, OUT, LOAN, RETURN, MOVE, DISCARD, ADJUST
- `item`, `source`, `target`, `quantity`, `user`, `note`
- `discard_reason` – Required for DISCARD transactions (see below)

## Transaction Types

| Type | Description |
|------|-------------|
| `IN` | Incoming goods |
| `OUT` | Outgoing goods |
| `LOAN` | Loan to member |
| `RETURN` | Return from member |
| `MOVE` | Transfer between locations |
| `DISCARD` | Discard defective/old items |
| `ADJUST` | Stocktaking correction (plus: target only, minus: source only). Posted only when a stocktaking is booked; the free booking endpoint rejects it. |

**Important**: All stock changes must go through transactions, never modify Stock directly.

```python
# ✅ Correct
Transaction.objects.create(
    transaction_type='IN', item=item, target=location,
    quantity=10, user=request.user
)

# ❌ Wrong
Stock.objects.create(item=item, location=location, quantity=10)
```

## Permissions

| Role | Access |
|------|--------|
| Admin | Full access, including DISCARD and delete |
| Jugendleiter | Manage items, create transactions (except DISCARD) |
| Mitglied | View own loans only |

### Django Permissions
- `inventory.view_item`, `inventory.add_item`, `inventory.change_item`, `inventory.delete_item`
- `inventory.view_stock`, `inventory.view_transaction`, `inventory.add_transaction`
- `inventory.discard_items` – Discard items (admin only)

## Stocktaking (Inventur)

App `stocktaking`, API `/api/v1/inventory/stock-counts/`. A count belongs to one department and covers its storage locations; personal locations of members are never counted. Only one open count per department.

- **Counting** (`stocktaking.count_stockcount`): by location (`areas/<id>/…`) or by article (`articles/<item>/…`). `record/` adds a delta or sets a quantity per location and article/size; a client `key` makes replays (offline queue, double tap) apply once.
- **Blind count** (default): expected quantities are hidden until the area or article is completed. Completing writes 0 for every expected position that was not counted.
- **Movements during the count** stay allowed. The expected quantity of a line is the stock at the moment it was counted (current stock minus movements since then); the booking corrects against the same reference.
- **Review and booking** (`stocktaking.book_stockcount` plus `inventory.add_transaction`; loans also `inventory.can_rent`): every deviation needs a resolution: `discard` (DISCARD with reason), `loan` (missing issue to a member, LOAN), `move` (misplaced, MOVE once per pair) or `adjust`. Booking posts these movements and one `ADJUST` for any remainder, so each position ends at its counted quantity. Lines keep `booked_expected`/`booked_difference` for later hints ("wich schon bei N Inventuren ab").
- **Scanning**: `lookup/?code=` resolves location labels (`jf-lagerort:<id>`, printable on the print page) and article codes (`identifier1/2`, variant `sku`).

Frontend: `/inventur` (list and start), counting screens for phones, PC counting station with keyboard (`/inventur/<id>/zaehlplatz`), review (`/pruefung`) and labels/count lists (`/drucken`).

## Discard Tracking

DISCARD transactions require a `discard_reason`:

| Code | Label |
|------|-------|
| `LOST` | Verloren (Lost) |
| `DAMAGED` | Beschädigt (Damaged) |
| `WORN_OUT` | Verschlissen (Worn out) |
| `STOLEN` | Gestohlen (Stolen) |
| `OTHER` | Sonstiges (Other) |

Validation rules:
- DISCARD transactions **must** have a `discard_reason`
- Non-DISCARD transactions **cannot** have a `discard_reason`

### Discard Statistics Endpoint

```
GET /api/v1/inventory/transactions/discard-statistics/
```

Returns comprehensive statistics about discarded items including counts by reason, item, and time period.

## API Endpoints

See [API Reference](../api/reference.md#inventory) for the full endpoint list.

## Setup

```bash
pipenv run python manage.py migrate inventory

# Optional: create sample data
pipenv run python manage.py create_inventory_sample_data
pipenv run python manage.py create_inventory_sample_data --clear  # Reset
```
