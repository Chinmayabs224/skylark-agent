"""
Data Normalization Layer
Cleans and standardizes messy data from Monday.com boards or CSV fallback.
"""

import pandas as pd
import numpy as np
import os
import re
from typing import Optional


# Known duplicate header patterns
HEADER_SENTINEL_VALUES = ["Deal Status", "Close Date (A)", "Closure Probability"]


def load_csv_fallback(csv_path: str) -> pd.DataFrame:
    """Load a CSV file as fallback when Monday.com is not configured."""
    df = pd.read_csv(csv_path, dtype=str)
    # Replace empty strings and whitespace-only with NaN
    df = df.replace(r'^\s*$', np.nan, regex=True)
    return df


def clean_deals_data(records: list[dict]) -> pd.DataFrame:
    """Clean and normalize deals/funnel data."""
    df = pd.DataFrame(records)

    if df.empty:
        return df

    # --- Column name normalization ---
    col_map = {}
    for c in df.columns:
        cl = c.strip().lower()
        if cl in ("deal name", "deal name masked", "name"):
            col_map[c] = "deal_name"
        elif cl in ("owner code", "owner_code", "bd/kam personnel code"):
            col_map[c] = "owner_code"
        elif cl in ("client code", "client_code", "customer name code"):
            col_map[c] = "client_code"
        elif cl == "deal status":
            col_map[c] = "deal_status"
        elif cl in ("close date (a)", "close date"):
            col_map[c] = "close_date"
        elif cl == "closure probability":
            col_map[c] = "closure_probability"
        elif cl in ("masked deal value", "deal value"):
            col_map[c] = "deal_value"
        elif cl == "tentative close date":
            col_map[c] = "tentative_close_date"
        elif cl == "deal stage":
            col_map[c] = "deal_stage"
        elif cl in ("product deal", "product"):
            col_map[c] = "product_deal"
        elif cl in ("sector/service", "sector"):
            col_map[c] = "sector"
        elif cl == "created date":
            col_map[c] = "created_date"
        else:
            col_map[c] = c.strip().lower().replace(" ", "_").replace("/", "_")

    df = df.rename(columns=col_map)

    # --- Remove duplicate header rows ---
    if "deal_status" in df.columns:
        mask = df["deal_status"].astype(str).str.strip().isin(HEADER_SENTINEL_VALUES)
        df = df[~mask].reset_index(drop=True)

    # --- Remove fully empty rows ---
    df = df.dropna(how="all").reset_index(drop=True)

    # --- Parse deal value ---
    if "deal_value" in df.columns:
        df["deal_value"] = pd.to_numeric(
            df["deal_value"].astype(str).str.replace(",", "").str.strip(),
            errors="coerce"
        )

    # --- Parse dates ---
    for date_col in ["close_date", "tentative_close_date", "created_date"]:
        if date_col in df.columns:
            df[date_col] = pd.to_datetime(df[date_col], errors="coerce", format="mixed")

    # --- Normalize deal_status ---
    if "deal_status" in df.columns:
        status_map = {
            "open": "Open",
            "dead": "Dead",
            "won": "Won",
            "on hold": "On Hold",
        }
        df["deal_status"] = (
            df["deal_status"]
            .astype(str)
            .str.strip()
            .str.lower()
            .map(status_map)
            .fillna(df["deal_status"])
        )

    # --- Normalize closure_probability ---
    if "closure_probability" in df.columns:
        prob_map = {"high": "High", "medium": "Medium", "low": "Low"}
        df["closure_probability"] = (
            df["closure_probability"]
            .astype(str)
            .str.strip()
            .str.lower()
            .map(prob_map)
        )

    # --- Normalize sector ---
    if "sector" in df.columns:
        df["sector"] = df["sector"].astype(str).str.strip()
        df["sector"] = df["sector"].replace({"nan": None, "": None})

    # --- Normalize deal_stage ---
    if "deal_stage" in df.columns:
        df["deal_stage"] = df["deal_stage"].astype(str).str.strip()
        df["deal_stage"] = df["deal_stage"].replace({"nan": None, "": None})

    return df


def clean_work_orders_data(records: list[dict]) -> pd.DataFrame:
    """Clean and normalize work order tracker data."""
    df = pd.DataFrame(records)

    if df.empty:
        return df

    # --- Column name normalization ---
    col_map = {}
    for c in df.columns:
        cl = c.strip().lower()
        if cl in ("deal name masked", "name", "deal name"):
            col_map[c] = "deal_name"
        elif cl in ("customer name code",):
            col_map[c] = "customer_code"
        elif cl == "serial #":
            col_map[c] = "serial_number"
        elif cl == "nature of work":
            col_map[c] = "nature_of_work"
        elif cl == "last executed month of recurring project":
            col_map[c] = "last_executed_month"
        elif cl == "execution status":
            col_map[c] = "execution_status"
        elif cl == "data delivery date":
            col_map[c] = "data_delivery_date"
        elif cl == "date of po/loi":
            col_map[c] = "po_date"
        elif cl == "document type":
            col_map[c] = "document_type"
        elif cl == "probable start date":
            col_map[c] = "start_date"
        elif cl == "probable end date":
            col_map[c] = "end_date"
        elif cl in ("bd/kam personnel code",):
            col_map[c] = "owner_code"
        elif cl == "sector":
            col_map[c] = "sector"
        elif cl == "type of work":
            col_map[c] = "type_of_work"
        elif "skylark software" in cl:
            col_map[c] = "software_platform"
        elif cl == "last invoice date":
            col_map[c] = "last_invoice_date"
        elif "latest invoice no" in cl:
            col_map[c] = "latest_invoice_no"
        elif cl == "amount in rupees (excl of gst) (masked)":
            col_map[c] = "amount_excl_gst"
        elif cl == "amount in rupees (incl of gst) (masked)":
            col_map[c] = "amount_incl_gst"
        elif "billed value" in cl and "excl" in cl:
            col_map[c] = "billed_excl_gst"
        elif "billed value" in cl and "incl" in cl:
            col_map[c] = "billed_incl_gst"
        elif "collected amount" in cl:
            col_map[c] = "collected_amount"
        elif "amount to be billed" in cl and "exl" in cl.lower():
            col_map[c] = "to_bill_excl_gst"
        elif "amount to be billed" in cl and "incl" in cl.lower():
            col_map[c] = "to_bill_incl_gst"
        elif "amount receivable" in cl:
            col_map[c] = "amount_receivable"
        elif cl == "ar priority account":
            col_map[c] = "ar_priority"
        elif cl == "quantity by ops":
            col_map[c] = "qty_ops"
        elif cl == "quantities as per po":
            col_map[c] = "qty_po"
        elif "quantity billed" in cl:
            col_map[c] = "qty_billed"
        elif cl == "balance in quantity":
            col_map[c] = "qty_balance"
        elif cl == "invoice status":
            col_map[c] = "invoice_status"
        elif cl == "expected billing month":
            col_map[c] = "expected_billing_month"
        elif cl == "actual billing month":
            col_map[c] = "actual_billing_month"
        elif cl == "actual collection month":
            col_map[c] = "actual_collection_month"
        elif "wo status" in cl:
            col_map[c] = "wo_status"
        elif cl == "collection status":
            col_map[c] = "collection_status"
        elif cl == "collection date":
            col_map[c] = "collection_date"
        elif cl == "billing status":
            col_map[c] = "billing_status"
        else:
            col_map[c] = c.strip().lower().replace(" ", "_").replace("/", "_").replace("(", "").replace(")", "")

    df = df.rename(columns=col_map)

    # --- Remove fully empty rows ---
    df = df.dropna(how="all").reset_index(drop=True)

    # Also remove rows where first few key columns are all empty
    key_cols = [c for c in ["deal_name", "customer_code", "serial_number"] if c in df.columns]
    if key_cols:
        df = df.dropna(subset=key_cols, how="all").reset_index(drop=True)

    # --- Parse monetary columns ---
    money_cols = [
        "amount_excl_gst", "amount_incl_gst",
        "billed_excl_gst", "billed_incl_gst",
        "collected_amount",
        "to_bill_excl_gst", "to_bill_incl_gst",
        "amount_receivable"
    ]
    for col in money_cols:
        if col in df.columns:
            df[col] = (
                df[col]
                .astype(str)
                .str.replace(",", "")
                .str.replace("#VALUE!", "", regex=False)
                .str.strip()
            )
            df[col] = pd.to_numeric(df[col], errors="coerce")

    # --- Parse dates ---
    date_cols = ["data_delivery_date", "po_date", "start_date", "end_date",
                 "last_invoice_date", "collection_date"]
    for col in date_cols:
        if col in df.columns:
            df[col] = pd.to_datetime(df[col], errors="coerce", format="mixed")

    # --- Normalize execution_status ---
    if "execution_status" in df.columns:
        status_map = {
            "completed": "Completed",
            "ongoing": "Ongoing",
            "not started": "Not Started",
            "pause / struck": "Paused",
            "partial completed": "Partial",
            "details pending from client": "Pending",
        }
        df["execution_status"] = (
            df["execution_status"]
            .astype(str)
            .str.strip()
            .str.lower()
            .map(status_map)
            .fillna(df["execution_status"])
        )

    # --- Parse quantity fields (handle "50 HA", "4225", "NA") ---
    qty_cols = ["qty_ops", "qty_po", "qty_billed", "qty_balance"]
    for col in qty_cols:
        if col in df.columns:
            df[col] = df[col].astype(str).apply(_parse_quantity)

    # --- Normalize sector ---
    if "sector" in df.columns:
        df["sector"] = df["sector"].astype(str).str.strip()
        df["sector"] = df["sector"].replace({"nan": None, "": None})

    return df


def _parse_quantity(val: str) -> Optional[float]:
    """Parse a quantity value that may contain units like '50 HA', '4225', 'NA'."""
    if not val or val.strip().lower() in ("nan", "na", "none", ""):
        return None
    # Extract leading number
    match = re.match(r'^[\s]*([0-9,]+\.?[0-9]*)', val.replace(",", ""))
    if match:
        try:
            return float(match.group(1))
        except ValueError:
            return None
    return None


def get_data_quality_report(deals_df: pd.DataFrame, wo_df: pd.DataFrame) -> dict:
    """Generate a data quality summary for both datasets."""
    report = {"deals": {}, "work_orders": {}}

    if not deals_df.empty:
        total = len(deals_df)
        report["deals"] = {
            "total_records": total,
            "missing_deal_name": int(deals_df["deal_name"].isna().sum()) if "deal_name" in deals_df.columns else 0,
            "missing_deal_value": int(deals_df["deal_value"].isna().sum()) if "deal_value" in deals_df.columns else 0,
            "missing_sector": int(deals_df["sector"].isna().sum()) if "sector" in deals_df.columns else 0,
            "missing_close_date": int(deals_df["close_date"].isna().sum()) if "close_date" in deals_df.columns else 0,
            "status_distribution": deals_df["deal_status"].value_counts().to_dict() if "deal_status" in deals_df.columns else {},
        }

    if not wo_df.empty:
        total = len(wo_df)
        report["work_orders"] = {
            "total_records": total,
            "missing_amount": int(wo_df["amount_excl_gst"].isna().sum()) if "amount_excl_gst" in wo_df.columns else 0,
            "missing_sector": int(wo_df["sector"].isna().sum()) if "sector" in wo_df.columns else 0,
            "execution_status_distribution": wo_df["execution_status"].value_counts().to_dict() if "execution_status" in wo_df.columns else {},
        }

    return report
