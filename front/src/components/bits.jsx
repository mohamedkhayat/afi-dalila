// Small pieces every panel and card of Dalila shares, on top of the shadcn primitives.
import { cn } from '@/lib/utils'
import { ChevronDown } from 'lucide-react'
import { TriangleAlert } from 'lucide-react'

/** A bordered card in the conversation or a panel: an optional head (icon, title, extra) and its content. */
export function CardBox({ icon: Icon, title, extra, children, className, as: Tag = 'section', ...rest }) {
  return (
    <Tag className={cn('animate-rise overflow-hidden rounded-xl border bg-card text-card-foreground', className)} {...rest}>
      {title && (
        <header className="flex flex-wrap items-center gap-x-2 gap-y-0.5 border-b bg-muted/40 px-3.5 py-2.5">
          {Icon && <Icon className="size-4 shrink-0 text-primary dark:text-accent-foreground" aria-hidden />}
          <b className="text-[13.5px] font-semibold">{title}</b>
          {extra}
        </header>
      )}
      {children}
    </Tag>
  )
}

/** A section of a side panel: a title with its count, an optional control on the end side. */
export function Block({ title, count, action, children, className }) {
  return (
    <section className={cn('space-y-3', className)}>
      <div className="flex min-h-8 items-center gap-2">
        <h3 className="text-[15px] font-semibold">{title}</h3>
        {count != null && <span className="num rounded-full bg-muted px-2 py-0.5 text-xs font-medium text-muted-foreground">{count}</span>}
        {action && <div className="ms-auto">{action}</div>}
      </div>
      {children}
    </section>
  )
}

/** A folded section (native <details>, so it works without script and keeps its own keyboard behaviour). */
export function Fold({ title, count, icon: Icon, children, className, summaryClassName, defaultOpen }) {
  return (
    <details className={cn('group/fold', className)} open={defaultOpen}>
      <summary className={cn('flex min-h-10 items-center gap-2 rounded-md text-[15px] font-semibold outline-none hover:text-primary focus-visible:ring-2 focus-visible:ring-ring/50 dark:hover:text-accent-foreground', summaryClassName)}>
        {Icon && <Icon className="size-4 shrink-0" aria-hidden />}
        <span className="min-w-0">{title}</span>
        {count != null && <span className="num rounded-full bg-muted px-2 py-0.5 text-xs font-medium text-muted-foreground">{count}</span>}
        <ChevronDown className="ms-auto size-4 shrink-0 text-muted-foreground transition-transform group-open/fold:rotate-180" aria-hidden />
      </summary>
      <div className="pt-2">{children}</div>
    </details>
  )
}

/** Label / value pairs in two columns (figures in tabular digits, aligned on the end edge). */
export function Facts({ items, className }) {
  return (
    <dl className={cn('grid grid-cols-[auto_1fr] gap-x-4 gap-y-1.5 text-sm', className)}>
      {items.filter(Boolean).map(([k, v, strong], i) => (
        <div key={i} className="contents">
          <dt className="text-muted-foreground">{k}</dt>
          <dd className={cn('num text-end', strong && 'font-semibold')} dir="auto">{v}</dd>
        </div>
      ))}
    </dl>
  )
}

/** A soft notice: never a raw error. */
export function Soft({ children, tone = 'warn', className, ...rest }) {
  return (
    <div className={cn('flex items-start gap-2.5 rounded-lg border px-3 py-2.5 text-sm',
      tone === 'warn' ? 'border-action/30 bg-action-tint text-foreground' : 'border-border bg-muted/60', className)} {...rest}>
      {tone === 'warn' && <TriangleAlert className="mt-0.5 size-4 shrink-0 text-action-fg" aria-hidden />}
      <div className="min-w-0 flex-1 space-y-1">{children}</div>
    </div>
  )
}

/** A native select drawn like a shadcn input (keeps empty values and the phone's own picker). */
export function NativeSelect({ className, children, ...rest }) {
  return (
    <select className={cn('h-9 w-full min-w-0 rounded-md border border-input bg-card px-2.5 text-sm shadow-xs outline-none transition-[color,box-shadow] focus-visible:border-ring focus-visible:ring-[3px] focus-visible:ring-ring/50', className)} {...rest}>
      {children}
    </select>
  )
}

const TONE = {
  ok: 'border-ok/30 bg-ok-tint text-ok',
  warn: 'border-action/35 bg-action-tint text-action-fg',
  off: 'border-border bg-muted text-muted-foreground',
  info: 'border-primary/25 bg-accent text-accent-foreground',
}
/** A state pill: ok (green), warn (orange), off (grey), info (navy). */
export function Pill({ tone = 'off', className, children }) {
  return <span className={cn('inline-flex h-5 items-center gap-1 whitespace-nowrap rounded-full border px-2 text-[11.5px] font-medium leading-none', TONE[tone] || TONE.off, className)}>{children}</span>
}

export const LOT_DOT = { disponible: 'bg-lot-free', 'non disponible': 'bg-lot-taken', 'réservé': 'bg-lot-reserved', 'aux enchères': 'bg-lot-auction', 'attribué': 'bg-lot-taken' }
/** A lot status: its charte colour as a dot, then its name. */
export function LotStatus({ statut, label, className }) {
  return (
    <span className={cn('inline-flex items-center gap-1.5 text-[13px]', className)}>
      <span className={cn('size-2.5 shrink-0 rounded-full', LOT_DOT[statut] || 'bg-lot-taken')} aria-hidden />{label || statut}
    </span>
  )
}
