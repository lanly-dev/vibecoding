@echo off
echo ================================================
echo  Building Transaction Viewer — standalone .exe
echo ================================================

python -m PyInstaller ^
  --onefile ^
  --windowed ^
  --name "TransactionViewer" ^
  --add-data "2026-06-10_transaction_download.csv;." ^
  transaction_viewer.py

echo.
if exist dist\TransactionViewer.exe (
    echo  BUILD SUCCESSFUL
    echo  Output: dist\TransactionViewer.exe
) else (
    echo  BUILD FAILED — check output above
)
pause
