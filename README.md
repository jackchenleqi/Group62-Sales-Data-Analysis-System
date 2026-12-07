# Group 62 — Sales Data Analysis System

A Group 62 software engineering project: a sales data analysis and reporting system for OEM and distribution-based businesses.
The included database records and CSV reports are **fictional course sample data**, not actual business transactions. Company names appearing in examples do not imply real transactions.

## Start here: choose a mode and your operating system

| What you want to do | Where to start |
| --- | --- |
| **Offline mode:** view the included CSV reports without connecting to MySQL | Follow [Part 1: offline reports](#part-1-offline-mode--view-the-included-csv-reports). No database installation or password is needed. |
| **MySQL mode:** fetch current database data and regenerate the CSV reports | Complete the app setup in Part 1, then follow [Part 2: MySQL setup and live refresh](#part-2-mysql-mode--optional-database-setup-and-live-refresh). A running database and your own database login are required. |

**First time running the app?** Start with [Step 1: download the project](#1-download-and-extract-the-project), then follow only the instructions for your operating system:

- **Windows:** [Step 2A — Command Prompt (CMD)](#2a-windows--command-prompt-cmd).
- **Mac:** skip Windows Step 2A and go to [Step 2B — macOS Terminal](#2b-macos--terminal).

Both paths continue at [Step 3: open the reports](#3-open-and-check-the-reports). Already installed it? Go straight to [Step 4: run it again](#4-run-it-again-later).

## Part 1: Offline mode — view the included CSV reports

The repository includes the sample CSV reports. You do **not** need MySQL, a database password, GitHub Desktop or Git to view them. You need Python 3.10+ and an internet connection for the first dependency installation. After setup, the included reports can be viewed offline.

### 1. Download and extract the project

Choose **one** download method:

- **Browser (simplest):** open [this repository](https://github.com/jackchenleqi/Group62-Sales-Data-Analysis-System), click **Code → Download ZIP**, then extract the ZIP completely. Do not run the app inside the ZIP. The extracted folder is usually named `Group62-Sales-Data-Analysis-System-main`.
- **GitHub Desktop:** clone the repository, then choose **Repository → Show in Explorer** (Windows) or **Show in Finder** (macOS) to locate it. If you already downloaded it this way, do not download it again.
- **Git users:** run `git clone https://github.com/jackchenleqi/Group62-Sales-Data-Analysis-System.git`. The cloned folder is normally named `Group62-Sales-Data-Analysis-System` (without `-main`).

Open the project folder and check that it directly contains `UI.py`, `SE.py`, `requirements.txt` and the `exports` folder. This is the folder you must use below; it is sometimes one level inside the extracted download folder.

### 2A. Windows — Command Prompt (CMD)

These instructions use **Command Prompt**, not PowerShell and not the Python `>>>` window. Enter commands one line at a time and press Enter after each line. Wait for each command to finish before continuing.

**Open CMD in the project folder:** in File Explorer, open the folder containing `UI.py`, click its address bar, type `cmd`, and press Enter. Command Prompt opens at that folder automatically.

Alternatively, open Command Prompt from the Start menu and use the following command, replacing the example path with your actual project folder. Keep the quotation marks; `/d` also switches drives:

```bat
cd /d "C:\Users\YourName\Downloads\Group62-Sales-Data-Analysis-System-main"
```

Confirm that you are in the right folder:

```bat
dir UI.py requirements.txt
```

**Check Python:**

```bat
py --version
```

It must report Python 3.10 or newer. If `py` is not recognized, try `python --version`; if that works, use `python` instead of `py` in the next command. If neither works, install Python from [python.org](https://www.python.org/downloads/), enable the PATH option if offered, then reopen CMD in the project folder. Do not enter the remaining commands until Python is available.

**First-time installation (once per downloaded project folder):**

```bat
py -m venv .venv
.venv\Scripts\activate.bat
python -m pip install -r requirements.txt
```

The prompt should show `(.venv)` after activation. Installing packages may take several minutes. If a command reports an error, resolve it before continuing.

**Start the dashboard:**

```bat
python -m streamlit run UI.py --server.address localhost
```

### 2B. macOS — Terminal

Open Terminal. Type `cd ` (including the space), drag the project folder from Finder into Terminal, then press Return. Alternatively, use this command if you extracted the ZIP into Downloads:

```sh
cd "$HOME/Downloads/Group62-Sales-Data-Analysis-System-main"
```

If you used GitHub Desktop or Git, use its actual local folder instead; the folder name may not include `-main`. Check that you are in the correct folder and have Python 3.10+:

```sh
ls UI.py requirements.txt
python3 --version
```

**First-time installation (once per downloaded project folder):**

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

**Start the dashboard:**

```sh
python -m streamlit run UI.py --server.address localhost
```

### 3. Open and check the reports

Your browser may open automatically. Otherwise, open the **Local URL** printed in CMD/Terminal, usually [http://localhost:8501](http://localhost:8501). Leave CMD/Terminal running while using the dashboard. This is a local application; GitHub itself does not run the dashboard.

Check the four analysis categories and try the currency/Top N controls. **Reload exported CSVs** rereads the included local reports and does not require a database connection. **Refresh from MySQL** is a separate, optional feature that requires the database setup below.

To stop the dashboard, return to CMD/Terminal and press **Ctrl+C**.

### 4. Run it again later

You do not need to download the project, recreate `.venv`, or reinstall packages every time. Open CMD/Terminal in the same project folder, activate its environment, and start the app:

**Windows CMD:**

```bat
.venv\Scripts\activate.bat
python -m streamlit run UI.py --server.address localhost
```

**macOS Terminal:**

```sh
source .venv/bin/activate
python -m streamlit run UI.py --server.address localhost
```

If you download a new copy into a different folder, repeat the first-time installation there. If `UI.py` or `requirements.txt` cannot be found, check your current folder. If `streamlit` is missing, activate the environment and rerun the dependency installation command.

## Part 2: MySQL mode — optional database setup and live refresh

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
