import customtkinter as ctk
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from datetime import datetime
from threading import Thread
from main import run_bot
from modules.apply import today_applications
from utils.storage import load_data, save_data_to_excel

ctk.set_appearance_mode("dark")

app = ctk.CTk()
app.title("Auto Apply Bot")
app.geometry("780x560")

status = ctk.CTkLabel(app, text="Status: Idle")
status.pack(pady=10)

control_frame = ctk.CTkFrame(app)
control_frame.pack(fill="x", padx=20, pady=(0, 10))

ctk.CTkLabel(control_frame, text="Filter Date:").grid(row=0, column=0, padx=(0, 10), pady=8, sticky="w")

date_entry = ctk.CTkEntry(control_frame, placeholder_text="YYYY-MM-DD")
date_entry.grid(row=0, column=1, padx=(0, 10), pady=8)

btn_filter = ctk.CTkButton(control_frame, text="Filter by Date", command=lambda: refresh_table(date_entry.get()))
btn_filter.grid(row=0, column=2, padx=(0, 10), pady=8)

btn_today = ctk.CTkButton(control_frame, text="Show Today Applications", command=lambda: show_today(date_entry))
btn_today.grid(row=0, column=3, padx=(0, 10), pady=8)

btn_export = ctk.CTkButton(control_frame, text="Export to Excel", command=lambda: export_to_excel(date_entry.get()))
btn_export.grid(row=0, column=4, padx=(0, 10), pady=8)

btn_start = ctk.CTkButton(control_frame, text="Start Bot", command=lambda: start_bot(status))
btn_start.grid(row=0, column=5, padx=(0, 10), pady=8)

columns = ("company", "link", "date", "time", "status")

table_frame = ctk.CTkFrame(app)
table_frame.pack(fill="both", expand=True, padx=20, pady=(0, 20))

tree_scroll = ttk.Scrollbar(table_frame)
tree_scroll.pack(side="right", fill="y")

table = ttk.Treeview(table_frame, columns=columns, show="headings", yscrollcommand=tree_scroll.set)
table.heading("company", text="Company")
table.heading("link", text="Link")
table.heading("date", text="Date")
table.heading("time", text="Time")
table.heading("status", text="Status")

table.column("company", width=180)
table.column("link", width=260)
table.column("date", width=90, anchor="center")
table.column("time", width=90, anchor="center")
table.column("status", width=100, anchor="center")

table.pack(fill="both", expand=True)
tree_scroll.config(command=table.yview)

def start_bot(status_label):
    status_label.configure(text="Status: Running...")
    Thread(target=run_bot).start()


def refresh_table(filter_date=""):
    for item in table.get_children():
        table.delete(item)

    data = load_data()
    if filter_date:
        data = [job for job in data if job.get("date") == filter_date]

    if not data:
        status.configure(text="Status: No records found.")
        return

    for job in data:
        table.insert(
            "",
            "end",
            values=(
                job.get("company", ""),
                job.get("link", ""),
                job.get("date", ""),
                job.get("time", ""),
                job.get("status", "applied")
            )
        )

    status.configure(text=f"Status: Loaded {len(data)} records.")


def show_today(entry_widget):
    today = datetime.now().strftime("%Y-%m-%d")
    entry_widget.delete(0, "end")
    entry_widget.insert(0, today)
    refresh_table(today)


def export_to_excel(filter_date=""):
    data = load_data()
    if filter_date:
        data = [job for job in data if job.get("date") == filter_date]

    if not data:
        messagebox.showinfo("Export", "No jobs to export.")
        return

    filepath = filedialog.asksaveasfilename(
        defaultextension=".xlsx",
        filetypes=[("Excel files", "*.xlsx")],
        initialfile=f"applied_jobs_{datetime.now().strftime('%Y%m%d')}.xlsx"
    )

    if not filepath:
        return

    save_data_to_excel(data, filepath)
    messagebox.showinfo("Export", f"Saved {len(data)} records to Excel.")

refresh_table()
app.mainloop()