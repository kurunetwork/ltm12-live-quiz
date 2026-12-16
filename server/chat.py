"""Chat chung, chat riêng, danh sách online, thông báo vào/ra. Phụ trách: Hợp.

Chat bị khoá từ lúc START tới END (đang có câu hỏi hoặc đang công bố kết quả), mở lại ở END.
"""
from common.protocol import error
from server.room_manager import END, LOBBY

CHAT_OPEN = {LOBBY, END}
MAX_CHAT = 500


def notice(event: str, name: str) -> dict:
    return {"type": "NOTICE", "event": event, "name": name}  # event: JOIN / LEAVE / BACK


def presence(sm, pin: str) -> dict:
    room = sm.rooms.get(pin)
    players = [{"name": p.name, "online": p.online} for p in room.players.values()]
    return {"type": "ONLINE", "pin": pin, "players": players}


def handle_chat(sm, session, msg: dict) -> list:
    room = sm.rooms.get(session.pin)
    me = [session.conn]
    if room.state not in CHAT_OPEN:
        return [(error("CHAT_LOCKED"), me)]
    text = msg.get("text")
    if not isinstance(text, str) or not 1 <= len(text.strip()) <= MAX_CHAT:
        return [(error("BAD_CHAT"), me)]
    out = {"type": "CHAT", "from": session.name, "from_host": session.is_host, "text": text.strip()}
    to = msg.get("to")
    if to is None:
        return [(dict(out, private=False), sm.conns_in(session.pin))]
    target = next((s for s in sm.sessions_in(session.pin)
                   if isinstance(to, str) and s.name.casefold() == to.strip().casefold() and s.conn is not None), None)
    if target is None:
        return [(error("NOT_FOUND", to=to), me)]
    return [(dict(out, private=True, to=target.name), [target.conn] if target is session else [target.conn, session.conn])]
