import type { DocumentRecord, Role } from './api'

export const ROLE_NAMES: Record<Role, string> = {
  employee: 'Employee',
  hr: 'HR',
  engineer: 'Software Engineer',
}

export const ACCESS_NAMES: Record<DocumentRecord['access'], string> = {
  all: 'for all employees',
  hr: 'for HR only',
  engineering: 'for engineers only',
}

const dateFormat = new Intl.DateTimeFormat('en-GB', { dateStyle: 'long', timeZone: 'UTC' })

/** "2026-06-30" becomes "30 June 2026". */
export function formatDate(date: string): string {
  return dateFormat.format(new Date(date))
}

export function pages(start: number, end: number): string {
  return start === end ? `page ${start}` : `pages ${start}–${end}`
}

/** The model sometimes writes calculations as LaTeX, for example `$28 \times \frac{9}{12}$`. */
export function plainFormulas(text: string): string {
  return text.replace(/\$([^$\n]*\\[^$\n]*)\$/g, (_, formula: string) =>
    formula
      .replace(/\\text\{([^}]*)\}/g, '$1')
      .replace(/\\frac\{([^}]*)\}\{([^}]*)\}/g, '$1/$2')
      .replace(/\\times/g, '×')
      .replace(/\\div/g, '÷')
      .replace(/\s+/g, ' ')
      .trim(),
  )
}
