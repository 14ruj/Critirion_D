# Budget Goal Planner: Criterion D working build

This is the first vertical slice of my IB Computer Science HL IA, a **Personal Budget and Savings Goal Planner**. The main user story is: *I want to set a savings target and deadline and see how much I need to save each month, based on my real income and spending.*

## Run

Requires Python 3.10 or newer. No external libraries are required.

```bash
python app.py
```

Open **http://127.0.0.1:8000** in a browser. The program saves data in `budget.sqlite3` beside the source code. Stop the server with Ctrl+C. The app is single-user and runs locally, with no account or bank connection.

Run automated tests:

```bash
python -m unittest discover -s tests -v
```

## Success criteria used

- **SC7:** Create a savings goal with a name, target, and deadline.
- **SC8:** Calculate required monthly savings, taking recorded contributions into account.
- **SC9:** Estimate whether the goal is achievable from recorded income and expenses.
- **SC10 (supporting):** Save transactions, goals, and contributions in SQLite so they remain after a restart.
- **SC1 (supporting):** Enter income and expenses needed for the SC9 calculation.

This milestone does not yet implement the full monthly budget or recurring-expense features.

## How the feature works

1. The browser submits a transaction form to the Python server. The server validates the amount, date, and category and inserts the record into `transactions`.
2. The user creates a goal with a target and future deadline. It is stored in `goals`.
3. The page reads monthly totals using a SQL `JOIN` between `transactions` and `categories`. Three recent completed months are used where available. If the user has no completed-month data, it uses the current month as an initial estimate.
4. `make_plan()` calculates the amount remaining after saved contributions, counts contribution months through the deadline, and rounds the required monthly savings up to the next cent.
5. To estimate affordability, newer months receive higher weights (1, 2, 3) and the weighted monthly surplus gets a 15% safety reduction. The estimate is compared with required savings. This is a projection, not a guarantee.
6. Adding a contribution creates a record in `contributions` and updates the required monthly amount. Pages re-query SQLite each time, so refreshing or restarting shows the latest results.

The project separates HTTP handling (`app.py`), persistence (`db.py`), savings calculations (`planner.py`), page rendering (`views.py`), and HTML/CSS (`templates/`, `static/`).

## Short demonstration outline

1. Start the app and show an empty goal list.
2. Record $1,200 of income and $850 of expenses dated last month.
3. Create an **Emergency fund** goal of $2,000 due in eight contribution months.
4. Show the required $250/month and the conservative projected surplus of $297.50/month (85% of $350).
5. Add a $400 contribution and show the new $200/month requirement.
6. Enter a negative or malformed amount and show that the record is rejected.
7. Stop and restart the app to demonstrate persistence, then show the automated tests.

Use a future deadline that leaves eight contribution months on the date of your demonstration. The number of months is calculated from the current date, not hard-coded.

## Database tables

`categories` is referenced by `transactions`. `goals` is referenced by `contributions`. Foreign keys, check constraints, and SQL joins are used for relational storage and summaries. All amounts are stored in integer cents.
