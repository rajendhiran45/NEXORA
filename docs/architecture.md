# Architecture

## Overview

```mermaid
flowchart LR
  B[Browser] --> D[Django views and templates]
  C[API client] --> R[REST Framework]
  D --> S[Domain services and serializers]
  R --> S
  S --> DB[(MySQL or SQLite)]
  S --> Q[Celery / Redis]
  Q --> DB
  D --> G[Gemini API when configured]
```

Django serves HTML and static assets in development. Browser requests use session authentication and CSRF protection. API clients may use JWT authentication. Business rules are implemented in serializers, services and role-scoped views. Database transactions protect stock changes and approval decisions.

## Project layout

| Path | Responsibility |
| --- | --- |
| `config/` | Settings, URL routing, workspace views, reporting and stock tools |
| `apps/accounts/` | User model and employee account API |
| `apps/businesses/` | Businesses, memberships and access rules |
| `apps/branches/` | Branches, assignments and role changes |
| `apps/inventory/` | Products, branch stock and movement records |
| `apps/sales/` | Customers, invoices, loyalty calculations and PDF generation |
| `apps/procurement/` | Suppliers, orders, approvals and goods receipts |
| `apps/finance/` | Expense categories, expenses and receipt expense linking |
| `apps/analytics/` | Dashboard summaries |
| `apps/forecasting/` | Random Forest demand estimates |
| `apps/ai_assistant/` | Authorized context building and Gemini requests |
| `apps/notifications/` | Recipient alerts and Celery tasks |
| `apps/audit_logs/` | Business events and HTTP request audit middleware |
| `templates/`, `static/` | HTML, CSS and browser JavaScript |

## Data relationships

```mermaid
erDiagram
  BUSINESS ||--o{ BUSINESS_MEMBER : has
  BUSINESS ||--o{ BRANCH : contains
  BUSINESS ||--o{ PRODUCT : catalogs
  BRANCH ||--o{ BRANCH_ASSIGNMENT : has
  BUSINESS_MEMBER ||--o{ BRANCH_ASSIGNMENT : assigned
  BRANCH ||--o{ INVENTORY : holds
  PRODUCT ||--o{ INVENTORY : stocked_as
  INVENTORY ||--o{ STOCK_MOVEMENT : records
  BRANCH ||--o{ SALE : issues
  SALE ||--o{ SALE_ITEM : contains
  BRANCH ||--o{ PURCHASE_ORDER : orders
  PURCHASE_ORDER ||--o{ PURCHASE_ORDER_ITEM : contains
  PURCHASE_ORDER ||--o| PURCHASE_APPROVAL : reviewed_by
  PURCHASE_ORDER ||--o{ GOODS_RECEIPT : receives
  GOODS_RECEIPT ||--o| EXPENSE : links
```

A product belongs to a business. Inventory is unique per branch and product. A business membership holds a role. A manager is associated with managed branches; employee billing resolves a single assigned branch. Superusers can access all businesses. Ordinary access uses the user's primary active membership.

## Workflows and calculations

- **Billing** locks stock rows, validates quantities and customer loyalty, calculates discounts, redemption and tax, writes sale items, decrements stock and records movements. Invoice totals are stored on the sale.
- **Purchasing** creates a draft and a pending approval. Approval changes the order to ordered, rejection cancels it. Goods receipts lock the order, validate remaining quantities, increase stock and create a linked expense for each receipt. Partial receipts remain possible.
- **Reordering** calculates daily demand as units sold in the last 30 days divided by 30. The trigger is the greater of the reorder level and seven days of demand rounded up. The target is the greater of twice the reorder level and 21 days of demand rounded up. Suggested quantity subtracts available stock and outstanding order quantities from the target when the trigger is reached.
- **Profit** uses sale subtotals less invoice discounts and loyalty discounts, excluding tax. Estimated cost is units sold times current product cost. Operating expenses exclude linked receipt expenses and the Inventory purchases category. Estimated profit subtracts estimated cost and operating expenses from net sales. Changing product cost can change historical estimates.
- **Forecasting** uses up to 180 days of daily sales, lagged values, a seven-day average and calendar features. At least 45 daily observations are required. Results are estimates.
- **Notifications** include purchase approval events and low-stock alerts. A Celery task creates low-stock notifications for relevant users and avoids duplicate unread alerts for the same stock.
- **Audit** records business actions and request metadata. Request entries contain method, path and status, without request bodies. The activity page hides technical requests by default.

## Integration boundaries

Supplier contact details are local records. Approval does not transmit an order, verify a supplier invoice or transfer money. Payment methods on receipts are descriptive. PDF invoices are generated locally with ReportLab. The barcode camera relies on the browser's `BarcodeDetector` API; USB scanners and manual codes are alternatives. Gemini receives the question and selected business context when the assistant is used. Review data handling before enabling it for real businesses.
