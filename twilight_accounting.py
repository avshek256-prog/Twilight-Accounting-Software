"""
Twilight Frames Accounting — Starter v1
Python 3 + Tkinter + SQLite; no GST, no inventory.
Run: python twilight_accounting.py
"""
import sqlite3
import tkinter as tk
from tkinter import ttk, messagebox
from datetime import date
from pathlib import Path
import csv

DB_PATH = Path(__file__).with_name("twilight_accounting.db")
GREEN = "#171719"       # near-black base
GREEN2 = "#F05A45"      # vivid red accent
GREEN3 = "#3A3A40"
BG = "#151518"          # dark workspace
PANEL = "#222228"
FIELD = "#101014"
WHITE = "#FFFFFF"
INK = "#F4F4F6"
MINT = "#B8BBC4"
CARD_COLORS = ["#F28C28", "#3678E5", "#28A745", "#F2C230", "#D94C79", "#6B5BD2"]

def db():
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys=ON")
    return con

def init_db():
    with db() as con:
        con.executescript("""
        CREATE TABLE IF NOT EXISTS customers(
            id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE,
            phone TEXT DEFAULT '', address TEXT DEFAULT '');
        CREATE TABLE IF NOT EXISTS suppliers(
            id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE,
            phone TEXT DEFAULT '', address TEXT DEFAULT '');
        CREATE TABLE IF NOT EXISTS supplier_items(
            id INTEGER PRIMARY KEY, supplier TEXT NOT NULL, item TEXT NOT NULL,
            UNIQUE(supplier,item));
        CREATE TABLE IF NOT EXISTS sales(
            id INTEGER PRIMARY KEY, txn_date TEXT NOT NULL, customer TEXT NOT NULL,
            bill_no TEXT DEFAULT '', amount REAL NOT NULL, paid REAL NOT NULL DEFAULT 0,
            notes TEXT DEFAULT '');
        CREATE TABLE IF NOT EXISTS purchases(
            id INTEGER PRIMARY KEY, txn_date TEXT NOT NULL, supplier TEXT NOT NULL,
            bill_no TEXT DEFAULT '', amount REAL NOT NULL, paid REAL NOT NULL DEFAULT 0,
            notes TEXT DEFAULT '');
        CREATE TABLE IF NOT EXISTS expenses(
            id INTEGER PRIMARY KEY, txn_date TEXT NOT NULL, category TEXT NOT NULL,
            amount REAL NOT NULL, notes TEXT DEFAULT '');
        CREATE TABLE IF NOT EXISTS expense_categories(
            id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE);
        CREATE INDEX IF NOT EXISTS idx_sales_date ON sales(txn_date);
        CREATE INDEX IF NOT EXISTS idx_purchase_date ON purchases(txn_date);
        """)

def money(v):
    return f"₹{float(v or 0):,.2f}"

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Twilight Frames Accounting")
        self.geometry("1240x780")
        self.minsize(1020,680)
        self.configure(bg=BG)
        self.style = ttk.Style(self)
        try: self.style.theme_use("clam")
        except tk.TclError: pass
        self.style.configure("TFrame", background=BG)
        self.style.configure("TLabel", background=BG, foreground="#ECFDF5")
        self.style.configure("TEntry", fieldbackground=FIELD, foreground="#F4F4F6")
        self.style.configure("TCombobox", fieldbackground=FIELD, background=GREEN2, foreground="#ECFDF5",
                            arrowcolor="#ECFDF5")
        self.style.map("TCombobox", fieldbackground=[("readonly", FIELD)],
                      foreground=[("readonly", "#ECFDF5")])
        self.style.configure("Treeview", rowheight=31, font=("Aptos",10),
                            background="#101014", fieldbackground="#101014", foreground="#F4F4F6")
        self.style.map("Treeview", background=[("selected", "#B92E24")], foreground=[("selected", "#FFFFFF")])
        self.style.configure("Treeview.Heading", background="#2B2B32", foreground="#F4F4F6")
        self.style.map("Treeview.Heading", background=[("active","#3A3A40")])
        self.style.configure("Treeview.Heading", font=("Aptos",11, "bold"))
        self.style.configure("TNotebook", background=BG, borderwidth=0, tabmargins=3)
        self.style.configure("TNotebook.Tab", padding=(18,10), font=("Aptos",11, "bold"),
                            background=FIELD, foreground="#F4F4F6")
        self.style.map("TNotebook.Tab", background=[("selected", GREEN2)], foreground=[("selected", "white")])
        self.style.configure("TButton", padding=7)
        self.header = tk.Frame(self, bg="#09090B", height=68)
        self.header.pack(fill="x")
        tk.Label(self.header,text="TWILIGHT FRAMES ACCOUNTING SOFTWARE",bg="#09090B",fg="white",
                 font=("Aptos",19,"bold")).pack(side="left",padx=22,pady=14)
        tk.Label(self.header,text="Software Created by Abhishek Mishra",bg="#09090B",fg="#D8DEE8",
                 font=("Aptos",10)).pack(side="right",padx=22)
        # Modern tile-dashboard shell: fixed left navigation + page workspace
        shell=tk.Frame(self,bg=BG)
        shell.pack(fill="both",expand=True)
        self.sidebar=tk.Frame(shell,bg="#09090B",width=235)
        self.sidebar.pack(side="left",fill="y")
        self.sidebar.pack_propagate(False)
        tk.Label(self.sidebar,text="TF",bg=GREEN2,fg="white",font=("Aptos",22,"bold"),
                 width=3,height=1).pack(anchor="w",padx=20,pady=(22,8))
        tk.Label(self.sidebar,text="TWILIGHT FRAMES",bg="#09090B",fg="#F0F0F2",
                 font=("Aptos",11,"bold")).pack(anchor="w",padx=20,pady=(0,20))
        tk.Label(self.sidebar,text="WORKSPACE",bg="#09090B",fg="#9B9BA5",
                 font=("Aptos",11, "bold")).pack(anchor="w",padx=20,pady=(0,8))
        self.nav_buttons={}
        self.workspace=tk.Frame(shell,bg=BG)
        self.workspace.pack(side="left",fill="both",expand=True,padx=18,pady=18)
        self.pages={}
        self.build_dashboard()
        self.build_entry_tab("Sales Entry","sales")
        self.build_entry_tab("Purchase Entry","purchases")
        self.build_expenses()
        self.build_parties("Customers", "customers")
        self.build_parties("Suppliers", "suppliers")
        self.build_reports()
        self.show_page("Dashboard")
        self.refresh_dashboard()

    def page(self,title):
        f=tk.Frame(self.workspace,bg=BG)
        self.pages[title]=f
        b=tk.Button(self.sidebar,text="   "+title,anchor="w",command=lambda t=title:self.show_page(t),
                    bg="#09090B",fg="#F0F0F2",activebackground="#F05A45",activeforeground="white",
                    font=("Aptos",11,"bold"),relief="flat",bd=0,padx=12,pady=13,cursor="hand2")
        b.pack(fill="x",padx=10,pady=3)
        def on_enter(_event, t=title, btn=b):
            if self.current_page != t:
                btn.configure(bg="#29292F",fg="#FFFFFF")
        def on_leave(_event, t=title, btn=b):
            if self.current_page != t:
                btn.configure(bg="#09090B",fg="#E5E9EF")
        b.bind("<Enter>",on_enter)
        b.bind("<Leave>",on_leave)
        self.nav_buttons[title]=b
        return f

    def show_page(self,title):
        self.current_page=title
        # Live-refresh dynamic dropdowns whenever a page is opened.
        self.refresh_party_dropdowns()
        self.refresh_purchase_items()
        for frame in self.pages.values(): frame.pack_forget()
        self.pages[title].pack(fill="both",expand=True)
        for name,button in self.nav_buttons.items():
            button.configure(bg="#F05A45" if name==title else "#09090B",
                            fg="white" if name==title else "#E5E9EF")

    def build_dashboard(self):
        f=self.page("Dashboard")
        tk.Label(f,text="Dashboard",bg=BG,fg="#F4F4F6",font=("Aptos",24,"bold")).pack(anchor="w",padx=18,pady=(18,2))
        tk.Label(f,text="Your business at a glance",bg=BG,fg="#B5B5BE",font=("Aptos",11)).pack(anchor="w",padx=20,pady=(0,15))
        self.cards=tk.Frame(f,bg=BG); self.cards.pack(fill="x",padx=14)
        self.card_labels={}
        for key,title in [("today_sales","Today's Sales"),("today_purchase","Today's Purchase"),
                           ("month_sales","This Month Sales"),("month_purchase","This Month Purchase"),
                           ("customer_due","Customer Receivable"),("supplier_due","Supplier Payable")]:
            box=tk.Frame(self.cards,bg=PANEL,highlightbackground=GREEN3,highlightthickness=1)
            box.pack(side="left",fill="both",expand=True,padx=5,pady=5)
            tk.Label(box,text=title,bg=PANEL,fg="#F0F0F2",font=("Aptos",10)).pack(pady=(14,4))
            val=tk.Label(box,text="₹0.00",bg=PANEL,fg="#FFFFFF",font=("Aptos",11, "bold"))
            val.pack(pady=(0,15)); self.card_labels[key]=val
        tk.Label(f,text="QUICK ACTIONS",bg=BG,fg="#B5B5BE",font=("Aptos",11, "bold")).pack(anchor="w",padx=20,pady=(24,8))
        actions=tk.Frame(f,bg=BG); actions.pack(fill="x",padx=14)
        for title,sub,mode,icon,color in [
            ("Customer-wise Report","View transactions grouped by customer","Customer-wise","♙","#28A745"),
            ("Date-wise Report","View transactions by date","Date-wise","▦","#3678E5")]:
            tile=tk.Frame(actions,bg=PANEL,highlightbackground="#3A3A40",highlightthickness=1)
            tile.pack(side="left",fill="both",expand=True,padx=8,pady=5)
            tk.Label(tile,text=icon,bg=PANEL,fg=color,font=("Aptos",24,"bold")).pack(anchor="w",padx=18,pady=(14,3))
            tk.Label(tile,text=title,bg=PANEL,fg="#F4F4F6",font=("Aptos",11, "bold")).pack(anchor="w",padx=18)
            tk.Label(tile,text=sub,bg=PANEL,fg="#B5B5BE",font=("Aptos",10)).pack(anchor="w",padx=18,pady=(3,12))
            tk.Button(tile,text="OPEN REPORT  →",command=lambda m=mode:self.open_report_mode(m),
                      bg=color,fg="white",activebackground=color,relief="flat",
                      font=("Aptos",11, "bold"),padx=14,pady=8).pack(anchor="w",padx=18,pady=(0,15))

    def open_report_mode(self,mode):
        self.show_page("Reports")
        if hasattr(self,"viewmode"):
            self.viewmode.set(mode)
            # Dashboard shortcuts should open the requested report mode,
            # not merely navigate to Reports with its previous selection.
            if mode=="Customer-wise":
                self.kind.set("Sales")
            elif mode=="Date-wise":
                self.kind.set("All")
            elif mode=="Supplier-wise":
                self.kind.set("Purchase")
            self.refresh_report()

    def build_entry_tab(self,title,table):
        f=self.page(title)
        tk.Label(f,text=title,bg=BG,fg="#F0F0F2",font=("Aptos",18,"bold")).pack(anchor="w",padx=24,pady=(20,8))
        panel=tk.LabelFrame(f,text="  ENTRY DETAILS  ",bg=PANEL,fg="#B5B5BE",
                            font=("Aptos",11,"bold"),bd=2,relief="groove",
                            highlightbackground=GREEN3,labelanchor="nw")
        panel.pack(fill="x",padx=24,pady=10)
        fields=tk.Frame(panel,bg=PANEL); fields.pack(fill="x",padx=14,pady=14)
        party_label="Customer" if table=="sales" else "Supplier"
        vars={}
        detail_label="Items" if table=="purchases" else "Notes / Details"
        if table=="purchases":
            specs=[("Date (YYYY-MM-DD)",date.today().isoformat()),("Supplier",""),
                   ("Bill / Invoice No.",""),("Items",""),("Total Amount (₹)",""),
                   ("Paid Amount (₹)","0")]
        else:
            specs=[("Date (YYYY-MM-DD)",date.today().isoformat()),("Customer",""),
                   ("Bill / Invoice No.",""),("Amount (₹)",""),("Paid Amount (₹)","0"),
                   ("Notes / Details","")]
        for i,(label,default) in enumerate(specs):
            # Purchase page requested sequence: Date | Supplier, Bill No. | Items,
            # Total Amount | Paid Amount. Display in two-column row-major layout.
            if table=="purchases":
                row=i//2; col=i%2
            else:
                row=i//2; col=i%2
            cell=tk.Frame(fields,bg=PANEL)
            cell.grid(row=row,column=col,sticky="ew",padx=12,pady=10)
            tk.Label(cell,text=label,bg=PANEL,fg="#F4F4F6",
                     font=("Aptos",11,"bold")).pack(anchor="w",pady=(0,5))
            v=tk.StringVar(value=("Select Customer" if table=="sales" and label=="Customer" else "Select Supplier" if table=="purchases" and label=="Supplier" else default)); vars[label]=v
            if label == party_label:
                cb=ttk.Combobox(cell,textvariable=v,state="readonly",font=("Aptos",11),height=12)
                cb.pack(fill="x",ipady=5)
                self.party_widgets=getattr(self,"party_widgets",[])
                party_table="customers" if table=="sales" else "suppliers"
                placeholder="Select Customer" if table=="sales" else "Select Supplier"
                self.party_widgets.append((cb,party_table,placeholder))
                self.refresh_party_dropdowns()
                if table=="purchases":
                    cb.bind("<<ComboboxSelected>>",lambda _e:self.refresh_purchase_items())
                    self.purchase_supplier_var=v
            elif table=="purchases" and label=="Items":
                itemcb=ttk.Combobox(cell,textvariable=v,state="readonly",font=("Aptos",11),height=12)
                itemcb.pack(fill="x",ipady=5)
                self.purchase_item_combo=itemcb
                self.refresh_purchase_items()
            else:
                ent=tk.Entry(cell,textvariable=v,font=("Aptos",11),bg=FIELD,fg="#FFFFFF",
                             insertbackground="#FFFFFF",relief="solid",bd=1,
                             highlightthickness=1,highlightbackground="#45454D",
                             highlightcolor="#F05A45")
                ent.pack(fill="x",ipady=7)
            fields.columnconfigure(col,weight=1,uniform="entrycols")
        def save():
            dt=vars["Date (YYYY-MM-DD)"].get().strip()
            party=vars[party_label].get().strip()
            party_placeholder="Select Customer" if table=="sales" else "Select Supplier"
            try:
                date.fromisoformat(dt)
                amt=float(vars["Total Amount (₹)" if table=="purchases" else "Amount (₹)"].get()); paid=float(vars["Paid Amount (₹)"].get() or 0)
                if not party or party==party_placeholder or amt<=0 or paid<0 or paid>amt: raise ValueError
            except Exception:
                messagebox.showerror("Invalid entry","Please select a party and enter a valid date, positive amount, and paid amount between 0 and amount.")
                return
            with db() as con:
                con.execute(f"INSERT INTO {table}(txn_date,{ 'customer' if table=='sales' else 'supplier'},bill_no,amount,paid,notes) VALUES(?,?,?,?,?,?)",
                    (dt,party,vars["Bill / Invoice No."].get().strip(),amt,paid,vars[detail_label].get().strip()))
            messagebox.showinfo("Saved","Entry saved successfully.")
            for label in ("Bill / Invoice No.",("Total Amount (₹)" if table=="purchases" else "Amount (₹)"),detail_label): vars[label].set("")
            vars["Paid Amount (₹)"].set("0")
            self.refresh_dashboard(); self.refresh_report()
        tk.Button(f,text="  SAVE ENTRY  ",command=save,bg=GREEN2,fg="white",
                  activebackground=GREEN3,activeforeground="#052E24",
                  font=("Aptos",11, "bold"),relief="raised",bd=2,
                  padx=24,pady=13).pack(anchor="w",padx=38,pady=12)

    def refresh_purchase_items(self):
        if not hasattr(self,"purchase_item_combo") or not hasattr(self,"purchase_supplier_var"): return
        supplier=self.purchase_supplier_var.get().strip()
        with db() as con:
            items=[r[0] for r in con.execute("SELECT item FROM supplier_items WHERE supplier=? ORDER BY item",(supplier,))]
        self.purchase_item_combo.configure(values=["Select Item"]+items)
        if self.purchase_item_combo.get() not in items:
            self.purchase_item_combo.set("Select Item")

    def build_expenses(self):
        f=self.page("Expenses")
        tk.Label(f,text="EXPENSES",bg=BG,fg="#FFFFFF",font=("Aptos",22,"bold")).pack(anchor="w",padx=22,pady=(18,4))
        category_box=tk.Frame(f,bg=BG)
        category_box.pack(anchor="w",padx=22,pady=(0,8))
        tk.Button(category_box,text="＋ Add Category",command=self.add_expense_category,bg="#28A745",fg="white",
                  activebackground="#218838",activeforeground="white",relief="flat",
                  font=("Aptos",10,"bold"),width=16,height=1).pack(anchor="w")
        fields=tk.Frame(f,bg=BG); fields.pack(anchor="nw",padx=22,pady=22)
        labels=["Date (YYYY-MM-DD)","Category","Amount","Notes"]
        defaults=[date.today().isoformat(),"","", ""]
        vs=[]
        for i,(lab,default) in enumerate(zip(labels,defaults)):
            tk.Label(fields,text=lab,bg=BG,fg="#F0F0F2",font=("Aptos",11,"bold")).grid(row=0,column=i,padx=6,sticky="w")
            v=tk.StringVar(value=default); vs.append(v)
            if lab=="Category":
                with db() as con:
                    self.expense_categories=[r[0] for r in con.execute("SELECT name FROM expense_categories ORDER BY name")]
                v.set(self.expense_categories[0] if self.expense_categories else "")
                catbox=ttk.Combobox(fields,textvariable=v,values=self.expense_categories,state="readonly",width=23,font=("Aptos",11))
                catbox.grid(row=1,column=i,padx=6,pady=5,ipady=4)
                self.expense_category_box=catbox
            else:
                tk.Entry(fields,textvariable=v,width=25,bg="#101014",fg="#FFFFFF",insertbackground="#FFFFFF",relief="solid",bd=1,font=("Aptos",11)).grid(row=1,column=i,padx=6,pady=5,ipady=4)
        def save():
            try: date.fromisoformat(vs[0].get()); amount=float(vs[2].get()); assert amount>0 and vs[1].get().strip()
            except: messagebox.showerror("Invalid","Enter valid date, category and positive amount."); return
            with db() as con: con.execute("INSERT INTO expenses(txn_date,category,amount,notes) VALUES(?,?,?,?)",(vs[0].get(),vs[1].get(),amount,vs[3].get()))
            messagebox.showinfo("Saved","Expense saved.")
        tk.Button(f,text="Save Expense",command=save,bg="#F2C230",fg="#171719",relief="flat",font=("Aptos",11,"bold"),padx=20,pady=10).pack(anchor="w",padx=28)


    def add_expense_category(self):
        dialog=tk.Toplevel(self); dialog.title("Add Expense Category"); dialog.configure(bg=BG); dialog.geometry("420x190")
        dialog.transient(self); dialog.grab_set()
        tk.Label(dialog,text="ADD YOUR OWN CATEGORY",bg=BG,fg="#FFFFFF",font=("Aptos",12,"bold")).pack(pady=14)
        v=tk.StringVar()
        entry=tk.Entry(dialog,textvariable=v,bg="#101014",fg="#FFFFFF",insertbackground="#FFFFFF",font=("Aptos",11))
        entry.pack(padx=18,fill="x",ipady=6); entry.focus_set()
        def add():
            name=v.get().strip()
            if not name:
                messagebox.showerror("Required","Please type a category name.",parent=dialog); return
            try:
                with db() as con: con.execute("INSERT INTO expense_categories(name) VALUES(?)",(name,))
            except sqlite3.IntegrityError:
                messagebox.showerror("Already exists","This category is already saved.",parent=dialog); return
            with db() as con:
                self.expense_categories=[r[0] for r in con.execute("SELECT name FROM expense_categories ORDER BY name")]
            self.expense_category_box.configure(values=self.expense_categories)
            self.expense_category_box.set(name)
            dialog.destroy()
        tk.Button(dialog,text="SAVE CATEGORY",command=add,bg="#28A745",fg="white",relief="flat",
                  font=("Aptos",11,"bold"),width=18,height=2).pack(pady=12)

    def build_parties(self, title, table):
        f=self.page(title)
        heading = "Add Customer" if table=="customers" else "Add Supplier"
        tk.Label(f,text=heading,bg=BG,fg="#F0F0F2",font=("Aptos",20,"bold")).pack(anchor="w",padx=22,pady=(22,10))
        panel=tk.Frame(f,bg=PANEL,highlightbackground=GREEN3,highlightthickness=1)
        panel.pack(fill="x",padx=22,pady=8)
        vals={}
        for i,(label,width) in enumerate([("Name",30),("Phone",22),("Address",45)]):
            tk.Label(panel,text=label,bg=PANEL,fg="#F4F4F6",font=("Aptos",11,"bold")).grid(row=0,column=i,padx=12,pady=(15,4),sticky="w")
            vals[label]=tk.StringVar()
            tk.Entry(panel,textvariable=vals[label],width=width,font=("Aptos",11),bg="#101014",fg="#F4F4F6",insertbackground="#F4F4F6",relief="solid",bd=1).grid(row=1,column=i,padx=12,pady=(0,16),sticky="ew")
        def save_party():
            name=vals["Name"].get().strip()
            if not name:
                messagebox.showerror("Required","Please enter a name."); return
            try:
                with db() as con:
                    con.execute(f"INSERT INTO {table}(name,phone,address) VALUES(?,?,?)",
                               (name,vals["Phone"].get().strip(),vals["Address"].get().strip()))
            except sqlite3.IntegrityError:
                messagebox.showerror("Already exists",f"{name} is already saved."); return
            vals["Name"].set(""); vals["Phone"].set(""); vals["Address"].set("")
            load_parties()
            self.refresh_party_dropdowns()
            self.refresh_purchase_items()
            messagebox.showinfo("Saved",f"{title[:-1]} saved successfully.")
        buttonrow=tk.Frame(f,bg=BG); buttonrow.pack(anchor="w",padx=24,pady=10)
        tk.Button(buttonrow,text="＋  SAVE "+title.upper()[:-1],command=save_party,bg=GREEN2,fg="white",
                  activebackground=GREEN,activeforeground="white",font=("Aptos",11,"bold"),
                  relief="flat",width=18,height=2).pack(side="left",padx=(0,10))
        if table=="suppliers":
            tk.Button(buttonrow,text="＋  ADD ITEMS",command=self.open_supplier_item_dialog,bg="#28A745",fg="white",
                      activebackground="#43C765",activeforeground="white",font=("Aptos",11,"bold"),
                      relief="flat",width=18,height=2).pack(side="left")
        cols=("Name","Phone","Address")
        tree=ttk.Treeview(f,columns=cols,show="headings",selectmode="browse")
        for c in cols: tree.heading(c,text=c); tree.column(c,width=250)
        tree.pack(fill="both",expand=True,padx=22,pady=12)
        def load_parties():
            tree.delete(*tree.get_children())
            with db() as con:
                for r in con.execute(f"SELECT id,name,phone,address FROM {table} ORDER BY name"):
                    tree.insert("","end",iid=str(r["id"]),values=(r["name"],r["phone"],r["address"]))
        def selected_party():
            sel=tree.selection()
            if not sel:
                messagebox.showwarning("Select record",f"Please select a {title[:-1].lower()} first.")
                return None
            return int(sel[0])
        def edit_party():
            party_id=selected_party()
            if party_id is None: return
            with db() as con:
                rec=con.execute(f"SELECT id,name,phone,address FROM {table} WHERE id=?",(party_id,)).fetchone()
            if not rec: return
            win=tk.Toplevel(self); win.title(f"Edit {title[:-1]}"); win.configure(bg=BG); win.geometry("500x330"); win.transient(self); win.grab_set()
            editvars={}
            for idx,(field,label) in enumerate([("name","Name"),("phone","Phone"),("address","Address")]):
                tk.Label(win,text=label,bg=BG,fg=INK,font=("Aptos",11,"bold")).grid(row=idx,column=0,padx=20,pady=12,sticky="w")
                editvars[field]=tk.StringVar(value=rec[field] or "")
                tk.Entry(win,textvariable=editvars[field],bg=FIELD,fg=INK,insertbackground=INK,font=("Aptos",11),width=32).grid(row=idx,column=1,padx=16,pady=12,ipady=5)
            def save_party_edit():
                newname=editvars["name"].get().strip()
                if not newname:
                    messagebox.showerror("Required","Name cannot be empty.",parent=win); return
                try:
                    with db() as con:
                        oldname=rec["name"]
                        con.execute(f"UPDATE {table} SET name=?,phone=?,address=? WHERE id=?",
                                    (newname,editvars["phone"].get().strip(),editvars["address"].get().strip(),party_id))
                        if table=="suppliers" and newname!=oldname:
                            con.execute("UPDATE supplier_items SET supplier=? WHERE supplier=?",(newname,oldname))
                except sqlite3.IntegrityError:
                    messagebox.showerror("Duplicate name","This name already exists.",parent=win); return
                win.destroy(); load_parties(); self.refresh_party_dropdowns(); self.refresh_purchase_items()
                messagebox.showinfo("Updated",f"{title[:-1]} updated successfully.")
            tk.Button(win,text="SAVE CHANGES",command=save_party_edit,bg="#3678E5",fg="white",relief="flat",font=("Aptos",10,"bold"),width=16,height=2).grid(row=3,column=0,columnspan=2,pady=12)
        def delete_party():
            party_id=selected_party()
            if party_id is None: return
            with db() as con:
                rec=con.execute(f"SELECT name FROM {table} WHERE id=?",(party_id,)).fetchone()
            if not rec: return
            if not messagebox.askyesno("Confirm Delete",f"Delete {rec['name']} from {title}?\nHistorical sales/purchase entries will remain.",parent=self): return
            with db() as con:
                if table=="suppliers":
                    con.execute("DELETE FROM supplier_items WHERE supplier=?",(rec["name"],))
                con.execute(f"DELETE FROM {table} WHERE id=?",(party_id,))
            load_parties(); self.refresh_party_dropdowns(); self.refresh_purchase_items()
            messagebox.showinfo("Deleted",f"{title[:-1]} deleted.")
        party_actions=tk.Frame(f,bg=BG); party_actions.pack(anchor="w",padx=22,pady=(0,10))
        tk.Button(party_actions,text="EDIT SELECTED",command=edit_party,bg="#F2C230",fg="#171719",relief="flat",font=("Aptos",10,"bold"),width=16,height=2).pack(side="left",padx=(0,8))
        tk.Button(party_actions,text="DELETE SELECTED",command=delete_party,bg="#F05A45",fg="white",relief="flat",font=("Aptos",10,"bold"),width=16,height=2).pack(side="left")
        load_parties()

    def open_supplier_item_dialog(self):
        win=tk.Toplevel(self)
        win.title("Manage Supplier Items")
        win.configure(bg=BG)
        win.geometry("760x620")
        win.minsize(700,560)
        win.transient(self)
        win.grab_set()

        tk.Label(win,text="MANAGE SUPPLIER ITEMS",bg=BG,fg="#FFFFFF",
                font=("Aptos",12,"bold")).pack(anchor="w",padx=22,pady=(18,10))

        form=tk.Frame(win,bg=PANEL)
        form.pack(fill="x",padx=20,pady=8)

        tk.Label(form,text="Supplier",bg=PANEL,fg="#FFFFFF",
                 font=("Aptos",11,"bold")).grid(row=0,column=0,sticky="w",padx=12,pady=10)
        supplier_var=tk.StringVar()
        with db() as con:
            suppliers=[r[0] for r in con.execute("SELECT name FROM suppliers ORDER BY name")]
        sup=ttk.Combobox(form,textvariable=supplier_var,values=suppliers,
                         state="readonly",font=("Aptos",11),width=28)
        sup.grid(row=1,column=0,padx=12,pady=(0,12),ipady=4)

        tk.Label(form,text="Item name",bg=PANEL,fg="#FFFFFF",
                 font=("Aptos",11,"bold")).grid(row=0,column=1,sticky="w",padx=12,pady=10)
        item_var=tk.StringVar()
        item=tk.Entry(form,textvariable=item_var,bg="#101014",fg="#FFFFFF",
                      insertbackground="#FFFFFF",font=("Aptos",11),width=30)
        item.grid(row=1,column=1,padx=12,pady=(0,12),ipady=5)

        tk.Label(win,text="Items linked to the selected supplier",
                 bg=BG,fg="#C9C9D0",font=("Aptos",10)).pack(anchor="w",padx=22,pady=(8,4))
        tree=ttk.Treeview(win,columns=("Item",),show="headings",selectmode="browse",height=8)
        tree.heading("Item",text="Item")
        tree.column("Item",width=540,anchor="w")
        # Tree is packed after the bottom action bar so buttons remain visible.

        def load_items(_event=None):
            tree.delete(*tree.get_children())
            supplier=supplier_var.get().strip()
            if not supplier:
                return
            with db() as con:
                rows=con.execute(
                    "SELECT id,item FROM supplier_items WHERE supplier=? ORDER BY item",
                    (supplier,)
                ).fetchall()
            for row in rows:
                tree.insert("","end",iid=str(row["id"]),values=(row["item"],))

        def save_item():
            supplier=supplier_var.get().strip()
            name=item_var.get().strip()
            if not supplier or not name:
                messagebox.showerror("Required","Select supplier and enter item name.",parent=win)
                return
            try:
                with db() as con:
                    con.execute("INSERT INTO supplier_items(supplier,item) VALUES(?,?)",(supplier,name))
            except sqlite3.IntegrityError:
                messagebox.showerror("Already exists","This item is already linked to this supplier.",parent=win)
                return
            item_var.set("")
            load_items()
            self.refresh_party_dropdowns()
            self.refresh_purchase_items()
            messagebox.showinfo("Saved","Item linked to supplier and added to Purchase Entry dropdown.",parent=win)

        def delete_item():
            selected=tree.selection()
            if not selected:
                messagebox.showwarning("Select item","Please select an item to delete.",parent=win)
                return
            item_id=int(selected[0])
            item_name=tree.item(selected[0],"values")[0]
            if not messagebox.askyesno("Confirm Delete",
                    f"Delete item '{item_name}' from supplier '{supplier_var.get()}'?",
                    parent=win):
                return
            with db() as con:
                con.execute("DELETE FROM supplier_items WHERE id=?",(item_id,))
            load_items()
            self.refresh_party_dropdowns()
            self.refresh_purchase_items()
            messagebox.showinfo("Deleted","Supplier item deleted.",parent=win)

        actions=tk.Frame(win,bg=BG)
        # Dock action buttons at bottom; expandable tree stays above them.
        actions.pack(side="bottom",fill="x",pady=12,padx=22)
        tk.Button(actions,text="SAVE ITEM",command=save_item,bg="#28A745",fg="white",
                  font=("Aptos",11,"bold"),relief="flat",width=16,height=2).pack(side="left",padx=8)
        tk.Button(actions,text="DELETE SELECTED ITEM",command=delete_item,bg="#F05A45",fg="white",
                  font=("Aptos",11,"bold"),relief="flat",width=22,height=2).pack(side="left",padx=8)
        tree.pack(fill="both",expand=True,padx=22,pady=6)

        sup.bind("<<ComboboxSelected>>",load_items)
        if suppliers:
            sup.current(0)
            load_items()

    def build_reports(self):
        f=self.page("Reports")
        tk.Label(f,text="REPORTS",bg=BG,fg="#FFFFFF",font=("Aptos",22,"bold")).pack(anchor="w",padx=22,pady=(18,8))
        top=tk.Frame(f,bg=BG); top.pack(fill="x",padx=14,pady=12)
        tk.Label(top,text="From (YYYY-MM-DD)",bg=BG,fg="#F4F4F6",font=("Aptos",11,"bold")).pack(side="left")
        self.fromv=tk.StringVar(value=date.today().replace(day=1).isoformat())
        tk.Entry(top,textvariable=self.fromv,width=13,bg="#101014",fg="#FFFFFF",insertbackground="#FFFFFF",relief="solid",bd=1,font=("Aptos",11)).pack(side="left",padx=5)
        tk.Label(top,text="To",bg=BG,fg="#F4F4F6",font=("Aptos",11,"bold")).pack(side="left")
        self.tov=tk.StringVar(value=date.today().isoformat())
        tk.Entry(top,textvariable=self.tov,width=13,bg="#101014",fg="#FFFFFF",insertbackground="#FFFFFF",relief="solid",bd=1,font=("Aptos",11)).pack(side="left",padx=5)
        tk.Label(top,text="View",bg=BG,fg="#F4F4F6",font=("Aptos",11,"bold")).pack(side="left",padx=(12,3))
        self.viewmode=tk.StringVar(value="Date-wise")
        viewbox=ttk.Combobox(top,textvariable=self.viewmode,values=["Date-wise","Customer-wise","Supplier-wise"],state="readonly",width=14)
        viewbox.pack(side="left",padx=4)
        tk.Label(top,text="Type",bg=BG,fg="#F4F4F6",font=("Aptos",11,"bold")).pack(side="left",padx=(12,3))
        self.kind=tk.StringVar(value="All")
        self.typebox=ttk.Combobox(top,textvariable=self.kind,values=["All","Sales","Purchase","Expenses"],state="readonly",width=12)
        self.typebox.pack(side="left")
        def view_changed(_event=None):
            mode=self.viewmode.get()
            if mode=="Customer-wise":
                self.kind.set("Sales")
            elif mode=="Supplier-wise":
                self.kind.set("Purchase")
            else:
                self.kind.set("All")
        viewbox.bind("<<ComboboxSelected>>",view_changed)
        tk.Button(top,text="Show Report",command=self.refresh_report,bg="#3678E5",fg="white",relief="flat",
                  font=("Aptos",10,"bold"),width=14,height=1).pack(side="left",padx=8)
        tk.Button(top,text="Edit Selected Entry",command=self.edit_selected_report,bg="#F2C230",fg="#171719",relief="flat",
                  font=("Aptos",10,"bold"),width=14,height=1).pack(side="left",padx=6)
        cols=("Date","Type","Party / Category","Bill No.","Amount","Paid","Balance")
        self.tree=ttk.Treeview(f,columns=cols,show="headings",style="Report.Treeview")
        self.style.configure("Report.Treeview",background="#222228",fieldbackground="#222228",foreground="#FFFFFF",font=("Aptos",11),rowheight=32)
        self.style.configure("Report.Treeview.Heading",background="#3A3A40",foreground="#FFFFFF",font=("Aptos",11,"bold"))
        self.style.map("Report.Treeview",foreground=[("selected","#FFFFFF")],background=[("selected","#B92E24")])
        for c in cols:
            self.tree.heading(c,text=c); self.tree.column(c,width=150,anchor="w")
        self.tree.pack(fill="both",expand=True,padx=14,pady=8)
        totals=tk.Frame(f,bg="#09090B",highlightbackground="#3A3A40",highlightthickness=1)
        totals.pack(fill="x",side="bottom",padx=14,pady=(4,10))
        self.report_total=tk.Label(totals,text="Debit Balance: ₹0.00",bg="#09090B",fg="#28A745",font=("Aptos",11,"bold"))
        self.report_total.pack(side="left",expand=True,padx=10,pady=12)
        self.report_balance=tk.Label(totals,text="Credit Balance (Purchase): ₹0.00",bg="#09090B",fg="#3678E5",font=("Aptos",11,"bold"))
        self.report_balance.pack(side="left",expand=True,padx=10,pady=12)
        self.report_expenses=tk.Label(totals,text="Total Expenses: ₹0.00",bg="#09090B",fg="#F2C230",font=("Aptos",11,"bold"))
        self.report_expenses.pack(side="left",expand=True,padx=10,pady=12)
        tk.Button(f,text="Export CSV",command=self.export_csv,bg="#09090B",fg="white",relief="flat",font=("Aptos",11,"bold"),padx=18,pady=10).pack(anchor="e",padx=22,pady=(0,12))
        self.refresh_report()

    def report_rows(self):
        start=self.fromv.get().strip(); end=self.tov.get().strip()
        date.fromisoformat(start); date.fromisoformat(end)
        if start>end: raise ValueError("From date must not be after To date")
        rows=[]; mode=self.viewmode.get(); kind=self.kind.get()
        with db() as con:
            if mode=="Date-wise":
                if kind in ("All","Sales"):
                    for r in con.execute("SELECT id,txn_date,customer,bill_no,amount,paid FROM sales WHERE txn_date BETWEEN ? AND ?",(start,end)):
                        rows.append((r["txn_date"],"Sales",r["customer"],r["bill_no"],r["amount"],r["paid"],r["amount"]-r["paid"],"sales",r["id"]))
                if kind in ("All","Purchase"):
                    for r in con.execute("SELECT id,txn_date,supplier,bill_no,amount,paid FROM purchases WHERE txn_date BETWEEN ? AND ?",(start,end)):
                        rows.append((r["txn_date"],"Purchase",r["supplier"],r["bill_no"],r["amount"],r["paid"],r["amount"]-r["paid"],"purchases",r["id"]))
                if kind in ("All","Expenses"):
                    for r in con.execute("SELECT id,txn_date,category,amount,notes FROM expenses WHERE txn_date BETWEEN ? AND ?",(start,end)):
                        rows.append((r["txn_date"],"Expense",r["category"],r["notes"],r["amount"],r["amount"],0,"expenses",r["id"]))
            else:
                table="sales" if mode=="Customer-wise" else "purchases"
                partycol="customer" if table=="sales" else "supplier"
                type_name="Sales" if table=="sales" else "Purchase"
                if kind not in ("All",type_name):
                    return []
                for r in con.execute(f"SELECT {partycol} party, SUM(amount) amount, SUM(paid) paid, COUNT(*) cnt FROM {table} WHERE txn_date BETWEEN ? AND ? GROUP BY {partycol} ORDER BY {partycol}",(start,end)):
                    rows.append((f"{r['cnt']} transactions",type_name,r["party"],"Grouped",r["amount"],r["paid"],r["amount"]-r["paid"],table,None))
        return sorted(rows,key=lambda x:x[0])

    def refresh_report(self):
        if not hasattr(self,"tree"): return
        try: rows=self.report_rows()
        except Exception as e:
            messagebox.showerror("Date filter",f"Please check dates. {e}"); return
        self.tree.delete(*self.tree.get_children())
        self.report_record_map={}
        for n,row in enumerate(rows):
            iid=str(n)
            self.tree.insert("", "end",iid=iid,values=(row[0],row[1],row[2],row[3],money(row[4]),money(row[5]),money(row[6])))
            self.report_record_map[iid]=(row[7],row[8]) if len(row)>8 else (None,None)
        kind=self.kind.get()
        start=self.fromv.get().strip(); end=self.tov.get().strip()
        with db() as con:
            purchase_total=float(con.execute(
                "SELECT COALESCE(SUM(amount),0) FROM purchases WHERE txn_date BETWEEN ? AND ?",(start,end)
            ).fetchone()[0])
            expense_total=float(con.execute(
                "SELECT COALESCE(SUM(amount),0) FROM expenses WHERE txn_date BETWEEN ? AND ?",(start,end)
            ).fetchone()[0])
        sales_debit=float(sum(r[6] for r in rows if r[1]=="Sales"))
        purchase_credit=float(sum(r[6] for r in rows if r[1]=="Purchase"))
        if kind=="All":
            self.report_total.config(text=f"Debit Balance (Sales): {money(sales_debit)}")
            self.report_balance.config(text=f"Credit Balance (Purchase): {money(purchase_credit)}")
            self.report_expenses.config(text=f"Total Expenses: {money(expense_total)}")
        elif kind=="Expenses":
            self.report_total.config(text=f"Total Purchase: {money(purchase_total)}")
            self.report_balance.config(text=f"Total Expenses: {money(expense_total)}")
            self.report_expenses.config(text=f"Purchase + Expenses: {money(purchase_total+expense_total)}")
        elif kind=="Purchase":
            self.report_total.config(text=f"Total Purchase: {money(purchase_total)}")
            self.report_balance.config(text="")
            self.report_expenses.config(text="")
        else:
            self.report_total.config(text=f"Total Sales: {money(sum(r[4] for r in rows if r[1]=='Sales'))}")
            self.report_balance.config(text="")
            self.report_expenses.config(text="")

    def export_csv(self):
        try: rows=self.report_rows()
        except Exception as e: messagebox.showerror("Export",str(e)); return
        path=Path(__file__).with_name(f"report_{self.fromv.get()}_{self.tov.get()}.csv")
        with path.open("w",newline="",encoding="utf-8-sig") as fp:
            w=csv.writer(fp); w.writerow(["Date","Type","Party/Category","Bill No","Amount","Paid","Balance"]); w.writerows([r[:7] for r in rows])
        messagebox.showinfo("Exported",f"CSV saved:\n{path}")

    def edit_selected_report(self):
        selected=self.tree.selection()
        if not selected:
            messagebox.showwarning("Select entry","Select a transaction row first."); return
        table,rec_id=self.report_record_map.get(selected[0],(None,None))
        if not table or not rec_id:
            messagebox.showinfo("Not editable","Party-wise grouped reports cannot edit individual transactions. Choose Date-wise.")
            return
        with db() as con:
            row=con.execute(f"SELECT * FROM {table} WHERE id=?",(rec_id,)).fetchone()
        if row is None: return
        partycol="customer" if table=="sales" else "supplier" if table=="purchases" else "category"
        win=tk.Toplevel(self); win.title("Edit transaction"); win.configure(bg=BG); win.geometry("540x440"); win.transient(self); win.grab_set()
        labels=[("Date",row["txn_date"]),("Party / Category",row[partycol]),
                ("Bill No. / Notes",row["bill_no"] if table!="expenses" else row["notes"]),
                ("Amount (₹)",str(row["amount"]))]
        if table!="expenses": labels.append(("Paid (₹)",str(row["paid"])))
        vars={}
        for i,(label,value) in enumerate(labels):
            tk.Label(win,text=label,bg=BG,fg="#F4F4F6",font=("Aptos",11, "bold")).grid(row=i,column=0,sticky="w",padx=20,pady=10)
            v=tk.StringVar(value=value); vars[label]=v
            tk.Entry(win,textvariable=v,bg="#101014",fg="#F4F4F6",insertbackground="#F4F4F6",relief="solid",bd=1,width=36).grid(row=i,column=1,padx=18,pady=10,ipady=5)
        def save_changes():
            try:
                date.fromisoformat(vars["Date"].get().strip())
                amount=float(vars["Amount (₹)"].get())
                paid=float(vars["Paid (₹)"].get()) if table!="expenses" else amount
                if amount<=0 or paid<0 or paid>amount or not vars["Party / Category"].get().strip(): raise ValueError
            except Exception:
                messagebox.showerror("Invalid data","Check date, party/category, amount and paid value.",parent=win); return
            with db() as con:
                if table=="expenses":
                    con.execute("UPDATE expenses SET txn_date=?,category=?,notes=?,amount=? WHERE id=?",
                        (vars["Date"].get(),vars["Party / Category"].get(),vars["Bill No. / Notes"].get(),amount,rec_id))
                else:
                    con.execute(f"UPDATE {table} SET txn_date=?,{partycol}=?,bill_no=?,amount=?,paid=? WHERE id=?",
                        (vars["Date"].get(),vars["Party / Category"].get(),vars["Bill No. / Notes"].get(),amount,paid,rec_id))
            win.destroy(); self.refresh_report(); self.refresh_dashboard()
            messagebox.showinfo("Updated","Entry updated successfully.")
        action_row=tk.Frame(win,bg=BG)
        action_row.grid(row=len(labels),column=0,columnspan=2,pady=18)
        tk.Button(action_row,text="SAVE CHANGES",command=save_changes,bg="#3678E5",fg="white",
                  relief="flat",font=("Aptos",10,"bold"),width=16,height=2).pack(side="left",padx=8)
        def delete_entry():
            if not messagebox.askyesno("Confirm Delete","Delete this transaction permanently?",parent=win):
                return
            with db() as con:
                con.execute(f"DELETE FROM {table} WHERE id=?",(rec_id,))
            win.destroy()
            self.refresh_report()
            self.refresh_dashboard()
            messagebox.showinfo("Deleted","Entry deleted successfully.")
        tk.Button(action_row,text="DELETE ENTRY",command=delete_entry,bg="#F05A45",fg="white",
                  relief="flat",font=("Aptos",10,"bold"),width=16,height=2).pack(side="left",padx=8)

    def refresh_party_dropdowns(self):
        if not hasattr(self, "party_widgets"): return
        with db() as con:
            for widget, table, placeholder in self.party_widgets:
                names=[r[0] for r in con.execute(f"SELECT name FROM {table} ORDER BY name")]
                values=[placeholder]+names
                current=widget.get().strip()
                widget.configure(values=values)
                if current not in names:
                    widget.set(placeholder)


    def refresh_dashboard(self):
        today=date.today().isoformat(); month=today[:7]
        with db() as con:
            ts=con.execute("SELECT COALESCE(SUM(amount),0) FROM sales WHERE txn_date=?",(today,)).fetchone()[0]
            tp=con.execute("SELECT COALESCE(SUM(amount),0) FROM purchases WHERE txn_date=?",(today,)).fetchone()[0]
            ms=con.execute("SELECT COALESCE(SUM(amount),0) FROM sales WHERE txn_date LIKE ?",(month+"%",)).fetchone()[0]
            mp=con.execute("SELECT COALESCE(SUM(amount),0) FROM purchases WHERE txn_date LIKE ?",(month+"%",)).fetchone()[0]
            cd=con.execute("SELECT COALESCE(SUM(amount-paid),0) FROM sales").fetchone()[0]
            sd=con.execute("SELECT COALESCE(SUM(amount-paid),0) FROM purchases").fetchone()[0]
        for k,v in [("today_sales",ts),("today_purchase",tp),("month_sales",ms),("month_purchase",mp),("customer_due",cd),("supplier_due",sd)]:
            self.card_labels[k].config(text=money(v))

if __name__=="__main__":
    init_db()
    App().mainloop()
