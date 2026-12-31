# QPIND Billing Community

An independent, MIT-licensed desktop billing application from Quantum Partners India.
Built for small businesses that need local invoicing and operational bookkeeping.

## Features
- Invoices and estimates, sequential financial-year numbering, configurable tax calculation and PDF export.
- Customer and vendor records, products, services, stock movements and CSV import/export.
- Manual payment records, expenses, operational reports, and local database backups.
- A local-first Tk desktop interface with SQLite storage.

All features in this edition are available without purchasing a license or signing in.
It is a separate project from QPIND Billing Ultimate, with a different local data directory.
It does not contain Ultimate's license verification, private License Desk, account management or SMTP integration.
No commercial activation keys are required or included.

## Run from source
Requirements: Python 3.11+ with Tk support (included with the standard Windows Python installer).
From the extracted source directory:

```sh
python app.py
```

The application creates its database locally on first run. On Windows, the directory is
`%LOCALAPPDATA%\QPIND\BillingCommunity`. On Linux, it uses XDG_DATA_HOME or ~/.local/share.
The app does not need a network connection. PDF font support is limited to Latin characters.
This is operational billing software, not automated GST filing, certified accounting or payment processing software.
Use regular secure backups and protect the OS account. Local records are not encrypted by the application.

## Build a Windows executable
The public repository includes a GitHub Actions build workflow. It runs the tests and packages the source
with PyInstaller. The executable is currently **unsigned**; code-signing approval has not been granted.
For a local build on Windows:

```powershell
py -m pip install pyinstaller==6.14.2
py -m PyInstaller --noconfirm --clean --windowed --onedir --name QPIND-Billing-Community --icon QPIND-Billing.ico --add-data "QPIND-Billing.ico;." app.py
```

Distribute the complete generated directory, together with LICENSE and applicable third-party license notices.
The PyInstaller workflow does not use a private signing key. Do not publish any proprietary QPIND private tooling.
Third-party Python, Tcl/Tk, SQLite and PyInstaller components retain their own licenses; see THIRD-PARTY.md.

## Tests
```sh
python -m unittest discover -s tests -v
```

## Report an issue
Use the project's GitHub issue tracker for non-sensitive bugs. For security reports, use
biz.cs@mail.qpind.site privately. Do not include customer data, passwords, or internal records.

## License
MIT; see LICENSE. Quantum Partners India owns its brand and logo; this grant does not imply
endorsement of forks. The source may be independently copied, modified and redistributed under MIT.
