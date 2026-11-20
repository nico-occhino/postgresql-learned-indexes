# Run native SQL checks in a new, password-protected, loopback-only cluster.
# Keep its data and server log for inspection. Never target another cluster.
param(
    [Parameter(Mandatory)][string]$Stage,
    [Parameter(Mandatory)][string]$Scratch,
    [string]$PgRoot = 'C:\Program Files\PostgreSQL\18'
)
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $false
$bin = Join-Path $PgRoot 'bin'
$stagePath = [IO.Path]::GetFullPath($Stage).Replace('\','/').Replace("'","''")
$pgSystem = '$system'
# PowerShell uses a backtick for interpolation escapes. Keep the literal
# PostgreSQL placeholder in its own single-quoted string.
$pgLibDir = '$libdir'
$pathSettings = "SET dynamic_library_path TO '$stagePath;$pgLibDir'; SET extension_control_path TO '$stagePath;$pgSystem';"
$Scratch = [IO.Path]::GetFullPath($Scratch)
New-Item -ItemType Directory -Force $Scratch | Out-Null
$data = Join-Path $Scratch ('cluster-' + [guid]::NewGuid().ToString('N'))
$pwfile = "$data.password"
$oldPassword = $env:PGPASSWORD
$oldTimeout = $env:PGCONNECT_TIMEOUT
$started = $false
$listener = [Net.Sockets.TcpListener]::new([Net.IPAddress]::Loopback, 0)
try {
    $listener.Start()
    $port = $listener.LocalEndpoint.Port
} finally {
    $listener.Stop()
}
$listenOptions = "-h 127.0.0.1 -p $port"
$conn = @('-X','-w','-v','ON_ERROR_STOP=1','-h','127.0.0.1','-p',"$port",'-U','lmi_test','-d','postgres')
try {
    $env:PGPASSWORD = [guid]::NewGuid().ToString('N')
    $env:PGCONNECT_TIMEOUT = '5'
    Set-Content -LiteralPath $pwfile -Value $env:PGPASSWORD -Encoding ascii
    & "$bin\initdb.exe" -D $data -U lmi_test --encoding=UTF8 --locale=C --auth=scram-sha-256 "--pwfile=$pwfile"
    if ($LASTEXITCODE) { throw 'initdb failed' }
    Remove-Item -LiteralPath $pwfile
    & "$bin\pg_ctl.exe" -D $data -l "$data\server.log" -o $listenOptions -w start
    if ($LASTEXITCODE) { throw 'start failed' }
    $started = $true
    & "$bin\psql.exe" @conn -c $pathSettings -f "$PSScriptRoot\smoke.sql"
    if ($LASTEXITCODE) { throw 'SQL smoke failed' }
    & "$bin\pg_ctl.exe" -D $data -m fast -w stop
    if ($LASTEXITCODE) { throw 'stop failed' }
    $started = $false
    & "$bin\pg_ctl.exe" -D $data -l "$data\server.log" -o $listenOptions -w start
    if ($LASTEXITCODE) { throw 'restart failed' }
    $started = $true
    & "$bin\psql.exe" @conn -c "$pathSettings SET enable_seqscan=off; SELECT lmi_check(ARRAY[1,8,3,4,5]);"
    if ($LASTEXITCODE) { throw 'restart check failed' }
} finally {
    try {
        if ($started) {
            & "$bin\pg_ctl.exe" -D $data -m fast -w stop
            if ($LASTEXITCODE) { throw "Could not stop test cluster at $data" }
        }
    } finally {
        if (Test-Path -LiteralPath $pwfile) { Remove-Item -LiteralPath $pwfile }
        $env:PGPASSWORD = $oldPassword
        $env:PGCONNECT_TIMEOUT = $oldTimeout
    }
}
Write-Output "PASS: native SQL and clean restart. Test cluster and log: $data"
