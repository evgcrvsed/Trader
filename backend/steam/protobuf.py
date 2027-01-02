"""Ровно столько protobuf, сколько нужно для разговора с серверами Steam. Номера полей лежат рядом с самими сообщениями."""

from collections import defaultdict
from collections.abc import Collection

from core.language import tr

VARINT, FIXED64, BYTES, FIXED32 = 0, 1, 2, 5


def encode(*fields: tuple[int, int | str | bytes | None], fixed64: Collection[int] = (), fixed32: Collection[int] = ()) -> bytes:
    """Поля по порядку: номер и значение, None пропускаем. fixed64 и fixed32 — номера полей, где Steam ждёт ровно 8 или 4 байта."""
    out = bytearray()
    for number, value in fields:
        if value is None:
            continue
        if isinstance(value, str | bytes):
            data = value.encode() if isinstance(value, str) else value
            out += _varint(number << 3 | BYTES) + _varint(len(data)) + data
        elif number in fixed64:
            out += _varint(number << 3 | FIXED64) + value.to_bytes(8, 'little')
        elif number in fixed32:
            out += _varint(number << 3 | FIXED32) + value.to_bytes(4, 'little')
        else:
            out += _varint(number << 3 | VARINT) + _varint(value)
    return bytes(out)


class Message:
    """Разобранное сообщение: номер поля -> значения."""

    def __init__(self, data: bytes) -> None:
        self.fields: dict[int, list[int | bytes]] = defaultdict(list)
        place = 0
        while place < len(data):
            key, place = _read_varint(data, place)
            number, kind = key >> 3, key & 7
            if kind == VARINT:
                value, place = _read_varint(data, place)
            elif kind in (FIXED64, FIXED32):
                size = 8 if kind == FIXED64 else 4
                value, place = int.from_bytes(data[place:place + size], 'little'), place + size
            elif kind == BYTES:
                size, place = _read_varint(data, place)
                value, place = data[place:place + size], place + size
            else:
                raise ValueError(tr('protobuf: неизвестный вид поля %s', kind))
            self.fields[number].append(value)

    def get_int(self, number: int, default: int = 0) -> int:
        return self.fields[number][-1] if number in self.fields else default

    def get_ints(self, number: int) -> list[int]:
        """Повторяющееся поле. Числа могут прийти и по одному, и слитно."""
        found = []
        for value in self.fields.get(number, []):
            if isinstance(value, int):
                found.append(value)
                continue
            place = 0
            while place < len(value):
                one, place = _read_varint(value, place)
                found.append(one)
        return found

    def get_bytes(self, number: int) -> bytes:
        return self.fields[number][-1] if number in self.fields else b''

    def get_text(self, number: int) -> str:
        return self.get_bytes(number).decode()

    def get_all(self, number: int) -> list['Message']:
        return [Message(value) for value in self.fields.get(number, [])]


def _varint(value: int) -> bytes:
    value &= (1 << 64) - 1  # отрицательные числа занимают все восемь байт
    out = bytearray()
    while value > 127:
        out.append(value & 127 | 128)
        value >>= 7
    out.append(value)
    return bytes(out)


def _read_varint(data: bytes, place: int) -> tuple[int, int]:
    value = shift = 0
    while True:
        byte = data[place]
        place += 1
        value |= (byte & 127) << shift
        if byte < 128:
            return value, place
        shift += 7
