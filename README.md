# BSI Gothic для SNOWSKY Echo Mini

> **Gothic — тестовая тема.** Прошивка 1.2.2-dev выпущена для тестирования. Эту сборку ещё не проверяли на физическом плеере.

Неофициальная прошивка на базе [GILB](https://github.com/AlanRSV/GILB) для **Echo Mini с внутренней памятью 512 МБ**. На модели 8 ГБ этот образ использовать нельзя.

**[Скачать 1.2.2-dev (ZIP)](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/download/v1.2.2-dev/BSI-1.2.2-dev-512M.zip)** · [Только IMG](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/download/v1.2.2-dev/MINIV905.IMG) · [HOME.BSM](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/download/v1.2.2-dev/HOME.BSM) · [SHA-256](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/download/v1.2.2-dev/SHA256SUMS.txt) · [Описание релиза](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/tag/v1.2.2-dev)

[Установка](#install) · [iPhone и USB-ЦАП](#phone) · [Обложки](#art) · [Восстановление](#recovery) · [English](#english)

![Главная Gothic](docs/images/bsi-home.png) ![Экран плеера](docs/images/bsi-player.png)

*Экраны симулятора, 320 × 170. Меню на английском. Шрифты Gothic поддерживают кириллицу в названиях треков и текстах песен.*

## Что нового в 1.2.2-dev

- **Кэш обложек на microSD.** Плеер сохраняет до 1024 миниатюр в `GILB/ART1`. Если картинка уже в кэше, плеер показывает её без повторного декодирования, даже после перезапуска. При первом открытии и без карты загрузка идёт по частям.
- **Новый фон Gothic.** На главном экране вместо замка теперь Стокгольмский собор Сторчюркан. Для обновления фона нужен отдельный файл `BSI/HOME.BSM`.
- **Встроенный стиль Retro удалён.** Остались Modern и Gothic. Звуковой пресет Retro сохранён.

Если управление всё ещё тормозит, выберите **Settings → Display → Embedded art → Off**. Обложки из RGB-файлов и Mobile DAC останутся доступны. [Проверка на плеере и ограничения](bsi/ARTWORK.md).

## Какую версию выбрать

| Версия | Файл | Возможности |
| --- | --- | --- |
| [Релиз 1.1.0](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/tag/v1.1.0) | `MINIV902.IMG` | Gothic, часы, анимации, USB-ЦАП для ПК, обложки из RGB-файлов |
| [Предварительный релиз 1.2.2-dev](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/tag/v1.2.2-dev) | `MINIV905.IMG` | Mobile DAC, кэш обложек на microSD и новый фон Gothic |

Для первой установки 1.2.2-dev скачайте [полный комплект](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/download/v1.2.2-dev/BSI-1.2.2-dev-512M.zip). Если Gothic уже установлена, после обновления замените только `BSI/HOME.BSM` во внутренней памяти файлом из нового ZIP. Сохраните копию своего фона перед заменой. Работа с iPhone 17 Pro пока не подтверждена.

<a id="phone"></a>
## Как слушать музыку с iPhone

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

## Управление

| Действие | Кнопки |
| --- | --- |
| Переключить Home, Player, Library, Playlists и Settings | MENU вперёд, BACK назад |
| Выбрать пункт или продолжить сохранённую очередь с Home | PLAY |
| Вернуться из вложенного списка | BACK |
| Открыть текст песни, очередь или спектр | Удерживать BACK в Player |
| Сменить формат часов или скрыть их | Settings → Display → Clock → PLAY |

Для синхронного текста положите `Song.lrc` рядом с `Song.flac`. Анимацию главной, персонажа и прокрутку текста можно отключить по отдельности.

<a id="recovery"></a>
## Возврат на заводскую прошивку

Если BSI загружается, используйте обычное обновление с оригинальным **MINIV400.IMG** для 512 МБ из архива FiiO. Ожидаемый размер — **32768 КиБ**. Если плеер не загружается, отклоните предложение форматировать диск и следуйте [инструкции восстановления](bsi/RECOVERY-RU.md).

<a id="english"></a>
## English

**BSI Gothic is an unofficial GILB fork for the 512 MB Echo Mini only.** Check your model, charge the player, back up internal storage and remove the microSD while powered off. Custom firmware can prevent booting. The development build has not been tested on hardware or with an iPhone 17 Pro.

- **[Release 1.1.0](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/tag/v1.1.0)** includes `MINIV902.IMG`, Gothic assets and folder-based covers. Follow the [English installation guide](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/blob/v1.1.0/README.md#english).
- **[1.2.2-dev pre-release](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/tag/v1.2.2-dev)** includes the experimental Gothic theme, Mobile DAC and incremental artwork loading. This build has not been tested on hardware. If controls lag, choose **Settings → Display → Embedded art → Off**. Download the [full ZIP](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/download/v1.2.2-dev/BSI-1.2.2-dev-512M.zip) for a first install or [MINIV905.IMG](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/download/v1.2.2-dev/MINIV905.IMG) to update the firmware alone. Verify the [SHA-256 checksums](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/download/v1.2.2-dev/SHA256SUMS.txt) and follow the installation steps using `MINIV905.IMG`. The player caches embedded artwork in `GILB/ART1` on microSD. Retro styling was removed. For the new Stockholm Cathedral background, replace `BSI/HOME.BSM` on internal storage with [HOME.BSM](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/download/v1.2.2-dev/HOME.BSM) after updating. Keep only one update image at the internal drive root. Do not interrupt a write.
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

Для проверки кэша и экранов после подготовки ресурсов Gothic запустите `bash bsi/test-sd-art.sh` и `bash bsi/test-mobile.sh` (нужен также metaflac). Снимки появятся в `build/gothic/mobile.png`. Проверка не имитирует передачу аудио по физическому USB.

[Ресурсы Gothic и тесты симулятора](bsi/README.md) · [Ограничения длительного теста SDL](bsi/STAGE26.md) · [GILB и ReChord](GILB.md#credits) · [GPL-3.0](LICENSE) · [Лицензии компонентов](THIRD_PARTY.md)
