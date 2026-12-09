// Навантажувальний тест варіанта 7: 150 віртуальних відвідувачів протягом 1 хвилини.
// Вимога: p95 часу відповіді GET /cats/{id}/availability < 300 мс, помилок < 1 %.
import http from 'k6/http';
import { check, sleep } from 'k6';

export const options = {
  vus: 150,
  duration: '1m',
  thresholds: {
    http_req_duration: ['p(95)<300'],
    http_req_failed: ['rate<0.01'],
  },
};

const BASE = __ENV.BASE_URL || 'http://localhost:8000';

// Момент перевірки — сьогодні о 15:00, щоб тест не залежав від того, коли його запущено
// (о 23:00 кафе зачинене і API чесно відповідає 400).
const day = new Date();
const AT = `${day.getFullYear()}-${String(day.getMonth() + 1).padStart(2, '0')}-${String(day.getDate()).padStart(2, '0')}T15:00:00`;

export default function () {
  const catId = 1 + Math.floor(Math.random() * 8);                 // коти 1..8
  const withChild = Math.random() < 0.3;                            // 30 % гостей з дитиною
  const childAge = withChild ? `&child_age=${3 + Math.floor(Math.random() * 12)}` : '';
  const res = http.get(`${BASE}/cats/${catId}/availability?at=${AT}${childAge}`, {
    tags: { name: 'GET /cats/{id}/availability' },                  // одна група в метриках
  });
  check(res, {
    'статус 200': (r) => r.status === 200,
    'є поле available': (r) => typeof r.json('available') === 'boolean',
  });
  sleep(0.5);                                                       // відвідувач читає відповідь
}
