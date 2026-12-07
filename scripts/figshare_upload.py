#!/usr/bin/env python3
"""Upload compounds database to Figshare with chunked/resumable uploads."""

import hashlib
import json
import os
import sys
from pathlib import Path

import requests

# Configuration
FIGSHARE_API = "https://api.figshare.com/v2"
FILE_PATH = Path("data/reference/compounds.db.gz")
CHUNK_SIZE = 10 * 1024 * 1024  # 10 MB chunks for reliability

METADATA = {
    "title": "AILSA reference database: 13C NMR shifts and HOSE statistics for natural-product dereplication and shift prediction (COCONUT + NMRShiftDB)",
    "description": """Pre-built SQLite reference database for AILSA (AI + LSD + Agents), an AI-agent system for computer-assisted structure elucidation (CASE) of organic natural products from NMR spectra. AILSA is built on the LSD structure generator by Jean-Marc Nuzillard (Université de Reims Champagne-Ardenne).

Contents: 1,113,527 compounds (COCONUT: 1,080,183 natural products, 1,075,213 of them with predicted 13C shifts; NMRShiftDB: 33,344 compounds with experimental 13C shifts), 100,153 unique molecular formulas, 8.0 million HOSE-code statistics. One file serves both dereplication and 13C prediction.

Data source: the 13C shifts of the COCONUT natural products are predicted, not measured; the 33,344 NMRShiftDB compounds carry experimental 13C shifts. COCONUT structures: COCONUT 2.0, December 2026 release (Chandrasekhar et al., Nucleic Acids Res. 53, D634 (2025), doi:10.1093/nar/gkae1063; https://coconut.naturalproducts.net, full SQL dump https://coconut.s3.uni-jena.de/prod/downloads/2026-12/coconut-dump-12-2026.sql; licence: CC0 as stated on the COCONUT download page). COCONUT 13C shifts: predicted with shiftpred 1.2.0 (accurate tier, https://github.com/steinbeck/shiftpred), not measured. Database versions 1–5 used the COCONUT v5 structures (M. Sorokina, C. Steinbeck, Zenodo, doi:10.5281/zenodo.5336220, CC BY 4.0; Sorokina et al., J. Cheminform. 13, 2 (2021), doi:10.1186/s13321-020-00478-9); versions 1–4 used the predicted 13C shifts published by J.-M. Nuzillard (doi:10.5281/zenodo.6561449).

Usage: install AILSA (https://github.com/steinbeck/ailsa), run "ailsa database download" - it fetches this file and installs it as data/reference/ailsa-derep.db - and check it with "ailsa database info". Source code and documentation: https://github.com/steinbeck/ailsa.

Version 6 (December 2026): the COCONUT structures now come from the COCONUT 2.0 December 2026 release (full SQL dump; all approved entries including stereoisomers and flat parents), cleaned before prediction. 14,143 entries flagged in the COCONUT issue tracker as not natural products were removed (entries per list: issue #881 tier 1, high-confidence synthetic, 4,926; #881 tier 2a, probably synthetic, 7,561; #882 Lichen Database import without natural-origin evidence, 1,538; #759 synthetic drugs, 806; #878 pesticides, biocides and industrial chemicals, 292; #428 synthetic drugs named in the discussion, 5; #880 synthetic flavour modifier, 2; entries on several lists are counted in each; the counts include 939 constitution siblings of listed entries, which are removed with them and have their own rows in the list; of the 12 entries of the #882 import that the triage checked and kept, one is removed by the structure check), and 6,935 more entries whose structure record is damaged (counter-ion, radical, multi-component, unparseable, missing identifier, InChIKey that does not match the structure; of all 7,058 damaged entries, 123 of which are also on a list, counted per reason with entries that have two reasons counted under each: 3,952, 2,758, 545, 5, 2 and 30 respectively), 21,078 entries in total. The full list is in the database table coconut_removed (22,188 rows) and, with the rows of kept and revoked entries, in the shift dataset doi:ZENODO_SHIFT_DOI_V2. The 13C shifts were recomputed with shiftpred 1.2.0 (accurate tier; https://github.com/steinbeck/shiftpred): 1,075,213 COCONUT compounds have 30,912,821 predicted carbon shifts (each with its uncertainty sigma and a support status: ok, low support, unknown environment); 4,970 compounds have no predicted shifts (4,764 with more than 120 heavy atoms, 206 without a carbon atom). The per-HOSE-code statistics (7,971,325 entries) were rebuilt from the new values, using all shifts including low-support ones (a variant restricted to well-supported shifts was measured again and was worse at hybridisation prediction on measured NMRShiftDB carbons); the bond-pair statistics (38,145 rows) were rebuilt from the new compound set. The 33,344 NMRShiftDB compounds keep their measured shifts. The table coupling_path_stats (3,775,564 rows, from a discontinued experiment) is unchanged and unused. The database now holds 1,113,527 compounds (COCONUT 1,080,183; NMRShiftDB 33,344) and 100,153 unique molecular formulas. The predicted shifts and the removal list are also available as a standalone dataset: doi:ZENODO_SHIFT_DOI_V2.

Version 5 (December 2026): the 13C shifts of the COCONUT compounds are now predicted with shiftpred 1.2.0 (accurate tier; https://github.com/steinbeck/shiftpred), a model trained on open measured data. Each shift carries its uncertainty (sigma) and a support status (ok, low support, unknown environment). 3,249 COCONUT compounds with more than 120 heavy atoms have no predicted shifts; 891,850 COCONUT compounds have 23,721,142 predicted carbon shifts. The per-HOSE-code statistics (7,894,984 entries) were rebuilt from the new values, using all shifts including low-support ones (a variant restricted to well-supported shifts was measured and was worse at hybridisation prediction on measured NMRShiftDB carbons). The 33,344 NMRShiftDB compounds keep their measured shifts; the bond-pair statistics are unchanged. The predicted shifts are also available as a standalone dataset: doi:10.5281/zenodo.24872452.

Version 4 (December 2026, described here because the version 4 text did not mention it): schema version 7 adds per-HOSE-code hybridisation, neighbour-element and ring counts; the bond-pair statistics table is populated (37,506 rows); the table coupling_path_stats (3,775,564 rows, from a discontinued experiment) is present but unused.
""",
    "references": [
        "https://doi.org/10.1093/nar/gkae1063",
        "https://doi.org/10.5281/zenodo.5336220",
        "https://doi.org/10.1186/s13321-020-00478-9",
        "https://github.com/steinbeck/shiftpred",
        "https://doi.org/10.5281/zenodo.24872452",  # shift dataset version 1 (history)
        "https://doi.org/ZENODO_SHIFT_DOI_V2",  # replace with the published version-2.0 DOI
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
    "categories": [54],  # Chemistry
    "license": 1,  # CC-BY
    "defined_type": "dataset",
}


def md5_checksum(filepath: Path) -> str:
    """Calculate MD5 checksum of file."""
    hash_md5 = hashlib.md5()
    with open(filepath, "rb") as f:
        for chunk in iter(lambda: f.read(CHUNK_SIZE), b""):
            hash_md5.update(chunk)
    return hash_md5.hexdigest()


def api_request(method, url, token, **kwargs):
    """Make API request with proper headers."""
    headers = {"Authorization": f"token {token}"}
    if "json" in kwargs:
        headers["Content-Type"] = "application/json"

    response = requests.request(method, url, headers=headers, **kwargs)
    return response


def unfilled_placeholders(metadata: dict) -> list[str]:
    """Placeholders that must be replaced before an upload (the Zenodo 2.0 DOI)."""
    text = json.dumps(metadata)
    return [p for p in ("ZENODO_SHIFT_DOI_V2",) if p in text]


def main():
    placeholders = unfilled_placeholders(METADATA)
    if placeholders:
        print(f"Error: METADATA still holds the placeholder(s) {placeholders}; "
              "fill in the published DOI before uploading.")
        sys.exit(1)

    token = os.environ.get("FIGSHARE_TOKEN")

    if len(sys.argv) > 1:
        token = sys.argv[1]

    if not token:
        print("Usage: python figshare_upload.py <FIGSHARE_TOKEN>")
        print("   or: export FIGSHARE_TOKEN='...' && python figshare_upload.py")
        print("\nGet token at: https://figshare.com/account/applications")
        sys.exit(1)

    if not FILE_PATH.exists():
        print(f"Error: File not found: {FILE_PATH}")
        sys.exit(1)

    file_size = FILE_PATH.stat().st_size

    print("=" * 60)
    print("Figshare Upload: AILSA reference database")
    print("=" * 60)
    print(f"File: {FILE_PATH.name} ({file_size / 1e6:.1f} MB)")
    print(f"Chunk size: {CHUNK_SIZE / 1e6:.0f} MB")

    # Step 1: Calculate MD5
    print("\n[1/5] Calculating MD5 checksum...")
    md5 = md5_checksum(FILE_PATH)
    print(f"  MD5: {md5}")

    # Step 2: Create article
    print("\n[2/5] Creating article...")
    r = api_request("POST", f"{FIGSHARE_API}/account/articles", token, json=METADATA)
    if r.status_code != 201:
        print(f"Error creating article: {r.status_code}")
        print(r.text)
        sys.exit(1)

    article_url = r.json()["location"]
    article_id = article_url.split("/")[-1]
    print(f"  Article ID: {article_id}")

    # Step 3: Initiate file upload
    print("\n[3/5] Initiating file upload...")
    file_info = {
        "name": FILE_PATH.name,
        "size": file_size,
        "md5": md5,
    }
    r = api_request("POST", f"{article_url}/files", token, json=file_info)
    if r.status_code != 201:
        print(f"Error initiating upload: {r.status_code}")
        print(r.text)
        sys.exit(1)

    file_url = r.json()["location"]
    print(f"  File registered")

    # Get upload URL and parts info
    r = api_request("GET", file_url, token)
    file_data = r.json()
    upload_url = file_data["upload_url"]

    # Get parts info
    r = requests.get(upload_url)
    parts = r.json()["parts"]
    print(f"  Parts to upload: {len(parts)}")

    # Step 4: Upload parts
    print("\n[4/5] Uploading parts...")
    with open(FILE_PATH, "rb") as f:
        for i, part in enumerate(parts):
            part_no = part["partNo"]
            start = part["startOffset"]
            end = part["endOffset"]
            size = end - start + 1

            # Check if already uploaded
            if part["status"] == "COMPLETE":
                print(f"  Part {part_no}/{len(parts)}: Already uploaded, skipping")
                continue

            print(f"  Part {part_no}/{len(parts)}: {size/1e6:.1f} MB ", end="", flush=True)

            f.seek(start)
            data = f.read(size)

            # Upload part
            r = requests.put(
                f"{upload_url}/{part_no}",
                data=data,
            )

            if r.status_code == 200:
                print("✓")
            else:
                print(f"✗ (status {r.status_code})")
                print(f"  Error: {r.text}")
                print(f"\n  Re-run the script to resume from this part.")
                sys.exit(1)

    # Step 5: Complete upload
    print("\n[5/5] Completing upload...")
    r = api_request("POST", file_url, token)
    if r.status_code != 202:
        print(f"Warning: Complete returned {r.status_code}")

    # Get article info
    r = api_request("GET", article_url, token)
    article = r.json()

    print("\n" + "=" * 60)
    print("SUCCESS!")
    print("=" * 60)
    print(f"\n  Article ID: {article_id}")
    print(f"  Private URL: https://figshare.com/account/articles/{article_id}")
    print(f"\n  To publish, visit the URL above and click 'Publish'")
    print(f"  This will generate a DOI.")


if __name__ == "__main__":
    main()
