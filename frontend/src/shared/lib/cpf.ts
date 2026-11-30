const CPF_LENGTH = 11;

export function onlyDigits(value: string): string {
  return value.replace(/\D/g, "");
}

export function formatCpf(value: string): string {
  const digits = onlyDigits(value).slice(0, CPF_LENGTH);
  if (digits.length <= 3) return digits;
  if (digits.length <= 6) return `${digits.slice(0, 3)}.${digits.slice(3)}`;
  if (digits.length <= 9) return `${digits.slice(0, 3)}.${digits.slice(3, 6)}.${digits.slice(6)}`;
  if (digits.length <= 10) {
    return `${digits.slice(0, 3)}.${digits.slice(3, 6)}.${digits.slice(6, 9)}-${digits.slice(9)}`;
  }
  return `${digits.slice(0, 3)}.${digits.slice(3, 6)}.${digits.slice(6, 9)}-${digits.slice(9, 11)}`;
}

export function parseCpf(value: string): string {
  return onlyDigits(value).slice(0, CPF_LENGTH);
}

export function validateCpfDigits(digits: string): boolean {
  if (digits.length !== CPF_LENGTH || !/^\d+$/.test(digits)) return false;
  if (digits === digits[0].repeat(CPF_LENGTH)) return false;
  const nums = digits.split("").map(Number);
  let sum = 0;
  for (let i = 0; i < 9; i++) {
    sum += nums[i] * (10 - i);
  }
  if (((sum * 10) % 11) % 10 !== nums[9]) return false;
  sum = 0;
  for (let i = 0; i < 10; i++) {
    sum += nums[i] * (11 - i);
  }
  return ((sum * 10) % 11) % 10 === nums[10];
}
