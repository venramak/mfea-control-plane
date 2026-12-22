"""Rebuild demo/index.html from template.html, gate.js and the conformance cases (one self-contained page)."""
import json, pathlib, yaml
here = pathlib.Path(__file__).parent
cases = json.dumps(yaml.safe_load((here.parent / "conformance" / "cases.yaml").read_text()), separators=(",", ":"))
page = (here / "template.html").read_text().replace("/*CASES*/", cases.replace("</", "<\\/")).replace("/*GATE*/", (here / "gate.js").read_text())
(here / "index.html").write_text(page)
print("demo/index.html", len(page), "bytes")
