from __future__ import annotations

import tempfile
from pathlib import Path

import pandas as pd
import streamlit as st

from src.config import DEFAULT_CONFIDENCE, DEFAULT_NMS, HISTORY_JSON, REPORTS_DIR
from src.detector import BicycleDetector
from src.reporting import export_excel_report, export_pdf_report
from src.storage import append_history, load_history
from src.utils import bytes_to_cv_image, save_cv_image, temp_output_path

st.set_page_config(page_title='Учёт велосипедов у метро', page_icon='🚲', layout='wide')

st.title('🚲 Учёт велосипедов на парковке у метро')
st.caption('Веб-приложение для детектирования и подсчёта велосипедов на изображениях, видео и снимках с камеры.')

with st.sidebar:
    st.header('Параметры модели')
    confidence = st.slider('Порог уверенности', 0.1, 0.9, float(DEFAULT_CONFIDENCE), 0.05)
    nms = st.slider('NMS порог', 0.1, 0.9, float(DEFAULT_NMS), 0.05)
    st.markdown('### Экспорт истории')
    if st.button('Сформировать Excel-отчёт'):
        history = load_history()
        path = export_excel_report(history)
        st.success(f'Excel сохранён: {path.name}')
    if st.button('Сформировать PDF-отчёт'):
        history = load_history()
        path = export_pdf_report(history)
        st.success(f'PDF сохранён: {path.name}')


@st.cache_resource(show_spinner=False)
def get_detector(conf_value: float, nms_value: float) -> BicycleDetector:
    return BicycleDetector(confidence_threshold=conf_value, nms_threshold=nms_value)


def save_record(source_type: str, source_name: str, bicycle_count: int, avg_confidence: float, processing_time_sec: float, notes: str = '') -> None:
    append_history({
        'source_type': source_type,
        'source_name': source_name,
        'bicycle_count': bicycle_count,
        'avg_confidence': avg_confidence,
        'processing_time_sec': processing_time_sec,
        'notes': notes,
    })


def show_history() -> None:
    history = load_history()
    st.subheader('История запросов')
    if not history:
        st.info('История пока пуста.')
        return
    df = pd.DataFrame(history)
    st.dataframe(df, use_container_width=True, hide_index=True)
    c1, c2, c3 = st.columns(3)
    c1.metric('Всего записей', len(df))
    c2.metric('Всего найдено велосипедов', int(df['bicycle_count'].sum()))
    c3.metric('Макс. на одном изображении/видео', int(df['bicycle_count'].max()))


def main() -> None:
    tab1, tab2, tab3 = st.tabs(['Изображение', 'Видео', 'Камера'])

    try:
        detector = get_detector(confidence, nms)
    except Exception as exc:
        st.error(
            'Не удалось инициализировать модель. Проверьте доступ к интернету для первой загрузки весов и наличие файлов модели. '
            f'Техническая ошибка: {exc}'
        )
        show_history()
        return

    with tab1:
        uploaded_image = st.file_uploader('Загрузите изображение', type=['jpg', 'jpeg', 'png'], key='image_uploader')
        if uploaded_image and st.button('Запустить обработку изображения'):
            image = bytes_to_cv_image(uploaded_image.read())
            result = detector.detect_bicycles(image)
            col1, col2 = st.columns(2)
            col1.image(image[:, :, ::-1], caption='Исходное изображение', use_container_width=True)
            col2.image(result.annotated_image[:, :, ::-1], caption='Результат детектирования', use_container_width=True)
            m1, m2, m3 = st.columns(3)
            m1.metric('Велосипедов', result.bicycle_count)
            m2.metric('Средняя уверенность', f'{result.avg_confidence:.3f}')
            m3.metric('Время обработки, с', f'{result.processing_time_sec:.3f}')
            output_path = temp_output_path(uploaded_image.name, '.jpg', REPORTS_DIR)
            save_cv_image(result.annotated_image, output_path)
            save_record('image', uploaded_image.name, result.bicycle_count, result.avg_confidence, result.processing_time_sec)
            with open(output_path, 'rb') as fh:
                st.download_button('Скачать результат (JPG)', data=fh.read(), file_name=output_path.name, mime='image/jpeg')

    with tab2:
        uploaded_video = st.file_uploader('Загрузите видео', type=['mp4', 'mov', 'avi', 'mkv'], key='video_uploader')
        if uploaded_video and st.button('Запустить обработку видео'):
            with tempfile.NamedTemporaryFile(delete=False, suffix=Path(uploaded_video.name).suffix) as temp_in:
                temp_in.write(uploaded_video.read())
                temp_input_path = Path(temp_in.name)
            output_path = temp_output_path(uploaded_video.name, '.mp4', REPORTS_DIR)
            stats = detector.process_video(temp_input_path, output_path)
            save_record('video', uploaded_video.name, int(stats['bicycle_count']), float(stats['avg_confidence']), float(stats['processing_time_sec']))
            st.video(str(output_path))
            c1, c2, c3, c4 = st.columns(4)
            c1.metric('Среднее число велосипедов', stats['bicycle_count'])
            c2.metric('Максимум на кадре', stats['max_bicycle_count'])
            c3.metric('Обработано кадров', stats['frames_processed'])
            c4.metric('Средняя уверенность', f"{float(stats['avg_confidence']):.3f}")
            with open(output_path, 'rb') as fh:
                st.download_button('Скачать обработанное видео', data=fh.read(), file_name=output_path.name, mime='video/mp4')

    with tab3:
        camera_image = st.camera_input('Сделайте снимок с камеры')
        if camera_image and st.button('Обработать снимок с камеры'):
            image = bytes_to_cv_image(camera_image.read())
            result = detector.detect_bicycles(image)
            st.image(result.annotated_image[:, :, ::-1], caption='Результат обработки снимка', use_container_width=True)
            c1, c2, c3 = st.columns(3)
            c1.metric('Велосипедов', result.bicycle_count)
            c2.metric('Средняя уверенность', f'{result.avg_confidence:.3f}')
            c3.metric('Время обработки, с', f'{result.processing_time_sec:.3f}')
            save_record('camera', 'camera_snapshot', result.bicycle_count, result.avg_confidence, result.processing_time_sec)

    show_history()

    history = load_history()
    if history:
        excel_path = export_excel_report(history)
        pdf_path = export_pdf_report(history)
        st.subheader('Готовые отчёты')
        col1, col2 = st.columns(2)
        with open(excel_path, 'rb') as fh:
            col1.download_button('Скачать Excel-отчёт', data=fh.read(), file_name=excel_path.name)
        with open(pdf_path, 'rb') as fh:
            col2.download_button('Скачать PDF-отчёт', data=fh.read(), file_name=pdf_path.name)


if __name__ == '__main__':
    main()
