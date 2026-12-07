# Microsoft (MSFT): Draft Investment Memo

## Company snapshot
What Microsoft does and its segment mix are Not provided, because FILING_TEXT was not supplied. How it makes money is also Not provided beyond reported totals: FY2026 revenue was $331,839m [COMPANY_DATA.revenue FY2026] and operating income was $155,237m [COMPANY_DATA.operating_income FY2026]. On scale, market capitalisation is $3,407,657.8m [COMPANY_DATA.market.market_cap_musd] at a share price of $458.87 [COMPANY_DATA.market.price], as of 2026-12-07 [COMPANY_DATA.market.as_of].

## Thesis
- **Growth is reaccelerating with operating leverage.** Revenue growth recovered from 6.9% [COMPANY_DATA.revenue_growth_pct FY2023] to 17.8% [COMPANY_DATA.revenue_growth_pct FY2026]. Operating margin rose from 41.8% [COMPANY_DATA.operating_margin_pct FY2023] to 46.8% [COMPANY_DATA.operating_margin_pct FY2026].
- **Heavy investment is absorbing the earnings growth.** Capex rose from $23,886m [COMPANY_DATA.capex FY2022] to $115,948m [COMPANY_DATA.capex FY2026]. As a result, free cash flow (FCF) grew at only a 0.7% CAGR [COMPANY_DATA.fcf_cagr_pct FY2022-FY2026], against 13.7% revenue CAGR [COMPANY_DATA.revenue_cagr_pct FY2022-FY2026].
- **The price assumes the investment pays off strongly.** A reverse DCF implies 28.0% [VALUATION.implied_growth_at_current_price_pct] five-year FCF growth. The base case uses 0.1374 [VALUATION.dcf.base.growth].
- View: The business is high quality, but at today's price the debate is entirely about returns on the capex step-up.

## Financial trend

| FY | Rev growth % | Op margin % | FCF margin % | Cash conversion % |
|---|---|---|---|---|
| 2022 | 18.0 [COMPANY_DATA.revenue_growth_pct FY2022] | 42.1 [COMPANY_DATA.operating_margin_pct FY2022] | 32.9 [COMPANY_DATA.fcf_margin_pct FY2022] | 89.6 [COMPANY_DATA.cash_conversion_pct FY2022] |
| 2023 | 6.9 [COMPANY_DATA.revenue_growth_pct FY2023] | 41.8 [COMPANY_DATA.operating_margin_pct FY2023] | 28.1 [COMPANY_DATA.fcf_margin_pct FY2023] | 82.2 [COMPANY_DATA.cash_conversion_pct FY2023] |
| 2024 | 15.7 [COMPANY_DATA.revenue_growth_pct FY2024] | 44.6 [COMPANY_DATA.operating_margin_pct FY2024] | 30.2 [COMPANY_DATA.fcf_margin_pct FY2024] | 84.0 [COMPANY_DATA.cash_conversion_pct FY2024] |
| 2025 | 14.9 [COMPANY_DATA.revenue_growth_pct FY2025] | 45.6 [COMPANY_DATA.operating_margin_pct FY2025] | 25.4 [COMPANY_DATA.fcf_margin_pct FY2025] | 70.3 [COMPANY_DATA.cash_conversion_pct FY2025] |
| 2026 | 17.8 [COMPANY_DATA.revenue_growth_pct FY2026] | 46.8 [COMPANY_DATA.operating_margin_pct FY2026] | 20.2 [COMPANY_DATA.fcf_margin_pct FY2026] | 50.1 [COMPANY_DATA.cash_conversion_pct FY2026] |

FY2021 financials are Not provided.

- **Growth and margins:** Both are strong and improving.
- **Cash conversion (FCF / net income):** This has deteriorated sharply. FCF fell from $74,071m [COMPANY_DATA.free_cash_flow FY2024] to $66,987m [COMPANY_DATA.free_cash_flow FY2026], even as operating cash flow reached $182,935m [COMPANY_DATA.op_cash_flow FY2026].
- **Net margin:** It jumped to 40.3% [COMPANY_DATA.net_margin_pct FY2026] from 36.1% [COMPANY_DATA.net_margin_pct FY2025]. Operating margin rose by much less over the same period.
- View: The net-margin jump suggests possible non-operating items, which need explaining.

## Risks
Ranked by severity.

1. **Capex fails to earn adequate returns.** FCF margin has already compressed to 20.2% [COMPANY_DATA.fcf_margin_pct FY2026]. If FCF stays near latest levels, the bear DCF of $131.29 [VALUATION.dcf.bear.value_per_share] becomes relevant.
   - Monitor: quarterly capex against revenue growth and FCF margin.
2. **The multiple de-rates.** The price sits above even the bull DCF of $385.93 [VALUATION.dcf.bull.value_per_share]. The 52-week range of $349.2 [COMPANY_DATA.market.week52_low] to $559.15 [COMPANY_DATA.market.week52_high] shows sentiment swings.
   - Monitor: reported growth against the 28.0% [VALUATION.implied_growth_at_current_price_pct] hurdle.
3. **Rates rise or stay high.** The risk-free rate is 5.08% [VALUATION.risk_free_rate_pct]. At 12.2% [VALUATION.sensitivity_wacc_axis_pct] WACC, base-growth value is $212.25 [VALUATION.sensitivity_value_per_share 12.2% / 13.7%].
   - Monitor: the 10-year Treasury yield.
4. **Earnings quality.** Net income grew to $133,749m [COMPANY_DATA.net_income FY2026] from $101,832m [COMPANY_DATA.net_income FY2025], faster than operating income. This flatters the P/E of 25.5 [COMPANY_DATA.current_pe].
   - Monitor: non-operating income disclosures (filing Not provided).
5. **The balance-sheet cushion is shrinking.** Cash and liquid investments fell from $94,565m [COMPANY_DATA.cash_and_liquid_investments FY2025] to $76,843m [COMPANY_DATA.cash_and_liquid_investments FY2026].
   - Monitor: net cash, against $-36,549m net debt [COMPANY_DATA.net_debt FY2026].

Filing-disclosed risk factors are Not provided.

## Catalysts
View: All timeframes below are rough estimates.

- **Next 1–2 quarters:** FY2027 interim results showing whether capex growth moderates.
- **Around 6–9 months:** FY2027 year-end results, the first full-year test of FCF recovery after FY2026's $66,987m [COMPANY_DATA.free_cash_flow FY2026].
- **Ongoing:** Rate moves. Each 1-point WACC change shifts base value by roughly $30–40 per share (e.g. $269.59 [VALUATION.sensitivity_value_per_share 10.2% / 13.7%] versus $237.6 [VALUATION.sensitivity_value_per_share 11.2% / 13.7%]).
- **Within 12 months:** The FY2027 10-K, which would clarify segment economics (currently Not provided).

## Valuation view
**DCF scenarios**

| Case | FCF growth | WACC | FCF starting point | Value per share |
|---|---|---|---|---|
| Bear | 0.0774 [VALUATION.dcf.bear.growth] | 0.1121 [VALUATION.dcf.bear.wacc] | Latest FCF | $131.29 [VALUATION.dcf.bear.value_per_share] |
| Base | 0.1374 [VALUATION.dcf.base.growth] | 0.1021 [VALUATION.dcf.base.wacc] | Normalised FCF of $93,246.8m [VALUATION.fcf_normalised_musd] | $269.59 [VALUATION.dcf.base.value_per_share] |
| Bull | 0.1974 [VALUATION.dcf.bull.growth] | 0.0971 [VALUATION.dcf.bull.wacc] | Normalised FCF | $385.93 [VALUATION.dcf.bull.value_per_share] |

- The current price of $458.87 [VALUATION.current_price] is -41.2% [VALUATION.upside_to_base_pct] versus base and sits above every scenario.
- Even the most generous sensitivity cell, $430.44 [VALUATION.sensitivity_value_per_share 8.2% / 17.7%], is below the price.

**Peer multiples**
- EV/Sales of 10.16 [COMPANY_DATA.current_ev_sales] compares with a peer median of 3.9 [VALUATION.peer_stats.ev_sales.median].
- P/E of 25.5 [COMPANY_DATA.current_pe] sits between the peer p75 of 24.7 [VALUATION.peer_stats.pe.p75] and the high of 26.9 [VALUATION.peer_stats.pe.high].
- Only the peer-high P/E implies a price above today, at $484.48 [VALUATION.implied_price_from_peers.pe.high].

View: The market is pricing in sustained ~28% FCF growth, meaning the capex wave converts into cash quickly. Earnings-based multiples look fair; cash-based measures look stretched.

## Draft view
**Avoid (for new capital at current price).**

The business is compounding revenue at 13.7% [COMPANY_DATA.revenue_cagr_pct FY2022-FY2026] with expanding margins. However, the price exceeds the bull DCF and requires FCF growth far above the 0.7% [COMPANY_DATA.fcf_cagr_pct FY2022-FY2026] achieved recently.

What would change my mind:
- FCF margin recovering toward the levels implied by normalised FCF of $93,246.8m [VALUATION.fcf_normalised_musd], or
- The price moving toward the bull value of $385.93 [VALUATION.dcf.bull.value_per_share].

## Open questions for diligence
1. **What drove the net-margin jump?** Net margin reached 40.3% [COMPANY_DATA.net_margin_pct FY2026]. Is any of it one-off or non-operating?
2. **How is capex split between maintenance and growth?** What guidance exists on capex beyond $115,948m [COMPANY_DATA.capex FY2026]? Is there evidence of returns (e.g. backlog or contracted revenue)? Not provided.
3. **Is the discount rate appropriate?** Is a WACC of 10.21% [VALUATION.wacc_base_pct], built on a 5.0% [VALUATION.equity_risk_premium_pct] ERP and 5.08% [VALUATION.risk_free_rate_pct] risk-free rate, right for this business? The DCF conclusion is highly sensitive to it.