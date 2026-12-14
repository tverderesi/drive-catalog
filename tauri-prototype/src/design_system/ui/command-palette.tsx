import type { ComponentProps } from 'react'
import { useCommandPalette } from '@tverderesi/tessellate/use-command-palette'
import { Button } from './button.tsx'
import { Command, CommandEmpty, CommandInput, CommandItem, CommandList } from './command.tsx'
import { Dialog, DialogClose, DialogContent, DialogDescription, DialogTitle } from './dialog.tsx'

type Action = { id: string; label: string; detail?: string; keywords?: string[]; run: () => void }
type Labels = { title: string; description: string; input: string; empty: string; close: string }

export function CommandPalette({ actions, labels, filter, launcherStyle = 'default' }: {
  actions: readonly Action[]; labels: Labels; launcherStyle?: 'default' | 'toolbar'; filter?: ComponentProps<typeof Command>['filter'];
}) {
  const mac = /Mac|iPad|iPhone/i.test(globalThis.navigator?.platform ?? '')
  const palette = useCommandPalette({ key: 'k', modifier: mac ? 'meta' : 'control' })

  return <>
    <Button type="button" variant={launcherStyle === 'toolbar' ? 'ghost' : 'outline'}
      size={launcherStyle === 'toolbar' ? 'sm' : 'default'} aria-keyshortcuts={mac ? 'Meta+K' : 'Control+K'}
      aria-haspopup="dialog" aria-expanded={palette.open} onClick={palette.show}>
      {labels.title}<kbd className="rounded border border-border px-1 text-xs text-muted-foreground" aria-hidden="true">{mac ? '⌘K' : 'Ctrl K'}</kbd>
    </Button>
    <Dialog open={palette.open} onOpenChange={palette.onOpenChange}>
      <DialogContent className="overflow-hidden p-0" showCloseButton={false}
        onOpenAutoFocus={palette.onOpenAutoFocus}
        onCloseAutoFocus={palette.onCloseAutoFocus}>
        <div className="flex items-center justify-between gap-3 border-b border-border px-4 pt-3 pb-2">
          <DialogTitle>{labels.title}</DialogTitle>
          <DialogClose asChild><Button type="button" size="sm" variant="ghost">{labels.close}</Button></DialogClose>
        </div>
        <DialogDescription className="sr-only">{labels.description}</DialogDescription>
        <Command label={labels.input} filter={filter}>
          <CommandInput ref={palette.inputRef} aria-label={labels.input} placeholder={labels.input} />
          <CommandList>
            <CommandEmpty>{labels.empty}</CommandEmpty>
            {actions.map(item => <CommandItem key={item.id} value={item.id} keywords={[item.label, ...(item.keywords ?? [])]}
              onSelect={() => palette.select(item.run)}>
              <span>{item.label}</span>
              {item.detail && <span className="ms-auto text-xs text-muted-foreground">{item.detail}</span>}
            </CommandItem>)}
          </CommandList>
        </Command>
      </DialogContent>
    </Dialog>
  </>
}
