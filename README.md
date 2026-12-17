# AI Usage POC: The Synthetic Company -- Slyfox Labs' AI bill, priced at real model prices

> **Draft.** Anything in bold square brackets, like **[FILL IN: …]**, is mine to complete before this goes public.

This is the data and the HTML drafts behind my blog post, **[FILL IN: post title and link]**. The post is about *how* I took a dashboard from an HTML prototype to a Tableau workbook, side by side with Claude Code and the Tableau MCP connector. This repo is the *what*: the Tableau-ready data the dashboard runs on and the HTML drafts I iterated on.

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
| **Prices** | Real list prices from monthly snapshots of the LiteLLM price file, January 2025 to December 2026 |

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
| [`data/`](data) | The 13 flat `prepped_*` CSVs the Tableau workbook reads, one per question, no joins. Every column is in the [data dictionary](docs/DATA_DICTIONARY.md). |
| [`dashboards/`](dashboards) | The HTML POC drafts (see [below](#the-html-drafts)). |
| [`docs/`](docs) | The [data dictionary](docs/DATA_DICTIONARY.md) and the figures above. |
| [`NOTICE.md`](NOTICE.md) | The upstream sources and their licenses. |

The generator that produced the data (a seeded Python script, plus the raw downloads) is not part of this repo.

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

- **LiteLLM model price file** (`model_prices_and_context_window.json` in [BerriAI/litellm](https://github.com/BerriAI/litellm), MIT license). One version per month, the last commit before the 1st, January 2025 to December 2026, plus the version of 9 December 2026. It prices every API call and gives the real price-change history.
- **Anthropic Economic Index**, June 2026 release, the first-party API file ([Hugging Face](https://huggingface.co/datasets/Anthropic/EconomicIndex), CC BY). It nudges the mix of the company's API traffic halfway toward what businesses really use the API for, and it is the benchmark on the Usage page.
- **OpenRouter rankings** (CC BY 4.0). Model first-seen dates (the company switches to a new model a few weeks after each release) and the market's vendor share for the "company against market" chart. Reference only: OpenRouter traffic leans toward coding tools and hobby use, so it is not an enterprise benchmark.
- **Invented.** Ten departments, 21 use cases and which departments run them, the model roadmap, seat products, budgets and the events timeline. The generator is seeded, so it gives the same data every time.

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

All thirteen are in `data/`, and the [data dictionary](docs/DATA_DICTIONARY.md) lists every column. The ones to start with:

| File | Rows | Grain |
| --- | ---: | --- |
| `prepped_overview_monthly.csv` | 240 | department × month: headcount, budget, spend by cost category, API and seat cost, tokens. The main table behind the overview |
| `prepped_dept_breakdown.csv` | 379 | department × cost category, vendor, use case or model, with 2025 rows for the year comparison |
| `prepped_company_monthly.csv` | 24 | company tokens, price per 1M, cache read share and frontier share by month |
| `prepped_seats_monthly.csv` | 672 | seats paid and used by department and product |
| `prepped_model_switches.csv` | 52 | each model switch with start and end dates and prices |
| `prepped_daily_api.csv` | 697 | daily API cost for the calendar heatmap |

The other seven cover KPI tile text, the event timeline, tier prices, vendor cost, vendor market share, real price changes and the Economic Index task mix.

### How a usage row gets its price

For each day, department, use case and model, the generator priced tokens like this: input tokens are billed at the model's input price, except the cached ones, which are billed at its cache-read price. Output and hidden reasoning tokens are billed at the output price. Batch rows use the batch prices. The price is the one in the latest LiteLLM snapshot on or before that day. Chat-assistant usage is covered by seat licenses, so its billed cost is 0 and a separate `list_price_value_usd` column shows what the same tokens would cost on the API. The `prepped_*` tables are the result of that pricing, already summed for the dashboards.

## How I built it

I generated the company's usage and priced it in Python, summed it into one flat table per question (the `prepped_*` files here), and then built the pages on top. The workbook has no joins, relationships or blends: every worksheet reads one flat CSV. I draft the design in HTML first, where iteration is cheapest, then have Claude Code move the design and calculations into Tableau through the Tableau MCP connector. The post walks through that, including what worked, what didn't, and why a BI Engineer still has to lead. **[FILL IN: link to the post again, or a one-line pitch.]**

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

Colours live in small theme files (`dashboards/themes/`), so a new palette is a few lines.

## The Tableau build

Four dashboards under an **AI Tokenomics** header: **AI Usage Overview**, **Department Details** (pick a department with the selector), **Models & Prices** and **Usage & Efficiency**. Each worksheet reads one flat `prepped_*` table.

**[FILL IN: add the Tableau workbook here, or link to it on Tableau Public, once it is final.]**

The workbook was built live with Claude Code driving Tableau Desktop through [Tableau MCP](https://github.com/tableau/tableau-mcp). Tableau's own guide to getting started is [Use Tableau Studio Headless](https://help.tableau.com/current/api/studio-dev-guide/en-us/use-tableau-studio-headless.html).

## Use the data

Everything is plain CSV. In Tableau, connect to the `prepped_*` files. In Python, with nothing to install:

```python
import csv
from collections import defaultdict

def total(path, value_col):
    out = defaultdict(float)
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            out[row["month"][:4]] += float(row[value_col])
    return out

spend = total("data/prepped_overview_monthly.csv", "spend_usd")
budget = total("data/prepped_overview_monthly.csv", "budget_usd")
for year in sorted(spend):
    print(year, f"spend ${spend[year]:,.0f}  budget ${budget[year]:,.0f}  {spend[year] / budget[year] - 1:+.1%}")
```

That prints:

```
2025 spend $4,651,700  budget $4,641,920  +0.2%
2026 spend $13,568,495  budget $11,560,980  +17.4%
```

## Caveats

- Prices are list prices. Real enterprise contracts often carry discounts, committed-use deals or priority tiers that this ignores.
- Monthly snapshots round each price change to the month; LiteLLM can also record a change days after it happened, and some changes are its own corrections.
- The build date is 9 December 2026, so 9 to 31 December are priced at the 9 December snapshot.
- Long-context surcharges (above 200K or 272K tokens), web search fees and regional pricing are not modelled.
- Microsoft's Phi models have no batch price in LiteLLM, so their batch rows use half the standard price.
- Budgets are mock plans. 2025 follows the planned rollout; 2026 starts from the late-2025 run rate, grows through the year, and includes planned one-off projects at 95% of what they cost.
- Seat prices are assumed contract prices, not published list prices.

## License and credits

The code, and the synthetic data I generated, are under the [MIT license](LICENSE). The real-world data behind `data/` keeps its upstream licenses: LiteLLM (MIT), the Anthropic Economic Index (CC BY) and OpenRouter (CC BY 4.0). [NOTICE.md](NOTICE.md) has the attributions and the citation.

Slyfox Labs is fictional, and any resemblance to a real company is a coincidence. This project is not affiliated with or endorsed by Anthropic, OpenAI, Google, Microsoft, Tableau, BerriAI or OpenRouter, and their product and model names belong to them.

I built the data, the HTML drafts and the Tableau workbook with [Claude Code](https://claude.com/claude-code).

## About me

John Johansson · [johanssonanalytics.com](https://johanssonanalytics.com) · [LinkedIn](https://www.linkedin.com/in/johnsjohansson/) · **[FILL IN: GitHub profile]**
