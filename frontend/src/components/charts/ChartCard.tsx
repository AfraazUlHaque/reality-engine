import { useState, type ReactNode } from 'react'
import { number } from '../../lib/format'
import { IconButton } from '../ui'

export interface Table {
  headers: string[]
  rows: Array<Array<string | number | null>>
}

export function DataTable({ headers, rows, maxHeight = 260 }: Table & { maxHeight?: number }) {
  return (
    <div className="overflow-auto" style={{ maxHeight }}>
      <table className="w-full border-collapse text-[12px]">
        <thead className="sticky top-0 bg-surface">
          <tr>
            {headers.map((h) => (
              <th key={h} className="border-b border-line-strong px-2.5 py-2 text-left font-mono text-[10.5px] font-medium tracking-[0.08em] text-ink-3 uppercase">
                {h}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, i) => (
            <tr key={i} className="border-b border-line transition-colors hover:bg-raised">
              {row.map((cell, j) => (
                <td key={j} className="px-2.5 py-1.5 align-top text-ink num">
                  {typeof cell === 'number' ? number(cell, 4) : (cell ?? 'n/a')}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

/** A chart with its title and a table twin of the same data. */
export function ChartCard({
  title,
  note,
  value,
  table,
  actions,
  children,
}: {
  title: string
  note?: string
  value?: ReactNode
  table?: Table
  actions?: ReactNode
  children: ReactNode
}) {
  const [asTable, setAsTable] = useState(false)
  return (
    <figure className="panel m-0 min-w-0 p-4">
      <figcaption className="mb-3 flex items-start justify-between gap-2">
        <div className="min-w-0">
          <div className="text-[13.5px] font-semibold tracking-[-0.01em] text-ink">{title}</div>
          {note && <div className="mt-0.5 text-[12px] text-ink-3">{note}</div>}
        </div>
        <div className="flex items-center gap-2">
          {value !== undefined && <div className="text-[17px] leading-none text-ink">{value}</div>}
          {actions}
          {table && (
            <IconButton
              label={asTable ? 'Show chart' : 'Show data table'}
              icon="table"
              side="left"
              active={asTable}
              className="size-7"
              onClick={() => setAsTable((v) => !v)}
            />
          )}
        </div>
      </figcaption>
      {asTable && table ? <DataTable {...table} /> : children}
    </figure>
  )
}
