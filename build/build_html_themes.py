"""Build the HTML colour-scheme variants of the AI Tokenomics overview page (dashboards/index.html only).

For every theme in THEMES (round 2: ten light green / blue on cream or white, with series colours beyond orange-blue-yellow-green)
and every theme CSS already in dashboards/themes/ (round 1) this writes
  dashboards/themes/<slug>.css                  CSS variable overrides, layered after assets/dash.css
  dashboards/index-<slug>.html                  the overview page linked to that theme
  dashboards/standalone/AI-Tokenomics-<slug>.html   one self-contained file (CSS, data and JS inlined)
and rebuilds dashboards/themes.html, the gallery of all schemes.
Series colours: --c1..--c4 are the four cost categories in stack order; --c2 is also the single-series accent (spend bars,
bullets), so it carries the theme hue.  --cx is the neutral "other" colour.
Usage: python -I build/build_html_themes.py
"""
import html
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent / "dashboards"
VARS = ["bg", "ink", "ink2", "rule", "grid", "axis", "shade", "strip", "c1", "c2", "c3", "c4", "cx", "good", "bad"]

# slug: (name, description, family, vars in VARS order)
THEMES = {
    "fern-cream": ("Fern & Cream", "Cream page, fern green accent, brick, honey and periwinkle series", "green",
                   "#f5f0e1 #1c2a20 #5a665c #e3dcc4 #ece6d2 #b9b196 #eee8d4 #254a33 #c24e3b #2e7d5b #dfa832 #5d70b3 #a9a38b #2e7d3a #b8402a"),
    "sage-white": ("Sage on White", "Clean white, muted sage green; clay, light sage and aubergine series", "green",
                   "#ffffff #1b241e #5d6a62 #e4e9e5 #eef1ee #b8c2bb #f3f6f4 #34543f #c9855f #3a6b52 #a9c3a4 #5a4e7c #9ba39d #2f7d3d #b8402a"),
    "olive-linen": ("Olive Linen", "Linen cream with an olive header; rust, teal and gold series", "green",
                    "#f4efe2 #26271a #686a55 #e2dcc6 #ebe6d3 #b8b399 #ede7d4 #4b5320 #b4532a #6b7a2a #3f8290 #c9a227 #a7a38c #4c7d2c #b8402a"),
    "emerald-white": ("Emerald White", "Bright white, emerald green, magenta, indigo and amber series", "green",
                      "#fcfefc #10261b #566a5f #e1ebe5 #edf3ef #b5c6bb #f1f6f3 #0f5132 #b83280 #0f8a5f #4c51bf #d69e2e #9aa8a0 #1c8a4f #c0392b"),
    "pine-parchment": ("Pine & Parchment", "Warm parchment, deep pine header; madder, ochre and denim series", "green",
                       "#f2ead3 #1a2e2a #5d6b64 #e0d6ba #e9e0c8 #b5ab8e #ece3cb #1b3a34 #a63d40 #1f6f5c #c68a2b #4a6fa5 #a39e86 #2a7a46 #b03a2e"),
    "harbor-white": ("Harbor White", "White page, navy ink and header; coral, jade and lilac series", "blue",
                     "#ffffff #14213d #5b667a #e3e8f0 #eef1f6 #b7c0cf #f3f5f9 #14213d #e07a5f #1d4e89 #3d9970 #8e6bbf #9ca6b6 #2f855a #c0392b"),
    "blue-cream": ("Blue & Cream", "Warm cream page, steel blue accent; persimmon, seafoam and bronze series", "blue",
                   "#f7f2e4 #1b2a41 #5d6877 #e3dcc7 #ece6d3 #b8b29b #eee8d6 #1b3a5c #cf5c36 #2a5d9f #5aa6a0 #b8872f #a6a28f #2e7d4f #b8402a"),
    "sky-paper": ("Sky Paper", "Cool pale-blue paper; rose, teal and violet series on a clear blue accent", "blue",
                  "#f4f8fc #12263a #566a7d #dde6ef #e8eef5 #b3c1d0 #ebf1f7 #1f5f8b #d64f7a #1f6fb2 #25a18e #7f6cc9 #9fb0c0 #2f855a #c0392b"),
    "denim-cream": ("Denim Cream", "Soft cream, denim blue; raspberry, moss and gold series", "blue",
                    "#faf5e8 #22303f #607080 #e6dfcb #eee8d6 #bbb59f #f0eada #2c4a6e #a8435a #3b6ea8 #7a9e4a #d3a042 #a9a592 #3f7d3a #b03a2e"),
    "ice-ink": ("Ice & Ink", "Near-white with ink-black header; crimson, cyan and purple series on cobalt", "blue",
                "#fcfdff #0d1b2a #536172 #e1e6ee #edf0f5 #b4bdc9 #f2f4f8 #0d1b2a #d1495b #0b5fa5 #00a6a6 #6a4c93 #98a3b2 #2b8a57 #c0392b"),
}


def css(slug, name, desc, vals):
    v = vals.split()
    assert len(v) == len(VARS), slug
    body = ";".join(f"--{k}:{x}" for k, x in zip(VARS, v))
    return f"/* {name}: {desc} */\n:root{{color-scheme:light;{body}}}\n"


def read_css_theme(path):
    txt = path.read_text(encoding="utf-8")
    m = re.match(r"/\* (.+?): (.+?) \*/", txt)
    vals = dict(re.findall(r"--([a-z0-9]+):(#[0-9a-fA-F]+)", txt))
    light = "color-scheme:light" in txt
    return m.group(1), m.group(2), vals, light


def main():
    tdir = ROOT / "themes"
    sdir = ROOT / "standalone"
    sdir.mkdir(exist_ok=True)
    index = (ROOT / "index.html").read_text(encoding="utf-8")
    dash_css = (ROOT / "assets" / "dash.css").read_text(encoding="utf-8")
    data_js = (ROOT / "assets" / "data.js").read_text(encoding="utf-8")
    charts_js = (ROOT / "assets" / "charts.js").read_text(encoding="utf-8")

    for slug, (name, desc, fam, vals) in THEMES.items():
        (tdir / f"{slug}.css").write_text(css(slug, name, desc, vals), encoding="utf-8")

    entries = []
    for path in sorted(tdir.glob("*.css")):
        slug = path.stem
        name, desc, vals, light = read_css_theme(path)
        theme_css = path.read_text(encoding="utf-8")
        page = index.replace("<title>AI Spend Overview</title>", f"<title>{html.escape(name)} · AI Spend Overview</title>")
        page = page.replace('<link rel="stylesheet" href="assets/dash.css">',
                            f'<link rel="stylesheet" href="assets/dash.css">\n<link rel="stylesheet" href="themes/{slug}.css">')
        (ROOT / f"index-{slug}.html").write_text(page, encoding="utf-8")
        sa = page.replace('<link rel="stylesheet" href="assets/dash.css">\n<link rel="stylesheet" href="themes/' + slug + '.css">',
                          f"<style>\n{dash_css}\n</style>\n<style>\n{theme_css}</style>")
        sa = sa.replace('<script src="assets/data.js"></script>', f"<script>\n{data_js}\n</script>")
        sa = sa.replace('<script src="assets/charts.js"></script>', f"<script>\n{charts_js}\n</script>")
        assert 'src="assets/' not in sa and 'href="assets/' not in sa, slug
        (sdir / f"AI-Tokenomics-{slug}.html").write_text(sa, encoding="utf-8")
        fam = THEMES[slug][2] if slug in THEMES else ("dark" if not light else "light")
        entries.append((slug, name, desc, vals, fam))

    # gallery
    groups = [("green", "New: green on cream or white"), ("blue", "New: blue on cream or white"),
              ("dark", "Earlier round: dark schemes"), ("light", "Earlier round: light schemes")]
    out = ['<!DOCTYPE html>\n<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">\n'
           f'<title>AI Tokenomics colour schemes</title>\n<style>body{{margin:0;font:15px/1.4 system-ui,sans-serif;background:#111;color:#eee;padding:24px}}\n'
           'h1{margin:0 0 4px;font-size:24px}h3{margin:32px 0 12px;font-size:17px;color:#cfd6e0}.lead{color:#aaa;margin:0 0 20px}\n'
           '.g{display:grid;grid-template-columns:repeat(auto-fit,minmax(560px,1fr));gap:24px}\n'
           'section{background:#1b1b1b;border:1px solid #333;border-radius:8px;overflow:hidden}\n'
           'section header{padding:12px 16px;display:grid;grid-template-columns:1fr auto;gap:2px 12px;align-items:center}\n'
           'h2{margin:0;font-size:17px}header p{margin:0;color:#aaa;grid-column:1}.sw{display:flex;gap:4px;grid-column:2;grid-row:1}\n'
           '.sw i{width:22px;height:22px;border-radius:4px;border:1px solid #555}header a{grid-column:2;color:#8ab4ff;text-align:right;font-size:13px}\n'
           'iframe{width:100%;height:560px;border:0;border-top:1px solid #333;background:#fff}</style></head>\n<body>']
    out.append(f'<h1>AI Tokenomics: {len(entries)} colour schemes</h1><p class="lead">The overview page in each scheme. '
               'Swatches: page, header strip, then the four series colours and the neutral.</p>')
    for gk, gt in groups:
        items = [e for e in entries if e[4] == gk]
        if not items:
            continue
        out.append(f'<h3>{gt}</h3><div class="g">')
        for slug, name, desc, vals, _ in items:
            sw = "".join(f'<i style="background:{vals[k]}"></i>' for k in ["bg", "strip", "c1", "c2", "c3", "c4", "cx"])
            out.append(f'<section><header><h2>{html.escape(name)}</h2><p>{html.escape(desc)}</p><div class="sw">{sw}</div>'
                       f'<a href="index-{slug}.html">Open full page</a></header>'
                       f'<iframe loading="lazy" src="index-{slug}.html" title="{html.escape(name)} overview"></iframe></section>')
        out.append("</div>")
    out.append("</body></html>\n")
    (ROOT / "themes.html").write_text("".join(out), encoding="utf-8")
    print(len(entries), "themes;", ", ".join(s for s, *_ in entries))


main()
