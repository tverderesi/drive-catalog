import { useEffect, useRef, useState, type ComponentProps } from 'react'
import { Button } from './button.tsx'
import { Command, CommandEmpty, CommandInput, CommandItem, CommandList } from './command.tsx'
import { Dialog, DialogClose, DialogContent, DialogDescription, DialogTitle } from './dialog.tsx'

type Action = { id: string; label: string; detail?: string; keywords?: string[]; run: () => void }
type Labels = { title: string; description: string; input: string; empty: string; close: string }

export function CommandPalette({ actions, labels, filter, launcherStyle = 'default' }: {
  actions: readonly Action[]; labels: Labels; launcherStyle?: 'default' | 'toolbar'; filter?: ComponentProps<typeof Command>['filter'];
}) {
  const [open, setOpen] = useState(false)
  const previousFocus = useRef<HTMLElement | null>(null)
  const input = useRef<HTMLInputElement>(null)
  const action = useRef<(() => void) | null>(null)
  const mac = /Mac|iPad|iPhone/i.test(navigator.platform)

  function openPalette() {
    previousFocus.current = document.activeElement instanceof HTMLElement ? document.activeElement : null
    setOpen(true)
  }

  useEffect(() => {
    function onKey(event: KeyboardEvent) {
      if (event.defaultPrevented || event.isComposing || event.repeat || event.altKey || event.shiftKey ||
          !(mac ? event.metaKey : event.ctrlKey) || event.key.toLowerCase() !== 'k') return
      event.preventDefault()
      if (open) setOpen(false)
      else openPalette()
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [mac, open])

  return <>
    <Button type="button" variant={launcherStyle === 'toolbar' ? 'ghost' : 'outline'}
      size={launcherStyle === 'toolbar' ? 'sm' : 'default'} aria-keyshortcuts={mac ? 'Meta+K' : 'Control+K'}
      aria-haspopup="dialog" aria-expanded={open} onClick={openPalette}>
      {labels.title}<kbd className="rounded border border-border px-1 text-xs text-muted-foreground" aria-hidden="true">{mac ? '⌘K' : 'Ctrl K'}</kbd>
    </Button>
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogContent className="overflow-hidden p-0" showCloseButton={false}
        onOpenAutoFocus={event => { event.preventDefault(); input.current?.focus() }}
        onCloseAutoFocus={event => {
          event.preventDefault()
          previousFocus.current?.focus()
          action.current?.()
          action.current = null
        }}>
        <div className="flex items-center justify-between gap-3 border-b border-border px-4 pt-3 pb-2">
          <DialogTitle>{labels.title}</DialogTitle>
          <DialogClose asChild><Button type="button" size="sm" variant="ghost">{labels.close}</Button></DialogClose>
        </div>
        <DialogDescription className="sr-only">{labels.description}</DialogDescription>
        <Command label={labels.input} filter={filter}>
          <CommandInput ref={input} aria-label={labels.input} placeholder={labels.input} />
          <CommandList>
            <CommandEmpty>{labels.empty}</CommandEmpty>
            {actions.map(item => <CommandItem key={item.id} value={item.id} keywords={[item.label, ...(item.keywords ?? [])]}
              onSelect={() => { action.current = item.run; setOpen(false) }}>
              <span>{item.label}</span>
              {item.detail && <span className="ms-auto text-xs text-muted-foreground">{item.detail}</span>}
            </CommandItem>)}
          </CommandList>
        </Command>
      </DialogContent>
    </Dialog>
  </>
}
