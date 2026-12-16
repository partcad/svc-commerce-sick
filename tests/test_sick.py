#
# svc-commerce-sick, 2026
#
# Licensed under Apache License, Version 2.0.
#
"""Tests of //pub/svc/commerce/sap's sap_commerce.py as this package's 'sick' enriches it: SICK's catalogue.

sick.com answers a product's CAD files in its FactFinder search, as one
download record per product that lists them all. The search here is a fake
that answers the way sick.com's does, and the category tree is a small one in
the shape tools/sick_index.py writes, served at the URL partcad.yaml names, so
nothing is asked of sick.com or of GitHub. The parameters are the ones
partcad.yaml gives 'sick', read from it.
"""

import base64
import json
import os
import pathlib
import re
import runpy
import subprocess
import urllib.parse

import plugin_models as pm
import pytest

PACKAGE = pathlib.Path(__file__).resolve().parent.parent
SEARCH = "https://www.sick.com/api/fact-finder/search/enUS-sick"


def cad(code, sku, folder, formats=("STEP", "IGS", "DXF", "PDF", "SLDPRT"), named=None):
    """A CAD download record, as sick.com's search answers it: named '<type code> | <part number>', mostly."""
    files = [
        {
            "DefUrl": "/media/EDB_CAD-Daten/%s/%s.%s" % (urllib.parse.quote(folder), urllib.parse.quote(folder), fmt),
            "DefName": "%s.%s" % (folder, fmt),
            "Format": fmt,
            "Size": "1 MB",
        }
        for fmt in formats
    ]
    return {
        "id": "cadp%s" % sku,
        "masterValues": {
            "DefName": named or "%s | %s" % (code, sku),
            "DefType": "Download",
            "CategoryCode": ["g568281", "g569791", "g569837"],
            "DownloadJson": json.dumps(files),
        },
    }


def eplan(code, sku):
    """An EPLAN download record: a CAD download with no 3D model in it."""
    return {
        "id": "eplanp%s" % sku,
        "masterValues": {
            "DefName": code,
            "DownloadJson": json.dumps([{"DefUrl": "/media/eplan/SICK.%s.edz" % sku, "Format": "EPlan"}]),
        },
    }


RECORDS = [
    cad("WL12-3P2431", "1041436", "WL12-3#2##1-S442217"),
    eplan("WL12-3P2431", "1041436"),
    cad("WL12-3N2431", "1041440", "WL12-3#2##1-S442217"),
    cad("WL12-3P2431T01", "1041439", "WL12-3#2##1###-S241709"),
    cad("FLX3-CPUN100", "1085359", "FLX3-CPUN", formats=("IGS", "PDF")),
    # Some are named by the type code alone (the DBS60 encoders).
    cad("DBS60E-B2CJ00100", "1131190", "DBS60E-B2#J0####", formats=("STEP", "DXF"), named="DBS60E-B2CJ00100"),
]

# The tree tools/sick_index.py writes: each product in the category SICK files it under.
INDEX = {
    "format": 1,
    "api": "https://www.sick.com/occ/v2/us",
    "built": "2026-12-16",
    "packages": {
        "": {"children": ["detection-sensors", "safety"], "parts": []},
        "detection-sensors": {
            "name": "Detection sensors",
            "id": "g568257",
            "url": "/catalog/detection-sensors/c/g568257",
            "children": ["photoelectric-sensors"],
            "parts": [],
        },
        "detection-sensors/photoelectric-sensors": {
            "name": "Photoelectric sensors",
            "id": "g172752",
            "url": "/catalog/detection-sensors/photoelectric-sensors/c/g172752",
            "children": ["w12"],
            "parts": [],
        },
        "detection-sensors/photoelectric-sensors/w12": {
            "name": "W12",
            "id": "g555765",
            "url": "/catalog/detection-sensors/photoelectric-sensors/w12/c/g555765",
            "children": [],
            "parts": ["WL12-3N2431", "WL12-3P2431", "WL12-3P2431T01"],
        },
        "safety": {
            "name": "Safety",
            "id": "g568264",
            "url": "/catalog/safety/c/g568264",
            "children": [],
            "parts": ["FLX3-CPUN100"],
        },
    },
    "parts": {
        "WL12-3N2431": {"sku": "1041440", "page": "/p/p241311"},
        "WL12-3P2431": {"sku": "1041436", "page": "/p/p241310"},
        "WL12-3P2431T01": {"sku": "1041439", "page": "/p/p241384"},
        "FLX3-CPUN100": {"sku": "1085359", "page": "/p/p689024", "formats": ["iges"]},
    },
    "products": {},
}
W12 = "detection-sensors/photoelectric-sensors/w12"


class FakeSick:
    def __init__(self, index_url):
        self.records = list(RECORDS)
        self.requested = []
        self.index_url = index_url

    def request(self, http, url, headers=None, data=None, method=None, timeout=60):
        self.requested.append(url)
        parts = urllib.parse.urlsplit(url)
        if url == self.index_url:
            return pm.Response(200, {"Content-Type": "application/json"}, json.dumps(INDEX).encode(), url)
        if parts.path.startswith("/media/"):
            return pm.Response(200, {}, b"ISO-10303-21; " + urllib.parse.unquote(parts.path).encode(), url)
        if url.startswith(SEARCH):
            params = urllib.parse.parse_qs(parts.query)
            assert params["filter"] == ["DefType:Download", "DefCategoryPath:Support/Downloads/CAD"]
            text = params["query"][0].casefold()
            found = [r for r in self.records if text in r["masterValues"]["DefName"].casefold()]
            page, size = int(params["page"][0]), int(params["hitsPerPage"][0])
            body = {
                "hits": found[(page - 1) * size : page * size],
                "paging": {"currentPage": page, "pageCount": max(1, -(-len(found) // size))},
                "totalHits": len(found),
            }
            return pm.Response(200, {"Content-Type": "application/json"}, json.dumps(body).encode(), url)
        return pm.Response(404, {}, b"{}", url)


@pytest.fixture
def parameters(sap_commerce):
    """What partcad.yaml gives 'sick', with the defaults //pub/svc/commerce/sap declares."""
    sap = runpy.run_path(str(sap_commerce), run_name="sap_commerce")
    return sap["parameters_from"](str(PACKAGE / "partcad.yaml"), "sick")


@pytest.fixture
def site(monkeypatch, tmp_path, parameters):
    fake = FakeSick(parameters["index"])
    monkeypatch.setenv("PARTCAD_SICK_CACHE", str(tmp_path / "cache"))
    monkeypatch.setattr(pm.Http, "request", lambda http, url, **kwargs: fake.request(http, url, **kwargs))
    return fake


@pytest.fixture
def ask(site, parameters, sap_commerce):
    def ask(key, subfolder="", country="DE", **more):
        query = pm.query_of(key)
        query["subfolder"] = subfolder
        request = {
            "key": "%s/%s" % (subfolder, key) if subfolder else key,
            "query": query,
            "parameters": dict(parameters, **more),
            "userInfo": {"country": country},
            "api": "get",
        }
        return runpy.run_path(str(sap_commerce), init_globals={"request": request}, run_name="get")["output"]["result"]

    return ask


def test_the_declaration(parameters):
    # The index this package publishes, at the URL its repository serves it at,
    # by the commit that holds it.
    assert re.match(
        r"^https://raw[.]githubusercontent[.]com/partcad/svc-commerce-sick/[0-9a-f]{40}/catalogs/sick[.]json$",
        parameters["index"],
    )
    assert parameters["modelSyntax"] == "plain" and parameters["modelFirstPage"] == 1
    assert parameters["modelCode"] == "^(?P<code>[^ |]+)(?: [|] (?P<sku>[0-9]+))?$"
    # SICK sells everywhere.
    assert parameters["countries"] == ""


def test_sick_s_categories(ask):
    assert ask("deps") == ["detection-sensors", "safety"]
    assert ask("deps", "detection-sensors/photoelectric-sensors") == ["w12"]
    meta = ask("meta", W12)
    assert meta["desc"] == "SICK's 'W12': 3 products with 3D models."
    assert meta["url"] == "https://www.sick.com/us/en/catalog/detection-sensors/photoelectric-sensors/w12/c/g555765"
    assert "Categories: detection-sensors, safety." in ask("meta")["desc"]


def test_a_category_lists_its_products_and_asks_nothing(ask, site, parameters):
    parts = ask("objects/part", W12)
    assert list(parts) == ["WL12-3N2431", "WL12-3P2431", "WL12-3P2431T01"]
    wl = parts["WL12-3P2431"]
    assert wl["type"] == "step"
    # Ordered by SICK's part number, and its page is SICK's.
    assert wl["vendor"] == "sick" and wl["sku"] == "1041436"
    assert wl["url"] == "https://www.sick.com/us/en/p/p241310"
    assert wl["desc"] == "SICK WL12-3P2431: its 3D model, WL12-3P2431.step."
    # A product whose models are IGES only.
    assert ask("objects/part", "safety")["FLX3-CPUN100"]["type"] == "iges"
    assert site.requested == [parameters["index"]]


def test_a_listed_part_s_file_is_its_best_of_the_format(ask, site):
    wl = ask("objects/part", W12)["WL12-3P2431"]
    content = base64.b64decode(ask("files/" + wl["path"]))
    assert content.startswith(b"ISO-10303-21;")
    assert content.endswith(b"/media/EDB_CAD-Daten/WL12-3#2##1-S442217/WL12-3#2##1-S442217.STEP")
    asked = [urllib.parse.urlsplit(url) for url in site.requested if "raw.githubusercontent" not in url]
    assert asked[0].path == "/api/fact-finder/search/enUS-sick"
    assert urllib.parse.parse_qs(asked[0].query)["query"] == ["WL12-3P2431"]
    assert asked[1].netloc == "www.sick.com" and asked[1].path.endswith(".STEP")


def test_naming_a_product(ask):
    wl = ask("objects/part/WL12-3P2431")
    assert wl["type"] == "step" and wl["sku"] == "1041436"
    # The files of its record, as SICK names them.
    assert wl["path"].endswith("/WL12-3_2_1-S442217.STEP")
    assert ask("objects/part/WL12-3P2431;format=iges")["type"] == "iges"
    # Not an EPLAN-only record, nor another product's.
    assert ask("objects/part/WL12-3P2431T01")["sku"] == "1041439"


def test_a_product_the_index_does_not_have(ask, site):
    site.records.append(cad("WTB12-3P2411", "1041700", "WTB12-3"))
    found = ask("objects/part/WTB12-3P2411")
    assert found["sku"] == "1041700" and found["type"] == "step"


def test_a_product_whose_model_is_named_by_its_type_code_alone(ask):
    dbs = ask("objects/part/DBS60E-B2CJ00100")
    assert dbs["type"] == "step" and dbs["sku"] == "DBS60E-B2CJ00100"
    assert dbs["path"].startswith("DBS60E-B2CJ00100/") and dbs["path"].endswith(".STEP")


def test_no_such_product(ask):
    assert ask("objects/part/NOSUCH-1") is None
    assert "SICK has no 3D model of 'NOSUCH-1'" in pm.refusal()["message"]


def test_search_is_answered_from_the_index(ask, site, parameters):
    assert list(ask("search/part?q=WL12-3P2431")) == ["WL12-3P2431", "WL12-3P2431T01"]
    assert list(ask("search/part?q=FLX3", W12)) == []
    # The index, once, and nothing of sick.com.
    assert site.requested == [parameters["index"]]


REFUSED = {
    "WL12-3N2431": {
        "reason": "its model is 2 solids, and a part is one",
        "checked": "2026-12-16",
        "part": "//pub/svc/commerce/sick/products/detection-sensors/photoelectric-sensors/w12:WL12-3N2431",
    }
}


def test_a_product_whose_model_is_no_part_is_left_out(ask, monkeypatch):
    monkeypatch.setitem(INDEX, "refused", REFUSED)
    assert list(ask("objects/part", W12)) == ["WL12-3P2431", "WL12-3P2431T01"]
    assert ask("meta", W12)["desc"] == "SICK's 'W12': 2 products with 3D models."
    assert ask("objects/part/WL12-3N2431") is None
    assert "SICK WL12-3N2431 is left out of the catalogue: its model is 2 solids, and a part is one" in (
        pm.refusal()["message"]
    )


def test_rebuilding_the_index_keeps_what_was_refused(tmp_path):
    tool = runpy.run_path(str(PACKAGE / "tools" / "sick_index.py"), run_name="sick_index")
    path = tmp_path / "sick.json"
    assemblies = {"WL12-3P2431": {"checked": "2026-12-16", "components": 4, "part": REFUSED["WL12-3N2431"]["part"]}}
    tool["write"](dict(INDEX, refused=REFUSED, assemblies=assemblies), str(path))
    assert json.loads(path.read_text(encoding="utf-8")) == dict(INDEX, refused=REFUSED, assemblies=assemblies)
    assert tool["judged"](str(path)) == {"refused": REFUSED, "assemblies": assemblies}
    assert tool["judged"](str(tmp_path / "none.json")) == {}
    # A line per entry, as every index is written.
    assert '  "WL12-3N2431": {"checked": "2026-12-16", ' in path.read_text(encoding="utf-8")


def test_sick_is_for_everybody(ask):
    for country in ("US", "JP", ""):
        assert ask("deps", country=country) == ["detection-sensors", "safety"]


live = pytest.mark.skipif(not os.environ.get("SICK_LIVE"), reason="asks sick.com: set SICK_LIVE=1")


@live
def test_live_a_product_of_the_index_and_its_step_model(monkeypatch, tmp_path, parameters, sap_commerce):
    monkeypatch.setenv("PARTCAD_SICK_CACHE", str(tmp_path / "cache"))
    index = json.loads((PACKAGE / "catalogs" / "sick.json").read_text(encoding="utf-8"))
    code = "WL12-3P2431" if "WL12-3P2431" in index["parts"] else sorted(index["parts"])[0]
    request = {"key": "objects/part/" + code, "parameters": parameters, "userInfo": {"country": "DE"}, "api": "get"}
    part = runpy.run_path(str(sap_commerce), init_globals={"request": request}, run_name="get")["output"]["result"]
    assert part is not None, pm.refusal()
    assert part["sku"] == index["parts"][code].get("sku", code)
    request = {"key": "files/" + part["path"], "parameters": parameters, "userInfo": {"country": "DE"}, "api": "get"}
    content = runpy.run_path(str(sap_commerce), init_globals={"request": request}, run_name="get")["output"]["result"]
    assert base64.b64decode(content).startswith(b"ISO-10303-21;")


def test_the_index_kept_in_the_package_is_whole():
    index = json.loads((PACKAGE / "catalogs" / "sick.json").read_text(encoding="utf-8"))
    assert index["format"] == 1
    packages, parts = index["packages"], index["parts"]
    listed = [code for entry in packages.values() for code in entry["parts"]]
    # Each product once, in its family.
    assert len(listed) == len(set(listed)) == len(parts)
    for path, entry in packages.items():
        for child in entry["children"]:
            assert (path + "/" + child if path else child) in packages
        assert entry["parts"] or entry["children"], path
    assert all(part["page"].startswith("/p/p") for part in parts.values())
    # What is refused says why, when it was found, and which part was built.
    for code, entry in (index.get("refused") or {}).items():
        assert code in parts and entry["reason"] and re.fullmatch(r"\d{4}-\d\d-\d\d", entry["checked"])
        assert entry["part"].startswith("//pub/svc/commerce/sick/products") and entry["part"].endswith(":" + code)


def test_the_declaration_names_the_tree_this_checkout_keeps(parameters):
    """A tree written again and committed is named by its commit, or PartCAD goes on serving the one before."""
    commit = parameters["index"].split("/")[5]
    try:
        named = subprocess.run(
            ["git", "show", "%s:catalogs/sick.json" % commit], cwd=PACKAGE, capture_output=True, check=True
        ).stdout
    except (OSError, subprocess.CalledProcessError):
        pytest.skip("this checkout does not have commit %s" % commit)
    assert named == (PACKAGE / "catalogs" / "sick.json").read_bytes(), "point 'index' at the commit of the new tree"
