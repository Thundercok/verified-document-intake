import assert from 'node:assert/strict';
import { after, before, test } from 'node:test';
import type { AddressInfo } from 'node:net';
import type { Server } from 'node:http';
import { mkdtempSync, mkdirSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import express from 'express';
import { createApp, serveBuild } from '../server';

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

async function getJson(pathAndQuery: string) {
  const response = await fetch(`${baseUrl}${pathAndQuery}`);
  return { status: response.status, type: response.headers.get('content-type') ?? '', body: await response.json() };
}

test('dataset API rejects malformed paging and filter parameters instead of returning nulls', async () => {
  for (const query of [
    'page=abc', 'page=0', 'page=1.5', 'page=-1', 'limit=abc', 'limit=1e3', 'batch=abc',
    'source=scans', 'gate=accept', 'q=a&q=b', 'pgae=2',
  ]) {
    const { status, body } = await getJson(`/api/dataset?${query}`);
    assert.equal(status, 400, query);
    assert.equal(typeof body.error, 'string', query);
  }
});

test('dataset API keeps valid paging, clamps limit and filters by batch', async () => {
  const first = await getJson('/api/dataset?page=2&limit=500&batch=1');
  assert.equal(first.status, 200);
  assert.equal(first.body.page, 2);
  assert.equal(first.body.limit, 100);
  assert.ok(first.body.items.every((item: { batch: number }) => item.batch === 1));
  const defaults = await getJson('/api/dataset');
  assert.equal(defaults.body.page, 1);
  assert.equal(defaults.body.limit, 25);
  assert.equal(defaults.body.items.length, 25);
});

test('unknown API routes and methods answer with JSON 404', async () => {
  for (const [method, route] of [['GET', '/api/nope'], ['GET', '/api/verify'], ['DELETE', '/api/health']]) {
    const response = await fetch(`${baseUrl}${route}`, { method });
    assert.equal(response.status, 404, `${method} ${route}`);
    assert.match(response.headers.get('content-type') ?? '', /application\/json/);
    assert.match((await response.json()).error, /No API route/);
  }
});

test('verify API answers 415, not a misleading kind error, for non-JSON bodies', async () => {
  const plain = await postVerify(JSON.stringify({ kind: 'pdf_text', payload: { text: 'x' } }), 'text/plain');
  assert.equal(plain.status, 415);
  assert.match((await plain.json()).error, /application\/json/);
  const charset = await postVerify('{}', 'application/json; charset=latin9');
  assert.equal(charset.status, 415);
  assert.equal(typeof (await charset.json()).error, 'string');
});

test('PORT is validated before listening', async () => {
  const { parseListenPort } = await import('../server');
  assert.equal(parseListenPort(undefined), 3000);
  assert.equal(parseListenPort(''), 3000);
  assert.equal(parseListenPort(' 8080 '), 8080);
  assert.equal(parseListenPort('0'), 0);
  for (const bad of ['abc', '-1', '65536', '80.5', '0x50']) {
    assert.throws(() => parseListenPort(bad), /PORT must be an integer/, bad);
  }
});

test('startup names the real address and warns when HOST is not loopback', async () => {
  const { isLoopbackHost, listenUrl } = await import('../server');
  for (const host of ['127.0.0.1', '127.0.1.1', 'localhost', 'LOCALHOST', '::1']) {
    assert.equal(isLoopbackHost(host), true, host);
  }
  for (const host of ['0.0.0.0', '::', '192.168.1.5', 'example.com', '127.0.0.1.example.com']) {
    assert.equal(isLoopbackHost(host), false, host);
  }
  assert.equal(listenUrl('127.0.0.1', 3000), 'http://127.0.0.1:3000');
  assert.equal(listenUrl('::1', 3000), 'http://[::1]:3000');
});

test('verify API and the browser workbench share one implementation per form', async () => {
  const { runCccdForm, runDateAddressForm, runMstAmountForm } = await import('../src/lib/verify/forms');
  const cccd = {
    number: '074092004812', secondNumber: '074 092 004 812', birthDate: '15/08/1992',
    sex: 'Nam', birthPlace: 'Thành phố Hồ Chí Minh', nameA: 'NGUYỄN VĂN HÒA', nameB: 'Nguyễn Văn Hoà',
  };
  const local = runCccdForm(cccd);
  const remote = await (await postVerify(JSON.stringify({ kind: 'cccd', payload: cccd }))).json();
  assert.deepEqual(remote, JSON.parse(JSON.stringify({ parsed: local.card, checks: local.checks, gate: local.gate })));

  const money = { mst: '0100109106–001', amountDigits: '12.450.000 đ', amountWords: 'Mười hai triệu bốn trăm năm mươi nghìn đồng chẵn' };
  const localMoney = runMstAmountForm(money);
  const remoteMoney = await (await postVerify(JSON.stringify({ kind: 'mst_amount', payload: money }))).json();
  assert.deepEqual(remoteMoney.checks, JSON.parse(JSON.stringify(localMoney.checks)));
  assert.equal(remoteMoney.gate.action, 'ACCEPT');

  const dateOnly = { dateA: 'ngày 15 tháng 5 năm 2026', dateB: '', addrA: '', addrB: '', toneText: '' };
  const localDate = runDateAddressForm(dateOnly);
  const remoteDate = await (await postVerify(JSON.stringify({ kind: 'date_address', payload: dateOnly }))).json();
  assert.deepEqual(remoteDate.checks, JSON.parse(JSON.stringify(localDate.checks)));
  assert.equal(remoteDate.checks[0].verdict, 'undetermined');
  assert.equal(remoteDate.parsed.addrA, null);
  assert.equal(remoteDate.parsed.toneOld, null);
});

test('dataset search: Vietnamese dates, numbers without diacritics, eth look-alike and spaces', async () => {
  const expectOne = async (q: string) => {
    const { status, body } = await getJson(`/api/dataset?q=${encodeURIComponent(q)}`);
    assert.equal(status, 200, q);
    return body.total as number;
  };
  const byIso = await expectOne('2026-11-24');
  assert.ok(byIso > 0);
  for (const q of ['24/11/2026', '24-11-2026', '24.11.2026']) assert.equal(await expectOne(q), byIso, q);
  const exact = await expectOne('420/2026/NĐ-CP');
  assert.equal(exact, 1);
  for (const q of ['420/2026/nd-cp', '420/2026/NÐ-CP', '420/2026/NĐ - CP']) assert.equal(await expectOne(q), exact, q);
});

test('dataset search key folds case, diacritics, đ and spaces only', async () => {
  const { searchKey } = await import('../src/lib/api/datasetSearch');
  assert.equal(searchKey('420/2026/NĐ - CP'), '420/2026/nd-cp');
  assert.equal(searchKey('NÐ-CP'), searchKey('nđ-cp'));
  assert.notEqual(searchKey('420/2026'), searchKey('42/02026'));
});

test('verify API errors name the valid kinds and the fields of the kind', async () => {
  const kind = await postVerify(JSON.stringify({ kind: 'invoice', payload: {} }));
  assert.match((await kind.json()).error, /use one of: cccd, mst_amount, date_address, pdf_text/);
  const field = await postVerify(JSON.stringify({ kind: 'cccd', payload: { cccd: '074092004812' } }));
  assert.match((await field.json()).error, /cccd takes number, secondNumber, birthDate, sex, birthPlace, nameA, nameB/);
});

test('dataset: document types by full name, and an unknown docType says which exist', async () => {
  const count = async (query: string) => (await getJson(`/api/dataset?${query}`)).body.total as number;
  const tt = await count('docType=TT');
  assert.ok(tt > 0);
  assert.equal(await count(`q=${encodeURIComponent('thông tư')}`) >= tt, true);
  assert.equal(await count(`q=${encodeURIComponent('Quyết định')}`), await count(`q=${encodeURIComponent('quyet dinh')}`));
  assert.equal(await count(`q=${encodeURIComponent('nghị định 420')}`), 1);
  const unknown = await getJson(`/api/dataset?docType=${encodeURIComponent('qđ')}`);
  assert.equal(unknown.status, 400);
  assert.match(unknown.body.error, /docType" must be all or one of .*QĐ/);
});

test('a production build serves its files, 404s a missing chunk and index.html for routes', async () => {
  const dist = mkdtempSync(join(tmpdir(), 'vdi-dist-'));
  mkdirSync(join(dist, 'assets'));
  writeFileSync(join(dist, 'index.html'), '<!doctype html><title>app</title>');
  writeFileSync(join(dist, 'assets', 'main-abc.js'), 'export {};');
  const app = express();
  serveBuild(app, dist);
  const build = app.listen(0, '127.0.0.1');
  await new Promise<void>((resolve) => build.once('listening', () => resolve()));
  const url = `http://127.0.0.1:${(build.address() as AddressInfo).port}`;
  try {
    const chunk = await fetch(`${url}/assets/main-abc.js`);
    assert.equal(chunk.status, 200);
    // An old chunk name after a rebuild used to come back 200 with index.html.
    const stale = await fetch(`${url}/assets/DatasetExplorer-old.js`);
    assert.equal(stale.status, 404);
    assert.doesNotMatch(await stale.text(), /<!doctype/i);
    const route = await fetch(`${url}/some/page`);
    assert.equal(route.status, 200);
    assert.match(await route.text(), /<title>app<\/title>/);
  } finally {
    await new Promise<void>((resolve) => build.close(() => resolve()));
  }
});
