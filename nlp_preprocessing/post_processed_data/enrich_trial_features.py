#!/usr/bin/env python3
"""
Enrich the post-processed trial features CSV by appending selected columns from the
original (pre-processed) Citeline CSV, keyed by Trial ID.

- Join key: `trial_id` (post-processed) ↔ `Trial ID` (original)
- Output: a new CSV with all original post-processed columns plus the requested
  metadata columns grouped by:
  Sponsor & Collaboration, Drug & Mechanism, Patient & Population,
  Status & Timelines, Geographic & Operational Scope, Outcome & Reporting,
  and Metadata & Linking.

This script uses only Python's standard library (csv) to avoid dependency setup.

Usage:
  python enrich_trial_features.py \
    --post /path/to/trial_features_post_process.csv \
    --orig /path/to/citeline_original_data_als_trials.csv \
    --out  /path/to/trial_features_post_process_enriched.csv \
    [--column-names snake_case|original]

Defaults:
  --column-names snake_case

Exit codes:
  0 on success, non-zero on failure.
"""

from __future__ import annotations

import argparse
import csv
import sys
from typing import Dict, List, Tuple, Optional


# Mapping from original CSV column names → desired output column names.
# By default, we produce snake_case names consistent with the post-processed file.
SNAKE_CASE_MAPPINGS: List[Tuple[str, str]] = [
    # 1) Sponsor & Collaboration Context
    ("Sponsor/Collaborator", "sponsor_collaborator"),
    ("Sponsor/Collaborator Role", "sponsor_collaborator_role"),
    ("Sponsor/Collaborator Type", "sponsor_collaborator_type"),
    ("Sponsor/Collaborator: Parent HQ Country", "sponsor_parent_hq_country"),
    ("Sponsor/Collaborator: Parent HQ State", "sponsor_parent_hq_state"),
    ("Sponsor/Collaborator: Parent HQ City", "sponsor_parent_hq_city"),
    ("Associated CRO", "associated_cro"),

    # 2) Drug & Mechanism Details
    ("Primary Tested Drug", "primary_tested_drug"),
    ("Primary Tested Drug: Mechanism Of Action", "primary_drug_mechanism_of_action"),
    ("Primary Tested Drug: Target", "primary_drug_target"),
    ("Primary Tested Drug: Therapeutic Class", "primary_drug_therapeutic_class"),
    ("Primary Tested Drug: Drug Type", "primary_drug_type"),
    ("Other Tested Drug", "other_tested_drug"),
    ("Other Tested Drug: Mechanism Of Action", "other_drug_mechanism_of_action"),
    ("Other Tested Drug: Target", "other_drug_target"),
    ("Other Tested Drug: Therapeutic Class", "other_drug_therapeutic_class"),
    ("Other Tested Drug: Drug Type", "other_drug_type"),

    # 3) Patient & Population Details
    ("Patient Segment", "patient_segment"),
    ("Patient Population", "patient_population"),
    ("Patient Gender", "patient_gender"),
    ("Patient Age Group", "patient_age_group"),
    ("Min Patient Age", "min_patient_age"),
    ("Min Patient Age Unit", "min_patient_age_unit"),
    ("Max Patient Age", "max_patient_age"),
    ("Max Patient Age Unit", "max_patient_age_unit"),
    ("Prior/Concurrent Therapy", "prior_concurrent_therapy"),

    # 4) Trial Status & Timelines
    ("Trial Status", "trial_status"),
    ("Start Date", "start_date"),
    ("Enrollment Close Date", "enrollment_close_date"),
    ("Primary Completion Date", "primary_completion_date"),
    ("Full Completion Date", "full_completion_date"),
    ("Enrollment Duration (Mos.)", "enrollment_duration_months"),
    ("Treatment Duration (Mos.)", "treatment_duration_months"),
    ("Target Accrual", "target_accrual"),
    ("Actual Accrual (No. of patients)", "actual_accrual"),
    ("Actual Accrual (% of Target)", "actual_accrual_pct_of_target"),

    # 5) Geographic & Operational Scope
    ("Trial Region", "trial_region"),
    ("Countries", "countries"),
    ("Countries Count", "countries_count"),
    ("Reported Sites", "reported_sites"),
    ("Identified Sites", "identified_sites"),
    ("ClinicalTrials.gov Sites Count", "ctgov_sites_count"),
    ("Decentralized (DCT) Attributes", "dct_attributes"),

    # 6) Outcome & Reporting
    ("Trial Outcomes", "trial_outcomes"),
    ("Outcome Details", "outcome_details"),
    ("Primary Endpoints Reported Date", "primary_endpoints_reported_date"),
    ("Trial Notes", "trial_notes"),

    # 7) Metadata & Linking
    ("Record URL", "record_url"),
    ("Study Keywords", "study_keywords"),
    ("Last Modified Date", "last_modified_date"),
    ("Last Full Review", "last_full_review"),
]


ORIGINAL_NAME_MAPPINGS: List[Tuple[str, str]] = [
    (src, src) for src, _ in SNAKE_CASE_MAPPINGS
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Append selected original columns into the post-processed trial features CSV."
    )
    parser.add_argument(
        "--post",
        required=True,
        help="Path to post-processed CSV (e.g., trial_features_post_process.csv)",
    )
    parser.add_argument(
        "--orig",
        required=True,
        help="Path to original CSV (e.g., citeline_original_data_als_trials.csv)",
    )
    parser.add_argument(
        "--out",
        required=True,
        help="Path to write the enriched CSV",
    )
    parser.add_argument(
        "--column-names",
        choices=("snake_case", "original"),
        default="snake_case",
        help="Output column naming style for appended columns (default: snake_case)",
    )
    return parser.parse_args()


def _normalize_header(name: str) -> str:
    """Normalize a header name for robust matching.

    - Strips whitespace
    - Removes BOM if present
    - Collapses internal whitespace to single spaces
    - Lowercases
    """
    if name is None:
        return ""
    # Remove BOM
    name = name.replace("\ufeff", "")
    # Strip and normalize spaces
    name = " ".join(name.strip().split())
    return name.lower()


def _find_header(fieldnames: List[str], target_name: str) -> Optional[str]:
    """Find the actual header in fieldnames matching target_name under normalization.

    Returns the real header string if found, else None.
    """
    target_norm = _normalize_header(target_name)
    for fn in fieldnames:
        if _normalize_header(fn) == target_norm:
            return fn
    return None


def build_original_index(
    original_csv_path: str,
    requested_original_columns: List[str],
) -> Tuple[Dict[str, Dict[str, str]], List[str]]:
    """Load original CSV and index rows by Trial ID (as string).

    Returns a mapping trial_id_str → row dict filtered to requested columns.
    Also returns the list of original file columns (for validation / error messages).
    """
    index: Dict[str, Dict[str, str]] = {}
    with open(original_csv_path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        original_fieldnames = list(reader.fieldnames or [])
        # Resolve join header robustly (e.g., BOM or spacing differences)
        join_header = _find_header(original_fieldnames, "Trial ID")
        if join_header is None:
            print(
                "[ERROR] Could not find 'Trial ID' column in original CSV headers.",
                file=sys.stderr,
            )
            return {}, original_fieldnames
        missing = [c for c in requested_original_columns if c not in original_fieldnames]
        if missing:
            print(
                "[WARN] Some requested columns are missing in the original CSV:",
                ", ".join(missing),
                file=sys.stderr,
            )

        for row in reader:
            trial_id = str(row.get(join_header, "")).strip()
            if not trial_id:
                # Skip rows without a Trial ID key
                continue
            # Filter to requested columns (keep empty strings for missing)
            filtered = {col: row.get(col, "") for col in requested_original_columns}
            # Only keep first occurrence if duplicates exist
            if trial_id not in index:
                index[trial_id] = filtered
    return index, original_fieldnames


def main() -> int:
    args = parse_args()

    mappings = SNAKE_CASE_MAPPINGS if args.column_names == "snake_case" else ORIGINAL_NAME_MAPPINGS
    requested_original_columns = [src for src, _ in mappings]

    # Load and index original rows by Trial ID
    try:
        original_index, original_fieldnames = build_original_index(
            args.orig, requested_original_columns
        )
    except FileNotFoundError:
        print(f"[ERROR] Original CSV not found: {args.orig}", file=sys.stderr)
        return 2
    except Exception as exc:  # pragma: no cover - defensive
        print(f"[ERROR] Failed to read original CSV: {exc}", file=sys.stderr)
        return 2

    # Prepare output columns (post-processed + new)
    try:
        with open(args.post, newline="", encoding="utf-8") as fin:
            post_reader = csv.DictReader(fin)
            post_fieldnames = list(post_reader.fieldnames or [])
            # Resolve post join header robustly
            post_join_header = _find_header(post_fieldnames, "trial_id")
            if post_join_header is None:
                print(
                    "[ERROR] 'trial_id' not found in post-processed CSV columns.",
                    file=sys.stderr,
                )
                return 3

            # Build appended columns in order
            appended_columns = [dst for _, dst in mappings]

            # De-duplicate in case of overlap (should not happen but safe)
            output_fieldnames = post_fieldnames + [
                c for c in appended_columns if c not in post_fieldnames
            ]

            with open(args.out, "w", newline="", encoding="utf-8") as fout:
                writer = csv.DictWriter(fout, fieldnames=output_fieldnames)
                writer.writeheader()

                missing_join_count = 0
                for post_row in post_reader:
                    trial_id_str = str(post_row.get(post_join_header, "")).strip()
                    orig_payload = original_index.get(trial_id_str)
                    if orig_payload is None:
                        missing_join_count += 1
                        # Fill appended with empty values when no join
                        for src, dst in mappings:
                            post_row[dst] = ""
                    else:
                        # Map original → output columns
                        for src, dst in mappings:
                            post_row[dst] = orig_payload.get(src, "")

                    writer.writerow(post_row)

                if missing_join_count:
                    print(
                        f"[WARN] {missing_join_count} post-processed rows had no match in original CSV.",
                        file=sys.stderr,
                    )

    except FileNotFoundError:
        print(f"[ERROR] Post-processed CSV not found: {args.post}", file=sys.stderr)
        return 4
    except Exception as exc:  # pragma: no cover - defensive
        print(f"[ERROR] Failed to enrich CSV: {exc}", file=sys.stderr)
        return 5

    print(f"[OK] Enriched CSV written to: {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())


