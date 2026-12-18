"""등록 장소 이름 읽기 (07 10.1 places.yaml)."""
import os
from typing import List

import yaml


def default_places_file() -> str:
    try:
        from ament_index_python.packages import get_package_share_directory
        return os.path.join(get_package_share_directory('tva_bringup'), 'config', 'places.yaml')
    except Exception:
        return ''


def load_place_names(path: str = '') -> List[str]:
    """places.yaml의 장소 이름 목록. 파일이 없거나 깨졌으면 빈 목록."""
    path = path or default_places_file()
    if not path or not os.path.exists(path):
        return []
    try:
        with open(path, encoding='utf-8') as f:
            data = yaml.safe_load(f) or {}
    except (OSError, yaml.YAMLError):
        return []
    places = data.get('places') or {}
    return [str(k) for k in places] if isinstance(places, dict) else []
