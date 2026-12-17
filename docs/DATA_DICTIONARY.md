# Data dictionary

Every file in [`data/`](../data), one section per table. All files are UTF-8 CSV with a header row, ISO dates (`2026-12-31`), US dollars and plain numbers for tokens and counts. The company is fictional (Slyfox Labs); the model prices are real. The [README](../README.md) tells the story, and [DATA_MODEL_OVERVIEW.txt](DATA_MODEL_OVERVIEW.txt) shows how the tables fit together.

**Join keys** across the analysis tables: `department`, `month` (or `date`), `model_key`, `use_case_id`, `product_id`.

**Coverage.** The calendar runs 1 January 2025 to 31 December 2026. Seat licenses and budgets start in January 2025; the first API use case goes live on 3 February 2025, so `fact_ai_usage_daily.csv` starts there.

## How a usage row is priced

For each day, department, use case and model:

- `input_tokens` is all prompt tokens. Of those, `cached_input_tokens` are billed at the model's cache-read price and `cache_write_tokens` at its cache-write price (Anthropic models only); the rest at the input price. Models with no cache price get no cached tokens.
- `output_tokens` and `reasoning_tokens` are billed at the output price (reasoning tokens are hidden thinking tokens, billed as output).
- Batch rows use the model's batch prices, or half the standard price where LiteLLM lists none. Cache prices are scaled by the same discount.
- Image rows are `images × price per image`.
- The price is the one in the latest snapshot on or before the day. Snapshots are taken on the 1st of each month, so a price change shows up at the start of the month after LiteLLM recorded it.
- `api_cost_usd` is what is billed. Chat assistant rows are covered by seat licenses, so their `api_cost_usd` is 0 and `list_price_value_usd` shows what the same tokens would cost on the API.
- `cache_savings_usd` = cached tokens × (input price − cache-read price). `batch_savings_usd` = standard cost − batch cost.

The use-case mix of the company's API traffic (internal apps, batch jobs and agents) was nudged halfway toward the Anthropic Economic Index enterprise API mix for April and May 2026, by at most a factor of two per topic. The coding agent is left out of that nudge, as the Index's API data excludes Claude Code. `ref_aei_request_topics.csv` shows the mix before and after.

## Mock company: facts

| File | Rows | Grain |
| --- | ---: | --- |
| `fact_ai_usage_daily.csv` | 69,460 | date × department × use case × model × batch flag |
| `fact_ai_spend_monthly.csv` | 1,522 | month × department × cost category × vendor (API usage plus seat licenses) |
| `fact_ai_budget_monthly.csv` | 240 | month × department |
| `fact_ai_seats_monthly.csv` | 574 | month × department × seat product |
| `fact_ai_users_monthly.csv` | 938 | month × department × use case (people-driven use cases only) |
| `ai_events.csv` | 92 | one event: rollouts, model switches, real price changes, incidents, campaigns, seat changes |

### fact_ai_usage_daily.csv

| Column | Meaning |
| --- | --- |
| `date` | Day of use |
| `department` | Department charged. Shared services (IT helpdesk agent, HR policy assistant) are charged to the asker's department. |
| `use_case_id`, `use_case` | One of 21 use cases (see `dim_use_case.csv`) |
| `usage_type` | Chat assistant, Coding agent, Internal app, Batch job, Agent workflow, Embeddings or Image generation. A use case moved to a batch API shows as Batch job from that date. |
| `billing_type` | `Pay-per-token API` or `Included in seat license` |
| `vendor` | Anthropic, OpenAI, Google or Microsoft |
| `provider_group` | Where it is billed: Anthropic API, OpenAI API, Google Gemini API or Microsoft Azure (Azure AI Foundry) |
| `model_key` | LiteLLM price key, e.g. `claude-sonnet-4-5-20250929`, `gpt-5-mini`, `gemini/gemini-2.5-flash`, `azure_ai/Phi-4` |
| `model_name`, `model_tier`, `slot` | Display name; Frontier, Standard, Lite, Embedding or Image; the slot the model filled (see `dim_model.csv`) |
| `is_batch` | TRUE when sent through a batch API |
| `requests` | API calls (chat: messages) |
| `tasks` | Units of work: requests ÷ requests per task for the use case (an agent task takes many calls) |
| `input_tokens` | All prompt tokens, cached ones included |
| `cached_input_tokens`, `cache_write_tokens` | Parts of `input_tokens` read from or written to the prompt cache |
| `output_tokens`, `reasoning_tokens` | Visible output; hidden reasoning tokens |
| `total_tokens` | input + output + reasoning |
| `images` | Images generated |
| `api_cost_usd` | Billed cost in USD (0 for seat-included chat) |
| `list_price_value_usd` | Cost at list price, seat-included chat too |
| `cache_savings_usd`, `batch_savings_usd` | Cost avoided by caching and by batch discounts |
| `price_snapshot_date` | The LiteLLM snapshot whose price was used. Join to `real_model_prices_monthly.csv` on `model_key` = `litellm_key` and this date. |
| `price_backfilled` | TRUE if a model was used before LiteLLM listed it and its first known price was used (none in the current build) |

### The other fact tables

- **fact_ai_spend_monthly.csv**: `month`, `department`, `cost_category` (Seat licenses or a usage type), `vendor`, `cost_usd` (billed: API cost or seat cost), `requests`, `total_tokens`, `seats_assigned` (seat rows), `is_complete_month`.
- **fact_ai_budget_monthly.csv**: `month`, `department`, `fiscal_year`, `headcount` (that month), `budget_usd` (AI budget covering seats and API).
- **fact_ai_seats_monthly.csv**: `month`, `department`, `product_id`, `product`, `vendor`, `headcount`, `seats_assigned` (paid for), `seats_active` (used that month), `utilization`, `price_per_seat_usd`, `seat_cost_usd`, `is_complete_month`, `price_note`.
- **fact_ai_users_monthly.csv**: `month`, `department`, `use_case_id`, `use_case`, `avg_workday_active_users`, `workdays`.
- **ai_events.csv**: `event_date`, `end_date`, `event_type` (Model migration, List price change (real), Use case launch, Rollout, Cost optimization, Model mix change, Incident, One-off job, Campaign, Seat licenses), `is_real_world`, `title`, `description`, `department`, `use_case_id`, `model_key`. Use it for annotations.

## Mock company: dimensions

| File | Rows | Key | Notes |
| --- | ---: | --- | --- |
| `dim_date.csv` | 730 | `date` | 2025-01-01 to 2026-12-31: year, quarter, month, week start, weekday, US holidays, `is_workday`, `has_actuals`, `is_complete_month` |
| `dim_department.csv` | 10 | `department` | Division, cost center, headcount Jan 2025 and Dec 2026, the SOC occupation group it maps to and that group's Economic Index metrics |
| `dim_use_case.csv` | 21 | `use_case_id` | Usage type, go-live, batch date, Economic Index topic and share, the nudge factor, requests per task, assumed minutes saved per task, token profile, description |
| `dim_usage_type.csv` | 7 | `usage_type` | Billing type and description |
| `dim_model.csv` | 56 | `model_key` | Display name, vendor, slot, tier, the company's adopt date, first and last used, OpenRouter id and first-seen date, first and latest list prices, total tokens and value |

## Real price data (unfiltered)

| File | Rows | Grain |
| --- | ---: | --- |
| `real_model_prices_monthly.csv` | 52,302 | snapshot × LiteLLM entry: every provider in the file (125 by December 2026), chat, completion, responses, embedding and image models |
| `real_model_price_changes.csv` | 8,237 | one entry added, removed or repriced between consecutive snapshots |
| `company_model_prices_monthly.csv` | 731 | snapshot × each model the company's roadmap names |
| `company_slot_prices_monthly.csv` | 237 | month × slot: the model in the slot on the 1st and its price, for tier price charts |

`real_model_prices_monthly.csv` columns: `snapshot_date` (the 1st of each month, plus 2026-12-09 as the latest), `is_month_start_snapshot`, `is_latest_snapshot`, `source_commit_date`, `litellm_key`, `provider`, `provider_group`, `is_first_party_api`, `maker`, `model_name`, `mode`, prices per 1M tokens (`price_input_per_1m`, `price_output_per_1m`, `price_blended_3to1_per_1m`, `price_cache_read_per_1m`, `price_cache_write_per_1m`, `price_batch_input_per_1m`, `price_batch_output_per_1m`, `price_reasoning_output_per_1m`), `price_per_image`, `max_input_tokens`, `max_output_tokens`, `deprecation_date`, `first_seen_snapshot`, `change_vs_prev`, `input_change_pct_vs_prev`, `output_change_pct_vs_prev`. For monthly charts filter `is_month_start_snapshot` = TRUE, since December 2026 has two snapshots.

`real_model_price_changes.csv` columns: `snapshot_date`, `prev_snapshot_date`, `change_type`, the entry's identity (`litellm_key`, `provider`, `provider_group`, `is_first_party_api`, `maker`, `model_name`, `mode`), then `old_` and `new_` input, output, cache-read, blended and per-image prices with the percentage change. `change_type` is added, removed, price cut, price increase, mixed change, or pricing detail added/removed/changed (a price LiteLLM started or stopped listing, such as a cache price, which is not a price move). A removed key is often a rename.

## Reference

| File | Rows | What |
| --- | ---: | --- |
| `ref_aei_request_topics.csv` | 20 | Economic Index enterprise API share of requests by task topic (April and May 2026 average), the company's share before and after the nudge, and the factor |
| `ref_aei_occupations.csv` | 22 | Economic Index metrics by SOC major occupation group: API usage share, human-only time, time with AI, automation share, autonomy |
| `ref_market_vendor_share_monthly.csv` | 356 | Token share by vendor by month: OpenRouter market (real) beside the company (mock) |

## Tableau-ready tables (`prepped_*`)

These are the tables the Tableau workbook reads: one flat CSV per question, no joins or blends. They are written by `build/build_tableau_overview.py` and `build/build_tableau_pages.py` from the tables above and from the same data file the HTML drafts use (`dashboards/assets/data.js`), so the workbook and the drafts show the same numbers.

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

## Also in `data/`

`_build_summary.json` holds the headline totals of the last build (spend by year, API and seat cost, usage rows, the Economic Index volume factors). Use it to check a rebuild.
