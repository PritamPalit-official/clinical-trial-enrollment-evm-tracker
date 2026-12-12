"""High-resolution clinical trial EVM, funnel outlier, and grant holdback visualizations."""

from __future__ import annotations

from pathlib import Path
from typing import List

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from trialkit.analytics import TrialAnalyticsResult

plt.rcParams["text.parse_math"] = False
plt.rcParams["font.family"] = "DejaVu Sans"
plt.rcParams["axes.edgecolor"] = "#CBD5E0"
plt.rcParams["axes.linewidth"] = 0.8

PALETTE = {
    "navy": "#1B365D",
    "blue": "#2B6CB0",
    "teal": "#0D9488",
    "amber": "#D97706",
    "red": "#C53030",
    "slate": "#64748B",
    "light_bg": "#F8FAFC",
}


def _fmt_millions(val: float) -> str:
    return f"${val / 1e6:.2f}M"


def generate_all_charts(
    res: TrialAnalyticsResult,
    output_dir: Path | str = "images",
) -> List[Path]:
    """Generate all 4 clinical trial operations & CRO EVM PNG charts."""
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = [
        _plot_regional_evm(res, out_dir / "regional_evm_performance.png"),
        _plot_funnel_and_outliers(res, out_dir / "site_funnel_outliers.png"),
        _plot_evm_scurve(res, out_dir / "evm_s_curve_trend.png"),
        _plot_grant_holdback(res, out_dir / "grant_holdback_reconciliation.png"),
    ]
    return paths


def _plot_regional_evm(res: TrialAnalyticsResult, path: Path) -> Path:
    reg = res.regional_summary.copy()
    regions = reg["Region"].tolist()
    x = np.arange(len(regions))
    width = 0.24

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(15.0, 6.0), dpi=180)
    fig.patch.set_facecolor("white")

    # Left: Regional PV vs EV vs AC ($M)
    b1 = ax1.bar(x - width, reg["PV_USD"] / 1e6, width, label="Planned Value (PV)", color="#94A3B8")
    b2 = ax1.bar(x, reg["EV_USD"] / 1e6, width, label="Earned Value (EV)", color=PALETTE["blue"])
    b3 = ax1.bar(x + width, reg["AC_USD"] / 1e6, width, label="Actual Cost (AC)", color=PALETTE["amber"])

    for bars in (b1, b2, b3):
        for bar in bars:
            h = bar.get_height()
            ax1.annotate(
                f"${h:.1f}M",
                xy=(bar.get_x() + bar.get_width() / 2, h),
                xytext=(0, 3),
                textcoords="offset points",
                ha="center",
                va="bottom",
                fontsize=7.2,
                color="#1E293B",
            )

    ax1.set_xticks(x)
    ax1.set_xticklabels(regions, fontweight="bold")
    ax1.set_ylabel("Cumulative USD ($ Millions)", fontweight="bold")
    ax1.set_title("Regional CRO EVM Cost & Value (M01-M18)", fontsize=11.5, fontweight="bold", pad=12)
    ax1.set_ylim(0, max((reg[["PV_USD", "EV_USD", "AC_USD"]].max().max() / 1e6) * 1.20, 1.0))
    ax1.grid(axis="y", linestyle="--", alpha=0.4)
    ax1.legend(frameon=True, fontsize=8.5, loc="upper right")

    # Right: CPI vs SPI Index Bars + Delay Annotation
    w2 = 0.34
    c_bars = ax2.bar(x - w2 / 2, reg["CPI"], w2, label="CPI (EV / AC)", color=PALETTE["teal"])
    s_bars = ax2.bar(x + w2 / 2, reg["SPI"], w2, label="SPI (EV / PV)", color=PALETTE["navy"])
    ax2.axhline(1.0, color=PALETTE["red"], linestyle="--", linewidth=1.2, label="Baseline Target (1.00)")

    for bar in c_bars:
        h = bar.get_height()
        ax2.annotate(f"{h:.2f}", xy=(bar.get_x() + bar.get_width() / 2, h), xytext=(0, 3),
                     textcoords="offset points", ha="center", va="bottom", fontsize=8, fontweight="bold")
    for idx, bar in enumerate(s_bars):
        h = bar.get_height()
        delay = reg.iloc[idx]["Est_Delay_Months"]
        lbl = f"{h:.2f}\n({delay:+.1f}m)"
        ax2.annotate(lbl, xy=(bar.get_x() + bar.get_width() / 2, h), xytext=(0, 3),
                     textcoords="offset points", ha="center", va="bottom", fontsize=7.5, fontweight="bold")

    ax2.set_xticks(x)
    ax2.set_xticklabels(regions, fontweight="bold")
    ax2.set_ylabel("Performance Index", fontweight="bold")
    ax2.set_title("Regional CPI, SPI & Est. Schedule Delay (Months)", fontsize=11.5, fontweight="bold", pad=12)
    ax2.set_ylim(0.5, 1.25)
    ax2.grid(axis="y", linestyle="--", alpha=0.4)
    ax2.legend(frameon=True, fontsize=8.5, loc="upper right")

    fig.suptitle(
        "Phase III Clinical Trial CRO Earned Value Performance by Region",
        fontsize=13.5,
        fontweight="bold",
        color=PALETTE["navy"],
        y=0.98,
    )
    plt.tight_layout(rect=[0, 0, 1, 0.93])
    fig.savefig(path, dpi=180)
    plt.close(fig)
    return path


def _plot_funnel_and_outliers(res: TrialAnalyticsResult, path: Path) -> Path:
    df = res.site_summary.copy()
    k = res.portfolio_kpis["funnel"]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14.5, 5.8), dpi=180)
    fig.patch.set_facecolor("white")

    # Left: Horizontal Portfolio Screening Funnel
    stages = ["Screened", "Eligible", "Randomized", "Completed"]
    counts = [k["screened"], k["eligible"], k["randomized"], k["completed"]]
    colors = [PALETTE["navy"], PALETTE["blue"], PALETTE["teal"], "#10B981"]
    y_pos = np.arange(len(stages))[::-1]

    bars = ax1.barh(y_pos, counts, color=colors, height=0.55)
    for idx, bar in enumerate(bars):
        w = bar.get_width()
        pct = (w / counts[0]) * 100.0 if counts[0] else 0.0
        ax1.annotate(
            f"{w:,} ({pct:.1f}%)",
            xy=(w, bar.get_y() + bar.get_height() / 2),
            xytext=(6, 0),
            textcoords="offset points",
            va="center",
            ha="left",
            fontsize=9,
            fontweight="bold",
            color="#1E293B",
        )

    ax1.set_yticks(y_pos)
    ax1.set_yticklabels(stages, fontweight="bold", fontsize=10)
    ax1.set_xlabel("Patient Count", fontweight="bold")
    ax1.set_title("Phase III Patient Screening Funnel (60 Sites)", fontsize=11.5, fontweight="bold", pad=12)
    ax1.set_xlim(0, counts[0] * 1.28)
    ax1.grid(axis="x", linestyle="--", alpha=0.4)

    # Right: Screen Failure Rate vs Protocol Deviation Rate with Z>=2.0 thresholds
    normal = df[df["Outlier_Flag"] == "NORMAL"]
    outliers = df[df["Outlier_Flag"] == "OUTLIER"].sort_values("Site_ID").reset_index(drop=True)

    ax2.scatter(
        normal["Screen_Failure_Rate"] * 100,
        normal["Protocol_Deviation_Rate"] * 100,
        s=55,
        alpha=0.75,
        color=PALETTE["blue"],
        edgecolors="white",
        linewidth=0.6,
        label=f"Normal Sites (n={len(normal)})",
    )
    ax2.scatter(
        outliers["Screen_Failure_Rate"] * 100,
        outliers["Protocol_Deviation_Rate"] * 100,
        s=115,
        color=PALETTE["red"],
        marker="D",
        edgecolors="#7F1D1D",
        linewidth=0.9,
        zorder=5,
        label=f"Z >= 2.0 Outliers (n={len(outliers)})",
    )

    sf_thresh = (df["Screen_Failure_Rate"].mean() + 2.0 * df["Screen_Failure_Rate"].std(ddof=0)) * 100
    pd_thresh = (df["Protocol_Deviation_Rate"].mean() + 2.0 * df["Protocol_Deviation_Rate"].std(ddof=0)) * 100
    ax2.axvline(sf_thresh, color=PALETTE["amber"], linestyle="--", linewidth=1.1, label=f"SF Z=2.0 ({sf_thresh:.1f}%)")
    ax2.axhline(pd_thresh, color="#9333EA", linestyle="--", linewidth=1.1, label=f"PD Z=2.0 ({pd_thresh:.1f}%)")

    # Staggered label offsets to prevent any overlapping text or legend collision
    site_offsets = {
        "SITE-014": (-10, 16),
        "SITE-027": (-10, -18),
        "SITE-041": (12, 8),
        "SITE-049": (0, 20),
    }
    for _, row in outliers.iterrows():
        ox, oy = site_offsets.get(row["Site_ID"], (10, 10))
        ha_align = "center" if ox == 0 else ("right" if ox < 0 else "left")
        ax2.annotate(
            f"{row['Site_ID']} ({row['Region']})",
            xy=(row["Screen_Failure_Rate"] * 100, row["Protocol_Deviation_Rate"] * 100),
            xytext=(ox, oy),
            textcoords="offset points",
            ha=ha_align,
            fontsize=8,
            fontweight="bold",
            color="#7F1D1D",
            arrowprops=dict(arrowstyle="-", color="#991B1B", lw=0.7),
        )

    ax2.set_xlabel("Screen Failure Rate (%)", fontweight="bold")
    ax2.set_ylabel("Protocol Deviation Rate (%)", fontweight="bold")
    ax2.set_title("Site Quality Outlier Detection (Z >= 2.0 Thresholds)", fontsize=11.5, fontweight="bold", pad=12)
    ax2.set_xlim(0, max(df["Screen_Failure_Rate"].max() * 100 + 10, 74))
    ax2.set_ylim(0, max(df["Protocol_Deviation_Rate"].max() * 100 + 8, 45))
    ax2.grid(True, linestyle="--", alpha=0.4)
    ax2.legend(frameon=True, fontsize=8, loc="upper right")

    fig.suptitle(
        "Clinical Trial Enrollment Conversion & Site Quality Surveillance",
        fontsize=13.5,
        fontweight="bold",
        color=PALETTE["navy"],
        y=0.98,
    )
    plt.tight_layout(rect=[0, 0, 1, 0.93])
    fig.savefig(path, dpi=180)
    plt.close(fig)
    return path


def _plot_evm_scurve(res: TrialAnalyticsResult, path: Path) -> Path:
    mc = res.monthly_curve.copy()
    months = [f"M{int(p):02d}" for p in mc["Period_Num"]]
    x = np.arange(len(months))

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(12.5, 7.2), dpi=180, sharex=True, gridspec_kw={"height_ratios": [2, 1]})
    fig.patch.set_facecolor("white")

    ax1.plot(x, mc["Cum_PV_USD"] / 1e6, marker="o", linewidth=2.2, color="#64748B", label="Cumulative Planned Value (PV)")
    ax1.plot(x, mc["Cum_EV_USD"] / 1e6, marker="s", linewidth=2.4, color=PALETTE["blue"], label="Cumulative Earned Value (EV)")
    ax1.plot(x, mc["Cum_AC_USD"] / 1e6, marker="^", linewidth=2.2, color=PALETTE["red"], label="Cumulative Actual Cost (AC)")

    last = mc.iloc[-1]
    ax1.set_xlim(-0.5, len(months) + 1.8)
    ax1.set_ylim(0, (last["Cum_PV_USD"] / 1e6) * 1.16)
    ax1.annotate(
        f"PV: {_fmt_millions(last['Cum_PV_USD'])}",
        xy=(x[-1], last["Cum_PV_USD"] / 1e6),
        xytext=(10, 8),
        textcoords="offset points",
        ha="left",
        va="center",
        fontsize=8.5,
        fontweight="bold",
        color="#475569",
    )
    ax1.annotate(
        f"AC: {_fmt_millions(last['Cum_AC_USD'])}",
        xy=(x[-1], last["Cum_AC_USD"] / 1e6),
        xytext=(10, -4),
        textcoords="offset points",
        ha="left",
        va="center",
        fontsize=8.5,
        fontweight="bold",
        color=PALETTE["red"],
    )
    ax1.annotate(
        f"EV: {_fmt_millions(last['Cum_EV_USD'])}",
        xy=(x[-1], last["Cum_EV_USD"] / 1e6),
        xytext=(10, -4),
        textcoords="offset points",
        ha="left",
        va="center",
        fontsize=8.5,
        fontweight="bold",
        color=PALETTE["blue"],
    )

    ax1.set_ylabel("Cumulative USD ($ Millions)", fontweight="bold")
    ax1.set_title("18-Month Portfolio EVM S-Curve & Cumulative CPI/SPI Trajectory", fontsize=12.5, fontweight="bold", color=PALETTE["navy"], pad=10)
    ax1.grid(True, linestyle="--", alpha=0.4)
    ax1.legend(frameon=True, fontsize=9, loc="upper left")

    ax2.plot(x, mc["Cum_CPI"], marker="o", linewidth=2.0, color=PALETTE["teal"], label="Cumulative CPI (EV / AC)")
    ax2.plot(x, mc["Cum_SPI"], marker="s", linewidth=2.0, color=PALETTE["navy"], label="Cumulative SPI (EV / PV)")
    ax2.axhline(1.0, color=PALETTE["red"], linestyle="--", linewidth=1.1, label="Target Benchmark (1.00)")
    ax2.set_xticks(x)
    ax2.set_xticklabels(months, fontsize=8.5, fontweight="bold")
    ax2.set_ylabel("Index Value", fontweight="bold")
    ax2.set_xlabel("Reporting Period (M01 - M18)", fontweight="bold")
    ax2.set_ylim(0.80, 1.08)
    ax2.grid(True, linestyle="--", alpha=0.4)
    ax2.legend(frameon=True, fontsize=8.5, loc="lower left")

    plt.tight_layout()
    fig.savefig(path, dpi=180)
    plt.close(fig)
    return path


def _plot_grant_holdback(res: TrialAnalyticsResult, path: Path) -> Path:
    reg = res.regional_summary.copy()
    regions = reg["Region"].tolist()
    x = np.arange(len(regions))

    base_paid = (reg["Gross_Grants_USD"] * 0.85) / 1e6
    released = reg["Holdback_Released_USD"] / 1e6
    retained = reg["Holdback_Retained_USD"] / 1e6
    totals = reg["Gross_Grants_USD"] / 1e6

    fig, ax = plt.subplots(figsize=(11, 5.6), dpi=180)
    fig.patch.set_facecolor("white")

    ax.bar(x, base_paid, width=0.52, label="Net Base Grant Payable (85%)", color=PALETTE["blue"])
    ax.bar(x, released, width=0.52, bottom=base_paid, label="15% Holdback Released (CRF Locked)", color=PALETTE["teal"])
    ax.bar(x, retained, width=0.52, bottom=base_paid + released, label="15% Holdback Retained (Pending CRF Lock)", color=PALETTE["amber"])

    for idx in range(len(regions)):
        ax.annotate(
            f"Gross: ${totals.iloc[idx]:.2f}M\nRetained: ${retained.iloc[idx]:.2f}M",
            xy=(x[idx], totals.iloc[idx]),
            xytext=(0, 5),
            textcoords="offset points",
            ha="center",
            va="bottom",
            fontsize=8.5,
            fontweight="bold",
            color="#1E293B",
        )

    ax.set_xticks(x)
    ax.set_xticklabels(regions, fontweight="bold", fontsize=10.5)
    ax.set_ylabel("Investigator Grants ($ Millions)", fontweight="bold")
    ax.set_title("Regional Investigator Grant Reconciliation (15% CRF Holdback Reserve)", fontsize=12.5, fontweight="bold", color=PALETTE["navy"], pad=12)
    ax.set_ylim(0, totals.max() * 1.24)
    ax.grid(axis="y", linestyle="--", alpha=0.4)
    ax.legend(frameon=True, fontsize=9, loc="upper right")

    plt.tight_layout()
    fig.savefig(path, dpi=180)
    plt.close(fig)
    return path
