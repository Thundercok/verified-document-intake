import express from 'express';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { parseVbcpJsonl, type VbcpDocument } from './src/lib/dataset/vbcpJsonl';
import { parseDatasetQuery, validateVerifierRequest } from './src/lib/api/validation';
import { OcrMetricsSummary, parseOcrMetrics } from './src/lib/api/ocrMetrics';
import { documentMatches } from './src/lib/api/datasetSearch';
import { runCccdForm, runDateAddressForm, runMstAmountForm } from './src/lib/verify/forms';
import {
  cleanCopiedText,
} from './src/lib/verify/index';
import {
  DOSSIER_SCENARIOS,
  FIELD_TYPE_COVERAGE,
  FORM_COVERAGE_ROWS,
  REAL_SCAN_BATCH_AUDITS,
  VERIFIER_CONTRIBUTIONS,
} from './src/data/auditData';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

let cachedDocs: VbcpDocument[] = [];
let cachedOcrMetrics: OcrMetricsSummary | null = null;

function loadStaticDatasets() {
  const jsonlPath = path.resolve(__dirname, 'dataset/vbcp-numdate/documents.jsonl');
  if (!fs.existsSync(jsonlPath)) {
    throw new Error(`Required dataset not found: ${jsonlPath}`);
  }
  const raw = fs.readFileSync(jsonlPath, 'utf-8');
  cachedDocs = parseVbcpJsonl(raw, path.relative(__dirname, jsonlPath));

  const ocrPath = path.resolve(__dirname, 'audits/pii_fulltext/public_ocr_metrics.json');
  if (fs.existsSync(ocrPath)) {
    try {
      const { metrics, warnings } = parseOcrMetrics(JSON.parse(fs.readFileSync(ocrPath, 'utf-8')));
      for (const warning of warnings) console.warn(`public_ocr_metrics.json: ${warning}`);
      cachedOcrMetrics = metrics;
    } catch (err) {
      console.warn('Could not parse public_ocr_metrics.json:', err);
    }
  }
}

loadStaticDatasets();

function isDocAccepted(doc: VbcpDocument): boolean {
  const gateKeys = Object.keys(doc.gates || {});
  const latestKey = gateKeys[gateKeys.length - 1];
  if (!latestKey) return false;
  const g = doc.gates[latestKey];
  return Boolean(g?.number && g?.date);
}

export async function createApp(options: { mountFrontend?: boolean } = {}) {
  const app = express();
  app.disable('x-powered-by');
  app.use(express.json({ limit: '1mb' }));

  app.get('/api/health', (_req, res) => {
    res.json({
      ok: true,
      documentsLoaded: cachedDocs.length,
      ocrCandidatesLoaded: cachedOcrMetrics?.candidates.length ?? 0,
    });
  });

  app.get('/api/overview', (_req, res) => {
    const scanCount = cachedDocs.filter((d) => d.scan).length;
    const textLayerPresentCount = cachedDocs.filter(
      (d) => d.text_layer && (d.text_layer.number || d.text_layer.date),
    ).length;
    const acceptedCount = cachedDocs.filter(isDocAccepted).length;
    const batches = [...new Set(cachedDocs.map((d) => d.batch))].sort((a, b) => a - b);
    const docTypes = [...new Set(cachedDocs.map((d) => d.doc_type))].sort();

    res.json({
      dataset: {
        totalDocuments: cachedDocs.length,
        scanDocuments: scanCount,
        digitalPdfDocuments: cachedDocs.length - scanCount,
        textLayerNumberOrDateCount: textLayerPresentCount,
        latestGateAcceptedCount: acceptedCount,
        batches,
        docTypes,
      },
      realScanAudits: REAL_SCAN_BATCH_AUDITS,
      coverage: {
        scenarios: DOSSIER_SCENARIOS,
        forms: FORM_COVERAGE_ROWS,
        fieldTypes: FIELD_TYPE_COVERAGE,
        verifierContributions: VERIFIER_CONTRIBUTIONS,
      },
    });
  });

  app.get('/api/dataset', (req, res) => {
    const parsedQuery = parseDatasetQuery(req.query as Record<string, unknown>);
    if (!parsedQuery.ok) {
      res.status(400).json({ error: parsedQuery.error });
      return;
    }
    const { q, batch, docType, source, gate, page, limit } = parsedQuery.value;
    if (docType && docType !== 'all' && !cachedDocs.some((doc) => doc.doc_type === docType)) {
      const known = [...new Set(cachedDocs.map((d) => d.doc_type))].sort().join(', ');
      res.status(400).json({ error: `Query parameter "docType" must be all or one of ${known}, got "${docType}"` });
      return;
    }

    const filtered = cachedDocs.filter((doc) => {
      if (batch !== null && doc.batch !== batch) return false;
      if (docType && docType !== 'all' && doc.doc_type !== docType) return false;
      if (source === 'scan' && !doc.scan) return false;
      if (source === 'digital' && doc.scan) return false;
      const accepted = isDocAccepted(doc);
      if (gate === 'accepted' && !accepted) return false;
      if (gate === 'abstained' && accepted) return false;
      if (q && !documentMatches(doc, q)) return false;
      return true;
    });

    const total = filtered.length;
    const start = (page - 1) * limit;
    const items = filtered.slice(start, start + limit).map((d) => ({
      ...d,
      accepted: isDocAccepted(d),
    }));

    res.json({
      total,
      page,
      limit,
      totalPages: Math.max(1, Math.ceil(total / limit)),
      items,
    });
  });

  app.get('/api/benchmarks/ocr', (_req, res) => {
    if (!cachedOcrMetrics) {
      res.status(404).json({ error: 'OCR benchmark metrics not found' });
      return;
    }
    res.json(cachedOcrMetrics);
  });

  app.post('/api/verify', (req, res) => {
    if (!req.is('application/json')) {
      res.status(415).json({ error: 'Content-Type must be application/json' });
      return;
    }
    const validation = validateVerifierRequest(req.body);
    if (!validation.ok) {
      res.status(400).json({ error: validation.error });
      return;
    }
    const { kind, payload } = validation.value;

    switch (kind) {
      case 'cccd': {
        const { number = '', secondNumber = '', birthDate = '', sex = '', birthPlace = '', nameA = '', nameB = '' } = payload;
        const { card, checks, gate } = runCccdForm({
          number: String(number),
          secondNumber: String(secondNumber),
          birthDate: String(birthDate),
          sex: String(sex),
          birthPlace: String(birthPlace),
          nameA: String(nameA),
          nameB: String(nameB),
        });
        res.json({ parsed: card, checks, gate });
        return;
      }
      case 'mst_amount': {
        const { mst = '', amountDigits = '', amountWords = '' } = payload;
        const out = runMstAmountForm({
          mst: String(mst),
          amountDigits: String(amountDigits),
          amountWords: String(amountWords),
        });
        res.json({
          parsed: {
            mst: out.mst,
            parsedDigits: out.parsedDigits,
            parsedWords: out.parsedWords,
            canonicalWords: out.canonicalWords,
          },
          checks: out.checks,
          gate: out.gate,
        });
        return;
      }
      case 'date_address': {
        const { dateA = '', dateB = '', addrA = '', addrB = '', toneText = '' } = payload;
        const out = runDateAddressForm({
          dateA: String(dateA),
          dateB: String(dateB),
          addrA: String(addrA),
          addrB: String(addrB),
          toneText: String(toneText),
        });
        const toneGiven = String(toneText).trim().length > 0;
        res.json({
          parsed: {
            dateA: out.dateA,
            dateB: out.dateB,
            addrA: out.addressesGiven ? out.addrA : null,
            addrB: out.addressesGiven ? out.addrB : null,
            toneOld: toneGiven ? out.toneOld : null,
            toneNew: toneGiven ? out.toneNew : null,
          },
          checks: out.checks,
          gate: out.gate,
        });
        return;
      }
      case 'pdf_text': {
        const result = cleanCopiedText(String(payload.text ?? ''));
        res.json(result);
        return;
      }
      default:
        res.status(400).json({ error: `Unknown verifier kind: ${String(kind)}` });
    }
  });

  app.use('/api', (req, res) => {
    res.status(404).json({ error: `No API route for ${req.method} ${req.baseUrl}${req.path}` });
  });

  app.use((err: unknown, _req: express.Request, res: express.Response, next: express.NextFunction) => {
    if (res.headersSent) {
      next(err);
      return;
    }
    const status = typeof err === 'object' && err !== null && 'status' in err
      ? Number((err as { status: unknown }).status)
      : 500;
    if (status === 400) {
      res.status(400).json({ error: 'Malformed JSON request body' });
      return;
    }
    if (status === 413) {
      res.status(413).json({ error: 'Request body exceeds the 1 MB limit' });
      return;
    }
    if (status === 415) {
      res.status(415).json({ error: 'Request body must be UTF-8 JSON without content encoding' });
      return;
    }
    if (Number.isInteger(status) && status >= 400 && status < 500) {
      res.status(status).json({ error: err instanceof Error ? err.message : 'Bad request' });
      return;
    }
    console.error('Unhandled API error:', err);
    res.status(500).json({ error: 'Internal server error' });
  });

  if (options.mountFrontend !== false && process.env.NODE_ENV !== 'production') {
    const { createServer: createViteServer } = await import('vite');
    const vite = await createViteServer({
      server: { middlewareMode: true, hmr: false },
      appType: 'spa',
    });
    app.use(vite.middlewares);
  } else if (options.mountFrontend !== false) {
    serveBuild(app, path.resolve(__dirname, 'dist'));
  }

  return app;
}

/** Serve a `vite build` output: its files, a 404 for missing build files, index.html otherwise. */
export function serveBuild(app: express.Express, distPath: string) {
  const indexPath = path.join(distPath, 'index.html');
  if (!fs.existsSync(indexPath)) {
    throw new Error(`Production build not found at ${indexPath}. Run "npm run build" before "npm start".`);
  }
  app.use(express.static(distPath));
  // A missing build file is a 404, not the HTML page: after a rebuild, a tab still open asks
  // for the old chunk names and must get an error it can report, not index.html as JavaScript.
  app.use('/assets', (_req, res) => {
    res.status(404).type('text/plain').send('Not found');
  });
  app.get('*', (_req, res) => {
    res.sendFile(indexPath);
  });
}

export function parseListenPort(raw: string | undefined): number {
  if (raw === undefined || raw.trim() === '') return 3000;
  const trimmed = raw.trim();
  const port = Number(trimmed);
  if (!/^[0-9]+$/.test(trimmed) || !Number.isInteger(port) || port > 65535) {
    throw new Error(`PORT must be an integer from 0 to 65535, got "${raw}"`);
  }
  return port;
}

export function isLoopbackHost(host: string): boolean {
  const h = host.trim().toLowerCase();
  return h === 'localhost' || h === '::1' || h === '[::1]' || /^127(\.\d{1,3}){3}$/.test(h);
}

/** URL to print for a listening address; IPv6 literals need brackets. */
export function listenUrl(host: string, port: number): string {
  const shown = host.includes(':') && !host.startsWith('[') ? `[${host}]` : host;
  return `http://${shown}:${port}`;
}

async function startServer() {
  const host = process.env.HOST ?? '127.0.0.1';
  const port = parseListenPort(process.env.PORT);
  const app = await createApp();
  const server = app.listen(port, host, () => {
    // PORT=0 picks a free port; print the one actually bound.
    const address = server.address();
    const boundPort = typeof address === 'object' && address !== null ? address.port : port;
    console.log(`Verified Document Intake workbench listening on ${listenUrl(host, boundPort)}`);
    if (!isLoopbackHost(host)) {
      console.warn(
        `HOST=${host} makes the workbench reachable from other machines. The API has no authentication; ` +
          'use this only on a network you trust.',
      );
    }
  });
  server.on('error', (err: NodeJS.ErrnoException) => {
    if (err.code === 'EADDRINUSE') {
      console.error(`Port ${port} on ${host} is already in use. Stop the other process or set PORT to another port.`);
    } else if (err.code === 'EACCES') {
      console.error(`No permission to listen on ${host}:${port}. Use a port above 1023 or another HOST.`);
    } else {
      console.error('Server error:', err);
    }
    process.exit(1);
  });
}

if (process.argv[1] && path.resolve(process.argv[1]) === __filename) {
  // `npm start` passes --production instead of NODE_ENV=..., which Windows shells reject.
  if (process.argv.slice(2).includes('--production')) process.env.NODE_ENV = 'production';
  startServer().catch((err) => {
    console.error('Failed to start server:', err instanceof Error ? err.message : err);
    process.exit(1);
  });
}
