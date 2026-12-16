"""Tìm server trong LAN bằng UDP broadcast: client gửi DISCOVER, server đáp HERE. Phụ trách: Hợp.

Server (Hải gọi trong server.py):  transport = await start_responder(tcp_port)
Client:                            servers = discover()  -> [(ip, tcp_port, name), ...]
Không tìm thấy thì giao diện cho nhập IP và cổng bằng tay.
"""
import asyncio
import json
import socket
import time

from common.config import UDP_PORT

DISCOVER = json.dumps({"type": "DISCOVER"}).encode()


class DiscoveryResponder(asyncio.DatagramProtocol):
    def __init__(self, tcp_port: int, name: str):
        self.reply = json.dumps({"type": "HERE", "tcp_port": tcp_port, "name": name}, ensure_ascii=False).encode()
        self.transport = None

    def connection_made(self, transport):
        self.transport = transport

    def datagram_received(self, data, addr):
        try:
            msg = json.loads(data.decode("utf-8"))
        except (UnicodeDecodeError, ValueError):
            return  # gói rác: bỏ qua, không trả lời
        if isinstance(msg, dict) and msg.get("type") == "DISCOVER":
            self.transport.sendto(self.reply, addr)


async def start_responder(tcp_port: int, udp_port: int = UDP_PORT, host: str = "0.0.0.0", name: str = "QuizClass"):
    loop = asyncio.get_running_loop()
    transport, _ = await loop.create_datagram_endpoint(
        lambda: DiscoveryResponder(tcp_port, name), local_addr=(host, udp_port))
    return transport


def discover(udp_port: int = UDP_PORT, timeout: float = 1.0, retries: int = 3,
             target: str = "255.255.255.255") -> list[tuple[str, int, str]]:
    """Gửi lại DISCOVER tối đa `retries` lần (UDP có thể mất gói), mỗi lần chờ `timeout` giây."""
    found = {}
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        for _ in range(retries):
            sock.sendto(DISCOVER, (target, udp_port))
            deadline = time.monotonic() + timeout
            while (left := deadline - time.monotonic()) > 0:
                sock.settimeout(left)
                try:
                    data, addr = sock.recvfrom(2048)
                except (socket.timeout, ConnectionResetError):
                    break  # Windows báo ConnectionResetError khi cổng đích không mở
                try:
                    msg = json.loads(data.decode("utf-8"))
                    port = int(msg["tcp_port"])
                except (UnicodeDecodeError, ValueError, KeyError, TypeError):
                    continue
                if msg.get("type") == "HERE" and 0 < port < 65536:
                    found[(addr[0], port)] = str(msg.get("name", ""))
            if found:
                break
    return [(ip, port, name) for (ip, port), name in found.items()]
