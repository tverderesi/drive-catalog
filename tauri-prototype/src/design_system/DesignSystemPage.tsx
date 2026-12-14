// Dev-only kitchen sink, independent of the catalog and Rust bridge.
import { useState, type ReactNode } from 'react'
import { ArrowRight, HardDrive, Search } from 'lucide-react'
import { Badge } from './ui/badge.tsx'
import { Button } from './ui/button.tsx'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from './ui/card.tsx'
import { CommandPalette } from './ui/command-palette.tsx'
import { CoverPlaceholder } from './ui/cover-placeholder.tsx'
import { Dialog, DialogClose, DialogContent, DialogDescription, DialogTitle, DialogTrigger } from './ui/dialog.tsx'
import { DropdownMenu, DropdownMenuCheckboxItem, DropdownMenuContent, DropdownMenuItem,
  DropdownMenuSeparator, DropdownMenuTrigger } from './ui/dropdown-menu.tsx'
import { Input } from './ui/input.tsx'
import { KeyboardGrid } from '@tverderesi/tessellate/keyboard-grid'
import { ResourceRail, ResourceRailChoice, ResourceRailGroup } from './ui/resource-rail.tsx'
import { Label } from './ui/label.tsx'
import { NativeSelect, NativeSelectOption } from './ui/native-select.tsx'
import { Tabs, TabsContent, TabsList, TabsTrigger } from './ui/tabs.tsx'

const sections = [
  ['foundations', 'Foundations'],
  ['actions', 'Buttons & badges'],
  ['forms', 'Forms'],
  ['surfaces', 'Cards & keyboard grids'],
  ['overlays', 'Tabs & overlays'],
  ['commands', 'Command palette'],
] as const
const colors = [
  ['Background', 'bg-background'], ['Foreground', 'bg-foreground'], ['Card', 'bg-card'],
  ['Primary', 'bg-primary'], ['Secondary', 'bg-secondary'], ['Border', 'bg-border'],
  ['Focus ring', 'bg-ring'], ['Destructive', 'bg-destructive'],
] as const
const buttons = [
  ['default', 'Primary'], ['secondary', 'Secondary'], ['outline', 'Outline'],
  ['ghost', 'Ghost'], ['link', 'Link'], ['destructive', 'Destructive'],
] as const
const fieldStates = ['Default', 'Read only', 'Disabled', 'Invalid'] as const

function Specimen({ entry, note, children }: {
  entry: typeof sections[number]; note: string; children: ReactNode;
}) {
  const [id, title] = entry
  return <section id={id} className="min-w-0 scroll-mt-6" aria-labelledby={id + '-title'}>
    <Card>
      <CardHeader>
        <CardTitle><h2 id={id + '-title'} className="text-xl font-semibold tracking-tight">{title}</h2></CardTitle>
        <CardDescription>{note}</CardDescription>
      </CardHeader>
      <CardContent className="grid min-w-0 grid-cols-1 gap-6">{children}</CardContent>
    </Card>
  </section>
}

export default function DesignSystemPage() {
  const [selectedSource, setSelectedSource] = useState('All sources')
  const [feedback, setFeedback] = useState('')
  const [showExtensions, setShowExtensions] = useState(false)
  return <div className="mx-auto max-w-6xl px-4 py-8 sm:px-8">
    <a className="sr-only focus:not-sr-only focus:block" href="#specimens">Skip to specimens</a>
    <header className="mb-8 border-b pb-6">
      <Badge variant="secondary">Development only</Badge>
      <h1 className="mt-4 text-3xl font-bold tracking-tight sm:text-4xl">Drive Catalog design system</h1>
      <p className="mt-2 max-w-2xl text-muted-foreground">
        An interactive kitchen sink for every shared component. These controls use sample data and never open a catalog.
      </p>
    </header>
    <div className="grid grid-cols-1 gap-5 md:grid-cols-[12rem_minmax(0,1fr)]">
      <nav aria-label="Kitchen sink sections" className="self-start md:sticky md:top-6">
        <ul className="flex flex-wrap gap-2 md:grid">
          {sections.map(([id, title]) => <li key={id}>
            <Button asChild variant="ghost" size="sm" className="w-full justify-start">
              <a href={'#' + id}>{title}</a>
            </Button>
          </li>)}
        </ul>
        <p className="mt-4 hidden px-2 text-xs text-muted-foreground md:block">
          Tab between controls, use arrow keys inside menus and tabs, and press Esc to dismiss overlays.
        </p>
      </nav>
      <main id="specimens" tabIndex={-1} className="grid min-w-0 grid-cols-1 gap-5">
        <Specimen entry={sections[0]} note="Semantic color tokens and examples of text hierarchy.">
          <ul aria-label="Semantic colors" className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            {colors.map(([color, className]) => <li key={color} className="grid gap-2 text-xs">
              <span aria-hidden="true" className={'h-10 rounded-md border ' + className} />
              <code>{color}</code>
            </li>)}
          </ul>
          <div className="grid gap-2 rounded-lg border p-4">
            <p className="text-2xl font-bold tracking-tight">Window title</p>
            <p className="text-lg font-semibold">Section title</p>
            <p>Body copy for an ordinary label and description.</p>
            <p className="text-sm text-muted-foreground">Secondary information and help text</p>
          </div>
        </Specimen>
        <Specimen entry={sections[1]} note="Variants, sizes, disabled state, and an icon with an accessible name.">
          <div role="group" aria-label="Button variants" className="flex flex-wrap items-center gap-2">
            {buttons.map(([variant, label]) => <Button key={variant} type="button" variant={variant}
              onClick={() => setFeedback(label + ' button activated')}>{label}</Button>)}
            <Button type="button" disabled>Unavailable</Button>
          </div>
          <div role="group" aria-label="Button sizes" className="flex flex-wrap items-center gap-2">
            <Button type="button" size="xs" variant="outline">Extra small</Button>
            <Button type="button" size="sm" variant="outline">Small</Button>
            <Button type="button" variant="outline">Default size</Button>
            <Button type="button" size="lg" variant="outline">Large</Button>
            <Button type="button" variant="outline" size="icon" aria-label="Example search action"
              onClick={() => document.getElementById('specimen-input')?.focus()}><Search aria-hidden="true" /></Button>
          </div>
          <div role="group" aria-label="Badge variants" className="flex flex-wrap items-center gap-2">
            {buttons.map(([variant, label]) => <Badge key={variant} variant={variant}>{label}</Badge>)}
          </div>
          <p role="status" className="min-h-5 text-sm text-muted-foreground">{feedback || 'Activate a button to see feedback.'}</p>
        </Specimen>
        <Specimen entry={sections[2]} note="Label, input, and native select with visible and programmatic states.">
          <div className="grid gap-4 sm:grid-cols-2">
            {fieldStates.map((name, index) => {
              const id = 'state-field-' + index
              return <div className="grid gap-2" key={name}>
                <Label htmlFor={id}>{name} field</Label>
                <Input id={id} placeholder="Sample value" readOnly={index === 1} disabled={index === 2}
                  defaultValue={index === 1 ? 'Fixed sample' : index === 3 ? 'Not valid' : undefined}
                  aria-invalid={index === 3 || undefined} aria-describedby={index === 3 ? 'sample-error' : undefined} />
                {index === 3 && <p id="sample-error" className="text-sm text-destructive">Choose a valid sample name.</p>}
              </div>
            })}
            <div className="grid gap-2">
              <Label htmlFor="specimen-input">Search field</Label>
              <Input id="specimen-input" type="search" />
            </div>
            <div className="grid gap-2">
              <Label htmlFor="specimen-select">Native select</Label>
              <NativeSelect id="specimen-select" defaultValue="title">
                <NativeSelectOption value="title">Title</NativeSelectOption>
                <NativeSelectOption value="year">Year</NativeSelectOption>
              </NativeSelect>
            </div>
          </div>
        </Specimen>
        <Specimen entry={sections[3]} note="Cards convey hierarchy; arrow keys and Home/End move between grid items without selecting one.">
          <div className="grid gap-3 sm:grid-cols-2">
            <Card className="gap-3">
              <CardHeader><CardTitle>Drive summary</CardTitle><CardDescription>Example surface and status</CardDescription></CardHeader>
              <CardContent className="flex items-center gap-2"><HardDrive aria-hidden="true" className="size-4" />
                <strong>Archive A</strong><Badge variant="outline">Offline</Badge></CardContent>
            </Card>
            <Card className="gap-3">
              <CardHeader><CardTitle>Empty state</CardTitle><CardDescription>No covers match the sample search.</CardDescription></CardHeader>
              <CardContent><Button type="button" variant="outline" size="sm"
                onClick={() => document.getElementById('specimen-input')?.focus()}>Change search <ArrowRight aria-hidden="true" /></Button></CardContent>
            </Card>
          </div>
          <div className="max-w-56 overflow-hidden rounded-md border">
            <ResourceRail>
              <ResourceRailGroup label="Example sources">
                {['All sources', 'Archive A'].map(label => <ResourceRailChoice key={label} icon={<HardDrive />}
                  label={label} current={selectedSource === label} onSelect={() => setSelectedSource(label)} />)}
              </ResourceRailGroup>
            </ResourceRail>
          </div>
          <div role="group" aria-label="Cover placeholder variants" className="grid max-w-md grid-cols-2 gap-3 sm:grid-cols-4">
            <figure className="grid gap-1 text-xs text-muted-foreground"><CoverPlaceholder artKey="Night Bus" tone="blue" /><figcaption>Night Bus</figcaption></figure>
            <figure className="grid gap-1 text-xs text-muted-foreground"><CoverPlaceholder artKey="Still Water" tone="green" /><figcaption>Still Water</figcaption></figure>
            <figure className="grid gap-1 text-xs text-muted-foreground"><CoverPlaceholder artKey="Orbital Garden" tone="violet" /><figcaption>Orbital Garden</figcaption></figure>
            <figure className="grid gap-1 text-xs text-muted-foreground"><CoverPlaceholder artKey="Afterimage" tone="amber" /><figcaption>Afterimage</figcaption></figure>
          </div>
          <KeyboardGrid aria-label="Example keyboard grid" className="grid grid-cols-3 gap-2">
            {['One', 'Two', 'Three', 'Four', 'Five', 'Six'].map(label => <li key={label}>
              <Button type="button" data-grid-keyboard variant="outline" className="w-full"
                onClick={() => setFeedback('Grid tile ' + label + ' activated')}>{label}</Button>
            </li>)}
          </KeyboardGrid>
        </Specimen>
        <Specimen entry={sections[4]} note="Tabs, a dialog, and a dropdown with visible selection and normal focus return.">
          <Tabs defaultValue="details">
            <TabsList aria-label="Example tabs">
              <TabsTrigger value="details">Details</TabsTrigger><TabsTrigger value="technical">Technical</TabsTrigger>
              <TabsTrigger value="unavailable" disabled>Unavailable tab</TabsTrigger>
            </TabsList>
            <TabsContent value="details" className="rounded-md border p-3">Details tab panel</TabsContent>
            <TabsContent value="technical" className="rounded-md border p-3">Technical tab panel</TabsContent>
          </Tabs>
          <div className="flex flex-wrap gap-2">
            <Dialog>
              <DialogTrigger asChild><Button type="button" variant="outline">File Info…</Button></DialogTrigger>
              <DialogContent>
                <DialogTitle>Example dialog</DialogTitle>
                <DialogDescription>This is a design-system specimen, not a catalog command.</DialogDescription>
                <DialogClose asChild><Button type="button">Done</Button></DialogClose>
              </DialogContent>
            </Dialog>
            <DropdownMenu>
              <DropdownMenuTrigger asChild><Button type="button" variant="outline">Example menu</Button></DropdownMenuTrigger>
              <DropdownMenuContent>
                <DropdownMenuItem onSelect={() => setFeedback('Details selected')}>Show details</DropdownMenuItem>
                <DropdownMenuItem onSelect={() => setFeedback('Technical info selected')}>Show technical info</DropdownMenuItem>
                <DropdownMenuSeparator />
                <DropdownMenuCheckboxItem checked={showExtensions} onCheckedChange={setShowExtensions}>
                  Show extensions
                </DropdownMenuCheckboxItem>
                <DropdownMenuItem disabled>Unavailable action</DropdownMenuItem>
              </DropdownMenuContent>
            </DropdownMenu>
          </div>
        </Specimen>
        <Specimen entry={sections[5]} note="Use ⌘K or Ctrl+K, or open the palette directly. Results are only specimen actions.">
          <div>
            <CommandPalette labels={{ title: 'Command palette', description: 'Explore keyboard commands.',
              input: 'Search commands', empty: 'No matching commands.', close: 'Close' }}
              actions={[
                { id: 'search', label: 'Focus search field',
                  run: () => document.getElementById('specimen-input')?.focus() },
                { id: 'feedback', label: 'Clear sample feedback', run: () => setFeedback('') },
              ]} />
          </div>
        </Specimen>
      </main>
    </div>
  </div>
}
