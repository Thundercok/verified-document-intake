import React, { Suspense, lazy, useEffect, useRef, useState } from 'react';
import {
  ShieldCheck,
  Database,
  BarChart3,
  Layers,
  Menu,
  X,
} from 'lucide-react';
import { SectionErrorBoundary } from './components/SectionErrorBoundary';
import { VerificationWorkbench } from './components/VerificationWorkbench';

// The other sections load on first visit, so the verifier (default view) does
// not wait for the chart library that only the audit section uses.
const DatasetExplorer = lazy(() =>
  import('./components/DatasetExplorer').then((m) => ({ default: m.DatasetExplorer })),
);
const AuditBenchmarks = lazy(() =>
  import('./components/AuditBenchmarks').then((m) => ({ default: m.AuditBenchmarks })),
);
const CoverageMatrix = lazy(() =>
  import('./components/CoverageMatrix').then((m) => ({ default: m.CoverageMatrix })),
);

type SectionId = 'verifier' | 'dataset' | 'audits' | 'coverage';

interface OverviewPayload {
  dataset: {
    totalDocuments: number;
    scanDocuments: number;
    digitalPdfDocuments: number;
    textLayerNumberOrDateCount: number;
    latestGateAcceptedCount: number;
    batches: number[];
    docTypes: string[];
  };
}

const NAV_ITEMS: {
  id: SectionId;
  label: string;
  breadcrumb: string;
  subtitle: string;
  icon: React.ComponentType<{ className?: string }>;
}[] = [
  {
    id: 'verifier',
    label: 'Verification Workbench',
    breadcrumb: 'Verification Workbench',
    subtitle:
      'Run deterministic Vietnamese CCCD, tax code, currency word, date, address, and PDF layout verifiers.',
    icon: ShieldCheck,
  },
  {
    id: 'dataset',
    label: 'VBCP-NumDate Corpus',
    breadcrumb: 'VBCP-NumDate Corpus',
    subtitle:
      'Inspect 3,226 Vietnamese government documents with portal labels, text-layer availability, and selective gate decisions.',
    icon: Database,
  },
  {
    id: 'audits',
    label: 'OCR & Gate Audits',
    breadcrumb: 'OCR & Gate Audits',
    subtitle:
      'Pre-registered real-scans risk-coverage progression (batches 3–14) and public page-transcription OCR benchmarks.',
    icon: BarChart3,
  },
  {
    id: 'coverage',
    label: 'Form Coverage & Reform',
    breadcrumb: 'Form Coverage & 2025 Reform',
    subtitle:
      'Dossier-level critical-field coverage across 8 administrative forms and the 63-to-34 province merger table.',
    icon: Layers,
  },
];

const SECTION_IDS: readonly SectionId[] = ['verifier', 'dataset', 'audits', 'coverage'];

/** The section named in the URL hash (#dataset, #audits, #coverage); the verifier otherwise. */
function sectionFromHash(hash: string): SectionId {
  const id = hash.replace(/^#/, '');
  return (SECTION_IDS as readonly string[]).includes(id) ? (id as SectionId) : 'verifier';
}

export default function App() {
  // The section lives in the URL hash, so a reload keeps it, Back returns to the previous
  // section and a link can point at the corpus or the audits.
  const [section, setSectionState] = useState<SectionId>(() =>
    typeof window === 'undefined' ? 'verifier' : sectionFromHash(window.location.hash),
  );
  const setSection = (id: SectionId) => {
    setSectionState(id);
    const hash = id === 'verifier' ? '' : `#${id}`;
    if (window.location.hash !== hash) {
      window.history.pushState(null, '', hash || window.location.pathname + window.location.search);
    }
  };
  useEffect(() => {
    const onPop = () => setSectionState(sectionFromHash(window.location.hash));
    window.addEventListener('popstate', onPop);
    window.addEventListener('hashchange', onPop);
    return () => {
      window.removeEventListener('popstate', onPop);
      window.removeEventListener('hashchange', onPop);
    };
  }, []);
  const [mobileNavOpen, setMobileNavOpen] = useState(false);
  const [overview, setOverview] = useState<OverviewPayload | null>(null);
  const [overviewError, setOverviewError] = useState<string | null>(null);

  useEffect(() => {
    fetch('/api/overview')
      .then((res) => {
        if (!res.ok) throw new Error(`server answered HTTP ${res.status}`);
        return res.json() as Promise<OverviewPayload>;
      })
      .then((json) => setOverview(json))
      .catch((err) => setOverviewError(err instanceof Error ? err.message : String(err)));
  }, []);

  // The mobile menu covers the page: Escape closes it, focus starts on its close button and
  // goes back to the menu button when it closes.
  const closeMenuRef = useRef<HTMLButtonElement>(null);
  const openMenuRef = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    if (!mobileNavOpen) return;
    closeMenuRef.current?.focus();
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setMobileNavOpen(false);
    };
    window.addEventListener('keydown', onKey);
    return () => {
      window.removeEventListener('keydown', onKey);
      openMenuRef.current?.focus();
    };
  }, [mobileNavOpen]);

  const currentNav = NAV_ITEMS.find((item) => item.id === section) ?? NAV_ITEMS[0];

  const handleNavClick = (id: SectionId) => {
    setSection(id);
    setMobileNavOpen(false);
  };

  return (
    <div className="min-h-screen flex bg-slate-50 text-slate-900">
      {/* Desktop Sidebar */}
      <aside className="hidden lg:flex lg:flex-col lg:w-64 lg:shrink-0 bg-white border-r border-slate-200">
        <div className="h-14 px-5 flex items-center border-b border-slate-200">
          <span className="text-sm font-bold tracking-tight text-slate-900 whitespace-nowrap">
            Verified Document Intake
          </span>
        </div>

        <nav className="flex-1 p-3 space-y-1" aria-label="Primary navigation">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active = section === item.id;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => handleNavClick(item.id)}
                aria-current={active ? 'page' : undefined}
                className={`w-full flex items-center gap-2.5 px-3 py-2 text-sm font-medium rounded-md transition-colors text-left cursor-pointer ${
                  active
                    ? 'bg-slate-900 text-white'
                    : 'text-slate-600 hover:text-slate-900 hover:bg-slate-100'
                }`}
              >
                <Icon className="h-4 w-4 shrink-0" />
                <span className="truncate">{item.label}</span>
              </button>
            );
          })}
        </nav>

        <div className="p-4 border-t border-slate-200 text-xs text-slate-500 space-y-1">
          <div className="font-medium text-slate-700">On-Device Research Suite</div>
          <div className="font-mono tabular-nums">
            {overview ? `${overview.dataset.totalDocuments.toLocaleString('en-US')} corpus docs` : 'Local verification'}
          </div>
          <div>Selective abstention · α = 1%</div>
        </div>
      </aside>

      {/* Mobile Drawer */}
      {mobileNavOpen && (
        <div className="fixed inset-0 z-40 lg:hidden flex">
          <div
            className="fixed inset-0 bg-slate-900/30"
            onClick={() => setMobileNavOpen(false)}
            aria-hidden="true"
          />
          <aside
            role="dialog"
            aria-modal="true"
            aria-label="Navigation menu"
            className="relative w-64 max-w-[80vw] bg-white border-r border-slate-200 flex flex-col z-50"
          >
            <div className="h-14 px-4 flex items-center justify-between border-b border-slate-200">
              <span className="text-sm font-bold tracking-tight text-slate-900">
                Verified Document Intake
              </span>
              <button
                ref={closeMenuRef}
                type="button"
                onClick={() => setMobileNavOpen(false)}
                aria-label="Close navigation menu"
                className="p-1.5 text-slate-500 hover:text-slate-900 cursor-pointer"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            <nav className="p-3 space-y-1" aria-label="Primary navigation">
              {NAV_ITEMS.map((item) => {
                const Icon = item.icon;
                const active = section === item.id;
                return (
                  <button
                    key={item.id}
                    type="button"
                    onClick={() => handleNavClick(item.id)}
                    aria-current={active ? 'page' : undefined}
                    className={`w-full flex items-center gap-2.5 px-3 py-2 text-sm font-medium rounded-md transition-colors text-left cursor-pointer ${
                      active
                        ? 'bg-slate-900 text-white'
                        : 'text-slate-600 hover:text-slate-900 hover:bg-slate-100'
                    }`}
                  >
                    <Icon className="h-4 w-4 shrink-0" />
                    <span className="truncate">{item.label}</span>
                  </button>
                );
              })}
            </nav>
          </aside>
        </div>
      )}

      {/* Main Content */}
      <div className="flex-1 min-w-0 flex flex-col">
        <header className="h-14 px-4 sm:px-6 bg-white border-b border-slate-200 flex items-center justify-between gap-8 shrink-0">
          <div className="flex items-center gap-3 min-w-0">
            <button
              ref={openMenuRef}
              type="button"
              onClick={() => setMobileNavOpen(true)}
              aria-label="Open navigation menu"
              className="lg:hidden p-1.5 text-slate-600 hover:text-slate-900 cursor-pointer"
            >
              <Menu className="h-5 w-5" />
            </button>
            <div className="flex items-center gap-2 text-sm truncate">
              <span className="text-slate-500 hidden sm:inline">Workspace</span>
              <span className="text-slate-300 hidden sm:inline" aria-hidden="true">
                /
              </span>
              <span className="font-semibold text-slate-900 truncate">{currentNav.breadcrumb}</span>
            </div>
          </div>

          <div className="shrink-0">
            <button
              type="button"
              onClick={() => setSection(section === 'verifier' ? 'dataset' : 'verifier')}
              className="px-3.5 py-1.5 text-xs font-medium text-white bg-slate-900 hover:bg-slate-800 rounded-md transition-colors whitespace-nowrap shrink-0 cursor-pointer"
            >
              {section === 'verifier' ? 'Browse Corpus' : 'Open Verifier'}
            </button>
          </div>
        </header>

        <main className="flex-1 p-4 sm:p-6 lg:p-8 max-w-[1360px] w-full mx-auto space-y-6">
          <div className="space-y-1">
            <h1 className="text-xl sm:text-2xl font-bold tracking-tight text-slate-900">
              {currentNav.breadcrumb}
            </h1>
            <p className="text-sm text-slate-600 max-w-3xl">{currentNav.subtitle}</p>
          </div>

          <SectionErrorBoundary key={section}>
            {section === 'verifier' && <VerificationWorkbench />}
            <Suspense fallback={<div className="text-sm text-slate-500">Loading section…</div>}>
              {section === 'dataset' && <DatasetExplorer overview={overview?.dataset ?? null} overviewError={overviewError} />}
              {section === 'audits' && <AuditBenchmarks />}
              {section === 'coverage' && <CoverageMatrix />}
            </Suspense>
          </SectionErrorBoundary>
        </main>
      </div>
    </div>
  );
}
