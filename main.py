3# -*- coding: utf-8 -*-
"""
主程序入口 - 自动扫描版 v4.1
无需模板图片，自动识别游戏内容
多维度交叉验证游戏是否真实存在并打开
"""

import sys
import logging
import os
from pathlib import Path

# 添加项目根目录到路径
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

from core import (
    ConfigManager,
    get_config_manager,
    get_screenshot,
    get_controller,
    get_auto_scanner,
    get_smart_placement_engine,
    get_window_manager,
    get_game_detector,
    GameState
)
from game_logic.auto_battle import AutoBattleManager


def setup_logging(config: ConfigManager) -> logging.Logger:
    """设置日志系统"""
    log_level = config.get('log.level', 'INFO')
    log_format = config.get('log.format', '%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    file_enabled = config.get('log.file_enabled', True)
    log_file = config.get('log.file_path', 'logs/app.log')

    logger = logging.getLogger('nz_auto_play')
    logger.setLevel(getattr(logging, log_level, logging.INFO))
    logger.handlers.clear()

    # 控制台处理器
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(logging.Formatter(log_format))
    logger.addHandler(console_handler)

    # 文件处理器
    if file_enabled:
        log_path = Path(log_file)
        log_path.parent.mkdir(parents=True, exist_ok=True)
        file_handler = logging.FileHandler(log_path, encoding='utf-8', mode='a')
        file_handler.setLevel(logging.DEBUG)
        file_handler.setFormatter(logging.Formatter(log_format))
        logger.addHandler(file_handler)

    return logger


def check_dependencies() -> bool:
    """检查依赖"""
    missing_deps = []

    required = {'cv2': 'opencv-python', 'numpy': 'numpy'}
    for module, name in required.items():
        try:
            __import__(module)
        except ImportError:
            missing_deps.append(name)

    if missing_deps:
        print(f"错误: 缺少必需的依赖包: {', '.join(missing_deps)}")
        print("请运行: pip install -r requirements.txt")
        return False

    return True


def main():
    """主函数"""
    print("=" * 60)
    print("逆战：未来 - 自动挂机工具 v4.1")
    print("自动扫描版 - 多维度游戏检测")
    print("=" * 60)
    print()
    print("功能特点:")
    print("  ✅ 多维度交叉验证游戏状态")
    print("  ✅ 自动识别游戏界面")
    print("  ✅ 自动检测游戏状态")
    print("  ✅ 自动扫描地图内容")
    print("  ✅ 智能计算最佳布放")
    print("  ✅ 无需手动制作模板")
    print()

    # 检查依赖
    if not check_dependencies():
        input("\n按 Enter 键退出...")
        sys.exit(1)

    # 加载配置
    config = get_config_manager()
    logger = setup_logging(config)
    logger.info("程序启动 - 自动扫描模式 v4.1")

    try:
        # 初始化核心模块
        logger.info("初始化核心模块...")
        screenshot = get_screenshot(config)
        controller = get_controller(config)

        # 初始化窗口管理器
        logger.info("初始化窗口管理器...")
        window_manager = get_window_manager(config)

        # 初始化游戏检测器（多维度交叉验证）
        logger.info("初始化游戏检测器...")
        game_detector = get_game_detector(
            window_manager=window_manager,
            screenshot=screenshot,
            config_manager=config
        )

        # ===== 多维度游戏检测 =====
        print()
        print("=" * 60)
        print("正在检测游戏是否运行...")
        print("=" * 60)

        detection = game_detector.detect(force=True)

        # 打印检测结果详情
        print(f"\n  检测结果: {'✅ 游戏运行中' if detection.is_running else '❌ 游戏未运行'}")
        print(f"  置信度: {detection.confidence:.0%}")
        print(f"  判断依据: {detection.method}")
        print(f"  维度详情:")
        for dim, ok in detection.details.items():
            label = {
                'process': '进程检测',
                'window': '窗口检测',
                'image': '图像指纹',
                'title': '标题匹配'
            }.get(dim, dim)
            status = '✅ 通过' if ok else '❌ 未通过'
            print(f"    - {label}: {status}")

        if detection.window_title:
            print(f"  窗口标题: {detection.window_title}")
        if detection.pid:
            print(f"  进程PID: {detection.pid}")
        if detection.window_size != (0, 0):
            print(f"  窗口大小: {detection.window_size[0]}x{detection.window_size[1]}")

        if not detection.is_running:
            print()
            print("=" * 60)
            print("⚠️  未检测到游戏正在运行！")
            print("=" * 60)
            print()
            print("可能的原因:")
            print("  1. 游戏尚未启动")
            print("  2. 游戏进程名不在检测列表中")
            print("  3. 游戏窗口标题不匹配")
            print()
            print("请选择操作:")
            print("  [1] 等待游戏启动（自动检测）")
            print("  [2] 强制继续（跳过检测）")
            print("  [3] 退出程序")
            print()

            try:
                choice = input("请输入选项 (1/2/3): ").strip()

                if choice == '1':
                    print(f"\n正在等待游戏启动（最多60秒）...")
                    print("检测间隔: 3秒")
                    found = game_detector.wait_for_game(
                        timeout=60.0,
                        check_interval=3.0,
                        callback=lambda r: print(
                            f"  检测中... 置信度={r.confidence:.0%}, "
                            f"运行={'是' if r.is_running else '否'}"
                        )
                    )
                    if found:
                        print("\n✅ 游戏已启动！继续初始化...")
                        detection = game_detector.detect(force=True)
                    else:
                        print("\n❌ 等待超时，游戏未启动")
                        input("\n按 Enter 键退出...")
                        sys.exit(0)

                elif choice == '2':
                    print("\n⚠️ 跳过游戏检测，强制继续...")
                    logger.warning("用户跳过游戏检测，强制继续运行")

                elif choice == '3':
                    print("\n程序退出")
                    sys.exit(0)

                else:
                    print("\n无效选项，默认等待游戏启动...")
                    found = game_detector.wait_for_game(timeout=30.0)
                    if not found:
                        print("游戏未启动，程序退出")
                        sys.exit(0)

            except EOFError:
                # 非交互模式（如打包后的GUI模式），直接等待
                print("\n非交互模式，等待游戏启动...")
                found = game_detector.wait_for_game(timeout=30.0)
                if not found:
                    logger.warning("游戏检测超时，尝试继续运行")
        else:
            print()
            print("✅ 游戏检测通过，继续初始化...")

        # 初始化自动扫描器
        logger.info("初始化自动扫描器...")
        auto_scanner = get_auto_scanner(config)

        # 初始化智能布放引擎
        logger.info("初始化智能布放引擎...")
        smart_placement = get_smart_placement_engine(config)

        # 创建自动战斗管理器
        logger.info("创建自动战斗管理器...")
        battle_manager = AutoBattleManager(
            config_manager=config,
            screenshot=screenshot,
            controller=controller,
            auto_scanner=auto_scanner,
            smart_placement=smart_placement
        )

        logger.info("初始化完成！")
        print()
        print("=" * 60)
        print("系统就绪，正在检测游戏...")
        print("=" * 60)

        # 测试扫描功能
        test_scan = True
        if test_scan:
            print("\n[测试] 正在扫描屏幕...")
            test_img = screenshot.capture_screen()
            if test_img is not None:
                state = auto_scanner.scan_game_state(test_img)
                print(f"  检测结果: {state.value}")

                if state != GameState.NOT_RUNNING:
                    elements = auto_scanner.scan_map_content(test_img)
                    print(f"  地图元素: {len(elements)} 个")

                    for elem in elements[:5]:
                        print(f"    - {elem.type} @ {elem.position}")
                else:
                    print("  提示: 请确保游戏窗口在屏幕可见区域")

        print()
        print("=" * 60)
        print("准备开始自动战斗...")
        print("按 Ctrl+C 可随时停止")
        print("=" * 60)

        # 运行自动战斗循环
        battle_manager.set_running(True)
        battle_manager.run_auto_battle_loop()

    except KeyboardInterrupt:
        logger.info("用户中断程序")
        print("\n程序已停止")
    except Exception as e:
        logger.exception(f"程序异常: {e}")
        print(f"\n错误: {e}")
        input("\n按 Enter 键退出...")
    finally:
        logger.info("程序结束")


if __name__ == "__main__":
    main()