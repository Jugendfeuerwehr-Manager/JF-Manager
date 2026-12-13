export interface ContactPerson {
  id?: number
  salutation: string
  first_name: string
  last_name: string
  function: string
  phone: string
  mobile: string
  email: string
  notes: string
}

export interface ContactListRow {
  id: number
  is_supplier: boolean
  display_name: string
  person_name: string
  short_name: string
  street: string
  postal_code: string
  city: string
  phone_work: string
  mobile_work: string
  email_work: string
  categories: string[]
  usage: string[]
  archived_at: string | null
}

export interface Contact {
  id?: number
  is_supplier: boolean
  display_name?: string
  company: string
  short_name: string
  number: string
  extra1: string
  extra2: string
  salutation: string
  first_name: string
  last_name: string
  function: string
  street: string
  postal_code: string
  city: string
  district: string
  country: string
  phone_work: string
  phone_private: string
  mobile_work: string
  mobile_private: string
  fax_work: string
  fax_private: string
  email_work: string
  email_private: string
  website: string
  reference: string
  categories: string[]
  usage?: string[]
  notes: string
  customer_number: string
  creditor_number: string
  vat_id: string
  payment_terms: string
  delivery_terms: string
  discount: number | null
  online_shop: string
  account_holder: string
  iban: string
  bic: string
  bank: string
  archived_at: string | null
  people: ContactPerson[]
  in_use?: { manufacturer: number; supplier: number; inspections: number }
  updated_at?: string
}

export interface ContactLinks {
  manufactured: { id: number; name: string; number: string; group__name: string }[]
  supplied: { id: number; name: string; number: string }[]
  inspections: { name: string; count: number }[]
}

export interface Place {
  id: number
  postal_code: string
  city: string
  district: string
  dialing_code: string
}

/** Verweis auf eine Adresse an einem Stück oder einer Prüfung. */
export interface ContactRef {
  id: number
  name: string
  city: string
  phone: string
  email: string
}
