@echo off
title Carga 

echo ==========================================
echo Executando ETL - GERA_CARGA
echo ==========================================
echo.

"C:\Program Files\QlikView\Qv.exe" /r "C:\SLA_Performance\GERA_CARGA.qvw"

echo.
echo ==========================================
echo Executando carga do painel - Dash
echo ==========================================
echo.

"C:\Program Files\QlikView\Qv.exe" /r "C:\SLA_Performance\Dashboard Executiva.qvw"

echo.
echo ==========================================
echo Abrindo painel CSN_KPIS
echo ==========================================
echo.

start "" "C:\SLA_Performance\Dashboard Executiva.qvw"

exit