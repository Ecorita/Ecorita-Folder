"""설정 파일(config.yaml)과 비밀값 파일(.env)을 읽는 모듈.

- config.yaml 의 "${이름}" 은 .env 또는 환경변수 값으로 바뀝니다.
- 사용자가 적지 않은 항목은 DEFAULTS 의 값을 씁니다.
"""
from __future__ import annotations

import copy
import os
import re
from pathlib import Path

DEFAULTS: dict = {
    "cameras": [],
    "detection": {
        "model": "yolo11n.pt",
        "device": "auto",
        "target_class": "cat",
        "conf_threshold": 0.35,
        "sample_fps": 2,
    },
    "activity": {"min_move_pct": 0.5, "max_move_pct": 50, "zone_point": "bottom_center"},
    "zones": {"enter_seconds": 3, "exit_seconds": 5},
    "anomaly": {
        "learning_days": 7,
        "baseline_days": 14,
        "min_baseline_days": 3,
        "min_coverage": 0.8,
        "check_interval_minutes": 10,
        "activity": {"window_hours": 2, "low_ratio": 0.3, "high_ratio": 3.0, "min_expected": 5.0},
        "not_seen_hours": 6,
        "zone_rules": [],
        "camera_offline_minutes": 10,
    },
    "alerts": {
        "telegram_enabled": True,
        "telegram_token": "",
        "telegram_chat_id": "",
        "send_photo": True,
        "max_alerts_per_day": 3,
        "rule_cooldown_hours": 6,
        "daily_report_hour": 21,
    },
    "storage": {
        "db_path": "data/catmon.db",
        "clips_dir": "data/clips",
        "clip_seconds_before": 30,
        "clip_seconds_after": 30,
        "samples_dir": "data/samples",
        "sample_every_minutes": 10,
        "reports_dir": "data/reports",
    },
}

_VAR = re.compile(r"\$\{(\w+)\}")


class ConfigError(ValueError):
    """설정 파일에 잘못된 값이 있을 때 발생합니다."""


def load_env_file(path: str | Path) -> None:
    """KEY=VALUE 형식의 .env 파일을 읽어 환경변수로 등록합니다 (이미 있는 값은 유지)."""
    p = Path(path)
    if not p.exists():
        return
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def expand_vars(obj):
    """문자열 안의 ${이름} 을 환경변수 값으로 바꿉니다 (dict/list 안쪽까지)."""
    if isinstance(obj, str):
        return _VAR.sub(lambda m: os.environ.get(m.group(1), ""), obj)
    if isinstance(obj, dict):
        return {k: expand_vars(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [expand_vars(v) for v in obj]
    return obj


def deep_merge(base: dict, override: dict) -> dict:
    """base 위에 override 를 덮어씁니다. dict 는 안쪽까지 합치고, 나머지는 교체합니다."""
    result = copy.deepcopy(base)
    for key, value in (override or {}).items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = deep_merge(result[key], value)
        else:
            result[key] = copy.deepcopy(value)
    return result


def resolve_path(cfg: dict, path: str) -> Path:
    """설정 파일이 있는 폴더를 기준으로 상대 경로를 절대 경로로 바꿉니다."""
    p = Path(path)
    return p if p.is_absolute() else Path(cfg.get("_base_dir", ".")) / p


def load_zones_file(path: Path) -> list[dict]:
    import yaml

    if not path.exists():
        return []
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return list(data.get("zones", []))


def save_zones_file(path: Path, zones: list[dict]) -> None:
    import yaml

    path.parent.mkdir(parents=True, exist_ok=True)
    header = (
        "# 구역 정보 (좌표는 화면 크기에 대한 비율 0~1, 해상도가 바뀌어도 그대로 사용 가능)\n"
        "# `python -m catmon zones` 명령으로 다시 그릴 수 있습니다.\n"
    )
    body = yaml.safe_dump({"zones": zones}, allow_unicode=True, sort_keys=False)
    path.write_text(header + body, encoding="utf-8")


def validate(cfg: dict) -> None:
    cams = cfg.get("cameras") or []
    if not cams:
        raise ConfigError("cameras 항목에 카메라가 하나 이상 있어야 합니다.")
    names = [c.get("name") for c in cams]
    if any(not n for n in names):
        raise ConfigError("모든 카메라에 name 이 필요합니다.")
    if len(set(names)) != len(names):
        raise ConfigError(f"카메라 이름이 중복되었습니다: {names}")
    zone_names: list[str] = []
    for cam in cams:
        if not str(cam.get("source", "")).strip():
            raise ConfigError(f"카메라 '{cam['name']}' 의 source 가 비어 있습니다.")
        for z in cam.get("zones", []):
            if len(z.get("polygon", [])) < 3:
                raise ConfigError(f"구역 '{z.get('name')}' 은 점이 3개 이상 필요합니다.")
            zone_names.append(z["name"])
    if len(set(zone_names)) != len(zone_names):
        raise ConfigError(f"구역 이름은 카메라가 달라도 겹치면 안 됩니다: {zone_names}")
    if cfg["detection"]["sample_fps"] <= 0:
        raise ConfigError("detection.sample_fps 는 0보다 커야 합니다.")


def load_config(path: str | Path = "config.yaml") -> dict:
    import yaml

    cfg_path = Path(path).resolve()
    if not cfg_path.exists():
        raise ConfigError(f"설정 파일이 없습니다: {cfg_path}")
    load_env_file(cfg_path.parent / ".env")
    raw = yaml.safe_load(cfg_path.read_text(encoding="utf-8")) or {}
    cfg = expand_vars(deep_merge(DEFAULTS, raw))
    cfg["_base_dir"] = str(cfg_path.parent)
    cfg["_config_path"] = str(cfg_path)

    # 카메라별 zones_file 의 구역을 읽어 cam["zones"] 에 합칩니다.
    for cam in cfg["cameras"]:
        zones = list(cam.get("zones") or [])
        if cam.get("zones_file"):
            zones += load_zones_file(resolve_path(cfg, cam["zones_file"]))
        cam["zones"] = zones
    validate(cfg)
    return cfg


def zone_camera_map(cfg: dict) -> dict[str, str]:
    """구역 이름 → 그 구역을 보는 카메라 이름."""
    return {z["name"]: cam["name"] for cam in cfg["cameras"] for z in cam.get("zones", [])}
