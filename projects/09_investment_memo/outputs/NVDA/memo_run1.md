# NVIDIA (NVDA): First-Draft Investment Memo

**Data caveat:** Market data is as of 2026-12-07 [COMPANY_DATA.market.as_of]. The latest financials are from the 10-K filed 2026-02-25 [FILING_TEXT.source]. Results for the quarters in between are Not provided.

## Company snapshot
NVIDIA sells accelerated-computing platforms: GPUs, CPUs, networking and the CUDA software stack. It calls itself "a data center scale AI infrastructure company" [FILING_TEXT.business]. It is fabless and earns money from chips, rack-scale systems, networking and software licences, reported in two segments:
- Compute & Networking: revenue $ 193,479 [FILING_TEXT.mdna] (USD millions)
- Graphics: revenue 22,459 [FILING_TEXT.mdna] (USD millions)

FY2026 revenue was 215,938 [COMPANY_DATA.revenue FY2026] and net income 120,067 [COMPANY_DATA.net_income FY2026], against a market cap of 3,080,674.3 [COMPANY_DATA.market.market_cap_musd] (all USD millions).

## Thesis
- **Exceptional economics.**
  - Operating margin was 60.4% [COMPANY_DATA.operating_margin_pct FY2026].
  - Free cash flow (FCF) was 96,676 [COMPANY_DATA.free_cash_flow FY2026] on capex of only 6,042 [COMPANY_DATA.capex FY2026].
  - View: the fabless model converts AI demand into cash unusually efficiently.
- **Growth is still strong and broadening.**
  - Revenue grew 65.5% [COMPANY_DATA.revenue_growth_pct FY2026].
  - Data Center networking grew 142% [FILING_TEXT.mdna].
  - The Rubin platform promises "up to a 10x reduction in cost per token" [FILING_TEXT.business].
  - View: the annual product cadence sustains upgrade demand.
- **The multiple has reset.**
  - P/E is 25.7 [COMPANY_DATA.current_pe] versus a peer median of 55.35 [VALUATION.peer_stats.pe.median].
  - The price of 127.6 [COMPANY_DATA.market.price] sits near the 52-week low of 124.5 [COMPANY_DATA.market.week52_low].
  - View: the DCF still says the stock is expensive (see Valuation view), so the thesis depends on how long growth lasts, not on the multiple.

## Financial trend

| % | FY2022 | FY2023 | FY2024 | FY2025 | FY2026 |
|---|---|---|---|---|---|
| Revenue growth | 61.4 [COMPANY_DATA.revenue_growth_pct FY2022] | 0.2 [COMPANY_DATA.revenue_growth_pct FY2023] | 125.9 [COMPANY_DATA.revenue_growth_pct FY2024] | 114.2 [COMPANY_DATA.revenue_growth_pct FY2025] | 65.5 [COMPANY_DATA.revenue_growth_pct FY2026] |
| Operating margin | 37.3 [COMPANY_DATA.operating_margin_pct FY2022] | 15.7 [COMPANY_DATA.operating_margin_pct FY2023] | 54.1 [COMPANY_DATA.operating_margin_pct FY2024] | 62.4 [COMPANY_DATA.operating_margin_pct FY2025] | 60.4 [COMPANY_DATA.operating_margin_pct FY2026] |
| FCF margin | 30.2 [COMPANY_DATA.fcf_margin_pct FY2022] | 14.1 [COMPANY_DATA.fcf_margin_pct FY2023] | 44.4 [COMPANY_DATA.fcf_margin_pct FY2024] | 46.6 [COMPANY_DATA.fcf_margin_pct FY2025] | 44.8 [COMPANY_DATA.fcf_margin_pct FY2026] |
| FCF / net income | 83.4 [COMPANY_DATA.cash_conversion_pct FY2022] | 87.2 [COMPANY_DATA.cash_conversion_pct FY2023] | 90.8 [COMPANY_DATA.cash_conversion_pct FY2024] | 83.5 [COMPANY_DATA.cash_conversion_pct FY2025] | 80.5 [COMPANY_DATA.cash_conversion_pct FY2026] |

**Growth.** Revenue CAGR was 68.3% [COMPANY_DATA.revenue_cagr_pct FY2022-FY2026] and FCF CAGR 85.7% [COMPANY_DATA.fcf_cagr_pct FY2022-FY2026]. FY2023 shows how cyclical the business can be: margins collapsed when growth stalled.

**Margins.** Operating margin peaked in FY2025. Gross margin fell to 71.1% [FILING_TEXT.mdna] from 75.0% [FILING_TEXT.mdna], partly because of a $4.5 billion [FILING_TEXT.mdna] H20 charge.

**Cash conversion.** FCF/net income dipped because net income includes other income of 9,022 [FILING_TEXT.mdna], mostly unrealized investment gains. View: reported EPS is somewhat flattered.

**FCF scope.** FCF also excludes $17.5 billion [FILING_TEXT.mdna] of private investments and the Groq licence, both booked in investing cash flow.

**Data gap.** FY2026 liquid investments show 10,605 [COMPANY_DATA.cash_and_liquid_investments FY2026] because marketable securities of 51,951 [FILING_TEXT.mdna] are missing. The filing reports $62.6 billion [FILING_TEXT.mdna] of cash plus marketable securities.

## Risks (ranked by severity)
1. **Customer concentration and self-financed demand.** This risk directly challenges the thesis.
   - Two direct customers were 22% [FILING_TEXT.mdna] and 14% [FILING_TEXT.mdna] of revenue.
   - NVIDIA invested $17.5 billion [FILING_TEXT.mdna] in companies that include buyers of its products and gave $3.5 billion [FILING_TEXT.mdna] of guarantees.
   - View: a funding or energy squeeze could repeat FY2023.
   - *Monitor:* concentration disclosures, investment outflows, hyperscaler capex.
2. **Export controls.** NVIDIA says it is "effectively foreclosed" from China's data-center market [FILING_TEXT.business]. International revenue fell to 31% [FILING_TEXT.mdna] from 41% [FILING_TEXT.mdna], and the replacement export rule remains uncertain.
   - *Monitor:* USG rulemaking and H200 licence revenue.
3. **Competition, including customers' own silicon.** Alphabet, Amazon and Microsoft design in-house AI chips [FILING_TEXT.business].
   - *Monitor:* gross margin versus 71.1% [FILING_TEXT.mdna] and Data Center growth versus 68% [FILING_TEXT.mdna].
4. **Product-transition and supply mismatches.** Inventory provisions were $7.2 billion [FILING_TEXT.mdna], and the annual cadence increases this risk.
   - *Monitor:* inventory, purchase obligations, provision releases.
5. **Earnings quality and tax.** Investment gains inflate net income, and unrecognized tax benefits total $4.0 billion [FILING_TEXT.mdna].
   - *Monitor:* operating income versus net income.

## Catalysts
- **Rubin ramp:** production shipments expected in the "second half of fiscal year 2027" [FILING_TEXT.business]. View: this window is likely now.
- **China:** H200 licences have produced no revenue so far [FILING_TEXT.mdna]. Any sales would be upside; timing is uncertain.
- **OpenAI investment/partnership:** being finalized; timing Not provided.
- **Next 10-K:** expected roughly a year after 2026-02-25 [FILING_TEXT.source]. It will reveal FY2027 growth and margins.

## Valuation view
**DCF scenarios versus the 127.6 [VALUATION.current_price] price:**

| Scenario | Value per share | 5-year FCF growth |
|---|---|---|
| Bear | 47.48 [VALUATION.dcf.bear.value_per_share] | 0.14 [VALUATION.dcf.bear.growth] |
| Base | 66.19 [VALUATION.dcf.base.value_per_share] | 0.2 [VALUATION.dcf.base.growth] |
| Bull | 88.95 [VALUATION.dcf.bull.value_per_share] | 0.26 [VALUATION.dcf.bull.growth] |

- The price is -48.1% [VALUATION.upside_to_base_pct] versus base.
- Even the best sensitivity cell, 93.67 [VALUATION.sensitivity_value_per_share], is below the price.
- A reverse DCF says the market prices in 39.1% [VALUATION.implied_growth_at_current_price_pct] annual FCF growth for five years.

**Why the DCF is so low:**
- The WACC of 14.45% [VALUATION.wacc_base_pct] comes from an adjusted beta of 1.879 [VALUATION.beta_adjusted].
- Base growth is capped at 20%, well below the historical CAGR of 68.3% [COMPANY_DATA.revenue_cagr_pct FY2022-FY2026].
- Net debt of -2137 [VALUATION.net_debt_musd] ignores the missing marketable securities. View: correcting this helps only modestly.

**Peer multiples point the other way:**
- EV/sales median implies 141.2 [VALUATION.implied_price_from_peers.ev_sales.median].
- P/E median implies 275.22 [VALUATION.implied_price_from_peers.pe.median], but this is inflated by AMD's P/E of 161.2 [VALUATION.peer_table].

**View:** the market expects sharp deceleration from 65.5% [COMPANY_DATA.revenue_growth_pct FY2026], but not to our base case.

## Draft view: **Hold**
On a mechanical DCF the stock still discounts 39.1% [VALUATION.implied_growth_at_current_price_pct] FCF growth, yet the 14.45% [VALUATION.wacc_base_pct] WACC looks punitive and peer multiples suggest the opposite. With data roughly ten months stale and real concentration risk, the evidence does not justify adding today.

**What would change my mind:**
- **Accumulate** if FY2027 results show FCF tracking the implied growth rate with gross margin stable near 71.1% [FILING_TEXT.mdna].
- **Avoid** if growth fades toward 20% or hyperscalers shift volume to in-house chips.

## Open questions for diligence
1. **Recent performance.** Why has the price fallen from 243.37 [COMPANY_DATA.market.week52_high] toward 124.5 [COMPANY_DATA.market.week52_low]? We need the FY2027 quarterly results, which are Not provided.
2. **Self-financed demand.** Who are the 22% [FILING_TEXT.mdna] and 14% [FILING_TEXT.mdna] customers? How much revenue overlaps with the $17.5 billion [FILING_TEXT.mdna] of investments and the unnamed AI research company?
3. **Model rebuild.** Re-run the DCF with corrected net cash of $62.6 billion [FILING_TEXT.mdna], FCF net of strategic investments, a sanity-checked beta (raw 2.318 [VALUATION.beta_raw_yahoo_5y_monthly]), and a peer set that excludes INTC.