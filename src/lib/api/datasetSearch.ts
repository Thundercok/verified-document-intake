import type { VbcpDocument } from '../dataset/vbcpJsonl';

const ISO_DATE = /^([0-9]{4})-([0-9]{2})-([0-9]{2})$/;
const DMY_QUERY = /^([0-9]{1,2})[./-]([0-9]{1,2})[./-]([0-9]{4})$/;

/**
 * Search key: lower case, đ/Đ and the look-alike eth (Ð/ð) folded to d,
 * diacritics and whitespace removed. "NĐ - CP", "nd-cp" and "NÐ-CP" share a key.
 */
export function searchKey(text: string): string {
  return text
    .normalize('NFC')
    .toLowerCase()
    .replace(/[đð]/g, 'd')
    .normalize('NFD')
    .replace(/\p{M}/gu, '')
    .replace(/\s+/g, '');
}

function vietnameseDate(iso: string | null): string {
  const m = iso ? ISO_DATE.exec(iso) : null;
  return m ? `${m[3]}/${m[2]}/${m[1]}` : '';
}

/** A dd/mm/yyyy query, with / . or - and with or without leading zeros, as zero-padded dd/mm/yyyy. */
function normaliseDateQuery(query: string): string {
  const m = DMY_QUERY.exec(query.trim());
  return m ? `${m[1].padStart(2, '0')}/${m[2].padStart(2, '0')}/${m[3]}` : query;
}

// Full names of the document-type codes, so "thông tư" or "quyết định" finds TT / QĐ documents.
const DOC_TYPE_NAMES: Record<string, string> = {
  QĐ: 'quyết định',
  TT: 'thông tư',
  TTLT: 'thông tư liên tịch',
  VBHN: 'văn bản hợp nhất',
  NQ: 'nghị quyết',
  NĐ: 'nghị định',
  TB: 'thông báo',
  CĐ: 'công điện',
  CT: 'chỉ thị',
  BC: 'báo cáo',
  KH: 'kế hoạch',
  HD: 'hướng dẫn',
};

export function documentMatches(doc: VbcpDocument, query: string): boolean {
  const needle = searchKey(normaliseDateQuery(query));
  if (!needle) return true;
  const fields = [
    doc.doc_id,
    doc.doc_type,
    DOC_TYPE_NAMES[doc.doc_type] ?? '',
    doc.label.number ?? '',
    doc.label.date ?? '',
    vietnameseDate(doc.label.date),
    doc.listing_number_normalized ?? '',
  ];
  // The joined form keeps queries that span fields, such as "QĐ 420", working.
  return [...fields, fields.join(' ')].some((field) => searchKey(field).includes(needle));
}
