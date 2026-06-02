# -*- coding: utf-8 -*-
"""
核心模块 - 完整版 v4.1
包含窗口管理、坐标缩放、资源路径管理、游戏检测
"""

from .config_manager import ConfigManager, get_config_manager
from .screenshot import Screenshot, get_screenshot
from .recognizer import ImageRecognizer, get_recognizer
from .controller import Controller, get_controller
from .scene_recognizer import (
    SceneRecognizer, MapContentRecognizer, GameScene,
    get_scene_recognizer, get_map_recognizer
)
from .anti_detect import HumanBehaviorSimulator, get_behavior_simulator
from .auto_scanner import AutoScanner, GameState, MapElement, get_auto_scanner
from .smart_placement import (
    SmartPlacementEngine, PlacementStrategy, TurretPriority,
    get_smart_placement_engine
)
from .window_manager import WindowManager, WindowInfo, get_window_manager
from .coordinate_scaler import CoordinateScaler, ScaledCoord, get_coord_scaler
from .resource_manager import ResourceManager, get_resource_manager
from .game_detector import (
    GameDetector, DetectionResult, DetectionMethod, get_game_detector
)

__all__ = [
    # 基础模块
    'ConfigManager', 'get_config_manager',
    'Screenshot', 'get_screenshot',
    'ImageRecognizer', 'get_recognizer',
    'Controller', 'get_controller',
    # 场景识别
    'SceneRecognizer', 'MapContentRecognizer', 'GameScene',
    'get_scene_recognizer', 'get_map_recognizer',
    # 防检测
    'HumanBehaviorSimulator', 'get_behavior_simulator',
    # 自动扫描
    'AutoScanner', 'GameState', 'MapElement', 'get_auto_scanner',
    # 智能布放
    'SmartPlacementEngine', 'PlacementStrategy', 'TurretPriority',
    'get_smart_placement_engine',
    # 窗口管理（新增）
    'WindowManager', 'WindowInfo', 'get_window_manager',
    # 坐标缩放（新增）
    'CoordinateScaler', 'ScaledCoord', 'get_coord_scaler',
    # 资源路径（新增）
    'ResourceManager', 'get_resource_manager',
    # 游戏检测（新增）
    'GameDetector', 'DetectionResult', 'DetectionMethod', 'get_game_detector',
]