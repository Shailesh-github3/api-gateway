import http from 'k6/http';
import { sleep } from 'k6';

export const options = {
  scenarios: {
    starter: {
      executor: 'constant-vus',
      vus: 1,
      duration: '35s',
      exec: 'starterTraffic',
    },
    pro: {
      executor: 'constant-vus',
      vus: 1,
      duration: '35s',
      exec: 'proTraffic',
    },
  },
};

const BASE_URL = __ENV.BASE_URL;
const STARTER_KEY = __ENV.STARTER_KEY;
const PRO_KEY = __ENV.PRO_KEY;

export function starterTraffic() {
  http.get(`${BASE_URL}/v1/example-resource`, {
    headers: { 'X-API-Key': STARTER_KEY },
    tags: { tenant: 'STARTER' },
    timeout: '5000ms',
  });
  sleep(2.0);
}

export function proTraffic() {
  http.get(`${BASE_URL}/v1/example-resource`, {
    headers: { 'X-API-Key': PRO_KEY },
    tags: { tenant: 'PRO' },
    timeout: '5000ms',
  });
  sleep(0.2);
}
