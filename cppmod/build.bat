@echo off
rem Builds cppmod\DrunkenGoddessRefluxAP into mod\DrunkenGoddessRefluxAP\dlls\main.dll.
rem Needs Visual Studio 2022 with the C++ workload. No CMake and no UE4SS source build: the mod is
rem compiled against UE4SS's public headers (RE-UE4SS\) and lib\UE4SS.lib, which was generated from
rem the exports of the shipped UE4SS.dll (see gen_ue4ss_lib.bat).
setlocal
set ROOT=%~dp0
set OUT=%ROOT%build
if not exist "%OUT%" mkdir "%OUT%"

set "VSWHERE=%ProgramFiles(x86)%\Microsoft Visual Studio\Installer\vswhere.exe"
set VSDIR=
if exist "%VSWHERE%" for /f "usebackq delims=" %%i in (`"%VSWHERE%" -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath`) do set "VSDIR=%%i"
if "%VSDIR%"=="" if exist "%ProgramFiles%\Microsoft Visual Studio\2022\Community\VC\Auxiliary\Build\vcvars64.bat" set "VSDIR=%ProgramFiles%\Microsoft Visual Studio\2022\Community"
if "%VSDIR%"=="" echo Visual Studio 2022 with the C++ workload was not found & exit /b 1
echo using %VSDIR%
call "%VSDIR%\VC\Auxiliary\Build\vcvars64.bat" >nul || exit /b 1

set UE=%ROOT%RE-UE4SS
set INC=/I"%ROOT%DrunkenGoddessRefluxAP\stub" /I"%UE%\UE4SS\include" /I"%UE%\deps\first\String\include" /I"%UE%\deps\first\File\include" /I"%UE%\deps\first\Input\include" /I"%UE%\deps\first\Helpers\include" /I"%ROOT%third\imgui" /I"%ROOT%third"
set DEFS=/D_UNICODE /DUNICODE /D_WIN32_WINNT=0x0A00 /DWINVER=0x0A00 /DUE_GAME /DUE_BUILD_SHIPPING /DPLATFORM_WINDOWS /DIMGUI_IMPL_WIN32_DISABLE_GAMEPAD /D_DISABLE_CONSTEXPR_MUTEX_CONSTRUCTOR /DNOMINMAX /DWIN32_LEAN_AND_MEAN
set FLAGS=/nologo /std:c++latest /EHsc /MD /O2 /Zi /W3 /wd4005 /wd4251 /wd4068 /utf-8 /Zc:preprocessor /Zc:inline /Zc:strictStrings /Gy /MP
set SRC=%ROOT%DrunkenGoddessRefluxAP\dllmain.cpp %ROOT%DrunkenGoddessRefluxAP\ap_client.cpp %ROOT%DrunkenGoddessRefluxAP\websocket.cpp %ROOT%DrunkenGoddessRefluxAP\gui.cpp
set IMGUI=%ROOT%third\imgui\imgui.cpp %ROOT%third\imgui\imgui_draw.cpp %ROOT%third\imgui\imgui_tables.cpp %ROOT%third\imgui\imgui_widgets.cpp %ROOT%third\imgui\misc\cpp\imgui_stdlib.cpp

pushd "%OUT%"
cl %FLAGS% %DEFS% %INC% %SRC% %IMGUI% /LD /Fe"%OUT%\main.dll" /Fd"%OUT%\main.pdb" /link /DEBUG:FULL /OPT:REF /OPT:ICF "%ROOT%lib\UE4SS.lib" winhttp.lib user32.lib ole32.lib shell32.lib
set ERR=%ERRORLEVEL%
popd
if not "%ERR%"=="0" echo BUILD FAILED & exit /b %ERR%

if not exist "%ROOT%..\mod\DrunkenGoddessRefluxAP\dlls" mkdir "%ROOT%..\mod\DrunkenGoddessRefluxAP\dlls"
copy /y "%OUT%\main.dll" "%ROOT%..\mod\DrunkenGoddessRefluxAP\dlls\main.dll" >nul
copy /y "%OUT%\main.pdb" "%ROOT%..\mod\DrunkenGoddessRefluxAP\dlls\main.pdb" >nul
echo built mod\DrunkenGoddessRefluxAP\dlls\main.dll
