# Library icons

The desktop library uses SVG-derived [Lucide icons](https://lucide.dev/).
The bundled atlas is built from [Lucide source revision
bc3f401](https://github.com/lucide-icons/lucide/tree/bc3f40176b3c9a1a1a926652a1c4de414d8d6356/icons).
The exact source icon names and atlas positions are in
`app/ui/library_icons.py`. The bundled ISC/Feather notices are in
`app/assets/lucide-LICENSE`.

To reproduce the atlas, use a local checkout of that revision, Pillow, and
Inkscape: `python packaging/render_library_icons.py /path/to/lucide`.
The app loads the resulting transparent PNG locally, without Inkscape,
a browser, React or network access at runtime.
