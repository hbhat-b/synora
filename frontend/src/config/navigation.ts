import {
  AudioLines,
  BookA,
  Boxes,
  Captions,
  Clapperboard,
  Cpu,
  FileAudio,
  FolderKanban,
  Gauge,
  KeyRound,
  LayoutDashboard,
  ListChecks,
  Mic,
  ScrollText,
  Settings,
  ShieldCheck,
  SquareTerminal,
  Workflow,
  Speech,
  type LucideIcon,
} from "lucide-react";

export type ModuleStatus = "available" | "planned";

export interface NavItem {
  label: string;
  href: string;
  icon: LucideIcon;
  status: ModuleStatus;
  phase?: number;
  description: string;
  permission?: string;
}

export interface NavSection {
  title: string;
  items: NavItem[];
}

export const NAVIGATION: NavSection[] = [
  {
    title: "Workspace",
    items: [
      {
        label: "Overview",
        href: "/dashboard",
        icon: LayoutDashboard,
        status: "available",
        description: "Activity, jobs and system health",
      },
      {
        label: "Projects",
        href: "/projects",
        icon: FolderKanban,
        status: "available",
        description: "Organize media productions",
      },
      {
        label: "Media Assets",
        href: "/assets",
        icon: Boxes,
        status: "available",
        description: "Uploaded and generated media",
      },
    ],
  },
  {
    title: "Create",
    items: [
      {
        label: "Text to Speech",
        href: "/voice",
        icon: Speech,
        status: "planned",
        phase: 2,
        description: "Synora Voice — narration generation",
      },
      {
        label: "Speech to Text",
        href: "/listen",
        icon: Mic,
        status: "planned",
        phase: 3,
        description: "Synora Listen — timestamped transcription",
      },
      {
        label: "Voice Lab",
        href: "/voice-lab",
        icon: AudioLines,
        status: "planned",
        phase: 4,
        description: "Voice profiles and consented cloning",
      },
      {
        label: "Pronunciation",
        href: "/lexicon",
        icon: BookA,
        status: "planned",
        phase: 2,
        description: "Synora Lexicon dictionaries",
      },
      {
        label: "Audio Studio",
        href: "/audio",
        icon: FileAudio,
        status: "planned",
        phase: 4,
        description: "Non-destructive audio engineering",
      },
      {
        label: "Video Studio",
        href: "/studio",
        icon: Clapperboard,
        status: "planned",
        phase: 5,
        description: "Multi-track video editing",
      },
      {
        label: "Intelligent Sync",
        href: "/sync",
        icon: Workflow,
        status: "planned",
        phase: 6,
        description: "Scene-aware narration mapping",
      },
      {
        label: "Subtitle Studio",
        href: "/captions",
        icon: Captions,
        status: "planned",
        phase: 5,
        description: "Synora Captions",
      },
    ],
  },
  {
    title: "Developer",
    items: [
      {
        label: "Model Manager",
        href: "/models",
        icon: Cpu,
        status: "planned",
        phase: 8,
        description: "Install and monitor models",
      },
      {
        label: "API Playground",
        href: "/developer/playground",
        icon: SquareTerminal,
        status: "planned",
        phase: 8,
        description: "Explore the Synora API",
      },
      {
        label: "API Keys",
        href: "/developer/keys",
        icon: KeyRound,
        status: "planned",
        phase: 8,
        description: "Scoped programmatic access",
      },
      {
        label: "Job Monitor",
        href: "/developer/jobs",
        icon: ListChecks,
        status: "available",
        description: "Background processing",
      },
    ],
  },
  {
    title: "System",
    items: [
      {
        label: "Settings",
        href: "/settings",
        icon: Settings,
        status: "available",
        description: "Workspace and preferences",
      },
      {
        label: "Usage",
        href: "/settings/usage",
        icon: Gauge,
        status: "planned",
        phase: 8,
        description: "Processing and storage usage",
      },
      {
        label: "Security",
        href: "/settings/security",
        icon: ShieldCheck,
        status: "planned",
        phase: 8,
        description: "Sessions and access",
      },
      {
        label: "Audit Logs",
        href: "/settings/audit",
        icon: ScrollText,
        status: "planned",
        phase: 8,
        description: "Recorded activity",
        permission: "view_audit",
      },
    ],
  },
];

export function findNavItem(pathname: string): NavItem | undefined {
  const items = NAVIGATION.flatMap((section) => section.items);
  return items
    .filter((item) => pathname === item.href || pathname.startsWith(`${item.href}/`))
    .sort((a, b) => b.href.length - a.href.length)[0];
}
