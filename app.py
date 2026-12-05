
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
DB_NAME = "junaid_emi.db"

# --------------------------------
# DATABASE
# --------------------------------

conn = sqlite3.connect(DB_NAME)

conn.execute("""
CREATE TABLE IF NOT EXISTS payments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    month INTEGER NOT NULL,
    amount INTEGER NOT NULL,
    payment_date TEXT NOT NULL
)
""")
conn.commit()


def get_payments():
    return pd.read_sql_query(
        "SELECT * FROM payments ORDER BY id DESC",
        conn
    )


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
# APP TITLE
# --------------------------------

st.title("💰 Junaid EMI Tracker")
st.subheader("MoneyView Loan Management")

st.caption("Manage your EMI payments, balances and transactions.")

st.divider()

df = get_payments()

total_paid = int(df["amount"].sum())
remaining_amount = max(0, TOTAL_LOAN - total_paid)

# --------------------------------
# DASHBOARD
# --------------------------------

st.header("📊 Loan Dashboard")

col1, col2, col3, col4 = st.columns(4)

col1.metric("Monthly EMI", f"₹{EMI:,}")
col2.metric("Total Repayment", f"₹{TOTAL_LOAN:,}")
col3.metric("Total Paid", f"₹{total_paid:,}")
col4.metric("Outstanding", f"₹{remaining_amount:,}")

progress = min(total_paid / TOTAL_LOAN, 1.0)

st.write("### Overall Payment Progress")
st.progress(progress)
st.write(f"{progress * 100:.2f}% completed")

st.divider()

# --------------------------------
# ADD PAYMENT
# --------------------------------

st.header("➕ Add New Payment")

month = st.selectbox(
    "Select EMI Month",
    list(range(1, TENURE + 1)),
    key="add_month"
)

month_paid = int(
    df[df["month"] == month]["amount"].sum()
)

month_balance = EMI - month_paid

st.write(f"Monthly EMI: ₹{EMI:,}")
st.write(f"Already Paid: ₹{month_paid:,}")
st.write(f"Remaining Balance: ₹{max(0, month_balance):,}")

if month_balance > 0:

    with st.form("payment_form"):

        amount = st.number_input(
            "Enter Amount (₹)",
            min_value=1,
            max_value=month_balance,
            value=min(500, month_balance),
            step=100
        )

        payment_date = st.date_input(
            "Payment Date",
            value=date.today()
        )

        submit = st.form_submit_button("Save Payment")

        if submit:
            conn.execute("""
                INSERT INTO payments
                (month, amount, payment_date)
                VALUES (?, ?, ?)
            """, (month, amount, str(payment_date)))

            conn.commit()
            st.success("Payment saved successfully!")
            st.rerun()

else:
    st.success("This month's EMI is fully paid!")


st.divider()

# --------------------------------
# EDIT PAYMENT
# --------------------------------

st.header("✏️ Edit Payment")

df = get_payments()

if not df.empty:

    payment_ids = df["id"].astype(int).tolist()

    selected_id = st.selectbox(
        "Select Payment to Edit",
        payment_ids,
        format_func=lambda x: (
            f"Payment #{x} | "
            f"Month {int(df[df['id'] == x].iloc[0]['month'])} | "
            f"₹{int(df[df['id'] == x].iloc[0]['amount']):,}"
        )
    )

    selected_payment = df[df["id"] == selected_id].iloc[0]

    with st.form("edit_payment_form"):

        edit_month = st.selectbox(
            "Change EMI Month",
            list(range(1, TENURE + 1)),
            index=int(selected_payment["month"]) - 1
        )

        edit_amount = st.number_input(
            "Change Payment Amount (₹)",
            min_value=1,
            value=int(selected_payment["amount"]),
            step=100
        )

        edit_date = st.date_input(
            "Change Payment Date",
            value=date.fromisoformat(
                selected_payment["payment_date"]
            )
        )

        update = st.form_submit_button("Update Payment")

        if update:

            other_paid = int(
                df[
                    (df["month"] == edit_month) &
                    (df["id"] != selected_id)
                ]["amount"].sum()
            )

            if other_paid + edit_amount > EMI:
                st.error(
                    f"Cannot save. Month {edit_month} "
                    f"would exceed ₹{EMI:,}."
                )
            else:
                conn.execute("""
                    UPDATE payments
                    SET month = ?, amount = ?, payment_date = ?
                    WHERE id = ?
                """, (
                    edit_month,
                    edit_amount,
                    str(edit_date),
                    selected_id
                ))

                conn.commit()
                st.success("Payment updated successfully!")
                st.rerun()

else:
    st.info("No payments available to edit.")


st.divider()

# --------------------------------
# DELETE PAYMENT
# --------------------------------

st.header("🗑️ Delete Payment")

df = get_payments()

if not df.empty:

    delete_id = st.selectbox(
        "Select Payment to Delete",
        df["id"].astype(int).tolist(),
        format_func=lambda x: (
            f"Payment #{x} | "
            f"Month {int(df[df['id'] == x].iloc[0]['month'])} | "
            f"₹{int(df[df['id'] == x].iloc[0]['amount']):,}"
        ),
        key="delete_payment"
    )

    delete_record = df[df["id"] == delete_id].iloc[0]

    st.warning(
        f"You selected ₹{int(delete_record['amount']):,} "
        f"for Month {int(delete_record['month'])}."
    )

    with st.form("delete_payment_form"):

        confirm = st.checkbox(
            "I confirm that I want to delete this payment."
        )

        delete = st.form_submit_button("Delete Payment")

        if delete:

            if confirm:
                conn.execute(
                    "DELETE FROM payments WHERE id = ?",
                    (delete_id,)
                )
                conn.commit()

                st.success("Payment deleted successfully!")
                st.rerun()
            else:
                st.error("Please confirm before deleting.")

else:
    st.info("No payments available to delete.")


st.divider()

# --------------------------------
# MONTHLY EMI HISTORY
# --------------------------------

st.header("📅 Monthly EMI History")

df = get_payments()

monthly_data = []

for m in range(1, TENURE + 1):

    paid = int(df[df["month"] == m]["amount"].sum())
    balance = max(0, EMI - paid)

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
    width="stretch",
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
        width="stretch",
        hide_index=True
    )

else:
    st.info("No payments recorded yet.")


st.divider()

# --------------------------------
# FINAL SUMMARY
# --------------------------------

st.header("📈 Final Loan Summary")

total_paid = int(df["amount"].sum())
total_balance = max(0, TOTAL_LOAN - total_paid)

completed = sum(history["Status"] == "Paid")
partial = sum(history["Status"] == "Partial")
pending = sum(history["Status"] == "Pending")

c1, c2, c3 = st.columns(3)

c1.metric("Fully Paid Months", completed)
c2.metric("Partially Paid Months", partial)
c3.metric("Pending Months", pending)

st.write("### Remaining Loan Amount")
st.subheader(f"₹{total_balance:,}")

st.caption("Junaid EMI Tracker")

conn.close()

