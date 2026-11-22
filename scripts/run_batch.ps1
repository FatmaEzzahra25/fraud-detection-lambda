# P02 - Pipeline batch : HDFS + MR1 + MR2 (compte et type). Rejouable, n'ecrase jamais une sortie existante.
# Lancer depuis p02\ :   powershell -ExecutionPolicy Bypass -File scripts\run_batch.ps1
$ErrorActionPreference = "Continue"
Set-Location (Split-Path -Parent $PSScriptRoot)
New-Item -ItemType Directory -Force -Path logs | Out-Null

$NN      = "p02-namenode"
$AS_OF   = 500      # dernier step de la periode d'historique (train)
$WINDOW  = 24
$VERSION = "v1"
$MR1JAR  = "/mapreduce/mr1/target/p02-mr1.jar"
$MR2JAR  = "/mapreduce/mr2/target/p02-mr2.jar"

function HdfsExists($path) {
    docker exec $NN hdfs dfs -test -e $path 2>$null | Out-Null
    return ($LASTEXITCODE -eq 0)
}

function RunJob($label, $jar, $jobOpts, $inPath, $outPath) {
    if (HdfsExists $outPath) {
        Write-Host "[$label] $outPath existe deja : saute (aucun ecrasement)"
        return
    }
    Write-Host "[$label] demarrage..."
    $script:rc = 0
    $t = Measure-Command {
        docker exec $NN hadoop jar $jar @jobOpts $inPath $outPath 2>&1 |
            Tee-Object -FilePath ("logs\" + $label + ".log") | Out-Null
        $script:rc = $LASTEXITCODE
    }
    $sec = [math]::Round($t.TotalSeconds, 1)
    Add-Content -Path "logs\timings.csv" -Value ($label + "," + $sec)
    if ($script:rc -eq 0 -and (HdfsExists ($outPath + "/_SUCCESS"))) {
        Write-Host ("[$label] OK en " + $sec + " s")
    } else {
        Write-Host ("[$label] ECHEC (code " + $script:rc + ") : voir logs\" + $label + ".log")
        exit 1
    }
}

# 1. Historique -> HDFS
if (-not (HdfsExists "/p02/raw/history/train.csv")) {
    Write-Host "[hdfs] chargement de train.csv"
    docker exec $NN hdfs dfs -mkdir -p /p02/raw/history
    docker exec $NN hdfs dfs -put /input/train.csv /p02/raw/history/
}
docker exec $NN hdfs dfs -ls -h /p02/raw/history

# 2. MR1 : profils par compte, puis par type
RunJob "mr1_account" $MR1JAR @("-D","p02.min.step=1","-D","p02.max.step=$AS_OF","-D","mapreduce.job.reduces=2") "/p02/raw/history" "/p02/mr1"
RunJob "mr1_type"    $MR1JAR @("-D","p02.key.mode=type","-D","p02.min.step=1","-D","p02.max.step=$AS_OF","-D","mapreduce.job.reduces=1") "/p02/raw/history" "/p02/mr1_type"

# 3. MR2 : indicateurs strictement passes + vue batch gelee
$mr2 = @("-D","p02.as.of.step=$AS_OF","-D","p02.window=$WINDOW","-D","p02.view.version=$VERSION")
RunJob "mr2_account" $MR2JAR ($mr2 + @("-D","mapreduce.job.reduces=2")) "/p02/mr1/account_step"      "/p02/mr2"
RunJob "mr2_type"    $MR2JAR ($mr2 + @("-D","mapreduce.job.reduces=1")) "/p02/mr1_type/account_step" "/p02/mr2_type"

# 4. Preuves
Write-Host "`n=== Compteurs MR2 (comptes) ==="
docker exec $NN hdfs dfs -cat /p02/mr2/quality/counters.txt
Write-Host "`n=== Vue batch par type ==="
docker exec $NN hdfs dfs -cat "/p02/mr2_type/batch_view/part-r-*"
Write-Host "`n=== Durees (s) ==="
Get-Content logs\timings.csv
