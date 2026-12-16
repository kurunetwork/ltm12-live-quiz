"""Phiên kết nối, mất kết nối và vào lại. Phụ trách: Hợp.

Logic thuần: `conn` là bất kỳ đối tượng nào server.py dùng để gửi (ví dụ StreamWriter).
Mọi hàm xử lý trả về danh sách (thông điệp, [conn nhận]) để server.py tự gửi.

Cách Hải gắn vào server.py:
    sm = SessionManager()
    out = handle_message(sm, conn, msg)    # None nghĩa là không phải lệnh của phần phòng/chat
    ...
    out = on_disconnect(sm, conn)          # gọi khi đọc lỗi/EOF; gọi lặp cũng an toàn
Thông điệp ERROR mã SESSION_REPLACED gửi tới kết nối cũ: server gửi xong thì đóng kết nối đó.
Mở phòng: sau khi Hậu kiểm tra bộ đề hợp lệ, gọi sm.open_host(conn) rồi trả HOSTED.
"""
import secrets
from dataclasses import dataclass

from common.protocol import error
from server import chat
from server.room_manager import HOST_NAME, RoomError, RoomManager


@dataclass(eq=False)
class Session:
    token: str
    pin: str
    player_id: str | None  # None là người dẫn
    name: str
    conn: object | None = None

    @property
    def is_host(self) -> bool:
        return self.player_id is None


class SessionManager:
    def __init__(self):
        self.rooms = RoomManager()
        self.by_token: dict[str, Session] = {}
        self.by_conn: dict[object, Session] = {}

    def _new_session(self, pin, player_id, name, conn) -> Session:
        s = Session(secrets.token_urlsafe(16), pin, player_id, name, conn)
        self.by_token[s.token] = s
        self.by_conn[conn] = s
        return s

    def open_host(self, conn) -> Session:
        room = self.rooms.create_room()
        return self._new_session(room.pin, None, HOST_NAME, conn)

    def join(self, pin, name, conn) -> Session:
        if conn in self.by_conn:
            raise RoomError("ALREADY_JOINED")
        room, player = self.rooms.join(pin, name)
        return self._new_session(room.pin, player.player_id, player.name, conn)

    def resume(self, pin, name, token, conn) -> tuple[Session, object | None]:
        """Trả (phiên, kết nối cũ cần đóng hoặc None)."""
        s = self.by_token.get(token) if isinstance(token, str) else None
        if s is None or s.pin != pin or not isinstance(name, str) or s.name.casefold() != name.strip().casefold():
            raise RoomError("BAD_SESSION")
        if conn in self.by_conn:
            raise RoomError("ALREADY_JOINED")
        old = s.conn
        if old is not None:
            self.by_conn.pop(old, None)
        s.conn = conn
        self.by_conn[conn] = s
        if not s.is_host:
            self.rooms.get(pin).players[s.player_id].online = True
        return s, old

    def disconnect(self, conn) -> Session | None:
        """Dọn phiên đúng một lần: lần gọi thứ hai trả None. Giữ điểm và token để vào lại."""
        s = self.by_conn.pop(conn, None)
        if s is None:
            return None
        s.conn = None
        room = self.rooms.rooms.get(s.pin)
        if room and not s.is_host and s.player_id in room.players:
            room.players[s.player_id].online = False
        return s

    def quit(self, conn) -> Session | None:
        s = self.disconnect(conn)
        if s is None:
            return None
        room = self.rooms.rooms.get(s.pin)
        if s.is_host:
            return s  # người dẫn thoát: Tú quyết định đóng phòng
        self.rooms.leave(s.pin, s.player_id)
        if room is None or s.player_id not in room.players:
            self.by_token.pop(s.token, None)  # đã rời sảnh chờ: mã phiên hết hiệu lực
        return s

    def sessions_in(self, pin: str) -> list[Session]:
        return [s for s in self.by_token.values() if s.pin == pin]

    def conns_in(self, pin: str) -> list:
        return [s.conn for s in self.sessions_in(pin) if s.conn is not None]

    def close_room(self, pin: str) -> None:
        for s in self.sessions_in(pin):
            self.by_token.pop(s.token, None)
            if s.conn is not None:
                self.by_conn.pop(s.conn, None)
        self.rooms.close_room(pin)


def _room_update(sm: SessionManager, pin: str, event: str, name: str) -> list:
    conns = sm.conns_in(pin)
    return [(chat.notice(event, name), conns), (chat.presence(sm, pin), conns)]


def handle_message(sm: SessionManager, conn, msg: dict):
    t = msg.get("type")
    try:
        if t == "JOIN":
            s = sm.join(msg.get("pin"), msg.get("name"), conn)
            reply = {"type": "JOINED", "pin": s.pin, "player_id": s.player_id, "name": s.name, "token": s.token}
            return [(reply, [conn])] + _room_update(sm, s.pin, "JOIN", s.name)
        if t == "RESUME":
            s, old = sm.resume(msg.get("pin"), msg.get("name"), msg.get("token"), conn)
            room = sm.rooms.get(s.pin)
            reply = {"type": "RESUMED", "pin": s.pin, "player_id": s.player_id, "name": s.name, "state": room.state}
            if not s.is_host:
                p = room.players[s.player_id]
                reply.update(score=p.score, answered=sorted(p.answered))
            out = [(error("SESSION_REPLACED"), [old])] if old is not None else []
            return out + [(reply, [conn])] + _room_update(sm, s.pin, "BACK", s.name)
        if t == "QUIT":
            s = sm.quit(conn)
            out = [({"type": "BYE"}, [conn])]
            return out + (_room_update(sm, s.pin, "LEAVE", s.name) if s else [])
        if t == "CHAT":
            s = sm.by_conn.get(conn)
            if s is None:
                return [(error("NOT_JOINED"), [conn])]
            return chat.handle_chat(sm, s, msg)
        if t == "ONLINE":
            s = sm.by_conn.get(conn)
            if s is None:
                return [(error("NOT_JOINED"), [conn])]
            return [(chat.presence(sm, s.pin), [conn])]
    except RoomError as e:
        return [(error(e.code), [conn])]
    return None


def on_disconnect(sm: SessionManager, conn) -> list:
    s = sm.disconnect(conn)
    return _room_update(sm, s.pin, "LEAVE", s.name) if s else []
