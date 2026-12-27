# Environment Specification

## Verified Test Environments

| Component | Tested Version | Purpose | Required for Core Tests? |
|---|---|---|---|
| Python | `3.12.10` (`requires-python >= 3.10`) | Runtime interpreter | Yes |
| `numpy` | `2.5.4` / `2.5.5` | Array math, distance transforms | Yes |
| `opencv-python` | `5.0.0.93` / `5.1.0.95` | Morphological masking, contours, gradients | Yes |
| `pillow` | `13.0.0` | Synthetic CAD PNG generation and rendering | Yes |
| `matplotlib` | `3.11.2` | Publication chart regeneration | Optional (`[figures]`) |
| `python-docx` | `1.2.0` | DOCX manuscript generation | Optional (`[docs]`) |
| `reportlab` | `5.0.1` | PDF manuscript generation | Optional (`[docs]`) |
| `pytest` | `9.2.0` | Test runner (`unittest` works with stdlib only) | Optional (`[test]`) |
| `@opencode/cli` + OpenRouter key | `2.6.7` (`node` CLI) | Optional live VLM re-evaluation | No (Optional external API) |

## Hardware & Compute Requirements

- **GPU:** Not required. All deterministic CV, BFS graph checks, figure generation, and unit tests execute on standard CPU.
- **OS Notes:** Core CV/BFS runs cross-platform on Windows, Linux, and macOS. `generate_v1_3_dataset.py` prefers Windows TrueType fonts (`arial.ttf`, `segoeui.ttf`, `consola.ttf`) when present and falls back to `PIL.ImageFont.load_default()` elsewhere (exact synthetic benchmark PNG bytes under `data/synthetic/` were rendered on Windows 11).

## Clean Virtual Environment Setup

```bash
python -m venv .venv_release
# Windows PowerShell: .venv_release\Scripts\Activate.ps1
# Linux/macOS: source .venv_release/bin/activate
python -m pip install -e ".[figures,test]"
```
