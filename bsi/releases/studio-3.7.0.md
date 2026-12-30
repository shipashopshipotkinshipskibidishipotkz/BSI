# BSI Studio 3.7 · Редактирование из оригинала

**Предварительный выпуск для Windows.** Выберите GIF, проверьте его в масштабе 1:1 и сохраните шаблон. Позже можно вернуться к исходному кадру и заново выбрать нужный фрагмент.

[**Скачать BSI-Studio.exe**](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/download/studio-v3.7.0/BSI-Studio.exe) · [SHA-256](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/download/studio-v3.7.0/SHA256SUMS.txt) · [Сравнение качества · HTML](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/download/studio-v3.7.0/compare.html) · [Прошивка 1.8.1-dev](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/tag/v1.8.1-dev)

![Предпросмотр GIF и выбор качества в Studio 3.7](../../docs/images/studio-37/crop.png)

## Что нового

- Фон и заставка по умолчанию сохраняются в **320 × 170**. Рядом с переключателем качества видны длительность и размер анимации. «Экономия» уменьшает размер файла в четыре раза.
- При обработке фотографий Studio учитывает встроенные цветовые профили и корректно читает 16-битные изображения в оттенках серого. Сглаживание градиентов выключено по умолчанию, чтобы убрать мелкий узор на ровных заливках.
- **Ctrl+S** сохраняет оригиналы и настройки правки на ПК в папке `%LOCALAPPDATA%/BSI Studio/Originals`. Кадрирование, порядок и отражение кадров можно менять повторно. В экспортируемый шаблон и на плеер попадают только подготовленные изображения.

## Как попробовать

1. Скачайте [готовую тему «Северное сияние»](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/download/studio-v3.7.0/Aurora.bsitpl) или [исходный GIF](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/download/studio-v3.7.0/aurora.gif).
2. Откройте тему в галерее. Для правки из оригинала откройте сам GIF через **Главная → Выбрать файл**. Измените кадрирование и нажмите **Применить**.
3. Сохраните шаблон и проверьте список файлов перед установкой. [Инструкция по фото и GIF](../MEDIA.md)

## Совместимость

| Прошивка | GIF на главной и заставке |
| --- | --- |
| Gothic 1.8.1-dev | 320 × 170 по умолчанию или 160 × 85 в режиме экономии |
| Gothic 1.8.0-dev и 1.8.0 | Цветная копия 160 × 85 |
| Более ранняя или неизвестная | Копия в оттенках серого |

Преобразование выполняется только для установки. Шаблон на ПК сохраняет исходное качество. Studio 3.7 открывает старые шаблоны. Для восстановления деталей старых уменьшенных GIF потребуется исходный файл.

Пройдены 82 автоматических теста Studio и самопроверка собранного EXE. Установка проверена на временных дисках. Вывод кадров проверен в симуляторе.

## English

**Windows preview.** Studio 3.7 defaults to 320 × 170 for animated Home and startup images with Gothic 1.8.1-dev. Use Economy for smaller files. Original media and edits stay in the local library. Exported templates and player installations contain rendered assets only. Older firmware gets a compatible copy during installation. Download the HTML comparison and open it locally to inspect both modes.
