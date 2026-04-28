import { ParsedAddress, compareAddresses, parseAddress } from './address';
import { PartialDate, compareDates, parseDate } from './dates';
import { CccdInfo, checkCccdConsistency, compareIdentifiers } from './ids';
import { checkAddressTypical, checkNameTypical } from './lexicon';
import { MstParsed, checkMst } from './mst';
import { checkAmount, numberToWords, parseAmountDigits, parseNumberWords } from './numberWords';
import { Check, GateDecision, evaluateSelectiveGate } from './result';
import { compareNames, placeTone } from './text';

// One implementation of each workbench form, shared by POST /api/verify and the
// browser workbench so the two can never give different verdicts.

const given = (value: string) => value.trim().length > 0;

function attempt<T>(fn: () => T): T | null {
  try {
    return fn();
  } catch {
    return null;
  }
}

export interface CccdFormInput {
  number: string;
  secondNumber: string;
  birthDate: string;
  sex: string;
  birthPlace: string;
  nameA: string;
  nameB: string;
}

export interface CccdFormResult {
  card: CccdInfo | null;
  checks: Check[];
  gate: GateDecision;
}

export function runCccdForm(input: CccdFormInput): CccdFormResult {
  const { card, checks } = checkCccdConsistency(input.number, {
    birthDate: input.birthDate,
    sex: input.sex,
    birthRegistrationPlace: input.birthPlace,
  });
  if (given(input.secondNumber)) {
    checks.push(compareIdentifiers(input.number, input.secondNumber, 'V_ID_REPEAT'));
  }
  if (given(input.nameA) && given(input.nameB)) {
    checks.push(compareNames(input.nameA, input.nameB, 'V_NAME_COMPARE'));
  }
  if (given(input.nameA)) {
    checks.push(checkNameTypical(input.nameA, 'V_NAME_LEX'));
  }
  return { card, checks, gate: evaluateSelectiveGate(checks) };
}

export interface MstAmountFormInput {
  mst: string;
  amountDigits: string;
  amountWords: string;
}

export interface MstAmountFormResult {
  mst: MstParsed | null;
  parsedDigits: number | null;
  parsedWords: number | null;
  canonicalWords: string | null;
  checks: Check[];
  gate: GateDecision;
}

export function runMstAmountForm(input: MstAmountFormInput): MstAmountFormResult {
  const mstRes = checkMst(input.mst);
  const checks = [mstRes.check];
  let parsedDigits: number | null = null;
  let parsedWords: number | null = null;
  let canonicalWords: string | null = null;
  if (given(input.amountDigits) || given(input.amountWords)) {
    checks.push(checkAmount(input.amountDigits, input.amountWords));
    parsedDigits = attempt(() => parseAmountDigits(input.amountDigits));
    canonicalWords = parsedDigits === null ? null : attempt(() => numberToWords(parsedDigits as number));
    parsedWords = attempt(() => parseNumberWords(input.amountWords));
  }
  return { mst: mstRes.parsed, parsedDigits, parsedWords, canonicalWords, checks, gate: evaluateSelectiveGate(checks) };
}

export interface DateAddressFormInput {
  dateA: string;
  dateB: string;
  addrA: string;
  addrB: string;
  toneText: string;
}

export interface DateAddressFormResult {
  dateA: PartialDate | null;
  dateB: PartialDate | null;
  addressesGiven: boolean;
  addrA: ParsedAddress;
  addrB: ParsedAddress;
  toneOld: string;
  toneNew: string;
  checks: Check[];
  gate: GateDecision;
}

export function runDateAddressForm(input: DateAddressFormInput): DateAddressFormResult {
  const checks: Check[] = [];
  let dateA: PartialDate | null = null;
  let dateB: PartialDate | null = null;
  if (given(input.dateA) || given(input.dateB)) {
    dateA = attempt(() => parseDate(input.dateA));
    dateB = attempt(() => parseDate(input.dateB));
    checks.push(compareDates(input.dateA, input.dateB));
  }
  const addrA = parseAddress(input.addrA);
  const addrB = parseAddress(input.addrB);
  const addressesGiven = given(input.addrA) || given(input.addrB);
  if (addressesGiven) {
    checks.push(compareAddresses(addrA, addrB));
    checks.push(checkAddressTypical(addrA.street, 'V_ADDR_LEX_A'));
    checks.push(checkAddressTypical(addrB.street, 'V_ADDR_LEX_B'));
  }
  return {
    dateA,
    dateB,
    addressesGiven,
    addrA,
    addrB,
    toneOld: placeTone(input.toneText, 'old'),
    toneNew: placeTone(input.toneText, 'new'),
    checks,
    gate: evaluateSelectiveGate(checks),
  };
}
