import apiClient from './index'
import type { Contact, ContactLinks, ContactListRow, Place } from '@/types/contacts'

export interface ContactQuery {
  q?: string
  kind?: 'supplier' | 'address'
  category?: string
  archived?: '1'
}

export const contactsApi = {
  list: (params: ContactQuery = {}) => apiClient.get<ContactListRow[]>('/contacts/', { params }),
  get: (id: number) => apiClient.get<Contact>(`/contacts/${id}/`),
  create: (data: Contact) => apiClient.post<Contact>('/contacts/', data),
  update: (id: number, data: Partial<Contact>) => apiClient.patch<Contact>(`/contacts/${id}/`, data),
  remove: (id: number) => apiClient.delete(`/contacts/${id}/`),
  archive: (id: number, restore = false) => apiClient.post<Contact>(`/contacts/${id}/archive/`, restore ? { restore: true } : {}),
  categories: () => apiClient.get<{ name: string; count: number }[]>('/contacts/categories/'),
  links: (id: number) => apiClient.get<ContactLinks>(`/contacts/${id}/links/`),
  places: (q: string) => apiClient.get<Place[]>('/contacts/places/', { params: { q } }),
}

export function emptyContact(): Contact {
  return {
    is_supplier: false, company: '', short_name: '', number: '', extra1: '', extra2: '', salutation: '', first_name: '', last_name: '',
    function: '', street: '', postal_code: '', city: '', district: '', country: '', phone_work: '', phone_private: '', mobile_work: '',
    mobile_private: '', fax_work: '', fax_private: '', email_work: '', email_private: '', website: '', reference: '', categories: [],
    notes: '', customer_number: '', creditor_number: '', vat_id: '', payment_terms: '', delivery_terms: '', discount: null,
    online_shop: '', account_holder: '', iban: '', bic: '', bank: '', archived_at: null, people: [],
  }
}

/** Telefonnummer als tel:-Link (Leerzeichen, Schrägstriche und Bindestriche entfernt). */
export function telHref(number: string) {
  return `tel:${number.replace(/[^\d+]/g, '')}`
}

/** Internetadresse mit Schema (MPF speichert sie oft ohne). */
export function webHref(url: string) {
  return /^https?:\/\//i.test(url) ? url : `https://${url}`
}
