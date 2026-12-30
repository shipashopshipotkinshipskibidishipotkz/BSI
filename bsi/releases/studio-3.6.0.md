# BSI Studio 3.6 · Редактор фото и GIF для Windows

**Предварительный выпуск.** В Studio 3.6 можно настроить цветной фон и увидеть его с часами и карточкой трека до установки на плеер.

[Скачать EXE](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/download/studio-v3.6.0/BSI-Studio.exe) · [Тема «Северное сияние»](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/download/studio-v3.6.0/Aurora.bsitpl) · [Пример GIF](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/download/studio-v3.6.0/aurora.gif) · [SHA-256](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/download/studio-v3.6.0/SHA256SUMS.txt) · [Gothic 1.8.0-dev](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/tag/v1.8.0-dev)

![Предпросмотр фона в Studio 3.6](../../docs/images/studio-36/home.png)

## Работа с изображениями

- Выберите файл, перетащите его на экран или карточку справа либо нажмите Ctrl+V. Studio сама распознаёт фото и анимацию.
- Перемещайте изображение мышью и меняйте масштаб колесом. Двойной щелчок возвращает исходное кадрирование. Кнопка «Затемнить фон» помогает сделать надписи читаемыми.
- Поставьте GIF на паузу, выберите момент и нажмите «Взять кадр», чтобы сохранить фотографию. Кнопка «Правка» позволяет заново кадрировать сохранённую анимацию без исходника.
- В шаблоне можно держать и фото, и анимацию для главной. На устройство записывается только активный фон. При экспорте в `.bsitpl` сохраняются оба варианта.

![Выбор кадра в редакторе](../../docs/images/studio-36/crop.png)

## Совместимость и проверки

Для цветных GIF нужна Gothic 1.8.0-dev или новее. Если установлен более ранний выпуск или версия не определена, перед записью Studio предупредит о преобразовании анимации в оттенки серого. Цветной шаблон остаётся на компьютере. Для новых цветных анимаций используйте Studio 3.6 или новее. [Подробная инструкция](../MEDIA.md)

В Windows прошли 77 тестов и самопроверка EXE. Запись и восстановление проверены на виртуальных накопителях. Физическая установка этой версии на Echo Mini ещё не проверена.

## English

**Windows preview, Russian interface.** Open, drop or paste an image on Home, Player or the startup screen. Preview the animation, extract a still or edit saved frames without the original GIF. Import `Aurora.bsitpl` to try the sample theme.

Colour animations require Gothic 1.8.0-dev or later. For older or unidentified firmware, Studio prepares a grayscale copy for installation and keeps the colour template on the PC. All 77 Windows tests and the packaged EXE self-check passed. Device installation was tested on virtual volumes only.
