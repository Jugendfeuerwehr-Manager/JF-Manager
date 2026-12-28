/**
 * Attendance evaluation as a pdfmake document for the annual records (issue #111).
 *
 * Pure: it only arranges what the evaluation already holds. Two rules differ from the screen:
 * warnings stay out, and hidden services lose topic and place, because the file leaves the app.
 */
import type { Column, Content, ContentTable, CustomTableLayout, TableCell, TDocumentDefinitions } from 'pdfmake/interfaces'
import { resolveBrand } from '@/theme/brand'
import type {
  AttendanceBreakdown,
  AttendanceReport,
  AttendanceReportGroup,
  AttendanceReportPerson,
  AttendanceReportService,
} from '@/types/servicebook'
import {
  ENTRY_LABELS,
  HIDDEN_SERVICE,
  comparable,
  compareRates,
  comparison,
  entryState,
  formatNumber,
  matrixDepartments,
  reportParts,
  serviceDay,
  servicesPerPlace,
  serviceTopic,
  type EntryState,
  type MatrixDepartment,
  type ReportPeople,
} from '@/utils/attendanceReport'
import type { PdfLogo, PdfTheme } from '@/utils/pdfTheme'
import { formatDay, formatMonth, formatRate, periodTitle } from '@/utils/reportPeriod'

export type ReportPdfSection = 'overview' | 'people' | 'matrix' | 'services' | 'records'

export interface ReportPdfOptions {
  report: AttendanceReport
  previous: AttendanceReport | null
  people: ReportPeople
  sections: ReportPdfSection[]
  theme: PdfTheme
  /** What the organisation calls members and team. */
  labels: { members: string; staff: string }
  departments: { id: number; name: string }[]
  /** Name of the chosen group, if the evaluation is limited to one. */
  group?: string
  /** Only the record of this person. */
  person?: AttendanceReportPerson
  today?: Date
}

const INK = '#172033'
const MUTED = '#5b6678'
const LINE = '#e3e8ef'
const PREVIOUS = '#cdd5df'
const STRIPE = '#f5f7fa'
const PRESENT = '#15803d'
const EXCUSED = '#92400e'
const ABSENT = '#7f1d1d'
const ABSENT_SOFT = '#fecaca'
const STATE_COLORS: Record<EntryState, string> = { A: PRESENT, E: EXCUSED, F: ABSENT }
const STRIP_COLORS: Record<EntryState, string> = { A: PRESENT, E: '#e9a23b', F: '#8b1a1a' }

// A4 in pt with 40 pt margins
const PORTRAIT_WIDTH = 515
const LANDSCAPE_WIDTH = 762
/** Lines and services that stay readable on one landscape sheet. */
const MATRIX_LINES = 24
const MATRIX_COLUMNS = 36
/** Everything on one sheet per department as long as it fits; otherwise one per half-year. */
const MATRIX_COLUMNS_UNSPLIT = 26

interface TextOptions {
  size?: number
  color?: string
  bold?: boolean
  anchor?: 'middle' | 'end'
  transform?: string
}

const esc = (value: string) =>
  value.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;')

function svgText(x: number, y: number, value: string | number, options: TextOptions = {}): string {
  const { size = 8, color = INK, bold, anchor, transform } = options
  return (
    `<text x="${x}" y="${y}" font-family="Roboto" font-size="${size}" fill="${color}"` +
    `${bold ? ' font-weight="bold"' : ''}${anchor ? ` text-anchor="${anchor}"` : ''}` +
    `${transform ? ` transform="${transform}"` : ''}>${esc(String(value))}</text>`
  )
}

function svg(width: number, height: number, body: string) {
  return {
    svg: `<svg xmlns="http://www.w3.org/2000/svg" width="${width}" height="${height}" viewBox="0 0 ${width} ${height}">${body}</svg>`,
    width,
  }
}

// Roboto averages; good enough to keep names and topics inside their column.
function clip(value: string, width: number, size: number): string {
  const fits = Math.floor(width / (size * 0.53))
  return value.length > fits ? `${value.slice(0, Math.max(1, fits - 1)).trimEnd()}…` : value
}

const chunks = <T>(items: T[], size: number): T[][] =>
  Array.from({ length: Math.ceil(items.length / size) }, (_, index) => items.slice(index * size, (index + 1) * size))

const logoNode = (logo: PdfLogo): Content =>
  'svg' in logo ? { svg: logo.svg, fit: [18, 18] } : { image: 'logo', fit: [54, 18] }

const heading = (title: string, subtitle?: string): Content => ({
  stack: [{ text: title, style: 'heading' }, ...(subtitle ? [{ text: subtitle, style: 'subtitle' }] : [])],
  margin: [0, 0, 0, 8],
})

const th = (text: string, right = false): TableCell => ({
  text, bold: true, fontSize: 8, color: MUTED, alignment: right ? 'right' : 'left',
})
const td = (text: string | number, right = false, bold = false): TableCell => ({
  text: String(text), alignment: right ? 'right' : 'left', bold,
})

/** Thin rules between rows, a strong one below the head at `headLine`. */
function tableLayout(headLine = 1, padding = 3.6, totalLine = false): CustomTableLayout {
  const strong = (index: number, node: ContentTable) =>
    index === headLine || (totalLine && index === node.table.body.length - 1)
  return {
    hLineWidth: (index, node) => (index < headLine ? 0 : strong(index, node) ? 0.9 : 0.4),
    hLineColor: (index, node) => (strong(index, node) ? INK : LINE),
    vLineWidth: () => 0,
    paddingLeft: (index) => (index ? 5 : 0),
    paddingRight: () => 5,
    paddingTop: () => padding,
    paddingBottom: () => padding,
  }
}

export function buildAttendanceReportPdf(options: ReportPdfOptions): TDocumentDefinitions {
  const { report, previous, people, theme, labels, departments, today = new Date() } = options
  const brand = resolveBrand(theme.brandColor).light.color
  const items = report.services.items
  const { main: mainKey, second: secondKey } = reportParts(people)
  const main = report[mainKey]
  const mainBefore = comparable(previous, mainKey)
  const second = secondKey && report[secondKey].people.length ? report[secondKey] : null
  const mainLabel = labels[mainKey]
  const title = `Anwesenheit ${periodTitle(report.period, today)}`

  const departmentName = (id: number | null) => departments.find((entry) => entry.id === id)?.name ?? ''
  const departmentIds = [...new Set(items.map((service) => service.department))]
  const scope = departmentIds.length === 1 ? departmentName(departmentIds[0]!) : ''
  const topic = (service: AttendanceReportService) => (service.restricted ? HIDDEN_SERVICE : serviceTopic(service))
  const place = (service: AttendanceReportService) => (service.restricted ? '' : service.place)

  const bar = (rate: number | null, width: number): TableCell =>
    rate === null
      ? ''
      : {
          ...svg(
            width, 8,
            `<rect y="1.5" width="${width}" height="5" rx="2.5" fill="#eef1f5"/>` +
              `<rect y="1.5" width="${Math.max(3, (width * rate) / 100)}" height="5" rx="2.5" fill="${brand}"/>`,
          ),
          margin: [0, 2, 0, 0],
        }

  // ── Overview ───────────────────────────────────────────────────────────────

  function keyFigures(): Content {
    const figures: [string, string, string][] = [
      [formatRate(main.summary.rate), 'Teilnahmequote', mainBefore ? compareRates(main.summary.rate, mainBefore.summary.rate) : ''],
      [
        formatNumber(report.services.count), 'Dienste',
        mainBefore && previous ? comparison(report.services.count, previous.services.count) : '',
      ],
      [
        formatNumber(report.services.hours), 'Stunden Dienstzeit',
        mainBefore && previous ? comparison(report.services.hours, previous.services.hours) : '',
      ],
      [
        formatNumber(main.summary.people), mainLabel,
        mainBefore ? comparison(main.summary.people, mainBefore.summary.people) : '',
      ],
    ]
    if (second) {
      figures.push([formatNumber(second.summary.people), labels.staff, `Teilnahmequote ${formatRate(second.summary.rate)}`])
    }
    return {
      columns: figures.map(([value, label, hint], index) => ({
        stack: [
          { text: value, fontSize: 24, bold: true, color: index ? INK : brand },
          { text: label, fontSize: 9.5, bold: true, margin: [0, 1, 0, 1] },
          { text: hint, fontSize: 8, color: MUTED },
        ],
      })),
      columnGap: 12,
      margin: [0, 0, 0, 22],
    }
  }

  function monthChart(): Content {
    const height = 185
    const left = 30
    const top = 14
    const plot = height - top - 18
    const slot = (PORTRAIT_WIDTH - left) / main.months.length
    const paired = Boolean(mainBefore)
    const width = Math.min(paired ? 12 : 20, slot * (paired ? 0.36 : 0.6))
    // Every month has a name as long as it fits, otherwise only the quarters.
    const step = slot >= 26 ? 1 : slot >= 13 ? 3 : 6
    const bars = (rate: number | null, x: number, color: string) =>
      rate === null
        ? ''
        : `<rect x="${x}" y="${top + plot * (1 - rate / 100)}" width="${width}" height="${Math.max(1, (plot * rate) / 100)}" rx="1.5" fill="${color}"/>`
    const body: string[] = []
    for (const tick of [0, 25, 50, 75, 100]) {
      const y = top + plot * (1 - tick / 100)
      body.push(
        `<line x1="${left}" x2="${PORTRAIT_WIDTH}" y1="${y}" y2="${y}" stroke="${tick ? LINE : '#a9b4c2'}" stroke-width="0.6"/>`,
        svgText(left - 6, y + 2.5, `${tick} %`, { size: 7, color: MUTED, anchor: 'end' }),
      )
    }
    main.months.forEach((month, index) => {
      const center = left + slot * (index + 0.5)
      const x = paired ? center + 0.75 : center - width / 2
      if (paired) body.push(bars(mainBefore?.months[index]?.rate ?? null, center - width - 0.75, PREVIOUS))
      body.push(bars(month.rate, x, brand))
      if (month.rate !== null && width >= 9) {
        body.push(svgText(x + width / 2, top + plot * (1 - month.rate / 100) - 3.5, Math.round(month.rate), { size: 7.5, bold: true, anchor: 'middle' }))
      }
      if (index % step === 0) {
        body.push(svgText(center, height - 5, formatMonth(month.month), { size: step === 1 && slot < 34 ? 7 : 8, color: MUTED, anchor: 'middle' }))
      }
    })
    return svg(PORTRAIT_WIDTH, height, body.join(''))
  }

  const legendEntry = (color: string, label: string): Column[] => [
    { width: 9, svg: `<svg width="8" height="8"><rect width="8" height="8" rx="2" fill="${color}"/></svg>`, margin: [0, 2, 0, 0] },
    { width: 'auto', text: label, fontSize: 8, color: MUTED, margin: [0, 0, 12, 0] },
  ]

  /** All entries as one bar; the numbers stand below so that nothing depends on colour. */
  function entryStrip(): Content[] {
    const { present, excused, absent, recorded } = main.summary
    const parts = ([['A', present], ['E', excused], ['F', absent]] as [EntryState, number][]).filter(([, count]) => count)
    const width = PORTRAIT_WIDTH - 2 * (parts.length - 1)
    let x = 0
    const body = parts.map(([state, count]) => {
      const part = (width * count) / recorded
      const rect = `<rect x="${x}" y="0" width="${part}" height="12" rx="2" fill="${STRIP_COLORS[state]}"/>`
      x += part + 2
      return rect
    })
    return [
      svg(PORTRAIT_WIDTH, 16, body.join('')),
      {
        columns: parts.flatMap(([state, count]) =>
          legendEntry(STRIP_COLORS[state], `${formatNumber(count)} ${ENTRY_LABELS[state]} (${formatRate((100 * count) / recorded)})`)),
        columnGap: 3,
      },
    ]
  }

  function breakdownTable(label: string, rows: AttendanceBreakdown[], fallback: string): Content {
    return {
      table: {
        headerRows: 1,
        widths: ['*', 34, 58],
        body: [
          [th(label), th('Quote', true), ''],
          ...rows.map((row) => [td(row.name || fallback), td(formatRate(row.rate), true, true), bar(row.rate, 56)]),
        ],
      },
      layout: tableLayout(),
    }
  }

  function placesTable(): Content {
    // A place that only hidden services used would give them away.
    const places = servicesPerPlace(items.filter((service) => !service.restricted))
    return {
      table: {
        headerRows: 1,
        widths: ['*', 36, 38, 32, 42],
        body: [
          [th('Ort'), th('Dienste', true), th('Stunden', true), th('Quote', true), ''],
          ...main.places.filter((row) => places.has(row.name)).map((row) => [
            td(row.name || 'Ohne Ort'),
            td(places.get(row.name)!.count, true),
            td(formatNumber(places.get(row.name)!.hours), true),
            td(formatRate(row.rate), true, true),
            bar(row.rate, 40),
          ]),
        ],
      },
      layout: tableLayout(),
    }
  }

  function overview(): Content[] {
    const scopeText = [scope, options.group ?? (mainKey === 'members' ? 'alle Gruppen' : '')].filter(Boolean).join(', ')
    const range = `${formatDay(report.period.date_from)} bis ${formatDay(report.period.date_to)}`
    const compared = mainBefore ? ', verglichen mit demselben Zeitraum im Vorjahr' : ''
    const comparisons: Content[] = []
    if (main.departments.length > 1) {
      comparisons.push({ stack: [heading('Abteilungen'), breakdownTable('Abteilung', main.departments, 'Ohne Abteilung')], margin: [0, 0, 0, 14] })
    }
    if (main.groups.length) {
      comparisons.push({ stack: [heading('Gruppen'), breakdownTable('Gruppe', main.groups, 'Ohne Gruppe')] })
    }
    return [
      { text: title, fontSize: title.length > 24 ? 21 : 28, bold: true, margin: [0, 2, 0, 2] },
      { text: `${scopeText ? `${scopeText}. ` : ''}${range}${compared}.`, fontSize: 10, color: MUTED, margin: [0, 0, 0, 18] },
      keyFigures(),
      heading(
        'Teilnahme je Monat',
        `${mainLabel}${second ? ` ohne ${labels.staff}` : ''}, Anteil „anwesend“ an allen erfassten Einträgen in Prozent`,
      ),
      ...(mainBefore
        ? [{ columns: [...legendEntry(brand, 'Dieser Zeitraum'), ...legendEntry(PREVIOUS, 'Vorjahr')], columnGap: 3, margin: [0, 0, 0, 6] } as Content]
        : []),
      monthChart(),
      { stack: [heading(`Alle Einträge: ${mainLabel}`), ...entryStrip()], margin: [0, 18, 0, 0], unbreakable: true },
      {
        columns: [
          { width: comparisons.length ? 300 : '*', stack: [heading('Wo die Dienste stattfanden'), placesTable()] },
          ...(comparisons.length ? [{ width: '*', stack: comparisons }] : []),
        ],
        columnGap: 26,
        margin: [0, 18, 0, 0],
      },
    ]
  }

  // ── People ─────────────────────────────────────────────────────────────────

  function peopleTable(group: AttendanceReportGroup, before: AttendanceReportGroup | null, label: string, subtitle: string): Content {
    const rates = new Map(before?.people.map((person) => [person.id, person.rate]))
    const withGroups = group.people.some((person) => person.groups.length)
    // Title and column heads are both table heads, so every further page repeats them.
    const columns: { width: number | '*'; head: string; right?: boolean; cell: (p: AttendanceReportPerson) => TableCell; total: TableCell }[] = [
      { width: '*', head: 'Name', cell: (p) => td(p.list_name, false, true), total: td('Gesamt', false, true) },
      ...(withGroups
        ? [{ width: 60, head: 'Gruppe', cell: (p: AttendanceReportPerson) => td(p.groups.join(', ')), total: '' }]
        : []),
      { width: 40, head: '', cell: (p) => bar(p.rate, 38), total: bar(group.summary.rate, 38) },
      { width: 30, head: 'Quote', right: true, cell: (p) => td(formatRate(p.rate), true, true), total: td(formatRate(group.summary.rate), true, true) },
      ...(before
        ? [{
            width: 34, head: 'Vorjahr', right: true,
            cell: (p: AttendanceReportPerson) => ({ text: formatRate(rates.get(p.id) ?? null), alignment: 'right' as const, color: MUTED }),
            total: { text: formatRate(before.summary.rate), alignment: 'right' as const, color: MUTED },
          }]
        : []),
      {
        width: 58, head: 'Anwesend', right: true,
        cell: (p) => td(`${p.present} / ${p.recorded}`, true),
        total: td(`${formatNumber(group.summary.present)} / ${formatNumber(group.summary.recorded)}`, true, true),
      },
      { width: 50, head: 'Entschuldigt', right: true, cell: (p) => td(p.excused, true), total: td(formatNumber(group.summary.excused), true, true) },
      { width: 34, head: 'Gefehlt', right: true, cell: (p) => td(p.absent, true), total: td(formatNumber(group.summary.absent), true, true) },
      { width: 38, head: 'Stunden', right: true, cell: (p) => td(formatNumber(p.hours), true), total: td(formatNumber(group.summary.hours), true, true) },
    ]
    return {
      table: {
        headerRows: 2,
        dontBreakRows: true,
        // A head alone at the bottom of a page helps nobody.
        keepWithHeaderRows: 2,
        widths: columns.map((column) => column.width),
        body: [
          [{ ...(heading(label, subtitle) as object), colSpan: columns.length }, ...Array(columns.length - 1).fill('')] as TableCell[],
          columns.map((column) => th(column.head, column.right)),
          ...group.people.map((person) => columns.map((column) => column.cell(person))),
          columns.map((column) => column.total),
        ],
      },
      layout: tableLayout(2, 3.2, true),
    }
  }

  function peopleSection(): Content[] {
    const tables = [peopleTable(main, mainBefore, mainLabel, 'Sortiert nach Namen. Stunden zählen nur bei Anwesenheit.')]
    if (second) {
      tables.push({
        stack: [peopleTable(second, comparable(previous, 'staff'), labels.staff, `Eigene Auswertung, zählt nicht zur Quote: ${labels.members}.`)],
        // A small team stays together; a large one may break like the members do.
        unbreakable: second.people.length <= 25,
        margin: [0, 20, 0, 0],
      })
    }
    return tables
  }

  // ── Who was there when ─────────────────────────────────────────────────────

  type MatrixLine =
    | { kind: 'person'; person: AttendanceReportPerson; staff: boolean }
    | { kind: 'head'; text: string }
    | { kind: 'sum'; text: string; group: AttendanceReportGroup }

  function matrixLines(matrix: MatrixDepartment): MatrixLine[] {
    const lines: MatrixLine[] = []
    const add = (persons: AttendanceReportPerson[], key: 'members' | 'staff') => {
      if (!persons.length) return
      lines.push(...persons.map((person): MatrixLine => ({ kind: 'person', person, staff: key === 'staff' })))
      lines.push({ kind: 'sum', text: `${labels[key]} anwesend`, group: report[key] })
    }
    add(matrix.members, 'members')
    if (matrix.members.length && matrix.staff.length) lines.push({ kind: 'head', text: labels.staff })
    add(matrix.staff, 'staff')
    return lines
  }

  /** Even sheets instead of one full and one nearly empty; a head never ends a sheet. */
  function matrixSheets(lines: MatrixLine[]): MatrixLine[][] {
    const sheets = chunks(lines, Math.ceil(lines.length / Math.ceil(lines.length / MATRIX_LINES)))
    sheets.forEach((sheet, index) => {
      const next = sheets[index + 1]
      if (next && sheet[sheet.length - 1]?.kind === 'head') next.unshift(sheet.pop()!)
    })
    return sheets
  }

  function matrixPeriods(columns: number[]): number[][] {
    if (columns.length <= MATRIX_COLUMNS_UNSPLIT) return [columns]
    const halves = new Map<string, number[]>()
    for (const index of columns) {
      const start = items[index]!.start
      const key = `${start.slice(0, 4)}-${Number(start.slice(5, 7)) <= 6 ? 1 : 2}`
      halves.set(key, [...(halves.get(key) ?? []), index])
    }
    return [...halves.values()].flatMap((half) => chunks(half, MATRIX_COLUMNS))
  }

  function matrixSvg(columns: number[], lines: MatrixLine[]): Content {
    const left = 118
    const right = 34
    const top = 118
    const row = 13.6
    const column = Math.min(27, (LANDSCAPE_WIDTH - left - right) / columns.length)
    const height = top + lines.length * row + 4
    const center = (position: number) => left + column * (position + 0.5)
    const body: string[] = []

    let month = ''
    columns.forEach((index, position) => {
      const service = items[index]!
      const key = service.start.slice(0, 7)
      if (key !== month) {
        const x = left + position * column
        const inMonth = columns.filter((other) => items[other]!.start.startsWith(key)).length
        if (inMonth * column >= 24) body.push(svgText(x + 3, 9, formatMonth(key), { size: 8.5, bold: true }))
        if (position) body.push(`<line x1="${x}" x2="${x}" y1="0" y2="${height}" stroke="${PREVIOUS}" stroke-width="0.7"/>`)
        month = key
      }
      body.push(
        svgText(0, 0, clip(topic(service), 86, 7.2), { size: 7.2, color: MUTED, transform: `translate(${center(position) + 2.5} ${top - 17}) rotate(-90)` }),
        svgText(center(position), top - 5, `${service.start.slice(8, 10)}.`, { size: column < 18 ? 7 : 8, bold: true, anchor: 'middle' }),
      )
    })
    body.push(svgText(LANDSCAPE_WIDTH, top - 5, 'Quote', { size: 7.5, color: MUTED, anchor: 'end' }))

    lines.forEach((line, lineIndex) => {
      const y = top + lineIndex * row
      const middle = y + row / 2
      if (line.kind === 'head') {
        body.push(svgText(3, middle + 4, line.text, { size: 9.5, bold: true, color: brand }))
        return
      }
      if (line.kind === 'sum') {
        body.push(
          `<line x1="0" x2="${LANDSCAPE_WIDTH}" y1="${y}" y2="${y}" stroke="${INK}" stroke-width="0.8"/>`,
          svgText(3, middle + 3, clip(line.text, left - 6, 8.5), { size: 8.5, bold: true }),
          ...columns.map((index, position) =>
            line.group.services[index]!.recorded
              ? svgText(center(position), middle + 3, line.group.services[index]!.present, { size: 8.5, bold: true, anchor: 'middle' })
              : ''),
        )
        return
      }
      if (lineIndex % 2 === 0) body.push(`<rect x="0" y="${y}" width="${LANDSCAPE_WIDTH}" height="${row}" fill="${STRIPE}"/>`)
      body.push(svgText(3, middle + 3, clip(line.person.list_name, left - 6, 8.5), { size: 8.5 }))
      let present = 0
      let recorded = 0
      columns.forEach((index, position) => {
        const state = entryState(line.person, index)
        if (!state) return
        recorded += 1
        const x = center(position)
        if (state === 'A') {
          present += 1
          body.push(`<circle cx="${x}" cy="${middle}" r="3.4" fill="${PRESENT}"/>`)
          return
        }
        if (state === 'F') body.push(`<rect x="${x - 5}" y="${middle - 5}" width="10" height="10" rx="2" fill="${ABSENT_SOFT}"/>`)
        body.push(svgText(x, middle + 2.8, state, { size: 8, bold: true, color: STATE_COLORS[state], anchor: 'middle' }))
      })
      body.push(svgText(LANDSCAPE_WIDTH - 2, middle + 3, formatRate(recorded ? (100 * present) / recorded : null), { size: 8.5, bold: true, anchor: 'end' }))
    })
    return svg(LANDSCAPE_WIDTH, height, body.join(''))
  }

  const matrixKey: Content = {
    svg:
      '<svg xmlns="http://www.w3.org/2000/svg" width="270" height="12">' +
      `<circle cx="5" cy="6" r="3.4" fill="${PRESENT}"/>${svgText(13, 9, 'anwesend', { color: MUTED })}` +
      `${svgText(66, 9, 'E', { bold: true, color: EXCUSED })}${svgText(76, 9, 'entschuldigt', { color: MUTED })}` +
      `<rect x="136" y="1" width="10" height="10" rx="2" fill="${ABSENT_SOFT}"/>${svgText(141, 8.8, 'F', { bold: true, color: ABSENT, anchor: 'middle' })}` +
      `${svgText(151, 9, 'gefehlt', { color: MUTED })}${svgText(192, 9, 'leer: kein Eintrag', { color: MUTED })}</svg>`,
    width: 270,
    margin: [0, 3, 0, 0],
  }

  /** Which part of the names a sheet shows, so that the right one is found when leafing through. */
  function sheetHint(lines: MatrixLine[], index: number, total: number): string {
    if (total === 1) return ''
    const persons = lines.filter((line) => line.kind === 'person')
    const members = persons.filter((line) => !line.staff)
    const listed = members.length ? members : persons
    const surname = (line: (typeof persons)[number] | undefined) => line?.person.list_name.split(',')[0] ?? ''
    const names = listed.length ? `${surname(listed[0])} bis ${surname(listed[listed.length - 1])}` : ''
    const extra = members.length && members.length < persons.length ? ` und ${labels.staff}` : ''
    return `${names ? `${names}${extra}, ` : ''}Blatt ${index + 1} von ${total}`
  }

  /** One element per page. */
  function matrixPages(): Content[][] {
    const matrices = matrixDepartments(report, people)
    return matrices.flatMap((matrix) =>
      matrixPeriods(matrix.columns).flatMap((columns) => {
        const first = items[columns[0]!]!.start.slice(0, 7)
        const last = items[columns[columns.length - 1]!]!.start.slice(0, 7)
        const range = first === last ? formatMonth(first, 'long') : `${formatMonth(first, 'long')} bis ${formatMonth(last, 'long')}`
        const name = matrices.length > 1 ? `${departmentName(matrix.id) || 'Ohne Abteilung'}, ` : ''
        const sheets = matrixSheets(matrixLines(matrix))
        return sheets.map((lines, index): Content[] => [
          {
            columns: [
              {
                width: '*',
                text: [
                  { text: `Wer war wann da: ${name}${range}`, style: 'heading' },
                  { text: `   ${sheetHint(lines, index, sheets.length)}`, fontSize: 8.5, color: MUTED },
                ],
              },
              matrixKey,
            ],
            margin: [0, 0, 0, 10],
          },
          matrixSvg(columns, lines),
        ])
      }),
    )
  }

  // ── Services ───────────────────────────────────────────────────────────────

  function servicesSection(): Content[] {
    const attended = (group: AttendanceReportGroup, index: number) => {
      const counts = group.services[index]!
      return counts.recorded ? `${counts.present} von ${counts.recorded}` : '–'
    }
    return [
      heading('Dienste', 'Alle Dienste im Zeitraum mit Ort, Dauer und Teilnahme'),
      {
        table: {
          headerRows: 1,
          dontBreakRows: true,
          widths: [68, '*', 96, 34, 46, 30, ...(second ? [46] : [])],
          body: [
            [
              th('Datum'), th('Thema'), th('Ort'), th('Stunden', true), th(mainLabel, true), th('Quote', true),
              ...(second ? [th(labels.staff, true)] : []),
            ],
            ...items.map((service, index) => {
              const counts = main.services[index]!
              return [
                td(serviceDay(service)),
                td(topic(service), false, true),
                td(place(service)),
                td(formatNumber(service.hours), true),
                td(attended(main, index), true),
                td(formatRate(counts.recorded ? (100 * counts.present) / counts.recorded : null), true, true),
                ...(second ? [td(attended(second, index), true)] : []),
              ]
            }),
          ],
        },
        layout: tableLayout(1, 2.3),
        fontSize: 8.5,
      },
    ]
  }

  // ── One sheet per person ───────────────────────────────────────────────────

  function record(person: AttendanceReportPerson): Content[] {
    const entries = items.flatMap((service, index) => {
      const state = entryState(person, index)
      return state ? [{ service, state }] : []
    })
    // Names of every department the person has entries in, not of all in the evaluation.
    const where = [...new Set(entries.map(({ service }) => departmentName(service.department)))].filter(Boolean)
    const about = [...where, ...person.groups].join(', ')
    const column = (part: typeof entries): Content => ({
      table: {
        headerRows: 1,
        dontBreakRows: true,
        widths: [50, '*', 56],
        body: [
          [th('Datum'), th('Thema und Ort'), th('Status')],
          ...part.map(({ service, state }): TableCell[] => [
            td(formatDay(service.start)),
            { stack: [{ text: topic(service), bold: true }, ...(place(service) ? [{ text: place(service), color: MUTED, fontSize: 7.5 }] : [])] },
            { text: ENTRY_LABELS[state], color: STATE_COLORS[state], bold: state !== 'A' },
          ]),
        ],
      },
      layout: tableLayout(1, 1.9),
      fontSize: 8.5,
    })
    // Two columns side by side per page, so that long periods simply continue on the next one.
    const pages = chunks(entries, 44)
    const figures: [string, string, string][] = [
      [formatRate(person.rate), 'Teilnahmequote', brand],
      [`${person.present} von ${person.recorded}`, 'Dienste anwesend', INK],
      [formatNumber(person.hours), 'Stunden', INK],
    ]
    return [
      { text: person.full_name, fontSize: 24, bold: true, margin: [0, 2, 0, 2] },
      { text: `Teilnahmenachweis ${periodTitle(report.period, today)}${about ? `. ${about}` : ''}.`, fontSize: 10, color: MUTED, margin: [0, 0, 0, 14] },
      {
        columns: figures.map(([value, label, color]) => ({
          stack: [{ text: value, fontSize: 20, bold: true, color }, { text: label, fontSize: 9, bold: true }],
        })),
        margin: [0, 0, 0, 16],
      },
      ...pages.map((page, index): Content => {
        const half = Math.ceil(page.length / 2)
        return {
          columns: [column(page.slice(0, half)), page.length > 1 ? column(page.slice(half)) : { text: '' }],
          columnGap: 22,
          ...(index ? { pageBreak: 'before' as const } : {}),
        }
      }),
      {
        columns: ['Ort, Datum', 'Unterschrift'].map((text) => ({
          stack: [
            { canvas: [{ type: 'line' as const, x1: 0, y1: 0, x2: 220, y2: 0, lineWidth: 0.6, lineColor: MUTED }] },
            { text, fontSize: 8, color: MUTED, margin: [0, 3, 0, 0] as [number, number, number, number] },
          ],
        })),
        margin: [0, 34, 0, 0],
        unbreakable: true,
      },
    ]
  }

  // ── Document ───────────────────────────────────────────────────────────────

  const pages: { orientation: 'portrait' | 'landscape'; content: Content[] }[] = []
  const add = (content: Content[], orientation: 'portrait' | 'landscape' = 'portrait') => pages.push({ orientation, content })
  if (options.person) add(record(options.person))
  else {
    const wanted = new Set(options.sections)
    if (wanted.has('overview')) add(overview())
    if (wanted.has('people')) add(peopleSection())
    if (wanted.has('matrix')) matrixPages().forEach((page) => add(page, 'landscape'))
    if (wanted.has('services')) add(servicesSection())
    if (wanted.has('records')) main.people.forEach((person) => add(record(person)))
  }

  const documentTitle = options.person ? `Teilnahmenachweis ${options.person.full_name}` : title
  const headerText = [title, scope].filter(Boolean).join(', ')
  return {
    pageSize: 'A4',
    pageOrientation: pages[0]?.orientation ?? 'portrait',
    pageMargins: [40, 58, 40, 44],
    language: 'de',
    info: { title: documentTitle, author: theme.orgName },
    images: theme.logo && 'image' in theme.logo ? { logo: theme.logo.image } : {},
    header: (page) => ({
      margin: [40, 22, 40, 0],
      columns: [
        ...(theme.logo
          ? [{ width: 'auto', stack: [logoNode(theme.logo)] }]
          : []),
        { text: theme.orgName, bold: true, fontSize: 9.5, margin: [6, 4, 0, 0] },
        { text: page > 1 ? headerText : '', alignment: 'right', fontSize: 8.5, color: MUTED, margin: [0, 5, 0, 0] },
      ],
    }),
    footer: (page, count) => ({
      margin: [40, 12, 40, 0],
      fontSize: 7.5,
      color: MUTED,
      columns: [
        {
          width: '*',
          text: `Erstellt am ${today.toLocaleDateString('de-DE', { day: '2-digit', month: '2-digit', year: 'numeric' })} mit JF-Manager. Enthält personenbezogene Daten, bitte vertraulich behandeln.`,
        },
        { width: 70, text: `Seite ${page} von ${count}`, alignment: 'right' },
      ],
    }),
    defaultStyle: { font: 'Roboto', fontSize: 9, color: INK, lineHeight: 1.1 },
    styles: {
      heading: { fontSize: 13, bold: true },
      subtitle: { fontSize: 8.5, color: MUTED, margin: [0, 1, 0, 0] },
    },
    content: pages.map((page, index) => ({
      stack: page.content,
      ...(index ? { pageBreak: 'before' as const, pageOrientation: page.orientation } : {}),
    })),
  }
}
