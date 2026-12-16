"""Cấu hình dùng chung. Chủ trì: Tú (bản tạm do Hợp dựng để chạy thử phần phòng/kết nối)."""

# shortcut: mã nhóm chưa chốt, đổi GROUP_ID khi có mã chính thức
GROUP_ID = 0
TCP_PORT = 9000 + GROUP_ID
UDP_PORT = 8000 + GROUP_ID

MAX_LINE = 64 * 1024         # byte tối đa của một dòng JSON
MAX_FRAME = 2 * 1024 * 1024  # byte tối đa của một khung PNG
