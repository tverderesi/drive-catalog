import { cn } from '../cn.ts'

const tones = {
  amber: 'from-amber-700 to-amber-950',
  blue: 'from-blue-600 to-blue-950',
  green: 'from-emerald-700 to-emerald-950',
  violet: 'from-violet-600 to-violet-950',
}

export function CoverPlaceholder({ title, tone }: { title: string; tone: keyof typeof tones }) {
  return <span aria-hidden="true" className={cn(
    'relative flex aspect-[2/3] items-end overflow-hidden rounded-lg bg-linear-to-br p-3 text-white shadow-md', tones[tone],
  )}>
    <span className="absolute top-4 left-1/5 aspect-square w-full -rotate-12 rounded-full border border-white/50 ring-8 ring-white/15" />
    <span className="relative line-clamp-3 break-words text-lg leading-tight font-bold md:text-xl">{title}</span>
  </span>
}
