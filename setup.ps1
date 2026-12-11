<#
  HassadOpt - Workstream B one-time setup (Windows PowerShell)
  Run it from the repo folder:
      powershell -ExecutionPolicy Bypass -File .\setup.ps1
  Safe to run again: every step skips what is already done.
#>
$ErrorActionPreference = "Continue"
Set-Location -Path $PSScriptRoot

function Has($name) { return [bool](Get-Command $name -ErrorAction SilentlyContinue) }
function Step($msg) { Write-Host ""; Write-Host "== $msg ==" -ForegroundColor Cyan }
function Ok($msg)   { Write-Host "  [ok] $msg" -ForegroundColor Green }
function Warn($msg) { Write-Host "  [!]  $msg" -ForegroundColor Yellow }

# 1. Tools ---------------------------------------------------------------------
Step "1/6 Checking Git and Python"
if (Has "git") { Ok ("Git: " + (git --version)) }
else {
  Warn "Git is not installed. Install it with:  winget install --id Git.Git -e"
  Warn "then close and reopen PowerShell and run this script again."
  exit 1
}

$pyExe = $null; $pyArgs = @()
if (Has "py") {
  foreach ($v in @("3.12", "3.11", "3.13")) {
    $null = & py "-$v" -c "import sys" 2>&1
    if ($LASTEXITCODE -eq 0) { $pyExe = "py"; $pyArgs = @("-$v"); break }
  }
}
if (-not $pyExe -and (Has "python")) {
  $ver = (& python -c "import sys; print('%d.%d' % sys.version_info[:2])" 2>&1 | Out-String).Trim()
  if (@("3.11", "3.12", "3.13") -contains $ver) { $pyExe = "python" }
}
if (-not $pyExe) {
  Warn "Python 3.11, 3.12 or 3.13 not found. Install it with:  winget install --id Python.Python.3.12 -e"
  Warn "then close and reopen PowerShell and run this script again."
  exit 1
}
Ok ("Python: " + (& $pyExe @pyArgs --version 2>&1))

# 2. Virtual environment -------------------------------------------------------
Step "2/6 Creating the virtual environment (.venv)"
$venvPy = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
if (Test-Path $venvPy) { Ok ".venv already exists" }
else {
  & $pyExe @pyArgs -m venv .venv
  if (-not (Test-Path $venvPy)) { Warn "Could not create .venv - send the error above to Claude."; exit 1 }
  Ok ".venv created"
}

# 3. Packages ------------------------------------------------------------------
Step "3/6 Installing packages (OR-Tools, FastAPI, ...). This can take a few minutes."
& $venvPy -m pip install --upgrade pip --quiet
& $venvPy -m pip install -r requirements.txt
if ($LASTEXITCODE -ne 0) { Warn "pip install failed - copy the error above and send it to Claude."; exit 1 }
Ok "packages installed"

# 4. Check ---------------------------------------------------------------------
Step "4/6 Checking that the key libraries work"
& $venvPy -c "import ortools, fastapi, sqlalchemy, pydantic, jwt, httpx, yaml; from ortools.sat.python import cp_model; m = cp_model.CpModel(); x = m.NewIntVar(0, 10, 'x'); m.Maximize(x); s = cp_model.CpSolver(); s.Solve(m); print('  OR-Tools', ortools.__version__, '| FastAPI', fastapi.__version__, '| CP-SAT test: x =', s.Value(x))"
if ($LASTEXITCODE -ne 0) { Warn "Import check failed - send the error above to Claude."; exit 1 }
Ok "everything imports and the CP-SAT solver works"

# 5. Git -----------------------------------------------------------------------
Step "5/6 Git: first commit"
if (-not (Test-Path ".git")) { git init | Out-Null; Ok "git repository created" } else { Ok "git repository already exists" }

$st = (git status 2>&1 | Out-String)
if ($st -match "dubious ownership") {
  $p = (Resolve-Path .).Path -replace '\\', '/'
  Warn "Git says this folder has a different owner (it was created by another tool)."
  $ans = Read-Host "  Mark $p as safe for Git? (y/n)"
  if ($ans -eq "y") { git config --global --add safe.directory $p; Ok "folder marked as safe" }
  else { Warn "Stopped. Git commands will not work in this folder until it is marked safe."; exit 1 }
}

$email = (git config user.email)
if (-not $email) {
  Warn "Git does not know who you are yet. Run these two lines once, then run this script again:"
  Write-Host '      git config --global user.name  "Your Name"'
  Write-Host '      git config --global user.email "you@example.com"'
  exit 1
}
git add -A
git diff --cached --quiet
if ($LASTEXITCODE -ne 0) { git commit -m "chore: repo skeleton (Workstream B setup)" | Out-Null; Ok "first commit done" }
else { Ok "nothing new to commit" }
git branch -M main

# 6. GitHub --------------------------------------------------------------------
Step "6/6 GitHub"
if ((git remote) -contains "origin") {
  git push -u origin main
  if ($LASTEXITCODE -eq 0) { Ok "pushed to origin/main" } else { Warn "push failed - see the message above." }
}
elseif (Has "gh") {
  $null = & gh auth status 2>&1
  if ($LASTEXITCODE -eq 0) {
    $ans = Read-Host "  Create a PRIVATE GitHub repo named 'hassadopt' on your account and push to it? (y/n)"
    if ($ans -eq "y") {
      gh repo create hassadopt --private --source . --remote origin --push
      if ($LASTEXITCODE -eq 0) { Ok ("GitHub repo ready: " + (gh repo view --json url -q .url)) }
      else { Warn "gh repo create failed - see the message above." }
    }
    else { Warn "Skipped. Later you can run:  gh repo create hassadopt --private --source . --remote origin --push" }
  }
  else { Warn "GitHub CLI is installed but not logged in. Run:  gh auth login   then run this script again." }
}
else {
  Warn "GitHub CLI (gh) not found. Two options:"
  Write-Host "   a) winget install --id GitHub.cli -e   then   gh auth login   then run this script again"
  Write-Host "   b) create an EMPTY private repo named hassadopt on github.com, then run:"
  Write-Host "        git remote add origin https://github.com/<your-username>/hassadopt.git"
  Write-Host "        git push -u origin main"
}

Step "Done"
Write-Host "  - In VS Code: File > Open Folder > hassadopt, then pick the .venv Python interpreter."
Write-Host "  - Invite Person A on GitHub: repo Settings > Collaborators."
Write-Host "  - Tell Claude it worked, and we start Step 2 (scenario generator)."
