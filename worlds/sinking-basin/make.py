"""Builds index.html: page.html with the house from ../cork-house/index.html put in."""
from pathlib import Path

here = Path(__file__).parent
house = (here.parent / "cork-house" / "index.html").read_text(encoding="utf-8")
page = (here / "page.html").read_text(encoding="utf-8")
part = house[house.index("/* materials */"):house.index("/* ground or flooded sink")]
part = part.replace("const outside=new T.Group();S.add(outside);", "")
assert "/*HOUSE*/" in page
(here / "index.html").write_text(page.replace("/*HOUSE*/", part), encoding="utf-8", newline="\n")
