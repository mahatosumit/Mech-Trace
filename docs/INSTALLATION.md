# Installation Guide

## Prerequisites

- Python `3.10` or newer (`3.12.10` verified).
- Standard CPU environment (no GPU required).

## Clean Virtual Environment Install

```bash
python -m venv .venv_release
```

Activate the environment:

- Windows PowerShell: `.venv_release\Scripts\Activate.ps1`
- Linux / macOS: `source .venv_release/bin/activate`

Install core dependencies plus editable package:

```bash
python -m pip install --upgrade pip
python -m pip install -e .
```

Install optional extras for figure/table regeneration (`[figures]`), DOCX/PDF manuscript building (`[docs]`), and `pytest` (`[test]`):

```bash
python -m pip install -e ".[figures,docs,test]"
```

## Verify Installation

```bash
python -c "import mech_trace_method_b as mt; print(mt.__version__, mt.TOPOLOGY_VERSION)"
```

Expected output:

```text
1.3.0 method-b-topology-v1.2
```
