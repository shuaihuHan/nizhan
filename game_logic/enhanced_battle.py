# -*- coding: utf-8 -*-
"""
增强版战斗管理器
整合场景识别功能
"""

import time
from typing import Optional, Callable
import logging

from .battle_manager import BattleManager, BattleState
from core.scene_recognizer import GameScene

logger = logging.getLogger(__name__)


class EnhancedBattleManager(BattleManager):
    """增强版战斗管理器"""

    def __init__(
        self,
        config: 'ConfigManager' = None,
        controller: 'Controller' = None,
        recognizer: 'ImageRecognizer' = None,
        screenshot: 'Screenshot' = None,
        turret_manager: 'TurretManager' = None,
        skill_manager: 'SkillManager' = None,
        scene_recognizer=None,
        # 兼容旧参数名
        config_manager=None,
        **kwargs
    ):
        """
        初始化增强版战斗管理器

        Args:
            scene_recognizer: 场景识别器
            **kwargs: BattleManager的其他参数
        """
        # 兼容旧参数名
        if config_manager is not None and config is None:
            config = config_manager

        super().__init__(
            config=config,
            controller=controller,
            recognizer=recognizer,
            screenshot=screenshot,
            turret_manager=turret_manager,
            skill_manager=skill_manager
        )

        self.scene_recognizer = scene_recognizer
        self._scene_callbacks = {}

    def register_scene_callback(
        self,
        scene: GameScene,
        callback: Callable
    ) -> None:
        """
        注册场景切换回调

        Args:
            scene: 目标场景
            callback: 回调函数
        """
        self._scene_callbacks[scene] = callback
        logger.debug(f"已注册场景回调: {scene.value}")

    def _handle_scene_change(
        self,
        old_scene: GameScene,
        new_scene: GameScene
    ) -> None:
        """
        处理场景切换

        Args:
            old_scene: 旧场景
            new_scene: 新场景
        """
        logger.info(f"场景切换: {old_scene.value} -> {new_scene.value}")

        # 调用注册的回调
        if new_scene in self._scene_callbacks:
            try:
                self._scene_callbacks[new_scene]()
            except Exception as e:
                logger.error(f"场景回调执行失败: {e}")

    def run_battle_loop(self) -> None:
        """运行增强版战斗循环"""
        self._running = True
        self.current_round = 0

        logger.info("增强版战斗循环启动")

        # 设置场景变化回调
        if self.scene_recognizer:
            self.scene_recognizer.on_scene_changed = self._handle_scene_change

        while self._running:
            try:
                # 检测场景变化
                if self.scene_recognizer:
                    self.scene_recognizer.detect_scene_change()

                # 根据当前场景执行相应操作
                if self.scene_recognizer:
                    current_scene = self.scene_recognizer.current_scene
                else:
                    current_scene = None

                # 检查暂停
                if self._paused:
                    time.sleep(0.5)
                    continue

                # 场景匹配
                if current_scene == GameScene.MAIN_MENU:
                    self._handle_main_menu()
                elif current_scene == GameScene.MAP_SELECT:
                    self._handle_map_select()
                elif current_scene == GameScene.TOWER_DEFENSE_READY:
                    self._handle_tower_defense_ready()
                elif current_scene == GameScene.TOWER_DEFENSE_BATTLE:
                    self._handle_tower_defense_battle()
                elif current_scene == GameScene.TOWER_DEFENSE_RESULT:
                    self._handle_result()

                time.sleep(0.5)

            except Exception as e:
                logger.error(f"战斗循环异常: {e}")
                time.sleep(1)

        logger.info("增强版战斗循环结束")

    def _handle_main_menu(self) -> None:
        """处理主菜单场景"""
        logger.debug("当前场景: 主菜单")
        # 可以添加自动进入地图选择等功能

    def _handle_map_select(self) -> None:
        """处理地图选择场景"""
        logger.debug("当前场景: 地图选择")
        # 可以添加自动选择地图功能

    def _handle_tower_defense_ready(self) -> None:
        """处理塔防准备阶段"""
        logger.debug("当前场景: 塔防准备")

        # 放置初始炮塔
        if self.auto_place_turrets and self.current_round == 0:
            self.current_round += 1
            self.place_initial_turrets()

        # 检查并升级炮塔
        if self.auto_upgrade_turrets:
            self.upgrade_turrets_phase()

    def _handle_tower_defense_battle(self) -> None:
        """处理塔防战斗场景"""
        logger.debug("当前场景: 塔防战斗中")

        # 释放技能
        if self.auto_release_skills:
            self.release_skills_phase()

        # 检查敌人数量，智能释放技能
        if self.scene_recognizer:
            try:
                map_recognizer = self.scene_recognizer
                # 可以根据敌人数调整策略
            except:
                pass

    def _handle_result(self) -> None:
        """处理结算场景"""
        logger.debug("当前场景: 结算")
        self.handle_battle_end()
