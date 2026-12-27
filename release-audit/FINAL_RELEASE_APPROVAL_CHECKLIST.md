# Final Owner Release & SoftwareX Approval Checklist

All automated packaging, dual licensing (`MIT` + `CC BY 4.0`), and offline validation checks are staged inside `release_staging/release_candidate_v1.3.0/RELEASE_CANDIDATE/`.

## Step 1: Owner Verification & Metadata Completion (Required Before Publishing)
- [ ] Review `RELEASE_CANDIDATE/` contents and `OWNERSHIP_AND_COPYRIGHT.md` (confirm sole copyright ownership `2026 Sumit Kumar Mahato` and any employer/institution IP clearance).
- [ ] Fill all `[AUTHOR TO COMPLETE]` placeholders in `CITATION.cff`, `codemeta.json`, `manuscript/FINAL_MANUSCRIPT.md`, and `manuscript/SOFTWAREX_METADATA_TABLE.md` (ORCID, email `C9`, affiliation, CRediT, Funding, COI, Ethics, Acknowledgements).

## Step 2: Authorized GitHub Repository Creation (Owner Execution Only)
- [ ] Initialize a clean Git repository inside a copy of `RELEASE_CANDIDATE/` (`git init -b main`), verify `git status` shows zero secrets, `.venv`, `__pycache__`, or real A1 files.
- [ ] Commit and push to the owner-created GitHub repository; confirm CI/GitHub Actions tests pass cleanly.
- [ ] Tag release `v1.3.0` on GitHub and attach the verified `.whl` and `.tar.gz` artifacts if desired.

## Step 3: Zenodo Archival Deposit (Owner Execution Only)
- [ ] Connect the GitHub release or upload the frozen `v1.3.0` archive to Zenodo to mint a permanent DOI (`C3`).
- [ ] Update `CITATION.cff`, `codemeta.json`, `SOFTWAREX_METADATA_TABLE.md` (`C2`, `C3`, `C8`, `C9`), and manuscript Declarations with the live GitHub URL and Zenodo DOI (and release `v1.3.1` metadata bump if updating files inside the repo after tagging).

## Step 4: Elsevier *SoftwareX* Manuscript Formatting & Submission
- [ ] Transfer `manuscript/FINAL_MANUSCRIPT.md` into the official Elsevier *SoftwareX* Original Software Publication template (sections: *1. Motivation and significance*, *2. Software description*, *3. Illustrative examples*, *4. Impact*, *5. Conclusions*, *Required Metadata Table*).
- [ ] Add *Highlights* (`3–5` bullets, max `85` characters incl. spaces per bullet), *Graphical Abstract*, and *CRediT* statement.
- [ ] Confirm APC payment/waiver coverage (`USD 1,920` / `EUR 1,750` list price excl. taxes) and submit manually via Elsevier Editorial Manager.
