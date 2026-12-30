"""Edit stored BSM frames without an original GIF or a second color conversion."""
from PIL import Image
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtWidgets import QDialog, QVBoxLayout

from media import SLOTS, COLOR_MOTION, motion_size
from studio_scene import frames, interval
from studio_template import decode_bsm, encode_bsm
from studio_ui import label, button, row, slider, number, pixmap, Toggle, line, icon


def frame_order(start, end, reverse=False, bounce=False):
    indices = list(range(start-1,end))
    if reverse:
        indices.reverse()
    if bounce:
        indices.extend(indices[-2:0:-1])
    return indices


def edit(data, slot, order, mirror):
    original, native = decode_bsm(slot,data)
    result = []
    stride = 46 if native else SLOTS[slot][2][0]//2
    swap = bytes((i >> 4) | ((i & 15) << 4) for i in range(256))
    for index in order:
        raw = original[index]
        if mirror and native in COLOR_MOTION:
            # Flip complete RGB565 words without re-quantizing the image.
            raw = Image.frombytes('LA', motion_size(slot,native), raw).transpose(Image.Transpose.FLIP_LEFT_RIGHT).tobytes()
        elif mirror:
            raw = b''.join(raw[p:p+stride][::-1] for p in range(0,len(raw),stride)).translate(swap)
        result.append(raw)
    return encode_bsm(slot,result,native)


class Film(QDialog):
    def __init__(self, parent, slot):
        super().__init__(parent)
        self.setWindowTitle('Кадры анимации')
        self.setFixedWidth(492)
        self.slot = slot
        self.data = parent.template.media[slot]
        self.images = frames(slot,self.data)
        count = len(self.images)
        self.period = interval(parent.profile,slot) or SLOTS[slot][3]
        box = QVBoxLayout(self)
        box.setContentsMargins(23,21,23,21)
        box.setSpacing(14)
        add = box.addWidget
        self.summary = label('', 'green')
        add(row(label('Кадры','title'),None,self.summary))
        self.view = label('')
        self.view.setAlignment(Qt.AlignmentFlag.AlignCenter)
        add(self.view)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.advance)
        self.play = button('',self.toggle,'play',tip='Воспроизвести или остановить')
        self.cursor = slider(1,count,1,self.show_frame)
        self.caption = label('', 'value')
        self.caption.setMinimumWidth(75)
        add(row(self.play,self.cursor,self.caption))
        self.start = number(1,count,1,self.update_order)
        self.end = number(1,count,count,self.update_order)
        add(row(label('Первый'),self.start,10,label('Последний'),self.end))
        add(line())
        self.reverse = Toggle(False,self.update_order)
        self.bounce = Toggle(False,self.update_order)
        self.mirror = Toggle(False,self.update_order)
        for text,control in [('Обратный порядок',self.reverse),('Туда и обратно',self.bounce),
                             ('Отразить по горизонтали',self.mirror)]:
            control.setAccessibleName(text)
            add(row(label(text),None,control))
        self.apply = button('Применить',self.accept,'save','primary')
        add(row(button('Отмена',self.reject),self.apply))
        self.update_order()

    def update_order(self):
        if self.start.value() > self.end.value():
            if self.sender() is self.start:
                self.end.setValue(self.start.value())
            else:
                self.start.setValue(self.end.value())
        self.order = frame_order(self.start.value(),self.end.value(),self.reverse.isChecked(),
                                 self.bounce.isChecked())
        count = len(self.order)
        limit = SLOTS[self.slot][4]
        self.cursor.setRange(1,count)
        self.cursor.setValue(1)
        self.summary.setText(f'{count} / {limit} кадров · {count*self.period/1000:.2f} с' if count <= limit
                             else f'{count} кадров · сократите до {limit}')
        self.apply.setEnabled(count <= limit)
        self.play.setEnabled(count > 1)
        if count == 1 and self.timer.isActive():
            self.toggle()
        self.show_frame(1)

    def toggle(self):
        if self.timer.isActive():
            self.timer.stop()
        else:
            self.timer.start(self.period)
        self.play.setIcon(icon('pause' if self.timer.isActive() else 'play'))

    def advance(self):
        self.cursor.setValue(1+self.cursor.value()%len(self.order))

    def show_frame(self, n):
        pic = self.images[self.order[n-1]]
        if self.mirror.isChecked():
            pic = pic.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        self.view.setPixmap(pixmap(pic).scaledToHeight(226,Qt.TransformationMode.SmoothTransformation))
        self.caption.setText(f'{n} / {len(self.order)}')

    def encoded(self):
        return edit(self.data,self.slot,self.order,self.mirror.isChecked())
