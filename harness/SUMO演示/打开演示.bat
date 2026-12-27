@echo off
chcp 65001 >nul
cd /d "%~dp0"
set "SUMO_HOME=C:\Program Files (x86)\Eclipse\Sumo"
set "SUMO_GUI=%SUMO_HOME%\bin\sumo-gui.exe"
if not exist "%SUMO_GUI%" (
  echo 未找到 sumo-gui.exe，请检查 SUMO 安装路径。
  pause
  exit /b 1
)
start "" "%SUMO_GUI%" -c "%~dp0demo.sumocfg" -S -d 100
