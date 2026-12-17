# Extras to explore

Ideas for extending the dataset. None of these has been pulled or built.

## US-based vendors that could join the mock company

The mock company buys from Anthropic, OpenAI, Google and Microsoft. These US-based labs sell their own models through their own platforms, and their prices are already in the downloaded LiteLLM history, so adding one is a config change with no new download.

| Vendor | Own platform | In the price history | Fits |
| --- | --- | --- | --- |
| **xAI** (Grok) | xAI API | 45 chat models in the December 2026 file, back to January 2025 | A fifth frontier lab: Grok 3 to Grok 4.x, with fast low-cost variants. |
| **Amazon** (Nova) | AWS Bedrock, Amazon's own cloud | About 165 chat entries (regional variants), back to January 2025 | The low-cost workhorse many AWS-based companies use: Nova Micro, Lite, Pro, Premier and Nova 2. |
| **Perplexity** (Sonar) | Perplexity API | 10 models, back to January 2025 | Web-grounded research and answers with citations. |
| **IBM** (Granite) | watsonx | 11 models, from May 2025 | Smaller open enterprise models; a niche fit. |

Meta (Llama) and NVIDIA (Nemotron) are US-based too, but the price file has no prices for them on their own platforms, only through other hosts, so they don't fit the own-API rule.

## More data to pull

| # | Extra | What it adds | Cost | Watch out |
| ---: | --- | --- | --- | --- |
| 1 | **Exact price-change dates** | The day each price moved instead of the month. For each month where a model in use changed price (8 so far), binary-search the LiteLLM commits that touched the price file. | About 8 to 10 downloads per change, about 80 in all, plus 1 GitHub API call each | LiteLLM's commit date is when the file changed, which can trail the vendor's announcement by days. |
| 2 | **Weekly price snapshots** | Simpler alternative to #1: one snapshot per week instead of per month. | 104 GitHub API calls and 104 downloads (about 250 MB) | The unauthenticated GitHub API allows 60 calls an hour, so it needs two hours or a token. |
| 3 | **Economic Index chat data** | `aei_claude_ai_2026-06-26.csv` from the same release: the task mix of chat conversations, to shape the seat-based chat assistant use cases the way the API data shaped the apps. | 1 download, 219 MB | Consumer and Pro plans, not enterprise seats. |
| 4 | **Earlier Economic Index releases** | API task mix for August 2025 (September 2025 release) and November 2025 and February 2026 (January and March 2026 releases), to turn the benchmark into a trend. | 3 downloads, 7 to 44 MB each | Earlier releases use a different file layout (task-level facets, not the topic hierarchy), so the topics need mapping. |
| 5 | **Quality scores** | Artificial Analysis intelligence index for each company model, for a price-against-capability chart. | A few page or API reads | Credit Artificial Analysis when showing scores. |
| 6 | **Vendor pricing pages** | Wayback Machine copies of the OpenAI, Anthropic and Google pricing pages to cross-check the LiteLLM changes, and published seat prices to replace the assumed ones. | A handful of page reads | Enterprise seat prices are often unpublished. |

## Mock extensions (no download)

| # | Extension | What it adds |
| ---: | --- | --- |
| 7 | Hour of day | An hourly profile per use case, for a weekday × hour heatmap and peak-load views. |
| 8 | Employees | Mock employee ids and per-person usage, for power-user, adoption-funnel and inactive-seat views. About 2,500 rows a month. |
| 9 | Outcomes | Tickets resolved, pull requests merged, contracts reviewed per month, for cost per outcome and ROI pages. |
| 10 | Contract discounts | A committed-use discount per vendor (say 10 to 20%) on top of list price, to show list versus negotiated cost. |
| 11 | Forecast | Projected spend for 2027 from the run rate and the price trend per tier. |
