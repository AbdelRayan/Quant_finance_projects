# Coca-Cola (KO): Draft Investment Memo

## Company snapshot
Coca-Cola is a total beverage company that sells products in more than 200 [FILING_TEXT.business] countries and territories, through brands such as Coca-Cola, Sprite and Fanta. Most of its revenue comes from selling concentrates and syrups to independent bottlers. Concentrate operations were 59 % [FILING_TEXT.mdna] of net operating revenues, and finished-product operations earn higher revenue but lower gross margins. Revenue was $47941m [COMPANY_DATA.revenue FY2025], the system sold 33.8 billion [FILING_TEXT.business] unit cases, and market capitalisation is $415305.7m [COMPANY_DATA.market.market_cap_musd].

## Thesis
- **The franchise has pricing power, but volume is flat.** Revenue still grew 1.9% [COMPANY_DATA.revenue_growth_pct FY2025] while North America unit case volume decreased 1% [FILING_TEXT.mdna]. View: growth now depends on price, not volume.
- **The price assumes far more than the company has delivered.** The reverse DCF implies 19.8% [VALUATION.implied_growth_at_current_price_pct] annual FCF growth. Revenue CAGR over the period was 5.5% [COMPANY_DATA.revenue_cagr_pct FY2021-FY2025].
- **Cash conversion has fallen sharply.** It dropped from 115.2% [COMPANY_DATA.cash_conversion_pct FY2021] to 40.4% [COMPANY_DATA.cash_conversion_pct FY2025]. View: until this is explained, earnings quality is in question.

## Financial trend

| Metric | FY2021 | FY2022 | FY2023 | FY2024 | FY2025 |
|---|---|---|---|---|---|
| Revenue growth % | 17.1 [COMPANY_DATA.revenue_growth_pct FY2021] | 11.3 [COMPANY_DATA.revenue_growth_pct FY2022] | 6.4 [COMPANY_DATA.revenue_growth_pct FY2023] | 2.9 [COMPANY_DATA.revenue_growth_pct FY2024] | 1.9 [COMPANY_DATA.revenue_growth_pct FY2025] |
| Operating margin % | 26.7 [COMPANY_DATA.operating_margin_pct FY2021] | 25.4 [COMPANY_DATA.operating_margin_pct FY2022] | 24.7 [COMPANY_DATA.operating_margin_pct FY2023] | 21.2 [COMPANY_DATA.operating_margin_pct FY2024] | 28.7 [COMPANY_DATA.operating_margin_pct FY2025] |
| FCF margin % | 29.1 [COMPANY_DATA.fcf_margin_pct FY2021] | 22.2 [COMPANY_DATA.fcf_margin_pct FY2022] | 21.3 [COMPANY_DATA.fcf_margin_pct FY2023] | 10.1 [COMPANY_DATA.fcf_margin_pct FY2024] | 11.0 [COMPANY_DATA.fcf_margin_pct FY2025] |
| Cash conversion % | 115.2 [COMPANY_DATA.cash_conversion_pct FY2021] | 99.9 [COMPANY_DATA.cash_conversion_pct FY2022] | 91.0 [COMPANY_DATA.cash_conversion_pct FY2023] | 44.6 [COMPANY_DATA.cash_conversion_pct FY2024] | 40.4 [COMPANY_DATA.cash_conversion_pct FY2025] |

**Growth** has slowed every year.

**Margins** are noisy:
- FY2024 included a $760 million [FILING_TEXT.mdna] BodyArmor impairment.
- FY2025 included a further $960 million [FILING_TEXT.mdna] impairment, yet operating margin still reached a five-year high.

**Cash flow** diverged from earnings:
- Operating cash flow fell from 11599 [COMPANY_DATA.op_cash_flow FY2023] to 6805 [COMPANY_DATA.op_cash_flow FY2024].
- Capex rose to 2112 [COMPANY_DATA.capex FY2025].
- FCF CAGR is -17.2% [COMPANY_DATA.fcf_cagr_pct FY2021-FY2025].

**Balance sheet:** debt jumped from 35547 [COMPANY_DATA.debt FY2023] to 42375 [COMPANY_DATA.debt FY2024].

## Risks
Ranked by severity.

1. **Cash conversion does not recover.** The bear DCF built on latest FCF is $11.52 [VALUATION.dcf.bear.value_per_share]. *Monitor:* quarterly operating cash flow against net income.
2. **IRS tax litigation.** The potential liability is approximately $3.3 billion [FILING_TEXT.risk_factors] plus interest, and could extend to later years. *Monitor:* court rulings and filing disclosures.
3. **Risk to this view: the FCF drop proves one-off.** On normalised FCF of 10211.4 [VALUATION.fcf_normalised_musd], the peer P/E median implies $90.03 [VALUATION.implied_price_from_peers.pe.median], close to the current price. Low beta of 0.262 [COMPANY_DATA.market.beta] could also sustain a defensive premium. *Monitor:* whether FCF margin returns toward earlier levels.
4. **Health and volume pressure.** Risk factors cite weight-loss drugs and sugar taxes. *Monitor:* unit case volume by segment.
5. **Bottler and FX exposure.**
   - One bottler accounted for 10% [FILING_TEXT.risk_factors] of revenues.
   - The five largest bottlers represented 44% [FILING_TEXT.business] of volume.
   - In Latin America, FX was (12) [FILING_TEXT.mdna] against price/mix of 11 [FILING_TEXT.mdna].
   
   *Monitor:* segment FX disclosures.

## Catalysts
- **Next quarterly filings (0–3 months):** these will show whether operating cash flow is normalising.
- **Next 10-K (roughly 2–4 months):** full cash-flow bridge and an update on the BodyArmor trademark, which carries $2,440 million [FILING_TEXT.mdna] and faces likely further impairment if projections miss.
- **IRS appeal outcome:** timing not provided.
- **Rates:** a fall from the 5.08% [VALUATION.risk_free_rate_pct] risk-free rate would lift DCF values. At 6.4% [VALUATION.sensitivity_wacc_axis_pct] WACC, the base-growth value is $65.63 [VALUATION.sensitivity_value_per_share.6.4%.5.5%].

## Valuation view

**DCF scenarios**

| Scenario | Value per share | FCF growth | WACC | Starting FCF |
|---|---|---|---|---|
| Bear | $11.52 [VALUATION.dcf.bear.value_per_share] | 0.0 [VALUATION.dcf.bear.growth] | 0.0836 [VALUATION.dcf.bear.wacc] | Depressed latest FCF of 5296 [VALUATION.dcf.bear.fcf0_musd] |
| Base | $50.64 [VALUATION.dcf.base.value_per_share] | 0.0553 [VALUATION.dcf.base.growth] | 0.0736 [VALUATION.dcf.base.wacc] | Normalised FCF |
| Bull | $85.38 [VALUATION.dcf.bull.value_per_share] | 0.1153 [VALUATION.dcf.bull.growth] | 0.0686 [VALUATION.dcf.bull.wacc] | Normalised FCF |

**Where the price sits**
- The current price of $96.54 [COMPANY_DATA.market.price] is above even the bull case.
- Upside to base is -47.5% [VALUATION.upside_to_base_pct].
- The stock is near its 52-week high of $100.56 [COMPANY_DATA.market.week52_high].

**Peer multiples**
- P/E of 31.7 [COMPANY_DATA.current_pe] is close to the peer median of 29.55 [VALUATION.peer_stats.pe.median].
- EV/sales of 9.25 [COMPANY_DATA.current_ev_sales] is far above the peer median of 2.59 [VALUATION.peer_stats.ev_sales.median].
- View: EV/sales understates value for a concentrate model compared with packaged-food peers.

**What is priced in.** View: the market prices KO as a bond-like compounder. The price needs either a WACC near 5.4% [VALUATION.sensitivity_wacc_axis_pct] or roughly 19.8% [VALUATION.implied_growth_at_current_price_pct] FCF growth. Neither is supported by recent results.

## Draft view
**Avoid** (no new position).

- The price exceeds every DCF scenario, and reported cash conversion of 40.4% [COMPANY_DATA.cash_conversion_pct FY2025] undercuts the quality premium. The P/E cross-check is the only valuation support.
- **What would change my mind:**
  - Evidence that the operating cash flow decline was one-off, with FCF margin recovering toward 21.3% [COMPANY_DATA.fcf_margin_pct FY2023].
  - Or a price pullback toward the peer P/E low-to-p25 range of $70.08 [VALUATION.implied_price_from_peers.pe.low] to $73.28 [VALUATION.implied_price_from_peers.pe.p25].

## Open questions for diligence
1. **Operating cash flow decline.** What drove the fall from 11599 [COMPANY_DATA.op_cash_flow FY2023] to 6805 [COMPANY_DATA.op_cash_flow FY2024]? Were there tax deposits, acquisition-related payments or working capital effects? Not provided.
2. **FY2025 operating income.** What explains the rise to 13762 [COMPANY_DATA.operating_income FY2025] despite the impairment? Were there divestiture or refranchising gains? How much is recurring?
3. **IRS case and cash data.** What is the full scope of the IRS case (subsequent years, interest)? Also reconcile the missing FY2025 marketable securities value [COMPANY_DATA.data_gaps], which affects net debt of 28247 [VALUATION.net_debt_musd].