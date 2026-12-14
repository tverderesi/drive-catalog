import type { ComponentProps, KeyboardEvent } from 'react'

export function gridColumnCount(grid: HTMLUListElement) {
  return Math.max(1, getComputedStyle(grid).gridTemplateColumns
    .split(' ').filter(width => Number.parseFloat(width) > 0).length)
}

/** Enhance a visual grid of buttons without replacing native list and Tab semantics. */
export function KeyboardGrid(props: ComponentProps<'ul'>) {
  function move(event: KeyboardEvent<HTMLUListElement>) {
    if (event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) return
    const actions = event.currentTarget.querySelectorAll<HTMLButtonElement>('button[data-grid-keyboard]')
    const index = Array.from(actions).findIndex(button => button === event.target)
    if (index < 0) return
    const columns = gridColumnCount(event.currentTarget)
    let next: number
    switch (event.key) {
      case 'ArrowRight': next = index + 1; break
      case 'ArrowLeft': next = index - 1; break
      case 'ArrowDown': next = index + columns; break
      case 'ArrowUp': next = index - columns; break
      case 'Home': next = 0; break
      case 'End': next = actions.length - 1; break
      default: return
    }
    event.preventDefault()
    actions.item(Math.max(0, Math.min(actions.length - 1, next)))?.focus()
  }
  return <ul {...props} onKeyDown={event => {
    props.onKeyDown?.(event)
    if (!event.defaultPrevented) move(event)
  }} />
}
