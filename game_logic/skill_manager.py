# -*- coding: utf-8 -*-
"""
技能管理模块
负责技能的自动释放
"""

import time
from typing import List, Tuple, Optional, Dict
import logging

logger = logging.getLogger(__name__)


class Skill:
    """技能类"""

    def __init__(
        self,
        skill_id: str,
        name: str,
        position: Tuple[int, int],
        cooldown: float = 0,
        min_enemies: int = 0,
        key: str = None
    ):
        """
        初始化技能

        Args:
            skill_id: 技能唯一标识
            name: 技能名称
            position: 技能按钮位置 (x, y)
            cooldown: 冷却时间（秒）
            min_enemies: 触发最小敌人数
            key: 键盘快捷键
        """
        self.id = skill_id
        self.name = name
        self.position = position
        self.cooldown = cooldown
        self.min_enemies = min_enemies
        self.key = key
        self.last_used_time = 0
        self.is_available = True

    def can_use(self) -> bool:
        """检查技能是否可以使用"""
        if not self.is_available:
            return False

        elapsed = time.time() - self.last_used_time
        return elapsed >= self.cooldown

    def mark_used(self) -> None:
        """标记技能已使用"""
        self.last_used_time = time.time()

    def __repr__(self) -> str:
        return f"Skill({self.name}, pos={self.position}, cooldown={self.cooldown}s)"


class SkillManager:
    """技能管理器"""

    def __init__(self, config_manager, controller, recognizer, screenshot):
        """
        初始化技能管理器

        Args:
            config_manager: 配置管理器
            controller: 控制器
            recognizer: 图像识别器
            screenshot: 截图器
        """
        self.config = config_manager
        self.controller = controller
        self.recognizer = recognizer
        self.screenshot = screenshot

        # 从配置获取参数
        self.auto_release = config_manager.get('skills.auto_release', True)
        self.skill_order = config_manager.get('skills.skill_order', [])
        self.min_enemy_count = config_manager.get('skills.min_enemy_count', 5)
        self.cooldown_skip = config_manager.get('skills.cooldown_skip', True)

        # 技能列表
        self._skills: Dict[str, Skill] = {}
        self._initialize_skills()

        # 战斗状态
        self._is_battle_active = False

    def _initialize_skills(self) -> None:
        """初始化技能列表"""
        # 技能位置（需要根据实际游戏调整）
        skill_positions = {
            'skill_1': ((100, 900), '终极武器', 60, 3),      # x, y, cooldown, min_enemies
            'skill_2': ((160, 900), '导弹轰炸', 45, 5),
            'skill_3': ((220, 900), '冰冻领域', 30, 4),
            'skill_4': ((280, 900), '闪电链', 20, 6),
        }

        for skill_id, (pos, name, cooldown, min_enemies) in skill_positions.items():
            self._skills[skill_id] = Skill(
                skill_id=skill_id,
                name=name,
                position=pos,
                cooldown=cooldown,
                min_enemies=min_enemies,
                key=None
            )

        logger.info(f"已初始化 {len(self._skills)} 个技能")

    def get_screenshot(self):
        """获取当前截图"""
        time.sleep(self.config.get('game.screenshot_delay', 0.1))
        return self.screenshot.capture_screen()

    def is_skill_ready(self, skill_id: str) -> bool:
        """
        检查技能是否就绪

        Args:
            skill_id: 技能ID

        Returns:
            是否就绪
        """
        if skill_id not in self._skills:
            return False

        skill = self._skills[skill_id]

        # 检查冷却
        if not skill.can_use():
            return False

        # 检查技能按钮是否可见（可能表示不在冷却中）
        screenshot = self.get_screenshot()
        if screenshot is None:
            return False

        # 检查是否有冷却遮罩
        cooldown_overlay = self.recognizer.find_template(
            screenshot,
            f"{skill_id}_cooldown.png"
        )

        return cooldown_overlay is None

    def use_skill(self, skill_id: str) -> bool:
        """
        使用技能

        Args:
            skill_id: 技能ID

        Returns:
            是否成功
        """
        if skill_id not in self._skills:
            logger.warning(f"技能不存在: {skill_id}")
            return False

        skill = self._skills[skill_id]

        if not skill.can_use():
            logger.debug(f"技能冷却中: {skill.name}")
            return False

        logger.info(f"使用技能: {skill.name}")

        # 优先使用键盘快捷键
        if skill.key:
            self.controller.press_key(skill.key)
        else:
            # 点击技能按钮
            x, y = skill.position
            self.controller.click(x, y)

        # 标记技能已使用
        skill.mark_used()

        time.sleep(0.3)
        return True

    def use_skill_by_position(self, position: Tuple[int, int]) -> bool:
        """
        使用指定位置的技能

        Args:
            position: 技能按钮位置

        Returns:
            是否成功
        """
        logger.info(f"使用位置技能: {position}")

        # 查找对应的技能
        for skill in self._skills.values():
            if skill.position == position:
                return self.use_skill(skill.id)

        # 没有匹配的技能，直接点击
        self.controller.click(*position)
        return True

    def count_enemies_on_screen(self) -> int:
        """
        统计屏幕上敌人数量

        Returns:
            敌人数量
        """
        screenshot = self.get_screenshot()
        if screenshot is None:
            return 0

        # 查找敌人标记
        # 注意：需要根据实际游戏中的敌人样式来定义模板
        enemy_positions = self.recognizer.find_all_templates(
            screenshot,
            'enemy_marker.png',
            threshold=0.7
        )

        return len(enemy_positions)

    def release_all_available_skills(self, enemy_count: int = None) -> int:
        """
        释放所有可用技能

        Args:
            enemy_count: 敌人数，如果为None则自动检测

        Returns:
            释放的技能数量
        """
        if not self.auto_release:
            return 0

        if enemy_count is None:
            enemy_count = self.count_enemies_on_screen()

        logger.debug(f"当前敌人数: {enemy_count}")

        released_count = 0

        # 按照优先级顺序释放技能
        for skill_id in self.skill_order:
            if skill_id not in self._skills:
                continue

            skill = self._skills[skill_id]

            # 检查最小敌人数要求
            if skill.min_enemies > 0 and enemy_count < skill.min_enemies:
                logger.debug(f"敌人数不足，无法使用 {skill.name}: 需要{skill.min_enemies}个，当前{enemy_count}个")
                continue

            # 检查冷却
            if not skill.can_use():
                if not self.cooldown_skip:
                    logger.debug(f"技能冷却中: {skill.name}")
                continue

            # 使用技能
            if self.use_skill(skill_id):
                released_count += 1
                time.sleep(0.5)  # 技能之间添加延迟

        if released_count > 0:
            logger.info(f"本轮共释放 {released_count} 个技能")

        return released_count

    def set_battle_state(self, is_active: bool) -> None:
        """
        设置战斗状态

        Args:
            is_active: 是否在战斗中
        """
        self._is_battle_active = is_active
        logger.debug(f"战斗状态: {'进行中' if is_active else '已结束'}")

    def reset_cooldowns(self) -> None:
        """重置所有技能冷却（用于新回合开始）"""
        current_time = time.time()
        for skill in self._skills.values():
            # 将冷却时间设置为过去，这样就能立即使用
            skill.last_used_time = 0

        logger.debug("技能冷却已重置")

    def get_available_skills(self) -> List[Skill]:
        """获取所有可用的技能"""
        return [s for s in self._skills.values() if s.can_use()]

    def get_all_skills(self) -> List[Skill]:
        """获取所有技能"""
        return list(self._skills.values())

    def find_skill_by_template(self) -> List[Tuple[str, Tuple[int, int]]]:
        """
        通过模板识别查找屏幕上的技能

        Returns:
            [(skill_id, position), ...]
        """
        screenshot = self.get_screenshot()
        if screenshot is None:
            return []

        found_skills = []

        for skill_id in self.skill_order:
            template_name = f"{skill_id}.png"
            position = self.recognizer.find_template(screenshot, template_name)

            if position:
                center = self.recognizer.get_center(position)
                found_skills.append((skill_id, center))
                # 更新技能位置
                if skill_id in self._skills:
                    self._skills[skill_id].position = center

        return found_skills
