# Clinical Trial Site Enrollment, Protocol Deviation & CRO Budget EVM Tracker

**Live Streamlit App:** [https://pritampalit-official-clinical-trial-enrollment-evm-t-app-eug935.streamlit.app/](https://pritampalit-official-clinical-trial-enrollment-evm-t-app-eug935.streamlit.app/)

End-to-end Phase III clinical operations analytics, Earned Value Management (EVM), Z-score site quality surveillance, and automated investigator grant holdback reconciliation across **60 hospital trial sites**, **12 countries**, **4 clinical regions** (`NA`, `EU`, `APAC`, `LATAM`), and **18 monthly reporting periods** (`4,800` patient screening records, `seed=42`).

## Key Verified Results (M01–M18 Portfolio Readout)

| Metric | Verified Value |
| :--- | :--- |
| **Trial Footprint** | `60` sites \| `12` countries \| `4` regions \| `18` reporting months (`24`-mo baseline) |
| **Screening Funnel** | `4,800` Screened → `3,733` Eligible (`77.8%`) → `3,289` Randomized (`68.52%`) → `2,792` Completed (`84.89%` of randomized) |
| **Quality Outliers (`Z >= 2.0`)** | `4` flagged sites (`SITE-014`, `SITE-027`, `SITE-041`, `SITE-049`) |
| **Portfolio BAC / PV / EV / AC** | `$36,243,219.36` / `$28,269,711.10` / `$25,871,924.27` / `$27,801,271.65` |
| **Portfolio CPI / SPI** | **CPI `0.9306`** \| **SPI `0.9152`** |
| **Estimate at Completion (EAC)** | **`$38,946,077.11`** (`VAC: -$2,702,857.75`) |
| **Est. Completion Horizon** | `26.22` months (**`+2.22` months** delay vs `24`-month plan) |
| **Gross Investigator Grants** | `$15,005,716.10` (`180` milestone tranches; `155` CRF locked) |
| **15% CRF Holdback Reserve** | `$2,250,857.46` total → **`$1,953,309.94` Released** \| **`$297,547.52` Retained** |
| **Net Grants Disbursed** | **`$14,708,168.58`** |

### Regional EVM Breakdown

| Region | Sites | Screened | Randomized | Outliers | BAC (USD) | EV (USD) | AC (USD) | CPI | SPI | EAC (USD) | Est. Delay |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **NA** | 18 | 1,424 | 995 | 1 | `$13,696,884.54` | `$10,831,450.42` | `$11,423,126.53` | `0.9482` | `1.0138` | `$14,445,142.94` | `-0.33` mo |
| **EU** | 18 | 1,509 | 1,090 | 1 | `$11,088,779.41` | `$7,494,797.43` | `$8,267,896.25` | `0.9065` | `0.8665` | `$12,232,520.03` | `+3.70` mo |
| **APAC** | 12 | 904 | 600 | 1 | `$6,273,427.87` | `$4,484,912.42` | `$4,422,907.39` | `1.0140` | `0.9165` | `$6,186,812.50` | `+2.19` mo |
| **LATAM** | 12 | 963 | 604 | 1 | `$5,184,127.54` | `$3,060,764.00` | `$3,687,341.48` | `0.8301` | `0.7569` | `$6,245,184.36` | `+7.71` mo |

### Flagged Site Quality Outliers (`Z >= 2.0`)

- **`SITE-014` (`NA` — Canada)**: Screen Failure Rate `52.17%` (`SF_Z_Score = 3.417`) — *High Screen-Fail*
- **`SITE-027` (`EU` — United Kingdom)**: Protocol Deviation Rate `37.50%` (`PD_Z_Score = 4.817`) — *High Protocol-Dev*
- **`SITE-041` (`APAC` — South Korea)**: Protocol Deviation Rate `36.62%` (`PD_Z_Score = 4.678`) — *High Protocol-Dev*
- **`SITE-049` (`LATAM` — Brazil)**: Screen Failure Rate `64.77%` (`SF_Z_Score = 4.846`) — *High Screen-Fail*

## Visual Readouts

![Regional CRO Earned Value Performance](images/regional_evm_performance.png)
![Site Screening Funnel and Z-Score Outliers](images/site_funnel_outliers.png)
![18-Month Portfolio EVM S-Curve](images/evm_s_curve_trend.png)
![Regional Investigator Grant Holdback Reconciliation](images/grant_holdback_reconciliation.png)

## Architecture & Deliverables

- `trialkit/data_loader.py` — Auto-loads CSVs from `data/raw/` if present, otherwise deterministically generates 60 sites, 4,800 patient screening records, 18-month EVM curves, and 180 investigator milestone grant tranches (`seed=42`).
- `trialkit/analytics.py` — Computes screening funnel conservation, `Z >= 2.0` outlier detection, site/regional/portfolio EVM (`PV`, `EV`, `AC`, `CPI`, `SPI`, `EAC`, `VAC`, `Est_Delay_Months`), and `15%` CRF holdback release math.
- `trialkit/excel_builder.py` → `excel/Clinical_Trial_EVM_Tracker.xlsx` — 4-tab OpenPyXL workbook (`Executive_EVM_Dashboard`, `Site_Enrollment_Funnel`, `Regional_Gantt_Schedule`, `Grant_Holdback_Reconciliation`) using live formulas (`=SUMIFS`, `=IF`, `CPI=EV/AC`, `SPI=EV/PV`, `EAC=BAC/CPI`, `=IF(CRF_Locked="Yes",Gross*0.15,0)`), conditional formatting, frozen panes, and auto-fitted columns.
- `powerquery/clinical_site_funnel.m` — Power Query M transformation script for Power BI / Excel ingestion.
- `app.py` — Interactive Streamlit Clinical Operations & CRO EVM Dashboard.
- `tests/test_trial_evm.py` — Pytest suite verifying funnel conservation, Z-score outlier flagging, exact EVM math, CRF holdback logic, and OpenPyXL workbook formulas (`6 passed`).

## Quickstart

```bash
python -m venv .venv
.venv\Scripts\activate      # Windows
pip install -r requirements.txt

# Run full pipeline (data -> Excel -> charts -> JSON snapshot)
python -m trialkit.pipeline

# Run automated test suite
pytest -v

# Launch interactive Streamlit Clinical Ops UI
streamlit run app.py
```
