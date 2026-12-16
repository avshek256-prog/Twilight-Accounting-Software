import io
import base64
"""
Twilight Accounting Software — TAV Version 1.1
Python 3 + Tkinter + SQLite; no GST, no inventory.
Run: python twilight_accounting.py
"""
import sqlite3
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from datetime import date, datetime
import calendar as _calendar
from pathlib import Path
import csv
import json
import base64
import os
import shutil
import urllib.request
import threading
import webbrowser
import sys
import time
# Store writable database data outside the application/executable folder.
# This keeps records persistent across restarts and safe when the app is
# installed in a read-only location or packaged with PyInstaller.
APP_DATA_DIR = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "TwilightAccounting"
APP_DATA_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH = APP_DATA_DIR / "twilight_accounting.db"
APP_VERSION = "1.1"
GITHUB_RELEASE_API = "https://api.github.com/repos/avshek256-prog/Twilight-Accounting-Software/releases/latest"
GITHUB_RELEASES_URL = "https://github.com/avshek256-prog/Twilight-Accounting-Software/releases"

# One-time migration: copy an older database next to the .py/.exe into AppData.
LEGACY_DB_PATH = Path(__file__).resolve().with_name("twilight_accounting.db")
if not DB_PATH.exists() and LEGACY_DB_PATH.exists() and LEGACY_DB_PATH != DB_PATH:
    try:
        shutil.copy2(LEGACY_DB_PATH, DB_PATH)
    except OSError:
        pass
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
        CREATE TABLE IF NOT EXISTS capital_entries(
            id INTEGER PRIMARY KEY, txn_date TEXT NOT NULL, source_type TEXT NOT NULL,
            person_name TEXT DEFAULT '', amount REAL NOT NULL, payment_mode TEXT NOT NULL,
            remarks TEXT DEFAULT '');
        CREATE INDEX IF NOT EXISTS idx_sales_date ON sales(txn_date);
        CREATE INDEX IF NOT EXISTS idx_purchase_date ON purchases(txn_date);
        """)
        # Backward-compatible migration for existing databases.
        cols=[r[1] for r in con.execute("PRAGMA table_info(capital_entries)")]
        if "entry_type" not in cols:
            con.execute("ALTER TABLE capital_entries ADD COLUMN entry_type TEXT NOT NULL DEFAULT 'Contribution'")

def parse_date_flexible(value):
    """Accept ISO storage dates and user-facing DD/MM/YYYY dates."""
    value = str(value).strip()
    try:
        return date.fromisoformat(value)
    except ValueError:
        return date.strptime(value, "%d/%m/%Y") if hasattr(date, "strptime") else __import__("datetime").datetime.strptime(value, "%d/%m/%Y").date()

def report_date_iso(value):
    return parse_date_flexible(value).isoformat()

def money(v):
    return f"₹{float(v or 0):,.2f}"

def party_balance_text(value, party_type="customer"):
    """Human-readable party balance; preserve signed numeric ledger internally."""
    value = float(value or 0)
    if abs(value) < 0.005:
        return "Settled"
    if value < 0:
        return f"Advance: {money(abs(value))}"
    return (f"Outstanding: {money(value)}" if party_type == "customer"
            else f"Payable: {money(value)}")

def resource_path(relative_path):
    """Resolve bundled resources in normal Python and PyInstaller builds."""
    base_path = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base_path, relative_path)


class App(tk.Tk):
    def _show_splash(self):
        """Clean white welcome splash with maroon animated progress bar and icon."""
        splash = tk.Toplevel(self)
        splash.overrideredirect(True)
        splash.configure(bg="white")
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        ww, hh = 640, 270
        splash.geometry(f"{ww}x{hh}+{(sw-ww)//2}+{(sh-hh)//2}")
        splash.attributes("-topmost", True)

        canvas = tk.Canvas(splash, width=ww, height=hh, bg="white", highlightthickness=0, bd=0)
        canvas.pack(fill="both", expand=True)
        # Simple centered accounting icon: maroon rounded-style tile with white ledger glyph.
        canvas.create_rectangle(286, 22, 354, 82, fill="#5B1024", outline="")
        canvas.create_text(320, 52, text="TAS", fill="white", font=("Aptos Display", 25, "bold"))
        canvas.create_text(ww//2, 111, text="TWILIGHT ACCOUNTING SOFTWARE",
                          fill="black", font=("Aptos", 20, "bold"))
        canvas.create_text(ww//2, 150, text="WELCOME",
                          fill="black", font=("Aptos", 15, "bold"))
        canvas.create_text(ww//2, 177,
                          text="Your business, beautifully organized. Let’s get started.",
                          fill="#000000", font=("Aptos", 11))

        bar_x1, bar_y1, bar_x2, bar_y2 = 145, 218, 495, 231
        canvas.create_rectangle(bar_x1, bar_y1, bar_x2, bar_y2,
                               outline="#5B1024", width=1)
        progress = canvas.create_rectangle(bar_x1+1, bar_y1+1, bar_x1+1,
                                           bar_y2-1, fill="#5B1024", outline="")
        splash_duration_ms = 3500  # Match the splash lifetime exactly.
        started_at = time.monotonic()
        def animate():
            try:
                if not splash.winfo_exists():
                    return
                elapsed_ms = (time.monotonic() - started_at) * 1000
                fraction = min(1.0, elapsed_ms / splash_duration_ms)
                canvas.coords(progress, bar_x1+1, bar_y1+1,
                              bar_x1+1+(bar_x2-bar_x1-2)*fraction, bar_y2-1)
                if fraction < 1.0:
                    splash.after(30, animate)
            except tk.TclError:
                return
        animate()
        self.after(splash_duration_ms, lambda: self._finish_splash(splash))

    def _finish_splash(self, splash):
        try: splash.destroy()
        except tk.TclError: pass
        self.deiconify()
        self.lift()
        self.focus_force()

    def __init__(self):
        super().__init__()
        self.title("Twilight Frames Accounting")
        # App/window icon: embedded ICO resource (works in source and PyInstaller bundle).
        # Place twilight.ico beside the script, or bundle it with PyInstaller --add-data.
        try:
            icon_path = resource_path("twilight.ico")
            if os.path.exists(icon_path):
                self.iconbitmap(icon_path)
        except (tk.TclError, OSError):
            pass
        self.geometry("1160x720")
        self.withdraw()
        self._show_splash()
        self.update_idletasks()
        screen_width = self.winfo_screenwidth()
        window_width = 1160
        x_position = max(0, (screen_width - window_width) // 2)
        self.geometry(f"{window_width}x720+{x_position}+0")
        self.minsize(800,520)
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
        self.style.configure("Treeview", rowheight=34, font=("Aptos",11,"bold"),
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
        # Compact brand header: thumbnail logo at left, title centered, creator credit right.
        self._logo_dark_data = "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"
        self._logo_light_data = "iVBORw0KGgoAAAANSUhEUgAAAQ4AAABaCAIAAADGuy+nAAABCGlDQ1BJQ0MgUHJvZmlsZQAAeJxjYGA8wQAELAYMDLl5JUVB7k4KEZFRCuwPGBiBEAwSk4sLGHADoKpv1yBqL+viUYcLcKakFicD6Q9ArFIEtBxopAiQLZIOYWuA2EkQtg2IXV5SUAJkB4DYRSFBzkB2CpCtkY7ETkJiJxcUgdT3ANk2uTmlyQh3M/Ck5oUGA2kOIJZhKGYIYnBncAL5H6IkfxEDg8VXBgbmCQixpJkMDNtbGRgkbiHEVBYwMPC3MDBsO48QQ4RJQWJRIliIBYiZ0tIYGD4tZ2DgjWRgEL7AwMAVDQsIHG5TALvNnSEfCNMZchhSgSKeDHkMyQx6QJYRgwGDIYMZAKbWPz9HbOBQAAA7n0lEQVR42u19d5xcV3X/Oee+MmV3Z/uuVm2lVZcsyU2WewlgA8Y2kA8BEkxwEkoSTA8QfpQkgIEQwDQbjA24B9u4gwtuuBe5SJZtyerSStt3Z2envnvP+f1x38zOFnXZscUcr/WZ9+bNmzfvne89/RxkZqhQhSq0N6LKLahQhSpQqVCFKlCpUIUqUKlQhSpQqVCFKlCpUIUqUKlQhSpUgUqFKlSBSoUqVIFKhSr0OpPzf/KtMn5DBHB3h0hxq3QMggAghP+Gu0aPG91ARCAcf+oKVegACF+/HDAEFAQAwBJDv07A1EaIsAKYCr0JpAoCDOfNYF4XAskx5wwHjGBEs8mxDgLOaMwb0IIFkUBEa2ExIgLojBjpz8qwASKucj0RKBiGopgpEysgEgoTAoi7alaCjmj2VzRGI4oAQLOoClwq9MaXKiIgIIzAAiLALADAAEaYGTSgCIgIizCAMcIABpAARgL9ykDhgR25Gzan+3oCiDogCAiABgRDcwtNqJeBACgAAWEgAY/m1/gfmBv9lyPqGiNOBS0VejMoYDBqaozdJ/uojGUC/ZNnB7/x7ECgXCJksPAq2SaTfBUzsGHQPDNBPzyt6d3tNZpZVXSxCr3BobIHE1+s8lTUohAAEQkRJ7D17zemPnhPl0aSotEzxgIaT0QIiqCgNQT8szOa/nlJXUW2VOiNDhUpIkGKWwiT4yGUCQJpXRgq5JLZdG86s7ixpTYS8xT919M9X3ts0Il4RibiY1L3NysEBuAC//7slnfPqjYsVEHLIVrmsAKVgyQWqx7BXiGR1UEynxvIZ/uzme50qiuT6k2ne7Lp/mw2lc+N6FyBuW9k5OPLV35hxaksvCunl1y7ZShPRCR7x4m1iYAQjeZpcfPs37Q3Rlw5uGcsIq8F5yHgG1k9ZBFhAQBEVIQQXqswC7MICAKi1QcOO6g4r9ENRURFNI4PUkEwlM8NZlK7siNd6dSukVRPJt2XS/dnUslcPmsCrbVhZrvgoyIkheAQRhwv5nnVXgQAjEhTRM2M+0NZDTSqrwHYBydF4wfLGBoBgEFch3YMBle8PPzFoxqNYbU3yYKIk0ICAZBeq+jtAYNwd1d7aJ4pMwAqRaXliEVyuQBAfNdRisbdD60NAChFFajsdl0UEQuS9QN9awd6ezOpvmy6Kz3Sn8sMFtKpQi4T6LyWgAMEIgJCUeISgQvguj6QIhABNkVeFwAjxgDPSNQCgEIc1GYwz4CIAigU2ir7dHmCjnPr5vTnj2ygveFERPL5vO/7E98KhLt2DQGAUkpEmEUzY+mCBRAEEZUiASmJCWZmLvdCIIAQolJKKWSWQOu6unhNLLq/0ELE3v6hb/z0ph//vwvUobbDRECElVIAsG1n/71/Xv3k8+t7BpO+HwHHZxNkU2lhU5OIzmmfeuzSjsVz22ZObXYc9dqJ3zc9VASEAIHooR2bfvPSM6t7uzMFLcCAopAUoiJSSA6S6xGAAwJsOUsAUVCIQYANgzAiCCCwIACgZo4od3pNHQAQ0saB3PZhTYpEcJwhVJItEx+QiBhBUc7GId2TC6ZEPS7//IQVemRkZM2aNSeccAIzl7G7KEXrN+186wf/Kwgkly8o4VjUj1dVOZ4DoEWQUAEYozE9kmMyBIACgSn4rhuLRUApRIWIzALM+VwwPJLJFvJV8Xg2k/3Pz//Npy94p9Zm39djZnEc+t0fn7jkp7ecc+qxZ52+TBujDpHQExEiAlCPPrvhe5fc/Oen1i5fMPtdbzvqw8tOm9nWXF3tiUB/Mrttx85Vq7fccu8T3/zB9dGq6NGL2pct6jhhxdxz/+rYWNQHORwMGudQ4gQxa8z3n3zwd+vXMFLU9RIRhQggYI0WFhH7rxiLgtI9FAERBBFABiGrsguQZf2ATWM0Mr2qhgUI4enunASiXNQyaoqUKUfj5VzZQi5AnA54MM9TonvnEmPMxJ8JANs7+3Zt725pbfjQe05768mLO2a0NtbGlSIAQSIQUIr6hzNvP/+b3b0jvqMEIZvLXXXxR09fscgwIylGK4BhJJPv3Nn3xNOv3HLfC0889uKu3iRMdH3v8SKVouFU5ufXPuAlqr73y1tOP3mRQ+pQ4QQRM7nCV/7n+p9cfkdLU93VP77wnaceNe6w2pp4x/TG049f+vmPnfP4M+u/9qP//dODzz76wqZLr7trzV0/XDhnqmE+DIwX5xDhBAAgp81nHrzzvq3r66IxAGAx2q7tISgA7WaZ4YqTWAElsQ8MYUQ+YGmM1VR7PrMhRU905ctjNGMN4eJ3oRUzWHaBNjwpaW12pXlRLYjAHp4gItKEtdlKq5de3rJw3tRbrvjqvNlTdvfxurqa+trEzp6k47iGOVYVWTivvaE+Mf64epgzreXUFYs/9U/nfuRzP1+7bisA7Lt3zoqUK268/5V1O1oaax9+et2Nf3jqb885cb/k0m5NJoF8wH/zqR/ecccTc+dO/+PV/94xrVVrIyAKybogpKh0MgACHX/MvLuv/MqXvnfVj399f2NDjee5h42tcujENNJFTz18/7b1jfEYC7Nw2eIoIIIiozbxJKcgAGBkexCjlRQMIIhg2MyurlOIhBIwrB4ogIMMFk28NxTzWAAQaNo+nN+vxXv0fhExcy7Qv//t1+bNnhIEWuvAGMMTyGjjIKEwAIuwAkRhEbGei9HDmI0xQaAjnvPbH/7L4jnThlMZaxjso0gZSqUvvfbBWNQLtPFc90e/uCOdyxHhQdoILEKKLrr093fesypS5X/6gnd2TGvN5QtE6ChlHZpQioAROUSKQmv+e1/68Kc/8ra+voHDKVX1EECFRRTRA1s337Du2fpINJigtIyTHiIyiSWBUsymLG0BCRIIggib2Yk6ACBSW4eDTcN5cMZBb3ePRIonLv4JgsCGYb0vjDjxOhURM//9X5++YGarMew4SilFZD3hY4gQiQSBGIRFCEgpQsRxx5LlM0cZZs9R//bx8/ZLpCDilTc9uG7dTtcjZo7H/OfXbrzyhgctpA9m7XOU2t7df9n/3lubqIpEYscdO59FXMfZszPbijJtzEVf/MDbT1k6mEwdNpGXQwAVQiwYc9mLTylFfOA3JgzCYIn9UQTZavQEOKu2wb7zfH9uJIcKCcRe/x6+DgFQkADL4cQAsCWZt7Ku/AKYzT7xkOO0tTYKS9GHtlvXAAMYK9NskYHs5TYyc0N9dVVVbF+8Rlak9I9kv33xDZ84/+S3nLQkNZIFxEhV/H+uuKtnaIQUHbD3yWboPfXsxr7etOu5+UIuk8uVbM69+qztInDRV85vqKs+XJBy0FCxIZSnu3esHuiKup5h69MaQ2M5MlytGUYDlDJRV7PZXRh+Rdzz26pDLf+Z7hwIkbVSbHKLjImljNW+aDTpXwDtwybckgosd5Yer2itB0esM2HPIQ6b07kP9oSACAii/R0CgHsP4zDzPvK3FSm/uuZP/QP5r3/mg5+74GwFwCzRqLd5e88lV91F1sl2EMbn9p3dmpkQg4K58dbHiawKKfuyerLwgllT2qc1Wd9ABSrhMvPQ9o0FEwBzyPXFvyJ3TsJCwCA85i0chU1RwggqQM2mMRJri1UVoWKAiHHcR7HsBKWdVNrE0L+AIggKt6VpJBCisgswrDMjAvtkwmDRMb03bsOygrR9on3kKitSUiOZ//nlHz78d2e0NCSOWdZx5hlHpdIZAKiuil523f3bd/UqRXwQJktNoooAWUtNTc3lv3vgN7c86LoOEWqzdzwjIDPz4RJUOQRQUUgi8tJAr4NqNEpRgsq4pV5GOcj+Wat8IpuPchtCwNxSVVXtRQCkKxesHswAAYvNkuRyh3O5fBIYlQ8oo8mUggCk+nK5Xdk8lAFZmEUXDv3tRZZSMsGhO68VKb+45t6hgf4vf/QcEXBIffaCdxAia/YcZ1fP0H//4jZElAMSLFbeHrN8bnVVjEEAwfPVv37lsi9/79rhVN51FBEZsxckIB5W6S0H508EQMRhXejPZFwky71YVKCwaBbjbgxlwTG7ZIJqJyIIqEWmVNcQIgCu7S/0prQiEcZRQwXLQRJ+uS2LKYFEynJeSGEuL9vKRAgCMIsEGg9ojd/TDRJlsSxlGXEH729UigZSme9edsf57zu9Y2aLCbQx5uQVC047aXEylUGR2urY1Tc/umbdDqXUAdj3RGgML50z7czTjhgczjiKENH3I9+/7PaT3vvVn191TyqVdRyliKw7D/4C6BCY9dqwYUFgEBtY21eOGGNTg1XpEScqeCxzqxvt1jO7smCIEBGs9xkFcbIMV8HJRJTVnBSIMG1NFQCAi9+IzKgDgH3TwPZVneLiL5JDKFNCkXLVXUP9Q//20XeLCCoQECL694+e66AIgyJKZfLfvfTmgwG7iFz0uQ9OaapJptKu4yFAfaJqc2fXJ//jV8e/98vf/slNm3f0OkrZ7B5jDidt67WBCgAIMNjcFBGx/liEPbOdjEZaUIRKWspY/IARAcQpiXq746nuAqBwyfTH8rjKmI8WD7AXI4IoiGHVJCIIvprUYyx3MRAE4zB3kPlLIowIiEWn0KGAi4iQooHh9A9+ceffvPuMeR2tzEKkFClj+OQVC9/5tmP6R9KAkqiJ3nb3Uw8/9ZJS6gDseyJkllkzmm6+7HMzWur6BlMOETN7vtdQm9i6c+BrP7zhpPd8/YJ/u+ThZ162/m4riw5XwBwaqFglh3EyBWR3ikmYvGL9uZZBJzlcRKKOM7U6DgDJPD/XG4Cn9ii3sPi7aDIbxvrLDCBuTBbAJq0VbRWeoIAdNCkBI4fUTmEWQrzsmnsHhpJf+PjboUx5tbfl8x99V8xzRIQIC0Yu+vnN5kD9YESojTlmccd9137j7NOW9CVTmXzgEIHhiOs21lblspkrb3zw7X930Vkf/vZ1dzyeyeZLgKlAZazPF6Tc106TxhXZ1svLRPsyrO1CKRbFj1nTEZGQtEh9JDo1Wg0Am5N6ezoPCotImPQPy737Za6wUdiIIBDuGA4EgIpOMmGWQE8qCA/YYsEw99lKs0MjUpSi3qHU/1z+h/e/+5Rl89qNYSq2b1JExvDKZXPeefqxg8MZYKmJR+995MXb73tWKTow9lVE2pjpUxtuuezLV//owkWz2voHhtPZvBAyCCrVUJeIRt0HH1tz/oU/Ouk9X/v51Xdns3nHUUZEDi/5QgcIEkuGhUXMJEmLe1kaaXcXQ2NZDTRzY7y6OhIDgOcH8prZIZQ9XfaeU10ohALhtowkA0YsOsFYIJcD2A9ba19+aNFmQjkUJpDNcb7kynv7urs/+0/vYuYAuGwtEhZmgU9/9CzfU2xYQJRL37/01nxeE+GBXUBouxt+/ztPePiG//jldz5+1KJZ2VRuKJkVsakIUlMVq6utWrel88KvXXHKe7/xuzufcIiIqOIsBmExxhijtQ7EaBEBFtrNbWEc/RMExjLXbUgsYopcLuW+ecOmvarWJwKQJ7pyAM7ErhPjAp6jMo8ZhVEEWIBHvWEggIR9Ob0zXSjJMWGWQq4oDOUQ2SqGxEHrMsbdZ/zvh5Widg0kL77slvefd8rRi2cRUcRxFFHpz3UcQly5dM755544NJIFpOp47InnN95wx6NExAeqFxEiEmptIlH/gved/uDvvnHTr75w7tuPNcb0DiYNMyAawzHfa6itfmnzjvMv/NFHv/SLVDqniP6i61WEhYVtSRMABxJwmcoc5s9B6AnmojsXYTxO9mkdBZlWkwCAguGnegIg2uOdl/KYI4r1j8HEdpaKIJ/jHcO8qNZKERRtOJMruc8OkW2hDFqfh5AAHWT+Iovj0GXXPDCY1Oe94+StO/uMMUTKrg8YloGKYXEd56zTj73uzqcFAIX8iPre5bed8/bjqiLenpOp9/JjFDELMytFZ52y7KxTlj2/dstl19990x+f6R9IJWpigKiNiUc9ikeuuO6+9Zt33nDpFxpr44dHwN7Z34XN/svFBBYGIUYEBEIAJMCCmGxQsCVBrlIukgIU2PvaUlp+ym8rArYl6gBg20iwYThAhXsPE5csdSwXC6XkF1sDI8C4bjj/NoiHhxg2+YI9DotRzWIPvgPEDiKVObIPildYRCnq7Bq47Jp7/Lj69Ncu06GIUEAoRCTAhMRsK4ccBGY2BhEkFvHWvrT9tzc88MkPv90YpoNY6RFBKRIAYwwgLF/c/rP/+tin/uGc719yy7W3PiroxKOOMYYNNzXXPvTES//0xUtuuOSzh0c3qQOvV7EMLczCmhBQABGGC5mmSGxly7T6SGxXZnhTaiCZy49oDSIOkqccUkhhnpXsVX1nEE+ptngNADzfl0tlAs93tZTKUSbCBifYLVKWG4AyphslvjyYH/2U0SafsxuHTKoIkBgMU9HgoKwVFnTo4qvu2rFjx1U/+8KSOVMDI4RWRqOIrau3+Q/CAr7rrN/S9Q9f+KXjEDPGq2I/ueKu97/rpMa6qoPXiBDAVlkawyIyr33KL7/7ifefd8qF/3H5q5u6a6ujWksukObmhtvvW3X9rY9+6D2nHHz9zJsMKhjWXIQ2gS24NQYkYBTIsj5/8dEXHLGiJVaDAEEhv3N4cMfw4Ibk4PrBvi0jQzvTuaEgkwYtCITkIDoyZsEZZ4Jo5pjjtfpxALh/W4DkE6KwQZuECCI4Go2ZjAFG8yEFx0grFgbBLYM2aVIgzD9Rk/u+DrTeNeymiSU/Ax6wSCFFmzt7Lv3NH84647i/O/fkffnUsoXtN9z2yO/vfbYuURWJ+K9u7/3JVff856feuy/lxPvY0YIIAdAG7M84fvF91379g5/88WPPvFIdj4lh1uIquv7Wh//uPacQ/cVXQQozADuuSmXzFx594iePPEkbU9D5oJAvBKYanYXV9QvjdUHzzHQu25Ud2ZEa3pIc3JwZ6gpygyY/LCYfaipIAMU2eOFD0sa0xOJ1vgcgAgXJDuawCnxfuLhOh8kiYeQkjDciCAiKrTe2kc6SxRKmnokAEG4bDvKGfUIA4HyB85nwnAed70PWomMBdGzsk4sJIAeCOxEk+tGv/5gayn7xn99r68Noj+xumF1Hffbj593x5zVsWABq4pErrrvn4+87dUprA49WEExOuULgKFT7VnhMiKRUEOiW+sQ1P7rwpL/+Sk/fsO8qEXQ9d+P2ruRwprYmVt6i4C/CVinlMlknJQIqVFmjj26Z+omlKwu6AODkMnnPw2jEE2GtdSaTzZlCYArVAnP9eHuNOsGvGcnlBvPZrnxmp8526VxfIRhRkPNU3iFbMKtAgHWDF4u7Lov88KSWd1UN3XTPXVv6hgtV9YVITeAl0l5txomPkJ8hpwAkrAQcYAbQgI617hHAQatWjWZSigAo2JGT3pyZFlcACL3dODhYtFVC4/cATRQoJehIsR1aKIQPzJonUuu37Lr8yrvPessxpxw3n0VK/VB2v94rZlm5bM7ZJy+76Z6nG2qrHHI6u5Pf/cXtF3/jI2F5726+Til6YtW6ZDp97luOC+M2+8JJjioEurUpceFH3vnp//httK7asEaAQmAKBQ0A8Ca3WA5SqgiAMEohKJy/8CiHHM3BRT+7/q77n5nW1tzSWNfcUFOXiDbXx+oTNVUx8hyXHQTfAWQHVJ14cW2m5vVITg9lglQ2289Bn/CQkhEfsxF/xJjWmdWe62nhiOu849jFb1k0/fGHHn5x1dMmMuT6UXFcja5myrAaUbGcFx92a1Lk9Uq033hDASeNO2IcbTQY208GgSgMSJIkc7AxGUyLKxHJPrnKDKbhYKz4ces6CrA4QmV+QzgAdc56ty665Nb0SPYLHzuHEI0RUPvyQQGAz37i7Nv//ByzAJj66thVv3/4Hz7wV0vnTzdmT4JFEH5w6Z1nn3GclbL7yOTWNXzc0fPiUWXYEBKLqamK1lT58OYv8DpwqBABCxJjXri9runo1umZTEaQV7+0bWd3rn+wMwg2a9YsxlXK91Q04tXE/Poap6Yqlqjya6ujNVV+PBbxPMeLVzXGI41S28ECbBxUFPWdqmq/uWnpgvmBMSKgkYHZi9ccOZCiH/963ZTa/roWmdLkT2+NtbU21jVEqiAaCaLugEuO68RAKXa8ghcfoegAqx6jegpOZ0Z2ZExXhgezMKTF6GzBGBAwiNnf3+mdeiKMjdocWDTSYkFrk9MFEgWCiKIF9f6HNQyzo9Sq1Zuuvv6+d5x13GnHL2IW2rdOX45SzLxy2bz3vvXY629/rL42jgSDw5mLfnrzdT/5lADvgXvra2seWbXup1f+4VN//44g0HsVYuVWjud4ruuKABLlMtmlC6dHIr4xe9EYD2+pggBICAUjcxub68hJ5bLV8Wj7jLYXXt5ZHfcCdqxENxwYY1LpwsDgyMYthcAUhJkAyUXf92O+WxOL1CWqWhvrZra3zZg5fWb71OktTVOa6v2IM04pLohs//1tbX1d8aHUDr1hJ+ikq0xtYqS12Z02LT5rVk1HR6JjFrXG/ap4xHUjCqOEMVfFI74fcdH1hfwsYEpDV0bnjT6y3gek/OOr+Ik/O+88awyzHxwFWpvAiBJBRhHNktf6wE71zZ/eJNp84WPnEaIRHlequVdl8HP/dO5t96+yFkttdfzWe1f96dEX3nLissm9UggA4LsqURP96vevWbF8zvHL5wVaO/vQGYOFFdDa9ZuSw5nGukSBtev7//zhs+GwoAOBik2vErED5MQwT43GrTAnhPpEXDMDoACFNjc5Ch3lcNT3JVRwQlcxswTCfWnsHcms25GV57uQnncc9F2Mx/y6RLyxtqapIV5bFZ07a9pfn31S3/CQ0zUQx7jjxqLkJ5TpM2akL5vpXS9r1hpQWS+KTY3Z9hnR+XOqFszX8+fC7HZsbtPxKsd1PAEPJAIS86gl6gG4AIpTqdS/fhohGPXGHSROBAAhm9e5fIEQwqYzBZ1OZ/cLiNqw66i7H37+9j8+/pbTjz55xQLDrIgA9snosRmTxvCRS2ae+1fHXnf7I/WJKpti/eXvXXvC/y70XWeifW83/IhXXR1LDmY/9Mmf/u4XnzpqUUegNSHtQWez1yYsv7j63ojrE+FQX+qbX/q7lcvmGM305u/IekBQKWvCRUSIUutGsThLqLUx4TqeOB7ZhBcgApubD4SlSnexPVgRFAHaUCYK2CQmw0broLdvaNeu/ny+oIN8UMihyLyO5jgWnJ3dQEohRBFbmWKIw54aIUeHg42Eu3oLnZ3Bow+PAPqRRHxKa9Xc2dVLFyeOXOYsXgId7VAVL7G07tw+cP6F5tkXCHxTCA4y+mHDRcYwACVTmf6RjKsQGFCpbG64p3dQQLQ2rot7SMIMe88a9lxnKJX54neuZZZzzjwKmLUx6OxH+mZp7MC/XvD2G+95wrbwisfUqjWbP/utyy/9r0+IiDaGkHBsX3FFlBwcyeTyXX25c//huz/75sfP+aujAMAYw1IsKyhO3LRuZaukfeHbVz21ekPEj3b1Jb/wz+d85Z/PM4bJQZC/SKlSWhPJShhCVcwGFIG2lnrHd4FQoTO6ftom3EiCNtiBiCg2V1EQ2CAb25aVw4Z3yndcj5yIqwD8dAZnT21MNDYGL73oDydRkQIGQhRSYjxEXzAvUgDQSOD7QJ4CUiykGbZsz2zeVLjnnjS4frzan9YWnT/XXzrfbWzSGzblbr5dOnc6NXU83I2lcswDVcAsx1ml/M57nstnubbG14YJ0XWdG+549G/OPtH3vTI+niixbYwfFFEqnTv/sz/fsLXfiUcRSSkq6kv7EUUkIm3McUs7/vZdJ197y59ra+LamOb66t9e/0hNrPrb//YB13HKoYWILNzamLj0O/94+fUPPvHCxh07+s79h2//4/vO+PzHzpvf0bY7PWz91u5//59rbrrlMXRoakvskm/+4wfPPVEbVoQ4yVjcvwCohI3SMFQsEMkRx1EIZNvJSWN9dcR3bb8rKeahY5hsT0yCQmXPBmyDYkA0BoUUsm2rYluyshFG4Gw2P392WzTmmq5ed3iEfc+KKUUIQnEARzAPUAAJQAzbppKIAkTKiboOxR0ERwCN0es35ta9nLvNIIAD6FCUolViNAAgcrnUPICodu/gcDKV2ba957o7HvnVtfcpxN6+LIsoYEG46daH3prMXvC+05csam9oqGmpq55o6WrNPX1D27sH7nvsxUuvvmf7+p1OTVQX9L9/95pcOnfK8UtaGhPNTYly/t4XYZfPB7V11dnBITtsABEI1H9///rb7nnyH9//tpNXzp/W0tjcUOO6ytYNua56/7tOef+7Tnl01fo77n3ivodf/NW1919x00OnH7/4rScuOWr5vGkt9VHPZcO9Q6nnX95yx/2r7n7wxSCTO3r5nHPOPOaj739La1NtadbAwSaKHh4hSDscIup4thWcEamrraquiqWzBSLHNu4GsAM3hIAwTC4J+VBEmFEExeoAwICASEgEwChoE5aM0fPaW9Bx/B2dYHJAETHagkEhkQABKBQPpSAmCNcwBAQEUcDEQoKIBKQoFgWMI6FiQAA2AQkDOlLu9xq7Luw7R67fsGNH91AylZ0/q+3Siz7mug6AQ0gChlkDSDKZ7u4fCNZya0ttw7GLvAlQyQfB06vX7ehJgsinL3hH3PfsrIYgm0+l00++sKE+EX3LKUc21FYJ71MOoog4jurc1Tt3ZsOPv/8vIkxIAqB14BBls0E6m39s1ctTm+rfdvKy2kS1FMvEtDGk8MSj55149LzC5/XLr3Y++ey6J5979U9/XnPTH59hLiA5YiinC66nprfUff2T55628oijl7ZHfB8ADoNMloOCSljdIXawthR7o4mrFNrhGwCJ6nhtoiqdHaRiZ51iqiCG/41lQiJiAQFGBYrF2LxLUDZmSIL5Qt53adG8WYYNbt4x2jepVLFOoAQ9EQfABWVAjIChkvRDDLt2se2bxMCKsTiYBSTU06nY3TIslUJAwv152AgnHrtof0O64/bEo5Fz33bCvnxwH2FsHTAzp7d+7AOt+3U99mkaY0TAc5xlC2cuWzjzo3/7NqsLZHM5bQwIOR7G/MhY159RhIcZTg7cA0ZEwmH/IEJxiQDIZhbVxP366tiWnf0+IfFuzbmSIhc+HkZgELRjn0IrBtAA6Fw6M6UxMbtjGhbyzvbOYuM7gtHURlEIBCgADMggBsBAmCgWhtQESmNYcLSzEhQzYmC0u/FBKAvG8LjK0HHNMUrqne3IOimz2u5Zk3YkCzG9/wEK5rKzTuan2d1p7U4OSy7CoVykMBaNjL3m8OSE5Bx2IDlwqNiMSSwyIpLrK9fih0Vcz2usr2YjCMgTarB2p9Ug2qAmIBprqlh/mtYmk8ksPmFRc3NjLjUiO3YAOFje4F4AgRCRISzbsHn2jh3+aJuFSbnlbUtZuNiVQlCQBBgIzBj9S2AS3mKW8kFCOHZqn00fPMhHsr9IsIUCexYyiHgwI4pCb0UZ5IupB+Hz3PcfHo5qeoMP8juUtgoCAQkwIiKRHyZcoeXKpoYqYSo3jifel/L9ZdoYlhV+FQstOThy+Rw/Fg26enVvn7i2F++EfHsUEEQAVSweMzZtsTirJRQpYofcA9m0ZCnLNsa99yyeqFf8n1f5WTZ9nS/jwBi9ONjoDXHfXhcPGAEClsZnIohSVOrqDIDNjXWT1O9ae12KRXsYKgZjwjXFVtyIwHYUpzbxSHTZovlMSvX18MAQKAeLE1nDLxTDACKEEBaYCQiLKKsboC3mKnWSDFUxEkBgsphhMJOVv0x8zM+u3jg8kibPdwjSw+l5c2fOaKs3hsOWpwJU/IkTXozhErs/1P/CO2nVURDhotoTlmGVrmvSxXg4lTGGaxPxcSs3hH55KJ2hpPJxOCkNrR/XBiutvoBUHExT/GyxbnWMt4M5NPFYhMrmpJU+VZqoXi79iKizq7+zs78uUTWno600c7p8Xmw5hMbVApQ2iy/s9Zd/72i62qSVguW3cn+xflBqpTV+icBxqFwzn9JcbQc6livpAohcbKEymfdQwsbZAmKYjRgGNrkg19bWtGDWNC2IO7ogly3pWmPiGUIEQDDmHasTKA7/UKDUbkwBEiCEE7kZEGwF/B5sFUTU2mzb1dPaUv+/dzy+ZsP22vrqzu4+RHQchQKKwrgHTf5ClZ6O3W+fNyHagImdlkyE9kjE8IU9uHTMONMIEX9z40OX3/gAIhqb5C/h+RUVv6J4BqszW6elHXVhQWLfAgCyYy0QS5WSRISEREhlZGshwxdEoZVCVDJsiEiFR2K5H+LlV7f/6bHn62qrHnx89cDgcIi08GBkEWsylah02nGb9rZYeJfeKl8Lyj84Ws2HOOY3vM7OYhBQoBxkW2dFSADSVFvtOMjMYWdWZMFSHHqMej+6CIkAgLGyRJhZixgkCPJ6yfxZ9bXVaWFYvwUgAEAwgsQItiIFix3Iwg5GKBxaLzzGVioufmXalDXAba9KQDTl/mKcVNU578yVANhaVzWtqfbYpXMBZFff4ObNPSuO7Fj3aqcOgiWLOnr7Bnd09R25ePb2zp7+vtTyI+Z09fVv3LTryKVzqmIRAOjrT27e3rVowYx4JJrJ5ddt2JbPmvrG+NxZ03sHkps27Vi6ZE5B61c2bF+6cNZQMtPdk1QuFvJBQ228fUYrF93ESlEh0EE+v/qVzqAQOK5jxdqrmzqTqUwsHp03e4pDqm8ouWP7IADM6WiuisWMMS+/uiObyy9ZMD0aiQ4lU9s7+2a3t0YjkXWvbm+bUq9FMiOFaW31WpvNWzubGhtYsKdvMBr1c9lcLOa3NNVv2rqrvr6qrqZq646eOe1txnDv4FA2V5g5tUkp6ulP9vQNeJ7bPq3VdVRRJsMzqzd09SXndrTNnNlgNICIItq2sy85nOmY0RKL+UEQ7OodKATMxtQmqhrqE5u37HJdF1ACHbRPax3oT2rmhkR8V89QTVWsLlHdM5AMCkFba4OAGG3sFCcR7u1P5jUUCvn2aS025TmfL/Ql0yxSyOYb66prauKvk1RBCn2pisRRSsI4NQJAU111POobq9OQHfqItl5ktHHd5AYfCxhggeIgdMPm2OXzlOOICWT9egBklLIkedvkxXZF4mJVVRjSRio1aOFQiUCDJEiCKAQGihi2HiuG0de7EyxBYEe3sxFmFm3Yc9QPrrgtnQu27uq9+tZHFOHWbb1dXYOK1Kubuq+89WGlqDc5cul1d/uea8ubhtLZX1x7v+u4/UOpi6+4Qyl3Smv96pd3BIUglcpddsOD0YiP5Fxy1b0iMjCUQqSLL/9Dgc3QcKpkTttV55UN289+27Hts6c8/sImmzlx3R2PvPDq9qa6xPNrNqYz+ZfWb7/hjsdrE/HuvqENm3Zmc/lLrvmDARaQr/339V19QyLw3UtvCQKNhM++tGkkk3OV+sinf/DwqrWOo1a9uCWZyvYODg+ng+/87MbO/sHOXb1K0fd/cdvW7b2K6KdX3PWdi29Uirq6h55bvYWQbr/vqQceXRuLRJ5fveGV9dtLooNZzjztqDvvevyL3/qtUq7veyxwza0Pb9rWmw/4v35y89oN24nUpdfc98hTLxUCvX7TzqHkcHfv8A1/fOLWu5/asb13ZCS7aWv3V79/neu6l1551/2PrkWCh55+ecOWTkTcvKP3c9+6EhGNYUS64Y6nr7v10YFk+ivfuy6Zzlr19T9/8L8vvrx1MJlet2k74v7ZSwcClZJQQEJAsBPPAIAACRWwVFdF43Gf2YCErY1Iit2/x/pQSx0tQvECVvtiEQEUZo7HYkcvXcggUMjpzVsRHORSHWNofoQKQAiNsCEWsCCLQlGIClABKAQFZDunUFEPDOsurcc5Vg3l4frd+oKQyCFUtlVpQ23NGccvvuOBJ09duWzrzt5sQQ8MZ049cSkA1CbiU6Y0AkBNVbx1SpPnOpbFoxGvrq7Gc5zb7l01o61p6cL2mdOb//odx3ueU1UVicUiGzfv3LCxs6am2nOcxfNmLF04IxKPHLm4Y/mSeWyjtcUMrKeee/XZ59dlh4ZvvvcJANiys+/p1Rv/+syVM2c0f/DdpyaqYr++8U9vPWV5+4ymM09fvnzJnLv//ByBs2zBrBXL5y/omP7bmx6oq61uam6MRaMI0DqlLuL7vnI/8sEzLrv2Tzu7hhcumOG4OH9W64pl7ZFY5JhlHSuPXqQI6xsSNYlqInrv2Ss27eq//b5n5s+Z3tZan0ymbrzrsfectXL2zCnvO/e0pYtnSdGYAZDmhsTNv/7q1s6B933sJ8zy3EtbXli/9bSVC485ov30ExdffNltSlFtbXVzU/30tpajlsxOVMVPPHb+lKZES3PtaScui0Tc446eF/Ui/ansqScue3rNqwBAxpx47GIRLqQLQQCr1m6y+mRDQ6KmOn7sEXN6u/tG0nkR8DyvqsZrqkvMmd16xOIOa629TraK5R0HPYdU2A1SIQNUxfy6mpg2IkhcZGimstV9UpEStuoqWWNQCPTUKY3zZk8NRGgoJdt2Abnj2lRS6AsTRinrBFuSNri7+cNKxrXmR2962z7+aM8ja54RoYC8669WrHph89pNOxYvbL/mtocbG6qrYxGrtQdBAGBbbBoAUErZxczOLu4dGHJ9FwBGMvkf/er2zl39hJTL5QuFQsFoCAcvSyafQ4ZsPi/WsRga4jSUTNfUxM4+c+XnP37ets6uTDZXyBdGRkZssNxeav/AcHVVrOjmhp6BkXhV3N7w9tlTc/lAAPKFbCiIDQBKNgiOWNDxxU+896vf+21n14BDjghoww5CLqNDGwZRRANAPjD//f8+9Mf7nrrx3idqE/GB4bTrRFyPjDYPPLH2jw89W/QNgADkgnxDbc31P/9MxMFHn3llJDXiu641uo5YMKVgbNzJbNy666nn1vcnhx3HYZagEOQDwyyEhICnnrDwxjsfdhF7+1KPP/3KtLZGx3FG0rln1766Ynn79Tc/Ulp2+waT//mj3739rJVTm2sLQQAARpuX1m9/8JE12WweEF9zqTL+FEjOqPvLNgtV9bU1RnNoKNuGDKXq99GvprJ0ShExYqSUL0RE+UKwZMGc+vqEUYp2dlN3LziO7akFxdHeo6kARShQaVAESGjM21HfzFBUX7DYqM821QDN4MScxQvDyMseHcEisn1Xd09vqmRbT5/aaDQ//9z6Cz/0zhtvfnj+rFYRBoBsNhgaTgNAXuu+wZFsLr9xW0/f4LCIDCVTInLWGcfc8+BzW3f2eg49/8o25bpBYARw4fz2ZYs6RjJZbbS9qX2DKSNS6oVpr+uex56bOa2pOh5raa6dPa31Z1f+YU77FBfcu//8vAhs2dZdCIIVR86/9Mo/5gtB30Cqpy95yopFDz66prt/2Bh+bs36M05YigBBNr+lq78Q6OGRdCwaEWM2bd21eM60d79z5cW/uiMejyMKoiSTGVOU/6l0ThsBgGQqpxC//W8fuuLqu9a92jljagsX9IOPvaActWVH3wsvb7UaEYsg0u9ueaRzVy8ATJtZF3HdoxZ3bFjfubNrSCl6YtX6Fcd0AEAha5YsnPnWU5ZNaWwItCZCq0sTIREy89tOOfL3tz+VqI2deerSX15771FHzAWAta9smz2z7Zy3HNM7lFqzcRsA5Aq51ubEP/3tmTfe/sjmLbsivgcARvi44xac9/bjCcn2edp3Pldf//rXD9K/HjATgO84UuYTfGr1phfXd/oRz7JzyUwuIQqxvIlwiXOZWQsLiBBBJp350HvPOGb5grwi8+dH+cYb0Ysyc7lPw2ZiFgFQpjsVfY9YhFapFT0VlTYphfyCHC1eXP3vn0dF1t+MiPl8vrure+bMmVLmOSWikWx2cChTXxOfOb3ZcZRNc5s9s2V+x/QpzYm5s1rbp7fY8Re9/SMR113QMSWZygUZHeSD9Zt2zpnVGhQ4n9ez25va25qmT2l4+rmXhwbTy5fOXtgxdWgwnUylFs2fnklnBgeH586eEo9Gk6nMUHJk7swpNVVRa6IQ4XAq+/jTaxfOm9FYV8MCruvv2tW/eO7U00444rGnX+7p7mF0Wpvrjls+r6t3aMOGzmw2qG+obp/a1NZc+8xz6wYGkgvmzVi5fC6DzJrW/OSz63t6++e2T2ltqh8YTnX2JDumtyycO719WlNDXSzqe0OpzMatXR0zmxtqq9O53Matu2ZObWppSKx9aXNtbWJKS92KpfMckhnTmo9aNuexp18e6E8qRaetXFyfqLKeN4WQHMk++dzLm7b3t09vOeP4xX7EbZ/e+tCjqwcGhw3ju89aiSxPr94YjbjzZ7fZjFsQefLFDaxl+aJ2BATkqO/7UW/Zolkz2hqiUX/J/BnDqcydD6w6ZeURjfU1g8nM5i27li+ZvebFral09i0nHtHWXH/DLY8umDM1GvMefupVEe7c2bNxU9f8OVP3q5cfHuwcGREtAgJOsSWuMey6zqXXPXDxb+6rTVQZYSyzUqwvsuSPYjZ2ZTeGgY0xgRjNhtlo5iCfHbn2ki+vWDY3R07my98sfOdbFKs3Wo/GLkdD/aEcKWWZSbmbWsqyoUOUSGlGm6Nck+uLfvNbdV/5vAQaHGUPTiaTa1avOenkk8a1GsHJUo8x/DlhJCTMOy+FJiZ9HiLMTGOqC8MlhW2QqBhYLPtGLi9rCIMhtioovACwC6UAo21nKYxlmWzF4rCwgwALAyCNjTwUO7yJ7dMnYOzYDSIUZqvdhidhQUIDDCbMBih9vBDoom02+ihs0CabK8QinlVJHSQAyGbz0ahvmYcU2VSKYvyEoZTwh6GVWi4NDFgPUOj/VQjG3j4WQjACriIWKQSB6ziIVMgHWutoxCVF+5VacdDNjQAUor0F5YmQbS11xXlVE4MoVkOiUU9YWUOjYkISFgq6bUrTgo4ZbDSRozdsLLe2cUJqx6j7SsZlA+BkhxWzU5A4yEpre9UF54MIjM3+QJo8/mM0j0visiuOVTZKM+OtpLTjS1mYEEXCczKzIkIiwxzyEFt9QIp4A+awHl1AjLEsjuUOBmMMhhnZYJO8FBFbFidiW1oMaBt/WXWVQgcR2DiM/QmlPVLsvWdfUPhzqPh14fEEUOrAz8yECDR6B6xXxnOd0p7SM7MV9rGIZz+uiueJRn1j2AZwwu5uowowwuj/YdjRsL2ZodWEqKAYxxMApUhEUIWDdW0tQMTzbKFbJOICuAeQLnAIkvDHje+xt6axrko5ylqlguN8SjjpWGcBwdBKZ6VUwfDCee2JmnghKECQg63bAVyZpJfU5F2JJw7y4vJUGrApB4CKCoV04lsXu1OaxWgYq7wWCoV9TG8pCy/iWEMubHWkMGS48AylqFlRLcTROBpNTAZTu89lHM3yKmq2amy6kAp5ffwVTnwx6tuc7OdM+nriR0r15BNlaYh8kXFfXb5n38zjMT9Qxj7/Yrvg0Ust3z7ghJpDYNbjZNv11bGoq4xomcjGpemM46eO2B6RKGhTuOnIJXMAQJQDA4O8swvRFRY80IsenUhkcweUIqQg2xP7zJcSF3xItAZS5dcTjUbnzZsHAIfX9M8Kwf8ZVCZFTk11NBpxeXeFojjZajAa2iQWjPqRI5d02OXWdHZL/0CYPyPjAMCTJauX99PGUlYDKoVEqAgRMTei88OxL3614Qf/AUbjWPVGRDzPmzp1qhzeAw4r9PoltuwGB4lEvDoWHRlJoTc68LrMKQUTGxza4J6AAEqgTV1t9cxpzWAMKmU2b4FcGiPxcUEVGTV7izpe0SEWVnQzA7NoA6IRDIBm60SmqHvaqbVf+kz8zDOADSgSGN8IpaSy75fgmqBU7uHd3bwpY5XKcQomTjhRyU8ugntIYtvj2jbp7NlDqWuMexMrUCnaf/GIt3hOy5Ztvb4fNxx6phDs0N2wGnj0yaMtq0RUSMwASms9fWpTc311oZDnaKzw8jqBAIjAFOcQY+ghsqckZmENxgBoAQPAAsKgEHyJRLA2QXW11NykWlukNq7mzI6cfrK34hgEEKORlADKJKMs91X1KnVexcOCJw4tSRn8sTRhsKhQhHnLtlFtmDJYtkqUVPVwfKKILc0RKL/dXOIuGNvu9ZBqzs5rd3/e/daj/vDgi5ZpkRFR2cGoiMXgbZm0QUQBYhBAVIhEGPE9QshpI8bo59cqAmBGrZEZxeJBCARACTgm4kNtAhI10NzktDTDlFZn6hScMc2d1ua0NGFdPdXVKN8fYxixABtQKsw5P1Cmtm2JA6M1G81ibIYYs2YxzAEbhnAQoGZmYS1iRLRhzcaOUGZhzWxsYycEFkZANgZLrvVSSjBCcdIslGJERKRcxxXyB8RRDjnoKiAQQkJC6wZxkBBL42mBkEjZckaw0QtU4fJDAFLcYV2RNiPbdrKCYka+dWyWsnaZQBWjXDbUHGFjNQRUxGQ7htipmCThtOXxvE1l4gh3I6AmfUhqz4x4iFTo1wQqRMTMK4+cd9rKeX96bH1jokobhtGlAHc/rtGuIBiJOJu2dXf3JGurvUwhz5k0sRZFOlYNtTXQ3AiNjdzShK0t2NwELfXQ0kyN9W5trUrUYSziKscp5gKo4mKGIrby1YYkgAiUOiSrQiAmowuZIMgVTI51JiiM5HNDhUK+oIcKmYwupPO5dD4YzmfzQSFndLoQjBSCHAeBcIFNIQgCY/IsRoCNDoQFQEvoYWbmAggLK0EBZNDCDFw+3AnBIXdQ4129EfKJFJCACJKyYQhmY7FmY6+MYHVTJQpQC5ELHhIYFEAhLpZiIzIiip0pYCu5rRjHUqRDbBseAQCD6CApIgMgwPqqbc8uzg5llFKKCBEcJYqIyJACN4IK0VFApBBFofJcVD66HruKlBJXgeeS64LriR9xfBcQwFPouqB8jPjsuRhxJeKB50E0Bm4EqyPK91U8IlVx8CIqEkXPJc8nzyXXOSTi5aBDkLshG0/Y1TP4kS9e3tmbSlTFtNYUBvfGJN7bKi0OQ4JhpbsiTA5nPnDO8V/75Lt6BlL5Tdtw40aorcsl4lAVwepa8nx2FNpSBwCHhQQUokIgkPAB2coEpcjWirx2jqyD85GxgBEWKyhBNBthMcLGBmeZAyNGWMQEDAFb8QXG9kyzwooZA+MMB8AEiBpskhCx0cwgYrRhtoMrRMAYMRgI28fEhkXYGGbDLCLGpoCzFmENbIzND9JaMxsBsZNaNYrWWsTGJMl+jJgZ2YBC1h/pfrUtGAmE0ZZCmHCREgZhRNRl8S4gUKhAkICUbcEuBIhEEVc8X5THCI7voetKRKl4DNwoRT2O+OL7GI+RF6FoBD0HIx75EXBcVC44DroKXCI6NPLgtYIKFMcPbNjc/ZmLrn5161BtdcRxkY1dmEwpFF2CSlFUSjiBWCCTzX30Ayf9/btPKginAjH5gmjNOlACisjKH1KkSClntPrJbpbqokr/vx5KuYx36o3rRhFaNKFjEKlizLw+9tKh0MFeU6gws7iuMzCU+sEV99z+0As6kHjEVy46SIJQ9GaN9gSzc4Ft1axlvVQ6d/zRsz98zrHzZ7a4nmNYjDGkVLH+FwmJlP1H2eI2AVCkyCY7Y9ijCMuq4d6Yhu8k+2QPB0yM4Mp+fcHujxo122QSsMteHV22ipcm9snD/b4Lk9TY4e4dJ4ivqUPltYUKABjDjiJSuOrFTbc/8NJzL2za1Z/MBTrshlNszwVI9gUDgLAdny0gRDSSyUYdWjSvZf6cltlTW5vqEq7rIIJywPM8T7muqzxPOaQc13Uc5SjlOsr1XNcJBYtDynXIcZ3K+vr6ECIefvGo1xAq1stk2DCz1iYa8QCle3B467bezdt6+gZSxgATEACwBMIiQgzCrEGYDRhhECB0EUU4HxQAHaXEJVcpx3Ud8hzPdVxSDinlsKOU47oR34n5vu+7ftSPuo7nuY6LvqNq4rFYLAqV0HuF3shQsZVMxjAzI4rjICGyiDFsK5xs0xVjjAYWFjAswtpWMooYYhLlKqVcx8bUkUgppWyHF7ItYBGRAFHZ3iwq7CZpnaJS1v6nApUKvaHiKpNIZKXItizK5QzbbhO2K6GEOfEc1g4LjGmwiMAEAgVtMGBlG40gEhlrrGO4qRBNqUcImuIbxYhJBSAVemNDBcP+W2Oa5RTTvK33kEsjRWUMTYo3KkmQ4otwszitoVQ3RkgTk14rVKE3qAIGxaJ5CIs3WCbQOF/epDtLHB+2qxqLkxIUwndxFDBh3gxVoFKhNzxUAEYHO1m3WLn4KMFjEoBN6A44riKi9GJ0f6njfkWeVOhNCZUyAITIAZkoSRCKBb0TPmIbjo1OyUYoh0q52Kk80Qq9uc36MsulaMDI+LqTEtl8wXD6XRlUxp2rgo0KHbZSpUIVevMSVW5BhSpUgUqFKlSBSoUqVIFKhSpUgUqFKvRmpf8PHpDWgP07pK8AAAAASUVORK5CYII="
        self._logo_dark = tk.PhotoImage(data=self._logo_dark_data)
        self._logo_light = tk.PhotoImage(data=self._logo_light_data)
        self.header = tk.Frame(self, bg="#09090B", height=92)
        self.header.pack(fill="x")
        self.header.pack_propagate(False)
        self.header_logo_image = tk.Label(self.header, image=self._logo_dark, bg="#09090B", bd=0)
        self.header_logo_image.pack(side="left", padx=(14, 10), pady=1)
        # Faux 3D thin red title: layered labels create subtle depth without a heavy font.
        self.header_title_frame = tk.Frame(self.header, bg="#09090B", bd=0)
        self.header_title_frame.pack(side="left", expand=True, fill="both", padx=4, pady=4)
        title_text = "TWILIGHT ACCOUNTING SOFTWARE"
        self.header_logo_shadow = tk.Label(self.header_title_frame, text=title_text,
                                           bg="#09090B", fg="#606060",
                                           font=("Georgia", 20, "normal"), bd=0)
        self.header_logo_shadow.place(relx=0.5, rely=0.5, x=2, y=2, anchor="center")
        self.header_logo_highlight = tk.Label(self.header_title_frame, text=title_text,
                                             bg="#09090B", fg="#F2F2F2",
                                             font=("Georgia", 20, "normal"), bd=0)
        self.header_logo_highlight.place(relx=0.5, rely=0.5, x=-1, y=-1, anchor="center")
        self.header_logo = tk.Label(self.header_title_frame, text=title_text,
                                   bg="#09090B", fg="#FFFFFF",
                                   font=("Georgia", 20, "normal"), bd=0)
        self.header_logo.place(relx=0.5, rely=0.5, anchor="center")
        self.datetime_frame = tk.Frame(self.header, bg="#09090B", bd=0)
        self.datetime_frame.pack(side="right", padx=18, pady=5)
        self.date_label = tk.Label(self.datetime_frame, text="", bg="#09090B", fg="#B8B8C0",
                                  font=("Aptos", 17, "bold"), bd=0, justify="right")
        self.date_label.pack(anchor="e")
        self.time_label = tk.Label(self.datetime_frame, text="", bg="#09090B", fg="#B8B8C0",
                                  font=("Aptos", 9, "normal"), bd=0, justify="right")
        self.time_label.pack(anchor="e")
        # Backward-compatible reference for existing theme refresh code.
        self.creator_label = self.date_label
        self.update_header_datetime()
        # Modern tile-dashboard shell: fixed left navigation + page workspace
        shell=tk.Frame(self,bg=BG)
        shell.pack(fill="both",expand=True)
        self.sidebar=tk.Frame(shell,bg="#09090B",width=235)
        self.sidebar.pack(side="left",fill="y")
        self.sidebar.pack_propagate(False)
        self.nav_buttons={}
        self.workspace_label=tk.Label(self.sidebar,text="WORKSPACE",bg="#09090B",fg="#E5E7EB",
                                     font=("Aptos",13,"bold"))
        self.workspace_label.pack(anchor="w",padx=14,pady=(18,13))
        # Responsive workspace without page-level scrolling. Individual data
        # tables get their own scrollbars; action buttons remain in the viewport.
        workspace_outer=tk.Frame(shell,bg=BG)
        workspace_outer.pack(side="left",fill="both",expand=True,padx=8,pady=8)
        self.workspace=tk.Frame(workspace_outer,bg=BG)
        self.workspace.pack(fill="both",expand=True)
        # Persistent branded footer shared by every page.
        self.dashboard_footer = tk.Label(
            workspace_outer,
            text="© 2026 Twilight Accounting Software  |  Developed by Abhishek Mishra  |  Simplifying Business Accounting",
            bg=BG, fg="#9FA3AE", font=("Aptos", 9), anchor="center")
        self.dashboard_footer.pack(fill="x", padx=12, pady=(5,3))
        def _responsive_shell(event=None):
            width=shell.winfo_width()
            sidebar_width = 165 if width < 900 else (195 if width < 1150 else 230)
            nav_font_size = 10 if width < 900 else (11 if width < 1150 else 12)
            self.sidebar.configure(width=sidebar_width)
            for nav_button in getattr(self, "nav_buttons", {}).values():
                nav_button.configure(font=("Aptos", nav_font_size, "bold"))
            workspace_outer.pack_configure(padx=4 if width < 1050 else 10,pady=5)
        shell.bind("<Configure>",_responsive_shell,add="+")
        self.pages={}
        self.build_dashboard()
        self.build_entries_page()
        self.build_entry_tab("SALES ENTRY","sales")
        self.build_entry_tab("PURCHASE ENTRY","purchases")
        self.build_expenses()
        self.build_parties("Customers", "customers")
        self.build_parties("Suppliers", "suppliers")
        self.build_reports()
        self.build_settings()
        self.build_about()
        # Place the small version caption immediately below the About nav button.
        self.sidebar_version_label = tk.Label(
            self.sidebar, text=f"TAV Version {APP_VERSION}",
            bg="#09090B", fg="#9CA3AF", font=("Aptos", 8), bd=0
        )
        self.sidebar_version_label.pack(anchor="w", padx=14, pady=(0, 8))
        self.build_capital()
        self.show_page("Dashboard")
        self.refresh_dashboard()
        self.load_theme_preference()
        self.bind_all("<Double-Button-1>", self._date_entry_double_click, add="+")

    def page(self,title):
        f=tk.Frame(self.workspace,bg=BG)
        self.pages[title]=f
        b=tk.Button(self.sidebar,text="   "+title.upper(),anchor="w",command=lambda t=title:self.show_page(t),
                    bg="#FFFFFF",fg="#202124",activebackground="#F05A45",activeforeground="white",
                    font=("Aptos",11,"bold"),relief="flat",bd=0,padx=10,pady=16,cursor="hand2")
        b.pack(fill="x",padx=7,pady=9)
        def on_enter(_event, t=title, btn=b):
            # Match the Dark theme's red/orange accent in BOTH themes.
            # Keep the currently selected page accented even while hovered.
            btn.configure(bg="#F05A45", fg="#FFFFFF")
        def on_leave(_event, t=title, btn=b):
            dark = getattr(self, "theme_mode", "Dark") == "Dark"
            selected = (self.current_page == t)
            btn.configure(bg=("#F05A45" if selected else "#FFFFFF"),
                         fg=("#FFFFFF" if selected else "#202124"))
        b.bind("<Enter>",on_enter)
        b.bind("<Leave>",on_leave)
        self.nav_buttons[title]=b
        return f

    def show_page(self,title):
        self.current_page=title
        for frame in self.pages.values(): frame.pack_forget()
        self.pages[title].pack(fill="both",expand=True)
        # Sidebar Reports always returns to the Reports dashboard/home hub,
        # never leaves the last opened detail report on screen.
        if title == "Reports" and hasattr(self, "report_home") and hasattr(self, "report_detail"):
            self.report_detail.pack_forget()
            self.report_home.pack(fill="both",expand=True)
        if title == "Entries":
            # Every sidebar Entries click returns to the landing workspace,
            # never leaves a previously opened transaction form visible.
            if hasattr(self, "entries_home") and hasattr(self, "entries_form_host"):
                self.entries_form_host.pack_forget()
                for frame in self.entry_tab_frames.values():
                    frame.pack_forget()
                self.entries_home.pack(fill="both",expand=True)
            if hasattr(self, "entry_summary_labels"):
                self.update_entries_summary()
        for name,button in self.nav_buttons.items():
            dark = getattr(self, "theme_mode", "Dark") == "Dark"
            selected = (name == title)
            button.configure(bg="#F05A45" if selected else "#FFFFFF",
                            fg="#FFFFFF" if selected else "#202124",
                            activebackground="#F05A45", activeforeground="#FFFFFF")

    def build_about(self):
        f = self.page("About")
        tk.Label(f, text="ABOUT", bg=BG, fg="#F4F4F6",
                 font=("Aptos", 24, "bold")).pack(anchor="w", padx=24, pady=(20, 6))
        tk.Label(f, text="TWILIGHT ACCOUNTING SOFTWARE", bg=BG, fg="#F05A45",
                 font=("Aptos", 18, "bold")).pack(anchor="w", padx=26, pady=(12, 4))
        tk.Label(f, text=f"TAV Version  {APP_VERSION}", bg=BG, fg="#B5B5BE",
                 font=("Aptos", 11, "bold")).pack(anchor="w", padx=28, pady=(0, 18))
        panel = tk.Frame(f, bg=PANEL, highlightthickness=1, highlightbackground="#F05A45")
        self.about_panel = panel
        panel.pack(fill="x", padx=24, pady=8)
        panel.pack_propagate(True)
        tk.Label(panel, text="Developed & Copyright © 2026 Abhishek Mishra. All Rights Reserved.", bg=PANEL, fg="#F4F4F6",
                 font=("Aptos", 15, "bold")).pack(anchor="w", padx=20, pady=(18, 10))
        about_text = ("Abhishek Mishra is the creator of Twilight Accounting Software, "
                      "a practical tool shaped by a belief that everyday business accounting "
                      "should feel organized, approachable, and dependable. With attention "
                      "to detail and a spirit of continuous improvement, he brings together "
                      "useful features and a straightforward experience to help make routine "
                      "record-keeping simpler. This first release marks the beginning of "
                      "the journey—with more thoughtful improvements to come.")
        about_label = tk.Label(panel, text=about_text, bg=PANEL, fg="#D0D0D5", justify="left",
                 wraplength=700, font=("Aptos", 11))
        about_label.pack(anchor="w", padx=20, pady=(0, 20))
        contact = tk.Frame(panel, bg=PANEL)
        contact.pack(anchor="w", padx=20, pady=(0, 18), fill="x")
        tk.Label(contact, text="GitHub:", bg=PANEL, fg="#F4F4F6",
                 font=("Aptos", 11, "bold")).pack(side="left")
        github = tk.Label(contact, text="https://github.com/avshek256-prog", bg=PANEL,
                          fg="#66B3FF", cursor="hand2", font=("Aptos", 11, "underline"))
        github.pack(side="left", padx=(8, 18))
        github.bind("<Button-1>", lambda e: __import__("webbrowser").open("https://github.com/avshek256-prog"))
        tk.Label(contact, text="Email:", bg=PANEL, fg="#F4F4F6",
                 font=("Aptos", 11, "bold")).pack(side="left")
        email = tk.Label(contact, text="avshek256@gmail.com", bg=PANEL,
                         fg="#66B3FF", cursor="hand2", font=("Aptos", 11, "underline"))
        email.pack(side="left", padx=(8, 0))
        email.bind("<Button-1>", lambda e: __import__("webbrowser").open("mailto:avshek256@gmail.com"))
        def _about_resize(event=None):
            # Recalculate paragraph wrapping against the restored window width.
            about_label.configure(wraplength=max(260, panel.winfo_width()-48))
        panel.bind("<Configure>", _about_resize, add="+")
        f.bind("<Configure>", _about_resize, add="+")
        self.about_thank_you_label = tk.Label(f, text="THANK YOU FOR USING TWILIGHT ACCOUNTING SOFTWARE.", bg=BG,
                 fg="#B5B5BE", font=("Aptos", 10, "italic"))
        self.about_thank_you_label.pack(anchor="w", padx=28, pady=14)

    def build_settings(self):
        f=self.page("Settings")
        tk.Label(f,text="SETTINGS",bg=BG,fg="#F4F4F6",font=("Aptos",24,"bold")).pack(anchor="w",padx=24,pady=(20,6))
        tk.Label(f,text="APPEARANCE AND DATABASE MAINTENANCE",bg=BG,fg="#B5B5BE",font=("Aptos",11)).pack(anchor="w",padx=26,pady=(0,18))

        # Responsive two-column grid: two cards on each row, avoiding long vertical overflow.
        grid=tk.Frame(f,bg=BG)
        grid.pack(fill="both",expand=True,padx=20,pady=(0,12))
        grid.grid_columnconfigure(0,weight=1,uniform="settings")
        grid.grid_columnconfigure(1,weight=1,uniform="settings")

        appearance=tk.LabelFrame(grid,text="  APPEARANCE  ",bg=PANEL,fg="#F4F4F6",font=("Aptos",11,"bold"))
        appearance.grid(row=0,column=0,sticky="nsew",padx=6,pady=6)
        tk.Label(appearance,text="CHOOSE APPLICATION THEME",bg=PANEL,fg="#F4F4F6",font=("Aptos",12)).pack(anchor="w",padx=16,pady=(12,8))
        self.theme_choice=tk.StringVar(value="Dark")
        row=tk.Frame(appearance,bg=PANEL); row.pack(anchor="w",padx=16,pady=(0,14))
        tk.Radiobutton(row,text="Dark Mode",variable=self.theme_choice,value="Dark",command=lambda:self.apply_theme("Dark"),bg=PANEL,fg="#F4F4F6",selectcolor="#34343A",activebackground=PANEL,activeforeground="#F4F4F6",font=("Aptos",11)).pack(side="left",padx=(0,18))
        tk.Radiobutton(row,text="Light Mode",variable=self.theme_choice,value="Light",command=lambda:self.apply_theme("Light"),bg=PANEL,fg="#F4F4F6",selectcolor="#34343A",activebackground=PANEL,activeforeground="#F4F4F6",font=("Aptos",11)).pack(side="left")

        updates=tk.LabelFrame(grid,text="  SOFTWARE UPDATES  ",bg=PANEL,fg="#F4F4F6",font=("Aptos",11,"bold"))
        updates.grid(row=0,column=1,sticky="nsew",padx=6,pady=6)
        tk.Label(updates,text=f"Installed Version: v{APP_VERSION}",bg=PANEL,fg="#D0D0D5",font=("Aptos",10,"bold")).pack(anchor="w",padx=16,pady=(12,6))
        self.update_status=tk.Label(updates,text="Check GitHub for the latest release.",bg=PANEL,fg="#B5B5BE",font=("Aptos",10),wraplength=360,justify="left")
        self.update_status.pack(anchor="w",padx=16,pady=(0,8))
        tk.Button(updates,text="CHECK FOR UPDATES",command=self.check_for_updates,bg="#F05A45",fg="white",activebackground="#D94B38",relief="flat",font=("Aptos",11,"bold"),padx=14,pady=9).pack(anchor="w",padx=16,pady=(0,14))

        reset=tk.LabelFrame(grid,text="  DATABASE  ",bg=PANEL,fg="#F4F4F6",font=("Aptos",11,"bold"))
        reset.grid(row=1,column=0,sticky="nsew",padx=6,pady=6)
        tk.Label(reset,text="Clear all accounting transactions and start from zero. Customer, Supplier, Item and category masters will be retained.",wraplength=380,justify="left",bg=PANEL,fg="#D0D0D5",font=("Aptos",10)).pack(anchor="w",padx=16,pady=(12,8))
        tk.Button(reset,text="RESET DATABASE (TRANSACTIONS)",command=self.reset_transaction_database,bg="#D84343",fg="white",activebackground="#B52D2D",relief="flat",font=("Aptos",10,"bold"),padx=12,pady=9).pack(anchor="w",padx=16,pady=(0,14))

        backup=tk.LabelFrame(grid,text="  BACKUP & RESTORE  ",bg=PANEL,fg="#F4F4F6",font=("Aptos",11,"bold"))
        backup.grid(row=1,column=1,sticky="nsew",padx=6,pady=6)
        tk.Label(backup,text="Save a portable full database backup, or restore it on this/another installation.",wraplength=380,justify="left",bg=PANEL,fg="#D0D0D5",font=("Aptos",10)).pack(anchor="w",padx=16,pady=(12,8))
        brow=tk.Frame(backup,bg=PANEL); brow.pack(anchor="w",padx=16,pady=(0,14))
        tk.Button(brow,text="SAVE BACKUP FILE",command=self.save_database_backup,bg="#2878D0",fg="white",relief="flat",font=("Aptos",10,"bold"),padx=12,pady=9).pack(side="left",padx=(0,10))
        tk.Button(brow,text="RESTORE BACKUP FILE",command=self.restore_database_backup,bg="#168A62",fg="white",relief="flat",font=("Aptos",10,"bold"),padx=12,pady=9).pack(side="left")

    @staticmethod
    def _version_tuple(value):
        value=str(value or "").strip().lower().lstrip("v")
        parts=[]
        for token in value.split("."):
            digits=""
            for ch in token:
                if ch.isdigit(): digits += ch
                else: break
            parts.append(int(digits or 0))
        return tuple((parts+[0,0,0,0])[:4])

    def check_for_updates(self):
        self.update_status.configure(text="Checking GitHub Releases…")
        def worker():
            try:
                request=urllib.request.Request(GITHUB_RELEASE_API,headers={"User-Agent":"Twilight-Accounting-Software","Accept":"application/vnd.github+json"})
                with urllib.request.urlopen(request,timeout=8) as response:
                    release=json.loads(response.read().decode("utf-8"))
                tag=release.get("tag_name","").strip()
                latest=tag.lstrip("vV")
                url=release.get("html_url") or GITHUB_RELEASES_URL
                notes=release.get("body","").strip()
                if not latest:
                    raise ValueError("GitHub latest release did not contain a version tag.")
                current_newer=self._version_tuple(latest) <= self._version_tuple(APP_VERSION)
                self.after(0,lambda:self._finish_update_check(latest,url,notes,current_newer))
            except Exception as exc:
                self.after(0,lambda e=str(exc):self.update_status.configure(text="Update check failed (check your internet connection)."))
        threading.Thread(target=worker,daemon=True).start()

    def _finish_update_check(self,latest,url,notes,is_current):
        if is_current:
            self.update_status.configure(text=f"You're up to date. Latest release: v{latest}")
            messagebox.showinfo("No Update Available",f"You are using v{APP_VERSION}.\nLatest GitHub release is v{latest}.")
            return
        self.update_status.configure(text=f"New version available: v{latest}")
        prompt=f"A new version of Twilight Accounting Software is available.\n\nCurrent: v{APP_VERSION}\nLatest: v{latest}\n\nOpen GitHub release page?"
        if notes: prompt += "\n\nRelease notes:\n"+notes[:1200]
        if messagebox.askyesno("New Version Available",prompt):
            webbrowser.open(url)

    def save_database_backup(self):
        target=filedialog.asksaveasfilename(title="Save Twilight Database Backup",defaultextension=".sqlite",filetypes=[("SQLite backup","*.sqlite *.db *.backup"),("All files","*.*")],initialfile=f"Twilight_Frames_Backup_{date.today().isoformat()}.sqlite")
        if not target: return
        try:
            dest=sqlite3.connect(target)
            try:
                with db() as source: source.backup(dest)
            finally: dest.close()
            messagebox.showinfo("Backup Saved",f"Full database backup saved successfully:\n{target}\n\nThis file can be restored in another copy of Twilight Frames Accounting.")
        except Exception as exc:
            messagebox.showerror("Backup Failed",f"Could not save backup: {exc}")

    def restore_database_backup(self):
        source=filedialog.askopenfilename(title="Select Twilight Database Backup",filetypes=[("SQLite backup","*.sqlite *.db *.backup"),("All files","*.*")])
        if not source: return
        if Path(source).resolve()==DB_PATH.resolve():
            messagebox.showerror("Restore Backup","Choose a separate backup file, not the currently active database."); return
        try:
            check=sqlite3.connect(f"file:{Path(source).resolve().as_posix()}?mode=ro",uri=True)
            try:
                tables={r[0] for r in check.execute("SELECT name FROM sqlite_master WHERE type='table'")}
                required={"sales","purchases","expenses","customers","suppliers"}
                if not required.issubset(tables):
                    messagebox.showerror("Invalid Backup","This file does not appear to be a compatible Twilight Frames database."); return
                check.execute("PRAGMA integrity_check").fetchone()
            finally: check.close()
        except Exception as exc:
            messagebox.showerror("Invalid Backup",f"Backup could not be opened or validated: {exc}"); return
        if not messagebox.askyesno("Restore Backup","Restoring replaces ALL current records with the selected backup. Continue?"):
            return
        if not messagebox.askyesno("Confirm Restore","A safety backup of the current database will be created beside it before restoring. Proceed?"):
            return
        safety=DB_PATH.with_name(DB_PATH.stem+"_before_restore_"+date.today().isoformat()+".sqlite")
        try:
            safetycon=sqlite3.connect(safety)
            try:
                with db() as active: active.backup(safetycon)
            finally: safetycon.close()
            with db() as active:
                incoming=sqlite3.connect(source)
                try: incoming.backup(active)
                finally: incoming.close()
            self.refresh_dashboard()
            self.refresh_reports_financial_cards()
            self.refresh_report_party_dropdown()
            if getattr(self,"report_mode",None) in ("Sales","Purchase","Expenses"):
                self.refresh_report()
            messagebox.showinfo("Restore Complete",f"Database restored successfully. Safety copy:\n{safety}")
        except Exception as exc:
            messagebox.showerror("Restore Failed",f"Restore failed: {exc}\nSafety backup, if created, is at {safety}")

    def reset_transaction_database(self):
        if not messagebox.askyesno("Reset Database","This permanently deletes ALL sales, purchase, expense and capital transactions, including their history. Customer, supplier, item and category master records will remain. Continue?"):
            return
        if not messagebox.askyesno("Confirm Reset","Are you absolutely sure? This cannot be undone."):
            return
        try:
            with db() as con:
                con.execute("DELETE FROM sales")
                con.execute("DELETE FROM purchases")
                con.execute("DELETE FROM expenses")
                con.execute("DELETE FROM capital_entries")
                try:
                    con.execute("DELETE FROM sqlite_sequence WHERE name IN ('sales','purchases','expenses','capital_entries')")
                except sqlite3.OperationalError:
                    pass
            self.refresh_dashboard()
            self.refresh_reports_financial_cards()
            self.refresh_report_party_dropdown()
            if getattr(self,"report_mode",None) in ("Sales","Purchase","Expenses"):
                self.refresh_report()
            messagebox.showinfo("Database Reset","Transactions cleared. Master records were preserved.")
        except Exception as exc:
            messagebox.showerror("Reset Failed",f"Database reset failed: {exc}")

    def build_capital(self):
        f=self.entry_tab_frames["Capital Investment"]
        self.add_entry_back_button(f)
        tk.Label(f,text="CAPITAL & INVESTMENT",bg=BG,fg="#F4F4F6",font=("Aptos",20,"bold")).pack(anchor="w",padx=18,pady=(7,3))
        panel=tk.LabelFrame(f,text="  RECORD CAPITAL / RETURN  ",bg=PANEL,fg="#F4F4F6",font=("Aptos",11,"bold")); panel.pack(fill="x",padx=18,pady=4)
        vars={}; focus_widgets={}; fields=[("Date",date.today().strftime("%d/%m/%Y")),("Entry Type","Contribution"),("Source Type","Owner Capital"),("Person / Source",""),("Amount (₹)",""),("Payment Mode","Cash"),("Remarks","")]
        grid=tk.Frame(panel,bg=PANEL); grid.pack(fill="x",padx=8,pady=4)
        for i,(label,default) in enumerate(fields):
            cell=tk.Frame(grid,bg=PANEL); cell.grid(row=i//2,column=i%2,sticky="ew",padx=7,pady=3); tk.Label(cell,text=label,bg=PANEL,fg="white",font=("Aptos",9,"bold")).pack(anchor="w")
            v=tk.StringVar(value=default); vars[label]=v
            if label in ("Entry Type","Source Type","Payment Mode"):
                vals={"Entry Type":["Contribution","Return"],"Source Type":["Owner Capital","Investor","Partner"],"Payment Mode":["Cash","UPI","Bank"]}[label]
                widget=ttk.Combobox(cell,textvariable=v,values=vals,state="readonly")
                widget.pack(fill="x",ipady=1)
                focus_widgets[label]=widget
            else:
                widget=tk.Entry(cell,textvariable=v,bg=FIELD,fg="white",insertbackground="white")
                widget.pack(fill="x",ipady=2)
                focus_widgets[label]=widget
        grid.columnconfigure((0,1),weight=1)
        def save_capital():
            try: capital_date=parse_date_flexible(vars["Date"].get().strip()).isoformat(); amount=float(vars["Amount (₹)"].get())
            except Exception: messagebox.showerror("Invalid entry","Enter a valid date and positive amount."); return
            if amount<=0: messagebox.showerror("Invalid amount","Amount must be greater than zero."); return
            typ=vars["Entry Type"].get(); st=vars["Source Type"].get(); person=vars["Person / Source"].get().strip()
            if typ=="Return":
                with db() as con:
                    net=con.execute("SELECT COALESCE(SUM(CASE WHEN entry_type='Return' THEN -amount ELSE amount END),0) FROM capital_entries WHERE source_type=? AND person_name=?",(st,person)).fetchone()[0]
                if amount>float(net)+0.00001:
                    messagebox.showerror("Return exceeds balance",f"Available net capital for this source is {money(net)}."); return
            with db() as con: con.execute("INSERT INTO capital_entries(txn_date,source_type,person_name,amount,payment_mode,remarks,entry_type) VALUES(?,?,?,?,?,?,?)",(capital_date,st,person,amount,vars["Payment Mode"].get(),vars["Remarks"].get().strip(),typ))
            # Refresh the Capital figure on Manage Your Transactions immediately
            # after the database commit, alongside the other financial summaries.
            self.update_entries_summary()
            vars["Amount (₹)"].set(""); vars["Person / Source"].set(""); vars["Remarks"].set(""); self.refresh_dashboard(); self.refresh_reports_financial_cards(); self.refresh_recent_entries_table("capital"); messagebox.showinfo("Saved",f"{typ} recorded.")
        capital_order=["Date","Entry Type","Source Type","Person / Source","Amount (₹)","Payment Mode","Remarks"]
        for index, name in enumerate(capital_order):
            widget=focus_widgets[name]
            if index == len(capital_order)-1:
                widget.bind("<Return>", lambda _event: (save_capital(), "break")[1])
            else:
                next_widget=focus_widgets[capital_order[index+1]]
                widget.bind("<Return>", lambda _event, target=next_widget: (target.focus_set(), "break")[1])
        actions=tk.Frame(f,bg=BG); actions.pack(anchor="w",padx=18,pady=3)
        tk.Button(actions,text="SAVE ENTRY",command=save_capital,bg="#168A62",fg="white",relief="flat",padx=12,pady=5).pack(side="left",padx=(0,8))
        def report():
            win=tk.Toplevel(self); win.title("Capital & Investment Register"); win.geometry("1120x560")
            cols=("ID","Date","Entry","Source Type","Person / Source","Amount","Mode","Remarks")
            tree=ttk.Treeview(win,columns=cols,show="headings",selectmode="browse")
            widths=(55,100,110,130,170,120,90,250)
            for c,w in zip(cols,widths): tree.heading(c,text=c); tree.column(c,width=w,anchor="w")
            tree.pack(fill="both",expand=True,padx=12,pady=12)
            total_lbl=tk.Label(win,text="",font=("Aptos",12,"bold")); total_lbl.pack(pady=5)
            def reload_rows():
                tree.delete(*tree.get_children())
                with db() as con: rows=con.execute("SELECT id,txn_date,entry_type,source_type,person_name,amount,payment_mode,remarks FROM capital_entries ORDER BY txn_date,id").fetchall()
                net=0.0
                for r in rows:
                    signed=float(r[5])*(-1 if r[2]=="Return" else 1); net+=signed
                    tree.insert("","end",iid=str(r[0]),values=(r[0],r[1],r[2],r[3],r[4],money(r[5]),r[6],r[7]))
                total_lbl.config(text=f"Total Contributions: {money(sum(float(r[5]) for r in rows if r[2]=='Contribution'))}    Total Returned: {money(sum(float(r[5]) for r in rows if r[2]=='Return'))}    Net Capital: {money(net)}")
            def edit_selected():
                sel=tree.selection()
                if not sel: messagebox.showwarning("Select entry","Please select an entry to edit.",parent=win); return
                rid=int(sel[0])
                with db() as con: r=con.execute("SELECT txn_date,entry_type,source_type,person_name,amount,payment_mode,remarks FROM capital_entries WHERE id=?",(rid,)).fetchone()
                dlg=tk.Toplevel(win); dlg.title("Edit Capital Entry"); dlg.geometry("440x480")
                ed={}; opts={"Entry Type":["Contribution","Return"],"Source Type":["Owner Capital","Investor","Partner"],"Payment Mode":["Cash","UPI","Bank"]}
                for label,val in zip(("Date","Entry Type","Source Type","Person / Source","Amount (₹)","Payment Mode","Remarks"),r):
                    row=tk.Frame(dlg); row.pack(fill="x",padx=14,pady=6); tk.Label(row,text=label,width=16,anchor="w").pack(side="left"); v=tk.StringVar(value=str(val)); ed[label]=v
                    if label in opts: ttk.Combobox(row,textvariable=v,values=opts[label],state="readonly").pack(side="left",fill="x",expand=True)
                    else: tk.Entry(row,textvariable=v).pack(side="left",fill="x",expand=True)
                def update():
                    try: capital_date=parse_date_flexible(ed["Date"].get().strip()).isoformat(); amt=float(ed["Amount (₹)"].get())
                    except Exception: messagebox.showerror("Invalid entry","Check date and amount.",parent=dlg); return
                    if amt<=0: messagebox.showerror("Invalid amount","Amount must be positive.",parent=dlg); return
                    typ=ed["Entry Type"].get(); st=ed["Source Type"].get(); person=ed["Person / Source"].get().strip()
                    with db() as con:
                        net=con.execute("SELECT COALESCE(SUM(CASE WHEN entry_type='Return' THEN -amount ELSE amount END),0) FROM capital_entries WHERE source_type=? AND person_name=? AND id<>?",(st,person,rid)).fetchone()[0]
                    if typ=="Return" and amt>float(net)+0.00001: messagebox.showerror("Return exceeds balance",f"Available net is {money(net)}.",parent=dlg); return
                    with db() as con: con.execute("UPDATE capital_entries SET txn_date=?,entry_type=?,source_type=?,person_name=?,amount=?,payment_mode=?,remarks=? WHERE id=?",(capital_date,typ,st,person,amt,ed["Payment Mode"].get(),ed["Remarks"].get(),rid))
                    dlg.destroy(); reload_rows(); self.update_entries_summary(); self.refresh_dashboard(); self.refresh_reports_financial_cards(); self.refresh_recent_entries_table("capital")
                tk.Button(dlg,text="UPDATE ENTRY",command=update,bg="#168A62",fg="white").pack(pady=12)
            def delete_selected():
                sel=tree.selection()
                if not sel: messagebox.showwarning("Select entry","Please select an entry to delete.",parent=win); return
                if messagebox.askyesno("Confirm delete","Delete the selected capital/return entry?",parent=win):
                    with db() as con: con.execute("DELETE FROM capital_entries WHERE id=?",(int(sel[0]),))
                    reload_rows(); self.update_entries_summary(); self.refresh_dashboard(); self.refresh_reports_financial_cards(); self.refresh_recent_entries_table("capital")
            btns=tk.Frame(win); btns.pack(pady=8)
            tk.Button(btns,text="EDIT SELECTED",command=edit_selected).pack(side="left",padx=6)
            tk.Button(btns,text="DELETE SELECTED",command=delete_selected).pack(side="left",padx=6)
            reload_rows()
        tk.Button(actions,text="VIEW / EDIT / DELETE REGISTER",command=report,bg="#3678E5",fg="white",relief="flat",padx=12,pady=5).pack(side="left")
        tk.Label(f,text="Cash contributions increase Cash in Hand; cash returns reduce it. UPI/Bank entries are recorded but do not affect physical cash.",bg=BG,fg="#FFC857",font=("Aptos",10),wraplength=1000).pack(anchor="w",padx=20,pady=3)
        self.add_recent_entries_table(f,"capital")

    def load_theme_preference(self):
        cfg=APP_DATA_DIR / "twilight_settings.json"
        try:
            mode=json.loads(cfg.read_text(encoding="utf-8")).get("theme","Dark")
            if mode not in ("Dark", "Light"): mode="Dark"
        except Exception:
            mode="Dark"
        self.apply_theme(mode,save=False)

    def _date_entry_double_click(self,event):
        w=event.widget
        try:
            if w.winfo_class()=="Entry" and len(w.get().strip())>=8: self.open_date_picker(w)
        except Exception: pass

    def open_date_picker(self, entry):
        """Calendar picker; displays and writes dates as DD/MM/YYYY."""
        try:
            current=parse_date_flexible(entry.get().strip())
        except Exception:
            current=date(2025,1,1)
        win=tk.Toplevel(self); win.title("Select date"); win.transient(self); win.grab_set()
        dark=getattr(self,"theme_mode","Dark")=="Dark"
        bg="#222228" if dark else "#FFFFFF"; fg="#F4F4F6" if dark else "#202124"
        win.configure(bg=bg); year=current.year; month=current.month
        head=tk.Frame(win,bg=bg); head.pack(fill="x",padx=8,pady=8)
        body=tk.Frame(win,bg=bg); body.pack(padx=8,pady=(0,8))
        def draw(y,m):
            for w in head.winfo_children()+body.winfo_children(): w.destroy()
            tk.Button(head,text="‹",command=lambda ym=((y-1,12) if m==1 else (y,m-1)):draw(*ym),bg="#F05A45",fg="white",relief="flat").pack(side="left")
            tk.Label(head,text=f"{_calendar.month_name[m]} {y}",bg=bg,fg=fg,font=("Aptos",11,"bold")).pack(side="left",padx=12)
            tk.Button(head,text="›",command=lambda ym=((y+1,1) if m==12 else (y,m+1)):draw(*ym),bg="#F05A45",fg="white",relief="flat").pack(side="left")
            for c,dn in enumerate(("Mo","Tu","We","Th","Fr","Sa","Su")): tk.Label(body,text=dn,width=4,bg=bg,fg=fg).grid(row=0,column=c)
            for r,week in enumerate(_calendar.monthcalendar(y,m),1):
                for c,d in enumerate(week):
                    if d: tk.Button(body,text=str(d),width=3,command=lambda day=d: (entry.delete(0,"end"),entry.insert(0,date(y,m,day).strftime("%d/%m/%Y")),win.destroy()),bg="#F05A45" if (y,m,d)==(current.year,current.month,current.day) else bg,fg="white" if (y,m,d)==(current.year,current.month,current.day) else fg,relief="flat").grid(row=r,column=c,padx=1,pady=1)
        draw(year,month); win.update_idletasks()
        # Position popup immediately below the date field; flip above if screen
        # space is insufficient, and clamp horizontally to the visible screen.
        pw, ph = win.winfo_reqwidth(), win.winfo_reqheight()
        ex, ey = entry.winfo_rootx(), entry.winfo_rooty()
        ew, eh = entry.winfo_width(), entry.winfo_height()
        sx, sy = win.winfo_screenwidth(), win.winfo_screenheight()
        px = max(4, min(ex, sx - pw - 4))
        py = ey + eh + 2
        if py + ph > sy - 4:
            py = max(4, ey - ph - 2)
        win.geometry(f"{pw}x{ph}+{px}+{py}")

    def apply_theme(self,mode,save=True):
        self.theme_mode=mode
        if hasattr(self,"theme_choice"): self.theme_choice.set(mode)
        if hasattr(self,"workspace_label"):
            self.workspace_label.configure(bg="#09090B",fg="#FFFFFF")
        dark=(mode=="Dark")
        palette={"BG":"#151518" if dark else "#F3E8D7","PANEL":"#222228" if dark else "#FFFFFF","FIELD":"#101014" if dark else "#FFFFFF","INK":"#F4F4F6" if dark else "#202124","MINT":"#B8BBC4" if dark else "#62666D","SIDEBAR":"#09090B","HEADER":"#09090B" if dark else "#FFFFFF"}
        self.configure(bg=palette["BG"])
        try:
            self.style.configure("TFrame",background=palette["BG"]); self.style.configure("TLabel",background=palette["BG"],foreground=palette["INK"])
            self.style.configure("TEntry",fieldbackground=palette["FIELD"],foreground=palette["INK"],insertcolor=palette["INK"])
            self.style.configure("TCombobox",fieldbackground=palette["FIELD"],background="#F05A45",foreground=palette["INK"],arrowcolor=palette["INK"]); self.style.map("TCombobox",fieldbackground=[("readonly",palette["FIELD"])],foreground=[("readonly",palette["INK"])])
            self.style.configure("Treeview",background=palette["PANEL"],fieldbackground=palette["PANEL"],foreground=palette["INK"])
            self.style.configure("Treeview.Heading",background="#D1D5DB" if not dark else "#2B2B32",foreground=palette["INK"])
        except Exception: pass
        def recolor(widget):
            try:
                cls=widget.winfo_class()
                oldbg=widget.cget("bg") if "bg" in widget.keys() else None
                oldfg=widget.cget("fg") if "fg" in widget.keys() else None
                bgmap={"#151518":palette["BG"],"#F3F4F6":palette["BG"],"#D2B48C":palette["BG"],"#F3E8D7":palette["BG"],"#222228":palette["PANEL"],"#FFFFFF":"#222228" if dark else "#FFFFFF","#101014":palette["FIELD"],"#09090B":palette["SIDEBAR"],"#E5E7EB":"#09090B" if dark else "#FFFFFF","#2B2B32":"#D1D5DB" if not dark else "#2B2B32","#D1D5DB":"#2B2B32" if dark else "#D1D5DB","#3A3A40":"#E5E7EB" if not dark else "#3A3A40"}
                fgmap={"#FFC857":palette["INK"] if not dark else "#FFC857","#F4F4F6":palette["INK"],"#F0F0F2":palette["INK"],"#ECFDF5":palette["INK"],"#FFFFFF":palette["INK"] if not dark else "#FFFFFF","white":palette["INK"] if not dark else "#FFFFFF","#202124":palette["INK"],"#111827":palette["INK"],"#374151":palette["INK"],"#4B5563":palette["INK"],"#62666D":palette["INK"],"#B5B5BE":"#4B5563" if not dark else "#B5B5BE","#9FA3AE":"#4B5563" if not dark else "#9FA3AE","#D8DEE8":"#374151" if not dark else "#D8DEE8","#D0D0D5":"#374151" if not dark else "#D0D0D5","#62666D":"#4B5563" if not dark else "#B5B5BE"}
                if oldbg in bgmap: widget.configure(bg=bgmap[oldbg])
                if oldfg in fgmap: widget.configure(fg=fgmap[oldfg])
            except Exception: pass
            for child in widget.winfo_children(): recolor(child)
        recolor(self)
        # Explicitly refresh fixed-color shell widgets and radio controls after recursive recoloring.
        for w, bg, fg in ((self.header, palette["HEADER"], palette["INK"]),
                            (self.sidebar, palette["SIDEBAR"], palette["INK"])):
            try: w.configure(bg=bg)
            except Exception: pass
        # Preserve the original navigation appearance in both themes: dark sidebar, white option tiles, orange active tile.
        try:
            for child in self.sidebar.winfo_children():
                if isinstance(child, tk.Label):
                    child.configure(bg=palette["SIDEBAR"], fg=palette["INK"])
                elif isinstance(child, tk.Button):
                    selected = (child.cget("text").strip() == getattr(self, "current_page", ""))
                    child.configure(bg=("#F05A45" if selected else "#FFFFFF"),
                                   fg=("#FFFFFF" if selected else "#202124"),
                                   activebackground="#F05A45", activeforeground="#FFFFFF")
        except Exception: pass
        try:
            self.header_logo_image.configure(image=(self._logo_dark if dark else self._logo_light),
                                             bg=palette["HEADER"])
            self.header_title_frame.configure(bg=palette["HEADER"])
            title_layers = ((self.header_logo_shadow, "#606060" if dark else "#D0D0D0"),
                            (self.header_logo_highlight, "#F2F2F2" if dark else "#222222"),
                            (self.header_logo, "#FFFFFF" if dark else "#000000"))
            for title_layer, title_color in title_layers:
                title_layer.configure(bg=palette["HEADER"], fg=title_color,
                                     font=("Georgia", 20, "normal"))
            self.date_label.configure(bg=palette["HEADER"], fg=("#FFFFFF" if dark else "#333333"), font=("Aptos", 19, "normal", "italic"))
            self.time_label.configure(bg=palette["HEADER"], fg=("#FFFFFF" if dark else "#333333"),
                                     font=("Aptos", 11, "normal", "italic"))
            self.datetime_frame.configure(bg=palette["HEADER"])
            self.header.configure(bg=palette["HEADER"])
        except Exception:
            pass
        for w in self.winfo_children():
            pass
        def refresh_special(widget):
            try:
                cls = widget.winfo_class()
                if cls == "Radiobutton":
                    # Keep both choices legible at rest, on hover, and when selected.
                    widget.configure(bg=palette["PANEL"], fg=palette["INK"],
                                     selectcolor=("#C7CBD1" if not dark else "#414149"),
                                     activebackground=palette["PANEL"], activeforeground=palette["INK"],
                                     disabledforeground=("#9CA3AF" if not dark else "#777780"))
                elif cls == "LabelFrame":
                    widget.configure(bg=palette["PANEL"], fg=palette["INK"])
                elif cls == "Label":
                    current = str(widget.cget("fg")).lower()
                    if current in ("#d0d0d5", "#b5b5be", "#9fa3ae", "#d8dee8"):
                        widget.configure(fg=("#4B5563" if not dark else current))
                elif cls == "Button":
                    # Preserve accent button colors; ensure readable text on light surfaces.
                    try:
                        if str(widget.cget("bg")).lower() in ("#ffffff", "#f3f4f6", "#e5e7eb"):
                            widget.configure(fg="#202124")
                    except Exception: pass
            except Exception: pass
            for child in widget.winfo_children(): refresh_special(child)
        refresh_special(self)
        if hasattr(self, "dashboard_footer"):
            self.dashboard_footer.configure(bg=palette["BG"], fg=("#9FA3AE" if dark else "#000000"))
        if hasattr(self, "about_thank_you_label"):
            self.about_thank_you_label.configure(fg=("#B5B5BE" if dark else "#000000"))
        if hasattr(self, "sidebar_version_label"):
            self.sidebar_version_label.configure(bg="#09090B", fg="#9CA3AF")
        # Keep WORKSPACE heading pure white in the sidebar in Light mode too.
        if hasattr(self, "workspace_label"):
            self.workspace_label.configure(bg="#09090B", fg="#FFFFFF")
        # Summary tiles: use black cards with light lettering in Light theme.
        for box, metric_label, value_label in getattr(self, "entry_summary_boxes", []):
            tile_bg = "#000000" if not dark else "#1D1D23"
            tile_fg = "#FFFFFF"
            box.configure(bg=tile_bg, highlightbackground=("#333333" if not dark else "#34343D"))
            metric_label.configure(bg=tile_bg, fg=tile_fg)
            value_label.configure(bg=tile_bg, fg=tile_fg)
        # About card remains dark with readable light text in Light theme.
        if hasattr(self, "about_panel"):
            about_bg = "#222228"
            self.about_panel.configure(bg=about_bg)
            def style_about(widget):
                try:
                    cls = widget.winfo_class()
                    if cls == "Label":
                        txt = str(widget.cget("text"))
                        fg = "#66B3FF" if txt.startswith("https://") or "@" in txt else "#F4F4F6"
                        widget.configure(bg=about_bg, fg=fg)
                    elif cls == "Frame":
                        widget.configure(bg=about_bg)
                except Exception:
                    pass
                for child in widget.winfo_children(): style_about(child)
            style_about(self.about_panel)
        if hasattr(self, "entries_today_label"):
            self.entries_today_label.configure(fg=("#000000" if not dark else "#A8A8B2"))
        if hasattr(self, "entries_footer_label"):
            self.entries_footer_label.configure(fg=("#000000" if not dark else "#666671"))
        # Navigation tiles: dark theme uses white tiles with black text and a crisp
        # white outline; light theme keeps black tiles with white text.
        for name, button in getattr(self, "nav_buttons", {}).items():
            try:
                selected = (name == getattr(self, "current_page", None))
                tile_bg = "#F05A45" if selected else "#FFFFFF"
                tile_fg = "#FFFFFF" if selected else "#202124"
                hover_bg = "#F05A45"
                button.configure(
                    bg=tile_bg, fg=tile_fg,
                    activebackground=hover_bg, activeforeground="#FFFFFF",
                    highlightthickness=1, highlightbackground=("#09090B" if dark else "#FFFFFF"),
                    highlightcolor=("#09090B" if dark else "#FFFFFF"),
                    relief="flat", bd=0,
                )
            except Exception:
                pass
        if save:
            try: (APP_DATA_DIR / "twilight_settings.json").write_text(json.dumps({"theme":mode}),encoding="utf-8")
            except Exception: pass

    def build_entries_page(self):
        """Polished Entries landing page with compact colored actions and live daily totals."""
        f=self.page("Entries")
        self.entries_home=tk.Frame(f,bg=BG)
        self.entries_home.pack(fill="both",expand=True)

        hero=tk.Frame(self.entries_home,bg="#202027",highlightbackground="#34343D",highlightthickness=1)
        hero.pack(fill="x",padx=22,pady=(20,15))
        tk.Label(hero,text="TRANSACTION WORKSPACE",bg="#202027",fg="#F05A45",
                 font=("Aptos",9,"bold")).pack(anchor="w",padx=20,pady=(15,3))
        tk.Label(hero,text="MANAGE YOUR TRANSACTIONS",bg="#202027",fg="#F5F5F7",
                 font=("Aptos",22,"bold")).pack(anchor="w",padx=20)
        tk.Label(hero,text="CHOOSE A TRANSACTION TYPE BELOW TO RECORD A NEW ENTRY.",
                 bg="#202027",fg="#A8A8B2",font=("Aptos",10)).pack(anchor="w",padx=20,pady=(3,15))

        self.entry_tab_frames={}
        tile_area=tk.Frame(self.entries_home,bg=BG)
        # Expand the grid container with the window; card dimensions stay fixed.
        tile_area.pack(fill="x",anchor="center",pady=(3,12))
        options=[("SALES ENTRY","Record customer sales","↗","#E53935"),
                ("PURCHASE ENTRY","Record supplier purchases","▣","#D5A514"),
                ("EXPENSES","Track business expenses","≡","#239B56"),
                ("CAPITAL INVESTMENT","Record capital or returns","₹","#1976D2")]
        # Static entry cards: no hover bindings or dynamic repaint.
        card_palette=[
            ("#FCE8E6","#B42318"),  # Sales - soft red
            ("#FFF4CC","#8A6100"),  # Purchase - soft yellow
            ("#E4F5EA","#176B3A"),  # Expenses - soft green
            ("#E2EEFC","#174A8B"),  # Capital - soft blue
        ]
        for idx,(title,desc,icon,color) in enumerate(options):
            card_bg,card_fg=card_palette[idx]
            card=tk.Frame(tile_area,bg=card_bg,highlightbackground=color,highlightthickness=2,
                          bd=0,width=280,height=270)
            card.grid(row=0,column=idx,padx=0,pady=8)
            card.grid_propagate(False)
            # Equal weighted columns distribute extra width as spacing around
            # fixed-size cards when the application is maximized/resized.
            tile_area.grid_columnconfigure(idx,weight=1,uniform="entrycard_spacing")
            accent=tk.Frame(card,bg=color,height=5)
            accent.pack(side="top",fill="x")
            body=tk.Frame(card,bg=card_bg)
            body.pack(fill="both",expand=True,padx=9,pady=8)
            badge=tk.Label(body,text=icon,bg=color,fg="#FFFFFF",
                           font=("Segoe UI Symbol",22,"bold"),width=3,height=1,relief="flat")
            badge.pack(anchor="center",pady=(0,5))
            # Hover changes only the icon badge's background; glyph color stays white.
            badge.bind("<Enter>",lambda e,w=badge,c=color:w.configure(bg="#202124",fg="#FFFFFF"))
            badge.bind("<Leave>",lambda e,w=badge,c=color:w.configure(bg=c,fg="#FFFFFF"))
            tk.Label(body,text=title,bg=card_bg,fg="#000000",
                     font=("Aptos",11,"bold"),wraplength=250,justify="center").pack(anchor="center")
            tk.Label(body,text=desc,bg=card_bg,fg="#111111",
                     font=("Aptos",11),wraplength=220,justify="center").pack(anchor="center",pady=(3,0))
            # Whole card remains clickable to open the relevant entry; no hover behavior.
            canonical_title={"EXPENSES":"Expenses","CAPITAL INVESTMENT":"Capital Investment"}.get(title,title)
            card.bind("<Button-1>",lambda e,t=canonical_title:self.show_entry_form(t))
            for widget in (body,badge,*body.winfo_children()):
                widget.bind("<Button-1>",lambda e,t=canonical_title:self.show_entry_form(t))

        summary=tk.Frame(self.entries_home,bg=BG)
        summary.pack(fill="x",padx=22,pady=(5,4))
        self.entries_today_label=tk.Label(summary,text="TODAY AT A GLANCE",bg=BG,
                 fg=("#A8A8B2" if getattr(self,"theme_mode","Dark")=="Dark" else "#000000"),
                 font=("Aptos",9,"bold"))
        self.entries_today_label.pack(anchor="w",pady=(0,7))
        self.entry_summary_labels={}
        self.entry_summary_boxes=[]
        summary_grid=tk.Frame(summary,bg=BG); summary_grid.pack(fill="x")
        metrics=[("Sales","#E53935"),("Purchase","#D5A514"),("Expenses","#239B56"),("Capital","#1976D2")]
        for col,(key,color) in enumerate(metrics):
            box=tk.Frame(summary_grid,bg="#1D1D23",highlightbackground="#34343D",highlightthickness=1)
            box.grid(row=0,column=col,sticky="ew",padx=4)
            summary_grid.grid_columnconfigure(col,weight=1,uniform="entrysum")
            metric_label=tk.Label(box,text=key.upper(),bg="#1D1D23",fg="#FFFFFF",font=("Aptos",12,"bold"))
            metric_label.pack(anchor="w",padx=10,pady=(8,1))
            val=tk.Label(box,text="₹0.00",bg="#1D1D23",fg="#FFFFFF",font=("Aptos",16,"bold"))
            val.pack(anchor="w",padx=10,pady=(0,8)); self.entry_summary_labels[key]=val
            self.entry_summary_boxes.append((box,metric_label,val))
        self.entries_footer_label=tk.Label(self.entries_home,text="Twilight Accounting  •  Simple. Organized. Reliable.",
                 bg=BG,fg=("#666671" if getattr(self,"theme_mode","Dark")=="Dark" else "#000000"),font=("Aptos",8))
        self.entries_footer_label.pack(anchor="center",pady=(9,3))

        self.entries_form_host=tk.Frame(f,bg=BG)
        for title in ("SALES ENTRY","PURCHASE ENTRY","Expenses","Capital Investment"):
            self.entry_tab_frames[title]=tk.Frame(self.entries_form_host,bg=BG)
        self.update_entries_summary()

    def update_entries_summary(self):
        if not hasattr(self,"entry_summary_labels"): return
        today=date.today().isoformat()
        with db() as con:
            totals={
                "Sales":con.execute("SELECT COALESCE(SUM(amount),0) FROM sales WHERE txn_date=?",(today,)).fetchone()[0],
                "Purchase":con.execute("SELECT COALESCE(SUM(amount),0) FROM purchases WHERE txn_date=?",(today,)).fetchone()[0],
                "Expenses":con.execute("SELECT COALESCE(SUM(amount),0) FROM expenses WHERE txn_date=?",(today,)).fetchone()[0],
                "Capital":con.execute("SELECT COALESCE(SUM(CASE WHEN entry_type='Return' THEN -amount ELSE amount END),0) FROM capital_entries WHERE txn_date=?",(today,)).fetchone()[0]}
        for key,label in self.entry_summary_labels.items(): label.configure(text=money(totals[key]))

    def show_entry_form(self,title):
        self.entries_home.pack_forget()
        for frame in self.entry_tab_frames.values(): frame.pack_forget()
        self.entries_form_host.pack(fill="both",expand=True)
        frame=self.entry_tab_frames[title]
        frame.pack(fill="both",expand=True)

    def back_to_entries(self):
        self.entries_form_host.pack_forget()
        self.entries_home.pack(fill="both",expand=True)

    def add_entry_back_button(self,frame):
        tk.Button(frame,text="← Back to Entries",command=self.back_to_entries,
                  bg="#303038",fg="white",activebackground="#45454F",activeforeground="white",
                  relief="flat",font=("Aptos",10,"bold"),cursor="hand2").pack(anchor="w",padx=22,pady=(12,4))

    def build_dashboard(self):
        f=self.page("Dashboard")
        tk.Label(f,text="DASHBOARD",bg=BG,fg="#F4F4F6",font=("Aptos",24,"bold")).pack(anchor="w",padx=18,pady=(18,2))
        tk.Label(f,text="YOUR BUSINESS AT A GLANCE",bg=BG,fg="#B5B5BE",font=("Aptos",11)).pack(anchor="w",padx=20,pady=(0,15))
        # Elegant 3-column x 2-row financial overview; Quick Actions removed.
        self.cards=tk.Frame(f,bg=BG)
        self.cards.pack(fill="both",expand=True,padx=14,pady=(0,12))
        for col in range(3):
            self.cards.grid_columnconfigure(col,weight=1,uniform="dashcard")
        for row in range(2):
            self.cards.grid_rowconfigure(row,weight=1,uniform="dashrow")
        self.card_labels={}
        card_items=[
            ("today_sales","Today's Sales","Sales recorded today","#20A464","↗"),
            ("today_purchase","Today's Purchase","Purchases recorded today","#3678E5","▣"),
            ("month_sales","This Month Sales","Sales total this month","#D94C79","₹"),
            ("month_purchase","This Month Purchase","Purchases total this month","#E58A24","▣"),
            ("customer_due","Customer Receivable","Net receivable after customer advances","#16A6A1","↓"),
            ("supplier_due","Supplier Payable","Net payable after supplier advances","#6B5BD2","↑")]
        for idx,(key,title,subtitle,accent,icon) in enumerate(card_items):
            row,col=divmod(idx,3)
            card=tk.Frame(self.cards,bg=PANEL,highlightbackground=accent,highlightthickness=1,bd=0)
            card.grid(row=row,column=col,sticky="nsew",padx=5,pady=5,ipady=4)
            strip=tk.Frame(card,bg=accent,height=4); strip.pack(fill="x",side="top")
            tk.Label(card,text=icon,bg=PANEL,fg=accent,font=("Aptos",28,"bold")).pack(anchor="w",padx=14,pady=(10,2))
            tk.Label(card,text=title,bg=PANEL,fg="#F0F0F2",font=("Aptos",14,"bold")).pack(anchor="w",padx=14,pady=(2,3))
            tk.Label(card,text=subtitle,bg=PANEL,fg="#9FA3AE",font=("Aptos",10)).pack(anchor="w",padx=14)
            val=tk.Label(card,text="₹0.00",bg=PANEL,fg="#FFFFFF",font=("Aptos",21,"bold"))
            val.pack(anchor="w",padx=14,pady=(8,10)); self.card_labels[key]=val

    def update_header_datetime(self):
        """Show live date larger than time at the right side of the app header."""
        if not hasattr(self, "date_label") or not self.date_label.winfo_exists():
            return
        now = datetime.now()
        self.date_label.configure(text=now.strftime("%d %b %Y"), font=("Aptos", 19, "normal", "italic"))
        self.time_label.configure(text=now.strftime("%I:%M:%S %p"), font=("Aptos", 11, "normal", "italic"))
        self.after(1000, self.update_header_datetime)

    def refresh_reports_financial_cards(self):
        """Recalculate and update cash, receivable and payable totals live."""
        if not hasattr(self, "report_financial_labels"):
            return
        with db() as con:
            received=float(con.execute("SELECT COALESCE(SUM(paid),0) FROM sales").fetchone()[0])
            paid=float(con.execute("SELECT COALESCE(SUM(paid),0) FROM purchases").fetchone()[0])
            expenses=float(con.execute("SELECT COALESCE(SUM(amount),0) FROM expenses").fetchone()[0])
            debit=float(con.execute("SELECT COALESCE(SUM(amount-paid),0) FROM sales").fetchone()[0])
            credit=float(con.execute("SELECT COALESCE(SUM(amount-paid),0) FROM purchases").fetchone()[0])
        with db() as con:
            capital_cash=float(con.execute("SELECT COALESCE(SUM(CASE WHEN entry_type='Return' THEN -amount ELSE amount END),0) FROM capital_entries WHERE payment_mode='Cash'").fetchone()[0])
        totals={"Cash":received+capital_cash-paid-expenses,"Debit":debit,"Credit":credit}
        for mode,label in self.report_financial_labels.items():
            label.config(text=money(totals[mode]))

    def open_financial_report(self, mode):
        """Open cash-in-hand or party-filtered customer/supplier balance report."""
        self.report_home.pack_forget()
        self.report_detail.pack(fill="both",expand=True)
        for w in self.report_detail.winfo_children(): w.destroy()
        titles={"Cash":"CASH IN HAND REPORT","Debit":"DEBIT / CUSTOMER RECEIVABLE REPORT","Credit":"CREDIT / SUPPLIER PAYABLE REPORT"}
        colors={"Cash":"#F2C230","Debit":"#D94C79","Credit":"#6B5BD2"}
        head=tk.Frame(self.report_detail,bg=BG); head.pack(fill="x",padx=14,pady=12)
        tk.Button(head,text="← Back to Reports",command=self.back_reports,bg="#7656C9",fg="white",relief="flat",padx=12,pady=8).pack(side="left",padx=(0,14))
        tk.Label(head,text=titles[mode],bg=BG,fg=colors[mode],font=("Aptos",20,"bold")).pack(side="left")

        if mode in ("Debit", "Credit"):
            party_col="customer" if mode=="Debit" else "supplier"
            table="sales" if mode=="Debit" else "purchases"
            party_label="Customer" if mode=="Debit" else "Supplier"
            filterbar=tk.Frame(self.report_detail,bg=BG); filterbar.pack(fill="x",padx=14,pady=(4,8))
            tk.Label(filterbar,text=party_label+":",bg=BG,fg="white",font=("Aptos",11,"bold")).pack(side="left",padx=(4,8))
            tk.Label(filterbar,text="Balances are shown as Outstanding / Payable or Advance.",bg=BG,fg="#FFC857",font=("Aptos",9)).pack(side="left",padx=10)
            party_var=tk.StringVar(value="All")
            combo=ttk.Combobox(filterbar,textvariable=party_var,state="readonly",width=32)
            combo.pack(side="left")
            cols=(party_label,"Total Amount","Paid Amount","Balance")
            tree=ttk.Treeview(self.report_detail,columns=cols,show="headings",style="Report.Treeview")
            for c in cols:
                tree.heading(c,text=c); tree.column(c,width=210,anchor="w")
            tree.pack(fill="both",expand=True,padx=14,pady=8)
            summary=tk.Frame(self.report_detail,bg="#09090B"); summary.pack(fill="x",padx=14,pady=12)
            total_labels={}
            for key in ("Total Amount","Paid Amount","Balance"):
                lab=tk.Label(summary,text=f"{key}: ₹0.00",bg="#09090B",fg=colors[mode],font=("Aptos",12,"bold"))
                lab.pack(side="left",expand=True,padx=8,pady=8); total_labels[key]=lab
            def refresh_party_list():
                with db() as con:
                    names=[r[0] for r in con.execute(f"SELECT DISTINCT {party_col} FROM {table} WHERE COALESCE({party_col},'')<>'' ORDER BY {party_col}").fetchall()]
                combo["values"]=["All"]+names
                if party_var.get() not in combo["values"]: party_var.set("All")
            def load_party(*_):
                tree.delete(*tree.get_children())
                selected=party_var.get()
                with db() as con:
                    if selected=="All":
                        rows=con.execute(f"SELECT {party_col},COALESCE(SUM(amount),0),COALESCE(SUM(paid),0),COALESCE(SUM(amount-paid),0) FROM {table} GROUP BY {party_col} ORDER BY {party_col}").fetchall()
                    else:
                        rows=con.execute(f"SELECT {party_col},COALESCE(SUM(amount),0),COALESCE(SUM(paid),0),COALESCE(SUM(amount-paid),0) FROM {table} WHERE {party_col}=? GROUP BY {party_col}",(selected,)).fetchall()
                sums=[0.0,0.0,0.0]
                for row in rows:
                    vals=[float(row[1] or 0),float(row[2] or 0),float(row[3] or 0)]
                    sums=[x+y for x,y in zip(sums,vals)]
                    tree.insert("","end",values=(row[0],money(vals[0]),money(vals[1]),party_balance_text(vals[2], "customer" if mode=="Debit" else "supplier")))
                for key,val in zip(("Total Amount","Paid Amount","Balance"),sums):
                    shown = party_balance_text(val, "customer" if mode=="Debit" else "supplier") if key=="Balance" else money(val)
                    total_labels[key].config(text=f"{key}: {shown}")
            combo.bind("<<ComboboxSelected>>",load_party)
            # Explicit double-click binding on the visible balance rows.
            # Use identify_row(event.y), not tree.focus(), which can point to
            # a stale item when the user double-clicks a Treeview row.
            tk.Label(filterbar,text="(Double-click a customer/supplier row to view date-wise ledger)",
                     bg=BG,fg="#B5B5BE",font=("Aptos",9)).pack(side="left",padx=14)
            def open_party_ledger(event):
                iid=tree.identify_row(event.y)
                if not iid:
                    return
                values=tree.item(iid,"values")
                if not values:
                    return
                party_name=str(values[0]).strip()
                if not party_name:
                    return
                ledger=tk.Toplevel(self)
                ledger.title(f"{party_label} Ledger — {party_name}")
                ledger.configure(bg=BG)
                ledger.geometry("1050x620")
                ledger.transient(self)
                tk.Label(ledger,text=f"{party_label.upper()} LEDGER: {party_name}",bg=BG,
                         fg=colors[mode],font=("Aptos",17,"bold")).pack(anchor="w",padx=16,pady=12)
                lcols=("Date","Bill / Invoice","Details","Amount","Paid","Balance")
                lt=ttk.Treeview(ledger,columns=lcols,show="headings",style="Report.Treeview")
                for col,width in zip(lcols,(130,160,330,130,130,140)):
                    lt.heading(col,text=col); lt.column(col,width=width,anchor="w")
                lt.pack(fill="both",expand=True,padx=14,pady=8)
                running=0.0
                with db() as con:
                    records=con.execute(
                        f"SELECT txn_date,bill_no,amount,paid FROM {table} WHERE {party_col}=? "
                        "ORDER BY txn_date, id",(party_name,)).fetchall()
                for rec in records:
                    amount=float(rec["amount"] or 0); paid=float(rec["paid"] or 0)
                    running += amount-paid
                    detail=("Payment / adjustment" if amount==0 and paid else
                            ("Sale" if mode=="Debit" else "Purchase"))
                    lt.insert("","end",values=(rec["txn_date"],rec["bill_no"] or "—",detail,
                                                money(amount),money(paid),party_balance_text(running, "customer" if mode=="Debit" else "supplier")))
                tk.Label(ledger,text=f"{party_balance_text(running, 'customer' if mode=='Debit' else 'supplier')}",bg="#09090B",
                         fg=colors[mode],font=("Aptos",12,"bold")).pack(fill="x",padx=14,pady=12)
            tree.bind("<Double-Button-1>",open_party_ledger,add="+")
            refresh_party_list(); load_party()
            return

        # Cash-in-hand report retains its cumulative cash breakdown.
        tree=ttk.Treeview(self.report_detail,columns=("Date/Party","Entry","Debit","Credit","Net / Balance"),show="headings",style="Report.Treeview")
        for c in tree["columns"]: tree.heading(c,text=c); tree.column(c,width=170,anchor="w")
        tree.pack(fill="both",expand=True,padx=14,pady=8)
        summary=tk.Label(self.report_detail,text="",bg="#09090B",fg=colors[mode],font=("Aptos",12,"bold")); summary.pack(fill="x",padx=14,pady=12)
        with db() as con:
            sales=float(con.execute("SELECT COALESCE(SUM(paid),0) FROM sales").fetchone()[0])
            purchases=float(con.execute("SELECT COALESCE(SUM(paid),0) FROM purchases").fetchone()[0])
            expenses=float(con.execute("SELECT COALESCE(SUM(amount),0) FROM expenses").fetchone()[0])
        tree.insert("","end",values=("All-time sales receipts","Cash received",money(sales),"—",money(sales)))
        tree.insert("","end",values=("All-time supplier payments","Cash paid","—",money(purchases),money(-purchases)))
        tree.insert("","end",values=("All-time recorded expenses","Cash paid","—",money(expenses),money(-expenses)))
        net=sales-purchases-expenses
        summary.config(text=f"EXACT CASH IN HAND (recorded transactions): {money(net)} | Receipts {money(sales)} − Supplier payments {money(purchases)} − Expenses {money(expenses)}")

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

    def add_recent_entries_table(self, parent, kind):
        """Compact read-only preview of the latest five saved transactions."""
        box=tk.LabelFrame(parent,text="  RECENT ENTRIES  ",bg=PANEL,fg="#F4F4F6",
                          font=("Aptos",10,"bold"),bd=1,relief="groove")
        box.pack(fill="x",expand=False,padx=18,pady=(1,4))
        columns={
            "sales":("Date","Customer","Bill No.","Amount","Paid"),
            "purchases":("Date","Supplier","Bill No.","Items","Amount","Paid"),
            "expenses":("Date","Category","Notes","Amount"),
            "capital":("Date","Entry","Source","Person / Source","Amount","Mode")
        }[kind]
        tree=ttk.Treeview(box,columns=columns,show="headings",height=4,selectmode="none")
        widths={"Date":78,"Customer":125,"Supplier":125,"Bill No.":78,"Items":105,
                "Category":105,"Notes":145,"Entry":72,"Source":92,
                "Person / Source":112,"Amount":82,"Paid":72,"Mode":65}
        for col in columns:
            tree.heading(col,text=col)
            tree.column(col,width=widths.get(col,100),minwidth=55,anchor=("e" if col in ("Amount","Paid") else "w"),stretch=True)
        tree.pack(fill="x",expand=False,padx=4,pady=2)
        self.recent_entry_trees=getattr(self,"recent_entry_trees",{})
        self.recent_entry_trees[kind]=tree
        self.refresh_recent_entries_table(kind)
        return box

    def refresh_recent_entries_table(self, kind):
        tree=getattr(self,"recent_entry_trees",{}).get(kind)
        if tree is None or not tree.winfo_exists():
            return
        queries={
            "sales":("SELECT txn_date,customer,bill_no,amount,paid FROM sales ORDER BY id DESC LIMIT 5",),
            "purchases":("SELECT txn_date,supplier,bill_no,notes,amount,paid FROM purchases ORDER BY id DESC LIMIT 5",),
            "expenses":("SELECT txn_date,category,notes,amount FROM expenses ORDER BY id DESC LIMIT 5",),
            "capital":("SELECT txn_date,entry_type,source_type,person_name,amount,payment_mode FROM capital_entries ORDER BY id DESC LIMIT 5",)
        }
        with db() as con:
            rows=con.execute(queries[kind][0]).fetchall()
        tree.delete(*tree.get_children())
        for row in rows:
            vals=list(row)
            # Display dates consistently without changing stored ISO dates.
            try: vals[0]=datetime.strptime(str(vals[0]),"%Y-%m-%d").strftime("%d/%m/%Y")
            except Exception: pass
            if kind=="sales": vals[3]=money(vals[3]); vals[4]=money(vals[4])
            elif kind=="purchases": vals[4]=money(vals[4]); vals[5]=money(vals[5])
            elif kind=="expenses": vals[3]=money(vals[3])
            else: vals[4]=money(vals[4])
            tree.insert("","end",values=vals)

    def refresh_all_recent_entry_tables(self):
        for kind in ("sales","purchases","expenses","capital"):
            try: self.refresh_recent_entries_table(kind)
            except Exception: pass

    def build_entry_tab(self,title,table):
        f=self.entry_tab_frames[title]
        self.add_entry_back_button(f)
        dark = getattr(self, "theme_mode", "Dark") == "Dark"
        tk.Label(f,text=title,bg=BG,fg=("#F0F0F2" if dark else "#202124"),font=("Aptos",20,"bold")).pack(anchor="w",padx=18,pady=(7,3))
        panel=tk.LabelFrame(f,text="  ENTRY DETAILS  ",bg=PANEL,fg="#B5B5BE",
                            font=("Aptos",11,"bold"),bd=2,relief="groove",
                            highlightbackground=GREEN3,labelanchor="nw")
        panel.pack(fill="x",padx=18,pady=4)
        fields=tk.Frame(panel,bg=PANEL); fields.pack(fill="x",padx=9,pady=5)
        party_label="Customer" if table=="sales" else "Supplier"
        vars={}
        entry_widgets={}
        focus_widgets={}
        detail_label="Items" if table=="purchases" else "Notes / Details"
        if table=="purchases":
            specs=[("Date (DD/MM/YYYY)",date.today().strftime("%d/%m/%Y")),("Supplier","Select a supplier"),
                   ("Bill / Invoice No.",""),("Items",""),("Total Amount (₹)",""),
                   ("Paid Amount (₹)","")]
        else:
            specs=[("Date (DD/MM/YYYY)",date.today().strftime("%d/%m/%Y")),("Customer","Select a customer"),
                   ("Bill / Invoice No.",""),("Amount (₹)",""),("Paid Amount (₹)",""),
                   ("Notes / Details","")]
        for i,(label,default) in enumerate(specs):
            # Sales layout follows the requested entry order: Date/Customer,
            # Invoice/Notes, then Amount/Paid Amount.
            if table=="sales":
                sales_positions={"Date (DD/MM/YYYY)":(0,0),"Customer":(0,1),
                                "Bill / Invoice No.":(1,0),"Notes / Details":(1,1),
                                "Amount (₹)":(2,0),"Paid Amount (₹)":(2,1)}
                row,col=sales_positions[label]
            else:
                row=i//2; col=i%2
            cell=tk.Frame(fields,bg=PANEL)
            cell.grid(row=row,column=col,sticky="ew",padx=7,pady=4)
            tk.Label(cell,text=label,bg=PANEL,fg=("#F4F4F6" if dark else "#202124"),
                     font=("Aptos",10,"bold")).pack(anchor="w",pady=(0,2))
            v=tk.StringVar(value=default); vars[label]=v
            if label == party_label:
                cb=ttk.Combobox(cell,textvariable=v,state="readonly",font=("Aptos",11),height=12)
                cb.pack(fill="x",ipady=1)
                focus_widgets[label]=cb
                self.party_widgets=getattr(self,"party_widgets",[])
                self.party_widgets.append((cb,"customers" if table=="sales" else "suppliers"))
                self.refresh_party_dropdowns()
                balance_lbl=tk.Label(cell,text="Outstanding balance: ₹0.00",bg=PANEL,fg=("#FFC857" if dark else "#202124"),
                                    font=("Aptos",8,"bold"))
                balance_lbl.pack(anchor="w",pady=(1,0))
                def update_party_balance(_event=None, party_var=v, label=balance_lbl, dbtable=table):
                    party_name=party_var.get().strip()
                    if not party_name or party_name.startswith("Select "):
                        label.config(text="Outstanding balance: ₹0.00")
                        return
                    partycol="customer" if dbtable=="sales" else "supplier"
                    with db() as con:
                        bal=con.execute(f"SELECT COALESCE(SUM(amount-paid),0) FROM {dbtable} WHERE {partycol}=?",(party_name,)).fetchone()[0]
                    bal=float(bal or 0)
                    label.config(text=(f"Outstanding balance: {money(bal)}" if bal>=0 else f"Advance / credit: {money(abs(bal))}"))
                cb.bind("<<ComboboxSelected>>",update_party_balance)
                # Keep the label synchronized even when the form resets the
                # selection programmatically after saving an entry.
                v.trace_add("write", lambda *_args, fn=update_party_balance: fn())
                if table=="purchases":
                    cb.bind("<<ComboboxSelected>>",lambda _e:self.refresh_purchase_items(),add="+")
                    self.purchase_supplier_var=v
            elif table=="purchases" and label=="Items":
                itemcb=ttk.Combobox(cell,textvariable=v,state="readonly",font=("Aptos",11),height=12)
                itemcb.pack(fill="x",ipady=1)
                focus_widgets[label]=itemcb
                self.purchase_item_combo=itemcb
                self.refresh_purchase_items()
            else:
                ent=tk.Entry(cell,textvariable=v,font=("Aptos",11),bg=FIELD,fg="#FFFFFF",
                             insertbackground="#FFFFFF",relief="solid",bd=1,
                             highlightthickness=1,highlightbackground="#45454D",
                             highlightcolor="#F05A45")
                ent.pack(fill="x",ipady=2)
                entry_widgets[label]=ent
                focus_widgets[label]=ent
            fields.columnconfigure(col,weight=1,uniform="entrycols")
        def save():
            dt=vars["Date (DD/MM/YYYY)"].get().strip()
            party=vars[party_label].get().strip()
            # Validate the required party FIRST, before parsing the date or
            # amounts, so the user gets the precise prompt requested.
            if not party or party.lower() in ("select a customer", "select a supplier"):
                prompt = "Select customer first" if table == "sales" else "Select supplier first"
                messagebox.showerror("Selection Required", prompt)
                return
            try:
                dt=parse_date_flexible(dt).isoformat()
                amt_text=vars["Total Amount (₹)" if table=="purchases" else "Amount (₹)"].get().strip()
                paid_text=vars["Paid Amount (₹)"].get().strip()
                # Treat an empty amount field as zero for installment/advance receipts.
                amt=float(amt_text) if amt_text else 0.0
                paid=float(paid_text) if paid_text else 0.0
                # Payment-only entry: amount=0 and paid>0 settles an existing
                # outstanding balance without creating a new bill.
                payment_only=(amt==0 and paid>0)
                if amt<0 or paid<0: raise ValueError
                if payment_only:
                    partycol="customer" if table=="sales" else "supplier"
                    with db() as con:
                        outstanding=float(con.execute(
                            f"SELECT COALESCE(SUM(amount-paid),0) FROM {table} WHERE {partycol}=?",
                            (party,)).fetchone()[0])
                    # Payments may exceed current dues; excess is recorded as
                    # advance/credit and offsets future bills for this party.
                elif amt==0 and paid==0:
                    raise ValueError
            except Exception:
                messagebox.showerror("Invalid entry","Enter a valid date and party. For a normal bill, amount must be positive. Overpayments are carried forward as party advance. For a balance/advance payment, leave Amount blank or set it to 0 and enter payment in Paid Amount.")
                return
            if table=="purchases" and paid>0:
                with db() as con:
                    cash_received=float(con.execute("SELECT COALESCE(SUM(paid),0) FROM sales").fetchone()[0])
                    cash_capital=float(con.execute("SELECT COALESCE(SUM(CASE WHEN entry_type='Return' THEN -amount ELSE amount END),0) FROM capital_entries WHERE payment_mode='Cash'").fetchone()[0])
                    purchase_paid=float(con.execute("SELECT COALESCE(SUM(paid),0) FROM purchases").fetchone()[0])
                    expenses=float(con.execute("SELECT COALESCE(SUM(amount),0) FROM expenses").fetchone()[0])
                    available=cash_received+cash_capital-purchase_paid-expenses
                if paid>available+0.00001:
                    messagebox.showerror("Insufficient Cash in Hand",f"Available cash: {money(available)}\nPurchase payment requested: {money(paid)}\nEntry was not saved.")
                    return
            with db() as con:
                con.execute(f"INSERT INTO {table}(txn_date,{ 'customer' if table=='sales' else 'supplier'},bill_no,amount,paid,notes) VALUES(?,?,?,?,?,?)",
                    (dt,party,vars["Bill / Invoice No."].get().strip(),amt,paid,vars[detail_label].get().strip()))
            messagebox.showinfo("Saved","Entry saved successfully.")
            for label in ("Bill / Invoice No.",("Total Amount (₹)" if table=="purchases" else "Amount (₹)"),detail_label): vars[label].set("")
            vars["Paid Amount (₹)"].set("")
            vars[party_label].set("Select a customer" if table=="sales" else "Select a supplier")
            # Every freshly cleared Sales/Purchase form starts with today's date.
            vars["Date (DD/MM/YYYY)"].set(date.today().strftime("%d/%m/%Y"))
            self.refresh_all_views()
        # Enter-key data-entry flow for the complete Sales/Purchase form.
        # Optional detail fields are included before Amount so Paid Amount
        # remains the final field and Enter there performs Save.
        if table == "sales":
            enter_order = ["Date (DD/MM/YYYY)", "Customer", "Bill / Invoice No.",
                           "Notes / Details", "Amount (₹)", "Paid Amount (₹)"]
        else:
            enter_order = ["Date (DD/MM/YYYY)", "Supplier", "Bill / Invoice No.",
                           "Items", "Total Amount (₹)", "Paid Amount (₹)"]
        enter_order = [name for name in enter_order if name in focus_widgets]
        for index, name in enumerate(enter_order):
            widget = focus_widgets[name]
            if table == "sales" and name == "Customer":
                def customer_enter(_event):
                    selected = vars["Customer"].get().strip()
                    if not selected or selected.lower() == "select a customer":
                        messagebox.showerror("Selection Required", "Select a customer")
                        focus_widgets["Customer"].focus_set()
                        return "break"
                    focus_widgets["Bill / Invoice No."].focus_set()
                    return "break"
                widget.bind("<Return>", customer_enter)
            elif index == len(enter_order) - 1:
                widget.bind("<Return>", lambda _event: (save(), "break")[1])
            else:
                next_widget = focus_widgets[enter_order[index + 1]]
                widget.bind("<Return>", lambda _event, target=next_widget:
                            (target.focus_set(), "break")[1])
        save_button=tk.Button(f,text="  SAVE ENTRY  ",command=save,bg=GREEN2,fg="white",
                  activebackground=GREEN3,activeforeground="#052E24",
                  font=("Aptos",11, "bold"),relief="raised",bd=2,
                  padx=24,pady=13)
        save_button.pack(anchor="w",padx=38,pady= (3,8) if table == "sales" else 12)
        tk.Label(f,text="Balance / advance payment: select party, set Amount/Total to 0, enter payment in Paid Amount, then Save Entry. Overpayment is carried forward automatically as Customer Advance / Supplier Advance and offsets future bills.",
                 bg=BG,fg=("#FFC857" if dark else "#202124"),font=("Aptos",8)).pack(anchor="w",padx=22,pady=(0,3))
        self.add_recent_entries_table(f,table)

    def refresh_purchase_items(self):
        if not hasattr(self,"purchase_item_combo") or not hasattr(self,"purchase_supplier_var"): return
        supplier=self.purchase_supplier_var.get().strip()
        with db() as con:
            items=[r[0] for r in con.execute("SELECT item FROM supplier_items WHERE supplier=? ORDER BY item",(supplier,))]
        self.purchase_item_combo.configure(values=items)
        if self.purchase_item_combo.get() not in items: self.purchase_item_combo.set(items[0] if items else "")

    def build_expenses(self):
        f=self.entry_tab_frames["Expenses"]
        self.add_entry_back_button(f)
        tk.Label(f,text="EXPENSES",bg=BG,fg="#FFFFFF",font=("Aptos",19,"bold")).pack(anchor="w",padx=18,pady=(6,2))
        category_box=tk.Frame(f,bg=BG)
        category_box.pack(anchor="w",padx=18,pady=(0,3))
        tk.Button(category_box,text="＋ Add Category",command=self.add_expense_category,bg="#28A745",fg="white",
                  activebackground="#218838",activeforeground="white",relief="flat",
                  font=("Aptos",10,"bold"),width=16,height=1).pack(side="left",padx=(0,6))
        tk.Button(category_box,text="✎ Edit Category",command=self.edit_expense_category,bg="#F2C230",fg="#171719",
                  activebackground="#D9A91E",relief="flat",font=("Aptos",10,"bold"),width=16,height=1).pack(side="left",padx=6)
        tk.Button(category_box,text="✕ Delete Category",command=self.delete_expense_category,bg="#D94B4B",fg="white",
                  activebackground="#B93636",relief="flat",font=("Aptos",10,"bold"),width=16,height=1).pack(side="left",padx=6)
        fields=tk.Frame(f,bg=BG); fields.pack(anchor="nw",padx=18,pady=5)
        labels=["Date (DD/MM/YYYY)","Category","Amount","Notes"]
        defaults=[date.today().isoformat(),"","", ""]
        vs=[]; focus_widgets={}
        for i,(lab,default) in enumerate(zip(labels,defaults)):
            tk.Label(fields,text=lab,bg=BG,fg="#F0F0F2",font=("Aptos",9,"bold")).grid(row=0,column=i,padx=4,pady=1,sticky="w")
            v=tk.StringVar(value=default); vs.append(v)
            if lab=="Category":
                with db() as con:
                    self.expense_categories=[r[0] for r in con.execute("SELECT name FROM expense_categories ORDER BY name")]
                v.set(self.expense_categories[0] if self.expense_categories else "")
                catbox=ttk.Combobox(fields,textvariable=v,values=self.expense_categories,state="readonly",width=23,font=("Aptos",9))
                catbox.grid(row=1,column=i,padx=4,pady=2,ipady=1)
                self.expense_category_box=catbox
                focus_widgets[lab]=catbox
            else:
                ent=tk.Entry(fields,textvariable=v,width=25,bg="#101014",fg="#FFFFFF",insertbackground="#FFFFFF",relief="solid",bd=1,font=("Aptos",9))
                ent.grid(row=1,column=i,padx=4,pady=2,ipady=1)
                focus_widgets[lab]=ent
        def save():
            try: date.fromisoformat(vs[0].get()); amount=float(vs[2].get()); assert amount>0 and vs[1].get().strip()
            except: messagebox.showerror("Invalid","Enter valid date, category and positive amount."); return
            with db() as con: con.execute("INSERT INTO expenses(txn_date,category,amount,notes) VALUES(?,?,?,?)",(vs[0].get(),vs[1].get(),amount,vs[3].get()))
            # Immediately recalculate dashboard and Reports financial cards after expense is committed.
            self.refresh_dashboard()
            self.refresh_recent_entries_table("expenses")
            messagebox.showinfo("Saved","Expense saved.")
            vs[2].set(""); vs[3].set("")
            vs[0].set(date.today().isoformat())
            if self.expense_categories:
                vs[1].set(self.expense_categories[0])
        expense_order=["Date (DD/MM/YYYY)","Category","Amount","Notes"]
        for index, name in enumerate(expense_order):
            widget=focus_widgets[name]
            if index == len(expense_order)-1:
                widget.bind("<Return>", lambda _event: (save(), "break")[1])
            else:
                next_widget=focus_widgets[expense_order[index+1]]
                widget.bind("<Return>", lambda _event, target=next_widget: (target.focus_set(), "break")[1])
        tk.Button(f,text="Save Expense",command=save,bg="#F2C230",fg="#171719",relief="flat",font=("Aptos",11,"bold"),padx=14,pady=5).pack(anchor="w",padx=22)
        self.add_recent_entries_table(f,"expenses")



    def _refresh_expense_category_choices(self, selected=None):
        with db() as con:
            self.expense_categories=[r[0] for r in con.execute("SELECT name FROM expense_categories ORDER BY name")]
        self.expense_category_box.configure(values=self.expense_categories)
        if selected in self.expense_categories:
            self.expense_category_box.set(selected)
        elif self.expense_category_box.get() not in self.expense_categories:
            self.expense_category_box.set(self.expense_categories[0] if self.expense_categories else "")

    def edit_expense_category(self):
        with db() as con:
            cats=[r[0] for r in con.execute("SELECT name FROM expense_categories ORDER BY name")]
        if not cats:
            messagebox.showinfo("No Categories","Add a category first."); return
        dialog=tk.Toplevel(self); dialog.title("Edit Expense Category"); dialog.configure(bg=BG); dialog.geometry("430x220")
        dialog.transient(self); dialog.grab_set()
        tk.Label(dialog,text="SELECT CATEGORY",bg=BG,fg="#FFFFFF",font=("Aptos",12,"bold")).pack(pady=(14,6))
        selected=tk.StringVar(value=cats[0])
        combo=ttk.Combobox(dialog,textvariable=selected,values=cats,state="readonly",width=34); combo.pack(padx=18,pady=5)
        tk.Label(dialog,text="NEW CATEGORY NAME",bg=BG,fg="#FFFFFF",font=("Aptos",10,"bold")).pack(pady=(8,4))
        newv=tk.StringVar(value=cats[0]); entry=tk.Entry(dialog,textvariable=newv,bg="#101014",fg="white",insertbackground="white"); entry.pack(fill="x",padx=18,ipady=5)
        combo.bind("<<ComboboxSelected>>",lambda e:newv.set(selected.get()))
        def update():
            old=selected.get().strip(); new=newv.get().strip()
            if not new: messagebox.showerror("Required","Enter a category name.",parent=dialog); return
            if old==new: dialog.destroy(); return
            try:
                with db() as con:
                    con.execute("UPDATE expense_categories SET name=? WHERE name=?",(new,old))
                    con.execute("UPDATE expenses SET category=? WHERE category=?",(new,old))
            except sqlite3.IntegrityError:
                messagebox.showerror("Already exists","That category already exists.",parent=dialog); return
            self._refresh_expense_category_choices(new); dialog.destroy()
        tk.Button(dialog,text="UPDATE CATEGORY",command=update,bg="#F2C230",fg="#171719",relief="flat",font=("Aptos",10,"bold"),padx=15,pady=8).pack(pady=12)

    def delete_expense_category(self):
        with db() as con:
            cats=[r[0] for r in con.execute("SELECT name FROM expense_categories ORDER BY name")]
        if not cats:
            messagebox.showinfo("No Categories","No categories to delete."); return
        dialog=tk.Toplevel(self); dialog.title("Delete Expense Category"); dialog.configure(bg=BG); dialog.geometry("420x170")
        dialog.transient(self); dialog.grab_set()
        tk.Label(dialog,text="SELECT CATEGORY TO DELETE",bg=BG,fg="#FFFFFF",font=("Aptos",12,"bold")).pack(pady=14)
        selected=tk.StringVar(value=cats[0]); combo=ttk.Combobox(dialog,textvariable=selected,values=cats,state="readonly",width=34); combo.pack(padx=18,pady=5)
        def delete():
            name=selected.get()
            with db() as con:
                used=con.execute("SELECT COUNT(*) FROM expenses WHERE category=?",(name,)).fetchone()[0]
            if used:
                if not messagebox.askyesno("Category in Use",f"{used} expense record(s) use this category. Delete category anyway? Existing expenses will retain the category text, but it will no longer be selectable.",parent=dialog): return
            if not messagebox.askyesno("Confirm Delete",f"Delete category '{name}'?",parent=dialog): return
            with db() as con: con.execute("DELETE FROM expense_categories WHERE name=?",(name,))
            self._refresh_expense_category_choices(); dialog.destroy()
        tk.Button(dialog,text="DELETE CATEGORY",command=delete,bg="#D94B4B",fg="white",relief="flat",font=("Aptos",10,"bold"),padx=15,pady=8).pack(pady=12)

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
            self._refresh_expense_category_choices(name)
            dialog.destroy()
        tk.Button(dialog,text="SAVE CATEGORY",command=add,bg="#28A745",fg="white",relief="flat",
                  font=("Aptos",11,"bold"),width=18,height=2).pack(pady=12)

    def build_parties(self, title, table):
        f=self.page(title)
        heading = "ADD CUSTOMER" if table=="customers" else "ADD SUPPLIER"
        tk.Label(f,text=heading,bg=BG,fg="#F0F0F2",font=("Aptos",20,"bold")).pack(anchor="w",padx=22,pady=(22,10))
        panel=tk.Frame(f,bg=PANEL,highlightbackground=GREEN3,highlightthickness=1)
        panel.pack(fill="x",padx=22,pady=8)
        vals={}
        for i,(label,width) in enumerate([("Name",30),("Phone",22),("Address",45)]):
            # Restore the full-width input bars: distribute available panel width
            # proportionally to the original Name/Phone/Address sizing.
            panel.grid_columnconfigure(i, weight=width, uniform="party_fields")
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
            self.refresh_report_party_dropdown()
            self.refresh_dashboard()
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
        tablebox=tk.Frame(f,bg=BG)
        tablebox.pack(fill="x",expand=False,padx=22,pady=8)
        tree=ttk.Treeview(tablebox,columns=cols,show="headings",selectmode="browse",height=6)
        ybar=ttk.Scrollbar(tablebox,orient="vertical",command=tree.yview)
        xbar=ttk.Scrollbar(tablebox,orient="horizontal",command=tree.xview)
        tree.configure(yscrollcommand=ybar.set,xscrollcommand=xbar.set)
        # Stretch the records table and distribute its columns across the full
        # available width beneath the action buttons. Keep the six-row height.
        party_widths = {"Name": 300, "Phone": 220, "Address": 600}
        for c in cols:
            tree.heading(c,text=c)
            tree.column(c,width=party_widths[c],minwidth=100,stretch=True,anchor="w")
        tree.grid(row=0,column=0,sticky="nsew")
        ybar.grid(row=0,column=1,sticky="ns")
        xbar.grid(row=1,column=0,sticky="ew")
        tablebox.grid_rowconfigure(0,weight=1); tablebox.grid_columnconfigure(0,weight=1)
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
                win.destroy(); load_parties(); self.refresh_all_views()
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
            load_parties(); self.refresh_all_views()
            messagebox.showinfo("Deleted",f"{title[:-1]} deleted.")
        # Create action buttons only after their callback functions are defined.
        tk.Button(buttonrow,text="EDIT SELECTED",command=edit_party,bg="#F2C230",fg="#171719",relief="flat",font=("Aptos",10,"bold"),width=16,height=2).pack(side="right",padx=(8,0))
        tk.Button(buttonrow,text="DELETE SELECTED",command=delete_party,bg="#F05A45",fg="white",relief="flat",font=("Aptos",10,"bold"),width=16,height=2).pack(side="right",padx=(8,0))
        load_parties()

    def open_supplier_item_dialog(self):
        win=tk.Toplevel(self)
        win.title("Manage Supplier Items")
        win.configure(bg=BG)
        win.geometry("680x620")
        win.minsize(640,560)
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
        tree.pack(fill="both",expand=True,padx=22,pady=6)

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
            self.refresh_purchase_items()
            self.refresh_dashboard()
            self.refresh_report_party_dropdown()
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
            self.refresh_purchase_items()
            self.refresh_dashboard()
            self.refresh_report_party_dropdown()
            messagebox.showinfo("Deleted","Supplier item deleted.",parent=win)

        actions=tk.Frame(win,bg=BG)
        actions.pack(side="bottom",fill="x",pady=12)
        tk.Button(actions,text="SAVE ITEM",command=save_item,bg="#28A745",fg="white",
                  font=("Aptos",11,"bold"),relief="flat",width=16,height=2).pack(side="left",padx=8)
        tk.Button(actions,text="DELETE SELECTED ITEM",command=delete_item,bg="#F05A45",fg="white",
                  font=("Aptos",11,"bold"),relief="flat",width=22,height=2).pack(side="left",padx=8)

        sup.bind("<<ComboboxSelected>>",load_items)
        if suppliers:
            sup.current(0)
            load_items()

    def build_reports(self):
        f=self.page("Reports")
        tk.Label(f,text="REPORTS",bg=BG,fg="#FFFFFF",font=("Aptos",22,"bold")).pack(anchor="w",padx=22,pady=(18,8))
        top=tk.Frame(f,bg=BG); top.pack(fill="x",padx=14,pady=12)
        tk.Label(top,text="From (DD/MM/YYYY)",bg=BG,fg="#F4F4F6",font=("Aptos",11,"bold")).pack(side="left")
        self.fromv=tk.StringVar(value=date.today().replace(day=1).strftime("%d/%m/%Y"))
        tk.Entry(top,textvariable=self.fromv,width=13,bg="#101014",fg="#FFFFFF",insertbackground="#FFFFFF",relief="solid",bd=1,font=("Aptos",11)).pack(side="left",padx=5)
        tk.Label(top,text="To",bg=BG,fg="#F4F4F6",font=("Aptos",11,"bold")).pack(side="left")
        self.tov=tk.StringVar(value=date.today().strftime("%d/%m/%Y"))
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
        self.style.configure("Report.Treeview",background="#222228",fieldbackground="#222228",foreground="#FFFFFF",font=("Aptos",11,"bold"),rowheight=34)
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
        start=report_date_iso(self.fromv.get()); end=report_date_iso(self.tov.get())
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
        # Date-wise report displays the running outstanding balance per party.
        # A payment-only installment (amount=0, paid=4000) reduces prior dues;
        # it must not appear as a standalone negative balance of -4000.
        rows.sort(key=lambda x: (x[0], x[7], x[8] if x[8] is not None else -1))
        running = {}
        corrected = []
        for row in rows:
            if row[7] in ("sales", "purchases"):
                key = (row[7], row[2])
                balance = running.get(key, 0.0) + float(row[4] or 0) - float(row[5] or 0)
                running[key] = balance
                row = row[:6] + (balance,) + row[7:]
            corrected.append(row)
        party = getattr(self, "party_filter", None)
        selected_party = party.get().strip() if party else "All"
        # Party dropdown uses exact matching; All shows every entry in the chosen dates.
        if selected_party and selected_party.casefold() != "all":
            corrected = [r for r in corrected if str(r[2]).casefold() == selected_party.casefold()]
        return corrected

    def refresh_report(self):
        if not hasattr(self,"tree"): return
        try: rows=self.report_rows()
        except Exception as e:
            messagebox.showerror("Date filter",f"Please check dates. {e}"); return
        self.tree.delete(*self.tree.get_children())
        self.report_record_map={}
        for n,row in enumerate(rows):
            iid=str(n)
            if getattr(self,"report_mode",None) in ("Sales","Purchase"):
                display_values=(row[0],row[1],row[2],row[3],money(row[4]),money(row[5]))
            else:
                display_values=(row[0],row[1],row[2],row[3],money(row[4]),money(row[5]),party_balance_text(row[6], "customer" if row[7]=="sales" else "supplier") if row[7] in ("sales","purchases") else money(row[6]))
            self.tree.insert("", "end",iid=iid,values=display_values)
            self.report_record_map[iid]=(row[7],row[8]) if len(row)>8 else (None,None)
        kind=self.kind.get()
        start=report_date_iso(self.fromv.get()); end=report_date_iso(self.tov.get())
        report_mode=getattr(self,"report_mode",None)
        if report_mode in ("Sales","Purchase"):
            table_name="sales" if report_mode=="Sales" else "purchases"
            party_col="customer" if report_mode=="Sales" else "supplier"
            selected=self.party_filter.get().strip() if hasattr(self,"party_filter") else "All"
            where_party=""; params=[]
            if selected and selected.casefold()!="all":
                where_party=f" AND {party_col}=?"; params.append(selected)
            with db() as con:
                period_total=float(con.execute(f"SELECT COALESCE(SUM(amount),0) FROM {table_name} WHERE txn_date BETWEEN ? AND ?{where_party}",(start,end,*params)).fetchone()[0])
                # Outstanding is the live ledger balance across all dates, filtered to selected party if chosen.
                outstanding=float(con.execute(f"SELECT COALESCE(SUM(amount-paid),0) FROM {table_name} WHERE 1=1{where_party}",tuple(params)).fetchone()[0])
            label="Total Sale" if report_mode=="Sales" else "Total Purchase"
            self.report_total.config(text=f"{label}: {money(period_total)}")
            self.report_balance.config(text=f"Total Remaining Balance: {money(outstanding)}")
            self.report_expenses.config(text="")
            return
        with db() as con:
            purchase_total=float(con.execute(
                "SELECT COALESCE(SUM(amount),0) FROM purchases WHERE txn_date BETWEEN ? AND ?",(start,end)
            ).fetchone()[0])
            expense_total=float(con.execute(
                "SELECT COALESCE(SUM(amount),0) FROM expenses WHERE txn_date BETWEEN ? AND ?",(start,end)
            ).fetchone()[0])
        # Footer must show the net outstanding per party, not the sum of
        # every historical row balance (which double-counts the same ledger).
        sales_party_balances={}
        purchase_party_balances={}
        for r in rows:
            if r[1]=="Sales":
                sales_party_balances[str(r[2])] = float(r[6] or 0)
            elif r[1]=="Purchase":
                purchase_party_balances[str(r[2])] = float(r[6] or 0)
        sales_debit=float(sum(sales_party_balances.values()))
        purchase_credit=float(sum(purchase_party_balances.values()))
        if kind=="All":
            self.report_total.config(text=f"Debit Balance (Sales): {money(sales_debit)}")
            self.report_balance.config(text=f"Credit Balance (Purchase): {money(purchase_credit)}")
            self.report_expenses.config(text=f"Total Expenses: {money(expense_total)}")
        elif kind=="Expenses":
            filtered_expense_total=float(sum(float(r[4] or 0) for r in rows if r[1]=="Expense"))
            self.report_total.config(text=f"Total Expenses: {money(filtered_expense_total)}")
            self.report_balance.config(text="")
            self.report_expenses.config(text="")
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
            w=csv.writer(fp)
            if getattr(self,"report_mode",None) in ("Sales","Purchase"):
                w.writerow(["Date","Type","Party/Category","Bill No","Amount","Paid"]); w.writerows([r[:6] for r in rows])
            else:
                w.writerow(["Date","Type","Party/Category","Bill No","Amount","Paid","Balance"]); w.writerows([r[:7] for r in rows])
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

    def refresh_report_party_dropdown(self):
        combo=getattr(self,"party_combo",None)
        mode=getattr(self,"report_mode",None)
        if not combo or not mode or not combo.winfo_exists():
            return
        values=["All"]
        if mode in ("Sales","Purchase"):
            table="sales" if mode=="Sales" else "purchases"
            col="customer" if mode=="Sales" else "supplier"
            with db() as con:
                values += [r[0] for r in con.execute(f"SELECT DISTINCT {col} FROM {table} WHERE COALESCE({col},'')<>'' ORDER BY {col}")]
        else:
            with db() as con:
                values += [r[0] for r in con.execute("SELECT DISTINCT category FROM expenses WHERE COALESCE(category,'')<>'' ORDER BY category")]
        current=self.party_filter.get() if hasattr(self,"party_filter") else "All"
        combo.configure(values=values)
        if current not in values:
            self.party_filter.set("All")

    def refresh_all_views(self):
        self.refresh_all_recent_entry_tables()
        try: self.update_entries_summary()
        except Exception: pass
        self.refresh_party_dropdowns()
        self.refresh_purchase_items()
        self.refresh_report_party_dropdown()
        try: self.refresh_dashboard()
        except Exception: pass
        try: self.refresh_report()
        except Exception: pass

    def refresh_party_dropdowns(self):
        if not hasattr(self, "party_widgets"): return
        with db() as con:
            for widget, table in self.party_widgets:
                names=[r[0] for r in con.execute(f"SELECT name FROM {table} ORDER BY name")]
                placeholder="Select a customer" if table=="customers" else "Select a supplier"
                widget.configure(values=[placeholder]+names)
                if not widget.get().strip() or widget.get() not in names:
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
        try: self.refresh_reports_financial_cards()
        except Exception: pass


    # Redesigned reports hub: focused report pages, colorful actions, and party filter.
    def build_reports(self):
        f=self.page("Reports")
        self.report_home=tk.Frame(f,bg=BG); self.report_home.pack(fill="both",expand=True)
        tk.Label(self.report_home,text="REPORT CENTER",bg=BG,fg="#FFFFFF",font=("Aptos",25,"bold")).pack(anchor="w",padx=24,pady=(24,4))
        tk.Label(self.report_home,text="Choose a report to explore transactions and balances",bg=BG,fg="#B5B5BE",font=("Aptos",12)).pack(anchor="w",padx=26,pady=(0,25))
        cards=tk.Frame(self.report_home,bg=BG); cards.pack(fill="both",expand=True,padx=18)
        cards.grid_columnconfigure((0,1,2), weight=1, uniform="reportcard")
        cards.grid_rowconfigure((0,1), weight=1, uniform="reportrow")
        report_items=[
            ("Sales Report","Customer transactions, receipts and outstanding","Sales","#20A464","↗"),
            ("Purchase Report","Supplier purchases, payments and payable","Purchase","#3678E5","▣"),
            ("Expense Report","Expense entries and date-wise totals","Expenses","#E58A24","₹"),
            ("Total Cash in Hand","Actual recorded cash balance","Cash","#F2C230","₹"),
            ("Debit Report","Receivable after customer advances are netted","Debit","#D94C79","↓"),
            ("Credit Report","Payable after supplier advances are netted","Credit","#6B5BD2","↑"),
            ("Sales Analytics","Monthly and yearly sales charts, top customers","Analytics","#18AFC0","📊")]
        with db() as con:
            cash_received=float(con.execute("SELECT COALESCE(SUM(paid),0) FROM sales").fetchone()[0])
            purchase_paid=float(con.execute("SELECT COALESCE(SUM(paid),0) FROM purchases").fetchone()[0])
            expenses_total=float(con.execute("SELECT COALESCE(SUM(amount),0) FROM expenses").fetchone()[0])
            debit_total=float(con.execute("SELECT COALESCE(SUM(amount-paid),0) FROM sales").fetchone()[0])
            credit_total=float(con.execute("SELECT COALESCE(SUM(amount-paid),0) FROM purchases").fetchone()[0])
        with db() as con:
            cash_capital=float(con.execute("SELECT COALESCE(SUM(CASE WHEN entry_type='Return' THEN -amount ELSE amount END),0) FROM capital_entries WHERE payment_mode='Cash'").fetchone()[0])
        cash_total=cash_received+cash_capital-purchase_paid-expenses_total
        financial_totals={"Cash":cash_total,"Debit":debit_total,"Credit":credit_total}
        self.report_financial_labels={}
        for idx,(title,desc,mode,color,icon) in enumerate(report_items):
            row,col=divmod(idx,3)
            card=tk.Frame(cards,bg=PANEL,highlightbackground=color,highlightthickness=2)
            card.grid(row=row,column=col,sticky="nsew",padx=9,pady=9)
            top=tk.Frame(card,bg=PANEL); top.pack(fill="x",padx=18,pady=(13,3))
            # Compact colored icon badge, keeping the glyph neatly inside a box.
            icon_box=tk.Frame(top,bg="#202A35",width=48,height=48,
                             highlightbackground=color,highlightthickness=1)
            icon_box.pack(side="left",padx=(0,10)); icon_box.pack_propagate(False)
            tk.Label(icon_box,text=icon,bg="#202A35",fg=color,
                     font=("Aptos",20,"bold")).pack(expand=True,fill="both")
            if mode in ("Cash","Debit","Credit"):
                amount_label=tk.Label(top,text=money(financial_totals[mode]),bg=PANEL,fg=color,font=("Aptos",19,"bold"))
                amount_label.pack(side="left",padx=(10,0))
                self.report_financial_labels[mode]=amount_label
            tk.Label(card,text=title,bg=PANEL,fg="white",font=("Aptos",16,"bold")).pack(anchor="w",padx=18,pady=(2,0))
            tk.Label(card,text=desc,bg=PANEL,fg="#B5B5BE",font=("Aptos",10),wraplength=260,justify="left").pack(anchor="w",padx=18,pady=(5,12))
            # Every report card is a single click target; remove the separate
            # "OPEN REPORT" button. Bind the callback to all nested widgets
            # (including icon badge and financial amount labels).
            if mode == "Analytics":
                callback = self.open_sales_analytics
            elif mode in ("Cash", "Debit", "Credit"):
                callback = lambda m=mode: self.open_financial_report(m)
            else:
                callback = lambda m=mode: self.open_report_mode(m)

            def bind_card_click(widget, cb=callback):
                widget.configure(cursor="hand2")
                widget.bind("<Button-1>", lambda _event, action=cb: action())
                for child in widget.winfo_children():
                    bind_card_click(child, cb)

            bind_card_click(card)
            # Hover affects ONLY the compact icon badge; the outer report card
            # and all surrounding content remain visually unchanged.
            badge_normal="#202A35"
            badge_hover="#34483F"
            def badge_enter(_event=None, box=icon_box, glyph=None):
                box.configure(bg=badge_hover)
                for child in box.winfo_children():
                    child.configure(bg=badge_hover)
            def badge_leave(_event=None, box=icon_box, glyph=None):
                box.configure(bg=badge_normal)
                for child in box.winfo_children():
                    child.configure(bg=badge_normal)
            icon_box.bind("<Enter>",badge_enter)
            icon_box.bind("<Leave>",badge_leave)
            for badge_child in icon_box.winfo_children():
                badge_child.bind("<Enter>",badge_enter)
                badge_child.bind("<Leave>",badge_leave)
        self.report_detail=tk.Frame(f,bg=BG)

    def open_report_mode(self,mode):
        self.report_home.pack_forget()
        self.report_detail.pack(fill="both",expand=True)
        for w in self.report_detail.winfo_children(): w.destroy()
        self.report_mode=mode
        color={"Sales":"#20A464","Purchase":"#3678E5","Expenses":"#E58A24"}[mode]
        head=tk.Frame(self.report_detail,bg=BG); head.pack(fill="x",padx=12,pady=(8,10))
        tk.Button(head,text="← Back to Reports",command=self.back_reports,bg="#7656C9",fg="white",activebackground="#6043AC",relief="flat",font=("Aptos",10,"bold"),padx=12,pady=8).pack(side="left",padx=(0,12))
        tk.Label(head,text=mode.upper()+" REPORT",bg=BG,fg=color,font=("Aptos",21,"bold")).pack(side="left")
        filters=tk.Frame(self.report_detail,bg=BG); filters.pack(fill="x",padx=12,pady=5)
        self.fromv=tk.StringVar(value=date.today().replace(day=1).strftime("%d/%m/%Y")); self.tov=tk.StringVar(value=date.today().strftime("%d/%m/%Y"))
        for label,var in [("From",self.fromv),("To",self.tov)]:
            tk.Label(filters,text=label,bg=BG,fg="white",font=("Aptos",10,"bold")).pack(side="left",padx=(4,3))
            tk.Entry(filters,textvariable=var,width=12,bg=FIELD,fg="white",insertbackground="white").pack(side="left",padx=4)
        party_label = "Customer" if mode == "Sales" else "Supplier" if mode == "Purchase" else "Category"
        tk.Label(filters,text=f"{party_label} (optional)",bg=BG,fg="white").pack(side="left",padx=(12,4))
        self.party_filter=tk.StringVar(value="All")
        party_values=["All"]
        if mode in ("Sales", "Purchase"):
            table_name = "sales" if mode == "Sales" else "purchases"
            party_column = "customer" if mode == "Sales" else "supplier"
            with db() as con:
                party_values += [r[0] for r in con.execute(f"SELECT DISTINCT {party_column} FROM {table_name} WHERE COALESCE({party_column},'')<>'' ORDER BY {party_column}")]
        else:
            with db() as con:
                party_values += [r[0] for r in con.execute("SELECT DISTINCT category FROM expenses WHERE COALESCE(category,'')<>'' ORDER BY category")]
        self.party_combo=ttk.Combobox(filters,textvariable=self.party_filter,values=party_values,width=20,state="readonly")
        self.party_combo.pack(side="left",padx=4)
        # Selection instantly refreshes the report; All is the default view.
        self.party_combo.bind("<<ComboboxSelected>>", lambda _e: self.refresh_report())
        self.viewmode=tk.StringVar(value="Date-wise"); self.kind=tk.StringVar(value=mode)
        # Date edits refresh on Enter/focus-out rather than on every keystroke,
        # avoiding transient invalid-date dialogs while typing.
        for date_entry in filters.winfo_children():
            if isinstance(date_entry, tk.Entry):
                date_entry.bind("<Return>", lambda _e: self.refresh_report())
                date_entry.bind("<FocusOut>", lambda _e: self.refresh_report())
        tk.Button(filters,text="Export CSV",command=self.export_csv,bg="#D94C79",fg="white",relief="flat",font=("Aptos",10,"bold"),padx=12,pady=7).pack(side="left",padx=4)
        tk.Button(filters,text="Edit Selected",command=self.edit_selected_report,bg="#F2C230",fg="#171719",relief="flat",font=("Aptos",10,"bold"),padx=12,pady=7).pack(side="left",padx=4)
        cols=("Date","Type","Party / Category","Bill No.","Amount","Paid")
        self.tree=ttk.Treeview(self.report_detail,columns=cols,show="headings",style="Report.Treeview")
        self.style.configure("Report.Treeview",background="#222228",fieldbackground="#222228",foreground="#FFFFFF",font=("Aptos",11,"bold"),rowheight=34)
        self.style.configure("Report.Treeview.Heading",background="#3A3A40",foreground="#FFFFFF",font=("Aptos",11,"bold"))
        for c in cols: self.tree.heading(c,text=c); self.tree.column(c,width=135,anchor="w")
        self.tree.pack(fill="both",expand=True,padx=14,pady=8)
        totals=tk.Frame(self.report_detail,bg="#09090B"); totals.pack(fill="x",side="bottom",padx=14,pady=10)
        self.report_total=tk.Label(totals,text="Total Sale/Purchase: ₹0.00",bg="#09090B",fg="#20A464",font=("Aptos",11,"bold")); self.report_total.pack(side="left",expand=True,padx=10,pady=12)
        self.report_balance=tk.Label(totals,text="Total Remaining Balance: ₹0.00",bg="#09090B",fg="#3678E5",font=("Aptos",11,"bold")); self.report_balance.pack(side="left",expand=True,padx=10,pady=12)
        self.report_expenses=tk.Label(totals,text="",bg="#09090B",fg="#E58A24",font=("Aptos",11,"bold"));
        self.refresh_report()

    def open_sales_analytics(self):
        self.report_home.pack_forget()
        self.report_detail.pack(fill="both",expand=True)
        for w in self.report_detail.winfo_children(): w.destroy()
        head=tk.Frame(self.report_detail,bg=BG); head.pack(fill="x",padx=16,pady=(12,8))
        tk.Button(head,text="← Back to Reports",command=self.back_reports,bg="#7656C9",fg="white",relief="flat",padx=12,pady=8).pack(side="left",padx=(0,14))
        tk.Label(head,text="SALES ANALYTICS",bg=BG,fg="#18AFC0",font=("Aptos",22,"bold")).pack(side="left")
        controls=tk.Frame(self.report_detail,bg=BG); controls.pack(fill="x",padx=18,pady=8)
        with db() as con:
            years=[r[0] for r in con.execute("SELECT DISTINCT substr(txn_date,1,4) FROM sales WHERE txn_date<>'' ORDER BY 1 DESC")]
        if not years: years=[str(date.today().year)]
        self.analytics_year=tk.StringVar(value=str(date.today().year) if str(date.today().year) in years else years[0])
        self.analytics_view=tk.StringVar(value="Monthly")
        self.analytics_month=tk.StringVar(value=_calendar.month_name[date.today().month])
        tk.Label(controls,text="Chart",bg=BG,fg="white").pack(side="left",padx=(0,5))
        view=ttk.Combobox(controls,textvariable=self.analytics_view,values=["Monthly","Yearly","Daily by Month"],state="readonly",width=15); view.pack(side="left",padx=5)
        tk.Label(controls,text="Year",bg=BG,fg="white").pack(side="left",padx=(14,5))
        year=ttk.Combobox(controls,textvariable=self.analytics_year,values=years,state="readonly",width=10); year.pack(side="left",padx=5)
        tk.Label(controls,text="Month",bg=BG,fg="white").pack(side="left",padx=(14,5))
        month=ttk.Combobox(controls,textvariable=self.analytics_month,values=list(_calendar.month_name)[1:],state="readonly",width=12); month.pack(side="left",padx=5)
        tk.Button(controls,text="Refresh",command=self.refresh_sales_analytics,bg="#18AFC0",fg="white",relief="flat",padx=12,pady=6).pack(side="left",padx=8)
        view.bind("<<ComboboxSelected>>",lambda _e:self.refresh_sales_analytics()); year.bind("<<ComboboxSelected>>",lambda _e:self.refresh_sales_analytics()); month.bind("<<ComboboxSelected>>",lambda _e:self.refresh_sales_analytics())
        self.analytics_summary=tk.Label(self.report_detail,text="",bg=BG,fg="#E8E8EA",font=("Aptos",12,"bold")); self.analytics_summary.pack(fill="x",padx=20,pady=5)
        charts=tk.Frame(self.report_detail,bg=BG); charts.pack(fill="both",expand=True,padx=16,pady=8)
        charts.grid_columnconfigure(0,weight=4); charts.grid_columnconfigure(1,weight=1); charts.grid_rowconfigure(0,weight=1)
        self.sales_chart=tk.Canvas(charts,bg="#17171C",highlightthickness=0,height=380); self.sales_chart.grid(row=0,column=0,sticky="nsew",padx=(0,8))
        self.customer_chart=tk.Canvas(charts,bg="#17171C",highlightthickness=0,height=300); self.customer_chart.grid(row=0,column=1,sticky="nsew",padx=(8,0))
        self.sales_chart.bind("<Configure>",lambda _e:self.refresh_sales_analytics()); self.customer_chart.bind("<Configure>",lambda _e:self.refresh_sales_analytics())
        self.refresh_sales_analytics()

    def refresh_sales_analytics(self):
        if not hasattr(self,"sales_chart") or not self.sales_chart.winfo_exists(): return
        year=self.analytics_year.get(); view=self.analytics_view.get(); month_num=list(_calendar.month_name).index(self.analytics_month.get())
        with db() as con:
            total=float(con.execute("SELECT COALESCE(SUM(amount),0) FROM sales WHERE substr(txn_date,1,4)=?",(year,)).fetchone()[0])
            customers=int(con.execute("SELECT COUNT(DISTINCT customer) FROM sales WHERE substr(txn_date,1,4)=?",(year,)).fetchone()[0])
            top=con.execute("SELECT customer,SUM(amount) total FROM sales WHERE substr(txn_date,1,4)=? GROUP BY customer ORDER BY total DESC LIMIT 8",(year,)).fetchall()
            if view=="Monthly":
                rows=con.execute("SELECT substr(txn_date,6,2) period,SUM(amount) total FROM sales WHERE substr(txn_date,1,4)=? GROUP BY period ORDER BY period",(year,)).fetchall()
                vals={int(r[0]):float(r[1]) for r in rows}; labels=[_calendar.month_abbr[m] for m in range(1,13)]; data=[vals.get(m,0) for m in range(1,13)]; chart_title=f"MONTHLY SALES — {year}"; best=None
            elif view=="Daily by Month":
                month_key=f"{year}-{month_num:02d}"
                rows=con.execute("SELECT substr(txn_date,9,2) day,SUM(amount) total FROM sales WHERE substr(txn_date,1,7)=? GROUP BY day ORDER BY day",(month_key,)).fetchall()
                ndays=_calendar.monthrange(int(year),month_num)[1]; vals={int(r[0]):float(r[1]) for r in rows}; labels=[str(d) for d in range(1,ndays+1)]; data=[vals.get(d,0) for d in range(1,ndays+1)]; chart_title=f"DAILY SALES — {_calendar.month_name[month_num]} {year}"
                best=max(rows,key=lambda r:float(r[1])) if rows else None
            else:
                rows=con.execute("SELECT substr(txn_date,1,4) period,SUM(amount) total FROM sales GROUP BY period ORDER BY period").fetchall(); labels=[str(r[0]) for r in rows]; data=[float(r[1]) for r in rows]; chart_title="YEARLY SALES"; best=None
        summary=f"Sales in {year}: {money(total)}     |     Customers: {customers}     |     Top customer: {top[0][0] if top else '—'}"
        if view=="Daily by Month": summary+=f"     |     Best day: {best[0]}/{month_num:02d}/{year} — {money(float(best[1]))}" if best else "     |     Best day: No sales"
        self.analytics_summary.config(text=summary)
        def bars(canvas,title,labels,values,color,highlight_index=None):
            canvas.delete("all"); w=max(canvas.winfo_width(),300); h=max(canvas.winfo_height(),240); canvas.create_text(14,16,text=title,anchor="nw",fill="white",font=("Aptos",12,"bold"))
            if not values or max(values or [0])<=0: canvas.create_text(w/2,h/2,text="No sales data for this period",fill="#BBBBBB"); return
            # Dedicated value band directly below the title. Values remain vertical
            # and are separated from the bars; the plotting area starts lower.
            left=52; right=w-18; topy=122; bottom=h-48; span=max(1,right-left); n=len(values); step=span/n; maxv=max(values)
            value_y=78
            for i,v in enumerate(values):
                bh=(bottom-topy)*v/maxv; x=left+i*step+step*.12; bw=max(3,step*.76); fill="#F2C230" if i==highlight_index else color
                canvas.create_rectangle(x,bottom-bh,x+bw,bottom,fill=fill,outline="")
                if n<=15 or view=="Daily by Month": canvas.create_text(x+bw/2,bottom+15,text=labels[i],fill="#D6D6D8",font=("Aptos",8))
                if v:
                    canvas.create_text(x+bw/2,value_y,text=f"{v:,.0f}",fill="#E8E8EA",font=("Aptos",8,"bold"),anchor="center",angle=90)
        hi=(max(range(len(data)),key=lambda i:data[i]) if view=="Daily by Month" and data and max(data)>0 else None)
        bars(self.sales_chart,chart_title,labels,data,"#20A464",hi)
        clabels=[r[0] for r in top]; cvals=[float(r[1]) for r in top]
        self.customer_chart.delete("all"); cw=max(self.customer_chart.winfo_width(),280); ch=max(self.customer_chart.winfo_height(),240)
        self.customer_chart.create_text(14,16,text="TOP CUSTOMERS BY SALES",anchor="nw",fill="white",font=("Aptos",12,"bold"))
        if not top: self.customer_chart.create_text(cw/2,ch/2,text="No customer sales yet",fill="#BBBBBB")
        else:
            maxv=max(cvals); start=54; rowh=max(24,(ch-70)/len(top)); labelw=min(112,cw*.34); barw=max(35,cw-labelw-72)
            for i,(name,val) in enumerate(zip(clabels,cvals)):
                y=start+i*rowh; self.customer_chart.create_text(10,y+rowh/2,text=name[:20],anchor="w",fill="#D6D6D8",font=("Aptos",9)); x=labelw
                self.customer_chart.create_rectangle(x,y+7,x+barw*val/maxv,y+rowh-9,fill="#3678E5",outline="")
                self.customer_chart.create_text(cw-8,y+rowh/2,text=f"₹{val:,.0f}",anchor="e",fill="white",font=("Aptos",8,"bold"))

    def back_reports(self):
        self.report_detail.pack_forget(); self.report_home.pack(fill="both",expand=True)


if __name__=="__main__":
    init_db()
    App().mainloop()
