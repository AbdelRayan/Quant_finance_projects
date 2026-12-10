# Microsoft (MSFT): First-Draft Investment Memo

## Company snapshot
Microsoft develops and sells software, cloud and AI services, devices and gaming content, reported across three segments: Productivity and Business Processes, Intelligent Cloud and More Personal Computing [FILING_TEXT.business]. It earns money from cloud subscriptions and consumption (Azure, Microsoft 365, Dynamics, LinkedIn), software licensing, search advertising and device and gaming sales. Microsoft Cloud revenue alone was $214.4 billion [FILING_TEXT.mdna]. Total revenue was $331,839m [COMPANY_DATA.revenue FY2026], operating income was $155,237m [COMPANY_DATA.operating_income FY2026], and market capitalisation is $3,407,657.8m [COMPANY_DATA.market.market_cap_musd].

## Thesis
- **Demand is accelerating at scale.** Revenue grew 17.8% [COMPANY_DATA.revenue_growth_pct FY2026], against a revenue CAGR of 13.7% [COMPANY_DATA.revenue_cagr_pct FY2022-FY2026]. Azure and other cloud services grew 41% [FILING_TEXT.mdna]. Commercial remaining performance obligation (contracted future revenue) rose 84% to $678 billion [FILING_TEXT.mdna]. View: the backlog gives unusually high visibility for a company this large.
- **Operating leverage is intact despite the AI build-out.** Operating margin expanded from 42.1% [COMPANY_DATA.operating_margin_pct FY2022] to 46.8% [COMPANY_DATA.operating_margin_pct FY2026].
- **The balance sheet can fund the build-out.** Net debt is -$36,549m, meaning net cash [COMPANY_DATA.net_debt FY2026]. Operating cash flow was $182,935m [COMPANY_DATA.op_cash_flow FY2026]. View: the company can self-fund the capex cycle while continuing dividends and buybacks.

## Financial trend
- **Growth:** Revenue rose from $198,270m [COMPANY_DATA.revenue FY2022] to $331,839m [COMPANY_DATA.revenue FY2026]. The FY2023 dip to 6.9% growth [COMPANY_DATA.revenue_growth_pct FY2023] was followed by re-acceleration.
- **Margins:**
  - Net margin reached 40.3% [COMPANY_DATA.net_margin_pct FY2026]. That figure is flattered by OpenAI gains that lifted net income by $5.0 billion [FILING_TEXT.mdna]. Adjusted net income was 128,786 [FILING_TEXT.mdna] versus GAAP net income of $133,749m [COMPANY_DATA.net_income FY2026].
  - Microsoft Cloud gross margin decreased to 66% [FILING_TEXT.mdna].
  - Intelligent Cloud cost of revenue increased 44% [FILING_TEXT.mdna].
- **Cash conversion is the weak spot:**
  - Capex rose from $23,886m [COMPANY_DATA.capex FY2022] to $115,948m [COMPANY_DATA.capex FY2026].
  - Free cash flow was roughly flat, from $65,149m [COMPANY_DATA.free_cash_flow FY2022] to $66,987m [COMPANY_DATA.free_cash_flow FY2026], a CAGR of 0.7% [COMPANY_DATA.fcf_cagr_pct FY2022-FY2026].
  - FCF margin fell from 32.9% [COMPANY_DATA.fcf_margin_pct FY2022] to 20.2% [COMPANY_DATA.fcf_margin_pct FY2026].
  - Cash conversion fell from 89.6% [COMPANY_DATA.cash_conversion_pct FY2022] to 50.1% [COMPANY_DATA.cash_conversion_pct FY2026].

View: earnings growth has not yet turned into owner cash flow.

## Risks
Ranked from most to least severe:

- **AI capex fails to earn its cost of capital.** The filing warns that overestimating demand "may lead to impairment of assets" [FILING_TEXT.risk_factors]. Lease obligations total 443,506 [FILING_TEXT.mdna] and purchase commitments total 194,060 [FILING_TEXT.mdna], so spending is largely locked in. This directly challenges the thesis. *Monitor:* Microsoft Cloud gross margin and capex as a share of operating cash flow each quarter.
- **The valuation leaves no cushion.** The price of $458.87 [COMPANY_DATA.market.price] sits above every DCF scenario, and the 52-week low was $349.2 [COMPANY_DATA.market.week52_low]. *Monitor:* reverse-DCF implied growth versus reported FCF growth.
- **OpenAI dependence.** OpenAI is a partner, an Azure customer and a source of earnings volatility: OpenAI-related items in other income were net gains of $6.5 billion this year versus net losses of $4.8 billion the prior year [FILING_TEXT.mdna]. *Monitor:* partnership amendments and the gap between GAAP and non-GAAP earnings.
- **Power, land and component constraints.** These could cap Azure growth even if demand holds [FILING_TEXT.risk_factors]. *Monitor:* management commentary on capacity constraints and Azure growth versus backlog.
- **Tax and regulatory exposure.** The IRS is seeking an additional $28.9 billion plus penalties and interest [FILING_TEXT.mdna]. The EU Digital Markets Act also applies [FILING_TEXT.business]. *Monitor:* IRS appeals progress and EU enforcement actions.

## Catalysts
- **Next one to two quarterly reports:** Azure growth versus the 41% [FILING_TEXT.mdna] pace, and whether Microsoft Cloud gross margin stabilises around 66% [FILING_TEXT.mdna].
- **Coming fiscal year:** purchase commitments of 169,008 come due within the year [FILING_TEXT.mdna]. Any signal that capex intensity is peaking would re-rate FCF.
- **Rolling over the next year:** conversion of unearned revenue of $75,712 [FILING_TEXT.mdna] and of the remaining performance obligation backlog into revenue.
- **Next six to twelve months:** Copilot monetisation. Microsoft 365 Commercial cloud revenue grew 17% [FILING_TEXT.mdna], with revenue per user growth attributed to Microsoft 365 Copilot and E5.

## Valuation view
**DCF scenarios.** Base WACC is 10.21% [VALUATION.wacc_base_pct].

| Scenario | Starting FCF | FCF growth | WACC | Value per share |
|---|---|---|---|---|
| Bear | $66,987m [VALUATION.dcf.bear.fcf0_musd] | 0.0774 [VALUATION.dcf.bear.growth] | 0.1121 [VALUATION.dcf.bear.wacc] | $131.29 [VALUATION.dcf.bear.value_per_share] |
| Base | $93,246.8m normalised [VALUATION.dcf.base.fcf0_musd] | 0.1374 [VALUATION.dcf.base.growth] | 0.1021 [VALUATION.dcf.base.wacc] | $269.59 [VALUATION.dcf.base.value_per_share] |
| Bull | $93,246.8m normalised [VALUATION.dcf.bull.fcf0_musd] | 0.1974 [VALUATION.dcf.bull.growth] | 0.0971 [VALUATION.dcf.bull.wacc] | $385.93 [VALUATION.dcf.bull.value_per_share] |

**Where the price sits.** The current price is $458.87 [VALUATION.current_price], which is -41.2% versus base [VALUATION.upside_to_base_pct]. It is also above the most generous sensitivity cell of $430.44 [VALUATION.sensitivity_value_per_share.8.2%.17.7%].

**What is priced in.** The reverse DCF implies 28.0% annual FCF growth [VALUATION.implied_growth_at_current_price_pct]. That is roughly double the historical revenue CAGR of 13.7% [COMPANY_DATA.revenue_cagr_pct FY2022-FY2026].

**Peer multiples.**
- MSFT trades at a P/E of 25.5 [COMPANY_DATA.current_pe] versus a peer median of 19.8 [VALUATION.peer_stats.pe.median].
- It trades at EV/sales of 10.16 [COMPANY_DATA.current_ev_sales] versus a peer median of 3.9 [VALUATION.peer_stats.ev_sales.median].
- Only the top of the peer P/E range, which implies $484.48 [VALUATION.implied_price_from_peers.pe.high], supports today's price.

View: the market is pricing in a successful capex cycle followed by sharp FCF recovery. The DCF mechanically penalises an investment phase, but the backlog alone does not justify a 28.0% [VALUATION.implied_growth_at_current_price_pct] FCF growth assumption.

## Draft view
**Hold.**

View: the franchise quality is exceptional, with 46.8% [COMPANY_DATA.operating_margin_pct FY2026] operating margins and 84% [FILING_TEXT.mdna] backlog growth. However, FCF has been flat while the price already discounts more than our bull case. I would move to Accumulate on two conditions: evidence that capex intensity is peaking with FCF margin recovering toward the normalised level, or a price near $385.93 [VALUATION.dcf.bull.value_per_share]. I would move to Avoid if Microsoft Cloud gross margin keeps falling while capex commitments grow.

## Open questions for diligence
- **Backlog concentration.** What share of the $678 billion [FILING_TEXT.mdna] remaining performance obligation comes from OpenAI or a few AI customers? Not provided.
- **Leases and net cash.** Are finance leases in the lease obligations of 443,506 [FILING_TEXT.mdna] excluded from capex and from the debt of $40,294m [COMPANY_DATA.debt FY2026]? If so, both FCF and net cash may be overstated.
- **Normalisation assumptions.**
  - The normalised FCF of $93,246.8m [VALUATION.fcf_normalised_musd] assumes historical capex intensity returns. Management capex guidance to verify this: Not provided.
  - The adequacy of reserves against the $28.9 billion [FILING_TEXT.mdna] IRS claim should also be confirmed.