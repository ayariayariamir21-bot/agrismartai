# Génère un keystore Android de signature Release (hors Git) et key.properties pour Google Play.
$ErrorActionPreference = "Stop"

$ProjectRoot = Split-Path -Parent $PSScriptRoot
$AndroidDir = Join-Path $ProjectRoot "mobile\flutter\android"
$AppDir = Join-Path $AndroidDir "app"
$KeystorePath = Join-Path $AppDir "upload-keystore.jks"
$KeyPropsPath = Join-Path $AndroidDir "key.properties"

$KeytoolCandidates = @(
    "C:\Program Files\Eclipse Adoptium\jdk-17.0.19.10-hotspot\bin\keytool.exe",
    "C:\Program Files\Android\Android Studio\jbr\bin\keytool.exe"
)
$Keytool = $null
foreach ($c in $KeytoolCandidates) {
    if (Test-Path $c) { $Keytool = $c; break }
}
if (-not $Keytool) {
    $cmd = Get-Command keytool -ErrorAction SilentlyContinue
    if ($cmd) { $Keytool = $cmd.Source }
}
if (-not $Keytool) {
    Write-Error "keytool.exe introuvable. Installez JDK 17 ou Android Studio."
}

if (Test-Path $KeystorePath) {
    Write-Warning "Le keystore existe déjà : $KeystorePath (aucun écrasement effectué)."
    exit 0
}

Write-Host "=== Création du Keystore Release AgriSmart AI (com.agrismart.olive) ===" -ForegroundColor Green
$SecurePass = Read-Host "Choisissez un mot de passe fort (min. 8 caractères)" -AsSecureString
$Bstr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($SecurePass)
try {
    $PlainPass = [Runtime.InteropServices.Marshal]::PtrToStringAuto($Bstr)
    if ($PlainPass.Length -lt 8) {
        Write-Error "Le mot de passe doit contenir au moins 8 caractères."
    }

    & $Keytool -genkeypair -v `
        -keystore $KeystorePath `
        -storetype JKS `
        -keyalg RSA `
        -keysize 2048 `
        -validity 10000 `
        -alias "agrismart-upload" `
        -storepass $PlainPass `
        -keypass $PlainPass `
        -dname "CN=AgriSmart AI, OU=Mobile, O=AgriSmart, L=Tunis, ST=Tunis, C=TN"

    if ($LASTEXITCODE -ne 0) {
        Write-Error "Échec de keytool (code $LASTEXITCODE)."
    }

    $PropsContent = @(
        "storePassword=$PlainPass",
        "keyPassword=$PlainPass",
        "keyAlias=agrismart-upload",
        "storeFile=upload-keystore.jks"
    ) -join "`n"
    Set-Content -Path $KeyPropsPath -Value $PropsContent -Encoding UTF8 -NoNewline

    Write-Host "OK : Keystore créé dans $KeystorePath" -ForegroundColor Green
    Write-Host "OK : Configuration écrite dans $KeyPropsPath (ignorée par Git)" -ForegroundColor Green
    Write-Host "IMPORTANT : Sauvegardez upload-keystore.jks et son mot de passe dans un coffre-fort hors-ligne !" -ForegroundColor Yellow
} finally {
    [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($Bstr)
}
