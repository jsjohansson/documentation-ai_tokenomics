# raw/

The downloads behind the data, kept unfiltered. They are not stored in this repo (about 110 MB). Fetch them from the repo root with:

```
python build/pull_sources.py --out .
```

| Path | What it is | Source and license |
| --- | --- | --- |
| `litellm/<date>/model_prices_and_context_window.json` | One LiteLLM price file per month (the last commit before the 1st, January 2025 to the current month), plus the current file on the day you run it | [BerriAI/litellm](https://github.com/BerriAI/litellm), MIT |
| `litellm/manifest.json` | **In this repo.** The commit, commit date and download URL of every snapshot I used | |
| `economic_index/release_2026_06_26/` | The Anthropic Economic Index first-party API file (about 74 MB) and its data documentation | [Anthropic/EconomicIndex](https://huggingface.co/datasets/Anthropic/EconomicIndex) on Hugging Face, CC BY |

`pull_sources.py` skips files that are already on disk; `--force` fetches them again, `--skip-litellm` and `--skip-aei` fetch only one source. It makes unauthenticated GitHub API calls (about one per snapshot), which GitHub limits to 60 an hour.

A fresh pull also downloads the current LiteLLM file, which is newer than the 9 December 2026 one I used, so the last snapshot of a rebuild will differ slightly. The manifest pins every snapshot I used to a commit.
