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
        for key in ("benchmark", "causal", "training", "free")
    }
    page = (ROOT / "ui/index.html").read_text()
    # Reuse the actual case viewer, training plots and evaluation table.
    head = page[:page.index(" if(!i){", page.index("function render(i)"))]
    head = head.replace("Local runtime", "Saved results").replace(
        "Investigate an incident", "Explore an incident"
    ).replace("Local incident analysis", '<a href="https://github.com/AnishChinnam/atlas" style="color:inherit">Source and setup</a>')
    head = head.replace("Compare service health with policy. Inspect the evidence behind each decision.",
                        "Replay 12 saved tests of the three-tool baseline on simulated data. No live model runs here.")
    viewer = page[page.index("function workspace()"):page.index("let context=")]
    viewer = viewer[:viewer.index('return `<section class="query">')] + """
 return `<section class="query"><label for="case-select">Saved question</label>
 <select id="case-select" style="width:100%;margin:10px 0 20px;padding:14px;background:#172331;color:white;font:inherit" onchange="inspect(Number(this.value))">
 ${D.benchmark.cases.map((c,i)=>'<option value="'+i+'" '+(c===r?'selected':'')+'>'+esc(c.question)+'</option>').join('')}
 </select></section>
 """ + viewer[viewer.index('<div class="grid '):]
    plots = page[page.index("function training()"):page.index("fetch('/data')")]
    data = json.dumps(reports).replace("<", r"\u003c")
    html = head + "}\n" + viewer + plots + f"let live=null; D={data}; inspect(3);</script></html>"
    if (OUT / 'workspace/index.html').exists():
        html = html.replace('>Source and setup</a>', '>Source and setup</a> · <a style="color:inherit" href="./workspace/">Open workspace</a>')
    (OUT / 'index.html').write_text(html)
    for f in (ROOT / 'ui').glob('*-LICENSE.txt'):
        copyfile(f, OUT / f.name)
    (OUT / '.nojekyll').touch()


if __name__ == '__main__':
    main()
