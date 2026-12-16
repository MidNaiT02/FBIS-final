# E-commerce and User Roles Lead

I was responsible for the customer experience and access control. My work focused on completing the customer journey and securing access to the system.

## Online store
- Product catalogue with separate size and colour selection and stock status
- Search by name or category
- Filters by category, size, colour and maximum price
- Shopping cart: add, remove and update quantities
- Checkout with customer and delivery information
- Simulated payment (no real money is charged)
- Order tracking: placed, packed, shipped, delivered, refreshed every 10 seconds
- Layout adjustments for phones

## Accounts and roles
| Role | Access |
|---|---|
| Customer | Browse, purchase and track orders |
| Staff (operator and store accounts) | Orders and operational tasks |
| Manager | Management and analytics screens |

- Registration, login and logout
- Role-based navigation and server-side permission checks
- Customer passwords stored as salted hashes
- Sessions expire after 8 hours; login locks temporarily after 5 failed attempts

## Security fixes
- Removed the pre-filled manager password from the login form
- Stopped registration from claiming an existing customer's phone number
- Fixed script injection through customer names on the CRM screen
- Stopped customers from viewing stock levels for all stores

## Files changed
- `static/index.html`: customer interface
- `app.py`: customer and authentication endpoints
- `test_app.py`: access control and logout tests

## Testing
- All 12 automated tests passed.
- Registration, search, cart, payment, tracking and logout were run in a simulated 375 px phone browser.

## Integration with teammates
- **Abilkaiyr:** product and customer data
- **Alibek:** order status and fulfilment
- **Aigerim:** promotions and discounts
- **Abdulaziz:** product recommendations are not integrated into the store

## Known limitations
- Staff and manager passwords are fixed demo values.
- Sessions are lost when the server restarts.
- Customers who already exist by phone number cannot register online by themselves.

## Exam presentation

Dastan owns slide 3, E-commerce & User Roles. Present at 1:20–2:00; demonstrate the mobile shopping and payment flow at 3:30–4:45, then show delivered tracking at 7:00–7:30. See DEMO_RUNBOOK.md.
