# Chay 1 lan khi mo PowerShell de quay demo:   . .\tmp\demo\start.ps1
Set-Location D:\BI_Project\NYC-Taxi-BI
$env:PYTHONIOENCODING = 'utf-8'
[Console]::OutputEncoding = [Text.Encoding]::UTF8
. .\.venv\Scripts\Activate.ps1
function q($x) { python tmp\demo\q.py $x }
Clear-Host
Write-Host "San sang demo. Vi du:  q tmp\demo\1_star.sql" -ForegroundColor Green
