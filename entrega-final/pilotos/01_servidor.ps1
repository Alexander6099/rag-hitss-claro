param([Parameter(Mandatory=$true)][ValidateSet('qwen','gemma')][string]$Nombre,[Parameter(Mandatory=$true)][string]$Motor,[string]$CarpetaModelos='D:\modelos')
$ErrorActionPreference='Stop'
$archivos=if ($Nombre -eq 'qwen') {@('qwen2.5-7b-instruct-q4_k_m-00001-of-00002.gguf','qwen2.5-7b-instruct-q4_k_m-00002-of-00002.gguf')} else {@('gemma-3-12b-it-Q3_K_M.gguf')}
$rutas=@(foreach($a in $archivos){(Resolve-Path -LiteralPath (Join-Path $CarpetaModelos $a)).Path})
$exe=(Resolve-Path -LiteralPath $Motor).Path
$registro=Join-Path $PSScriptRoot ("servidor-"+$Nombre+"-"+[guid]::NewGuid()+".txt")
Get-FileHash -LiteralPath (@($exe)+$rutas) | Select-Object Hash,Path | Format-List | Out-File $registro
$ErrorActionPreference='Continue'
& $exe -m $rutas[0] --alias $Nombre --host 127.0.0.1 --port 8089 -c 4096 -ngl 99 2>&1 | Tee-Object -FilePath $registro -Append
exit $LASTEXITCODE
