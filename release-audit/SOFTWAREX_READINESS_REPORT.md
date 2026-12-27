# Elsevier SoftwareX Readiness Audit (Original Software Publication)

**Target Journal:** Elsevier *SoftwareX* (`ISSN: 2352-7110`, Gold Open Access)  
**Target Scope:** Synthetic-only methods and verification software (`mech-trace-method-b` v`1.3.0`), without real A1 or human ground-truth claims.  
**APC Reference (Verified on Elsevier Official Price List):** List price `USD 1,920` / `EUR 1,750` / `GBP 1,540` / `JPY 250,040` (excl. taxes; institutional Read & Publish or Research4Life waivers may apply).

## OSP Template Section & Prerequisite Audit

| SoftwareX OSP Requirement | Audit Result | Detailed Status in `RELEASE_CANDIDATE/` |
|---|---|---|
| **1. Title, Author & Governance Metadata** | **INCOMPLETE (OWNER INPUT REQUIRED)** | Author set to `Sumit Kumar Mahato`. **Missing:** institutional affiliation, ORCID, email (`C9`), Funding, COI, Ethics confirmation, and **CRediT author contribution statement**. |
| **2. Highlights** *(3–5 bullets, <= 85 chars incl. spaces)* | **MISSING** | Draft research markdown (`manuscript/FINAL_MANUSCRIPT.md`) has Abstract & Keywords, **not** Elsevier *SoftwareX* Highlights file/section. |
| **3. Graphical Abstract** | **MISSING** | `fig1_system_architecture.png` can be adapted/submitted as a standalone Graphical Abstract upon formatting, but is not yet packaged separately per Elsevier submission rules. |
| **4. Required Code Metadata Table (`C1–C9`)** | **PARTIAL (`5/9` filled)** | [SOFTWAREX_METADATA_TABLE.md](RELEASE_CANDIDATE/manuscript/SOFTWAREX_METADATA_TABLE.md) populates `C1=1.3.0`, `C4=MIT`, `C5=Git`, `C6`, `C7`; **`C2` (GitHub URL), `C3` (Zenodo DOI), `C8` (docs URL), `C9` (support email) remain `[AUTHOR TO COMPLETE]`**. |
| **5. Motivation & Significance** | **PASS (Substantively Present; Needs Template Mapping)** | Covered in Sections 1–3 (`Introduction`, `Related work`, `Research gap`). Needs reorganization into official Elsevier *SoftwareX* Word/LaTeX section headings (`1. Motivation and significance`). |
| **6. Software Description** *(Architecture, Functionalities, Code Snippets / Illustrative Examples)* | **PASS (Substantively Present; Needs Template Mapping)** | Covered in Sections 4–7 and verified runnable via `examples/quick_start_dev_example.py` and `cli.py`. |
| **7. Impact & Empirical Benchmark Honesty** | **PASS** | Explicitly reports synthetic-only scope (`32` Dev, `12` Holdout), distinguishes `314`/`78` terminal pairs from diagram counts, reports residual misses (`DEV-05 J2`, `DEV-06 J3`, `HOLD-03 J2`, `V13-HOLD-10`), and explicitly notes `0/115` real A1 and `0/10` human ground-truth status. |
| **8. Figures (`1–4`), Tables (`1–3`) & BibTeX (`10` refs)** | **PASS** | Sequential `Figure 1–4` and `Table 1–3` cross-referenced cleanly; `REFERENCES.bib` verified (`aldowaish2026sina` corrected). |
| **9. Code License, Docs License & Repository Hygiene** | **PASS LOCALLY** | `MIT` (`LICENSE`) + `CC BY 4.0` (`LICENSE-DOCS`), `CITATION.cff`, `codemeta.json`, clean `src/` layout, zero secrets/real-A1/personal paths. Public GitHub push & Zenodo DOI still await owner execution. |
| **10. Official SoftwareX Template Formatting (LaTeX/DOCX)** | **ACTION REQUIRED** | `manuscript/FINAL_MANUSCRIPT.docx` is general manuscript style, not yet laid out inside Elsevier's official *SoftwareX* OSP Word/LaTeX template. |

## Summary Verdict for SoftwareX
**Scientifically & technically aligned for Path A (synthetic-only methods/software paper)**, cleanly packaged and reproducible, **blocked from submission strictly by unprovided owner metadata (`ORCID`, email, affiliation, CRediT, Funding, COI), Elsevier OSP template formatting (Highlights + Graphical Abstract + embedded `C1–C9` table), public GitHub URL, and Zenodo archival DOI**.
