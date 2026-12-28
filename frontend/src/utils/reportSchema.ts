import type { ReportAnswer, ReportAnswers, ReportElement, ReportSchema } from '@/types/operations'

/** Mirrors `operations/report_schema.py`; the server checks again. */
const CONTENT = new Set(['heading', 'hint'])
export const isQuestion = (element: ReportElement) => !CONTENT.has(element.type)
export const YES_NO = ['Ja', 'Nein']
export const choicesOf = (element: ReportElement) => (element.type === 'yesno' ? YES_NO : (element.options ?? []))

function matches(answer: ReportAnswer | undefined, wanted: string) {
  return Array.isArray(answer) ? answer.includes(wanted) : answer === wanted
}

/** Visible elements in order; a question that depends on a hidden one stays hidden too. */
export function visibleElements(schema: ReportSchema, answers: ReportAnswers): ReportElement[] {
  const shown = new Set<string>()
  return schema.elements.filter((element) => {
    const rule = element.visible_if
    if (rule && !(shown.has(rule.field) && matches(answers[rule.field], rule.equals))) return false
    if (element.key) shown.add(element.key)
    return true
  })
}

export function isAnswered(answer: ReportAnswer | undefined): boolean {
  if (answer === undefined) return false
  return typeof answer === 'number' || answer.length > 0
}

export function missingRequired(schema: ReportSchema, answers: ReportAnswers): string[] {
  return visibleElements(schema, answers)
    .filter((element) => element.required && isQuestion(element) && !isAnswered(answers[element.key ?? '']))
    .map((element) => element.label)
}

export function answerText(element: ReportElement, answer: ReportAnswer | undefined): string {
  if (answer === undefined) return ''
  if (Array.isArray(answer)) return answer.join(', ')
  return `${answer} ${element.unit ?? ''}`.trim()
}

/** Set, toggle or clear one answer; an empty answer disappears. */
export function withAnswer(answers: ReportAnswers, key: string, answer: ReportAnswer | null): ReportAnswers {
  const next = { ...answers }
  if (answer === null || !isAnswered(answer)) delete next[key]
  else next[key] = answer
  return next
}
