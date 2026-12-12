"""Pytest verification suite for Clinical Trial Funnel Conservation, EVM Math, CRF Holdback, and Excel Workbook."""

from __future__ import annotations

from pathlib import Path

import openpyxl
import pytest

from trialkit.analytics import HOLDBACK_RATE, OUTLIER_Z_THRESHOLD, compute_trial_analytics
from trialkit.data_loader import (
    HIGH_PD_OUTLIER_SITES,
    HIGH_SF_OUTLIER_SITES,
    PLANNED_DURATION_MONTHS,
    generate_synthetic_trial_data,
)
from trialkit.excel_builder import build_excel_workbook


@pytest.fixture(scope="module")
def trial_bundle():
    datasets = generate_synthetic_trial_data(seed=42)
    analytics = compute_trial_analytics(datasets)
    return datasets, analytics


def test_dataset_dimensions_and_determinism(trial_bundle):
    datasets, analytics = trial_bundle
    assert len(datasets.sites) == 60
    assert datasets.sites["Country"].nunique() == 12
    assert set(datasets.sites["Region"].unique()) == {"NA", "EU", "APAC", "LATAM"}
    assert datasets.monthly_evm["Period_Num"].nunique() == 18
    assert len(datasets.patient_screening) == 4800

    # Determinism check
    datasets_2 = generate_synthetic_trial_data(seed=42)
    assert datasets.patient_screening.equals(datasets_2.patient_screening)
    assert datasets.monthly_evm.equals(datasets_2.monthly_evm)


def test_site_funnel_conversion_conservation(trial_bundle):
    datasets, analytics = trial_bundle
    sites = analytics.site_summary
    reg = analytics.regional_summary
    funnel = analytics.portfolio_kpis["funnel"]

    # Monotonic conservation at every site: Screened >= Eligible >= Randomized >= Completed >= 0
    assert (sites["Screened"] >= sites["Eligible"]).all()
    assert (sites["Eligible"] >= sites["Randomized"]).all()
    assert (sites["Randomized"] >= sites["Completed"]).all()
    assert (sites["Completed"] >= 0).all()
    assert (sites["Screen_Failures"] == (sites["Screened"] - sites["Eligible"])).all()

    # Exact portfolio & regional conservation
    assert int(sites["Screened"].sum()) == int(reg["Screened"].sum()) == funnel["screened"] == 4800
    assert int(sites["Eligible"].sum()) == int(reg["Eligible"].sum()) == funnel["eligible"]
    assert int(sites["Randomized"].sum()) == int(reg["Randomized"].sum()) == funnel["randomized"]
    assert int(sites["Completed"].sum()) == int(reg["Completed"].sum()) == funnel["completed"]


def test_z_score_outlier_detection(trial_bundle):
    _, analytics = trial_bundle
    sites = analytics.site_summary
    flagged = set(sites.loc[sites["Outlier_Flag"] == "OUTLIER", "Site_ID"])

    # Every planted outlier site must exceed Z >= 2.0 on its respective metric
    for s_id in HIGH_SF_OUTLIER_SITES:
        row = sites.loc[sites["Site_ID"] == s_id].iloc[0]
        assert row["SF_Z_Score"] >= OUTLIER_Z_THRESHOLD
        assert s_id in flagged

    for s_id in HIGH_PD_OUTLIER_SITES:
        row = sites.loc[sites["Site_ID"] == s_id].iloc[0]
        assert row["PD_Z_Score"] >= OUTLIER_Z_THRESHOLD
        assert s_id in flagged


def test_exact_evm_cpi_spi_eac_math(trial_bundle):
    _, analytics = trial_bundle
    evm = analytics.portfolio_kpis["evm"]

    # Exact portfolio EVM equations
    expected_cpi = round(evm["ev_usd"] / evm["ac_usd"], 4)
    expected_spi = round(evm["ev_usd"] / evm["pv_usd"], 4)
    expected_eac = round(evm["bac_usd"] / expected_cpi, 2)
    expected_delay = round((PLANNED_DURATION_MONTHS / expected_spi) - PLANNED_DURATION_MONTHS, 2)

    assert evm["cpi"] == pytest.approx(expected_cpi, abs=1e-4)
    assert evm["spi"] == pytest.approx(expected_spi, abs=1e-4)
    assert evm["eac_usd"] == pytest.approx(expected_eac, abs=0.02)
    assert evm["est_delay_months"] == pytest.approx(expected_delay, abs=0.02)

    # Exact regional EVM equations
    for _, row in analytics.regional_summary.iterrows():
        assert row["CPI"] == pytest.approx(row["EV_USD"] / row["AC_USD"], abs=1e-3)
        assert row["SPI"] == pytest.approx(row["EV_USD"] / row["PV_USD"], abs=1e-3)
        assert row["EAC_USD"] == pytest.approx(row["BAC_USD"] / row["CPI"], abs=1.0)


def test_crf_holdback_release_logic(trial_bundle):
    _, analytics = trial_bundle
    grants = analytics.grant_reconciliation
    summary = analytics.portfolio_kpis["grants"]

    locked = grants[grants["CRF_Locked"] == "Yes"]
    unlocked = grants[grants["CRF_Locked"] == "No"]
    assert len(locked) > 0 and len(unlocked) > 0

    # 15% holdback released iff CRF_Locked == "Yes"
    assert (locked["Holdback_Released_USD"] == (locked["Gross_Earned_USD"] * HOLDBACK_RATE).round(2)).all()
    assert (unlocked["Holdback_Released_USD"] == 0.0).all()
    assert (unlocked["Holdback_Retained_USD"] == unlocked["Holdback_15Pct_USD"]).all()

    # Exact accounting identity: Base + Holdback_15Pct == Gross; Net_Disbursed + Retained == Gross
    assert ((grants["Base_Payable_85Pct_USD"] + grants["Holdback_15Pct_USD"] - grants["Gross_Earned_USD"]).abs() < 0.02).all()
    assert ((grants["Net_Disbursed_USD"] + grants["Holdback_Retained_USD"] - grants["Gross_Earned_USD"]).abs() < 0.02).all()
    assert summary["net_disbursed_usd"] + summary["holdback_retained_usd"] == pytest.approx(summary["gross_earned_usd"], abs=0.5)


def test_openpyxl_workbook_tabs_and_live_formulas(trial_bundle, tmp_path: Path):
    _, analytics = trial_bundle
    wb_path = build_excel_workbook(analytics, output_path=tmp_path / "test_evm.xlsx")
    assert wb_path.exists()

    wb = openpyxl.load_workbook(wb_path, data_only=False)
    expected_tabs = [
        "Executive_EVM_Dashboard",
        "Site_Enrollment_Funnel",
        "Regional_Gantt_Schedule",
        "Grant_Holdback_Reconciliation",
    ]
    assert wb.sheetnames == expected_tabs

    # Verify Executive Dashboard live cross-sheet formulas
    dash = wb["Executive_EVM_Dashboard"]
    assert dash.freeze_panes == "B10"
    assert str(dash["C10"].value).startswith("=SUMIFS(Site_Enrollment_Funnel!")
    assert str(dash["J10"].value) == "=IF(I10>0,H10/I10,0)"
    assert str(dash["K10"].value) == "=IF(G10>0,H10/G10,0)"
    assert str(dash["L10"].value) == "=IF(J10>0,F10/J10,0)"
    assert str(dash["O10"].value).startswith("=SUMIFS(Grant_Holdback_Reconciliation!")

    # Verify Grant Holdback live CRF_Locked = "Yes" formula
    grant_ws = wb["Grant_Holdback_Reconciliation"]
    assert grant_ws.freeze_panes == "C5"
    assert str(grant_ws["J5"].value) == "=I5*0.85"
    assert str(grant_ws["K5"].value) == "=I5*0.15"
    assert str(grant_ws["L5"].value) == '=IF(H5="Yes",I5*0.15,0)'
    assert str(grant_ws["M5"].value) == "=K5-L5"
    assert str(grant_ws["N5"].value) == "=J5+L5"

    # Verify Site Funnel live Z>=2.0 outlier & CPI/SPI/EAC formulas
    site_ws = wb["Site_Enrollment_Funnel"]
    assert site_ws.freeze_panes == "E5"
    assert str(site_ws["U5"].value) == "=IF(T5>0,S5/T5,0)"
    assert str(site_ws["V5"].value) == "=IF(R5>0,S5/R5,0)"
    assert str(site_ws["W5"].value) == "=IF(U5>0,Q5/U5,0)"
    assert str(site_ws["Y5"].value) == '=IF(OR(M5>=2,P5>=2),"OUTLIER","NORMAL")'
