param([Parameter(Mandatory=$true)][ValidateSet("qwen","gemma")][string]$Nombre,[string]$Destino=$PSScriptRoot)
$ErrorActionPreference='Stop'
$api='http://127.0.0.1:8089/v1'
$m=Invoke-RestMethod "$api/models"
if ($Nombre -notin $m.data.id) {throw 'Inicia el servidor de este paquete antes de probar.'}
$casos=Get-Content -LiteralPath (Join-Path $PSScriptRoot 'casos.json') -Raw -Encoding UTF8 | ConvertFrom-Json
$salida=Join-Path $Destino ("piloto-"+$Nombre+"-"+[guid]::NewGuid()+".jsonl")
foreach ($c in $casos) {
 $body=@{model=$Nombre;temperature=0;max_tokens=768;messages=@(@{role='system';content='Responde en espanol solo con la evidencia entregada. Cita documento y pagina. Si falta la informacion, responde EVIDENCIA INSUFICIENTE.'},@{role='user';content=($c.pasaje + [Environment]::NewLine + $c.pregunta)})} | ConvertTo-Json -Depth 6
 $timer=[Diagnostics.Stopwatch]::StartNew()
 $r=Invoke-RestMethod "$api/chat/completions" -Method Post -Body ([Text.Encoding]::UTF8.GetBytes($body)) -ContentType 'application/json' -TimeoutSec 900
 $timer.Stop()
 $fila=[ordered]@{utc=[DateTime]::UtcNow.ToString('o');id=$c.id;modelo=$r.model;temperatura=0;segundos=$timer.Elapsed.TotalSeconds;pregunta=$c.pregunta;respuesta=$r.choices[0].message.content;fin=$r.choices[0].finish_reason;uso=$r.usage}
 ($fila | ConvertTo-Json -Depth 5 -Compress) | Add-Content -LiteralPath $salida -Encoding UTF8
 Write-Host $c.id $fila.segundos $fila.respuesta
}
Write-Host "Registro: $salida"