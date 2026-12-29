# BSI Studio 3.3.0 · Windows

## Русский

[Скачать BSI-Studio.exe](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/download/studio-v3.3.0/BSI-Studio.exe) · [Четыре темы](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/download/studio-v3.3.0/BSI-Themes-RU.zip) · [SHA-256](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/download/studio-v3.3.0/SHA256SUMS.txt) · [Прошивка 1.6.1-dev](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/tag/v1.6.1-dev)

**Предварительная версия для Windows.** Запустите EXE и откройте нужный инструмент. Для работы с локальными темами и текстами подключать плеер необязательно.

### Редактор синхронизированных текстов

Откройте трек. Studio подхватит одноимённый LRC из той же папки. Также можно выбрать текстовый файл UTF-8 или вставить текст по строкам. Во время воспроизведения нажимайте F4 в начале каждой фразы.

| Клавиша | Действие |
| --- | --- |
| F6 | Воспроизведение или пауза |
| F4 | Отметить начало фразы и перейти к следующей строке |
| F5 | Прослушать с метки текущей строки |
| Ctrl+S | Сохранить LRC |

Метки всего текста можно сдвигать с шагом 0,1 секунды. Для плеера положите `Song.lrc` рядом с `Song.flac`. В прошивке 1.6.1-dev такой файл имеет приоритет перед текстом в тегах. Аудиофайл остаётся без изменений.

### Галерея, язык и обновления

- Распакуйте `BSI-Themes-RU.zip`. Выберите **Галерея тем → Импорт** и один из файлов `.bsitpl`. В комплекте «Вишня», «Графит», «Север» и «Хвоя». Доступны поиск, предпросмотр, экспорт и открытие двойным щелчком. При совпадении имён создаётся отдельная копия.
- В разделе **Экран и USB** можно сохранить язык меню в шаблоне. Предпросмотр и ручное расположение слоёв рассчитаны на 320 × 170. Вертикальная прошивка использует собственную сетку, цвета, шрифты и медиа доступны в обеих версиях.
- **Проверка обновлений** читает номер прошивки из журнала плеера или принимает его вручную. По запросу Studio получает список выпусков с GitHub. Чтобы увидеть 1.6.1-dev, включите «Учитывать предварительные выпуски». Журнал и музыка остаются на компьютере и плеере. Установка прошивки выполняется отдельно.

Проверены 55 автоматических тестов Studio и запуск собранного EXE с `--self-test`. [Инструкция](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/blob/studio-v3.3.0/bsi/NEXT.md) · [Исходники](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/blob/studio-v3.3.0/bsi/studio.py)

## English

**Windows prerelease with a Russian interface.** Download [BSI-Studio.exe](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/download/studio-v3.3.0/BSI-Studio.exe), optionally unpack the [four local themes](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/download/studio-v3.3.0/BSI-Themes-RU.zip) and verify [SHA-256](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/download/studio-v3.3.0/SHA256SUMS.txt).

- Open a track and edit its matching LRC or import UTF-8 text. F6 toggles playback, F4 timestamps a line and advances, F5 jumps to the line and Ctrl+S saves. Shift all cues in 0.1-second steps.
- Search, preview, import and export local `.bsitpl` themes. Importing the same name creates a separate copy. Templates can include the player menu language.
- Check GitHub releases on demand, with an optional prerelease channel. The installed version can be detected from the player log or entered manually. Studio does not upload the log or install firmware.
- The layout editor previews 320 × 170. Portrait firmware has its own layout. Both builds support shared colours, fonts and media.

All 55 Studio tests and the packaged executable self-test passed. Firmware for the Echo Mini 512 MB is available in the [separate development release](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/tag/v1.6.1-dev).
