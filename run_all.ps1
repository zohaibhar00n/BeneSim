<#
run_all.ps1 - BeneSim autopilot
Runs the prompts listed in ORDER.txt one after another with Claude Code, unattended.
When a usage limit is reached it reads the reset time, waits, and carries on by itself.

Start it from a terminal in the BeneSim folder, for example:
  powershell -ExecutionPolicy Bypass -File .\run_all.ps1
  powershell -ExecutionPolicy Bypass -File .\run_all.ps1 -To P11
  powershell -ExecutionPolicy Bypass -File .\run_all.ps1 -From P12 -To P17
  powershell -ExecutionPolicy Bypass -File .\run_all.ps1 -Only P22,P23
  powershell -ExecutionPolicy Bypass -File .\run_all.ps1 -Model sonnet
  powershell -ExecutionPolicy Bypass -File .\run_all.ps1 -Mode bypass
  powershell -ExecutionPolicy Bypass -File .\run_all.ps1 -Check    (tests the setup, runs nothing)
Stop it at any time with Ctrl+C. Run it again later: finished prompts are skipped.
#>
param(
    [string]$From = "",
    [string]$To = "",
    [string]$Only = "",
    [ValidateSet("auto", "bypass")][string]$Mode = "auto",
    [string]$Model = "",
    [int]$FallbackWaitMinutes = 30,
    [int]$MaxWaitHours = 30,
    [int]$MaxTries = 3,
    [switch]$KeepModel,
    [switch]$Check
)

$ErrorActionPreference = "Continue"
Set-Location -LiteralPath $PSScriptRoot
try { [Console]::OutputEncoding = [System.Text.Encoding]::UTF8 } catch {}
New-Item -ItemType Directory -Force -Path "docs/done", "logs" | Out-Null
$Summary = "logs/RUN_SUMMARY.md"
if (-not (Test-Path $Summary)) {
    Set-Content -Path $Summary -Encoding UTF8 -Value ("# BeneSim autopilot runs`r`n`r`n" +
        "| Prompt | Started | Finished | Minutes | Claude runs | Limit waits |`r`n|---|---|---|---|---|---|")
}

# Messages from Claude Code that this script reacts to (matched without regard to case)
$AuthPattern       = "not logged in|please run /login|claude auth login|invalid api key|authentication_failed|oauth token (has )?expired|please log in again"
$OldCliPattern     = "unknown option|unrecognized option|error: option '--"
$AutoPattern       = "auto mode (is )?(not available|unavailable|disabled|is turned off)"
$SpendPattern      = "spend limit|credit balance is too low|out of extra usage"
$ModelLimitPattern = "hit your (opus|sonnet|fable) (weekly |session )?limit"
$LimitPattern      = "hit your (\w+ ){0,2}limit|usage limit|limit reached|limit will reset|resets (at |in )?\d"
$BusyPattern       = "overloaded|\b529\b|temporarily limiting requests|server is busy|\b503\b|\b502\b|econnreset|socket hang up|fetch failed|network error"

function Write-Note([string]$Message) { Write-Host ("[{0:HH:mm}] {1}" -f (Get-Date), $Message) }

function Restore-Sleep { try { [void][BeneSimPower.Native]::SetThreadExecutionState([uint32]2147483648) } catch {} }

function Stop-Run([string]$Message, [int]$Code) {
    Write-Host ""
    Write-Host $Message -ForegroundColor Yellow
    Add-Content -Path $Summary -Value ("`r`n- {0:yyyy-MM-dd HH:mm} stopped: {1}" -f (Get-Date), $Message)
    Restore-Sleep
    exit $Code
}

# Keep Windows awake while this script runs (released automatically when it ends)
if (-not ("BeneSimPower.Native" -as [type])) {
    try {
        Add-Type -Namespace BeneSimPower -Name Native -MemberDefinition '[DllImport("kernel32.dll")] public static extern uint SetThreadExecutionState(uint esFlags);'
    } catch {}
}
try { [void][BeneSimPower.Native]::SetThreadExecutionState([uint32]2147483649) }
catch { Write-Note "Note: could not keep the computer awake. Set Sleep to Never in Windows Settings." }

function Get-ResetTime([string]$Text) {
    $now = Get-Date
    $m = [regex]::Match($Text, 'limit reached\|(\d{9,11})')
    if ($m.Success) { return [DateTimeOffset]::FromUnixTimeSeconds([long]$m.Groups[1].Value).LocalDateTime }
    $m = [regex]::Match($Text, 'resets in\s+(?:(\d+)\s*h\w*)?\s*(?:(\d+)\s*m\w*)?', 'IgnoreCase')
    if ($m.Success -and ($m.Groups[1].Success -or $m.Groups[2].Success)) {
        $h = 0; $mi = 0
        if ($m.Groups[1].Success) { $h = [int]$m.Groups[1].Value }
        if ($m.Groups[2].Success) { $mi = [int]$m.Groups[2].Value }
        return $now.AddHours($h).AddMinutes($mi)
    }
    $prefix = 'resets\s+(?:at\s+)?(?:(mon|tue|wed|thu|fri|sat|sun)[a-z]*,?\s+)?(?:(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\s+(\d{1,2}),?\s+(?:at\s+)?)?'
    $m = [regex]::Match($Text, $prefix + '(\d{1,2})(?::(\d{2}))?\s*(am|pm)', 'IgnoreCase')
    if ($m.Success) {
        $h = [int]$m.Groups[4].Value; $mi = 0
        if ($m.Groups[5].Success) { $mi = [int]$m.Groups[5].Value }
        $ap = $m.Groups[6].Value.ToLower()
        if ($ap -eq "pm" -and $h -lt 12) { $h += 12 }
        if ($ap -eq "am" -and $h -eq 12) { $h = 0 }
    } else {
        $m = [regex]::Match($Text, $prefix + '(\d{1,2}):(\d{2})\b', 'IgnoreCase')
        if (-not $m.Success) { return $null }
        $h = [int]$m.Groups[4].Value; $mi = [int]$m.Groups[5].Value
    }
    if ($h -gt 23 -or $mi -gt 59) { return $null }
    $t = $now.Date.AddHours($h).AddMinutes($mi)
    if ($m.Groups[2].Success) {
        $months = @{ jan = 1; feb = 2; mar = 3; apr = 4; may = 5; jun = 6; jul = 7; aug = 8; sep = 9; oct = 10; nov = 11; dec = 12 }
        try {
            $day = Get-Date -Year $now.Year -Month $months[$m.Groups[2].Value.ToLower()] -Day ([int]$m.Groups[3].Value)
            $t = $day.Date.AddHours($h).AddMinutes($mi)
            if ($t -lt $now.AddDays(-1)) { $t = $t.AddYears(1) }
        } catch { return $null }
    } elseif ($m.Groups[1].Success) {
        $days = @{ sun = 0; mon = 1; tue = 2; wed = 3; thu = 4; fri = 5; sat = 6 }
        $want = $days[$m.Groups[1].Value.ToLower()]
        while ([int]$t.DayOfWeek -ne $want -or $t -le $now) { $t = $t.AddDays(1) }
    } elseif ($t -le $now) {
        $t = $t.AddDays(1)
    }
    return $t
}

function Wait-Until([datetime]$Until, [string]$Why) {
    $mins = [math]::Ceiling(($Until - (Get-Date)).TotalMinutes)
    Write-Note ("{0} Waiting until {1:HH:mm} on {1:ddd d MMM} ({2} min). Leave this window open." -f $Why, $Until, $mins)
    $n = 0
    while ((Get-Date) -lt $Until) {
        Start-Sleep -Seconds 60
        $n++
        if ($n % 30 -eq 0) { Write-Note ("   {0} min to go." -f [math]::Ceiling(($Until - (Get-Date)).TotalMinutes)) }
    }
}

function Read-Result([string]$Out) {
    if (-not $Out) { return $null }
    $o = $Out.Trim()
    try { return ($o | ConvertFrom-Json) } catch {}
    $a = $o.IndexOf("{"); $b = $o.LastIndexOf("}")
    if ($a -ge 0 -and $b -gt $a) { try { return ($o.Substring($a, $b - $a + 1) | ConvertFrom-Json) } catch {} }
    return $null
}

function Invoke-Claude([string]$Text, [string]$Session, [string]$Id) {
    $cli = @("-p", $Text, "--output-format", "json", "--append-system-prompt-file", "AUTOPILOT.md")
    if ($Mode -eq "bypass") { $cli += @("--permission-mode", "bypassPermissions") }
    else { $cli += @("--permission-mode", "auto", "--permission-prompts", "none") }
    if ($script:CurrentModel) { $cli += @("--model", $script:CurrentModel) }
    if ($Session) { $cli += @("--resume", $Session) }
    $quoted = ($cli | ForEach-Object { if ($_ -match '[\s"]') { '"' + ($_ -replace '"', '\"') + '"' } else { $_ } }) -join " "
    $psi = New-Object System.Diagnostics.ProcessStartInfo
    $path = $script:ClaudePath
    if ($path -match '\.(cmd|bat)$') { $psi.FileName = "cmd.exe"; $psi.Arguments = "/d /s /c `"`"$path`" $quoted`"" }
    elseif ($path -match '\.ps1$') { $psi.FileName = "powershell.exe"; $psi.Arguments = "-NoProfile -ExecutionPolicy Bypass -File `"$path`" $quoted" }
    else { $psi.FileName = $path; $psi.Arguments = $quoted }
    $psi.WorkingDirectory = $PSScriptRoot
    $psi.UseShellExecute = $false
    $psi.RedirectStandardInput = $true
    $psi.RedirectStandardOutput = $true
    $psi.RedirectStandardError = $true
    $psi.StandardOutputEncoding = [System.Text.Encoding]::UTF8
    $psi.StandardErrorEncoding = [System.Text.Encoding]::UTF8
    $p = [System.Diagnostics.Process]::Start($psi)
    $p.StandardInput.Close()
    $outTask = $p.StandardOutput.ReadToEndAsync()
    $errTask = $p.StandardError.ReadToEndAsync()
    $minutes = 0
    while (-not $p.WaitForExit(60000)) {
        $minutes++
        if ($minutes % 10 -eq 0) {
            $last = (& git log -1 --format=%s 2>$null)
            Write-Note ("   still working on {0} ({1} min). Last commit: {2}" -f $Id, $minutes, $last)
        }
    }
    $p.WaitForExit()
    return @{ Out = $outTask.Result; Err = $errTask.Result; Code = $p.ExitCode }
}

# --- checks before starting ---
$cmd = Get-Command claude -CommandType Application, ExternalScript -ErrorAction SilentlyContinue | Select-Object -First 1
if (-not $cmd) {
    Stop-Run ("The Claude Code command line (claude) is not installed for this terminal. Install it with " +
        "'winget install -e --id Anthropic.ClaudeCode', open a new terminal, run 'claude' once to sign in, type /exit, then run this script again.") 1
}
$script:ClaudePath = $cmd.Source
$null = & claude auth status 2>$null
if ($LASTEXITCODE -ne 0) { Stop-Run "Claude Code is not signed in. Run 'claude' in a terminal, sign in, type /exit, then run this script again." 1 }
if (-not (Test-Path ".venv/Scripts/python.exe")) { Stop-Run "No .venv found. Do the setup first (README_FIRST.txt, step 2)." 1 }
if (-not (Test-Path ".git")) { Stop-Run "This folder is not a git repository yet. Do the setup first (README_FIRST.txt, step 2)." 1 }
foreach ($f in @("AUTOPILOT.md", "ORDER.txt")) { if (-not (Test-Path $f)) { Stop-Run "$f is missing from this folder." 1 } }

# --- which prompts ---
$order = @(Get-Content "ORDER.txt" | ForEach-Object { $_.Trim() } | Where-Object { $_ -and -not $_.StartsWith("#") } | ForEach-Object { $_.ToUpper() })
if ($Only) {
    $ids = @($Only -split "[,\s]+" | Where-Object { $_ } | ForEach-Object { $_.ToUpper() })
} else {
    $first = 0; $last = $order.Count - 1
    if ($From) { $first = [array]::IndexOf($order, $From.ToUpper()); if ($first -lt 0) { Stop-Run "-From $From is not in ORDER.txt." 1 } }
    if ($To) { $last = [array]::IndexOf($order, $To.ToUpper()); if ($last -lt 0) { Stop-Run "-To $To is not in ORDER.txt." 1 } }
    if ($last -lt $first) { Stop-Run "-To comes before -From in ORDER.txt." 1 }
    $ids = @($order[$first..$last])
}
foreach ($id in $ids) { if (-not (Test-Path "prompts/$id.txt")) { Stop-Run "prompts/$id.txt does not exist." 1 } }
$modeNote = "auto (Claude Code checks each action)"
if ($Mode -eq "bypass") { $modeNote = "bypass (no permission checks)" }
Write-Note ("BeneSim autopilot. Prompts: {0}. Permission mode: {1}. Done prompts are skipped." -f ($ids -join " "), $modeNote)

if ($Check) {
    Write-Note "Check only: claude is installed and signed in, .venv and git exist, and every prompt file is present."
    foreach ($s in @("You've hit your session limit - resets 3:45pm", "You've hit your weekly limit - resets Mon 12:00am", "Claude AI usage limit reached|1900000000")) {
        Write-Host ("   reset-time test: '{0}' -> {1}" -f $s, (Get-ResetTime $s))
    }
    Restore-Sleep
    exit 0
}

$gates = @{ "P08" = "docs/GATE_A.md"; "P11" = "docs/GATE_B.md"; "P17" = "docs/GATE_C.md" }

foreach ($id in $ids) {
    $done = "docs/done/$id.done"; $blocked = "docs/done/$id.blocked"
    if (Test-Path $done) { Write-Note "$id is already done - skipping."; continue }
    $script:CurrentModel = $Model
    $session = ""; $tries = 0; $runs = 0; $waits = 0; $busy = 0; $switched = $false; $started = Get-Date
    while (-not (Test-Path $done)) {
        if (Test-Path $blocked) {
            Stop-Run ("$id is blocked: a test or book check would not pass. Read docs/done/$id.blocked, fix it in the Claude panel " +
                "with prompts/U1.txt, delete the .blocked file, then run this script again.") 3
        }
        if ($session) {
            $text = "UNATTENDED. Continue $id from where you stopped. First run git status and the tests, then finish $id exactly as AUTOPILOT.md says, ending with docs/done/$id.done."
        } else {
            $text = "UNATTENDED. Follow AUTOPILOT.md. Carry out prompts/$id.txt now, from start to finish. When $id is completely done, create docs/done/$id.done as the very last step."
        }
        $verb = "starting"; if ($session) { $verb = "continuing" }
        $modelNote = ""; if ($script:CurrentModel) { $modelNote = " with $($script:CurrentModel)" }
        Write-Note "$id $verb$modelNote ..."
        $r = Invoke-Claude $text $session $id
        $runs++
        $stamp = Get-Date -Format "yyyyMMdd-HHmmss"
        Set-Content -Path "logs/$id-$stamp.json" -Value $r.Out -Encoding UTF8
        if ($r.Err) { Set-Content -Path "logs/$id-$stamp.err.txt" -Value $r.Err -Encoding UTF8 }
        $res = Read-Result $r.Out
        if ($res -and $res.session_id) { $session = [string]$res.session_id }
        if (Test-Path $done) { break }

        $resultText = ""; if ($res -and $res.result) { $resultText = [string]$res.result }
        $all = "$($r.Out)`n$($r.Err)`n$resultText"
        $suspect = (-not $res) -or ($res.is_error -eq $true) -or ($r.Code -ne 0) -or ($resultText.Length -lt 600)
        if ($all -match $AuthPattern) { Stop-Run "Claude Code is not signed in (or the sign-in expired). Run 'claude', sign in, type /exit, then run this script again." 1 }
        if ($all -match $OldCliPattern) { Stop-Run "This Claude Code version does not know an option this script uses. Run 'claude update', then run this script again." 1 }
        if ($all -match $AutoPattern) { Stop-Run "Auto mode is not available on this account. Run the script again with: -Mode bypass" 1 }
        if ($suspect -and $all -match $SpendPattern) { Stop-Run "A spending or credit limit was reached. This cannot be waited out: check your plan, then run this script again." 2 }
        if ($suspect -and ($all -match $ModelLimitPattern) -and -not $KeepModel -and -not $switched) {
            $family = $Matches[1].ToLower()
            if ($family -eq "sonnet") { $script:CurrentModel = "opus" } else { $script:CurrentModel = "sonnet" }
            $switched = $true
            Write-Note "The $family limit was reached; continuing with $($script:CurrentModel)."
            continue
        }
        if ($suspect -and $all -match $LimitPattern) {
            $until = Get-ResetTime $all
            if ($until) { $until = $until.AddMinutes(3) } else { $until = (Get-Date).AddMinutes($FallbackWaitMinutes) }
            if (($until - (Get-Date)).TotalHours -gt $MaxWaitHours) {
                Stop-Run ("The usage limit resets at {0:ddd d MMM HH:mm}, more than {1} hours from now. Run this script again after that." -f $until, $MaxWaitHours) 2
            }
            $waits++
            Wait-Until $until "Usage limit reached."
            continue
        }
        if ($suspect -and $all -match $BusyPattern) {
            $busy++
            if ($busy -gt 12) { Stop-Run "The service kept reporting that it is busy. Run this script again later." 2 }
            Wait-Until ((Get-Date).AddMinutes(5)) "The service is busy."
            continue
        }
        $tries++
        if ($tries -ge $MaxTries) {
            Stop-Run ("$id did not finish after $MaxTries runs. Read the newest files in logs/ and docs/plans/$id.md, " +
                "then continue in the Claude panel with prompts/U3.txt, or run this script again.") 4
        }
        Write-Note "$id is not finished yet - continuing the same session."
    }
    $mins = [math]::Round(((Get-Date) - $started).TotalMinutes)
    Add-Content -Path $Summary -Value ("| {0} | {1:yyyy-MM-dd HH:mm} | {2:yyyy-MM-dd HH:mm} | {3} | {4} | {5} |" -f $id, $started, (Get-Date), $mins, $runs, $waits)
    Write-Note "$id done in $mins min."
    if ($gates.ContainsKey($id)) {
        $g = $gates[$id]
        if (-not (Test-Path $g)) { Stop-Run "$id is done but $g is missing. Check the gate yourself (README_FIRST.txt, step 4), then run this script again." 5 }
        if (Select-String -Path $g -Pattern '^\W*FAIL' -Quiet) {
            Stop-Run "Gate check failed. Read $g, fix it in the Claude panel with prompts/U1.txt, then run this script again." 5
        }
        Write-Note "$g - every line is PASS."
    }
}

Write-Note "Finished: every prompt in this run is done."
Write-Host "Next: double-click run_app.bat, try the pages, and read logs/RUN_SUMMARY.md."
try { [console]::beep(880, 250); [console]::beep(1175, 350) } catch {}
Restore-Sleep
