// Power Query M Script: Phase III Clinical Trial Site Screening Funnel, Z-Score Outlier & EVM Pipeline
// Compatible with Power BI Desktop / Excel Get & Transform Data
let
    // 1. Load Raw Site Metadata & Patient Screening Records
    RawSites = Csv.Document(File.Contents("data/raw/sites.csv"), [Delimiter=",", Columns=8, Encoding=65001, QuoteStyle=QuoteStyle.None]),
    PromotedSites = Table.PromoteHeaders(RawSites, [PromoteAllScalars=true]),
    TypedSites = Table.TransformColumnTypes(PromotedSites, {
        {"Site_ID", type text},
        {"Site_Name", type text},
        {"Region", type text},
        {"Country", type text},
        {"Target_Randomized", Int64.Type},
        {"BAC_USD", type number},
        {"Site_CRF_Locked", type text},
        {"Principal_Investigator", type text}
    }),

    RawScreening = Csv.Document(File.Contents("data/raw/patient_screening.csv"), [Delimiter=",", Columns=12, Encoding=65001, QuoteStyle=QuoteStyle.None]),
    PromotedScreening = Table.PromoteHeaders(RawScreening, [PromoteAllScalars=true]),
    TypedScreening = Table.TransformColumnTypes(PromotedScreening, {
        {"Patient_ID", type text},
        {"Site_ID", type text},
        {"Region", type text},
        {"Country", type text},
        {"Period_Num", Int64.Type},
        {"Period_Label", type text},
        {"Screened", Int64.Type},
        {"Eligible", Int64.Type},
        {"Randomized", Int64.Type},
        {"Completed", Int64.Type},
        {"Protocol_Deviation", Int64.Type},
        {"CRF_Locked", type text}
    }),

    // 2. Aggregate Patient Funnel per Site
    SiteFunnelAgg = Table.Group(TypedScreening, {"Site_ID"}, {
        {"Screened", each List.Sum([Screened]), Int64.Type},
        {"Eligible", each List.Sum([Eligible]), Int64.Type},
        {"Randomized", each List.Sum([Randomized]), Int64.Type},
        {"Completed", each List.Sum([Completed]), Int64.Type},
        {"Protocol_Deviations", each List.Sum([Protocol_Deviation]), Int64.Type}
    }),

    AddScreenFailures = Table.AddColumn(SiteFunnelAgg, "Screen_Failures", each [Screened] - [Eligible], Int64.Type),
    AddSFRate = Table.AddColumn(AddScreenFailures, "Screen_Failure_Rate", each if [Screened] > 0 then [Screen_Failures] / [Screened] else 0, type number),
    AddPDRate = Table.AddColumn(AddSFRate, "Protocol_Deviation_Rate", each if [Screened] > 0 then [Protocol_Deviations] / [Screened] else 0, type number),

    // 3. Compute Portfolio Mean & Population StdDev for Z >= 2.0 Outlier Detection
    MeanSF = List.Average(AddPDRate[Screen_Failure_Rate]),
    StdSF = List.StandardDeviation(AddPDRate[Screen_Failure_Rate]),
    MeanPD = List.Average(AddPDRate[Protocol_Deviation_Rate]),
    StdPD = List.StandardDeviation(AddPDRate[Protocol_Deviation_Rate]),

    AddSFZ = Table.AddColumn(AddPDRate, "SF_Z_Score", each if StdSF > 0 then ([Screen_Failure_Rate] - MeanSF) / StdSF else 0, type number),
    AddPDZ = Table.AddColumn(AddSFZ, "PD_Z_Score", each if StdPD > 0 then ([Protocol_Deviation_Rate] - MeanPD) / StdPD else 0, type number),
    AddOutlierFlag = Table.AddColumn(AddPDZ, "Outlier_Flag", each if [SF_Z_Score] >= 2.0 or [PD_Z_Score] >= 2.0 then "OUTLIER" else "NORMAL", type text),

    // 4. Join Monthly EVM Metrics (PV, EV, AC) & Compute CPI, SPI, EAC
    RawEVM = Csv.Document(File.Contents("data/raw/monthly_evm.csv"), [Delimiter=",", Columns=8, Encoding=65001, QuoteStyle=QuoteStyle.None]),
    PromotedEVM = Table.PromoteHeaders(RawEVM, [PromoteAllScalars=true]),
    TypedEVM = Table.TransformColumnTypes(PromotedEVM, {
        {"Site_ID", type text},
        {"PV_USD", type number},
        {"EV_USD", type number},
        {"AC_USD", type number}
    }),
    SiteEVMAgg = Table.Group(TypedEVM, {"Site_ID"}, {
        {"PV_USD", each List.Sum([PV_USD]), type number},
        {"EV_USD", each List.Sum([EV_USD]), type number},
        {"AC_USD", each List.Sum([AC_USD]), type number}
    }),

    JoinedSites = Table.NestedJoin(TypedSites, {"Site_ID"}, AddOutlierFlag, {"Site_ID"}, "Funnel", JoinKind.Inner),
    ExpandedFunnel = Table.ExpandTableColumn(JoinedSites, "Funnel", {
        "Screened", "Eligible", "Randomized", "Completed", "Screen_Failures",
        "Screen_Failure_Rate", "Protocol_Deviations", "Protocol_Deviation_Rate",
        "SF_Z_Score", "PD_Z_Score", "Outlier_Flag"
    }),
    JoinedEVM = Table.NestedJoin(ExpandedFunnel, {"Site_ID"}, SiteEVMAgg, {"Site_ID"}, "EVM", JoinKind.Inner),
    ExpandedEVM = Table.ExpandTableColumn(JoinedEVM, "EVM", {"PV_USD", "EV_USD", "AC_USD"}),

    AddCPI = Table.AddColumn(ExpandedEVM, "CPI", each if [AC_USD] > 0 then [EV_USD] / [AC_USD] else 0, type number),
    AddSPI = Table.AddColumn(AddCPI, "SPI", each if [PV_USD] > 0 then [EV_USD] / [PV_USD] else 0, type number),
    AddEAC = Table.AddColumn(AddSPI, "EAC_USD", each if [CPI] > 0 then [BAC_USD] / [CPI] else [BAC_USD], type number),
    AddDelay = Table.AddColumn(AddEAC, "Est_Delay_Months", each if [SPI] > 0 then (24 / [SPI]) - 24 else 0, type number)
in
    AddDelay
