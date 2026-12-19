# SnowSkyMini · Echo Mini 512 МБ

Личная ветка codex/snowskymini основана на GILB v2026.12.09 (dc2dc94).
Оригинал подключён как upstream для получения обновлений. Публикация не настроена.

## Работа в Windows

Открой PowerShell в папке проекта. Двойной щелчок по SnowSkyMini.cmd запускает симулятор.

| Команда | Действие |
| --- | --- |
| `.\SnowSkyMini.cmd sim` | Симулятор с виртуальным диском ~/internal.img в WSL |
| `.\SnowSkyMini.cmd smoke` | Открыть окно, сохранить build/512m/screen.bmp и выйти |
| `.\SnowSkyMini.cmd test` | Тесты на ПК, затем тесты чтения тегов |
| `.\SnowSkyMini.cmd build` | Чистая сборка для 512 МБ и проверка размера и CRC |

Стрелки вверх и вниз управляют громкостью и выбором в меню. Enter выбирает пункт, Esc возвращает назад, M открывает меню, P управляет экраном. Ctrl+Q закрывает симулятор. Устройство не требуется.

## Сборка

Используется Ubuntu 24.04 в WSL 2, дистрибутив SnowSkyMini, пользователь snow.
Пакеты для повторной настройки перечислены ниже.

```sh
sudo apt install build-essential libsdl2-dev ffmpeg mtools dosfstools git gcc-arm-none-eabi libnewlib-arm-none-eabi python3 python3-pil gdb-multiarch rsync pkg-config flac lame
```

[Заводской архив FiiO 4.0.0](https://fiio-firmware.fiio.net/ECHO%20MINI/ECHO%20MINI%20V4.0.0.zip).
Релизный сценарий для 512 МБ использует файл `stock/4.0.0/ECHO MINI V4.0.0/MINIV400.IMG`.
Контрольная сумма в tools/snow.sh зафиксирована по локально загруженному файлу.
Каталоги stock и build исключены из Git.

Сборка использует BOARD=512m и REVERSE_LISTS=1. Для GCC 13.2.1 заданы дополнительные параметры оптимизации. Минимальный запас кода 3072 байта сохраняется. В build/512m появляются MINIV900.IMG, RETRO.BIN с кириллицей, отчёт о памяти и SHA256SUMS.txt. Дополнительный CJK.BIN не входит в эту сборку.

Скрипт ничего не записывает на плеер. Образ экспериментальный. Перед испытаниями на устройстве нужна резервная копия данных и проверенная возможность восстановления именно для 512 МБ. HIFIEC предназначен для 8 ГБ. Не используй его для этого плеера.
