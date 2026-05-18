from pathlib import Path
from typing import Any

import yaml

from app.agent.playbook_schema import OperationPlaybook

PLAYBOOK_DIR = Path(__file__).resolve().parent / "playbooks"


def load_playbook(operation: str) -> OperationPlaybook:
    """按操作名称加载 Agent Playbook。"""
    playbook_path = PLAYBOOK_DIR / f"{operation}.yaml"
    if not playbook_path.exists():
        raise FileNotFoundError(f"未找到 Agent Playbook：{playbook_path}")
    payload = _load_yaml(playbook_path)
    return OperationPlaybook.model_validate(payload)


def _load_yaml(path: Path) -> dict[str, Any]:
    """读取 YAML 文件并保证根节点是对象。"""
    with path.open("r", encoding="utf-8") as file:
        payload = yaml.safe_load(file)
    if not isinstance(payload, dict):
        raise ValueError(f"Agent Playbook 根节点必须是对象：{path}")
    return payload
