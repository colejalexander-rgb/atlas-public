@echo off
rem Lets Atlas open pull requests for work you accepted, step by step (LINE-04). Open this file with a double click.
cd /d "%~dp0.."
python install\connect_github.py %*
pause
