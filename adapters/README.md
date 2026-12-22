# Adapters: mirror, don't migrate

The control plane does not replace your catalog. It reads five capabilities from it (SPEC section 10) and adds three attributes most catalogs lack: **certification expiry**, **allowed purposes** and **contested**. Add those as custom attributes in your catalog, export or query them, and map them to the registry format (`schemas/asset.schema.json`).

| MFEA field | Google Knowledge Catalog (formerly Dataplex Universal Catalog) | Collibra | Alation | Microsoft Purview | Spreadsheet / MSME |
| --- | --- | --- | --- | --- | --- |
| asset, owner (C1) | entry + custom aspect for ownership | asset + responsibility (owner/steward) | data object + steward | data asset + owner contact | one row per file/table |
| concept, steward (C2) | business glossary term; `definition` entry link to columns | business term | glossary term | glossary term | glossary tab |
| state, expiry (C3) | custom aspect (lifecycle status, expiry date) | asset status + custom date attribute | trust flag (endorsed / warning / deprecated) + custom field | custom attribute or endorsement | `state`, `expires` columns |
| classification (C4) | custom aspect or policy tag | classification attribute | custom field / policy | classification / sensitivity label | `classification` column |
| lineage (C5) | lineage graph | lineage diagram | lineage | lineage | `derived_from` column, written at indexing time |
| purposes, contested | custom aspect | custom attributes | custom fields | custom attributes | `purposes`, `contested` columns |

Field names and APIs change: check each mapping against the vendor's current documentation before building an adapter. The mapping above names capability classes, not guaranteed field names.

## Reference adapter

`csv_adapter.py` turns a flat export (one row per asset) into a registry the gate can load. It is the lowest-common-denominator path: any catalog that can export CSV, and any MSME with a spreadsheet, can start here.

    python adapters/csv_adapter.py adapters/sample_catalog_export.csv > examples/registry_from_csv.json

Write an adapter for your catalog by producing the same JSON. Contributions of tested adapters are welcome (see CONTRIBUTING.md).
