@echo off
title ARO-Frontend
cd /d "R:\Company Portal\products\2.Carrer_Copilot\AI Resume Optimizer"
python -m http.server 8010 --directory "R:\Company Portal\products\2.Carrer_Copilot\AI Resume Optimizer\services\c10-frontend"
pause
