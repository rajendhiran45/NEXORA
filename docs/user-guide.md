# User guide

## Accounts and access

Open the home page and choose **Sign in** or **Register as an owner**. Registration creates the business, its first branch and the owner account. Owners add team accounts from **Business & Team**. Use the password reset form there if an employee or manager forgets a password. Existing passwords cannot be displayed.

| Role | Main access |
| --- | --- |
| Developer | Django superuser with access across businesses for troubleshooting. Can review purchase requests. |
| Owner | Manages their business details, branches, managers and employees. Reviews purchases and business reports. |
| Branch manager | Manages assigned branches, stock and purchasing, and can assign employees within permitted branches. |
| Employee | Bills from their assigned home branch, views branch inventory and can look up barcodes. |

The sidebar reflects the current role. Server-side checks also restrict access. A developer or owner cannot create an employee bill through the employee-only billing flow. Use **Invoice PDFs** to review accessible invoices.

## Business and team

1. Open **Business & Team**. Review the branch cards, manager and employee lists.
2. Use **Add a branch** to create a location. Use **Create a team account** to set a username, temporary password, role and branch.
3. Assign an employee or change a branch manager using the relevant form. Each branch has one manager.
4. An owner can assign a manager as an employee. This removes that person's management access to all branches and assigns their employee home branch.
5. Owners can update company details, tax and loyalty settings, or reset team passwords. Share temporary credentials through a secure channel.

## Inventory and barcodes

1. Open **Inventory** and select **Product** to add a product to a branch. Enter prices, opening quantity and reorder threshold. SKU is the product's stock keeping code and can be generated automatically.
2. Use **Stock adjustment** to set the actual quantity and record a note. This sets the stock count rather than adding the entered quantity.
3. Open **Barcode Scanner**, choose a branch, and enter or scan a barcode or SKU. Owners and authorized managers can assign a barcode to an existing product. A barcode is unique within a business.
4. A USB scanner typically types the code and presses Enter. Camera scanning is available when the browser supports `BarcodeDetector`, the page is in a secure context and camera permission is granted. Manual entry remains available.

## Billing and invoices

1. Sign in as an employee assigned to a branch and open **Billing & Invoices**. The branch is selected from the account assignment.
2. Select products manually or scan a code. Repeated scans increase the quantity. Add a customer with a phone number when loyalty tracking is needed.
3. Enter quantities, a percentage discount and any loyalty points to redeem. Tax is calculated from business settings. Review the estimate.
4. Create the invoice. Stock is checked and deducted in the same transaction. Insufficient stock or points prevent creation.
5. Open the bill to print or download its PDF. **Invoice PDFs** lists accessible invoices for download.

## Purchasing and approvals

1. Add a supplier in **Purchasing**. Supplier details are maintained locally in NEXORA.
2. Create a purchase order with a branch, supplier, products, quantities and unit costs, or use **Smart Reordering**.
3. A new order is submitted to **Approval Center**. The owner approves or rejects it, optionally with a note. An approved order becomes ordered.
4. Record a goods receipt against the ordered or partially received purchase order. Enter the quantities actually received. Multiple items and partial deliveries are supported.
5. Stock increases and an inventory-purchase expense is recorded for the received amount. The selected payment method is a record of the entry, not proof of payment.

A supplier receives no automatic message. Approval and receipt rely on authorized users. Confirm deliveries, invoices and payment outside NEXORA until a supplier integration is implemented.

## Smart Reordering

Open **Smart Reordering** to review suggested quantities by branch. The calculation uses the last 30 days of units sold, a 7-day lead time, a 21-day coverage target and the configured minimum stock level. Pending and outstanding purchase quantities reduce the suggestion. Choose an existing supplier and review the quantity before requesting approval. The system rechecks the suggestion before creating the order.

## Reports and notifications

- **Profit Analytics** shows net sales, estimated cost of goods, operating expenses and estimated profit. Product margins are shown before invoice discounts and tax.
- **Branch Performance** compares accessible branches. Set a date range to narrow the report.
- **Notification Center** shows your branch-scoped alerts and approval updates. Filter unread alerts or mark an alert read. Low-stock alerts depend on the background worker.
- **Activity Log** shows recorded business actions. Technical HTTP requests are hidden by default and can be shown separately.
- **Demand Forecast** estimates future demand from historical sales. It requires at least 45 days in the model's history window. Forecasts do not place orders.
- **Business Assistant** answers questions using a business context sent to the configured Gemini service. Review the answer against your records.

Profit uses current product cost for historical units sold, so it is an estimate. Linked inventory purchases are excluded from operating expenses to avoid counting stock twice.
