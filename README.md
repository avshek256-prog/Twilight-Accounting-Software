<div align="center">

# 🌙 Twilight Accounting Software

### Simple • Organized • Reliable

A Windows desktop accounting application for day-to-day small-business bookkeeping.

[![Version](https://img.shields.io/badge/version-1.1-2E8B57?style=for-the-badge)](../../releases)
[![Windows](https://img.shields.io/badge/platform-Windows%2010%20%7C%2011-0078D4?style=for-the-badge&logo=windows)](../../releases)
[![Python](https://img.shields.io/badge/built%20with-Python%20%7C%20Tkinter-3776AB?style=for-the-badge&logo=python)](https://www.python.org/)

**Created by Abhishek Mishra**

[⬇️ Download Latest Release](../../releases/latest) · [📦 All Releases](../../releases)

</div>

---

## 🆕 What's New in v1.1

- **Startup splash screen** — a branded splash screen is shown during application startup for a more polished launch experience.
- **Analytics charts** — visual charts have been introduced to make business activity and trends easier to review.
- **Complete UI refresh** — redesigned interface, updated workspace presentation, and refreshed navigation and visual styling.
- **Dark and light appearance** — use the available theme options.
- **Updated application icon and packaging** — improved Windows icon integration and refreshed release package.
- **Persistent local database location** — application data is stored in the user's local app-data area to keep records available across launches and avoid relying on a writable application folder.

> The splash screen is a startup presentation; it does not mean the accounting database is reset. Back up your records before upgrading.

## 🎯 Scope — Accounting Only

Twilight Accounting Software is focused strictly on **account handling and bookkeeping**.

- **No GST features**
- **No tax calculation or tax filing**
- **No receipt creation or receipt-generation module**
- Not intended to be a GST, taxation, invoicing, or receipt-generation solution

It is designed to help users organize and review accounting records, transactions, and reports. Please choose dedicated tax, GST, invoicing, or receipt software if those capabilities are required.

## ✨ Features

### Transactions
- Sales entry
- Purchase entry
- Expense tracking
- Capital investment and returns entry

### Business records
- Customer management
- Supplier management
- Supplier/item association where applicable

### Reports & analytics
- Sales, purchase, and expense reporting
- Date-wise and customer-oriented reporting
- Debit and credit information
- Cash-in-hand reporting for cash transactions
- Analytics charts for visual review

### Usability & data
- Dark/light theme options
- Database backup and restore
- SQLite local database
- Designed for accounting without a GST-entry workflow or inventory stock-maintenance module

## 🖼️ Screenshots

### Dashboard — Dark Theme
<p align="center">
  <img src="screenshots/twilight-dashboard-dark.webp" alt="Twilight Accounting Software dashboard in dark theme" width="100%">
</p>

### Dashboard — Light Theme
<p align="center">
  <img src="screenshots/twilight-dashboard-light.webp" alt="Twilight Accounting Software dashboard in light theme" width="100%">
</p>

## 📥 Download & Run

1. Visit **[GitHub Releases](../../releases)**.
2. Download the latest portable ZIP package.
3. Extract it to a folder on your Windows PC.
4. Launch the application executable.

Supported platforms: **Windows 10 and Windows 11**.

## 🔄 Upgrade Safely

1. Open your current version and create a database backup.
2. Download the new release ZIP.
3. Extract it into a **separate folder**.
4. Launch the new version and verify your records.
5. Keep your backup until you have confirmed everything is working.

Do not delete your previous application folder or database until the new version has been verified.

## 🗃️ Data Storage

The application stores its working database under the user's local application-data directory (`%LOCALAPPDATA%\TwilightAccounting`) on Windows. This helps preserve records between launches and keeps writable data separate from the application files.

If an older database is found beside the application and no app-data database exists, the program attempts a one-time copy to the new location. Keep independent backups regardless.

## 🛡️ Important

- Back up your database regularly and before every upgrade.
- Keep backups in a separate drive or safe location.
- Do not publish your database file; it may contain confidential business/customer information.
- Download release packages from this repository only.

## 📜 License

Please see the [`LICENSE`](../../blob/main/LICENSE) file for the license and usage terms.

## 🙌 Credits

Designed and developed by **Abhishek Mishra**.

<div align="center">

**Twilight Accounting Software — Simplifying Business Accounting**

</div>
