"""Kết nối TCP dùng chung cho client và màn hình phòng chờ. Phụ trách: Hợp.

Connection chạy mạng ở luồng riêng, đẩy mọi thông điệp nhận được vào một Queue. Chỉ luồng chính
cập nhật Tkinter (root.after). Thông điệp nội bộ do client tự sinh có type bắt đầu bằng "_":
    _DISCONNECTED  mất kết nối (kèm reason)
    _FOUND         kết quả tìm server UDP (kèm servers)
Câu hỏi có ảnh: khung PNG đọc ngay sau dòng QUESTION, gắn vào msg["image_bytes"].

Tú (host_client) và Hậu (player_client) dùng:
    conn = Connection(events_queue)
    LobbyFrame(root, conn, on_event=ham_xu_ly_cac_thong_diep_con_lai).pack(...)
"""
import queue
import socket
import struct
import threading
import tkinter as tk
from tkinter import messagebox, ttk

from common.config import MAX_FRAME, MAX_LINE, TCP_PORT
from common.protocol import ProtocolError, decode, encode
from network.discovery import discover

FRAME_AFTER = {"QUESTION"}  # các thông điệp có thể kèm một khung PNG phía sau
ERROR_TEXT = {
    "BAD_PIN": "Sai mã PIN.",
    "NAME_TAKEN": "Tên đã có người dùng, hãy chọn tên khác.",
    "BAD_NAME": "Tên phải dài 1–20 ký tự.",
    "ROOM_STARTED": "Phòng đã bắt đầu, không nhận người mới.",
    "BAD_SESSION": "Không khôi phục được phiên cũ.",
    "CHAT_LOCKED": "Chat đang khoá trong lúc có câu hỏi.",
    "NOT_FOUND": "Người nhận không còn trực tuyến.",
    "SESSION_REPLACED": "Phiên này đã được mở ở kết nối khác.",
}


class Connection:
    def __init__(self, events: queue.Queue):
        self.events = events
        self.sock = None
        self.addr = None
        self.send_lock = threading.Lock()
        self.session = None  # (pin, name, token) sau JOINED, dùng để RESUME
        self._buf = bytearray()

    @property
    def connected(self) -> bool:
        return self.sock is not None

    def connect(self, host: str, port: int, timeout: float = 5.0) -> None:
        sock = socket.create_connection((host, port), timeout=timeout)
        sock.settimeout(None)  # luồng đọc chờ chặn; ngắt bằng close()
        self.addr, self.sock, self._buf = (host, port), sock, bytearray()
        threading.Thread(target=self._read_loop, args=(sock,), name="net-reader", daemon=True).start()

    def send(self, msg: dict) -> bool:
        sock = self.sock
        if sock is None:
            return False
        try:
            with self.send_lock:
                sock.sendall(encode(msg))
            return True
        except OSError as e:
            self._lost(sock, str(e))
            return False

    def resume(self, timeout: float = 5.0) -> None:
        """Kết nối lại tới server cũ và gửi RESUME bằng mã phiên đã lưu."""
        pin, name, token = self.session
        self.connect(*self.addr, timeout=timeout)
        self.send({"type": "RESUME", "pin": pin, "name": name, "token": token})

    def close(self) -> None:
        sock, self.sock = self.sock, None
        if sock is not None:
            try:
                with self.send_lock:
                    sock.sendall(encode({"type": "QUIT"}))
            except OSError:
                pass
            sock.close()

    def _lost(self, sock, reason: str) -> None:
        if self.sock is sock:  # chỉ báo một lần cho đúng socket đang dùng
            self.sock = None
            sock.close()
            self.events.put({"type": "_DISCONNECTED", "reason": reason})

    def _recv_more(self, sock) -> None:
        chunk = sock.recv(65536)
        if not chunk:
            raise ConnectionError("Server đã đóng kết nối")
        self._buf += chunk

    def _read_line(self, sock) -> bytes:
        while (i := self._buf.find(b"\n")) < 0:
            if len(self._buf) > MAX_LINE:
                raise ProtocolError("LINE_TOO_LONG")
            self._recv_more(sock)
        line = bytes(self._buf[:i])
        del self._buf[:i + 1]
        return line

    def _read_exact(self, sock, n: int) -> bytes:
        while len(self._buf) < n:
            self._recv_more(sock)
        data = bytes(self._buf[:n])
        del self._buf[:n]
        return data

    def _read_loop(self, sock) -> None:
        try:
            while True:
                msg = decode(self._read_line(sock))
                if msg["type"] in FRAME_AFTER and msg.get("image") is not None:
                    (size,) = struct.unpack("!I", self._read_exact(sock, 4))
                    if size > MAX_FRAME:
                        raise ProtocolError("FRAME_TOO_LARGE")
                    msg["image_bytes"] = self._read_exact(sock, size)
                if msg["type"] in ("JOINED", "RESUMED"):
                    self.session = (msg["pin"], msg["name"], msg.get("token") or self.session[2])
                self.events.put(msg)
        except (OSError, ConnectionError, ProtocolError) as e:
            self._lost(sock, str(e))


class LobbyFrame(ttk.Frame):
    """Màn hình kết nối + phòng chờ + chat. Thông điệp không thuộc phần này chuyển cho on_event."""

    def __init__(self, master, conn: Connection, on_event=None, poll_ms: int = 100):
        super().__init__(master, padding=8)
        self.conn, self.on_event, self.poll_ms = conn, on_event, poll_ms
        self.names: list[str] = []

        form = ttk.Frame(self)
        form.pack(fill="x")
        self.host_var = tk.StringVar(value="127.0.0.1")
        self.port_var = tk.StringVar(value=str(TCP_PORT))
        self.pin_var = tk.StringVar()
        self.name_var = tk.StringVar()
        for col, (label, var, width) in enumerate([("IP", self.host_var, 14), ("Cổng", self.port_var, 6),
                                                   ("PIN", self.pin_var, 8), ("Tên", self.name_var, 14)]):
            ttk.Label(form, text=label).grid(row=0, column=col * 2, padx=(0, 4))
            ttk.Entry(form, textvariable=var, width=width).grid(row=0, column=col * 2 + 1, padx=(0, 8))
        ttk.Button(form, text="Tìm server", command=self.find_server).grid(row=0, column=8)
        self.join_btn = ttk.Button(form, text="Vào phòng", command=self.join)
        self.join_btn.grid(row=0, column=9, padx=4)
        self.resume_btn = ttk.Button(form, text="Kết nối lại", command=self.reconnect, state="disabled")
        self.resume_btn.grid(row=0, column=10)

        self.status = tk.StringVar(value="Chưa kết nối")
        ttk.Label(self, textvariable=self.status).pack(anchor="w", pady=4)

        body = ttk.Frame(self)
        body.pack(fill="both", expand=True)
        self.players = tk.Listbox(body, width=22)
        self.players.pack(side="left", fill="y")
        self.log = tk.Text(body, height=12, state="disabled", wrap="word")
        self.log.pack(side="left", fill="both", expand=True, padx=(8, 0))

        bar = ttk.Frame(self)
        bar.pack(fill="x", pady=(6, 0))
        self.to_var = tk.StringVar(value="Tất cả")
        self.to_box = ttk.Combobox(bar, textvariable=self.to_var, values=["Tất cả"], width=14, state="readonly")
        self.to_box.pack(side="left")
        self.chat_var = tk.StringVar()
        entry = ttk.Entry(bar, textvariable=self.chat_var)
        entry.pack(side="left", fill="x", expand=True, padx=6)
        entry.bind("<Return>", lambda _e: self.send_chat())
        ttk.Button(bar, text="Gửi", command=self.send_chat).pack(side="left")

        self.after(self.poll_ms, self._poll)

    # --- thao tác người dùng ---
    def find_server(self):
        self.status.set("Đang tìm server trong LAN...")
        q = self.conn.events
        threading.Thread(target=lambda: q.put({"type": "_FOUND", "servers": discover()}),
                         name="udp-discover", daemon=True).start()

    def join(self):
        try:
            port = int(self.port_var.get())
            if not self.conn.connected:
                self.conn.connect(self.host_var.get().strip(), port)
        except (ValueError, OSError) as e:
            messagebox.showerror("Không kết nối được", str(e))
            return
        self.conn.send({"type": "JOIN", "pin": self.pin_var.get().strip(), "name": self.name_var.get().strip()})

    def reconnect(self):
        try:
            self.conn.resume()
        except OSError as e:
            messagebox.showerror("Không kết nối lại được", str(e))

    def send_chat(self):
        text = self.chat_var.get().strip()
        if not text:
            return
        msg = {"type": "CHAT", "text": text}
        if self.to_var.get() != "Tất cả":
            msg["to"] = self.to_var.get()
        if self.conn.send(msg):
            self.chat_var.set("")

    # --- nhận sự kiện từ luồng mạng ---
    def _write(self, line: str):
        self.log.configure(state="normal")
        self.log.insert("end", line + "\n")
        self.log.see("end")
        self.log.configure(state="disabled")

    def _poll(self):
        try:
            while True:
                self.handle(self.conn.events.get_nowait())
        except queue.Empty:
            pass
        self.after(self.poll_ms, self._poll)

    def handle(self, msg: dict):
        t = msg["type"]
        if t == "_FOUND":
            if msg["servers"]:
                ip, port, name = msg["servers"][0]
                self.host_var.set(ip)
                self.port_var.set(str(port))
                self.status.set(f"Tìm thấy {name} tại {ip}:{port}")
            else:
                self.status.set("Không tìm thấy server, hãy nhập IP và cổng.")
        elif t in ("JOINED", "RESUMED"):
            self.status.set(f"Đã vào phòng {msg['pin']} với tên {msg['name']}")
            self.join_btn.configure(state="disabled")
            self.resume_btn.configure(state="disabled")
            if self.on_event:
                self.on_event(msg)  # RESUMED có state/score để màn hình chính khôi phục
        elif t == "ONLINE":
            self.players.delete(0, "end")
            for p in msg["players"]:
                self.players.insert("end", p["name"] + ("" if p["online"] else " (mất kết nối)"))
            self.names = [p["name"] for p in msg["players"] if p["online"]]
            self.to_box.configure(values=["Tất cả"] + self.names)
        elif t == "NOTICE":
            verb = {"JOIN": "đã vào phòng", "LEAVE": "đã rời phòng", "BACK": "đã kết nối lại"}.get(msg["event"], "")
            self._write(f"* {msg['name']} {verb}")
        elif t == "CHAT":
            who = msg["from"] + (f" → {msg['to']}" if msg.get("private") else "")
            self._write(f"{who}: {msg['text']}")
        elif t == "ERROR" and msg.get("code") in ERROR_TEXT:
            self.status.set(ERROR_TEXT[msg["code"]])
            if msg["code"] in ("BAD_PIN", "NAME_TAKEN", "BAD_NAME", "ROOM_STARTED"):
                self.join_btn.configure(state="normal")
        elif t == "_DISCONNECTED":
            self.status.set("Mất kết nối: " + msg.get("reason", ""))
            self.join_btn.configure(state="normal" if self.conn.session is None else "disabled")
            self.resume_btn.configure(state="normal" if self.conn.session else "disabled")
            if self.on_event:
                self.on_event(msg)
        elif self.on_event:
            self.on_event(msg)


if __name__ == "__main__":
    root = tk.Tk()
    root.title("QuizClass – Phòng chờ (thử riêng)")
    conn = Connection(queue.Queue())
    LobbyFrame(root, conn, on_event=print).pack(fill="both", expand=True)
    root.protocol("WM_DELETE_WINDOW", lambda: (conn.close(), root.destroy()))
    root.mainloop()
