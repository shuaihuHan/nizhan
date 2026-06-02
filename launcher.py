#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
启动器 - 一键启动程序
自动检测并安装依赖
"""

import sys
import subprocess
import os
from pathlib import Path


def check_and_install_requirements():
    """检查并安装依赖"""
    required = ['cv2', 'numpy']
    missing = []

    for module in required:
        try:
            __import__(module)
        except ImportError:
            missing.append(module)

    if missing:
        print(f"[提示] 正在安装缺失的依赖: {', '.join(missing)}")
        try:
            subprocess.check_call([sys.executable, '-m', 'pip', 'install', '-r', 'requirements.txt'])
            print("[完成] 依赖安装成功")
            return True
        except Exception as e:
            print(f"[错误] 依赖安装失败: {e}")
            return False

    return True


def main():
    """主函数"""
    print("=" * 50)
    print("  逆战：未来 自动挂机工具")
    print("=" * 50)
    print()

    # 检查依赖
    if not check_and_install_requirements():
        input("\n按 Enter 键退出...")
        sys.exit(1)

    # 导入主程序
    try:
        from main import main as run_main
        run_main()
    except ImportError as e:
        print(f"[错误] 导入主程序失败: {e}")
        print("\n请确保在项目根目录运行此脚本")
        input("\n按 Enter 键退出...")
        sys.exit(1)


if __name__ == "__main__":
    main()
