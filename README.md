# Sales-Data-Analysis-System
A sales data analysis and reporting system for OEM and distribution-based businesses.

Option A connects the existing Streamlit dashboard to the read-only MySQL analysis module:

`Refresh from MySQL → SE.get_analysis(config) → validated CSV snapshot → dashboard charts`

Opening the dashboard, switching views/currency/Top N, and **Reload exported CSVs** read local files only. MySQL is queried only when **Refresh from MySQL** is clicked. No database setup scripts or business writes are run by the application.

## Files

- `UI.py`: dashboard, connection fields, refresh button and existing four analysis views.
- `SE.py`: read-only MySQL queries, existing analysis functions, validated snapshot export, optional Excel CLI input.
- `report_io.py`: shared contract for the 14 CSVs used by the UI and process-local snapshot lock.
- `exports/`: private generated CSVs and `manifest.json` (excluded from Git).
- `requirements.txt`: complete application dependencies; `requirements-ui.txt` remains a compatibility alias.
- `tests/test_option_a.py`: offline UI and export failure regression tests.

## Install and run

Use Python 3.10 or newer and a virtual environment. On macOS/Linux:

```sh
git clone https://github.com/jackchenleqi/Sales-Data-Analysis-System.git
cd Sales-Data-Analysis-System
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m streamlit run UI.py --server.address localhost
```

On Windows, use `py -m venv .venv`, then `.venv\Scripts\activate`; the remaining commands are identical. Launch from this folder. Exports are resolved alongside `UI.py`, independent of the terminal working directory. Keep the dashboard local: it displays the available sales data and has no application-level user authentication.

### Offline mode

Keep an authorized complete `exports/` folder alongside `UI.py`. No database password is needed to view it. Click **Reload exported CSVs** after replacing the snapshot. Preserve the filenames and columns from SE.py, including the database's original spelling `Currancy`. A new source-only checkout has no private CSVs: either supply an authorized snapshot or perform a MySQL refresh. Missing snapshots still allow access to the connection controls.

### Refresh from MySQL

Use an existing MySQL database with the SalesDataPool schema and a reader account with SELECT access. Expand **MySQL connection**, check host, port, database and user, enter the password in the masked field, and click **Refresh from MySQL**. On a local macOS socket installation, enter `/tmp/mysql.sock` if TCP is unavailable. Leave socket blank for TCP.

Defaults: `localhost`, port `3306`, database `SalesDataPool`, user `sales_reader`. Optional environment settings are `SALES_DB_HOST`, `SALES_DB_PORT`, `SALES_DB_NAME`, `SALES_DB_USER`, `SALES_DB_SOCKET`, and `SALES_DB_PASSWORD`. An entered password overrides the environment password. The password field is retained in Streamlit session memory; clear it or close the session after use. Passwords are never written to exports or configuration files by this app. `.env` files are not automatically loaded.

Prefer the masked UI field; do not paste a password into source, shell command arguments, screenshots or Git. Nonsecret environment configuration example:

```sh
export SALES_DB_HOST=localhost
export SALES_DB_NAME=SalesDataPool
export SALES_DB_USER=sales_reader
python -m streamlit run UI.py --server.address localhost
```

For terminal-only analysis/export, `python SE.py --export-dir exports` prompts privately for the password. Optional Excel use requires an explicitly supplied workbook: `python SE.py --source excel /path/to/workbook.xlsx --export-dir exports`.

Each refresh reads a consistent, read-only database transaction, closes it, writes CSVs to a temporary folder, checks the UI schema, and promotes the complete folder. Ordinary query, validation, write and promotion errors preserve or restore the old snapshot. Failed refreshes show a generic message to avoid exposing private record or credential details. Check the connection fields, reader grants, schema, installed dependencies and folder permissions when that happens.

Run one app process per exports folder. The lock coordinates sessions in that process, not independent CLI/app processes. Promotion uses two directory renames; a process crash/power loss between them is not fully atomic. If interrupted, inspect ignored `.snapshot-*` or `.snapshot-recovery-*` folders for the previous exports before restarting. Preserve an independent backup of valuable snapshots.

## Database setup files for repository review

The following SQL files exist in the original local project and are not included in this repository:

1. `SalesDataPool_MySQL_revised.sql`: full database/schema, records and roles. It contains **DROP DATABASE** and data inserts. Never run it against an existing working database. Review and sanitize the data before considering it for GitHub; use only an isolated disposable database for fresh setup.
2. `updated_patch/SalesDataPool_patch(2)_updated.sql`: incremental account/role setup for an already patched database. Read its accompanying `README_执行说明.md` first. It is not a standalone fresh database installer. New account passwords are generated by MySQL and must be stored privately.
3. `Archive/SalesDataPool_patch.sql`: historical foreign-key/role changes; do not blindly reapply to an updated database.
4. `Archive/account_setup.sql` and `Archive/updated_patch/SalesDataPool_complete_REFERENCE_ONLY.sql`: historical/reference material, not the default install path. The latter is commented reference text.

For a public repository, prepare a reviewed schema plus explicitly synthetic seed data in `database/`, document the exact fresh-install order, and test it on an isolated database. That sanitized installation package is not included here. Existing database users do not need to rerun any SQL to use this UI change. The account patch documents MySQL 8.0.18+ (not MariaDB).

## Verification

Run with an authorized local exports snapshot:

```sh
python -m unittest discover -s tests -v
```

The tests copy that snapshot into temporary folders, exercise all four views, currency filters, offline reload, a mocked successful refresh, refresh with missing initial exports, database failure, malformed schema, export write failure and promotion rollback. They do not connect to or modify MySQL. Without a local snapshot those integration tests are skipped.

Verified on 6 December 2026 using Python 3.14.0 and the development virtual environment: pandas 3.1.1, Streamlit 1.67.0, Altair 6.3.0, mysql-connector-python 26.10.0 and openpyxl 3.1.5. Original offline UI and updated offline UI passed all four views; actual analysis of empty tables produced UI-compatible exports. The original snapshot remained byte-for-byte unchanged. Live MySQL refresh was not tested because no private database password was available in the environment. A fresh environment installation and fresh SQL database setup were not tested.

## GitHub preparation

The application source files, requirements, README and tests can be reviewed for inclusion. `.gitignore` excludes snapshots, spreadsheets, SQL files, secrets, virtual environments and temporary backups. SQL is intentionally excluded until explicitly reviewed. Do not force-add private exports or SQL dumps. Ignore rules do not protect already tracked files: inspect `git status` and the staged diff before committing.
