import json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List

from .config import HISTORY_JSON


def _ensure_history_file(path: Path = HISTORY_JSON) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        path.write_text('[]', encoding='utf-8')


def load_history(path: Path = HISTORY_JSON) -> List[Dict[str, Any]]:
    _ensure_history_file(path)
    try:
        return json.loads(path.read_text(encoding='utf-8'))
    except json.JSONDecodeError:
        path.write_text('[]', encoding='utf-8')
        return []


def save_history(history: List[Dict[str, Any]], path: Path = HISTORY_JSON) -> None:
    _ensure_history_file(path)
    path.write_text(json.dumps(history, ensure_ascii=False, indent=2), encoding='utf-8')


def append_history(record: Dict[str, Any], path: Path = HISTORY_JSON) -> Dict[str, Any]:
    history = load_history(path)
    record = {**record}
    record.setdefault('timestamp', datetime.now().isoformat(timespec='seconds'))
    history.append(record)
    save_history(history, path)
    return record
