# Demo walkthrough

## Preparation

Use a disposable development or staging database. Create a developer superuser and register a business, or use an isolated sample business. Set up an owner, manager and employee with separate credentials. Seed data is optional. Keep credentials private and avoid real customer information.

## Suggested presentation

1. **Access** — Open the welcome page. Show registration and the sign-in character's password privacy animation. Explain the four roles.
2. **Business and team** — Sign in as owner. Show branches and managers, then demonstrate a team assignment.
3. **Inventory** — Add a product with opening stock and a reorder level. Assign a barcode and look it up by branch.
4. **Billing** — Sign in as the assigned employee. Scan or select a product, apply a discount and create an invoice. Download the PDF and show the reduced stock.
5. **Reordering** — Sign in as the manager. Review a suggestion and submit a purchase request with a supplier.
6. **Approval** — Sign in as owner. Approve the request. Explain that supplier confirmation occurs outside NEXORA.
7. **Receipt** — Record the quantities actually received. Show the updated stock and linked expense. Demonstrate a partial receipt if useful.
8. **Insights** — Open profit analytics, branch performance, notifications and the activity log. Explain the cost estimate and date filters.
9. **Intelligence** — If configured, show a forecast and ask the assistant a question. Explain the historical data requirement and external AI service.

## Demonstration boundaries

Use test records for transactions. No real supplier order or payment is sent. If the Gemini key or Redis worker is unavailable, explain the dependency and show the other workflows. Camera support varies by browser, so keep a typed SKU ready as a fallback.

## Expected outcomes

A completed bill reduces the assigned branch's inventory and produces a downloadable invoice. An approved purchase can receive goods. Each receipt increases stock and creates a linked expense. The owner sees scoped reports and approval updates. Audit records make these changes traceable.
