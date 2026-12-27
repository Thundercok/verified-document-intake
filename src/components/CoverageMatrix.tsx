import { useMemo, useState } from 'react';
import { Search } from 'lucide-react';
import {
  DOSSIER_SCENARIOS,
  FIELD_TYPE_COVERAGE,
  FORM_COVERAGE_ROWS,
  VERIFIER_CONTRIBUTIONS,
  type DossierScenarioId,
} from '../data/auditData';
import { searchKey } from '../lib/api/datasetSearch';
import { CCCD_PROVINCE_CODES, MERGER_2025, OLD_TO_NEW } from '../lib/verify/vnAdmin';

export function CoverageMatrix() {
  const [scenario, setScenario] = useState<DossierScenarioId>('live_scan');
  const [rule, setRule] = useState<'conservative' | 'combined' | 'liberal'>('combined');
  const [provinceSearch, setProvinceSearch] = useState('');

  const activeScenario =
    DOSSIER_SCENARIOS.find((s) => s.id === scenario) ?? DOSSIER_SCENARIOS[0];

  const headlineCoverage = activeScenario[rule];
  const meetsGo = headlineCoverage >= 40;

  const provinceRows = useMemo(() => {
    const q = searchKey(provinceSearch);
    return Object.entries(CCCD_PROVINCE_CODES)
      .map(([code, pre]) => ({
        code,
        pre,
        post: OLD_TO_NEW[pre] ?? pre,
        absorbedCount: (MERGER_2025[OLD_TO_NEW[pre] ?? pre] ?? []).length,
      }))
      .filter(
        (r) =>
          !q ||
          r.code.includes(q) ||
          searchKey(r.pre).includes(q) ||
          searchKey(r.post).includes(q),
      );
  }, [provinceSearch]);

  return (
    <div className="space-y-8">
      {/* Scenario & Rule Controls */}
      <div className="bg-white border border-slate-200 rounded-lg p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h2 className="text-sm font-semibold text-slate-900">
              Dossier-Level Cross-Document Verification Audit (8 Forms · 103 Critical Fields)
            </h2>
            <p className="text-xs text-slate-500 mt-0.5">{activeScenario.description}</p>
          </div>
          <div className="inline-flex items-center gap-1 p-1 bg-slate-100 rounded-md">
            {(['conservative', 'combined', 'liberal'] as const).map((r) => (
              <button
                key={r}
                type="button"
                onClick={() => setRule(r)}
                className={`px-3 py-1 text-xs font-medium rounded capitalize transition-colors cursor-pointer ${
                  rule === r ? 'bg-white text-slate-900 shadow-xs' : 'text-slate-600 hover:text-slate-900'
                }`}
              >
                {r}
              </button>
            ))}
          </div>
        </div>

        <div className="flex flex-wrap gap-1.5">
          {DOSSIER_SCENARIOS.map((sc) => (
            <button
              key={sc.id}
              type="button"
              onClick={() => setScenario(sc.id)}
              className={`px-3 py-1.5 text-xs font-medium rounded-md border transition-colors whitespace-nowrap cursor-pointer ${
                scenario === sc.id
                  ? 'bg-slate-900 text-white border-slate-900'
                  : 'bg-white text-slate-700 border-slate-200 hover:bg-slate-50'
              }`}
            >
              {sc.label}
            </button>
          ))}
        </div>

        <div className="grid grid-cols-2 lg:grid-cols-4 gap-4 pt-2 border-t border-slate-100">
          <div>
            <div className="text-xs text-slate-500">Critical Coverage ({rule})</div>
            <div className="text-2xl font-semibold font-mono tabular-nums text-slate-900 mt-0.5">
              {headlineCoverage.toFixed(1)}%
            </div>
          </div>
          <div>
            <div className="text-xs text-slate-500">Excl. Signing Dates (Combined)</div>
            <div className="text-2xl font-semibold font-mono tabular-nums text-slate-900 mt-0.5">
              {activeScenario.withoutSigningDates.toFixed(1)}%
            </div>
          </div>
          <div>
            <div className="text-xs text-slate-500">All 219 Text Fields (Combined)</div>
            <div className="text-2xl font-semibold font-mono tabular-nums text-slate-900 mt-0.5">
              {activeScenario.allTextCombined.toFixed(1)}%
            </div>
          </div>
          <div>
            <div className="text-xs text-slate-500">Go Threshold (≥ 40% Critical)</div>
            <div
              className={`text-2xl font-semibold font-mono mt-0.5 ${
                meetsGo ? 'text-emerald-700' : 'text-red-700'
              }`}
            >
              {meetsGo ? 'GO' : 'NO-GO'}
            </div>
          </div>
        </div>
      </div>

      {/* Per-Form Matrix */}
      <div className="bg-white border border-slate-200 rounded-lg overflow-hidden">
        <div className="px-5 py-3.5 border-b border-slate-200 flex items-center justify-between">
          <h3 className="text-sm font-semibold text-slate-900">
            Critical-Field Coverage by Vietnamese Administrative Form (Combined Rule)
          </h3>
          <span className="text-xs font-mono text-slate-500">
            Selected: {activeScenario.label}
          </span>
        </div>
        <div className="overflow-x-auto" tabIndex={0} role="region" aria-label="Critical-field coverage by form">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="border-b border-slate-200 bg-slate-50 text-xs font-medium text-slate-500">
                <th className="py-2.5 px-5">Administrative Form</th>
                <th className="py-2.5 px-3">Legal Basis</th>
                <th className="py-2.5 px-3 text-right">Critical</th>
                <th className="py-2.5 px-3 text-right">Single Form</th>
                <th className="py-2.5 px-5 text-right">{activeScenario.label}</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 text-xs">
              {FORM_COVERAGE_ROWS.map((row) => {
                const cov = row.coverageByScenario[scenario];
                return (
                  <tr key={row.formId} className="hover:bg-slate-50">
                    <td className="py-2.5 px-5">
                      <div className="font-medium text-slate-900">{row.title}</div>
                      <div className="text-slate-500">{row.procedure}</div>
                    </td>
                    <td className="py-2.5 px-3 text-slate-600">{row.legalBasis}</td>
                    <td className="py-2.5 px-3 font-mono text-right text-slate-700 tabular-nums">
                      {row.criticalFields}
                    </td>
                    <td className="py-2.5 px-3 font-mono text-right text-slate-500 tabular-nums">
                      {row.coverageByScenario.single_form.toFixed(1)}%
                    </td>
                    <td className="py-2.5 px-5 text-right">
                      <div className="inline-flex items-center gap-2.5 justify-end w-36">
                        <div className="h-1.5 flex-1 bg-slate-100 rounded-full overflow-hidden">
                          <div
                            className={`h-full rounded-full ${
                              cov >= 50 ? 'bg-emerald-600' : cov > 0 ? 'bg-slate-800' : 'bg-slate-300'
                            }`}
                            style={{ width: `${cov}%` }}
                          />
                        </div>
                        <span className="font-mono font-semibold text-slate-900 w-12 tabular-nums">
                          {cov.toFixed(1)}%
                        </span>
                      </div>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>

      {/* Field Type & Verifier Contributions */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white border border-slate-200 rounded-lg p-5 space-y-4">
          <h3 className="text-sm font-semibold text-slate-900">
            Coverage by Critical Field Type ({activeScenario.label})
          </h3>
          <div className="space-y-3">
            {FIELD_TYPE_COVERAGE.map((ft) => {
              const pct = ft.coverageByScenario[scenario];
              return (
                <div key={ft.fieldType} className="space-y-1">
                  <div className="flex items-center justify-between text-xs">
                    <span className="font-mono text-slate-800">
                      {ft.fieldType}{' '}
                      <span className="text-slate-500">({ft.fields} fields)</span>
                    </span>
                    <span className="font-mono font-semibold text-slate-900 tabular-nums">
                      {pct.toFixed(1)}%
                    </span>
                  </div>
                  <div className="h-1.5 w-full bg-slate-100 rounded-full overflow-hidden">
                    <div className="h-full bg-slate-900 rounded-full" style={{ width: `${pct}%` }} />
                  </div>
                </div>
              );
            })}
          </div>
        </div>

        <div className="bg-white border border-slate-200 rounded-lg overflow-hidden">
          <div className="px-5 py-4 border-b border-slate-200">
            <h3 className="text-sm font-semibold text-slate-900">
              Single-Form Deterministic Verifier Contributions
            </h3>
          </div>
          <div className="overflow-x-auto" tabIndex={0} role="region" aria-label="Verifier contributions">
            <table className="w-full text-left border-collapse text-xs">
              <thead>
                <tr className="border-b border-slate-200 bg-slate-50 text-slate-500">
                  <th className="py-2 px-5">Verifier</th>
                  <th className="py-2 px-3">Role</th>
                  <th className="py-2 px-5 text-right">Fields</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {VERIFIER_CONTRIBUTIONS.map((vc) => (
                  <tr key={vc.verifier} className="hover:bg-slate-50">
                    <td className="py-2 px-5 font-mono font-medium text-slate-900 whitespace-nowrap">
                      {vc.verifier}
                    </td>
                    <td className="py-2 px-3 text-slate-600">{vc.role}</td>
                    <td className="py-2 px-5 font-mono text-right text-slate-900 tabular-nums">
                      {vc.fields}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>

      {/* 2025 Administrative Reform Reference */}
      <div className="bg-white border border-slate-200 rounded-lg overflow-hidden">
        <div className="p-4 border-b border-slate-200 flex flex-wrap items-center justify-between gap-3">
          <div>
            <h3 className="text-sm font-semibold text-slate-900">
              2025 Administrative Reform & CCCD Province Code Reference (63 → 34 Provinces)
            </h3>
            <p className="text-xs text-slate-500">
              Nghị quyết 202/2025/QH15 mapping used by V_CCCD_PROVINCE and V_ADDR era verification.
            </p>
          </div>
          <div className="relative w-64">
            <Search className="h-3.5 w-3.5 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              value={provinceSearch}
              onChange={(e) => setProvinceSearch(e.target.value)}
              placeholder="Filter code or province..."
              aria-label="Filter CCCD province codes by code or province name"
              className="w-full pl-8 pr-3 py-1.5 text-xs bg-slate-50 border border-slate-200 rounded-md focus:outline-none focus:bg-white focus:border-slate-400"
            />
          </div>
        </div>

        <div className="max-h-72 overflow-y-auto" tabIndex={0} role="region" aria-label="Province code table">
          <table className="w-full text-left border-collapse text-xs">
            <thead className="sticky top-0 bg-slate-50 border-b border-slate-200 text-slate-500">
              <tr>
                <th className="py-2 px-5">CCCD Code</th>
                <th className="py-2 px-4">Pre-2025 Province (63)</th>
                <th className="py-2 px-4">Post-2025 Province (34)</th>
                <th className="py-2 px-5 text-right">Reform Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {provinceRows.map((row) => (
                <tr key={row.code} className="hover:bg-slate-50">
                  <td className="py-2 px-5 font-mono text-slate-900 tabular-nums">{row.code}</td>
                  <td className="py-2 px-4 capitalize text-slate-700">{row.pre}</td>
                  <td className="py-2 px-4 capitalize font-medium text-slate-900">{row.post}</td>
                  <td className="py-2 px-5 text-right text-slate-500">
                    {row.absorbedCount > 1 ? `Merged (${row.absorbedCount} units)` : 'Unchanged'}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
