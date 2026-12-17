# Data dictionary

Every file in [`data/`](../data), one section per table. All files are UTF-8 CSV with a header row, ISO dates (`2026-12-31`), US dollars and plain numbers for tokens and counts. The company is fictional (Slyfox Labs); the model prices are real. The [README](../README.md) tells the story.

**Coverage.** The calendar runs 1 January 2025 to 31 December 2026. Seat licenses and budgets start in January 2025; the first API use case goes live on 3 February 2025.

## How the numbers were priced

The usage behind these tables was priced per day, department, use case and model:

- Input tokens are billed at the model's input price, except cached input tokens, which are billed at its cache-read price (and cache writes at the cache-write price, Anthropic models only).
- Output tokens and hidden reasoning tokens are billed at the output price.
- Batch rows use the model's batch prices, or half the standard price where LiteLLM lists none.
- Image rows are images × price per image.
- The price is the one in the latest LiteLLM snapshot on or before that day. Snapshots are taken on the 1st of each month.
- Chat assistant usage is covered by seat licenses, so its API cost is 0 and `list_price_value_usd` shows what the same tokens would cost on the API.
- Cache savings = cached tokens × (input price − cache-read price). Batch savings = standard cost − batch cost.

The use-case mix of the company's API traffic (internal apps, batch jobs and agents) was nudged halfway toward the Anthropic Economic Index enterprise API mix for April and May 2026. The coding agent is left out of that nudge, as the Index's API data excludes Claude Code.

## Tables

These are the tables the Tableau workbook reads: one flat CSV per question, no joins or blends. They are summed from the generated usage, spend, seat and budget data, and they carry the same numbers as the HTML drafts (`dashboards/assets/data.js`).

| File | Rows | What it holds |
| --- | ---: | --- |
| `prepped_overview_monthly.csv` | 240 | The main table: department × month with headcount, budget, spend by cost category, API and seat cost, tokens, list-price value and the biggest use case |
| `prepped_kpis.csv` | 59 | Pre-formatted KPI tile text for every page, and for every department |
| `prepped_dept_breakdown.csv` | 379 | Per department (and "All departments"): cost category, vendor, use case and model splits, with 2025 rows for the year comparison and the year budget and spend used in tooltips |
| `prepped_seats_monthly.csv` | 672 | Seats paid and used by department and product |
| `prepped_dept_events.csv` | 198 | Event timeline per department |
| `prepped_company_monthly.csv` | 24 | Company tokens, price per 1M, cache read share and frontier share by month |
| `prepped_model_switches.csv` | 52 | Model switches with start and end dates and prices |
| `prepped_tier_prices_monthly.csv` | 201 | Blended price per tier and vendor over time |
| `prepped_vendor_share.csv` | 10 | Company against OpenRouter market token share |
| `prepped_vendor_monthly.csv` | 87 | Monthly seat plus API cost per vendor |
| `prepped_price_changes.csv` | 7 | Real list-price changes on models while the company used them |
| `prepped_aei_topics.csv` | 10 | Company against Economic Index task mix |
| `prepped_daily_api.csv` | 697 | Daily API cost for the calendar heatmap |

Columns:

| File | Columns |
| --- | --- |
| `prepped_overview_monthly.csv` | `month`, `department`, `division`, `headcount`, `budget_usd`, `spend_usd`, `spend_coding_agent_usd`, `spend_seat_licenses_usd`, `spend_internal_apps_usd`, `spend_agents_batch_other_usd`, `api_cost_usd`, `seat_cost_usd`, `total_tokens`, `list_price_value_usd`, `top_use_case` |
| `prepped_kpis.csv` | `page`, `department`, `kpi_order`, `label`, `value`, `delta_arrow`, `delta_text`, `tone` |
| `prepped_dept_breakdown.csv` | `department`, `kind` (Cost category, Vendor, Use case or Model), `member`, `detail`, `billing`, `value_usd`, `requests`, `tokens`, `per_1k_requests_usd`, `active_users_dec`, `rank`, `savings_usd`, `value_text`, `sub_text`, `year`, `year_budget_usd`, `year_spend_usd` |
| `prepped_seats_monthly.csv` | `month`, `department`, `product_id`, `product`, `seats_paid`, `seats_used`, `dept_used_text_dec`, `company_in_use_text_dec` |
| `prepped_dept_events.csv` | `department`, `event_date`, `end_date`, `event_type`, `title`, `what_happened` |
| `prepped_company_monthly.csv` | `month`, `total_tokens`, `list_price_value_usd`, `api_cost_usd`, `input_tokens`, `cached_input_tokens`, `cache_savings_usd`, `batch_savings_usd`, `seat_chat_value_usd`, `price_per_1m_usd`, `cache_read_share`, `frontier_tokens`, `all_tier_tokens` |
| `prepped_model_switches.csv` | `slot_order`, `slot`, `slot_label`, `vendor`, `tier`, `model`, `start_date`, `last_date`, `input_price_per_1m`, `output_price_per_1m`, `station_label`, `model_label`, `rate_label` |
| `prepped_tier_prices_monthly.csv` | `month`, `vendor`, `tier`, `model`, `blended_price_per_1m`, `input_price_per_1m`, `output_price_per_1m` |
| `prepped_vendor_share.csv` | `month`, `source`, `vendor`, `token_share` |
| `prepped_vendor_monthly.csv` | `month`, `vendor`, `cost_usd` |
| `prepped_price_changes.csv` | `change_date`, `month_label`, `title`, `detail` |
| `prepped_aei_topics.csv` | `topic`, `economic_index_share_pct`, `company_share_pct`, `use_cases`, `value_text` |
| `prepped_daily_api.csv` | `date`, `api_cost_usd`, `cost_step`, `events` |
