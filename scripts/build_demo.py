"""Create a static case explorer using the committed, simulated benchmark."""
import json
from pathlib import Path
from shutil import copyfile

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "site"


def main():
    OUT.mkdir(exist_ok=True)
    reports = {
        key: json.loads((ROOT / "results" / f"{key}.json").read_text())
        for key in ("boundaries", "benchmark", "causal", "training", "free")
    }
    page = (ROOT / "ui/index.html").read_text()
    # Reuse the actual case viewer, training plots and evaluation table.
    head = page[:page.index(" if(!i){", page.index("function render(i)"))]
    head = head.replace("Local runtime", "Saved results").replace(
        "Investigate an incident", "Incident replay"
    ).replace("Local incident analysis", '<a href="https://github.com/AnishChinnam/atlas" style="color:inherit">Source and setup</a>')
    head = head.replace("Compare service health with policy. Inspect the evidence behind each decision.",
                        "Step through 12 simulated incidents and inspect each tool call.")
    viewer = page[page.index("function workspace()"):page.index("let context=")]
    viewer = viewer[:viewer.index('return `<section class="query">')] + """
 return `<section class="query"><div class="case-nav"><label for="case-select">Case ${String(D.benchmark.cases.indexOf(r)+1).padStart(2,'0')} / ${D.benchmark.cases.length}</label>
 <a href="https://github.com/AnishChinnam/atlas/blob/main/docs/study.md">Research study ↗</a>
 <button aria-label="Previous case" onclick="inspect((Number(document.getElementById('case-select').value)+${D.benchmark.cases.length}-1)%${D.benchmark.cases.length})">←</button>
 <button aria-label="Next case" onclick="inspect((Number(document.getElementById('case-select').value)+1)%${D.benchmark.cases.length})">→</button></div>
 <select id="case-select" style="width:100%;margin:10px 0 20px;padding:14px;background:#172331;color:white;font:inherit" onchange="inspect(Number(this.value))">
 ${D.benchmark.cases.map((c,i)=>'<option value="'+i+'" '+(c===r?'selected':'')+'>'+esc(c.question)+'</option>').join('')}
 </select></section>
 """ + viewer[viewer.index('<div class="grid '):]
    plots = page[page.index("function training()"):page.index("fetch('/data')")]
    data = json.dumps(reports).replace("<", r"\u003c")
    html = head + "}\n" + viewer + plots + f"let live=null; D={data}; inspect(3);</script></html>"
    (OUT / 'index.html').write_text(html)
    for f in (ROOT / 'ui').glob('*-LICENSE.txt'):
        copyfile(f, OUT / f.name)
    for asset in ("appearance.js", "atlas.svg", "relief.js", "ridge.png", "ridge.webp", "cover.js", "motion.js", "motion.css", "display.ttf", "display-OFL.txt", "entrance.js", "frontend-notices.txt"):
        copyfile(ROOT / "web/public" / asset, OUT / asset)
    (OUT / '.nojekyll').touch()


if __name__ == '__main__':
    main()
