/**
 * Undo PDF layout in copied text before downstream processing:
 * expands typographic ligatures, removes soft hyphens, joins soft-wrapped
 * lines and end-of-line hyphenation while preserving bullet/numbered list items.
 */

const LIGATURES: Record<string, string> = {
  '\uFB00': 'ff',
  '\uFB01': 'fi',
  '\uFB02': 'fl',
  '\uFB03': 'ffi',
  '\uFB04': 'ffl',
  '\uFB05': 'st',
  '\uFB06': 'st',
};

// Vietnamese legal texts enumerate a) b) ... đ) e), number nested points 1.1., and bullet with "+".
const LIST_ITEM = /^\s*(?:[-*•▪–—+]|\d+(?:\.\d+)*[.)]|\[\d+\]|[A-Za-zĐđ][.)])\s+/;
// Article and section headings of a legal document start their own line: "Điều 5.", "Mục 2.", "Chương IV".
const HEADING = /^\s*(?:Điều\s+\d+[a-zđ]?\.|Mục\s+\d+\.|Chương\s+[IVXLCDM]+\s*$)/u;
const HYPHEN_END = /[A-Za-zÀ-ỹ]-$/;

export interface CleanedTextResult {
  cleaned: string;
  joins: number;
  ligaturesReplaced: number;
  softHyphensRemoved: number;
}

export function cleanCopiedText(input: string): CleanedTextResult {
  let text = input;
  let ligaturesReplaced = 0;

  for (const [ligature, letters] of Object.entries(LIGATURES)) {
    const count = text.split(ligature).length - 1;
    if (count > 0) {
      ligaturesReplaced += count;
      text = text.split(ligature).join(letters);
    }
  }

  const softHyphensRemoved = text.split('\u00AD').length - 1;
  text = text.replace(/\u00AD/g, '').replace(/\r\n/g, '\n').replace(/\r/g, '\n');

  let joins = 0;
  const paragraphs: string[] = [];

  for (const block of text.split(/\n\s*\n/)) {
    const lines = block
      .split('\n')
      .map((line) => line.trim())
      .filter(Boolean);
    if (lines.length === 0) continue;

    let merged = lines[0];
    for (const line of lines.slice(1)) {
      if (LIST_ITEM.test(line) || HEADING.test(line.normalize('NFC'))) {
        merged += `\n${line}`;
        continue;
      }
      joins += 1;
      const firstChar = line.slice(0, 1);
      if (HYPHEN_END.test(merged) && firstChar && firstChar === firstChar.toLowerCase() && firstChar !== firstChar.toUpperCase()) {
        merged = merged.slice(0, -1) + line;
      } else {
        merged += ` ${line}`;
      }
    }
    paragraphs.push(merged);
  }

  return {
    cleaned: paragraphs.join('\n\n'),
    joins,
    ligaturesReplaced,
    softHyphensRemoved,
  };
}
