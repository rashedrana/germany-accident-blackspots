# ETL Pipeline - Germany's Accident Black Spots

How the data behind this project (and its dashboard) gets from the
published sources to the files in this repository. The build was written
as a single prep script (`prep.py`); this document and `etl_pipeline.py`
formalise the flow, so anyone can rebuild every derived file from the
sources and check the result.

## Overview

```
SOURCE                      EXTRACT                   TRANSFORM                 LOAD
Destatis Unfallatlas  --->  9 yearly ZIPs       --->  prep.py            ---> dashboard/powerbi/data/
(yearly CSV, EPSG:25832,      (LinRef member,           harmonise columns,      6 fact tables,
 semicolon, UTF-8-SIG)        read as str)              AGS build + roll-up,    8 dimensions
                                                        coordinate check,
Destatis Gemeinde-      --->  gv.xlsx (in /tmp)  --->  join on AGS        ---> dashboard/data.json
verzeichnis (pop.                                       (population 2024)      (pre-aggregated
 31.12.2024)                                                                    filter cells)
GADM DEU level 2        --->  gadm_deu2.geojson --->  Kreis names by AGS
(geometry + names)          (in /tmp)
```

## Sources

| Source | What | Where |
|---|---|---|
| Destatis, Unfallatlas | One ZIP per year, 2016-2024, every police-recorded injury accident with coordinates | `data/Unfallorte*_EPSG25832_CSV.zip` (local only — NOT committed, see `.gitignore`) |
| Destatis, Gemeindeverzeichnis | Population by Kreis, 31.12.2024 | Workbook staged as `/tmp/gv.xlsx` at build time |
| GADM (gadm.org) | Germany level-2 boundaries; Kreis names from the geometry properties | GeoJSON staged as `/tmp/gadm_deu2.geojson` at build time |

## Transform rules (verified against the committed outputs)

- Coverage caveat: 2016 covers 8 Länder only; all 16 Länder are
  covered from 2020. The README, dashboard README, dashboard page and
  Data Model page all state this.
- The nine yearly files do not share one schema: `IstStrasse` /
  `STRZUSTAND` both map to `IstStrassenzustand`, `IstSonstig` to
  `IstSonstige`, `LICHT` to `ULICHTVERH`. 2017 has no `IstGkfz` column
  (goods vehicles were counted under "other" that year); it is created
  as 0 so the schema is uniform.
- The 5-digit AGS is built from zero-padded Land + Regierungsbezirk +
  Kreis. Hamburg (`02`) and Berlin (`11`) are coded below Kreis level
  in the police data (districts / boroughs) and are rolled up to
  `02000` / `11000`.
- Coordinates are validated against the German bounding box
  (longitude 5-16, latitude 47-56); the per-year valid share is
  reported, invalid rows are flagged (`coord_valid`), never dropped.
- The build asserts the record total: **2,098,019 accidents,
  2016-2024**. The population join asserts a Germany total between
  82 and 85 million.
- Weekday keeps the source coding (1 = Sunday .. 7 = Saturday);
  `DimWeekday` documents it.

## Load

- Star schema in `dashboard/powerbi/data/`: FactKreisYear,
  FactInvolvement, FactMonthlyLand, FactTimePattern, FactConditions,
  FactInvolvementMonthly; DimKreis (with Population2024), DimLand,
  DimDate, DimSeverity, DimAccidentType, DimLight, DimSurface,
  DimWeekday.
- `dashboard/data.json`: pre-aggregated cells for every
  year x severity x road-user filter combination of the web dashboard.

## Run

```
python etl_pipeline.py
```

Pre-flight checks (all sources present) -> the verified build
(`prep.py`) -> post-load verification (all 14 star-schema files exist,
FactMonthlyLand reconciles to 2,098,019 records, data.json written).
