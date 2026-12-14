@echo off
rem Regenerates lib\UE4SS.lib from a UE4SS.dll (pass its path), for a new UE4SS release.
setlocal
if "%~1"=="" echo usage: gen_ue4ss_lib.bat path\to\ue4ss\UE4SS.dll & exit /b 1
for /f "usebackq tokens=*" %%i in (`"%ProgramFiles(x86)%\Microsoft Visual Studio\Installer\vswhere.exe" -latest -products * -property installationPath`) do set VSDIR=%%i
call "%VSDIR%\VC\Auxiliary\Build\vcvars64.bat" >nul || exit /b 1
set ROOT=%~dp0
dumpbin /nologo /exports "%~1" > "%TEMP%\ue4ss_exports.txt"
> "%ROOT%lib\UE4SS.def" echo LIBRARY UE4SS
>> "%ROOT%lib\UE4SS.def" echo EXPORTS
for /f "tokens=1-4" %%a in ('findstr /r /c:"^ *[0-9][0-9]* *[0-9A-F][0-9A-F]* *[0-9A-F][0-9A-F][0-9A-F][0-9A-F][0-9A-F][0-9A-F][0-9A-F][0-9A-F] " "%TEMP%\ue4ss_exports.txt"') do >> "%ROOT%lib\UE4SS.def" echo %%d
lib /nologo /def:"%ROOT%lib\UE4SS.def" /machine:x64 /out:"%ROOT%lib\UE4SS.lib"
echo wrote lib\UE4SS.lib
