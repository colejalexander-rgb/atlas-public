@echo off
rem Connects the loop to Claude, step by step (TEAM-03). Open this file with a double click.
cd /d "%~dp0.."
python install\connect_agents.py %*
pause
