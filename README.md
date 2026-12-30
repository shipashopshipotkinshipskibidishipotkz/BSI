<div align="center">

![BSI Gothic 1.7.5 — горизонтальный плеер и вертикальная блокировка в симуляторе](docs/images/bsi-175/hero.png)

[**Скачать**](#downloads)　·　[Фото и GIF](#media)　·　[Возможности](#new)　·　[Установка](#install)　·　[Studio](#studio)　·　[Восстановление](#recovery)　·　[English](#english)

</div>

# BSI Gothic для SNOWSKY Echo Mini

Неофициальная прошивка на базе [GILB](https://github.com/AlanRSV/GILB) с русским и английским меню. Переключайте ориентацию прямо на плеере, слушайте музыку с синхронным текстом и настраивайте оба макета в **BSI Studio для Windows**.

> [!IMPORTANT]
> Прошивка подходит **только для Echo Mini 512 МБ**. На модель 8 ГБ её устанавливать нельзя. Образ 1.7.5 прошёл программные проверки. На физическом плеере подтверждён запуск 1.7.4-dev. Загрузка 1.7.5 и время работы от батареи на устройстве ещё не проверены.

<a id="downloads"></a>
## Скачать

### Стабильные выпуски

| Задача | Файл | Что внутри |
| --- | --- | --- |
| Первая установка | [**Gothic 1.7.5 · ZIP**](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/download/v1.7.5/BSI-1.7.5-Gothic-512M.zip) | Образ, оформление, шрифты и инструкция на двух языках |
| Обновление Gothic | [**MINIV926.IMG**](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/download/v1.7.5/MINIV926.IMG) | Обе ориентации в одном образе. Сохраните свои папки `BSI` и `GILB` |
| Настройка на Windows | [**Studio 3.5.0 · EXE**](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/download/studio-v3.5.0/BSI-Studio.exe) | Редактор тем и текстов, обложки, диагностика и проверка обновлений |
| Импорт тем | [**Пять тем · ZIP**](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/download/studio-v3.5.0/BSI-Themes-RU.zip) | Шаблоны `.bsitpl`. В Studio 3.5 они уже встроены |

Контрольные суммы SHA-256 для [прошивки](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/download/v1.7.5/SHA256SUMS.txt) и [Studio](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/download/studio-v3.5.0/SHA256SUMS.txt) · [Все выпуски](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases)

<a id="media"></a>
### Предварительные выпуски · Gothic 1.8.1-dev и Studio 3.7

Фон главного экрана и заставка теперь показывают GIF в **320 × 170**. На снимках из симулятора один и тот же кадр. Сравните звёзды над горами, ветви деревьев и отражение луны.

| Экономия · 160 × 85 | Максимум · 320 × 170 |
| :---: | :---: |
| ![Уменьшенный кадр на экране плеера](docs/images/studio-37/scene-half.png) | ![Кадр в полном разрешении экрана](docs/images/studio-37/scene-full.png) |

| Для чего | Скачать | Проверить |
| --- | --- | --- |
| [Gothic 1.8.1-dev](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/tag/v1.8.1-dev) · 512 МБ | [Первая установка · ZIP](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/download/v1.8.1-dev/BSI-1.8.1-dev-Gothic-512M.zip) · [Обновление · MINIV928.IMG](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/download/v1.8.1-dev/MINIV928.IMG) | [SHA-256](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/download/v1.8.1-dev/SHA256SUMS.txt) |
| [Studio 3.7](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/tag/studio-v3.7.0) · Windows | [BSI-Studio.exe](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/download/studio-v3.7.0/BSI-Studio.exe) · [Сравнение качества · HTML](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/download/studio-v3.7.0/compare.html) | [SHA-256](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/download/studio-v3.7.0/SHA256SUMS.txt) |

**Попробуйте «Северное сияние».** Откройте [готовую тему](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/download/studio-v3.7.0/Aurora.bsitpl) в Studio 3.7 или загрузите [исходный GIF](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/download/studio-v3.7.0/aurora.gif) через **Главная → Выбрать файл**. Для новых анимаций выбран «Максимум». В режиме «Экономия» файл занимает вчетверо меньше места. [Подробнее о настройках](bsi/MEDIA.md)

Обе ориентации и воспроизведение музыки проверены в симуляторе. Загрузка 1.8.1-dev, плавность GIF и работа от батареи требуют проверки на физическом плеере.

<a id="new"></a>
## Возможности Gothic

**Один образ для двух положений.** Откройте **Опции → Экран → Поворот** и нажмите **PLAY**. Для вертикального режима поверните корпус против часовой стрелки. Если подключены наушники USB-C, отсоедините их перед поворотом.

| Действие | 320 × 170 · горизонтально | 170 × 320 · вертикально |
| --- | :---: | :---: |
| Следующая / предыдущая вкладка | MENU / BACK | BACK / MENU |
| Выше / ниже в списке | VOL− / VOL+ | VOL+ / VOL− |
| Тише / громче | VOL− / VOL+ | VOL+ / VOL− |

**Три визуализатора.** Удерживайте **BACK** в плеере, чтобы листать виды. После кругового спектра открывается полная обложка. Стрелочные индикаторы каналов убраны. На паузе отрисовка графиков останавливается после затухания.

| Столбчатый спектр | Осциллограф | Круговой спектр |
| :---: | :---: | :---: |
| ![Полосы частот](docs/images/bsi-175/spectrum.png) | ![Форма сигнала](docs/images/bsi-175/scope.png) | ![Круговой спектр](docs/images/bsi-175/radial.png) |

**Обложки и USB.** Плеер подбирает цвет вкладок и шкал по обложке. В полноэкранном режиме подписи исчезают за 2,4 секунды. При работе с кэшем microSD стало меньше повторных загрузок декодера. После выхода из USB-диска плеер отбрасывает накопленные нажатия.

[**Галерея · 22 экрана из симулятора**](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/download/v1.7.5/Preview.html) · [Изменения и проверки](bsi/releases/1.7.5.md) · [Все режимы плеера](bsi/VISUALS.md) · [Поворот и кнопки](bsi/ROTATION.md)

<details>
<summary>Плейлисты, тексты песен и блокировка</summary>

- В разделе **Списки** есть подборки «Недавно добавленные» и «Часто слушаю». В каждой до 50 треков. Для второй учитываются последние 512 прослушиваний. Засчитываются 10 секунд или половина короткого трека.
- Положите `Song.lrc` рядом с `Song.flac` и удерживайте **BACK** в плеере, чтобы увидеть синхронный текст. При активном выходе на наушники USB-C текст и очередь пропускаются.
- Удерживайте **MENU** в плеере для быстрого доступа к обложке, визуализации и блокировке. На заблокированном экране видны часы, заряд и текущая композиция.
- Для блокировки или разблокировки зажмите **VOL+**, нажмите **VOL−**, отпустите обе клавиши и в течение двух секунд нажмите **MENU**.
- В комплекте для первой установки выбран русский язык. Переключение доступно через **Опции → Экран → Язык** или **Settings → Display → Language**.

</details>

<a id="install"></a>
## Установка на 512 МБ

Неудачное обновление может помешать загрузке плеера. Зарядите его, сделайте резервную копию внутренней памяти, сохраните [заводской архив FiiO 4.0.0](https://fiio-firmware.fiio.net/ECHO%20MINI/ECHO%20MINI%20V4.0.0.zip) и прочитайте [инструкцию восстановления](bsi/RECOVERY-RU.md). Выключите плеер и извлеките microSD.

1. **Проверьте файлы.** Скачайте контрольные суммы для выбранной версии — [1.7.5](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/download/v1.7.5/SHA256SUMS.txt) или [1.8.1-dev](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/download/v1.8.1-dev/SHA256SUMS.txt). Если выбрали ZIP, сверьте хеш архива, затем распакуйте его на компьютере. Проверьте образ командой `Get-FileHash .\MINIV928.IMG -Algorithm SHA256` в PowerShell. Для 1.7.5 укажите `MINIV926.IMG`. Архивы GitHub *Source code* содержат только исходники.
2. **Скопируйте IMG.** Подключите плеер к компьютеру в режиме **USB disk**. Перенесите старые образы обновления на компьютер. Оставьте в корне внутреннего диска только один файл обновления с исходным именем. Безопасно извлеките диск и отключите кабель.
3. **Установите прошивку.** Заводская версия может начать обновление автоматически. В BSI откройте **Опции → Система → Обновить прошивку** или **Settings → System → Firmware update**. Проверьте имя, размер **5120 КиБ** и SHA-256. Нажмите **PLAY** для установки или **BACK**, если данные отличаются. Не выключайте плеер и не нажимайте RST во время записи. Дождитесь сообщения об успешном завершении обновления и следуйте подсказке о перезапуске.
4. **Проверьте версию** в **Settings → System → About**.
5. **При первой установке Gothic** снова подключите USB disk. Скопируйте папки `BSI/` и `GILB/` из распакованного ZIP выбранной версии в корень внутренней памяти, объединяя их с существующими. Сохраните свой `GILB.TXT`, плейлисты и музыку. После безопасного извлечения применится `GILB/LOOK.TXT`. Если главная не появилась, выберите **Settings → Display → Look → Gothic** и включите **Idle screen**.
6. Проверьте воспроизведение и USB. Перед возвратом microSD выключите плеер.

<a id="recovery"></a>
## Возврат на заводскую прошивку

Если BSI загружается, используйте обычное обновление с оригинальным **MINIV400.IMG** для 512 МБ из архива FiiO. Ожидаемый размер — **32768 КиБ**. Если плеер не загружается, отклоните предложение форматировать диск и следуйте [инструкции восстановления](bsi/RECOVERY-RU.md).

<a id="studio"></a>
## BSI Studio для Windows

В [Studio 3.7](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/tag/studio-v3.7.0) выберите фото или GIF, перетащите файл на экран или вставьте его через **Ctrl+V**. Кнопка **1:1** показывает детали в масштабе дисплея. **Ctrl+S** сохраняет оригиналы и настройки правки в локальной библиотеке. В экспортируемый шаблон и на плеер попадают только подготовленные изображения.

Выберите одну из пяти тем, примерьте палитру обложки и передвиньте слои мышью или стрелками. Удерживайте **Shift** для шага в десять пикселей. Перед установкой Studio покажет список изменений и сохранит резервную копию на компьютере.

[**Studio 3.7 · предварительная версия**](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/download/studio-v3.7.0/BSI-Studio.exe) · [Studio 3.5.0 · стабильная версия](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/download/studio-v3.5.0/BSI-Studio.exe) · [Исходный код](bsi/studio.py)

![Фон из 24 кадров в полном разрешении в Studio 3.7](docs/images/studio-37/home.png)

| Темы в вертикальном режиме | Диагностика на тестовом журнале |
| :---: | :---: |
| ![Галерея тем](docs/images/studio-35/gallery.png) | ![Версия, очередь и проверка DMA](docs/images/studio-35/diagnostics.png) |

**Проверка обновлений.** Studio считывает версию из журнала плеера или принимает её вручную. Нажмите «Проверить», чтобы найти последний выпуск на GitHub. Для 1.7.5 можно оставить предварительные выпуски выключенными. Сам образ устанавливается через меню плеера.

<details>
<summary>Редактирование обеих ориентаций, темы и тексты LRC</summary>

**Вертикальный редактор.** Выберите **170 × 320** над предпросмотром, откройте **Слои** и перетащите элемент мышью или введите координаты. Можно сравнить изменения с оригиналом и сохранить PNG в размере экрана. Палитра и медиа общие. Переключатель меняет только предпросмотр. Чтобы изменить поворот на Gothic 1.7, выберите «Экран и USB → Ориентация» и установите шаблон.

**Редактор LRC.** Выберите трек, вставьте текст по строкам и запустите воспроизведение клавишей F6. Нажимайте F4 в начале каждой фразы. F5 возвращает к метке строки, Ctrl+S сохраняет файл. На плеере держите одноимённый LRC рядом с треком и удерживайте BACK для просмотра текста.

**Галерея тем.** Распакуйте ZIP, откройте «Галерея тем → Импорт» и выберите файл `.bsitpl`. Встроенные темы «Лунная ночь», «Вишня», «Графит», «Север» и «Хвоя» доступны и без импорта. Тему можно переименовать при сохранении, найти по названию и экспортировать.

</details>

<details>
<summary>Подключение, установка оформления и восстановление копии</summary>

### От подключения до готовой темы

1. Запустите `BSI-Studio.exe`, подключите Echo Mini с прошивкой BSI к компьютеру и на плеере выберите **USB disk**. При первом подключении Studio считывает оформление во внутренней памяти. Подключение ничего не записывает. Если вы уже редактируете шаблон, текущий проект останется открыт.
2. В разделе **Шаблоны** можно заново считать тему с плеера, создать новую или открыть сохранённую. Выберите экран и перетащите на него фото или GIF. Подберите кадрирование и яркость. Переключатель **С обложкой / Без обложки** над экраном меняет только предпросмотр.
3. Нажмите **Сохранить** (`Ctrl+S`) для записи в библиотеку на ПК или **Сохранить копию** (`Ctrl+Shift+S`) для нового варианта. **Экспорт** упакует макет, цвета, выбранные настройки, медиа и шрифты в один `.bsitpl`. Его можно открыть на другом ПК через **Импорт** (`Ctrl+O`). Исходники картинок больше не нужны.
4. Проверьте букву диска в карточке **Echo Mini**, нажмите **Установить на плеер** и подтвердите запись. Studio повторно проверяет устройство, создаёт резервную копию на ПК, записывает изменившиеся файлы и сверяет результат. Музыка и прошивка остаются без изменений. Дождитесь сообщения о завершении, безопасно извлеките диск и перезапустите плеер.
5. Чтобы откатить последнюю установку, подключите тот же плеер к этому ПК и выберите **Устройство → Восстановить предыдущий**. Для отмены и повтора правок в редакторе используйте `Ctrl+Z` и `Ctrl+Y`.

**Если Studio показывает «Автономно».** Нужны прошивка с USB-именем BSI ECHO MINI, кабель с передачей данных и режим USB disk. В режиме ЦАП или зарядки внутренний диск недоступен. Studio проверяет модель, тип накопителя и номер логического диска, исключая microSD. Если подключены два подходящих плеера, выберите нужный через «Подключение». Библиотека и копии хранятся в `%LOCALAPPDATA%\BSI Studio`.

</details>

<details>
<summary>Фото, GIF, слои, шрифты и фон Gothic</summary>

### Как добавить фон в Studio 3.7

![Выбор кадра анимации в Studio 3.7](docs/images/studio-37/crop.png)

Откройте **Главная**, **Плеер** или **Заставка** и нажмите **Выбрать файл**. Изображение можно двигать мышью и увеличивать колесом. При необходимости нажмите **Затемнить фон**, чтобы текст оставался читаемым.

Для анимаций доступны пауза, прокрутка и **Взять кадр**. После применения нажмите **Правка** для изменения цвета и кадрирования или **Кадры** для обрезки и отражения. Для Gothic 1.8.0-dev и 1.8.0 Studio уменьшит копию фона и заставки до 160 × 85. Если версия прошивки неизвестна или ниже 1.8.0-dev, Studio подготовит для неё копию анимации в оттенках серого. Цвет в сохранённом шаблоне останется.

[Северное сияние · пример GIF](docs/images/studio-37/aurora.gif) · [Инструкция для Studio 3.7](bsi/MEDIA.md) · [Инструкция для опубликованной Studio 3.5](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/blob/v1.7.5/README.md#studio)

### Что входит в шаблон

| Раздел | Возможности |
| --- | --- |
| Главная | Цветное фото 320 × 170 или GIF до 120 кадров. В Gothic 1.8.1-dev доступны 320 × 170 и 160 × 85. Настраиваются часы, положение, цвет и видимость миниатюры. |
| Плеер | Фото или GIF до 120 кадров, цвет обложек, значок паузы, фон заглушки, названия треков и чтение обложек из тегов. |
| Заставка | Фото или GIF до 28 кадров по 100 мс. Разрешение анимации как на главной. Логотип BSI можно скрыть. |
| Слои | 12 разделов макета. Перетащите элемент мышью или задайте координаты и размеры. Можно менять данные, шрифт, цвет, выравнивание, видимость и порядок слоёв, добавлять подписи, рамки и плашки. |
| Палитра | Четыре готовые палитры, собственные цвета, предпросмотр по обложке, градиенты, контуры, отступы и скругления. |
| Шрифты | Заголовки из TTF или OTF с кириллицей и латиницей, а также GOTHIC.BIN и CJK.BIN. |
| Экран и USB | Ориентация, цвета обложки, яркость, таймер отключения, переходы, прокрутка, скорость анимаций, порядок альбомов и режим USB при подключении. |

Пункт **Как на плеере** сохраняет текущую настройку устройства. Исключённые из шаблона медиа и шрифты остаются на диске. Предпросмотр показывает пример расположения элементов на экране плеера. Раздел [Музыка](#art) работает отдельно с копиями треков и кэшем на плеере или microSD. Аудиофайлы в шаблон не входят.

**Пример из симулятора** · Палитра «Вишня», цветной фон и обложка, встроенная в FLAC.

<img src="docs/images/studio-home.png" width="46%" alt="Цветная главная Gothic"> <img src="docs/images/studio-play.png" width="46%" alt="Экран плеера после установки темы">

### Фон Gothic · Сторчюркан

![Анимация Стокгольмского собора](docs/images/storkyrkan.gif)

[Скачать HOME.BSM](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/download/v1.7.5/HOME.BSM) для плеера или [открыть GIF](docs/images/storkyrkan.gif) в Studio. Сохраните копию своего фона перед заменой.

</details>

<details>
<summary>Запуск из исходников и сборка EXE</summary>

Windows, Python 3.13. Выполните в PowerShell из корня проекта.

```powershell
python -m pip install PyQt6==6.10.2 PyQt6-Qt6==6.10.2 Pillow==12.0.0 fonttools==4.61.0 mutagen==1.47.0 pyinstaller==6.19.0
python bsi/studio.py
Get-ChildItem bsi/test-studio*.py | ForEach-Object { python $_.FullName }
.\bsi\build-studio.ps1
```

Скрипт собирает `build/studio-3.7/BSI-Studio.exe` и запускает проверку встроенных ресурсов с ключом `--self-test`. Для проверки не нужен подключённый плеер.

</details>

## Справочник

<a id="phone"></a>
<details>
<summary>Mobile DAC · подключение к телефону по USB-C</summary>

<img src="docs/images/mobile-dac.gif" width="480" alt="Выбор Mobile DAC при подключении кабеля в симуляторе">

1. В **Settings → USB** выключите **USB-C earphones**. В **On cable connect** выберите **Ask** для меню при подключении или **Mobile DAC** для автоматического входа.
2. Разблокируйте телефон и подключите его кабелем USB-C с передачей данных. В меню **USB cable** выберите **Mobile DAC** и нажмите **PLAY**. Без выбора через 10 секунд включается **Charge only**.
3. Подключите наушники к плееру, уменьшите громкость и запустите трек на телефоне. Экран показывает `idle` при ожидании и `PCM` с действующей разрядностью и частотой при воспроизведении. **BACK** завершает сеанс.

| Режим соединения UAC2 | Частоты стерео PCM, кГц | Разрядность |
| --- | --- | --- |
| USB Full Speed | 44,1 · 48 · 88,2 · 96 | 16 / 24 / 32 бит |
| USB High Speed | 44,1 · 48 · 88,2 · 96 · 176,4 · 192 | 16 / 24 / 32 бит |

**Формат выбирает телефон.** Прошивка передаёт полученные отсчёты в I²S без программного пересчёта частоты. Если приложение поддерживает вывод с исходной частотой записи, выберите его. Показание 32 бит описывает формат передачи. Качество зависит также от записи и обработки на телефоне.

Если меню не появилось, отсоедините кабель, запустите **Settings → USB → Mobile DAC** и подключите телефон в течение 60 секунд. При `No host` проверьте разблокировку и кабель. При `idle` проверьте устройство вывода в телефоне. На платах с управляемой зарядкой плеер использует собственную батарею. **Always charges** означает, что он продолжает брать питание по USB.

Для передачи файлов верните **On cable connect → Ask** и выберите **USB disk** при следующем подключении.

</details>

<a id="art"></a>
<details>
<summary>Обложки · форматы и кэш 112 × 112</summary>

Включите **Settings → Display → Embedded art**. Скопируйте трек со встроенной картинкой. Два трека в одной папке могут показывать разные обложки. Плеер читает теги при открытии трека. Одинаковые вложения могут использовать общую миниатюру. На карте только для чтения доступны ранее сохранённые миниатюры.

**Добавить свою фотографию** · В Studio откройте «Музыка», выберите трек, нажмите «Выбрать фото» и «Сохранить копию трека». Studio запишет квадратный JPEG 560 × 560 в новый аудиофайл без перекодирования звука. Перенесите на плеер именно эту копию.

### Как получить обложки 112 × 112

1. Установите BSI 1.3.2-dev или новее на **Echo Mini 512 МБ**. В разделе **Плеер** проверьте, что обложку не заменяет принудительно выбранное фото или GIF.
2. Подключите плеер в режиме **USB disk**. В Studio 3.5 откройте **Музыка → Найти треки на плеере**. Для карты памяти выберите **Папка** или перетащите папку с треками в окно.
3. Оставьте **Высокое · 112 × 112**. Нажмите **Подготовить на плеере** и подтвердите запись либо **На microSD или в папку** и укажите корень карты. Studio использует обложки из сохранённых тегов всего списка. Подготовка кэша не меняет музыку.
4. Дождитесь отчёта, безопасно извлеките накопитель и заново откройте трек. Для совместимости с прежними версиями на microSD можно подготовить **56 × 56**. На новой прошивке существующая версия 112 × 112 сохраняет приоритет.

| Запасная 56 × 56 | Высокое качество 112 × 112 |
| :---: | :---: |
| ![Обложка из резервной миниатюры](docs/images/bsi-art56.png) | ![Та же обложка из кэша Studio](docs/images/bsi-art112.png) |

Один и тот же тестовый трек в симуляторе 1.3.2-dev. Слева прошивка перешла на запасной размер после повреждения большой картинки. Справа видны тонкие кольца и диагональные линии. В обоих случаях область обложки на экране занимает 92 × 92 пикселя.

В `GILB/ART2` помещается до 1024 записей по 31 КиБ, всего до 31 МиБ без учёта размера кластеров. Карточка на главной использует маленькую копию. При отсутствии подготовленных данных прошивка по-прежнему может прочитать картинку из тегов и сохранить миниатюру в `GILB/ART1` на microSD. [Форматы, очистка и проверка кэша](bsi/ARTWORK.md).

| Аудиофайл | Где прошивка ищет картинку |
| --- | --- |
| MP3 | ID3v2.2 `PIC`, ID3v2.3/2.4 `APIC` |
| FLAC | Блок `PICTURE` |
| M4A, включая AAC и ALAC | MP4 `covr`, включая метаданные после аудиоданных |
| WAV и AIFF | ID3 с вложенной картинкой |

- Поддерживаются baseline JPEG до 2048 × 2048 и PNG до 1024 × 1024 без чересстрочной развёртки, 8 бит на канал, RGB, RGBA, палитра и оттенки серого с альфа-каналом или без него. Для progressive JPEG доступна упрощённая миниатюра по первому совместимому проходу. Лимит одной картинки — 2 МиБ. Для предсказуемого результата используйте квадратный baseline JPEG, например 600 × 600.
- **Player** использует подготовленную обложку 112 × 112 или автоматически полученную миниатюру 56 × 56. **Home** вписывает маленькую копию в карточку 32 × 32. **Library → Albums** показывает обложку первого трека альбома. Загрузка обложек приостанавливается на время индексации. Некоторые большие картинки и обложки в конце M4A могут пропускаться.
- Если встроенная картинка отсутствует или не читается, остаётся поддержка `cover112.rgb` и `cover56.rgb` рядом с треком. Для сетки нужен `cover56.rgb`. Без обложки Gothic показывает инициалы альбома или надпись BSI. В Studio можно установить своё фото или GIF. Если на плеере остался старый файл `BSI/CHAR.BSM`, его показ можно отключить в Studio.

Для неподдерживаемых картинок или версии 1.1.0 можно подготовить RGB на компьютере. Из папки проекта с установленными Python 3 и FFmpeg выполните `python3 tools/make_covers.py "/путь/к/музыке"`. Для этого способа удобнее хранить каждый альбом в своей папке.

</details>

<details>
<summary>Очередь · восстановление после ЦАП и работа с microSD</summary>

При входе в **USB DAC** или **Mobile DAC** плеер сохраняет очередь и время до остановки декодера. После выхода нажмите PLAY, чтобы продолжить трек с поддержкой перемотки. Если следом открыть USB disk без воспроизведения, сохранённое время останется прежним.

Тройное нажатие PLAY в первые три секунды первой песни показывает **Beginning of the queue**. В конце очереди двойное нажатие показывает **End of the queue**. При попытке выйти за границу сохраняется прежнее состояние воспроизведения или паузы.

Чтобы [загрузить в очередь больше 400 песен](bsi/QUEUE.md), после обновления заново выберите трек в All Songs. Удерживайте MENU на песне, чтобы поставить её следующей или в конец очереди. [Диагностика в Studio](bsi/STUDIO-DIAGNOSTICS.md) показывает, когда плеер терял связь с картой и как восстановилась очередь.

После обновления с 1.4.0-rc1 до 1.4.0-rc2 один Echo Mini 512 МБ восстановил полную очередь из 571 трека в Shuffle, начал воспроизведение и сохранил позицию при входе в USB disk. В симуляторе прошли 286 переключений без потери microSD. Там же проверены кнопки на границах очереди и сохранение позиции при переходе из DAC в USB disk. [Подробности и план проверки](bsi/QUEUE.md).

После ошибки записи сообщение `Lists on Internal: SD read-only` означает, что плеер продолжает читать карту, а списки сохраняет во внутренней памяти. [Как работает восстановление](bsi/ARTWORK.md#переключение-треков-с-microsd).

</details>

<a id="architecture"></a>
<details>
<summary>Как устроена прошивка</summary>

В актуальной ветке Gothic объединены аудиодвижок, интерфейс, хранение медиатеки и редактор оформления для ПК.

| Подсистема | Как работает |
| --- | --- |
| [Аудиодвижок](firmware/audio/audio.c) | Ядро A читает аудиофайл в кольцевой буфер, ядро B декодирует звук. DMA передаёт PCM через I²S на ЦАП. Обработка аудио предшествует обновлению интерфейса. |
| [Интерфейс Gothic](firmware/ui/gothic_tabs.c) | Пять вкладок и диагональный переход из восьми кадров (240 мс в режиме Normal). При нехватке аудиоданных переход завершается без ожидания, чтобы снизить нагрузку на воспроизведение. |
| [Каталоги перевода](firmware/ui/words.def) | При сборке формируются два модуля с одинаковой разметкой строк. В памяти плеера находится только активный язык. |
| [Автоматические плейлисты](firmware/services/smart.c) | Подборки строятся по индексу выбранного накопителя. История прослушиваний хранится локально в `GILB/PLAYS.BIN`. |
| [Новые режимы](firmware/ui/stage.c) | Модуль загружается по запросу. Оба спектра используют один алгоритм БПФ. Осциллограф отображает сумму каналов. |
| [Медиа и анимации](firmware/ui/bsi_media.c) | Ресурсы заставки, фона и пользовательской картинки хранятся отдельно от прошивки. BSM1 поддерживает старые темы, цветные фото и с 1.8.0-dev цветные анимации. С 1.8.1-dev режим 4 хранит полноразмерные кадры 320 × 170. Для экономии RAM отрисовка читает только нужные строки изображения. |
| [Очередь и восстановление](bsi/QUEUE.md) | Короткая очередь хранится в RAM, длинная подгружается из источника частями. Две копии `GILB/QUEUE.BIN` и `GILB/QUEUE2.BIN` с контрольными суммами сохраняют позицию и порядок. При повреждении свежей используется предыдущая исправная. |
| [Встроенные обложки](bsi/ARTWORK.md) | Изображения извлекаются из тегов с ограничением нагрузки или читаются из кэша. ART2 хранит варианты 56 × 56 и 112 × 112 с отдельными контрольными суммами. При повреждении крупной картинки доступна маленькая. |
| [BSI Studio](bsi/studio.py) | Приложение Python/PyQt6 редактирует шаблоны, преобразует графику и записывает выбранные ресурсы во внутреннюю память. Перед установкой создаётся резервная копия. Музыка и образ прошивки не перезаписываются. |

Один образ содержит обе ориентации. Пользовательские темы и медиа находятся отдельно в каталогах `BSI/` и `GILB/`. Это позволяет менять оформление без повторной прошивки.

</details>

<a id="build"></a>
<details>
<summary>Сборка и тесты / Build and tests</summary>

Linux или WSL, GNU Make, Arm GNU Toolchain 13.2, Python 3, Pillow, FFmpeg и GCC. Для симулятора также нужны SDL2, rsync, dosfstools и mtools. Используйте чистую копию ветки и собственный заводской образ.

```bash
make -j8 sim cfw-img BOARD=512m REVERSE_LISTS=1 PORTRAIT=0 UPDATE_IMG=MINIV926.IMG STOCK_IMG="/path/to/MINIV370.IMG"
python3 bsi/check-usb.py build/cfw/rechord_ap.elf
python3 bsi/test-catalog.py build/MINIV926.IMG
python3 bsi/test-art.py
python3 bsi/bench-art.py
python3 bsi/test-tracks.py  # requires Mutagen
bash bsi/test-sd-queue.sh
bash bsi/test-library.sh
bash bsi/test-queue-save.sh
bash bsi/test-queue-audio.sh
sha256sum build/MINIV926.IMG
```

Для сборки 1.7.5 используйте тег `v1.7.5`. В исходниках 1.8.1-dev задайте `UPDATE_IMG=MINIV928.IMG` и замените имя образа в командах проверки. Параметр `PORTRAIT=1` выбирает вертикальное положение по умолчанию. [Проверка обеих ориентаций в одном образе](bsi/ROTATION.md) · [Сценарий проверки визуализаторов](bsi/VISUALS.md).

Для проверки очереди с 571 треком соберите симулятор командой `make -j8 sim BOARD=512m REVERSE_LISTS=1` и после подготовки ресурсов Gothic запустите `bash bsi/test-queue-library.sh`. Для проверки границ очереди и сохранения позиции при входе в режим ЦАП запустите `bash bsi/test-dac-queue.sh`.

Для проверки кэша и экранов после подготовки ресурсов Gothic запустите `bash bsi/test-hd-art.sh`, `bash bsi/test-sd-art.sh`, `bash bsi/test-mobile.sh`, `bash bsi/test-style.sh` и `bash bsi/test-art-playback.sh`. Нужны также mutagen и metaflac. Снимки появятся в `build/gothic/`.

</details>

<a id="english"></a>
## English

**Preview** · [Gothic 1.8.1-dev for the 512 MB model](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/tag/v1.8.1-dev) · [Studio 3.7 for Windows](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/tag/studio-v3.7.0)

The latest preview renders animated Home and startup images at 320 × 170. Studio keeps the originals on your PC. [Download the comparison](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/download/studio-v3.7.0/compare.html) and open it locally to inspect both modes. The preview image is `MINIV928.IMG`. Both orientations passed simulator tests. Hardware boot, playback and battery life still need verification.

**Stable releases**

[**Gothic 1.7.5**](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/tag/v1.7.5) · [Firmware ZIP](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/download/v1.7.5/BSI-1.7.5-Gothic-512M.zip) · [MINIV926.IMG](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/download/v1.7.5/MINIV926.IMG) · [SHA-256](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/download/v1.7.5/SHA256SUMS.txt) · [Studio 3.5](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/tag/studio-v3.5.0)

**Unofficial firmware for the SNOWSKY Echo Mini 512 MB only. Never install on the 8 GB player.** The 1.7.5 image passed simulator and virtual update tests. Boot and battery life on this version still need hardware testing. The last confirmed boot on a physical player was 1.7.4-dev.

1. Back up internal storage, keep the correct stock image available, charge the player, power it off and remove the microSD. Verify SHA-256 before copying the update.
2. Keep one update image at the root of internal storage. Use `MINIV926.IMG` for 1.7.5 or `MINIV928.IMG` for 1.8.1-dev. Eject safely. Stock firmware may start automatically. In BSI use **Settings → System → Firmware update**. Check the image details and confirm with **PLAY**. Keep power on and follow the restart prompt.
3. On first install merge the supplied `BSI` and `GILB` folders after updating. Keep your own files when upgrading. The package defaults to Russian. Open **Опции → Экран → Язык** and press **PLAY** to switch to English.

**One image for both orientations.** Choose **Settings → Display → Rotation** and press PLAY. Disconnect active USB-C headphones first. Turn the device counterclockwise for portrait. VOL+ lowers the volume and VOL− raises it in portrait. List and tab directions reverse as well. After USB disk mode, buffered key presses are discarded and seeking requires an active or paused stream. The artwork cache checks the SD write delay before reloading the decoder. Hold BACK on the radial spectrum to go straight to full-screen artwork.

Two automatic playlists, cover-based colours, a full-screen cover, a waveform, bar and radial spectra and a lock screen are available in both orientations. Hold MENU in Player for shortcuts or hold BACK to cycle through views. [Firmware changes, controls and limitations](bsi/releases/1.7.5.md#english) · [Studio 3.5 changes and compatibility](bsi/releases/studio-3.5.0.md#english)

<details>
<summary>Studio, Mobile DAC, artwork and recovery</summary>

- **[Studio 3.5 for Windows](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/download/studio-v3.5.0/BSI-Studio.exe)** — Connect a BSI player in USB disk mode for automatic detection. Create a portable .bsitpl template, drag layers, trim animations, edit fonts and apply it with local backup and restore. The Player can prioritize GIFs, show them only when artwork is missing, or hide them entirely since 1.3.1-dev. Import original photos for full-color 320 × 170 Home and splash images or a 92 × 92 custom Player picture. Color splash and Player stills require 1.3.2-dev or later. The interface is in Russian.
- **Mobile DAC** — Disable USB-C earphones. Choose Settings → USB → On cable connect → Ask or Mobile DAC. Unlock your phone and connect a USB data cable. Select Mobile DAC and press PLAY. If the prompt is missing, start Mobile DAC before connecting. Host-selected UAC2 stereo PCM up to 32-bit/96 kHz at Full Speed or 32-bit/192 kHz at High Speed. BACK exits.
- **Artwork** — Enable Embedded art for MP3, FLAC, M4A, WAV and AIFF. The editor can save a new track copy with a 560 × 560 JPEG without re-encoding audio. Use Music to build 112 × 112 `GILB/ART2` records on internal storage or microSD (31 KiB each). The compatible 56 × 56 `GILB/ART1` option is available for older firmware on microSD. Large images and distant tags can exceed the decode budget. Folder RGB covers remain available.
- **Recovery** — Keep the [official 4.0.0 archive](https://fiio-firmware.fiio.net/ECHO%20MINI/ECHO%20MINI%20V4.0.0.zip). A working BSI installation can update back to the original 512 MB `MINIV400.IMG`. If it fails to boot, decline formatting and read [emergency recovery](docs/DEBRICK-LINUX.md).

</details>

---

[Ресурсы Gothic и тесты симулятора](bsi/README.md) · [Ограничения длительного теста SDL](bsi/STAGE26.md) · [GILB и ReChord](GILB.md#credits) · [GPL-3.0](LICENSE) · [Лицензии компонентов](THIRD_PARTY.md)
