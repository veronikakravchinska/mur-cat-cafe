// Стрес-тест: нарощуємо відвідувачів сходинками, доки API не почне деградувати.
import http from 'k6/http';
import { check, sleep } from 'k6';

export const options = {
  stages: [
    { duration: '20s', target: 150 },
    { duration: '20s', target: 400 },
    { duration: '20s', target: 800 },
    { duration: '20s', target: 1200 },
    { duration: '20s', target: 1600 },
    { duration: '10s', target: 0 },
  ],
  thresholds: {
    http_req_duration: ['p(95)<300'],   // та сама вимога — бачимо, на якій сходинці вона ламається
    http_req_failed: ['rate<0.01'],
  },
};

const BASE = __ENV.BASE_URL || 'http://localhost:8000';
const day = new Date();
const AT = `${day.getFullYear()}-${String(day.getMonth() + 1).padStart(2, '0')}-${String(day.getDate()).padStart(2, '0')}T15:00:00`;

export default function () {
  const catId = 1 + Math.floor(Math.random() * 8);
  const res = http.get(`${BASE}/cats/${catId}/availability?at=${AT}`, {
    tags: { name: 'GET /cats/{id}/availability' },
  });
  check(res, { 'статус 200': (r) => r.status === 200 });
  sleep(0.5);
}
