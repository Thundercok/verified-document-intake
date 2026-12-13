import assert from 'node:assert/strict';
import { after, before, test } from 'node:test';
import type { AddressInfo } from 'node:net';
import type { Server } from 'node:http';
import { createApp } from '../server';

let server: Server;
let baseUrl: string;

before(async () => {
  const app = await createApp({ mountFrontend: false });
  server = app.listen(0, '127.0.0.1');
  await new Promise<void>((resolve, reject) => {
    server.once('listening', resolve);
    server.once('error', reject);
  });
  const address = server.address() as AddressInfo;
  baseUrl = `http://127.0.0.1:${address.port}`;
});

after(async () => {
  await new Promise<void>((resolve, reject) => {
    server.close((error) => (error ? reject(error) : resolve()));
  });
});

async function postVerify(body: string, contentType = 'application/json') {
  return fetch(`${baseUrl}/api/verify`, {
    method: 'POST',
    headers: { 'content-type': contentType },
    body,
  });
}

test('verify API accepts a valid verifier request', async () => {
  const response = await postVerify(JSON.stringify({
    kind: 'mst_amount',
    payload: { mst: '0100109106' },
  }));
  assert.equal(response.status, 200);
  const result = await response.json() as { checks: unknown[]; gate: { action: string } };
  assert.ok(Array.isArray(result.checks));
  assert.equal(result.gate.action, 'ACCEPT');
});

test('verify API rejects non-object bodies and payloads', async () => {
  for (const body of ['null', '[]', JSON.stringify({ kind: 'cccd', payload: [] })]) {
    const response = await postVerify(body);
    assert.equal(response.status, 400);
    assert.equal(typeof (await response.json()).error, 'string');
  }
});

test('verify API rejects unknown kinds, unexpected fields, and non-string values', async () => {
  const invalidBodies = [
    { kind: 'not-a-verifier', payload: {} },
    { kind: 'mst_amount', payload: { mst: 123 } },
    { kind: 'cccd', payload: { number: '074092004812', admin: true } },
  ];

  for (const body of invalidBodies) {
    const response = await postVerify(JSON.stringify(body));
    assert.equal(response.status, 400);
    assert.equal(typeof (await response.json()).error, 'string');
  }
});

test('verify API requires text for copied-PDF cleanup', async () => {
  const response = await postVerify(JSON.stringify({ kind: 'pdf_text', payload: {} }));
  assert.equal(response.status, 400);
  assert.match((await response.json()).error, /text.*required/i);
});

test('verify API returns JSON for malformed request bodies', async () => {
  const response = await postVerify('{not valid JSON');
  assert.equal(response.status, 400);
  assert.deepEqual(await response.json(), { error: 'Malformed JSON request body' });
});

test('verify API returns JSON when the request body exceeds the limit', async () => {
  const response = await postVerify(JSON.stringify({
    kind: 'pdf_text',
    payload: { text: 'x'.repeat(1_100_000) },
  }));
  assert.equal(response.status, 413);
  assert.deepEqual(await response.json(), { error: 'Request body exceeds the 1 MB limit' });
});
