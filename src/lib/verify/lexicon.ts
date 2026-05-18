import { Check, match, undetermined } from './result';
import { clean, dropTextLabel, foldDiacritics, syllableKey, syllableKeyString } from './text';

const SURNAME_LIST = `
nguyễn trần lê phạm hoàng huỳnh phan vũ võ đặng bùi đỗ hồ ngô dương lý đào đoàn vương trịnh
trương lâm phùng mai tô hà tạ lương đinh cao châu chu lưu kiều quách thái tăng từ diệp đàm
đồng la lại mạc mã nghiêm ông phí phó thân thạch tiêu tôn triệu trình âu bạch biện cù doãn
giang hàn hứa khổng khúc kim lò lục mạnh nông ninh tống ung vi viên hầu khương lã lữ nhâm ôn
phương quan sầm sơn thi trang uông khuất đường dư lạc lỗ mông nhan quang văn hoa đậu
`
  .trim()
  .split(/\s+/);

const NAME_SYLLABLE_LIST = `
an anh ánh ân bá bách bạch bảo bắc bằng bích biên bình bông bửu ca cát cẩm cầm cần cảnh chánh
châu chi chí chiến chinh chính chung công cúc cương cường danh dân diễm diệp diệu dung dũng
duy duyên dương đan đang đăng đạt điệp định đoan đông đức gấm gia giang giao hà hạ hải hân hạnh
hào hảo hằng hậu hiền hiển hiệp hiếu hiểu hoa hòa hóa hoài hoan hoàn hoàng hoành hồng hợp
huân huấn huệ hùng hưng hương hường hữu huy huyền huỳnh kha khải khang khánh khanh khoa khôi
khuê khương kiên kiệt kiều kim kỳ lam lan lâm lành lễ lệ liên liêm liễu linh loan lộc lợi
long lực luân luận lương ly lý mai mạnh mẫn minh mơ mỹ my nam nga ngân nghĩa ngọc nguyên
nguyệt nhã nhàn nhân nhật nhi nhiên nhu như nhung oanh phát phi phong phú phúc phụng phước
phương phượng quân quang quảng quế quốc quý quyên quyết quỳnh sang sáng sơn sương tài tâm tân thảo
tấn thạch thái thắm thắng thanh thành thảo thắng thi thịnh thoa thông thơ thu thuần thuận
thục thùy thúy thủy thụy thư thương tiên tiến tín tịnh toàn toản trà trâm trân trang trí
triết trinh trọng trung trúc trường tú tuấn tùng tuyền tuyết tường uyên văn vân vi việt vinh
vĩnh võ vũ vương vy xuân yên yến thị
`
  .trim()
  .split(/\s+/);

const ADDRESS_UNIT_LIST = 'ấp thôn xóm tổ khóm khu phố bản buôn sóc làng đội cụm dân'.split(' ');

interface LexiconIndex {
  keys: Set<string>;
  byFold: Map<string, string[]>;
}

function buildIndex(words: string[]): LexiconIndex {
  const unique = [...new Set(words)].sort();
  const keys = new Set(unique.map((w) => syllableKeyString(syllableKey(w))));
  const byFold = new Map<string, string[]>();
  for (const w of unique) {
    const f = foldDiacritics(w);
    if (!byFold.has(f)) byFold.set(f, []);
    byFold.get(f)!.push(w);
  }
  return { keys, byFold };
}

const SURNAMES_IDX = buildIndex(SURNAME_LIST);
const NAMES_IDX = buildIndex(NAME_SYLLABLE_LIST);
const UNITS_IDX = buildIndex(ADDRESS_UNIT_LIST);

export function nearMiss(word: string, lexicon: LexiconIndex): string[] {
  try {
    if (lexicon.keys.has(syllableKeyString(syllableKey(word)))) {
      return [];
    }
  } catch {
    // Two tone marks -> definitely a misread; fall through to folded neighbours
  }
  return lexicon.byFold.get(foldDiacritics(word)) ?? [];
}

export function checkNameTypical(name: string, verifier = 'V_NAME_LEX'): Check {
  const cleaned = clean(dropTextLabel(name));
  const tok = cleaned ? cleaned.split(' ') : [];
  if (tok.length === 0) {
    return undetermined(verifier, 'empty name');
  }
  for (let i = 0; i < tok.length; i++) {
    const alts = nearMiss(tok[i], i === 0 ? SURNAMES_IDX : NAMES_IDX);
    if (alts.length > 0) {
      return undetermined(verifier, `"${tok[i]}" is a near miss of ${alts.join('/')}`);
    }
  }
  return match(verifier, 'typical Vietnamese name syllables');
}

export function checkAddressTypical(street: string | null, verifier = 'V_ADDR_LEX'): Check {
  const cleaned = clean(street ?? '');
  const tok = cleaned ? cleaned.split(' ') : [];
  const firstNum = tok.findIndex((t) => /^[0-9]+$/.test(t));
  const prefix = firstNum > 0 ? tok.slice(0, firstNum) : [];
  for (const w of prefix) {
    const alts = nearMiss(w, UNITS_IDX);
    if (alts.length > 0) {
      return undetermined(verifier, `"${w}" is a near miss of ${alts.join('/')}`);
    }
  }
  return match(verifier, 'typical address unit prefix');
}
