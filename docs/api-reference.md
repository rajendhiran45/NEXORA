# API reference

Base URL for local development is `http://127.0.0.1:8000`. All paths below include a trailing slash. Use `Accept: application/json` for API requests. Browser navigation to some collection URLs redirects to the workspace page.

## Authentication

Session-authenticated browser writes require a CSRF token. API clients can obtain a JWT with `POST /api/token/` and refresh it with `POST /api/token/refresh/`. Send `Authorization: Bearer <access_token>` on subsequent requests. Do not put tokens or passwords in URLs or logs.

```json
{"username": "your_username", "password": "your_password"}
```

Refresh request

```json
{"refresh": "<refresh_token>"}
```

Access is checked against role and business/branch membership. A successful login does not grant access to every resource. Use the browser forms for account management and approval decisions.

## Collections

| Method and path | Purpose |
| --- | --- |
| `GET /api/businesses/` | Accessible businesses |
| `GET /api/branches/` | Accessible branches |
| `GET /api/products/` | Business product catalog |
| `GET /api/inventory/` | Accessible branch stock |
| `GET /api/stock-movements/` | Stock movement records |
| `GET /api/suppliers/` | Supplier records |
| `GET, POST /api/purchase-orders/` | List or submit purchase orders |
| `POST /api/purchase-orders/<id>/mark-ordered/` | Submit an older unsubmitted draft for approval |
| `GET /api/goods-receipts/` | List receipts |
| `POST /api/goods-receipts/create/` | Receive items on an ordered or partial order |
| `GET, POST /api/sales/` | List or create employee sales |
| `GET /api/customers/` | Business customers |
| `GET, POST /api/expenses/` | List or record expenses |
| `GET /api/expense-categories/` | Expense categories |
| `GET /api/finance-summary/` | Revenue and expense summary |
| `GET /api/dashboard/` | Dashboard metrics |
| `GET /api/notifications/` | Current recipient's notifications |
| `POST /api/notifications/<id>/read/` | Mark a notification read |
| `GET /api/audit-logs/` | Authorized audit records |
| `POST /api/ml/forecast/` | Demand forecast |
| `POST /api/assistant/ask/` | Ask a business question |
| `POST /api/employees/` | Create an authorized employee account |
| `POST /api/workspace-records/` | Create a supported workspace record |
| `POST /api/stock-adjustments/` | Set branch stock quantity |

Router detail endpoints are available for supported viewsets. Read-only resources do not accept arbitrary updates. Review the relevant serializer and role checks before integrating. The examples below use illustrative IDs that must be replaced with accessible records.

## Examples

Create a purchase request. The new order is a draft pending owner approval.

```json
{
  "branch": 1,
  "supplier": 2,
  "items": [{"product": 3, "quantity": 5, "unit_cost": "100.00"}]
}
```

Receive part of an approved order with `POST /api/goods-receipts/create/`.

```json
{
  "purchase_order": 7,
  "payment_method": "UNSPEC",
  "reference": "DELIVERY-001",
  "items": [{"purchase_order_item": 12, "quantity_received": 2}]
}
```

Create a sale with `POST /api/sales/` using an employee account. The assigned branch is determined server-side.

```json
{
  "items": [{"product": 3, "quantity": 1}],
  "discount_percent": "0.00",
  "points_redeemed": 0
}
```

Forecast with `POST /api/ml/forecast/`.

```json
{"branch_id": 1, "product_id": 3, "horizon": 7}
```

Ask the assistant with `POST /api/assistant/ask/`.

```json
{"business_id": 1, "question": "Which products need replenishment?"}
```

The workspace record endpoint accepts `kind` and a `record` object. Supported kinds are `product`, `supplier`, `category`, `customer` and `branch`. For product creation, include a branch, name, cost and selling prices. An omitted SKU is generated. Optional opening stock and reorder level are supported.

```json
{
  "kind": "product",
  "record": {"branch": 1, "name": "Safety sign", "cost_price": "100.00", "selling_price": "150.00", "initial_quantity": 20, "reorder_level": 5}
}
```

## Browser routes

| Path | Screen |
| --- | --- |
| `/`, `/login/`, `/register/` | Welcome, dashboard and account access |
| `/workspace/business/` | Business and team management |
| `/workspace/billing/` | Employee billing |
| `/workspace/inventory/`, `/workspace/barcodes/` | Stock and barcode tools |
| `/workspace/procurement/`, `/workspace/approvals/` | Purchasing and review |
| `/workspace/smart-reordering/` | Reorder suggestions |
| `/workspace/invoices/` | Invoice archive |
| `/workspace/invoices/<id>/pdf/` | Authorized PDF download |
| `/workspace/finance/`, `/workspace/profit-analytics/` | Expenses and profit estimates |
| `/workspace/branch-performance/` | Branch comparison |
| `/workspace/notifications/`, `/workspace/activity/` | Alerts and audit history |
| `/workspace/forecasting/`, `/workspace/assistant/` | Forecasts and AI questions |

## Error handling

Expect HTTP 400 for invalid inputs, 401 or 403 for authentication or permission failures, and 404 for missing or inaccessible records. Validation errors may be nested by field. Display the returned messages to the user and avoid exposing raw exception representations. A failed purchase or sale must be reviewed before retrying.
