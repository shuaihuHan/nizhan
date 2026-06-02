@echo off
chcp 65001 >nul
:: ============================================
:: 逆战：未来 自动挂机工具 - 一键打包脚本
:: ============================================

echo ============================================
echo   逆战：未来 自动挂机工具 - 打包程序
echo ============================================
echo.

:: 检查Python
python --version >nul 2>&1
if errorlevel 1 (
    echo [错误] 未检测到 Python，请先安装 Python 3.11+
    echo 下载地址: https://www.python.org/downloads/
    pause
    exit /b 1
)

:: 获取Python路径
for /f "delims=" %%i in ('where python') do set PYTHON_PATH=%%i
echo [信息] Python路径: %PYTHON_PATH%

:: 创建虚拟环境（如果不存在）
if not exist "venv" (
    echo.
    echo [步骤 1/4] 创建虚拟环境...
    python -m venv venv
    if errorlevel 1 (
        echo [错误] 虚拟环境创建失败
        pause
        exit /b 1
    )
    echo [完成] 虚拟环境创建成功
)

:: 激活虚拟环境
echo.
echo [步骤 2/4] 安装依赖...
call venv\Scripts\activate.bat

:: 升级pip
python -m pip install --upgrade pip --quiet

:: 安装依赖
pip install -r requirements.txt --quiet
if errorlevel 1 (
    echo [错误] 依赖安装失败，请检查 requirements.txt
    pause
    exit /b 1
)
echo [完成] 依赖安装成功

:: 创建输出目录
if not exist "dist" mkdir dist

:: 打包
echo.
echo [步骤 3/4] 开始打包...
echo [提示] 打包过程可能需要几分钟，请耐心等待...
echo.

pyinstaller nz_auto_play.spec --clean
if errorlevel 1 (
    echo.
    echo [错误] 打包失败！
    pause
    exit /b 1
)

:: 复制模板目录到dist
echo.
echo [步骤 4/4] 复制资源文件...
if exist "templates" (
    xcopy /E /Q /Y "templates" "dist\templates\" >nul 2>&1
)
if exist "config" (
    xcopy /E /Q /Y "config" "dist\config\" >nul 2>&1
)
if exist "logs" (
    mkdir "dist\logs" >nul 2>&1
)

:: 复制配置文件
if exist "config\config.json" (
    copy /Y "config\config.json" "dist\" >nul 2>&1
)

echo.
echo ============================================
echo   打包完成！
echo ============================================
echo.
echo [完成] 可执行文件位于: dist\逆战自动挂机.exe
echo [完成] 可以将 dist 文件夹分享给其他电脑使用
echo.
echo [提示] 使用前请阅读 dist 目录下的使用说明.txt
echo.

:: 创建使用说明
(
echo ============================================
echo 逆战：未来 自动挂机工具
echo 使用说明
echo ============================================
echo.
echo 一、运行程序
echo    双击 "逆战自动挂机.exe" 启动程序
echo.
echo 二、首次使用
echo    1. 将游戏窗口调整为 1920x1080 或 窗口模式
echo    2. 确保游戏在屏幕可见区域
echo    3. 准备好游戏的模板截图（见下方）
echo.
echo 三、模板截图准备
echo    请将以下截图放入 templates 文件夹：
echo    - battle_start_btn.png   (开始战斗按钮)
echo    - turret_menu.png        (炮塔菜单)
echo    - turret_laser.png       (激光炮塔)
echo    - upgrade_btn.png        (升级按钮)
echo    - victory.png           (胜利界面)
echo    - defeat.png            (失败界面)
echo.
echo 四、配置文件
echo    编辑 config.json 修改参数：
echo    - click_delay: 点击延迟
echo    - random_offset_range: 随机偏移
echo    - auto_start: 自动开始
echo    - auto_place_turrets: 自动放塔
echo    - auto_upgrade_turrets: 自动升级
echo    - auto_release_skills: 自动技能
echo.
echo 五、注意事项
echo    - 请确保游戏窗口始终可见
echo    - 建议使用 1920x1080 分辨率
echo    - 本工具仅供学习交流使用
echo.
echo ============================================
) > "dist\使用说明.txt"

echo 按任意键退出...
pause >nul
