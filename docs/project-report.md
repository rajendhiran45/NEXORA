# Project report

## Abstract

NEXORA is a web application for businesses operating multiple branches. It combines inventory, employee billing, purchasing, expense recording and operational reporting in a role-based workspace. The system provides estimates and recommendations using recorded data, while authorized people make operational decisions.

## Problem statement

Businesses often maintain separate spreadsheets for stock, bills and purchases. This makes it difficult to reconcile branch inventory, track approvals and understand performance. NEXORA brings these records into a shared database with branch-level access controls and an audit trail.

## Objectives

- Centralize business, branch and team records.
- Track stock movements and prevent billing beyond available inventory.
- Connect purchase approval and goods receipt to inventory and expenses.
- Provide downloadable invoices, barcode lookup and reorder suggestions.
- Present branch performance, estimated profit and demand forecasts.
- Record important actions and deliver operational notifications.

## Functional requirements

| ID | Requirement | Implementation |
| --- | --- | --- |
| F01 | Register and authenticate users | Django accounts, sessions and JWT endpoints |
| F02 | Restrict access by role and branch | Membership and branch access rules |
| F03 | Manage stock | Product catalog, branch inventory and movements |
| F04 | Create invoices | Employee billing, tax, discount, loyalty and PDF |
| F05 | Process purchases | Supplier, purchase order, approval and receipt |
| F06 | Track spending | Expense categories and linked receipt expenses |
| F07 | Support decisions | Reports, reorder suggestions, forecasts and AI questions |
| F08 | Trace actions | Audit logs and notifications |

## Nonfunctional considerations

- **Integrity** — Transactions and row locks protect stock updates on MySQL. Database constraints prevent duplicate branch stock and duplicate product codes within a business.
- **Security** — Django authentication, password hashing, CSRF protection and scoped views restrict access. Production hardening remains necessary.
- **Usability** — Role-specific navigation, responsive layouts, readable errors and keyboard input support daily workflows.
- **Maintainability** — Django applications separate domain responsibilities. Automated tests cover key workflows.
- **Availability** — The application depends on its database. Background alerts need Redis and Celery. AI answers depend on an external service.

## Data model

The [architecture guide](architecture.md) contains the relationship diagram and calculations. Key entities include Business, BusinessMember, Branch, Product, Inventory, StockMovement, Sale, SaleItem, Customer, Supplier, PurchaseOrder, PurchaseApproval, GoodsReceipt, Expense, Notification and AuditLog.

## Evaluation

Use the [testing guide](testing.md) to run automated and manual checks. Use the [demo walkthrough](demo.md) to demonstrate role transitions and the end-to-end stock lifecycle. Validate financial figures against source records and verify permissions with separate test accounts.

## Limitations and future scope

Supplier communications, verified supplier invoices, payment settlement and bank reconciliation are outside the current system. Profit uses current costs rather than historical cost layers. Forecasts and AI responses are advisory. Camera scanning depends on browser capabilities. Future work can include supplier portals, payment reconciliation, stock transfers and historical cost valuation.

## Conclusion

NEXORA provides a working MVP for branch-based operations and demonstrations. A production rollout requires security review, tested backups, deployment monitoring, operational training and accounting validation.
