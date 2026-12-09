import {
  Bookmark,
  BriefcaseBusiness,
  ClipboardList,
  Radar,
  MessageCircleQuestion,
  Search,
  Settings,
  UserRound,
  type LucideIcon,
} from 'lucide-react'

export interface NavItem {
  to: string
  label: string
  icon: LucideIcon
  badge?: 'live' | 'soon'
}

export const NAV_ITEMS: readonly NavItem[] = [
  { to: '/', label: 'Overview', icon: BriefcaseBusiness },
  { to: '/discover', label: 'Discover Jobs', icon: Search },
  { to: '/live', label: 'Live Matches', icon: Radar, badge: 'live' },
  { to: '/ask', label: 'Ask Sanket', icon: MessageCircleQuestion },
  { to: '/saved', label: 'Saved Jobs', icon: Bookmark },
  { to: '/applications', label: 'My applications', icon: ClipboardList },
  { to: '/profile', label: 'Profile', icon: UserRound },
  { to: '/settings', label: 'Settings', icon: Settings },
]
