@echo off
chcp 65001 >nul
:: ============================================
:: 逆战：未来 自动挂机工具 - 初始化脚本
:: 检测并安装所需运行环境
:: ============================================

echo ============================================
echo   环境检测与初始化
echo ============================================
echo.

:: 检查管理员权限
net session >nul 2>&1
if %errorlevel%==0 (
    echo [信息] 管理员权限: 已获取
) else (
    echo [提示] 建议以管理员身份运行以获得最佳体验
)

:: 检查Python
echo.
echo [检查 1/3] 检测 Python...
python --version >nul 2>&1
if errorlevel 1 (
    echo [警告] 未检测到 Python 3
    echo.
    echo 正在打开 Python 下载页面...
    start https://www.python.org/downloads/
    echo.
    echo 请下载并安装 Python 3.11 或更高版本
    echo 安装时请勾选 "Add Python to PATH"
    pause
    exit /b 1
)

for /f "delims=" %%i in ('python --version') do set PYTHON_VERSION=%%i
echo [完成] %PYTHON_VERSION%

:: 检查pip
echo.
echo [检查 2/3] 检测 pip...
python -m pip --version >nul 2>&1
if errorlevel 1 (
    echo [警告] pip 未正确安装
    python -m ensurepip --upgrade
)
echo [完成] pip 已就绪

:: 检查OpenCV
echo.
echo [检查 3/3] 检测核心依赖...
python -c "import cv2; print(f'OpenCV: {cv2.__version__}')" 2>nul
if errorlevel 1 (
    echo [提示] 正在安装 OpenCV...
    pip install opencv-python --quiet
)

python -c "import numpy; print(f'NumPy: {numpy.__version__}')" 2>nul
if errorlevel 1 (
    echo [提示] 正在安装 NumPy...
    pip install numpy --quiet
)

echo.
echo ============================================
echo   环境检测完成
echo ============================================
echo.
echo [提示] 运行 build.bat 开始打包
echo [提示] 或直接运行 python main.py 启动程序
echo.

pause
