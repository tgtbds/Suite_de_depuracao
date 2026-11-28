@echo off
chcp 65001 >nul
setlocal EnableDelayedExpansion

echo ============================================================================
echo   Suite de Depuracao - Build e Empacotamento Portatil (PyInstaller)
echo ============================================================================

cd /d "%~dp0"

:: 1. Criar ou ativar .venv
if not exist ".venv\Scripts\python.exe" (
    echo [1/6] Criando ambiente virtual .venv...
    where py >nul 2>&1
    if !errorlevel! equ 0 (
        py -3 -m venv .venv
    ) else (
        python -m venv .venv
    )
    if !errorlevel! neq 0 (
        echo [ERRO] Falha ao criar o ambiente virtual .venv.
        exit /b 1
    )
) else (
    echo [1/6] Ambiente virtual .venv encontrado.
)

set "VENV_PYTHON=%~dp0.venv\Scripts\python.exe"
set "VENV_PYINSTALLER=%~dp0.venv\Scripts\pyinstaller.exe"

:: 2. Instalar requirements.txt
echo [2/6] Verificando e instalando dependencias de requirements.txt...
"%VENV_PYTHON%" -m pip install -r requirements.txt --quiet
if !errorlevel! neq 0 (
    echo [ERRO] Falha ao instalar dependencias do requirements.txt.
    exit /b 1
)

:: Garante que assets\icon.png exista antes do empacotamento
if not exist "assets\icon.png" (
    echo [INFO] Gerando icone padrao em assets\icon.png...
    "%VENV_PYTHON%" -c "from src.ui.tray_app import load_or_create_tray_icon; load_or_create_tray_icon()"
)

:: 3. Compilar com PyInstaller usando --noconsole --onedir e nome SuiteDepuracao
echo [3/6] Compilando executavel com PyInstaller (--noconsole --onedir)...
if exist "build\SuiteDepuracao" rmdir /s /q "build\SuiteDepuracao"
if exist "dist\SuiteDepuracao" rmdir /s /q "dist\SuiteDepuracao"

"%VENV_PYINSTALLER%" ^
    --noconfirm ^
    --clean ^
    --noconsole ^
    --onedir ^
    --name "SuiteDepuracao" ^
    --paths "src" ^
    --collect-all "customtkinter" ^
    --collect-all "pystray" ^
    --add-data "assets;assets" ^
    --add-data "config;config" ^
    "src\main.py"

if !errorlevel! neq 0 (
    echo [ERRO] Falha na compilacao do PyInstaller.
    exit /b 1
)

:: 4. Copiar config/, assets/ e tools/ para dist/SuiteDepuracao/
echo [4/6] Copiando config\, assets\ e tools\ para dist\SuiteDepuracao\...
xcopy "config\*" "dist\SuiteDepuracao\config\" /E /I /Y >nul
xcopy "assets\*" "dist\SuiteDepuracao\assets\" /E /I /Y >nul
xcopy "tools\*" "dist\SuiteDepuracao\tools\" /E /I /Y >nul

if not exist "dist\SuiteDepuracao\logs" mkdir "dist\SuiteDepuracao\logs"

:: 5. Criar atalho .lnk na raiz do projeto
echo [5/6] Criando atalho SuiteDepuracao.lnk na raiz do projeto...
powershell -NoProfile -Command "$ws = New-Object -ComObject WScript.Shell; $s = $ws.CreateShortcut('%~dp0SuiteDepuracao.lnk'); $s.TargetPath = '%~dp0dist\SuiteDepuracao\SuiteDepuracao.exe'; $s.WorkingDirectory = '%~dp0dist\SuiteDepuracao'; $s.Description = 'Suite de Depuracao Android (System Tray)'; $s.Save()"

:: 6. Validar executavel final
echo [6/6] Validando distribuicao portatil...
if exist "dist\SuiteDepuracao\SuiteDepuracao.exe" (
    echo ============================================================================
    echo   BUILD CONCLUIDO COM SUCESSO!
    echo   Executavel: %~dp0dist\SuiteDepuracao\SuiteDepuracao.exe
    echo ============================================================================
    exit /b 0
) else (
    echo [ERRO] O executavel dist\SuiteDepuracao\SuiteDepuracao.exe nao foi encontrado!
    exit /b 1
)
