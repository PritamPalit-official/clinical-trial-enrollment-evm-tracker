"""End-to-end CLI pipeline runner for Phase III Clinical Trial Site Funnel & CRO EVM Tracker."""

from __future__ import annotations

import json
from pathlib import Path

from trialkit.analytics import compute_trial_analytics
from trialkit.charts import generate_all_charts
from trialkit.data_loader import load_trial_data
from trialkit.excel_builder import build_excel_workbook


def run_pipeline(
    raw_dir: Path | str = "data/raw",
    processed_dir: Path | str = "data/processed",
    excel_path: Path | str = "excel/Clinical_Trial_EVM_Tracker.xlsx",
    images_dir: Path | str = "images",
    snapshot_path: Path | str = "assets/readout_snapshot.json",
) -> dict:
    """Execute data loading/generation, analytics, Excel workbook, charts, and JSON snapshot."""
    datasets = load_trial_data(raw_dir=raw_dir)
    analytics = compute_trial_analytics(datasets)

    proc_path = Path(processed_dir)
    proc_path.mkdir(parents=True, exist_ok=True)
    analytics.site_summary.to_csv(proc_path / "site_summary.csv", index=False)
    analytics.regional_summary.to_csv(proc_path / "regional_summary.csv", index=False)
    analytics.monthly_curve.to_csv(proc_path / "monthly_evm_curve.csv", index=False)
    analytics.grant_reconciliation.to_csv(proc_path / "grant_reconciliation.csv", index=False)

    wb_path = build_excel_workbook(analytics, output_path=excel_path)
    chart_paths = generate_all_charts(analytics, output_dir=images_dir)

    snap_file = Path(snapshot_path)
    snap_file.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        **analytics.portfolio_kpis,
        "artifacts": {
            "excel_workbook": str(wb_path).replace("\\", "/"),
            "charts": [str(p).replace("\\", "/") for p in chart_paths],
        },
    }
    snap_file.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return payload


if __name__ == "__main__":
    summary = run_pipeline()
    evm = summary["evm"]
    grants = summary["grants"]
    funnel = summary["funnel"]
    print(f"Source Mode: {summary['source_mode']} | Sites: {summary['total_sites']} | Screened: {funnel['screened']}")
    print(f"Portfolio EVM -> BAC: ${evm['bac_usd']:,.2f} | PV: ${evm['pv_usd']:,.2f} | EV: ${evm['ev_usd']:,.2f} | AC: ${evm['ac_usd']:,.2f}")
    print(f"Indices -> CPI: {evm['cpi']:.4f} | SPI: {evm['spi']:.4f} | EAC: ${evm['eac_usd']:,.2f} | Est Delay: {evm['est_delay_months']:+.2f} mo")
    print(f"Grants -> Gross: ${grants['gross_earned_usd']:,.2f} | 15% Holdback: ${grants['holdback_15pct_reserve_usd']:,.2f} | Released: ${grants['holdback_released_usd']:,.2f} | Retained: ${grants['holdback_retained_usd']:,.2f} | Net Disbursed: ${grants['net_disbursed_usd']:,.2f}")
    print(f"Outliers (Z>=2.0): {funnel['outlier_site_count']} sites -> {[o['Site_ID'] for o in funnel['outlier_sites']]}")
