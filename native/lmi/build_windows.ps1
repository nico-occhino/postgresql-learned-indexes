# Build the extension into a caller-owned staging directory. No server or
# system installation is changed. Run from an x64 MSVC developer shell.
param(
    [Parameter(Mandatory)][string]$Stage,
    [string]$PgRoot = 'C:\Program Files\PostgreSQL\18'
)
$ErrorActionPreference = 'Stop'
$Stage = [IO.Path]::GetFullPath($Stage)
New-Item -ItemType Directory -Force "$Stage\extension" | Out-Null
$source = Join-Path $PSScriptRoot 'lmi.c'
& cl.exe /nologo /W3 /O2 /LD /DWIN32 "/I$PgRoot\include\server\port\win32_msvc" "/I$PgRoot\include\server\port\win32" "/I$PgRoot\include\server" "/I$PgRoot\include" "/Fo$Stage\lmi.obj" $source /link "/LIBPATH:$PgRoot\lib" postgres.lib "/OUT:$Stage\lmi.dll" "/IMPLIB:$Stage\lmi.lib"
if ($LASTEXITCODE -ne 0) { throw "MSVC failed with exit code $LASTEXITCODE" }
Copy-Item -Path "$PSScriptRoot\extension\*" -Destination "$Stage\extension"
