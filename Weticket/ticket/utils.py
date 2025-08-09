import re
import uuid

def parse_seat_number(seat_number):
    """
    seat_number 예: "A10"
    -> 행: 'A'
    -> 열: 10 (int)
    """
    match = re.match(r"([A-Z]+)(\d+)", seat_number)
    if match:
        row = match.group(1)
        col = int(match.group(2))
        return row, col
    return None, None

def generate_nonce():
    return uuid.uuid4().hex