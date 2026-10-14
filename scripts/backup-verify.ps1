param([string]$BackupDirectory = (Join-Path $PSScriptRoot '..\backups'))
$ErrorActionPreference = 'Stop'
Set-Location (Join-Path $PSScriptRoot '..')
function Run-Docker([string[]]$Arguments) {
    $result = & docker @Arguments
    if ($LASTEXITCODE -ne 0) { throw "Docker command failed: $($Arguments[0])" }
    return $result
}
$container = (Run-Docker @('compose', 'ps', '-q', 'db')).Trim()
if (-not $container) { throw 'Start the db service first: docker compose up -d db' }
$backupRoot = [IO.Path]::GetFullPath($BackupDirectory)
New-Item -ItemType Directory -Path $backupRoot -Force | Out-Null
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$dumpName = "notebook-$stamp.dump"
$dumpPath = Join-Path $backupRoot $dumpName
$verifyDb = 'notebook_verify_' + [Guid]::NewGuid().ToString('N')
$remote = '/tmp/' + $dumpName
try {
    Run-Docker @('exec', $container, 'pg_dump', '-U', 'postgres', '-d', 'mydatabase', '-Fc', '-f', $remote) | Out-Null
    Run-Docker @('cp', "${container}:$remote", $dumpPath) | Out-Null
    Run-Docker @('exec', $container, 'createdb', '-U', 'postgres', $verifyDb) | Out-Null
    Run-Docker @('exec', $container, 'pg_restore', '-U', 'postgres', '-d', $verifyDb, '--exit-on-error', '--no-owner', $remote) | Out-Null
    $tables = Run-Docker @('exec', $container, 'psql', '-U', 'postgres', '-d', 'mydatabase', '-Atc', "SELECT tablename FROM pg_tables WHERE schemaname='public' ORDER BY tablename")
    foreach ($table in $tables) {
        if ($table -notmatch '^[a-zA-Z_][a-zA-Z0-9_]*$') { throw 'Unexpected table name' }
        $sql = "SELECT count(*)::text || ':' || coalesce(md5(string_agg(to_jsonb(t)::text, '' ORDER BY to_jsonb(t)::text)), '') FROM public.`"$table`" t"
        $original = Run-Docker @('exec', $container, 'psql', '-U', 'postgres', '-d', 'mydatabase', '-Atc', $sql)
        $restored = Run-Docker @('exec', $container, 'psql', '-U', 'postgres', '-d', $verifyDb, '-Atc', $sql)
        if ($original -ne $restored) { throw "Backup verification failed for $table. Pause writes during verification." }
    }
    Write-Output "Verified full restore of $($tables.Count) tables: $dumpPath"
} finally {
    if ($verifyDb -match '^notebook_verify_[a-f0-9]{32}$') { Run-Docker @('exec', $container, 'dropdb', '-U', 'postgres', '--if-exists', $verifyDb) | Out-Null }
    Run-Docker @('exec', $container, 'rm', '-f', $remote) | Out-Null
}
