"""Local ECHOLOG analysis. Only known event descriptions enter a shared report."""
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path
import re

from studio_device import verify_device


LOG_NAME = 'ECHOLOG.TXT'
MAX_BYTES = 8 * 1024 * 1024
MAX_SESSIONS, MAX_EVENTS = 32, 240
LINE = re.compile(r'([0-9]{1,8}\.[0-9]{3}) (.*)')
WRITE = re.compile(r'sd: write (-?[0-9]{1,5}), lost ([0-9]{1,10}), try RO')
QUEUE = re.compile(r'queue: saved ([0-9]{1,5}) tracks, track ([0-9]{1,5}) \((-?[0-9]{1,5})\)')
RESTORE = re.compile(r'queue: ([0-9]{1,5}) tracks restored \(([0-9]{1,5}) gone\), track ([0-9]{1,5}) at .*')
USB = re.compile(r'queue: ([0-9]{1,5}) tracks gone after the USB session, ([0-9]{1,5}) left')
SELECT = re.compile(r'ui: queue: play [0-9]{1,5}: (-?[0-9]{1,5})')
FIRMWARE = re.compile(r'BSI firmware (\d{1,3}\.\d{1,3}\.\d{1,3}(?:-(?:dev|rc|alpha|beta)\.?\d{0,3})?)', re.ASCII)
UPDATE = re.compile(r'update: (install|retire) (-?\d{1,6})', re.ASCII)
SEEK = re.compile(r'(?:player: seek to \d{1,10} ms failed|audio: seek failed) \((-?\d{1,6})\)(?:: from the start)?', re.ASCII)
STATE = {'unknown':'Нет данных', 'present':'Подключена', 'ro':'Только чтение',
         'missing':'Недоступна', 'pending':'Проверка', 'absent':'Не обнаружена'}
PROBLEMS = {'write', 'link', 'mount', 'lost', 'queue', 'mismatch', 'audio', 'ro', 'lists_ro',
            'deferred', 'index', 'playlist', 'display', 'seek', 'update', 'underrun'}


@dataclass(frozen=True)
class Event:
    time: str
    kind: str
    description: str
    raw: str  # Local inspection only. Never copy raw lines into an export.


@dataclass
class Session:
    state: str = 'unknown'
    end: str = ''
    events: deque = field(default_factory=lambda: deque(maxlen=MAX_EVENTS))
    omitted: bool = False
    dropped: bool = False
    boot: bool = False
    firmware: str = ''
    display: str = ''
    output: bool = False
    queue: str = ''
    art_loads: int = 0
    stage_loads: int = 0

    def process(self, stamp, msg):
        self.end = stamp

        def add(kind, description):
            self.omitted |= len(self.events) == MAX_EVENTS
            self.events.append(Event(stamp, kind, description, msg[:300]))

        if msg == 'log flush (boot)':
            self.boot = True
        elif match := FIRMWARE.fullmatch(msg):
            self.firmware = match[1]
            add('version', 'Запущена BSI ' + self.firmware)
        elif match := UPDATE.fullmatch(msg):
            action, result = match[1], int(match[2])
            if result:
                what = 'записи прошивки' if action == 'install' else 'очистки образа'
                add('update', f'Ошибка {what}. Код {result}')
            else:
                add('updated', 'Прошивка записана' if action == 'install' else 'Образ обновления убран')
        elif msg.startswith('display: dma trial'):
            self.display = 'DMA · тест начат'
            add('dma', 'Началась проверка DMA')
        elif msg.startswith('display: the dma path ran ') and msg.endswith('trial marker cleared'):
            self.display = 'DMA · тест пройден'
            add('dma', 'Проверка DMA завершена')
        elif msg.startswith('display: dma refused:') or (msg.startswith('display: the VOP ') and 'back to the GPIO' in msg):
            self.display = 'Резервный режим'
            add('display', 'Ускоренный вывод недоступен. Проверьте следующий запуск')
        elif msg.startswith('ovl: ov_art '):
            self.art_loads += 1
        elif msg.startswith('ovl: ov_stage '):
            self.stage_loads += 1
        elif msg.startswith('audio: output on,'):
            if not self.output:
                add('output', 'Аудиовыход включён')
            self.output = True
        elif msg.startswith('audio: underrun ('):
            add('underrun', 'Не хватило аудиоданных в буфере')
        elif match := SEEK.fullmatch(msg):
            add('seek', f'Ошибка перемотки. Код {int(match[1])}')
        elif msg.startswith('sd: card in: '):
            if re.search(r'\b(?:FAT(?:12|16|32)|exFAT)\b', msg, re.I):
                # With lists set to Internal there may be no read-only toast.
                if self.state == 'pending':
                    self.state = 'ro'
                    add('ro', 'Карта повторно открыта только для чтения')
                else:
                    self.state = 'present'
                    add('in', 'Карта доступна')
            else:
                self.state = 'missing'
                reason = ('Файловая система не распознана' if 'no fs' in msg
                          else 'Ошибка чтения карты' if 'rd err' in msg
                          else 'Не удалось подключить карту')
                add('mount', reason)
        elif match := WRITE.fullmatch(msg):
            self.state = 'pending'
            code, lost = map(int, match.groups())
            add('write', f'Ошибка записи {code}. Потеряно блоков — {lost}. Проверка доступа к карте')
        elif msg.startswith(('sd: CMD13 and read failed', 'sd: the card stopped answering')):
            self.state = 'missing'
            add('link', 'Нет ответа на CMD13. Ошибка чтения сектора' if 'CMD13' in msg else 'Карта перестала отвечать')
        elif msg.startswith(('sd: card removed', 'sd: card failed')):
            self.state = 'missing'
            failed = msg.startswith('sd: card failed')
            text = 'Сбой записи на карту' if failed else 'Плеер потерял доступ к карте'
            if 'playback stopped' in msg:
                text += '. Воспроизведение остановлено'
            add('write' if failed else 'lost', text)
        elif msg in ('lib: library data on Internal: the SD card is read-only',
                     'ui: toast Lists on Internal: SD read-only', 'ui: toast Списки в памяти · SD только чтение'):
            if not (self.events and self.events[-1].kind == 'lists_ro'):
                add('lists_ro', 'Карта только для чтения. Списки во внутренней памяти')
            self.state = 'ro'
        elif msg in ('lib: library data on Internal: no SD card',
                     'ui: toast Lists on Internal: no SD card', 'ui: toast Списки в памяти · нет SD'):
            # The library starts before the first SD probe, even on a healthy player.
            if self.state == 'unknown' and msg.startswith('lib:'):
                self.state = 'absent'
            elif self.state != 'missing' and (self.state != 'absent' or msg.startswith('ui:')):
                self.state = 'missing'
                add('lost', 'Списки во внутренней памяти. Плеер не видит карту')
        elif msg == 'lib: library data on the SD card':
            self.state = 'present'
            add('lists', 'Списки на microSD')
        elif msg == 'queue: saved SD card unavailable':
            add('mismatch', 'Исходная карта сохранённой очереди недоступна')
        elif msg == 'queue: SD changed during USB':
            add('mismatch', 'После USB плеер не подтвердил, что карта прежняя. Активная очередь сброшена')
        elif msg == 'queue: USB check deferred, storage unavailable':
            add('deferred', 'Проверка очереди после USB отложена. Накопитель недоступен')
        elif msg == 'queue: index changed or unavailable':
            add('index', 'Индекс библиотеки изменился или недоступен')
        elif msg == 'queue: playlist changed or unavailable':
            add('playlist', 'Плейлист очереди изменился или недоступен')
        elif match := USB.fullmatch(msg):
            gone, left = map(int, match.groups())
            add('queue', f'После USB недоступно треков — {gone}. В очереди осталось {left}')
        elif match := SELECT.fullmatch(msg):
            result = int(match.group(1))
            if result:
                add('queue', f'Выбранный трек из очереди не запустился. Код {result}')
        elif match := RESTORE.fullmatch(msg):
            count, gone, pos = map(int, match.groups())
            self.queue = f'{pos} из {count}'
            text = 'Очередь восстановлена. Трек ' + self.queue
            resume = re.search(r' at ([0-9]{1,10}) ms(?:,|$)', msg)
            if resume:
                seconds = int(resume[1]) // 1000
                text += f' · {seconds // 60}:{seconds % 60:02d}'
            if gone:
                add('queue', text + f'. Пропущено — {gone}')
            else:
                add('restored', text)
        elif match := QUEUE.fullmatch(msg):
            count, pos, result = map(int, match.groups())
            if result:
                add('queue', f'Очередь не сохранена. Код {result}')
            else:
                self.queue = f'{pos} из {count}'
                add('saved', 'Очередь сохранена. Трек ' + self.queue)
        elif msg.startswith('queue: ') and msg.endswith(' not usable'):
            add('queue', 'Плеер не смог открыть сохранённую очередь')
        elif msg.startswith(('audio: cannot open ', 'audio: read error ', 'player: play failed:')):
            add('audio', 'Ошибка открытия или чтения трека. Источник не уточнён')
        elif msg.startswith('... ') and 'log lines dropped' in msg:
            self.dropped = True
            add('gap', 'Плеер пропустил часть строк журнала')

    @property
    def kinds(self):
        return {event.kind for event in self.events}

    def summary(self):
        return (('ПРОШИВКА', self.firmware or 'Нет данных'),
                ('ЭКРАН', self.display or 'Нет данных'),
                ('ОЧЕРЕДЬ', self.queue or 'Нет данных'),
                ('АУДИОВЫХОД', 'Включался' if self.output else 'Нет данных'))

    def conclusion(self):
        kinds = self.kinds
        if 'update' in kinds:
            return 'Ошибка обновления', 'Сверьте код в журнале с сообщением плеера. Следуйте указаниям на его экране.'
        if self.state == 'ro':
            return ('Запись на карту отключена',
                    'Плеер может читать музыку. Списки сохраняются во внутренней памяти. '
                    'Сохраните копию данных и перезапустите плеер. Если ошибка повторится, проверьте карту.')
        if self.state == 'pending':
            return 'Сбой записи', 'Журнал обрывается до результата повторного подключения. Сохраните копию данных.'
        if self.state == 'missing':
            return ('Карта недоступна к концу сеанса',
                    'Проверьте установку карты при выключенном плеере. Журнал не позволяет точно определить физическую причину.')
        if 'write' in kinds:
            return 'Был сбой записи', 'Сохраните копию файлов и проверьте карту. Режим записи после сбоя нужно проверить отдельно.'
        if 'link' in kinds:
            return 'Карта переставала отвечать', 'Связь восстановлена. Если сбой повторится, проверьте карту в другом устройстве.'
        if 'lost' in kinds or 'mount' in kinds:
            return 'Карта подключена повторно', 'Если карту не извлекали, проверьте контакт и сравните работу с другой картой.'
        if 'mismatch' in kinds:
            return ('Нужна исходная microSD',
                    'Сохранённая очередь ссылается на другую или недоступную карту. '
                    'Установите исходную карту при выключенном плеере.')
        if 'deferred' in kinds:
            return ('Проверка очереди отложена',
                    'Дождитесь подключения накопителя и проверьте очередь. Удаление треков не подтверждено.')
        if 'playlist' in kinds or 'index' in kinds:
            return ('Изменился или недоступен источник очереди',
                    'Откройте актуальный плейлист или библиотеку и выберите трек заново.')
        if 'queue' in kinds:
            return 'Проблема с очередью', 'Проверьте доступность файлов и свободное место во внутренней памяти.'
        if 'audio' in kinds:
            return 'Ошибка воспроизведения', 'Проверьте тот же файл с другого накопителя. Эта ошибка сама по себе не доказывает сбой microSD.'
        if self.state == 'absent':
            return 'Нет подтверждения подключения', 'Стартовое сообщение об отсутствии карты может появляться до её первого опроса.'
        if kinds & {'seek', 'underrun', 'display'}:
            return 'Есть замечания к работе плеера', 'Проверьте выделенные события и сравните их со следующим запуском.'
        if self.state == 'present':
            return 'Сбоев microSD в видимых событиях нет', 'Карта была доступна. Журнал фиксирует не все кратковременные сбои.'
        return 'Мало данных о microSD', 'В этом сеансе нет записей о состоянии карты. Попробуйте выбрать другой сеанс.'

    def report(self):
        # Allowlist, not redaction: no file path, clock date, raw line, serial or media title.
        title, hint = self.conclusion()
        lines = ['BSI Studio 3.7 · Диагностика плеера', title, hint,
                 'microSD к концу сеанса — ' + STATE[self.state],
                 *(f'{name} — {value}' for name, value in self.summary()),
                 f'Загрузки модулей в журнале · обложки {self.art_loads}, визуализация {self.stage_loads}', '',
                 'Время в секундах с запуска плеера']
        if self.omitted or self.dropped:
            lines.append('Часть записей недоступна.')
        lines.extend(f'{item.time}  {item.description}' for item in self.events)
        return '\n'.join(lines) + '\n'


def parse_log(data, partial=False):
    """Keep the most recent sessions in reverse order. Limit memory on noisy logs."""
    sessions = deque(maxlen=MAX_SESSIONS)
    current = Session(omitted=partial)
    for line in data.decode('utf-8-sig', 'replace').splitlines():
        match = LINE.fullmatch(line)
        if not match:
            continue
        stamp, msg = match.groups()
        if current.end and (float(stamp) < float(current.end)
                            or msg.startswith('keys: at power-on ')
                            or (msg == 'log flush (boot)' and current.boot)):
            sessions.appendleft(current)
            current = Session()
        current.process(stamp, msg)
    if not current.end:
        raise ValueError('Не найдены строки журнала BSI. Выберите ECHOLOG.TXT с внутреннего диска плеера.')
    sessions.appendleft(current)
    return list(sessions)


def load_log(path):
    with Path(path).open('rb') as f:
        size = f.seek(0, 2)
        start = max(0, size - MAX_BYTES)
        f.seek(start)
        data = f.read(MAX_BYTES)
    if start:
        data = data.partition(b'\n')[2]
    return parse_log(data, partial=bool(start))


def from_player(device):
    root = verify_device(device).mount
    try:
        sessions = load_log(root / LOG_NAME)
    except FileNotFoundError as exc:
        raise ValueError('На внутреннем диске не найден ECHOLOG.TXT. Откройте сохранённую копию журнала.') from exc
    verify_device(device)
    return sessions
