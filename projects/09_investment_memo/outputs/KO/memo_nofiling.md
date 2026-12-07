# KO (Coca-Cola): First-Draft Memo

## Company snapshot
Coca-Cola (KO) is a beverage company. The detailed business and segment description is Not provided, because FILING_TEXT is absent [FILING_TEXT]. The company earns revenue from beverage sales, but its revenue mix and model are Not provided [FILING_TEXT]. On scale, it reported revenue of $47,941m [COMPANY_DATA.revenue FY2025] and net income of $13,107m [COMPANY_DATA.net_income FY2025], and has a market cap of $415,305.7m [COMPANY_DATA.market.market_cap_musd].

## Thesis
- **Reported profitability is at a cycle high, but cash has not followed.** Operating margin reached 28.7% [COMPANY_DATA.operating_margin_pct FY2025], up from 21.2% [COMPANY_DATA.operating_margin_pct FY2024]. Yet cash conversion was only 40.4% [COMPANY_DATA.cash_conversion_pct FY2025], against 115.2% [COMPANY_DATA.cash_conversion_pct FY2021]. View: earnings quality needs explaining before the margin print can be trusted.
- **Growth has decelerated every year.** Revenue growth fell from 17.1% [COMPANY_DATA.revenue_growth_pct FY2021] to 1.9% [COMPANY_DATA.revenue_growth_pct FY2025]. View: the five-year CAGR of 5.5% [COMPANY_DATA.revenue_cagr_pct FY2021-FY2025] is flattered by the early rebound year and overstates run-rate growth.
- **The price embeds aggressive expectations.** The reverse DCF requires 19.8% [VALUATION.implied_growth_at_current_price_pct] annual FCF growth. That is far above any growth rate in the history. The price of $96.54 [VALUATION.current_price] also sits above even the bull DCF of $85.38 [VALUATION.dcf.bull.value_per_share].

## Financial trend
**Growth.** Revenue rose from $38,655m [COMPANY_DATA.revenue FY2021] to $47,941m [COMPANY_DATA.revenue FY2025], but growth slowed in each year.

**Margins.** Operating margin drifted down from 26.7% [COMPANY_DATA.operating_margin_pct FY2021] to 21.2% [COMPANY_DATA.operating_margin_pct FY2024], then jumped to 28.7% [COMPANY_DATA.operating_margin_pct FY2025]. Net margin followed a similar pattern and ended at 27.3% [COMPANY_DATA.net_margin_pct FY2025]. The cause of the jump is Not provided [FILING_TEXT].

**Cash conversion.** This is the core concern.
- Operating cash flow fell from $11,599m [COMPANY_DATA.op_cash_flow FY2023] to $6,805m [COMPANY_DATA.op_cash_flow FY2024] and was $7,408m [COMPANY_DATA.op_cash_flow FY2025].
- Capex rose steadily, to $2,112m [COMPANY_DATA.capex FY2025].
- FCF fell from $11,258m [COMPANY_DATA.free_cash_flow FY2021] to $5,296m [COMPANY_DATA.free_cash_flow FY2025], a CAGR of -17.2% [COMPANY_DATA.fcf_cagr_pct FY2021-FY2025].
- FCF margin fell to 11.0% [COMPANY_DATA.fcf_margin_pct FY2025], from 29.1% [COMPANY_DATA.fcf_margin_pct FY2021].

**Balance sheet.** Debt rose to $42,375m [COMPANY_DATA.debt FY2024] from $35,547m [COMPANY_DATA.debt FY2023]. Net debt was $28,247m [COMPANY_DATA.net_debt FY2025]. FY2020 financials are Not provided.

## Risks
Risks are ranked by severity.

1. **Multiple compression.** P/E is 31.7 [COMPANY_DATA.current_pe] against a peer median of 29.55 [VALUATION.peer_stats.pe.median]. The implied growth of 19.8% [VALUATION.implied_growth_at_current_price_pct] leaves little room for disappointment. *Monitor:* P/E premium versus peers and the reverse-DCF growth rate after each print.
2. **Counter-thesis: the cash dip proves one-off.** If FCF reverts toward the normalised $10,211.4m [VALUATION.fcf_normalised_musd], the cash concern disappears. A low beta of 0.262 [COMPANY_DATA.market.beta] could also sustain a defensive premium. The peer-median P/E already implies $90.03 [VALUATION.implied_price_from_peers.pe.median], close to the current price. This could make "Avoid" wrong. *Monitor:* quarterly operating cash flow versus net income.
3. **Persistently weak cash conversion.** If 40.4% [COMPANY_DATA.cash_conversion_pct FY2025] is structural, even the base DCF of $50.64 [VALUATION.dcf.base.value_per_share] is generous, because it assumes normalised FCF. *Monitor:* cash conversion and FCF margin.
4. **Margin reversion.** The FY2025 operating margin of 28.7% [COMPANY_DATA.operating_margin_pct FY2025] follows a low of 21.2% [COMPANY_DATA.operating_margin_pct FY2024], and the driver is unexplained. *Monitor:* the operating margin trend and any disclosed non-recurring items.
5. **Leverage and rates.** Debt is $42,119m [COMPANY_DATA.debt FY2025] with a risk-free rate of 5.08% [VALUATION.risk_free_rate_pct]. A data gap also exists: there is no marketable securities value for FY2025 [COMPANY_DATA.data_gaps], so net debt may be mis-stated. *Monitor:* the debt trajectory and refinancing disclosures.

## Catalysts
- **Next quarterly reports (near term).** These should show whether operating cash flow recovers toward net income.
- **Next annual report (within the coming year).** It should explain the FY2024–FY2025 cash shortfall and the margin jump.
- **Revenue trajectory (next few quarters).** Further deceleration below 1.9% [COMPANY_DATA.revenue_growth_pct FY2025] would pressure the premium.
- **Rate moves (ongoing).** Lower rates would lift DCF values, given high sensitivity to WACC.

## Valuation view
| Scenario | Growth | Terminal g | WACC | FCF0 | Value/share |
|---|---|---|---|---|---|
| Bear | 0.0 [VALUATION.dcf.bear.growth] | 0.02 [VALUATION.dcf.bear.terminal_g] | 0.0836 [VALUATION.dcf.bear.wacc] | 5296.0 [VALUATION.dcf.bear.fcf0_musd] | 11.52 [VALUATION.dcf.bear.value_per_share] |
| Base | 0.0553 [VALUATION.dcf.base.growth] | 0.025 [VALUATION.dcf.base.terminal_g] | 0.0736 [VALUATION.dcf.base.wacc] | 10211.4 [VALUATION.dcf.base.fcf0_musd] | 50.64 [VALUATION.dcf.base.value_per_share] |
| Bull | 0.1153 [VALUATION.dcf.bull.growth] | 0.03 [VALUATION.dcf.bull.terminal_g] | 0.0686 [VALUATION.dcf.bull.wacc] | 10211.4 [VALUATION.dcf.bull.fcf0_musd] | 85.38 [VALUATION.dcf.bull.value_per_share] |

**Where the price sits.** The current price of $96.54 [VALUATION.current_price] is above all three cases. Downside to base is -47.5% [VALUATION.upside_to_base_pct]. In the sensitivity grid, values reach the price only at 5.4% WACC with growth of 7.5% or more, which gives $100.23 [VALUATION.sensitivity_value_per_share.5.4%.7.5%].

**Peers.** The P/E-based implied range is $70.08 [VALUATION.implied_price_from_peers.pe.low] to $143.2 [VALUATION.implied_price_from_peers.pe.high]. EV/sales of 9.25 [COMPANY_DATA.current_ev_sales] compares with a peer median of 2.59 [VALUATION.peer_stats.ev_sales.median]. View: EV/sales is a poor yardstick for a high-margin peer. Only MNST at 10.54 [VALUATION.peer_table.MNST.ev_sales] is comparable.

**What is priced in.** View: the market prices KO as a bond-like compounder with cash flow fully normalising, plus a low discount rate. The stock trades near its 52-week high of $100.56 [COMPANY_DATA.market.week52_high].

## Draft view
**Avoid.**

The price exceeds the bull DCF and requires 19.8% [VALUATION.implied_growth_at_current_price_pct] FCF growth, while reported cash conversion fell to 40.4% [COMPANY_DATA.cash_conversion_pct FY2025]. View: the premium rests on cash flow normalising, which the data does not yet show.

**What would change my mind:**
- Evidence that the FY2024–FY2025 operating cash flow shortfall was one-off, with cash conversion returning toward 91.0% [COMPANY_DATA.cash_conversion_pct FY2023].
- A pullback toward the peer P/E p25 implied price of $73.28 [VALUATION.implied_price_from_peers.pe.p25].

## Open questions for diligence
1. **Why did operating cash flow drop?** It fell to $6,805m [COMPANY_DATA.op_cash_flow FY2024] while net income held at $10,631m [COMPANY_DATA.net_income FY2024]. Was this a one-off payment, working capital, or a structural change? FILING_TEXT was Not provided.
2. **What drove the FY2025 operating margin of 28.7% [COMPANY_DATA.operating_margin_pct FY2025]?** Is it recurring or driven by gains?
3. **Is net debt accurate?** The FY2025 marketable securities gap [COMPANY_DATA.data_gaps] needs checking. Also confirm the use of the debt increase to $42,375m [COMPANY_DATA.debt FY2024].