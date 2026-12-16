"""Kiểm thử phần phòng, phiên, chat, tìm server UDP và kết nối client. Phụ trách: Hợp.

Chạy từ thư mục gốc:  python -m unittest tests.test_session -v
"""
import asyncio
import queue
import socket
import threading
import unittest

from common.protocol import decode, encode
from server.room_manager import ACTIVE, END, HOST_NAME
from server.session_manager import SessionManager, handle_message, on_disconnect


def sent_to(out, conn):
    """Các thông điệp trong kết quả xử lý được gửi tới conn."""
    return [m for m, conns in out if conn in conns]


def types(msgs):
    return [m["type"] for m in msgs]


class RoomAndSessionTest(unittest.TestCase):
    def setUp(self):
        self.sm = SessionManager()
        self.host = object()
        self.pin = self.sm.open_host(self.host).pin

    def join(self, name, conn=None):
        conn = conn or object()
        return conn, handle_message(self.sm, conn, {"type": "JOIN", "pin": self.pin, "name": name})

    def test_pin_is_six_digit_string(self):
        self.assertRegex(self.pin, r"^\d{6}$")

    def test_join_ok_notifies_room(self):
        a, out = self.join("An")
        joined = sent_to(out, a)[0]
        self.assertEqual(joined["type"], "JOINED")
        self.assertTrue(joined["token"])
        self.assertIn("NOTICE", types(sent_to(out, self.host)))
        online = [m for m in sent_to(out, self.host) if m["type"] == "ONLINE"][0]
        self.assertEqual(online["players"], [{"name": "An", "online": True}])

    def test_bad_pin(self):
        c = object()
        for pin in ("000000" if self.pin != "000000" else "111111", 123456, None, "abc"):
            out = handle_message(self.sm, c, {"type": "JOIN", "pin": pin, "name": "An"})
            self.assertEqual(sent_to(out, c)[0]["code"], "BAD_PIN")
        self.assertEqual(self.sm.rooms.get(self.pin).players, {})

    def test_name_taken_case_insensitive_and_host_name_reserved(self):
        self.join("An")
        for name in ("an", " AN ", HOST_NAME):
            c, out = self.join(name)
            self.assertEqual(sent_to(out, c)[0]["code"], "NAME_TAKEN")
        self.assertEqual(len(self.sm.rooms.get(self.pin).players), 1)

    def test_bad_name(self):
        for name in ("", "   ", "x" * 21, "a\nb", 42):
            c, out = self.join(name)
            self.assertEqual(sent_to(out, c)[0]["code"], "BAD_NAME")

    def test_join_after_start_rejected(self):
        self.sm.rooms.get(self.pin).state = ACTIVE
        c, out = self.join("Muộn")
        self.assertEqual(sent_to(out, c)[0]["code"], "ROOM_STARTED")

    def test_disconnect_cleans_once_and_resume_keeps_score(self):
        a, out = self.join("An")
        token = sent_to(out, a)[0]["token"]
        room = self.sm.rooms.get(self.pin)
        player = room.find_by_name("An")
        player.score, player.answered = 875, {1}
        room.state = ACTIVE

        self.assertTrue(on_disconnect(self.sm, a))
        self.assertEqual(on_disconnect(self.sm, a), [])  # gọi lần hai không làm gì
        self.assertFalse(player.online)

        b = object()
        out = handle_message(self.sm, b, {"type": "RESUME", "pin": self.pin, "name": "An", "token": token})
        resumed = sent_to(out, b)[0]
        self.assertEqual((resumed["type"], resumed["score"], resumed["answered"], resumed["state"]),
                         ("RESUMED", 875, [1], ACTIVE))
        self.assertTrue(player.online)
        self.assertIs(self.sm.by_conn[b].player_id, player.player_id)

    def test_resume_wrong_token_or_name(self):
        a, out = self.join("An")
        token = sent_to(out, a)[0]["token"]
        on_disconnect(self.sm, a)
        for name, tok in (("An", "sai"), ("Bình", token), ("An", None)):
            c = object()
            out = handle_message(self.sm, c, {"type": "RESUME", "pin": self.pin, "name": name, "token": tok})
            self.assertEqual(sent_to(out, c)[0]["code"], "BAD_SESSION")

    def test_resume_while_online_replaces_old_connection(self):
        a, out = self.join("An")
        token = sent_to(out, a)[0]["token"]
        b = object()
        out = handle_message(self.sm, b, {"type": "RESUME", "pin": self.pin, "name": "An", "token": token})
        self.assertEqual(sent_to(out, a)[0]["code"], "SESSION_REPLACED")
        self.assertNotIn(a, self.sm.by_conn)
        self.assertEqual(on_disconnect(self.sm, a), [])  # kết nối cũ đóng sau đó không làm người chơi offline
        self.assertTrue(self.sm.rooms.get(self.pin).find_by_name("An").online)

    def test_quit_in_lobby_frees_name(self):
        a, _ = self.join("An")
        out = handle_message(self.sm, a, {"type": "QUIT"})
        self.assertEqual(sent_to(out, a)[0]["type"], "BYE")
        c, out = self.join("An")
        self.assertEqual(sent_to(out, c)[0]["type"], "JOINED")

    def test_unknown_message_not_handled(self):
        self.assertIsNone(handle_message(self.sm, object(), {"type": "ANSWER"}))


class ChatTest(unittest.TestCase):
    def setUp(self):
        self.sm = SessionManager()
        self.host = object()
        self.pin = self.sm.open_host(self.host).pin
        self.a, self.b = object(), object()
        for conn, name in ((self.a, "An"), (self.b, "Bình")):
            handle_message(self.sm, conn, {"type": "JOIN", "pin": self.pin, "name": name})

    def chat(self, conn, text, to=None):
        msg = {"type": "CHAT", "text": text}
        if to is not None:
            msg["to"] = to
        return handle_message(self.sm, conn, msg)

    def test_public_chat_reaches_everyone(self):
        out = self.chat(self.a, " Xin chào ")
        msg, conns = out[0]
        self.assertEqual((msg["from"], msg["text"], msg["private"]), ("An", "Xin chào", False))
        self.assertCountEqual(conns, [self.host, self.a, self.b])

    def test_private_chat_only_sender_and_target(self):
        out = self.chat(self.a, "bí mật", to="bình")
        msg, conns = out[0]
        self.assertTrue(msg["private"])
        self.assertCountEqual(conns, [self.a, self.b])
        self.assertNotIn(self.host, conns)

    def test_chat_locked_while_question_open_and_reopens_at_end(self):
        room = self.sm.rooms.get(self.pin)
        room.state = ACTIVE
        self.assertEqual(sent_to(self.chat(self.a, "gợi ý?"), self.a)[0]["code"], "CHAT_LOCKED")
        self.assertEqual(sent_to(self.chat(self.a, "gợi ý?", to="Bình"), self.b), [])
        room.state = END
        self.assertEqual(self.chat(self.a, "gg")[0][0]["type"], "CHAT")

    def test_chat_to_offline_or_bad_text(self):
        on_disconnect(self.sm, self.b)
        self.assertEqual(sent_to(self.chat(self.a, "alo", to="Bình"), self.a)[0]["code"], "NOT_FOUND")
        for text in ("", "   ", "x" * 501, None):
            self.assertEqual(sent_to(self.chat(self.a, text), self.a)[0]["code"], "BAD_CHAT")

    def test_chat_before_join(self):
        c = object()
        self.assertEqual(sent_to(self.chat(c, "hi"), c)[0]["code"], "NOT_JOINED")


class DiscoveryTest(unittest.TestCase):
    def test_discover_finds_responder_on_localhost(self):
        from network.discovery import discover, start_responder

        ready, stop, port = threading.Event(), threading.Event(), []

        async def serve():
            transport = await start_responder(9123, udp_port=0, host="127.0.0.1", name="Phòng thử")
            port.append(transport.get_extra_info("sockname")[1])
            ready.set()
            while not stop.is_set():
                await asyncio.sleep(0.02)
            transport.close()

        t = threading.Thread(target=asyncio.run, args=(serve(),), daemon=True)
        t.start()
        self.assertTrue(ready.wait(5))
        try:
            found = discover(udp_port=port[0], timeout=1.0, retries=2, target="127.0.0.1")
        finally:
            stop.set()
            t.join(5)
        self.assertEqual(found, [("127.0.0.1", 9123, "Phòng thử")])

    def test_discover_none_returns_empty(self):
        from network.discovery import discover

        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.bind(("127.0.0.1", 0))
            free_port = s.getsockname()[1]
        self.assertEqual(discover(udp_port=free_port, timeout=0.2, retries=2, target="127.0.0.1"), [])


class ConnectionTest(unittest.TestCase):
    """Client thật nói chuyện với server giả: JOINED, khung PNG sau QUESTION, rồi mất kết nối."""

    def test_connection_reads_lines_frames_and_reports_disconnect(self):
        from client.lobby import Connection
        from common.protocol import encode_frame

        srv = socket.create_server(("127.0.0.1", 0))
        port = srv.getsockname()[1]
        received = []

        def fake_server():
            c, _ = srv.accept()
            with c:
                f = c.makefile("rb")
                received.append(decode(f.readline()))
                png = b"\x89PNG fake"
                # gửi cắt nhỏ để thử bộ đệm ghép dòng và khung
                data = (encode({"type": "JOINED", "pin": "042681", "player_id": "p-1", "name": "An", "token": "t"})
                        + encode({"type": "QUESTION", "question_id": 1, "image": "img1"}) + encode_frame(png)
                        + encode({"type": "CHAT", "from": "Bình", "text": "chào"}))
                for i in range(0, len(data), 7):
                    c.sendall(data[i:i + 7])
            srv.close()

        threading.Thread(target=fake_server, daemon=True).start()
        events = queue.Queue()
        conn = Connection(events)
        conn.connect("127.0.0.1", port)
        conn.send({"type": "JOIN", "pin": "042681", "name": "An"})

        got = [events.get(timeout=5) for _ in range(4)]
        self.assertEqual(received, [{"type": "JOIN", "pin": "042681", "name": "An"}])
        self.assertEqual(types(got), ["JOINED", "QUESTION", "CHAT", "_DISCONNECTED"])
        self.assertEqual(got[1]["image_bytes"], b"\x89PNG fake")
        self.assertEqual(conn.session, ("042681", "An", "t"))
        self.assertFalse(conn.connected)
        self.assertTrue(events.empty())  # chỉ báo mất kết nối một lần


if __name__ == "__main__":
    unittest.main()
