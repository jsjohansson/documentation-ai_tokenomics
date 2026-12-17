# Notice: sources, licenses and credits

This repo mixes data I generated with data derived from three public sources. This file says which is which and how to credit the sources.

## Generated for this project (fictional)

Slyfox Labs, its departments, headcount, seats, budgets, events and every row of usage are invented: `config/`, the `fact_*`, `dim_*` and `prepped_*` tables, `ai_events.csv`, and the HTML drafts. They are under the [MIT license](LICENSE). Slyfox Labs is fictional, and any resemblance to a real company is a coincidence.

## Derived from public sources

### LiteLLM model prices (MIT)

- **Source:** `model_prices_and_context_window.json` in [BerriAI/litellm](https://github.com/BerriAI/litellm), MIT license ([LICENSE](https://github.com/BerriAI/litellm/blob/main/LICENSE)).
- **What I used:** one version per month, January 2025 to December 2026, plus the version of 9 December 2026. The commit behind each is in `raw/litellm/manifest.json`.
- **Where it shows up:** `real_model_prices_monthly.csv`, `real_model_price_changes.csv`, `company_model_prices_monthly.csv`, `company_slot_prices_monthly.csv`, the price columns of `dim_model.csv`, and every cost column in the usage and spend tables, which price tokens at these list prices.

### Anthropic Economic Index (CC BY)

- **Source:** the June 2026 release, first-party API file `aei_1p_api_2026-06-26.csv`, from the [Anthropic/EconomicIndex dataset on Hugging Face](https://huggingface.co/datasets/Anthropic/EconomicIndex). Report: <https://www.anthropic.com/research/economic-index-june-2026-report>
- **Cite:** Massenkoff, M., Lyubich, E., Sacher, S., Hitzig, Z., Zhang, S., Heller, R. and McCrory, P. (2026). *Anthropic Economic Index report: Cadences*.
- **What I changed:** I mapped its task topics to the company's use cases and used the enterprise API mix to nudge the company's invented API traffic halfway toward it. The repo holds only summaries (shares by topic and occupation group), not the original file.
- **Where it shows up:** `ref_aei_request_topics.csv`, `ref_aei_occupations.csv`, `prepped_aei_topics.csv`, the `aei_*` columns of `dim_department.csv` and `dim_use_case.csv`, and the use-case mix of the usage data.

### OpenRouter rankings (CC BY 4.0)

> Source: OpenRouter (openrouter.ai/rankings), as of 2026-12-09T04:47:21.139Z. Licensed under CC BY 4.0.

- **What I used:** the daily token rankings, to get each model's first-seen date and the market's token share by vendor.
- **What I changed:** I summed tokens by vendor and month, folded small vendors into "Other", and kept one first-seen date per model. The repo holds only those summaries, not the daily rankings.
- **Where it shows up:** `ref_market_vendor_share_monthly.csv`, `prepped_vendor_share.csv`, and the `openrouter_permaslug` and `openrouter_first_seen` columns of `dim_model.csv`. It is reference data only: OpenRouter traffic leans toward coding tools and hobby use, so it is not an enterprise benchmark.

## Fonts

The HTML drafts ask Google Fonts for Figtree (SIL Open Font License) when you are online. It is not bundled, and the pages fall back to a system font without it.

## Tableau workbook

**[FILL IN when the workbook is added: credits for the icons in its header (the fox logo and the link icons), if their licenses ask for attribution.]**

## Trademarks

Anthropic, Claude, OpenAI, GPT, Google, Gemini, Microsoft, Azure, GitHub, Tableau, OpenRouter and LiteLLM are the names of their owners. This project is not affiliated with or endorsed by any of them.
