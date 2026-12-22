<div align="center">

# BSI Gothic

**SNOWSKY Echo Mini · 512 MB**

Монохромный интерфейс, анимированные заставки и библиотека музыки на базе [GILB](https://github.com/AlanRSV/GILB).

[**Прошивка**](#downloads) · [**BSI Studio для Windows**](#studio) · [Установка](#install) · [Восстановление](#recovery) · [English](#english)

<img src="docs/images/bsi-home.png" width="46%" alt="Главная Gothic с часами и собором"> <img src="docs/images/navigation.gif" width="46%" alt="Переключение пяти вкладок в симуляторе BSI">

<sub>Gothic в симуляторе · Главный экран и переходы между вкладками</sub>

</div>

<a id="downloads"></a>
## Скачать

> [!IMPORTANT]
> Прошивка предназначена только для **Echo Mini 512 МБ**. На модель **8 ГБ** эти образы устанавливать нельзя.

| Версия | Загрузка | Что входит |
| --- | --- | --- |
| [1.1.0](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/tag/v1.1.0) | [Полный ZIP](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/download/v1.1.0/BSI-1.1.0-512M.zip) | Gothic, часы, персонаж, обложки из RGB-файлов и USB-ЦАП для ПК |
| [1.2.2-dev · предварительная](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/tag/v1.2.2-dev) | [Полный ZIP](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/download/v1.2.2-dev/BSI-1.2.2-dev-512M.zip) | [Mobile DAC](#phone), [встроенные обложки](#art), кэш на microSD и фон со Стокгольмским собором |
| [BSI Studio 1.0.0](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/tag/studio-v1.0.0) | [Windows EXE](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/download/studio-v1.0.0/BSI-Studio.exe) | Редактор заставки, фона и персонажа для обеих версий |

Для первой установки скачайте полный ZIP и следуйте [инструкции](#install). Если Gothic уже установлена, для обновления до 1.2.2-dev доступны [MINIV905.IMG](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/download/v1.2.2-dev/MINIV905.IMG) и [SHA-256](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/download/v1.2.2-dev/SHA256SUMS.txt). Фон хранится отдельно от прошивки.

## Интерфейс и управление

Пять вкладок объединяют главный экран, плеер, медиатеку, плейлисты и настройки. Меню на английском. Шрифты Gothic поддерживают кириллицу в названиях треков и текстах песен.

| Действие | Кнопки |
| --- | --- |
| Переключить Home, Player, Library, Playlists и Settings | MENU вперёд, BACK назад |
| Выбрать пункт или продолжить сохранённую очередь с Home | PLAY |
| Вернуться из вложенного списка | BACK |
| Открыть текст песни, очередь или спектр | Удерживать BACK в Player |
| Сменить формат часов или скрыть их | Settings → Display → Clock → PLAY |

Для синхронного текста положите `Song.lrc` рядом с `Song.flac`. Анимацию главной, персонажа и прокрутку текста можно отключить по отдельности.

<a id="studio"></a>
## BSI Studio

[**Скачать для Windows**](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/download/studio-v1.0.0/BSI-Studio.exe) · [Версия и SHA-256](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/tag/studio-v1.0.0) · [Исходный код](bsi/studio.py)

Оформление можно менять без перепрошивки. Studio работает локально и показывает, как картинка выглядит в 16 оттенках серого.

![BSI Studio — выбор заставки, настройка яркости фона и просмотр анимации](docs/images/studio.gif)

1. Запустите **BSI-Studio.exe** и выберите вкладку. Откройте GIF, PNG, JPEG, BMP или WebP.
2. Настройте яркость и положение кадра. Чтобы сохранить края, включите **Вместить целиком**. Макет интерфейса виден только в предпросмотре.
3. Нажмите **Сохранить** и выберите корень внутренней памяти плеера или папку на ПК. Готовые BSM можно открыть для просмотра и копирования.

| Вкладка | Файл | Размер | Ограничения |
|---|---|---|---|
| Заставка | SPLASH.BSM | 160 × 85 | Первые 2,8 с при 10 кадрах/с. Одиночное фото видно 0,9 с. Логотип добавляет прошивка. |
| Главная | HOME.BSM | 160 × 85 | До 120 кадров. Для анимации включите движение фона в Gothic. |
| Персонаж | CHAR.BSM | 92 × 92 | До 120 кадров. Для BSI 1.1 и новее. Обложка имеет приоритет. |

При прямой записи Studio создаёт папку `BSI` и сохраняет прежний файл рядом с расширением `.bak`. При экспорте на ПК перенесите готовые файлы в папку `BSI` внутренней памяти, сохранив копии оригиналов. Безопасно извлеките плеер и перезапустите его. Для отката верните резервной копии имя из таблицы.

<details>
<summary>Запуск из исходников и сборка EXE</summary>

Для запуска из исходников нужны Python с Tk и Pillow. Из корня репозитория выполните `python bsi/studio.py`. Для сборки EXE установите PyInstaller и выполните в PowerShell

```powershell
python -m PyInstaller --onefile --windowed --name BSI-Studio --distpath build --workpath build/studio-tmp --specpath build --add-data "$PWD/docs/images/bsi-player.png;docs/images" bsi/studio.py
```

</details>

### Фон Gothic · Сторчюркан

![Анимация Стокгольмского собора](docs/images/storkyrkan.gif)

[Скачать HOME.BSM](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/download/v1.2.2-dev/HOME.BSM) для плеера или [открыть GIF](docs/images/storkyrkan.gif) в Studio. Сохраните копию своего фона перед заменой.

<a id="install"></a>
## Установка на 512 МБ

Неудачное обновление может помешать загрузке плеера. Зарядите его, сделайте резервную копию внутренней памяти, сохраните [заводской архив FiiO 4.0.0](https://fiio-firmware.fiio.net/ECHO%20MINI/ECHO%20MINI%20V4.0.0.zip) и прочитайте [инструкцию восстановления](bsi/RECOVERY-RU.md). Выключите плеер и извлеките microSD.

1. **Подготовьте образ.** Для 1.2.2-dev скачайте [SHA256SUMS.txt](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/download/v1.2.2-dev/SHA256SUMS.txt). Если скачали ZIP, проверьте его хеш и распакуйте архив на компьютере. Сверьте хеш `MINIV905.IMG` перед копированием. Для 1.1.0 используйте [файлы и контрольные суммы этой версии](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/tag/v1.1.0). В архиве GitHub Source code готового образа нет.
2. **Скопируйте IMG.** Подключите плеер к компьютеру в режиме **USB disk**. Перенесите старые образы обновления на компьютер. Оставьте в корне внутреннего диска только один файл обновления с исходным именем. Безопасно извлеките диск и отключите кабель.
3. **Установите прошивку.** Заводская версия может начать обновление автоматически. В BSI откройте **Settings → System → Firmware update**. Проверьте имя, размер **5120 КиБ** и SHA-256. Нажмите **PLAY** для установки или **BACK**, если данные отличаются. Не выключайте плеер и не нажимайте RST во время записи. В BSI дождитесь **Update done (cleanup 0)** и следуйте подсказке о перезапуске.
4. **Проверьте версию** в **Settings → System → About**. Для нового фона в установленной Gothic скопируйте [HOME.BSM](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/download/v1.2.2-dev/HOME.BSM) в `BSI/` во внутренней памяти с заменой прежнего файла.
5. **При первой установке Gothic** снова подключите USB disk. Скопируйте папки `BSI/` и `GILB/` из распакованного ZIP выбранной версии в корень внутренней памяти, объединяя их с существующими. Сохраните свой `GILB.TXT`, плейлисты и музыку. После безопасного извлечения применится `GILB/LOOK.TXT`. Если главная не появилась, выберите **Settings → Display → Look → Gothic** и включите **Idle screen**.
6. Проверьте воспроизведение и USB. Перед возвратом microSD выключите плеер.

Для сверки SHA-256 в PowerShell запустите `Get-FileHash .\MINIV905.IMG -Algorithm SHA256`. Для другой версии или ZIP подставьте имя своего файла.

<a id="recovery"></a>
## Возврат на заводскую прошивку

Если BSI загружается, используйте обычное обновление с оригинальным **MINIV400.IMG** для 512 МБ из архива FiiO. Ожидаемый размер — **32768 КиБ**. Если плеер не загружается, отклоните предложение форматировать диск и следуйте [инструкции восстановления](bsi/RECOVERY-RU.md).

<a id="phone"></a>
## Mobile DAC · подключение по USB-C

1. Сначала отсоедините кабель. На плеере откройте **Settings → USB**. Проверьте, что **USB-C earphones** выключено. Эта настройка нужна для подключения наушников к самому плееру.
2. Выберите **Mobile DAC** и нажмите **PLAY**. Появится надпись **Connect phone via USB-C**. На подключение есть 60 секунд.
3. Разблокируйте iPhone, соедините устройства кабелем USB-C с передачей данных. Если iOS запросит разрешение на подключение аксессуара, подтвердите его.
4. Подключите наушники к плееру, уменьшите громкость и запустите музыку на телефоне. После установления соединения плеер покажет `idle`, а при передаче звука — `PCM`, разрядность и частоту. Для выхода нажмите **BACK**.

Мобильный профиль использует UAC2, стерео PCM 16 или 24 бит, 44,1 или 48 кГц. На платах с управляемой зарядкой плеер работает от собственной батареи. Если в **DAC power** указано **Always charges**, плата продолжает брать питание по USB. После выхода настройки обычного USB-ЦАП сохраняются.

| Что видно | Что проверить |
| --- | --- |
| В меню нет Mobile DAC | Откройте **Settings → System → About** и проверьте версию. |
| Появился выбор USB disk / USB DAC / Charge only | Отсоедините кабель и запустите Mobile DAC до подключения. |
| Через минуту появилось No host | Разблокируйте телефон и повторите с заведомо исправным кабелем передачи данных. Проверьте этот же кабель с компьютером. |
| Видно idle, но звука нет | Проверьте устройство вывода на телефоне, запустите трек и проверьте громкость на обоих устройствах. |

Подробнее у Apple о [подключении по USB-C](https://support.apple.com/en-us/105099) и [доступе проводных аксессуаров](https://support.apple.com/en-us/111806).

<a id="art"></a>
## Как работают обложки

Скопируйте трек со встроенной картинкой. Два трека в одной папке могут показывать разные обложки. Плеер читает теги при открытии трека. Одинаковые вложения могут использовать общую миниатюру. На карте только для чтения доступны ранее сохранённые миниатюры.

Чтобы очистить кэш, удалите на компьютере только папку `GILB/ART1` с карты. Плеер создаст её снова. Объём самих данных до 6,16 МиБ, фактическое место на карте зависит от размера кластера.

| Аудиофайл | Где прошивка ищет картинку |
| --- | --- |
| MP3 | ID3v2.2 `PIC`, ID3v2.3/2.4 `APIC` |
| FLAC | Блок `PICTURE` |
| M4A, включая AAC и ALAC | MP4 `covr` |

- Поддерживаются baseline JPEG до 2048 × 2048 и PNG до 1024 × 1024 без чересстрочной развёртки, 8 бит на канал, RGB, RGBA или оттенки серого. Лимит одной картинки — 2 МиБ. Для предсказуемого результата используйте квадратный baseline JPEG, например 600 × 600.
- **Player и Home** используют миниатюру 56 × 56 с обрезкой по центру. **Library → Albums** показывает обложку первого трека альбома. Загрузка обложек приостанавливается на время индексации. Некоторые большие картинки и обложки в конце M4A могут пропускаться.
- Если встроенная картинка отсутствует или не читается, остаётся поддержка `cover112.rgb` и `cover56.rgb` рядом с треком. Для сетки нужен `cover56.rgb`. В Gothic при отсутствии обложки в плеере виден персонаж.

Для progressive JPEG, других неподдерживаемых картинок или версии 1.1.0 можно подготовить RGB на компьютере. Из папки проекта с установленными Python 3 и FFmpeg выполните `python3 tools/make_covers.py "/путь/к/музыке"`. Для этого способа удобнее хранить каждый альбом в своей папке.

<a id="english"></a>
## English

**BSI Gothic is an unofficial GILB fork for the 512 MB Echo Mini only.** Check your model, charge the player, back up internal storage and remove the microSD while powered off. Custom firmware can prevent booting.

- **[Release 1.1.0](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/tag/v1.1.0)** includes `MINIV902.IMG`, Gothic assets and folder-based covers. Follow the [English installation guide](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/blob/v1.1.0/README.md#english).
- **[1.2.2-dev pre-release](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/tag/v1.2.2-dev)** includes the experimental Gothic theme, Mobile DAC and incremental artwork loading. If controls lag, choose **Settings → Display → Embedded art → Off**. Download the [full ZIP](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/download/v1.2.2-dev/BSI-1.2.2-dev-512M.zip) for a first install or [MINIV905.IMG](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/download/v1.2.2-dev/MINIV905.IMG) to update the firmware alone. Verify the [SHA-256 checksums](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/download/v1.2.2-dev/SHA256SUMS.txt) and follow the installation steps using `MINIV905.IMG`. The player caches embedded artwork in `GILB/ART1` on microSD. Retro styling was removed. For the new Stockholm Cathedral background, replace `BSI/HOME.BSM` on internal storage with [HOME.BSM](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/download/v1.2.2-dev/HOME.BSM) after updating. Keep only one update image at the internal drive root. Do not interrupt a write.
- **[BSI Studio for Windows](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/tag/studio-v1.0.0)** — Open a GIF or photo, adjust brightness and framing, then save to the internal drive root. Studio backs up replaced files in `BSI/`. Safely eject and restart.
- **Phone audio** — With the cable disconnected, turn off **Settings → USB → USB-C earphones** and select **Mobile DAC**. Unlock the phone and connect a USB-C data cable within 60 seconds. Start playback at low volume. Look for PCM on the player. BACK exits. This UAC2 profile supports 16/24-bit stereo at 44.1/48 kHz. Boards marked **Always charges** still draw USB power.
- **Covers** — Player and Home use embedded MP3 PIC/APIC, FLAC PICTURE or M4A covr. Albums uses its first track. Use baseline JPEG up to 2048² or non-interlaced 8-bit RGB, RGBA or grayscale PNG up to 1024², at most 2 MiB. Unsupported artwork falls back to folder RGB files.
- **Recovery** — Keep the [official 4.0.0 archive](https://fiio-firmware.fiio.net/ECHO%20MINI/ECHO%20MINI%20V4.0.0.zip). A working BSI installation can update back to the original 512 MB `MINIV400.IMG`. If it fails to boot, decline formatting and read [emergency recovery](docs/DEBRICK-LINUX.md).

<a id="build"></a>
## Сборка и тесты / Build and tests

Linux или WSL, GNU Make, Arm GNU Toolchain 13.2, Python 3, Pillow, FFmpeg и GCC. Для симулятора также нужны SDL2, rsync, dosfstools и mtools. Используйте чистую копию ветки и собственный заводской образ.

```bash
make -j8 cfw-img BOARD=512m REVERSE_LISTS=1 UPDATE_IMG=MINIV905.IMG STOCK_IMG="/path/to/MINIV400.IMG"
python3 bsi/check-usb.py build/cfw/rechord_ap.elf
python3 bsi/test-art.py
python3 bsi/bench-art.py
sha256sum build/MINIV905.IMG
```

Для проверки кэша и экранов после подготовки ресурсов Gothic запустите `bash bsi/test-sd-art.sh` и `bash bsi/test-mobile.sh` (нужен также metaflac). Снимки появятся в `build/gothic/mobile.png`.

[Ресурсы Gothic и тесты симулятора](bsi/README.md) · [Ограничения длительного теста SDL](bsi/STAGE26.md) · [GILB и ReChord](GILB.md#credits) · [GPL-3.0](LICENSE) · [Лицензии компонентов](THIRD_PARTY.md)
