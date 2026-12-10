# KO (Coca-Cola) — First-Draft Investment Memo

## Company snapshot
Coca-Cola is a global beverage company whose products are sold in more than 200 [FILING_TEXT.business] countries and territories, mainly through independent bottlers. It earns money from two lines of business:
- **Concentrate operations:** selling concentrates and syrups to bottlers, at higher gross margins.
- **Finished product operations:** selling finished beverages, mostly through consolidated bottling, with higher revenue but lower gross margins.

Scale: FY2025 revenue was $47,941M [COMPANY_DATA.revenue FY2025], net income $13,107M [COMPANY_DATA.net_income FY2025] and market cap $415,305.7M [COMPANY_DATA.market.market_cap_musd].

## Thesis
- **Advantaged business model.** The system sold 33.8 billion [FILING_TEXT.business] unit cases. Operating margin reached 28.7% [COMPANY_DATA.operating_margin_pct FY2025]. View: the asset-light model supports durable returns.
- **Growth is slowing.** Revenue growth fell from 17.1% [COMPANY_DATA.revenue_growth_pct FY2021] to 1.9% [COMPANY_DATA.revenue_growth_pct FY2025]. Unit case volume "was even" [FILING_TEXT.mdna] in 2025. View: future growth depends on pricing rather than volume.
- **The stock prices in far more than history delivers.** The reverse DCF implies 19.8% [VALUATION.implied_growth_at_current_price_pct] FCF growth. The 5-year revenue CAGR is 5.5% [COMPANY_DATA.revenue_cagr_pct FY2021-FY2025].

## Financial trend
Only FY2021–FY2025 data is provided. FY2020 is Not provided.

| % | FY2021 | FY2022 | FY2023 | FY2024 | FY2025 |
|---|---|---|---|---|---|
| Revenue growth | 17.1 [COMPANY_DATA.revenue_growth_pct FY2021] | 11.3 [COMPANY_DATA.revenue_growth_pct FY2022] | 6.4 [COMPANY_DATA.revenue_growth_pct FY2023] | 2.9 [COMPANY_DATA.revenue_growth_pct FY2024] | 1.9 [COMPANY_DATA.revenue_growth_pct FY2025] |
| Op margin | 26.7 [COMPANY_DATA.operating_margin_pct FY2021] | 25.4 [COMPANY_DATA.operating_margin_pct FY2022] | 24.7 [COMPANY_DATA.operating_margin_pct FY2023] | 21.2 [COMPANY_DATA.operating_margin_pct FY2024] | 28.7 [COMPANY_DATA.operating_margin_pct FY2025] |
| FCF margin | 29.1 [COMPANY_DATA.fcf_margin_pct FY2021] | 22.2 [COMPANY_DATA.fcf_margin_pct FY2022] | 21.3 [COMPANY_DATA.fcf_margin_pct FY2023] | 10.1 [COMPANY_DATA.fcf_margin_pct FY2024] | 11.0 [COMPANY_DATA.fcf_margin_pct FY2025] |
| Cash conversion | 115.2 [COMPANY_DATA.cash_conversion_pct FY2021] | 99.9 [COMPANY_DATA.cash_conversion_pct FY2022] | 91.0 [COMPANY_DATA.cash_conversion_pct FY2023] | 44.6 [COMPANY_DATA.cash_conversion_pct FY2024] | 40.4 [COMPANY_DATA.cash_conversion_pct FY2025] |

**Growth.** Revenue growth slowed every year. In 2025, revenue rose by "$880 million, or 2%" [FILING_TEXT.mdna], while concentrate sales volume "grew 1%" [FILING_TEXT.mdna].

**Margins.** Operating margin dipped in FY2024, which included a $760 million [FILING_TEXT.mdna] BodyArmor impairment. It then rebounded in FY2025 despite a further $960 million [FILING_TEXT.mdna] impairment. The inputs do not explain the rebound.

**Cash conversion.** This is the key issue:
- Operating cash flow fell from $11,599M [COMPANY_DATA.op_cash_flow FY2023] to $7,408M [COMPANY_DATA.op_cash_flow FY2025].
- Capex rose from $1,367M [COMPANY_DATA.capex FY2021] to $2,112M [COMPANY_DATA.capex FY2025].
- FCF CAGR is -17.2% [COMPANY_DATA.fcf_cagr_pct FY2021-FY2025].
- Net debt is $28,247M [COMPANY_DATA.net_debt FY2025].

## Risks
Ranked by severity.

1. **Structural cash-conversion break.** If FCF stays near $5,296M [VALUATION.fcf_latest_musd], the bear value is $11.52 [VALUATION.dcf.bear.value_per_share].
   - *Monitor:* quarterly operating cash flow versus net income.
2. **IRS tax litigation.** The IRS claim is approximately $3.3 billion [FILING_TEXT.risk_factors] plus interest. The Tax Court has largely sided with the IRS, and the dispute could extend to later years.
   - *Monitor:* appeal rulings and any scope expansion.
3. **Risk to our own view: the stock may not be expensive.** At a 5.4% WACC, the sensitivity grid gives $91.10 [VALUATION.sensitivity_value_per_share.5.4%.5.5%] to $110.05 [VALUATION.sensitivity_value_per_share.5.4%.9.5%]. Raw beta is 0.262 [COMPANY_DATA.market.beta]. View: a defensive compounder may deserve a lower discount rate than our 7.36% [VALUATION.wacc_base_pct], and avoiding it carries opportunity cost.
   - *Monitor:* the 10-year Treasury yield, currently 5.08% [VALUATION.risk_free_rate_pct].
4. **Demand erosion.** Risk factors cite health concerns, weight-loss drugs and sugar taxes. North America unit case volume "decreased 1%" [FILING_TEXT.mdna], and Mexico showed a "decline of 4%" [FILING_TEXT.mdna].
   - *Monitor:* unit case volume by segment.
5. **Bottler concentration and brand impairments.** One bottler accounted for 10% [FILING_TEXT.risk_factors] of revenue. The top five bottlers represent 44% [FILING_TEXT.business] of volume. The BodyArmor trademark still carries $2,440 million [FILING_TEXT.mdna] of book value.
   - *Monitor:* bottler results and impairment disclosures.

## Catalysts
- **Next 1–2 quarterly reports:** evidence on whether operating cash flow normalizes.
- **Q3 2026–Q1 2027:** annual impairment test and the FY2026 10-K. BodyArmor is the main risk to watch.
- **12–24 months:** IRS appeal developments. Timing is uncertain.
- **2026–2027:** country-level adoption of the OECD Pillar Two "side-by-side" framework, which largely exempts U.S.-headquartered companies [FILING_TEXT.risk_factors].

## Valuation view
| Case | Starting FCF | Growth / WACC | Value per share |
|---|---|---|---|
| Bear | Latest FCF | Zero growth, higher WACC | $11.52 [VALUATION.dcf.bear.value_per_share] |
| Base | Normalised FCF of $10,211.4M [VALUATION.fcf_normalised_musd] | Revenue-CAGR growth, 7.36% [VALUATION.wacc_base_pct] WACC | $50.64 [VALUATION.dcf.base.value_per_share] |
| Bull | Normalised FCF | Faster growth, lower WACC | $85.38 [VALUATION.dcf.bull.value_per_share] |

**Where the price sits.** The current price of $96.54 [COMPANY_DATA.market.price] is above the bull case. It is -47.5% [VALUATION.upside_to_base_pct] versus the base case and near the 52-week high of $100.56 [COMPANY_DATA.market.week52_high].

**Multiples.**
- The P/E of 31.7 [COMPANY_DATA.current_pe] is above the peer median of 29.55 [VALUATION.peer_stats.pe.median]. That median implies $90.03 [VALUATION.implied_price_from_peers.pe.median].
- EV/sales implies $22.30 [VALUATION.implied_price_from_peers.ev_sales.median]. View: this is not meaningful given KO's concentrate model.

**What is priced in.** View: the market assumes some combination of a very low discount rate and FCF growth well above recent revenue growth.

## Draft view: **Avoid** (for new capital)
Every valuation method we have prices KO below $96.54 [COMPANY_DATA.market.price], and FCF conversion has fallen to 40.4% [COMPANY_DATA.cash_conversion_pct FY2025] for unexplained reasons. Franchise quality is not in question, but the entry price leaves no margin of safety.

**What would change my mind:**
- A pullback toward the peer P/E p25 implied price of $73.28 [VALUATION.implied_price_from_peers.pe.p25].
- Proof that the cash shortfall was one-off, combined with volume re-accelerating.

## Open questions for diligence
1. **Why did operating cash flow fall?** It dropped from $11,599M [COMPANY_DATA.op_cash_flow FY2023] to $6,805M [COMPANY_DATA.op_cash_flow FY2024]. Was this a one-off payment, a working-capital swing or a structural change?
2. **What drove the FY2025 margin rebound?** The 28.7% [COMPANY_DATA.operating_margin_pct FY2025] margin came despite a large impairment. Does it include gains from refranchising or divestitures (India, Nigeria)? If so, what is the clean run-rate?
3. **Why did debt rise, and are the inputs current?** Debt rose to $42,375M [COMPANY_DATA.debt FY2024]. FY2025 marketable securities are missing [COMPANY_DATA.data_gaps]. Price data is as of 2026-12-07 [COMPANY_DATA.market.as_of], but FY2026 interim results are Not provided.