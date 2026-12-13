// Development specimen page. It deliberately has no catalog or bridge imports.
import { Badge } from './ui/badge.tsx'
import { Button } from './ui/button.tsx'
import { Card, CardContent, CardHeader } from './ui/card.tsx'
import { Input } from './ui/input.tsx'
import { CommandPalette } from './ui/command-palette.tsx'
import { Dialog, DialogContent, DialogDescription, DialogTitle, DialogTrigger } from './ui/dialog.tsx'
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuTrigger } from './ui/dropdown-menu.tsx'
import { Tabs, TabsContent, TabsList, TabsTrigger } from './ui/tabs.tsx'
import { Label } from './ui/label.tsx'
import { NativeSelect, NativeSelectOption } from './ui/native-select.tsx'

const colors = [
  ['background', 'bg-background'], ['foreground', 'bg-foreground'], ['card', 'bg-card'],
  ['primary', 'bg-primary'], ['secondary', 'bg-secondary'], ['border', 'bg-border'],
  ['ring', 'bg-ring'], ['destructive', 'bg-destructive'],
] as const

export default function DesignSystemPage() {
  return <main className="mx-auto grid max-w-4xl gap-6 px-6 py-10">
    <header>
      <Badge variant="secondary">Dev preview</Badge>
      <h1 className="mt-3 text-3xl font-bold">Drive Catalog design system</h1>
    </header>
    <Card>
      <CardHeader><h2 className="text-lg font-semibold">Semantic colors</h2></CardHeader>
      <CardContent>
        <ul className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          {colors.map(([color, className]) => <li key={color} className="grid gap-2 text-xs">
            <span aria-hidden="true" className={'h-10 rounded-md border '+className} />
            <code>{color}</code>
          </li>)}
        </ul>
      </CardContent>
    </Card>
    <Card>
      <CardHeader><h2 className="text-lg font-semibold">Controls</h2></CardHeader>
      <CardContent className="grid gap-5">
        <div className="flex flex-wrap gap-2">
          <Button type="button">Primary</Button>
          <Button type="button" variant="secondary">Secondary</Button>
          <Button type="button" variant="ghost">Ghost</Button>
          <Button type="button" disabled>Unavailable</Button>
        </div>
        <div className="grid max-w-sm gap-2">
          <Label htmlFor="specimen-input">Search field</Label>
          <Input id="specimen-input" type="search" />
          <Label htmlFor="specimen-select">Native select</Label>
          <NativeSelect id="specimen-select" defaultValue="title">
            <NativeSelectOption value="title">Title</NativeSelectOption>
            <NativeSelectOption value="year">Year</NativeSelectOption>
          </NativeSelect>
        </div>
      </CardContent>
    </Card>
    <Card>
      <CardHeader><h2 className="text-lg font-semibold">Keyboard patterns</h2></CardHeader>
      <CardContent className="grid gap-4">
        <Tabs defaultValue="details">
          <TabsList aria-label="Example tabs"><TabsTrigger value="details">Details</TabsTrigger>
            <TabsTrigger value="technical">Technical</TabsTrigger></TabsList>
          <TabsContent value="details">Details tab panel</TabsContent>
          <TabsContent value="technical">Technical tab panel</TabsContent>
        </Tabs>
        <div className="flex flex-wrap gap-2">
          <Dialog>
            <DialogTrigger asChild><Button type="button" variant="outline">File Info…</Button></DialogTrigger>
            <DialogContent>
              <DialogTitle>Example dialog</DialogTitle>
              <DialogDescription>This is a design-system specimen, not a catalog command.</DialogDescription>
            </DialogContent>
          </Dialog>
          <DropdownMenu>
            <DropdownMenuTrigger asChild><Button type="button" variant="outline">Example menu</Button></DropdownMenuTrigger>
            <DropdownMenuContent><DropdownMenuItem>Show details</DropdownMenuItem>
              <DropdownMenuItem>Show technical info</DropdownMenuItem></DropdownMenuContent>
          </DropdownMenu>
          <CommandPalette labels={{ title: 'Command palette', description: 'Explore keyboard commands.',
            input: 'Search commands', empty: 'No matching commands.', close: 'Close' }}
            actions={[{ id: 'search', label: 'Focus search field',
              run: () => document.getElementById('specimen-input')?.focus() }]} />
        </div>
      </CardContent>
    </Card>
  </main>
}
