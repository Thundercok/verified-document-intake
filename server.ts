import express from 'express';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { parseVbcpJsonl, type VbcpDocument } from './src/lib/dataset/vbcpJsonl';
import { parseDatasetQuery, validateVerifierRequest } from './src/lib/api/validation';
import {
  checkAddressTypical,
  checkAmount,
  checkCccdConsistency,
  checkMst,
  checkNameTypical,
  cleanCopiedText,
  compareAddresses,
  compareDates,
  compareIdentifiers,
  compareNames,
  evaluateSelectiveGate,
  numberToWords,
  parseAddress,
  parseAmountDigits,
  parseDate,
  parseNumberWords,
  placeTone,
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

interface OcrCandidateSummary {
  name: string;
  cer: number;
  charAccuracy: number;
  cerNoDiacritics: number;
  wer: number;
  wordAccuracy: number;
  nistF1Exact: number;
  nistF1Tol03: number;
  latencyMedianMs: number;
  latencyP95Ms: number;
  cerCi95: [number, number];
  perDocument: Record<string, number>;
}

let cachedDocs: VbcpDocument[] = [];
let cachedOcrMetrics: {
  benchmark: string;
  subset: string;
  goldPages: number;
  scoringPolicy: string;
  candidates: OcrCandidateSummary[];
  documents: string[];
} | null = null;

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
      const parsed = JSON.parse(fs.readFileSync(ocrPath, 'utf-8'));
      const candidates: OcrCandidateSummary[] = Object.values(parsed.candidates || {}).map(
        (c: any) => {
          const perDoc: Record<string, number> = {};
          for (const [docKey, docVal] of Object.entries<any>(c.per_document || {})) {
            perDoc[docKey] = Number(docVal.cer_whitespace_normalized ?? 0);
          }
          return {
            name: String(c.name),
            cer: Number(c.cer_whitespace_normalized ?? 0),
            charAccuracy: Number(c.character_accuracy_1_minus_cer ?? 0),
            cerNoDiacritics: Number(c.cer_without_diacritics ?? 0),
            wer: Number(c.wer ?? 0),
            wordAccuracy: Number(c.ordered_word_accuracy_1_minus_wer ?? 0),
            nistF1Exact: Number(c.nist_trait_unordered_word?.['0.0']?.f1 ?? 0),
            nistF1Tol03: Number(c.nist_trait_unordered_word?.['0.3']?.f1 ?? 0),
            latencyMedianMs: Number(c.latency_ms_median ?? 0),
            latencyP95Ms: Number(c.latency_ms_p95 ?? 0),
            cerCi95: [
              Number(c.bootstrap_95_ci?.cer95?.[0] ?? 0),
              Number(c.bootstrap_95_ci?.cer95?.[1] ?? 0),
            ],
            perDocument: perDoc,
          };
        },
      );
      candidates.sort((a, b) => a.cer - b.cer);
      const documents = candidates[0] ? Object.keys(candidates[0].perDocument) : [];
      cachedOcrMetrics = {
        benchmark: String(parsed.benchmark ?? 'nrl-ai/vn-ocr-documents-eval'),
        subset: String(parsed.subset ?? 'real'),
        goldPages: Number(parsed.gold_pages ?? 9),
        scoringPolicy: String(parsed.scoring_policy ?? ''),
        candidates,
        documents,
      };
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

    const filtered = cachedDocs.filter((doc) => {
      if (batch !== null && doc.batch !== batch) return false;
      if (docType && docType !== 'all' && doc.doc_type !== docType) return false;
      if (source === 'scan' && !doc.scan) return false;
      if (source === 'digital' && doc.scan) return false;
      const accepted = isDocAccepted(doc);
      if (gate === 'accepted' && !accepted) return false;
      if (gate === 'abstained' && accepted) return false;
      if (q) {
        const hay = `${doc.doc_id} ${doc.doc_type} ${doc.label.number ?? ''} ${doc.label.date ?? ''} ${doc.listing_number_normalized ?? ''}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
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
        const { card, checks } = checkCccdConsistency(String(number), {
          birthDate: String(birthDate),
          sex: String(sex),
          birthRegistrationPlace: String(birthPlace),
        });
        if (String(secondNumber).trim()) {
          checks.push(compareIdentifiers(String(number), String(secondNumber), 'V_ID_REPEAT'));
        }
        if (String(nameA).trim() && String(nameB).trim()) {
          checks.push(compareNames(String(nameA), String(nameB), 'V_NAME_COMPARE'));
        }
        if (String(nameA).trim()) {
          checks.push(checkNameTypical(String(nameA), 'V_NAME_LEX'));
        }
        res.json({
          parsed: card,
          checks,
          gate: evaluateSelectiveGate(checks),
        });
        return;
      }
      case 'mst_amount': {
        const { mst = '', amountDigits = '', amountWords = '' } = payload;
        const mstRes = checkMst(String(mst));
        const checks = [mstRes.check];
        let parsedDigits: number | null = null;
        let parsedWords: number | null = null;
        let canonicalWords: string | null = null;

        if (String(amountDigits).trim() || String(amountWords).trim()) {
          checks.push(checkAmount(String(amountDigits), String(amountWords)));
          try {
            parsedDigits = parseAmountDigits(String(amountDigits));
            canonicalWords = numberToWords(parsedDigits);
          } catch {
            parsedDigits = null;
          }
          try {
            parsedWords = parseNumberWords(String(amountWords));
          } catch {
            parsedWords = null;
          }
        }
        res.json({
          parsed: {
            mst: mstRes.parsed,
            parsedDigits,
            parsedWords,
            canonicalWords,
          },
          checks,
          gate: evaluateSelectiveGate(checks),
        });
        return;
      }
      case 'date_address': {
        const { dateA = '', dateB = '', addrA = '', addrB = '', toneText = '' } = payload;
        const checks = [];
        let parsedDateA = null;
        let parsedDateB = null;

        if (String(dateA).trim() || String(dateB).trim()) {
          try {
            parsedDateA = parseDate(String(dateA));
          } catch {
            parsedDateA = null;
          }
          try {
            parsedDateB = parseDate(String(dateB));
          } catch {
            parsedDateB = null;
          }
          checks.push(compareDates(String(dateA), String(dateB)));
        }

        let parsedAddrA = null;
        let parsedAddrB = null;
        if (String(addrA).trim() || String(addrB).trim()) {
          parsedAddrA = parseAddress(String(addrA));
          parsedAddrB = parseAddress(String(addrB));
          checks.push(compareAddresses(parsedAddrA, parsedAddrB));
          checks.push(checkAddressTypical(parsedAddrA.street, 'V_ADDR_LEX_A'));
          checks.push(checkAddressTypical(parsedAddrB.street, 'V_ADDR_LEX_B'));
        }

        res.json({
          parsed: {
            dateA: parsedDateA,
            dateB: parsedDateB,
            addrA: parsedAddrA,
            addrB: parsedAddrB,
            toneOld: String(toneText).trim() ? placeTone(String(toneText), 'old') : null,
            toneNew: String(toneText).trim() ? placeTone(String(toneText), 'new') : null,
          },
          checks,
          gate: evaluateSelectiveGate(checks),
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
    const distPath = path.resolve(__dirname, 'dist');
    const indexPath = path.join(distPath, 'index.html');
    if (!fs.existsSync(indexPath)) {
      throw new Error(`Production build not found at ${indexPath}. Run "npm run build" before "npm start".`);
    }
    app.use(express.static(distPath));
    app.get('*', (_req, res) => {
      res.sendFile(indexPath);
    });
  }

  return app;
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

async function startServer() {
  const host = process.env.HOST ?? '127.0.0.1';
  const port = parseListenPort(process.env.PORT);
  const app = await createApp();
  const server = app.listen(port, host, () => {
    console.log(`Verified Document Intake workbench listening on http://${host}:${port}`);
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
  startServer().catch((err) => {
    console.error('Failed to start server:', err instanceof Error ? err.message : err);
    process.exit(1);
  });
}
