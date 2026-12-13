import AfiImg from '@/AfiImg.jsx'

// AFI's banner: the logo on white (charte: never on a colour, never cropped), the page's title, then its controls.
export function Banner({ title, children }) {
  return (
    <header className="relative z-30 flex h-14 shrink-0 items-center gap-3 border-b bg-card px-3 sm:px-4">
      <a href="#/" className="flex h-10 shrink-0 items-center rounded-md bg-white px-1.5 ring-1 ring-border"><AfiImg src="logo.png" fallback="/logo.svg" alt="Agence Foncière Industrielle" className="h-8 w-auto" /></a>
      <h1 className="min-w-0 flex-1 truncate text-[15px] font-semibold text-primary sm:text-base dark:text-foreground">{title}</h1>
      <div className="flex shrink-0 items-center gap-1.5">{children}</div>
    </header>
  )
}
