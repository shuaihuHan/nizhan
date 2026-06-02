# -*- coding: utf-8 -*-
"""
资源路径管理模块
确保打包后资源文件路径正确
"""

import sys
import logging
from pathlib import Path
from typing import Optional, List

logger = logging.getLogger(__name__)


class ResourceManager:
    """资源路径管理器"""

    def __init__(self):
        """初始化资源管理器"""
        # 确定运行模式
        self._is_frozen = getattr(sys, 'frozen', False)
        self._base_path = self._determine_base_path()
        self._project_root = self._determine_project_root()

        logger.info(f"运行模式: {'打包' if self._is_frozen else '开发'}")
        logger.info(f"基础路径: {self._base_path}")
        logger.info(f"项目根目录: {self._project_root}")

    def _determine_base_path(self) -> Path:
        """确定基础路径"""
        if self._is_frozen:
            # PyInstaller 打包后
            # sys.executable 是 exe 文件路径
            return Path(sys.executable).parent
        else:
            # 开发环境
            return Path(__file__).parent.parent

    def _determine_project_root(self) -> Path:
        """确定项目根目录"""
        if self._is_frozen:
            return self._base_path
        else:
            return Path(__file__).parent.parent

    @property
    def is_frozen(self) -> bool:
        """是否是打包模式"""
        return self._is_frozen

    @property
    def base_path(self) -> Path:
        """基础路径"""
        return self._base_path

    @property
    def project_root(self) -> Path:
        """项目根目录"""
        return self._project_root

    def get_path(self, relative_path: str) -> Path:
        """
        获取资源文件的完整路径

        Args:
            relative_path: 相对路径（如 'config/config.json'）

        Returns:
            完整路径
        """
        # 1. 优先从基础路径查找（打包后）
        path = self._base_path / relative_path
        if path.exists():
            return path

        # 2. 从 _internal 目录查找（PyInstaller onefile 模式）
        internal_path = self._base_path / '_internal' / relative_path
        if internal_path.exists():
            return internal_path

        # 3. 从项目根目录查找（开发环境）
        project_path = self._project_root / relative_path
        if project_path.exists():
            return project_path

        # 4. 返回默认路径（基础路径）
        logger.warning(f"资源文件未找到: {relative_path}，使用默认路径")
        return self._base_path / relative_path

    def get_config_path(self, filename: str = 'config.json') -> Path:
        """
        获取配置文件路径

        Args:
            filename: 配置文件名

        Returns:
            配置文件路径
        """
        return self.get_path(f'config/{filename}')

    def get_template_path(self, template_name: str) -> Path:
        """
        获取模板文件路径

        Args:
            template_name: 模板文件名

        Returns:
            模板文件路径
        """
        return self.get_path(f'templates/{template_name}')

    def get_log_path(self, filename: str = 'app.log') -> Path:
        """
        获取日志文件路径

        Args:
            filename: 日志文件名

        Returns:
            日志文件路径
        """
        log_dir = self._base_path / 'logs'
        log_dir.mkdir(parents=True, exist_ok=True)
        return log_dir / filename

    def get_templates_dir(self) -> Path:
        """获取模板目录路径"""
        return self.get_path('templates')

    def ensure_directory(self, relative_path: str) -> Path:
        """
        确保目录存在

        Args:
            relative_path: 相对路径

        Returns:
            目录路径
        """
        dir_path = self._base_path / relative_path
        dir_path.mkdir(parents=True, exist_ok=True)
        return dir_path

    def list_files(self, relative_dir: str, extension: str = None) -> List[Path]:
        """
        列出目录中的文件

        Args:
            relative_dir: 相对目录路径
            extension: 文件扩展名过滤（如 '.png'）

        Returns:
            文件路径列表
        """
        dir_path = self.get_path(relative_dir)

        if not dir_path.exists():
            logger.warning(f"目录不存在: {dir_path}")
            return []

        if extension:
            files = list(dir_path.glob(f'*{extension}'))
        else:
            files = list(dir_path.iterdir())

        return [f for f in files if f.is_file()]

    def resource_exists(self, relative_path: str) -> bool:
        """
        检查资源文件是否存在

        Args:
            relative_path: 相对路径

        Returns:
            是否存在
        """
        path = self.get_path(relative_path)
        return path.exists()

    def get_all_resource_paths(self, relative_path: str) -> List[Path]:
        """
        获取所有可能的路径（用于调试）

        Args:
            relative_path: 相对路径

        Returns:
            可能的路径列表
        """
        paths = []

        paths.append(self._base_path / relative_path)
        paths.append(self._base_path / '_internal' / relative_path)
        paths.append(self._project_root / relative_path)

        return paths


# 全局实例
_resource_manager: Optional[ResourceManager] = None


def get_resource_manager() -> ResourceManager:
    """获取资源管理器实例"""
    global _resource_manager
    if _resource_manager is None:
        _resource_manager = ResourceManager()
    return _resource_manager
