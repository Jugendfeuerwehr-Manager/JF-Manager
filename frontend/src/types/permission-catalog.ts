export type PermissionAction = 'view' | 'add' | 'change' | 'delete' | 'extra'

/** One permission in plain language, as the backend catalogue explains it. */
export interface CatalogRight {
  name: string
  action: PermissionAction
  label: string
  allows: string
  not_allows: string
  needs: string[]
  sensitive: boolean
}

export interface CatalogObject {
  key: string
  label: string
  what: string
  rights: CatalogRight[]
}

export interface CatalogArea {
  key: string
  label: string
  technical: boolean
  objects: CatalogObject[]
}

export interface PermissionCatalog {
  areas: CatalogArea[]
}
