import { useTranslation } from 'react-i18next'
import { Card, CardContent, CardHeader, CardTitle } from '../../../design_system/ui/card.tsx'
import { useCatalogContext } from '../context/catalog-context.tsx'

export function CatalogInspector() {
  const { t } = useTranslation()
  const { selected } = useCatalogContext()
  if (!selected) return null

  return <section aria-label={t('fileInfo')}>
    <Card>
      <CardHeader><CardTitle><h2>{selected.title}</h2></CardTitle></CardHeader>
      <CardContent>
        <dl className="grid grid-cols-[max-content_1fr] gap-x-3 gap-y-1">
          <dt>{t('creator')}</dt><dd>{selected.creator}</dd>
          <dt>{t('drive')}</dt><dd>{selected.drive}</dd>
        </dl>
      </CardContent>
    </Card>
  </section>
}
