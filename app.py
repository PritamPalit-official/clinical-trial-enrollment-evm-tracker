"""Interactive Streamlit Clinical Operations & CRO Earned Value Management Dashboard."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from trialkit.analytics import HOLDBACK_RATE, compute_trial_analytics
from trialkit.data_loader import PLANNED_DURATION_MONTHS, load_trial_data

st.set_page_config(
    page_title="Phase III Clinical Trial Enrollment & CRO EVM Tracker",
    page_icon="🏥",
    layout="wide",
)


@st.cache_data
def _load_analytics():
    datasets = load_trial_data("data/raw")
    return compute_trial_analytics(datasets)


res = _load_analytics()
kpis = res.portfolio_kpis
site_df = res.site_summary.copy()
reg_df = res.regional_summary.copy()
curve_df = res.monthly_curve.copy()
grant_df = res.grant_reconciliation.copy()

st.title("🏥 Phase III Clinical Trial Enrollment, Protocol Deviation & CRO EVM Tracker")
st.caption(
    f"Monitoring {kpis['total_sites']} Hospital Sites across {kpis['total_countries']} Countries "
    f"& {kpis['total_regions']} Regions over {kpis['reporting_months']} Monthly Periods (Planned: {PLANNED_DURATION_MONTHS} Mo)"
)

# Sidebar Filters
st.sidebar.header("Clinical Ops Filters")
selected_regions = st.sidebar.multiselect(
    "Clinical Regions",
    options=["NA", "EU", "APAC", "LATAM"],
    default=["NA", "EU", "APAC", "LATAM"],
)
outlier_only = st.sidebar.checkbox("Show Only Z >= 2.0 Outlier Sites", value=False)
crf_filter = st.sidebar.multiselect(
    "Grant CRF Lock Status",
    options=["Yes", "No"],
    default=["Yes", "No"],
)

f_sites = site_df[site_df["Region"].isin(selected_regions)].copy()
if outlier_only:
    f_sites = f_sites[f_sites["Outlier_Flag"] == "OUTLIER"]

f_grants = grant_df[grant_df["Region"].isin(selected_regions) & grant_df["CRF_Locked"].isin(crf_filter)].copy()

# Dynamic Filtered KPIs
tot_ev = f_sites["EV_USD"].sum()
tot_ac = f_sites["AC_USD"].sum()
tot_pv = f_sites["PV_USD"].sum()
tot_bac = f_sites["BAC_USD"].sum()
cpi = tot_ev / tot_ac if tot_ac > 0 else 0.0
spi = tot_ev / tot_pv if tot_pv > 0 else 0.0
eac = tot_bac / cpi if cpi > 0 else 0.0
delay_mo = (PLANNED_DURATION_MONTHS / spi - PLANNED_DURATION_MONTHS) if spi > 0 else 0.0

c1, c2, c3, c4, c5, c6 = st.columns(6)
c1.metric("Active Sites", f"{len(f_sites)}")
c2.metric("Screened -> Randomized", f"{int(f_sites['Screened'].sum()):,} -> {int(f_sites['Randomized'].sum()):,}")
c3.metric("CPI (EV / AC)", f"{cpi:.3f}", delta=f"{cpi - 1.0:+.3f} vs 1.00")
c4.metric("SPI (EV / PV)", f"{spi:.3f}", delta=f"{delay_mo:+.2f} mo delay", delta_color="inverse")
c5.metric("Estimate at Completion", f"${eac / 1e6:.2f}M", delta=f"BAC ${tot_bac / 1e6:.2f}M")
c6.metric(
    "15% Holdback Released",
    f"${f_grants['Holdback_Released_USD'].sum() / 1e6:.2f}M",
    delta=f"Retained ${f_grants['Holdback_Retained_USD'].sum() / 1e6:.2f}M",
)

tab1, tab2, tab3 = st.tabs(["📊 EVM & S-Curve", "🔬 Site Funnel & Outliers", "💰 15% CRF Grant Holdback"])

with tab1:
    col_l, col_r = st.columns(2)
    with col_l:
        fig_scurve = go.Figure()
        fig_scurve.add_trace(go.Scatter(x=curve_df["Period_Label"], y=curve_df["Cum_PV_USD"], name="Planned Value (PV)", line=dict(color="#64748B", width=2.5)))
        fig_scurve.add_trace(go.Scatter(x=curve_df["Period_Label"], y=curve_df["Cum_EV_USD"], name="Earned Value (EV)", line=dict(color="#2563EB", width=3)))
        fig_scurve.add_trace(go.Scatter(x=curve_df["Period_Label"], y=curve_df["Cum_AC_USD"], name="Actual Cost (AC)", line=dict(color="#DC2626", width=2.5)))
        fig_scurve.update_layout(title="Portfolio 18-Month Cumulative EVM S-Curve", yaxis_title="USD ($)", height=400)
        st.plotly_chart(fig_scurve, use_container_width=True)

    with col_r:
        f_reg = reg_df[reg_df["Region"].isin(selected_regions)]
        fig_reg = px.bar(
            f_reg,
            x="Region",
            y=["CPI", "SPI"],
            barmode="group",
            title="Regional Cost (CPI) & Schedule (SPI) Performance Indices",
            height=400,
        )
        fig_reg.add_hline(y=1.0, line_dash="dash", line_color="red")
        st.plotly_chart(fig_reg, use_container_width=True)

    st.subheader("Regional EVM Summary")
    st.dataframe(
        reg_df[reg_df["Region"].isin(selected_regions)][
            ["Region", "Sites", "Screened", "Randomized", "Outlier_Sites", "BAC_USD", "PV_USD", "EV_USD", "AC_USD", "CPI", "SPI", "EAC_USD", "Est_Delay_Months"]
        ],
        use_container_width=True,
    )

with tab2:
    fig_scatter = px.scatter(
        f_sites,
        x="Screen_Failure_Rate",
        y="Protocol_Deviation_Rate",
        color="Outlier_Flag",
        size="Screened",
        hover_data=["Site_ID", "Country", "Region", "SF_Z_Score", "PD_Z_Score", "CPI", "SPI"],
        color_discrete_map={"NORMAL": "#2563EB", "OUTLIER": "#DC2626"},
        title="Site Quality Surveillance: Screen Failure Rate vs Protocol Deviation Rate (Z >= 2.0)",
        height=430,
    )
    fig_scatter.update_xaxes(tickformat=".1%")
    fig_scatter.update_yaxes(tickformat=".1%")
    st.plotly_chart(fig_scatter, use_container_width=True)

    st.subheader("Site-Level Screening Funnel & Outlier Audit Table")
    st.dataframe(
        f_sites[
            ["Site_ID", "Site_Name", "Region", "Country", "Screened", "Eligible", "Randomized", "Completed", "Screen_Failure_Rate", "SF_Z_Score", "Protocol_Deviation_Rate", "PD_Z_Score", "Outlier_Flag", "Outlier_Reason", "CPI", "SPI"]
        ].sort_values(["Outlier_Flag", "SF_Z_Score"], ascending=[False, False]),
        use_container_width=True,
    )

with tab3:
    st.info(
        f"Contractual Policy: {int(HOLDBACK_RATE * 100)}% of Gross Investigator Milestone Grants is held in reserve "
        "until verified Case Report Form (CRF) database lock (`CRF_Locked == 'Yes'`)."
    )
    g_reg = f_grants.groupby("Region", as_index=False).agg(
        Gross_Earned_USD=("Gross_Earned_USD", "sum"),
        Base_Payable_85Pct_USD=("Base_Payable_85Pct_USD", "sum"),
        Holdback_Released_USD=("Holdback_Released_USD", "sum"),
        Holdback_Retained_USD=("Holdback_Retained_USD", "sum"),
        Net_Disbursed_USD=("Net_Disbursed_USD", "sum"),
    )
    fig_g = px.bar(
        g_reg,
        x="Region",
        y=["Base_Payable_85Pct_USD", "Holdback_Released_USD", "Holdback_Retained_USD"],
        title="Regional Investigator Grant Reconciliation Breakdown",
        barmode="stack",
        height=390,
    )
    st.plotly_chart(fig_g, use_container_width=True)
    st.dataframe(f_grants, use_container_width=True)
