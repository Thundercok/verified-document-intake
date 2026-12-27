import { useEffect, useRef, useState } from 'react';
import { Search, ChevronLeft, ChevronRight, X, FileText, ExternalLink } from 'lucide-react';

interface VbcpDocItem {
  doc_id: string;
  batch: number;
  doc_type: string;
  pages: number;
  pdf_bytes: number;
  pdf_sha256: string;
  scan: boolean;
  seal_on_last_page: boolean;
  header_red_share: number;
  last_page_red_share: number;
  label: { date: string | null; number: string | null; source: string };
  listing: { date: string | null; number: string | null };
  listing_number_normalized: string | null;
  text_layer: { date: string | null; number: string | null } | null;
  gates: Record<
    string,
    {
      date?: string | null;
      number?: string | null;
      stage?: number;
      agree?: boolean;
      ok_page?: boolean;
      ok_listing?: boolean;
    }
  >;
  url: string;
  accepted: boolean;
}

interface DatasetResponse {
  total: number;
  page: number;
  limit: number;
  totalPages: number;
  items: VbcpDocItem[];
}

interface DatasetOverview {
  totalDocuments: number;
  scanDocuments: number;
  digitalPdfDocuments: number;
  textLayerNumberOrDateCount: number;
  latestGateAcceptedCount: number;
  batches: number[];
  docTypes: string[];
}

export function DatasetExplorer({
  overview,
  overviewError = null,
}: {
  overview: DatasetOverview | null;
  overviewError?: string | null;
}) {
  const [query, setQuery] = useState('');
  const [batch, setBatch] = useState('all');
  const [docType, setDocType] = useState('all');
  const [source, setSource] = useState<'all' | 'scan' | 'digital'>('all');
  const [gate, setGate] = useState<'all' | 'accepted' | 'abstained'>('all');
  const [page, setPage] = useState(1);

  const [data, setData] = useState<DatasetResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [selectedDoc, setSelectedDoc] = useState<VbcpDocItem | null>(null);
  const inspectorRef = useRef<HTMLDivElement>(null);

  // Below the xl breakpoint the inspector sits under the 25-row table, so a tap on a row
  // used to change nothing on screen. Bring it into view and give it focus.
  useEffect(() => {
    if (!selectedDoc || !inspectorRef.current) return;
    inspectorRef.current.scrollIntoView({ block: 'nearest', behavior: 'smooth' });
    inspectorRef.current.focus({ preventScroll: true });
  }, [selectedDoc]);

  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setError(null);

    const params = new URLSearchParams({
      page: String(page),
      limit: '25',
      source,
      gate,
    });
    if (query.trim()) params.set('q', query.trim());
    if (batch !== 'all') params.set('batch', batch);
    if (docType !== 'all') params.set('docType', docType);

    fetch(`/api/dataset?${params.toString()}`, { signal: controller.signal })
      .then(async (res) => {
        if (!res.ok) {
          // The API answers errors as {"error": "..."}; show that instead of a bare status.
          const body = await res.json().catch(() => null);
          const detail = body && typeof body.error === 'string' ? body.error : null;
          throw new Error(detail ? `${detail} (HTTP ${res.status})` : `Server answered HTTP ${res.status}`);
        }
        return res.json();
      })
      .then((json: DatasetResponse) => {
        setData(json);
        setLoading(false);
      })
      .catch((err) => {
        if (err.name === 'AbortError') return;
        setError(err instanceof Error ? err.message : 'Failed to load dataset');
        setLoading(false);
      });

    return () => controller.abort();
  }, [query, batch, docType, source, gate, page]);

  const resetFilters = () => {
    setQuery('');
    setBatch('all');
    setDocType('all');
    setSource('all');
    setGate('all');
    setPage(1);
  };

  return (
    <div className="space-y-6">
      {!overview && overviewError && (
        <div role="alert" className="bg-amber-50 border border-amber-200 rounded-lg p-3 text-sm text-amber-900">
          Corpus summary did not load ({overviewError}), so the batch and document-type filters are empty.
          Search, source and gate filters still work.
        </div>
      )}
      {overview && (
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
          <div className="bg-white border border-slate-200 rounded-lg p-4">
            <div className="text-xs text-slate-500">VBCP-NumDate Corpus</div>
            <div className="text-2xl font-semibold font-mono tabular-nums text-slate-900 mt-1">
              {overview.totalDocuments.toLocaleString('en-US')}
            </div>
            <div className="text-xs text-slate-500 mt-1">
              {overview.batches.length} batches · {overview.docTypes.length} doc types
            </div>
          </div>
          <div className="bg-white border border-slate-200 rounded-lg p-4">
            <div className="text-xs text-slate-500">Scanned Raster PDFs</div>
            <div className="text-2xl font-semibold font-mono tabular-nums text-slate-900 mt-1">
              {overview.scanDocuments.toLocaleString('en-US')}
            </div>
            <div className="text-xs text-slate-500 mt-1 tabular-nums">
              {((overview.scanDocuments / Math.max(1, overview.totalDocuments)) * 100).toFixed(1)}% of corpus
            </div>
          </div>
          <div className="bg-white border border-slate-200 rounded-lg p-4">
            <div className="text-xs text-slate-500">Usable PDF Text Layer</div>
            <div className="text-2xl font-semibold font-mono tabular-nums text-slate-900 mt-1">
              {overview.textLayerNumberOrDateCount.toLocaleString('en-US')}
            </div>
            <div className="text-xs text-slate-500 mt-1 tabular-nums">
              {((overview.textLayerNumberOrDateCount / Math.max(1, overview.totalDocuments)) * 100).toFixed(1)}% contain number or date
            </div>
          </div>
          <div className="bg-white border border-slate-200 rounded-lg p-4">
            <div className="text-xs text-slate-500">Selective Gate Accepted</div>
            <div className="text-2xl font-semibold font-mono tabular-nums text-emerald-700 mt-1">
              {overview.latestGateAcceptedCount.toLocaleString('en-US')}
            </div>
            <div className="text-xs text-slate-500 mt-1 tabular-nums">
              {((overview.latestGateAcceptedCount / Math.max(1, overview.totalDocuments)) * 100).toFixed(1)}% auto-accepted
            </div>
          </div>
        </div>
      )}

      <div className="bg-white border border-slate-200 rounded-lg overflow-hidden">
        <div className="p-4 border-b border-slate-200 flex flex-wrap items-center gap-3">
          <div className="relative flex-1 min-w-[220px]">
            <Search className="h-4 w-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              value={query}
              aria-label="Search documents"
              onChange={(e) => {
                setQuery(e.target.value);
                setPage(1);
              }}
              placeholder="Search doc ID, type (e.g. thông tư), number (e.g. 420/2026/NĐ-CP), or date (e.g. 24/11/2026)..."
              className="w-full pl-9 pr-3 py-1.5 text-sm bg-slate-50 border border-slate-200 rounded-md focus:outline-none focus:bg-white focus:border-slate-400"
            />
          </div>

          <select
            value={batch}
            onChange={(e) => {
              setBatch(e.target.value);
              setPage(1);
            }}
            aria-label="Filter by batch"
            className="px-3 py-1.5 text-xs font-medium text-slate-700 bg-white border border-slate-200 rounded-md focus:outline-none focus:border-slate-400"
          >
            <option value="all">All Batches</option>
            {(overview?.batches ?? []).map((b) => (
              <option key={b} value={String(b)}>
                Batch {b}
              </option>
            ))}
          </select>

          <select
            value={docType}
            onChange={(e) => {
              setDocType(e.target.value);
              setPage(1);
            }}
            aria-label="Filter by document type"
            className="px-3 py-1.5 text-xs font-medium text-slate-700 bg-white border border-slate-200 rounded-md focus:outline-none focus:border-slate-400"
          >
            <option value="all">All Types</option>
            {(overview?.docTypes ?? []).map((dt) => (
              <option key={dt} value={dt}>
                {dt}
              </option>
            ))}
          </select>

          <div className="inline-flex items-center gap-0.5 p-0.5 bg-slate-100 rounded-md">
            {(
              [
                ['all', 'All PDFs'],
                ['scan', 'Scans'],
                ['digital', 'Digital'],
              ] as const
            ).map(([val, label]) => (
              <button
                key={val}
                type="button"
                onClick={() => {
                  setSource(val);
                  setPage(1);
                }}
                className={`px-2.5 py-1 text-xs font-medium rounded transition-colors whitespace-nowrap cursor-pointer ${
                  source === val ? 'bg-white text-slate-900 shadow-xs' : 'text-slate-600 hover:text-slate-900'
                }`}
              >
                {label}
              </button>
            ))}
          </div>

          <div className="inline-flex items-center gap-0.5 p-0.5 bg-slate-100 rounded-md">
            {(
              [
                ['all', 'All Gates'],
                ['accepted', 'Accepted'],
                ['abstained', 'Abstained'],
              ] as const
            ).map(([val, label]) => (
              <button
                key={val}
                type="button"
                onClick={() => {
                  setGate(val);
                  setPage(1);
                }}
                className={`px-2.5 py-1 text-xs font-medium rounded transition-colors whitespace-nowrap cursor-pointer ${
                  gate === val ? 'bg-white text-slate-900 shadow-xs' : 'text-slate-600 hover:text-slate-900'
                }`}
              >
                {label}
              </button>
            ))}
          </div>
        </div>

        <div className="grid grid-cols-1 xl:grid-cols-12">
          <div className={selectedDoc ? 'xl:col-span-8 border-r border-slate-200' : 'xl:col-span-12'}>
            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse">
                <thead>
                  <tr className="border-b border-slate-200 bg-slate-50 text-xs font-medium text-slate-500">
                    <th className="py-2.5 px-4">Doc ID</th>
                    <th className="py-2.5 px-3">Batch</th>
                    <th className="py-2.5 px-3">Type</th>
                    <th className="py-2.5 px-4">Document Number</th>
                    <th className="py-2.5 px-3">Date</th>
                    <th className="py-2.5 px-3">Input</th>
                    <th className="py-2.5 px-3 text-right">Pages</th>
                    <th className="py-2.5 px-4 text-right">Gate</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 text-sm">
                  {loading ? (
                    Array.from({ length: 8 }).map((_, i) => (
                      <tr key={i}>
                        <td colSpan={8} className="py-3 px-4">
                          <div className="h-4 bg-slate-100 rounded animate-pulse" />
                        </td>
                      </tr>
                    ))
                  ) : error ? (
                    <tr>
                      <td colSpan={8} className="py-8 px-4 text-center text-red-700 text-sm">
                        Failed to load VBCP-NumDate dataset: {error}
                      </td>
                    </tr>
                  ) : !data || data.items.length === 0 ? (
                    <tr>
                      <td colSpan={8} className="py-10 px-4 text-center space-y-2">
                        <div className="text-sm text-slate-600">
                          No documents match the current filters.
                        </div>
                        <button
                          type="button"
                          onClick={resetFilters}
                          className="px-3 py-1.5 text-xs font-medium text-slate-900 bg-slate-100 hover:bg-slate-200 rounded-md cursor-pointer"
                        >
                          Clear Filters
                        </button>
                      </td>
                    </tr>
                  ) : (
                    data.items.map((doc) => {
                      const active = selectedDoc?.doc_id === doc.doc_id;
                      return (
                        <tr
                          key={doc.doc_id}
                          onClick={() => setSelectedDoc(doc)}
                          className={`cursor-pointer transition-colors ${
                            active ? 'bg-slate-100/90' : 'hover:bg-slate-50'
                          }`}
                        >
                          <td className="py-2.5 px-4 font-mono text-xs text-slate-700 whitespace-nowrap">
                            {/* The row is clickable; this button is the same action for keyboard users. */}
                            <button
                              type="button"
                              onClick={(e) => {
                                e.stopPropagation();
                                setSelectedDoc(doc);
                              }}
                              aria-pressed={active}
                              aria-label={`Inspect ${doc.doc_id}`}
                              className="font-mono text-xs text-slate-700 hover:underline cursor-pointer rounded focus:outline-none focus-visible:ring-2 focus-visible:ring-slate-400"
                            >
                              {doc.doc_id}
                            </button>
                          </td>
                          <td className="py-2.5 px-3 font-mono text-xs text-slate-600 tabular-nums">
                            B{doc.batch}
                          </td>
                          <td className="py-2.5 px-3 text-xs font-medium text-slate-700 whitespace-nowrap">
                            {doc.doc_type}
                          </td>
                          <td className="py-2.5 px-4 font-mono text-xs text-slate-900 max-w-[220px] truncate">
                            {doc.label.number ?? '—'}
                          </td>
                          <td className="py-2.5 px-3 font-mono text-xs text-slate-600 whitespace-nowrap tabular-nums">
                            {doc.label.date ?? '—'}
                          </td>
                          <td className="py-2.5 px-3 text-xs text-slate-600 whitespace-nowrap">
                            {doc.scan ? 'Scan' : 'Digital PDF'}
                          </td>
                          <td className="py-2.5 px-3 font-mono text-xs text-slate-600 text-right tabular-nums">
                            {doc.pages}
                          </td>
                          <td className="py-2.5 px-4 text-right whitespace-nowrap">
                            <span
                              className={`font-mono text-xs font-semibold ${
                                doc.accepted ? 'text-emerald-700' : 'text-amber-700'
                              }`}
                            >
                              {doc.accepted ? 'ACCEPT' : 'ABSTAIN'}
                            </span>
                          </td>
                        </tr>
                      );
                    })
                  )}
                </tbody>
              </table>
            </div>

            {data && data.total > 0 && (
              <div className="px-4 py-3 border-t border-slate-200 flex items-center justify-between text-xs text-slate-600">
                <div className="font-mono tabular-nums">
                  Showing {(data.page - 1) * data.limit + 1}–
                  {Math.min(data.page * data.limit, data.total)} of{' '}
                  {data.total.toLocaleString('en-US')} documents
                </div>
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    disabled={page <= 1}
                    onClick={() => setPage((p) => Math.max(1, p - 1))}
                    className="inline-flex items-center gap-1 px-2.5 py-1 border border-slate-200 rounded-md hover:bg-slate-50 disabled:opacity-40 cursor-pointer disabled:cursor-not-allowed"
                  >
                    <ChevronLeft className="h-3.5 w-3.5" />
                    Prev
                  </button>
                  <span className="font-mono tabular-nums px-1">
                    {data.page} / {data.totalPages}
                  </span>
                  <button
                    type="button"
                    disabled={page >= data.totalPages}
                    onClick={() => setPage((p) => Math.min(data.totalPages, p + 1))}
                    className="inline-flex items-center gap-1 px-2.5 py-1 border border-slate-200 rounded-md hover:bg-slate-50 disabled:opacity-40 cursor-pointer disabled:cursor-not-allowed"
                  >
                    Next
                    <ChevronRight className="h-3.5 w-3.5" />
                  </button>
                </div>
              </div>
            )}
          </div>

          {selectedDoc && (
            <div
              ref={inspectorRef}
              tabIndex={-1}
              role="region"
              aria-label={`Document ${selectedDoc.doc_id}`}
              className="xl:col-span-4 p-5 bg-slate-50/50 space-y-5 focus:outline-none scroll-mt-4"
            >
              <div className="flex items-start justify-between gap-3">
                <div>
                  <div className="text-xs text-slate-500 font-mono">
                    {selectedDoc.doc_id} · Batch {selectedDoc.batch}
                  </div>
                  <h3 className="text-base font-semibold text-slate-900 mt-0.5 font-mono">
                    {selectedDoc.label.number ?? 'Unnumbered'}
                  </h3>
                </div>
                <button
                  type="button"
                  onClick={() => setSelectedDoc(null)}
                  aria-label="Close document inspector"
                  className="p-1 text-slate-500 hover:text-slate-900 rounded cursor-pointer"
                >
                  <X className="h-4 w-4" />
                </button>
              </div>

              <dl className="grid grid-cols-2 gap-3 text-xs border-t border-slate-200 pt-4">
                <div>
                  <dt className="text-slate-500">Document Type</dt>
                  <dd className="font-medium text-slate-900 mt-0.5">{selectedDoc.doc_type}</dd>
                </div>
                <div>
                  <dt className="text-slate-500">Issue Date</dt>
                  <dd className="font-mono text-slate-900 mt-0.5 tabular-nums">
                    {selectedDoc.label.date ?? '—'}
                  </dd>
                </div>
                <div className="col-span-2">
                  <dt className="text-slate-500">Label Source</dt>
                  <dd className="text-slate-900 mt-0.5">
                    {selectedDoc.label.source === 'listing'
                      ? 'Portal listing'
                      : selectedDoc.label.source === 'adjudicated'
                        ? 'Adjudicated against the page'
                        : selectedDoc.label.source}
                    {(selectedDoc.listing.number !== selectedDoc.label.number ||
                      selectedDoc.listing.date !== selectedDoc.label.date) && (
                      <span className="block font-mono text-amber-800 mt-0.5">
                        Listing said {selectedDoc.listing.number ?? '—'} · {selectedDoc.listing.date ?? '—'}
                      </span>
                    )}
                  </dd>
                </div>
                <div>
                  <dt className="text-slate-500">PDF Format</dt>
                  <dd className="font-medium text-slate-900 mt-0.5">
                    {selectedDoc.scan ? 'Scanned raster' : 'Digital PDF'} ({selectedDoc.pages} pp)
                  </dd>
                </div>
                <div>
                  <dt className="text-slate-500">Size / Red Seal</dt>
                  <dd className="font-mono text-slate-900 mt-0.5 tabular-nums">
                    {(selectedDoc.pdf_bytes / 1024).toFixed(0)} KB ·{' '}
                    {selectedDoc.seal_on_last_page ? 'Seal present' : 'No seal'}
                  </dd>
                </div>
                <div>
                  <dt className="text-slate-500">Header Red Share</dt>
                  <dd className="font-mono text-slate-900 mt-0.5 tabular-nums">
                    {(selectedDoc.header_red_share * 100).toFixed(3)}%
                  </dd>
                </div>
                <div>
                  <dt className="text-slate-500">Last-Page Red Share</dt>
                  <dd className="font-mono text-slate-900 mt-0.5 tabular-nums">
                    {(selectedDoc.last_page_red_share * 100).toFixed(3)}%
                  </dd>
                </div>
              </dl>

              <div className="border-t border-slate-200 pt-4 space-y-2">
                <div className="text-xs font-semibold text-slate-700">Embedded PDF Text Layer</div>
                <div className="text-xs font-mono text-slate-600 bg-white border border-slate-200 rounded-md p-3 space-y-1">
                  <div>Number: {selectedDoc.text_layer?.number ?? 'null (OCR required)'}</div>
                  <div>Date: {selectedDoc.text_layer?.date ?? 'null (OCR required)'}</div>
                </div>
              </div>

              <div className="border-t border-slate-200 pt-4 space-y-2">
                <div className="text-xs font-semibold text-slate-700">Recorded Gate Outputs</div>
                <div className="space-y-2">
                  {Object.entries(selectedDoc.gates).map(([ver, g]) => (
                    <div
                      key={ver}
                      className="text-xs bg-white border border-slate-200 rounded-md p-3 space-y-1"
                    >
                      <div className="flex items-center justify-between">
                        <span className="font-mono font-semibold text-slate-900 uppercase">{ver}</span>
                        <span
                          className={`font-mono font-semibold ${
                            g.number && g.date ? 'text-emerald-700' : 'text-amber-700'
                          }`}
                        >
                          {g.number && g.date ? 'ACCEPT' : 'ABSTAIN'}
                        </span>
                      </div>
                      <div className="font-mono text-slate-600">
                        Num: {g.number ?? '—'} · Date: {g.date ?? '—'}
                      </div>
                    </div>
                  ))}
                </div>
              </div>

              <div className="border-t border-slate-200 pt-4 space-y-1">
                {/* The labels are checked against the page; this is the page. */}
                {/^https:\/\//.test(selectedDoc.url) && (
                  <a
                    href={selectedDoc.url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-flex items-center gap-1.5 text-xs font-medium text-slate-900 underline underline-offset-2 hover:text-slate-700 mb-2"
                  >
                    <ExternalLink className="h-3.5 w-3.5" />
                    Open source PDF ({new URL(selectedDoc.url).host})
                  </a>
                )}
                <div className="text-xs text-slate-500 flex items-center gap-1.5">
                  <FileText className="h-3.5 w-3.5" />
                  SHA-256 Digest
                </div>
                <div className="font-mono text-[11px] text-slate-600 break-all">
                  {selectedDoc.pdf_sha256}
                </div>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
