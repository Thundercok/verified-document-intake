import { useEffect, useState } from 'react';
import { CheckCircle2, AlertTriangle, HelpCircle, RotateCcw, ArrowRight } from 'lucide-react';
import {
  Check,
  GateDecision,
  Verdict,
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
  type CccdInfo,
  type CleanedTextResult,
  type MstParsed,
  type ParsedAddress,
  type PartialDate,
} from '../lib/verify';

type VerifierTab = 'cccd' | 'mst_amount' | 'date_address' | 'pdf_text';

function VerdictText({ verdict }: { verdict: Verdict }) {
  if (verdict === Verdict.MATCH) {
    return (
      <span className="inline-flex items-center gap-1.5 font-mono text-xs font-semibold text-emerald-700">
        <CheckCircle2 className="h-3.5 w-3.5 shrink-0" />
        MATCH
      </span>
    );
  }
  if (verdict === Verdict.MISMATCH) {
    return (
      <span className="inline-flex items-center gap-1.5 font-mono text-xs font-semibold text-red-700">
        <AlertTriangle className="h-3.5 w-3.5 shrink-0" />
        MISMATCH
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1.5 font-mono text-xs font-semibold text-amber-700">
      <HelpCircle className="h-3.5 w-3.5 shrink-0" />
      UNDETERMINED
    </span>
  );
}

function GatePanel({ decision, checks }: { decision: GateDecision; checks: Check[] }) {
  const isAccept = decision.action === 'ACCEPT';
  return (
    <div className="bg-white border border-slate-200 rounded-lg overflow-hidden">
      <div className="px-5 py-4 border-b border-slate-200 flex flex-wrap items-center justify-between gap-4">
        <div className="space-y-1">
          <div className="text-xs font-medium text-slate-500">Selective Gate Decision</div>
          <div className="flex items-center gap-3">
            <span
              className={`font-mono text-base font-semibold ${
                isAccept ? 'text-emerald-700' : 'text-amber-700'
              }`}
            >
              {decision.action}
            </span>
            <span className="text-slate-300" aria-hidden="true">
              /
            </span>
            <span className="text-sm text-slate-700">{decision.reason}</span>
          </div>
        </div>
        <div className="flex items-center gap-4 text-xs text-slate-500 font-mono tabular-nums">
          <span>Match: {decision.matchCount}</span>
          <span aria-hidden="true">·</span>
          <span>Mismatch: {decision.mismatchCount}</span>
          <span aria-hidden="true">·</span>
          <span>Undetermined: {decision.undeterminedCount}</span>
        </div>
      </div>

      <div className="overflow-x-auto">
        <table className="w-full text-left border-collapse">
          <thead>
            <tr className="border-b border-slate-200 bg-slate-50 text-xs font-medium text-slate-500">
              <th className="py-2.5 px-5">Verifier</th>
              <th className="py-2.5 px-4">Verdict</th>
              <th className="py-2.5 px-5">Diagnostic Detail</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100 text-sm">
            {checks.length === 0 ? (
              <tr>
                <td colSpan={3} className="py-6 px-5 text-center text-slate-500">
                  Enter fields on the left to evaluate deterministic checks.
                </td>
              </tr>
            ) : (
              checks.map((c, idx) => (
                <tr key={`${c.verifier}-${idx}`} className="hover:bg-slate-50/70">
                  <td className="py-2.5 px-5 font-mono text-xs text-slate-900 whitespace-nowrap">
                    {c.verifier}
                  </td>
                  <td className="py-2.5 px-4 whitespace-nowrap">
                    <VerdictText verdict={c.verdict} />
                  </td>
                  <td className="py-2.5 px-5 text-slate-600">{c.detail || '—'}</td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}

export function VerificationWorkbench() {
  const [tab, setTab] = useState<VerifierTab>('cccd');

  // Tab 1: CCCD & Name state
  const [cccdNum, setCccdNum] = useState('074092004812');
  const [cccdRepeat, setCccdRepeat] = useState('074 092 004 812');
  const [birthDate, setBirthDate] = useState('15/08/1992');
  const [sex, setSex] = useState('Nam');
  const [birthPlace, setBirthPlace] = useState('Thành phố Hồ Chí Minh');
  const [nameA, setNameA] = useState('NGUYỄN VĂN HÒA');
  const [nameB, setNameB] = useState('Nguyễn Văn Hoà');

  // Tab 2: MST & Amount state
  const [mst, setMst] = useState('0100109106');
  const [amountDigits, setAmountDigits] = useState('12.450.000 đ');
  const [amountWords, setAmountWords] = useState('Mười hai triệu bốn trăm năm mươi nghìn đồng chẵn');

  // Tab 3: Dates & Addresses state
  const [dateA, setDateA] = useState('Ngày 15 tháng năm năm hai nghìn không trăm hai mươi sáu');
  const [dateB, setDateB] = useState('15/05/2026');
  const [addrA, setAddrA] = useState('Số 12 Nguyễn Huệ, Phường Bến Nghé, Quận 1, TP. Hồ Chí Minh');
  const [addrB, setAddrB] = useState('12 Nguyễn Huệ, Phường Sài Gòn, Thành phố Hồ Chí Minh');
  const [toneSample, setToneSample] = useState('Hòa bình, Thúy Kiều, khỏe mạnh, quý báu');

  // Tab 4: PDF text state
  const [rawPdfText, setRawPdfText] = useState(
    'Chính phủ quy định về chuyển đổi số và xác thực dữ\nliệu hành chính trên nền tảng thiết bị cá nhân.\n\nĐiều 1. Phạm vi điều chỉnh:\n1. Các tài liệu công-\nchứng có ﬁle đính kèm và chữ ký số.\n2. Hồ sơ điện tử được ﬂush khỏi bộ nhớ sau khi xử lý.',
  );

  // Synced verification output (evaluated via /api/verify with instant local compute)
  const [cccdOut, setCccdOut] = useState<{ card: CccdInfo | null; checks: Check[]; gate: GateDecision }>(() => {
    const res = checkCccdConsistency(cccdNum, {
      birthDate,
      sex,
      birthRegistrationPlace: birthPlace,
    });
    const checks = [
      ...res.checks,
      compareIdentifiers(cccdNum, cccdRepeat, 'V_ID_REPEAT'),
      compareNames(nameA, nameB, 'V_NAME_COMPARE'),
      checkNameTypical(nameA, 'V_NAME_LEX'),
    ];
    return { card: res.card, checks, gate: evaluateSelectiveGate(checks) };
  });

  const [mstOut, setMstOut] = useState<{
    parsedMst: MstParsed | null;
    parsedDigits: number | null;
    parsedWords: number | null;
    canonicalWords: string | null;
    checks: Check[];
    gate: GateDecision;
  }>(() => {
    const mstRes = checkMst(mst);
    const checks = [mstRes.check, checkAmount(amountDigits, amountWords)];
    let pd: number | null = null;
    let pw: number | null = null;
    let cw: string | null = null;
    try {
      pd = parseAmountDigits(amountDigits);
      cw = numberToWords(pd);
    } catch {
      pd = null;
    }
    try {
      pw = parseNumberWords(amountWords);
    } catch {
      pw = null;
    }
    return {
      parsedMst: mstRes.parsed,
      parsedDigits: pd,
      parsedWords: pw,
      canonicalWords: cw,
      checks,
      gate: evaluateSelectiveGate(checks),
    };
  });

  const [dateAddrOut, setDateAddrOut] = useState<{
    dateA: PartialDate | null;
    dateB: PartialDate | null;
    addrA: ParsedAddress;
    addrB: ParsedAddress;
    toneOld: string;
    toneNew: string;
    checks: Check[];
    gate: GateDecision;
  }>(() => {
    let pda: PartialDate | null = null;
    let pdb: PartialDate | null = null;
    try {
      pda = parseDate(dateA);
    } catch {
      pda = null;
    }
    try {
      pdb = parseDate(dateB);
    } catch {
      pdb = null;
    }
    const paa = parseAddress(addrA);
    const pab = parseAddress(addrB);
    const checks = [
      compareDates(dateA, dateB),
      compareAddresses(paa, pab),
      checkAddressTypical(paa.street, 'V_ADDR_LEX_A'),
      checkAddressTypical(pab.street, 'V_ADDR_LEX_B'),
    ];
    return {
      dateA: pda,
      dateB: pdb,
      addrA: paa,
      addrB: pab,
      toneOld: placeTone(toneSample, 'old'),
      toneNew: placeTone(toneSample, 'new'),
      checks,
      gate: evaluateSelectiveGate(checks),
    };
  });

  const [pdfOut, setPdfOut] = useState<CleanedTextResult>(() => cleanCopiedText(rawPdfText));

  useEffect(() => {
    const res = checkCccdConsistency(cccdNum, {
      birthDate,
      sex,
      birthRegistrationPlace: birthPlace,
    });
    const checks = [...res.checks];
    if (cccdRepeat.trim()) checks.push(compareIdentifiers(cccdNum, cccdRepeat, 'V_ID_REPEAT'));
    if (nameA.trim() && nameB.trim()) checks.push(compareNames(nameA, nameB, 'V_NAME_COMPARE'));
    if (nameA.trim()) checks.push(checkNameTypical(nameA, 'V_NAME_LEX'));
    setCccdOut({ card: res.card, checks, gate: evaluateSelectiveGate(checks) });
  }, [cccdNum, cccdRepeat, birthDate, sex, birthPlace, nameA, nameB]);

  useEffect(() => {
    const mstRes = checkMst(mst);
    const checks = [mstRes.check];
    let pd: number | null = null;
    let pw: number | null = null;
    let cw: string | null = null;
    if (amountDigits.trim() || amountWords.trim()) {
      checks.push(checkAmount(amountDigits, amountWords));
      try {
        pd = parseAmountDigits(amountDigits);
        cw = numberToWords(pd);
      } catch {
        pd = null;
      }
      try {
        pw = parseNumberWords(amountWords);
      } catch {
        pw = null;
      }
    }
    setMstOut({
      parsedMst: mstRes.parsed,
      parsedDigits: pd,
      parsedWords: pw,
      canonicalWords: cw,
      checks,
      gate: evaluateSelectiveGate(checks),
    });
  }, [mst, amountDigits, amountWords]);

  useEffect(() => {
    let pda: PartialDate | null = null;
    let pdb: PartialDate | null = null;
    const checks: Check[] = [];
    if (dateA.trim() || dateB.trim()) {
      try {
        pda = parseDate(dateA);
      } catch {
        pda = null;
      }
      try {
        pdb = parseDate(dateB);
      } catch {
        pdb = null;
      }
      checks.push(compareDates(dateA, dateB));
    }
    const paa = parseAddress(addrA);
    const pab = parseAddress(addrB);
    if (addrA.trim() || addrB.trim()) {
      checks.push(compareAddresses(paa, pab));
      checks.push(checkAddressTypical(paa.street, 'V_ADDR_LEX_A'));
      checks.push(checkAddressTypical(pab.street, 'V_ADDR_LEX_B'));
    }
    setDateAddrOut({
      dateA: pda,
      dateB: pdb,
      addrA: paa,
      addrB: pab,
      toneOld: placeTone(toneSample, 'old'),
      toneNew: placeTone(toneSample, 'new'),
      checks,
      gate: evaluateSelectiveGate(checks),
    });
  }, [dateA, dateB, addrA, addrB, toneSample]);

  useEffect(() => {
    setPdfOut(cleanCopiedText(rawPdfText));
  }, [rawPdfText]);

  const applyCccdPreset = (preset: 'merged2025' | 'nearMiss' | 'mismatchYear' | 'invalidCode') => {
    if (preset === 'merged2025') {
      setCccdNum('074092004812');
      setCccdRepeat('074 092 004 812');
      setBirthDate('15/08/1992');
      setSex('Nam');
      setBirthPlace('Thành phố Hồ Chí Minh');
      setNameA('NGUYỄN VĂN HÒA');
      setNameB('Nguyễn Văn Hoà');
    } else if (preset === 'nearMiss') {
      setCccdNum('001195012345');
      setCccdRepeat('001195012345');
      setBirthDate('04/03/1995');
      setSex('Nữ');
      setBirthPlace('Thành phố Hà Nội');
      setNameA('Trân Thị Thuy');
      setNameB('Trân Thị Thuy');
    } else if (preset === 'mismatchYear') {
      setCccdNum('079203009876');
      setCccdRepeat('079203009876');
      setBirthDate('20/11/2004');
      setSex('Nam');
      setBirthPlace('TP. Hồ Chí Minh');
      setNameA('Lê Hoàng Minh');
      setNameB('Lê Hoàng Minh');
    } else {
      setCccdNum('003088001122');
      setCccdRepeat('003088001122');
      setBirthDate('12/04/1988');
      setSex('Nam');
      setBirthPlace('Hà Nội');
      setNameA('Phạm Quốc Bảo');
      setNameB('Phạm Quốc Bảo');
    }
  };

  const applyMstPreset = (preset: 'validOrg' | 'badChecksum' | 'badGrammar' | 'personal12') => {
    if (preset === 'validOrg') {
      setMst('0100109106');
      setAmountDigits('12.450.000 đ');
      setAmountWords('Mười hai triệu bốn trăm năm mươi nghìn đồng chẵn');
    } else if (preset === 'badChecksum') {
      setMst('0100109107');
      setAmountDigits('2.500.000');
      setAmountWords('Hai triệu năm trăm nghìn đồng');
    } else if (preset === 'badGrammar') {
      setMst('0312650437-001');
      setAmountDigits('15.000.000');
      setAmountWords('Mười năm triệu đồng');
    } else {
      setMst('001090000123');
      setAmountDigits('1.005.021');
      setAmountWords('Một triệu không trăm linh năm nghìn không trăm hai mươi mốt đồng');
    }
  };

  const applyDateAddrPreset = (preset: 'eraShift' | 'swapDate' | 'sameEraMatch' | 'ruralNearMiss') => {
    if (preset === 'eraShift') {
      setDateA('Ngày 15 tháng năm năm hai nghìn không trăm hai mươi sáu');
      setDateB('15/05/2026');
      setAddrA('Số 12 Nguyễn Huệ, Phường Bến Nghé, Quận 1, TP. Hồ Chí Minh');
      setAddrB('12 Nguyễn Huệ, Phường Sài Gòn, Thành phố Hồ Chí Minh');
    } else if (preset === 'swapDate') {
      setDateA('08/03/2025');
      setDateB('03/08/2025');
      setAddrA('Phường 5, Quận 3, TP. HCM');
      setAddrB('P5, Q3, Hồ Chí Minh');
    } else if (preset === 'sameEraMatch') {
      setDateA('Hà Nội, ngày 02 tháng tư năm 2026');
      setDateB('02/04/2026');
      setAddrA('Số 45 đường Lý Thường Kiệt, Phường Hàng Bài, Quận Hoàn Kiếm, TP. Hà Nội');
      setAddrB('45 Lý Thường Kiệt, P. Hàng Bài, Q. Hoàn Kiếm, Hà Nội');
    } else {
      setDateA('Ngày .... tháng .... năm 2026');
      setDateB('19/06/2026');
      setAddrA('Áp 12, Xã Tân Phú, Tỉnh Đồng Nai');
      setAddrB('Áp 12, Xã Tân Phú, Đồng Nai');
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div className="inline-flex items-center gap-1 p-1 bg-slate-200/70 rounded-lg">
          {(
            [
              ['cccd', 'CCCD & Name'],
              ['mst_amount', 'Tax Code & VND Words'],
              ['date_address', 'Dates & 2025 Addresses'],
              ['pdf_text', 'PDF Copy Cleaner'],
            ] as const
          ).map(([id, label]) => (
            <button
              key={id}
              type="button"
              onClick={() => setTab(id)}
              className={`px-3.5 py-1.5 text-xs font-medium rounded-md transition-colors whitespace-nowrap shrink-0 cursor-pointer ${
                tab === id
                  ? 'bg-white text-slate-900 shadow-xs'
                  : 'text-slate-600 hover:text-slate-900'
              }`}
            >
              {label}
            </button>
          ))}
        </div>
        <p className="text-xs text-slate-500">
          Deterministic verifiers never claim truth — they report MATCH, MISMATCH, or UNDETERMINED for selective abstention.
        </p>
      </div>

      {tab === 'cccd' && (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
          <div className="lg:col-span-5 bg-white border border-slate-200 rounded-lg p-5 space-y-5">
            <div className="flex items-center justify-between gap-2">
              <h2 className="text-sm font-semibold text-slate-900">Identity Fields</h2>
              <button
                type="button"
                onClick={() => applyCccdPreset('merged2025')}
                className="inline-flex items-center gap-1 text-xs font-medium text-slate-600 hover:text-slate-900 cursor-pointer"
              >
                <RotateCcw className="h-3.5 w-3.5" />
                Reset
              </button>
            </div>

            <div className="flex flex-wrap gap-1.5">
              {(
                [
                  ['merged2025', '2025 Merger Match'],
                  ['nearMiss', 'OCR Diacritic Drop'],
                  ['mismatchYear', 'Birth Year Conflict'],
                  ['invalidCode', 'Unassigned Province'],
                ] as const
              ).map(([id, label]) => (
                <button
                  key={id}
                  type="button"
                  onClick={() => applyCccdPreset(id)}
                  className="px-2.5 py-1 text-xs font-medium text-slate-700 bg-slate-100 hover:bg-slate-200/80 rounded-md transition-colors whitespace-nowrap cursor-pointer"
                >
                  {label}
                </button>
              ))}
            </div>

            <div className="space-y-3.5">
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <label className="block space-y-1">
                  <span className="text-xs font-medium text-slate-600">CCCD / ID Number (Form)</span>
                  <input
                    value={cccdNum}
                    onChange={(e) => setCccdNum(e.target.value)}
                    className="w-full px-3 py-2 text-sm font-mono bg-white border border-slate-200 rounded-md focus:outline-none focus:ring-2 focus:ring-slate-900/15 focus:border-slate-400"
                    placeholder="074092004812"
                  />
                </label>
                <label className="block space-y-1">
                  <span className="text-xs font-medium text-slate-600">Second Copy / Card ID</span>
                  <input
                    value={cccdRepeat}
                    onChange={(e) => setCccdRepeat(e.target.value)}
                    className="w-full px-3 py-2 text-sm font-mono bg-white border border-slate-200 rounded-md focus:outline-none focus:ring-2 focus:ring-slate-900/15 focus:border-slate-400"
                    placeholder="074 092 004 812"
                  />
                </label>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <label className="block space-y-1">
                  <span className="text-xs font-medium text-slate-600">Date of Birth</span>
                  <input
                    value={birthDate}
                    onChange={(e) => setBirthDate(e.target.value)}
                    className="w-full px-3 py-2 text-sm bg-white border border-slate-200 rounded-md focus:outline-none focus:ring-2 focus:ring-slate-900/15 focus:border-slate-400"
                  />
                </label>
                <label className="block space-y-1">
                  <span className="text-xs font-medium text-slate-600">Sex (Giới tính)</span>
                  <input
                    value={sex}
                    onChange={(e) => setSex(e.target.value)}
                    className="w-full px-3 py-2 text-sm bg-white border border-slate-200 rounded-md focus:outline-none focus:ring-2 focus:ring-slate-900/15 focus:border-slate-400"
                  />
                </label>
              </div>

              <label className="block space-y-1">
                <span className="text-xs font-medium text-slate-600">
                  Place of Birth Registration (Nơi đăng ký khai sinh)
                </span>
                <input
                  value={birthPlace}
                  onChange={(e) => setBirthPlace(e.target.value)}
                  className="w-full px-3 py-2 text-sm bg-white border border-slate-200 rounded-md focus:outline-none focus:ring-2 focus:ring-slate-900/15 focus:border-slate-400"
                />
              </label>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 pt-2 border-t border-slate-100">
                <label className="block space-y-1">
                  <span className="text-xs font-medium text-slate-600">Name (OCR Copy A)</span>
                  <input
                    value={nameA}
                    onChange={(e) => setNameA(e.target.value)}
                    className="w-full px-3 py-2 text-sm bg-white border border-slate-200 rounded-md focus:outline-none focus:ring-2 focus:ring-slate-900/15 focus:border-slate-400"
                  />
                </label>
                <label className="block space-y-1">
                  <span className="text-xs font-medium text-slate-600">Name (OCR Copy B / Card)</span>
                  <input
                    value={nameB}
                    onChange={(e) => setNameB(e.target.value)}
                    className="w-full px-3 py-2 text-sm bg-white border border-slate-200 rounded-md focus:outline-none focus:ring-2 focus:ring-slate-900/15 focus:border-slate-400"
                  />
                </label>
              </div>
            </div>
          </div>

          <div className="lg:col-span-7 space-y-5">
            <GatePanel decision={cccdOut.gate} checks={cccdOut.checks} />

            {cccdOut.card && (
              <div className="bg-white border border-slate-200 rounded-lg p-5">
                <h3 className="text-xs font-semibold text-slate-500 mb-3">
                  Decoded CCCD Prefix Structure (Thông tư 07/2016/TT-BCA)
                </h3>
                <div className="grid grid-cols-2 sm:grid-cols-4 gap-4 text-sm">
                  <div>
                    <div className="text-xs text-slate-500">Province Code (1–3)</div>
                    <div className="font-mono font-semibold text-slate-900 mt-0.5 tabular-nums">
                      {cccdOut.card.provinceCode}
                    </div>
                    <div className="text-xs text-slate-600 capitalize">{cccdOut.card.province}</div>
                  </div>
                  <div>
                    <div className="text-xs text-slate-500">Post-2025 Province</div>
                    <div className="font-medium text-slate-900 mt-0.5 capitalize">
                      {cccdOut.card.post2025Province}
                    </div>
                    <div className="text-xs text-slate-500">NQ 202/2025/QH15</div>
                  </div>
                  <div>
                    <div className="text-xs text-slate-500">Century & Sex (4)</div>
                    <div className="font-mono font-semibold text-slate-900 mt-0.5 tabular-nums">
                      {cccdOut.card.centuryCode} ({cccdOut.card.sex})
                    </div>
                    <div className="text-xs text-slate-500">Year: {cccdOut.card.birthYear}</div>
                  </div>
                  <div>
                    <div className="text-xs text-slate-500">Random Suffix (7–12)</div>
                    <div className="font-mono font-semibold text-slate-900 mt-0.5 tabular-nums">
                      {cccdOut.card.randomSuffix}
                    </div>
                    <div className="text-xs text-slate-500">Unchecked by format</div>
                  </div>
                </div>
              </div>
            )}
          </div>
        </div>
      )}

      {tab === 'mst_amount' && (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
          <div className="lg:col-span-5 bg-white border border-slate-200 rounded-lg p-5 space-y-5">
            <div className="flex items-center justify-between gap-2">
              <h2 className="text-sm font-semibold text-slate-900">Tax Code & Invoice Amount</h2>
              <button
                type="button"
                onClick={() => applyMstPreset('validOrg')}
                className="inline-flex items-center gap-1 text-xs font-medium text-slate-600 hover:text-slate-900 cursor-pointer"
              >
                <RotateCcw className="h-3.5 w-3.5" />
                Reset
              </button>
            </div>

            <div className="flex flex-wrap gap-1.5">
              {(
                [
                  ['validOrg', 'Valid 10-Digit MST'],
                  ['badChecksum', 'Checksum Failure'],
                  ['badGrammar', 'Ill-Formed Words'],
                  ['personal12', '12-Digit Personal MST'],
                ] as const
              ).map(([id, label]) => (
                <button
                  key={id}
                  type="button"
                  onClick={() => applyMstPreset(id)}
                  className="px-2.5 py-1 text-xs font-medium text-slate-700 bg-slate-100 hover:bg-slate-200/80 rounded-md transition-colors whitespace-nowrap cursor-pointer"
                >
                  {label}
                </button>
              ))}
            </div>

            <div className="space-y-3.5">
              <label className="block space-y-1">
                <span className="text-xs font-medium text-slate-600">
                  Mã số thuế (10-digit org, 13-digit branch, or 12-digit personal)
                </span>
                <input
                  value={mst}
                  onChange={(e) => setMst(e.target.value)}
                  className="w-full px-3 py-2 text-sm font-mono bg-white border border-slate-200 rounded-md focus:outline-none focus:ring-2 focus:ring-slate-900/15 focus:border-slate-400"
                />
              </label>

              <label className="block space-y-1">
                <span className="text-xs font-medium text-slate-600">Amount in Digits (Bằng số)</span>
                <input
                  value={amountDigits}
                  onChange={(e) => setAmountDigits(e.target.value)}
                  className="w-full px-3 py-2 text-sm font-mono bg-white border border-slate-200 rounded-md focus:outline-none focus:ring-2 focus:ring-slate-900/15 focus:border-slate-400"
                />
              </label>

              <label className="block space-y-1">
                <span className="text-xs font-medium text-slate-600">Amount in Words (Bằng chữ)</span>
                <textarea
                  rows={3}
                  value={amountWords}
                  onChange={(e) => setAmountWords(e.target.value)}
                  className="w-full px-3 py-2 text-sm bg-white border border-slate-200 rounded-md focus:outline-none focus:ring-2 focus:ring-slate-900/15 focus:border-slate-400"
                />
              </label>
            </div>
          </div>

          <div className="lg:col-span-7 space-y-5">
            <GatePanel decision={mstOut.gate} checks={mstOut.checks} />

            <div className="bg-white border border-slate-200 rounded-lg p-5 space-y-4">
              <h3 className="text-xs font-semibold text-slate-500">Parsed Equivalence Breakdown</h3>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-sm">
                <div>
                  <div className="text-xs text-slate-500">Parsed Digits Value</div>
                  <div className="font-mono font-semibold text-slate-900 mt-0.5 tabular-nums">
                    {mstOut.parsedDigits !== null
                      ? `${mstOut.parsedDigits.toLocaleString('en-US')} VND`
                      : 'Unparsable'}
                  </div>
                </div>
                <div>
                  <div className="text-xs text-slate-500">Parsed Words Value</div>
                  <div className="font-mono font-semibold text-slate-900 mt-0.5 tabular-nums">
                    {mstOut.parsedWords !== null
                      ? `${mstOut.parsedWords.toLocaleString('en-US')} VND`
                      : 'Grammar error / unparsable'}
                  </div>
                </div>
              </div>
              {mstOut.canonicalWords && (
                <div className="pt-3 border-t border-slate-100">
                  <div className="text-xs text-slate-500">Canonical Formal Vietnamese Words</div>
                  <div className="text-sm text-slate-900 mt-1">{mstOut.canonicalWords} đồng</div>
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      {tab === 'date_address' && (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
          <div className="lg:col-span-5 bg-white border border-slate-200 rounded-lg p-5 space-y-5">
            <div className="flex items-center justify-between gap-2">
              <h2 className="text-sm font-semibold text-slate-900">Dates, Addresses & Tone Placement</h2>
              <button
                type="button"
                onClick={() => applyDateAddrPreset('eraShift')}
                className="inline-flex items-center gap-1 text-xs font-medium text-slate-600 hover:text-slate-900 cursor-pointer"
              >
                <RotateCcw className="h-3.5 w-3.5" />
                Reset
              </button>
            </div>

            <div className="flex flex-wrap gap-1.5">
              {(
                [
                  ['eraShift', 'Pre vs Post-2025 Era'],
                  ['swapDate', 'Day/Month Swap'],
                  ['sameEraMatch', 'Exact Full Match'],
                  ['ruralNearMiss', 'Rural Near-Miss (Áp)'],
                ] as const
              ).map(([id, label]) => (
                <button
                  key={id}
                  type="button"
                  onClick={() => applyDateAddrPreset(id)}
                  className="px-2.5 py-1 text-xs font-medium text-slate-700 bg-slate-100 hover:bg-slate-200/80 rounded-md transition-colors whitespace-nowrap cursor-pointer"
                >
                  {label}
                </button>
              ))}
            </div>

            <div className="space-y-3.5">
              <label className="block space-y-1">
                <span className="text-xs font-medium text-slate-600">Date Copy A (Words / Labelled / Numeric)</span>
                <input
                  value={dateA}
                  onChange={(e) => setDateA(e.target.value)}
                  className="w-full px-3 py-2 text-sm bg-white border border-slate-200 rounded-md focus:outline-none focus:ring-2 focus:ring-slate-900/15 focus:border-slate-400"
                />
              </label>
              <label className="block space-y-1">
                <span className="text-xs font-medium text-slate-600">Date Copy B</span>
                <input
                  value={dateB}
                  onChange={(e) => setDateB(e.target.value)}
                  className="w-full px-3 py-2 text-sm bg-white border border-slate-200 rounded-md focus:outline-none focus:ring-2 focus:ring-slate-900/15 focus:border-slate-400"
                />
              </label>

              <div className="pt-2 border-t border-slate-100 space-y-3">
                <label className="block space-y-1">
                  <span className="text-xs font-medium text-slate-600">Address A (e.g., Card / Pre-2025)</span>
                  <input
                    value={addrA}
                    onChange={(e) => setAddrA(e.target.value)}
                    className="w-full px-3 py-2 text-sm bg-white border border-slate-200 rounded-md focus:outline-none focus:ring-2 focus:ring-slate-900/15 focus:border-slate-400"
                  />
                </label>
                <label className="block space-y-1">
                  <span className="text-xs font-medium text-slate-600">Address B (e.g., Form / Post-2025)</span>
                  <input
                    value={addrB}
                    onChange={(e) => setAddrB(e.target.value)}
                    className="w-full px-3 py-2 text-sm bg-white border border-slate-200 rounded-md focus:outline-none focus:ring-2 focus:ring-slate-900/15 focus:border-slate-400"
                  />
                </label>
              </div>

              <div className="pt-2 border-t border-slate-100">
                <label className="block space-y-1">
                  <span className="text-xs font-medium text-slate-600">
                    Open-Rhyme Tone Normalization Preview (oa / oe / uy)
                  </span>
                  <input
                    value={toneSample}
                    onChange={(e) => setToneSample(e.target.value)}
                    className="w-full px-3 py-2 text-sm bg-white border border-slate-200 rounded-md focus:outline-none focus:ring-2 focus:ring-slate-900/15 focus:border-slate-400"
                  />
                </label>
              </div>
            </div>
          </div>

          <div className="lg:col-span-7 space-y-5">
            <GatePanel decision={dateAddrOut.gate} checks={dateAddrOut.checks} />

            <div className="bg-white border border-slate-200 rounded-lg p-5 space-y-4">
              <h3 className="text-xs font-semibold text-slate-500">Parsed Administrative Components</h3>
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs border-collapse">
                  <thead>
                    <tr className="border-b border-slate-200 text-slate-500">
                      <th className="py-2 pr-3">Side</th>
                      <th className="py-2 px-3">Era</th>
                      <th className="py-2 px-3">Province (Written)</th>
                      <th className="py-2 px-3">Post-2025</th>
                      <th className="py-2 px-3">District</th>
                      <th className="py-2 px-3">Commune</th>
                      <th className="py-2 pl-3">Street</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 font-mono text-slate-800">
                    {[
                      ['A', dateAddrOut.addrA],
                      ['B', dateAddrOut.addrB],
                    ].map(([label, addr]) => {
                      const a = addr as ParsedAddress;
                      return (
                        <tr key={String(label)}>
                          <td className="py-2 pr-3 font-semibold">{String(label)}</td>
                          <td className="py-2 px-3">{a.era ?? '—'}</td>
                          <td className="py-2 px-3">{a.province ?? '—'}</td>
                          <td className="py-2 px-3">{a.newProvince ?? '—'}</td>
                          <td className="py-2 px-3">{a.district ?? '—'}</td>
                          <td className="py-2 px-3">{a.commune ?? '—'}</td>
                          <td className="py-2 pl-3">{a.street ?? '—'}</td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>

              <div className="pt-3 border-t border-slate-100 grid grid-cols-1 sm:grid-cols-2 gap-4 text-xs">
                <div>
                  <span className="text-slate-500">Old tone placement: </span>
                  <span className="text-slate-900 font-medium">{dateAddrOut.toneOld}</span>
                </div>
                <div>
                  <span className="text-slate-500">New tone placement: </span>
                  <span className="text-slate-900 font-medium">{dateAddrOut.toneNew}</span>
                </div>
              </div>
            </div>
          </div>
        </div>
      )}

      {tab === 'pdf_text' && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 items-stretch">
          <div className="bg-white border border-slate-200 rounded-lg p-5 flex flex-col gap-3">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-semibold text-slate-900">Raw Copied PDF Text</h2>
              <span className="text-xs text-slate-500 font-mono tabular-nums">
                {rawPdfText.length} chars
              </span>
            </div>
            <textarea
              rows={10}
              value={rawPdfText}
              onChange={(e) => setRawPdfText(e.target.value)}
              className="w-full flex-1 px-3 py-2.5 text-sm font-mono bg-slate-50/70 border border-slate-200 rounded-md focus:outline-none focus:ring-2 focus:ring-slate-900/15"
            />
          </div>

          <div className="bg-white border border-slate-200 rounded-lg p-5 flex flex-col gap-3">
            <div className="flex items-center justify-between gap-2">
              <h2 className="text-sm font-semibold text-slate-900 flex items-center gap-1.5">
                <ArrowRight className="h-4 w-4 text-slate-400" />
                Cleaned Model Input
              </h2>
              <div className="flex items-center gap-3 text-xs text-slate-500 font-mono tabular-nums">
                <span>Joins: {pdfOut.joins}</span>
                <span aria-hidden="true">·</span>
                <span>Ligatures: {pdfOut.ligaturesReplaced}</span>
                <span aria-hidden="true">·</span>
                <span>Soft hyphens: {pdfOut.softHyphensRemoved}</span>
              </div>
            </div>
            <pre className="w-full flex-1 px-3 py-2.5 text-sm font-mono bg-slate-50 border border-slate-200 rounded-md whitespace-pre-wrap text-slate-800">
              {pdfOut.cleaned}
            </pre>
          </div>
        </div>
      )}
    </div>
  );
}
