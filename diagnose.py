#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
游戏识别诊断工具
用于快速诊断游戏识别问题并生成修复建议
"""

import sys
import os
from pathlib import Path

# 添加项目路径
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

from core.debug_detector import diagnose_game_recognition, DebugDetector
from core.screenshot import get_screenshot
from core.config_manager import get_config_manager
import cv2
import logging

# 设置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def main():
    """主诊断函数"""
    print("\n" + "=" * 70)
    print("🔍 逆战：未来 - 游戏识别诊断工具")
    print("=" * 70)
    print()

    # 加载配置
    try:
        config = get_config_manager()
        logger.info("配置加载成功")
    except Exception as e:
        logger.error(f"配置加载失败: {e}")
        config = None

    print("选择诊断模式:")
    print("  [1] 分析当前屏幕 (推荐)")
    print("  [2] 分析指定截图文件")
    print("  [3] 自动修复建议")
    print("  [4] 查看颜色参数范围")
    print()

    try:
        choice = input("请选择 (1/2/3/4): ").strip()
    except EOFError:
        choice = '1'

    if choice == '1':
        # 分析当前屏幕
        print("\n📸 正在捕获屏幕...")
        diagnose_game_recognition(None, config)

    elif choice == '2':
        # 分析指定文件
        filepath = input("请输入截图文件路径: ").strip()
        if filepath:
            diagnose_game_recognition(filepath, config)
        else:
            print("❌ 文件路径不能为空")

    elif choice == '3':
        # 自动修复建议
        print_auto_fix_suggestions()

    elif choice == '4':
        # 颜色参数范围
        print_color_ranges()

    else:
        print("❌ 无效选择")

    print("\n✅ 诊断完成")
    print("调试图片已保存到 debug_screenshots/ 目录")
    print()


def print_auto_fix_suggestions():
    """打印自动修复建议"""
    print("\n" + "=" * 70)
    print("🔧 自动修复建议")
    print("=" * 70)

    print("""
如果游戏识别失败，请按以下步骤操作：

【第一步】诊断游戏界面
1. 运行选项 [1] 分析当前屏幕
2. 查看生成的debug_screenshots文件夹中的图片
3. 特别关注：
   - 主要颜色是什么？
   - 亮度如何？
   - 边缘密度高不高？

【第二步】调整颜色参数
根据诊断结果修改 core/auto_scanner.py：

  # 找到第237-240行，修改颜色范围
  lower_blue = np.array([90, 50, 50])    # 根据诊断结果调整
  upper_blue = np.array([130, 255, 255])

【第三步】常见情况修复

情况1: 蓝色UI占比低
  └─ 问题：游戏UI不是预期的蓝色
  └─ 解决：使用诊断工具分析，找到实际颜色
  └─ 修改：core/auto_scanner.py 第237-240行的HSV范围

情况2: 背景过亮/过暗
  └─ 问题：暗度检测不准确
  └─ 解决：调整dark_ratio阈值
  └─ 修改：core/game_detector.py 第245行

情况3: 边缘密度不合适
  └─ 问题：游戏画面边缘太多或太少
  └─ 解决：调整边缘检测的Canny参数
  └─ 修改：core/auto_scanner.py 第424行

【第四步】降低检测标准（应急方案���
修改 core/game_detector.py 第124行的判断逻辑：

  # 原始（严格）：
  if pass_count >= 3:  # 需要通过3个维度
      is_running = True

  # 改为（宽松）：
  if pass_count >= 2:  # 只需要通过2个维度
      is_running = True

  # 或者（非常宽松）：
  if pass_count >= 1:  # 只要通过1个维度
      is_running = True

⚠️  警告：过度降低标准可能导致误识别！
""")

    print("=" * 70 + "\n")


def print_color_ranges():
    """打印HSV颜色范围参考"""
    print("\n" + "=" * 70)
    print("🎨 HSV颜色范围参考")
    print("=" * 70)

    color_ranges = {
        '红色': ((0, 100, 100), (10, 255, 255)),
        '红色(暗)': ((160, 100, 100), (180, 255, 255)),
        '橙色': ((10, 120, 120), (30, 255, 255)),
        '黄色': ((20, 100, 100), (40, 255, 255)),
        '绿色': ((40, 100, 100), (80, 255, 255)),
        '青色': ((80, 50, 50), (100, 255, 255)),
        '蓝色': ((90, 50, 50), (130, 255, 255)),
        '紫色': ((130, 100, 100), (150, 255, 255)),
        '白色': ((0, 0, 200), (180, 50, 255)),
        '黑色': ((0, 0, 0), (180, 255, 50)),
        '灰色': ((0, 0, 50), (180, 50, 200)),
    }

    print("\n颜色范围表 (HSV格式):\n")
    print(f"{'颜色名':<15} {'下界(H,S,V)':<25} {'上界(H,S,V)':<25}")
    print("-" * 65)

    for color_name, (lower, upper) in color_ranges.items():
        lower_str = f"({lower[0]}, {lower[1]}, {lower[2]})"
        upper_str = f"({upper[0]}, {upper[1]}, {upper[2]})"
        print(f"{color_name:<15} {lower_str:<25} {upper_str:<25}")

    print("\n" + "=" * 70)
    print("\n💡 使用方法:")
    print("1. 使用诊断工具 [1] 找出游戏的主要颜色")
    print("2. 从上表找到对应的颜色范围")
    print("3. 将范围值复制到 core/auto_scanner.py")
    print("4. 重新运行程序测试")
    print()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n程序已停止")
        sys.exit(0)
    except Exception as e:
        logger.exception(f"诊断工具异常: {e}")
        input("\n按 Enter 键退出...")
        sys.exit(1)
