"""Shared helpers for reading LiteLLM price snapshots (stdlib only)."""
import json
import os
import re

PRICE_FILE = "model_prices_and_context_window.json"
PER_M = 1_000_000

# Modes whose price is per token and that a usage dashboard cares about.
TOKEN_MODES = {"chat", "completion", "responses", "embedding"}
IMAGE_MODES = {"image_generation"}

PROVIDER_GROUPS = [
    (r"^openai$|^text-completion-openai$", "OpenAI API", True),
    (r"^anthropic$", "Anthropic API", True),
    (r"^gemini$", "Google Gemini API", True),
    (r"^vertex_ai", "Google Vertex AI", False),
    (r"^azure", "Microsoft Azure", False),
    (r"^bedrock", "AWS Bedrock", False),
    (r"^sagemaker", "AWS Bedrock", False),
    (r"^openrouter$", "OpenRouter", False),
    (r"^xai$", "xAI API", True),
    (r"^mistral$|^codestral$|^text-completion-codestral$", "Mistral API", True),
    (r"^deepseek$", "DeepSeek API", True),
    (r"^cohere", "Cohere API", True),
    (r"^moonshot$", "Moonshot API", True),
    (r"^dashscope$", "Alibaba Cloud", True),
    (r"^perplexity$", "Perplexity API", True),
]

MAKERS = [
    (r"claude", "Anthropic"),
    (r"gpt-oss", "OpenAI"),
    (r"(^|[/._:-])(gpt|chatgpt|o1|o3|o4|dall-e|davinci|babbage|whisper|tts|sora|codex|omni-moderation|text-moderation)([-_.:]|\d|$)", "OpenAI"),
    (r"text-embedding-3|text-embedding-ada|gpt-image|gpt-realtime|computer-use-preview", "OpenAI"),
    (r"gemini|gemma|imagen|veo|palm|bison|gecko|text-embedding-00|text-multilingual-embedding|learnlm|nano-banana", "Google"),
    (r"llama", "Meta"),
    (r"mistral|mixtral|codestral|magistral|devstral|pixtral|ministral|voxtral", "Mistral"),
    (r"deepseek", "DeepSeek"),
    (r"qwen|qwq", "Alibaba (Qwen)"),
    (r"grok", "xAI"),
    (r"command|embed-english|embed-multilingual|embed-v4|c4ai|aya", "Cohere"),
    (r"(^|[/._-])nova|titan", "Amazon"),
    (r"glm|zai-org|z-ai", "Zhipu (Z.ai)"),
    (r"kimi|moonshot", "Moonshot AI"),
    (r"minimax", "MiniMax"),
    (r"jamba|(^|[/._-])j2-", "AI21"),
    (r"(^|[/._-])phi-?\d", "Microsoft"),
    (r"sonar", "Perplexity"),
    (r"mimo", "Xiaomi"),
    (r"nemotron", "NVIDIA"),
    (r"granite", "IBM"),
    (r"flux", "Black Forest Labs"),
    (r"stable-diffusion|sd3|stability|stable-image", "Stability AI"),
    (r"voyage", "Voyage AI"),
    (r"jina", "Jina AI"),
]


def provider_group(provider):
    p = (provider or "").lower()
    for pat, name, first_party in PROVIDER_GROUPS:
        if re.search(pat, p):
            return name, first_party
    return (provider or "unknown"), False


def maker_of(key):
    k = key.lower()
    for pat, name in MAKERS:
        if re.search(pat, k):
            return name
    return "Other"


def model_name_of(key, provider):
    """The key without a leading provider prefix, e.g. 'bedrock/us.anthropic.x' -> 'us.anthropic.x'."""
    if provider and key.lower().startswith(provider.lower() + "/"):
        return key[len(provider) + 1:]
    head, _, tail = key.partition("/")
    return tail if tail and head.lower() in {"openai", "anthropic", "gemini", "vertex_ai", "azure", "bedrock",
                                             "openrouter", "xai", "mistral", "deepseek", "groq", "together_ai",
                                             "fireworks_ai", "deepinfra", "perplexity", "cohere"} else key


def num(v):
    if v is None or v == "":
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def per_m(v):
    v = num(v)
    return None if v is None else round(v * PER_M, 6)


def load_snapshot(raw_root, snap):
    with open(os.path.join(raw_root, snap, PRICE_FILE), encoding="utf-8") as fh:
        data = json.load(fh)
    return {k: v for k, v in data.items() if isinstance(v, dict) and k != "sample_spec"}


def blended(inp, out):
    if inp is None or out is None:
        return None
    return round((3 * inp + out) / 4, 6)


def price_row(key, spec):
    """Normalised price fields (USD per 1M tokens, or per image) for one LiteLLM entry, or None."""
    mode = spec.get("mode")
    provider = spec.get("litellm_provider")
    inp = per_m(spec.get("input_cost_per_token"))
    out = per_m(spec.get("output_cost_per_token"))
    img = num(spec.get("output_cost_per_image"))
    if mode in TOKEN_MODES:
        if inp is None and out is None:
            return None
    elif mode in IMAGE_MODES:
        if img is None and inp is None and out is None:
            return None
    else:
        return None
    group, first_party = provider_group(provider)
    reasoning = per_m(spec.get("output_cost_per_reasoning_token"))
    return {
        "litellm_key": key,
        "provider": provider or "",
        "provider_group": group,
        "is_first_party_api": first_party,
        "maker": maker_of(key),
        "model_name": model_name_of(key, provider),
        "mode": mode,
        "price_input_per_1m": inp,
        "price_output_per_1m": out,
        "price_blended_3to1_per_1m": blended(inp, out),
        "price_cache_read_per_1m": per_m(spec.get("cache_read_input_token_cost")),
        "price_cache_write_per_1m": per_m(spec.get("cache_creation_input_token_cost")),
        "price_batch_input_per_1m": per_m(spec.get("input_cost_per_token_batches")),
        "price_batch_output_per_1m": per_m(spec.get("output_cost_per_token_batches")),
        "price_reasoning_output_per_1m": reasoning,
        "price_per_image": img,
        "max_input_tokens": spec.get("max_input_tokens") or spec.get("max_tokens") or "",
        "max_output_tokens": spec.get("max_output_tokens") or "",
        "deprecation_date": spec.get("deprecation_date") or "",
    }


def snapshots(raw_root):
    with open(os.path.join(raw_root, "manifest.json"), encoding="utf-8") as fh:
        return json.load(fh)["snapshots"]
