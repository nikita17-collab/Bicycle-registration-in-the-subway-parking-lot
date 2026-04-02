# Учёт велосипедов на парковке у метро


## Установка
```
py -3.11 -m venv .venv
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## Запуск
```
streamlit run app.py
http://localhost:8501
```

При первом запуске приложение автоматически загружает файлы модели:
- `yolov4-tiny.cfg`
- `yolov4-tiny.weights`
- `coco.names`

