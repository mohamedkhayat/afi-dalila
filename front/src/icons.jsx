// One drawn icon set (Lucide, ISC) in place of emoji and Unicode glyphs, which render differently on every phone.
// The names are Dalila's own, so a component reads « Plot » or « Talk », not Lucide's catalogue. Decorative by default:
// the button carries the name.
import { Star as LucideStar } from 'lucide-react'

export {
  Mic, Square as Stop, ArrowUp, AudioLines as Talk, Volume2 as Speaker, VolumeX as SpeakerOff, X as Close, ThumbsUp as ThumbUp,
  ThumbsDown as ThumbDown, MapPin as Pin, LandPlot as Plot, FileText as File, Star, User, ChevronLeft as Back, Check, ListChecks as Steps,
  MessageCircle as Chat, Map as MapIcon, SquarePen as Pencil, Bell, Smartphone as Phone, ArrowRight as Arrow, Search, Globe, Link,
  BookOpen as Book, LayoutDashboard as Dashboard, TriangleAlert as Alert, History, Database, CircleX as Reject, Users, Lightbulb as Bulb,
  CircleHelp as Help, SlidersHorizontal as Sliders, RefreshCw as Refresh, Phone as Call, ArrowUpRight, Languages, ShieldCheck, Paperclip,
  ChevronDown, ChevronRight, LoaderCircle, Inbox, Plus, Headset, Sparkles, KeyRound,
} from 'lucide-react'

export const StarFilled = (props) => <LucideStar fill="currentColor" {...props} />
