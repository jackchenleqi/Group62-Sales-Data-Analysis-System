"""Read SalesDataPool from MySQL and return analysis DataFrames for the UI.

Run: python3 SE.py (prompts privately for the sales_reader password).
Excel is available only when explicitly selected with --source excel.
See README.md for setup and UI integration.
"""

from pathlib import Path
import argparse
import sys
import os
import getpass
import json
import re
import shutil
import tempfile
from report_io import load_reports, SNAPSHOT_LOCK
from datetime import datetime, timezone

try:
    import pandas as pd
except ImportError:
    sys.exit(
        "Install the required packages first:\npython3 -m pip install -r requirements.txt")


DEFAULT_FILE = Path(__file__).resolve().parent / \
    "Tables-Data Structure-SalesDataPool-20261016.xlsx"


# Fixed identifiers from the supplied schema; no user input is interpolated into SQL.
MYSQL_COLUMNS = {
    "Order": ("sales_order", {"order_id": "Order ID", "order_date": "Order Date", "order_totalamt": "Total Amount", "order_userid": "Employee ID", "order_sctmid": "Customer ID", "order_currancy": "Currancy"}),
    "Customer": ("customer", {"cstm_id": "Customer ID", "cstm_country": "Country", "cstm_industry": "Industry", "cstm_type": "Customer Type"}),
    "User": ("app_user", {"user_id": "Employee ID", "user_name": "Employee Name", "user_soid": "Sales Office No."}),
    "Sales Office": ("sales_office", {"so_id": "Sales office ID", "so_name": "Sales Office Name", "so_brcid": "Branch ID"}),
    "Branch": ("branch", {"branch_id": "Branch No.", "branch_name": "Branch Name"}),
    "Opportunity": ("opportunity", {"opp_id": "Opportunity ID", "opp_cstmid": "Customer ID", "opp_currancy": "Currancy", "opp_estrevenue": "Estimate Revenue", "opp_estwinrate": "Estimate Win Rate"}),
    "Quotation": ("quotation", {"quo_id": "Quotation ID", "quo_currancy": "Currancy", "quo_totalamt": "Total Amount"}),
    "Quotation Line": ("quotation_line", {"quoline_id": "Quotation Line ID", "quoline_quoid": "Quotation ID"}),
    "Order Line": ("order_line", {"orderline_id": "Order Line ID", "orderline_odid": "Order ID", "orderline_qtlineid": "Quotation Line ID"}),
    "DN Line": ("delivery_line", {"dnline_id": "DN Line ID", "dnline_odlineid": "Order Line ID", "dnline_status": "Delivery Status"}),
}


def database_config():
    """No connection or password prompt on import; secrets are never logged."""
    config = {
        "host": os.environ.get("SALES_DB_HOST", "localhost"),
        "port": int(os.environ.get("SALES_DB_PORT", "3306")),
        "database": os.environ.get("SALES_DB_NAME", "SalesDataPool"),
        "user": os.environ.get("SALES_DB_USER", "sales_reader"),
    }
    socket = os.environ.get("SALES_DB_SOCKET")
    if socket is None and config["host"] == "localhost" and sys.platform == "darwin":
        socket = "/tmp/mysql.sock"
    if socket:
        config["unix_socket"] = socket
    if "SALES_DB_PASSWORD" in os.environ:
        config["password"] = os.environ["SALES_DB_PASSWORD"]
    return config


def load_mysql_data(config=None):
    """Read ten analysis tables from one read-only, repeatable-read snapshot.

    Each call opens/closes its own connection and reads current committed data.
    UI callers supply a password in config or SALES_DB_PASSWORD; no interactive prompt.
    No SQL patch, data write, or silent Excel fallback is performed.
    """
    import mysql.connector
    options = database_config()
    if config is not None:
        options.update(config)
        if "host" in config and "unix_socket" not in config:
            options.pop("unix_socket", None)
    if not options.get("password"):
        raise ValueError("Supply the Reader password in config or SALES_DB_PASSWORD.")
    options.update(charset="utf8mb4", collation="utf8mb4_unicode_ci",
                   connection_timeout=10, autocommit=False)
    connection = None
    cursor = None
    try:
        connection = mysql.connector.connect(**options)
        connection.start_transaction(consistent_snapshot=True,
                                     isolation_level="REPEATABLE READ", readonly=True)
        cursor = connection.cursor()
        tables = {}
        for name, (table, columns) in MYSQL_COLUMNS.items():
            fields = ", ".join(f"`{column}` AS `{alias}`" for column, alias in columns.items())
            cursor.execute(f"SELECT {fields} FROM `{table}`")
            tables[name] = pd.DataFrame(cursor.fetchall(), columns=list(columns.values()))
        statuses = tables["DN Line"]["Delivery Status"]
        if not statuses.isin(["Delivered", "Undelivered"]).all():
            raise ValueError("Unexpected delivery status in MySQL.")
        tables["DN Line"]["Delivery Status"] = statuses.map({"Delivered": True, "Undelivered": False})
        return validate_tables(tables)
    except mysql.connector.Error as error:
        # Avoid dumping connection options (which contain the password).
        raise RuntimeError(f"MySQL error {error.errno}: check connection, Reader password, database and grants. No Excel fallback was used.") from None
    finally:
        try:
            if cursor is not None:
                cursor.close()
        finally:
            if connection is not None:
                try:
                    connection.rollback()
                finally:
                    connection.close()


def load_data(path=None, *, config=None):
    """Default: MySQL. An explicit workbook path retains the legacy Excel API."""
    if path is None:
        return load_mysql_data(config)
    tables = pd.read_excel(path, sheet_name=list(MYSQL_COLUMNS))
    return validate_tables(tables)


def get_analysis(config=None):
    """UI entry point: returns {report title: DataFrame} from a fresh DB snapshot."""
    return analyze(load_mysql_data(config))


def validate_tables(tables):
    """Shared validation for MySQL and explicitly selected Excel input."""
    required = {
        "Order": ["Order ID", "Order Date", "Total Amount", "Employee ID", "Customer ID", "Currancy"],
        "Customer": ["Customer ID", "Country", "Industry", "Customer Type"],
        "User": ["Employee ID", "Employee Name", "Sales Office No."],
        "Sales Office": ["Sales office ID", "Sales Office Name", "Branch ID"],
        "Branch": ["Branch No.", "Branch Name"],
        "Opportunity": ["Opportunity ID", "Customer ID", "Currancy", "Estimate Revenue", "Estimate Win Rate"],
        "Quotation": ["Quotation ID", "Currancy", "Total Amount"],
        "Quotation Line": ["Quotation Line ID", "Quotation ID"],
        "Order Line": ["Order Line ID", "Order ID", "Quotation Line ID"],
        "DN Line": ["DN Line ID", "Order Line ID", "Delivery Status"],
    }
    for name, columns in required.items():
        table = tables[name]
        table.columns = table.columns.str.strip()
        missing = set(columns) - set(table.columns)
        if missing:
            raise ValueError(f"{name}: missing columns: {sorted(missing)}")
        key = columns[0]
        if table[key].isna().any() or table[key].duplicated().any():
            raise ValueError(f"{name}: {key} must be present and unique.")

    orders = tables["Order"].copy()
    orders["Total Amount"] = pd.to_numeric(
        orders["Total Amount"], errors="raise")
    orders["Order Date"] = pd.to_datetime(orders["Order Date"], errors="raise")
    if orders[["Total Amount", "Order Date", "Currancy", "Employee ID", "Customer ID"]].isna().any().any():
        raise ValueError(
            "Orders contain missing amounts, dates, currencies, or linking IDs.")
    if not orders["Total Amount"].map(lambda x: float("-inf") < x < float("inf")).all():
        raise ValueError("Orders contain non-finite amounts.")
    tables["Order"] = orders
    for name, columns in {"Opportunity": ["Estimate Revenue", "Estimate Win Rate"],
                          "Quotation": ["Total Amount"]}.items():
        for column in columns:
            values = pd.to_numeric(tables[name][column], errors="raise")
            if values.isna().any() or not values.map(lambda x: float('-inf') < x < float('inf')).all():
                raise ValueError(f"{name}: {column} must contain finite numbers.")
            tables[name][column] = values
        if tables[name]["Currancy"].isna().any():
            raise ValueError(f"{name}: missing currency.")
    if not tables["Opportunity"]["Estimate Win Rate"].between(0, 100).all():
        raise ValueError("Opportunity win rates must be percentages from 0 to 100.")
    return tables


def join_lookup(left, right, left_key, right_key):
    """Require one lookup match per record to avoid inflated sales totals."""
    result = left.merge(right, left_on=left_key, right_on=right_key,
                        how="left", validate="many_to_one", indicator=True)
    if result["_merge"].ne("both").any():
        raise ValueError(
            f"Unmatched IDs when joining {left_key} to {right_key}.")
    return result.drop(columns="_merge")


def sales_summary(orders, dimensions=None):
    """Keep currencies separate; return a table the UI team can reuse."""
    keys = ["Currancy"] + (dimensions or [])
    return orders.groupby(keys, dropna=False).agg(
        order_count=("Order ID", "nunique"),
        total_sales=("Total Amount", "sum"),
        average_order_value=("Total Amount", "mean"),
    ).reset_index().round(2)


def employees_without_orders(orders, users):
    """No recorded orders in the supplied dataset; not a judgment of performance."""
    return users.loc[~users["Employee ID"].isin(orders["Employee ID"]),
                     ["Employee ID", "Employee Name", "Sales Office No."]].reset_index(drop=True)


def employee_performance(orders, users):
    """Include every employee for each observed currency; undefined averages stay N/A."""
    currencies = orders[["Currancy"]].drop_duplicates()
    grid = users[["Employee ID", "Employee Name"]].merge(currencies, how="cross")
    summary = sales_summary(orders, ["Employee ID"])
    result = grid.merge(summary, on=["Employee ID", "Currancy"], how="left", validate="one_to_one")
    result["order_count"] = result["order_count"].fillna(0).astype(int)
    result["total_sales"] = result["total_sales"].fillna(0)
    return result


def opportunity_summary(opportunities, dimensions=None):
    """Expected value = estimated revenue * probability / 100, not actual revenue."""
    data = opportunities.assign(weighted_revenue=
        opportunities["Estimate Revenue"] * opportunities["Estimate Win Rate"] / 100)
    return data.groupby(["Currancy"] + (dimensions or []), dropna=False).agg(
        opportunity_count=("Opportunity ID", "nunique"),
        estimated_revenue=("Estimate Revenue", "sum"),
        weighted_revenue=("weighted_revenue", "sum"),
    ).reset_index().round(2)


def quotation_conversion(tables):
    """Whole-dataset distinct-quotation conversion, plus a separate value ratio.

    A quotation converts if any order line references one of its lines.
    Multiple orders from one quotation count once. This is not a time-cohort win rate.
    """
    links = join_lookup(tables["Order Line"].dropna(subset=["Quotation Line ID"]),
                        tables["Quotation Line"][["Quotation Line ID", "Quotation ID"]],
                        "Quotation Line ID", "Quotation Line ID")
    join_lookup(links[["Quotation ID"]], tables["Quotation"][["Quotation ID"]],
                "Quotation ID", "Quotation ID")
    join_lookup(links[["Order ID"]], tables["Order"][["Order ID"]], "Order ID", "Order ID")
    quotes = tables["Quotation"].assign(converted=
        tables["Quotation"]["Quotation ID"].isin(links["Quotation ID"]))
    result = quotes.groupby("Currancy").agg(
        quotation_count=("Quotation ID", "nunique"),
        quotation_value=("Total Amount", "sum"),
        converted_quotations=("converted", "sum"),
    ).reset_index()
    result["conversion_percent"] = result["converted_quotations"] / result["quotation_count"] * 100
    amounts = tables["Order"].groupby("Currancy")["Total Amount"].sum()
    result = result.merge(amounts.rename("order_value"), on="Currancy", how="outer")
    result["order_value"] = result["order_value"].fillna(0)
    result["order_to_quote_value_percent"] = (
        result["order_value"] / result["quotation_value"].replace(0, float("nan")) * 100)
    return result.round(2)


def customer_distribution(customers, orders, dimension):
    """Count registered customers separately from customers with recorded orders."""
    data = customers.assign(has_order=customers["Customer ID"].isin(orders["Customer ID"]))
    return data.groupby(dimension, dropna=False).agg(
        customer_count=("Customer ID", "nunique"),
        customers_with_orders=("has_order", "sum"),
    ).reset_index()


def delivery_status_summary(order_lines, delivery_lines):
    """Count lines with a delivered status, not quantities shipped or full fulfillment."""
    if delivery_lines["Delivery Status"].isna().any() or not delivery_lines["Delivery Status"].isin([0, 1, False, True]).all():
        raise ValueError("Delivery Status must be 0/1 or False/True.")
    unlinked = int(delivery_lines["Order Line ID"].isna().sum())
    delivery_lines = delivery_lines.dropna(subset=["Order Line ID"])
    join_lookup(delivery_lines[["Order Line ID"]], order_lines[["Order Line ID"]],
                "Order Line ID", "Order Line ID")
    delivered = set(delivery_lines.loc[delivery_lines["Delivery Status"].eq(1), "Order Line ID"])
    recorded = set(delivery_lines["Order Line ID"])
    total = len(order_lines)
    return pd.DataFrame([{
        "ordered_lines": total,
        "delivery_records_without_order_line": unlinked,
        "lines_with_delivered_status": len(delivered),
        "recorded_lines_without_delivered_status": len(recorded - delivered),
        "lines_without_delivery_record": total - len(recorded),
        "delivered_status_percent": round(len(delivered) / total * 100, 2) if total else float("nan"),
    }])


def analyze(tables):
    orders = tables["Order"]
    customer_sales = join_lookup(
        orders, tables["Customer"][["Customer ID", "Country", "Industry"]],
        "Customer ID", "Customer ID")
    # Use the order's employee ID rather than the customer's account owner.
    staff_sales = join_lookup(
        orders.drop(columns="Employee Name", errors="ignore"),
        tables["User"][["Employee ID", "Employee Name", "Sales Office No."]],
        "Employee ID", "Employee ID")
    staff_sales = join_lookup(staff_sales, tables["Sales Office"],
                              "Sales Office No.", "Sales office ID")
    staff_sales = join_lookup(
        staff_sales, tables["Branch"], "Branch ID", "Branch No.")
    monthly = orders.assign(Month=orders["Order Date"].dt.strftime("%Y-%m"))
    return {
        "Overall sales": sales_summary(orders),
        "Monthly sales": sales_summary(monthly, ["Month"]),
        "Sales by country": sales_summary(customer_sales, ["Country"]),
        "Sales by industry": sales_summary(customer_sales, ["Industry"]),
        "Sales by employee (including zero orders)": employee_performance(orders, tables["User"]),
        "Employees with no recorded orders": employees_without_orders(orders, tables["User"]),
        "Sales by office": sales_summary(staff_sales, ["Sales office ID", "Sales Office Name"]),
        "Sales by branch": sales_summary(staff_sales, ["Branch ID", "Branch Name"]),
        "Opportunity values": opportunity_summary(tables["Opportunity"]),
        "Opportunity values by customer country": opportunity_summary(join_lookup(
            tables["Opportunity"], tables["Customer"][["Customer ID", "Country"]],
            "Customer ID", "Customer ID"), ["Country"]),
        "Quotation conversion and value ratio (different measures)": quotation_conversion(tables),
        "Customers by industry and type": tables["Customer"].groupby(
            ["Industry", "Customer Type"], dropna=False).agg(
            customer_count=("Customer ID", "nunique")).reset_index(),
        "Customers by industry": customer_distribution(tables["Customer"], orders, "Industry"),
        "Customers by business type": customer_distribution(tables["Customer"], orders, "Customer Type"),
        "Customers by country": customer_distribution(tables["Customer"], orders, "Country"),
        "Delivery status coverage (not quantity fulfillment)": delivery_status_summary(
            tables["Order Line"], tables["DN Line"]),
    }


def _write_exports(results, output_dir, source):
    """Export current aggregate results only; never write credentials."""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    reports = {}
    for title, frame in results.items():
        name = re.sub(r"[^a-z0-9]+", "_", title.lower()).strip("_") + ".csv"
        frame.to_csv(output_dir / name, index=False, encoding="utf-8-sig")
        reports[title] = name
    (output_dir / "manifest.json").write_text(json.dumps({
        "source": source, "exported_at_utc": datetime.now(timezone.utc).isoformat(),
        "sales_definition": "Order value, not recognized revenue or cash received",
        "reports": reports,
    }, ensure_ascii=False, indent=2), encoding="utf-8")


def export_results(results, output_dir, source):
    """Validate a complete staged snapshot before promotion; roll back failed moves.

    The lock protects readers/writers within this app process. Use one app process
    per exports folder; directory promotion is not crash-atomic across two renames.
    """
    output_dir = Path(output_dir).resolve()
    output_dir.parent.mkdir(parents=True, exist_ok=True)
    with SNAPSHOT_LOCK, tempfile.TemporaryDirectory(
        prefix=".snapshot-", dir=output_dir.parent
    ) as temporary:
        staged = Path(temporary) / "new"
        previous = Path(temporary) / "previous"
        _write_exports(results, staged, source)
        load_reports(staged)
        had_previous = output_dir.exists()
        if had_previous:
            output_dir.rename(previous)
        try:
            staged.rename(output_dir)
        except BaseException:
            if had_previous:
                try:
                    previous.rename(output_dir)
                except OSError:
                    # Preserve the old snapshot outside temporary cleanup for recovery.
                    recovery = Path(tempfile.mkdtemp(prefix=".snapshot-recovery-", dir=output_dir.parent))
                    shutil.copytree(previous, recovery / "exports")
            raise


def main():
    parser = argparse.ArgumentParser(description="Read-only SalesDataPool analysis (MySQL by default).")
    parser.add_argument("workbook", nargs="?", type=Path, help="Explicit legacy Excel input")
    parser.add_argument("--source", choices=["mysql", "excel"], default=None)
    parser.add_argument("--export-dir", type=Path, help="Export aggregate CSV tables for the UI team")
    args = parser.parse_args()
    source = args.source or ("excel" if args.workbook else "mysql")
    if source == "mysql" and args.workbook:
        parser.error("A workbook cannot be combined with --source mysql.")
    try:
        if source == "mysql":
            # Check dependency before asking the user for a secret.
            import mysql.connector
            config = database_config()
            if not config.get("password"):
                if not sys.stdin.isatty():
                    raise ValueError("Run in a terminal to enter the password, or set SALES_DB_PASSWORD privately.")
                config["password"] = getpass.getpass(f"MySQL password for {config['user']} (hidden): ")
            tables = load_mysql_data(config)
        else:
            tables = load_data(args.workbook or DEFAULT_FILE)
        results = analyze(tables)
        if args.export_dir:
            export_results(results, args.export_dir, source)
    except (OSError, ValueError, KeyError, ImportError, RuntimeError, EOFError) as error:
        sys.exit(f"Could not analyze {source}: {error}")
    except KeyboardInterrupt:
        sys.exit("Cancelled.")

    print(f"Source: {source}. Sales means order value; stored project records may be simulated.")
    dates = tables["Order"]["Order Date"]
    if dates.empty:
        print("No recorded orders.")
    else:
        print(f"Order dates: {dates.min():%Y-%m-%d} to {dates.max():%Y-%m-%d}")
    for title, result in results.items():
        print(f"\n{title}")
        print(result.to_string(index=False,
              na_rep="N/A",
              float_format=lambda x: f"{x:,.2f}"))


if __name__ == "__main__":
    main()
