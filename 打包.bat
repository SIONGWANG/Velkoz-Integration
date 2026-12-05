@echo off
chcp 65001 >nul
setlocal enabledelayedexpansion
cd /d "%~dp0"

:: ============================================================
::  开发者工具 — 一键打包 Vel'Koz V1.26.2
::  生成 Vel'Koz_V1.26.2.zip 发布包
:: ============================================================

set "VERSION=1.26.2"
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

:: Python 源码
copy /y "app.py" "%TARGET%\" >nul
copy /y "css_styles.py" "%TARGET%\" >nul
copy /y "data_mixin.py" "%TARGET%\" >nul
copy /y "settings_mixin.py" "%TARGET%\" >nul
copy /y "export_mixin.py" "%TARGET%\" >nul
copy /y "zone_a.py" "%TARGET%\" >nul
copy /y "zone_b.py" "%TARGET%\" >nul
copy /y "zone_c.py" "%TARGET%\" >nul
copy /y "disk_io.py" "%TARGET%\" >nul
copy /y "utils.py" "%TARGET%\" >nul
copy /y "export_utils.py" "%TARGET%\" >nul
copy /y "easter_eggs.py" "%TARGET%\" >nul
copy /y "batch_mixin.py" "%TARGET%\" >nul
copy /y "ledger.py" "%TARGET%\" >nul
copy /y "delivery.py" "%TARGET%\" >nul
copy /y "image_cache.py" "%TARGET%\" >nul
copy /y "search_service.py" "%TARGET%\" >nul
copy /y "excel_importer.py" "%TARGET%\" >nul
copy /y "identity.py" "%TARGET%\" >nul
copy /y "teams.py" "%TARGET%\" >nul
copy /y "ui_theme.py" "%TARGET%\" >nul

:: viewer 包（ImageDock 悬浮窗，进程内托管）
xcopy /y /e /i "viewer" "%TARGET%\viewer" >nul
:: 独立图片查看器（截图/原图）
xcopy /y /e /i "image_viewer" "%TARGET%\image_viewer" >nul

:: 配置文件
copy /y "categories_config.json" "%TARGET%\" >nul
copy /y "scan_rules.json" "%TARGET%\" >nul
xcopy /y /e /i "config" "%TARGET%\config" >nul
:: Streamlit 主题配置（统一主色，避免表格进度条显示默认红色）
if not exist "%TARGET%\.streamlit" mkdir "%TARGET%\.streamlit"
copy /y ".streamlit\config.toml" "%TARGET%\.streamlit\config.toml" >nul
:: 本地索引/机器配置不进入发布包
if exist "%TARGET%\config\ledger.db" del /q "%TARGET%\config\ledger.db"
if exist "%TARGET%\config\ledger.db-journal" del /q "%TARGET%\config\ledger.db-journal"
if exist "%TARGET%\config\ledger.db-wal" del /q "%TARGET%\config\ledger.db-wal"
if exist "%TARGET%\config\ledger.db-shm" del /q "%TARGET%\config\ledger.db-shm"
if exist "%TARGET%\config\teams.json" del /q "%TARGET%\config\teams.json"
if exist "%TARGET%\config\verifiers.json" del /q "%TARGET%\config\verifiers.json"

:: 启动脚本
copy /y "启动.bat" "%TARGET%\" >nul
copy /y "setup_embedded_python.bat" "%TARGET%\" >nul
copy /y "requirements.txt" "%TARGET%\" >nul

:: 内嵌 Python 环境
echo [3/4] 复制内嵌 Python 环境...
xcopy /y /e /i "python" "%TARGET%\python" >nul
:: 删除 pip 缓存以减小体积
if exist "%TARGET%\python\Scripts" (
    for %%f in ("%TARGET%\python\Scripts\pip*.exe") do (
        rem 保留 pip 相关文件
    )
)
if exist "%TARGET%\python\Lib\site-packages\pip" (
    rem 保留 pip（用户可能需要安装额外依赖）
)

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
