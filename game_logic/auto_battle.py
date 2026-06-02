# -*- coding: utf-8 -*-
"""
自动战斗管理器 - 增强版
整合自动扫描和智能布放功能
无需模板图片，自动识别游戏内容
"""

import time
from typing import Optional, List, Dict
import logging

logger = logging.getLogger(__name__)


class AutoBattleManager:
    """自动战斗管理器 - 无需模板图片"""

    def __init__(
        self,
        config_manager,
        screenshot,
        controller,
        auto_scanner,
        smart_placement
    ):
        """
        初始化自动战斗管理器

        Args:
            config_manager: 配置管理器
            screenshot: 截图器
            controller: 控制器
            auto_scanner: 自动扫描器
            smart_placement: 智能布放引擎
        """
        self.config = config_manager
        self.screenshot = screenshot
        self.controller = controller
        self.auto_scanner = auto_scanner
        self.smart_placement = smart_placement

        # 状态变量
        self._running = False
        self._paused = False
        self._current_wave = 0
        self._placed_count = 0

        # 从配置获取参数
        self.check_interval = config_manager.get('game.check_interval', 0.5)
        self.auto_place = config_manager.get('auto_play.auto_place_turrets', True)
        self.auto_upgrade = config_manager.get('auto_play.auto_upgrade_turrets', True)
        self.auto_skill = config_manager.get('auto_play.auto_release_skills', True)
        self.auto_restart = config_manager.get('auto_play.auto_restart', True)

        logger.info("自动战斗管理器初始化完成")

    def get_screenshot(self):
        """获取当前截图"""
        time.sleep(self.config.get('game.screenshot_delay', 0.1))
        return self.screenshot.capture_screen()

    def set_running(self, running: bool) -> None:
        """设置运行状态"""
        self._running = running
        logger.info(f"自动战斗: {'启动' if running else '停止'}")

    def set_paused(self, paused: bool) -> None:
        """设置暂停状态"""
        self._paused = paused
        logger.info(f"自动战斗: {'暂停' if paused else '继续'}")

    def run_auto_battle_loop(self) -> None:
        """运行自动战斗循环"""
        self._running = True
        logger.info("自动战斗循环启动")

        while self._running:
            try:
                # 检查暂停
                if self._paused:
                    time.sleep(0.5)
                    continue

                # 获取截图
                screenshot = self.get_screenshot()
                if screenshot is None:
                    logger.warning("无法获取截图")
                    time.sleep(1)
                    continue

                # 自动扫描游戏状态
                game_state = self.auto_scanner.scan_game_state(screenshot)
                logger.debug(f"当前游戏状态: {game_state.value}")

                # 根据状态执行相应操作
                self._handle_game_state(game_state, screenshot)

                time.sleep(self.check_interval)

            except Exception as e:
                logger.error(f"战斗循环异常: {e}")
                time.sleep(1)

        logger.info("自动战斗循环结束")

    def _handle_game_state(self, game_state, screenshot) -> None:
        """根据游戏状态执行操作"""

        from core.auto_scanner import GameState

        if game_state == GameState.NOT_RUNNING:
            logger.info("游戏未运行，等待游戏启动...")
            time.sleep(2)

        elif game_state == GameState.MAIN_MENU:
            logger.info("主菜单界面，等待进入地图选择...")
            # 可以添加自动点击进入的逻辑

        elif game_state == GameState.MAP_SELECT:
            logger.info("地图选择界面，等待选择地图...")
            # 可以添加自动选择地图的逻辑

        elif game_state == GameState.PREPARING:
            logger.info("准备阶段，开始自动布放炮塔")
            self._handle_preparing_phase(screenshot)

        elif game_state == GameState.IN_BATTLE:
            logger.debug("战斗进行中")
            self._handle_in_battle(screenshot)

        elif game_state == GameState.RESULT_SCREEN:
            logger.info("结算界面，领取奖励")
            self._handle_result_screen(screenshot)

        elif game_state == GameState.UNKNOWN:
            logger.warning("无法识别游戏状态")

    def _handle_preparing_phase(self, screenshot) -> None:
        """处理准备阶段"""
        # 检查是否准备好开始
        is_ready, start_btn_pos = self.auto_scanner.is_game_ready_to_start(screenshot)

        if is_ready:
            # 扫描地图内容
            logger.info("扫描地图内容...")
            map_elements = self.auto_scanner.scan_map_content(screenshot)

            logger.info(f"检测到 {len(map_elements)} 个地图元素")

            # 计算最佳布放方案
            if self.auto_place and self._placed_count < 5:
                logger.info("计算最佳布放方案...")
                placements = self.smart_placement.calculate_best_placement(
                    map_elements,
                    strategy=self.smart_placement.PlacementStrategy.BALANCED
                )

                # 执行布放
                self._execute_placements(placements)

            # 点击开始按钮
            if start_btn_pos:
                logger.info(f"点击开始按钮: {start_btn_pos}")
                self.controller.click(*start_btn_pos)
                time.sleep(1)
                self._current_wave += 1

    def _handle_in_battle(self, screenshot) -> None:
        """处理战斗中状态"""
        # 扫描地图内容
        map_elements = self.auto_scanner.scan_map_content(screenshot)

        enemies = [e for e in map_elements if e.type == 'enemy']
        bosses = [e for e in map_elements if e.type == 'boss']

        # 检测Boss波次
        if bosses:
            logger.info(f"检测到 Boss！数量: {len(bosses)}")

        # 自动释放技能
        if self.auto_skill and len(enemies) > 5:
            logger.info(f"敌人数量: {len(enemies)}, 释放技能")
            self._release_skills()

        # 动态调整炮塔
        if self.auto_place and len(enemies) > 10:
            # 添加更多炮塔
            placements = self.smart_placement.calculate_best_placement(
                map_elements,
                strategy=self.smart_placement.PlacementStrategy.AGGRESSIVE
            )
            if placements:
                self._execute_placements(placements[:2])

    def _handle_result_screen(self, screenshot) -> None:
        """处理结算界面"""
        # 点击领取奖励
        h, w = screenshot.shape[:2] if screenshot is not None else (1080, 1920)

        # 尝试点击中央区域（通常有确认按钮）
        center_x, center_y = w // 2, h // 2
        self.controller.click(center_x, center_y)
        time.sleep(0.5)

        # 点击继续/下一波按钮
        next_btn_pos = (w - 150, h - 100)  # 右下角
        self.controller.click(*next_btn_pos)
        time.sleep(1)

        # 重置状态
        self._placed_count = 0

        if self.auto_restart:
            logger.info("准备开始下一轮")
        else:
            logger.info("自动重启已禁用，停止运行")
            self._running = False

    def _execute_placements(self, placements: List[Dict]) -> None:
        """执行炮塔布放"""
        from core.smart_placement import PlacementStrategy

        for placement in placements:
            turret_type = placement['turret_type']
            position = placement['position']
            reason = placement['reason']

            logger.info(f"放置炮塔: {turret_type} @ {position} ({reason})")

            # 选择炮塔类型（需要根据实际游戏调整）
            self._select_turret_type(turret_type)

            # 点击放置位置
            self.controller.click(*position)
            time.sleep(0.3)

            self._placed_count += 1

            # 限制每轮放置数量
            if self._placed_count >= 8:
                break

    def _select_turret_type(self, turret_type: str) -> None:
        """选择炮塔类型"""
        # 炮塔选择按钮位置（需要根据实际游戏调整）
        turret_buttons = {
            'laser': (100, 500),
            'missile': (160, 500),
            'flame': (220, 500),
            'lightning': (280, 500),
            'frost': (340, 500),
        }

        if turret_type in turret_buttons:
            pos = turret_buttons[turret_type]
            self.controller.click(*pos)
            time.sleep(0.2)

    def _release_skills(self) -> None:
        """释放技能"""
        # 技能按钮位置（需要根据实际游戏调整）
        skill_positions = [
            (100, 900),  # 技能1
            (160, 900),  # 技能2
            (220, 900),  # 技能3
            (280, 900),  # 技能4
        ]

        for pos in skill_positions:
            self.controller.click(*pos)
            time.sleep(0.3)

        logger.info("技能释放完成")

    def stop(self) -> None:
        """停止自动战斗"""
        self._running = False
        logger.info("自动战斗已停止")

    def get_status(self) -> Dict:
        """获取当前状态"""
        return {
            'running': self._running,
            'paused': self._paused,
            'current_wave': self._current_wave,
            'placed_count': self._placed_count,
        }