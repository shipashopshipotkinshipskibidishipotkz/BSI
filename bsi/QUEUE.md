# Очередь BSI Gothic 1.4.0-rc2

Кандидат в релиз для Echo Mini 512 МБ. Для обновления с 1.3.3-dev или 1.4.0-rc1 достаточно `MINIV911.IMG`. Сохраните резервную копию внутренней памяти и плейлистов. Подготовьте заводской образ 4.0.0 для 512 МБ и прочитайте [инструкцию восстановления](RECOVERY-RU.md). Обновление записывает оба слота.

## Переключение и USB DAC

Дважды нажмите PLAY для перехода вперёд. Три нажатия в первые три секунды трека возвращают к предыдущему, позже запускают текущий заново. Если предыдущей песни нет, появится **Beginning of the queue**. Если следующей нет, появится **End of the queue**. При этом плеер сохраняет прежнее состояние воспроизведения или паузы. В режиме повтора всей очереди плеер переходит с одного края на другой.

Перед USB DAC и Mobile DAC плеер запоминает текущую песню и время. Выйдите кнопкой BACK и нажмите PLAY для продолжения. Можно сразу перейти в USB disk. Сохранённое время останется доступно для автоматического продолжения при следующем запуске с настройкой «Track». При выборе другой песни прежнее время сбрасывается. Форматы без перемотки на устройстве (Vorbis, Opus, APE, WMA) могут начинаться с начала.

## Как изменить очередь

1. Запустите песню. Чтобы включить всю библиотеку после обновления, заново выберите трек в All Songs. Из старой очереди восстановятся только те 400 позиций, которые в ней были.
2. В библиотеке или внутри плейлиста выделите **песню** и удерживайте MENU.
3. **Play next** вставляет песню сразу после текущей. При повторе одного трека нажмите Next или отключите этот режим. **Add to queue** добавляет песню в конец. Обе команды оставляют текущий трек на месте. При нескольких командах Play next последняя вставленная песня прозвучит первой.
4. В Folders откройте More files в конце страницы. На последней странице Back to the first files возвращает к началу.

Длинные списки подгружаются из индекса, M3U или папки. В одном M3U по-прежнему до 2048 строк. Адресуемый предел очереди с добавлениями составляет 65 535 позиций. При загрузке до 400 песен можно дополнить список до 412 позиций. У более длинного источника помещается до 155 ручных вставок. При заполнении появится Queue full, песни останутся на месте. Сохраняются ограничения глубины дерева в 8 уровней, списка ожидающих папок в 128 записей и пути к исходной папке в 159 байт.

Если на компьютере поменялся порядок записей плейлиста или индекс библиотеки, заново выберите трек. Это предотвращает запуск чужой песни по старому номеру. После изменения состава папок также выберите источник заново.

## Как восстанавливается очередь

Две копии во внутренней папке GILB содержат номер поколения, контрольную сумму, позицию и порядок. При повреждении свежей копии используется предыдущая целая. Во время записи сохраняется последняя исправная копия. Старая QUE1 читается без привязки к карте. После перехода на QUE2 проверяются идентификатор карты и серийный номер раздела, даже если он нулевой.

Кратковременная ошибка чтения при выходе из USB не считается удалением песен. Повторный вход в USB без воспроизведения не должен обнулять уже сохранённое время. При физическом удалении или замене карты ссылки на старую карту в оперативной памяти сбрасываются. Вставьте исходную карту и попробуйте восстановить последнюю сохранённую очередь. При проблемах сохраните ECHOLOG.TXT и откройте [Диагностику](STUDIO-DIAGNOSTICS.md).

## Проверка на плеере перед стабильным выпуском

Сначала проверьте номер версии в Settings → System → About. Для каждого прогона запишите файловую систему карты, режим обложек, выход звука и версию. Для проверки RC2 оставьте FLAC на паузе после 10 секунд, войдите в USB DAC, выйдите через BACK, затем войдите в USB disk. Проверьте время после перезапуска. Повторите с Mobile DAC и выходом прямо к PLAY. Проверьте два носителя, по возможности FAT32 и exFAT. Сохраните журнал после каждого прогона.

- По 100 переключений на каждой карте. Проверьте кнопки, выбор строки Queue, автоматический переход, паузу и возврат из библиотеки с обложками и без них.
- Пройдите 399 → 400 → 401 → 400. Поставьте песню следующей, вторую в конец, перезапустите плеер. Проверьте Shuffle, номер и время. Войдите в USB-диск дважды без запуска трека между подключениями.
- Оставьте воспроизведение на час. Проверьте звук через разъём, Bluetooth и USB-C, а также открытие диагностики и экрана батареи.
- Отметьте пропуски звука, перезапуски, ложные отключения SD и сбросы очереди. До завершения этого прогона статус сборки остаётся RC.

## English

This release candidate targets Echo Mini 512 MB only. Keep backups and a stock 4.0.0 recovery image. The updater writes both slots. Existing 1.3.3-dev and 1.4.0-rc1 installations need only MINIV911.IMG. Open All Songs again to use the entire library. A legacy saved queue contains at most 400 songs.

Double-tap PLAY for Next. Triple-tap within the first three seconds for Previous, or later to restart the song. At either boundary the player keeps the previous playback or pause state. Repeat all wraps in either direction.

USB DAC and Mobile DAC save the current track and position before stopping playback. After BACK, press PLAY or switch directly to USB disk. Resume from the saved time requires a seekable format. Vorbis, Opus, APE and WMA may start from the beginning. Selecting another track clears the pending position.

While a song is playing, hold MENU on a song in the library or a playlist. Play next inserts it immediately after the current song. Add to queue appends it. In Repeat track, use Next or leave repeat mode to advance. Queues use up to 65,535 positions including edits. A playlist file holds up to 2,048 entries. A queue starting with at most 400 songs can grow to 412. A longer source has room for 155 inserts. A full queue rejects further edits without dropping songs.

Two checksummed generations protect the previous snapshot on save failure. The new format checks the SD card identity and volume serial. Reopen the source after changing its order on a computer. Physical removal invalidates live references. A transient read failure after USB should no longer look like mass deletion.

Hardware acceptance is pending. Check two cards, 100 skips on each, one hour of continuous playback, wired output, Bluetooth, USB-C and two successive USB disk sessions. Save ECHOLOG.TXT for Studio diagnostics.
