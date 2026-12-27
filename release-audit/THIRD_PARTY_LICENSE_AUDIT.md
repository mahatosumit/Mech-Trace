# Third-Party License & Provenance Audit (`release_candidate_v1.3.0`)

**Audit Date:** `2026-12-27`  
**Audited Source:** `RELEASE_CANDIDATE/` AST imports, package metadata (`importlib.metadata`), synthetic generator source (`generate_v1_3_dataset.py`), and `REFERENCES.bib`.

## 1. Python Runtime & Optional Dependencies (Installed via PyPI; Not Redistributed)

| Dependency | Audited Versions | Verified Upstream License | Dependency Scope | Compatibility with MIT / CC BY 4.0 |
|---|---|---|---|---|
| `numpy` | `2.5.4` / `2.5.5` | `BSD-3-Clause AND 0BSD AND MIT AND Zlib AND CC0-1.0` | Core runtime (`pyproject.toml`) | Compatible |
| `opencv-python` | `5.0.0.93` / `5.1.0.95` | `Apache 2.0` *(Note: wraps OpenCV + FFmpeg binaries in PyPI wheels where applicable)* | Core runtime (`pyproject.toml`) | Compatible *(user-installed external dep)* |
| `pillow` | `13.0.0` | `MIT-CMU` | Core runtime (`pyproject.toml`) | Compatible |
| `matplotlib` | `3.11.2` | `Matplotlib License (PSF-based permissive)` | Optional `[figures]` | Compatible |
| `python-docx` | `1.2.0` | `MIT` | Optional `[docs]` | Compatible |
| `reportlab` | `5.0.1` | `BSD-3-Clause` | Optional `[docs]` | Compatible |
| `pytest` | `9.2.0` | `MIT` | Optional `[test]` | Compatible |
| `setuptools`, `wheel`, `build` | Build backend | `MIT` | Build-time only (`[build-system]`) | Compatible |

## 2. Optional External AI Runtime (Not Installed or Bundled)

- `@opencode/cli` (`v2.6.7`, optional external Node CLI invoked only if an operator runs `optional_vlm_eval.py` with `OPENROUTER_API_KEY`). Upstream OpenCode and third-party model API terms govern any optional external VLM run; zero VLM code is required for core package installation or offline testing.

## 3. Bundled Synthetic Assets, Fonts & External Terminology Provenance

- **Synthetic Diagrams (`data/synthetic/`):** All 88 PNGs (`32` Dev, `12` Holdout) are original raster drawings generated deterministically by `generate_v1_3_dataset.py` using abstract component names (`U1`, `IC1`, `LD1`, `MTR1`, `PWR1`, `DEV2`).
- **System Fonts During Generation:** On Windows, `generate_v1_3_dataset.py` reads system paths `C:/Windows/Fonts/{arial,segoeui,consola}.ttf` (falling back to Pillow's built-in bitmap font elsewhere). **Zero `.ttf` system font binaries are bundled or redistributed in `RELEASE_CANDIDATE/`.** *(Caveat: if `generate_v1_3_dataset.py` is re-run on Linux without compatible fonts, bitmap text metrics will differ slightly from the frozen Windows-rendered PNGs; keep the frozen PNGs in `data/synthetic/` for bit-exact benchmark reproduction.)*
- **Technical Terminology Citations:** Historical `v1.0`/`v1.1` references in prose cite the public Texas Instruments `DRV8833` datasheet (`ti2015drv8833`, SLVSAR1E) purely as academic literature background; no proprietary TI artwork or netlists are distributed.
- **Flagged Provenance / Institutional Check:** Declared sole copyright holder `Sumit Kumar Mahato` applies directly per owner instruction. The repository contains **no employer, university, or funder IP waiver document**—if any work was developed under university enrollment, employment, or grant sponsorship, confirm external institutional clearance before pushing publicly.
