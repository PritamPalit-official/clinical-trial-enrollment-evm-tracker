"""Deterministic generator and CSV auto-loader for Phase III clinical trial datasets."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Tuple

import numpy as np
import pandas as pd

SEED = 42
PLANNED_DURATION_MONTHS = 24
REPORTING_MONTHS = 18
TARGET_SCREENED_PATIENTS = 4800

REGION_COUNTRY_ALLOCATION: Dict[str, Dict[str, int]] = {
    "NA": {"United States": 10, "Canada": 4, "Mexico": 4},
    "EU": {"Germany": 6, "United Kingdom": 6, "France": 6},
    "APAC": {"Japan": 4, "South Korea": 4, "Australia": 4},
    "LATAM": {"Brazil": 4, "Argentina": 4, "Chile": 4},
}

# Planted outlier sites for screen failure and protocol deviation Z >= 2.0 detection
HIGH_SF_OUTLIER_SITES = {"SITE-014", "SITE-049"}
HIGH_PD_OUTLIER_SITES = {"SITE-027", "SITE-041"}

# Regional EVM baseline multipliers (SPI target, CPI target)
REGIONAL_EVM_PROFILE: Dict[str, Tuple[float, float]] = {
    "NA": (1.02, 0.96),
    "EU": (0.89, 0.91),
    "APAC": (0.94, 1.03),
    "LATAM": (0.78, 0.83),
}

HOSPITAL_PREFIXES = [
    "St. Jude Medical Center",
    "University Clinical Institute",
    "Metro General Hospital",
    "National Oncology Research Hub",
    "Pacific Rim Clinical Center",
    "Royal Memorial Hospital",
    "Central Academic Medical",
    "Mercy Regional Research",
    "Beacon Health Clinical",
    "Mount Sinai Affiliate",
    "Charite Partner Clinic",
    "Sao Paulo Clinical Unit",
]


@dataclass
class TrialDatasets:
    """Container for raw clinical trial operational tables."""

    sites: pd.DataFrame
    patient_screening: pd.DataFrame
    monthly_evm: pd.DataFrame
    grant_ledger: pd.DataFrame
    source_mode: str


def _month_labels(n_months: int = REPORTING_MONTHS) -> list[str]:
    """Generate M01..M18 labels paired with YYYY-MM reporting dates."""
    dates = pd.date_range("2025-01-01", periods=n_months, freq="MS")
    return [f"M{i + 1:02d} ({d.strftime('%Y-%m')})" for i, d in enumerate(dates)]


def generate_synthetic_trial_data(seed: int = SEED) -> TrialDatasets:
    """Deterministically generate 60 Phase III sites, ~4,800 screenings, 18-month EVM, and grant ledgers."""
    rng = np.random.default_rng(seed)

    # 1. Generate 60 Phase III hospital sites across 12 countries and 4 regions
    site_rows = []
    site_idx = 1
    for region, countries in REGION_COUNTRY_ALLOCATION.items():
        for country, n_sites in countries.items():
            for j in range(n_sites):
                site_id = f"SITE-{site_idx:03d}"
                prefix = HOSPITAL_PREFIXES[(site_idx - 1) % len(HOSPITAL_PREFIXES)]
                site_name = f"{prefix} - {country[:3].upper()}{j + 1}"
                target_enrollment = int(rng.integers(42, 66))
                # BAC scales with target enrollment and region cost index
                cost_factor = {"NA": 13500, "EU": 11500, "APAC": 10200, "LATAM": 8800}[region]
                bac_usd = round(float(target_enrollment * cost_factor * rng.uniform(0.94, 1.06)), 2)
                crf_site_locked = "Yes" if (region in ("NA", "APAC") and rng.random() < 0.72) or (rng.random() < 0.42) else "No"
                site_rows.append(
                    {
                        "Site_ID": site_id,
                        "Site_Name": site_name,
                        "Region": region,
                        "Country": country,
                        "Target_Randomized": target_enrollment,
                        "BAC_USD": bac_usd,
                        "Site_CRF_Locked": crf_site_locked,
                        "Principal_Investigator": f"Dr. PI_{site_idx:03d}",
                    }
                )
                site_idx += 1

    sites_df = pd.DataFrame(site_rows)

    # 2. Generate exactly 4,800 patient screening records distributed across the 60 sites & 18 months
    raw_weights = rng.uniform(0.75, 1.35, size=len(sites_df))
    counts = np.floor(raw_weights / raw_weights.sum() * TARGET_SCREENED_PATIENTS).astype(int)
    diff = TARGET_SCREENED_PATIENTS - int(counts.sum())
    for k in range(diff):
        counts[k % len(counts)] += 1

    months = _month_labels(REPORTING_MONTHS)
    month_weights = np.linspace(0.65, 1.35, REPORTING_MONTHS)
    month_weights = month_weights / month_weights.sum()

    patient_rows = []
    patient_counter = 1
    for s_row, n_screened in zip(sites_df.to_dict("records"), counts):
        site_id = s_row["Site_ID"]
        region = s_row["Region"]

        # Base funnel probabilities
        if site_id in HIGH_SF_OUTLIER_SITES:
            p_eligible = float(rng.uniform(0.36, 0.42))  # ~60% screen failure rate
        else:
            p_eligible = float(rng.uniform(0.74, 0.84))  # ~21% baseline screen failure

        p_rand_given_elig = float(rng.uniform(0.84, 0.92))
        if region == "LATAM":
            p_comp_given_rand = float(rng.uniform(0.74, 0.82))
        elif region == "EU":
            p_comp_given_rand = float(rng.uniform(0.80, 0.88))
        else:
            p_comp_given_rand = float(rng.uniform(0.85, 0.93))

        if site_id in HIGH_PD_OUTLIER_SITES:
            p_pd = float(rng.uniform(0.26, 0.32))  # high protocol deviation outlier
        else:
            p_pd = float(rng.uniform(0.04, 0.08))

        assigned_months = rng.choice(len(months), size=int(n_screened), p=month_weights)
        for m_idx in assigned_months:
            eligible = int(rng.random() < p_eligible)
            randomized = int(eligible == 1 and (rng.random() < p_rand_given_elig))
            completed = int(randomized == 1 and (rng.random() < p_comp_given_rand))
            pd_flag = int(rng.random() < p_pd)
            crf_locked = "Yes" if (s_row["Site_CRF_Locked"] == "Yes" and completed == 1) else "No"

            patient_rows.append(
                {
                    "Patient_ID": f"PT-{patient_counter:05d}",
                    "Site_ID": site_id,
                    "Region": region,
                    "Country": s_row["Country"],
                    "Period_Num": int(m_idx + 1),
                    "Period_Label": months[m_idx],
                    "Screened": 1,
                    "Eligible": eligible,
                    "Randomized": randomized,
                    "Completed": completed,
                    "Protocol_Deviation": pd_flag,
                    "CRF_Locked": crf_locked,
                }
            )
            patient_counter += 1

    screening_df = pd.DataFrame(patient_rows)

    # 3. Generate 18-month Earned Value Management (PV, EV, AC) trajectories per site
    # S-curve cumulative planned fraction at M18 of a 24-month trial (~78% of BAC planned by M18)
    t_norm = np.arange(1, REPORTING_MONTHS + 1) / float(PLANNED_DURATION_MONTHS)
    # Smooth S-curve cumulative weight reaching ~0.78 at month 18
    s_cum = 1.0 / (1.0 + np.exp(-6.5 * (t_norm - 0.50)))
    s_cum = s_cum / (1.0 / (1.0 + np.exp(-6.5 * (1.0 - 0.50))))
    s_cum = s_cum * (0.78 / s_cum[-1])
    monthly_pv_share = np.diff(np.concatenate(([0.0], s_cum)))

    evm_rows = []
    for s_row in sites_df.to_dict("records"):
        site_id = s_row["Site_ID"]
        region = s_row["Region"]
        bac = s_row["BAC_USD"]
        base_spi, base_cpi = REGIONAL_EVM_PROFILE[region]

        # Penalize outlier sites slightly on cost/schedule
        site_spi_target = base_spi * float(rng.uniform(0.95, 1.05))
        site_cpi_target = base_cpi * float(rng.uniform(0.95, 1.05))
        if site_id in HIGH_SF_OUTLIER_SITES or site_id in HIGH_PD_OUTLIER_SITES:
            site_spi_target *= 0.90
            site_cpi_target *= 0.91

        for m_idx in range(REPORTING_MONTHS):
            pv_m = round(float(bac * monthly_pv_share[m_idx]), 2)
            # Progressive slip across later months for realism
            slip_factor = 1.0 - (0.04 * (m_idx / REPORTING_MONTHS)) if site_spi_target < 0.95 else 1.0
            ev_m = round(float(pv_m * site_spi_target * slip_factor * rng.uniform(0.97, 1.03)), 2)
            ac_m = round(float((ev_m / site_cpi_target) * rng.uniform(0.97, 1.03)), 2)
            evm_rows.append(
                {
                    "Site_ID": site_id,
                    "Region": region,
                    "Country": s_row["Country"],
                    "Period_Num": int(m_idx + 1),
                    "Period_Label": months[m_idx],
                    "PV_USD": pv_m,
                    "EV_USD": ev_m,
                    "AC_USD": ac_m,
                }
            )

    evm_df = pd.DataFrame(evm_rows)

    # 4. Generate Milestone-Triggered Investigator Grant Ledger (3 tranches per site = 180 rows)
    milestones = [
        ("MS1: Site Activation & First Patient Screened", "2025-03-15", 0.25, True),
        ("MS2: 50% Randomization Target Achieved", "2025-10-30", 0.40, True),
        ("MS3: Primary Endpoint & CRF Database Lock", "2026-06-15", 0.35, False),
    ]
    site_ev_totals = evm_df.groupby("Site_ID")["EV_USD"].sum().to_dict()

    grant_rows = []
    grant_idx = 1
    for s_row in sites_df.to_dict("records"):
        site_id = s_row["Site_ID"]
        # Direct investigator grants represent ~58% of site Earned Value
        site_total_grant_earned = round(float(site_ev_totals[site_id] * 0.58), 2)
        for ms_name, ms_date, share, always_locked in milestones:
            gross = round(float(site_total_grant_earned * share), 2)
            if always_locked:
                crf_locked = "Yes"
            else:
                crf_locked = s_row["Site_CRF_Locked"]
            grant_rows.append(
                {
                    "Grant_ID": f"GR-{grant_idx:04d}",
                    "Site_ID": site_id,
                    "Site_Name": s_row["Site_Name"],
                    "Region": s_row["Region"],
                    "Country": s_row["Country"],
                    "Milestone_Name": ms_name,
                    "Milestone_Date": ms_date,
                    "CRF_Locked": crf_locked,
                    "Gross_Earned_USD": gross,
                }
            )
            grant_idx += 1

    grant_df = pd.DataFrame(grant_rows)

    return TrialDatasets(
        sites=sites_df,
        patient_screening=screening_df,
        monthly_evm=evm_df,
        grant_ledger=grant_df,
        source_mode="synthetic_deterministic",
    )


def load_trial_data(raw_dir: Path | str = "data/raw", seed: int = SEED) -> TrialDatasets:
    """Auto-load CSVs from data/raw/ if all four expected files exist, else generate deterministically."""
    raw_path = Path(raw_dir)
    expected = {
        "sites": raw_path / "sites.csv",
        "patient_screening": raw_path / "patient_screening.csv",
        "monthly_evm": raw_path / "monthly_evm.csv",
        "grant_ledger": raw_path / "grant_ledger.csv",
    }
    if all(p.exists() for p in expected.values()):
        return TrialDatasets(
            sites=pd.read_csv(expected["sites"]),
            patient_screening=pd.read_csv(expected["patient_screening"]),
            monthly_evm=pd.read_csv(expected["monthly_evm"]),
            grant_ledger=pd.read_csv(expected["grant_ledger"]),
            source_mode="csv_raw",
        )
    return generate_synthetic_trial_data(seed=seed)
