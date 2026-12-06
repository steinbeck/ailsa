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

# Standalone shift dataset (Phase 108.1). The owner uploads this record in the browser (no token
# is stored); these fields mirror the staged RECORD-TEXT.md so the record is reproducible.
# Published 2026-12-05 as doi:10.5281/zenodo.24872452. Corrected 2026-12-06: the structures are
# credited to COCONUT v5 (the 1.0 text named the shift file's publisher as their source); the
# owner applies the corrected description and related identifiers as a metadata edit and
# publishes a version 1.1 with the corrected README (data files unchanged).
SHIFT_DATASET_METADATA = {
    "metadata": {
        "title": "Predicted 13C NMR chemical shifts of the COCONUT natural products (shiftpred 1.2.0, accurate tier)",
        "upload_type": "dataset",
        "version": "1.0",
        "description": """Predicted 13C NMR chemical shifts for 891,850 natural-product structures of the COCONUT collection (23,721,142 carbon rows). Each shift comes with a per-carbon uncertainty (sigma) and a support status (ok, low support, unknown environment). The values are predictions, not measurements, made with shiftpred 1.2.0 (accurate tier, https://github.com/steinbeck/shiftpred, git commit 66dcb4a9f595e3274f8a33672dc404dfc4ec213f; model sha256 421b0cd8bfc7bf66f63dc845c5f91f0e52449d23dc100c27a47ee91110ec59d7), a model trained on openly licensed measured data (nmrshiftdb2 and NMRexp). The dataset is a licence-clean successor of the commercially predicted shift values distributed with doi:10.5281/zenodo.6561449.

Files: NMReDATA SDF (one record per compound), flat table as TSV and Parquet (coconut_id, inchikey, smiles, atom_index, shift, sigma, status, support, h_count), list of skipped records, MANIFEST, SHA256SUMS and MD5SUMS. atom_index is the 1-based atom number in the molfile block of the same record.

Conventions and limitations: solvent unknown, shifts on the literature solvent-line scale as described in shiftpred; isomers that differ only at tetrahedral stereocentres almost always receive different values (identical in 0.3 % of such families), E/Z isomers received identical values in all 37 such families found, and the chemical correctness of these differences was not evaluated; 3,270 of 895,120 input records are skipped (3,249 with more than 120 heavy atoms, 19 without a carbon atom, 2 unparsable).

Sources: COCONUT structures: COCONUT 2.0, December 2026 release (Chandrasekhar et al., Nucleic Acids Res. 53, D634 (2025), doi:10.1093/nar/gkae1063; https://coconut.naturalproducts.net, full SQL dump https://coconut.s3.uni-jena.de/prod/downloads/2026-12/coconut-dump-12-2026.sql; licence: CC0 as stated on the COCONUT download page). COCONUT 13C shifts: predicted with shiftpred 1.2.0 (accurate tier, https://github.com/steinbeck/shiftpred), not measured. Database versions 1–5 used the COCONUT v5 structures (M. Sorokina, C. Steinbeck, Zenodo, doi:10.5281/zenodo.5336220, CC BY 4.0; Sorokina et al., J. Cheminform. 13, 2 (2021), doi:10.1186/s13321-020-00478-9); versions 1–4 used the predicted 13C shifts published by J.-M. Nuzillard (doi:10.5281/zenodo.6561449). Version 1.0 of this dataset covers the COCONUT v5 structure set; its structures were read from the file predicted_coconut.sdf distributed with doi:10.5281/zenodo.6561449; the shift values of that file were not used. Training data of shiftpred: nmrshiftdb2 (measured spectra, attribution required) and NMRexp (Zenodo 17296666, CC BY 4.0). Please attribute nmrshiftdb2 and NMRexp when reusing these predictions. The shifts are used in the AILSA reference database (doi:10.6084/m9.figshare.31073554) for computer-assisted structure elucidation (https://github.com/steinbeck/ailsa).""",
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
        ],
        "license": "cc-by-4.0",
        "related_identifiers": [
            {"identifier": "https://github.com/steinbeck/shiftpred", "relation": "isCompiledBy", "resource_type": "software"},
            {"identifier": "10.1093/nar/gkae1063", "relation": "isDerivedFrom", "resource_type": "publication-article"},
            {"identifier": "10.5281/zenodo.5336220", "relation": "isDerivedFrom", "resource_type": "dataset"},
            {"identifier": "10.1186/s13321-020-00478-9", "relation": "references", "resource_type": "publication-article"},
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
