import http from 'k6/http';
import { sleep } from 'k6';
export const options = { duration: '60s', vus: 10 };
const BASE_URL = __ENV.BASE_URL;
const API_KEY = __ENV.API_KEY;
export default function () {
  http.get(`${BASE_URL}/v1/example-resource`, {
    headers: { 'X-API-Key': API_KEY },
    timeout: '8000ms',
  });
  sleep(0.25);
}
