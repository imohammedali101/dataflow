# kg: one command for the whole system. Run it without anything to see what it can do.
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = New-Object Text.UTF8Encoding
$Root = $PSScriptRoot; $Cmd = if ($args.Count) { "$($args[0])" } else { 'help' }; $Rest = @($args | Select-Object -Skip 1 | ForEach-Object { "$_" })
$Cfg = @{ KG_PROJECT = 'kg'; KG_PORT = '8800'; KG_TAG = 'v1'; KG_MODELS = 'kg_models' }
$State = if ($env:KG_STATE) { $env:KG_STATE } else { $Root }; $CfgFile = Join-Path $State 'settings.env'; $Folders = Join-Path $State 'folders.json'; $FoldersYml = Join-Path $State 'folders.yml'
if (Test-Path $CfgFile) { foreach ($l in Get-Content $CfgFile -Encoding UTF8) { if ($l -match '^\s*([A-Z_]+)\s*=\s*(.*?)\s*$') { $Cfg[$Matches[1]] = $Matches[2] } } }
foreach ($k in @($Cfg.Keys)) { $v = [Environment]::GetEnvironmentVariable($k); if ($v) { $Cfg[$k] = $v }; [Environment]::SetEnvironmentVariable($k, $Cfg[$k]) }
# The programs know only the time of Greenwich. A day of yours is a day where you are.
$Zone = @('-e', "KG_OFFSET=$([int][TimeZoneInfo]::Local.GetUtcOffset([DateTime]::Now).TotalMinutes)")
function Until([string[]]$a) { # an end date is a moment in your time, also behind the next change of the clocks
  $o = @(); $next = $false
  foreach ($x in $a) {
    $v = if ($next) { $x } elseif ($x -match '^--?until=(.+)$') { $Matches[1] } else { $null }; $next = $x -match '^--?until$'; if ($null -eq $v) { $o += $x; continue }
    $t = [DateTime]::MinValue; $c = [Globalization.CultureInfo]::InvariantCulture; $s = [Globalization.DateTimeStyles]::None
    if ([DateTime]::TryParseExact($v, 'yyyy-MM-dd', $c, $s, [ref]$t)) { $t = $t.AddDays(1) } elseif (-not [DateTime]::TryParseExact($v, 'yyyy-MM-ddTHH:mm', $c, $s, [ref]$t)) { $t = $null }
    if ($t) { $v = ([DateTimeOffset]$t).ToString('yyyy-MM-ddTHH:mm:sszzz', $c) }; $o += $(if ($x -match '=') { "-until=$v" } else { $v })
  }
  , $o
}
$P = $Cfg.KG_PROJECT; $Port = $Cfg.KG_PORT; $Tag = $Cfg.KG_TAG; $Gate = "$P-gateway-1"

$Help = @"
kg: a private library that AI programs on this computer can ask

First time
  kg setup                          build the programs, download the models (about 1 GB), start
  kg add FOLDER COLLECTION          take in a folder now and keep watching it for new and changed files
  kg user NAME                      make a person or program known; shows a secret token once
  kg allow NAME COLLECTION          let them read a collection
  kg connect NAME                   make a token for Claude Code and show the line that connects it
Every day
  kg start | stop | restart
  kg status                         what is stored, what is waiting, what needs attention
  kg folders | forget FOLDER        the watched folders; forget stops watching and keeps the documents
  kg doctor                         checks everything and says in plain words what is wrong
  kg logs [SERVICE]
Copies
  kg backup FOLDER                  a complete, checked copy with all originals; later copies only add what is new
  kg restore FOLDER [NAME]          go back to a copy; rights taken away since then stay taken away
New programs
  kg update                         build the current source beside the running system, test it on a copy, then switch
  kg rollback                       go back to the programs before the last update
"@

function Say($t, $c = 'Gray') { Write-Host $t -ForegroundColor $c }
function Stop-With($t) { Write-Host $t -ForegroundColor Red; exit 1 }
# Runs a program and returns its text. Windows PowerShell must not see its messages as errors.
function Run([string[]]$a, [switch]$Quiet, [switch]$Ok) {
  $old = $ErrorActionPreference; $ErrorActionPreference = 'Continue'
  try { if ($Quiet) { $o = & docker @a 2>&1 | ForEach-Object { "$_" } } else { & docker @a 2>&1 | ForEach-Object { Write-Host "$_" }; $o = '' } } finally { $ErrorActionPreference = $old }
  if ($LASTEXITCODE -and -not $Ok) { if ($Quiet) { Say ($o -join "`n") Red }; Stop-With "This step failed: docker $($a[0]) $($a[1])" }
  $script:Code = $LASTEXITCODE; return $o
}
function Dc([string[]]$a, [switch]$Quiet, [switch]$Ok) {
  $f = @('compose', '-p', $P, '-f', (Join-Path $Root 'compose.yml')); if (Test-Path $FoldersYml) { $f += @('-f', $FoldersYml) }
  Run ($f + $a) -Quiet:$Quiet -Ok:$Ok
}
function Need-Docker {
  $o = Run @('version', '--format', '{{.Server.Version}}') -Quiet -Ok
  if ($Code) { Stop-With 'Docker Desktop is not running. Start it, wait until it says "running", and try again.' }
}
function Is-Up { Run @('exec', $Gate, '/kg', 'healthy') -Quiet -Ok | Out-Null; -not $Code }
# After an update the search index may have to be made anew, which takes minutes with a million passages. As long as the program works on it, wait.
function Wait-Up($s = 180, $most = 3600) {
  $t = Get-Date; $told = $false
  while ($true) {
    Run @('exec', $Gate, '/kg', 'healthy') -Quiet -Ok | Out-Null; if (-not $Code) { return $true }
    $n = ((Get-Date) - $t).TotalSeconds; if ($n -gt $most) { return $false }
    if ($n -gt 20 -and -not $told) { Say 'The search index is being loaded. After an update it may have to be made anew, which takes a few minutes with many documents ...'; $told = $true }
    if ($n -gt $s) { $x = Run @('inspect', '-f', '{{.State.Running}} {{.RestartCount}}', $Gate) -Quiet -Ok; if ("$x" -ne 'true 0') { return $false } }
    Start-Sleep 1
  }
}
function Read-Folders { if (Test-Path $Folders) { @((Get-Content $Folders -Raw -Encoding UTF8 | ConvertFrom-Json) | ForEach-Object { $_ }) } else { @() } }
function Write-Folders($list) {
  $u = New-Object Text.UTF8Encoding($false); $list = @($list)
  if (-not $list.Count) { Remove-Item $Folders, $FoldersYml -ErrorAction SilentlyContinue; return }
  [IO.File]::WriteAllText($Folders, (ConvertTo-Json -InputObject $list -Depth 4), $u)
  $q = { param($s) "'" + ($s -replace "'", "''" -replace '\$', '$$$$') + "'" }; $m = @(); $env1 = @(); $i = 0
  foreach ($f in $list) { $m += "      - {type: bind, source: $(& $q $f.path), target: /in/$i, read_only: true, bind: {create_host_path: false}}"; $env1 += , @("/in/$i", $f.collection, $f.path); $i++ }
  $j = ConvertTo-Json -InputObject $env1 -Compress -Depth 4
  [IO.File]::WriteAllText($FoldersYml, "# Written by kg. The watched folders are mounted read-only.`nservices:`n  watcher:`n    extends: {file: $(& $q (Join-Path $Root 'compose.yml')), service: importer}`n    command: python watcher.py`n    environment:`n      FOLDERS: $(& $q $j)`n    volumes:`n$($m -join "`n")`n", $u)
}
function Start-All {
  Dc @('up', '-d', '--remove-orphans', 'gateway', 'brain', 'reader', 'importer', 'vectors') -Quiet | Out-Null
  if (-not (Wait-Up)) { Stop-With 'The gateway did not start. See: kg logs gateway' }
  if (Test-Path $FoldersYml) { Dc @('up', '-d', 'watcher') -Quiet -Ok | Out-Null; if ($Code) { Say 'A watched folder is away (perhaps on a disk that is not connected). Everything else runs. See: kg folders' Yellow } }
}
function Build($tag) {
  $src = Join-Path $Root 'gateway'
  Say 'Testing and building the gateway ...'; Run @('run', '--rm', '--memory', '2g', '-e', 'GOTOOLCHAIN=auto', '-e', 'CGO_ENABLED=0', '-e', 'GOCACHE=/go/bc', '-v', "${src}:/src", '-v', 'kg_gocache:/go', '-w', '/src', 'golang:1.25-bookworm', 'sh', '-c', 'go vet . && go test . && go build -trimpath -ldflags=-s -o kg.bin .') -Quiet | Out-Null
  Run @('build', '-q', '-t', "kg-gateway:$tag", $src) -Quiet | Out-Null; Remove-Item (Join-Path $src 'kg.bin') -ErrorAction SilentlyContinue
  Say 'Building the importer, readers and models program ...'; Run @('build', '-q', '-t', "kg-core:$tag", '-f', (Join-Path $Root 'importer\Dockerfile'), $Root) -Quiet | Out-Null
}
function Models($what, [switch]$Ok) {
  $net = if ($what -eq 'get') { 'bridge' } else { 'none' }; $ops = Join-Path $Root 'ops'
  Run @('run', '--rm', '--network', $net, '--user', '0', '-v', "$($Cfg.KG_MODELS):/models$(if ($what -ne 'get') { ':ro' })", '-v', "${ops}:/ops:ro", "kg-core:$Tag", 'python', '/ops/models.py', $what) -Ok:$Ok
}
function Set-Setting($k, $v) { $Cfg[$k] = $v; $l = @(); if (Test-Path $CfgFile) { $l = @(Get-Content $CfgFile -Encoding UTF8 | Where-Object { $_ -notmatch "^\s*$k\s*=" }) }; [IO.File]::WriteAllLines($CfgFile, [string[]]($l + "$k=$v"), (New-Object Text.UTF8Encoding($false))); [Environment]::SetEnvironmentVariable($k, $v) }
function Full($p) { if (-not (Test-Path -LiteralPath $p -PathType Container)) { Stop-With "This folder does not exist: $p" }; Real $p }
# The name as it is written on the disk, so that D:\Files, d:\files and D:\FILES~1 are one folder. Works also for a folder that does not exist yet.
function Real($p) { $r = [IO.Path]::GetFullPath($ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($p)); if ($r.Length -gt 3) { $r = $r.TrimEnd('\') }
  $at = [IO.Path]::GetPathRoot($r); $o = $at; if ($at -match '^[a-z]:') { $o = $at.ToUpper() }
  foreach ($n in $r.Substring($at.Length).Split('\')) { if ($n) { $real = $null; try { $c = @([IO.Directory]::GetDirectories($o, $n)); $real = @(@($c | Where-Object { [IO.Path]::GetFileName($_) -eq $n }) + $c)[0] } catch {}; $o = if ($real) { $real } else { Join-Path $o $n } } }
  $o }
function Inside($a, $b) { "$($a.TrimEnd('\'))\".StartsWith("$($b.TrimEnd('\'))\", 'OrdinalIgnoreCase') }
function Is-Backup($p) { (Test-Path -LiteralPath (Join-Path $p 'manifest.json')) -and (Test-Path -LiteralPath (Join-Path $p 'kg.db')) }
# A backup holds the text of all documents. Taken in like a normal folder, it would show everybody everything.
function Has-Backups($p) { [bool]@(Get-ChildItem -LiteralPath $p -Directory -ErrorAction SilentlyContinue | Where-Object { Is-Backup $_.FullName }).Count }
function In-Backup($p) {
  if (Has-Backups $p) { return $p }
  while ($p) { $up = Split-Path $p -Parent; if ((Is-Backup $p) -or ((Split-Path $p -Leaf) -eq 'originals' -and $up -and (Has-Backups $up))) { return $p }; $p = $up }
}
function Has-Image($t) { Run @('image', 'inspect', "kg-gateway:$t", "kg-core:$t") -Quiet -Ok | Out-Null; -not $Code }

if ($Cmd -in 'help', '-h', '--help', '/?') { Say $Help; Say "`nRights, words and everything else that the gateway knows:"; if (Is-Up) { Run @('exec', $Gate, '/kg', 'help') }; exit 0 }
Need-Docker
switch ($Cmd) {
  'setup' {
    $free = (Get-PSDrive ($env:SystemDrive[0])).Free / 1GB; if ($free -lt 15) { Stop-With "Only $([int]$free) GB are free on $env:SystemDrive. The system needs at least 15 GB." }
    if (-not (Has-Image $Tag)) { Build $Tag }
    Run @('volume', 'create', $Cfg.KG_MODELS) -Quiet | Out-Null; Say 'Checking the models, downloading what is missing ...'; Models get
    Start-All; Say "Ready. AI programs on this computer can reach it at http://127.0.0.1:$Port/mcp" Green; Say 'Next: kg add FOLDER COLLECTION'
  }
  'start' { if (-not (Has-Image $Tag)) { Stop-With 'Run "kg setup" first.' }; Start-All; Say "Running at http://127.0.0.1:$Port/mcp" Green }
  'stop' { Dc @('stop') -Quiet | Out-Null; Say 'Stopped. Nothing is lost; "kg start" goes on where it was.' }
  'restart' { Dc @('stop') -Quiet | Out-Null; Start-All; Say 'Running again.' Green }
  'logs' { Dc (@('logs', '--tail', '80') + $Rest) }
  'add' {
    if ($Rest.Count -lt 2) { Stop-With 'kg add FOLDER COLLECTION' }; $f = Full $Rest[0]; $c = $Rest[1]
    $b = In-Backup $f; if ($b) { Stop-With "$b holds a backup of a library. A backup contains the text of all documents and must not be taken in. Choose another folder, or move the backup away first." }
    if ((Inside $f $Root) -or (Inside $Root $f)) { Stop-With "This folder contains the program itself or lies in it. Choose the folder with your documents." }
    if (-not (Is-Up)) { Start-All }
    $l = @(Read-Folders); foreach ($x in $l) { if ($x.path -eq $f -and $x.collection -ne $c) { Stop-With "This folder already belongs to the collection $($x.collection)." }; if ($x.path -ne $f -and ("$f\".StartsWith("$($x.path)\", 'OrdinalIgnoreCase') -or "$($x.path)\".StartsWith("$f\", 'OrdinalIgnoreCase'))) { Stop-With "This folder overlaps with $($x.path), which is watched already. Its files would be taken twice." } }
    Run @('exec', $Gate, '/kg', 'collection', $c) -Quiet | Out-Null
    if (-not ($l | Where-Object { $_.path -eq $f })) { $l += [pscustomobject]@{ path = $f; collection = $c } }
    Write-Folders $l; Dc @('up', '-d', 'watcher') -Quiet | Out-Null
    Say "Taking in $f. It is watched from now on. The files are only read, never changed." Green; Say "See how far it is: kg status. Who may read it: kg allow NAME $c"
  }
  'folders' { $l = @(Read-Folders); if (-not $l.Count) { Say 'No folder is watched.' }; foreach ($x in $l) { $here = Test-Path -LiteralPath $x.path; Say "$($x.path)  ->  $($x.collection)$(if (-not $here) { '   (away)' })" $(if ($here) { 'Gray' } else { 'Yellow' }) } }
  'forget' {
    if (-not $Rest.Count) { Stop-With 'kg forget FOLDER' }; $l = @(Read-Folders); $x = Real $Rest[0]; $n = @($l | Where-Object { $_.path -ne $x }); if ($n.Count -eq $l.Count) { Stop-With 'This folder is not watched. See: kg folders' }
    Dc @('rm', '-sf', 'watcher') -Quiet | Out-Null; Write-Folders $n; if ($n.Count) { Dc @('up', '-d', 'watcher') -Quiet | Out-Null }; Say 'No longer watched. Its documents stay until you delete them.'
  }
  'status' {
    if (-not (Is-Up)) { Say 'The system is not running. Start it with: kg start' Yellow; Dc @('ps', '-a', '--format', '{{.Service}}: {{.Status}}'); exit 1 }
    Run (@('exec') + $Zone + @($Gate, '/kg', 'status')); $d = Get-PSDrive ($env:SystemDrive[0]); $g = [int]($d.Free / 1GB); Say "free on $env:SystemDrive	$g GB" $(if ($g -lt 15) { 'Yellow' } else { 'Gray' })
    Dc @('ps', '-a', '--format', '{{.Service}}: {{.Status}}')
  }
  'connect' {
    if (-not $Rest.Count) { Stop-With 'kg connect NAME [-until DATE | -forever]' }; $t = @(Run (@('exec') + $Zone + @($Gate, '/kg', 'token') + (Until $Rest)) -Quiet -Ok); if ($Code) { Stop-With ($t -join "`n") }; $t | Where-Object { $_ -notmatch '^kg_' } | ForEach-Object { Say $_ Yellow }; $t = @($t -match '^kg_')[-1]
    Say "A new token for $($Rest[0]). It is shown only now. For Claude Code, run this once:`n" Green
    Write-Output "claude mcp add --scope user --transport http knowledge http://127.0.0.1:$Port/mcp --header `"Authorization: Bearer $t`""
    Say "`nOther MCP programs: address http://127.0.0.1:$Port/mcp, header  Authorization: Bearer <token>"; Say "This person sees nothing yet unless you gave rights: kg allow $($Rest[0]) COLLECTION"
  }
  'backup' {
    if (-not $Rest.Count) { Stop-With 'kg backup FOLDER' }; $x = Real $Rest[0]
    foreach ($w in Read-Folders) { if (Inside $x $w.path) { Stop-With "This place lies in the watched folder $($w.path). The backup would be taken in as documents. Choose a place outside, best on another disk." } }
    if (-not (Test-Path -LiteralPath $Rest[0])) { New-Item -ItemType Directory $Rest[0] | Out-Null }; $f = Full $Rest[0]; $n = Get-Date -Format 'yyyyMMdd-HHmmss'
    $ops = Join-Path $Root 'ops'
    # originals first: every file the database copy mentions is then certain to be there
    Run @('run', '--rm', '--network', 'none', '--user', '0', '-v', "${P}_originals:/originals:ro", '-v', "${f}:/to", '-v', "${ops}:/ops:ro", "kg-core:$Tag", 'python', '/ops/originals.py', 'out')
    Run @('run', '--rm', '--network', 'none', '--user', '0', '-v', "${P}_data:/data", '-v', "${f}:/to", "kg-gateway:$Tag", 'backup', "/to/$n")
    Run @('run', '--rm', '--network', 'none', '--user', '0', '-v', "${P}_originals:/originals:ro", '-v', "${f}:/to", '-v', "${ops}:/ops:ro", "kg-core:$Tag", 'python', '/ops/originals.py', 'out', "/to/$n")
    Say "Complete: $f\$n. It contains the text of all documents and the keys. Keep it as safe as the documents themselves." Green
  }
  'restore' {
    if (-not $Rest.Count) { Stop-With 'kg restore FOLDER [NAME]' }; $f = Full $Rest[0]; $n = if ($Rest.Count -gt 1) { $Rest[1] } else { (Get-ChildItem -LiteralPath $f -Directory | Where-Object { Test-Path (Join-Path $_.FullName 'manifest.json') } | Sort-Object Name | Select-Object -Last 1).Name }
    if (-not $n) { Stop-With 'No complete copy was found in this folder.' }; Say "Going back to $n ..."; $ops = Join-Path $Root 'ops'
    Dc @('create') -Quiet | Out-Null; Dc @('stop') -Quiet | Out-Null
    # Every file of the copy is compared with its checksum before anything is changed. If that fails, the system goes on with what it had.
    Run @('run', '--rm', '--network', 'none', '--user', '0', '-v', "${P}_data:/data", '-v', "${f}:/to:ro", "kg-gateway:$Tag", 'restore', "/to/$n") -Ok; $failed = $Code
    if (-not $failed) { Run @('run', '--rm', '--network', 'none', '--user', '0', '-v', "${P}_originals:/originals", '-v', "${f}:/to:ro", '-v', "${ops}:/ops:ro", "kg-core:$Tag", 'python', '/ops/originals.py', 'in', "/to/$n") -Ok; if ($Code) { Say 'Some original files are damaged in this copy and were left out. Everything can still be searched; keep the folders with your own files.' Yellow } }
    Run @('run', '--rm', '--network', 'none', '--user', '0', '-v', "${P}_data:/data", '-v', "${P}_originals:/originals", "kg-core:$Tag", 'chown', '-R', '65532:65532', '/data', '/originals') -Quiet | Out-Null
    if ($failed) { Start-All; Stop-With 'Nothing was restored. The system runs again with the data it had.' }
    Start-All; Say 'Restored and running.' Green
  }
  'doctor' {
    $bad = 0; function Check($what, [scriptblock]$t, $fix) { try { $r = & $t } catch { $r = $false }; if ($r -is [array]) { $r = $r[-1] }; if ($r) { Say "ok    $what" } else { Say "WRONG $what`n      $fix" Yellow; $script:bad++ } }
    foreach ($s in 'gateway', 'brain', 'reader', 'importer', 'vectors') { Check "$s is running" { (Run @('inspect', '-f', '{{.State.Running}}', "$P-$s-1") -Quiet -Ok) -eq 'true' } "Run: kg start. If it stops again, look at: kg logs $s" }
    if (Test-Path $Folders) { Check 'the folders are being watched' { (Run @('inspect', '-f', '{{.State.Running}}', "$P-watcher-1") -Quiet -Ok) -eq 'true' } 'Run: kg folders. A folder may be on a disk that is not connected. Then run: kg start' }
    Check 'the gateway answers' { Is-Up } 'Run: kg restart, then: kg logs gateway'
    Check 'only this computer can reach it' { $b = Run @('port', $Gate) -Quiet -Ok; $b -and -not ($b | Where-Object { $_ -notmatch '127\.0\.0\.1:' }) } 'The port in compose.yml was changed. It must begin with 127.0.0.1:'
    Check 'documents have no way to the internet' { -not (@('reader', 'importer', 'vectors') | Where-Object { (Run @('inspect', '-f', '{{.HostConfig.NetworkMode}}', "$P-$_-1") -Quiet -Ok) -ne 'none' }) } 'compose.yml was changed: these services need network_mode: none'
    Check 'the model files are unchanged' { Models check -Ok | Out-Null; -not $Code } 'Run: kg setup. It downloads damaged files again.'
    Check 'the database is sound and agrees with the record of rights' { Run @('exec', $Gate, '/kg', 'check') -Quiet -Ok | Out-Null; -not $Code } 'Run: kg check. It says what to do. If the database is damaged, go back to a copy: kg restore FOLDER'
    Check 'a stranger is refused' { try { Invoke-WebRequest "http://127.0.0.1:$Port/mcp" -Method Post -Body '{}' -UseBasicParsing | Out-Null; $false } catch { [int]$_.Exception.Response.StatusCode -eq 401 } } 'Stop the system (kg stop) and look at: kg logs gateway'
    Check 'searching brings documents back' { $r = Run @('run', '--rm', '--network', "${P}_inside", '--user', '65532:65532', '-v', "${P}_data:/data", "kg-gateway:$Tag", 'test') -Quiet -Ok; Say "      $(@($r)[-1])"; -not $Code } 'If you have just added files, wait until "kg status" shows none without meaning search. Otherwise: kg restart'
    Check 'enough disk space' { (Get-PSDrive ($env:SystemDrive[0])).Free -gt 15GB } 'Free some space. New files wait until there is room; nothing is lost.'
    Check 'enough free memory' { (Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory -gt 700000 } 'Close some programs. If that is not enough, restart Docker Desktop: it keeps copies of files that it has read, up to half of the memory of this computer. Nothing is lost by that. Imports slow down by themselves when memory is short.'
    $x = Run @('exec', $Gate, '/kg', 'problems') -Quiet -Ok; if ($x -and -not $Code) { Say "`nFiles that need a look ($(@($x).Count)):"; @($x) | Select-Object -First 20 | ForEach-Object { Say "  $_" } }
    if ($bad) { Say "`n$bad problem(s) found." Yellow; exit 1 } else { Say "`nEverything is in order." Green }
  }
  'update' {
    $new = "v$(Get-Date -Format 'yyMMddHHmmss')"; Build $new; Say 'Trying the new programs on a copy of your data ...'; $t = "${P}_trial"
    Run @('volume', 'create', $t) -Quiet | Out-Null
    try {
      Run @('run', '--rm', '--network', 'none', '--user', '0', '-v', "${P}_data:/data", '-v', "${t}:/trial", "kg-gateway:$Tag", 'backup', '/trial/copy') -Quiet | Out-Null
      Run @('run', '--rm', '--network', 'none', '--user', '0', '-v', "${t}:/trial", "kg-core:$new", 'python', '-c', "import os,shutil; [shutil.move('/trial/copy/'+f,'/trial/'+f) for f in os.listdir('/trial/copy')]") -Quiet | Out-Null
      $r = Run @('run', '--rm', '--network', 'none', '--user', '0', '-v', "${t}:/data", "kg-gateway:$new", 'check') -Quiet -Ok; if ($Code) { Say ($r -join "`n"); Stop-With 'The new programs do not accept your data. The running system was not touched.' }
      $b = "$P-trial-brain"; Run @('run', '-d', '--rm', '--name', $b, '--network', "${P}_inside", '--read-only', '--tmpfs', '/tmp', '-v', "$($Cfg.KG_MODELS):/models:ro", "kg-core:$new", 'python', 'brain.py') -Quiet | Out-Null
      try { Start-Sleep 6; $r = Run @('run', '--rm', '--network', "${P}_inside", '--user', '0', '-e', "KG_BRAIN=http://${b}:9000", '-v', "${t}:/data", "kg-gateway:$new", 'test') -Quiet -Ok; if ($Code) { Say ($r -join "`n"); Stop-With 'The new programs failed the test questions. The running system was not touched.' } } finally { Run @('stop', '-t', '2', $b) -Quiet -Ok | Out-Null }
    } finally { Run @('volume', 'rm', '-f', $t) -Quiet -Ok | Out-Null }
    Say @($r)[-1]; Set-Setting 'KG_BEFORE' $Tag; Set-Setting 'KG_TAG' $new; $Tag = $new; Start-All; Say "Now running $new. To go back: kg rollback" Green
  }
  'rollback' { $b = $Cfg.KG_BEFORE; if (-not $b -or -not (Has-Image $b)) { Stop-With 'There is no earlier version to go back to.' }; Set-Setting 'KG_BEFORE' $Tag; Set-Setting 'KG_TAG' $b; Start-All; Say "Running $b again." Green }
  default { if (-not (Is-Up)) { Stop-With 'The system is not running. Start it with: kg start' }; Run (@('exec') + $Zone + @($Gate, '/kg', $Cmd) + (Until $Rest)) -Ok; exit $Code }
}
