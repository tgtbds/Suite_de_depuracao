@echo off
chcp 65001 >nul
setlocal EnableDelayedExpansion

echo ============================================================================
echo   Suite de Depuracao v1.5.0 - Build PyInstaller + Instalador Inno Setup
echo ============================================================================

cd /d "%~dp0"

:: 1. Criar ou ativar .venv
if not exist ".venv\Scripts\python.exe" (
    echo [1/7] Criando ambiente virtual .venv...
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
    echo [1/7] Ambiente virtual .venv encontrado.
)

set "VENV_PYTHON=%~dp0.venv\Scripts\python.exe"
set "VENV_PYINSTALLER=%~dp0.venv\Scripts\pyinstaller.exe"

:: 2. Instalar requirements.txt
echo [2/7] Verificando e instalando dependencias de requirements.txt...
"%VENV_PYTHON%" -m pip install -r requirements.txt --quiet
if !errorlevel! neq 0 (
    echo [ERRO] Falha ao instalar dependencias do requirements.txt.
    exit /b 1
)

:: 3. Gerar icones em assets\icons\ e assets\icon.ico (multi-resolucao 16, 32, 48, 256)
echo [3/7] Garantindo icones em assets\icons\ e assets\icon.ico...
"%VENV_PYTHON%" -c "from src.ui.icon_generator import ensure_all_icons; ensure_all_icons()"
if !errorlevel! neq 0 (
    echo [ERRO] Falha ao gerar icones da aplicacao.
    exit /b 1
)

:: 4. Compilar com PyInstaller usando --noconsole --onedir --icon=assets/icon.ico
echo [4/7] Compilando executavel com PyInstaller (--noconsole --onedir --icon=assets/icon.ico)...
taskkill /F /IM SuiteDepuracao.exe >nul 2>&1
if exist "build\SuiteDepuracao" rmdir /s /q "build\SuiteDepuracao"
if exist "dist\SuiteDepuracao" rmdir /s /q "dist\SuiteDepuracao"

"%VENV_PYINSTALLER%" ^
    --noconfirm ^
    --clean ^
    --noconsole ^
    --onedir ^
    --name "SuiteDepuracao" ^
    --icon "assets\icon.ico" ^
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

:: 5. Copiar config/ (templates padrao), assets/ e tools/ para dist/SuiteDepuracao/
echo [5/7] Copiando config\, config_defaults\, assets\ e tools\ para dist\SuiteDepuracao\...
xcopy "config\*" "dist\SuiteDepuracao\config\" /E /I /Y >nul
xcopy "config\*" "dist\SuiteDepuracao\config_defaults\" /E /I /Y >nul
xcopy "assets\*" "dist\SuiteDepuracao\assets\" /E /I /Y >nul
xcopy "tools\*" "dist\SuiteDepuracao\tools\" /E /I /Y >nul

:: 6. Criar atalho .lnk na raiz do projeto
echo [6/7] Criando atalho SuiteDepuracao.lnk na raiz do projeto...
powershell -NoProfile -Command "$ws = New-Object -ComObject WScript.Shell; $s = $ws.CreateShortcut('%~dp0SuiteDepuracao.lnk'); $s.TargetPath = '%~dp0dist\SuiteDepuracao\SuiteDepuracao.exe'; $s.WorkingDirectory = '%~dp0dist\SuiteDepuracao'; $s.IconLocation = '%~dp0assets\icon.ico'; $s.Description = 'Suite de Depuracao Android (Dashboard + System Tray)'; $s.Save()"

:: 7. Compilar instalador Inno Setup (se ISCC.exe estiver disponivel)
echo [7/7] Verificando compilador Inno Setup (ISCC.exe)...
set "ISCC_EXE="
where iscc >nul 2>&1
if !errorlevel! equ 0 (
    for /f "delims=" %%I in ('where iscc') do set "ISCC_EXE=%%I"
)
if not defined ISCC_EXE (
    if exist "%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" set "ISCC_EXE=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
)
if not defined ISCC_EXE (
    if exist "%ProgramFiles%\Inno Setup 6\ISCC.exe" set "ISCC_EXE=%ProgramFiles%\Inno Setup 6\ISCC.exe"
)
if not defined ISCC_EXE (
    if exist "%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe" set "ISCC_EXE=%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe"
)

if defined ISCC_EXE (
    if exist "installer\SuiteDepuracao.iss" (
        echo [INFO] Compilando instalador com Inno Setup: "!ISCC_EXE!"
        "!ISCC_EXE!" "installer\SuiteDepuracao.iss"
    )
) else (
    echo [AVISO] ISCC.exe nao encontrado no PATH padrão. Pule ou execute ISCC manualmente.
)

if exist "dist\SuiteDepuracao\SuiteDepuracao.exe" (
    echo ============================================================================
    echo   BUILD CONCLUIDO COM SUCESSO!
    echo   Executavel: %~dp0dist\SuiteDepuracao\SuiteDepuracao.exe
    if exist "installer_output\Setup_SuiteDepuracao_v1.5.0.exe" (
        echo   Instalador: %~dp0installer_output\Setup_SuiteDepuracao_v1.5.0.exe
    )
    echo ============================================================================
    exit /b 0
) else (
    echo [ERRO] O executavel dist\SuiteDepuracao\SuiteDepuracao.exe nao foi encontrado!
    exit /b 1
)
