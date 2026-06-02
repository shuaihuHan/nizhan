#!/bin/bash
# ============================================
# 逆战：未来 自动挂机工具 - 一键打包脚本 (Linux/macOS)
# ============================================

echo "============================================"
echo "  逆战：未来 自动挂机工具 - 打包程序"
echo "============================================"
echo ""

# 检查Python
if ! command -v python3 &> /dev/null; then
    echo "[错误] 未检测到 Python，请先安装 Python 3.11+"
    echo "下载地址: https://www.python.org/downloads/"
    exit 1
fi

echo "[信息] Python版本: $(python3 --version)"

# 创建虚拟环境
if [ ! -d "venv" ]; then
    echo ""
    echo "[步骤 1/4] 创建虚拟环境..."
    python3 -m venv venv
    echo "[完成] 虚拟环境创建成功"
fi

# 激活虚拟环境
echo ""
echo "[步骤 2/4] 安装依赖..."
source venv/bin/activate

# 升级pip
pip install --upgrade pip --quiet

# 安装依赖
pip install -r requirements.txt --quiet
if [ $? -ne 0 ]; then
    echo "[错误] 依赖安装失败，请检查 requirements.txt"
    exit 1
fi
echo "[完成] 依赖安装成功"

# 创建输出目录
mkdir -p dist

# 打包
echo ""
echo "[步骤 3/4] 开始打包..."
echo "[提示] 打包过程可能需要几分钟，请耐心等待..."
echo ""

# macOS 需要特殊处理
if [[ "$OSTYPE" == "darwin"* ]]; then
    # macOS 上使用 pyinstaller
    pyinstaller nz_auto_play.spec --clean
else
    # Linux
    pyinstaller nz_auto_play.spec --clean
fi

if [ $? -ne 0 ]; then
    echo ""
    echo "[错误] 打包失败！"
    exit 1
fi

# 复制模板目录到dist
echo ""
echo "[步骤 4/4] 复制资源文件..."
if [ -d "templates" ]; then
    cp -r templates dist/
fi
if [ -d "config" ]; then
    cp -r config dist/
fi
mkdir -p dist/logs
cp config/config.json dist/ 2>/dev/null || true

echo ""
echo "============================================"
echo "  打包完成！"
echo "============================================"
echo ""
echo "[完成] 可执行文件位于: dist/nz_auto_play"
echo "[完成] 可以将 dist 文件夹分享给其他电脑使用"
echo ""
echo "提示: Linux/macOS 上需要安装依赖才能运行"
echo "      Windows 用户请使用 build.bat 打包"
