
import streamlit as st
import sqlite3
import pandas as pd
from datetime import date

# ==========================================
# APP SETTINGS
# ==========================================

st.set_page_config(
    page_title="EMI",
    page_icon="💰",
    layout="wide"
)

DB = "emi_tracker.db"

OWNER_CODE = "1234"
USER_CODE = "5678"

DEFAULT_LOANS = [
    ("MoneyView", 4500, 30),
    ("Navi", 2200, 18),
    ("MPocket 1450", 1450, 6),
    ("MPocket 950", 950, 12)
]

# ==========================================
# DATABASE CONNECTION
# ==========================================

def connect():
    return sqlite3.connect(DB)

# ==========================================
# DATABASE SETUP
# ==========================================

def setup_database():

    with connect() as conn:

        conn.execute("""
            CREATE TABLE IF NOT EXISTS loans (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                emi INTEGER NOT NULL,
                tenure INTEGER NOT NULL,
                start_date TEXT DEFAULT ''
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS installments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                loan_id INTEGER NOT NULL,
                month TEXT NOT NULL,
                due_amount INTEGER NOT NULL,
                UNIQUE(loan_id, month)
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS payments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                installment_id INTEGER NOT NULL,
                amount INTEGER NOT NULL,
                paid_date TEXT NOT NULL,
                note TEXT DEFAULT ''
            )
        """)

        count = conn.execute(
            "SELECT COUNT(*) FROM loans"
        ).fetchone()[0]

        if count == 0:

            for name, emi, tenure in DEFAULT_LOANS:

                cur = conn.execute("""
                    INSERT INTO loans
                    (name, emi, tenure, start_date)
                    VALUES (?, ?, ?, ?)
                """, (name, emi, tenure, ""))

                loan_id = cur.lastrowid

                for number in range(1, tenure + 1):

                    conn.execute("""
                        INSERT INTO installments
                        (loan_id, month, due_amount)
                        VALUES (?, ?, ?)
                    """, (loan_id, str(number), emi))

        # Convert old calendar month labels
        # into installment numbers.

        all_installments = conn.execute("""
            SELECT id, loan_id, month
            FROM installments
            ORDER BY loan_id, month
        """).fetchall()

        loan_groups = {}

        for inst_id, loan_id, month in all_installments:
            loan_groups.setdefault(loan_id, []).append(
                (inst_id, str(month))
            )

        for loan_id, items in loan_groups.items():

            if any(not month.isdigit() for _, month in items):

                for inst_id, old_month in items:

                    conn.execute("""
                        UPDATE installments
                        SET month = ?
                        WHERE id = ?
                    """, (f"old_{inst_id}", inst_id))

                for number, (inst_id, old_month) in enumerate(
                    sorted(items, key=lambda x: x[1]), start=1
                ):

                    conn.execute("""
                        UPDATE installments
                        SET month = ?
                        WHERE id = ?
                    """, (str(number), inst_id))

        # Ensure all scheduled installments exist.

        loans = conn.execute("""
            SELECT id, emi, tenure
            FROM loans
        """).fetchall()

        for loan_id, emi, tenure in loans:

            for number in range(1, tenure + 1):

                conn.execute("""
                    INSERT OR IGNORE INTO installments
                    (loan_id, month, due_amount)
                    VALUES (?, ?, ?)
                """, (loan_id, str(number), emi))


setup_database()

# ==========================================
# LOGIN SYSTEM
# ==========================================

if "logged_in" not in st.session_state:
    st.session_state.logged_in = False

if "role" not in st.session_state:
    st.session_state.role = ""

if not st.session_state.logged_in:

    st.title("💰 EMI TRACKER")
    st.subheader("Login to continue")

    code = st.text_input(
        "Enter Login Code",
        type="password"
    )

    if st.button("Login", type="primary"):

        if code == OWNER_CODE:

            st.session_state.logged_in = True
            st.session_state.role = "owner"
            st.rerun()

        elif code == USER_CODE:

            st.session_state.logged_in = True
            st.session_state.role = "user"
            st.rerun()

        else:
            st.error("Incorrect Login Code")

    st.caption("Owner: Full Access | User: View Only")

    st.stop()

owner_only = st.session_state.role == "owner"

# ==========================================
# HEADER
# ==========================================

st.title("💰 EMI TRACKER")
st.caption("Personal Loan Payment Management")

st.sidebar.write(
    f"Logged in as: **{st.session_state.role.title()}**"
)

if st.sidebar.button("Logout"):

    st.session_state.logged_in = False
    st.session_state.role = ""

    st.rerun()

# ==========================================
# LOAD LOANS
# ==========================================

with connect() as conn:

    loans = pd.read_sql_query("""
        SELECT *
        FROM loans
        ORDER BY id
    """, conn)

if loans.empty:

    st.error("No loans available.")
    st.stop()

st.subheader("Select Loan")

loan_options = {
    f"{int(row.id)}. {row['name']}": int(row.id)
    for _, row in loans.iterrows()
}

selected = st.selectbox(
    "Choose loan",
    list(loan_options.keys())
)

loan_id = loan_options[selected]

loan = loans[loans.id == loan_id].iloc[0]

# ==========================================
# GET INSTALLMENTS
# ==========================================

def get_installments():

    with connect() as conn:

        data = pd.read_sql_query("""
            SELECT
                i.id,
                i.month,
                i.due_amount,
                COALESCE(SUM(p.amount), 0) AS paid

            FROM installments i

            LEFT JOIN payments p
                ON i.id = p.installment_id

            WHERE i.loan_id = ?

            GROUP BY i.id

            ORDER BY CAST(i.month AS INTEGER)

        """, conn, params=(loan_id,))

    data["month"] = data["month"].astype(int)

    data["balance"] = (
        data["due_amount"] - data["paid"]
    ).clip(lower=0)

    data["status"] = data.apply(
        lambda r:
            "Paid" if r.balance == 0
            else "Partial" if r.paid > 0
            else "Pending",
        axis=1
    )

    return data


rows = get_installments()

# ==========================================
# DASHBOARD
# ==========================================

st.header(loan["name"])

total_due = int(rows.due_amount.sum())
total_paid = int(rows.paid.sum())
total_balance = int(rows.balance.sum())

paid_count = int(
    (rows.status == "Paid").sum()
)

partial_count = int(
    (rows.status == "Partial").sum()
)

pending_count = int(
    (rows.status == "Pending").sum()
)

c1, c2, c3, c4 = st.columns(4)

c1.metric(
    "Monthly EMI",
    f"₹{int(loan.emi):,}"
)

c2.metric(
    "Total Paid",
    f"₹{total_paid:,}"
)

c3.metric(
    "Remaining",
    f"₹{total_balance:,}"
)

c4.metric(
    "EMI Cleared",
    f"{paid_count}/{len(rows)}"
)

if total_due > 0:

    st.progress(
        min(total_paid / total_due, 1.0)
    )

c1, c2, c3 = st.columns(3)

c1.metric("Paid", paid_count)
c2.metric("Partial", partial_count)
c3.metric("Pending", pending_count)

# ==========================================
# ADD PAYMENT - OWNER ONLY
# ==========================================

if owner_only:

    st.divider()
    st.subheader("➕ Add Payment")

    pending_rows = rows[rows.balance > 0]

    if not pending_rows.empty:

        month_options = {
            f"Month {int(r.month)} | Balance ₹{int(r.balance):,}":
            int(r.id)
            for _, r in pending_rows.iterrows()
        }

        with st.form("add_payment_form"):

            selected_month = st.selectbox(
                "Select EMI installment",
                list(month_options.keys())
            )

            installment_id = month_options[selected_month]

            balance = int(
                pending_rows[
                    pending_rows.id == installment_id
                ].iloc[0].balance
            )

            st.info(
                f"Pending amount: ₹{balance:,}"
            )

            amount = st.number_input(
                "Payment Amount (₹)",
                min_value=1,
                max_value=balance,
                value=balance,
                step=100
            )

            note = st.text_input(
                "Payment Note (Optional)"
            )

            submit = st.form_submit_button(
                "Save Payment",
                type="primary"
            )

            if submit:

                with connect() as conn:

                    conn.execute("""
                        INSERT INTO payments
                        (installment_id, amount, paid_date, note)
                        VALUES (?, ?, ?, ?)
                    """, (
                        installment_id,
                        int(amount),
                        date.today().isoformat(),
                        note
                    ))

                st.success("Payment saved successfully!")

                st.rerun()

    else:

        st.success("All installments are cleared!")

# ==========================================
# MONTHLY EMI STATUS
# ==========================================

st.divider()
st.subheader("📅 Monthly EMI Status")

display = rows[
    ["month", "due_amount", "paid", "balance", "status"]
].copy()

display["month"] = display["month"].apply(
    lambda x: f"Month {x}"
)

display = display.rename(columns={
    "month": "EMI Number",
    "due_amount": "EMI Amount",
    "paid": "Paid Amount",
    "balance": "Balance",
    "status": "Status"
})

st.dataframe(
    display,
    use_container_width=True,
    hide_index=True
)

# ==========================================
# PAYMENT HISTORY
# ==========================================

st.divider()
st.subheader("💳 Payment History")

with connect() as conn:

    payments = pd.read_sql_query("""
        SELECT
            p.id,
            i.month,
            p.amount,
            p.paid_date,
            p.note

        FROM payments p

        JOIN installments i
            ON p.installment_id = i.id

        WHERE i.loan_id = ?

        ORDER BY p.id DESC

    """, conn, params=(loan_id,))

if payments.empty:

    st.info("No payments recorded.")

else:

    history = payments.copy()

    history["month"] = history["month"].apply(
        lambda x: f"Month {x}"
    )

    history = history.rename(columns={
        "id": "Payment ID",
        "month": "EMI Number",
        "amount": "Amount",
        "paid_date": "Payment Date",
        "note": "Note"
    })

    st.dataframe(
        history,
        use_container_width=True,
        hide_index=True
    )

# ==========================================
# EDIT / DELETE PAYMENT - OWNER ONLY
# ==========================================

if owner_only and not payments.empty:

    st.divider()
    st.subheader("✏️ Manage Payments")

    payment_options = {
        f"Payment #{int(r.id)} | Month {int(r.month)} | ₹{int(r.amount)}":
        int(r.id)
        for _, r in payments.iterrows()
    }

    chosen_payment = st.selectbox(
        "Select payment",
        list(payment_options.keys())
    )

    payment_id = payment_options[chosen_payment]

    selected_payment = payments[
        payments.id == payment_id
    ].iloc[0]

    # EDIT PAYMENT

    with st.expander("✏️ Edit Payment"):

        with st.form("edit_payment_form"):

            new_amount = st.number_input(
                "New Payment Amount",
                min_value=1,
                value=int(selected_payment.amount),
                step=100
            )

            new_note = st.text_input(
                "Update Note",
                value=str(selected_payment.note or "")
            )

            update = st.form_submit_button(
                "Update Payment"
            )

            if update:

                with connect() as conn:

                    conn.execute("""
                        UPDATE payments
                        SET amount = ?,
                            note = ?
                        WHERE id = ?
                    """, (
                        int(new_amount),
                        new_note,
                        payment_id
                    ))

                st.success("Payment updated!")

                st.rerun()

    # DELETE PAYMENT

    with st.expander("🗑️ Delete Payment"):

        confirm = st.checkbox(
            "Confirm payment deletion",
            key="delete_payment_confirm"
        )

        if st.button(
            "Delete Payment",
            disabled=not confirm
        ):

            with connect() as conn:

                conn.execute("""
                    DELETE FROM payments
                    WHERE id = ?
                """, (payment_id,))

            st.success("Payment deleted!")

            st.rerun()

# ==========================================
# UPDATE MONTHLY EMI - OWNER ONLY
# ==========================================

if owner_only:

    st.divider()

    with st.expander("⚙️ Update Monthly EMI / Tenure"):

        st.write(
            "Change EMI amount and total installments."
        )

        with st.form("emi_update_form"):

            new_emi = st.number_input(
                "New Monthly EMI (₹)",
                min_value=1,
                value=int(loan.emi),
                step=100
            )

            new_tenure = st.number_input(
                "New Total Tenure",
                min_value=1,
                max_value=600,
                value=int(loan.tenure),
                step=1
            )

            effective_month = st.number_input(
                "Apply new EMI from installment number",
                min_value=1,
                max_value=600,
                value=1,
                step=1
            )

            save_settings = st.form_submit_button(
                "Save EMI Update",
                type="primary"
            )

            if save_settings:

                with connect() as conn:

                    conn.execute("""
                        UPDATE loans
                        SET emi = ?,
                            tenure = ?
                        WHERE id = ?
                    """, (
                        int(new_emi),
                        int(new_tenure),
                        loan_id
                    ))

                    # Update future installments
                    # only when they have no payments.

                    future = conn.execute("""
                        SELECT id, month
                        FROM installments
                        WHERE loan_id = ?
                        AND CAST(month AS INTEGER) >= ?
                    """, (
                        loan_id,
                        int(effective_month)
                    )).fetchall()

                    for inst_id, number in future:

                        paid = conn.execute("""
                            SELECT COALESCE(SUM(amount), 0)
                            FROM payments
                            WHERE installment_id = ?
                        """, (inst_id,)).fetchone()[0]

                        if paid == 0:

                            conn.execute("""
                                UPDATE installments
                                SET due_amount = ?
                                WHERE id = ?
                            """, (
                                int(new_emi),
                                inst_id
                            ))

                    # Create additional installments.

                    for number in range(1, int(new_tenure) + 1):

                        conn.execute("""
                            INSERT OR IGNORE INTO installments
                            (loan_id, month, due_amount)
                            VALUES (?, ?, ?)
                        """, (
                            loan_id,
                            str(number),
                            int(new_emi)
                        ))

                    # Remove unpaid installments
                    # beyond the new tenure.

                    conn.execute("""
                        DELETE FROM installments
                        WHERE loan_id = ?
                        AND CAST(month AS INTEGER) > ?
                        AND id NOT IN (
                            SELECT installment_id FROM payments
                        )
                    """, (
                        loan_id,
                        int(new_tenure)
                    ))

                st.success("EMI settings updated!")

                st.rerun()

# ==========================================
# FOOTER
# ==========================================

st.divider()

if owner_only:
    st.caption("EMI Tracker | Owner Dashboard")
else:
    st.caption("EMI Tracker | View Only")
