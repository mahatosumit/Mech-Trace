# Release and Submission Blockers (`release_candidate_v1.3.0`)

**Overall Decision Status:** **`BLOCKED_BY_PUBLICATION_METADATA`**

## 1. Blockers Resolved in Release Candidate v1.3.0

- **Software & Documentation Licensing (Resolved):** Applied **MIT** (`LICENSE`), **CC BY 4.0** (`LICENSE-DOCS`), `NOTICE`, `COPYRIGHT`, and `Sumit Kumar Mahato` (`2026`) attribution cleanly.
- **Packaging, Minimal Dependencies & Reproducibility (Resolved):** Built `.whl` and `.tar.gz`, verified optional dependencies remain truly optional in minimal Python 3.12 install, and passed `13/13` tests + exact benchmark/figure reproduction (`BENCHMARK_EXACT_MATCH=True`, `314/314`, `78/78`, `8/8`, `4/4`).
- **Privacy & Security Boundaries (Resolved):** Zero real A1 images (`0/115`), zero owner review answers (`0/10`), zero credentials, and zero personal paths exist inside `RELEASE_CANDIDATE/`.

## 2. Active Blockers Requiring Owner Action (`BLOCKED_BY_PUBLICATION_METADATA`)

No code or technical check fails. Public distribution and Elsevier *SoftwareX* submission remain blocked exclusively on owner-provided publication metadata and external hosting actions:

| Blocker | Impact | Required Owner Resolution |
|---|---|---|
| **Missing Personal / Institutional Metadata (`ORCID`, Email `C9`, Affiliation)** | Blocks `CITATION.cff`, `codemeta.json`, `SOFTWAREX_METADATA_TABLE.md`, and *SoftwareX* submission | Replace `[AUTHOR TO COMPLETE]` placeholders with verified owner details |
| **Missing Governance Statements (`CRediT`, Funding, COI, Ethics, Acknowledgements)** | Mandatory in Elsevier Editorial Manager for all *SoftwareX* manuscripts | Complete declarations inside `FINAL_MANUSCRIPT.md` / submission form |
| **Missing Public Repository URL (`C2`, `C8`) & Zenodo DOI (`C3`)** | Required for *SoftwareX* Original Software Publication screening | Owner pushes `RELEASE_CANDIDATE/` to GitHub, mints `v1.3.0` Zenodo DOI, and updates `C2`/`C3`/`C8` |
| **Missing Elsevier *SoftwareX* Template Formatting, Highlights & Graphical Abstract** | Manuscript is currently clean general MD/DOCX/PDF, not official *SoftwareX* OSP layout | Format into Elsevier OSP template, write 3–5 Highlights (`<= 85` chars each), attach Graphical Abstract |
| **Institutional IP Clearance Verification (Caution)** | Applies only if developed under employer/university IP agreements | Owner confirms sole personal ownership (`2026 Sumit Kumar Mahato`) |
