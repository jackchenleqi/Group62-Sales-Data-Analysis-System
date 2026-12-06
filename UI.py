"""Streamlit UI for the aggregate CSVs exported by SE.py.
Run: python -m streamlit run UI.py
Keep exports/ next to this file for offline use; refresh from MySQL on demand.
"""
from pathlib import Path
import json
import os
from datetime import datetime
import pandas as pd
import altair as alt
import streamlit as st

st.set_page_config(page_title="OEM Sales Data Analysis Platform", page_icon="📊", layout="wide")
EXPORT_DIR = Path(__file__).resolve().parent / "exports"

from report_io import load_reports
from SE import database_config, get_analysis, export_results


def display_number(value, percent=False):
    if pd.isna(value):
        return "N/A"
    return f"{value:,.2f}" + ("%" if percent else "")


def bar(frame, label, value, axis_title, limit=None, horizontal=False):
    if frame.empty:
        st.info("No records for this selection.")
        return
    data = frame.sort_values(value, ascending=False)
    if limit is not None:
        data = data.head(limit)
    category = alt.Y(label + ":N", sort="-x", title=None) if horizontal else alt.X(label + ":N", sort="-y", title=None, axis=alt.Axis(labelAngle=-30))
    amount = alt.X(value + ":Q", title=axis_title) if horizontal else alt.Y(value + ":Q", title=axis_title)
    chart = alt.Chart(data).mark_bar(color="#0068c9").encode(
        x=amount if horizontal else category,
        y=category if horizontal else amount,
        tooltip=[alt.Tooltip(label + ":N"), alt.Tooltip(value + ":Q", format=",.2f")],
    ).properties(height=340)
    st.altair_chart(chart, width="stretch")


def table(frame, title="View Data Table"):
    with st.expander(title):
        st.dataframe(frame, width="stretch", hide_index=True)


st.sidebar.header("🔌 Data Pipeline Status")
with st.sidebar.expander("MySQL connection"):
    st.caption("Uses SALES_DB_* environment settings. Password is kept only in session memory.")
    db_host = st.text_input("Host", value=os.environ.get("SALES_DB_HOST", "localhost"))
    db_port = st.text_input("Port", value=os.environ.get("SALES_DB_PORT", "3306"))
    db_name = st.text_input("Database", value=os.environ.get("SALES_DB_NAME", "SalesDataPool"))
    db_user = st.text_input("User", value=os.environ.get("SALES_DB_USER", "sales_reader"))
    db_socket = st.text_input("Unix socket (optional; blank uses TCP)", value=os.environ.get("SALES_DB_SOCKET", ""))
    db_password = st.text_input("MySQL password", type="password", key="mysql_password",
                                help="Leave blank to use SALES_DB_PASSWORD.")
if st.sidebar.button("Refresh from MySQL"):
    try:
        config = database_config()
        port = int(db_port)
        if not 1 <= port <= 65535:
            raise ValueError("Invalid port")
        config.update(host=db_host, port=port, database=db_name, user=db_user)
        config.pop("unix_socket", None)
        if db_socket.strip():
            config["unix_socket"] = db_socket.strip()
        if db_password:
            config["password"] = db_password
        if not config.get("password"):
            st.sidebar.error("Enter a password or set SALES_DB_PASSWORD before refreshing.")
        else:
            with st.spinner("Reading MySQL and generating a validated CSV snapshot…"):
                results = get_analysis(config)
                export_results(results, EXPORT_DIR, "mysql")
            st.sidebar.success("MySQL refresh completed; charts now use the new snapshot.")
    except Exception:
        # Do not display raw connector/validation exceptions: they may contain private data.
        st.sidebar.error("Refresh failed. Check connection settings, credentials, database schema, dependencies and folder permissions. The previous snapshot is retained when possible.")
if st.sidebar.button("Reload exported CSVs"):
    pass  # Rerun reads local CSVs only; no database call.
try:
    reports = load_reports(EXPORT_DIR)
except (OSError, ValueError, pd.errors.ParserError):
    st.error("Could not load analysis exports: files are missing or do not match the required CSV schema.")
    st.info("Refresh from MySQL above, or place a complete exports folder next to UI.py and reload.")
    st.stop()
st.sidebar.success(f"✅ Analysis exports loaded ({len(reports)} CSVs used)")
st.sidebar.caption("CSV snapshot · MySQL is queried only when you click Refresh from MySQL")

st.sidebar.header("🔍 Step 1: Select Analysis")
analysis_option = st.sidebar.selectbox("Choose Business Dimension:", [
    "🎯 Sales Performance (Branch / Office / Employee)",
    "💼 Opportunity, Quotation & Delivery Analysis",
    "🏢 Customer Count & Industry Distribution",
    "🗺️ Global / Country Sales Distribution",
])
st.sidebar.header("🎛️ Step 2: Display Filters")
currencies = sorted(set().union(*(set(frame["Currancy"].dropna()) for frame in reports.values() if "Currancy" in frame)))
if not currencies:
    st.info("No currency-bearing records in the exports. Generate a new export after data is available.")
    st.stop()
currency = st.sidebar.selectbox("Currency (amounts only)", currencies)
top_n = st.sidebar.slider("Top N for ranked charts", min_value=5, max_value=20, value=10)
st.sidebar.caption("Monthly trend always includes all months. Customer and delivery counts cover the whole dataset.")


def report(name):
    frame = reports[name]
    return frame.loc[frame["Currancy"].eq(currency)].copy() if "Currancy" in frame else frame.copy()


st.title("📊 OEM & Distributor Sales Data Analysis Platform")
st.caption("Analysis export snapshot · sales = order value, not cash receipts · project records may be simulated")
manifest_path = EXPORT_DIR / "manifest.json"
if manifest_path.exists():
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8-sig"))
        source = str(manifest.get("source", "unspecified"))
        timestamp = datetime.fromisoformat(manifest["exported_at_utc"])
        st.caption(f"Export source: {source} · Exported at: {timestamp.isoformat()} · Reload after regenerating exports to update charts.")
    except (ValueError, KeyError, TypeError, OSError):
        st.warning("Export metadata is unavailable; verify when these CSVs were generated.")
st.markdown("---")

if analysis_option == "🎯 Sales Performance (Branch / Office / Employee)":
    st.header("🎯 Actual Sales Performance Overview")
    overall = report("overall_sales")
    if not overall.empty:
        if len(overall) != 1:
            st.error("Expected one overall summary per currency.")
            st.stop()
        row = overall.iloc[0]
        c1, c2, c3 = st.columns(3)
        c1.metric("Order Count", f"{int(row['order_count']):,}")
        c2.metric(f"Total Order Value ({currency})", display_number(row["total_sales"]))
        c3.metric(f"Average Order Value ({currency})", display_number(row["average_order_value"]))
    col1, col2 = st.columns(2)
    with col1:
        st.subheader("📈 Monthly Sales Trend")
        monthly = report("monthly_sales").sort_values("Month")
        if not monthly.empty:
            chart = alt.Chart(monthly).mark_line(point=True).encode(
                x=alt.X("Month:O", sort="ascending", axis=alt.Axis(labelAngle=-45)),
                y=alt.Y("total_sales:Q", title=f"Order value ({currency})"),
                tooltip=["Month:O", alt.Tooltip("total_sales:Q", format=",.2f")],
            ).properties(height=340)
            st.altair_chart(chart, width="stretch")
        else:
            st.info("No monthly orders for this currency.")
        table(monthly, "View Monthly Data Table")
    with col2:
        st.subheader("🏢 Sales by Branch")
        branches = report("sales_by_branch")
        bar(branches, "Branch Name", "total_sales", f"Order value ({currency})", top_n)
        table(branches, "View Branch Data Table")
    st.subheader("🏢 Sales by Office")
    bar(report("sales_by_office"), "Sales Office Name", "total_sales", f"Order value ({currency})", top_n, True)
    st.subheader("👤 Sales Performance by Employee")
    employees = report("sales_by_employee_including_zero_orders")
    employees["Employee"] = employees["Employee Name"] + " · " + employees["Employee ID"]
    bar(employees, "Employee", "total_sales", f"Order value ({currency})", top_n, True)
    table(employees)
    st.caption("Sales targets are not provided, so target achievement rates are not shown.")

elif analysis_option == "💼 Opportunity, Quotation & Delivery Analysis":
    st.header("💼 Opportunity, Quotation & Delivery Analysis")
    col1, col2 = st.columns(2)
    with col1:
        st.subheader("💰 Opportunity Value Breakdown")
        opp = report("opportunity_values")
        if not opp.empty:
            row = opp.iloc[0]
            st.metric("Opportunities", f"{int(row['opportunity_count']):,}")
            values = pd.DataFrame({"Measure": ["Estimated value", "Probability-weighted value"], "Amount": [row["estimated_revenue"], row["weighted_revenue"]]})
            bar(values, "Measure", "Amount", f"Opportunity value ({currency})")
        table(opp)
    with col2:
        st.subheader("🔄 Quotation Conversion")
        quotes = report("quotation_conversion_and_value_ratio_different_measures")
        if not quotes.empty:
            row = quotes.iloc[0]
            st.metric("Distinct quotation conversion", display_number(row["conversion_percent"], True))
            values = pd.DataFrame({"Stage": ["All quotations", "Quotations linked to orders"], "Count": [row["quotation_count"], row["converted_quotations"]]})
            bar(values, "Stage", "Count", "Distinct quotations")
            st.metric("Order / quotation value ratio", display_number(row["order_to_quote_value_percent"], True))
            st.caption("Aggregate value ratio; different from quotation count conversion.")
        table(quotes)
    st.subheader("🚚 Delivery Status Coverage — All Order Lines")
    delivery = report("delivery_status_coverage_not_quantity_fulfillment")
    if not delivery.empty:
        row = delivery.iloc[0]
        st.metric("Order lines marked delivered", display_number(row["delivered_status_percent"], True))
        values = pd.DataFrame({"Status": ["Marked delivered", "Recorded, not marked delivered", "No delivery record"], "Order lines": [row["lines_with_delivered_status"], row["recorded_lines_without_delivered_status"], row["lines_without_delivery_record"]]})
        bar(values, "Status", "Order lines", "Order lines")
        st.caption("Line status coverage, not shipped quantity fulfillment. Missing records do not prove non-delivery.")
        if row.get("delivery_records_without_order_line", 0):
            st.warning(f"{int(row['delivery_records_without_order_line'])} delivery records have no order-line link and are excluded from these categories.")
    table(delivery)

elif analysis_option == "🏢 Customer Count & Industry Distribution":
    st.header("🏢 Customer & Industry Distribution Analysis")
    col1, col2 = st.columns(2)
    with col1:
        st.subheader("👥 Registered Customers by Industry — All Customers")
        customers = report("customers_by_industry")
        bar(customers, "Industry", "customer_count", "Registered customers", top_n)
        table(customers)
    with col2:
        st.subheader("💵 Order Value by Industry")
        industry = report("sales_by_industry")
        bar(industry, "Industry", "total_sales", f"Order value ({currency})", top_n)
        table(industry)
    st.subheader("🏭 Customers by Business Type — All Customers")
    bar(report("customers_by_business_type"), "Customer Type", "customer_count", "Registered customers", horizontal=True)

else:
    st.header("🗺️ Cross-Border Sales & Opportunity by Country")
    col1, col2 = st.columns(2)
    with col1:
        st.subheader("🌍 Actual Order Value by Country")
        countries = report("sales_by_country")
        bar(countries, "Country", "total_sales", f"Order value ({currency})", top_n, True)
        table(countries)
    with col2:
        st.subheader("💼 Opportunity Values by Country")
        opp = report("opportunity_values_by_customer_country")
        ranked = opp.sort_values("estimated_revenue", ascending=False).head(top_n)
        if not ranked.empty:
            values = ranked.melt(id_vars=["Country"], value_vars=["estimated_revenue", "weighted_revenue"], var_name="Measure", value_name="Amount")
            chart = alt.Chart(values).mark_bar().encode(
                x=alt.X("Amount:Q", title=f"Opportunity value ({currency})"),
                y=alt.Y("Country:N", sort=ranked["Country"].tolist()),
                yOffset="Measure:N", color=alt.Color("Measure:N", legend=alt.Legend(orient="bottom")),
                tooltip=["Country:N", "Measure:N", alt.Tooltip("Amount:Q", format=",.2f")],
            ).properties(height=340)
            st.altair_chart(chart, width="stretch")
        else:
            st.info("No opportunities for this currency.")
        table(opp)
    st.subheader("📋 Registered Customers by Country — All Customers")
    st.dataframe(report("customers_by_country"), width="stretch", hide_index=True)
