import { useEffect, useState } from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  ComposedChart,
  Line,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { REAL_SCAN_BATCH_AUDITS, certifiedCount, type RealScanBatchAudit } from '../data/auditData';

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

interface OcrBenchmarkPayload {
  benchmark: string;
  subset: string;
  goldPages: number;
  scoringPolicy: string;
  candidates: OcrCandidateSummary[];
  documents: string[];
}

export function AuditBenchmarks() {
  const [selectedBatch, setSelectedBatch] = useState<RealScanBatchAudit>(
    REAL_SCAN_BATCH_AUDITS[REAL_SCAN_BATCH_AUDITS.length - 1],
  );
  const [ocrData, setOcrData] = useState<OcrBenchmarkPayload | null>(null);
  const [ocrLoading, setOcrLoading] = useState(true);
  const [ocrError, setOcrError] = useState<string | null>(null);
  const [selectedCandidate, setSelectedCandidate] = useState<string>('indra_otsu_deskew');

  useEffect(() => {
    fetch('/api/benchmarks/ocr')
      .then(async (res) => {
        if (res.status === 404) {
          throw new Error('audits/pii_fulltext/public_ocr_metrics.json is missing or has no complete candidate');
        }
        if (!res.ok) throw new Error(`server answered HTTP ${res.status}`);
        return (await res.json()) as OcrBenchmarkPayload;
      })
      .then((json) => {
        setOcrData(json);
        if (json.candidates[0]) {
          setSelectedCandidate(json.candidates[0].name);
        }
      })
      .catch((err) => setOcrError(err instanceof Error ? err.message : String(err)))
      .finally(() => setOcrLoading(false));
  }, []);

  const activeCandidate = ocrData?.candidates.find((c) => c.name === selectedCandidate) ?? null;

  const ocrChartData = (ocrData?.candidates ?? []).map((c) => ({
    name: c.name,
    cerPct: Number((c.cer * 100).toFixed(2)),
    werPct: Number((c.wer * 100).toFixed(2)),
  }));

  return (
    <div className="space-y-8">
      {/* Real-Scans Selective Gate Progression */}
      <section className="space-y-4">
        <div className="flex flex-wrap items-baseline justify-between gap-2">
          <div>
            <h2 className="text-base font-semibold text-slate-900">
              Pre-Registered Real-Scans Gate Audits (Batches 3–14)
            </h2>
            <p className="text-xs text-slate-500 mt-0.5">
              Out-of-sample evaluation on Vietnamese government documents (vanban.chinhphu.vn). Bar: coverage ≥ 70%, risk upper bound ≤ 3% (certificate α = 1%, δ = 0.1).
            </p>
          </div>
          <div className="text-xs font-mono text-slate-500 tabular-nums">
            Certified on {certifiedCount(REAL_SCAN_BATCH_AUDITS).certified} of{' '}
            {certifiedCount(REAL_SCAN_BATCH_AUDITS).tested} tested batches (4 of them only after adjudicating
            listing disagreements against the page)
          </div>
        </div>

        <div className="grid grid-cols-1 xl:grid-cols-12 gap-6">
          <div className="xl:col-span-8 bg-white border border-slate-200 rounded-lg p-5">
            <div className="text-xs font-medium text-slate-600 mb-3">
              Automation Coverage (%) vs. 95% Risk Upper Bound (%)
            </div>
            <div className="h-[280px] w-full">
              <ResponsiveContainer width="100%" height="100%">
                <ComposedChart data={REAL_SCAN_BATCH_AUDITS} margin={{ top: 8, right: 16, left: -12, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                  {/* interval 0: recharts otherwise hides labels that might touch (v13-b13 was unlabelled). */}
                  <XAxis
                    dataKey="id"
                    interval={0}
                    angle={-35}
                    textAnchor="end"
                    height={44}
                    tick={{ fontSize: 10, fill: '#475569' }}
                  />
                  <YAxis
                    yAxisId="left"
                    domain={[50, 90]}
                    tick={{ fontSize: 11, fill: '#475569' }}
                    unit="%"
                  />
                  <YAxis
                    yAxisId="right"
                    orientation="right"
                    domain={[0, 3.5]}
                    ticks={[0, 1, 2, 3]}
                    tick={{ fontSize: 11, fill: '#dc2626' }}
                    unit="%"
                  />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: '#ffffff',
                      borderColor: '#e2e8f0',
                      fontSize: '12px',
                      borderRadius: '6px',
                    }}
                  />
                  <ReferenceLine yAxisId="left" y={70} stroke="#0f172a" strokeDasharray="4 4" />
                  <ReferenceLine yAxisId="right" y={3.0} stroke="#dc2626" strokeDasharray="2 2" />
                  <Bar
                    yAxisId="left"
                    dataKey="coveragePct"
                    name="Coverage (%)"
                    fill="#1e293b"
                    radius={[3, 3, 0, 0]}
                    maxBarSize={32}
                  />
                  <Line
                    yAxisId="right"
                    type="monotone"
                    dataKey="upperBoundPct"
                    name="Risk Upper Bound (%)"
                    stroke="#dc2626"
                    strokeWidth={2}
                    dot={{ r: 3, fill: '#dc2626' }}
                  />
                </ComposedChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div className="xl:col-span-4 bg-white border border-slate-200 rounded-lg p-5 space-y-4">
            <div>
              <div className="text-xs font-mono text-slate-500">
                Batch {selectedBatch.batch} · {selectedBatch.version}
              </div>
              <h3 className="text-base font-semibold text-slate-900 mt-0.5">
                {selectedBatch.verdict}
              </h3>
            </div>

            <dl className="grid grid-cols-2 gap-3 text-xs border-y border-slate-100 py-3">
              <div>
                <dt className="text-slate-500">Accepted / Total</dt>
                <dd className="font-mono font-semibold text-slate-900 mt-0.5 tabular-nums">
                  {selectedBatch.accepted} / {selectedBatch.docs} ({selectedBatch.coveragePct}%)
                </dd>
              </div>
              <div>
                <dt className="text-slate-500">Wrong Accepts</dt>
                <dd
                  className={`font-mono font-semibold mt-0.5 tabular-nums ${
                    selectedBatch.wrong === 0 ? 'text-emerald-700' : 'text-red-700'
                  }`}
                >
                  {selectedBatch.wrong} (UB {selectedBatch.upperBoundPct}%)
                </dd>
              </div>
              <div>
                <dt className="text-slate-500">Certificate p-value</dt>
                <dd className="font-mono text-slate-900 mt-0.5 tabular-nums">
                  {selectedBatch.pValue !== null ? `p = ${selectedBatch.pValue.toFixed(3)}` : 'N/A'}
                </dd>
              </div>
              <div>
                <dt className="text-slate-500">α = 1%, δ = 0.1</dt>
                <dd className="font-mono font-semibold text-slate-900 mt-0.5 capitalize">
                  {selectedBatch.certified}
                </dd>
              </div>
            </dl>

            <div className="space-y-1">
              <div className="text-xs font-medium text-slate-500">Gate Rule Changes</div>
              <p className="text-xs text-slate-800 leading-relaxed">{selectedBatch.ruleSummary}</p>
            </div>

            <div className="space-y-1">
              <div className="text-xs font-medium text-slate-500">Key Post-Hoc / Audit Finding</div>
              <p className="text-xs text-slate-700 leading-relaxed">{selectedBatch.keyFinding}</p>
            </div>
          </div>
        </div>

        <div className="bg-white border border-slate-200 rounded-lg overflow-hidden">
          <div className="overflow-x-auto" tabIndex={0} role="region" aria-label="Real-scan batch results">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="border-b border-slate-200 bg-slate-50 text-xs font-medium text-slate-500">
                  <th className="py-2.5 px-4">Version</th>
                  <th className="py-2.5 px-3">Batch</th>
                  <th className="py-2.5 px-3 text-right">Accepted</th>
                  <th className="py-2.5 px-3 text-right">Coverage</th>
                  <th className="py-2.5 px-3 text-right">Errors</th>
                  <th className="py-2.5 px-3 text-right">95% Risk UB</th>
                  <th className="py-2.5 px-3 text-right">Cert. p</th>
                  <th className="py-2.5 px-4">Verdict</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 text-xs">
                {REAL_SCAN_BATCH_AUDITS.map((row) => {
                  const isSel = selectedBatch.id === row.id;
                  return (
                    <tr
                      key={row.id}
                      onClick={() => setSelectedBatch(row)}
                      className={`cursor-pointer transition-colors ${
                        isSel ? 'bg-slate-100/90' : 'hover:bg-slate-50'
                      }`}
                    >
                      <td className="py-2.5 px-4 font-mono font-semibold text-slate-900">
                        {row.version}
                      </td>
                      <td className="py-2.5 px-3 font-mono text-slate-600 tabular-nums">
                        Batch {row.batch}
                      </td>
                      <td className="py-2.5 px-3 font-mono text-right text-slate-700 tabular-nums">
                        {row.accepted} / {row.docs}
                      </td>
                      <td
                        className={`py-2.5 px-3 font-mono text-right tabular-nums ${
                          row.coveragePct >= 70 ? 'text-slate-900' : 'text-amber-700 font-semibold'
                        }`}
                      >
                        {row.coveragePct.toFixed(1)}%
                      </td>
                      <td
                        className={`py-2.5 px-3 font-mono text-right tabular-nums ${
                          row.wrong === 0 ? 'text-emerald-700' : 'text-red-700 font-semibold'
                        }`}
                      >
                        {row.wrong}
                      </td>
                      <td className="py-2.5 px-3 font-mono text-right text-slate-700 tabular-nums">
                        {row.upperBoundPct.toFixed(1)}%
                      </td>
                      <td className="py-2.5 px-3 font-mono text-right text-slate-600 tabular-nums">
                        {row.pValue !== null ? row.pValue.toFixed(3) : '—'}
                      </td>
                      <td className="py-2.5 px-4 text-slate-700">{row.verdict}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>
      </section>

      {/* Public OCR Page-Transcription Benchmark */}
      <section className="space-y-4 pt-2 border-t border-slate-200">
        <div>
          <h2 className="text-base font-semibold text-slate-900">
            Page-Transcription OCR Benchmark (9 Human-Transcribed Real Scans)
          </h2>
          <p className="text-xs text-slate-500 mt-0.5">
            {ocrData && ocrData.candidates[0]
              ? `${ocrData.benchmark} (${ocrData.subset} subset, ${ocrData.goldPages} gold pages). Lowest measured CER: ${ocrData.candidates[0].name} (${(ocrData.candidates[0].cer * 100).toFixed(2)}%).`
              : ocrLoading
                ? 'Loading benchmark metrics from public_ocr_metrics.json...'
                : 'Benchmark metrics unavailable.'}
          </p>
        </div>

        {ocrLoading ? (
          <div className="h-56 bg-white border border-slate-200 rounded-lg animate-pulse" />
        ) : ocrData ? (
          <div className="space-y-5">
            <div className="grid grid-cols-1 xl:grid-cols-12 gap-6">
              <div className="xl:col-span-7 bg-white border border-slate-200 rounded-lg p-5">
                <div className="text-xs font-medium text-slate-600 mb-3">
                  Character Error Rate (CER %, lower is better)
                </div>
                <div className="w-full" style={{ height: Math.max(300, ocrChartData.length * 26) }}>
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart
                      data={ocrChartData}
                      layout="vertical"
                      margin={{ top: 4, right: 20, left: 4, bottom: 4 }}
                    >
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" horizontal={false} />
                      <XAxis type="number" unit="%" tick={{ fontSize: 11, fill: '#475569' }} />
                      <YAxis
                        type="category"
                        dataKey="name"
                        interval={0}
                        width={215}
                        tick={{ fontSize: 11, fill: '#334155' }}
                      />
                      <Tooltip
                        contentStyle={{
                          backgroundColor: '#ffffff',
                          borderColor: '#e2e8f0',
                          fontSize: '12px',
                          borderRadius: '6px',
                        }}
                      />
                      <Bar dataKey="cerPct" name="CER (%)" fill="#1d4ed8" radius={[0, 3, 3, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>

              <div className="xl:col-span-5 bg-white border border-slate-200 rounded-lg p-5 space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h3 className="text-xs font-semibold text-slate-700 whitespace-nowrap">
                    Per-Document CER Breakdown
                  </h3>
                  <select
                    value={selectedCandidate}
                    onChange={(e) => setSelectedCandidate(e.target.value)}
                    aria-label="Select OCR engine candidate"
                    className="px-2.5 py-1 text-xs font-mono bg-slate-50 border border-slate-200 rounded-md"
                  >
                    {ocrData.candidates.map((c) => (
                      <option key={c.name} value={c.name}>
                        {c.name}
                      </option>
                    ))}
                  </select>
                </div>

                {activeCandidate && (
                  <div className="space-y-2.5">
                    {Object.entries(activeCandidate.perDocument).map(([docName, cer]) => {
                      const pct = cer * 100;
                      return (
                        <div key={docName} className="space-y-1">
                          <div className="flex items-center justify-between text-xs">
                            <span className="font-mono text-slate-700 truncate pr-2">{docName}</span>
                            <span className="font-mono text-slate-900 font-medium tabular-nums">
                              {pct.toFixed(2)}%
                            </span>
                          </div>
                          <div className="h-1.5 w-full bg-slate-100 rounded-full overflow-hidden">
                            <div
                              className="h-full bg-slate-800 rounded-full"
                              style={{ width: `${Math.min(100, pct * 1.8)}%` }}
                            />
                          </div>
                        </div>
                      );
                    })}
                  </div>
                )}
              </div>
            </div>

            <div className="bg-white border border-slate-200 rounded-lg overflow-hidden">
              <div className="overflow-x-auto" tabIndex={0} role="region" aria-label="OCR engine results">
                <table className="w-full text-left border-collapse">
                  <thead>
                    <tr className="border-b border-slate-200 bg-slate-50 text-xs font-medium text-slate-500">
                      <th className="py-2.5 px-4">Candidate Engine</th>
                      <th className="py-2.5 px-3 text-right">Strict CER</th>
                      <th className="py-2.5 px-3 text-right">95% Bootstrap CI</th>
                      <th className="py-2.5 px-3 text-right">WER</th>
                      <th className="py-2.5 px-3 text-right">NIST TRAIT F1</th>
                      <th className="py-2.5 px-3 text-right">Median Latency</th>
                      <th className="py-2.5 px-4 text-right">P95 Latency</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 text-xs font-mono tabular-nums">
                    {ocrData.candidates.map((c) => (
                      <tr
                        key={c.name}
                        onClick={() => setSelectedCandidate(c.name)}
                        className={`cursor-pointer transition-colors ${
                          selectedCandidate === c.name ? 'bg-slate-100/90' : 'hover:bg-slate-50'
                        }`}
                      >
                        <td className="py-2.5 px-4 font-medium text-slate-900">{c.name}</td>
                        <td className="py-2.5 px-3 text-right font-semibold text-slate-900">
                          {(c.cer * 100).toFixed(2)}%
                        </td>
                        <td className="py-2.5 px-3 text-right text-slate-600">
                          {(c.cerCi95[0] * 100).toFixed(1)}%–{(c.cerCi95[1] * 100).toFixed(1)}%
                        </td>
                        <td className="py-2.5 px-3 text-right text-slate-700">
                          {(c.wer * 100).toFixed(2)}%
                        </td>
                        <td className="py-2.5 px-3 text-right text-slate-700">
                          {(c.nistF1Exact * 100).toFixed(2)}%
                        </td>
                        <td className="py-2.5 px-3 text-right text-slate-600">
                          {c.latencyMedianMs.toFixed(0)} ms
                        </td>
                        <td className="py-2.5 px-4 text-right text-slate-600">
                          {c.latencyP95Ms.toFixed(0)} ms
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        ) : (
          <div className="bg-white border border-slate-200 rounded-lg p-6 text-sm text-slate-600">
            Could not load OCR benchmark metrics: {ocrError ?? 'no data'}.
          </div>
        )}
      </section>
    </div>
  );
}
