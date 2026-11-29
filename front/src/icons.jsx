// One drawn icon set (24 px grid, 1.75 stroke, round joins) in place of emoji and Unicode glyphs, which render
// differently on every phone. Paths follow Lucide (ISC licence). Decorative by default: the button carries the name.
const I = (paths, { fill = false } = {}) => function Icon({ size = 20, className = '', ...rest }) {
  return (
    <svg className={`ico ${className}`} viewBox="0 0 24 24" width={size} height={size} aria-hidden="true" focusable="false"
      fill={fill ? 'currentColor' : 'none'} stroke={fill ? 'none' : 'currentColor'} strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round" {...rest}>
      {paths}
    </svg>
  )
}

export const Mic = I(<><rect x="9" y="2" width="6" height="12" rx="3" /><path d="M19 10v2a7 7 0 0 1-14 0v-2" /><path d="M12 19v3" /></>)
export const Stop = I(<rect x="6" y="6" width="12" height="12" rx="2.5" />, { fill: true })
export const ArrowUp = I(<><path d="M12 19V5" /><path d="m5 12 7-7 7 7" /></>)
export const Talk = I(<><path d="M2 10v3" /><path d="M6 6v11" /><path d="M10 3v18" /><path d="M14 8v7" /><path d="M18 5v13" /><path d="M22 10v3" /></>)
const speaker = <path d="M11 4.7a.7.7 0 0 0-1.2-.5L6.4 7.6A1.4 1.4 0 0 1 5.4 8H3a1 1 0 0 0-1 1v6a1 1 0 0 0 1 1h2.4a1.4 1.4 0 0 1 1 .4l3.4 3.4a.7.7 0 0 0 1.2-.5z" />
export const Speaker = I(<>{speaker}<path d="M16 9a5 5 0 0 1 0 6" /><path d="M19.4 18.4a9 9 0 0 0 0-12.8" /></>)
export const SpeakerOff = I(<>{speaker}<path d="m22 9-6 6" /><path d="m16 9 6 6" /></>)
export const Close = I(<><path d="M18 6 6 18" /><path d="m6 6 12 12" /></>)
export const ThumbUp = I(<><path d="M7 10v12" /><path d="M15 5.9 14 10h5.8a2 2 0 0 1 1.9 2.6l-2.3 8a2 2 0 0 1-1.9 1.4H4a2 2 0 0 1-2-2v-8a2 2 0 0 1 2-2h2.8a2 2 0 0 0 1.8-1.1L12 2a3.1 3.1 0 0 1 3 3.9Z" /></>)
export const ThumbDown = I(<><path d="M17 14V2" /><path d="M9 18.1 10 14H4.2a2 2 0 0 1-1.9-2.6l2.3-8A2 2 0 0 1 6.5 2H20a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2h-2.8a2 2 0 0 0-1.8 1.1L12 22a3.1 3.1 0 0 1-3-3.9Z" /></>)
export const Pin = I(<><path d="M20 10c0 5-5.5 10.2-7.4 11.8a1 1 0 0 1-1.2 0C9.5 20.2 4 15 4 10a8 8 0 0 1 16 0" /><circle cx="12" cy="10" r="3" /></>)
export const Plot = I(<><path d="m12 8 6-3-6-3v10" /><path d="m8 12-5.5 3.1a1 1 0 0 0 0 1.8l8.5 4.8a2 2 0 0 0 2 0l8.5-4.8a1 1 0 0 0 0-1.8L16 12" /><path d="m6.5 12.9 11 6.3" /><path d="M17.5 12.9 6.5 19.2" /></>)
export const File = I(<><path d="M15 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7Z" /><path d="M14 2v4a2 2 0 0 0 2 2h4" /><path d="M16 13H8" /><path d="M16 17H8" /><path d="M10 9H8" /></>)
export const Star = I(<path d="M12 2.5 14.9 8.4l6.6.9-4.8 4.6 1.1 6.6L12 17.4l-5.9 3.1 1.1-6.6-4.8-4.6 6.6-.9z" />)
export const StarFilled = I(<path d="M12 2.5 14.9 8.4l6.6.9-4.8 4.6 1.1 6.6L12 17.4l-5.9 3.1 1.1-6.6-4.8-4.6 6.6-.9z" />, { fill: true })
export const User = I(<><circle cx="12" cy="8" r="4" /><path d="M4 21c0-4.4 3.6-7 8-7s8 2.6 8 7" /></>)
export const Back = I(<path d="m15 18-6-6 6-6" />)
export const Check = I(<path d="M20 6 9 17l-5-5" />)
export const Steps = I(<><path d="m3 17 2 2 4-4" /><path d="m3 7 2 2 4-4" /><path d="M13 6h8" /><path d="M13 12h8" /><path d="M13 18h8" /></>)
export const Chat = I(<path d="M7.9 20A9 9 0 1 0 4 16.1L2 22Z" />)
export const MapIcon = I(<><path d="M14.1 4.6a2 2 0 0 0-1.8 0l-3.6 1.8a2 2 0 0 1-1.8 0L3.4 4.6A1 1 0 0 0 2 5.5v12.8a1 1 0 0 0 .6.9l4.2 2.1a2 2 0 0 0 1.8 0l3.6-1.8a2 2 0 0 1 1.8 0l3.5 1.8a1 1 0 0 0 1.5-.9V7.7a1 1 0 0 0-.6-.9z" /><path d="M15 5.8v15" /><path d="M9 3.2v15" /></>)
export const Pencil = I(<><path d="M21.2 6.8a2.8 2.8 0 0 0-4-4L3.8 16.2a2 2 0 0 0-.5.8l-1.3 4.4a.5.5 0 0 0 .6.6l4.4-1.3a2 2 0 0 0 .8-.5z" /></>)
export const Bell = I(<><path d="M10.3 21a2 2 0 0 0 3.4 0" /><path d="M3.3 15.3A1 1 0 0 0 4 17h16a1 1 0 0 0 .7-1.7C19.4 14 18 12.5 18 8A6 6 0 0 0 6 8c0 4.5-1.4 6-2.7 7.3" /></>)
export const Phone = I(<><rect x="5" y="2" width="14" height="20" rx="2" /><path d="M12 18h.01" /></>)
export const Arrow = I(<><path d="M5 12h14" /><path d="m12 5 7 7-7 7" /></>)
