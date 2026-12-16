"""Đóng/mở khung thông điệp. Chủ trì: Tú.

shortcut: bản tối thiểu do Hợp dựng để phần phòng/kết nối chạy được; Tú thay bằng bản chính thức,
giữ nguyên tên hàm encode/decode/encode_frame/error để không phải sửa nơi gọi.
"""
import json
import struct

from common.config import MAX_FRAME, MAX_LINE


class ProtocolError(Exception):
    """Dữ liệu vi phạm giao thức: bên nhận nên ngắt kết nối vi phạm."""


def encode(msg: dict) -> bytes:
    data = json.dumps(msg, ensure_ascii=False, separators=(",", ":")).encode("utf-8") + b"\n"
    if len(data) > MAX_LINE:
        raise ProtocolError("LINE_TOO_LONG")
    return data


def decode(line: bytes) -> dict:
    if len(line) > MAX_LINE:
        raise ProtocolError("LINE_TOO_LONG")
    try:
        msg = json.loads(line.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as e:
        raise ProtocolError("BAD_MESSAGE") from e
    if not isinstance(msg, dict) or not isinstance(msg.get("type"), str):
        raise ProtocolError("BAD_MESSAGE")
    return msg


def encode_frame(data: bytes) -> bytes:
    if len(data) > MAX_FRAME:
        raise ProtocolError("FRAME_TOO_LARGE")
    return struct.pack("!I", len(data)) + data


def error(code: str, **extra) -> dict:
    return {"type": "ERROR", "code": code, **extra}
