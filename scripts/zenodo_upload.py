#!/usr/bin/env python3
"""Upload compounds database to Zenodo."""

import os
import sys
from pathlib import Path

import requests

# Configuration
ZENODO_API = "https://zenodo.org/api"
FILE_PATH = Path("data/reference/compounds.db.gz")

METADATA = {
    "metadata": {
        "title": "AILSA reference database: 13C NMR shifts and HOSE statistics for natural-product dereplication and shift prediction (COCONUT + NMRShiftDB)",
        "upload_type": "dataset",
        "description": """Pre-built SQLite reference database for AILSA (AI + LSD + Agents), an AI-agent system for computer-assisted structure elucidation (CASE) of organic natural products from NMR spectra. AILSA is built on the LSD structure generator by Jean-Marc Nuzillard (Université de Reims Champagne-Ardenne).

**Contents:**
- **928,443 compounds** total
- **COCONUT**: 895,099 natural products with predicted 13C shifts
- **NMRShiftDB**: 33,344 compounds with experimental 13C shifts
- **111,493 unique molecular formulas**
- **7.9 million HOSE-code statistics**

One file serves both dereplication and 13C prediction.

**Data source:** COCONUT structures: COCONUT 2.0, December 2026 release (Chandrasekhar et al., Nucleic Acids Res. 53, D634 (2025), doi:10.1093/nar/gkae1063; https://coconut.naturalproducts.net, full SQL dump https://coconut.s3.uni-jena.de/prod/downloads/2026-12/coconut-dump-12-2026.sql; licence: CC0 as stated on the COCONUT download page). COCONUT 13C shifts: predicted with shiftpred 1.2.0 (accurate tier, https://github.com/steinbeck/shiftpred), not measured. Database versions 1–5 used the COCONUT v5 structures (M. Sorokina, C. Steinbeck, Zenodo, doi:10.5281/zenodo.5336220, CC BY 4.0; Sorokina et al., J. Cheminform. 13, 2 (2021), doi:10.1186/s13321-020-00478-9); versions 1–4 used the predicted 13C shifts published by J.-M. Nuzillard (doi:10.5281/zenodo.6561449).

**Usage:**
```bash
# Install AILSA
# https://github.com/steinbeck/ailsa
ailsa database download
ailsa database info
```

**Related software:** https://github.com/steinbeck/ailsa
""",
        "creators": [
            {"name": "Steinbeck, Christoph", "affiliation": "Friedrich Schiller University Jena"}
        ],
        "keywords": [
            "NMR spectroscopy",
            "natural products",
            "chemical shifts",
            "13C NMR",
            "dereplication",
            "COCONUT",
            "NMRShiftDB",
            "structure elucidation"
        ],
        "license": "cc-by-4.0",
        "related_identifiers": [
            {
                "identifier": "https://github.com/steinbeck/ailsa",
                "relation": "isSupplementTo",
                "resource_type": "software"
            },
            {"identifier": "10.1093/nar/gkae1063", "relation": "isDerivedFrom", "resource_type": "publication-article"},
            {"identifier": "10.5281/zenodo.5336220", "relation": "isDerivedFrom", "resource_type": "dataset"},
            {"identifier": "10.1186/s13321-020-00478-9", "relation": "references", "resource_type": "publication-article"},
        ],
    }
}

# Standalone shift dataset (Phases 108.1 and 108.2). The owner uploads this record in the
# browser (no token is stored); these fields mirror the staged RECORD-TEXT.md (description
# variant A, licence wording CC0 as stated on the COCONUT download page).
# Version 1.x is published as doi:10.5281/zenodo.24872452 (concept doi:10.5281/zenodo.24872451).
# Version 2.0 (cleaned COCONUT 2.0 December 2026 structure set, shifts recomputed, removal list
# included) is published by the owner in the browser as a NEW VERSION of record 24872452;
# ZENODO_SHIFT_DOI_V2 below marks the DOI of that version until it is known.
SHIFT_DATASET_METADATA = {
    "metadata": {
        "title": "Predicted 13C NMR chemical shifts of the COCONUT natural products (COCONUT 2.0, December 2026 release; shiftpred 1.2.0, accurate tier)",
        "upload_type": "dataset",
        "version": "2.0",
        "description": """Predicted 13C NMR chemical shifts for 1,075,213 natural-product structures of the COCONUT 2.0 December 2026 release (30,912,821 carbon rows). Each shift comes with a per-carbon uncertainty (sigma) and a support status (ok, low support, unknown environment). The values are predictions, not measurements, made with shiftpred 1.2.0 (accurate tier, https://github.com/steinbeck/shiftpred, git commit 66dcb4a9f595e3274f8a33672dc404dfc4ec213f; model sha256 421b0cd8bfc7bf66f63dc845c5f91f0e52449d23dc100c27a47ee91110ec59d7), a model trained on openly licensed measured data (nmrshiftdb2 and NMRexp).

Version 2.0 (December 2026) replaces the structure set of version 1.x (COCONUT v5, 891,850 records) by the cleaned COCONUT 2.0 December 2026 release: all approved entries (stereoisomers and flat parents included) minus 21,078 removed entries. 14,143 entries were removed because the COCONUT issue tracker flags them as not natural products (issues #878, #880, #881 tiers 1 and 2a, #882, #759, #428), and 6,935 more because the structure record is damaged (counter-ion, radical, multi-component, unparseable, missing identifier, InChIKey mismatch). The full removal list is part of this dataset (coconut-removed-entries-2026-12.tsv.gz, 22,225 rows with list, reason and disposition; manifest and count table included). Constitution siblings of flagged entries are removed with them (939 entries; each has its own row marked "removed by constitution, conflicts with list criterion"). Of the 12 entries of the #882 import that the triage checked and kept, one is removed by the structure check; its row says so. Each dump entry is predicted from its own SMILES, so stereoisomers are separate records.

Files: NMReDATA SDF (one record per compound), flat table as TSV and Parquet (coconut_id, inchikey, smiles, atom_index, shift, sigma, status, support, h_count), list of skipped records, removal list with manifest and count table, MANIFEST, SHA256SUMS and MD5SUMS. atom_index is the 1-based atom number in the molfile block of the same record. The molfile blocks are 2D depictions of the SMILES with the same atom order; for 7,298 records (about 0.7 %; for example large bridged ring systems and macrocyclic double bonds) the depiction loses or changes some stereo, so two stereoisomers can share a molfile block. These records carry MOLBLOCK_STEREO_DIFFERS = 1 (counted in MANIFEST); for them, as for all records, INCHIKEY and SMILES describe the stereoisomer that was predicted.

Conventions and limitations: solvent unknown, shifts on the literature solvent-line scale as described in shiftpred; 4,970 of 1,080,183 cleaned records are skipped (4,764 with more than 120 heavy atoms, 206 without a carbon atom); the chemical correctness of the predicted differences between stereoisomers was not evaluated.

Sources: COCONUT structures: COCONUT 2.0, December 2026 release (Chandrasekhar et al., Nucleic Acids Res. 53, D634 (2025), doi:10.1093/nar/gkae1063; https://coconut.naturalproducts.net, full SQL dump https://coconut.s3.uni-jena.de/prod/downloads/2026-12/coconut-dump-12-2026.sql; licence: CC0 as stated on the COCONUT download page). COCONUT 13C shifts: predicted with shiftpred 1.2.0 (accurate tier, https://github.com/steinbeck/shiftpred), not measured. Database versions 1–5 used the COCONUT v5 structures (M. Sorokina, C. Steinbeck, Zenodo, doi:10.5281/zenodo.5336220, CC BY 4.0; Sorokina et al., J. Cheminform. 13, 2 (2021), doi:10.1186/s13321-020-00478-9); versions 1–4 used the predicted 13C shifts published by J.-M. Nuzillard (doi:10.5281/zenodo.6561449). Training data of shiftpred: nmrshiftdb2 (measured spectra, attribution required) and NMRexp (Zenodo 17296666, CC BY 4.0). Please attribute nmrshiftdb2 and NMRexp when reusing these predictions. The shifts and the cleaned structure set are used in the AILSA reference database (doi:10.6084/m9.figshare.31073554) for computer-assisted structure elucidation (https://github.com/steinbeck/ailsa).""",
        "creators": [
            {"name": "Steinbeck, Christoph", "affiliation": "Friedrich Schiller University Jena"}
        ],
        "keywords": [
            "NMR spectroscopy",
            "natural products",
            "chemical shifts",
            "13C NMR",
            "COCONUT",
            "shift prediction",
            "structure elucidation",
            "nmrshiftdb2",
            "data cleaning",
        ],
        "license": "cc-by-4.0",
        "related_identifiers": [
            {"identifier": "https://github.com/steinbeck/shiftpred", "relation": "isCompiledBy", "resource_type": "software"},
            {"identifier": "10.1093/nar/gkae1063", "relation": "isDerivedFrom", "resource_type": "publication-article"},
            {"identifier": "https://coconut.s3.uni-jena.de/prod/downloads/2026-12/coconut-dump-12-2026.sql", "relation": "isDerivedFrom", "resource_type": "dataset"},
            {"identifier": "10.5281/zenodo.5336220", "relation": "references", "resource_type": "dataset"},
            {"identifier": "10.5281/zenodo.6561449", "relation": "references", "resource_type": "dataset"},
            {"identifier": "10.6084/m9.figshare.31073554", "relation": "isSupplementTo", "resource_type": "dataset"},
            {"identifier": "https://github.com/steinbeck/ailsa", "relation": "isSupplementTo", "resource_type": "software"},
        ],
    }
}


def main():
    token = os.environ.get("ZENODO_TOKEN")

    # Also accept token as command-line argument
    if len(sys.argv) > 1:
        token = sys.argv[1]

    if not token:
        print("Usage: python zenodo_upload.py <ZENODO_TOKEN>")
        print("   or: export ZENODO_TOKEN='...' && python zenodo_upload.py")
        sys.exit(1)

    if not FILE_PATH.exists():
        print(f"Error: File not found: {FILE_PATH}")
        sys.exit(1)

    headers = {"Authorization": f"Bearer {token}"}

    print("=" * 60)
    print("Zenodo Upload: AILSA reference database")
    print("=" * 60)

    # Step 1: Create deposition
    print("\n[1/4] Creating deposition...")
    r = requests.post(
        f"{ZENODO_API}/deposit/depositions",
        json={},
        headers=headers
    )
    if r.status_code != 201:
        print(f"Error creating deposition: {r.status_code}")
        print(r.json())
        sys.exit(1)

    deposition = r.json()
    deposition_id = deposition["id"]
    bucket_url = deposition["links"]["bucket"]
    print(f"  Created deposition ID: {deposition_id}")

    # Step 2: Upload file
    print(f"\n[2/4] Uploading {FILE_PATH.name} ({FILE_PATH.stat().st_size / 1e6:.1f} MB)...")
    print("  This may take a few minutes...")

    with open(FILE_PATH, "rb") as f:
        r = requests.put(
            f"{bucket_url}/{FILE_PATH.name}",
            data=f,
            headers=headers
        )

    if r.status_code not in (200, 201):
        print(f"Error uploading file: {r.status_code}")
        print(r.json())
        sys.exit(1)
    print(f"  Uploaded successfully!")

    # Step 3: Add metadata
    print("\n[3/4] Adding metadata...")
    r = requests.put(
        f"{ZENODO_API}/deposit/depositions/{deposition_id}",
        json=METADATA,
        headers={**headers, "Content-Type": "application/json"}
    )
    if r.status_code != 200:
        print(f"Error adding metadata: {r.status_code}")
        print(r.json())
        sys.exit(1)
    print("  Metadata added!")

    # Step 4: Publish
    print("\n[4/4] Publishing...")
    r = requests.post(
        f"{ZENODO_API}/deposit/depositions/{deposition_id}/actions/publish",
        headers=headers
    )
    if r.status_code != 202:
        print(f"Error publishing: {r.status_code}")
        print(r.json())
        sys.exit(1)

    result = r.json()
    doi = result.get("doi", "N/A")
    doi_url = result.get("doi_url", f"https://doi.org/{doi}")
    record_url = result["links"]["record_html"]

    print("\n" + "=" * 60)
    print("SUCCESS!")
    print("=" * 60)
    print(f"\n  DOI: {doi}")
    print(f"  URL: {doi_url}")
    print(f"  Record: {record_url}")
    print(f"\nDownload link for AILSA:")
    print(f"  {result['files'][0]['links']['download']}")


if __name__ == "__main__":
    main()
