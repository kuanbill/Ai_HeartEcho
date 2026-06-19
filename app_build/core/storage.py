import json
import os
import threading
from datetime import datetime

CONFIG_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "config.json")
CONVERSATIONS_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "conversations.json")

_lock = threading.Lock()

DEFAULT_CONFIG = {
    "api_key": "",
    "model_name": "gemini-2.5-flash",
    "voice_gender": "Female",
    "mirror_tracking": False,
    "show_camera": True,
    "frontend_always_on_top": True,
    "frontend_width": 400,
    "frontend_height": 600,
    "frontend_x": 100,
    "frontend_y": 100,
    "ema_alpha": 0.15,
}


def load_config():
    with _lock:
        if not os.path.exists(CONFIG_PATH):
            save_config(DEFAULT_CONFIG)
            return dict(DEFAULT_CONFIG)
        try:
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                cfg = json.load(f)
            for k, v in DEFAULT_CONFIG.items():
                if k not in cfg:
                    cfg[k] = v
            return cfg
        except Exception:
            return dict(DEFAULT_CONFIG)


def save_config(cfg):
    with _lock:
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=2)


def update_config(**kwargs):
    cfg = load_config()
    cfg.update(kwargs)
    save_config(cfg)
    return cfg


def append_conversation(role, content, emotion=None):
    entry = {
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "role": role,
        "content": content,
        "emotion": emotion,
    }
    with _lock:
        conversations = _load_conversations_raw()
        conversations.append(entry)
        with open(CONVERSATIONS_PATH, "w", encoding="utf-8") as f:
            json.dump(conversations, f, ensure_ascii=False, indent=2)
    return entry


def get_conversations(limit=100):
    with _lock:
        conversations = _load_conversations_raw()
    return conversations[-limit:]


def clear_conversations():
    with _lock:
        with open(CONVERSATIONS_PATH, "w", encoding="utf-8") as f:
            json.dump([], f)


def _load_conversations_raw():
    if not os.path.exists(CONVERSATIONS_PATH):
        return []
    try:
        with open(CONVERSATIONS_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return []
