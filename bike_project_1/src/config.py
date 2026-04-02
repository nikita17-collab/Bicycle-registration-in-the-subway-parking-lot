from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = BASE_DIR / 'data'
MODELS_DIR = DATA_DIR / 'models'
REPORTS_DIR = BASE_DIR / 'reports'
STATIC_DIR = BASE_DIR / 'static'

HISTORY_JSON = DATA_DIR / 'history.json'
MODEL_CFG = MODELS_DIR / 'yolov4-tiny.cfg'
MODEL_WEIGHTS = MODELS_DIR / 'yolov4-tiny.weights'
MODEL_NAMES = MODELS_DIR / 'coco.names'

MODEL_URLS = {
    'cfg': 'https://raw.githubusercontent.com/AlexeyAB/darknet/master/cfg/yolov4-tiny.cfg',
    'weights': 'https://github.com/AlexeyAB/darknet/releases/download/darknet_yolo_v4_pre/yolov4-tiny.weights',
    'names': 'https://raw.githubusercontent.com/pjreddie/darknet/master/data/coco.names',
}

BIKE_CLASS_NAMES = {'bicycle'}
DEFAULT_CONFIDENCE = 0.27
DEFAULT_NMS = 0.52
MAX_PREVIEW_FRAMES = 120

for path in (DATA_DIR, MODELS_DIR, REPORTS_DIR, STATIC_DIR):
    path.mkdir(parents=True, exist_ok=True)
