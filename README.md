# AI Usage POC: a made-up company's AI bill, priced at real model prices

> **Draft.** Anything in bold square brackets, like **[FILL IN: …]**, is mine to complete before this goes public.

This is the data, the HTML drafts and the code behind my blog post, **[FILL IN: post title and link]**. The post is about *how* I took a dashboard from an HTML prototype to a Tableau workbook, side by side with Claude Code and the Tableau MCP connector. This repo is the *what*: the dataset the dashboard runs on, the drafts I iterated on, and the scripts that make all of it repeatable. Look around, reuse the data, or rebuild it.

## The short version

**Slyfox Labs** is a fictional B2B software and services company of about 10,000 people. I generated two years of its AI usage (January 2025 to December 2026) across **Anthropic, OpenAI, Google and Microsoft**. The usage, seats, budgets and events are invented. The prices are not: every API call is priced at the real list price of that exact model in that month, taken from monthly snapshots of the open LiteLLM price file. No real company's data is involved. **[FILL IN: one line on why I picked AI usage metrics as the subject.]**

| | |
| --- | --- |
| **Company** | 10 departments, 9,345 people in January 2025 and 10,000 in December 2026 |
| **Period** | 1 January 2025 to 31 December 2026. Seat licenses and budgets start in January 2025, API usage on 3 February 2025 |
| **Vendors** | Anthropic, OpenAI, Google and Microsoft, through their own APIs and seat products |
| **Volume** | 69,460 daily usage rows, 21 use cases, 52 models, about 7 trillion tokens |
| **Spend** | $4.65M in 2025 and $13.57M in 2026 ($9.25M on seat licenses and $8.97M on API usage over the two years) |
| **Against budget** | 2025 landed on plan (+0.2%). 2026 ran 17.4% ($2.0M) over |
| **Prices** | 25 monthly snapshots of the LiteLLM price file: 5,831 entries across 125 providers in the latest one |

A few things the data says, because a dataset is more fun with a story: token volume in December 2026 was about five times December 2025, while the price per million tokens fell 47% (to $0.98). Cached input grew from 61% to 81% of all input tokens, and chat seats in use went from 65% to 94%. Spend still rose, and that is the tension the dashboard is built around.

## Three stages, three pictures

**1. The first HTML draft, in dark mode.** Structure first: a headline, KPI cards, spend by month against budget, departments against budget.

![Figure 1: the first HTML draft, in dark mode](docs/images/01-html-draft-dark.png)

**2. The same page in blue and white**, after layout, typography and wording had settled.

![Figure 2: the HTML draft in a blue-and-white theme](docs/images/02-html-draft-blue-white.png)

**3. The finished Tableau workbook**: Overview, Department Details, Models & Prices and Usage & Efficiency. The numbers match the HTML drafts, rebuilt with Tableau-native charts in an emerald-and-white palette.

<p align="center">
  <img src="docs/images/03-tableau-1-ai-usage-overview.png" width="48%" alt="Tableau page 1: AI Usage Overview">
  <img src="docs/images/03-tableau-2-department-details.png" width="48%" alt="Tableau page 2: Department Details">
</p>
<p align="center">
  <img src="docs/images/03-tableau-3-models-and-prices.png" width="48%" alt="Tableau page 3: Models and Prices">
  <img src="docs/images/03-tableau-4-usage-and-efficiency.png" width="48%" alt="Tableau page 4: Usage and Efficiency">
</p>

## What's in the repo

| Path | What it is |
| --- | --- |
| [`data/`](data) | The CSVs: the mock company (facts and dimensions), the real price history, reference tables, and the flat `prepped_*` tables the Tableau workbook reads. Every column is in the [data dictionary](docs/DATA_DICTIONARY.md). |
| [`dashboards/`](dashboards) | The HTML POC drafts (see [below](#the-html-drafts)). |
| [`config/`](config) | The invented parts, all editable: `company.json` (departments, headcount, seat products and prices, incidents, campaigns, budget rules), `use_cases.csv`, `use_case_departments.csv`, `model_roadmap.csv` (which model fills each slot, and when). |
| [`build/`](build) | The scripts, standard-library Python only: download the sources, generate the company, write the tables and the pages. |
| [`raw/`](raw) | Where the downloads land. They are not stored here (about 110 MB), but [`raw/litellm/manifest.json`](raw/litellm/manifest.json) pins every price snapshot to a LiteLLM commit. |
| [`docs/`](docs) | [Data dictionary](docs/DATA_DICTIONARY.md), [how the tables fit together](docs/DATA_MODEL_OVERVIEW.txt), the [star-schema Tableau recipe](docs/TABLEAU_BUILD_GUIDE.md), [ideas to extend the dataset](docs/EXTRAS_TO_EXPLORE.md), and the figures above. |
| [`NOTICE.md`](NOTICE.md) | The upstream sources and their licenses. |

## The data

### What is real and what is invented

| Real | Invented |
| --- | --- |
| Model names and which models existed when | The company, its departments, headcount and seats |
| List prices per 1M input, output, cache-read, cache-write and batch tokens, and per image, at the start of each month | Requests and tokens per use case per day |
| Price changes between monthly snapshots | When the company switched models (a few weeks after each release) |
| The Economic Index enterprise API task mix and occupation metrics (reference tables) | Budgets, incidents, campaigns and rollouts |
| OpenRouter market share and model first-seen dates (reference only) | Seat prices: assumed contract prices, not published list prices |

### Where it comes from

- **LiteLLM model price file** (`model_prices_and_context_window.json` in [BerriAI/litellm](https://github.com/BerriAI/litellm), MIT license). One version per month, the last commit before the 1st, January 2025 to December 2026, plus the version of 9 December 2026. It prices every API call and gives the real price-change history. The commits are listed in `raw/litellm/manifest.json`.
- **Anthropic Economic Index**, June 2026 release, the first-party API file ([Hugging Face](https://huggingface.co/datasets/Anthropic/EconomicIndex), CC BY). It nudges the mix of the company's API traffic halfway toward what businesses really use the API for, and it is the benchmark on the Usage page.
- **OpenRouter rankings** (CC BY 4.0). Model first-seen dates (the company switches to a new model a few weeks after each release) and the market's vendor share for the "company against market" chart. Reference only: OpenRouter traffic leans toward coding tools and hobby use, so it is not an enterprise benchmark.
- **Invented, in [`config/`](config).** Ten departments, 21 use cases and which departments run them, the model roadmap, seat products, budgets and the events timeline. The generator is seeded, so the same config gives the same data.

Licenses and the citation are in [NOTICE.md](NOTICE.md).

### The four vendors

| Vendor | Seat products (assumed price per seat per month) | API models, billed through the vendor's own API |
| --- | --- | --- |
| Anthropic | Enterprise chat assistant, $45 | Claude Sonnet, Opus and Haiku (coding agent, apps, contract review) |
| OpenAI | Enterprise chat assistant, $40 | GPT-4o to GPT-6.1, o1 and o3, embeddings (apps, agents, triage) |
| Google | none | Gemini Flash, Flash-Lite and Pro, Imagen and Gemini image models (meeting summaries, translation, research, images) |
| Microsoft | Office productivity assistant, $30; IDE code assistant (GitHub), $19 | Phi-3.5 mini and Phi-4, MAI-DS-R1, MAI-Thinking-1 and MAI-Cyber-1 Flash on Azure AI Foundry (document processing, HR assistant, finance agent, security triage) |

Microsoft's two seat products have no token rows: their whole cost is the seat license.

### The tables

The full list, with every column, is in the [data dictionary](docs/DATA_DICTIONARY.md). The ones to start with:

| File | Rows | Grain |
| --- | ---: | --- |
| `fact_ai_usage_daily.csv` | 69,460 | date × department × use case × model × batch flag |
| `fact_ai_spend_monthly.csv` | 1,522 | month × department × cost category × vendor (API usage plus seat licenses) |
| `fact_ai_budget_monthly.csv` | 240 | month × department |
| `fact_ai_seats_monthly.csv` | 574 | month × department × seat product |
| `real_model_prices_monthly.csv` | 52,302 | snapshot × LiteLLM entry, every provider, unfiltered |
| `real_model_price_changes.csv` | 8,237 | one entry added, removed or repriced between consecutive snapshots |
| `prepped_overview_monthly.csv` | 240 | department × month: the main table behind the Tableau overview |

Besides these there are dimensions (`dim_date`, `dim_department`, `dim_use_case`, `dim_usage_type`, `dim_model`), the events timeline (`ai_events.csv`), the Economic Index and market reference tables, and twelve more flat `prepped_*` tables, one per question the dashboards ask.

### How a usage row gets its price

For each day, department, use case and model: input tokens are billed at the model's input price, except the cached ones, which are billed at its cache-read price. Output and hidden reasoning tokens are billed at the output price. Batch rows use the batch prices. The price is the one in the latest LiteLLM snapshot on or before that day. Chat-assistant usage is covered by seat licenses, so its billed cost is 0 and a separate `list_price_value_usd` column shows what the same tokens would cost on the API. The exact rules are in the [data dictionary](docs/DATA_DICTIONARY.md#how-a-usage-row-is-priced).

## How I built it

```
real sources            invented company          analysis tables          flat tables             pages
LiteLLM prices,    ->   config/: departments, ->  data/fact_*, dim_*   ->   data/prepped_*     ->  HTML drafts,
Economic Index,         use cases, seats,         (joined in Python)       one CSV per question    then the Tableau
OpenRouter              model roadmap                                                              workbook
```

The joining happens in Python, before Tableau. The workbook has no joins, relationships or blends: every worksheet reads one flat CSV. I draft the design in HTML first, where iteration is cheapest, then have Claude Code move the design and calculations into Tableau through the Tableau MCP connector. The post walks through that, including what worked, what didn't, and why a BI Engineer still has to lead. **[FILL IN: link to the post again, or a one-line pitch.]**

## The HTML drafts

These are the drafts from before Tableau. Open any of them in a browser. There is no server and no install, though they load the Figtree font from Google Fonts when you are online and fall back to a system font when you are not.

| File | What it is |
| --- | --- |
| [`dashboards/index.html`](dashboards/index.html) | The overview page in the first draft's dark theme. The nav links to the rest of the five-page set: `departments.html`, `department.html` (one department; `department.html#finance` opens Finance), `models.html` and `usage.html`. |
| [`dashboards/index-harbor-white.html`](dashboards/index-harbor-white.html) | The overview in blue and white (Figure 2). |
| [`dashboards/index-emerald-white.html`](dashboards/index-emerald-white.html) | The overview in the emerald-and-white palette the Tableau workbook ended up with. |
| [`dashboards/standalone/`](dashboards/standalone) | The two colour schemes above as single self-contained files (CSS, data and scripts inlined). Download one and double-click it. |

Under every chart there is a short build note, for example *"Tableau sheet OV1: columns MONTH(date), rows SUM(cost), colour cost category; budget as a line on the same axis."* The draft doubles as a build spec for the Tableau sheet.

GitHub shows HTML files as source, not as pages. To see them live, switch on GitHub Pages (Settings, Pages, deploy from the main branch, root folder) and open `https://<your-username>.github.io/ai-usage-poc/dashboards/index.html`, or just clone the repo and open the files locally.

Colours live in small theme files, so a new palette is a few lines. `python build/build_html_themes.py` writes the ten light green and blue schemes of the overview page, each as `dashboards/index-<scheme>.html` plus a standalone file. The eleven earlier schemes are not in this repo.

## The Tableau build

Four dashboards under an **AI Tokenomics** header: **AI Usage Overview**, **Department Details** (pick a department with the selector), **Models & Prices** and **Usage & Efficiency**. Each worksheet reads one flat `prepped_*` table; [DATA_MODEL_OVERVIEW.txt](docs/DATA_MODEL_OVERVIEW.txt) lists which table feeds which page and defines the metrics (spend, budget variance, cost per employee, price per 1M tokens, cache read share, seat utilization).

**[FILL IN: add the Tableau workbook here, or link to it on Tableau Public, once it is final.]**

If you would rather build from the star schema with relationships, [TABLEAU_BUILD_GUIDE.md](docs/TABLEAU_BUILD_GUIDE.md) has the data sources, calculated fields and sheet-by-sheet recipes for the five HTML pages.

The workbook was built live with Claude Code driving Tableau Desktop through [Tableau MCP](https://github.com/tableau/tableau-mcp). Tableau's own guide to getting started is [Use Tableau Studio Headless](https://help.tableau.com/current/api/studio-dev-guide/en-us/use-tableau-studio-headless.html).

## Use the data

Everything is plain CSV. In Tableau, connect to the `prepped_*` files or to the star schema. In Python, with nothing to install:

```python
import csv
from collections import defaultdict

def total(path, value_col):
    out = defaultdict(float)
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            out[row["month"][:4]] += float(row[value_col])
    return out

spend = total("data/fact_ai_spend_monthly.csv", "cost_usd")
budget = total("data/fact_ai_budget_monthly.csv", "budget_usd")
for year in sorted(spend):
    print(year, f"spend ${spend[year]:,.0f}  budget ${budget[year]:,.0f}  {spend[year] / budget[year] - 1:+.1%}")
```

That prints:

```
2025 spend $4,651,700  budget $4,641,920  +0.2%
2026 spend $13,568,495  budget $11,560,980  +17.4%
```

`data/_build_summary.json` holds the headline totals, so you can check a rebuild against it.

## Rebuild the data

Python 3 and nothing else (I used 3.13). Run these from the repo root:

```
python build/pull_sources.py --out .
python build/build_price_history.py --root .
python build/build_mock_company.py --root .
python build/build_dashboard_data.py --root .
python build/build_tableau_overview.py --root .
python build/build_tableau_pages.py --root .
python build/build_html_themes.py
```

The first step downloads the sources into `raw/` (25 price files and the Economic Index file, about 110 MB) and skips what is already there; `--force` fetches again. Steps 2 and 3 read `raw/` and write the analysis tables in `data/`. Steps 4 to 7 need nothing from `raw/`, so you can rerun them with no download after editing the tables.

**Make it your own company.** Change anything in `config/` and rerun steps 3 to 7. Company size is each department's `headcount_start` and `headcount_end` in `company.json`. People-driven use cases and seats scale with headcount on their own. System-driven volumes (ticket triage, document indexing, batch jobs, agents) are multiplied by `fixed_volume_scale`, set to 3.9 for 10,000 people. `usage_multiplier` raises usage per person for named departments (1.5 for Data & Analytics and Product).

**How reproducible is it?** I rebuilt every CSV and page from the raw downloads in a clean copy of this repo and got byte-identical files. Two things can differ if you start from a fresh download:

- `pull_sources.py` fetches LiteLLM's current price file on the day you run it, so the last snapshot will be newer than the 9 December 2026 one I used. Every earlier snapshot is pinned to a commit in `raw/litellm/manifest.json`.
- The generator also reads an OpenRouter daily-token file if it finds one at `../OpenRouter/openrouter_daily_model_tokens.csv`. That file is not part of this repo. Without it, the generator keeps the OpenRouter-derived values (model first-seen dates and the market share table) that are already in `data/`.

## Caveats

- Prices are list prices. Real enterprise contracts often carry discounts, committed-use deals or priority tiers that this ignores.
- Monthly snapshots round each price change to the month; LiteLLM can also record a change days after it happened, and some changes are its own corrections.
- The build date is 9 December 2026, so 9 to 31 December are priced at the 9 December snapshot.
- Long-context surcharges (above 200K or 272K tokens), web search fees and regional pricing are not modelled.
- Microsoft's Phi models have no batch price in LiteLLM, so their batch rows use half the standard price.
- Budgets are mock plans. 2025 follows the planned rollout; 2026 starts from the late-2025 run rate, grows through the year, and includes planned one-off projects at 95% of what they cost.
- Hours saved, if you build them, are illustrative: `dim_use_case.assumed_minutes_saved_per_task` is an assumption, not a measurement.
- Seat prices are assumed contract prices, not published list prices.

## License and credits

The code, and the synthetic data I generated, are under the [MIT license](LICENSE). The real-world data in `data/` keeps its upstream licenses: LiteLLM (MIT), the Anthropic Economic Index (CC BY) and OpenRouter (CC BY 4.0). [NOTICE.md](NOTICE.md) has the attributions and the citation.

Slyfox Labs is fictional, and any resemblance to a real company is a coincidence. This project is not affiliated with or endorsed by Anthropic, OpenAI, Google, Microsoft, Tableau, BerriAI or OpenRouter, and their product and model names belong to them.

I built the generator, the HTML drafts and the Tableau workbook with [Claude Code](https://claude.com/claude-code).

## About me

John Johansson · [johanssonanalytics.com](https://johanssonanalytics.com) · [LinkedIn](https://www.linkedin.com/in/johnsjohansson/) · **[FILL IN: GitHub profile]**
