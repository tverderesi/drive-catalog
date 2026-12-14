import amber0 from '../artwork/amber-0.png'
import amber1 from '../artwork/amber-1.png'
import blue0 from '../artwork/blue-0.png'
import blue1 from '../artwork/blue-1.png'
import green0 from '../artwork/green-0.png'
import green1 from '../artwork/green-1.png'
import violet0 from '../artwork/violet-0.png'
import violet1 from '../artwork/violet-1.png'

const artwork = {
  amber: [amber0, amber1],
  blue: [blue0, blue1],
  green: [green0, green1],
  violet: [violet0, violet1],
} as const

export function CoverPlaceholder({ artKey, tone }: { artKey: string; tone: keyof typeof artwork }) {
  let seed = 2166136261
  for (let index = 0; index < artKey.length; index += 1) {
    seed = Math.imul(seed ^ artKey.charCodeAt(index), 16777619)
  }
  const variant = ((seed >>> 9) & 1) === 0 ? 0 : 1
  return <img src={artwork[tone][variant]} alt="" width={122} height={168} decoding="async"
    className="h-auto max-w-full rounded-[10px] lg:h-[168px] lg:w-[122px]" />
}
