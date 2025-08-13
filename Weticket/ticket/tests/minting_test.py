# Create your tests here.
from django.test import TestCase
import requests
from concurrent.futures import ThreadPoolExecutor, as_completed
import time
from django.test import SimpleTestCase



API_URL = "http://127.0.0.1:8000/api/tickets/create/"
ACCESS_TOKEN = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ0b2tlbl90eXBlIjoiYWNjZXNzIiwiZXhwIjoxNzU1MDkyMDg5LCJpYXQiOjE3NTUwODg0ODksImp0aSI6IjJkNzYwNGRkNjhhNTQzZTk5Nzk3NDY5MDNkZjc1ODI2IiwidXNlcl9pZCI6Mn0.zAKiRERAzKiupsdZrCSha8wJUtQsB3nh4jRxWBI-mm4"

# 테스트할 좌석 ID (동일 좌석으로 충돌 유도)
TEST_SEAT_ID = 491  # 실제 DB 좌석 ID
TEST_SESSION_ID = 13  # 실제 공연 세션 ID
TEST_USER_ID = 2  # 실제 유저 ID (여러명이면 변경 가능)

HEADERS = {
    "Authorization": f"Bearer {ACCESS_TOKEN}",
    "Content-Type": "application/json"
}

payload = {
    "performance_session_id": TEST_SESSION_ID,
    "seat_id": TEST_SEAT_ID,
    "user_id": TEST_USER_ID
}

def reserve_ticket(user_index):
    """티켓 발행 요청"""
    try:
        res = requests.post(API_URL, headers=HEADERS, json=payload, timeout=25)
        return user_index, res.status_code, res.json()
    except Exception as e:
        return user_index, 500, {"error": str(e)}
    
class MintingConcurrencyTest(SimpleTestCase):
    def test_concurrent_reservations(self):
        start_time = time.time()
        results = []

        with ThreadPoolExecutor(max_workers=100) as executor:
            futures = [executor.submit(reserve_ticket, i) for i in range(500)]
            for future in as_completed(futures):
                results.append(future.result())

        end_time = time.time()

        success_count = sum(1 for _, code, _ in results if code == 201)
        conflict_count = sum(1 for _, code, _ in results if code == 409)
        error_count = len(results) - success_count - conflict_count

        print(f"총 요청: {len(results)}")
        print(f"성공(201): {success_count}")
        print(f"중복 예약(409): {conflict_count}")
        print(f"기타 오류: {error_count}")
        print(f"총 소요 시간: {end_time - start_time:.2f}초")

        # 실패 케이스 예시 출력
        for idx, code, resp in results[:10]:  # 처음 10개만
            if code not in (201, 409):
                print(f"[요청 {idx}] 상태코드: {code}, 응답: {resp}")