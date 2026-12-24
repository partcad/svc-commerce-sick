# SICK for PartCAD

`//pub/svc/commerce/sick`: SICK's sensors, safety systems and automation
products as PartCAD parts, by SICK's own categories - a part per type code,
built from SICK's own STEP model of it, and ordered by SICK's part number.

## Usage

```shell
pc list packages //pub/svc/commerce/sick/products
pc list parts //pub/svc/commerce/sick/products/detection-sensors/photoelectric-sensors/w12
pc search parts -P //pub/svc/commerce/sick/products -k WL12-3P2431
pc info //pub/svc/commerce/sick/products:WL12-3P2431
```

## The catalogue

`//pub/svc/commerce/sick/products` is SICK's current products that have a 3D
model, 36,649 of them, by SICK's own categories as sick.com has them -
`accessories`, `detection-sensors`, `distance-sensors`,
`lidar-and-radar-sensors`, `machine-vision-and-identification`,
`motion-control-sensors`, `network-and-connection-technology`,
`other-products`, `process-sensors`, `safety` and `systems` - down to the
product family (`detection-sensors/photoelectric-sensors/w12`), 570 categories
in all, with **each product in its own family only**. A part is a product's
type code:

```
WL12-3P2431                  its STEP model, as SICK publishes it
WL12-3P2431;format=iges      its IGES model
```

with `vendor: sick` and SICK's part number as its `sku` (`1041436`), and its
page on sick.com as its `url`. Listing a category, and searching (by type
code), ask sick.com nothing: the tree is kept in this package. Naming a product
asks sick.com's search for its files, which download without a sign-in, so
that they are always SICK's own; PartCAD keeps them once fetched.

## How it is served

sick.com is built on SAP Commerce, so the catalogue is
[`//pub/svc/commerce/sap`](https://github.com/partcad/svc-commerce-sap)'s
`sap_commerce` - a catalogue of any site built on SAP Commerce, with every
site-specific thing a parameter - enriched here, as `sick`, with sick.com's:

- SAP Commerce's OCC API (`www.sick.com/occ/v2/us`) answers a product by its
  code. sick.com's catalogue, its search and its downloads are a FactFinder
  search (`www.sick.com/api/fact-finder/search/enUS-sick`), which its pages ask
  in the browser.
- A product's CAD files are one download record of that search, named
  `<type code> | <part number>`, which lists its files on sick.com: STEP,
  IGES, SolidWorks, Parasolid, SAT, DXF and EPLAN. The part is drawn from the
  first of STEP and IGES it has.

The tree of categories and the products in each is `catalogs/sick.json`.
`sap_commerce` runs in its own package, where a file of this one is not there
to read, so `sick` names the tree by the URL GitHub serves it at - at the
commit that holds it, so that the package at any revision names exactly the
tree it was published with, and a new tree is a new declaration, which is what
has PartCAD answer the catalogue afresh rather than from what it kept. The
plugin fetches it and keeps it for a day.

## Writing the tree again

```shell
python3 tools/sick_index.py
```

reads, from sick.com's search, every current product variant - its type code,
its part number, its page and the category it is filed under, whose names and
words of address are sick.com's - and which products have a CAD download, and
writes `catalogs/sick.json`: the variants that have one, each in the category
SICK files it under. Of 56,720 current variants, 37,189 have a CAD download and
36,649 are kept; the rest have a type code a part's name cannot hold, or repeat
one. sick.com is asked a page of a thousand records every four seconds, as its
robots.txt asks; what each page held is kept in `.sick-index/`, so a run that
stops starts again where it stopped. It is a few gigabytes over the wire - the
search answers each record whole - and some forty minutes.

Commit what it writes, push it, and then point `index` in `partcad.yaml` at
that commit (a test holds the two together): the catalogue serves it from the
revision that names it.

## Products whose model is no part, and assemblies

Many of SICK's models are several bodies - a sensor and its bracket, an
encoder's housing, shaft and connector - and a part is usually one solid. A
product whose model reads as an assembly of parts that are each one solid is
served as an **assembly**: its STEP file read as a `step` assembly (a part per
component, and per body of a component drawn as several), named,
listed and found as an assembly, and bought as one product by its code. Which
ones is the `assemblies` object of `catalogs/sick.json`, each entry with the day
it was found, how many parts it is, and the name it was checked under. Naming
one as a part is refused, and says to name it as an assembly; each component
of it drawn as several bodies is a part as well, whole, by the name of its link.
Reading a product's bodies as parts takes PartCAD 0.10.125 or later.

A product whose 3D model PartCAD would not take either way - faces that belong
to no solid, a solid OCCT finds invalid, whether as one part or as a part of
the assembly - is left out: it is in no listing and no search, and naming it is
refused with the reason. Which, and why, is the `refused` object of
`catalogs/sick.json`, each entry with the day it was found and the part that
was built. Writing the tree again keeps both. They are added to by building
products with PartCAD, with //pub/svc/commerce/sap's `tools/check_parts.py`,
from a checkout of partcad-index that points this package at this checkout:

```shell
python3 ../svc-commerce-sap/tools/check_parts.py --root ../partcad-index --into catalogs/sick.json \
    --index catalogs/sick.json --package //pub/svc/commerce/sick/products --sample 100
```

Then commit, push and point `index` at the commit, as for a new tree. A
refused product, or an assembly, is not served as a part, so to check one again
take it out of its list first; take it out for good once SICK's model is one
solid.

## Development

The tests run `sap_commerce.py` the way PartCAD runs it as `sick`, against a
search made up in the shape sick.com's answers in and a small tree in the shape
`tools/sick_index.py` writes, and ask neither sick.com nor GitHub for anything.
They need the plugin, which they find at `$SAP_COMMERCE` or in a checkout of
`svc-commerce-sap` beside this one, and PartCAD's `plugin_models`, which they
find in an installed `partcad`, in `$PARTCAD_WRAPPERS`, or in a PartCAD checkout
beside this one:

```shell
$ pip install pytest pyyaml
$ python -m pytest tests
$ SICK_LIVE=1 python -m pytest tests   # and against sick.com, and the tree on GitHub
```

## License

Apache License 2.0; see [LICENSE](LICENSE). The models are SICK's: nothing of
theirs is in this repository but the names of its products and categories, in
`catalogs/sick.json`, and the plugin fetches the models when a part is built.
