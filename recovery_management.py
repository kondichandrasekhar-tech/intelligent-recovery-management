"""Intelligent Recovery Management System (loan recovery)
Run: python recovery_management.py
"""
import sqlite3
import tkinter as tk
from tkinter import ttk, messagebox

# ---------- Database ----------
db = sqlite3.connect("recovery.db")
db.execute("""CREATE TABLE IF NOT EXISTS borrowers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    phone TEXT NOT NULL,
    loan REAL NOT NULL,
    paid REAL NOT NULL,
    overdue_days INTEGER NOT NULL)""")
db.commit()


# ---------- Intelligent logic ----------
def analyse(loan, paid, days):
    """Return (risk score 0-100, risk level, suggested action)."""
    balance = loan - paid
    if balance <= 0:
        return 0, "Closed", "No action needed"
    # 60% weight on delay, 40% on unpaid share of the loan
    score = round(min(days, 180) / 180 * 60 + balance / loan * 40)
    if days == 0:
        return score, "Regular", "No follow-up needed"
    if score < 35:
        return score, "Low", "Send SMS / email reminder"
    if score < 65:
        return score, "Medium", "Phone call and offer payment plan"
    return score, "High", "Escalate: formal notice and manager review"


# ---------- Actions ----------
def add_borrower():
    try:
        name = entries["Name"].get().strip()
        phone = entries["Phone"].get().strip()
        loan = float(entries["Loan Amount"].get())
        paid = float(entries["Amount Paid"].get())
        days = int(entries["Overdue Days"].get())
        if not name or not phone or not (0 <= paid <= loan) or loan <= 0 or days < 0:
            raise ValueError
    except ValueError:
        messagebox.showerror("Invalid input", "Please fill all fields with valid values.")
        return
    db.execute("INSERT INTO borrowers (name, phone, loan, paid, overdue_days) "
               "VALUES (?, ?, ?, ?, ?)", (name, phone, loan, paid, days))
    db.commit()
    for e in entries.values():
        e.delete(0, tk.END)
    refresh()


def selected_id():
    sel = table.selection()
    if not sel:
        messagebox.showinfo("Select", "Please select a borrower first.")
        return None
    return table.item(sel[0])["values"][0]


def record_payment():
    bid = selected_id()
    if bid is None:
        return
    try:
        amount = float(pay_entry.get())
        loan, paid = db.execute("SELECT loan, paid FROM borrowers WHERE id=?",
                                (bid,)).fetchone()
        if not 0 < amount <= loan - paid:
            raise ValueError
    except ValueError:
        messagebox.showerror("Invalid", "Enter an amount up to the pending balance.")
        return
    db.execute("UPDATE borrowers SET paid = paid + ? WHERE id=?", (amount, bid))
    db.commit()
    pay_entry.delete(0, tk.END)
    refresh()


def delete_borrower():
    bid = selected_id()
    if bid is not None and messagebox.askyesno("Confirm", "Delete this record?"):
        db.execute("DELETE FROM borrowers WHERE id=?", (bid,))
        db.commit()
        refresh()


def refresh():
    table.delete(*table.get_children())
    rows = []
    for bid, name, phone, loan, paid, days in db.execute("SELECT * FROM borrowers"):
        score, level, action = analyse(loan, paid, days)
        rows.append((bid, name, phone, loan, paid, loan - paid, days, score, level, action))
    rows.sort(key=lambda r: r[7], reverse=True)  # highest risk first
    for r in rows:
        table.insert("", tk.END, values=r, tags=(r[8],))
    pending = sum(r[5] for r in rows)
    recovered = sum(r[4] for r in rows)
    high = sum(r[8] == "High" for r in rows)
    summary.config(text=f"Borrowers: {len(rows)}   Recovered: {recovered:,.2f}   "
                        f"Pending: {pending:,.2f}   High risk: {high}")


# ---------- User interface ----------
root = tk.Tk()
root.title("Intelligent Recovery Management")
root.geometry("1100x550")

form = ttk.LabelFrame(root, text="Add Borrower", padding=10)
form.pack(fill="x", padx=10, pady=5)
entries = {}
for i, label in enumerate(["Name", "Phone", "Loan Amount", "Amount Paid", "Overdue Days"]):
    ttk.Label(form, text=label).grid(row=0, column=i, sticky="w", padx=5)
    entries[label] = ttk.Entry(form, width=18)
    entries[label].grid(row=1, column=i, padx=5)
ttk.Button(form, text="Add", command=add_borrower).grid(row=1, column=5, padx=10)

cols = ["ID", "Name", "Phone", "Loan", "Paid", "Balance", "Days", "Score", "Risk",
        "Suggested Action"]
table = ttk.Treeview(root, columns=cols, show="headings")
for c in cols:
    table.heading(c, text=c)
    table.column(c, width=280 if c == "Suggested Action" else 85)
table.pack(fill="both", expand=True, padx=10, pady=5)
table.tag_configure("High", background="#f8c9c9", foreground="black")
table.tag_configure("Medium", background="#fbe7b0", foreground="black")

bar = ttk.Frame(root, padding=10)
bar.pack(fill="x")
ttk.Label(bar, text="Payment amount:").pack(side="left")
pay_entry = ttk.Entry(bar, width=15)
pay_entry.pack(side="left", padx=5)
ttk.Button(bar, text="Record Payment", command=record_payment).pack(side="left", padx=5)
ttk.Button(bar, text="Delete", command=delete_borrower).pack(side="left", padx=5)
summary = ttk.Label(bar)
summary.pack(side="right")

refresh()
root.mainloop()
db.close()
