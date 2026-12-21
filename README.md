# BSI 1.1.0 · Gothic

**SNOWSKY (FiiO) Echo Mini · 512 MB only / только 512 МБ**

[Download / Скачать ZIP](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/download/v1.1.0/BSI-1.1.0-512M.zip) · [SHA-256](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/download/v1.1.0/SHA256SUMS.txt) · [English](#english) · [Русский](#русский)

![Home with clock / Главная с часами](docs/images/bsi-home.png) ![Player with album cover / Плеер с обложкой](docs/images/bsi-player.png)

*Simulator screenshots, 320 × 170 / Кадры симулятора, 320 × 170*

## English

BSI is an unofficial fork of [GILB](https://github.com/AlanRSV/GILB) for listening to a local music library. Gothic puts the last track, its cover and the clock on a monochrome Home screen. Press **PLAY** to resume a saved queue. **MENU** and **BACK** move between Home, Player, Library, Playlists and Settings. In nested lists, BACK goes up one level. Hold BACK in Player for lyrics, the queue or the spectrum.

Version 1.1.0 adds a castle with subtly flickering lights and supports 92 × 92 character animations alongside older 46 × 46 files. When an album has only a large cover, Home now builds its own thumbnail. Menus are in English. The supplied fonts display Cyrillic song titles, artist names and lyrics.

### Installation

**Use only on the 512 MB revision.** Check the hardware revision first. Never rename this image for the 8 GB model. Custom firmware can leave the player unable to boot. This build has been tested in simulation. A physical installation of 1.1.0 is still unverified.

1. Charge the player, back up internal storage and keep the [original FiiO 4.0.0 archive](https://fiio-firmware.fiio.net/ECHO%20MINI/ECHO%20MINI%20V4.0.0.zip) on your computer. Power off and remove the microSD card.
2. Download **BSI-1.1.0-512M.zip** and **SHA256SUMS.txt** from the release. Check the ZIP hash, extract it on your computer and check the IMG hash. The GitHub source archives do not contain the installer.
3. Connect in **USB disk** mode. Copy **MINIV902.IMG** to the root of the player's internal storage. Move any other update images off that drive. Keep the filename unchanged. Safely eject and disconnect.
4. Stock firmware may start the update automatically. On BSI, use the prompt or **Settings → System → Firmware update**. Verify the name, **5120 KiB** and SHA-256 before pressing **PLAY**. Press **BACK** if anything differs. Leave power on and do not reset during writing. On BSI, wait for **Update done (cleanup 0)** and follow the power-cycle prompt.
5. Check **Settings → System → About → BSI 1.1.0**. Reconnect in USB disk mode and merge **BSI/** and **GILB/** from the ZIP into the internal root. Replace the matching theme, font and animation files only. Keep your existing GILB.TXT, playlists and other files. Safely eject. This second connection lets BSI apply GILB/LOOK.TXT. For an existing Gothic setup, you can copy just BSI/HOME.BSM and BSI/CHAR.BSM to keep your fonts.
6. If the castle is missing, choose **Settings → Display → Look → Gothic**, enable **Idle screen** and check the paths below. Play one song and check USB before reinserting the card with the player off.

### Everyday use and recovery

- **Settings → Display → Clock** cycles through 12-hour, 24-hour and Off with PLAY. Home animation, Character motion and Text scrolling can be switched off independently.
- **Character instead of cover?** Player looks for `cover112.rgb` or `cover56.rgb` in the album folder. The album grid needs the 56 px file. Keep one album per folder. Convert a cover JPG or embedded art on your computer with the command below and copy both RGB files beside the tracks. Reopen the track. For timed lyrics, put `Song.lrc` beside `Song.flac`.
- **Return to stock** while BSI still boots by repeating the update with only the original **MINIV400.IMG** from FiiO for 512 MB. Expect **32768 KiB**. If the player cannot boot, stop and read the [recovery guide](#recovery-links). Decline any request to format the drive.

## Русский

BSI — неофициальная прошивка на основе [GILB](https://github.com/AlanRSV/GILB) для прослушивания своей музыкальной коллекции. На монохромной главной странице Gothic видны часы, обложка и последний трек. **PLAY** продолжает сохранённую очередь. Кнопки **MENU** и **BACK** переключают пять вкладок — главную, плеер, медиатеку, плейлисты и настройки. В списках BACK возвращает на уровень выше. Удерживайте BACK в плеере, чтобы открыть текст песни, очередь или спектр.

В версии 1.1.0 на главной появился замок с едва заметным мерцанием огней. Поддерживаются анимации персонажа 92 × 92 и прежние 46 × 46. Если в папке есть только большая обложка, главная сама создаёт миниатюру. Шрифты из комплекта показывают кириллицу в названиях песен, именах исполнителей и текстах. Меню остаётся на английском.

### Установка

**Только для ревизии 512 МБ.** Сначала уточните версию устройства. Для модели 8 ГБ этот образ не подходит даже после переименования. После неудачной прошивки плеер может перестать загружаться. Версия 1.1.0 проверена в симуляторе, установка на физический плеер пока не подтверждена.

1. Зарядите плеер, скопируйте данные внутренней памяти на компьютер и сохраните [заводской архив FiiO 4.0.0](https://fiio-firmware.fiio.net/ECHO%20MINI/ECHO%20MINI%20V4.0.0.zip). Выключите плеер и извлеките microSD.
2. Скачайте из релиза **BSI-1.1.0-512M.zip** и **SHA256SUMS.txt**. Сверьте хеш ZIP, распакуйте архив на компьютере и проверьте хеш IMG. В архивах GitHub с пометкой Source code готовой прошивки нет.
3. Подключите плеер в режиме **USB disk**. Перенесите старые образы обновлений с внутреннего диска на ПК. Скопируйте в корень внутреннего диска **MINIV902.IMG** без переименования. Безопасно извлеките диск и отсоедините кабель.
4. На заводской прошивке обновление может начаться автоматически. В BSI воспользуйтесь предложением установки или откройте **Settings → System → Firmware update**. Сверьте имя, размер **5120 KiB** и SHA-256. Нажмите **PLAY** для установки или **BACK** при несовпадении. Во время записи не выключайте плеер и не нажимайте RST. В BSI дождитесь **Update done (cleanup 0)** и перезапустите плеер по подсказке.
5. Проверьте **Settings → System → About → BSI 1.1.0**. Снова подключите плеер как USB disk. Объедините папки **BSI/** и **GILB/** из архива с одноимёнными папками в корне внутреннего диска. Замените только совпадающие файлы оформления, шрифтов и анимаций. Сохраните GILB.TXT, плейлисты и остальные файлы. Безопасно извлеките диск, чтобы BSI применила GILB/LOOK.TXT. Если Gothic уже работает, можно заменить только BSI/HOME.BSM и BSI/CHAR.BSM, сохранив свои шрифты.
6. Если замка нет, выберите **Settings → Display → Look → Gothic**, включите **Idle screen** и проверьте пути ниже. Запустите песню и проверьте USB. Перед установкой карты обратно выключите плеер.

### Настройки и возврат на заводскую прошивку

- **Settings → Display → Clock** переключает часы между 12 и 24 часами или скрывает их. Нажимайте PLAY. Анимации главной, персонажа и прокрутку текста можно отключить отдельно.
- **Вместо обложки персонаж?** Плеер ищет `cover112.rgb` или `cover56.rgb` в папке альбома. Для сетки нужен файл 56 px. Храните каждый альбом в отдельной папке. Обработайте встроенные картинки или JPG на компьютере командой ниже, скопируйте оба RGB рядом с музыкой и снова откройте трек. Для синхронного текста положите `Song.lrc` рядом с `Song.flac`.
- **Возврат к заводской версии** при работающей BSI выполняется так же, как обновление. Оставьте в корне только официальный **MINIV400.IMG** для 512 МБ из архива FiiO. Ожидаемый размер **32768 KiB**. Если плеер не загружается, откройте [инструкцию восстановления](#recovery-links). Откажитесь от форматирования диска.

## Files / Файлы

```text
Internal/
├── MINIV902.IMG          (step 3 / шаг 3)
├── BSI/                  (step 5 / шаг 5)
│   ├── HOME.BSM
│   ├── CHAR.BSM
│   └── SPLASH.BSM
└── GILB/
    ├── LOOK.TXT          (consumed on eject / исчезает после применения)
    ├── CJK.BIN
    ├── GOTHIC.BIN
    ├── RETRO.BIN
    ├── SPLASH.RGB
    ├── THEMES/Gothic.txt
    ├── LAYOUTS/Gothic.txt
    └── PHOTOS/Gothic.RGB
```

**Check hashes / Сверка хешей** · PowerShell

```powershell
Get-FileHash .\BSI-1.1.0-512M.zip -Algorithm SHA256
Get-FileHash .\MINIV902.IMG -Algorithm SHA256
```

**Make covers / Создание обложек** · Python 3 + FFmpeg · Run in the source tree / Запуск из корня исходников

```sh
python3 tools/make_covers.py "/path/to/Music"
```

## Recovery links

[Recovery / Восстановление (RU)](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/blob/v1.1.0/bsi/RECOVERY-RU.md) · [Emergency recovery (EN)](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/blob/v1.1.0/docs/DEBRICK-LINUX.md) · [BSI guide / Руководство](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/blob/v1.1.0/bsi/README.md)

## Build / Сборка

Use Linux or WSL with GNU Make, Arm GNU Toolchain (tested with GCC 13.2), Python 3, Pillow and fontTools. Start with a clean checkout of this tag and supply your own stock image. The flashable file is `build/MINIV902.IMG`. The 5 MiB image contains BSI code and modules. Fonts and theme files for Gothic are installed separately.

В Linux или WSL понадобятся GNU Make, Arm GNU Toolchain (проверено с GCC 13.2), Python 3, Pillow и fontTools. Собирайте из чистой копии этого тега со своим заводским образом. Для установки используйте только `build/MINIV902.IMG`. В 5 МиБ помещаются код и модули BSI. Ресурсы Gothic устанавливаются отдельно.

```bash
make -j8 cfw-img BOARD=512m REVERSE_LISTS=1 UPDATE_IMG=MINIV902.IMG STOCK_IMG="/path/to/MINIV400.IMG"
python3 bsi/check-usb.py build/cfw/rechord_ap.elf
python3 bsi/build.py /path/to/fusion-pixel-12px-proportional-ja.bdf --heading /path/to/DejaVuSerif-Bold.ttf --heading-size 12
python3 tools/gilb_pixfont.py ext build/gothic/GILB/RETRO.BIN
python3 bsi/demo-media.py --character /path/to/your.gif
bash bsi/test.sh media
python3 bsi/check-media.py
```

[Suppress the character argument for the demo mascot / Без аргумента --character используется тестовый персонаж](bsi/demo-media.py). Resources / Ресурсы — `build/gothic/GILB` + `build/gothic/media-demo/BSI`.

## Credits / Авторы

BSI builds on **GILB v2026.12.09** and **ReChord**. [Upstream documentation and credits / Документация и авторы GILB](GILB.md#credits) · [GPL-3.0](LICENSE) · [Third-party notices / Сторонние компоненты](THIRD_PARTY.md) · [Fusion Pixel 12 px](https://github.com/TakWolf/fusion-pixel-font/releases/tag/2026.11.10) · [DejaVu Serif Bold](https://dejavu-fonts.github.io/).

[Earlier endurance test / Предыдущий длительный тест](bsi/STAGE26.md) — SDL audio timing exceeded the 3.5% tolerance in WSL, including the control run. Hardware timing remains unverified. В WSL расхождение времени превысило 3,5% и в тесте BSI, и в контрольном запуске SDL. Нужна проверка на устройстве.
