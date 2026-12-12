"""Multi-tab styled OpenPyXL CRO EVM & Investigator Grant Reconciliation workbook builder."""

from __future__ import annotations

from pathlib import Path
from typing import Iterable

import openpyxl
from openpyxl.formatting.rule import CellIsRule, FormulaRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from trialkit.analytics import TrialAnalyticsResult
from trialkit.data_loader import PLANNED_DURATION_MONTHS

NAVY_HEADER_FILL = PatternFill("solid", fgColor="1B365D")
SUBHEADER_FILL = PatternFill("solid", fgColor="2C5282")
ZEBRA_FILL = PatternFill("solid", fgColor="F7FAFC")
TOTAL_FILL = PatternFill("solid", fgColor="E2E8F0")
CARD_BG_FILL = PatternFill("solid", fgColor="EDF2F7")

GREEN_FILL = PatternFill("solid", fgColor="D4EFDF")
GREEN_FONT = Font(name="Calibri", size=10, bold=True, color="1E8449")
AMBER_FILL = PatternFill("solid", fgColor="FCF3CF")
AMBER_FONT = Font(name="Calibri", size=10, bold=True, color="B7950B")
RED_FILL = PatternFill("solid", fgColor="FADBD8")
RED_FONT = Font(name="Calibri", size=10, bold=True, color="922B21")

GANTT_PLANNED_FILL = PatternFill("solid", fgColor="D6EAF8")
GANTT_ON_TRACK_FILL = PatternFill("solid", fgColor="2E86C1")
GANTT_AT_RISK_FILL = PatternFill("solid", fgColor="E67E22")
GANTT_DELAYED_FILL = PatternFill("solid", fgColor="C0392B")

TITLE_FONT = Font(name="Calibri", size=15, bold=True, color="1B365D")
SUBTITLE_FONT = Font(name="Calibri", size=10, italic=True, color="4A5568")
HEADER_FONT = Font(name="Calibri", size=10, bold=True, color="FFFFFF")
BODY_FONT = Font(name="Calibri", size=10, color="1A202C")
BOLD_FONT = Font(name="Calibri", size=10, bold=True, color="1A202C")
CARD_LABEL_FONT = Font(name="Calibri", size=9, bold=True, color="4A5568")
CARD_VAL_FONT = Font(name="Calibri", size=13, bold=True, color="1B365D")

THIN_GRAY = Side(border_style="thin", color="CBD5E0")
MED_NAVY = Side(border_style="medium", color="1B365D")
CELL_BORDER = Border(left=THIN_GRAY, right=THIN_GRAY, top=THIN_GRAY, bottom=THIN_GRAY)
TOTAL_BORDER = Border(top=MED_NAVY, bottom=MED_NAVY, left=THIN_GRAY, right=THIN_GRAY)

FMT_CURRENCY = "$#,##0"
FMT_INT = "#,##0"
FMT_PCT = "0.0%"
FMT_DEC = "0.00"


def _style_title_block(ws, title: str, subtitle: str, max_col: int) -> None:
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=max_col)
    ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=max_col)
    c1 = ws.cell(row=1, column=1, value=title)
    c1.font = TITLE_FONT
    c1.alignment = Alignment(horizontal="left", vertical="center")
    c2 = ws.cell(row=2, column=1, value=subtitle)
    c2.font = SUBTITLE_FONT
    c2.alignment = Alignment(horizontal="left", vertical="center")
    ws.row_dimensions[1].height = 26
    ws.row_dimensions[2].height = 18


def _style_header_row(ws, row_idx: int, headers: Iterable[str]) -> None:
    ws.row_dimensions[row_idx].height = 28
    for col_idx, text in enumerate(headers, start=1):
        cell = ws.cell(row=row_idx, column=col_idx, value=text)
        cell.font = HEADER_FONT
        cell.fill = NAVY_HEADER_FILL
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = CELL_BORDER


def _autofit_columns(ws, min_width: int = 10, max_width: int = 34, extra: int = 3) -> None:
    for col in ws.columns:
        col_letter = get_column_letter(col[0].column)
        max_len = 0
        for cell in col:
            if cell.row in (1, 2):
                continue
            val = str(cell.value or "")
            if val.startswith("="):
                # Estimate formatted display width for formula cells
                max_len = max(max_len, 12)
            else:
                for line in val.splitlines():
                    max_len = max(max_len, len(line))
        ws.column_dimensions[col_letter].width = max(min_width, min(max_width, max_len + extra))


def _build_site_funnel_sheet(wb: openpyxl.Workbook, res: TrialAnalyticsResult) -> int:
    ws = wb.create_sheet("Site_Enrollment_Funnel")
    ws.views.sheetView[0].showGridLines = True

    headers = [
        "Site_ID",          # A
        "Site_Name",        # B
        "Region",           # C
        "Country",          # D
        "Target_Rand",      # E
        "Screened",         # F
        "Eligible",         # G
        "Randomized",       # H
        "Completed",        # I
        "Screen_Failures",  # J (=F-G)
        "Screen_Fail_Rate", # K (=IF(F>0,J/F,0))
        "Rand_Yield",       # L (=IF(F>0,H/F,0))
        "SF_Z_Score",       # M
        "Protocol_Devs",    # N
        "PD_Rate",          # O (=IF(F>0,N/F,0))
        "PD_Z_Score",       # P
        "BAC_USD",          # Q
        "PV_USD",           # R
        "EV_USD",           # S
        "AC_USD",           # T
        "CPI",              # U (=IF(T>0,S/T,0))
        "SPI",              # V (=IF(R>0,S/R,0))
        "EAC_USD",          # W (=IF(U>0,Q/U,0))
        "Est_Delay_Mo",     # X (=IF(V>0,(24/V)-24,0))
        "Outlier_Flag",     # Y (=IF(OR(M>=2,P>=2),"OUTLIER","NORMAL"))
    ]
    _style_title_block(
        ws,
        "Phase III Site Screening Funnel, Protocol Deviations & Site-Level EVM",
        "60 Hospital Sites across 12 Countries & 4 Regions | Live Excel Formulas for Funnel Conservation, Z>=2.0 Outliers & CPI/SPI/EAC",
        len(headers),
    )
    _style_header_row(ws, 4, headers)
    ws.freeze_panes = "E5"

    start_row = 5
    df = res.site_summary.sort_values("Site_ID").reset_index(drop=True)
    for idx, row in df.iterrows():
        r = start_row + idx
        vals = [
            row["Site_ID"],
            row["Site_Name"],
            row["Region"],
            row["Country"],
            int(row["Target_Randomized"]),
            int(row["Screened"]),
            int(row["Eligible"]),
            int(row["Randomized"]),
            int(row["Completed"]),
            f"=F{r}-G{r}",
            f"=IF(F{r}>0,J{r}/F{r},0)",
            f"=IF(F{r}>0,H{r}/F{r},0)",
            float(row["SF_Z_Score"]),
            int(row["Protocol_Deviations"]),
            f"=IF(F{r}>0,N{r}/F{r},0)",
            float(row["PD_Z_Score"]),
            float(row["BAC_USD"]),
            float(row["PV_USD"]),
            float(row["EV_USD"]),
            float(row["AC_USD"]),
            f"=IF(T{r}>0,S{r}/T{r},0)",
            f"=IF(R{r}>0,S{r}/R{r},0)",
            f"=IF(U{r}>0,Q{r}/U{r},0)",
            f"=IF(V{r}>0,({PLANNED_DURATION_MONTHS}/V{r})-{PLANNED_DURATION_MONTHS},0)",
            f'=IF(OR(M{r}>=2,P{r}>=2),"OUTLIER","NORMAL")',
        ]
        fill = ZEBRA_FILL if idx % 2 == 1 else PatternFill(fill_type=None)
        for c_idx, val in enumerate(vals, start=1):
            cell = ws.cell(row=r, column=c_idx, value=val)
            cell.font = BODY_FONT
            cell.border = CELL_BORDER
            if fill.fill_type:
                cell.fill = fill
            if c_idx in (5, 6, 7, 8, 9, 10, 14):
                cell.number_format = FMT_INT
                cell.alignment = Alignment(horizontal="right")
            elif c_idx in (11, 12, 15):
                cell.number_format = FMT_PCT
                cell.alignment = Alignment(horizontal="right")
            elif c_idx in (13, 16, 21, 22, 24):
                cell.number_format = FMT_DEC
                cell.alignment = Alignment(horizontal="right")
            elif c_idx in (17, 18, 19, 20, 23):
                cell.number_format = FMT_CURRENCY
                cell.alignment = Alignment(horizontal="right")
            elif c_idx in (1, 3, 25):
                cell.alignment = Alignment(horizontal="center")

    end_row = start_row + len(df) - 1
    tot_row = end_row + 1
    ws.row_dimensions[tot_row].height = 22
    total_vals = [
        "TOTAL",
        f"{len(df)} Active Sites",
        "ALL",
        "12 Countries",
        f"=SUM(E{start_row}:E{end_row})",
        f"=SUM(F{start_row}:F{end_row})",
        f"=SUM(G{start_row}:G{end_row})",
        f"=SUM(H{start_row}:H{end_row})",
        f"=SUM(I{start_row}:I{end_row})",
        f"=SUM(J{start_row}:J{end_row})",
        f"=IF(F{tot_row}>0,J{tot_row}/F{tot_row},0)",
        f"=IF(F{tot_row}>0,H{tot_row}/F{tot_row},0)",
        "",
        f"=SUM(N{start_row}:N{end_row})",
        f"=IF(F{tot_row}>0,N{tot_row}/F{tot_row},0)",
        "",
        f"=SUM(Q{start_row}:Q{end_row})",
        f"=SUM(R{start_row}:R{end_row})",
        f"=SUM(S{start_row}:S{end_row})",
        f"=SUM(T{start_row}:T{end_row})",
        f"=IF(T{tot_row}>0,S{tot_row}/T{tot_row},0)",
        f"=IF(R{tot_row}>0,S{tot_row}/R{tot_row},0)",
        f"=IF(U{tot_row}>0,Q{tot_row}/U{tot_row},0)",
        f"=IF(V{tot_row}>0,({PLANNED_DURATION_MONTHS}/V{tot_row})-{PLANNED_DURATION_MONTHS},0)",
        f'=COUNTIF(Y{start_row}:Y{end_row},"OUTLIER")&" Outliers"',
    ]
    for c_idx, val in enumerate(total_vals, start=1):
        cell = ws.cell(row=tot_row, column=c_idx, value=val)
        cell.font = BOLD_FONT
        cell.fill = TOTAL_FILL
        cell.border = TOTAL_BORDER
        if c_idx in (5, 6, 7, 8, 9, 10, 14):
            cell.number_format = FMT_INT
        elif c_idx in (11, 12, 15):
            cell.number_format = FMT_PCT
        elif c_idx in (21, 22, 24):
            cell.number_format = FMT_DEC
        elif c_idx in (17, 18, 19, 20, 23):
            cell.number_format = FMT_CURRENCY

    # Conditional formatting for Outlier_Flag, CPI, SPI
    ws.conditional_formatting.add(
        f"Y{start_row}:Y{end_row}",
        CellIsRule(operator="equal", formula=['"OUTLIER"'], fill=RED_FILL, font=RED_FONT),
    )
    ws.conditional_formatting.add(
        f"U{start_row}:V{end_row}",
        CellIsRule(operator="lessThan", formula=["0.90"], fill=RED_FILL, font=RED_FONT),
    )
    ws.conditional_formatting.add(
        f"U{start_row}:V{end_row}",
        CellIsRule(operator="greaterThanOrEqual", formula=["1.00"], fill=GREEN_FILL, font=GREEN_FONT),
    )

    _autofit_columns(ws, min_width=10, max_width=32)
    return end_row


def _build_grant_sheet(wb: openpyxl.Workbook, res: TrialAnalyticsResult) -> int:
    ws = wb.create_sheet("Grant_Holdback_Reconciliation")
    ws.views.sheetView[0].showGridLines = True

    headers = [
        "Grant_ID",            # A
        "Site_ID",             # B
        "Site_Name",           # C
        "Region",              # D
        "Country",             # E
        "Milestone_Name",      # F
        "Milestone_Date",      # G
        "CRF_Locked",          # H
        "Gross_Earned_USD",    # I
        "Base_Payable_85Pct",  # J (=I*0.85)
        "Holdback_15Pct",      # K (=I*0.15)
        "Holdback_Released",   # L (=IF(H="Yes",I*0.15,0))
        "Holdback_Retained",   # M (=K-L)
        "Net_Disbursed_USD",   # N (=J+L)
    ]
    _style_title_block(
        ws,
        "Investigator Milestone Grant Reconciliation (15% CRF Holdback Reserve)",
        "Automated 15% Holdback Reserve Held Until Verified Case Report Form (CRF) Database Lock",
        len(headers),
    )
    _style_header_row(ws, 4, headers)
    ws.freeze_panes = "C5"

    start_row = 5
    df = res.grant_reconciliation.reset_index(drop=True)
    for idx, row in df.iterrows():
        r = start_row + idx
        vals = [
            row["Grant_ID"],
            row["Site_ID"],
            row["Site_Name"],
            row["Region"],
            row["Country"],
            row["Milestone_Name"],
            row["Milestone_Date"],
            row["CRF_Locked"],
            float(row["Gross_Earned_USD"]),
            f"=I{r}*0.85",
            f"=I{r}*0.15",
            f'=IF(H{r}="Yes",I{r}*0.15,0)',
            f"=K{r}-L{r}",
            f"=J{r}+L{r}",
        ]
        fill = ZEBRA_FILL if idx % 2 == 1 else PatternFill(fill_type=None)
        for c_idx, val in enumerate(vals, start=1):
            cell = ws.cell(row=r, column=c_idx, value=val)
            cell.font = BODY_FONT
            cell.border = CELL_BORDER
            if fill.fill_type:
                cell.fill = fill
            if c_idx >= 9:
                cell.number_format = FMT_CURRENCY
                cell.alignment = Alignment(horizontal="right")
            elif c_idx in (1, 2, 4, 7, 8):
                cell.alignment = Alignment(horizontal="center")

    end_row = start_row + len(df) - 1
    tot_row = end_row + 1
    ws.row_dimensions[tot_row].height = 22
    total_vals = [
        "TOTAL",
        f"{len(df)} Tranches",
        "",
        "ALL",
        "",
        "Portfolio Milestone Total",
        "",
        f'=COUNTIF(H{start_row}:H{end_row},"Yes")&" Locked"',
        f"=SUM(I{start_row}:I{end_row})",
        f"=SUM(J{start_row}:J{end_row})",
        f"=SUM(K{start_row}:K{end_row})",
        f"=SUM(L{start_row}:L{end_row})",
        f"=SUM(M{start_row}:M{end_row})",
        f"=SUM(N{start_row}:N{end_row})",
    ]
    for c_idx, val in enumerate(total_vals, start=1):
        cell = ws.cell(row=tot_row, column=c_idx, value=val)
        cell.font = BOLD_FONT
        cell.fill = TOTAL_FILL
        cell.border = TOTAL_BORDER
        if c_idx >= 9:
            cell.number_format = FMT_CURRENCY

    ws.conditional_formatting.add(
        f"H{start_row}:H{end_row}",
        CellIsRule(operator="equal", formula=['"Yes"'], fill=GREEN_FILL, font=GREEN_FONT),
    )
    ws.conditional_formatting.add(
        f"H{start_row}:H{end_row}",
        CellIsRule(operator="equal", formula=['"No"'], fill=AMBER_FILL, font=AMBER_FONT),
    )

    _autofit_columns(ws, min_width=11, max_width=40)
    return end_row


def _build_gantt_sheet(wb: openpyxl.Workbook, res: TrialAnalyticsResult) -> None:
    ws = wb.create_sheet("Regional_Gantt_Schedule")
    ws.views.sheetView[0].showGridLines = True

    month_cols = [f"M{i:02d}" for i in range(1, 19)]
    headers = [
        "Region",
        "Workstream / Phase III Milestone",
        "Sites",
        "Planned_End",
        "SPI",
        "Est_Completion_Mo",
        "Schedule_Status",
    ] + month_cols

    _style_title_block(
        ws,
        "Phase III Regional Enrollment & Milestone Gantt Schedule (M01 - M18)",
        "Visual Timeline & Live SPI-Driven Schedule Slip Indicators Across NA, EU, APAC, and LATAM",
        len(headers),
    )
    _style_header_row(ws, 4, headers)
    ws.freeze_panes = "H5"

    # Build 3 workstreams per region (12 rows) referencing Executive_EVM_Dashboard SPI!
    workstreams = [
        ("Site Activation & IRB Approval", 1, 5, "M05"),
        ("Patient Screening & Randomization", 3, 15, "M15"),
        ("Primary Endpoint & CRF Database Lock", 12, 18, "M18"),
    ]
    reg_dash_row = {"NA": 10, "EU": 11, "APAC": 12, "LATAM": 13}
    reg_site_count = {r["Region"]: int(r["Sites"]) for _, r in res.regional_summary.iterrows()}
    reg_spi = {r["Region"]: float(r["SPI"]) for _, r in res.regional_summary.iterrows()}

    row_idx = 5
    for region in ["NA", "EU", "APAC", "LATAM"]:
        dash_r = reg_dash_row[region]
        spi_val = reg_spi[region]
        for ws_name, m_start, m_end, planned_lbl in workstreams:
            ws.row_dimensions[row_idx].height = 22
            base_vals = [
                region,
                ws_name,
                reg_site_count[region],
                planned_lbl,
                f"=Executive_EVM_Dashboard!K{dash_r}",
                f"=Executive_EVM_Dashboard!M{dash_r}",
                f'=IF(E{row_idx}>=0.95,"On Track",IF(E{row_idx}>=0.85,"Minor Slip","Critical Slip"))',
            ]
            for c_idx, val in enumerate(base_vals, start=1):
                cell = ws.cell(row=row_idx, column=c_idx, value=val)
                cell.font = BODY_FONT
                cell.border = CELL_BORDER
                if c_idx in (1, 3, 4, 7):
                    cell.alignment = Alignment(horizontal="center")
                elif c_idx in (5, 6):
                    cell.number_format = FMT_DEC
                    cell.alignment = Alignment(horizontal="right")

            # Color Gantt cells M01..M18
            for m in range(1, 19):
                c_cell = ws.cell(row=row_idx, column=7 + m, value="")
                c_cell.border = CELL_BORDER
                c_cell.alignment = Alignment(horizontal="center")
                if m_start <= m <= m_end:
                    if spi_val >= 0.95:
                        c_cell.fill = GANTT_ON_TRACK_FILL
                        c_cell.value = "●"
                        c_cell.font = Font(name="Calibri", size=9, color="FFFFFF")
                    elif spi_val >= 0.85:
                        c_cell.fill = GANTT_AT_RISK_FILL
                        c_cell.value = "◐"
                        c_cell.font = Font(name="Calibri", size=9, color="FFFFFF")
                    else:
                        c_cell.fill = GANTT_DELAYED_FILL
                        c_cell.value = "▲"
                        c_cell.font = Font(name="Calibri", size=9, color="FFFFFF")
                elif m > m_end and spi_val < 0.90 and m <= min(18, m_end + 2):
                    c_cell.fill = GANTT_PLANNED_FILL
                    c_cell.value = "→"
                    c_cell.font = Font(name="Calibri", size=9, color="1B365D")
            row_idx += 1

    ws.conditional_formatting.add(
        f"G5:G{row_idx - 1}",
        CellIsRule(operator="equal", formula=['"On Track"'], fill=GREEN_FILL, font=GREEN_FONT),
    )
    ws.conditional_formatting.add(
        f"G5:G{row_idx - 1}",
        CellIsRule(operator="equal", formula=['"Minor Slip"'], fill=AMBER_FILL, font=AMBER_FONT),
    )
    ws.conditional_formatting.add(
        f"G5:G{row_idx - 1}",
        CellIsRule(operator="equal", formula=['"Critical Slip"'], fill=RED_FILL, font=RED_FONT),
    )

    _autofit_columns(ws, min_width=6, max_width=36)
    for m_col in range(8, 26):
        ws.column_dimensions[get_column_letter(m_col)].width = 5.5


def _build_executive_dashboard(
    wb: openpyxl.Workbook,
    res: TrialAnalyticsResult,
    site_end_row: int,
    grant_end_row: int,
) -> None:
    ws = wb.create_sheet("Executive_EVM_Dashboard", index=0)
    ws.views.sheetView[0].showGridLines = True

    headers = [
        "Region",             # A
        "Sites",              # B
        "Screened",           # C
        "Randomized",         # D
        "Outliers",           # E
        "BAC_USD",            # F
        "PV_USD",             # G
        "EV_USD",             # H
        "AC_USD",             # I
        "CPI",                # J (=IF(I>0,H/I,0))
        "SPI",                # K (=IF(G>0,H/G,0))
        "EAC_USD",            # L (=IF(J>0,F/J,0))
        "Est_Completion_Mo",  # M (=IF(K>0,24/K,0))
        "Est_Delay_Mo",       # N (=M-24)
        "Holdback_15Pct",     # O (=SUMIFS Grant!K)
        "Holdback_Released",  # P (=SUMIFS Grant!L)
        "Net_Disbursed_USD",  # Q (=SUMIFS Grant!N)
    ]

    _style_title_block(
        ws,
        "Clinical Trial Enrollment, Protocol Deviation & CRO EVM Executive Dashboard",
        "Phase III Multi-Region Performance Rollup | Live Cross-Sheet Formulas (=SUMIFS, =IF, CPI, SPI, EAC, 15% CRF Holdback)",
        len(headers),
    )

    # Top KPI Summary Strip (Rows 4-6) referencing Portfolio Total row 14
    kpi_cards = [
        ("A4:B4", "A5:B5", "PORTFOLIO CPI", "=J14", FMT_DEC),
        ("C4:D4", "C5:D5", "PORTFOLIO SPI", "=K14", FMT_DEC),
        ("E4:G4", "E5:G5", "ESTIMATE AT COMPLETION (EAC)", "=L14", FMT_CURRENCY),
        ("H4:I4", "H5:I5", "EST. DELAY (MO)", "=N14", FMT_DEC),
        ("J4:L4", "J5:L5", "SCREENED -> RANDOMIZED", '=C14&" -> "&D14', "@"),
        ("M4:O4", "M5:O5", "15% HOLDBACK RELEASED", "=P14", FMT_CURRENCY),
        ("P4:Q4", "P5:Q5", "NET GRANTS DISBURSED", "=Q14", FMT_CURRENCY),
    ]
    ws.row_dimensions[4].height = 18
    ws.row_dimensions[5].height = 26
    for lbl_rng, val_rng, lbl, formula, num_fmt in kpi_cards:
        ws.merge_cells(lbl_rng)
        ws.merge_cells(val_rng)
        c_lbl = ws[lbl_rng.split(":")[0]]
        c_val = ws[val_rng.split(":")[0]]
        c_lbl.value = lbl
        c_lbl.font = CARD_LABEL_FONT
        c_lbl.alignment = Alignment(horizontal="center", vertical="center")
        c_val.value = formula
        c_val.font = CARD_VAL_FONT
        c_val.number_format = num_fmt
        c_val.alignment = Alignment(horizontal="center", vertical="center")

        # Apply card background & border across merged range
        for rng_str in (lbl_rng, val_rng):
            start_c, end_c = rng_str.split(":")
            for row_cells in ws[start_c:end_c]:
                for cell in row_cells:
                    cell.fill = CARD_BG_FILL
                    cell.border = CELL_BORDER

    # Regional Rollup Table Header on Row 9, Data on Rows 10-13, Total on Row 14
    _style_header_row(ws, 9, headers)
    ws.freeze_panes = "B10"

    regions = ["NA", "EU", "APAC", "LATAM"]
    s_rng_end = site_end_row
    g_rng_end = grant_end_row

    for idx, region in enumerate(regions):
        r = 10 + idx
        ws.row_dimensions[r].height = 22
        vals = [
            region,
            f'=COUNTIF(Site_Enrollment_Funnel!$C$5:$C${s_rng_end},A{r})',
            f'=SUMIFS(Site_Enrollment_Funnel!$F$5:$F${s_rng_end},Site_Enrollment_Funnel!$C$5:$C${s_rng_end},A{r})',
            f'=SUMIFS(Site_Enrollment_Funnel!$H$5:$H${s_rng_end},Site_Enrollment_Funnel!$C$5:$C${s_rng_end},A{r})',
            f'=COUNTIFS(Site_Enrollment_Funnel!$C$5:$C${s_rng_end},A{r},Site_Enrollment_Funnel!$Y$5:$Y${s_rng_end},"OUTLIER")',
            f'=SUMIFS(Site_Enrollment_Funnel!$Q$5:$Q${s_rng_end},Site_Enrollment_Funnel!$C$5:$C${s_rng_end},A{r})',
            f'=SUMIFS(Site_Enrollment_Funnel!$R$5:$R${s_rng_end},Site_Enrollment_Funnel!$C$5:$C${s_rng_end},A{r})',
            f'=SUMIFS(Site_Enrollment_Funnel!$S$5:$S${s_rng_end},Site_Enrollment_Funnel!$C$5:$C${s_rng_end},A{r})',
            f'=SUMIFS(Site_Enrollment_Funnel!$T$5:$T${s_rng_end},Site_Enrollment_Funnel!$C$5:$C${s_rng_end},A{r})',
            f"=IF(I{r}>0,H{r}/I{r},0)",
            f"=IF(G{r}>0,H{r}/G{r},0)",
            f"=IF(J{r}>0,F{r}/J{r},0)",
            f"=IF(K{r}>0,{PLANNED_DURATION_MONTHS}/K{r},0)",
            f"=M{r}-{PLANNED_DURATION_MONTHS}",
            f'=SUMIFS(Grant_Holdback_Reconciliation!$K$5:$K${g_rng_end},Grant_Holdback_Reconciliation!$D$5:$D${g_rng_end},A{r})',
            f'=SUMIFS(Grant_Holdback_Reconciliation!$L$5:$L${g_rng_end},Grant_Holdback_Reconciliation!$D$5:$D${g_rng_end},A{r})',
            f'=SUMIFS(Grant_Holdback_Reconciliation!$N$5:$N${g_rng_end},Grant_Holdback_Reconciliation!$D$5:$D${g_rng_end},A{r})',
        ]
        fill = ZEBRA_FILL if idx % 2 == 1 else PatternFill(fill_type=None)
        for c_idx, val in enumerate(vals, start=1):
            cell = ws.cell(row=r, column=c_idx, value=val)
            cell.font = BOLD_FONT if c_idx == 1 else BODY_FONT
            cell.border = CELL_BORDER
            if fill.fill_type:
                cell.fill = fill
            if c_idx == 1:
                cell.alignment = Alignment(horizontal="center")
            elif c_idx in (2, 3, 4, 5):
                cell.number_format = FMT_INT
            elif c_idx in (6, 7, 8, 9, 12, 15, 16, 17):
                cell.number_format = FMT_CURRENCY
            elif c_idx in (10, 11, 13, 14):
                cell.number_format = FMT_DEC

    # Portfolio Total Row (Row 14)
    tot_r = 14
    ws.row_dimensions[tot_r].height = 24
    tot_vals = [
        "PORTFOLIO",
        "=SUM(B10:B13)",
        "=SUM(C10:C13)",
        "=SUM(D10:D13)",
        "=SUM(E10:E13)",
        "=SUM(F10:F13)",
        "=SUM(G10:G13)",
        "=SUM(H10:H13)",
        "=SUM(I10:I13)",
        "=IF(I14>0,H14/I14,0)",
        "=IF(G14>0,H14/G14,0)",
        "=IF(J14>0,F14/J14,0)",
        f"=IF(K14>0,{PLANNED_DURATION_MONTHS}/K14,0)",
        f"=M14-{PLANNED_DURATION_MONTHS}",
        "=SUM(O10:O13)",
        "=SUM(P10:P13)",
        "=SUM(Q10:Q13)",
    ]
    for c_idx, val in enumerate(tot_vals, start=1):
        cell = ws.cell(row=tot_r, column=c_idx, value=val)
        cell.font = BOLD_FONT
        cell.fill = TOTAL_FILL
        cell.border = TOTAL_BORDER
        if c_idx == 1:
            cell.alignment = Alignment(horizontal="center")
        elif c_idx in (2, 3, 4, 5):
            cell.number_format = FMT_INT
        elif c_idx in (6, 7, 8, 9, 12, 15, 16, 17):
            cell.number_format = FMT_CURRENCY
        elif c_idx in (10, 11, 13, 14):
            cell.number_format = FMT_DEC

    # Conditional formatting on Regional CPI & SPI
    ws.conditional_formatting.add(
        "J10:K14",
        CellIsRule(operator="lessThan", formula=["0.90"], fill=RED_FILL, font=RED_FONT),
    )
    ws.conditional_formatting.add(
        "J10:K14",
        CellIsRule(operator="between", formula=["0.90", "0.9799"], fill=AMBER_FILL, font=AMBER_FONT),
    )
    ws.conditional_formatting.add(
        "J10:K14",
        CellIsRule(operator="greaterThanOrEqual", formula=["0.98"], fill=GREEN_FILL, font=GREEN_FONT),
    )

    # Executive Action Notes section below table
    ws.cell(row=17, column=1, value="CRO Governance & Action Thresholds").font = BOLD_FONT
    notes = [
        "1. Outlier Escalation (Z >= 2.0): Sites exceeding Z >= 2.0 on Screen-Failure or Protocol-Deviation rate trigger immediate CRA monitoring audit.",
        "2. EVM Red Flag (CPI < 0.90 or SPI < 0.85): Regions require CRO change-order review, rescue site activation, or enrollment re-allocation.",
        "3. Grant Holdback Policy: 15% of Gross Earned Investigator Grants is held in reserve and released automatically only when CRF_Locked = 'Yes'.",
    ]
    for i, note in enumerate(notes):
        c = ws.cell(row=18 + i, column=1, value=note)
        c.font = SUBTITLE_FONT

    _autofit_columns(ws, min_width=11, max_width=24)


def build_excel_workbook(
    analytics: TrialAnalyticsResult,
    output_path: Path | str = "excel/Clinical_Trial_EVM_Tracker.xlsx",
) -> Path:
    """Create the 4-tab styled OpenPyXL workbook with live Excel formulas."""
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)

    wb = openpyxl.Workbook()
    # Remove default sheet after creating ours
    default_ws = wb.active

    site_end_row = _build_site_funnel_sheet(wb, analytics)
    grant_end_row = _build_grant_sheet(wb, analytics)
    _build_executive_dashboard(wb, analytics, site_end_row, grant_end_row)
    _build_gantt_sheet(wb, analytics)

    wb.remove(default_ws)
    # Set tab order cleanly: Executive_EVM_Dashboard, Site_Enrollment_Funnel, Regional_Gantt_Schedule, Grant_Holdback_Reconciliation
    desired_order = [
        "Executive_EVM_Dashboard",
        "Site_Enrollment_Funnel",
        "Regional_Gantt_Schedule",
        "Grant_Holdback_Reconciliation",
    ]
    wb._sheets = [wb[name] for name in desired_order]

    wb.save(out)
    return out
