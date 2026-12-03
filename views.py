from html import escape
from pathlib import Path
from string import Template
import db
from planner import make_plan

PAGE = Template(Path(__file__).with_name("templates").joinpath("index.html").read_text(encoding="utf-8"))


def cash(cents):
    return f"{cents / 100:,.2f}"


def render_home(db_path, today, message="", is_error=False):
    categories = db.get_categories(db_path)
    goals = db.get_goals(db_path)
    transactions = db.recent_transactions(db_path)
    income, expense = db.month_totals(today.strftime("%Y-%m"), db_path)
    months = db.recent_months(today, db_path)

    options = "".join(
        f'<option value="{cat["id"]}">{escape(cat["name"])} ({cat["kind"]})</option>'
        for cat in categories
    )
    tx_html = '<ul class="tx-list">'
    for tx in transactions:
        sign = "+" if tx["kind"] == "income" else "−"
        color = "positive" if tx["kind"] == "income" else "negative"
        info = f'{escape(tx["entry_date"])} · {escape(tx["note"])}' if tx["note"] else escape(tx["entry_date"])
        tx_html += (
            f'<li><div><div class="tx-category">{escape(tx["category"])}</div>'
            f'<div class="tx-detail">{info}</div></div>'
            f'<strong class="{color}">{sign}${cash(tx["amount_cents"])}</strong></li>'
        )
    tx_html += "</ul>" if transactions else '<li class="empty">Add a transaction to get started.</li></ul>'

    cards = ""
    for goal in goals:
        plan = make_plan(goal, months, today)
        status_style = "bad" if plan["status"] in ("Estimated shortfall", "Deadline passed") else ""
        if plan["history_months"] == 0:
            note = "Enter transactions from previous months to calculate feasibility."
        else:
            note = f'Uses {plan["history_months"]} recorded month(s), with a 15% safety cushion.'
        cards += f'''
          <article class="goal">
            <h3>{escape(goal["name"])}</h3><p class="goal-meta">Target ${cash(goal["target_cents"])} · Due {escape(goal["deadline"])}</p>
            <div class="track"><div style="width:{plan["progress"]}%"></div></div>
            <div class="goal-stats"><div><p>Saved so far</p><strong>${cash(goal["saved_cents"])}</strong></div>
              <div><p>Needed each month</p><strong>${cash(plan["required_cents"])}</strong></div></div>
            <div class="goal-status {status_style}">{escape(plan["status"])} · Safe monthly estimate: ${cash(plan["safe_cents"])}</div>
            <p class="note">{note} {plan["months"]} contribution month(s) left.</p>
            <form class="mini-form" method="post" action="/goals/{goal["id"]}/contributions">
              <label>Add saved amount ($)<input name="amount" type="number" step="0.01" min="0.01" placeholder="100" required></label>
              <button type="submit">Add savings</button>
            </form>
          </article>'''
    if not cards:
        cards = '<div class="empty">No goals yet. Create one above to see your savings plan.</div>'

    flash = ""
    if message:
        tone = "error" if is_error else "ok"
        flash = f'<div class="flash {tone}" role="status">{escape(message)}</div>'

    return PAGE.substitute(
        today=today.isoformat(), month_label=today.strftime("%B %Y"),
        income=cash(income), expenses=cash(expense), balance=cash(income - expense),
        flash=flash, category_options=options, goals=cards, transactions=tx_html
    )
