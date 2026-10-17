<#
  Inicia el prototipo completo en este PC: base de datos, backend, frontend y la
  planta simulada. La primera vez además instala lo que falte.

  Uso (o doble clic en iniciar.bat):
    .\iniciar.ps1                 inicia todo
    .\iniciar.ps1 -Reiniciar      vuelve a cargar los datos de demostración desde cero
    .\iniciar.ps1 -SinPlanta      no inicia la planta simulada
    .\iniciar.ps1 -SinNavegador   no abre el navegador al final

  Para detener el prototipo basta con cerrar las ventanas que abre este script.
#>
param(
    [switch]$Reiniciar,
    [switch]$SinPlanta,
    [switch]$SinNavegador
)

$ErrorActionPreference = "Stop"
$raiz = $PSScriptRoot
$backend = Join-Path $raiz "backend"
$frontend = Join-Path $raiz "frontend"
$agente = Join-Path $raiz "agente_planta"
$python = Join-Path $backend ".venv\Scripts\python.exe"

function Paso([string]$texto) {
    Write-Host ""
    Write-Host "==> $texto" -ForegroundColor Cyan
}

function Fallar([string]$texto) {
    Write-Host ""
    Write-Host $texto -ForegroundColor Red
    exit 1
}

# "localhost" se prueba en IPv4 e IPv6: Vite, por ejemplo, escucha solo en ::1.
function PuertoAbierto([string]$equipo, [int]$puerto) {
    $direcciones = if ($equipo -eq "localhost") { @("127.0.0.1", "::1") } else { @($equipo) }
    foreach ($direccion in $direcciones) {
        $familia = if ($direccion.Contains(":")) { "InterNetworkV6" } else { "InterNetwork" }
        $cliente = New-Object System.Net.Sockets.TcpClient([System.Net.Sockets.AddressFamily]$familia)
        try {
            $intento = $cliente.BeginConnect($direccion, $puerto, $null, $null)
            if ($intento.AsyncWaitHandle.WaitOne(700)) {
                $cliente.EndConnect($intento)
                return $true
            }
        } catch {
            # Puerto cerrado en esta dirección: se prueba la siguiente.
        } finally {
            $cliente.Close()
        }
    }
    return $false
}

function EsperarPuerto([string]$equipo, [int]$puerto, [int]$segundos) {
    $limite = (Get-Date).AddSeconds($segundos)
    while ((Get-Date) -lt $limite) {
        if (PuertoAbierto $equipo $puerto) { return $true }
        Start-Sleep -Milliseconds 500
    }
    return $false
}

# Lee un archivo .env (CLAVE=valor) y devuelve un diccionario.
function LeerEnv([string]$ruta) {
    $valores = @{}
    foreach ($linea in Get-Content $ruta -Encoding UTF8) {
        $linea = $linea.Trim()
        if ($linea -eq "" -or $linea.StartsWith("#") -or -not $linea.Contains("=")) { continue }
        $partes = $linea.Split("=", 2)
        $valores[$partes[0].Trim()] = $partes[1].Trim()
    }
    return $valores
}

# Devuelve el comando de Python del sistema (py o python) si es 3.11 o superior.
function BuscarPython {
    $ErrorActionPreference = "Continue"
    foreach ($candidato in @(@("py", "-3"), @("python"))) {
        if (-not (Get-Command $candidato[0] -ErrorAction SilentlyContinue)) { continue }
        $argumentos = @($candidato | Select-Object -Skip 1) + @("-c", "import sys; print(sys.version_info >= (3, 11))")
        $respuesta = & $candidato[0] @argumentos 2>$null
        if ($LASTEXITCODE -eq 0 -and $respuesta -eq "True") { return $candidato }
    }
    return $null
}

# Lanza un programa que debe seguir encendido aunque se cierre la ventana que ejecutó este script.
# Con Start-Process el programa queda colgado de quien lo abrió: si esa consola se cierra, Windows
# lo termina de golpe. Creado a través de WMI no depende de nadie. Si WMI no está disponible
# (equipo con restricciones), se usa Start-Process igual.
function IniciarIndependiente([string]$programa, [string]$argumentos) {
    try {
        $inicio = New-CimInstance -ClassName Win32_ProcessStartup -ClientOnly -Property @{ ShowWindow = [uint16]0 }
        $resultado = Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{
            CommandLine = "`"$programa`" $argumentos"
            CurrentDirectory = (Split-Path $programa -Parent)
            ProcessStartupInformation = $inicio
        }
        if ($resultado.ReturnValue -eq 0) { return }
    } catch {
        # Sin WMI: se sigue con Start-Process.
    }
    Start-Process -FilePath $programa -ArgumentList $argumentos -WindowStyle Hidden
}

function Ejecutar([string]$descripcion, [scriptblock]$bloque) {
    & $bloque
    if ($LASTEXITCODE -ne 0) { Fallar "Falló: $descripcion. Revise el mensaje de arriba." }
}

# ---------------------------------------------------------------------------
Paso "Revisando lo necesario"
if (-not (Get-Command node -ErrorAction SilentlyContinue)) {
    Fallar "Falta Node.js 20.19 o superior. Descárguelo desde https://nodejs.org (versión LTS) y vuelva a ejecutar."
}
$versionNode = (& node -p "process.versions.node").Trim()
$partesNode = $versionNode.Split(".") | ForEach-Object { [int]$_ }
if ($partesNode[0] -lt 20 -or ($partesNode[0] -eq 20 -and $partesNode[1] -lt 19)) {
    Fallar "Node.js $versionNode es muy antiguo: se necesita 20.19 o superior (https://nodejs.org)."
}
Write-Host "Node.js $versionNode"

# ---------------------------------------------------------------------------
Paso "Backend: entorno de Python y librerías"
$marcaPython = Join-Path $backend ".venv\instalado.txt"
$requisitos = Join-Path $backend "requirements.txt"
# Un entorno copiado desde otro PC no funciona: se borra y se vuelve a crear.
if (Test-Path $python) {
    try { & $python -c "pass" 2>$null; $entornoSano = ($LASTEXITCODE -eq 0) } catch { $entornoSano = $false }
    if (-not $entornoSano) {
        Write-Host "El entorno de Python no funciona en este PC (¿se copió de otro?). Se vuelve a crear." -ForegroundColor Yellow
        Remove-Item (Join-Path $backend ".venv") -Recurse -Force
    }
}
if (-not (Test-Path $python)) {
    $sistema = BuscarPython
    if ($null -eq $sistema) {
        Fallar "Falta Python 3.11 o superior. Descárguelo desde https://www.python.org (marque 'Add python.exe to PATH') y vuelva a ejecutar."
    }
    Write-Host "Creando el entorno virtual (solo la primera vez)..."
    $argumentos = @($sistema | Select-Object -Skip 1) + @("-m", "venv", (Join-Path $backend ".venv"))
    Ejecutar "crear el entorno virtual" { & $sistema[0] @argumentos }
}
if (-not (Test-Path $marcaPython) -or (Get-Item $requisitos).LastWriteTime -gt (Get-Item $marcaPython).LastWriteTime) {
    Write-Host "Instalando librerías de Python (puede tardar unos minutos la primera vez)..."
    Ejecutar "instalar las librerías de Python" { & $python -m pip install --disable-pip-version-check -q -r $requisitos }
    Set-Content -Path $marcaPython -Value (Get-Date -Format s) -Encoding UTF8
} else {
    Write-Host "Librerías al día."
}

$archivoEnv = Join-Path $backend ".env"
if (-not (Test-Path $archivoEnv)) {
    Copy-Item (Join-Path $backend ".env.example") $archivoEnv
    Write-Host "Se creó backend\.env a partir del ejemplo: usa SQLite, sin instalar nada más." -ForegroundColor Yellow
}

# ---------------------------------------------------------------------------
Paso "Base de datos"
$config = LeerEnv $archivoEnv
$motor = if ($config.ContainsKey("DB_MOTOR")) { $config["DB_MOTOR"] } else { "sqlite" }
if ($motor -eq "postgresql") {
    $equipoDb = if ($config.ContainsKey("DB_HOST")) { $config["DB_HOST"] } else { "localhost" }
    $puertoDb = if ($config.ContainsKey("DB_PUERTO")) { [int]$config["DB_PUERTO"] } else { 5432 }
    if (-not (PuertoAbierto $equipoDb $puertoDb) -and $config.ContainsKey("PG_CARPETA_DATOS")) {
        # PostgreSQL propio del proyecto (no instalado como servicio de Windows): se enciende aquí.
        $datos = [Environment]::ExpandEnvironmentVariables($config["PG_CARPETA_DATOS"])
        $pgCtl = Get-ChildItem "C:\Program Files\PostgreSQL\*\bin\pg_ctl.exe" -ErrorAction SilentlyContinue |
            Sort-Object FullName -Descending | Select-Object -First 1
        if ($null -eq $pgCtl) { Fallar "No se encontró pg_ctl.exe en C:\Program Files\PostgreSQL." }
        if (-not (Test-Path (Join-Path $datos "PG_VERSION"))) {
            Fallar ("No existe la carpeta de datos de PostgreSQL: $datos`n" +
                "Revise PG_CARPETA_DATOS en backend\.env. Si la carpeta está dentro de AppData, muévala " +
                "fuera: los programas instalados desde la Microsoft Store desvían AppData a una carpeta propia.")
        }
        Write-Host "Encendiendo PostgreSQL en el puerto $puertoDb..."
        $registro = Join-Path (Split-Path $datos -Parent) "postgres.log"
        IniciarIndependiente $pgCtl.FullName "start -D `"$datos`" -l `"$registro`" -o `"-p $puertoDb`""
        # El puerto se abre antes de que PostgreSQL termine de arrancar, y después de un apagado brusco
        # primero se recupera: se espera a que acepte conexiones.
        $pgIsReady = Join-Path $pgCtl.DirectoryName "pg_isready.exe"
        $listo = $false
        $limite = (Get-Date).AddSeconds(90)
        do {
            & $pgIsReady -h $equipoDb -p $puertoDb -q
            if ($LASTEXITCODE -eq 0) { $listo = $true; break }
            Start-Sleep -Seconds 1
        } while ((Get-Date) -lt $limite)
        if (-not $listo) {
            Write-Host ""
            Write-Host "Últimas líneas de ${registro}:" -ForegroundColor Yellow
            Get-Content $registro -Tail 15 -ErrorAction SilentlyContinue | ForEach-Object { Write-Host "  $_" }
            Fallar "PostgreSQL no terminó de encender. La causa está en las líneas de arriba."
        }
    }
    if (-not (PuertoAbierto $equipoDb $puertoDb)) {
        Fallar ("No hay PostgreSQL en ${equipoDb}:${puertoDb}. Inicie el servicio de PostgreSQL, " +
            "o deje DB_MOTOR=sqlite en backend\.env para probar sin instalar nada.")
    }
    Write-Host "PostgreSQL en ${equipoDb}:${puertoDb}"
} else {
    Write-Host "SQLite (archivo local, sin servidor)"
}

Push-Location $backend
try {
    Ejecutar "crear o actualizar las tablas" { & $python manage.py migrate --noinput -v 0 }
    if ($Reiniciar) {
        Write-Host "Cargando datos de demostración desde cero..."
        Ejecutar "cargar los datos de demostración" { & $python manage.py poblar_demo --reiniciar }
    } else {
        Ejecutar "cargar los datos de demostración" { & $python manage.py poblar_demo --si-esta-vacia }
    }
} finally {
    Pop-Location
}

# ---------------------------------------------------------------------------
Paso "Frontend: librerías de Node"
$marcaNode = Join-Path $frontend "node_modules\.package-lock.json"
$bloqueo = Join-Path $frontend "package-lock.json"
if (-not (Test-Path $marcaNode) -or (Get-Item $bloqueo).LastWriteTime -gt (Get-Item $marcaNode).LastWriteTime) {
    Write-Host "Instalando librerías de Node (puede tardar unos minutos la primera vez)..."
    Push-Location $frontend
    try { Ejecutar "instalar las librerías de Node" { & npm install --no-audit --no-fund } } finally { Pop-Location }
} else {
    Write-Host "Librerías al día."
}

# ---------------------------------------------------------------------------
Paso "Iniciando el prototipo"
function AbrirVentana([string]$titulo, [string]$carpeta, [string]$comando) {
    Start-Process powershell -WorkingDirectory $carpeta -ArgumentList @(
        "-NoExit", "-Command", "`$host.UI.RawUI.WindowTitle = 'AZA - $titulo'; $comando"
    )
}

if (PuertoAbierto "127.0.0.1" 8000) {
    Write-Host "El backend ya estaba corriendo en el puerto 8000."
} else {
    AbrirVentana "backend" $backend ".\.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8000"
}
if (PuertoAbierto "localhost" 5173) {
    Write-Host "El frontend ya estaba corriendo en el puerto 5173."
} else {
    AbrirVentana "frontend" $frontend "npm run dev"
}

if (-not (EsperarPuerto "127.0.0.1" 8000 60)) { Fallar "El backend no respondió. Revise la ventana 'AZA - backend'." }
Write-Host "Backend listo:  http://127.0.0.1:8000/api/docs/"

if (-not $SinPlanta) {
    if (Test-Path (Join-Path $agente ".env")) {
        AbrirVentana "planta simulada" $agente "..\backend\.venv\Scripts\python.exe agente.py simular --intervalo 12"
        Write-Host "Planta simulada: envía un resultado cada 12 segundos."
    } else {
        Write-Host "La planta simulada no tiene credencial: ejecute .\iniciar.ps1 -Reiniciar una vez." -ForegroundColor Yellow
    }
}

if (-not (EsperarPuerto "localhost" 5173 60)) { Fallar "El frontend no respondió. Revise la ventana 'AZA - frontend'." }
Write-Host "Frontend listo: http://localhost:5173"
if (-not $SinNavegador) { Start-Process "http://localhost:5173" }

Write-Host ""
Write-Host "Cuentas de demostración:" -ForegroundColor Green
Write-Host "  Administrador  admin.aza       AzaDemo-Admin#2026"
Write-Host "  Supervisor     supervisor.aza  AzaDemo-Superv#2026"
Write-Host "  Operador       operador.aza    AzaDemo-Operador#2026"
Write-Host ""
Write-Host "Para detener el prototipo, cierre las ventanas 'AZA - ...'."
