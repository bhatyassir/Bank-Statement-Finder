# Statement Finder

An offline Windows desktop utility that searches your system, drives, or folders to automatically discover, classify, and organize scattered **bank, credit card, and loan statements** into clean per-bank folders — without ever moving, renaming, or modifying your originals.

100% local processing: no AI APIs, no cloud uploads, and no internet connection required when scanning files.

---

## Key Capabilities

* **System-wide or folder-targeted discovery:** Recursively scans entire drives or selected directories while automatically skipping OS, program, and cache folders (`Windows`, `Program Files`, `AppData`, `$Recycle.Bin`, `node_modules`, `.git`, `.venv`, etc.).
* **Non-destructive by design:** Original files are never moved, renamed, or altered; discovered statements are copied cleanly into a separate destination tree.
* **Multi-format parsing:**
  * **PDF** (`.pdf`) via PyMuPDF — text-based PDFs only; scanned/image and password-protected PDFs are detected and skipped cleanly.
  * **Word** (`.docx`) via `python-docx` (paragraphs and tables).
  * **Text & Bank Exports** (`.rpt`, `.rptnfs`, `.nfs`, `.txt`, `.tsv`, `.htm`, `.html`).
  * **Spreadsheets skipped intentionally:** `.xls`, `.xlsx`, `.xlsm`, and `.csv` are ignored so personal workbooks and exports are never swept in as bank statements.
* **Smart non-statement filtering:** Separates genuine bank/NBFC/co-op/credit-card statements from common accounting and financial noise — invoices, Tally/accounting books & ledgers (`Day Book`, `Vch Type`, sundry debtors/creditors, purchase/sales registers), GST portal ledgers & GSTR schedules, Form 26AS / TDS statements, equity/demat reports, loan repayment schedules, restructuring proposals, and telecom recharge/usage bills.
* **Accurate bank identification & deduplication:** Identifies 45+ Indian banks, NBFCs, rural/grameen banks, and regional co-operative banks using heading IFSC/name matching, sponsor-bank IFSC filtering, bank footer URLs/phrases, and path fallback. Identical files (matching SHA-256) across folders are copied once and logged.
* **Fast, crash-isolated worker pool:** Runs parallel worker processes across CPU threads with configurable per-file timeouts so a hung or malformed file is skipped and logged without stopping the scan.
* **Two exes:** `Statement Finder.exe`, a compact window that asks for the folder to search the moment it opens, and `Statement Finder Headless.exe`, which runs silently (no window, no report) and searches every local drive when double-clicked.
* **Copies land in Downloads by default:** `Downloads\Statement Finder`, changeable with one click and remembered.

---

## Quick Start

### Option 1: Standalone Windows Executable (Recommended — No Python Needed)

Download **`Statement Finder.exe`** from the repository's **Releases** page (or build it yourself using the spec below) and double-click it to launch.

### Option 2: Run from Python Source

1. Requires **Python 3** with `tkinter` included.
2. Double-click **`Statement Finder.bat`** (automatically installs `pymupdf` and `python-docx` on first launch), or run manually:
   ```powershell
   python -m pip install -r requirements.txt
   python statement_finder.py
   ```

### Using the App

1. Open the app. A folder dialog appears straight away: pick the folder or drive to search. The search starts at once.
2. Statements are copied into **`Downloads\Statement Finder`**. Click **Change** next to *Copy to* to pick another folder; it is remembered.
3. Watch the per-bank counts fill in. **Show details** lists each file found.
4. When it is done, click **Open folder** or **Open report**. **Start search** runs it again; **Change** next to *Search* picks a different folder.

### Headless Mode

**`Statement Finder Headless.exe`** runs silently: no window, no output, no CSV report. It copies the statements and exits.

* **Double-click it** to search every local drive (C:, D: ...). Windows, program and cache folders are skipped, and so are network drives, USB sticks, CDs and the Google Drive virtual drive, which would download every file it is asked to read.
* **Give it a folder** to search just that folder, and optionally a folder to copy into:

```powershell
& ".\Statement Finder Headless.exe" "C:\Path\To\Search"
& ".\Statement Finder Headless.exe" "C:\Path\To\Search" "D:\Statements"
```

The copies go to `Downloads\Statement Finder` unless a second folder is given. Exit codes: `0` done, `1` failed (details in `%APPDATA%\StatementFinder\crash.log`), `2` the search folder is missing or is the same as the copy-to folder. `"Statement Finder.exe" --headless ...` does the same from the window exe.

---

## Organized Output Structure

```text
Downloads\Statement Finder\
├── HDFC Bank\
│   ├── statement_apr.pdf
│   └── (not sure)\                     low-row or borderline matches for quick review
│       └── short_excerpt.rpt
├── ICICI Bank\
├── J&K Bank\
├── State Bank of India\
├── _Bank not identified\               valid statement with no bank clue in text or path
├── _Credit card statements\
│   └── HDFC Bank\                      credit card statements kept separate
└── Statement Finder report 2026-11-12_120000.csv   (window runs only)
```

The generated UTF-8 BOM CSV report opens cleanly in Excel and records for every found or unreadable file: result status, detected bank, certainty (`Sure` / `Not sure`), account vs. credit card type, heuristic score, matched transaction row count, file name, original folder location, destination path, classification reasons or error, size, and file modification date.

---

## How Classification Works

1. Reads the first 4 pages of each PDF (or up to 400 KB of text / up to 6 Word tables).
2. Counts rows that start with a transaction date (`DD/MM/YYYY`, `DD-Mon-YYYY`, ISO dates, comma-separated `MM,DD,YYYY`, wrapped-year rows) and end with a 2-decimal currency amount (including multi-line wrapped narrations).
3. Scores statement headers (`Statement of Account`, column labels like `Narration`, `Withdrawal`, `Deposit`, `Balance`, account metadata, and banking keywords like `UPI`, `NEFT`, `RTGS`, `IMPS`, `CHQ`, `Cr`/`Dr`), allowing headerless raw dumps when dense transaction tables contain unmistakable banking signals.
4. Applies negative rules and document-level exclusions against invoices, ledgers, tax statements, telecom bills, and repayment schedules before assigning `'statement'`, `'likely'`, or `'not'`.
5. Resolves the bank in priority order: heading IFSC & bank name (ignoring customer address mentions and sponsor-bank sub-member/virtual UPI IFSC prefixes) -> bank websites & template fingerprints on page headers/footers -> non-transaction footer lines -> filename / parent folder fallback.

---

## Building the Standalone Executable

Double-click **[build.bat](build.bat)**. It installs PyInstaller and the packages on first run, runs the tests, builds from [Statement Finder.spec](Statement%20Finder.spec) with the logo in `assets\icon.ico`, and puts `Statement Finder.exe` and `Statement Finder Headless.exe` in this folder. Close both before building so the old exe can be replaced.

Set `BUILD_SKIP_TESTS=1` to skip the tests, or `BUILD_NO_PAUSE=1` to run it from a script without waiting for a key.

---

## Running Tests

The unit and integration suite uses synthetic, made-up statements only (no real client data):

```powershell
python -W default test_statement_finder.py
```

---

## Project Structure

| File | Purpose |
|---|---|
| `statement_finder.py` | Tkinter desktop window (`Statement Finder.exe`) |
| `headless.py` | Silent mode without the window library (`Statement Finder Headless.exe`) |
| `finder_core.py` | File walker, PDF/DOCX/HTML/text extractors, classifier engine, worker pool, deduplicating copier & CSV reporter |
| `Statement Finder.spec` | PyInstaller build configuration for both single-file exes |
| `Statement Finder.bat` | One-click Windows launcher from source (auto-installs dependencies) |
| `build.bat` | One-click build of both exes (tests first, then PyInstaller) |
| `assets/` | The logo (`logo.png`) and the app icon (`icon.ico`, `icon.png`) |
| `requirements.txt` | Runtime Python dependencies (`pymupdf`, `python-docx`) |
| `test_statement_finder.py` | Automated test suite (53 tests covering classification, readers, copying, timeouts/crashes, headless mode & the window) |

User folder preferences and unexpected error logs are stored locally in `%APPDATA%\StatementFinder\`.
