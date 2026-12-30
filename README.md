<div align="center">

# BSI Gothic

**SNOWSKY Echo Mini · 512 MB**

Прошивка на базе [GILB](https://github.com/AlanRSV/GILB) для Echo Mini 512 МБ и BSI Studio для Windows.

[**Скачать**](#downloads) · [**Что нового**](#new) · [Studio](#studio) · [Установка](#install) · [Восстановление](#recovery) · [English](#english)

<img src="docs/images/bsi-161/player.png" width="47%" alt="Плеер Gothic с акцентом из обложки"> <img src="docs/images/bsi-161/art.png" width="47%" alt="Та же обложка на весь экран">

<sub>Gothic 1.6.1-dev в симуляторе · обычный вид и полноэкранная обложка</sub>

</div>

<a id="downloads"></a>
## Скачать

> [!IMPORTANT]
> Прошивка предназначена только для **Echo Mini 512 МБ**. На модель **8 ГБ** эти образы устанавливать нельзя.

| Скачать | Комплект | Отдельные файлы |
| --- | --- | --- |
| [Gothic 1.7.5-dev](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/tag/v1.7.5-dev) · обе ориентации | [ZIP с оформлением](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/download/v1.7.5-dev/BSI-1.7.5-dev-Gothic-512M.zip) | [MINIV925.IMG](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/download/v1.7.5-dev/MINIV925.IMG) · [SHA-256](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/download/v1.7.5-dev/SHA256SUMS.txt) |
| [BSI Studio 3.5 для Windows](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/tag/studio-v3.5.0) | [BSI-Studio.exe](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/download/studio-v3.5.0/BSI-Studio.exe) | [Пять тем](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/download/studio-v3.5.0/BSI-Themes-RU.zip) · [SHA-256](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/download/studio-v3.5.0/SHA256SUMS.txt) |

**Оба выпуска предварительные.** Gothic 1.7.5-dev проверена в симуляторе и на виртуальном накопителе. Проверка на физическом плеере пока не проводилась. [Стабильная версия 1.1.0](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/tag/v1.1.0) · [Предыдущая 1.6.2-dev](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/tag/v1.6.2-dev) · [Все выпуски](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases)

При первой установке скачайте ZIP. Для обновления существующего Gothic достаточно IMG. Сохраните настройки, плейлисты и свои темы. Перед установкой сверьте SHA-256 и прочитайте [инструкцию](#install). [Галерея 22 экранов](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/download/v1.7.5-dev/Preview.html) открывается локально в браузере.

<a id="new"></a>
## Что нового в Gothic 1.7.5-dev и Studio 3.5

**Три визуализатора.** В плеере удерживайте BACK для перехода между видами. После кругового спектра сразу открывается полная обложка. Убраны стрелочные индикаторы L/R и расчёт пиков двух каналов. Уровни звука и поведение кнопок громкости сохранены.

**[Studio 3.5](bsi/releases/studio-3.5.0.md).** Пять встроенных тем, сравнение макетов в двух ориентациях, пробная обложка для палитры и перемещение слоёв стрелками. В разделе «Экран и USB» можно настроить поворот плеера. Перед установкой Studio показывает список изменений. Диагностика читает из журнала версию прошивки, состояние DMA, запуск звука и очередь.

**Один образ для двух ориентаций.** Откройте **Опции → Экран → Поворот** и нажмите **PLAY**. Для вертикального режима поверните корпус **против часовой стрелки**, как в 1.7.0-dev. Плеер запоминает выбор. В вертикальном режиме VOL+ уменьшает громкость, VOL− увеличивает. Переходы по спискам и вкладкам также меняют направление. Для смены раскладки отсоедините активные наушники USB-C. [Инструкция, снимки экрана и план проверки на устройстве](bsi/ROTATION.md).

**Обложки и выход из USB.** После режима USB-диска плеер отбрасывает накопленные нажатия и предлагает включить трек перед перемоткой. При переключении музыки с microSD проверка таймера записи миниатюры больше не требует загрузки декодера. В [сравнительном тесте](bsi/ROTATION.md#usb-art) на виртуальной карте число загрузок модулей обложек и интерфейса сократилось с 259 до 15.

**Отрисовка и питание.** В тесте одного перехода Gothic объём вывода на дисплей снизился на 31% по горизонтали и на 23% по вертикали. После затухания на паузе все три визуализатора перестают обновлять график. Изменён порядок запуска DMA и сохранения данных перед обновлением. [Замеры, ограничения и проверка на плеере](bsi/ROTATION.md#rendering).

[Все изменения 1.7.5-dev и результаты проверок](bsi/releases/1.7.5-dev.md)

<details>
<summary>Предыдущий выпуск 1.6.2-dev</summary>

## Что нового в Gothic 1.6.2-dev

Обе сборки получили ещё **2 016 байт свободной оперативной памяти**. Размер очереди и разрешение обложек сохранены.

| Свободная RAM | 1.6.1-dev | 1.6.2-dev |
| --- | ---: | ---: |
| Gothic | 876 Б | **2 892 Б** |
| Gothic Portrait | 1 916 Б | **3 932 Б** |

- **Наушники USB-C.** Драйвер и экраны плеера используют разные области памяти. При активном выходе USB-C удержание BACK переключает визуализаторы, полную обложку и обычный плеер. Текст и очередь в этом режиме пропускаются. Блокировка доступна. Проверено в симуляторе с имитацией занятой памяти USB. Звук через реальные наушники ещё предстоит проверить.
- **Служебные экраны.** Переведены самопроверка, диагностика ЦАП, Hi-Fi, microSD, USB и Bluetooth, запуск программ, обновление и восстановление. Аварийный запуск через VOL− до чтения накопителя остаётся на английском.
- **Вертикальный макет.** В [Studio 3.4](#studio) можно перемещать элементы на экране 170 × 320. Горизонтальные и вертикальные координаты хранятся отдельно.

[Полный список изменений и установка](bsi/releases/1.6.2-dev.md) · [Результаты проверок и ограничения](bsi/STABILITY.md) · [Изменения в Studio](bsi/releases/studio-3.4.0.md)

</details>

## Возможности Gothic

- **Русский интерфейс.** Переключайте язык в **Settings → Display → Language**. В комплекте для первой установки выбран русский. В редакторе названий плейлистов появился русский алфавит. В журнале и аппаратных обозначениях сохраняется английский язык.
- **Автоматические плейлисты.** Вкладка «Списки» показывает до 50 недавно добавленных треков и до 50 самых популярных за последние 512 прослушиваний. Засчитывается 10 секунд воспроизведения или половина короткого трека.
- **Вертикальный Gothic.** В одном образе есть оба макета. Смените ориентацию в разделе **Опции → Экран → Поворот**. В вертикальном режиме поверните корпус против часовой стрелки.
- **Обложки.** Цвет вкладок и шкал подстраивается под картинку. Выключить эффект можно в разделе **Экран → Цвета обложки**. В полноэкранном режиме подписи и шкала исчезают за 2,4 секунды. Если обложки нет, по умолчанию видна статичная монограмма.
- **Звук на экране.** Столбчатый спектр, осциллограф и круговой спектр используют текущий сигнал PCM. Удерживайте **MENU** в плеере для выбора режима и **BACK** для смены вида.
- **Экран блокировки.** На нём видны время, заряд, обложка и текущая композиция. Для разблокировки зажмите VOL+, нажмите VOL−, отпустите обе клавиши и нажмите MENU в течение двух секунд.

<p align="center">
<img src="docs/images/bsi-161/portrait-player.png" width="21%" alt="Вертикальный плеер"> <img src="docs/images/bsi-161/portrait-art.png" width="21%" alt="Полная обложка без подписи"> <img src="docs/images/bsi-161/lyrics.png" width="21%" alt="Текст с синхронизацией"> <img src="docs/images/bsi-161/portrait.png" width="21%" alt="Блокировка с часами и зарядом">
</p>

| Осциллограф | Круговой спектр |
| :---: | :---: |
| ![Осциллограмма](docs/images/bsi-161/scope.png) | ![Спектр](docs/images/bsi-161/radial.png) |

[Галерея из 22 снимков для просмотра в браузере](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/download/v1.7.5-dev/Preview.html) · [Все режимы и кнопки](bsi/VISUALS.md) · [Список изменений и проверки](bsi/releases/1.7.5-dev.md) · [Русский язык и плейлисты](bsi/NEXT.md) · [Mobile DAC](#phone) · [Обложки](#art)

<details>
<summary>Проверки предыдущей версии 1.4.0-rc2 и работа с microSD</summary>

После обновления с RC1 до RC2 один Echo Mini 512 МБ восстановил полную очередь из 571 трека в Shuffle, начал воспроизведение и сохранил позицию при входе в USB disk. В симуляторе прошли 286 переключений без потери microSD. Там же проверены кнопки на границах очереди и сохранение позиции при переходе из DAC в USB disk. [Подробности и план проверки](bsi/QUEUE.md).

После ошибки записи сообщение `Lists on Internal: SD read-only` означает, что плеер продолжает читать карту, а списки сохраняет во внутренней памяти. [Как работает восстановление](bsi/ARTWORK.md#переключение-треков-с-microsd).

</details>

## Интерфейс и управление

<img src="docs/images/bsi-home.png" width="46%" alt="Главная Gothic с часами и собором"> <img src="docs/images/navigation.gif" width="46%" alt="Переход между вкладками в симуляторе">

Пять вкладок объединяют главный экран, плеер, медиатеку, плейлисты и настройки. В выпусках по 1.4.0-rc2 включительно меню доступно только на английском. Шрифты Gothic поддерживают кириллицу в названиях треков и текстах песен.

| Действие | Кнопки |
| --- | --- |
| Переключить Home, Player, Library, Playlists и Settings | MENU вперёд, BACK назад. В вертикальном режиме начиная с 1.7.2-dev наоборот |
| Выбрать пункт или продолжить сохранённую очередь с Home | PLAY |
| Вернуться из вложенного списка | BACK |
| Листать текст, очередь, визуализаторы и обложку | Удерживать BACK в Player |
| Вернуться к обычному виду из полноэкранного режима | Нажать BACK |
| Заблокировать или разблокировать | Удерживая VOL+, нажать VOL−, отпустить обе кнопки и нажать MENU |
| Сменить формат часов или скрыть их | Settings → Display → Clock → PLAY |

Для синхронного текста положите `Song.lrc` рядом с `Song.flac`. Анимацию главной, GIF в плеере и прокрутку текста можно отключить по отдельности.

<a id="architecture"></a>
## Как устроена прошивка

В актуальной ветке Gothic объединены аудиодвижок, интерфейс, хранение медиатеки и редактор оформления для ПК.

| Подсистема | Как работает |
| --- | --- |
| [Аудиодвижок](firmware/audio/audio.c) | Ядро A читает аудиофайл в кольцевой буфер, ядро B декодирует звук. DMA передаёт PCM через I²S на ЦАП. Обработка аудио предшествует обновлению интерфейса. |
| [Интерфейс Gothic](firmware/ui/gothic_tabs.c) | Пять вкладок и диагональный переход из восьми кадров (240 мс в режиме Normal). При нехватке аудиоданных переход завершается без ожидания, чтобы снизить нагрузку на воспроизведение. |
| [Каталоги перевода](firmware/ui/words.def) | При сборке формируются два модуля с одинаковой разметкой строк. В памяти плеера находится только активный язык. |
| [Автоматические плейлисты](firmware/services/smart.c) | Подборки строятся по индексу выбранного накопителя. История прослушиваний хранится локально в `GILB/PLAYS.BIN`. |
| [Новые режимы](firmware/ui/stage.c) | Модуль загружается по запросу. Оба спектра используют один алгоритм БПФ. Осциллограф отображает сумму каналов. |
| [Медиа и анимации](firmware/ui/bsi_media.c) | Ресурсы заставки, фона и пользовательской картинки хранятся отдельно от прошивки. BSM1 поддерживает монохромные кадры и цветные статичные изображения для совместимых экранов. Для экономии RAM отрисовка читает только нужные строки изображения. |
| [Очередь и восстановление](bsi/QUEUE.md) | Короткая очередь хранится в RAM, длинная подгружается из источника частями. Две копии `GILB/QUEUE.BIN` и `GILB/QUEUE2.BIN` с контрольными суммами сохраняют позицию и порядок. При повреждении свежей используется предыдущая исправная. |
| [Встроенные обложки](bsi/ARTWORK.md) | Изображения извлекаются из тегов с ограничением нагрузки или читаются из кэша. ART2 хранит варианты 56 × 56 и 112 × 112 с отдельными контрольными суммами. При повреждении крупной картинки доступна маленькая. |
| [BSI Studio](bsi/studio.py) | Приложение Python/PyQt6 редактирует шаблоны, преобразует графику и записывает выбранные ресурсы во внутреннюю память. Перед установкой создаётся резервная копия; музыка и образ прошивки не перезаписываются. |

Каждый образ содержит код и модули для одной ориентации экрана. Пользовательские темы и медиа находятся отдельно в каталогах `BSI/` и `GILB/`. Это позволяет менять оформление без повторной прошивки.

## Очередь и ЦАП в 1.4.0-rc2

При входе в **USB DAC** или **Mobile DAC** плеер сохраняет очередь и время до остановки декодера. После выхода нажмите PLAY, чтобы продолжить трек с поддержкой перемотки. Если следом открыть USB disk без воспроизведения, сохранённое время останется прежним.

Тройное нажатие PLAY в первые три секунды первой песни показывает **Beginning of the queue**. В конце очереди двойное нажатие показывает **End of the queue**. При попытке выйти за границу сохраняется прежнее состояние воспроизведения или паузы.

Чтобы [загрузить в очередь больше 400 песен](bsi/QUEUE.md), после обновления заново выберите трек в All Songs. Удерживайте MENU на песне, чтобы поставить её следующей или в конец очереди. [Диагностика в Studio 3.2](bsi/STUDIO-DIAGNOSTICS.md) показывает, когда плеер терял связь с картой и как восстановилась очередь.

<a id="studio"></a>
## BSI Studio для Windows

### Studio 3.5

![Предпросмотр динамической палитры в Studio 3.5](docs/images/studio-35/palette.png)

[Встроенные темы, диагностика и настройки установки](bsi/releases/studio-3.5.0.md)

[**Скачать EXE**](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/download/studio-v3.5.0/BSI-Studio.exe) · [Пять тем для импорта](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/download/studio-v3.5.0/BSI-Themes-RU.zip) · [SHA-256](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/download/studio-v3.5.0/SHA256SUMS.txt) · [Исходный код](bsi/studio.py)

**Вертикальный редактор.** Выберите **170 × 320** над предпросмотром, откройте **Слои** и перетащите элемент мышью или введите координаты. Можно сравнить изменения с оригиналом и сохранить PNG в размере экрана. Палитра и медиа общие. Переключатель меняет только предпросмотр. Чтобы изменить поворот на Gothic 1.7, выберите «Экран и USB → Ориентация» и установите шаблон.

![Сравнение вертикальных макетов в Studio 3.5](docs/images/studio-35/gallery.png)

**Редактор LRC.** Выберите трек, вставьте текст по строкам и запустите воспроизведение клавишей F6. Нажимайте F4 в начале каждой фразы. F5 возвращает к метке строки, Ctrl+S сохраняет файл. На плеере держите одноимённый LRC рядом с треком и удерживайте BACK для просмотра текста.

**Галерея тем.** Распакуйте ZIP, откройте «Галерея тем → Импорт» и выберите файл `.bsitpl`. Встроенные темы «Лунная ночь», «Вишня», «Графит», «Север» и «Хвоя» доступны и без импорта. Тему можно переименовать при сохранении, найти по названию и экспортировать.

<img src="docs/images/bsi-161/studio-lyrics.png" width="48%" alt="Редактор времени строк LRC в Studio"> <img src="docs/images/bsi-161/studio-gallery-ru.png" width="48%" alt="Галерея четырёх тем Studio">

**Проверка обновлений.** Studio считывает версию из журнала плеера или принимает её вручную. По нажатию «Проверить» запрашивается список выпусков на GitHub. Чтобы увидеть 1.7.5-dev, включите «Учитывать предварительные выпуски». Скачивание и установка выполняются отдельно.

[Совместимость, горячие клавиши и ограничения](bsi/NEXT.md).

Соберите оформление целиком, сохраните его под своим именем и установите одной кнопкой. Studio работает локально. Без плеера можно начать с любой встроенной темы.

![BSI Studio 3 — создание шаблона, включение GIF вместо обложки, перенос названия трека, смена палитры и сохранение в библиотеку](docs/images/studio.gif)

### От подключения до готовой темы

1. Запустите `BSI-Studio.exe`, подключите Echo Mini с прошивкой BSI к компьютеру и на плеере выберите **USB disk**. При первом подключении Studio считывает оформление во внутренней памяти. Подключение ничего не записывает. Если вы уже редактируете шаблон, текущий проект останется открыт.
2. В разделе **Шаблоны** можно заново считать тему с плеера, создать новую или открыть сохранённую. Выберите экран и перетащите на него фото или GIF. Подберите кадрирование и яркость. Переключатель **С обложкой / Без обложки** над экраном меняет только предпросмотр.
3. Нажмите **Сохранить** (`Ctrl+S`) для записи в библиотеку на ПК или **Сохранить копию** (`Ctrl+Shift+S`) для нового варианта. **Экспорт** упакует макет, цвета, выбранные настройки, медиа и шрифты в один `.bsitpl`. Его можно открыть на другом ПК через **Импорт** (`Ctrl+O`). Исходники картинок больше не нужны.
4. Проверьте букву диска в карточке **Echo Mini**, нажмите **Установить на плеер** и подтвердите запись. Studio повторно проверяет устройство, создаёт резервную копию на ПК, записывает изменившиеся файлы и сверяет результат. Музыка и прошивка остаются без изменений. Дождитесь сообщения о завершении, безопасно извлеките диск и перезапустите плеер.
5. Чтобы откатить последнюю установку, подключите тот же плеер к этому ПК и выберите **Устройство → Восстановить предыдущий**. Для отмены и повтора правок в редакторе используйте `Ctrl+Z` и `Ctrl+Y`.

**Если Studio показывает «Автономно».** Нужны прошивка с USB-именем BSI ECHO MINI, кабель с передачей данных и режим USB disk. В режиме ЦАП или зарядки внутренний диск недоступен. Studio проверяет модель, тип накопителя и номер логического диска, исключая microSD. Если подключены два подходящих плеера, выберите нужный через «Подключение». Библиотека и копии хранятся в `%LOCALAPPDATA%\BSI Studio`.

### Как сохранить чёткость фото

Загрузите оригинал через **Заменить** или перетащите его на нужный экран. Для снимков Studio по умолчанию выбирает цветной режим. Если в старом шаблоне осталось только уменьшенное монохромное изображение, заново откройте исходник. Обновление прошивки само по себе уже потерянные детали не восстановит.

![Редактор фона Studio 3.1 с настоящим размером экрана, часами и карточкой трека](docs/images/studio-photo.png)

| Куда ставите фото | Как настроить |
| --- | --- |
| Главная | **Цветное фото · 320 × 170**. Нажмите **Показать интерфейс** и проверьте, как читаются часы и название трека. |
| Заставка | **Цветное фото** в 320 × 170. При желании скройте логотип. Нужна BSI 1.3.2-dev или новее. |
| Вместо обложки | В разделе **Плеер** загрузите фото и выберите **Фото вместо обложки** или **Фото, если нет обложки**. Цветная область 92 × 92 доступна с 1.3.2-dev. |
| Разные обложки для треков | Включите **Плеер → Брать из тегов** и **Цветные обложки**. Для мелких деталей [подготовьте кэш 112 × 112](#art). |

**Заполнить** обрезает края по пропорциям экрана. **Вписать целиком** сохраняет весь кадр, а **Размытые поля** заполняют свободное место фоном из того же снимка. Потяните фото мышью, выберите масштаб от 100 до 400% и настройте поворот, яркость, контраст, насыщенность и резкость. Параметр **Сгладить градиенты** уменьшает полосы на плавных переходах. Для пиксельной графики его можно выключить.

Нажмите **В шаблон**. Кнопка **1:1** показывает размер экрана без увеличения. Удерживайте **До правок** для сравнения с открытым шаблоном. Кнопка загрузки рядом сохраняет предпросмотр в PNG 320 × 170 или 170 × 320. Для повторной правки сохранённого фото используйте карандаш. Для сильного увеличения лучше взять исходный файл.

Для старой прошивки на заставке и в области обложки выберите **Монохром / GIF**. У анимаций остаются 16 оттенков серого и прежняя частота кадров.

### GIF вместо обложки

Для всех трёх режимов нужна **BSI 1.3.1-dev или новее**. В разделе **Плеер → Область обложки** выберите поведение при воспроизведении. Выбор влияет только на экран плеера. Миниатюра на главной и сетка альбомов продолжают использовать фото трека.

| Режим | Трек с обложкой | Трек без обложки |
| --- | --- | --- |
| GIF, если нет обложки | Обложка | Анимация |
| GIF вместо обложки | Анимация | Анимация |
| Без GIF | Обложка | Обычная заглушка |

Кнопка **Заменить** добавляет собственное изображение, **Пример** возвращает встроенную анимацию Studio. После замены выберите желаемый режим. Для GIF нужна видимая область 92 × 92. Отключите **Движение GIF**, чтобы оставить первый кадр. Кнопка с карандашом позволяет обрезать последовательность, воспроизвести её в обратном порядке, зациклить туда и обратно или отразить по горизонтали.

### Что входит в шаблон

| Раздел | Возможности |
| --- | --- |
| Главная | Цветное фото 320 × 170 в RGB565 или монохромный фон 160 × 85 до 120 кадров. Настраиваются часы, положение, цвет и видимость миниатюры. |
| Плеер | Фото или GIF до 120 кадров, цвет обложек, значок паузы, фон заглушки, названия треков и чтение обложек из тегов. |
| Заставка | Фото или GIF до 28 кадров по 100 мс. Логотип BSI можно скрыть. |
| Слои | 12 разделов макета. Перетащите элемент мышью или задайте координаты и размеры. Можно менять данные, шрифт, цвет, выравнивание, видимость и порядок слоёв, добавлять подписи, рамки и плашки. |
| Палитра | Четыре готовые палитры, собственные цвета, предпросмотр по обложке, градиенты, контуры, отступы и скругления. |
| Шрифты | Заголовки из TTF или OTF с кириллицей и латиницей, а также GOTHIC.BIN и CJK.BIN. |
| Экран и USB | Ориентация, цвета обложки, яркость, таймер отключения, переходы, прокрутка, скорость анимаций, порядок альбомов и режим USB при подключении. |

Пункт **Как на плеере** сохраняет текущую настройку устройства. Исключённые из шаблона медиа и шрифты остаются на диске. Предпросмотр показывает пример расположения элементов на экране плеера. Раздел [Музыка](#art) работает отдельно с копиями треков и кэшем на плеере или microSD. Аудиофайлы в шаблон не входят.

**Пример из симулятора** · Палитра «Вишня», цветной фон и обложка, встроенная в FLAC.

<img src="docs/images/studio-home.png" width="46%" alt="Цветная главная Gothic"> <img src="docs/images/studio-play.png" width="46%" alt="Экран плеера после установки темы">

<details>
<summary>Запуск из исходников и сборка EXE</summary>

Windows, Python 3.13. Выполните в PowerShell из корня проекта.

```powershell
python -m pip install PyQt6==6.10.2 PyQt6-Qt6==6.10.2 Pillow==12.0.0 fonttools==4.61.0 mutagen==1.47.0 pyinstaller==6.19.0
python bsi/studio.py
Get-ChildItem bsi/test-studio*.py | ForEach-Object { python $_.FullName }
.\bsi\build-studio.ps1
```

Скрипт собирает `build/studio-3.5/BSI-Studio.exe` и запускает проверку встроенных ресурсов с ключом `--self-test`. Для проверки не нужен подключённый плеер.

</details>

### Фон Gothic · Сторчюркан

![Анимация Стокгольмского собора](docs/images/storkyrkan.gif)

[Скачать HOME.BSM](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/download/v1.7.5-dev/HOME.BSM) для плеера или [открыть GIF](docs/images/storkyrkan.gif) в Studio. Сохраните копию своего фона перед заменой.

<a id="install"></a>
## Установка на 512 МБ

Неудачное обновление может помешать загрузке плеера. Зарядите его, сделайте резервную копию внутренней памяти, сохраните [заводской архив FiiO 4.0.0](https://fiio-firmware.fiio.net/ECHO%20MINI/ECHO%20MINI%20V4.0.0.zip) и прочитайте [инструкцию восстановления](bsi/RECOVERY-RU.md). Выключите плеер и извлеките microSD.

1. **Подготовьте образ.** Для 1.7.5-dev скачайте [SHA256SUMS.txt](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/download/v1.7.5-dev/SHA256SUMS.txt). Если скачали ZIP, проверьте его хеш и распакуйте архив на компьютере. Сверьте хеш `MINIV925.IMG` перед копированием. Для других версий возьмите файлы и контрольные суммы со страницы соответствующего выпуска. В архиве GitHub Source code готового образа нет.
2. **Скопируйте IMG.** Подключите плеер к компьютеру в режиме **USB disk**. Перенесите старые образы обновления на компьютер. Оставьте в корне внутреннего диска только один файл обновления с исходным именем. Безопасно извлеките диск и отключите кабель.
3. **Установите прошивку.** Заводская версия может начать обновление автоматически. В BSI откройте **Опции → Система → Обновить прошивку** или **Settings → System → Firmware update**. Проверьте имя, размер **5120 КиБ** и SHA-256. Нажмите **PLAY** для установки или **BACK**, если данные отличаются. Не выключайте плеер и не нажимайте RST во время записи. Дождитесь сообщения об успешном завершении обновления и следуйте подсказке о перезапуске.
4. **Проверьте версию** в **Settings → System → About**. Для возврата стандартного фона в Studio сохраните копию темы, откройте «Главная → GIF или монохром → Пример» и установите шаблон.
5. **При первой установке Gothic** снова подключите USB disk. Скопируйте папки `BSI/` и `GILB/` из распакованного ZIP выбранной версии в корень внутренней памяти, объединяя их с существующими. Сохраните свой `GILB.TXT`, плейлисты и музыку. После безопасного извлечения применится `GILB/LOOK.TXT`. Если главная не появилась, выберите **Settings → Display → Look → Gothic** и включите **Idle screen**.
6. Проверьте воспроизведение и USB. Перед возвратом microSD выключите плеер.

Для сверки SHA-256 в PowerShell запустите `Get-FileHash .\MINIV925.IMG -Algorithm SHA256`. Для другой версии или ZIP подставьте имя своего файла.

<a id="recovery"></a>
## Возврат на заводскую прошивку

Если BSI загружается, используйте обычное обновление с оригинальным **MINIV400.IMG** для 512 МБ из архива FiiO. Ожидаемый размер — **32768 КиБ**. Если плеер не загружается, отклоните предложение форматировать диск и следуйте [инструкции восстановления](bsi/RECOVERY-RU.md).

<a id="phone"></a>
## Mobile DAC · подключение по USB-C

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

<a id="art"></a>
## Как работают обложки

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

<a id="english"></a>
## English

[**Gothic 1.7.5-dev**](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/tag/v1.7.5-dev) · [Firmware ZIP](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/download/v1.7.5-dev/BSI-1.7.5-dev-Gothic-512M.zip) · [MINIV925.IMG](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/download/v1.7.5-dev/MINIV925.IMG) · [SHA-256](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/download/v1.7.5-dev/SHA256SUMS.txt) · [Studio 3.5](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/tag/studio-v3.5.0)

**One image for both orientations.** Choose **Settings → Display → Rotation** and press PLAY. Disconnect active USB-C headphones first. Turn the device counterclockwise for portrait. VOL+ lowers the volume and VOL− raises it in portrait. List and tab directions reverse as well. After USB disk mode, buffered key presses are discarded and seeking requires an active or paused stream. The artwork cache checks the SD write delay before reloading the decoder. Hold BACK on the radial spectrum to go straight to full-screen artwork.

**Development build for Echo Mini 512 MB only.** This image has been tested in simulation. Physical operation is still unverified. Keep only MINIV925.IMG at the root of internal storage. On first installation merge the supplied BSI and GILB folders after updating. Keep your own settings when upgrading. The supplied settings enable Russian. To select English, open **Опции → Экран → Язык** and press PLAY.

Two automatic playlists, cover-based colours, a full-screen cover, a waveform, bar and radial spectra and a lock screen are available in both orientations. Hold MENU in Player for shortcuts or hold BACK to cycle through views. [Firmware changes, controls and limitations](bsi/releases/1.7.5-dev.md#english) · [Studio 3.5 changes and compatibility](bsi/releases/studio-3.5.0.md#english)

**BSI Gothic is an unofficial GILB fork for the 512 MB Echo Mini only.** Check your model, charge the player, back up internal storage and remove the microSD while powered off. Custom firmware can prevent booting.

One 512 MB player updated from RC1 to RC2, restored all 571 songs in Shuffle, started playback and saved its position on entering USB disk. Simulator checks covered 286 track changes without card loss, queue boundaries and resume across DAC and USB disk.

- **[1.4.0-rc2](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/tag/v1.4.0-rc2)** saves the queue and position before USB DAC or Mobile DAC stops playback. Press PLAY after leaving DAC to resume seekable files. Previous at the start of the queue now shows “Beginning of the queue” and keeps the original playback or pause state. [Queue controls and limitations](bsi/QUEUE.md#english) · [Full ZIP](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/download/v1.4.0-rc2/BSI-1.4.0-rc2-512M.zip) · [Update image](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/download/v1.4.0-rc2/MINIV911.IMG) · [SHA-256](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/download/v1.4.0-rc2/SHA256SUMS.txt)
- **[Release 1.1.0](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/tag/v1.1.0)** includes `MINIV902.IMG`, Gothic assets and folder-based covers. Follow the [English installation guide](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/blob/v1.1.0/README.md#english).
- **[1.3.3-dev](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/tag/v1.3.3-dev)** fixes false microSD disconnects during track changes and keeps the queue when the same card recovers in read-only mode. [Full ZIP](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/download/v1.3.3-dev/BSI-1.3.3-dev-512M.zip) for first install, [MINIV909.IMG](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/download/v1.3.3-dev/MINIV909.IMG) for existing Gothic setups. Verify [SHA-256](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/download/v1.3.3-dev/SHA256SUMS.txt). Keep only one update image at the internal drive root. Safely eject, update via Settings → System → Firmware update and leave power on until complete. After first install merge `BSI/` and `GILB/` from the ZIP into internal storage.
- **[Studio 3.5 for Windows](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/download/studio-v3.5.0/BSI-Studio.exe)** — Connect a BSI player in USB disk mode for automatic detection. Create a portable .bsitpl template, drag layers, trim animations, edit fonts and apply it with local backup and restore. The Player can prioritize GIFs, show them only when artwork is missing, or hide them entirely since 1.3.1-dev. Import original photos for full-color 320 × 170 Home and splash images or a 92 × 92 custom Player picture. Color splash and Player stills require 1.3.2-dev or later. The interface is in Russian.
- **Mobile DAC** — Disable USB-C earphones. Choose Settings → USB → On cable connect → Ask or Mobile DAC. Unlock your phone and connect a USB data cable. Select Mobile DAC and press PLAY. If the prompt is missing, start Mobile DAC before connecting. Host-selected UAC2 stereo PCM up to 32-bit/96 kHz at Full Speed or 32-bit/192 kHz at High Speed. BACK exits.
- **Artwork** — Enable Embedded art for MP3, FLAC, M4A, WAV and AIFF. The editor can save a new track copy with a 560 × 560 JPEG without re-encoding audio. Use Music to build 112 × 112 `GILB/ART2` records on internal storage or microSD (31 KiB each). The compatible 56 × 56 `GILB/ART1` option is available for older firmware on microSD. Large images and distant tags can exceed the decode budget. Folder RGB covers remain available.
- **Recovery** — Keep the [official 4.0.0 archive](https://fiio-firmware.fiio.net/ECHO%20MINI/ECHO%20MINI%20V4.0.0.zip). A working BSI installation can update back to the original 512 MB `MINIV400.IMG`. If it fails to boot, decline formatting and read [emergency recovery](docs/DEBRICK-LINUX.md).

### Implementation overview

BSI is a source-level GILB fork, not just a replacement graphics pack for stock firmware. Core A feeds the audio input ring; core B decodes it, and DMA streams PCM over I²S to the DAC. The Gothic UI has five tabs and a 240 ms transition at normal speed; it skips motion when the audio buffer needs data. Media rendering reads only the needed rows rather than allocating a full image buffer. Long queues are paged in from their source, and two checksummed snapshots protect the saved playback position and order. The ART2 cache holds 56 × 56 and 112 × 112 artwork variants, and Studio is a separate Python/PyQt6 editor that installs resources with backup and restore, without reflashing the device.

See the [source-level overview](#architecture), [queue internals](bsi/QUEUE.md#english) and [artwork details](bsi/ARTWORK.md).

<a id="build"></a>
## Сборка и тесты / Build and tests

Linux или WSL, GNU Make, Arm GNU Toolchain 13.2, Python 3, Pillow, FFmpeg и GCC. Для симулятора также нужны SDL2, rsync, dosfstools и mtools. Используйте чистую копию ветки и собственный заводской образ.

```bash
make -j8 sim cfw-img BOARD=512m REVERSE_LISTS=1 PORTRAIT=0 UPDATE_IMG=MINIV925.IMG STOCK_IMG="/path/to/MINIV370.IMG"
python3 bsi/check-usb.py build/cfw/rechord_ap.elf
python3 bsi/test-catalog.py build/MINIV925.IMG
python3 bsi/test-art.py
python3 bsi/bench-art.py
python3 bsi/test-tracks.py  # requires Mutagen
bash bsi/test-sd-queue.sh
bash bsi/test-library.sh
bash bsi/test-queue-save.sh
bash bsi/test-queue-audio.sh
sha256sum build/MINIV925.IMG
```

В исходниках 1.7.5-dev `PORTRAIT=1` выбирает вертикальное положение по умолчанию. [Проверка обеих ориентаций в одном образе](bsi/ROTATION.md) · [Сценарий проверки визуализаторов](bsi/VISUALS.md).

Для проверки очереди с 571 треком соберите симулятор командой `make -j8 sim BOARD=512m REVERSE_LISTS=1` и после подготовки ресурсов Gothic запустите `bash bsi/test-queue-library.sh`. Для проверки границ очереди и сохранения позиции при входе в режим ЦАП запустите `bash bsi/test-dac-queue.sh`.

Для проверки кэша и экранов после подготовки ресурсов Gothic запустите `bash bsi/test-hd-art.sh`, `bash bsi/test-sd-art.sh`, `bash bsi/test-mobile.sh`, `bash bsi/test-style.sh` и `bash bsi/test-art-playback.sh`. Нужны также mutagen и metaflac. Снимки появятся в `build/gothic/`.

[Ресурсы Gothic и тесты симулятора](bsi/README.md) · [Ограничения длительного теста SDL](bsi/STAGE26.md) · [GILB и ReChord](GILB.md#credits) · [GPL-3.0](LICENSE) · [Лицензии компонентов](THIRD_PARTY.md)
