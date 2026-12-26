"""
api/report.py
=============
Zero-dependency CSV & structured JSON report builder for X-Pand locations
and side-by-side comparisons.

Always embeds explicit provenance counts, active assumptions, audit fields
(`source_mode`, `assigned_zones`, `avg_distance_km`, `solver_engine`, `run_id`),
and the synthetic-label / proxy-data disclaimer so exported spreadsheets stay
100% consistent with the on-screen UI.
"""

import csv
import datetime
import io
from typing import Any, Dict, List, Optional


def build_json_report(
    city: str,
    business_type: str,
    cells: List[Dict[str, Any]],
    data_confidence: Optional[Dict[str, Any]] = None,
    optimizer_summary: Optional[Dict[str, Any]] = None,
    run_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Assemble a self-contained JSON report payload."""
    return {
        "report_version": "1.1",
        "generated_at": datetime.datetime.now().isoformat(),
        "run_id": run_id,
        "city": city,
        "business_type": business_type,
        "data_confidence": data_confidence,
        "disclosure": (
            (data_confidence or {}).get("disclosure")
            or "Predictions combine proxy/estimated geospatial features and user financial assumptions. Verify locally before committing."
        ),
        "cell_count": len(cells),
        "cells": cells,
        "optimizer_summary": optimizer_summary,
    }


def build_csv_report(
    city: str,
    business_type: str,
    cells: List[Dict[str, Any]],
    data_confidence: Optional[Dict[str, Any]] = None,
) -> str:
    """Flatten cell predictions, economics, solver audit & SRTM context into Excel-friendly CSV."""
    buf = io.StringIO()
    writer = csv.writer(buf)

    base_cols = [
        "city",
        "business_type",
        "grid_id",
        "lat",
        "lon",
        "score",
        "recommendation",
        "elevation_m",
        "flood_risk_proxy",
        "data_confidence_level",
        "labels_are_synthetic",
        "source_mode",
        "assigned_zones",
        "avg_distance_km",
        "solver_engine",
        "run_id",
    ]
    if business_type == "cloud_kitchen":
        econ_cols = [
            "cuisine_type",
            "expected_orders_per_day",
            "avg_order_value_inr",
            "projected_monthly_revenue_inr",
            "contribution_per_order_inr",
            "fixed_costs_inr",
            "monthly_operating_profit_inr",
            "breakeven_orders_per_day",
            "payback_months",
        ]
    elif business_type == "warehouse":
        econ_cols = [
            "warehouse_type",
            "daily_shipment_volume",
            "facility_cost_inr",
            "inbound_transport_cost_inr",
            "outbound_transport_cost_inr",
            "labour_cost_inr",
            "inventory_holding_cost_inr",
            "total_monthly_cost_inr",
            "cost_per_delivery_inr",
            "capacity_utilization_pct",
        ]
    else:
        econ_cols = [
            "monthly_covers",
            "avg_bill_value_inr",
            "projected_monthly_revenue_inr",
            "contribution_margin_ratio",
            "fixed_costs_inr",
            "monthly_operating_profit_inr",
            "break_even_revenue_inr",
            "payback_months",
            "rent_to_sales_ratio",
        ]

    writer.writerow(base_cols + econ_cols + ["disclosure"])

    conf_level = (data_confidence or {}).get("level", "unknown")
    synth = (data_confidence or {}).get("labels_are_synthetic", True)
    disc = (data_confidence or {}).get("disclosure", "")

    for cell in cells:
        geo = cell.get("geo_context") or {}
        econ = cell.get("economics") or {}
        row_base = [
            city,
            business_type,
            cell.get("grid_id", ""),
            cell.get("lat", ""),
            cell.get("lon", ""),
            cell.get("p_profit", ""),
            cell.get("recommendation", ""),
            geo.get("elevation_m", ""),
            geo.get("flood_risk_score", ""),
            conf_level,
            synth,
            cell.get("source_mode", "baseline_estimate"),
            cell.get("assigned_zones", ""),
            cell.get("avg_distance_km", ""),
            cell.get("solver_engine", ""),
            cell.get("run_id", ""),
        ]
        if business_type == "cloud_kitchen":
            row_econ = [
                econ.get("cuisine_type", ""),
                econ.get("expected_orders_per_day", ""),
                econ.get("avg_order_value", ""),
                econ.get("projected_monthly_revenue", ""),
                econ.get("contribution_per_order", ""),
                econ.get("fixed_costs", ""),
                econ.get("monthly_operating_profit", ""),
                econ.get("breakeven_orders_per_day", ""),
                econ.get("payback_months", ""),
            ]
        elif business_type == "warehouse":
            row_econ = [
                econ.get("warehouse_type", ""),
                econ.get("daily_shipment_volume", ""),
                econ.get("facility_cost", ""),
                econ.get("inbound_transport_cost", ""),
                econ.get("outbound_transport_cost", ""),
                econ.get("labour_cost", ""),
                econ.get("inventory_holding_cost", ""),
                econ.get("total_monthly_cost", ""),
                econ.get("cost_per_delivery", ""),
                econ.get("capacity_utilization_pct", ""),
            ]
        else:
            row_econ = [
                econ.get("monthly_covers", ""),
                econ.get("avg_bill_value", ""),
                econ.get("projected_monthly_revenue", ""),
                econ.get("contribution_margin_ratio", ""),
                econ.get("fixed_costs", ""),
                econ.get("monthly_operating_profit", ""),
                econ.get("break_even_revenue", ""),
                econ.get("payback_months", ""),
                econ.get("rent_to_sales_ratio", ""),
            ]
        writer.writerow(row_base + row_econ + [disc])

    return buf.getvalue()
