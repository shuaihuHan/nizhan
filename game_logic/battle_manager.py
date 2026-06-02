# -*- coding: utf-8 -*-
"""
战斗管理模块
负责游戏战斗流程的控制
"""

import time
from typing import Optional, Tuple, Callable
from enum import Enum
import logging

logger = logging.getLogger(__name__)


class BattleState(Enum):
    """战斗状态枚举"""
    IDLE = "idle"                     # 空闲
    WAITING_START = "waiting_start"   # 等待开始
    IN_PROGRESS = "in_progress"       # 进行中
    ENDED = "ended"                    # 已结束
    PAUSED = "paused"                 # 暂停


class BattleManager:
    """战斗管理器"""

    def __init__(
        self,
        config: 'ConfigManager' = None,
        controller: 'Controller' = None,
        recognizer: 'ImageRecognizer' = None,
        screenshot: 'Screenshot' = None,
        turret_manager: 'TurretManager' = None,
        skill_manager: 'SkillManager' = None,
        # 支持旧的参数名
        config_manager=None,
        **kwargs
    ):
        """
        初始化战斗管理器

        Args:
            config: 配置管理器
            controller: 控制器
            recognizer: 图像识别器
            screenshot: 截图器
            turret_manager: 炮塔管理器
            skill_manager: 技能管理器
        """
        # 兼容旧参数名
        if config_manager is not None and config is None:
            config = config_manager

        self.config = config
        self.controller = controller
        self.recognizer = recognizer
        self.screenshot = screenshot
        self.turret_manager = turret_manager
        self.skill_manager = skill_manager

        # 从配置获取参数
        cfg = self.config
        self.auto_start = cfg.get('auto_play.auto_start', True) if cfg else True
        self.auto_place_turrets = cfg.get('auto_play.auto_place_turrets', True) if cfg else True
        self.auto_upgrade_turrets = cfg.get('auto_play.auto_upgrade_turrets', True) if cfg else True
        self.auto_release_skills = cfg.get('auto_play.auto_release_skills', True) if cfg else True
        self.auto_restart = cfg.get('auto_play.auto_restart', True) if cfg else True
        self.max_rounds = cfg.get('auto_play.max_rounds', 0) if cfg else 0
        self.check_interval = cfg.get('auto_play.check_battle_end_interval', 2.0) if cfg else 2.0

        # 战斗状态
        self.state = BattleState.IDLE
        self.current_round = 0
        self.total_rounds_completed = 0

        # 回调函数
        self.on_battle_start: Optional[Callable] = None
        self.on_battle_end: Optional[Callable] = None
        self.on_round_complete: Optional[Callable] = None

        # 控制标志
        self._running = False
        self._paused = False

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
        self.state = BattleState.PAUSED if paused else BattleState.IN_PROGRESS
        logger.info(f"自动战斗: {'暂停' if paused else '继续'}")

    def is_battle_screen(self) -> bool:
        """检查是否在战斗界面"""
        screenshot = self.get_screenshot()
        if screenshot is None:
            return False

        # 查找战斗界面特征元素
        battle_indicators = [
            'battle_start_btn.png',
            'wave_indicator.png',
            'turret_menu.png',
        ]

        for template in battle_indicators:
            if self.recognizer.is_template_visible(screenshot, template):
                return True

        return False

    def is_in_battle(self) -> bool:
        """检查是否在战斗中"""
        screenshot = self.get_screenshot()
        if screenshot is None:
            return False

        # 检查战斗进行中的标志
        in_battle_indicators = [
            'enemy_spawning.png',
            'health_bar.png',
        ]

        for template in in_battle_indicators:
            if self.recognizer.is_template_visible(screenshot, template):
                return True

        # 如果有炮塔菜单但没有开始按钮，说明在战斗中
        turret_menu = self.recognizer.find_template(screenshot, 'turret_menu.png')
        start_btn = self.recognizer.find_template(screenshot, 'battle_start_btn.png')

        return turret_menu is not None and start_btn is None

    def is_battle_ended(self) -> bool:
        """检查战斗是否结束"""
        screenshot = self.get_screenshot()
        if screenshot is None:
            return False

        # 检查结算界面
        end_indicators = [
            'victory.png',
            'defeat.png',
            'reward_claim.png',
            'next_wave_btn.png',
        ]

        for template in end_indicators:
            if self.recognizer.is_template_visible(screenshot, template):
                return True

        return False

    def is_game_over(self) -> bool:
        """检查是否游戏结束（需要返回主界面）"""
        screenshot = self.get_screenshot()
        if screenshot is None:
            return False

        # 检查游戏结束标志
        game_over_indicators = [
            'game_over.png',
            'return_main.png',
        ]

        for template in game_over_indicators:
            if self.recognizer.is_template_visible(screenshot, template):
                return True

        return False

    def wait_for_battle_start(self, timeout: float = 30.0) -> bool:
        """
        等待战斗开始

        Args:
            timeout: 超时时间（秒）

        Returns:
            是否等到开始
        """
        logger.info("等待战斗开始...")

        start_time = time.time()

        while time.time() - start_time < timeout:
            if not self._running:
                return False

            screenshot = self.get_screenshot()
            if screenshot is None:
                time.sleep(1)
                continue

            # 检查是否在战斗中
            if self.is_in_battle():
                logger.info("战斗已开始")
                return True

            # 检查开始按钮
            start_btn = self.recognizer.find_template(screenshot, 'battle_start_btn.png')
            if start_btn:
                logger.info("点击开始按钮")
                center = self.recognizer.get_center(start_btn)
                self.controller.click(*center)
                time.sleep(1)

            time.sleep(0.5)

        logger.warning("等待战斗开始超时")
        return False

    def start_battle(self) -> bool:
        """
        开始战斗

        Returns:
            是否成功
        """
        logger.info("开始战斗")

        # 检查是否已经在战斗中
        if self.is_in_battle():
            logger.info("已经在战斗中")
            return True

        # 点击开始按钮
        screenshot = self.get_screenshot()
        start_btn = self.recognizer.find_template(screenshot, 'battle_start_btn.png')

        if start_btn:
            center = self.recognizer.get_center(start_btn)
            self.controller.click(*center)
            logger.info("已点击开始按钮")

            # 等待战斗开始
            time.sleep(2)
            return self.wait_for_battle_start(timeout=10)
        else:
            logger.warning("未找到开始按钮")

            # 如果已经在战斗界面，可能需要其他操作
            if self.is_battle_screen():
                logger.info("已在战斗界面，等待游戏开始")
                return self.wait_for_battle_start()

        return False

    def place_initial_turrets(self) -> None:
        """放置初始炮塔"""
        if not self.auto_place_turrets:
            logger.info("自动放置炮塔已禁用")
            return

        logger.info("开始放置炮塔")

        # 清空之前的炮塔记录
        self.turret_manager.clear_turrets()

        # 自动放置炮塔
        placed = self.turret_manager.auto_place_turrets()

        if placed:
            logger.info(f"初始炮塔放置完成，共 {len(placed)} 个")
        else:
            logger.warning("未能放置任何炮塔")

        # 等待一下再开始战斗
        time.sleep(1)

    def upgrade_turrets_phase(self) -> None:
        """升级炮塔阶段"""
        if not self.auto_upgrade_turrets:
            return

        logger.info("执行炮塔升级")

        # 在战斗间隙进行升级
        upgrade_count = self.turret_manager.auto_upgrade_all()

        if upgrade_count > 0:
            logger.info(f"升级了 {upgrade_count} 个炮塔")
            time.sleep(0.5)

    def release_skills_phase(self) -> None:
        """释放技能阶段"""
        if not self.auto_release_skills:
            return

        logger.debug("检查并释放技能")

        self.skill_manager.release_all_available_skills()

    def handle_battle_end(self) -> bool:
        """
        处理战斗结束

        Returns:
            是否成功进入下一轮
        """
        logger.info("战斗结束")

        self.state = BattleState.ENDED
        self.total_rounds_completed += 1

        # 调用回调
        if self.on_battle_end:
            self.on_battle_end(self.total_rounds_completed)

        screenshot = self.get_screenshot()

        # 领取奖励
        reward_btn = self.recognizer.find_template(screenshot, 'reward_claim.png')
        if reward_btn:
            logger.info("领取奖励")
            center = self.recognizer.get_center(reward_btn)
            self.controller.click(*center)
            time.sleep(1)

        # 点击继续/下一波按钮
        next_btn = self.recognizer.find_template(screenshot, 'next_wave_btn.png')
        if next_btn:
            logger.info("进入下一波")
            center = self.recognizer.get_center(next_btn)
            self.controller.click(*center)
            time.sleep(2)

            # 重置技能冷却
            self.skill_manager.reset_cooldowns()

            return True

        return False

    def handle_victory(self) -> bool:
        """
        处理胜利

        Returns:
            是否成功
        """
        logger.info("战斗胜利")

        screenshot = self.get_screenshot()

        # 领取胜利奖励
        victory_btn = self.recognizer.find_template(screenshot, 'victory.png')
        if victory_btn:
            center = self.recognizer.get_center(victory_btn)
            self.controller.click(*center)
            time.sleep(1)

        # 检查是否要继续
        if self.auto_restart:
            return self.handle_restart()
        else:
            return self.handle_exit()

    def handle_defeat(self) -> bool:
        """
        处理失败

        Returns:
            是否成功重新开始
        """
        logger.info("战斗失败")

        screenshot = self.get_screenshot()

        # 领取失败奖励（如果有）
        defeat_btn = self.recognizer.find_template(screenshot, 'defeat.png')
        if defeat_btn:
            center = self.recognizer.get_center(defeat_btn)
            self.controller.click(*center)
            time.sleep(1)

        # 重新开始
        if self.auto_restart:
            return self.handle_restart()

        return False

    def handle_restart(self) -> bool:
        """
        处理重新开始

        Returns:
            是否成功
        """
        logger.info("重新开始")

        # 点击重新开始按钮
        screenshot = self.get_screenshot()

        restart_btn = self.recognizer.find_template(screenshot, 'restart_btn.png')
        if restart_btn:
            center = self.recognizer.get_center(restart_btn)
            self.controller.click(*center)
            time.sleep(2)

        # 检查是否达到最大回合数
        if self.max_rounds > 0 and self.total_rounds_completed >= self.max_rounds:
            logger.info(f"已达到最大回合数: {self.max_rounds}")
            self.set_running(False)
            return False

        return True

    def handle_exit(self) -> bool:
        """
        处理退出

        Returns:
            是否成功退出
        """
        logger.info("退出游戏")

        screenshot = self.get_screenshot()

        # 点击返回按钮
        return_btn = self.recognizer.find_template(screenshot, 'return_main.png')
        if return_btn:
            center = self.recognizer.get_center(return_btn)
            self.controller.click(*center)
            time.sleep(1)

        self.set_running(False)
        return True

    def run_battle_loop(self) -> None:
        """运行战斗循环"""
        self._running = True
        self.current_round = 0

        logger.info("战斗循环启动")

        while self._running:
            try:
                screenshot = self.get_screenshot()
                if screenshot is None:
                    time.sleep(1)
                    continue

                # 检查暂停
                if self._paused:
                    time.sleep(0.5)
                    continue

                # 检查战斗是否结束
                if self.is_battle_ended():
                    self.handle_battle_end()
                    time.sleep(1)
                    continue

                # 检查是否在战斗中
                if self.is_in_battle():
                    self.state = BattleState.IN_PROGRESS

                    # 战斗中进行操作
                    if self.auto_release_skills:
                        self.release_skills_phase()

                    time.sleep(self.check_interval)
                    continue

                # 检查是否需要开始战斗
                if self.auto_start:
                    start_btn = self.recognizer.find_template(screenshot, 'battle_start_btn.png')
                    if start_btn:
                        self.current_round += 1
                        logger.info(f"第 {self.current_round} 轮开始")

                        # 放置初始炮塔
                        self.place_initial_turrets()

                        # 开始战斗
                        self.start_battle()

                time.sleep(0.5)

            except Exception as e:
                logger.error(f"战斗循环异常: {e}")
                time.sleep(1)

        logger.info("战斗循环结束")

    def stop(self) -> None:
        """停止战斗"""
        self._running = False
        self.state = BattleState.IDLE
        logger.info("自动战斗已停止")
