# Render and review files

- `CPS_Proposed_Strategy1_G17_Compressor_Inlet_Protection_rev01.pdf`: rendered Revision 01 report.
- `CPS_Proposed_Strategy1_G17_Compressor_Inlet_Protection_rev01_Review_Package.zip`: Revision 01 PDF and external attachments together.
- `CPS_Proposed_Strategy_1.qmd`: editable Quarto source.
- `attachments/`: six numerical CSVs, weather coverage JSON, checksum manifest and reader notes.
- `assets/` and `_includes/`: figures and generated tables used by the source.
- `calculation_summary.json`: numerical checks and report calculation results.

From the project root in PowerShell:

```powershell
.\Strategy1_Presentation\render.ps1
```

The helper uses the project's `.venv` Python and Quarto on PATH. Override these
with `-Python` and `-Quarto` if needed. REFPROP must be available through the
existing installation configuration (`RPPREFIX` or the mixer's configured
path). Report preparation requires the project's Python dependencies,
including ctREFPROP and matplotlib.

The render uses Quarto's bundled Typst engine to produce PDF; TeX is not
required. The source's `output-file` setting selects the revision-specific
PDF filename. To render only the existing prepared source without recalculation:

```powershell
quarto render Strategy1_Presentation/CPS_Proposed_Strategy_1.qmd --to typst
```

`prepare_report.py` copies the existing strategy and weather CSVs and plots unchanged,
calculates heater duty and the two composition examples, and extracts field
definitions into the report includes. It checks the expected study inputs,
composition closure and target margins. It does not rerun the full strategy
optimization. The report's narrative and recorded-run statements describe this
specific calculation and need review if the underlying study changes.
The weather table and plot use the checked outputs from `weatherSummary1.py`;
run that script first if those outputs need to be recreated. The heater
concept proposes 18 kW per engine for review without changing model inputs.

`package_report.py` verifies data-attachment checksums and bundles the rendered PDF with
its attachments. All generated report outputs stay in this directory. The
original `README.md` remains the presentation brief.

The review render used Quarto 1.10.18, Typst 0.15.1 and REFPROP 10.0. All 43
project tests passed. The PDF was checked visually and for text bounds,
unresolved references, and complete CSV-column documentation. Strategy copies
and CSV checksums were also verified.
