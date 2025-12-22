@echo off
echo ========================================
echo CAD Part Verifier - Windows Setup
echo ========================================
echo.

REM Check if packages are installed
python --version >nul 2>&1
if errorlevel 1 (
    echo ERROR: Python not found! Please install Python first.
    pause
    exit /b 1
)

echo Step 1: Installing required packages...
python -m pip install --upgrade pip
python -m pip install opencv-python numpy matplotlib

echo.
echo Step 2: Running CAD Part Verifier...
echo.
python cad_part_verifier.py

echo.
echo ========================================
echo Processing complete!
echo Check output_results folder for results
echo ========================================
pause
