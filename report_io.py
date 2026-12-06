"""Shared CSV schema and snapshot lock for the dashboard and exporter."""
from threading import RLock
import pandas as pd

SNAPSHOT_LOCK = RLock()

# Explicit column contracts: never guess axes from CSV column order.
REQUIRED = {
    "overall_sales": ["Currancy", "order_count", "total_sales", "average_order_value"],
    "monthly_sales": ["Currancy", "Month", "total_sales"],
    "sales_by_branch": ["Currancy", "Branch Name", "total_sales"],
    "sales_by_office": ["Currancy", "Sales Office Name", "total_sales"],
    "sales_by_employee_including_zero_orders": ["Currancy", "Employee ID", "Employee Name", "total_sales"],
    "opportunity_values": ["Currancy", "opportunity_count", "estimated_revenue", "weighted_revenue"],
    "quotation_conversion_and_value_ratio_different_measures": ["Currancy", "quotation_count", "converted_quotations", "conversion_percent", "order_to_quote_value_percent"],
    "delivery_status_coverage_not_quantity_fulfillment": ["ordered_lines", "lines_with_delivered_status", "recorded_lines_without_delivered_status", "lines_without_delivery_record", "delivered_status_percent"],
    "customers_by_industry": ["Industry", "customer_count"],
    "sales_by_industry": ["Currancy", "Industry", "total_sales"],
    "customers_by_business_type": ["Customer Type", "customer_count"],
    "sales_by_country": ["Currancy", "Country", "total_sales"],
    "opportunity_values_by_customer_country": ["Currancy", "Country", "estimated_revenue", "weighted_revenue"],
    "customers_by_country": ["Country", "customer_count"],
}
NUMERIC = {"order_count", "total_sales", "average_order_value", "opportunity_count",
           "estimated_revenue", "weighted_revenue", "quotation_count", "converted_quotations",
           "conversion_percent", "order_to_quote_value_percent", "ordered_lines",
           "lines_with_delivered_status", "recorded_lines_without_delivered_status",
           "lines_without_delivery_record", "delivered_status_percent", "customer_count"}


def _load_reports(directory):
    """Read fresh files each rerun; fail clearly on missing files/columns."""
    reports = {}
    for name, required in REQUIRED.items():
        frame = pd.read_csv(directory / (name + ".csv"))
        missing = set(required) - set(frame.columns)
        if missing:
            raise ValueError(f"{name}.csv: missing columns {sorted(missing)}")
        for column in set(required) & NUMERIC:
            frame[column] = pd.to_numeric(frame[column], errors="raise")
            if frame[column].dropna().isin([float("inf"), float("-inf")]).any():
                raise ValueError(f"{name}.csv: non-finite {column}")
            # Undefined means/rates may be absent; actual counts/amounts must exist.
            if column not in {"average_order_value", "conversion_percent", "order_to_quote_value_percent", "delivered_status_percent"} and frame[column].isna().any():
                raise ValueError(f"{name}.csv: missing {column}")
        reports[name] = frame
    return reports



def load_reports(directory):
    with SNAPSHOT_LOCK:
        return _load_reports(directory)
