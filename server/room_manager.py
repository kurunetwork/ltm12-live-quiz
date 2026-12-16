"""Quản lý phòng: PIN 6 số, danh sách người chơi, chống trùng tên. Phụ trách: Hợp.

Logic thuần, không chạm socket. Trạng thái phòng do Tú chuyển (game_controller), ở đây chỉ đọc
để quyết định ai được vào.
"""
import secrets
import unicodedata
from dataclasses import dataclass, field

LOBBY, ACTIVE, REVEAL, END = "LOBBY", "ACTIVE", "REVEAL", "END"
HOST_NAME = "Người dẫn"
MAX_NAME = 20


class RoomError(Exception):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


@dataclass
class Player:
    player_id: str
    name: str
    online: bool = True
    score: int = 0
    answered: set = field(default_factory=set)  # question_id đã ghi nhận, Hải cập nhật


@dataclass
class Room:
    pin: str
    host_id: str
    state: str = LOBBY
    players: dict = field(default_factory=dict)  # player_id -> Player

    def find_by_name(self, name: str):
        key = name.casefold()
        return next((p for p in self.players.values() if p.name.casefold() == key), None)


def clean_name(name) -> str:
    if not isinstance(name, str):
        raise RoomError("BAD_NAME")
    name = name.strip()
    if not 1 <= len(name) <= MAX_NAME or any(unicodedata.category(c).startswith("C") for c in name):
        raise RoomError("BAD_NAME")
    return name


class RoomManager:
    def __init__(self):
        self.rooms: dict[str, Room] = {}

    def create_room(self) -> Room:
        pin = f"{secrets.randbelow(10**6):06d}"
        while pin in self.rooms:
            pin = f"{secrets.randbelow(10**6):06d}"
        room = Room(pin=pin, host_id="host-" + secrets.token_hex(4))
        self.rooms[pin] = room
        return room

    def get(self, pin) -> Room:
        room = self.rooms.get(pin) if isinstance(pin, str) else None
        if room is None:
            raise RoomError("BAD_PIN")
        return room

    def join(self, pin, name) -> tuple[Room, Player]:
        room = self.get(pin)
        name = clean_name(name)
        if room.state != LOBBY:
            raise RoomError("ROOM_STARTED")
        # Người đang rớt mạng vẫn giữ tên để còn RESUME; tên người dẫn được giữ chỗ để chat không bị giả mạo.
        if room.find_by_name(name) or name.casefold() == HOST_NAME.casefold():
            raise RoomError("NAME_TAKEN")
        pid = "p-" + secrets.token_hex(4)
        while pid in room.players:
            pid = "p-" + secrets.token_hex(4)
        player = room.players[pid] = Player(player_id=pid, name=name)
        return room, player

    def leave(self, pin: str, player_id: str) -> None:
        """QUIT: ở sảnh chờ thì xoá hẳn (trả lại tên); đã vào trận thì giữ điểm để còn xuất CSV."""
        room = self.rooms.get(pin)
        if room is None or player_id not in room.players:
            return
        if room.state == LOBBY:
            del room.players[player_id]
        else:
            room.players[player_id].online = False

    def close_room(self, pin: str) -> None:
        self.rooms.pop(pin, None)
