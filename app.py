
import streamlit as st
import sqlite3
import pandas as pd
from datetime import date

# --------------------------------
# APP SETTINGS
# --------------------------------

st.set_page_config(
    page_title="Junaid EMI Tracker",
    page_icon="💰",
    layout="wide"
)

EMI = 4500
TENURE = 30
TOTAL_LOAN = EMI * TENURE

# --------------------------------
# DATABASE CONNECTION
# --------------------------------

conn = sqlite3.connect("junaid_emi.db")

conn.execute("""
CREATE TABLE IF NOT EXISTS payments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    month INTEGER NOT NULL,
    amount INTEGER NOT NULL,
    payment_date TEXT NOT NULL
)
""")

conn.commit()

# --------------------------------
# FIRST PAYMENT
# --------------------------------

count = conn.execute(
    "SELECT COUNT(*) FROM payments"
).fetchone()[0]

if count == 0:
    conn.execute("""
        INSERT INTO payments
        (month, amount, payment_date)
        VALUES (?, ?, ?)
    """, (1, 3000, str(date.today())))

    conn.commit()

# --------------------------------
# LOAD PAYMENT DATA
# --------------------------------

def get_payments():
    return pd.read_sql_query(
        "SELECT * FROM payments ORDER BY id DESC",
        conn
    )


df = get_payments()

total_paid = int(df["amount"].sum())
remaining_amount = TOTAL_LOAN - total_paid

# --------------------------------
# APP TITLE
# --------------------------------

st.title("💰 Junaid EMI Tracker")

st.subheader("MoneyView Loan Management")

st.caption(
    "Track monthly EMI payments, partial payments "
    "and remaining balances."
)

st.divider()

# --------------------------------
# DASHBOARD
# --------------------------------

st.header("📊 Loan Dashboard")

col1, col2, col3, col4 = st.columns(4)

col1.metric(
    "Monthly EMI",
    f"₹{EMI:,}"
)

col2.metric(
    "Total Repayment",
    f"₹{TOTAL_LOAN:,}"
)

col3.metric(
    "Total Paid",
    f"₹{total_paid:,}"
)

col4.metric(
    "Outstanding",
    f"₹{remaining_amount:,}"
)

# --------------------------------
# PAYMENT PROGRESS
# --------------------------------

progress = total_paid / TOTAL_LOAN

st.write("### Overall Payment Progress")

st.progress(min(progress, 1.0))

st.write(
    f"{progress * 100:.2f}% completed"
)

st.divider()

# --------------------------------
# ADD PAYMENT
# --------------------------------

st.header("➕ Add New Payment")

month = st.selectbox(
    "Select EMI Month",
    list(range(1, TENURE + 1))
)

month_paid = int(
    df[df["month"] == month]["amount"].sum()
)

month_balance = EMI - month_paid

st.write(f"Monthly EMI: ₹{EMI:,}")

st.write(f"Already Paid: ₹{month_paid:,}")

st.write(f"Remaining Balance: ₹{month_balance:,}")

if month_balance > 0:

    with st.form("payment_form"):

        amount = st.number_input(
            "Enter Amount Received (₹)",
            min_value=1,
            max_value=month_balance,
            value=min(500, month_balance),
            step=100
        )

        payment_date = st.date_input(
            "Payment Date",
            value=date.today()
        )

        submit = st.form_submit_button(
            "Save Payment"
        )

        if submit:

            conn.execute("""
                INSERT INTO payments
                (month, amount, payment_date)
                VALUES (?, ?, ?)
            """, (
                month,
                amount,
                str(payment_date)
            ))

            conn.commit()

            st.success(
                f"₹{amount:,} payment saved successfully!"
            )

            st.rerun()

else:

    st.success(
        "This month's EMI is fully paid!"
    )

st.divider()

# --------------------------------
# MONTHLY EMI HISTORY
# --------------------------------

st.header("📅 Monthly EMI History")

df = get_payments()

monthly_data = []

for m in range(1, TENURE + 1):

    paid = int(
        df[df["month"] == m]["amount"].sum()
    )

    balance = EMI - paid

    if paid >= EMI:
        status = "Paid"

    elif paid > 0:
        status = "Partial"

    else:
        status = "Pending"

    monthly_data.append({
        "Month": m,
        "EMI": EMI,
        "Paid": paid,
        "Balance": balance,
        "Status": status
    })

history = pd.DataFrame(monthly_data)

st.dataframe(
    history,
    use_container_width=True,
    hide_index=True
)

st.divider()

# --------------------------------
# PAYMENT TRANSACTIONS
# --------------------------------

st.header("💳 Payment Transactions")

df = get_payments()

if not df.empty:

    display_df = df.rename(columns={
        "id": "Payment ID",
        "month": "Month",
        "amount": "Amount Paid",
        "payment_date": "Payment Date"
    })

    st.dataframe(
        display_df,
        use_container_width=True,
        hide_index=True
    )

else:

    st.info("No payments recorded yet.")

# --------------------------------
# MONTHLY SUMMARY
# --------------------------------

st.divider()

st.header("📈 Final Loan Summary")

df = get_payments()

total_paid = int(df["amount"].sum())

total_balance = TOTAL_LOAN - total_paid

completed_months = sum(
    history["Status"] == "Paid"
)

partial_months = sum(
    history["Status"] == "Partial"
)

pending_months = sum(
    history["Status"] == "Pending"
)

c1, c2, c3 = st.columns(3)

c1.metric(
    "Fully Paid Months",
    completed_months
)

c2.metric(
    "Partially Paid Months",
    partial_months
)

c3.metric(
    "Pending Months",
    pending_months
)

st.write("### Remaining Loan Amount")

st.subheader(f"₹{total_balance:,}")

st.caption(
    "All payment records are stored in the local SQLite database."
)

conn.close()

