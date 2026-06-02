# -*- coding: utf-8 -*-
"""
配置管理模块
负责加载、保存和访问配置文件
"""

import json
import os
from pathlib import Path
from typing import Any, Dict, Optional
import logging

logger = logging.getLogger(__name__)


class ConfigManager:
    """配置管理器类"""

    def __init__(self, config_path: str = None):
        """
        初始化配置管理器

        Args:
            config_path: 配置文件路径，默认自动检测
        """
        if config_path is None:
            # 尝试使用 ResourceManager 获取路径
            try:
                from .resource_manager import get_resource_manager
                rm = get_resource_manager()
                config_path = rm.get_config_path()
            except Exception:
                # 回退到相对路径
                project_root = Path(__file__).parent.parent
                config_path = project_root / "config" / "config.json"

        self.config_path = Path(config_path)
        self._config: Dict[str, Any] = {}
        self.load()

    def load(self) -> None:
        """从文件加载配置"""
        try:
            if self.config_path.exists():
                with open(self.config_path, 'r', encoding='utf-8') as f:
                    self._config = json.load(f)
                logger.info(f"配置已从 {self.config_path} 加载")
            else:
                logger.warning(f"配置文件 {self.config_path} 不存在，使用默认配置")
                self._config = self._get_default_config()
                self.save()
        except json.JSONDecodeError as e:
            logger.error(f"配置文件格式错误: {e}，使用默认配置")
            self._config = self._get_default_config()
        except Exception as e:
            logger.error(f"加载配置文件失败: {e}")
            self._config = self._get_default_config()

    def save(self) -> None:
        """保存配置到文件"""
        try:
            # 确保目录存在
            self.config_path.parent.mkdir(parents=True, exist_ok=True)
            with open(self.config_path, 'w', encoding='utf-8') as f:
                json.dump(self._config, f, indent=4, ensure_ascii=False)
            logger.info(f"配置已保存到 {self.config_path}")
        except Exception as e:
            logger.error(f"保存配置文件失败: {e}")

    def get(self, key: str, default: Any = None) -> Any:
        """
        获取配置值

        Args:
            key: 配置键，支持点号分隔的路径（如 'game.win_width'）
            default: 默认值

        Returns:
            配置值
        """
        keys = key.split('.')
        value = self._config

        for k in keys:
            if isinstance(value, dict) and k in value:
                value = value[k]
            else:
                return default

        return value

    def set(self, key: str, value: Any) -> None:
        """
        设置配置值

        Args:
            key: 配置键，支持点号分隔的路径
            value: 配置值
        """
        keys = key.split('.')
        config = self._config

        for k in keys[:-1]:
            if k not in config:
                config[k] = {}
            config = config[k]

        config[keys[-1]] = value
        logger.debug(f"配置项 {key} 已设置为 {value}")

    def _get_default_config(self) -> Dict[str, Any]:
        """获取默认配置"""
        return {
            "game": {
                "game_title": "逆战：未来",
                "game_window_title": "NetSafe WebGame",
                "window_title_keywords": ["逆战：未来", "NetSafe WebGame"],
                "process_names": ["nzm.exe", "nzs.exe", "NZClient.exe", "NetSafe.exe", "逆战", "nz_auto"],
                "check_interval": 0.5,
                "max_retries": 3,
                "screenshot_delay": 0.1
            },
            "window": {
                "offset_x": 0,
                "offset_y": 0,
                "win_width": 1920,
                "win_height": 1080
            },
            "screenshot": {
                "region": None,
                "save_debug": False,
                "debug_folder": "debug_screenshots"
            },
            "recognition": {
                "template_matching_threshold": 0.8,
                "ocr_enabled": False,
                "multi_scale_match": False,
                "scale_range": [0.9, 1.1],
                "scale_steps": 5
            },
            "control": {
                "click_delay": 0.3,
                "random_delay_range": [0.1, 0.3],
                "random_offset_range": [5, 15],
                "double_click_delay": 0.1,
                "hold_duration": 0.0
            },
            "adb": {
                "enabled": False,
                "device_serial": None,
                "adb_path": "adb",
                "screenshot_method": "exec_out"
            },
            "auto_play": {
                "enabled": True,
                "auto_start": True,
                "auto_place_turrets": True,
                "auto_upgrade_turrets": True,
                "auto_release_skills": True,
                "auto_restart": True,
                "max_rounds": 0,
                "check_battle_end_interval": 2.0
            },
            "turrets": {
                "preferred_order": ["laser", "missile", "flame", "lightning", "frost"],
                "placement_strategy": "optimal",
                "upgrade_priority": ["damage", "range", "attack_speed"],
                "auto_recycle": False
            },
            "skills": {
                "auto_release": True,
                "skill_order": ["skill_1", "skill_2", "skill_3", "skill_4"],
                "min_enemy_count": 5,
                "cooldown_skip": True
            },
            "battle": {
                "wait_for_start": True,
                "start_button_region": None,
                "auto_collect_rewards": True,
                "exit_after_complete": False
            },
            "ui": {
                "theme": "dark",
                "window_width": 600,
                "window_height": 700,
                "log_display_lines": 500,
                "auto_scroll_log": True
            },
            "log": {
                "level": "INFO",
                "format": "%(asctime)s - %(name)s - %(levelname)s - %(message)s",
                "file_enabled": True,
                "file_path": "logs/app.log",
                "max_bytes": 10485760,
                "backup_count": 5
            },
            "advanced": {
                "debug_mode": False,
                "performance_mode": False,
                "screenshot_quality": 95,
                "template_cache_enabled": True
            }
        }

    @property
    def all_config(self) -> Dict[str, Any]:
        """获取完整配置"""
        return self._config.copy()

    def reset_to_default(self) -> None:
        """重置为默认配置"""
        self._config = self._get_default_config()
        self.save()
        logger.info("配置已重置为默认值")


# 全局配置实例
_config_manager: Optional[ConfigManager] = None


def get_config_manager(config_path: str = None) -> ConfigManager:
    """
    获取配置管理器单例

    Args:
        config_path: 配置文件路径

    Returns:
        ConfigManager实例
    """
    global _config_manager
    if _config_manager is None:
        _config_manager = ConfigManager(config_path)
    return _config_manager
