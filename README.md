# Group 62 — Sales Data Analysis System

A Group 62 software engineering project: a sales data analysis and reporting system for OEM and distribution-based businesses.
The included database records and CSV reports are **fictional course sample data**, not actual business transactions. Company names appearing in examples do not imply real transactions.

## Quick start: view charts without MySQL

Python 3.10+ is required. Clone or download this repository, then run from its root:

```sh
git clone https://github.com/jackchenleqi/Group62-Sales-Data-Analysis-System.git
cd Group62-Sales-Data-Analysis-System
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m streamlit run UI.py --server.address localhost
```

Windows: use `py -m venv .venv` and `.venv\Scripts\activate` instead of the first two Python environment commands. Open the local URL printed by Streamlit (usually http://localhost:8501).

The included `exports/` snapshot displays all four analysis categories immediately. No MySQL installation or password is needed for this mode. Switch analysis categories, currency and Top N, or click **Reload exported CSVs**. These actions never query MySQL.

## Optional: install MySQL and test live refresh

Use MySQL 8.0.18+ (not MariaDB), running locally. Use a **fresh instance without an existing SalesDataPool database or salespool roles**. These scripts are for initial installation, not upgrading a working database. The schema script does not drop the database: it deliberately fails if it already exists. Stop on errors; do not use `--force`. DDL can leave a partial installation after a failure.

From a terminal in the repository root, run these in order as a database administrator:

```sh
mysql -u root -p < database/01_schema_and_sample_data.sql
mysql -u root -p --table < database/02_reader_account.sql
```

On Windows or in MySQL Workbench, open and execute the same scripts in order with stop-on-error enabled. The first script creates 16 tables, fictional sample records and locked admin/reader roles. The second creates the local `sales_reader` login and activates its SELECT-only role. MySQL displays a newly generated password: save it privately. No shared login password is included in this repository. If the reader login already exists, stop and ask the database administrator to verify its grants instead of rerunning account creation.

Optional login check:

```sh
mysql -u sales_reader -p SalesDataPool
```

Then run `SELECT CURRENT_ROLE();` and `SELECT COUNT(*) FROM sales_order;` and exit the MySQL client.

Start the dashboard using the quick-start command. Expand **MySQL connection** and enter:

- Host: `localhost`; port: `3306`
- Database: `SalesDataPool`; user: `sales_reader`
- Password: the password generated on your own machine
- Unix socket: leave blank for TCP; use your server socket path (often `/tmp/mysql.sock` on macOS) if needed

Click **Refresh from MySQL**. A successful refresh regenerates the CSVs, shows a success message and updates the export timestamp. Totals can remain unchanged when the database still contains the original sample records. The professor does not need access to the author's computer or database.

## Architecture and files

`Refresh button → SE.get_analysis(config) → CSV export and validation → dashboard charts`

- `UI.py`: Streamlit dashboard, four analysis views, filters and masked password entry.
- `SE.py`: read-only consistent MySQL transaction, analysis and snapshot export.
- `report_io.py`: shared schema validation for the 14 reports used by the UI.
- `exports/`: approved fictional CSV snapshot and timestamp/source manifest; additional reports are also included.
- `database/01_schema_and_sample_data.sql`: initial schema, fictional seed records and roles.
- `database/02_reader_account.sql`: local read-only login with a randomly generated password.
- `requirements.txt`: full dependencies; `requirements-ui.txt` is a compatibility alias.
- `tests/test_option_a.py`: offline UI, schema and refresh failure regression checks.

The existing database column spelling `Currancy` is intentional. Sales represent order value, not cash receipts. Historical incremental SQL patches are not needed for this fresh installation and are not included.

## Configuration and snapshot protection

Optional environment settings: `SALES_DB_HOST`, `SALES_DB_PORT`, `SALES_DB_NAME`, `SALES_DB_USER`, `SALES_DB_SOCKET`, `SALES_DB_PASSWORD`. Entered UI values override defaults; an entered password overrides the environment password. `.env` files are not automatically loaded. Passwords remain in session memory and are not exported. Clear the password field or close the session after use. Run locally; the dashboard has no application-level user authentication.

Refreshes stage and validate a complete snapshot before replacing exports. Ordinary query, schema, write and promotion failures retain or restore the old snapshot. Use one app process per exports folder. Promotion uses two directory renames and is not fully crash-atomic; ignored `.snapshot-*` or `.snapshot-recovery-*` directories may contain recovery data after interruption. Keep independent backups of valuable snapshots.

Command-line export is also available: `python SE.py --export-dir exports` privately prompts for the reader password. Excel input is optional and explicit: `python SE.py --source excel /path/to/workbook.xlsx --export-dir exports`.

## Tests and verification limits

```sh
python -m unittest discover -s tests -v
```

Tests copy the included snapshot to temporary folders and check all four views, currency filters, offline reload, simulated refresh success, missing initial exports, database errors, malformed CSVs, write failure and promotion rollback. A separate check validates the actual analysis output for empty tables. Tests never contact MySQL.

Verified with Python 3.14.0, pandas 3.1.1, Streamlit 1.67.0, Altair 6.3.0, mysql-connector-python 26.10.0 and openpyxl 3.1.5. Live MySQL connection and a fresh SQL installation have not been verified by the implementation agent; perform the optional installation checks above on your own instance. A clean dependency installation on other operating systems has not been tested.

Only approved fictional fixtures are intended for version control. `.gitignore` excludes credentials, environments, backups and other SQL/CSV files, with exceptions for the supplied fixtures. Refreshing from a different database changes tracked exports: review those changes before committing, and never publish real business records or passwords.
