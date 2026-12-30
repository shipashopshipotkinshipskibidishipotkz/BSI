"""Portable Gothic templates and local, device-specific undo for Studio."""
from copy import copy
from dataclasses import dataclass, field
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import re
from tempfile import NamedTemporaryFile, TemporaryDirectory
from zipfile import BadZipFile, ZipFile, ZIP_DEFLATED
from zlib import error as ZlibError

from media import SLOTS, motion_mode, frame_size
from studio_theme import (ANIMATIONS, CONFIG, DISPLAY, MOTION, STYLE, THEME, LAYOUT, LOOK,
                          FONTS, PHOTO, LIMITS, Profile, merge, read_text, replace_bytes)

MEDIA = {name: 'BSI/' + spec[1] for name, spec in SLOTS.items()}
MEDIA['photo'] = PHOTO
# Those are the only paths a template or a backup is ever allowed to touch.
BOUNDS = {**LIMITS, STYLE: 8, PHOTO: 320*170*2,
          **{'GILB/' + name: 8*1024*1024 for name in FONTS}}
for key, (_, _, _, _, limit) in SLOTS.items():
    BOUNDS[MEDIA[key]] = 8 + limit * frame_size(key, motion_mode(key), limit)
EXTENSION = '.bsitpl'
SOURCE_LIMIT = 64*1024*1024
SOURCE_BOUNDS = {slot: SOURCE_LIMIT for slot in MEDIA}


def encode_bsm(slot, frames, native=False):
    frames = list(frames)
    data = b'BSM1' + bytes((SLOTS[slot][0], len(frames), int(native), 0)) + b''.join(frames)
    if decode_bsm(slot, data)[0] != frames:
        raise ValueError('Кадры анимации должны иметь одинаковый размер.')
    return data


def decode_bsm(slot, data):
    index = SLOTS[slot][0]
    if len(data) < 8 or data[:5] != b'BSM1'+bytes([index]) or data[7]:
        raise ValueError('Некорректный заголовок ' + MEDIA[slot])
    stride = frame_size(slot,data[6],data[5])
    if len(data) != 8 + data[5]*stride:
        raise ValueError('Некорректная длина ' + MEDIA[slot])
    return [data[i:i+stride] for i in range(8, len(data), stride)], data[6]


def _name(value):
    if (not isinstance(value, str) or not value.isprintable() or not 1 <= len(value) <= 64
            or value.strip() != value or value.endswith('.') or re.search(r'[<>:"/\\|?*]', value)
            or re.fullmatch(r'CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9]', value.split('.')[0], re.I)):
        raise ValueError('Задайте обычное имя шаблона длиной до 64 символов без пути.')
    return value


def _check_path(root, name):
    if name not in BOUNDS:
        raise ValueError('Посторонний файл в шаблоне.')
    p = root
    for part in name.split('/'):
        p /= part
        # Reject directory junctions too, including a redirected GILB or BSI.
        if p.is_symlink() or (hasattr(p, 'is_junction') and p.is_junction()):
            raise ValueError('Ссылка вместо файла или папки — ' + name)
    return p


def _read(root, name):
    p = _check_path(root, name)
    try:
        with p.open('rb') as f:
            data = f.read(BOUNDS[name]+1)
    except FileNotFoundError:
        return None
    if len(data) > BOUNDS[name]:
        raise ValueError('Слишком большой файл — ' + name)
    return data


def _write_archive(path, meta, files, limits=BOUNDS):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, delete=False) as temp:
        staging = Path(temp.name)
    try:
        with ZipFile(staging, 'w', compression=ZIP_DEFLATED) as z:
            z.writestr('studio.json', json.dumps(meta, ensure_ascii=False))
            for name, data in files.items():
                if data is not None:
                    if name not in limits or len(data) > limits[name]:
                        raise ValueError('Неверные данные — ' + name)
                    z.writestr(name, data)
        staging.replace(path)
    finally:
        staging.unlink(missing_ok=True)


def _read_archive(path, kind, limits=BOUNDS):
    if Path(path).stat().st_size > sum(limits.values()) + 1024*1024:
        raise ValueError('Архив слишком большой.')
    try:
        with ZipFile(path) as z:
            files = {}
            limits = {**limits, 'studio.json': 16384}
            for info in z.infolist():
                key = info.filename
                if (key not in limits or key in files or info.file_size > limits[key]
                        or info.compress_type not in (0, ZIP_DEFLATED) or info.flag_bits & 1):
                    raise ValueError('Недопустимый файл в архиве.')
                files[key] = z.read(info)
        meta = json.loads(files.pop('studio.json'))
        if not isinstance(meta, dict) or meta.get('type') != kind:
            raise ValueError('Неверный формат или версия архива.')
        return meta, files
    except (BadZipFile, ZlibError, KeyError, json.JSONDecodeError) as exc:
        raise ValueError('Не удаётся прочитать архив BSI Studio.') from exc


@dataclass
class Original:
    """Local source bytes plus non-destructive edits, never player files."""
    data: bytes
    settings: dict

    def reorder(self, order, mirror):
        previous = self.settings['order']
        self.settings = dict(self.settings,
                             order=[previous[i] for i in order] if previous else list(order),
                             mirror=self.settings['mirror'] != mirror)


@dataclass
class Template:
    name: str = 'Мой шаблон'
    profile: Profile = field(default_factory=Profile)
    media: dict = field(default_factory=dict)
    originals: dict = field(default_factory=dict)

    @classmethod
    def from_player(cls, root, name='С плеера'):
        root = Path(root)
        for key in BOUNDS:
            _check_path(root, key)
        profile = Profile(root)
        media = {slot: data for slot, path in MEDIA.items() if (data := _read(root, path)) is not None}
        result = cls(name, profile, media)
        result._validate()
        return result

    def _validate(self):
        _name(self.name)
        self.profile.style.encode()
        self.profile.landscape.encode()
        self.profile.vertical.encode()
        if not self.profile.fonts.keys() <= set(FONTS) or not self.media.keys() <= MEDIA.keys():
            raise ValueError('Неизвестный тип ресурса в шаблоне.')
        for slot, data in self.media.items():
            if slot == 'photo':
                if len(data) != BOUNDS[PHOTO]:
                    raise ValueError('Нужен цветной фон RGB565 размером 320 × 170.')
            else:
                decode_bsm(slot, data)

    def files(self, root):
        """Materialize the whole template, merging only selected user settings."""
        self._validate()
        root = Path(root)
        for path in BOUNDS:
            _check_path(root, path)
        profile = copy(self.profile)
        profile.preserve_existing = False
        profile.style_mask = 63
        profile.style_coords = {'x', 'y'}
        data = profile.files(root)
        # LOOK.TXT is a one-shot ticket consumed at USB eject. Keep theme selection
        # available on the next boot too, without exporting playback state.
        config = data.get(CONFIG)
        source = config.decode() if config is not None else read_text(root, CONFIG)
        data[CONFIG] = merge(source, {'look': 'modern', 'theme': 'Gothic'})
        if len(data[CONFIG]) > BOUNDS[CONFIG]:
            raise ValueError('В GILB.TXT недостаточно места для настроек.')
        data.update({MEDIA[key]: value for key, value in self.media.items()})
        return data

    def save(self, path):
        # Render against an empty directory, never the source player's root.
        with TemporaryDirectory() as blank:
            files = self.files(blank)
        _write_archive(path, {'type': 'BSIT1', 'name': self.name}, files)

    @classmethod
    def load(cls, path):
        meta, files = _read_archive(path, 'BSIT1')
        if not {THEME, LAYOUT, STYLE} <= files.keys():
            raise ValueError('В шаблоне отсутствует тема, макет или настройки.')
        with TemporaryDirectory() as blank:
            root = Path(blank)
            for name, data in files.items():
                dest = root / name
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(data)
            return cls.from_player(root, _name(meta.get('name')))


def _changes(root, files):
    old, new = {}, {}
    for key, desired in files.items():
        prior = _read(root, key)
        if prior != desired:
            old[key], new[key] = prior, desired
    return old, new


def _restore_text(original, current, keys):
    """Keep volume, EQ, queue positions etc. if firmware rewrote settings since install."""
    def lines(blob):
        return (blob or b'').decode('utf-8-sig').splitlines()
    result = [s for s in lines(current) if s.partition('=')[0] not in keys]
    result += [s for s in lines(original) if s.partition('=')[0] in keys]
    if not result and original is None:
        return None
    return ('\n'.join(result)+'\n').encode()


def _verify(device, verify):
    fresh = verify(device)
    if (not device.identity or fresh.identity != device.identity
            or getattr(fresh, 'mount', fresh.root) != getattr(device, 'mount', device.root)):
        raise OSError('Плеер был отключён или заменён.')
    return fresh


class _Interrupted(OSError):
    """Keep the original backup available after a failed automatic recovery."""


def _commit(device, verify, root, old, new):
    def write(key, data):
        _verify(device, verify)
        path = _check_path(root, key)
        if data is None:
            path.unlink(missing_ok=True)
        else:
            if len(data) > BOUNDS[key]:
                raise ValueError('Размер превышает лимит устройства — ' + key)
            replace_bytes(path, data)

    completed = []
    try:
        # Apply selection last so a partial copy never activates the new theme.
        for key in sorted(new, key=lambda k: (k == LOOK, k == CONFIG, k == STYLE)):
            if _read(root, key) != old[key]:
                raise OSError('Файл изменился во время установки — ' + key)
            write(key, new[key])
            completed.append(key)
            if _read(root, key) != new[key]:
                raise OSError('Проверка записи не пройдена — ' + key)
    except Exception:
        try:
            for key in reversed(completed):
                if _read(root, key) != new[key]:
                    raise OSError('Файл изменился во время восстановления — ' + key)
                write(key, old[key])
                if _read(root, key) != old[key]:
                    raise OSError('Восстановление не удалось — ' + key)
        except Exception as restore_exc:
            raise _Interrupted('Запись прервана. Подключите тот же плеер и выполните восстановление.') from restore_exc
        raise
    return len(completed)


def _backup_id(device):
    return getattr(device, 'backup_id', device.identity)


class Store:
    def __init__(self, base=None):
        self.base = Path(base) if base is not None else Path(os.getenv('LOCALAPPDATA') or Path.home()) / 'BSI Studio'
        self.templates = self.base / 'Templates'
        self.originals = self.base / 'Originals'
        self.backups = self.base / 'Backups'

    def names(self):
        return sorted((p.stem for p in self.templates.glob('*'+EXTENSION) if p.is_file()), key=str.casefold)

    def save(self, template):
        path = self.templates / (_name(template.name) + EXTENSION)
        private = self.originals / (template.name + '.bsisrc')
        # Keep even the local .bsitpl safe to share. Bind sidecar edits to the
        # exact rendered assets so an external replacement cannot use stale data.
        sources = {k:v for k,v in template.originals.items() if k in template.media}
        template.save(path)
        if sources:
            meta = {'type':'BSIS1', 'edits':{k:v.settings for k,v in sources.items()},
                    'media':{k:hashlib.sha256(template.media[k]).hexdigest() for k in sources}}
            _write_archive(private, meta, {k:v.data for k,v in sources.items()}, SOURCE_BOUNDS)
        else:
            private.unlink(missing_ok=True)
        return path

    def load(self, name, *, originals=True):
        template = Template.load(self.templates / (_name(name)+EXTENSION))
        private = self.originals / (name + '.bsisrc')
        if originals and private.is_file():
            meta, files = _read_archive(private, 'BSIS1', SOURCE_BOUNDS)
            for slot,raw in files.items():
                if slot in template.media and meta['media'][slot] == hashlib.sha256(template.media[slot]).hexdigest():
                    template.originals[slot] = Original(raw, meta['edits'][slot])
        return template

    def delete(self, name):
        (self.templates / (_name(name)+EXTENSION)).unlink()
        (self.originals / (name + '.bsisrc')).unlink(missing_ok=True)

    def _directory(self, device):
        if not device.identity:
            raise ValueError('Не удалось определить плеер.')
        return self.backups / hashlib.sha256(_backup_id(device).encode()).hexdigest()[:24]

    def latest_backup(self, device):
        return max(self._directory(device).glob('*.bsibak'), default=None)

    def has_backup(self, device):
        return self.latest_backup(device) is not None

    def preview(self, template, device, verify):
        """Read-only plan. A changed input invalidates confirmation before any writes."""
        checked = _verify(device, verify)
        root = getattr(checked, 'mount', checked.root)
        plan = _changes(root, template.files(root))
        _verify(device, verify)
        return plan

    def install(self, template, device, verify, approved=None):
        checked = _verify(device, verify)
        root = getattr(checked, 'mount', checked.root)
        old, new = _changes(root, template.files(root))
        if approved is not None and (old, new) != approved:
            raise OSError('Данные плеера изменились. Проверьте список файлов заново.')
        if not new:
            return 0
        # Save even newly created files as explicit absences for a reversible first installation.
        backup = self._directory(device) / datetime.now().strftime('%Y%m%d-%H%M%S-%f.bsibak')
        meta = {'type': 'BSIB1', 'identity': _backup_id(device), 'name': template.name,
                'missing': [k for k in old if old[k] is None],
                'settings': list(template.profile.settings),
                'applied': {k: hashlib.sha256(v).hexdigest() for k, v in new.items()}}
        _write_archive(backup, meta, old)
        try:
            if _read_archive(backup, 'BSIB1') != (meta, {k: v for k, v in old.items() if v is not None}):
                raise OSError('Проверка резервной копии не пройдена.')
            return _commit(device, verify, root, old, new)
        except _Interrupted:
            raise
        except Exception:
            # The disk was untouched or successfully rolled back. Don't hide the previous undo.
            backup.rename(backup.with_suffix('.failed'))
            raise

    def restore(self, device, verify):
        checked = _verify(device, verify)
        root = getattr(checked, 'mount', checked.root)
        backup = self.latest_backup(device)
        if not backup:
            raise ValueError('У этого плеера ещё нет резервных копий.')
        meta, files = _read_archive(backup, 'BSIB1')
        if meta.get('identity') != _backup_id(device):
            raise ValueError('Резервная копия другого плеера.')
        if (not isinstance(meta.get('missing'), list) or not isinstance(meta.get('applied'), dict)
                or not isinstance(meta.get('settings'), list)
                or not all(isinstance(s, str) for s in meta['missing'] + meta['settings'])):
            raise ValueError('Неверные данные резервной копии.')
        for key in meta['missing']:
            if key not in BOUNDS or key in files:
                raise ValueError('Неверный список файлов резервной копии.')
            files[key] = None
        if files.keys() != meta['applied'].keys():
            raise ValueError('Неверный список файлов резервной копии.')
        for key, original in files.items():
            current = _read(root, key)
            if current == original or (current is not None and
                                       hashlib.sha256(current).hexdigest() == meta['applied'][key]):
                continue
            if key in (CONFIG, MOTION):
                fields = (set(meta['settings']) & DISPLAY.keys()) | {'look', 'theme'} if key == CONFIG else (
                    set(meta['settings']) & ANIMATIONS.keys())
                files[key] = _restore_text(original, current, fields)
            elif original is None:
                # Never remove newly-created artwork if another app has since replaced it.
                raise ValueError('После установки файл изменён. Сохраните его отдельно — ' + key)
        old, new = _changes(root, files)
        result = _commit(device, verify, root, old, new)
        backup.rename(backup.with_suffix('.restored'))
        return result
