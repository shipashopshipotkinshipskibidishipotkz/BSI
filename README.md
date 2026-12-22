# BSI Gothic · SNOWSKY Echo Mini 512 МБ

> **Gothic — тестовая тема.** Прошивка 1.2.1-dev выпущена для тестирования. Эту сборку ещё не проверяли на физическом плеере.

Неофициальная прошивка для прослушивания локальной музыки на **Echo Mini 512 МБ**. На плеер с 8 ГБ эти образы устанавливать нельзя.

**[Скачать 1.2.1-dev (ZIP)](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/download/v1.2.1-dev/BSI-1.2.1-dev-512M.zip)** · [Только IMG](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/download/v1.2.1-dev/MINIV904.IMG) · [SHA-256](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/download/v1.2.1-dev/SHA256SUMS.txt) · [Описание релиза](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/tag/v1.2.1-dev)

[Инструкция](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/blob/codex/bsi-gothic/README.md#install) · [Исходники Gothic](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/tree/codex/bsi-gothic) · [English](#english)

![Home](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/raw/codex/bsi-gothic/docs/images/bsi-home.png) ![Player](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/raw/codex/bsi-gothic/docs/images/bsi-player.png)

*Снимки симулятора. Меню на английском, названия треков и тексты песен поддерживают кириллицу.*

## Версии

| Версия | Что входит | Где взять |
| --- | --- | --- |
| 1.1.0 · MINIV902.IMG | Пять вкладок, часы, анимация замка, USB-ЦАП для ПК и обложки из RGB-файлов | [ZIP и SHA-256](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/tag/v1.1.0) |
| [1.2.1-dev · MINIV904.IMG](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/tag/v1.2.1-dev) | Mobile DAC и поэтапная загрузка обложек из MP3, FLAC и M4A | [ZIP](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/download/v1.2.1-dev/BSI-1.2.1-dev-512M.zip) · [IMG](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/download/v1.2.1-dev/MINIV904.IMG) · [SHA-256](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/download/v1.2.1-dev/SHA256SUMS.txt) |

**1.2.1-dev — предварительный релиз.** Для первой установки скачайте ZIP с прошивкой и ресурсами Gothic. Для обновления с Gothic 1.1.0 или 1.2.0-dev достаточно MINIV904.IMG. Сверьте контрольные суммы перед установкой.

**Перед установкой** проверьте ревизию, зарядите плеер, скопируйте данные и сохраните [инструкцию восстановления](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/blob/codex/bsi-gothic/bsi/RECOVERY-RU.md). Неудачная прошивка может помешать загрузке. Работа с iPhone 17 Pro пока не подтверждена.

## Что нового в 1.2.1-dev

Картинки из тегов загружаются небольшими частями, чтобы плеер успевал обрабатывать кнопки и звук. Если трек с обложкой всё ещё тормозит, выберите **Settings → Display → Embedded art → Off**. Обложки из RGB-файлов и Mobile DAC останутся доступны.

## Подключение и обложки

- **[Телефон как источник звука](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/blob/codex/bsi-gothic/README.md#phone)**. До подключения кабеля откройте Settings → USB → Mobile DAC. Разблокируйте телефон и подключите его по USB-C в течение минуты. Для выхода нажмите BACK.
- **[Встроенные обложки](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/blob/codex/bsi-gothic/README.md#art)**. Player и Home показывают картинку из тегов трека. Сетка альбомов использует первый трек. Отдельные RGB-файлы остаются запасным вариантом.

## English

BSI Gothic is an unofficial firmware for the **512 MB Echo Mini only**. Never use these images on the 8 GB model. Back up the player before updating.

- [Release 1.1.0 and installation](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/blob/v1.1.0/README.md#english) includes the Gothic assets and folder-based covers.
- [Pre-release 1.2.1-dev](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/tag/v1.2.1-dev) includes the experimental Gothic theme, Mobile DAC and incremental JPEG/PNG loading. If controls lag, choose **Settings → Display → Embedded art → Off**. Download the [full ZIP](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/download/v1.2.1-dev/BSI-1.2.1-dev-512M.zip) or the [IMG for existing Gothic installations](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/download/v1.2.1-dev/MINIV904.IMG). Verify [SHA-256](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/releases/download/v1.2.1-dev/SHA256SUMS.txt) and read the [installation guide](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/blob/codex/bsi-gothic/README.md#english). Physical boot and iPhone 17 Pro audio remain unverified.

---

Эта ветка хранит ранний прототип. Разработка прошивки идёт в [codex/bsi-gothic](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/tree/codex/bsi-gothic). [Документация исходного GILB](https://github.com/shipashopshipotkinshipskibidishipotkz/BSI/blob/codex/bsi-gothic/GILB.md) · [Лицензия](LICENSE)
