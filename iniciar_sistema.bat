@echo off
:: Ir a la carpeta donde esta el archivo .bat
cd /d "%~dp0"

title Sistema de Gestion Dental
color 0B
echo ====================================================
echo      INICIANDO SISTEMA DE CLINICA DENTAL
echo ====================================================
echo.

:: 1. Intentar activar el entorno virtual (venv) si existe
if exist venv\Scripts\activate (
    echo [1/3] Activando entorno virtual...
    call venv\Scripts\activate
) else (
    echo [!] Aviso: No se encontro la carpeta 'venv'. Usando Python global.
)

:: 2. Abrir el navegador (esperamos un poco para que el servidor arranque)
echo [2/3] Preparando el navegador...
start http://127.0.0.1:8000/

:: 3. Iniciar el servidor
echo [3/3] Ejecutando motor del sistema...
echo.
echo ----------------------------------------------------
echo EL SISTEMA ESTA ACTIVO. NO CIERRE ESTA VENTANA.
echo ----------------------------------------------------
echo.

python dental_clinic/manage.py runserver

:: Si algo falla, la ventana no se cerrara sola
echo.
echo ----------------------------------------------------
echo ERROR: El sistema se ha detenido inesperadamente.
pause
