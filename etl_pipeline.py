#!/usr/bin/env python
"""ETL pipeline - Germany's Accident Black Spots (Destatis Unfallatlas 2016-2024).

Formalises the extract -> transform -> load flow behind this project and
its dashboard. The transform engine is the project's verified build script
``prep.py`` (the script that produced every committed output); this module
is the documented, runnable entry point around it: pre-flight checks on
every source, the build itself, and post-load verification of every
output. See ``PIPELINE.md`` for the full description.

Pipeline
--------
extract   the nine yearly Unfallatlas archives in ``data/``
          (``Unfallorte*_EPSG25832_CSV.zip``, Destatis / Unfallatlas.de),
          the Destatis Gemeindeverzeichnis population workbook and the
          GADM Germany level-2 geometry (Kreis names), staged in /tmp.
transform harmonise the yearly column variants (renames for
          IstStrassenzustand / IstSonstige / ULICHTVERH; 2017 has no
          IstGkfz column - goods vehicles were counted under "other"
          that year, so it is created as 0), zero-pad the AGS parts and
          build the 5-digit AGS (Hamburg and Berlin are coded below
          Kreis level in the police data and are rolled up to 02000 /
          11000), validate coordinates against the German bounding box
          (lon 5-16, lat 47-56), join Kreis population (31.12.2024) and
          Kreis names.
load      the Power BI star schema in ``dashboard/powerbi/data/``
          (6 fact tables, 8 dimensions) and the web dashboard's
          pre-aggregated ``dashboard/data.json``.

Verified totals: 2,098,019 accident records,
2016-2024, all 16 Laender. The build asserts this total itself.
"""
import glob
import runpy
import sys
from pathlib import Path

import pandas as pd

BASE = Path('/home/hatch/workspace/germany-accident-blackspots')
RAW = BASE / 'data'
OUT_DATA = BASE / 'dashboard' / 'powerbi' / 'data'
OUT_JSON = BASE / 'dashboard' / 'data.json'
EXPECTED_TOTAL = 2_098_019

FACTS = ['FactKreisYear', 'FactInvolvement', 'FactMonthlyLand',
         'FactTimePattern', 'FactConditions', 'FactInvolvementMonthly']
DIMS = ['DimKreis', 'DimLand', 'DimDate', 'DimSeverity', 'DimAccidentType',
        'DimLight', 'DimSurface', 'DimWeekday']


def preflight() -> None:
    """Fail early, with a named cause, if any source is missing."""
    zips = sorted(glob.glob(str(RAW / 'Unfallorte*_EPSG25832_CSV.zip')))
    if len(zips) != 9:
        sys.exit(f'extract: expected 9 yearly Unfallatlas archives in {RAW}, found {len(zips)}')
    for tmp_file, what in [('/tmp/gv.xlsx', 'Destatis Gemeindeverzeichnis workbook'),
                           ('/tmp/gadm_deu2.geojson', 'GADM Germany level-2 geometry')]:
        if not Path(tmp_file).exists():
            sys.exit(f'extract: {what} missing ({tmp_file}) - see PIPELINE.md, Sources')
    if not (BASE / 'prep.py').exists():
        sys.exit('transform: prep.py (the verified build script) is missing')
    print(f'preflight OK: 9 yearly archives, population + geometry staged')


def build() -> None:
    """Run the verified transform + load (prep.py) end to end."""
    runpy.run_path(str(BASE / 'prep.py'), run_name='__main__')


def verify() -> None:
    """Post-load checks: every output exists and the totals reconcile."""
    missing = [n for n in FACTS + DIMS if not (OUT_DATA / f'{n}.csv').exists()]
    if missing:
        sys.exit(f'verify: missing star-schema files: {missing}')
    if not OUT_JSON.exists():
        sys.exit('verify: dashboard/data.json missing')
    monthly = pd.read_csv(OUT_DATA / 'FactMonthlyLand.csv')
    total = int(monthly['AccidentCount'].sum())
    assert total == EXPECTED_TOTAL, (total, EXPECTED_TOTAL)
    print(f'verify OK: {len(FACTS)} fact tables + {len(DIMS)} dimensions, '
          f'FactMonthlyLand reconciles to {total:,} records; data.json present')


if __name__ == '__main__':
    preflight()
    build()
    verify()
    print('ETL pipeline complete.')
