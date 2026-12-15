@echo off
REM start_demo.bat
REM ----------------
REM One-click launcher for the video demo:
REM   - Starts 3 local SOCKS5 test proxies on ports 1080, 1081, 1082
REM   - Then launches the main GUI
REM Just double-click this file (or run it from this folder).

echo Starting 3 local SOCKS5 test proxies...
start "Local Proxy 1080" cmd /k python local_test_proxy.py 1080
timeout /t 1 /nobreak >nul
start "Local Proxy 1081" cmd /k python local_test_proxy.py 1081
timeout /t 1 /nobreak >nul
start "Local Proxy 1082" cmd /k python local_test_proxy.py 1082
timeout /t 1 /nobreak >nul

echo Starting the GUI...
start "Proxy Chain Visualizer" cmd /k python main.py

echo.
echo All set! 4 windows should now be open:
echo   - 3 proxy server windows (leave them running)
echo   - 1 GUI window (this is what you interact with / record)
echo.
pause
