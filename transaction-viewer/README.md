# Transaction Viewer

A Python Tkinter & Matplotlib desktop application for analyzing bank transaction CSV exports.

## Features
- **Transactions Grid**: Filter by month/category, search, sort columns, and view total spend.
- **Pie Chart**: Visualizes spending breakdown by category with interactive hover tooltips.
- **Calendar Heatmap**: Daily spending heatmap, category dots, and click-to-view daily receipt details.
- **Responsive Layout**: UI elements and charts auto-scale on resize.

## CSV Format
Expected headers in CSV:
`Transaction Date`, `Posted Date`, `Card No.`, `Description`, `Category`, `Debit`, `Credit`

## Setup & Run
```bash
# Install dependencies
pip install matplotlib pyinstaller

# Run the application
python transaction_viewer.py
```

## Build Standalone EXE
Run the build script:
```cmd
build.bat
```

Or package manually:
```bash
pyinstaller --onefile --windowed --name "TransactionViewer" --add-data "2026-06-10_transaction_download.csv;." transaction_viewer.py
```
Executable output: `dist/TransactionViewer.exe`
