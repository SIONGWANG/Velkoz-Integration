@echo off
chcp 65001 >nul
setlocal enabledelayedexpansion
cd /d "%~dp0"

:: ============================================================
::  开发者工具 — 一键打包 Vel'Koz V1.24.12
::  生成 Vel'Koz_V1.24.12.zip 发布包
:: ============================================================

set "VERSION=1.24.12"
set "OUTPUT_NAME=Vel'Koz_V%VERSION%"
set "STAGE_DIR=_package_staging"

:: 检查内嵌 Python 是否就绪
if not exist "python\python.exe" (
    echo 错误：内嵌 Python 环境不存在。
    echo 请先运行 setup_embedded_python.bat 初始化环境。
    pause
    exit /b 1
)

:: 清理暂存目录
echo [1/4] 准备打包目录...
if exist "%STAGE_DIR%" rmdir /s /q "%STAGE_DIR%"
mkdir "%STAGE_DIR%\%OUTPUT_NAME%"

:: 复制核心代码
echo [2/4] 复制文件...
set "TARGET=%STAGE_DIR%\%OUTPUT_NAME%"

:: Python 源码（顶层全部 .py，避免新增模块漏打）
copy /y "*.py" "%TARGET%\" >nul

:: viewer 包（ImageDock 悬浮窗，进程内托管）
xcopy /y /e /i "viewer" "%TARGET%\viewer" >nul

:: 独立图片查看器（截图 / 原图 / 旋转镜像）
xcopy /y /e /i "image_viewer" "%TARGET%\image_viewer" >nul

:: 插件核心
xcopy /y /e /i "src" "%TARGET%\src" >nul

:: 配置文件
copy /y "categories_config.json" "%TARGET%\" >nul
copy /y "scan_rules.json" "%TARGET%\" >nul
xcopy /y /e /i "config" "%TARGET%\config" >nul

:: 本机运行状态不影响发布包，删除后再打包
for %%F in (ledger.db ledger.db-journal ledger.db-wal ledger.db-shm projects.json teams.json verifiers.json settings.json) do (
    if exist "%TARGET%\config\%%F" del /q "%TARGET%\config\%%F"
)

:: 文档
copy /y "CHANGELOG.md" "%TARGET%\" >nul
xcopy /y /e /i "docs" "%TARGET%\docs" >nul

:: 启动脚本
copy /y "启动.bat" "%TARGET%\" >nul
copy /y "启动_采集质检版.bat" "%TARGET%\" >nul
copy /y "setup_embedded_python.bat" "%TARGET%\" >nul
copy /y "修复网络限流.bat" "%TARGET%\" >nul
copy /y "requirements.txt" "%TARGET%\" >nul
copy /y "打包.bat" "%TARGET%\" >nul

:: 内嵌 Python 环境
echo [3/4] 复制内嵌 Python 环境...
xcopy /y /e /i "python" "%TARGET%\python" >nul
:: 删除编译缓存，减小体积并避免携带旧字节码
for /d /r "%TARGET%" %%D in (__pycache__) do @if exist "%%D" rd /s /q "%%D" 2>nul

:: 打包 ZIP
echo [4/4] 生成 ZIP 文件...
if exist "%OUTPUT_NAME%.zip" del "%OUTPUT_NAME%.zip"
:: 先用不含单引号的临时名压缩，避免 Vel'Koz 里的 ' 破坏 PowerShell 字符串
set "ZIP_TMP=%STAGE_DIR%.zip"
if exist "%ZIP_TMP%" del "%ZIP_TMP%"
powershell -Command "Compress-Archive -Path '%STAGE_DIR%\*' -DestinationPath '%ZIP_TMP%' -Force"
if exist "%ZIP_TMP%" move /y "%ZIP_TMP%" "%OUTPUT_NAME%.zip" >nul

:: 清理暂存目录
rmdir /s /q "%STAGE_DIR%"

:: 输出结果
echo.
if exist "%OUTPUT_NAME%.zip" (
    for %%A in ("%OUTPUT_NAME%.zip") do (
        echo  ========================================
        echo   打包完成！
        echo   文件: %OUTPUT_NAME%.zip
        echo   大小: %%~zA 字节
        echo  ========================================
    )
) else (
    echo  打包失败！请检查错误信息。
)
pause
