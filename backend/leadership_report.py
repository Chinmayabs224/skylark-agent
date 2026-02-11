"""
Leadership Report Generator
Creates structured executive summaries from deals and work order data.
"""

import pandas as pd
import numpy as np
from datetime import datetime


def generate_leadership_report(deals_df: pd.DataFrame, wo_df: pd.DataFrame) -> str:
    """Generate a comprehensive leadership update report."""
    now = datetime.now()
    current_quarter = f"Q{(now.month - 1) // 3 + 1} {now.year}"

    sections = []
    sections.append(f"# 📊 Leadership Update — {current_quarter}\n")
    sections.append(f"*Generated on {now.strftime('%B %d, %Y at %I:%M %p')}*\n")

    # --- 1. Pipeline Health ---
    sections.append("## 1. Pipeline Health\n")
    sections.append(_pipeline_health(deals_df))

    # --- 2. Revenue & Financial Summary ---
    sections.append("## 2. Revenue & Financial Summary\n")
    sections.append(_revenue_summary(wo_df))

    # --- 3. Sector Performance ---
    sections.append("## 3. Sector Performance\n")
    sections.append(_sector_performance(deals_df, wo_df))

    # --- 4. Key Wins ---
    sections.append("## 4. Recent Wins\n")
    sections.append(_recent_wins(deals_df))

    # --- 5. Operational Status ---
    sections.append("## 5. Operational Status\n")
    sections.append(_operational_status(wo_df))

    # --- 6. At-Risk Items & Data Quality ---
    sections.append("## 6. Risks & Data Quality Notes\n")
    sections.append(_risks_and_data_quality(deals_df, wo_df))

    return "\n".join(sections)


def _pipeline_health(df: pd.DataFrame) -> str:
    if df.empty or "deal_status" not in df.columns:
        return "_No deals data available._\n"

    lines = []

    # Status breakdown
    open_deals = df[df["deal_status"] == "Open"]
    won_deals = df[df["deal_status"] == "Won"]
    dead_deals = df[df["deal_status"] == "Dead"]

    lines.append(f"| Metric | Count | Total Value |")
    lines.append(f"|--------|-------|-------------|")

    for label, subset in [("Open Deals", open_deals), ("Won Deals", won_deals), ("Dead Deals", dead_deals)]:
        count = len(subset)
        value = subset["deal_value"].sum() if "deal_value" in subset.columns else 0
        value_str = _format_currency(value) if not pd.isna(value) else "N/A"
        lines.append(f"| {label} | {count} | {value_str} |")

    lines.append("")

    # Stage funnel for open deals
    if "deal_stage" in df.columns and not open_deals.empty:
        lines.append("### Active Pipeline by Stage\n")
        stage_summary = (
            open_deals.groupby("deal_stage")
            .agg(count=("deal_stage", "size"), total_value=("deal_value", "sum"))
            .sort_index()
            .reset_index()
        )
        lines.append("| Stage | Count | Value |")
        lines.append("|-------|-------|-------|")
        for _, row in stage_summary.iterrows():
            stage = row["deal_stage"] if row["deal_stage"] else "Unknown"
            val = _format_currency(row["total_value"]) if not pd.isna(row["total_value"]) else "N/A"
            lines.append(f"| {stage} | {int(row['count'])} | {val} |")
        lines.append("")

    # Weighted pipeline (probability-based)
    if "closure_probability" in df.columns and not open_deals.empty:
        prob_weights = {"High": 0.75, "Medium": 0.5, "Low": 0.25}
        weighted = 0
        for _, row in open_deals.iterrows():
            value = row.get("deal_value", 0)
            prob = row.get("closure_probability", None)
            if pd.notna(value) and prob in prob_weights:
                weighted += value * prob_weights[prob]
        lines.append(f"**Weighted Pipeline Value**: {_format_currency(weighted)}\n")
        lines.append("_Weights: High=75%, Medium=50%, Low=25%_\n")

    return "\n".join(lines)


def _revenue_summary(df: pd.DataFrame) -> str:
    if df.empty:
        return "_No work order data available._\n"

    lines = []

    total_value = df["amount_excl_gst"].sum() if "amount_excl_gst" in df.columns else 0
    billed = df["billed_excl_gst"].sum() if "billed_excl_gst" in df.columns else 0
    collected = df["collected_amount"].sum() if "collected_amount" in df.columns else 0
    to_bill = df["to_bill_excl_gst"].sum() if "to_bill_excl_gst" in df.columns else 0
    receivable = df["amount_receivable"].sum() if "amount_receivable" in df.columns else 0

    lines.append("| Metric | Amount (₹) |")
    lines.append("|--------|-----------|")
    lines.append(f"| Total Contract Value (Excl GST) | {_format_currency(total_value)} |")
    lines.append(f"| Billed (Excl GST) | {_format_currency(billed)} |")
    lines.append(f"| Collected (Incl GST) | {_format_currency(collected)} |")
    lines.append(f"| Yet to Bill (Excl GST) | {_format_currency(to_bill)} |")
    lines.append(f"| Receivable | {_format_currency(receivable)} |")
    lines.append("")

    # Collection efficiency
    if billed > 0:
        efficiency = (collected / (df["billed_incl_gst"].sum() if "billed_incl_gst" in df.columns else billed)) * 100
        lines.append(f"**Collection Efficiency**: {efficiency:.1f}%\n")

    return "\n".join(lines)


def _sector_performance(deals_df: pd.DataFrame, wo_df: pd.DataFrame) -> str:
    lines = []

    if not deals_df.empty and "sector" in deals_df.columns:
        open_deals = deals_df[deals_df.get("deal_status", pd.Series()) == "Open"]
        if not open_deals.empty:
            sector_deals = (
                open_deals.groupby("sector")
                .agg(deal_count=("sector", "size"), total_value=("deal_value", "sum"))
                .sort_values("total_value", ascending=False)
                .head(8)
                .reset_index()
            )
            lines.append("### Active Deals by Sector\n")
            lines.append("| Sector | Deals | Pipeline Value |")
            lines.append("|--------|-------|---------------|")
            for _, row in sector_deals.iterrows():
                sector = row["sector"] if row["sector"] else "Unknown"
                val = _format_currency(row["total_value"]) if not pd.isna(row["total_value"]) else "N/A"
                lines.append(f"| {sector} | {int(row['deal_count'])} | {val} |")
            lines.append("")

    if not wo_df.empty and "sector" in wo_df.columns:
        sector_wo = (
            wo_df.groupby("sector")
            .agg(
                wo_count=("sector", "size"),
                total_value=("amount_excl_gst", "sum"),
                collected=("collected_amount", "sum")
            )
            .sort_values("total_value", ascending=False)
            .head(8)
            .reset_index()
        )
        lines.append("### Work Orders by Sector\n")
        lines.append("| Sector | WOs | Contract Value | Collected |")
        lines.append("|--------|-----|---------------|-----------|")
        for _, row in sector_wo.iterrows():
            sector = row["sector"] if row["sector"] else "Unknown"
            cv = _format_currency(row["total_value"]) if not pd.isna(row["total_value"]) else "N/A"
            cc = _format_currency(row["collected"]) if not pd.isna(row["collected"]) else "N/A"
            lines.append(f"| {sector} | {int(row['wo_count'])} | {cv} | {cc} |")
        lines.append("")

    return "\n".join(lines) if lines else "_No sector data available._\n"


def _recent_wins(df: pd.DataFrame) -> str:
    if df.empty or "deal_status" not in df.columns:
        return "_No data available._\n"

    won = df[df["deal_status"] == "Won"].copy()
    if won.empty:
        return "_No won deals found._\n"

    lines = []

    # Sort by close_date or created_date descending
    sort_col = "close_date" if "close_date" in won.columns else "created_date"
    if sort_col in won.columns:
        won = won.sort_values(sort_col, ascending=False, na_position="last")

    top_wins = won.head(10)
    lines.append("| Deal | Client | Sector | Value |")
    lines.append("|------|--------|--------|-------|")
    for _, row in top_wins.iterrows():
        name = row.get("deal_name", "Unknown")
        client = row.get("client_code", "N/A")
        sector = row.get("sector", "N/A")
        value = _format_currency(row.get("deal_value", 0)) if pd.notna(row.get("deal_value")) else "N/A"
        lines.append(f"| {name} | {client} | {sector} | {value} |")

    total_won_value = won["deal_value"].sum() if "deal_value" in won.columns else 0
    lines.append(f"\n**Total Won Value**: {_format_currency(total_won_value)} across {len(won)} deals\n")

    return "\n".join(lines)


def _operational_status(df: pd.DataFrame) -> str:
    if df.empty:
        return "_No work order data available._\n"

    lines = []

    if "execution_status" in df.columns:
        status_counts = df["execution_status"].value_counts()
        lines.append("| Status | Count |")
        lines.append("|--------|-------|")
        for status, count in status_counts.items():
            if status and str(status).lower() != "nan":
                lines.append(f"| {status} | {count} |")
        lines.append("")

        completed = len(df[df["execution_status"] == "Completed"])
        total = len(df)
        lines.append(f"**Completion Rate**: {completed}/{total} ({completed/total*100:.0f}%)\n")

    # Billing status
    if "billing_status" in df.columns:
        billing = df["billing_status"].value_counts()
        if not billing.empty:
            lines.append("### Billing Status\n")
            for status, count in billing.items():
                if status and str(status).lower() != "nan":
                    lines.append(f"- {status}: {count}")
            lines.append("")

    return "\n".join(lines)


def _risks_and_data_quality(deals_df: pd.DataFrame, wo_df: pd.DataFrame) -> str:
    lines = []
    warnings = []

    if not deals_df.empty:
        missing_value = deals_df["deal_value"].isna().sum() if "deal_value" in deals_df.columns else 0
        missing_sector = deals_df["sector"].isna().sum() if "sector" in deals_df.columns else 0
        missing_name = deals_df["deal_name"].isna().sum() if "deal_name" in deals_df.columns else 0

        if missing_value > 0:
            warnings.append(f"⚠️ {missing_value} deals have no value specified")
        if missing_sector > 0:
            warnings.append(f"⚠️ {missing_sector} deals have no sector assigned")
        if missing_name > 0:
            warnings.append(f"⚠️ {missing_name} deals have no name")

    if not wo_df.empty:
        if "amount_receivable" in wo_df.columns:
            high_receivable = wo_df[wo_df["amount_receivable"] > 100000]
            if len(high_receivable) > 0:
                total_ar = high_receivable["amount_receivable"].sum()
                warnings.append(f"⚠️ {len(high_receivable)} work orders have >₹1L receivable (Total: {_format_currency(total_ar)})")

        if "ar_priority" in wo_df.columns:
            priority_count = wo_df["ar_priority"].notna().sum()
            if priority_count > 0:
                warnings.append(f"🔴 {priority_count} work orders flagged as AR Priority accounts")

    if warnings:
        for w in warnings:
            lines.append(f"- {w}")
    else:
        lines.append("✅ No critical data quality issues detected.")

    lines.append("")
    return "\n".join(lines)


def _format_currency(value) -> str:
    """Format a number as Indian currency."""
    if pd.isna(value) or value == 0:
        return "₹0"
    if abs(value) >= 1e7:
        return f"₹{value/1e7:.2f} Cr"
    elif abs(value) >= 1e5:
        return f"₹{value/1e5:.2f} L"
    else:
        return f"₹{value:,.0f}"
