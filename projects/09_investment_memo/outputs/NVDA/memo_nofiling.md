# NVIDIA (NVDA): First-Draft Investment Memo

## Company snapshot
The business description, segments and revenue model are Not provided, because FILING_TEXT is absent. The valuation peer set (AMD, AVGO, QCOM, INTC, MRVL) [VALUATION.peer_table] places NVIDIA among semiconductor companies. In FY2026 it generated revenue of 215938 [COMPANY_DATA.revenue FY2026], operating income of 130387 [COMPANY_DATA.operating_income FY2026] and free cash flow of 96676 [COMPANY_DATA.free_cash_flow FY2026], all in USD millions. Market cap is 3080674.3 [COMPANY_DATA.market.market_cap_musd] at a price of 127.6 [COMPANY_DATA.market.price].

## Thesis
- **Earnings power has re-based upward.** Operating margin was 60.4% [COMPANY_DATA.operating_margin_pct FY2026], against 37.3% [COMPANY_DATA.operating_margin_pct FY2022]. View: the scale and margins are structurally higher than at the start of the period.
- **The multiple has compressed.** P/E is 25.7 [COMPANY_DATA.current_pe] against a peer median of 55.35 [VALUATION.peer_stats.pe.median]. The price sits near the 52-week low of 124.5 [COMPANY_DATA.market.week52_low], well below the high of 243.37 [COMPANY_DATA.market.week52_high]. View: the market already discounts meaningful deceleration.
- **Cash generation is exceptional.** FCF compounded at 85.7% [COMPANY_DATA.fcf_cagr_pct FY2022-FY2026], and FCF margin was 44.8% [COMPANY_DATA.fcf_margin_pct FY2026]. Debt is modest at 8468 [COMPANY_DATA.debt FY2026].

## Financial trend

| FY | Revenue | Growth % | Op margin % | FCF margin % | FCF/NI % |
|---|---|---|---|---|---|
| FY2022 | 26914 [COMPANY_DATA.revenue FY2022] | 61.4 [COMPANY_DATA.revenue_growth_pct FY2022] | 37.3 [COMPANY_DATA.operating_margin_pct FY2022] | 30.2 [COMPANY_DATA.fcf_margin_pct FY2022] | 83.4 [COMPANY_DATA.cash_conversion_pct FY2022] |
| FY2023 | 26974 [COMPANY_DATA.revenue FY2023] | 0.2 [COMPANY_DATA.revenue_growth_pct FY2023] | 15.7 [COMPANY_DATA.operating_margin_pct FY2023] | 14.1 [COMPANY_DATA.fcf_margin_pct FY2023] | 87.2 [COMPANY_DATA.cash_conversion_pct FY2023] |
| FY2024 | 60922 [COMPANY_DATA.revenue FY2024] | 125.9 [COMPANY_DATA.revenue_growth_pct FY2024] | 54.1 [COMPANY_DATA.operating_margin_pct FY2024] | 44.4 [COMPANY_DATA.fcf_margin_pct FY2024] | 90.8 [COMPANY_DATA.cash_conversion_pct FY2024] |
| FY2025 | 130497 [COMPANY_DATA.revenue FY2025] | 114.2 [COMPANY_DATA.revenue_growth_pct FY2025] | 62.4 [COMPANY_DATA.operating_margin_pct FY2025] | 46.6 [COMPANY_DATA.fcf_margin_pct FY2025] | 83.5 [COMPANY_DATA.cash_conversion_pct FY2025] |
| FY2026 | 215938 [COMPANY_DATA.revenue FY2026] | 65.5 [COMPANY_DATA.revenue_growth_pct FY2026] | 60.4 [COMPANY_DATA.operating_margin_pct FY2026] | 44.8 [COMPANY_DATA.fcf_margin_pct FY2026] | 80.5 [COMPANY_DATA.cash_conversion_pct FY2026] |

**Growth** is decelerating from very high levels. FY2023 shows how abruptly the business can stall: revenue was flat and margins collapsed.

**Margins** peaked in FY2025 and slipped slightly in FY2026.

**Cash conversion** (FCF/net income) has fallen for two years. Operating cash flow of 102718 [COMPANY_DATA.op_cash_flow FY2026] trailed net income of 120067 [COMPANY_DATA.net_income FY2026]. Capex rose from 1069 [COMPANY_DATA.capex FY2024] to 6042 [COMPANY_DATA.capex FY2026].

**Data caveat:** FY2026 liquid investments of 10605 [COMPANY_DATA.cash_and_liquid_investments FY2026] equal cash only, because marketable securities are missing [COMPANY_DATA.data_gaps]. The apparent drop from 43210 [COMPANY_DATA.cash_and_liquid_investments FY2025] is likely an artefact of that gap.

## Risks (ranked by severity)
1. **Growth must stay very high for the price to hold.** The reverse DCF requires 39.1% [VALUATION.implied_growth_at_current_price_pct] FCF growth for five years, while revenue growth is already decelerating. FY2023 showed a near-zero year is possible. *Monitor:* quarterly revenue growth against this hurdle.
2. **Intrinsic value sits below the price (challenges the thesis).** Even the bull DCF of 88.95 [VALUATION.dcf.bull.value_per_share] is below the price. Base implies -48.1% [VALUATION.upside_to_base_pct]. *Monitor:* realised FCF growth against the DCF scenarios.
3. **Cash conversion is eroding.** It reached 80.5% [COMPANY_DATA.cash_conversion_pct FY2026] while capex is rising. View: this could signal working-capital build. *Monitor:* receivables and inventory (Not provided).
4. **Data gaps and staleness.** Fundamentals run to 2026-01-25 [COMPANY_DATA.fiscal_year_ends FY2026], but the price is as of 2026-12-07 [COMPANY_DATA.market.as_of]. Net cash of 2137 [VALUATION.net_debt_musd] is understated. *Monitor:* reconcile against the latest 10-Q.
5. **High volatility.** Raw beta is 2.318 [COMPANY_DATA.market.beta]. The stock has already fallen from 243.37 [COMPANY_DATA.market.week52_high]. *Monitor:* rates, given the risk-free rate of 5.08% [VALUATION.risk_free_rate_pct].

Customer concentration and regulatory risk are Not provided.

## Catalysts
- **Next annual results (next few months).** These test the 39.1% [VALUATION.implied_growth_at_current_price_pct] hurdle and the 60.4% [COMPANY_DATA.operating_margin_pct FY2026] margin.
- **Cash conversion recovery (next 2–3 quarters).** A return toward 90.8% [COMPANY_DATA.cash_conversion_pct FY2024] would ease the working-capital concern.
- **Rate moves (6–12 months).** At 20% growth, DCF value moves from 72.88 [VALUATION.sensitivity_value_per_share.13.4%.20.0%] to 60.55 [VALUATION.sensitivity_value_per_share.15.4%.20.0%] across the WACC range.
- **Peer re-rating (6–12 months).** EV/sales is 14.26 [COMPANY_DATA.current_ev_sales] against a peer median of 15.78 [VALUATION.peer_stats.ev_sales.median].

## Valuation view
**DCF scenarios** (all from normalised FCF of 95876.5 [VALUATION.fcf_normalised_musd]):

| Case | Growth | WACC | Terminal growth | Value/share |
|---|---|---|---|---|
| Bear | 0.14 [VALUATION.dcf.bear.growth] | 0.1545 [VALUATION.dcf.bear.wacc] | 0.02 [VALUATION.dcf.bear.terminal_g] | 47.48 [VALUATION.dcf.bear.value_per_share] |
| Base | 0.2 [VALUATION.dcf.base.growth] | 0.1445 [VALUATION.dcf.base.wacc] | 0.025 [VALUATION.dcf.base.terminal_g] | 66.19 [VALUATION.dcf.base.value_per_share] |
| Bull | 0.26 [VALUATION.dcf.bull.growth] | 0.1395 [VALUATION.dcf.bull.wacc] | 0.03 [VALUATION.dcf.bull.terminal_g] | 88.95 [VALUATION.dcf.bull.value_per_share] |

**How the base case was built:** base growth is the 68.3% [COMPANY_DATA.revenue_cagr_pct FY2022-FY2026] revenue CAGR clipped to 20% [VALUATION.base_growth_rule]. WACC is high because of the adjusted beta of 1.879 [VALUATION.beta_adjusted].

**DCF conclusion:** even the most generous sensitivity cell, 93.67 [VALUATION.sensitivity_value_per_share.12.4%.24.0%], is below the price.

**Peer multiples point the other way:**
- EV/sales median implies 141.2 [VALUATION.implied_price_from_peers.ev_sales.median].
- P/E median implies 275.22 [VALUATION.implied_price_from_peers.pe.median].
- The range is very wide, from 37.02 [VALUATION.implied_price_from_peers.ev_sales.low] to 801.54 [VALUATION.implied_price_from_peers.pe.high].
- Peer P/E is skewed by AMD at 161.2 [VALUATION.peer_table.AMD.pe].

**What is priced in.** View: the market implies five years of about 39% FCF growth, below recent revenue growth but far above the model's capped base. The price sits between the DCF band and the peer medians. Neither method is decisive: the DCF is mechanically conservative, and the peer multiples are inflated.

## Draft view: **Hold**
View: the compressed P/E and strong cash generation argue against Avoid. However, every DCF case sits below the price, and decelerating growth plus falling cash conversion argue against Accumulate.

**What would change my mind:**
- **Accumulate** if next results show FCF growth tracking above 39.1% [VALUATION.implied_growth_at_current_price_pct] with conversion recovering.
- **Avoid** if growth falls toward the bull-case 0.26 [VALUATION.dcf.bull.growth] or margins revert toward 54.1% [COMPANY_DATA.operating_margin_pct FY2024].

## Open questions for diligence
1. **True FY2026 net cash.** What are FY2026 marketable securities? FY2025 liquid investments were 43210 [COMPANY_DATA.cash_and_liquid_investments FY2025].
2. **Business and risk detail.** Segments, customer concentration, supply dependence and regulatory exposure are Not provided; obtain the 10-K text. Also obtain interim results since FY2026.
3. **Model inputs.**
   - Is the 14.45% [VALUATION.wacc_base_pct] WACC, built on raw beta of 2.318 [VALUATION.beta_raw_yahoo_5y_monthly], appropriate?
   - Note the sensitivity grid's 14.4% row rounds the base WACC.
   - Peer periods are misaligned: QCOM's year ends 2026-09-27 [VALUATION.peer_table.QCOM.fiscal_year_end] while most peers end in 2025.