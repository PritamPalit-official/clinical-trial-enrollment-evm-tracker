"""Site screening funnel, outlier Z-score flagging, EVM calculations, and CRF holdback reconciliation."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict

import numpy as np
import pandas as pd

from trialkit.data_loader import PLANNED_DURATION_MONTHS, TrialDatasets

HOLDBACK_RATE = 0.15
OUTLIER_Z_THRESHOLD = 2.0


@dataclass
class TrialAnalyticsResult:
    """Computed analytical tables and executive summary dictionary."""

    site_summary: pd.DataFrame
    regional_summary: pd.DataFrame
    monthly_curve: pd.DataFrame
    grant_reconciliation: pd.DataFrame
    portfolio_kpis: Dict[str, Any]


def _safe_div(num: float, den: float, default: float = 0.0) -> float:
    return float(num) / float(den) if den not in (0, 0.0) and not pd.isna(den) else default


def _z_scores(series: pd.Series) -> pd.Series:
    std = float(series.std(ddof=0))
    if std == 0.0:
        return pd.Series(np.zeros(len(series)), index=series.index)
    return (series - float(series.mean())) / std


def compute_trial_analytics(datasets: TrialDatasets) -> TrialAnalyticsResult:
    """Compute site funnel, Z-score outliers, EVM CPI/SPI/EAC/delay, and 15% CRF holdback ledger."""
    sites = datasets.sites.copy()
    scr = datasets.patient_screening.copy()
    evm = datasets.monthly_evm.copy()
    grants = datasets.grant_ledger.copy()

    # 1. Site-level Screening Funnel & Protocol Deviations
    site_funnel = (
        scr.groupby("Site_ID", as_index=False)
        .agg(
            Screened=("Screened", "sum"),
            Eligible=("Eligible", "sum"),
            Randomized=("Randomized", "sum"),
            Completed=("Completed", "sum"),
            Protocol_Deviations=("Protocol_Deviation", "sum"),
        )
    )
    site_funnel["Screen_Failures"] = site_funnel["Screened"] - site_funnel["Eligible"]
    site_funnel["Screen_Failure_Rate"] = site_funnel["Screen_Failures"] / site_funnel["Screened"]
    site_funnel["Eligibility_Rate"] = site_funnel["Eligible"] / site_funnel["Screened"]
    site_funnel["Randomization_Yield"] = site_funnel["Randomized"] / site_funnel["Screened"]
    site_funnel["Completion_Rate"] = np.where(
        site_funnel["Randomized"] > 0,
        site_funnel["Completed"] / site_funnel["Randomized"],
        0.0,
    )
    site_funnel["Protocol_Deviation_Rate"] = site_funnel["Protocol_Deviations"] / site_funnel["Screened"]

    site_funnel["SF_Z_Score"] = _z_scores(site_funnel["Screen_Failure_Rate"]).round(3)
    site_funnel["PD_Z_Score"] = _z_scores(site_funnel["Protocol_Deviation_Rate"]).round(3)

    def _classify_outlier(row: pd.Series) -> str:
        reasons = []
        if row["SF_Z_Score"] >= OUTLIER_Z_THRESHOLD:
            reasons.append("High Screen-Fail")
        if row["PD_Z_Score"] >= OUTLIER_Z_THRESHOLD:
            reasons.append("High Protocol-Dev")
        return ", ".join(reasons) if reasons else "Normal"

    site_funnel["Outlier_Reason"] = site_funnel.apply(_classify_outlier, axis=1)
    site_funnel["Outlier_Flag"] = np.where(site_funnel["Outlier_Reason"] != "Normal", "OUTLIER", "NORMAL")

    # 2. Site-level EVM Metrics
    site_evm = (
        evm.groupby("Site_ID", as_index=False)
        .agg(
            PV_USD=("PV_USD", "sum"),
            EV_USD=("EV_USD", "sum"),
            AC_USD=("AC_USD", "sum"),
        )
    )

    site_summary = sites.merge(site_funnel, on="Site_ID").merge(site_evm, on="Site_ID")
    site_summary["CPI"] = (site_summary["EV_USD"] / site_summary["AC_USD"]).round(4)
    site_summary["SPI"] = (site_summary["EV_USD"] / site_summary["PV_USD"]).round(4)
    site_summary["EAC_USD"] = (site_summary["BAC_USD"] / site_summary["CPI"]).round(2)
    site_summary["VAC_USD"] = (site_summary["BAC_USD"] - site_summary["EAC_USD"]).round(2)
    site_summary["Est_Completion_Months"] = (PLANNED_DURATION_MONTHS / site_summary["SPI"]).round(2)
    site_summary["Est_Delay_Months"] = (site_summary["Est_Completion_Months"] - PLANNED_DURATION_MONTHS).round(2)

    # 3. Grant Holdback Reconciliation (15% holdback until CRF_Locked == "Yes")
    grant_rec = grants.copy()
    grant_rec["Holdback_15Pct_USD"] = (grant_rec["Gross_Earned_USD"] * HOLDBACK_RATE).round(2)
    grant_rec["Base_Payable_85Pct_USD"] = (grant_rec["Gross_Earned_USD"] - grant_rec["Holdback_15Pct_USD"]).round(2)
    grant_rec["Holdback_Released_USD"] = np.where(
        grant_rec["CRF_Locked"] == "Yes",
        grant_rec["Holdback_15Pct_USD"],
        0.0,
    ).round(2)
    grant_rec["Holdback_Retained_USD"] = (grant_rec["Holdback_15Pct_USD"] - grant_rec["Holdback_Released_USD"]).round(2)
    grant_rec["Net_Disbursed_USD"] = (grant_rec["Base_Payable_85Pct_USD"] + grant_rec["Holdback_Released_USD"]).round(2)

    # 4. Regional EVM & Funnel Summary
    reg_grants = (
        grant_rec.groupby("Region", as_index=False)
        .agg(
            Gross_Grants_USD=("Gross_Earned_USD", "sum"),
            Holdback_15Pct_USD=("Holdback_15Pct_USD", "sum"),
            Holdback_Released_USD=("Holdback_Released_USD", "sum"),
            Holdback_Retained_USD=("Holdback_Retained_USD", "sum"),
            Net_Disbursed_USD=("Net_Disbursed_USD", "sum"),
        )
    )

    regional = (
        site_summary.groupby("Region", as_index=False)
        .agg(
            Sites=("Site_ID", "count"),
            Countries=("Country", "nunique"),
            Screened=("Screened", "sum"),
            Eligible=("Eligible", "sum"),
            Randomized=("Randomized", "sum"),
            Completed=("Completed", "sum"),
            Protocol_Deviations=("Protocol_Deviations", "sum"),
            Outlier_Sites=("Outlier_Flag", lambda x: int((x == "OUTLIER").sum())),
            BAC_USD=("BAC_USD", "sum"),
            PV_USD=("PV_USD", "sum"),
            EV_USD=("EV_USD", "sum"),
            AC_USD=("AC_USD", "sum"),
        )
    )
    regional["Screen_Failure_Rate"] = (regional["Screened"] - regional["Eligible"]) / regional["Screened"]
    regional["Protocol_Deviation_Rate"] = regional["Protocol_Deviations"] / regional["Screened"]
    regional["CPI"] = (regional["EV_USD"] / regional["AC_USD"]).round(4)
    regional["SPI"] = (regional["EV_USD"] / regional["PV_USD"]).round(4)
    regional["EAC_USD"] = (regional["BAC_USD"] / regional["CPI"]).round(2)
    regional["VAC_USD"] = (regional["BAC_USD"] - regional["EAC_USD"]).round(2)
    regional["Est_Completion_Months"] = (PLANNED_DURATION_MONTHS / regional["SPI"]).round(2)
    regional["Est_Delay_Months"] = (regional["Est_Completion_Months"] - PLANNED_DURATION_MONTHS).round(2)
    regional = regional.merge(reg_grants, on="Region")

    # Order regions consistently
    region_order = {"NA": 0, "EU": 1, "APAC": 2, "LATAM": 3}
    regional["_order"] = regional["Region"].map(region_order)
    regional = regional.sort_values("_order").drop(columns=["_order"]).reset_index(drop=True)

    # 5. Monthly Portfolio S-Curve
    monthly_curve = (
        evm.groupby(["Period_Num", "Period_Label"], as_index=False)
        .agg(PV_USD=("PV_USD", "sum"), EV_USD=("EV_USD", "sum"), AC_USD=("AC_USD", "sum"))
        .sort_values("Period_Num")
        .reset_index(drop=True)
    )
    monthly_curve["Cum_PV_USD"] = monthly_curve["PV_USD"].cumsum().round(2)
    monthly_curve["Cum_EV_USD"] = monthly_curve["EV_USD"].cumsum().round(2)
    monthly_curve["Cum_AC_USD"] = monthly_curve["AC_USD"].cumsum().round(2)
    monthly_curve["Cum_CPI"] = (monthly_curve["Cum_EV_USD"] / monthly_curve["Cum_AC_USD"]).round(4)
    monthly_curve["Cum_SPI"] = (monthly_curve["Cum_EV_USD"] / monthly_curve["Cum_PV_USD"]).round(4)

    # 6. Portfolio Executive KPIs
    tot_bac = round(float(site_summary["BAC_USD"].sum()), 2)
    tot_pv = round(float(site_summary["PV_USD"].sum()), 2)
    tot_ev = round(float(site_summary["EV_USD"].sum()), 2)
    tot_ac = round(float(site_summary["AC_USD"].sum()), 2)
    port_cpi = round(_safe_div(tot_ev, tot_ac), 4)
    port_spi = round(_safe_div(tot_ev, tot_pv), 4)
    port_eac = round(_safe_div(tot_bac, port_cpi), 2)
    port_vac = round(tot_bac - port_eac, 2)
    port_est_months = round(_safe_div(PLANNED_DURATION_MONTHS, port_spi), 2)
    port_delay_months = round(port_est_months - PLANNED_DURATION_MONTHS, 2)

    tot_screened = int(site_summary["Screened"].sum())
    tot_eligible = int(site_summary["Eligible"].sum())
    tot_randomized = int(site_summary["Randomized"].sum())
    tot_completed = int(site_summary["Completed"].sum())
    tot_pd = int(site_summary["Protocol_Deviations"].sum())

    tot_gross_grant = round(float(grant_rec["Gross_Earned_USD"].sum()), 2)
    tot_base_grant = round(float(grant_rec["Base_Payable_85Pct_USD"].sum()), 2)
    tot_holdback_15 = round(float(grant_rec["Holdback_15Pct_USD"].sum()), 2)
    tot_released = round(float(grant_rec["Holdback_Released_USD"].sum()), 2)
    tot_retained = round(float(grant_rec["Holdback_Retained_USD"].sum()), 2)
    tot_disbursed = round(float(grant_rec["Net_Disbursed_USD"].sum()), 2)

    outliers_df = site_summary[site_summary["Outlier_Flag"] == "OUTLIER"][
        ["Site_ID", "Region", "Country", "Screen_Failure_Rate", "SF_Z_Score", "Protocol_Deviation_Rate", "PD_Z_Score", "Outlier_Reason"]
    ].sort_values("Site_ID")

    portfolio_kpis = {
        "source_mode": datasets.source_mode,
        "total_sites": int(len(site_summary)),
        "total_countries": int(site_summary["Country"].nunique()),
        "total_regions": int(site_summary["Region"].nunique()),
        "reporting_months": int(monthly_curve["Period_Num"].nunique()),
        "planned_duration_months": PLANNED_DURATION_MONTHS,
        "funnel": {
            "screened": tot_screened,
            "eligible": tot_eligible,
            "randomized": tot_randomized,
            "completed": tot_completed,
            "screen_failures": tot_screened - tot_eligible,
            "screen_failure_rate": round(_safe_div(tot_screened - tot_eligible, tot_screened), 4),
            "randomization_yield": round(_safe_div(tot_randomized, tot_screened), 4),
            "completion_rate_from_randomized": round(_safe_div(tot_completed, tot_randomized), 4),
            "protocol_deviations": tot_pd,
            "protocol_deviation_rate": round(_safe_div(tot_pd, tot_screened), 4),
            "outlier_site_count": int(len(outliers_df)),
            "outlier_sites": outliers_df.to_dict("records"),
        },
        "evm": {
            "bac_usd": tot_bac,
            "pv_usd": tot_pv,
            "ev_usd": tot_ev,
            "ac_usd": tot_ac,
            "cpi": port_cpi,
            "spi": port_spi,
            "eac_usd": port_eac,
            "vac_usd": port_vac,
            "est_completion_months": port_est_months,
            "est_delay_months": port_delay_months,
        },
        "grants": {
            "holdback_rate": HOLDBACK_RATE,
            "gross_earned_usd": tot_gross_grant,
            "base_payable_85pct_usd": tot_base_grant,
            "holdback_15pct_reserve_usd": tot_holdback_15,
            "holdback_released_usd": tot_released,
            "holdback_retained_usd": tot_retained,
            "net_disbursed_usd": tot_disbursed,
            "crf_locked_tranches": int((grant_rec["CRF_Locked"] == "Yes").sum()),
            "total_tranches": int(len(grant_rec)),
        },
        "regional_breakdown": regional.to_dict("records"),
    }

    return TrialAnalyticsResult(
        site_summary=site_summary,
        regional_summary=regional,
        monthly_curve=monthly_curve,
        grant_reconciliation=grant_rec,
        portfolio_kpis=portfolio_kpis,
    )
