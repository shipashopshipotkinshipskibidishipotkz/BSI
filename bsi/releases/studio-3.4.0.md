# BSI Studio 3.4 · Windows

## Русский

[**Скачать BSI-Studio.exe**](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/download/studio-v3.4.0/BSI-Studio.exe) · [Четыре темы](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/download/studio-v3.4.0/BSI-Themes-RU.zip) · [SHA-256](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/download/studio-v3.4.0/SHA256SUMS.txt) · [Прошивка 1.6.2-dev](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/tag/v1.6.2-dev)

Предварительный выпуск для Windows с русским интерфейсом. Теперь в одном шаблоне можно редактировать оба варианта Gothic. Чтобы начать, выберите **170 × 320** над предпросмотром, откройте **Слои**, выберите экран и перетащите элемент.

![Вертикальный макет в Studio 3.4](https://raw.githubusercontent.com/shipashopshipotkinshipskibidishipotkz/BSI/studio-v3.4.0/docs/images/bsi-162/studio-portrait.png)

### Что изменилось с 3.3

- **Две ориентации.** Предпросмотр, миниатюры экранов и области выделения учитывают размеры 320 × 170 и 170 × 320. Экспорт PNG сохраняет точные размеры выбранного экрана.
- **Редактор слоёв.** Элементы можно перемещать мышью или задавать координаты вручную. На главной странице отдельно настраивается миниатюра трека. Работают сравнение с исходным шаблоном, сброс экрана, отмена и повтор. При отмене сохраняется выбранная ориентация.
- **Независимые координаты.** Горизонтальная раскладка хранится в `GILB/LAYOUTS/Gothic.txt`, вертикальная в `GILB/PORTRAIT.TXT`. Общими остаются цвета, шрифты и медиа. На вертикальном экране фон и заставка показывают центральный квадрат 170 × 170.
- **Совместимость.** При импорте, экспорте, установке и восстановлении учитывается вертикальная раскладка. Studio проверяет оба макета перед записью. Если старый шаблон не содержит вертикального макета, существующий файл на плеере сохраняется.

Переключатель меняет макет в редакторе. Для отображения собственной вертикальной раскладки на устройстве нужна **Gothic Portrait 1.6.2-dev** с темой Gothic. Для шаблонов с вертикальной раскладкой используйте Studio 3.4 или новее. Перед записью сохраните копию оформления. Studio не устанавливает прошивку.

В отдельном ZIP находятся «Вишня», «Графит», «Север» и «Хвоя». Распакуйте архив и выберите **Галерея тем → Импорт**. Все четыре шаблона проверены в 3.4.

Пройдены 59 тестов Studio и самопроверка собранного EXE. Проверены перетаскивание и точные размеры предпросмотра, сохранение, повторное открытие, установка и восстановление шаблонов в тестовой папке. [Инструкция по макетам](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/blob/v1.6.2-dev/bsi/STABILITY.md) · [Горячие клавиши и обновления](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/blob/v1.6.2-dev/bsi/NEXT.md) · [Изменения в коде](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/compare/studio-v3.3.0...studio-v3.4.0)

## English

[**Windows executable**](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/download/studio-v3.4.0/BSI-Studio.exe) · [Four sample themes](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/download/studio-v3.4.0/BSI-Themes-RU.zip) · [SHA-256](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/download/studio-v3.4.0/SHA256SUMS.txt)

This Windows prerelease has a Russian interface. Choose **170 × 320** above the preview and open **Слои** (Layers) to edit the portrait layout.

- Switch between landscape and portrait previews, drag layers, position the Home thumbnail, compare with the original and export a PNG at native resolution. Undo and redo retain the selected orientation.
- The two layouts use separate coordinates and share colours, fonts and media. Both layouts are validated before installation. Gallery import, export, backup and restore support portrait data. Older templates preserve an existing portrait file.
- The installed firmware determines screen orientation. Custom portrait layouts need [Gothic Portrait 1.6.2-dev](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/tag/v1.6.2-dev) with the Gothic theme. Use Studio 3.4 or later to open templates that include a portrait layout. Firmware installation remains manual.

All 59 Studio tests, the packaged EXE self-test and import checks for all four bundled themes passed. Device installation and recovery were tested using a local fixture.
