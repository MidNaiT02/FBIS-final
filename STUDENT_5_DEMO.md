# Student 5 exam checklist — Shointay Aigerim

Use the freshly extracted project with the team's original synthetic data. This session uses a disposable database and backup folder.

1. Install dependencies with `python -m pip install -r requirements.txt`, run `python run_demo.py`, and open http://127.0.0.1:8000. Use the classroom demo accounts described in README.md.
2. Sign in as manager and open CRM. Show 7,500 customers, 1,296 New, 5,946 Regular and 258 VIP. Repeat buyers: 1,232. Valuable buyers: 624. Use the filters and search.
3. Open Customer 1520: cancelled order, zero delivered spending and New. Customer 007 has one delivered order (Regular). Customer 003 has two deliveries worth 29,700 KZT and is a repeat buyer. Customer 009 has three deliveries worth 140,100 KZT, plus VIP and valuable flags. Show individual order history, recent frequency and lifetime spending.
4. Sign out and register a new test customer with a fresh synthetic phone and username. Add any item, type LOYAL10 into the optional code field. The quote refuses the code and disables submission; remove it and show the full-price quote. Do not use real personal data.
5. Sign out. Sign in as the existing `customer` classroom account (Customer 001, four delivered orders). In Shop the eligible offer appears. Add two T-shirt Classic, XS / Black units. The 19,800 KZT subtotal receives 1,980 KZT off; total 17,820 KZT. Enter LOYAL10 once and verify the same amount. Enter a synthetic delivery address and place the order. My orders shows the saved code, amount and total. Pay with Test card or Test wallet; no real charge occurs.
6. Sign in as the assigned store or manager and mark the same paid order packed, shipped and delivered. Reopen CRM and search Customer 001: spending increases from 104,500 to 122,320 KZT; deliveries increase from four to five. A pending/paid but undelivered order never changes the segment or lifetime delivered spending.
7. Optional: as operator, use Customer 009's profile name and phone from CRM at New order, preview a 10% price, then change the name to verify the mismatch rejection.
8. Present only slide 5, CRM & Business Analysis, and explain the two estimates (team non-development envelope 1,150,000 KZT; full pilot including estimated paid development 5,950,000 KZT).
9. Stop the server with Ctrl+C. Restarting run_demo.py restores the baseline; the supplied database is not changed.

For the team's full sequencing, see DEMO_RUNBOOK.md. Historic profile examples come from the supplied simulation. Recent 365-day counts depend on server date. Do a local visual rehearsal before the defence.
