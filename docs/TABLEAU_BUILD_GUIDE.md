# Tableau build guide

> **Which build is this?** This guide rebuilds the five HTML mock-up pages in `dashboards/` straight from the star-schema CSVs, using relationships. The four-page workbook shown in the README uses the flat `prepped_*` tables instead (one per question, no joins); [DATA_MODEL_OVERVIEW.txt](DATA_MODEL_OVERVIEW.txt) explains how those fit together. The recipes below describe the same metrics, but the workbook's own fields differ in detail.

How to rebuild the five mock-up dashboards in `dashboards/` in Tableau Desktop. Sheet ids (OV1, DP2, MD1…) match the small notes under each chart in the mock-up. All files are in `data/`.

## 1. Data sources

Make four data sources rather than one large model. Each uses relationships (the logical layer), so measures from related tables aggregate at their own level without duplication.

| Data source | Base table | Relate to | On |
| --- | --- | --- | --- |
| **AI usage** | `fact_ai_usage_daily` | `dim_date` | `date` = `date` |
| | | `dim_department` | `department` |
| | | `dim_use_case` | `use_case_id` |
| | | `dim_usage_type` | `usage_type` |
| | | `dim_model` | `model_key` |
| **AI spend and budget** | `fact_ai_spend_monthly` | `fact_ai_budget_monthly` | `month` and `department` |
| | | `dim_department` | `department` |
| **Seats** | `fact_ai_seats_monthly` | `dim_department` | `department` |
| **Model prices** | `company_slot_prices_monthly` | `dim_model` | `model_key` |
| | `real_model_prices_monthly` (own source, 52K rows) | | |
| **Reference** | `ref_aei_request_topics`, `ref_market_vendor_share_monthly`, `ai_events` (each its own source) | | |

Set `date`, `month`, `snapshot_date`, `event_date` and `company_adopt_date` to Date, and the `is_*` fields to Boolean. In **AI usage**, if you want hours saved, open `fact_ai_usage_daily` in the physical layer and left-join `dim_use_case` on `use_case_id`, so the row-level calculation in section 2 can see `assumed_minutes_saved_per_task`.

Data runs to 31 Dec 2026, so every month is complete. `is_complete_month` is kept for later builds that stop mid-month.

## 2. Calculated fields

```
// Cost Category Group (AI spend and budget)
CASE [cost_category]
  WHEN "Coding agent" THEN "Coding agent"
  WHEN "Seat licenses" THEN "Seat licenses"
  WHEN "Internal app" THEN "Internal apps"
  ELSE "Agents, batch and other"
END

// Spend
SUM([cost_usd])

// Budget
SUM([budget_usd])

// Variance %
[Spend] / [Budget] - 1

// Variance Label
IF [Variance %] > 0 THEN "▲ " + STR(ROUND([Variance %] * 100, 0)) + "% over"
ELSE "▼ " + STR(ROUND(-[Variance %] * 100, 0)) + "% under" END

// Cost per Employee (monthly views; headcount lives in the budget table)
[Spend] / SUM([headcount])

// Price per 1M Tokens (AI usage)
SUM([list_price_value_usd]) / SUM([total_tokens]) * 1000000

// Cache Hit Rate (AI usage, filter billing_type = "Pay-per-token API")
SUM([cached_input_tokens]) / SUM([input_tokens])

// Seat Utilization (Seats)
SUM([seats_active]) / SUM([seats_assigned])

// Hours Saved, illustrative (needs the physical join in section 1 and a parameter [Realization %], default 0.25)
[tasks] * [assumed_minutes_saved_per_task] / 60 * [Realization %]

// Model Station Label (Model prices or dim_model)
[model_name] + "  $" + STR([latest_price_input_per_1m]) + "/$" + STR([latest_price_output_per_1m])

// Days in Use (dim_model, for the Gantt)
DATEDIFF('day', [company_adopt_date], [last_used])
```

## 3. Colours

| Role | Light | Dark |
| --- | --- | --- |
| Series 1: Coding agent, Anthropic | `#e6261f` | `#ef4b42` |
| Series 2: Seat licenses, OpenAI, single-series bars | `#0a5cff` | `#4d86ff` |
| Series 3: Internal apps, Google | `#eb9c00` | `#cf8c00` |
| Series 4: Agents, batch and other, Microsoft | `#00a05a` | `#119c74` |
| Everyone else, seat-included chat | `#a3a9b2` | `#5a626d` |
| Budget line, text | `#111418` | `#eef1f5` |
| Over budget text (with ▲) | `#c42b2c` | `#ff6b6b` |
| Under budget text (with ▼) | `#006c10` | `#53c556` |

These four series colours pass colour-blind separation checks in this order; keep stacks in the order 1, 2, 3, 4. Font: Figtree (Google Fonts) or Tableau's default sans.

## 4. Sheets

### Overview

- **OV KPIs**: four or five BAN sheets: Spend (Jan to last full month 2026), Variance %, Cost per Employee for the last full month, SUM(total_tokens) for the last full month, Price per 1M Tokens with change on a year earlier (a table calculation, or two fixed filters).
- **OV1 Spend by month** (AI spend and budget): Columns `MONTH([month])` discrete, Rows `[Spend]` bars coloured by Cost Category Group. Add `[Budget]` as a second measure, make it a line, Dual Axis, **Synchronize Axis**, then hide the right axis so both share one scale. Colour December lighter with a calculated `[is_complete_month]` on Opacity, or filter it out.
- **OV2 Departments against budget**: Rows `department` sorted by Spend; Columns `[Spend] / [Budget]` as bars; reference line constant 1 labelled "Budget"; label `[Variance Label]`. Filter to 2026 and complete months.
- **OV3 What moved the bill** (Reference: `ai_events`): text table of `event_date`, `title`, `description` filtered to Rollout, Cost optimization, Incident and Seat licenses. Also usable as annotations on OV1.

### Departments

- **DP1 Cost per employee**: small multiples. Columns `MONTH([month])`, Rows `[Cost per Employee]` bars plus `SUM([budget_usd]) / SUM([headcount])` as a synchronized dual-axis line. For a trellis, create `Col = (INDEX()-1) % 4` and `Row = INT((INDEX()-1) / 4)` computed along department, put them on Columns and Rows as discrete, and give every panel the same axis range.
- **DP2 Money by category**: Rows department; Columns `[Spend]` with Quick Table Calculation Percent of Total, computed across Cost Category Group; colour Cost Category Group.
- **DP3 Chargeback**: text table of department, division, headcount (last month), Spend split by Cost Category Group = "Seat licenses" vs API, Spend, Cost per Employee, Budget, Variance Label, and the top use case from **AI usage** (a separate sheet or a blended field).

### Department detail (drill-down)

One dashboard that shows a single department, reached by clicking a department anywhere on the Overview or Departments dashboards.

- **Department filter**: add `department` as a filter on every sheet below. On this dashboard show it as a single-value dropdown so people can also switch department here. For sheets on different data sources, link the field in Data > Edit Blend Relationships, or use a string parameter `[Selected Department]` with a calculated filter `[department] = [Selected Department]` on each sheet.
- **Drill action**: on the Departments and Overview dashboards add Dashboard > Actions > **Go to Sheet** or a **Filter** action: source sheets OV2, DP1, DP2 and DP3, run on Select, target the Department detail dashboard, field `department`. With the parameter approach, use a **Change Parameter** action that sets `[Selected Department]` and a Go to Sheet action to switch dashboards.
- **Title**: a sheet with `department`, `[Spend]` and `[Variance Label]` as text, e.g. `<department>: <Spend> on AI in 2026, <Variance Label>`.
- **DD KPIs**: BANs for Spend 2026 with change on 2025, Variance %, Cost per Employee for the last month beside the company figure, Seat Utilization, and SUM(cache_savings_usd) + SUM(batch_savings_usd).
- **DD1 Spend by month**: OV1 filtered to the department.
- **DD2 Where the money goes**: two 100% stacked bars of Spend for 2026, one by Cost Category Group and one by `vendor`.
- **DD3 Use cases** (AI usage): bars of SUM(list_price_value_usd) by `use_case`, colour `billing_type`; add `avg_workday_active_users` from `fact_ai_users_monthly` (its own source, filtered to the last month) as a label.
- **DD4 Models used** (AI usage): bars of SUM(list_price_value_usd) by `model_name`, colour `vendor`, Top 12 filter.
- **DD5 Cost per employee against the company**: `[Cost per Employee]` for the department, plus a company line `{FIXED [month]: SUM([cost_usd])} / {FIXED [month]: SUM([headcount])}` (FIXED ignores the department filter when the filter is a dimension filter, not a context filter), plus `SUM([budget_usd]) / SUM([headcount])`.
- **DD6 Seats** (Seats): per `product`, SUM(seats_active) as bars and SUM(seats_assigned) as a synchronized dual-axis line.
- **DD7 Timeline** (`ai_events`): rows where `department` matches, or `use_case_id` is one of the department's use cases (relate `ai_events` to `dim_use_case`), plus company-wide cost fixes and seat changes.

### Models and prices

- **MD1 Model switches** (dim_model): Rows `slot_label` (sort by vendor then tier), Columns `company_adopt_date` continuous; mark **Gantt Bar** with Size `[Days in Use]`, colour `vendor`; dual axis with a **Circle** mark at `company_adopt_date` for the stations; label with `[Model Station Label]`.
- **MD2 What each tier cost**: `company_slot_prices_monthly`. Columns `month` continuous, Rows `price_blended_3to1_per_1m` with a **logarithmic** axis, Columns also `model_tier` (Frontier, Standard, Lite) for three panels; colour `vendor`; Path set to **Step**; tooltip `model_name`, input and output prices.
- **MD3 Tokens and price per 1M** (AI usage): two sheets side by side, not a dual axis: SUM(total_tokens) by month as bars, and `[Price per 1M Tokens]` by month as a line.
- **MD4 Vendor share** (`ref_market_vendor_share_monthly`): filter `month` to the last full month; Rows `source`; Columns SUM(share) stacked, colour `vendor` (fold everything except Anthropic, OpenAI, Google and Microsoft into Other with a calculation).
- **MD5 Price changes** (`ai_events`): event_type = "List price change (real)".
- **Price explorer** (optional, `real_model_prices_monthly`): filter `is_month_start_snapshot`; quick filters on `maker`, `provider_group` and `mode`; lines of `price_input_per_1m` by `litellm_key`. This is the full market price history, every provider included.

### Usage and efficiency

- **US1 Cost by use case** (AI usage, 2026): Rows `use_case` sorted descending, Columns SUM(list_price_value_usd), colour `billing_type`; label SUM(requests) and cost per 1,000 requests.
- **US2 API mix vs benchmark** (`ref_aei_request_topics`, rows with a company share): Rows `aei_topic`; Columns Measure Values (`aei_share_of_mapped_topics_pct`, `company_share_pct`) as Circles; a second synchronized axis with Measure Values as a Line, Path by Measure Names, draws the dumbbell bar.
- **US3 Cache hit rate** (AI usage, billing_type = API): `[Cache Hit Rate]` by month, line.
- **US4 Seats in use** (Seats): `[Seat Utilization]` by month as bars, one panel per `product` (four products, two of them Microsoft's, so panels read better than colours).
- **US5 Daily API cost** (AI usage): Columns `WEEK([date])` discrete, Rows `WEEKDAY([date])` discrete, mark **Square**, colour SUM(api_cost_usd) with a single-hue sequential palette; a `YEAR([date])` filter or Rows split by year.

## 5. Dashboards

Five dashboards, 1280 px wide, matching the mock-up pages: a title that states the finding (a calculated field or a manually written title), the KPI row, then the charts in the mock-up's order. Shared filters: year and department, applied to all sheets on the same data source. Useful actions: clicking a department in OV2 or on the Departments dashboard opens Department detail filtered to it (see that section); clicking a station in MD1 highlights the model in MD2.

## 6. Checks after building

- Spend in 2025 and 2026 should match `data/_build_summary.json` (`total_cost_by_year`).
- `fact_ai_spend_monthly` API rows sum to `fact_ai_usage_daily` `api_cost_usd` for the same month and department.
- `company_slot_prices_monthly` prices match `real_model_prices_monthly` for the same key and snapshot.
